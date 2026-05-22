# utils/blockchain.py
import hashlib
import json
from datetime import datetime

def generate_block_hash(record_id, user_id, carbon_amount, activity_date, prev_hash=''):
    """生成区块哈希值"""
    data = {
        'record_id': record_id,
        'user_id': user_id,
        'carbon_amount': carbon_amount,
        'activity_date': str(activity_date),
        'timestamp': datetime.now().isoformat()
    }
    data_str = json.dumps(data, sort_keys=True)
    content = data_str + prev_hash
    return hashlib.sha256(content.encode()).hexdigest()

def get_last_block_hash():
    """获取链上最后一个区块的哈希（模拟）"""
    from utils.db_helper import execute_query
    result = execute_query(
        "SELECT TOP 1 block_hash FROM blockchain_records ORDER BY id DESC",
        fetch_one=True
    )
    return result['block_hash'] if result else '0' * 64

def save_block(record_id, block_hash, prev_hash, data_json):
    """保存区块到数据库"""
    from utils.db_helper import execute_insert
    sql = """INSERT INTO blockchain_records (record_id, block_hash, prev_hash, data_json)
             VALUES (?, ?, ?, ?)"""
    execute_insert(sql, (record_id, block_hash, prev_hash, data_json))

def verify_block(block_hash, record_id):
    """验证区块哈希是否与链上一致"""
    from utils.db_helper import execute_query
    result = execute_query(
        "SELECT * FROM blockchain_records WHERE record_id=? AND block_hash=?",
        (record_id, block_hash), fetch_one=True
    )
    return result is not None
