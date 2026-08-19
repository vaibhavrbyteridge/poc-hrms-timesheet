"""Add KPI tables

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-08-19

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c3d4e5f6a7b8'
down_revision = 'b2c3d4e5f6a7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create kpi_quarters table
    op.create_table(
        'kpi_quarters',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('year', sa.Integer, nullable=False),
        sa.Column('quarter', sa.Integer, nullable=False),
        sa.Column('start_date', sa.Date, nullable=False),
        sa.Column('end_date', sa.Date, nullable=False),
        sa.Column('mandatory_count', sa.Integer, default=0, nullable=False),
        sa.Column('is_active', sa.Boolean, default=True, nullable=False),
        sa.Column('created_by', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime),
    )

    # Create kpi_definitions table
    op.create_table(
        'kpi_definitions',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('quarter_id', sa.String(36), sa.ForeignKey('kpi_quarters.id'), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('is_mandatory', sa.Boolean, default=False, nullable=False),
        sa.Column('order_index', sa.Integer, default=0, nullable=False),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime),
    )
    op.create_index('ix_kpi_definitions_quarter_id', 'kpi_definitions', ['quarter_id'])

    # Create kpi_completions table
    op.create_table(
        'kpi_completions',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('kpi_id', sa.String(36), sa.ForeignKey('kpi_definitions.id'), nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('is_completed', sa.Boolean, default=False, nullable=False),
        sa.Column('completion_note', sa.Text, nullable=True),
        sa.Column('completed_at', sa.DateTime, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime),
    )
    op.create_index('ix_kpi_completions_kpi_id', 'kpi_completions', ['kpi_id'])
    op.create_index('ix_kpi_completions_user_id', 'kpi_completions', ['user_id'])


def downgrade() -> None:
    op.drop_table('kpi_completions')
    op.drop_table('kpi_definitions')
    op.drop_table('kpi_quarters')
