#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import cv2
import numpy as np

COLOR_RANGES = {
    "red": ((0, 0, 150), (90, 90, 255)),
    "green": ((0, 150, 0), (90, 255, 90)),
    "blue": ((150, 0, 0), (255, 90, 90)),
}


def create_detector():
    return detect


# 仿真接口每帧只输出一个颜色；不把各轮廓的圆心传给飞控。
def detect(frame):
    best_name = None
    best_area = 0

    for name, (lower, upper) in COLOR_RANGES.items():
        mask = cv2.inRange(frame, np.array(lower), np.array(upper))
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for c in contours:
            area = cv2.contourArea(c)
            if area > 500 and area > best_area:
                best_area = area
                best_name = name

    return best_name
