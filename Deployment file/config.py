# config.py
import os

# 数据库配置 (Windows 身份验证)
DB_CONFIG = {
    'server': 'localhost\\SQLEXPRESS',   # 实例名
    'database': 'CarbonAgri',
    'autocommit': True,
    'trusted': True                      # Windows 身份验证
}

# Flask配置
SECRET_KEY = os.urandom(24).hex()
UPLOAD_FOLDER = os.path.join('static', 'uploads')
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB

# AI配置 (已填入真实Key)
DEEPSEEK_API_KEY = 'sk-d6d15148e2d5411e8c1b2d726a510b96'
DEEPSEEK_API_URL = 'https://api.deepseek.com/v1/chat/completions'

# 碳汇系数 (吨CO2e/亩/次)
CARBON_FACTORS = {
    '耕地': 0.002,
    '播种': 0.001,
    '施肥': -0.005,
    '灌溉': 0.001,
    '秸秆还田': 0.03,
    '深翻': 0.015
}
# 百度AI配置（请替换为您自己的API Key和Secret Key）
BAIDU_AI = {
    'APP_ID': '7660242',           # 应用列表中的AppID
    'API_KEY': 'JNxwTUAAMYFhZON5TaWImEIJ',         # 应用列表中的API Key
    'SECRET_KEY':'eLb7Fe3NrMS0Sd8m1gLFXc3XLpjOhOGF'    # 应用列表中的Secret Key
}
