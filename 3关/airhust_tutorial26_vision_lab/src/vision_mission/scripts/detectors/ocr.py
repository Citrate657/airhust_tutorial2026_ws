#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import cv2
import pytesseract

LANG = "eng"
# 仿真靶标是一行字，故使用 PSM 7；离线两行样图用 PSM 6。
PSM = 7
SCALE = 2.0

def crop_text_pad(gray):
    """Find the bright pad and exclude its outer edge from OCR."""
    _, bright = cv2.threshold(gray, 210, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(bright, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    pad = max(contours, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(pad)
    if min(w, h) < 40 or cv2.contourArea(pad) < 0.55 * w * h:
        return None
    # 略向内缩，避免把靶面边线交给 OCR。
    margin = max(2, min(w, h) // 20)
    return gray[y + margin:y + h - margin, x + margin:x + w - margin]

def preprocess(gray):
    """把图处理成 tesseract 喜欢的样子。

    放大让字占更多像素，模糊压掉噪点，Otsu 找出黑白分界。
    """
    resized = cv2.resize(gray, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC)
    blurred = cv2.GaussianBlur(resized, (3, 3), 0)
    _, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return binary


def read_text(image):
    """调 tesseract 读出图里的文字，返回字符串。

    image 最好是预处理过的灰度图或二值图。
    --psm 6 表示整张图当成一块文本，适合这种几行字的图。
    """
    config = f"--psm {PSM}"
    text = ""
    # 开始填空
    # 调用 tesseract 识别文字
    text = pytesseract.image_to_string(image, LANG, config)
    # 结束填空
    return text

def create_detector():
    try:
        pytesseract.get_tesseract_version()
    except pytesseract.TesseractNotFoundError:
        raise RuntimeError("找不到 tesseract。请先安装：sudo apt install tesseract-ocr")

    def detect(frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        pad = crop_text_pad(gray)
        if pad is None:
            return None
        text = read_text(preprocess(pad))
        return next((line.strip() for line in text.splitlines() if line.strip()), None)

    return detect
