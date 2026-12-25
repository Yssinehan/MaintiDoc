from alembic import op

revision = "0002_feedback"
down_revision = "0001_application"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """CREATE TABLE feedback (
               request_id uuid PRIMARY KEY REFERENCES requests,
               user_id text NOT NULL REFERENCES app_users,
               helpful boolean NOT NULL, comment text NOT NULL DEFAULT '',
               updated timestamptz NOT NULL DEFAULT now()
           )"""
    )


def downgrade() -> None:
    op.execute("DROP TABLE feedback")
