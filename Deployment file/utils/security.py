# utils/security.py
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from flask import session, redirect, url_for, flash

def hash_password(password):
    return generate_password_hash(password)

def verify_password(password, hash_val):
    return check_password_hash(hash_val, password)

def login_required(role=None):
    """登录与角色验证装饰器"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('请先登录', 'warning')
                return redirect(url_for('auth.login'))
            if role and session.get('role') != role:
                flash('权限不足', 'danger')
                if session.get('role') == 'admin':
                    return redirect(url_for('admin.dashboard'))
                else:
                    return redirect(url_for('user.dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def get_current_user():
    """获取当前登录用户信息（包含省份字段）"""
    from utils.db_helper import execute_query
    if 'user_id' in session:
        sql = """SELECT id, username, role, real_name, is_verified, plant_area, crop_type, province, created_at 
                 FROM users WHERE id=?"""
        return execute_query(sql, (session['user_id'],), fetch_one=True)
    return None
