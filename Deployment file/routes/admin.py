# routes/admin.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, send_file
from utils.db_helper import execute_query, execute_insert, execute_non_query
from utils.security import login_required, get_current_user
from utils.logger import log_operation
from utils import blockchain
import pandas as pd
import io
import json
from datetime import datetime

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        from utils.security import verify_password
        sql = "SELECT * FROM users WHERE username=? AND role='admin'"
        user = execute_query(sql, (username,), fetch_one=True)
        if user and verify_password(password, user['password_hash']):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = 'admin'
            log_operation(user['id'], '管理员登录')
            return redirect(url_for('admin.dashboard'))
        else:
            flash('管理员账号或密码错误', 'danger')
    return render_template('admin_login.html')

@admin_bp.route('/dashboard')
@login_required(role='admin')
def dashboard():
    admin = get_current_user()
    total_users = execute_query("SELECT COUNT(*) as cnt FROM users WHERE role='farmer'", fetch_one=True)['cnt']
    total_carbon = execute_query("SELECT SUM(carbon_amount) as total FROM farming_records WHERE status='approved'", fetch_one=True)['total'] or 0
    pending_count = execute_query("SELECT COUNT(*) as cnt FROM farming_records WHERE status='pending'", fetch_one=True)['cnt']
    total_records = execute_query("SELECT COUNT(*) as cnt FROM farming_records", fetch_one=True)['cnt']
    approved_count = execute_query("SELECT COUNT(*) as cnt FROM farming_records WHERE status='approved'", fetch_one=True)['cnt']
    pass_rate = round(approved_count / total_records * 100, 2) if total_records > 0 else 0

    trend = execute_query("""
        SELECT CAST(activity_date AS DATE) as day, SUM(carbon_amount) as amount
        FROM farming_records WHERE status='approved'
        GROUP BY CAST(activity_date AS DATE)
        ORDER BY day DESC
        OFFSET 0 ROWS FETCH NEXT 7 ROWS ONLY
    """)
    trend = list(reversed(trend)) if trend else []

    province_stats = execute_query("""
        SELECT u.province, ISNULL(SUM(r.carbon_amount), 0) as total
        FROM users u
        LEFT JOIN farming_records r ON u.id = r.user_id AND r.status = 'approved'
        WHERE u.role = 'farmer' AND u.province IS NOT NULL AND u.province != ''
        GROUP BY u.province
    """)
    province_dict = {row['province']: float(row['total']) for row in province_stats if row['province']}

    all_provinces = ['北京', '天津', '上海', '重庆', '河北', '山西', '辽宁', '吉林', '黑龙江',
                     '江苏', '浙江', '安徽', '福建', '江西', '山东', '河南', '湖北', '湖南',
                     '广东', '海南', '四川', '贵州', '云南', '陕西', '甘肃', '青海', '台湾',
                     '内蒙古', '广西', '西藏', '宁夏', '新疆', '香港', '澳门']
    map_data = [{'name': p, 'value': province_dict.get(p, 0.0)} for p in all_provinces]

    pending_records = execute_query("""
        SELECT TOP 5 r.id, r.activity_type, r.activity_date, u.real_name as farmer_name, r.created_at
        FROM farming_records r
        JOIN users u ON r.user_id = u.id
        WHERE r.status = 'pending'
        ORDER BY r.created_at DESC
    """)

    return render_template('admin_dashboard.html',
                           admin=admin,
                           total_users=total_users,
                           total_carbon=float(total_carbon),
                           pending_count=pending_count,
                           pass_rate=pass_rate,
                           trend=trend,
                           map_data=map_data,
                           pending_records=pending_records,
                           now=datetime.now())

@admin_bp.route('/verify')
@login_required(role='admin')
def verify():
    admin = get_current_user()
    pending_records = execute_query("""
        SELECT r.*, u.real_name as farmer_name, u.username
        FROM farming_records r
        JOIN users u ON r.user_id = u.id
        WHERE r.status = 'pending'
        ORDER BY r.created_at DESC
    """)
    for rec in pending_records:
        if rec['status'] == 'approved':
            block = execute_query(
                "SELECT block_hash FROM blockchain_records WHERE record_id=?",
                (rec['id'],), fetch_one=True
            )
            rec['block_hash'] = block['block_hash'] if block else None
        else:
            rec['block_hash'] = None
    return render_template('admin_verify.html', admin=admin, records=pending_records)

@admin_bp.route('/verify/<int:record_id>/<action>', methods=['POST'])
@login_required(role='admin')
def verify_action(record_id, action):
    admin = get_current_user()
    if action == 'approve':
        sql = "UPDATE farming_records SET status='approved', admin_id=?, updated_at=GETDATE() WHERE id=?"
        execute_non_query(sql, (admin['id'], record_id))
        log_operation(admin['id'], '核证通过', 'farming_record', record_id)

        record = execute_query(
            "SELECT * FROM farming_records WHERE id=?", (record_id,), fetch_one=True
        )
        if record:
            prev_hash = blockchain.get_last_block_hash()
            block_hash = blockchain.generate_block_hash(
                record_id,
                record['user_id'],
                float(record['carbon_amount']),
                record['activity_date'],
                prev_hash
            )
            data_json = json.dumps({
                'record_id': record_id,
                'user_id': record['user_id'],
                'carbon_amount': float(record['carbon_amount']),
                'activity_date': str(record['activity_date'])
            })
            blockchain.save_block(record_id, block_hash, prev_hash, data_json)
            log_operation(admin['id'], '区块链存证', 'farming_record', record_id, f'区块哈希: {block_hash[:10]}...')

        flash('记录已通过核证，并完成区块链存证', 'success')
    elif action == 'reject':
        reason = request.form.get('reject_reason', '')
        if not reason:
            reason = '未填写具体原因'
        sql = "UPDATE farming_records SET status='rejected', reject_reason=?, admin_id=?, updated_at=GETDATE() WHERE id=?"
        execute_non_query(sql, (reason, admin['id'], record_id))
        log_operation(admin['id'], '打回记录', 'farming_record', record_id, reason)
        flash('记录已打回', 'warning')
    # 关键：重定向回核证页面，刷新列表
    return redirect(url_for('admin.verify'))

@admin_bp.route('/notices', methods=['GET', 'POST'])
@login_required(role='admin')
def manage_notices():
    admin = get_current_user()
    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')
        is_top = 1 if request.form.get('is_top') else 0
        sql = "INSERT INTO notices (title, content, is_top, publisher_id) VALUES (?, ?, ?, ?)"
        execute_insert(sql, (title, content, is_top, admin['id']))
        log_operation(admin['id'], '发布公告', 'notice')
        flash('公告已发布', 'success')
        return redirect(url_for('admin.manage_notices'))

    notices = execute_query("SELECT * FROM notices ORDER BY is_top DESC, created_at DESC")
    return render_template('admin_notice.html', admin=admin, notices=notices)

@admin_bp.route('/notices/delete/<int:notice_id>')
@login_required(role='admin')
def delete_notice(notice_id):
    admin = get_current_user()
    execute_non_query("DELETE FROM notices WHERE id=?", (notice_id,))
    log_operation(admin['id'], '删除公告', 'notice', notice_id)
    flash('公告已删除', 'info')
    return redirect(url_for('admin.manage_notices'))

@admin_bp.route('/export')
@login_required(role='admin')
def export():
    admin = get_current_user()
    records = execute_query("""
        SELECT u.username, u.real_name, r.activity_type, r.activity_date, r.carbon_amount, r.status, r.created_at
        FROM farming_records r
        JOIN users u ON r.user_id = u.id
        ORDER BY r.created_at DESC
    """)
    return render_template('admin_export.html', admin=admin, records=records)

@admin_bp.route('/export/download')
@login_required(role='admin')
def export_download():
    records = execute_query("""
        SELECT u.username as 用户名, u.real_name as 姓名, r.activity_type as 农事类型,
               r.activity_date as 作业日期, r.carbon_amount as 碳汇量_吨, r.status as 状态, r.created_at as 提交时间
        FROM farming_records r
        JOIN users u ON r.user_id = u.id
        ORDER BY r.created_at DESC
    """)
    for rec in records:
        if rec['碳汇量_吨'] is not None:
            rec['碳汇量_吨'] = float(rec['碳汇量_吨'])
    df = pd.DataFrame(records)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='碳汇明细')
    output.seek(0)
    log_operation(session['user_id'], '导出碳汇Excel')
    return send_file(output, download_name=f'carbon_export_{datetime.now().strftime("%Y%m%d")}.xlsx', as_attachment=True)

@admin_bp.route('/logs')
@login_required(role='admin')
def logs():
    admin = get_current_user()
    logs = execute_query("""
        SELECT l.*, u.username
        FROM operation_logs l
        LEFT JOIN users u ON l.admin_id = u.id
        ORDER BY l.created_at DESC
    """)
    return render_template('admin_logs.html', admin=admin, logs=logs)
