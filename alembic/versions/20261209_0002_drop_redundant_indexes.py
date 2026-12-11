"""Drop redundant lookup indexes already covered by other indexes."""

from alembic import op

revision = "20261209_0002"
down_revision = "20261209_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_accounts_email", table_name="accounts")
    op.drop_index("ix_group_invitations_email", table_name="group_invitations")


def downgrade() -> None:
    op.create_index("ix_group_invitations_email", "group_invitations", ["email"])
    op.create_index("ix_accounts_email", "accounts", ["email"], unique=True)
