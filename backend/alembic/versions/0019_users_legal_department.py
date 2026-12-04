"""Assign existing accounts to the UMURAGE home department.

Revision ID: 0019_users_legal_department
Revises: 0018_legal_article_descriptions
"""
from alembic import op
import sqlalchemy as sa


revision = "0019_users_legal_department"
down_revision = "0018_legal_article_descriptions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    departments = sa.table(
        "departments",
        sa.column("id", sa.Uuid()),
        sa.column("code", sa.String()),
        sa.column("unit_type", sa.String()),
        sa.column("is_active", sa.Boolean()),
    )
    users = sa.table(
        "users",
        sa.column("id", sa.Uuid()),
        sa.column("department_id", sa.Uuid()),
    )
    legal_department_id = connection.execute(
        sa.select(departments.c.id).where(
            departments.c.code == "LEGAL",
            departments.c.unit_type == "DEPARTMENT",
            departments.c.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if legal_department_id is None:
        raise RuntimeError("The active Legal Services and Board Affairs Department (code LEGAL) must exist before upgrading")

    backup = op.create_table(
        "_user_departments_before_0019",
        sa.Column("user_id", sa.Uuid(), primary_key=True),
        sa.Column("department_id", sa.Uuid(), nullable=True),
    )
    connection.execute(
        backup.insert().from_select(
            ["user_id", "department_id"],
            sa.select(users.c.id, users.c.department_id),
        )
    )
    connection.execute(users.update().values(department_id=legal_department_id))


def downgrade() -> None:
    connection = op.get_bind()
    users = sa.table(
        "users",
        sa.column("id", sa.Uuid()),
        sa.column("department_id", sa.Uuid()),
    )
    backup = sa.table(
        "_user_departments_before_0019",
        sa.column("user_id", sa.Uuid()),
        sa.column("department_id", sa.Uuid()),
    )
    connection.execute(
        users.update()
        .where(users.c.id.in_(sa.select(backup.c.user_id)))
        .values(
            department_id=sa.select(backup.c.department_id)
            .where(backup.c.user_id == users.c.id)
            .scalar_subquery()
        )
    )
    op.drop_table("_user_departments_before_0019")
