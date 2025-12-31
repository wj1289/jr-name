import os
import sys
from datetime import datetime,timedelta
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from dotenv import load_dotenv
load_dotenv()
from flask import render_template, redirect, url_for
from flask_login import login_required, current_user,LoginManager


# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import config
from database import db, init_db, check_db_connection
from models import User, Admin

# 创建Flask应用
app = Flask(__name__,
            template_folder='templates',
            static_folder='static')

# 加载配置
env = os.environ.get('FLASK_ENV', 'development')
app.config.from_object(config[env])

# 启用CORS（如果前后端分离）
CORS(app, supports_credentials=True)

# 初始化扩展
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录'
login_manager.login_message_category = 'info'
login_manager.session_protection = 'strong'

# 配置会话
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=2)

# 初始化数据库
init_db(app)


# 数据库连接中间件
@app.before_request
def before_request():
    """在每个请求前执行，可以在这里检查数据库连接"""
    g.db_status = check_db_connection()


@app.teardown_request
def teardown_request(exception):
    """在请求结束后执行，确保数据库连接关闭"""
    db.session.remove()


# 用户加载回调
@login_manager.user_loader
def load_user(user_id):
    """加载用户（用于Flask-Login）"""
    # 先从User表查找，再从Admin表查找
    user = User.query.get(int(user_id)) if user_id.isdigit() else None
    if not user:
        user = Admin.query.filter_by(admin_id=user_id).first()
    return user


# 错误处理
@app.errorhandler(404)
def not_found_error(error):
    return jsonify({
        'success': False,
        'message': '资源不存在',
        'error': str(error)
    }), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()  # 发生错误时回滚事务
    return jsonify({
        'success': False,
        'message': '服务器内部错误',
        'error': str(error)
    }), 500


# 数据库健康检查路由
@app.route('/api/health')
def health_check():
    """健康检查接口"""
    status, message = check_db_connection()
    return jsonify({
        'status': 'healthy' if status else 'unhealthy',
        'database': message,
        'environment': env,
        'timestamp': datetime.utcnow().isoformat()
    })


@app.route('/api/db-info')
def db_info():
    """数据库信息接口（仅开发环境可用）"""
    if app.config.get('ENV') == 'production':
        return jsonify({'error': '禁止访问'}), 403

    from database import get_connection_info
    info = get_connection_info()
    return jsonify(info)


# 导入蓝图
from routes.auth import auth_bp
from routes.user import user_bp
from routes.admin import admin_bp
from routes.transaction import transaction_bp

#注册蓝图
app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(user_bp, url_prefix='/api/user')
app.register_blueprint(admin_bp, url_prefix='/api/admin')
app.register_blueprint(transaction_bp, url_prefix='/api/transaction')

# 创建utils目录
os.makedirs('utils', exist_ok=True)
# 主页
@app.route('/')
def index():
    """系统主页"""
    return render_template('index.html')
# 用户登录页面
@app.route('/login')
def login_page():
    """用户登录页面"""
    if current_user.is_authenticated:
        if hasattr(current_user, 'admin_id'):
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('user_dashboard'))
    return render_template('auth/login.html')

# 管理员登录页面
@app.route('/admin/login')
def admin_login_page():
    """管理员登录页面"""
    if current_user.is_authenticated and hasattr(current_user, 'admin_id'):
        return redirect(url_for('admin_dashboard'))
    return render_template('auth/admin_login.html')

# 用户注册页面
@app.route('/register')
def register_page():
    """用户注册页面"""
    if current_user.is_authenticated:
        return redirect(url_for('user_dashboard'))
    return render_template('auth/register.html')

# 用户仪表板
@app.route('/user/dashboard')
@login_required
def user_dashboard():
    """用户仪表板页面"""
    if hasattr(current_user, 'admin_id'):
        return redirect(url_for('admin_dashboard'))
    return render_template('user/dashboard.html')

# 转账页面
@app.route('/user/transfer')
@login_required
def transfer_page():
    """转账页面"""
    if hasattr(current_user, 'admin_id'):
        return redirect(url_for('admin_dashboard'))
    return render_template('user/transfer.html')

# 交易记录页面
@app.route('/user/transactions')
@login_required
def transactions_page():
    """交易记录页面"""
    if hasattr(current_user, 'admin_id'):
        return redirect(url_for('admin_dashboard'))
    return render_template('user/transactions.html')

# 管理员仪表板
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    """管理员仪表板页面"""
    if not hasattr(current_user, 'admin_id'):
        return redirect(url_for('user_dashboard'))
    return render_template('admin/dashboard.html')

# 开户页面
@app.route('/admin/create-account')
@login_required
def create_account_page():
    """开户页面"""
    if not hasattr(current_user, 'admin_id'):
        return redirect(url_for('user_dashboard'))
    return render_template('admin/create_account.html')

# 重置密码页面
@app.route('/admin/reset-password')
@login_required
def reset_password_page():
    """重置密码页面"""
    if not hasattr(current_user, 'admin_id'):
        return redirect(url_for('user_dashboard'))
    return render_template('admin/reset_password.html')

# 用户列表页面
@app.route('/admin/users')
@login_required
def user_list_page():
    """用户列表页面"""
    if not hasattr(current_user, 'admin_id'):
        return redirect(url_for('user_dashboard'))
    return render_template('admin/user_list.html')

# 统计数据页面
@app.route('/admin/statistics')
@login_required
def statistics_page():
    """统计数据页面"""
    if not hasattr(current_user, 'admin_id'):
        return redirect(url_for('user_dashboard'))
    return render_template('admin/statistics.html')

# 操作日志页面
@app.route('/admin/logs')
@login_required
def admin_logs_page():
    """操作日志页面"""
    if not hasattr(current_user, 'admin_id'):
        return redirect(url_for('user_dashboard'))
    return render_template('admin/logs.html')


# API文档页面
@app.route('/api-docs')
def api_docs():
    """API接口文档"""
    return render_template('api_docs.html')


if __name__ == '__main__':
    # 启动应用
    port = int(os.environ.get('PORT', 5000))
    print(f"🚀 启动银行储蓄管理系统...")
    print(f"📁 环境: {env}")
    print(f"🌐 地址: http://localhost:{port}")
    print(f"📊 数据库: {app.config['DB_NAME']}")

    app.run(host='0.0.0.0', port=port, debug=app.config.get('DEBUG'))