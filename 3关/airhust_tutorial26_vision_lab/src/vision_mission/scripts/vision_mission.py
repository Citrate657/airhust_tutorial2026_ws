#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys

# catkin_install_python 的中继脚本从 devel/lib 启动，sys.path[0] 不是源码目录，
# 显式把脚本所在目录（scripts/）加进来，保证 detectors 可导入。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rospy
from cv_bridge import CvBridge, CvBridgeError
from detectors import create_detector
from sensor_msgs.msg import Image
from std_msgs.msg import String


class VisionMission:
    def __init__(self):
        self.task = rospy.get_param("~task", 1)
        options = {}
        if self.task == 5:
            options = {
                "model_path": rospy.get_param("~model_path"),
                "conf": rospy.get_param("~conf", 0.50),
                "device": rospy.get_param("~device", "cpu"),
            }
        # 启动时选定识别器；相机回调只接收图像并调用统一的 detect 接口。
        self.detect = create_detector(self.task, **options)
        self.bridge = CvBridge()
        self.result_pub = rospy.Publisher("/vision/result", String, queue_size=1)
        self.image_sub = rospy.Subscriber(
            rospy.get_param("~image_topic", "/usb_cam/image_raw"), Image, self.image_cb,
            queue_size=1, buff_size=2 ** 22,
        )
        rospy.loginfo("vision node ready, task=%d", self.task)

    def image_cb(self, msg):
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
        except CvBridgeError as error:
            rospy.logwarn_throttle(5, str(error))
            self.result_pub.publish(String(data=""))
            return
        # 未识别到也发空串，让控制节点能把这帧视为不匹配。
        result = self.detect(frame)
        self.result_pub.publish(String(data=result if result is not None else ""))
        if result is not None:
            rospy.loginfo_throttle(2, "task %d detected: %s", self.task, result)


if __name__ == "__main__":
    rospy.init_node("vision_mission")
    vision = VisionMission()
    rospy.spin()
