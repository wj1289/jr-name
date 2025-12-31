"""
用户和管理员认证路由
包括：登录、注册、退出等功能
"""

from flask import Blueprint, request, jsonify, session
from flask_login import login_user, logout_user, login_required, current_user
from datetime import datetime
import re

from models import User, Admin, db
from utils.validators import validate_email, validate_phone, validate_id_card

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/user/register', methods=['POST'])
def user_register():
    """
    用户注册接口
    验证用户是否已开户（通过身份证号）
    """
    try:
        data = request.json

        # 验证必填字段
        required_fields = ['id_card', 'username', 'password']
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({
                    'success': False,
                    'message': f'{field}不能为空'
                }), 400

        id_card = data['id_card'].strip()
        username = data['username'].strip()
        password = data['password'].strip()
        real_name = data.get('real_name', '').strip()
        phone = data.get('phone', '').strip()
        email = data.get('email', '').strip()

        # 验证身份证号格式
        if not validate_id_card(id_card):
            return jsonify({
                'success': False,
                'message': '身份证号格式不正确'
            }), 400

        # 验证用户名格式（字母数字组合，3-20位）
        if not re.match(r'^[a-zA-Z0-9_]{3,20}$', username):
            return jsonify({
                'success': False,
                'message': '用户名格式不正确（3-20位字母数字下划线）'
            }), 400

        # 验证密码强度（至少6位）
        if len(password) < 6:
            return jsonify({
                'success': False,
                'message': '密码长度至少6位'
            }), 400

        # 验证邮箱格式
        if email and not validate_email(email):
            return jsonify({
                'success': False,
                'message': '邮箱格式不正确'
            }), 400

        # 验证手机号格式
        if phone and not validate_phone(phone):
            return jsonify({
                'success': False,
                'message': '手机号格式不正确'
            }), 400

        # 检查身份证号是否已开户
        existing_user = User.query.filter_by(id_card=id_card).first()
        if not existing_user:
            return jsonify({
                'success': False,
                'message': '该身份证号未开户，请联系管理员开户'
            }), 400

        # 检查用户名是否已存在
        if User.query.filter_by(username=username).first():
            return jsonify({
                'success': False,
                'message': '用户名已存在'
            }), 400

        # 检查该身份证号是否已注册
        if existing_user.password_hash != '未设置':
            return jsonify({
                'success': False,
                'message': '该身份证号已注册，请直接登录'
            }), 400

        # 更新用户信息（注册）
        existing_user.username = username
        existing_user.password = password  # 自动加密
        existing_user.phone = phone if phone else existing_user.phone
        existing_user.email = email if email else existing_user.email
        if real_name and real_name != existing_user.real_name:
            existing_user.real_name = real_name

        db.session.commit()

        return jsonify({
            'success': True,
            'message': '注册成功',
            'user': {
                'card_number': existing_user.card_number,
                'username': existing_user.username,
                'real_name': existing_user.real_name
            }
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'注册失败: {str(e)}'
        }), 500


@auth_bp.route('/user/login', methods=['POST'])
def user_login():
    """
    用户登录接口
    """
    try:
        data = request.json

        if not data or 'username' not in data or 'password' not in data:
            return jsonify({
                'success': False,
                'message': '请输入用户名和密码'
            }), 400

        username = data['username'].strip()
        password = data['password'].strip()

        # 查找用户
        user = User.query.filter_by(username=username).first()
        if not user:
            return jsonify({
                'success': False,
                'message': '用户名或密码错误'
            }), 401

        # 验证密码
        if not user.verify_password(password):
            return jsonify({
                'success': False,
                'message': '用户名或密码错误'
            }), 401

        # 检查账户状态
        if not user.is_active:
            return jsonify({
                'success': False,
                'message': '账户已被冻结，请联系管理员'
            }), 403

        # 登录用户
        login_user(user, remember=data.get('remember', False))

        # 更新最后登录时间（可选）
        # 这里我们暂时不更新，因为User模型没有last_login字段

        return jsonify({
            'success': True,
            'message': '登录成功',
            'user': user.to_dict(),
            'is_admin': False
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'登录失败: {str(e)}'
        }), 500


@auth_bp.route('/admin/login', methods=['POST'])
def admin_login():
    """
    管理员登录接口
    """
    try:
        data = request.json

        if not data or 'username' not in data or 'password' not in data:
            return jsonify({
                'success': False,
                'message': '请输入用户名和密码'
            }), 400

        username = data['username'].strip()
        password = data['password'].strip()

        # 查找管理员
        admin = Admin.query.filter_by(username=username).first()
        if not admin:
            return jsonify({
                'success': False,
                'message': '用户名或密码错误'
            }), 401

        # 验证密码
        if not admin.verify_password(password):
            return jsonify({
                'success': False,
                'message': '用户名或密码错误'
            }), 401

        # 检查账户状态
        if not admin.is_active:
            return jsonify({
                'success': False,
                'message': '管理员账户已被禁用'
            }), 403

        # 登录管理员
        login_user(admin, remember=data.get('remember', False))

        # 更新最后登录时间
        admin.last_login = datetime.utcnow()
        db.session.commit()

        return jsonify({
            'success': True,
            'message': '管理员登录成功',
            'admin': admin.to_dict(),
            'is_admin': True
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'登录失败: {str(e)}'
        }), 500


@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    """
    退出登录接口
    """
    logout_user()
    return jsonify({
        'success': True,
        'message': '退出登录成功'
    })


@auth_bp.route('/check-login', methods=['GET'])
def check_login():
    """
    检查当前登录状态
    """
    if current_user.is_authenticated:
        if hasattr(current_user, 'admin_id'):  # 是管理员
            return jsonify({
                'success': True,
                'is_logged_in': True,
                'is_admin': True,
                'user': current_user.to_dict()
            })
        else:  # 是普通用户
            return jsonify({
                'success': True,
                'is_logged_in': True,
                'is_admin': False,
                'user': current_user.to_dict()
            })
    else:
        return jsonify({
            'success': True,
            'is_logged_in': False,
            'is_admin': False
        })
