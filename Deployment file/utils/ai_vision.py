# utils/ai_vision.py
import os
import json
import random
import torch
import torch.nn as nn
from torchvision import transforms, models
from PIL import Image
from aip import AipImageClassify
from config import BAIDU_AI, CARBON_FACTORS

# ==================== 本地模型初始化 ====================
device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

with open('ai_model/class_indices.json', 'r', encoding='utf-8') as f:
    class_indices = json.load(f)
    idx_to_class = {int(k): v for k, v in class_indices.items()}
    CLASS_NAMES = list(idx_to_class.values())

print("当前类别列表:", CLASS_NAMES)

def load_model():
    model = models.mobilenet_v3_small(weights=None)
    num_features = model.classifier[3].in_features
    model.classifier[3] = nn.Linear(num_features, len(CLASS_NAMES))
    model.load_state_dict(torch.load('ai_model/best_model.pth', map_location=device, weights_only=True))
    model.to(device)
    model.eval()
    return model

try:
    model = load_model()
    print(f"[本地模型] 加载成功，类别数: {len(CLASS_NAMES)}，设备: {device}")
except Exception as e:
    print(f"[本地模型] 加载失败: {e}")
    model = None

transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

# ==================== 百度 AI 客户端 ====================
baidu_client = None
if BAIDU_AI.get('APP_ID') and BAIDU_AI.get('API_KEY') and BAIDU_AI.get('SECRET_KEY'):
    try:
        baidu_client = AipImageClassify(BAIDU_AI['APP_ID'], BAIDU_AI['API_KEY'], BAIDU_AI['SECRET_KEY'])
        print("[百度AI] 客户端初始化成功")
    except Exception as e:
        print(f"[百度AI] 初始化失败: {e}")

# ==================== 植物名到农事类型的映射表 ====================
PLANT_TO_FARMING = {
    '水稻': '秸秆还田', '小麦': '秸秆还田', '玉米': '秸秆还田', '大豆': '秸秆还田',
    '高粱': '秸秆还田', '谷子': '秸秆还田', '大麦': '秸秆还田', '燕麦': '秸秆还田',
    '耕地': '深翻', '农田': '深翻', '土地': '深翻', '土壤': '深翻',
    '水田': '灌溉', '灌溉': '灌溉', '水渠': '灌溉', '稻田': '灌溉',
    '幼苗': '播种', '种子': '播种', '秧苗': '播种', '发芽': '播种',
    '肥料': '施肥', '化肥': '施肥', '有机肥': '施肥', '堆肥': '施肥',
    '拖拉机': '耕地', '农机': '耕地', '翻地': '耕地', '犁': '耕地',
    '棉花': '秸秆还田', '油菜': '秸秆还田', '花生': '秸秆还田', '马铃薯': '秸秆还田',
    '甘薯': '秸秆还田', '甘蔗': '秸秆还田', '甜菜': '秸秆还田', '烟草': '秸秆还田',
    '蔬菜': '施肥', '果树': '施肥', '茶树': '施肥',
    '垂盆草': '生态养护',
}

SIMILAR_CASES = {
    '秸秆还田': ['80%的农户同时配合深翻作业', '可额外获得每亩0.01吨碳汇补贴'],
    '深翻': ['建议深度25-30cm效果最佳', '与秸秆还田组合固碳提升15%'],
    '灌溉': ['滴灌比漫灌节水30%', '减少稻田甲烷排放'],
    '耕地': ['保护性耕作可减少土壤碳流失', '免耕播种机推荐使用'],
    '播种': ['免耕播种可减少土壤扰动', '推荐使用精量播种技术'],
    '施肥': ['有机肥替代30%化肥可降低N₂O排放', '控释肥提高利用率'],
    '生态养护': ['保护野生植物，维持生物多样性', '可申报生态碳汇项目'],
}

LOCAL_SUGGESTIONS = {
    '秸秆还田': '建议配合深翻作业，加速秸秆腐解，固碳效果提升约15%。',
    '深翻': '建议深度控制在25-30cm，减少土壤团聚体破坏。',
    '灌溉': '识别为传统漫灌，建议改用滴灌，可减少30%用水并降低甲烷排放。',
    '耕地': '常规翻耕，建议结合保护性耕作减少土壤碳流失。',
    '播种': '播种作业正常，建议采用免耕播种机进一步减少扰动。',
    '施肥': '化肥施用，建议部分替换为有机肥或控释肥以降低N₂O排放。',
    '生态养护': '该植物非农作物，建议保护原生植被，增加生态系统碳汇。',
}

def analyze_farming_image(image_path):
    # ---------- 1. 百度AI获取植物名 ----------
    plant_name = None
    baidu_success = False
    baidu_confidence = 0.0

    if baidu_client is not None:
        try:
            with open(image_path, 'rb') as f:
                image_data = f.read()
            baidu_result = baidu_client.plantDetect(image_data)
            print(f"[百度AI] 原始返回: {baidu_result}")
            if 'result' in baidu_result and len(baidu_result['result']) > 0:
                best = baidu_result['result'][0]
                plant_name = best.get('name', '未知植物')
                baidu_confidence = best.get('score', 0.0)
                # 只有非“非植物”才认为是有效植物名
                if plant_name not in ['非植物', '未知植物']:
                    baidu_success = True
                    print(f"[百度AI] 有效识别，植物名: {plant_name}, 置信度: {baidu_confidence}")
                else:
                    print(f"[百度AI] 识别为非植物，忽略植物名，将使用本地模型")
        except Exception as e:
            print(f"[百度AI] 调用失败: {e}")

    # ---------- 2. 确定农事类型（优先百度映射，否则本地模型）----------
    predicted_class = None
    confidence = 0.0
    model_type = 'unknown'

    if baidu_success and plant_name:
        # 尝试根据植物名映射
        for key, value in PLANT_TO_FARMING.items():
            if key in plant_name:
                predicted_class = value
                confidence = baidu_confidence
                model_type = 'baidu_mapped'
                break
        if predicted_class is None:
            # 未映射到，使用启发式规则
            if any(kw in plant_name for kw in ['稻', '麦', '玉米', '大豆', '高粱', '谷子']):
                predicted_class = '秸秆还田'
            elif any(kw in plant_name for kw in ['菜', '果', '茶']):
                predicted_class = '施肥'
            else:
                predicted_class = '生态养护'
            confidence = baidu_confidence
            model_type = 'baidu_heuristic'
        print(f"[映射] 植物名 '{plant_name}' -> 农事类型 '{predicted_class}'")

    # 如果百度未能提供有效农事类型，则使用本地模型
    if predicted_class is None:
        if model is not None:
            try:
                img = Image.open(image_path).convert('RGB')
                img_tensor = transform(img).unsqueeze(0).to(device)
                with torch.no_grad():
                    outputs = model(img_tensor)
                    probabilities = torch.nn.functional.softmax(outputs, dim=1)
                    conf, pred_idx = torch.max(probabilities, 1)
                    confidence = conf.item()
                    predicted_class = idx_to_class[pred_idx.item()]
                model_type = 'local_model'
                print(f"[本地模型] 预测结果: {predicted_class} (置信度: {confidence:.4f})")
            except Exception as e:
                print(f"[本地模型] 推理出错: {e}")

    # 最终降级：随机选择
    if predicted_class is None:
        predicted_class = random.choice(list(CARBON_FACTORS.keys()))
        confidence = 0.0
        model_type = 'fallback_random'
        print(f"[降级] 随机选择农事类型: {predicted_class}")

    # ---------- 3. 碳汇与合规性 ----------
    carbon_benefit = CARBON_FACTORS.get(predicted_class, 0.0)
    if carbon_benefit >= 0.01:
        compliance = '优秀（高固碳）'
    elif carbon_benefit > 0:
        compliance = '合规'
    elif carbon_benefit == 0:
        compliance = '中性'
    else:
        compliance = '需改进（碳排放）'

    # ---------- 4. 建议生成 ----------
    if baidu_success and plant_name:
        suggestion = LOCAL_SUGGESTIONS.get(predicted_class)
        if suggestion:
            suggestion = f"识别到{plant_name}，" + suggestion[0].lower() + suggestion[1:]
        else:
            suggestion = f"识别到{plant_name}，建议{predicted_class}以提升碳汇效益。"
    else:
        suggestion = LOCAL_SUGGESTIONS.get(predicted_class, '请根据实际情况选择合适的低碳农事操作。')

    similar_cases = SIMILAR_CASES.get(predicted_class, ['暂无推荐案例'])
    future_potential = round(carbon_benefit * random.uniform(1.2, 1.5), 4)

    # 最终返回的植物名：优先使用百度返回的有效植物名，否则使用本地模型预测的类别名
    display_plant = plant_name if baidu_success else predicted_class

    return {
        'activity': predicted_class,
        'carbon_benefit_per_mu': carbon_benefit,
        'compliance': compliance,
        'suggestion': suggestion,
        'plant_name': display_plant,
        'confidence': round(confidence, 4),
        'similar_cases': similar_cases,
        'future_potential': future_potential,
        'model_type': model_type
    }
