"""
项目优化配置
包括：缓存配置、性能优化、资源优化等
"""

from datetime import timedelta


class OptimizationConfig:
    """优化配置类"""

    # 缓存配置
    CACHE_TYPE = 'redis'  # redis, memcached, simple
    CACHE_REDIS_URL = 'redis://localhost:6379/0'
    CACHE_DEFAULT_TIMEOUT = 300  # 5分钟

    # 数据库连接池优化
    SQLALCHEMY_POOL_SIZE = 20
    SQLALCHEMY_MAX_OVERFLOW = 40
    SQLALCHEMY_POOL_RECYCLE = 3600  # 1小时
    SQLALCHEMY_POOL_PRE_PING = True

    # 会话配置
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'

    # 静态文件缓存
    STATIC_FILE_CACHE_MAX_AGE = 31536000  # 1年

    # 压缩配置
    COMPRESS_MIMETYPES = [
        'text/html',
        'text/css',
        'text/xml',
        'application/json',
        'application/javascript',
        'image/svg+xml'
    ]
    COMPRESS_LEVEL = 6
    COMPRESS_MIN_SIZE = 500

    # 性能监控
    ENABLE_PERFORMANCE_MONITOR = True
    SLOW_QUERY_THRESHOLD = 1.0  # 秒
    REQUEST_TIMEOUT = 30  # 秒

    # 日志配置
    LOG_LEVEL = 'INFO'
    LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    LOG_FILE = 'logs/application.log'
    LOG_MAX_SIZE = 10485760  # 10MB
    LOG_BACKUP_COUNT = 10

    # 安全优化
    MAX_LOGIN_ATTEMPTS = 5
    LOGIN_LOCKOUT_TIME = 300  # 5分钟
    PASSWORD_MIN_LENGTH = 8
    PASSWORD_HISTORY_SIZE = 5

    # 资源限制
    MAX_UPLOAD_SIZE = 16 * 1024 * 1024  # 16MB
    MAX_REQUEST_SIZE = 10 * 1024 * 1024  # 10MB
    RATE_LIMIT_DEFAULT = "100 per minute"

    # API限制
    API_RATE_LIMITS = {
        'auth': '10 per minute',
        'transfer': '30 per minute',
        'admin': '60 per minute'
    }