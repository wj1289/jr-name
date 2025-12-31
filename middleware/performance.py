"""
性能监控中间件
"""

import time
from functools import wraps
from flask import request, g
import logging

logger = logging.getLogger('performance')


def monitor_performance(f):
    """
    性能监控装饰器
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 记录开始时间
        start_time = time.time()

        try:
            # 执行原函数
            response = f(*args, **kwargs)

            # 计算执行时间
            execution_time = time.time() - start_time

            # 记录性能日志
            log_performance(request, execution_time)

            # 添加性能头信息
            if hasattr(response, 'headers'):
                response.headers['X-Execution-Time'] = f'{execution_time:.3f}s'

            return response

        except Exception as e:
            # 计算异常发生时间
            execution_time = time.time() - start_time
            log_performance(request, execution_time, error=str(e))
            raise

    return decorated_function


def log_performance(request, execution_time, error=None):
    """
    记录性能日志
    """
    log_data = {
        'method': request.method,
        'path': request.path,
        'endpoint': request.endpoint,
        'query_params': dict(request.args),
        'execution_time': execution_time,
        'ip': request.remote_addr,
        'user_agent': request.headers.get('User-Agent', ''),
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
    }

    if error:
        log_data['error'] = error
        logger.error('Performance error: %s', log_data)
    elif execution_time > 1.0:  # 慢查询
        logger.warning('Slow request: %s', log_data)
    else:
        logger.debug('Request: %s', log_data)


def setup_performance_monitoring(app):
    """
    设置性能监控
    """
    # 注册性能监控装饰器
    app.before_request(lambda: setattr(g, 'start_time', time.time()))

    app.after_request(lambda response:
                      log_request_time(response, g.get('start_time', time.time())))

    # 配置慢查询监控
    @app.teardown_request
    def teardown_request(exception):
        pass  # 可以在这里进行资源清理


def log_request_time(response, start_time):
    """
    记录请求时间
    """
    if hasattr(g, 'start_time'):
        execution_time = time.time() - start_time

        # 添加执行时间到响应头
        response.headers['X-Execution-Time'] = f'{execution_time:.3f}s'

        # 如果是慢查询，记录日志
        if execution_time > 1.0:
            logger.warning(
                'Slow request: %s %s took %.3fs',
                request.method,
                request.path,
                execution_time
            )

    return response# tests/test_auth.py
"""
认证模块测试
"""

import unittest
from app import app, db
from models import User, Admin
from flask_bcrypt import Bcrypt

bcrypt = Bcrypt()

class AuthTestCase(unittest.TestCase):

    def setUp(self):
        """测试前设置"""
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.app = app.test_client()

        with app.app_context():
            db.create_all()

            # 创建测试用户
            user = User(
                card_number='6228480012345678901',
                username='testuser',
                real_name='测试用户',
                id_card='110101199001011234',
                balance=1000.00
            )
            user.password_hash = bcrypt.generate_password_hash('Test123').decode('utf-8')
            db.session.add(user)

            # 创建测试管理员
            admin = Admin(
                admin_id='testadmin',
                username='admin',
                real_name='测试管理员',
                role='super_admin'
            )
            admin.password_hash = bcrypt.generate_password_hash('Admin123').decode('utf-8')
            db.session.add(admin)

            db.session.commit()

    def tearDown(self):
        """测试后清理"""
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def test_user_registration(self):
        """测试用户注册"""
        response = self.app.post('/api/auth/user/register', json={
            'id_card': '110101199001011234',
            'username': 'newuser',
            'password': 'Newuser123'
        })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])

    def test_user_login(self):
        """测试用户登录"""
        response = self.app.post('/api/auth/user/login', json={
            'username': 'testuser',
            'password': 'Test123'
        })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('user', data)

    def test_admin_login(self):
        """测试管理员登录"""
        response = self.app.post('/api/auth/admin/login', json={
            'username': 'admin',
            'password': 'Admin123'
        })

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertTrue(data['is_admin'])


# tests/test_transaction.py
"""
交易模块测试
"""

class TransactionTestCase(unittest.TestCase):

    def setUp(self):
        """测试前设置"""
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.app = app.test_client()

        with app.app_context():
            db.create_all()

            # 创建两个测试用户
            user1 = User(
                card_number='6228480012345678901',
                username='user1',
                real_name='用户一',
                id_card='110101199001011234',
                balance=1000.00
            )
            user1.password_hash = bcrypt.generate_password_hash('User1123').decode('utf-8')

            user2 = User(
                card_number='6228480012345678902',
                username='user2',
                real_name='用户二',
                id_card='110101199002021235',
                balance=500.00
            )
            user2.password_hash = bcrypt.generate_password_hash('User2123').decode('utf-8')

            db.session.add_all([user1, user2])
            db.session.commit()

    def tearDown(self):
        """测试后清理"""
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def test_transfer_success(self):
        """测试转账成功"""
        # 先登录用户1
        login_response = self.app.post('/api/auth/user/login', json={
            'username': 'user1',
            'password': 'User1123'
        })

        # 执行转账
        transfer_response = self.app.post('/api/transaction/transfer', json={
            'to_card': '6228480012345678902',
            'amount': 100.00,
            'description': '测试转账'
        })

        self.assertEqual(transfer_response.status_code, 200)
        data = transfer_response.get_json()
        self.assertTrue(data['success'])

    def test_transfer_insufficient_balance(self):
        """测试余额不足"""
        # 先登录用户1
        self.app.post('/api/auth/user/login', json={
            'username': 'user1',
            'password': 'User1123'
        })

        # 尝试转账超过余额的金额
        response = self.app.post('/api/transaction/transfer', json={
            'to_card': '6228480012345678902',
            'amount': 2000.00
        })

        self.assertEqual(response.status_code, 400)
        data = response.get_json()
        self.assertFalse(data['success'])
        self.assertIn('余额不足', data['message'])

    def test_check_card(self):
        """测试验证银行卡号"""
        response = self.app.get('/api/transaction/check-card/6228480012345678902')

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertTrue(data['exists'])


# 运行所有测试
if __name__ == '__main__':
    unittest.main()