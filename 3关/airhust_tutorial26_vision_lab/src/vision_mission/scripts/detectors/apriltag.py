#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import cv2
import numpy as np

FAMILY = "36h11"


# 仿真用的标签族由场景靶面决定，不沿用离线样图的 25h9。
def create_detector():
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11)
    detector = cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters())

    def detect(frame):
        results = detect_tags(frame, detector)
        return str(results[0]["id"]) if results else None

    return detect


def detect_tags(image, detector):
    """检测图里所有标签。

    返回 [{"id": int, "center": (cx, cy), "corners": np.ndarray(4, 2)}, ...]，
    corners 的顺序是左上、右上、右下、左下。
    """
    results = []
    # 识别所有 AprilTag
    corners, ids, _ = detector.detectMarkers(image)
    if ids is None:
        return results
    for tag_id, marker in zip(ids.flat, corners):
        points = np.asarray(marker).reshape(4, 2)
        result = {"id": int(tag_id), "center": points.mean(axis=0), "corners": points}
        results.append(result)
    return results
