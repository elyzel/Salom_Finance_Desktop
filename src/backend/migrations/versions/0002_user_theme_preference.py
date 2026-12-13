"""Store the per-user interface theme preference."""

from alembic import op
import sqlalchemy as sa


revision = "0002_theme_preference"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("theme_mode", sa.String(length=10), nullable=False),
        sa.CheckConstraint("theme_mode IN ('light', 'dark', 'system')", name="ck_user_preferences_theme_mode"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )
def downgrade():
    op.drop_table("user_preferences")
