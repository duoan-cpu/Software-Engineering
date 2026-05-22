import os
import random
from PIL import Image, ImageEnhance, ImageOps
import numpy as np
from tqdm import tqdm

# 配置
RAW_DATA_DIR = "data/raw"
AUG_DATA_DIR = "data/augmented"
TARGET_SAMPLES_PER_CLASS = 500   # 每个类别目标样本数（原始+增强）
IMG_SIZE = (224, 224)            # 模型输入尺寸

# 确保输出目录存在
os.makedirs(AUG_DATA_DIR, exist_ok=True)

def augment_image(image):
    """对PIL图像应用随机增强，返回增强后的图像"""
    # 随机旋转 (-30 ~ 30 度)
    angle = random.uniform(-30, 30)
    img = image.rotate(angle)

    # 随机水平翻转
    if random.random() > 0.5:
        img = ImageOps.mirror(img)

    # 随机色彩增强
    enhancer = ImageEnhance.Color(img)
    img = enhancer.enhance(random.uniform(0.8, 1.2))

    # 随机亮度增强
    enhancer = ImageEnhance.Brightness(img)
    img = enhancer.enhance(random.uniform(0.8, 1.2))

    # 随机对比度增强
    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(random.uniform(0.8, 1.2))

    # 随机裁剪并调整到固定尺寸（模拟不同拍摄距离）
    w, h = img.size
    crop_scale = random.uniform(0.8, 1.0)
    crop_w, crop_h = int(w * crop_scale), int(h * crop_scale)
    left = random.randint(0, w - crop_w)
    top = random.randint(0, h - crop_h)
    img = img.crop((left, top, left + crop_w, top + crop_h))
    img = img.resize(IMG_SIZE, Image.BILINEAR)

    return img

def main():
    class_names = sorted([d for d in os.listdir(RAW_DATA_DIR)
                         if os.path.isdir(os.path.join(RAW_DATA_DIR, d))])
    print("发现类别:", class_names)

    for cls in class_names:
        cls_raw_dir = os.path.join(RAW_DATA_DIR, cls)
        cls_aug_dir = os.path.join(AUG_DATA_DIR, cls)
        os.makedirs(cls_aug_dir, exist_ok=True)

        # 读取所有原始图片
        image_files = [f for f in os.listdir(cls_raw_dir)
                       if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
        if not image_files:
            print(f"警告: 类别 {cls} 中没有图片，跳过")
            continue

        print(f"处理类别: {cls}, 原始图片数: {len(image_files)}")

        # 先复制原始图片到增强目录（统一尺寸）
        for fname in tqdm(image_files, desc=f"复制原始 {cls}"):
            img_path = os.path.join(cls_raw_dir, fname)
            img = Image.open(img_path).convert('RGB')
            img = img.resize(IMG_SIZE, Image.BILINEAR)
            save_name = f"orig_{fname}"
            img.save(os.path.join(cls_aug_dir, save_name))

        # 计算需要生成的增强图片数量
        num_to_gen = max(0, TARGET_SAMPLES_PER_CLASS - len(image_files))
        if num_to_gen == 0:
            print(f"类别 {cls} 已达到目标数量，无需增强。")
            continue

        # 随机选择原始图片进行增强，直到达到目标数量
        generated = 0
        pbar = tqdm(total=num_to_gen, desc=f"增强 {cls}")
        while generated < num_to_gen:
            # 随机选一张原始图
            fname = random.choice(image_files)
            img_path = os.path.join(cls_raw_dir, fname)
            img = Image.open(img_path).convert('RGB')

            aug_img = augment_image(img)
            save_name = f"aug_{generated:04d}_{fname}"
            aug_img.save(os.path.join(cls_aug_dir, save_name))
            generated += 1
            pbar.update(1)
        pbar.close()

    print("数据增强完成！")

if __name__ == "__main__":
    main()
