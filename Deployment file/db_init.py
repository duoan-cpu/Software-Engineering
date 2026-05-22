# db_init.py
import pyodbc
from werkzeug.security import generate_password_hash
from config import DB_CONFIG

TABLES_SQL = """
-- 用户表
IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='users' AND xtype='U')
CREATE TABLE users (
    id INT IDENTITY(1,1) PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(256) NOT NULL,
    role VARCHAR(20) DEFAULT 'farmer',
    real_name NVARCHAR(50),
    id_card VARCHAR(18),
    plant_area DECIMAL(10,2),
    crop_type NVARCHAR(50),
    province NVARCHAR(20) NULL,              -- ✅ 新增省份字段
    is_verified INT DEFAULT 0,
    created_at DATETIME DEFAULT GETDATE()
);

-- 农事记录表
IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='farming_records' AND xtype='U')
CREATE TABLE farming_records (
    id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT FOREIGN KEY REFERENCES users(id),
    activity_type NVARCHAR(50) NOT NULL,
    activity_date DATE NOT NULL,
    description NVARCHAR(500),
    image_path NVARCHAR(255),
    signature_path NVARCHAR(255),
    carbon_amount DECIMAL(10,4) DEFAULT 0,
    status VARCHAR(20) DEFAULT 'pending',
    reject_reason NVARCHAR(500),
    admin_id INT NULL,
    created_at DATETIME DEFAULT GETDATE(),
    updated_at DATETIME
);

-- 通知公告表
IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='notices' AND xtype='U')
CREATE TABLE notices (
    id INT IDENTITY(1,1) PRIMARY KEY,
    title NVARCHAR(200) NOT NULL,
    content NTEXT NOT NULL,
    is_top INT DEFAULT 0,
    publisher_id INT FOREIGN KEY REFERENCES users(id),
    created_at DATETIME DEFAULT GETDATE(),
    updated_at DATETIME
);

-- 操作日志表
IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='operation_logs' AND xtype='U')
CREATE TABLE operation_logs (
    id INT IDENTITY(1,1) PRIMARY KEY,
    admin_id INT FOREIGN KEY REFERENCES users(id),
    action NVARCHAR(100),
    target_type NVARCHAR(50),
    target_id INT,
    details NTEXT,
    ip_address NVARCHAR(45),
    created_at DATETIME DEFAULT GETDATE()
);

-- 区块链存证表
IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='blockchain_records' AND xtype='U')
CREATE TABLE blockchain_records (
    id INT IDENTITY(1,1) PRIMARY KEY,
    record_id INT FOREIGN KEY REFERENCES farming_records(id),
    block_hash VARCHAR(64) NOT NULL,
    prev_hash VARCHAR(64),
    data_json NVARCHAR(MAX),
    created_at DATETIME DEFAULT GETDATE()
);
"""

def get_master_connection():
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE=master;"
        f"Trusted_Connection=yes;"
    )
    return pyodbc.connect(conn_str, autocommit=True)

def get_carbon_connection():
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE={DB_CONFIG['database']};"
        f"Trusted_Connection=yes;"
    )
    return pyodbc.connect(conn_str)

def create_database_if_not_exists():
    conn = get_master_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM sys.databases WHERE name = 'CarbonAgri'")
    if not cursor.fetchone():
        print("📦 数据库 CarbonAgri 不存在，正在创建...")
        cursor.execute("CREATE DATABASE CarbonAgri")
        print("✅ 数据库 CarbonAgri 创建成功！")
    else:
        print("ℹ️ 数据库 CarbonAgri 已存在")
    conn.close()

def init_database():
    try:
        create_database_if_not_exists()
        conn = get_carbon_connection()
        cursor = conn.cursor()
        print("✅ 数据库连接成功")
        cursor.execute(TABLES_SQL)
        conn.commit()
        print("✅ 数据表创建/检查完成")

        cursor.execute("SELECT COUNT(*) FROM users WHERE username='admin'")
        if cursor.fetchone()[0] == 0:
            pwd_hash = generate_password_hash('admin123')
            cursor.execute(
                "INSERT INTO users (username, password_hash, role, real_name, is_verified) VALUES (?, ?, ?, ?, ?)",
                ('admin', pwd_hash, 'admin', '系统管理员', 1)
            )
            conn.commit()
            print("✅ 默认管理员创建成功: admin / admin123")
        else:
            print("ℹ️ 管理员账号已存在")
        conn.close()
        print("🎉 数据库初始化全部完成！")
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        raise

if __name__ == '__main__':
    init_database()
