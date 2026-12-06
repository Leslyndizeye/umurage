"""Copy demo cases from a Neon source branch into the configured target database.

The source connection string is requested with hidden input. The target is
DATABASE_URL from backend/.env and must be the Neon production branch.
Run once with --dry-run, inspect the report, then use --apply explicitly.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import sys
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import MetaData, select, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import normalize_asyncpg_url, settings


CASE_CHILDREN = (
    "case_parties",
    "case_attachments",
    "case_document_links",
    "case_correspondence",
    "case_activities",
    "legal_opinion_versions",
    "case_reviews",
    "case_legal_sources",
    "case_related_links",
)


def async_url(value: str) -> str:
    normalized = normalize_asyncpg_url(value.strip())
    if not normalized or not normalized.startswith("postgresql+asyncpg://"):
        raise ValueError("Expected a PostgreSQL connection URL.")
    return normalized


def safe_host(value: str) -> str:
    parsed = urlsplit(value)
    return parsed.hostname or "unknown host"


async def reflect(engine) -> MetaData:
    metadata = MetaData()
    async with engine.connect() as connection:
        await connection.run_sync(metadata.reflect)
    return metadata


async def rows_for_cases(connection, table, case_ids: set[Any], *, related=False):
    if table.name == "cases":
        condition = table.c.id.in_(case_ids)
    elif related:
        condition = table.c.case_id.in_(case_ids) | table.c.related_case_id.in_(case_ids)
    else:
        condition = table.c.case_id.in_(case_ids)
    result = await connection.execute(select(table).where(condition))
    return [dict(row) for row in result.mappings().all()]


async def run(args) -> int:
    source_value = args.source_url or getpass.getpass(
        "Paste the Neon DEV branch direct connection URL (input is hidden): "
    )
    if not source_value.strip():
        print("No source URL supplied.", file=sys.stderr)
        return 2
    target_value = settings.database_url_unpooled or settings.database_url
    project_config = Path(__file__).resolve().parents[2] / ".neon"
    if not project_config.exists() or json.loads(project_config.read_text(encoding="utf-8")).get("branch") != "production":
        raise RuntimeError("The local Neon project is not explicitly linked to the production branch; refusing to continue.")
    source_url, target_url = async_url(source_value), async_url(target_value)
    source_engine = create_async_engine(source_url, pool_pre_ping=True, connect_args={"timeout": 15})
    target_engine = create_async_engine(target_url, pool_pre_ping=True, connect_args={"timeout": 15})
    try:
        source_meta, target_meta = await asyncio.gather(reflect(source_engine), reflect(target_engine))
        required = {"cases", "users", "departments", "audit_logs", *CASE_CHILDREN}
        missing_source = required - set(source_meta.tables)
        missing_target = required - set(target_meta.tables)
        if missing_source or missing_target:
            raise RuntimeError(f"Schema mismatch; source missing {sorted(missing_source)}, target missing {sorted(missing_target)}")

        async with source_engine.connect() as source, target_engine.connect() as target:
            source_branch = (await source.execute(text("select current_database(), current_schema()"))).one()
            target_branch = (await target.execute(text("select current_database(), current_schema()"))).one()
            if safe_host(source_url) == safe_host(target_url):
                raise RuntimeError("Source and target resolve to the same host; refusing to copy.")
            if args.confirm_production is False and args.apply:
                raise RuntimeError("Apply requires --confirm-production.")

            source_cases = source_meta.tables["cases"]
            target_cases = target_meta.tables["cases"]
            source_case_rows = (await source.execute(select(source_cases).order_by(source_cases.c.reference))).mappings().all()
            target_case_count = await target.scalar(select(text("count(*)")).select_from(target_cases))
            if not source_case_rows:
                print("No source cases found; nothing to migrate.")
                return 0
            if len(source_case_rows) != 3:
                raise RuntimeError(f"Expected the 3 presentation cases, found {len(source_case_rows)}. Confirm the source branch before proceeding.")
            if target_case_count:
                raise RuntimeError(f"Target already has {target_case_count} case(s); refusing to merge or overwrite.")

            case_ids = {row["id"] for row in source_case_rows}
            copies: dict[str, list[dict[str, Any]]] = {"cases": [dict(r) for r in source_case_rows]}
            for table_name in CASE_CHILDREN:
                table = source_meta.tables[table_name]
                copies[table_name] = await rows_for_cases(
                    source, table, case_ids, related=table_name == "case_related_links"
                )
            external_related = {
                row["related_case_id"] for row in copies["case_related_links"]
                if row["related_case_id"] not in case_ids
            }
            if external_related:
                raise RuntimeError("A demo case links to a case outside the selected source set; refusing an incomplete copy.")

            source_users = source_meta.tables["users"]
            target_users = target_meta.tables["users"]
            all_user_ids = {
                value for table_name, rows in copies.items() for row in rows
                for column in source_meta.tables[table_name].columns
                if column.foreign_keys and any(fk.target_fullname == "users.id" for fk in column.foreign_keys)
                for value in [row.get(column.name)] if value is not None
            }
            user_rows = (await source.execute(select(source_users).where(source_users.c.id.in_(all_user_ids)))).mappings().all()
            emails = {str(row["email"]).strip().lower() for row in user_rows}
            target_user_rows = (await target.execute(select(target_users).where(target_users.c.email.in_(emails)))).mappings().all()
            user_by_email = {str(row["email"]).strip().lower(): row["id"] for row in target_user_rows}
            user_map = {}
            missing_emails = []
            for row in user_rows:
                email = str(row["email"]).strip().lower()
                if email not in user_by_email:
                    missing_emails.append(email)
                else:
                    user_map[row["id"]] = user_by_email[email]
            if missing_emails:
                raise RuntimeError(f"Production is missing case user(s) by email: {', '.join(missing_emails)}. Users are not copied by this script.")

            departments_table = source_meta.tables["departments"]
            target_departments = target_meta.tables["departments"]
            dept_ids = {
                row.get(column.name) for table_name, rows in copies.items()
                for column in source_meta.tables[table_name].columns
                if column.foreign_keys and any(fk.target_fullname == "departments.id" for fk in column.foreign_keys)
                for row in rows if row.get(column.name) is not None
            }
            dept_rows = (await source.execute(select(departments_table).where(departments_table.c.id.in_(dept_ids)))).mappings().all()
            target_dept_rows = (await target.execute(select(target_departments))).mappings().all()
            by_code = {r["code"]: r["id"] for r in target_dept_rows if r.get("code")}
            by_name = {r["name"].strip().casefold(): r["id"] for r in target_dept_rows}
            dept_map = {}
            for row in dept_rows:
                mapped = by_code.get(row.get("code")) if row.get("code") else None
                mapped = mapped or by_name.get(row["name"].strip().casefold())
                if mapped is None:
                    raise RuntimeError(f"Production is missing department '{row['name']}' (code {row.get('code')}); departments are not copied.")
                dept_map[row["id"]] = mapped

            # IDs from the legal corpus are retained only when the exact target row exists.
            library_map = {}
            for table_name, rows in copies.items():
                for column in source_meta.tables[table_name].columns:
                    for fk in column.foreign_keys:
                        if fk.target_fullname not in {"legal_library_documents.id", "legal_library_articles.id"}:
                            continue
                        for row in rows:
                            value = row.get(column.name)
                            if value is None:
                                continue
                            target_table = target_meta.tables[fk.column.table.fullname]
                            exists = await target.scalar(select(target_table.c.id).where(target_table.c.id == value).limit(1))
                            if not exists:
                                raise RuntimeError(f"Case references a legal-library record ({value}) absent from Production; refusing to break that link.")

            # Verify column compatibility up front to avoid partial migrations.
            for table_name, rows in copies.items():
                source_cols = set(source_meta.tables[table_name].columns.keys())
                target_cols = set(target_meta.tables[table_name].columns.keys())
                if source_cols != target_cols:
                    raise RuntimeError(f"Schema differs for {table_name}; source-only={sorted(source_cols-target_cols)}, target-only={sorted(target_cols-source_cols)}")

            counts = {name: len(rows) for name, rows in copies.items()}
            print(f"Source database/schema: {source_branch[0]}/{source_branch[1]} at {safe_host(source_url)}")
            print(f"Target database/schema: {target_branch[0]}/{target_branch[1]} at {safe_host(target_url)}")
            print(f"Cases: {len(source_case_rows)}; related rows: {sum(counts.values())-len(source_case_rows)}")
            print("Related row counts: " + ", ".join(f"{name}={count}" for name, count in counts.items() if name != "cases"))
            if not args.apply:
                print("DRY RUN only. No Production rows were changed.")
                return 0
            async with target_engine.begin() as tx:
                # Re-check inside the write transaction to guard against a concurrent import.
                existing = await tx.scalar(select(text("count(*)")).select_from(target_cases))
                if existing:
                    raise RuntimeError("Production now contains cases; stopped before inserting.")
                id_map = {case_id: case_id for case_id in case_ids}
                ordered = ["cases", "case_parties", "case_attachments", "case_document_links", "case_activities", "legal_opinion_versions", "case_correspondence", "case_reviews", "case_legal_sources", "case_related_links"]
                deferred_case_links = []
                for table_name in ordered:
                    target_table = target_meta.tables[table_name]
                    payloads = []
                    for original in copies[table_name]:
                        row = dict(original)
                        if table_name == "cases" and row.get("continuation_of_case_id") is not None:
                            deferred_case_links.append((row["id"], row["continuation_of_case_id"]))
                            row["continuation_of_case_id"] = None
                        for column in source_meta.tables[table_name].columns:
                            if column.name not in row or row[column.name] is None:
                                continue
                            if any(fk.target_fullname == "users.id" for fk in column.foreign_keys):
                                row[column.name] = user_map[row[column.name]]
                            elif any(fk.target_fullname == "departments.id" for fk in column.foreign_keys):
                                row[column.name] = dept_map[row[column.name]]
                        payloads.append(row)
                    if payloads:
                        await tx.execute(target_table.insert(), payloads)
                for case_id, continuation_id in deferred_case_links:
                    await tx.execute(target_cases.update().where(target_cases.c.id == case_id).values(continuation_of_case_id=continuation_id))

                audit = target_meta.tables["audit_logs"]
                for case_row in source_case_rows:
                    actor_id = user_map.get(case_row.get("registrar_id"))
                    actor = next((r["full_name"] for r in user_rows if r["id"] == case_row.get("registrar_id")), "Case migration")
                    await tx.execute(audit.insert().values(
                        id=uuid.uuid4(),
                        actor_id=actor_id,
                        actor_name=actor,
                        action_type="CASE_IMPORTED",
                        entity_type="Case",
                        entity_id=str(case_row["id"]),
                        entity_reference=case_row.get("reference"),
                        details={"source_branch": "umurage-dev-demo", "migration": "demo cases for presentation"},
                    ))
            print(f"APPLIED. Inserted {len(source_case_rows)} case(s) and {sum(counts.values())-len(source_case_rows)} associated record(s), with audit entries.")
            return 0
    finally:
        await source_engine.dispose()
        await target_engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Inspect source and target; change nothing (default recommendation).")
    mode.add_argument("--apply", action="store_true", help="Copy demo cases into the configured Production database.")
    parser.add_argument("--source-url", help=argparse.SUPPRESS)
    parser.add_argument("--confirm-production", action="store_true", help="Required with --apply.")
    args = parser.parse_args()
    if args.apply and not args.confirm_production:
        parser.error("--apply requires --confirm-production")
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
