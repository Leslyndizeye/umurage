"""Private document storage with Cloudflare R2 and local-development support.

Existing opaque keys remain valid, so historical files already on disk continue
to work after R2 is enabled. New files are stored in R2 whenever its complete
configuration is present. Production fails closed when R2 is misconfigured.
"""
from __future__ import annotations

import io
import shutil
import re
from pathlib import Path
from typing import BinaryIO, Iterator
from urllib.parse import quote

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from app.config import settings


class StorageConfigurationError(RuntimeError):
    pass


class PrivateObjectStorage:
    _KEY_RE = re.compile(r"^[0-9a-f]{32}(?:\.(?:png|jpg))?$")
    _AREAS = {"case": "case", "legal_library": "legal_library", "signature": "signature"}
    _LOCAL_ROOTS = {
        "case": lambda: settings.case_upload_dir,
        "legal_library": lambda: settings.legal_library_upload_dir,
        "signature": lambda: settings.signature_upload_dir,
    }

    def __init__(self) -> None:
        values = (
            settings.r2_access_key_id,
            settings.r2_secret_access_key,
            settings.r2_endpoint_url,
            settings.r2_bucket_name,
        )
        self._r2_values = values
        self._r2_configured = all(value and value.strip() for value in values)
        self._r2_partial = any(value and value.strip() for value in values) and not self._r2_configured
        self._client_instance = None

    @property
    def uses_r2(self) -> bool:
        return self._r2_configured

    def _ensure_configuration(self) -> None:
        if self._r2_partial:
            raise StorageConfigurationError("R2 storage configuration is incomplete.")
        if settings.app_env.casefold() == "production" and not self._r2_configured:
            raise StorageConfigurationError("R2 storage must be configured in production.")

    def _validate(self, area: str, storage_key: str) -> None:
        if area not in self._AREAS or not self._KEY_RE.fullmatch(storage_key):
            raise HTTPException(status_code=404, detail="Document file is unavailable")

    def _local_path(self, area: str, storage_key: str) -> Path:
        self._validate(area, storage_key)
        root = self._LOCAL_ROOTS[area]().resolve()
        path = (root / storage_key).resolve()
        if path.parent != root:
            raise HTTPException(status_code=404, detail="Document file is unavailable")
        return path

    def _client(self):
        self._ensure_configuration()
        if not self._r2_configured:
            return None
        if self._client_instance is None:
            import boto3
            from botocore.config import Config

            access_key, secret_key, endpoint, _ = self._r2_values
            self._client_instance = boto3.client(
                "s3",
                endpoint_url=endpoint,
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                region_name="auto",
                config=Config(
                    signature_version="s3v4",
                    retries={"max_attempts": 4, "mode": "standard"},
                ),
            )
        return self._client_instance

    def _object_key(self, area: str, storage_key: str) -> str:
        self._validate(area, storage_key)
        return f"{self._AREAS[area]}/{storage_key}"

    def save_bytes(self, area: str, storage_key: str, content: bytes, content_type: str) -> None:
        client = self._client()
        if client is not None:
            client.put_object(
                Bucket=settings.r2_bucket_name,
                Key=self._object_key(area, storage_key),
                Body=io.BytesIO(content),
                ContentLength=len(content),
                ContentType=content_type,
                Metadata={"storage-area": area},
            )
            return
        path = self._local_path(area, storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def verify_bucket(self) -> None:
        client = self._client()
        if client is None:
            raise StorageConfigurationError("R2 credentials are required for the corpus import.")
        try:
            client.head_bucket(Bucket=settings.r2_bucket_name)
        except Exception:
            raise StorageConfigurationError("The configured R2 bucket could not be verified.") from None

    def save_file(self, area: str, storage_key: str, source: Path, content_type: str) -> None:
        """Upload a local file using boto3's multipart transfer support."""
        client = self._client()
        if client is not None:
            from boto3.s3.transfer import TransferConfig

            client.upload_file(
                str(source),
                settings.r2_bucket_name,
                self._object_key(area, storage_key),
                ExtraArgs={"ContentType": content_type, "Metadata": {"storage-area": area}},
                Config=TransferConfig(
                    multipart_threshold=8 * 1024 * 1024,
                    multipart_chunksize=8 * 1024 * 1024,
                    max_concurrency=4,
                    use_threads=True,
                ),
            )
            return
        path = self._local_path(area, storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as origin, path.open("wb") as destination:
            shutil.copyfileobj(origin, destination, length=1024 * 1024)

    def save_stream(self, area: str, storage_key: str, source: BinaryIO, content_type: str) -> None:
        client = self._client()
        if client is not None:
            source.seek(0)
            from boto3.s3.transfer import TransferConfig

            client.upload_fileobj(
                source,
                settings.r2_bucket_name,
                self._object_key(area, storage_key),
                ExtraArgs={"ContentType": content_type, "Metadata": {"storage-area": area}},
                Config=TransferConfig(multipart_threshold=8 * 1024 * 1024, multipart_chunksize=8 * 1024 * 1024, max_concurrency=4, use_threads=True),
            )
            source.seek(0)
            return
        path = self._local_path(area, storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        source.seek(0)
        with path.open("wb") as destination:
            while chunk := source.read(1024 * 1024):
                destination.write(chunk)
        source.seek(0)

    def _open_local(self, area: str, storage_key: str) -> BinaryIO:
        path = self._local_path(area, storage_key)
        try:
            return path.open("rb")
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="Document file is unavailable") from None

    def open_stream(self, area: str, storage_key: str) -> BinaryIO:
        client = self._client()
        if client is None:
            return self._open_local(area, storage_key)
        object_key = self._object_key(area, storage_key)
        try:
            response = client.get_object(Bucket=settings.r2_bucket_name, Key=object_key)
            return response["Body"]
        except Exception as exc:
            # Legacy uploads may still be on the old Render disk. A missing R2
            # object can fall back to that disk; other R2 failures must surface.
            if self._is_missing_object(exc):
                return self._open_local(area, storage_key)
            raise StorageConfigurationError("The private document could not be read from R2.") from None

    def read_bytes(self, area: str, storage_key: str) -> bytes:
        stream = self.open_stream(area, storage_key)
        try:
            return stream.read()
        finally:
            stream.close()

    def exists(self, area: str, storage_key: str) -> bool:
        client = self._client()
        if client is not None:
            try:
                client.head_object(Bucket=settings.r2_bucket_name, Key=self._object_key(area, storage_key))
                return True
            except Exception as exc:
                if not self._is_missing_object(exc):
                    raise StorageConfigurationError("R2 availability could not be checked.") from None
        return self._local_path(area, storage_key).is_file()

    def delete(self, area: str, storage_key: str) -> None:
        client = self._client()
        if client is not None:
            try:
                client.delete_object(Bucket=settings.r2_bucket_name, Key=self._object_key(area, storage_key))
            except Exception:
                raise StorageConfigurationError("The private document could not be removed from R2.") from None
        self._local_path(area, storage_key).unlink(missing_ok=True)

    @staticmethod
    def _is_missing_object(exc: Exception) -> bool:
        response = getattr(exc, "response", {})
        error = response.get("Error", {}) if isinstance(response, dict) else {}
        return error.get("Code") in {"404", "NoSuchKey", "NotFound"}

    @staticmethod
    def _chunks(stream: BinaryIO, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        try:
            while True:
                chunk = stream.read(chunk_size)
                if not chunk:
                    break
                yield chunk
        finally:
            stream.close()

    async def response(
        self,
        area: str,
        storage_key: str,
        *,
        content_type: str,
        filename: str | None = None,
        inline: bool = False,
        headers: dict[str, str] | None = None,
    ) -> StreamingResponse:
        from starlette.concurrency import run_in_threadpool

        stream = await run_in_threadpool(self.open_stream, area, storage_key)
        response_headers = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"}
        if headers:
            response_headers.update(headers)
        if filename:
            disposition = "inline" if inline else "attachment"
            response_headers["Content-Disposition"] = f"{disposition}; filename*=UTF-8''{quote(filename)}"
        return StreamingResponse(self._chunks(stream), media_type=content_type, headers=response_headers)


document_storage = PrivateObjectStorage()
