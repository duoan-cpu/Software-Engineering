# utils/logger.py
from flask import request
from utils.db_helper import execute_non_query

def log_operation(admin_id, action, target_type=None, target_id=None, details=None):
    ip = request.remote_addr if request else '0.0.0.0'
    sql = """
        INSERT INTO operation_logs (admin_id, action, target_type, target_id, details, ip_address)
        VALUES (?, ?, ?, ?, ?, ?)
    """
    execute_non_query(sql, (admin_id, action, target_type, target_id, details, ip))
