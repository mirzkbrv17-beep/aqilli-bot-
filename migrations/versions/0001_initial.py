"""Initial migration

Revision ID: 0001
Revises: 
Create Date: 2024-01-01 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('users',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('username', sa.String(64), nullable=True),
        sa.Column('full_name', sa.String(128), nullable=True),
        sa.Column('balance', sa.Float(), nullable=False, server_default='0'),
        sa.Column('free_spins', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('total_spins', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_earned', sa.Float(), nullable=False, server_default='0'),
        sa.Column('referral_code', sa.String(32), unique=True, nullable=True),
        sa.Column('referred_by', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('is_admin', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('is_banned', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('last_active', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('tasks',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('title', sa.String(128), nullable=False),
        sa.Column('channel_link', sa.String(256), nullable=False),
        sa.Column('channel_id', sa.String(64), nullable=True),
        sa.Column('spins_reward', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('task_completions',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('user_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('task_id', sa.Integer(), sa.ForeignKey('tasks.id'), nullable=False),
        sa.Column('completed_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('spin_history',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('user_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('result', sa.Float(), nullable=False),
        sa.Column('spin_type', sa.String(16), nullable=False, server_default='free'),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('withdrawal_requests',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('user_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('amount', sa.Float(), nullable=False),
        sa.Column('card_number', sa.String(32), nullable=False),
        sa.Column('status', sa.String(16), nullable=False, server_default='pending'),
        sa.Column('admin_note', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('autopost_config',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('channel_id', sa.String(64), nullable=True),
        sa.Column('channel_username', sa.String(64), nullable=True),
        sa.Column('image_path', sa.String(256), nullable=True),
        sa.Column('is_enabled', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('schedule_slots', sa.String(256), nullable=False, server_default='08:00,10:00,12:00,15:00,18:00,21:00'),
        sa.Column('posts_per_slot', sa.Integer(), nullable=False, server_default='20'),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('autopost_history',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('channel_id', sa.String(64), nullable=False),
        sa.Column('slot_time', sa.String(8), nullable=False),
        sa.Column('posts_sent', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('bot_settings',
        sa.Column('key', sa.String(64), nullable=False),
        sa.Column('value', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('key')
    )


def downgrade() -> None:
    op.drop_table('bot_settings')
    op.drop_table('autopost_history')
    op.drop_table('autopost_config')
    op.drop_table('withdrawal_requests')
    op.drop_table('spin_history')
    op.drop_table('task_completions')
    op.drop_table('tasks')
    op.drop_table('users')
