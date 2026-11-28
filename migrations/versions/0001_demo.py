"""Versioned session-scoped modernization projects."""
from alembic import op
import sqlalchemy as sa

revision = "0001_demo"
down_revision = None


def upgrade():
    op.create_table("demo_sessions",
                    sa.Column("id", sa.String(64), primary_key=True),
                    sa.Column("expires", sa.BigInteger(), nullable=False),
                    sa.Column("remaining", sa.Integer(), nullable=False),
                    sa.CheckConstraint("remaining >= 0"))
    op.create_index("ix_demo_sessions_expires", "demo_sessions", ["expires"])
    op.create_table("projects",
                    sa.Column("id", sa.String(32), primary_key=True),
                    sa.Column("owner", sa.String(64), sa.ForeignKey("demo_sessions.id", ondelete="CASCADE"), nullable=False),
                    sa.Column("status", sa.String(40), nullable=False),
                    sa.Column("details", sa.JSON(), nullable=False))
    op.create_index("ix_projects_owner", "projects", ["owner"])


def downgrade():
    op.drop_table("projects")
    op.drop_table("demo_sessions")
