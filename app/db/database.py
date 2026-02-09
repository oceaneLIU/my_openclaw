"""
数据库连接和会话管理
"""

import logging
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, BigInteger, SmallInteger
from sqlalchemy.sql import func

from app.config import settings

logger = logging.getLogger(__name__)

# 创建异步引擎
engine = create_async_engine(
    settings.async_mysql_url,
    echo=settings.debug,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20
)

# 创建异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# 声明式基类
Base = declarative_base()


# ============ ORM 模型 ============

class UserModel(Base):
    """用户表"""
    __tablename__ = "users"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    openid = Column(String(64), unique=True, nullable=False, index=True)
    unionid = Column(String(64), nullable=True)
    nickname = Column(String(128), nullable=True)
    avatar_url = Column(String(512), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    last_active_at = Column(DateTime, server_default=func.now())
    status = Column(SmallInteger, default=1)


class TaskModel(Base):
    """任务表"""
    __tablename__ = "tasks"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    task_id = Column(String(64), unique=True, nullable=False, index=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    task_type = Column(String(32), nullable=False)
    status = Column(String(16), default="pending", index=True)
    input_data = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    llm_provider = Column(String(32), nullable=True)
    llm_model = Column(String(64), nullable=True)
    tokens_used = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now(), index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class MessageModel(Base):
    """消息表"""
    __tablename__ = "messages"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    msg_id = Column(String(64), unique=True, nullable=False, index=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    msg_type = Column(String(16), nullable=False)
    content = Column(Text, nullable=True)
    media_id = Column(String(128), nullable=True)
    direction = Column(SmallInteger, default=1)
    task_id = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), index=True)


class FileModel(Base):
    """文件表"""
    __tablename__ = "files"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    file_id = Column(String(64), unique=True, nullable=False, index=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    task_id = Column(BigInteger, nullable=True, index=True)
    original_name = Column(String(256), nullable=False)
    file_type = Column(String(32), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    oss_key = Column(String(512), nullable=False)
    oss_url = Column(String(1024), nullable=True)
    status = Column(SmallInteger, default=1)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class UserSettingsModel(Base):
    """用户设置表"""
    __tablename__ = "user_settings"
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, unique=True, nullable=False)
    preferred_llm = Column(String(32), default="minimax")
    language = Column(String(8), default="zh-CN")
    daily_quota = Column(Integer, default=100)
    quota_used_today = Column(Integer, default=0)
    quota_reset_at = Column(DateTime, nullable=True)
    settings = Column(JSON, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ============ 数据库操作 ============

async def init_db():
    """初始化数据库"""
    try:
        # 在生产环境中，通常使用 Alembic 进行数据库迁移
        # 这里为了简化，直接创建表
        async with engine.begin() as conn:
            # 创建所有表（如果不存在）
            # await conn.run_sync(Base.metadata.create_all)
            pass
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """获取数据库会话"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ============ CRUD 操作 ============

class UserCRUD:
    """用户 CRUD 操作"""
    
    @staticmethod
    async def get_by_openid(db: AsyncSession, openid: str) -> UserModel:
        """根据 openid 获取用户"""
        from sqlalchemy import select
        result = await db.execute(
            select(UserModel).where(UserModel.openid == openid)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(db: AsyncSession, openid: str, **kwargs) -> UserModel:
        """创建用户"""
        user = UserModel(openid=openid, **kwargs)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user
    
    @staticmethod
    async def get_or_create(db: AsyncSession, openid: str, **kwargs) -> UserModel:
        """获取或创建用户"""
        user = await UserCRUD.get_by_openid(db, openid)
        if not user:
            user = await UserCRUD.create(db, openid, **kwargs)
        return user
    
    @staticmethod
    async def update_last_active(db: AsyncSession, user_id: int):
        """更新最后活跃时间"""
        from sqlalchemy import update
        await db.execute(
            update(UserModel)
            .where(UserModel.id == user_id)
            .values(last_active_at=func.now())
        )
        await db.commit()


class TaskCRUD:
    """任务 CRUD 操作"""
    
    @staticmethod
    async def create(
        db: AsyncSession,
        task_id: str,
        user_id: int,
        task_type: str,
        input_data: dict = None
    ) -> TaskModel:
        """创建任务"""
        task = TaskModel(
            task_id=task_id,
            user_id=user_id,
            task_type=task_type,
            input_data=input_data
        )
        db.add(task)
        await db.commit()
        await db.refresh(task)
        return task
    
    @staticmethod
    async def get_by_task_id(db: AsyncSession, task_id: str) -> TaskModel:
        """根据 task_id 获取任务"""
        from sqlalchemy import select
        result = await db.execute(
            select(TaskModel).where(TaskModel.task_id == task_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def update_status(
        db: AsyncSession,
        task_id: str,
        status: str,
        output_data: dict = None,
        error_message: str = None
    ):
        """更新任务状态"""
        from sqlalchemy import update
        values = {"status": status}
        
        if status == "processing":
            values["started_at"] = func.now()
        elif status in ("completed", "failed"):
            values["completed_at"] = func.now()
        
        if output_data:
            values["output_data"] = output_data
        if error_message:
            values["error_message"] = error_message
        
        await db.execute(
            update(TaskModel)
            .where(TaskModel.task_id == task_id)
            .values(**values)
        )
        await db.commit()
