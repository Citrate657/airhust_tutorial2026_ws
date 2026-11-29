#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path

CONF = 0.50
IOU = 0.45

def load_model(weights):
    """加载 ultralytics 模型

    """
    try:
        from ultralytics import YOLO
    except ImportError:
        raise ImportError("没装 ultralytics，先执行 pip install ultralytics")

    if not Path(weights).is_file():
        raise FileNotFoundError(f"找不到权重文件: {weights}")

    return YOLO(str(weights))


def detect_objects(model, image, conf=CONF, iou=IOU, device="cpu", classes=None):
    """跑一次推理，返回检测结果列表。

    每一项是 dict：
        cls_id   类别编号
        cls_name 类别名
        conf     置信度
        xyxy     左上右下像素坐标 (x1, y1, x2, y2)
        center   中心点归一化坐标 (cx, cy)，都在 0 到 1 之间
    """

    detections = []
    # 开始填空
    # 获取图片尺寸
    height, width = image.shape[:2]
    # 推理
    results = model.predict(
        source=image, imgsz=640, conf=conf, iou=iou, device=device,
        classes=classes, verbose=False,
    )
    # 拿到一张图的结果
    result = results[0]
    # 检测框
    boxes = result.boxes
    # 遍历检测框
    for i in range(len(boxes)):
        # 取四个坐标
        xyxy = boxes.xyxy[i].tolist()
        # 计算中心点归一化坐标
        cx = (xyxy[0] + xyxy[2]) / 2 / width
        cy = (xyxy[1] + xyxy[3]) / 2 / height
        # 封装中心点归一化坐标
        center = (cx, cy)
        # 封装检测结果
        cls_id = int(boxes.cls[i].item())
        detection = {"cls_id": cls_id,
                     "cls_name": result.names[cls_id],
                     "conf": boxes.conf[i].item(),
                     "xyxy": xyxy,
                     "center": center}
        # 追加至结果list
        detections.append(detection)
    # 结束填空

    return detections

# 权重启动时只加载一次；逐帧推理后只给任务节点一个类别结果。
def create_detector(*, model_path, conf=CONF, iou=IOU, device="cpu"):
    model = load_model(model_path)
    classes = [i for i, name in model.names.items() if name == "airhust_logo"]
    if not classes:
        raise ValueError("Weights do not contain the airhust_logo class")

    def detect(frame):
        return "logo" if detect_objects(model, frame, conf, iou, device, classes) else None

    return detect
