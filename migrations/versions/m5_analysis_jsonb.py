"""M5: Change analysis_run columns to JSONB

Revision ID: m5_analysis_jsonb
Revises: 
Create Date: 2026-06-11 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'm5_analysis_jsonb'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # Alter parameters to JSONB
    op.alter_column('analysis_runs', 'parameters',
               existing_type=sa.JSON(),
               type_=postgresql.JSONB(astext_type=sa.Text()),
               existing_nullable=False,
               existing_server_default=sa.text("'{}'::json"))
               
    # Alter result_summary to JSONB
    op.alter_column('analysis_runs', 'result_summary',
               existing_type=sa.JSON(),
               type_=postgresql.JSONB(astext_type=sa.Text()),
               existing_nullable=True)
               
    # Alter recommendations to JSONB
    op.alter_column('analysis_runs', 'recommendations',
               existing_type=sa.JSON(),
               type_=postgresql.JSONB(astext_type=sa.Text()),
               existing_nullable=True)

def downgrade():
    op.alter_column('analysis_runs', 'recommendations',
               existing_type=postgresql.JSONB(astext_type=sa.Text()),
               type_=sa.JSON(),
               existing_nullable=True)
               
    op.alter_column('analysis_runs', 'result_summary',
               existing_type=postgresql.JSONB(astext_type=sa.Text()),
               type_=sa.JSON(),
               existing_nullable=True)
               
    op.alter_column('analysis_runs', 'parameters',
               existing_type=postgresql.JSONB(astext_type=sa.Text()),
               type_=sa.JSON(),
               existing_nullable=False,
               existing_server_default=sa.text("'{}'::json"))
