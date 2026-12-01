"""Create the initial AskMyDocs relational and vector schema."""

from alembic import op

from app import models  # noqa: F401
from app.db import Base

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create pgvector and all application tables."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    """Drop all application tables while leaving the shared extension installed."""
    Base.metadata.drop_all(bind=op.get_bind())
