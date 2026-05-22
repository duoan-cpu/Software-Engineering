# routes/api.py
from flask import Blueprint, request, jsonify, session
from utils.ai_assistant import chat_with_carbon
from utils.ai_vision import analyze_farming_image
from utils.logger import log_operation
from utils.db_helper import execute_query
import os
import uuid
from config import UPLOAD_FOLDER

api_bp = Blueprint('api', __name__, url_prefix='/api')

PROVINCE_MAP = {
    '北京市': '北京', '天津市': '天津', '上海市': '上海', '重庆市': '重庆',
    '河北省': '河北', '山西省': '山西', '辽宁省': '辽宁', '吉林省': '吉林',
    '黑龙江省': '黑龙江', '江苏省': '江苏', '浙江省': '浙江', '安徽省': '安徽',
    '福建省': '福建', '江西省': '江西', '山东省': '山东', '河南省': '河南',
    '湖北省': '湖北', '湖南省': '湖南', '广东省': '广东', '海南省': '海南',
    '四川省': '四川', '贵州省': '贵州', '云南省': '云南', '陕西省': '陕西',
    '甘肃省': '甘肃', '青海省': '青海', '台湾省': '台湾',
    '内蒙古自治区': '内蒙古', '广西壮族自治区': '广西', '西藏自治区': '西藏',
    '宁夏回族自治区': '宁夏', '新疆维吾尔自治区': '新疆',
    '香港特别行政区': '香港', '澳门特别行政区': '澳门'
}

def normalize_province(name):
    name = name.strip()
    return PROVINCE_MAP.get(name, name)

@api_bp.route('/ai_chat', methods=['POST'])
def ai_chat():
    data = request.get_json()
    msg = data.get('message', '')
    reply = chat_with_carbon(msg)
    return jsonify({'reply': reply})

@api_bp.route('/ai_vision', methods=['POST'])
def ai_vision():
    if 'image' not in request.files:
        return jsonify({'error': '未上传图片'}), 400
    file = request.files['image']
    if file.filename == '':
        return jsonify({'error': '文件名为空'}), 400

    filename = f"ai_vision_{uuid.uuid4().hex}.jpg"
    save_path = os.path.join(UPLOAD_FOLDER, 'ai_temp', filename)
    file.save(save_path)

    result = analyze_farming_image(save_path)
    return jsonify(result)

@api_bp.route('/get_carbon_data')
def get_carbon_data():
    from utils.carbon_calc import get_monthly_trend, get_activity_distribution, get_user_total_carbon
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': '未登录'}), 401
    total = get_user_total_carbon(user_id)
    trend = get_monthly_trend(user_id)
    distribution = get_activity_distribution(user_id)
    return jsonify({
        'total': total,
        'trend': [{'month': r['month'], 'amount': float(r['amount'])} for r in trend],
        'distribution': [{'type': r['activity_type'], 'value': float(r['total'])} for r in distribution]
    })

@api_bp.route('/province_stats/<province_name>')
def province_stats(province_name):
    short_name = normalize_province(province_name)
    print(f"[API] 原始名称: '{province_name}' → 映射后: '{short_name}'")

    carbon_sql = """
        SELECT ISNULL(SUM(r.carbon_amount), 0) as total_carbon
        FROM users u
        JOIN farming_records r ON u.id = r.user_id
        WHERE LTRIM(RTRIM(u.province)) = ? AND r.status = 'approved'
    """
    carbon_result = execute_query(carbon_sql, (short_name,), fetch_one=True)
    total_carbon = float(carbon_result['total_carbon']) if carbon_result else 0.0

    farmer_sql = """
        SELECT COUNT(*) as cnt 
        FROM users 
        WHERE LTRIM(RTRIM(province)) = ? AND role = 'farmer'
    """
    farmer_result = execute_query(farmer_sql, (short_name,), fetch_one=True)
    farmer_count = farmer_result['cnt'] if farmer_result else 0

    records_sql = """
        SELECT COUNT(*) as cnt
        FROM farming_records r
        JOIN users u ON r.user_id = u.id
        WHERE LTRIM(RTRIM(u.province)) = ? AND r.status = 'approved'
    """
    records_result = execute_query(records_sql, (short_name,), fetch_one=True)
    records_count = records_result['cnt'] if records_result else 0

    return jsonify({
        'province': short_name,
        'total_carbon': round(total_carbon, 2),
        'farmer_count': farmer_count,
        'records_count': records_count
    })

@api_bp.route('/verify_block')
def verify_block():
    """验证区块链存证是否有效"""
    block_hash = request.args.get('hash')
    record_id = request.args.get('record_id')
    if not block_hash or not record_id:
        return jsonify({'valid': False, 'error': '参数缺失'})
    from utils.blockchain import verify_block
    valid = verify_block(block_hash, record_id)
    return jsonify({'valid': valid})
