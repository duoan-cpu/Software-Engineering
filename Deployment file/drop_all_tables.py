# drop_all_tables.py
import pyodbc
from config import DB_CONFIG

def drop_all_tables():
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE={DB_CONFIG['database']};"
        f"Trusted_Connection=yes;"
    )
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()
    
    # 按外键依赖顺序删除表（先删子表，再删主表）
    tables_to_drop = [
        'blockchain_records',
        'operation_logs',
        'notices',
        'farming_records',
        'users'
    ]
    
    for table in tables_to_drop:
        try:
            cursor.execute(f"DROP TABLE IF EXISTS {table}")
            print(f"✅ 表 {table} 已删除")
        except Exception as e:
            print(f"❌ 删除表 {table} 失败: {e}")
    
    conn.commit()
    cursor.close()
    conn.close()
    print("🎉 所有表删除完成！")

if __name__ == '__main__':
    drop_all_tables()
