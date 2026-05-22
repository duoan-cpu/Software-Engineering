# utils/carbon_calc.py
from config import CARBON_FACTORS
from utils.db_helper import execute_query

def calculate_carbon(activity_type, area_mu):
    """计算单次农事活动的碳汇量（吨）"""
    factor = CARBON_FACTORS.get(activity_type, 0)
    # 将 area_mu 转换为 float，兼容 Decimal 类型
    area = float(area_mu) if area_mu else 0.0
    return round(area * factor, 4)

def get_user_total_carbon(user_id):
    sql = """
        SELECT SUM(carbon_amount) as total 
        FROM farming_records 
        WHERE user_id=? AND status='approved'
    """
    result = execute_query(sql, (user_id,), fetch_one=True)
    if result and result['total'] is not None:
        return float(result['total'])
    return 0.0

def get_monthly_trend(user_id, months=6):
    sql = """
        SELECT 
            FORMAT(activity_date, 'yyyy-MM') as month,
            SUM(carbon_amount) as amount
        FROM farming_records
        WHERE user_id=? AND status='approved'
        GROUP BY FORMAT(activity_date, 'yyyy-MM')
        ORDER BY month DESC
        OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY
    """
    rows = execute_query(sql, (user_id, months))
    # 转换 Decimal 为 float
    for row in rows:
        row['amount'] = float(row['amount']) if row['amount'] else 0.0
    return list(reversed(rows))

def get_activity_distribution(user_id):
    sql = """
        SELECT activity_type, SUM(carbon_amount) as total
        FROM farming_records
        WHERE user_id=? AND status='approved'
        GROUP BY activity_type
    """
    rows = execute_query(sql, (user_id,))
    for row in rows:
        row['total'] = float(row['total']) if row['total'] else 0.0
    return rows
