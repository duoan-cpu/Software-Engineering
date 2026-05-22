import torch
import torch.nn as nn
from torchvision import transforms, models
from PIL import Image
import json
import argparse

def load_model(model_path, class_indices_path, device):
    # 加载类别映射
    with open(class_indices_path, 'r', encoding='utf-8') as f:
        idx_to_class = json.load(f)
    num_classes = len(idx_to_class)

    # 构建模型
    model = models.mobilenet_v3_small(weights=None)
    in_features = model.classifier[3].in_features
    model.classifier[3] = nn.Linear(in_features, num_classes)
    model.load_state_dict(torch.load(model_path, map_location=device))
    model.to(device)
    model.eval()
    return model, idx_to_class

def preprocess_image(image_path):
    transform = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406],
                             std=[0.229, 0.224, 0.225])
    ])
    image = Image.open(image_path).convert('RGB')
    return transform(image).unsqueeze(0)  # 增加 batch 维度

def predict(image_path, model, idx_to_class, device):
    input_tensor = preprocess_image(image_path).to(device)
    with torch.no_grad():
        outputs = model(input_tensor)
        probabilities = torch.nn.functional.softmax(outputs, dim=1)
        conf, pred_idx = torch.max(probabilities, 1)
    class_name = idx_to_class[str(pred_idx.item())]
    return class_name, conf.item()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', required=True, help='待预测图片路径')
    parser.add_argument('--model', default='utils/model/best_model.pth')
    parser.add_argument('--class_indices', default='utils/model/class_indices.json')
    args = parser.parse_args()

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model, idx_to_class = load_model(args.model, args.class_indices, device)
    class_name, confidence = predict(args.image, model, idx_to_class, device)
    print(f"预测类别: {class_name}, 置信度: {confidence:.4f}")
