#!/usr/bin/env python3
"""
创建初始管理员账户脚本
运行: python create_admin.py
"""

import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import Admin
from getpass import getpass


def create_admin():
    """创建管理员账户"""
    with app.app_context():
        print("👨‍💼 创建管理员账户")
        print("-" * 40)

        admin_id = input("管理员ID: ").strip()
        username = input("用户名: ").strip()
        real_name = input("真实姓名: ").strip()
        password = getpass("密码: ").strip()
        confirm_password = getpass("确认密码: ").strip()

        if password != confirm_password:
            print("❌ 两次输入的密码不一致")
            return

        # 检查是否已存在
        existing_admin = Admin.query.filter_by(admin_id=admin_id).first()
        if existing_admin:
            print(f"❌ 管理员ID '{admin_id}' 已存在")
            return

        # 创建管理员
        admin = Admin(
            admin_id=admin_id,
            username=username,
            real_name=real_name,
            role='super_admin',
            is_active=True
        )
        admin.password = password  # 会自动加密

        try:
            db.session.add(admin)
            db.session.commit()
            print(f"✅ 管理员 '{real_name}' 创建成功!")
            print(f"   管理员ID: {admin_id}")
            print(f"   用户名: {username}")
            print(f"   角色: super_admin")
        except Exception as e:
            db.session.rollback()
            print(f"❌ 创建失败: {str(e)}")


if __name__ == '__main__':
    create_admin()