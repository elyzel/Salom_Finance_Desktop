"""Initial Salom Finance schema.

Revision ID: 0001_initial
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("users",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(512), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("email"))
    op.create_index("ix_users_email", "users", ["email"], unique=False)
    op.create_table("user_sessions",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False), sa.Column("csrf_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.UniqueConstraint("token_hash"))
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_expires_at", "user_sessions", ["expires_at"])
    op.create_table("login_attempts",
        sa.Column("key_hash", sa.String(64), primary_key=True), sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("accounts",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False), sa.Column("balance_cents", sa.Integer(), nullable=False),
        sa.Column("opening_balance_cents", sa.Integer(), nullable=False), sa.Column("archived", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.UniqueConstraint("user_id", "name"))
    op.create_index("ix_accounts_user_id", "accounts", ["user_id"])
    op.create_table("categories",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False), sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("color", sa.String(16), nullable=False), sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "name", "kind"))
    op.create_index("ix_categories_user_id", "categories", ["user_id"])
    op.create_table("ledger_entries",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.String(80)), sa.Column("kind", sa.String(20), nullable=False), sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False), sa.Column("description", sa.Text(), nullable=False),
        sa.Column("account_id", sa.Integer()), sa.Column("category_id", sa.Integer()), sa.Column("destination_account_id", sa.Integer()),
        sa.Column("scheduled", sa.Boolean(), nullable=False), sa.Column("installment_group", sa.String(80)),
        sa.Column("installment_number", sa.Integer()), sa.Column("installment_total", sa.Integer()), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount_cents >= 0"), sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["destination_account_id"], ["accounts.id"], ondelete="SET NULL"))
    op.create_index("ix_ledger_entries_user_id", "ledger_entries", ["user_id"])
    op.create_index("ix_entry_user_date", "ledger_entries", ["user_id", "entry_date"])
    op.create_table("goals",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.String(80)), sa.Column("name", sa.String(160), nullable=False), sa.Column("target_cents", sa.Integer(), nullable=False),
        sa.Column("saved_cents", sa.Integer(), nullable=False), sa.Column("emoji", sa.String(16), nullable=False), sa.Column("priority", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"))
    op.create_index("ix_goals_user_id", "goals", ["user_id"])
    op.create_table("goal_contributions",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("goal_id", sa.Integer(), nullable=False), sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=False), sa.Column("note", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["goal_id"], ["goals.id"], ondelete="CASCADE"))
    op.create_index("ix_goal_contributions_user_id", "goal_contributions", ["user_id"])
    op.create_index("ix_goal_contributions_goal_id", "goal_contributions", ["goal_id"])
    op.create_table("investments",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.String(80)), sa.Column("kind", sa.String(40), nullable=False), sa.Column("name", sa.String(120), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False), sa.Column("average_price_cents", sa.Integer(), nullable=False),
        sa.Column("balance_cents", sa.Integer(), nullable=False), sa.Column("target_cents", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"))
    op.create_index("ix_investments_user_id", "investments", ["user_id"])
    op.create_table("budget_plans",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("period", sa.String(7), nullable=False), sa.Column("name", sa.String(140), nullable=False),
        sa.Column("planned_cents", sa.Integer(), nullable=False), sa.Column("kind", sa.String(20), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.UniqueConstraint("user_id", "period", "name"))
    op.create_index("ix_budget_plans_user_id", "budget_plans", ["user_id"])
    op.create_table("budget_category_targets",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(140), nullable=False), sa.Column("percentage_bps", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.UniqueConstraint("user_id", "name"))
    op.create_index("ix_budget_category_targets_user_id", "budget_category_targets", ["user_id"])
    op.create_table("net_worth_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False), sa.Column("assets_cents", sa.Integer(), nullable=False),
        sa.Column("liabilities_cents", sa.Integer(), nullable=False), sa.Column("source", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.UniqueConstraint("user_id", "snapshot_date"))
    op.create_index("ix_net_worth_snapshots_user_id", "net_worth_snapshots", ["user_id"])
    op.create_table("import_batches",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("file_digest", sa.String(64), nullable=False), sa.Column("state", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"))
    op.create_index("ix_import_batches_user_id", "import_batches", ["user_id"])
    op.create_table("categorization_rules",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("phrase", sa.String(200), nullable=False), sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("transaction_kind", sa.String(20), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="CASCADE"))
    op.create_index("ix_categorization_rules_user_id", "categorization_rules", ["user_id"])
    op.create_table("migration_records",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("source_digest", sa.String(64), nullable=False), sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.UniqueConstraint("user_id", "source_digest"))
    op.create_index("ix_migration_records_user_id", "migration_records", ["user_id"])


def downgrade():
    for table in ("migration_records", "categorization_rules", "import_batches", "net_worth_snapshots", "budget_category_targets", "budget_plans", "investments", "goal_contributions", "goals", "ledger_entries", "categories", "accounts", "login_attempts", "user_sessions", "users"):
        op.drop_table(table)
