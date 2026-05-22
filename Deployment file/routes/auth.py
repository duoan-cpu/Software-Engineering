# routes/auth.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from utils.db_helper import execute_query, execute_insert
from utils.security import hash_password, verify_password

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        sql = "SELECT * FROM users WHERE username=?"
        user = execute_query(sql, (username,), fetch_one=True)
        if user and verify_password(password, user['password_hash']):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash(f'欢迎回来，{user["real_name"] or user["username"]}！', 'success')
            if user['role'] == 'admin':
                return redirect(url_for('admin.dashboard'))
            else:
                return redirect(url_for('user.dashboard'))
        else:
            flash('用户名或密码错误', 'danger')
    return render_template('login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        real_name = request.form.get('real_name')
        id_card = request.form.get('id_card')
        plant_area = request.form.get('plant_area')
        crop_type = request.form.get('crop_type')
        province = request.form.get('province')          # 新增省份

        # 检查用户名是否存在
        exist = execute_query("SELECT id FROM users WHERE username=?", (username,), fetch_one=True)
        if exist:
            flash('用户名已被注册', 'danger')
            return redirect(url_for('auth.register'))

        pwd_hash = hash_password(password)
        sql = """INSERT INTO users (username, password_hash, real_name, id_card, plant_area, crop_type, province, role, is_verified)
                 VALUES (?, ?, ?, ?, ?, ?, ?, 'farmer', 0)"""
        execute_insert(sql, (username, pwd_hash, real_name, id_card, plant_area, crop_type, province))
        flash('注册成功，请登录', 'success')
        return redirect(url_for('auth.login'))
    return render_template('register.html')

@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('已退出登录', 'info')
    return redirect(url_for('auth.login'))

@auth_bp.route('/change_password', methods=['POST'])
def change_password():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    old_pwd = request.form.get('old_password')
    new_pwd = request.form.get('new_password')
    user = execute_query("SELECT password_hash FROM users WHERE id=?", (session['user_id'],), fetch_one=True)
    if not verify_password(old_pwd, user['password_hash']):
        flash('原密码错误', 'danger')
    else:
        new_hash = hash_password(new_pwd)
        from utils.db_helper import execute_non_query   # 或顶部统一导入
        execute_non_query("UPDATE users SET password_hash=? WHERE id=?", (new_hash, session['user_id']))
        flash('密码修改成功', 'success')
    return redirect(url_for('user.profile'))
