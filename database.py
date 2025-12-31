from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from sqlalchemy import text

# 创建SQLAlchemy实例
db = SQLAlchemy()
migrate = Migrate()


def init_db(app):
    """
    初始化数据库连接

    Args:
        app: Flask应用实例
    """
    # 配置数据库
    db.init_app(app)
    migrate.init_app(app, db)

    # 创建所有表（如果不存在）
    with app.app_context():
        from models import User, Admin, Transaction, OperationLog
        db.create_all()
        print(f"✅ 数据库连接成功: {app.config['SQLALCHEMY_DATABASE_URI']}")

        # 检查表是否存在
        inspector = db.inspect(db.engine)
        tables = inspector.get_table_names()
        print(f"📊 数据库表: {', '.join(tables)}")


def get_db_session():
    """
    获取数据库会话

    Returns:
        SQLAlchemy会话对象
    """
    from flask import current_app
    return db.session


def close_db_session(exception=None):
    """
    关闭数据库会话（用于应用上下文）

    Args:
        exception: 异常信息
    """
    db.session.remove()


def execute_raw_sql(sql, params=None):
    """
    执行原始SQL查询（谨慎使用）

    Args:
        sql: SQL语句
        params: 参数列表

    Returns:
        查询结果
    """
    result = db.session.execute(sql, params or {})
    db.session.commit()
    return result


def get_connection_info():
    """
    获取数据库连接信息

    Returns:
        连接信息字典
    """
    from flask import current_app
    config = current_app.config

    # 隐藏密码（只显示前2位）
    safe_password = config['SQLALCHEMY_DATABASE_URI'].split(':')[2]
    safe_password = safe_password[:4] + '***' if len(safe_password) > 4 else '***'

    return {
        'host': config.get('DB_HOST'),
        'port': config.get('DB_PORT'),
        'database': config.get('DB_NAME'),
        'user': config.get('DB_USER'),
        'password': safe_password,
        'connection_string': config['SQLALCHEMY_DATABASE_URI'].replace(
            config['DB_PASSWORD'], '***'
        ) if config.get('DB_PASSWORD') else config['SQLALCHEMY_DATABASE_URI']
    }


def check_db_connection():
    """
    检查数据库连接状态

    Returns:
        (status, message): 连接状态和消息
    """
    try:
        # 尝试执行简单查询
        db.session.execute(text('SELECT 1'))
        return True, "✅ 数据库连接正常"
    except Exception as e:
        return False, f"❌ 数据库连接失败: {str(e)}"
