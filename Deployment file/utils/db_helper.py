# utils/db_helper.py
import pyodbc
from config import DB_CONFIG

def get_connection_string():
    """构建 ODBC 连接字符串（Windows 身份验证）"""
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE={DB_CONFIG['database']};"
        f"Trusted_Connection=yes;"
    )
    return conn_str

def get_db_connection():
    """获取数据库连接"""
    conn_str = get_connection_string()
    return pyodbc.connect(conn_str)

def execute_query(sql, params=None, fetch_one=False):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if params:
            cursor.execute(sql, params)
        else:
            cursor.execute(sql)
        if fetch_one:
            columns = [column[0] for column in cursor.description] if cursor.description else []
            row = cursor.fetchone()
            result = dict(zip(columns, row)) if row else None
        else:
            columns = [column[0] for column in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            result = [dict(zip(columns, row)) for row in rows]
        conn.commit()
        return result
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def execute_non_query(sql, params=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if params:
            cursor.execute(sql, params)
        else:
            cursor.execute(sql)
        conn.commit()
        return cursor.rowcount
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def execute_insert(sql, params=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if params:
            cursor.execute(sql, params)
        else:
            cursor.execute(sql)
        cursor.execute("SELECT @@IDENTITY AS id")
        row = cursor.fetchone()
        conn.commit()
        return row[0] if row else None
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()
