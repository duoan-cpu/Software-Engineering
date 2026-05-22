# utils/ai_assistant.py
import requests
from config import DEEPSEEK_API_KEY, DEEPSEEK_API_URL

def chat_with_carbon(user_message):
    """调用DeepSeek API进行对话"""
    if not DEEPSEEK_API_KEY or DEEPSEEK_API_KEY == 'sk-your-deepseek-api-key-here':
        return "碳碳提示：请先在config.py中配置有效的DeepSeek API Key哦~"
    
    headers = {
        'Authorization': f'Bearer {DEEPSEEK_API_KEY}',
        'Content-Type': 'application/json'
    }
    system_prompt = """你是“碳碳”，一个可爱的农业碳汇小助手，形象是一株绿色小草。
    你的知识范围：农业碳汇、低碳农事、碳交易政策、种植技术指导。
    回答要简洁、专业、亲切，适当使用表情符号。如果被问到无关问题，请礼貌地表示你专注于农业碳汇领域。"""
    
    payload = {
        'model': 'deepseek-chat',
        'messages': [
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': user_message}
        ],
        'temperature': 0.7,
        'max_tokens': 800
    }
    try:
        resp = requests.post(DEEPSEEK_API_URL, json=payload, headers=headers, timeout=15)
        if resp.status_code == 200:
            return resp.json()['choices'][0]['message']['content']
        else:
            return f"碳碳暂时无法回答，请稍后再试 (状态码: {resp.status_code})"
    except Exception as e:
        return f"碳碳开小差了~ 网络问题 ({str(e)[:50]})"
