"""
自定义装饰器
"""

from functools import wraps
from flask import jsonify
from flask_login import current_user


def user_required(f):
    """
    要求当前用户必须是普通用户
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'message': '请先登录'
            }), 401

        # 检查是否是普通用户（不是管理员）
        if hasattr(current_user, 'admin_id'):
            return jsonify({
                'success': False,
                'message': '此功能仅限普通用户使用'
            }), 403

        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    """
    要求当前用户必须是管理员
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'message': '请先登录'
            }), 401

        # 检查是否是管理员
        if not hasattr(current_user, 'admin_id'):
            return jsonify({
                'success': False,
                'message': '此功能仅限管理员使用'
            }), 403

        return f(*args, **kwargs)

    return decorated_function


def super_admin_required(f):
    """
    要求当前用户必须是超级管理员
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({
                'success': False,
                'message': '请先登录'
            }), 401

        # 检查是否是超级管理员
        if not hasattr(current_user, 'admin_id') or current_user.role != 'super_admin':
            return jsonify({
                'success': False,
                'message': '此功能仅限超级管理员使用'
            }), 403

        return f(*args, **kwargs)

    return decorated_function