"""Add unified append-only audit history and carry forward existing events.

Revision ID: 0021_global_audit_logs
Revises: 0020_structured_legal_opinions
"""
from alembic import op
import sqlalchemy as sa

revision = "0021_global_audit_logs"
down_revision = "0020_structured_legal_opinions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_name", sa.String(200), nullable=False),
        sa.Column("action_type", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(40), nullable=False),
        sa.Column("entity_id", sa.String(80), nullable=True),
        sa.Column("entity_reference", sa.String(500), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"])
    op.create_index("ix_audit_logs_action_timestamp", "audit_logs", ["action_type", "timestamp"])
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity_type", "entity_id"])
    # Preserve and expose prior activity histories without altering their source tables.
    op.execute(sa.text("""
        INSERT INTO audit_logs (id, timestamp, actor_id, actor_name, action_type, entity_type, entity_id, entity_reference, details)
        SELECT gen_random_uuid(), c.created_at, c.actor_id, COALESCE(u.full_name, 'Unknown user'), c.event_type, 'Case', c.case_id::text, cs.reference, c.details
        FROM case_activities c LEFT JOIN users u ON u.id = c.actor_id LEFT JOIN cases cs ON cs.id = c.case_id
    """))
    op.execute(sa.text("""
        INSERT INTO audit_logs (id, timestamp, actor_id, actor_name, action_type, entity_type, entity_id, entity_reference, details)
        SELECT gen_random_uuid(), a.created_at, a.actor_id, COALESCE(u.full_name, 'Unknown user'), a.event_type, 'User', a.target_user_id::text, COALESCE(target.email, a.details->>'email'),
               CASE WHEN a.reason IS NULL THEN a.details::jsonb ELSE a.details::jsonb || jsonb_build_object('reason', a.reason) END
        FROM admin_audit_events a LEFT JOIN users u ON u.id = a.actor_id LEFT JOIN users target ON target.id = a.target_user_id
    """))
    op.execute(sa.text("""
        INSERT INTO audit_logs (id, timestamp, actor_id, actor_name, action_type, entity_type, entity_id, entity_reference, details)
        SELECT gen_random_uuid(), l.created_at, l.actor_id, COALESCE(u.full_name, 'Unknown user'), l.action, INITCAP(l.record_type), l.record_id::text,
               COALESCE(d.title, art.article_number), l.details
        FROM legal_library_audit_events l LEFT JOIN users u ON u.id = l.actor_id
        LEFT JOIN legal_library_documents d ON l.record_type = 'DOCUMENT' AND d.id = l.record_id
        LEFT JOIN legal_library_articles art ON l.record_type = 'ARTICLE' AND art.id = l.record_id
    """))
    # Prevent accidental alteration/removal at the database layer.
    op.execute(sa.text("""
        CREATE FUNCTION prevent_audit_log_mutation() RETURNS trigger AS $$
        BEGIN RAISE EXCEPTION 'audit_logs is append-only'; END;
        $$ LANGUAGE plpgsql
    """))
    op.execute(sa.text("CREATE TRIGGER audit_logs_append_only BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation()"))


def downgrade() -> None:
    op.execute(sa.text("DROP TRIGGER IF EXISTS audit_logs_append_only ON audit_logs"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS prevent_audit_log_mutation()"))
    op.drop_index("ix_audit_logs_entity", table_name="audit_logs")
    op.drop_index("ix_audit_logs_action_timestamp", table_name="audit_logs")
    op.drop_index("ix_audit_logs_timestamp", table_name="audit_logs")
    op.drop_table("audit_logs")
