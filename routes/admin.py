"""
管理员相关路由
包括：开户、修改密码、查看统计信息等
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date
import json
import random
import string

from models import User, Admin, Transaction, OperationLog, db
from utils.decorators import admin_required
from utils.validators import validate_id_card, validate_email, validate_phone

admin_bp = Blueprint('admin', __name__)


def generate_card_number():
    """
    生成银行卡号（16位）
    格式：622848 + 10位随机数
    """
    prefix = '622848'  # 中国农业银行借记卡开头
    random_part = ''.join(random.choices(string.digits, k=10))
    return prefix + random_part


@admin_bp.route('/create-account', methods=['POST'])
@login_required
@admin_required
def create_account():
    """
    管理员开户接口
    为新储户开通银行卡并注册用户信息
    """
    try:
        data = request.json
        admin = current_user

        # 验证必填字段
        required_fields = ['real_name', 'id_card']
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({
                    'success': False,
                    'message': f'{field}不能为空'
                }), 400

        real_name = data['real_name'].strip()
        id_card = data['id_card'].strip()
        initial_balance = float(data.get('initial_balance', 0.0))
        phone = data.get('phone', '').strip()
        email = data.get('email', '').strip()

        # 验证身份证号格式
        if not validate_id_card(id_card):
            return jsonify({
                'success': False,
                'message': '身份证号格式不正确'
            }), 400

        # 验证初始余额
        if initial_balance < 0:
            return jsonify({
                'success': False,
                'message': '初始余额不能为负数'
            }), 400

        if initial_balance > 1000000:  # 开户最大金额限制
            return jsonify({
                'success': False,
                'message': '开户金额不能超过1,000,000元'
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
        if User.query.filter_by(id_card=id_card).first():
            return jsonify({
                'success': False,
                'message': '该身份证号已开户'
            }), 400

        # 生成银行卡号（确保唯一）
        card_number = generate_card_number()
        while User.query.filter_by(card_number=card_number).first():
            card_number = generate_card_number()

        # 创建用户账户
        user = User(
            card_number=card_number,
            username='',  # 用户注册时设置
            password_hash='未设置',  # 用户注册时设置
            real_name=real_name,
            id_card=id_card,
            balance=initial_balance,
            phone=phone,
            email=email,
            is_active=True
        )

        db.session.add(user)

        # 如果有初始余额，创建存款记录
        if initial_balance > 0:
            deposit_transaction = Transaction(
                transaction_id=f'D{datetime.now().strftime("%Y%m%d%H%M%S")}{random.randint(1000, 9999)}',
                from_card=None,
                to_card=card_number,
                amount=initial_balance,
                transaction_type='deposit',
                description='开户存款',
                status='success',
                balance_after=initial_balance
            )
            db.session.add(deposit_transaction)

        # 记录操作日志
        operation_log = OperationLog(
            admin_id=admin.admin_id,
            operation_type='create_account',
            target_card=card_number,
            details=json.dumps({
                'real_name': real_name,
                'id_card': id_card,
                'initial_balance': initial_balance,
                'phone': phone,
                'email': email
            }, ensure_ascii=False),
            ip_address=request.remote_addr
        )
        db.session.add(operation_log)

        db.session.commit()

        return jsonify({
            'success': True,
            'message': '开户成功',
            'account': {
                'card_number': card_number,
                'real_name': real_name,
                'id_card': id_card,
                'initial_balance': initial_balance
            }
        })

    except ValueError:
        return jsonify({
            'success': False,
            'message': '余额格式不正确'
        }), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'开户失败: {str(e)}'
        }), 500


@admin_bp.route('/reset-password', methods=['POST'])
@login_required
@admin_required
def reset_password():
    """
    管理员重置用户密码接口
    """
    try:
        data = request.json
        admin = current_user

        # 验证必填字段
        required_fields = ['card_number', 'new_password']
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({
                    'success': False,
                    'message': f'{field}不能为空'
                }), 400

        card_number = data['card_number'].strip()
        new_password = data['new_password'].strip()

        # 验证密码强度
        if len(new_password) < 6:
            return jsonify({
                'success': False,
                'message': '密码长度至少6位'
            }), 400

        # 查找用户
        user = User.query.filter_by(card_number=card_number).first()
        if not user:
            return jsonify({
                'success': False,
                'message': '用户不存在'
            }), 404

        # 重置密码
        old_password_hash = user.password_hash
        user.password = new_password

        # 记录操作日志
        operation_log = OperationLog(
            admin_id=admin.admin_id,
            operation_type='reset_password',
            target_card=card_number,
            details=json.dumps({
                'old_password_hash': old_password_hash[:10] + '...' if old_password_hash else '未设置',
                'new_password_hash': user.password_hash[:10] + '...'
            }, ensure_ascii=False),
            ip_address=request.remote_addr
        )
        db.session.add(operation_log)

        db.session.commit()

        return jsonify({
            'success': True,
            'message': '密码重置成功',
            'card_number': card_number,
            'real_name': user.real_name
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'密码重置失败: {str(e)}'
        }), 500


@admin_bp.route('/statistics', methods=['GET'])
@login_required
@admin_required
def get_statistics():
    """
    获取银行统计信息
    当天存入金额、支出金额、总存款余额等
    """
    try:
        today = date.today()
        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())

        # 总存款余额
        total_balance = db.session.query(db.func.sum(User.balance)).scalar() or 0.0

        # 当天存入金额（所有转入成功的交易）
        today_deposit = db.session.query(db.func.sum(Transaction.amount)).filter(
            Transaction.status == 'success',
            Transaction.transaction_type.in_(['deposit', 'transfer']),
            Transaction.created_at >= today_start,
            Transaction.created_at <= today_end
        ).scalar() or 0.0

        # 当天支出金额（所有转出成功的交易）
        today_withdraw = db.session.query(db.func.sum(Transaction.amount)).filter(
            Transaction.status == 'success',
            Transaction.transaction_type.in_(['withdraw', 'transfer']),
            Transaction.from_card.isnot(None),
            Transaction.created_at >= today_start,
            Transaction.created_at <= today_end
        ).scalar() or 0.0

        # 总用户数
        total_users = User.query.count()

        # 活跃用户数（当天有交易）
        active_users = db.session.query(db.func.count(db.distinct(Transaction.from_card))).filter(
            Transaction.status == 'success',
            Transaction.created_at >= today_start,
            Transaction.created_at <= today_end
        ).scalar() or 0

        # 当天交易总数
        today_transactions = Transaction.query.filter(
            Transaction.status == 'success',
            Transaction.created_at >= today_start,
            Transaction.created_at <= today_end
        ).count()

        return jsonify({
            'success': True,
            'statistics': {
                'total_balance': float(total_balance),
                'today_deposit': float(today_deposit),
                'today_withdraw': float(today_withdraw),
                'today_net_flow': float(today_deposit - today_withdraw),
                'total_users': total_users,
                'active_users': active_users,
                'today_transactions': today_transactions,
                'date': today.isoformat()
            }
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'获取统计信息失败: {str(e)}'
        }), 500


@admin_bp.route('/user/<card_number>', methods=['GET'])
@login_required
@admin_required
def get_user_details(card_number):
    """
    获取指定用户的详细信息（包括交易记录）
    """
    try:
        user = User.query.filter_by(card_number=card_number).first()
        if not user:
            return jsonify({
                'success': False,
                'message': '用户不存在'
            }), 404

        # 获取统计信息
        today = date.today()
        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())

        # 当天存入
        today_deposit = db.session.query(db.func.sum(Transaction.amount)).filter(
            Transaction.to_card == card_number,
            Transaction.status == 'success',
            Transaction.created_at >= today_start,
            Transaction.created_at <= today_end
        ).scalar() or 0.0

        # 当天支出
        today_withdraw = db.session.query(db.func.sum(Transaction.amount)).filter(
            Transaction.from_card == card_number,
            Transaction.status == 'success',
            Transaction.created_at >= today_start,
            Transaction.created_at <= today_end
        ).scalar() or 0.0

        # 总交易数
        total_transactions = Transaction.query.filter(
            db.or_(
                Transaction.from_card == card_number,
                Transaction.to_card == card_number
            ),
            Transaction.status == 'success'
        ).count()

        # 最近5笔交易
        recent_transactions = Transaction.query.filter(
            db.or_(
                Transaction.from_card == card_number,
                Transaction.to_card == card_number
            ),
            Transaction.status == 'success'
        ).order_by(Transaction.created_at.desc()).limit(5).all()

        transactions_data = []
        for transaction in recent_transactions:
            trans_data = transaction.to_dict()
            if transaction.from_card == card_number:
                trans_data['direction'] = '支出'
                if transaction.to_card:
                    to_user = User.query.filter_by(card_number=transaction.to_card).first()
                    trans_data['counterparty'] = to_user.real_name if to_user else '未知'
            else:
                trans_data['direction'] = '收入'
                if transaction.from_card:
                    from_user = User.query.filter_by(card_number=transaction.from_card).first()
                    trans_data['counterparty'] = from_user.real_name if from_user else '未知'
            transactions_data.append(trans_data)

        return jsonify({
            'success': True,
            'user': user.to_dict(),
            'statistics': {
                'balance': float(user.balance),
                'today_deposit': float(today_deposit),
                'today_withdraw': float(today_withdraw),
                'total_transactions': total_transactions
            },
            'recent_transactions': transactions_data
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'获取用户详情失败: {str(e)}'
        }), 500


@admin_bp.route('/users', methods=['GET'])
@login_required
@admin_required
def list_users():
    """
    获取用户列表（支持分页和搜索）
    """
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search', '').strip()
        sort_by = request.args.get('sort_by', 'created_at')
        sort_order = request.args.get('sort_order', 'desc')

        # 构建查询
        query = User.query

        # 搜索功能
        if search:
            search_filter = db.or_(
                User.card_number.like(f'%{search}%'),
                User.real_name.like(f'%{search}%'),
                User.id_card.like(f'%{search}%'),
                User.username.like(f'%{search}%')
            )
            query = query.filter(search_filter)

        # 排序
        if sort_by == 'balance':
            if sort_order == 'asc':
                query = query.order_by(User.balance.asc())
            else:
                query = query.order_by(User.balance.desc())
        elif sort_by == 'created_at':
            if sort_order == 'asc':
                query = query.order_by(User.created_at.asc())
            else:
                query = query.order_by(User.created_at.desc())

        # 分页
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        users = pagination.items

        return jsonify({
            'success': True,
            'users': [user.to_dict() for user in users],
            'pagination': {
                'page': pagination.page,
                'per_page': pagination.per_page,
                'total': pagination.total,
                'pages': pagination.pages
            }
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'获取用户列表失败: {str(e)}'
        }), 500


@admin_bp.route('/operation-logs', methods=['GET'])
@login_required
@admin_required
def get_operation_logs():
    """
    获取管理员操作日志
    """
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        admin_id = request.args.get('admin_id', '').strip()
        operation_type = request.args.get('operation_type', '').strip()

        # 构建查询
        query = OperationLog.query

        if admin_id:
            query = query.filter_by(admin_id=admin_id)
        if operation_type:
            query = query.filter_by(operation_type=operation_type)

        # 按时间倒序排列
        query = query.order_by(OperationLog.created_at.desc())

        # 分页
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        logs = pagination.items

        return jsonify({
            'success': True,
            'logs': [log.to_dict() for log in logs],
            'pagination': {
                'page': pagination.page,
                'per_page': pagination.per_page,
                'total': pagination.total,
                'pages': pagination.pages
            }
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'获取操作日志失败: {str(e)}'
        }), 500


@admin_bp.route('/update-user-status', methods=['POST'])
@login_required
@admin_required
def update_user_status():
    """
    更新用户账户状态（冻结/解冻）
    """
    try:
        data = request.json
        admin = current_user

        required_fields = ['card_number', 'is_active']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'message': f'缺少必要参数: {field}'
                }), 400

        card_number = data['card_number'].strip()
        is_active = bool(data['is_active'])

        # 查找用户
        user = User.query.filter_by(card_number=card_number).first()
        if not user:
            return jsonify({
                'success': False,
                'message': '用户不存在'
            }), 404

        old_status = user.is_active
        user.is_active = is_active

        # 记录操作日志
        operation_log = OperationLog(
            admin_id=admin.admin_id,
            operation_type='update_user_status',
            target_card=card_number,
            details=json.dumps({
                'old_status': old_status,
                'new_status': is_active,
                'reason': data.get('reason', '')
            }, ensure_ascii=False),
            ip_address=request.remote_addr
        )
        db.session.add(operation_log)

        db.session.commit()

        action = '解冻' if is_active else '冻结'
        return jsonify({
            'success': True,
            'message': f'账户{action}成功',
            'user': {
                'card_number': card_number,
                'real_name': user.real_name,
                'is_active': user.is_active
            }
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'更新账户状态失败: {str(e)}'
        }), 500