"""
用户相关路由
包括：信息查看、修改个人信息等
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date

from models import User, Transaction, db
from utils.validators import validate_email, validate_phone
from utils.decorators import user_required

user_bp = Blueprint('user', __name__)


@user_bp.route('/info', methods=['GET'])
@login_required
@user_required
def get_user_info():
    """
    获取当前登录用户的详细信息
    """
    try:
        user = current_user

        # 获取交易统计
        today = date.today()
        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())

        # 今日收入（转入）
        today_income = db.session.query(db.func.sum(Transaction.amount)).filter(
            Transaction.to_card == user.card_number,
            Transaction.status == 'success',
            Transaction.created_at >= today_start,
            Transaction.created_at <= today_end
        ).scalar() or 0.0

        # 今日支出（转出）
        today_expense = db.session.query(db.func.sum(Transaction.amount)).filter(
            Transaction.from_card == user.card_number,
            Transaction.status == 'success',
            Transaction.created_at >= today_start,
            Transaction.created_at <= today_end
        ).scalar() or 0.0

        return jsonify({
            'success': True,
            'user': user.to_dict(),
            'statistics': {
                'balance': float(user.balance),
                'today_income': float(today_income),
                'today_expense': float(today_expense),
                'total_transactions': user.sent_transactions.count() + user.received_transactions.count()
            }
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'获取用户信息失败: {str(e)}'
        }), 500


@user_bp.route('/update', methods=['PUT'])
@login_required
@user_required
def update_user_info():
    """
    更新用户个人信息
    """
    try:
        user = current_user
        data = request.json

        if not data:
            return jsonify({
                'success': False,
                'message': '没有提供更新数据'
            }), 400

        # 只允许修改邮箱和电话
        updates = {}

        if 'email' in data:
            email = data['email'].strip()
            if email:
                if not validate_email(email):
                    return jsonify({
                        'success': False,
                        'message': '邮箱格式不正确'
                    }), 400
                updates['email'] = email

        if 'phone' in data:
            phone = data['phone'].strip()
            if phone:
                if not validate_phone(phone):
                    return jsonify({
                        'success': False,
                        'message': '手机号格式不正确'
                    }), 400
                updates['phone'] = phone

        if not updates:
            return jsonify({
                'success': False,
                'message': '没有有效的更新字段'
            }), 400

        # 更新用户信息
        for key, value in updates.items():
            setattr(user, key, value)

        db.session.commit()

        return jsonify({
            'success': True,
            'message': '个人信息更新成功',
            'user': user.to_dict()
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'更新失败: {str(e)}'
        }), 500


@user_bp.route('/transactions', methods=['GET'])
@login_required
@user_required
def get_user_transactions():
    """
    获取用户的交易记录
    """
    try:
        user = current_user
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        transaction_type = request.args.get('type', 'all')

        # 构建查询
        query = Transaction.query.filter(
            db.or_(
                Transaction.from_card == user.card_number,
                Transaction.to_card == user.card_number
            ),
            Transaction.status == 'success'
        ).order_by(Transaction.created_at.desc())

        # 按类型过滤
        if transaction_type != 'all':
            query = query.filter(Transaction.transaction_type == transaction_type)

        # 分页
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        transactions = pagination.items

        # 格式化响应数据
        transactions_data = []
        for transaction in transactions:
            trans_data = transaction.to_dict()
            # 添加交易方向标识
            if transaction.from_card == user.card_number:
                trans_data['direction'] = 'out'  # 支出
            else:
                trans_data['direction'] = 'in'  # 收入
            transactions_data.append(trans_data)

        return jsonify({
            'success': True,
            'transactions': transactions_data,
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
            'message': f'获取交易记录失败: {str(e)}'
        }), 500