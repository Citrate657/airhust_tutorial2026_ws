"""Run with the vision VM's Python: python3 -m unittest discover -s test."""

from pathlib import Path
import sys
import unittest

import cv2
import numpy as np

PACKAGE = Path(__file__).resolve().parents[1]
MODELS = PACKAGE.parent / "lab_vision_sim_task4" / "models"
EVAL = PACKAGE / "training/task5/realscene/logo_data/gazebo_eval"
sys.path.insert(0, str(PACKAGE / "scripts"))

from detectors import create_detector
from detectors.apriltag import detect_tags


# 用静态样图检查每个 detect 的返回值，不依赖 ROS 或 Gazebo。
class DetectorTests(unittest.TestCase):
    def setUp(self):
        self.blank = np.full((480, 640, 3), 178, dtype=np.uint8)

    def read(self, path):
        image = cv2.imread(str(path))
        self.assertIsNotNone(image, str(path))
        return image

    def fixture(self, model, file):
        return self.read(MODELS / model / "materials/textures" / file)

    def test_color(self):
        detect = create_detector(1)
        self.assertIsNone(detect(self.blank))
        frame = self.blank.copy()
        frame[160:240, 200:280] = (0, 0, 255)
        self.assertEqual(detect(frame), "red")

    def test_qr(self):
        detect = create_detector(2)
        self.assertIsNone(detect(self.blank))
        result = detect(self.fixture("qr_pad", "qr.png"))
        self.assertIsInstance(result, str)
        self.assertTrue(result)

    def test_apriltag(self):
        detect = create_detector(3)
        self.assertIsNone(detect(self.blank))
        self.assertEqual(detect(self.fixture("tag_pad", "tag36h11_1.png")), "1")
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11)
        marker = cv2.aruco.generateImageMarker(dictionary, 0, 100)
        frame = self.blank.copy()
        frame[60:160, 60:160] = marker[..., None]
        self.assertEqual(detect(frame), "0")
        frame[200:300, 200:300] = cv2.aruco.generateImageMarker(dictionary, 2, 100)[..., None]
        detector = cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters())
        self.assertEqual({tag["id"] for tag in detect_tags(frame, detector)}, {0, 2})

    def test_ocr(self):
        detect = create_detector(4)
        # The texture is rotated for Gazebo's plane UV mapping.
        frame = cv2.rotate(self.fixture("text_pad", "airhust_text.png"), cv2.ROTATE_90_COUNTERCLOCKWISE)
        self.assertEqual(detect(frame), "AIRHUST")

    def test_logo(self):
        detect = create_detector(5, model_path=PACKAGE / "models/best.pt")
        paths = sorted(EVAL.glob("*.png"))
        self.assertEqual(len(paths), 7)
        for path in paths:
            with self.subTest(frame=path.name):
                expected = None if path.stem == "empty_floor" else "logo"
                self.assertEqual(detect(self.read(path)), expected)

    def test_unknown_task(self):
        with self.assertRaises(ValueError):
            create_detector(6)
