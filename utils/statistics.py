"""
数据统计和报表模块
"""

from datetime import datetime, date, timedelta
from collections import defaultdict
import json
import csv
from io import StringIO
from flask import jsonify, send_file, Response
from models import db, User, Transaction
import pandas as pd


class StatisticsManager:
    """统计管理器"""

    @staticmethod
    def get_daily_statistics(date_str=None):
        """
        获取每日统计

        Args:
            date_str: 日期字符串，格式 YYYY-MM-DD

        Returns:
            dict: 每日统计数据
        """
        target_date = datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else date.today()
        start_time = datetime.combine(target_date, datetime.min.time())
        end_time = datetime.combine(target_date, datetime.max.time())

        # 基础统计
        stats = {
            'date': target_date.isoformat(),
            'total_users': User.query.count(),
            'active_users': 0,
            'total_transactions': 0,
            'total_deposit': 0,
            'total_withdraw': 0,
            'net_flow': 0,
            'user_registrations': 0,
            'transaction_details': []
        }

        # 活跃用户数（当日有交易的用户）
        active_users = db.session.query(
            db.func.count(db.distinct(Transaction.from_card))
        ).filter(
            Transaction.created_at.between(start_time, end_time),
            Transaction.status == 'success'
        ).scalar() or 0
        stats['active_users'] = active_users

        # 交易统计
        transactions = Transaction.query.filter(
            Transaction.created_at.between(start_time, end_time),
            Transaction.status == 'success'
        ).all()

        stats['total_transactions'] = len(transactions)

        for transaction in transactions:
            amount = float(transaction.amount)

            if transaction.transaction_type == 'deposit':
                stats['total_deposit'] += amount
            elif transaction.transaction_type == 'withdraw':
                stats['total_withdraw'] += amount
            elif transaction.transaction_type == 'transfer':
                # 转账同时计入存入和支出
                if transaction.from_card:
                    stats['total_withdraw'] += amount
                if transaction.to_card:
                    stats['total_deposit'] += amount

            # 交易详情
            stats['transaction_details'].append({
                'time': transaction.created_at.isoformat(),
                'type': transaction.transaction_type,
                'from': transaction.from_card,
                'to': transaction.to_card,
                'amount': amount,
                'description': transaction.description
            })

        stats['net_flow'] = stats['total_deposit'] - stats['total_withdraw']

        # 用户注册统计
        stats['user_registrations'] = User.query.filter(
            User.created_at.between(start_time, end_time)
        ).count()

        return stats

    @staticmethod
    def get_period_statistics(start_date, end_date):
        """
        获取时间段统计

        Args:
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            dict: 时间段统计数据
        """
        start_time = datetime.combine(start_date, datetime.min.time())
        end_time = datetime.combine(end_date, datetime.max.time())

        # 按日统计
        daily_stats = []
        current_date = start_date

        while current_date <= end_date:
            daily_stat = StatisticsManager.get_daily_statistics(current_date.isoformat())
            daily_stats.append(daily_stat)
            current_date += timedelta(days=1)

        # 汇总统计
        total_stats = {
            'period': f'{start_date.isoformat()} 至 {end_date.isoformat()}',
            'days': len(daily_stats),
            'total_users': User.query.filter(
                User.created_at.between(start_time, end_time)
            ).count(),
            'total_transactions': 0,
            'total_deposit': 0,
            'total_withdraw': 0,
            'net_flow': 0,
            'daily_stats': daily_stats,
            'top_users': [],
            'transaction_trend': []
        }

        # 计算汇总数据
        for daily in daily_stats:
            total_stats['total_transactions'] += daily['total_transactions']
            total_stats['total_deposit'] += daily['total_deposit']
            total_stats['total_withdraw'] += daily['total_withdraw']

        total_stats['net_flow'] = total_stats['total_deposit'] - total_stats['total_withdraw']

        # 获取交易额最高的用户
        top_users = db.session.query(
            User.card_number,
            User.real_name,
            db.func.sum(Transaction.amount).label('total_amount')
        ).join(
            Transaction,
            (User.card_number == Transaction.from_card) | (User.card_number == Transaction.to_card)
        ).filter(
            Transaction.created_at.between(start_time, end_time),
            Transaction.status == 'success'
        ).group_by(
            User.card_number, User.real_name
        ).order_by(
            db.func.sum(Transaction.amount).desc()
        ).limit(10).all()

        for user in top_users:
            total_stats['top_users'].append({
                'card_number': user.card_number,
                'real_name': user.real_name,
                'total_amount': float(user.total_amount)
            })

        # 交易趋势（按小时）
        for hour in range(24):
            hour_start = start_time.replace(hour=hour, minute=0, second=0)
            hour_end = hour_start.replace(hour=hour + 1) if hour < 23 else start_time.replace(hour=23, minute=59,
                                                                                              second=59)

            hour_transactions = Transaction.query.filter(
                Transaction.created_at.between(hour_start, hour_end),
                Transaction.status == 'success'
            ).count()

            total_stats['transaction_trend'].append({
                'hour': f'{hour:02d}:00',
                'count': hour_transactions
            })

        return total_stats

    @staticmethod
    def get_user_statistics(card_number):
        """
        获取用户统计

        Args:
            card_number: 银行卡号

        Returns:
            dict: 用户统计数据
        """
        user = User.query.filter_by(card_number=card_number).first()
        if not user:
            return None

        # 基础统计
        stats = {
            'user': user.to_dict(),
            'total_transactions': 0,
            'total_received': 0,
            'total_sent': 0,
            'average_transaction': 0,
            'transaction_frequency': 0,
            'balance_history': [],
            'transaction_pattern': {}
        }

        # 交易统计
        received = Transaction.query.filter(
            Transaction.to_card == card_number,
            Transaction.status == 'success'
        ).all()

        sent = Transaction.query.filter(
            Transaction.from_card == card_number,
            Transaction.status == 'success'
        ).all()

        all_transactions = received + sent

        stats['total_transactions'] = len(all_transactions)
        stats['total_received'] = sum(float(t.amount) for t in received)
        stats['total_sent'] = sum(float(t.amount) for t in sent)

        if all_transactions:
            total_amount = stats['total_received'] + stats['total_sent']
            stats['average_transaction'] = total_amount / len(all_transactions)

            # 交易频率（按天）
            if len(all_transactions) > 1:
                dates = [t.created_at.date() for t in all_transactions]
                unique_dates = len(set(dates))
                total_days = (max(dates) - min(dates)).days + 1
                stats['transaction_frequency'] = unique_dates / total_days if total_days > 0 else 0

        # 余额历史（最近30天）
        thirty_days_ago = datetime.now() - timedelta(days=30)
        recent_transactions = Transaction.query.filter(
            ((Transaction.from_card == card_number) | (Transaction.to_card == card_number)),
            Transaction.created_at >= thirty_days_ago,
            Transaction.status == 'success'
        ).order_by(Transaction.created_at).all()

        # 重建余额历史
        balance = float(user.balance)
        balance_history = []

        for transaction in reversed(recent_transactions):
            if transaction.balance_after:
                balance_history.append({
                    'date': transaction.created_at.date().isoformat(),
                    'balance': float(transaction.balance_after)
                })

        if balance_history:
            stats['balance_history'] = balance_history

        # 交易模式分析
        pattern = {
            'weekday_distribution': defaultdict(int),
            'hour_distribution': defaultdict(int),
            'counterparties': defaultdict(float)
        }

        for transaction in all_transactions:
            # 星期分布
            weekday = transaction.created_at.weekday()  # 0=周一, 6=周日
            pattern['weekday_distribution'][weekday] += 1

            # 小时分布
            hour = transaction.created_at.hour
            pattern['hour_distribution'][hour] += 1

            # 交易对手
            counterparty = transaction.to_card if transaction.from_card == card_number else transaction.from_card
            if counterparty:
                pattern['counterparties'][counterparty] += float(transaction.amount)

        stats['transaction_pattern'] = pattern

        return stats

    @staticmethod
    def export_transactions_csv(start_date, end_date, card_number=None):
        """
        导出交易记录为CSV

        Args:
            start_date: 开始日期
            end_date: 结束日期
            card_number: 银行卡号（可选）

        Returns:
            Response: CSV文件响应
        """
        start_time = datetime.combine(start_date, datetime.min.time())
        end_time = datetime.combine(end_date, datetime.max.time())

        # 构建查询
        query = Transaction.query.filter(
            Transaction.created_at.between(start_time, end_time),
            Transaction.status == 'success'
        )

        if card_number:
            query = query.filter(
                (Transaction.from_card == card_number) |
                (Transaction.to_card == card_number)
            )

        transactions = query.order_by(Transaction.created_at.desc()).all()

        # 创建CSV
        output = StringIO()
        writer = csv.writer(output)

        # 写入表头
        writer.writerow([
            '交易流水号', '交易时间', '交易类型', '转出账户', '转入账户',
            '交易金额', '交易后余额', '交易状态', '交易说明'
        ])

        # 写入数据
        for transaction in transactions:
            writer.writerow([
                transaction.transaction_id,
                transaction.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                transaction.transaction_type,
                transaction.from_card or '',
                transaction.to_card or '',
                float(transaction.amount),
                float(transaction.balance_after) if transaction.balance_after else '',
                transaction.status,
                transaction.description or ''
            ])

        output.seek(0)

        # 创建响应
        filename = f'transactions_{start_date}_{end_date}.csv'
        if card_number:
            filename = f'transactions_{card_number}_{start_date}_{end_date}.csv'

        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment;filename={filename}'}
        )

    @staticmethod
    def generate_report(report_type, parameters):
        """
        生成报告

        Args:
            report_type: 报告类型（daily, weekly, monthly, custom）
            parameters: 报告参数

        Returns:
            dict: 报告数据
        """
        today = date.today()

        if report_type == 'daily':
            start_date = today
            end_date = today
        elif report_type == 'weekly':
            start_date = today - timedelta(days=today.weekday())
            end_date = start_date + timedelta(days=6)
        elif report_type == 'monthly':
            start_date = today.replace(day=1)
            if today.month == 12:
                end_date = today.replace(year=today.year + 1, month=1, day=1) - timedelta(days=1)
            else:
                end_date = today.replace(month=today.month + 1, day=1) - timedelta(days=1)
        elif report_type == 'custom':
            start_date = datetime.strptime(parameters.get('start_date'), '%Y-%m-%d').date()
            end_date = datetime.strptime(parameters.get('end_date'), '%Y-%m-%d').date()
        else:
            raise ValueError(f'不支持的报告类型: {report_type}')

        # 生成统计报告
        report = {
            'report_type': report_type,
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'days': (end_date - start_date).days + 1
            },
            'summary': {},
            'details': []
        }

        # 获取统计数据
        stats = StatisticsManager.get_period_statistics(start_date, end_date)

        # 构建报告摘要
        report['summary'] = {
            'total_transactions': stats['total_transactions'],
            'total_deposit': stats['total_deposit'],
            'total_withdraw': stats['total_withdraw'],
            'net_flow': stats['net_flow'],
            'total_users': stats['total_users'],
            'active_users': stats['daily_stats'][-1]['active_users'] if stats['daily_stats'] else 0
        }

        # 详细数据
        for daily in stats['daily_stats']:
            report['details'].append({
                'date': daily['date'],
                'transactions': daily['total_transactions'],
                'deposit': daily['total_deposit'],
                'withdraw': daily['total_withdraw'],
                'net_flow': daily['net_flow'],
                'new_users': daily['user_registrations']
            })

        # 添加趋势分析
        if len(stats['daily_stats']) > 1:
            # 计算日均增长率
            deposits = [d['total_deposit'] for d in stats['daily_stats']]
            withdrawals = [d['total_withdraw'] for d in stats['daily_stats']]
            transactions = [d['total_transactions'] for d in stats['daily_stats']]

            report['trends'] = {
                'deposit_growth': (deposits[-1] - deposits[0]) / deposits[0] if deposits[0] > 0 else 0,
                'withdraw_growth': (withdrawals[-1] - withdrawals[0]) / withdrawals[0] if withdrawals[0] > 0 else 0,
                'transaction_growth': (transactions[-1] - transactions[0]) / transactions[0] if transactions[
                                                                                                    0] > 0 else 0
            }

        return report