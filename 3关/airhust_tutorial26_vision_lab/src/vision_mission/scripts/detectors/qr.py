#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import cv2


def decode_qr(image, detector):
    """解一张图里的所有二维码。

    返回 [{"text": str, "points": np.ndarray(4, 2)}, ...]。
    points 是二维码四个角的像素坐标，顺序是左上、右上、右下、左下。
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    results = []

    # 开始填空
    # 识别所有二维码
    found, text, points, _ = detector.detectAndDecodeMulti(gray)
    if not found or points is None:
        text, points, _ = detector.detectAndDecode(gray)
        return [{"text": text, "points": points.reshape(4, 2)}] if text and points is not None else []
    for i in range(len(text)):
        # 封装每个二维码的数据
        result = {"text": text[i], "points": points[i]}
        # 追加至结果list
        results.append(result)
    # 结束填空

    return results


def create_detector():
    detector = cv2.QRCodeDetector()

    # 复用同一个 OpenCV 检测器，任务节点只消费解出的字符串。
    def detect(frame):
        return next((item["text"] for item in decode_qr(frame, detector) if item["text"]), None)

    return detect
