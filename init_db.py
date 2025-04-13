from sqlalchemy import create_engine
from models import Base

# 数据库连接配置
DATABASE_URL = "sqlite:///nga.db"  # 使用SQLite数据库

# 创建数据库引擎
engine = create_engine(DATABASE_URL)

# 创建所有表
def init_db():
    Base.metadata.create_all(engine)
    print("数据库表创建成功")

if __name__ == "__main__":
    init_db()
