"""
Celery 应用配置
"""

from celery import Celery
from app.config import settings

# 创建 Celery 应用
celery_app = Celery(
    "openclaw",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.tasks.chat_task",
        "app.tasks.file_task",
    ]
)

# Celery 配置
celery_app.conf.update(
    # 任务序列化
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    
    # 时区
    timezone="Asia/Shanghai",
    enable_utc=True,
    
    # 任务结果配置
    result_expires=3600,  # 结果保存 1 小时
    
    # 任务执行配置
    task_soft_time_limit=300,   # 软超时 5 分钟
    task_time_limit=600,        # 硬超时 10 分钟
    
    # 任务重试配置
    task_acks_late=True,        # 任务完成后才确认
    task_reject_on_worker_lost=True,
    
    # Worker 配置
    worker_prefetch_multiplier=1,  # 每次只预取一个任务
    worker_concurrency=4,          # 并发数
    
    # 任务路由（可选）
    task_routes={
        "app.tasks.chat_task.*": {"queue": "chat"},
        "app.tasks.file_task.*": {"queue": "file"},
    },
    
    # 定时任务（可选）
    beat_schedule={
        # 示例：每天清理过期文件
        # "cleanup-expired-files": {
        #     "task": "app.tasks.file_task.cleanup_expired_files",
        #     "schedule": crontab(hour=3, minute=0),
        # },
    },
)

# 任务基类配置
celery_app.conf.task_default_queue = "default"


if __name__ == "__main__":
    celery_app.start()
