import hashlib
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.authentication.models import RefreshSession
from app.authentication.schemas import LoginRequest, TokenResponse
from app.authentication.service import AuthenticationService
from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.security.jwt import decode_refresh_token
from app.security.session import REFRESH_COOKIE_NAME, REFRESH_COOKIE_PATH
from app.security.rbac import COMMISSIONER_GENERAL
from app.cases.models import UserSignature
from app.audit.service import write_audit
from app.users.repository import UserRepository
from app.users.schemas import UserResponse
from app.storage import StorageConfigurationError, document_storage

router = APIRouter(prefix="/auth", tags=["authentication"])


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        secure=settings.app_env == "production",
        httponly=True,
        samesite="strict",
    )


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    user, access, refresh = await AuthenticationService(UserRepository(db)).login(data.email, data.password)
    del user
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        refresh,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="strict",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
    )
    return TokenResponse(access_token=access, expires_in=settings.access_token_expire_minutes * 60)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    token = request.cookies.get(REFRESH_COOKIE_NAME)
    payload = decode_refresh_token(token) if token else None
    if payload is None:
        rejected = JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": "Invalid or expired refresh token"})
        clear_refresh_cookie(rejected)
        return rejected
    try:
        access, refresh = await AuthenticationService(UserRepository(db)).refresh(payload)
    except HTTPException as error:
        if error.status_code == status.HTTP_401_UNAUTHORIZED:
            rejected = JSONResponse(status_code=error.status_code, content={"detail": error.detail})
            clear_refresh_cookie(rejected)
            return rejected
        raise
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        refresh,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="strict",
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
    )
    return TokenResponse(access_token=access, expires_in=settings.access_token_expire_minutes * 60)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    current_user.token_version += 1
    await db.execute(
        update(RefreshSession)
        .where(RefreshSession.user_id == current_user.id, RefreshSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    write_audit(db, actor=current_user, action_type="AUTH_LOGOUT", entity_type="User", entity_id=current_user.id, entity_reference=current_user.email)
    await db.commit()
    clear_refresh_cookie(response)


@router.get("/me", response_model=UserResponse)
async def me(current_user=Depends(get_current_user)):
    return current_user


def require_commissioner_general(user) -> None:
    if user.role != COMMISSIONER_GENERAL:
        raise HTTPException(status_code=403, detail="Only the Commissioner General can manage a saved signing signature.")


@router.get("/me/signature")
async def signature_status(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    require_commissioner_general(current_user)
    signature = await db.get(UserSignature, current_user.id)
    return {"configured": signature is not None, "version": signature.version if signature else None, "updated_at": signature.updated_at if signature else None, "content_type": signature.content_type if signature else None}


@router.get("/me/signature/image")
async def signature_image(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    require_commissioner_general(current_user)
    signature = await db.get(UserSignature, current_user.id)
    if signature is None:
        raise HTTPException(status_code=404, detail="No saved signature is configured.")
    from starlette.concurrency import run_in_threadpool
    if not await run_in_threadpool(document_storage.exists, "signature", signature.storage_key):
        raise HTTPException(status_code=404, detail="Saved signature is unavailable.")
    return await document_storage.response("signature", signature.storage_key, content_type=signature.content_type, inline=True, headers={"Content-Security-Policy": "default-src 'none'; img-src 'self' data:"})


@router.put("/me/signature")
async def save_signature(file: UploadFile = File(...), current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    require_commissioner_general(current_user)
    content = await file.read(512 * 1024 + 1)
    if not content or len(content) > 512 * 1024:
        raise HTTPException(status_code=413, detail="Signature image must be smaller than 512 KB.")
    if content.startswith(bytes([137]) + b"PNG" + bytes([13, 10, 26, 10])):
        content_type, extension = "image/png", "png"
        if len(content) < 24 or content[12:16] != b"IHDR":
            raise HTTPException(status_code=415, detail="Upload a valid PNG or JPEG signature image.")
        width, height = int.from_bytes(content[16:20], "big"), int.from_bytes(content[20:24], "big")
    elif content.startswith(bytes([255, 216, 255])):
        content_type, extension = "image/jpeg", "jpg"
        width, height = 0, 0
        i = 2
        while i + 9 < len(content):
            if content[i] != 0xFF:
                i += 1
                continue
            marker = content[i + 1]
            if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                height = int.from_bytes(content[i + 5:i + 7], "big")
                width = int.from_bytes(content[i + 7:i + 9], "big")
                break
            if marker in {0xD8, 0xD9}:
                i += 2
                continue
            segment_length = int.from_bytes(content[i + 2:i + 4], "big")
            if segment_length < 2:
                break
            i += 2 + segment_length
    else:
        raise HTTPException(status_code=415, detail="Upload a valid PNG or JPEG signature image.")
    if not width or not height or width > 5000 or height > 5000:
        raise HTTPException(status_code=422, detail="Signature image dimensions must be between 1 and 5,000 pixels.")

    previous = await db.get(UserSignature, current_user.id)
    previous_storage_key = previous.storage_key if previous is not None else None
    storage_key = f"{uuid.uuid4().hex}.{extension}"
    from starlette.concurrency import run_in_threadpool
    try:
        await run_in_threadpool(document_storage.save_bytes, "signature", storage_key, content, content_type)
    except StorageConfigurationError:
        raise HTTPException(status_code=503, detail="Signature storage is temporarily unavailable.") from None
    try:
        if previous is None:
            signature = UserSignature(user_id=current_user.id, storage_key=storage_key, content_type=content_type, sha256=hashlib.sha256(content).hexdigest(), version=1)
            db.add(signature)
        else:
            previous.storage_key = storage_key
            previous.content_type = content_type
            previous.sha256 = hashlib.sha256(content).hexdigest()
            previous.version += 1
            previous.updated_at = datetime.now(timezone.utc)
        write_audit(db, actor=current_user, action_type="SIGNATURE_SAVED" if previous is None else "SIGNATURE_REPLACED", entity_type="User", entity_id=current_user.id, entity_reference=current_user.email, details={"signature_version": 1 if previous is None else previous.version})
        await db.commit()
    except Exception:
        await db.rollback()
        await run_in_threadpool(document_storage.delete, "signature", storage_key)
        raise
    if previous_storage_key and previous_storage_key != storage_key:
        try:
            await run_in_threadpool(document_storage.delete, "signature", previous_storage_key)
        except StorageConfigurationError:
            # The database now points at the new valid signature. Leave the old
            # object orphaned for a later cleanup rather than breaking signing.
            pass
    return await signature_status(current_user, db)


@router.delete("/me/signature", status_code=status.HTTP_204_NO_CONTENT)
async def remove_signature(current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    require_commissioner_general(current_user)
    signature = await db.get(UserSignature, current_user.id)
    if signature is None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    await db.delete(signature)
    write_audit(db, actor=current_user, action_type="SIGNATURE_REMOVED", entity_type="User", entity_id=current_user.id, entity_reference=current_user.email, details={"signature_version": signature.version})
    await db.commit()
    from starlette.concurrency import run_in_threadpool
    await run_in_threadpool(document_storage.delete, "signature", signature.storage_key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
