"""演示数据：表为空时写入初始用户，密码统一 123456。"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.modules.user.models import User

# (username, nickname, phone, role)
SEED_USERS = [
    ("admin", "超级管理员", "13800000001", "admin"),
    ("test", "测试工程师", "13800000002", "tester"),
    ("test1", "张三", "13800000003", "tester"),
    ("test2", "李四", "13800000004", "tester"),
    ("dev1", "王五", "13800000005", "dev"),
    ("viewer1", "赵六", "13800000006", "guest"),
    ("tester3", "钱七", "13800000007", "tester"),
]

DEFAULT_PASSWORD = "123456"


def seed_users(db: Session) -> None:
    """仅当用户表为空时写入种子数据，重复调用无副作用。"""
    if db.scalar(select(func.count()).select_from(User)):
        return

    password_hash = hash_password(DEFAULT_PASSWORD)
    db.add_all(
        [
            User(
                username=username,
                nickname=nickname,
                phone=phone,
                password_hash=password_hash,
                role=role,
                status="active",
            )
            for username, nickname, phone, role in SEED_USERS
        ]
    )
    db.commit()
