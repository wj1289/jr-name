from datetime import datetime
from flask_bcrypt import Bcrypt
from database import db

bcrypt = Bcrypt()


class User(db.Model):
    """用户表模型"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    card_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    username = db.Column(db.String(50), nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    real_name = db.Column(db.String(50), nullable=False)
    id_card = db.Column(db.String(18), unique=True, nullable=False, index=True)
    balance = db.Column(db.Numeric(15, 2), default=0.00, nullable=False)
    phone = db.Column(db.String(15))
    email = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    sent_transactions = db.relationship('Transaction',
                                        foreign_keys='Transaction.from_card',
                                        backref='sender',
                                        lazy='dynamic')
    received_transactions = db.relationship('Transaction',
                                            foreign_keys='Transaction.to_card',
                                            backref='receiver',
                                            lazy='dynamic')

    def __repr__(self):
        return f'<User {self.card_number} - {self.real_name}>'

    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')

    @password.setter
    def password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def verify_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)

    def to_dict(self):
        """转换为字典格式（API响应）"""
        return {
            'id': self.id,
            'card_number': self.card_number,
            'username': self.username,
            'real_name': self.real_name,
            'id_card': self.id_card,
            'balance': float(self.balance),
            'phone': self.phone,
            'email': self.email,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Admin(db.Model):
    """管理员表模型"""
    __tablename__ = 'admins'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    admin_id = db.Column(db.String(20), unique=True, nullable=False, index=True)
    username = db.Column(db.String(50), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    real_name = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(20), default='operator', nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_login = db.Column(db.DateTime)

    # 关系
    operation_logs = db.relationship('OperationLog', backref='admin', lazy='dynamic')

    def __repr__(self):
        return f'<Admin {self.admin_id} - {self.real_name}>'

    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')

    @password.setter
    def password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def verify_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)

    def to_dict(self):
        """转换为字典格式"""
        return {
            'id': self.id,
            'admin_id': self.admin_id,
            'username': self.username,
            'real_name': self.real_name,
            'role': self.role,
            'is_active': self.is_active,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Transaction(db.Model):
    """交易记录表模型"""
    __tablename__ = 'transactions'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    transaction_id = db.Column(db.String(30), unique=True, nullable=False, index=True)
    from_card = db.Column(db.String(20), db.ForeignKey('users.card_number'), index=True)
    to_card = db.Column(db.String(20), db.ForeignKey('users.card_number'), index=True)
    amount = db.Column(db.Numeric(15, 2), nullable=False)
    transaction_type = db.Column(db.String(20), nullable=False)
    description = db.Column(db.String(200))
    status = db.Column(db.String(20), default='success', nullable=False)
    balance_after = db.Column(db.Numeric(15, 2))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    def __repr__(self):
        return f'<Transaction {self.transaction_id} - {self.amount}>'

    def to_dict(self):
        """转换为字典格式"""
        return {
            'id': self.id,
            'transaction_id': self.transaction_id,
            'from_card': self.from_card,
            'to_card': self.to_card,
            'amount': float(self.amount),
            'transaction_type': self.transaction_type,
            'description': self.description,
            'status': self.status,
            'balance_after': float(self.balance_after) if self.balance_after else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class OperationLog(db.Model):
    """操作日志表模型"""
    __tablename__ = 'operation_logs'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    admin_id = db.Column(db.String(20), db.ForeignKey('admins.admin_id'), nullable=False, index=True)
    operation_type = db.Column(db.String(30), nullable=False)
    target_card = db.Column(db.String(20), index=True)
    details = db.Column(db.Text)  # JSON格式存储
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    def __repr__(self):
        return f'<OperationLog {self.admin_id} - {self.operation_type}>'

    def to_dict(self):
        """转换为字典格式"""
        return {
            'id': self.id,
            'admin_id': self.admin_id,
            'operation_type': self.operation_type,
            'target_card': self.target_card,
            'details': self.details,
            'ip_address': self.ip_address,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }