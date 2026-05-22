# routes/user.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, send_file
from utils.db_helper import execute_query, execute_insert, execute_non_query
from utils.security import login_required, get_current_user
from utils.carbon_calc import calculate_carbon, get_user_total_carbon, get_monthly_trend, get_activity_distribution
from utils.logger import log_operation
from utils.ai_vision import analyze_farming_image
import os
import uuid
import base64
import io
from datetime import datetime
from config import UPLOAD_FOLDER

# PDF 相关库
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors

user_bp = Blueprint('user', __name__, url_prefix='/user')

# 注册中文字体（Windows 黑体）
try:
    font_path = "C:/Windows/Fonts/simhei.ttf"
    pdfmetrics.registerFont(TTFont('SimHei', font_path))
except:
    pass

@user_bp.route('/dashboard')
@login_required(role='farmer')
def dashboard():
    user = get_current_user()
    total_carbon = get_user_total_carbon(user['id'])
    pending_count = execute_query(
        "SELECT COUNT(*) as cnt FROM farming_records WHERE user_id=? AND status='pending'",
        (user['id'],), fetch_one=True
    )['cnt']
    approved_count = execute_query(
        "SELECT COUNT(*) as cnt FROM farming_records WHERE user_id=? AND status='approved'",
        (user['id'],), fetch_one=True
    )['cnt']
    recent_records = execute_query(
        "SELECT TOP 5 * FROM farming_records WHERE user_id=? ORDER BY created_at DESC",
        (user['id'],)
    )
    return render_template('user_dashboard.html',
                           user=user,
                           total_carbon=total_carbon,
                           pending_count=pending_count,
                           approved_count=approved_count,
                           recent_records=recent_records)

@user_bp.route('/farming', methods=['GET', 'POST'])
@login_required(role='farmer')
def farming():
    user = get_current_user()
    if request.method == 'POST':
        activity_type = request.form.get('activity_type')        # 备选类型
        activity_date = request.form.get('activity_date')
        description = request.form.get('description', '')

        # 处理图片上传
        image_file = request.files.get('image')
        image_path = None
        ai_activity = None
        carbon_from_ai = None

        if image_file and image_file.filename:
            ext = image_file.filename.rsplit('.', 1)[-1].lower()
            if ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp']:
                filename = f"{uuid.uuid4().hex}.{ext}"
                save_path = os.path.join(UPLOAD_FOLDER, 'images', filename)
                image_file.save(save_path)
                image_path = f"/static/uploads/images/{filename}"

                # 调用自研 AI 模型识别
                try:
                    ai_result = analyze_farming_image(save_path)
                    if ai_result and ai_result.get('activity') and ai_result.get('activity') != '未知':
                        ai_activity = ai_result['activity']
                        area = user.get('plant_area', 0)
                        try:
                            area = float(area) if area else 0.0
                        except (TypeError, ValueError):
                            area = 0.0
                        # ★ 核心改进：优先使用 AI 返回的碳汇潜力（动态浮动）
                        coeff = ai_result.get('future_potential',
                                              ai_result.get('carbon_benefit_per_mu', 0.0))
                        carbon_from_ai = coeff * area
                        print(f"[AI识别] 类型: {ai_activity}, 动态系数: {coeff}, 碳汇量: {carbon_from_ai}")
                except Exception as e:
                    print(f"[AI识别] 调用失败: {e}")
                    ai_activity = None
                    carbon_from_ai = None

        # 确定最终农事类型与碳汇量
        if ai_activity is not None and carbon_from_ai is not None:
            final_activity = ai_activity
            carbon = carbon_from_ai
        else:
            final_activity = activity_type
            area = user.get('plant_area', 0)
            try:
                area = float(area) if area else 0.0
            except (TypeError, ValueError):
                area = 0.0
            carbon = calculate_carbon(final_activity, area)

        # 处理手写签名
        signature_data = request.form.get('signature')
        signature_path = None
        if signature_data:
            if ',' in signature_data:
                signature_data = signature_data.split(',')[1]
            filename = f"{uuid.uuid4().hex}.png"
            save_path = os.path.join(UPLOAD_FOLDER, 'signatures', filename)
            with open(save_path, 'wb') as f:
                f.write(base64.b64decode(signature_data))
            signature_path = f"/static/uploads/signatures/{filename}"

        sql = """INSERT INTO farming_records
                 (user_id, activity_type, activity_date, description, image_path, signature_path, carbon_amount, status)
                 VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')"""
        execute_insert(sql, (user['id'], final_activity, activity_date, description,
                             image_path, signature_path, carbon))
        flash('农事记录已提交，等待管理员核证', 'success')
        return redirect(url_for('user.farming'))

    records = execute_query(
        "SELECT * FROM farming_records WHERE user_id=? ORDER BY created_at DESC",
        (user['id'],)
    )
    # 附加区块链存证信息
    for rec in records:
        if rec['status'] == 'approved':
            block = execute_query(
                "SELECT block_hash FROM blockchain_records WHERE record_id=?",
                (rec['id'],), fetch_one=True
            )
            rec['block_hash'] = block['block_hash'] if block else None
        else:
            rec['block_hash'] = None

    return render_template('user_farming.html', user=user, records=records)

@user_bp.route('/carbon')
@login_required(role='farmer')
def carbon():
    user = get_current_user()
    total = get_user_total_carbon(user['id'])
    trend = get_monthly_trend(user['id'])
    distribution = get_activity_distribution(user['id'])
    return render_template('user_carbon.html',
                           user=user,
                           total_carbon=total,
                           trend=trend,
                           distribution=distribution)

@user_bp.route('/profile', methods=['GET', 'POST'])
@login_required(role='farmer')
def profile():
    user = get_current_user()
    if request.method == 'POST':
        real_name = request.form.get('real_name')
        id_card = request.form.get('id_card')
        plant_area = request.form.get('plant_area')
        crop_type = request.form.get('crop_type')
        province = request.form.get('province')

        try:
            plant_area = float(plant_area) if plant_area else 0.0
        except ValueError:
            plant_area = 0.0

        sql = """UPDATE users SET real_name=?, id_card=?, plant_area=?, crop_type=?, province=?, is_verified=1
                 WHERE id=?"""
        execute_non_query(sql, (real_name, id_card, plant_area, crop_type, province, user['id']))
        flash('实名信息已更新', 'success')
        return redirect(url_for('user.profile'))
    return render_template('user_profile.html', user=user)

@user_bp.route('/notices')
@login_required(role='farmer')
def notices():
    user = get_current_user()
    notices = execute_query(
        "SELECT * FROM notices ORDER BY is_top DESC, created_at DESC"
    )
    return render_template('user_notice.html', user=user, notices=notices)

@user_bp.route('/export_report')
@login_required(role='farmer')
def export_report():
    """生成并下载农户碳汇报告PDF"""
    user = get_current_user()
    user_id = user['id']

    total_carbon = get_user_total_carbon(user_id)
    pending_count = execute_query(
        "SELECT COUNT(*) as cnt FROM farming_records WHERE user_id=? AND status='pending'",
        (user_id,), fetch_one=True
    )['cnt']
    approved_count = execute_query(
        "SELECT COUNT(*) as cnt FROM farming_records WHERE user_id=? AND status='approved'",
        (user_id,), fetch_one=True
    )['cnt']
    records = execute_query(
        "SELECT * FROM farming_records WHERE user_id=? ORDER BY created_at DESC",
        (user_id,)
    )
    trend = get_monthly_trend(user_id, months=6)
    distribution = get_activity_distribution(user_id)

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    try:
        pdf.setFont('SimHei', 12)
    except:
        pdf.setFont('Helvetica', 12)

    # 封面
    pdf.setFont('SimHei', 26)
    pdf.drawCentredString(width/2, height-70, "农业碳汇管理报告")
    pdf.setFont('SimHei', 14)
    pdf.drawCentredString(width/2, height-110, f"生成日期：{datetime.now().strftime('%Y年%m月%d日 %H:%M')}")

    pdf.setFont('SimHei', 12)
    info_y = height - 160
    line_gap = 24
    pdf.drawString(50, info_y, f"农户姓名：{user['real_name'] or user['username']}")
    pdf.drawString(50, info_y - line_gap, f"种植面积：{user['plant_area'] or 0} 亩")
    pdf.drawString(50, info_y - 2*line_gap, f"主要作物：{user['crop_type'] or '未设置'}")
    pdf.drawString(50, info_y - 3*line_gap, f"所在省份：{user['province'] or '未设置'}")

    pdf.setFont('SimHei', 13)
    data_y = info_y - 5*line_gap
    pdf.drawString(50, data_y, f"累计碳汇量：{total_carbon:.2f} 吨")
    pdf.drawString(50, data_y - line_gap, f"已核证记录：{approved_count} 条")
    pdf.drawString(50, data_y - 2*line_gap, f"待核证记录：{pending_count} 条")

    pdf.setFont('SimHei', 12)
    equivalent_y = data_y - 4*line_gap
    estimated_income = total_carbon * 50
    pdf.drawString(50, equivalent_y, f"预估碳收益：¥{estimated_income:.0f} （按50元/吨估算）")
    pdf.drawString(50, equivalent_y - line_gap, f"等效植树量：{total_carbon * 1000 / 18:.0f} 棵/年")
    pdf.drawString(50, equivalent_y - 2*line_gap, f"等效汽车减排：{total_carbon * 1000 / 0.2:.0f} 公里")

    pdf.showPage()

    # 第二页表格
    pdf.setFont('SimHei', 20)
    pdf.drawCentredString(width/2, height-50, "农事记录明细")

    headers = ['作业类型', '作业日期', '碳汇量(吨)', '状态', '提交时间']
    col_widths = [80, 80, 70, 70, 170]
    x_start = 45
    y_start = height - 90
    row_height = 25

    pdf.setFillColor(colors.HexColor('#1E8E3E'))
    pdf.rect(x_start, y_start - row_height + 5, sum(col_widths), row_height, fill=1)
    pdf.setFillColor(colors.white)
    pdf.setFont('SimHei', 10)
    for i, header in enumerate(headers):
        x = x_start + sum(col_widths[:i]) + 5
        pdf.drawString(x, y_start - 5, header)

    pdf.setStrokeColor(colors.black)
    pdf.setLineWidth(0.5)
    table_bottom = y_start - row_height * (len(records) + 1) - 5

    for i in range(len(headers) + 1):
        x = x_start + sum(col_widths[:i])
        pdf.line(x, table_bottom, x, y_start)

    for i in range(len(records) + 2):
        y = y_start - i * row_height
        pdf.line(x_start, y, x_start + sum(col_widths), y)

    pdf.setFillColor(colors.black)
    pdf.setFont('SimHei', 9)
    for idx, rec in enumerate(records):
        y = y_start - (idx + 1) * row_height - 5
        values = [
            rec['activity_type'],
            rec['activity_date'].strftime('%Y-%m-%d') if rec['activity_date'] else '',
            f"{rec['carbon_amount']:.3f}",
            {'pending':'待核证','approved':'已通过','rejected':'打回'}.get(rec['status'], rec['status']),
            rec['created_at'].strftime('%Y-%m-%d %H:%M') if rec['created_at'] else ''
        ]
        for i, val in enumerate(values):
            x = x_start + sum(col_widths[:i]) + 5
            if i == 4 and len(str(val)) > 16:
                val = str(val)[:16] + '..'
            pdf.drawString(x, y, str(val))

    pdf.showPage()

    # 第三页趋势
    pdf.setFont('SimHei', 20)
    pdf.drawCentredString(width/2, height-50, "碳汇趋势与分布")

    pdf.setFont('SimHei', 12)
    pdf.drawString(50, height-100, "近6个月碳汇趋势：")
    y = height - 130
    for t in trend:
        pdf.drawString(70, y, f"{t['month']}：{t['amount']:.3f} 吨")
        y -= 22

    pdf.drawString(50, y - 20, "碳汇类型分布：")
    y -= 50
    for d in distribution:
        pdf.drawString(70, y, f"{d['activity_type']}：{d['total']:.3f} 吨")
        y -= 22

    pdf.setFont('SimHei', 9)
    pdf.drawCentredString(width/2, 30, "—— 本报告由智慧农业碳汇管理与AI核证平台生成 ——")

    pdf.save()
    buffer.seek(0)

    log_operation(user_id, '导出碳汇报告')

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"碳汇报告_{user['real_name'] or user['username']}_{datetime.now().strftime('%Y%m%d')}.pdf",
        mimetype='application/pdf'
    )
