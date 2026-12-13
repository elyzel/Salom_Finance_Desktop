"""Add stable, per-user idempotency keys for imported statement rows."""

from alembic import op
import sqlalchemy as sa


revision = "0003_statement_imports"
down_revision = "0002_theme_preference"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("ledger_entries", sa.Column("import_key", sa.String(length=80), nullable=True))
    op.create_index(
        "ux_entry_user_import_key",
        "ledger_entries",
        ["user_id", "import_key"],
        unique=True,
        sqlite_where=sa.text("import_key IS NOT NULL"),
        postgresql_where=sa.text("import_key IS NOT NULL"),
    )


def downgrade():
    op.drop_index("ux_entry_user_import_key", table_name="ledger_entries")
    op.drop_column("ledger_entries", "import_key")
