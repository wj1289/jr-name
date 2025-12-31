"""
安全增强模块
包括：密码策略、登录限制、IP白名单等功能
"""

import re
import time
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, current_app
import ipaddress
from collections import defaultdict


class SecurityManager:
    """安全管理器"""

    def __init__(self, app=None):
        self.app = app
        self.failed_attempts = defaultdict(list)  # 存储失败登录尝试
        self.ip_whitelist = set()  # IP白名单
        self.password_history = defaultdict(list)  # 密码历史记录

        if app:
            self.init_app(app)

    def init_app(self, app):
        """初始化安全模块"""
        self.app = app

        # 加载配置
        self.max_login_attempts = app.config.get('MAX_LOGIN_ATTEMPTS', 5)
        self.login_lockout_time = app.config.get('LOGIN_LOCKOUT_TIME', 300)  # 5分钟
        self.password_min_length = app.config.get('PASSWORD_MIN_LENGTH', 8)
        self.password_history_size = app.config.get('PASSWORD_HISTORY_SIZE', 5)

        # 加载IP白名单
        whitelist = app.config.get('IP_WHITELIST', [])
        for ip in whitelist:
            self.ip_whitelist.add(ip)

    def record_failed_attempt(self, identifier, ip_address):
        """
        记录失败的登录尝试

        Args:
            identifier: 用户标识（用户名、邮箱等）
            ip_address: IP地址
        """
        timestamp = time.time()
        self.failed_attempts[identifier].append({
            'ip': ip_address,
            'time': timestamp
        })

        # 清理过期的失败记录
        cutoff = timestamp - self.login_lockout_time
        self.failed_attempts[identifier] = [
            attempt for attempt in self.failed_attempts[identifier]
            if attempt['time'] > cutoff
        ]

    def clear_failed_attempts(self, identifier):
        """清除失败登录记录"""
        if identifier in self.failed_attempts:
            del self.failed_attempts[identifier]

    def is_locked_out(self, identifier):
        """
        检查账户是否被锁定

        Returns:
            (is_locked, remaining_time): 是否锁定和剩余锁定时间
        """
        attempts = self.failed_attempts.get(identifier, [])

        if len(attempts) >= self.max_login_attempts:
            # 计算最早一次失败的时间
            earliest_attempt = min(attempt['time'] for attempt in attempts)
            lockout_until = earliest_attempt + self.login_lockout_time

            if time.time() < lockout_until:
                remaining = int(lockout_until - time.time())
                return True, remaining

        return False, 0

    def validate_password_strength(self, password):
        """
        验证密码强度

        Returns:
            (is_valid, message): 是否有效和错误消息
        """
        if len(password) < self.password_min_length:
            return False, f'密码长度至少{self.password_min_length}位'

        # 检查是否包含数字
        if not re.search(r'\d', password):
            return False, '密码必须包含至少一个数字'

        # 检查是否包含字母
        if not re.search(r'[a-zA-Z]', password):
            return False, '密码必须包含至少一个字母'

        # 检查是否包含特殊字符（可选）
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            # 不强求特殊字符，但建议使用
            pass

        return True, '密码强度符合要求'

    def record_password_change(self, user_id, password_hash):
        """记录密码更改历史"""
        if len(self.password_history[user_id]) >= self.password_history_size:
            # 移除最旧的密码记录
            self.password_history[user_id].pop(0)

        self.password_history[user_id].append({
            'hash': password_hash,
            'time': datetime.utcnow()
        })

    def is_password_reused(self, user_id, new_password_hash):
        """检查密码是否在历史中使用过"""
        if user_id in self.password_history:
            for record in self.password_history[user_id]:
                if record['hash'] == new_password_hash:
                    return True
        return False

    def check_ip_access(self, ip_address):
        """
        检查IP地址访问权限

        Returns:
            bool: 是否允许访问
        """
        # 如果没有设置白名单，允许所有IP访问
        if not self.ip_whitelist:
            return True

        try:
            ip_obj = ipaddress.ip_address(ip_address)

            # 检查是否在白名单中
            for allowed_ip in self.ip_whitelist:
                if '/' in allowed_ip:
                    # CIDR表示法
                    network = ipaddress.ip_network(allowed_ip, strict=False)
                    if ip_obj in network:
                        return True
                else:
                    # 单个IP地址
                    if ip_address == allowed_ip:
                        return True

            return False
        except ValueError:
            return False

    def generate_audit_log(self, action, user_id, ip_address, details=None):
        """
        生成安全审计日志

        Returns:
            dict: 审计日志记录
        """
        return {
            'action': action,
            'user_id': user_id,
            'ip_address': ip_address,
            'timestamp': datetime.utcnow().isoformat(),
            'details': details or {},
            'user_agent': request.headers.get('User-Agent', ''),
            'referrer': request.headers.get('Referer', '')
        }


# 创建安全管理器实例
security_manager = SecurityManager()


def login_required_with_security(f):
    """
    增强的登录要求装饰器，包含安全验证
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 检查IP访问权限
        if not security_manager.check_ip_access(request.remote_addr):
            return jsonify({
                'success': False,
                'message': 'IP地址不允许访问'
            }), 403

        # 这里可以添加更多安全检查...
        return f(*args, **kwargs)

    return decorated_function


def rate_limit(max_requests=100, window=60):
    """
    请求频率限制装饰器

    Args:
        max_requests: 时间窗口内最大请求数
        window: 时间窗口（秒）
    """
    requests = defaultdict(list)

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            now = time.time()
            ip = request.remote_addr

            # 清理过期的请求记录
            requests[ip] = [
                req_time for req_time in requests[ip]
                if now - req_time < window
            ]

            # 检查是否超过限制
            if len(requests[ip]) >= max_requests:
                return jsonify({
                    'success': False,
                    'message': '请求过于频繁，请稍后再试'
                }), 429

            # 记录当前请求
            requests[ip].append(now)

            return f(*args, **kwargs)

        return decorated_function

    return decorator


def validate_input(schema):
    """
    输入验证装饰器

    Args:
        schema: 验证模式字典，如 {'username': 'required|min:3'}
    """

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            data = request.json or {}
            errors = {}

            for field, rules in schema.items():
                value = data.get(field)
                rule_list = rules.split('|')

                for rule in rule_list:
                    if rule == 'required' and (value is None or str(value).strip() == ''):
                        errors[field] = '必填字段'
                        break

                    elif rule.startswith('min:'):
                        min_length = int(rule.split(':')[1])
                        if value and len(str(value)) < min_length:
                            errors[field] = f'长度至少{min_length}个字符'
                            break

                    elif rule.startswith('max:'):
                        max_length = int(rule.split(':')[1])
                        if value and len(str(value)) > max_length:
                            errors[field] = f'长度最多{max_length}个字符'
                            break

                    elif rule == 'email':
                        if value and not re.match(r'^[^@]+@[^@]+\.[^@]+$', value):
                            errors[field] = '邮箱格式不正确'
                            break

                    elif rule == 'phone':
                        if value and not re.match(r'^1[3-9]\d{9}$', value):
                            errors[field] = '手机号格式不正确'
                            break

            if errors:
                return jsonify({
                    'success': False,
                    'message': '输入验证失败',
                    'errors': errors
                }), 400

            return f(*args, **kwargs)

        return decorated_function

    return decorator


# 在应用中初始化安全模块
def init_security(app):
    """初始化安全模块"""
    security_manager.init_app(app)

    # 注册安全相关的错误处理器
    @app.errorhandler(429)
    def ratelimit_error(e):
        return jsonify({
            'success': False,
            'message': '请求过于频繁，请稍后再试'
        }), 429

    @app.errorhandler(403)
    def forbidden_error(e):
        return jsonify({
            'success': False,
            'message': '访问被拒绝'
        }), 403