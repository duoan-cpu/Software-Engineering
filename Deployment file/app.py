# app.py
from flask import Flask, render_template, session, redirect, url_for
from config import SECRET_KEY, UPLOAD_FOLDER
import os

# 创建上传目录
os.makedirs(os.path.join(UPLOAD_FOLDER, 'images'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'signatures'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'ai_temp'), exist_ok=True)

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB

# 注册蓝图
from routes.auth import auth_bp
from routes.user import user_bp
from routes.admin import admin_bp
from routes.api import api_bp

app.register_blueprint(auth_bp)
app.register_blueprint(user_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(api_bp)

# ==================== 静态页面路由 ====================
@app.route('/')
def index():
    """首页：已登录跳转仪表盘，未登录显示营销首页"""
    if 'user_id' in session:
        if session.get('role') == 'admin':
            return redirect(url_for('admin.dashboard'))
        else:
            return redirect(url_for('user.dashboard'))
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/process')
def process():
    return render_template('process.html')

@app.route('/research')
def research():
    return render_template('research.html')

@app.route('/policy')
def policy():
    return render_template('policy.html')

@app.route('/carbon_price')
def carbon_price():
    return render_template('carbon_price.html')

@app.route('/faq')
def faq():
    return render_template('faq.html')

@app.route('/privacy')
def privacy():
    return render_template('privacy.html')

# ==================== 启动入口 ====================
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8000)
