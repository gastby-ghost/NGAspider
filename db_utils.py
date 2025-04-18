# db_utils.py
"""数据库工具模块"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError
from models import Base

def create_db_session(db_url=None):
    """
    创建数据库会话
    
    参数:
        db_url (str): 数据库连接URL。如果为None，则使用默认配置
        
    返回:
        Session: SQLAlchemy会话对象
    """
    try:
        if not db_url:
            db_url = "sqlite:///nga.db"
            
        engine = create_engine(db_url)
        Base.metadata.bind = engine
        Session = sessionmaker(bind=engine)
        return Session()
    except SQLAlchemyError as e:
        print(f"数据库连接错误: {e}")
        return None

def save_to_db(session, model_type, obj):
    """
    保存对象到数据库
    
    参数:
        session: SQLAlchemy会话
        model_type (str): 模型类型('user', 'topic'或'reply')
        obj: 要保存的模型对象
        
    返回:
        bool: 是否保存成功
    """
    try:
        session.add(obj)
        session.commit()
        session.refresh(obj)  # 确保对象状态与数据库同步
        return True
    except SQLAlchemyError as e:
        session.rollback()
        print(f"保存{model_type}数据失败: {e}")
        return False
