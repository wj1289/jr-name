"""
交易相关路由
包括：转账、交易记录查询等
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime
import uuid

from models import User, Transaction, db
from utils.decorators import user_required

transaction_bp = Blueprint('transaction', __name__)


def generate_transaction_id():
    """
    生成交易流水号
    格式：T + 年月日 + 6位随机数
    """
    date_str = datetime.now().strftime('%Y%m%d')
    random_str = str(uuid.uuid4().int)[:6]
    return f'T{date_str}{random_str}'


@transaction_bp.route('/transfer', methods=['POST'])
@login_required
@user_required
def transfer():
    """
    转账接口
    验证对方账户，更新余额和交易记录
    """
    try:
        data = request.json

        # 验证必填字段
        required_fields = ['to_card', 'amount']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'message': f'缺少必要参数: {field}'
                }), 400

        to_card = str(data['to_card']).strip()
        amount = float(data['amount'])
        description = data.get('description', '').strip()

        # 验证金额
        if amount <= 0:
            return jsonify({
                'success': False,
                'message': '转账金额必须大于0'
            }), 400

        if amount > 1000000:  # 单笔转账限额100万
            return jsonify({
                'success': False,
                'message': '单笔转账金额不能超过1,000,000元'
            }), 400

        user = current_user

        # 检查是否转账给自己
        if to_card == user.card_number:
            return jsonify({
                'success': False,
                'message': '不能向自己转账'
            }), 400

        # 检查对方账户是否存在
        to_user = User.query.filter_by(card_number=to_card).first()
        if not to_user:
            return jsonify({
                'success': False,
                'message': '对方账户不存在'
            }), 400

        # 检查对方账户状态
        if not to_user.is_active:
            return jsonify({
                'success': False,
                'message': '对方账户已被冻结'
            }), 400

        # 检查余额是否充足
        if float(user.balance) < amount:
            return jsonify({
                'success': False,
                'message': '余额不足'
            }), 400

        # 开始事务处理
        try:
            # 扣除转出方余额
            user.balance = float(user.balance) - amount

            # 增加转入方余额
            to_user.balance = float(to_user.balance) + amount

            # 创建交易记录（转出方）
            from_transaction = Transaction(
                transaction_id=generate_transaction_id(),
                from_card=user.card_number,
                to_card=to_card,
                amount=amount,
                transaction_type='transfer',
                description=f'转账给{to_user.real_name}：{description}' if description else f'转账给{to_user.real_name}',
                status='success',
                balance_after=user.balance
            )

            # 创建交易记录（转入方）
            to_transaction = Transaction(
                transaction_id=generate_transaction_id(),
                from_card=user.card_number,
                to_card=to_card,
                amount=amount,
                transaction_type='transfer',
                description=f'收到{user.real_name}的转账：{description}' if description else f'收到{user.real_name}的转账',
                status='success',
                balance_after=to_user.balance
            )

            db.session.add(from_transaction)
            db.session.add(to_transaction)
            db.session.commit()

            return jsonify({
                'success': True,
                'message': '转账成功',
                'transaction': {
                    'transaction_id': from_transaction.transaction_id,
                    'from_card': user.card_number,
                    'to_card': to_card,
                    'to_name': to_user.real_name,
                    'amount': amount,
                    'balance_after': float(user.balance),
                    'time': datetime.now().isoformat()
                }
            })

        except Exception as e:
            db.session.rollback()
            return jsonify({
                'success': False,
                'message': f'转账失败: {str(e)}'
            }), 500

    except ValueError:
        return jsonify({
            'success': False,
            'message': '金额格式不正确'
        }), 400
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'转账失败: {str(e)}'
        }), 500


@transaction_bp.route('/transaction/<transaction_id>', methods=['GET'])
@login_required
def get_transaction_detail(transaction_id):
    """
    获取交易详情
    """
    try:
        user = current_user

        # 查找交易记录
        transaction = Transaction.query.filter_by(transaction_id=transaction_id).first()
        if not transaction:
            return jsonify({
                'success': False,
                'message': '交易记录不存在'
            }), 404

        # 检查用户是否有权限查看此交易
        if transaction.from_card != user.card_number and transaction.to_card != user.card_number:
            if hasattr(user, 'admin_id'):  # 是管理员
                pass  # 管理员可以查看所有交易
            else:
                return jsonify({
                    'success': False,
                    'message': '无权查看此交易'
                }), 403

        # 获取相关用户信息
        from_user = None
        to_user = None

        if transaction.from_card:
            from_user = User.query.filter_by(card_number=transaction.from_card).first()
        if transaction.to_card:
            to_user = User.query.filter_by(card_number=transaction.to_card).first()

        transaction_data = transaction.to_dict()
        transaction_data['from_user'] = from_user.to_dict() if from_user else None
        transaction_data['to_user'] = to_user.to_dict() if to_user else None

        return jsonify({
            'success': True,
            'transaction': transaction_data
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'获取交易详情失败: {str(e)}'
        }), 500


@transaction_bp.route('/check-card/<card_number>', methods=['GET'])
@login_required
def check_card(card_number):
    """
    验证银行卡号是否存在
    用于转账前的验证
    """
    try:
        user = User.query.filter_by(card_number=card_number).first()

        if not user:
            return jsonify({
                'success': True,
                'exists': False,
                'message': '账户不存在'
            })

        # 不返回敏感信息
        return jsonify({
            'success': True,
            'exists': True,
            'card_number': user.card_number,
            'real_name': user.real_name[:1] + '**' if user.real_name else '',
            'is_active': user.is_active
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'验证失败: {str(e)}'
        }), 500