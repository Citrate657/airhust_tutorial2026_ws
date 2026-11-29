#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import math
import os
import sys
from collections import deque
from threading import Lock
from typing import Any

# 保证从 devel/lib 中继启动时也能导入 scripts/ 下的模块（detectors/utils）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rosnode
import rospy
from mavros_msgs.msg import ExtendedState, PositionTarget, State
from mavros_msgs.srv import CommandBool, SetMode
from nav_msgs.msg import Odometry
from std_msgs.msg import String
from tf.transformations import euler_from_quaternion

altitude = 1.5
waypoints = [[1.0, -1.0], [1.0, 0.0], [1.0, 1.0]]
expect = ["red", "green", "blue"]


def param_float(name: str, default: float) -> float:
    """读取浮点参数。用 Any 接住 get_param 的宽联合类型，
    float() 既收窄类型供检查器识别，也做运行时校验。"""
    value: Any = rospy.get_param(name, default)
    return float(value)


setpoint_raw = PositionTarget()

# 飞控状态。
current_state = State()


def state_cb(msg):
    global current_state
    current_state = msg


# 里程计与起飞初始位置。
local_pos = Odometry()
roll = pitch = yaw = 0.0
init_position_x_take_off = 0.0
init_position_y_take_off = 0.0
init_position_z_take_off = 0.0
init_yaw_take_off = 0.0
flag_init_position = False

landed_state = None

def local_pos_cb(msg):
    global local_pos, roll, pitch, yaw
    global init_position_x_take_off, init_position_y_take_off
    global init_position_z_take_off, init_yaw_take_off, flag_init_position
    local_pos = msg
    q = msg.pose.pose.orientation
    roll, pitch, yaw = euler_from_quaternion([q.x, q.y, q.z, q.w])
    if flag_init_position == False and (local_pos.pose.pose.position.z != 0):
        init_position_x_take_off = local_pos.pose.pose.position.x
        init_position_y_take_off = local_pos.pose.pose.position.y
        init_position_z_take_off = local_pos.pose.pose.position.z
        init_yaw_take_off = yaw
        flag_init_position = True

def landed_state_cb(msg):
    global landed_state
    landed_state = msg.landed_state

# 起飞初始位置为平移原点的位置目标。
mission_pos_cruise_last_position_x = 0.0
mission_pos_cruise_last_position_y = 0.0
mission_pos_cruise_flag = False


def mission_pos_cruise(x, y, z, target_yaw, error_max):
    global mission_pos_cruise_flag
    global mission_pos_cruise_last_position_x, mission_pos_cruise_last_position_y
    if not mission_pos_cruise_flag:
        mission_pos_cruise_last_position_x = local_pos.pose.pose.position.x
        mission_pos_cruise_last_position_y = local_pos.pose.pose.position.y
        mission_pos_cruise_flag = True
    setpoint_raw.type_mask = 8 + 16 + 32 + 64 + 128 + 256 + 512 + 2048
    setpoint_raw.coordinate_frame = 1
    # 沿用第二关的方式，把相对起飞点的航点换算成里程计坐标。
    setpoint_raw.position.x = x + init_position_x_take_off
    setpoint_raw.position.y = y + init_position_y_take_off
    setpoint_raw.position.z = z + init_position_z_take_off
    setpoint_raw.yaw = target_yaw
    rospy.loginfo(
        "now (%.2f,%.2f,%.2f,%.2f) to ( %.2f, %.2f, %.2f, %.2f), init_pose(%.2f, %.2f, %.2f, %.2f)",
        local_pos.pose.pose.position.x,
        local_pos.pose.pose.position.y,
        local_pos.pose.pose.position.z,
        yaw * 180.0 / math.pi,
        x,
        y,
        z,
        target_yaw * 180.0 / math.pi,
        init_position_x_take_off,
        init_position_y_take_off,
        init_position_z_take_off,
        init_yaw_take_off * 180.0 / math.pi,
    )
    if (
        math.fabs(local_pos.pose.pose.position.x - x - init_position_x_take_off)
        < error_max
        and math.fabs(local_pos.pose.pose.position.y - y - init_position_y_take_off)
        < error_max
        and math.fabs(local_pos.pose.pose.position.z - z - init_position_z_take_off)
        < error_max
        and math.fabs(yaw - target_yaw) < 0.1
    ):
        rospy.loginfo("到达目标点，巡航点任务完成")
        mission_pos_cruise_flag = False
        return True
    return False


# 以首次调用时的当前位置为 XY 平移起点；不进行机体航向旋转。
current_position_cruise_last_position_x = 0.0
current_position_cruise_last_position_y = 0.0
current_position_cruise_flag = False


def current_position_cruise(x, y, z, target_yaw, error_max):
    global current_position_cruise_flag
    global \
        current_position_cruise_last_position_x, \
        current_position_cruise_last_position_y
    if not current_position_cruise_flag:
        current_position_cruise_last_position_x = local_pos.pose.pose.position.x
        current_position_cruise_last_position_y = local_pos.pose.pose.position.y
        current_position_cruise_flag = True
    # float p_xy = 0.8;
    setpoint_raw.type_mask = 8 + 16 + 32 + 64 + 128 + 256 + 512 + 2048
    setpoint_raw.coordinate_frame = 1
    setpoint_raw.position.x = x + current_position_cruise_last_position_x
    setpoint_raw.position.y = y + current_position_cruise_last_position_y
    setpoint_raw.position.z = z
    setpoint_raw.yaw = target_yaw
    rospy.loginfo(
        "now (%.2f,%.2f,%.2f,%.2f) to ( %.2f, %.2f, %.2f, %.2f)",
        local_pos.pose.pose.position.x,
        local_pos.pose.pose.position.y,
        local_pos.pose.pose.position.z,
        yaw * 180.0 / math.pi,
        x + current_position_cruise_last_position_x,
        y + current_position_cruise_last_position_y,
        z,
        target_yaw * 180.0 / math.pi,
    )
    if (
        math.fabs(
            local_pos.pose.pose.position.x - current_position_cruise_last_position_x - x
        )
        < error_max
        and math.fabs(
            local_pos.pose.pose.position.y - current_position_cruise_last_position_y - y
        )
        < error_max
        and math.fabs(local_pos.pose.pose.position.z - z) < error_max
        and math.fabs(yaw - target_yaw) < 0.1
    ):
        rospy.loginfo("到达目标点，巡航点任务完成")
        # current_position_cruise_flag = False;
        setpoint_raw.yaw_rate = 0.0  # 重置yaw_rate
        setpoint_raw.type_mask = 8 + 16 + 32 + 64 + 128 + 256 + 512 + 2048
        setpoint_raw.yaw = yaw  # 确保最终yaw角度正确
        return True
    return False


# 用飞控报告的触地和上锁状态确认降落，不用计时推断。
def landing_complete():
    return (
        current_state.connected
        and landed_state == ExtendedState.LANDED_STATE_ON_GROUND
        and not current_state.armed
    )


def stop_mission_vision():
    # 只停止配置指定的视觉节点，不会关闭 Gazebo 或 MAVROS。
    node = rospy.get_param("~vision_node_on_completion", "")
    if not node:
        return
    node = rospy.resolve_name(node)
    try:
        _, failed = rosnode.kill_nodes([node])
        if failed:
            rospy.logwarn("Could not find mission vision node to stop: %s", node)
    except rosnode.ROSNodeException as error:
        rospy.logwarn("Could not stop mission vision node %s: %s", node, error)


# 任务计时器
last_time = rospy.Time(0)
lib_time_init_flag = True


def lib_time_record_func(duration, current_time):
    # 静态变量，记录上次触发时间
    global lib_time_init_flag, last_time
    if lib_time_init_flag:
        last_time = current_time
        lib_time_init_flag = False  # 只在第一次调用时初始化
    elapsed = current_time - last_time
    # 如果已经过去超过 duration 秒，返回 True 并更新时间
    if elapsed.to_sec() >= duration:
        lib_time_init_flag = True
        return True
    return False


# 保持当前位置悬停。
hover_started = False
hover_last_time = rospy.Time(0)
hover_x = 0.0
hover_y = 0.0
hover_z = 0.0
hover_yaw = 0.0


def hover(time_duration):
    global hover_started, hover_last_time
    global hover_x, hover_y, hover_z, hover_yaw
    if not hover_started:
        hover_last_time = rospy.Time.now()
        hover_started = True
        hover_x = local_pos.pose.pose.position.x
        hover_y = local_pos.pose.pose.position.y
        hover_z = local_pos.pose.pose.position.z
        hover_yaw = yaw
    elapsed = rospy.Time.now() - hover_last_time
    setpoint_raw.type_mask = 8 + 16 + 32 + 64 + 128 + 256 + 512 + 2048
    setpoint_raw.coordinate_frame = 1
    setpoint_raw.position.x = hover_x
    setpoint_raw.position.y = hover_y
    setpoint_raw.position.z = hover_z
    setpoint_raw.yaw = hover_yaw
    rospy.loginfo(
        "Hovering at (%.2f, %.2f, %.2f) for %.2f seconds",
        hover_x,
        hover_y,
        hover_z,
        elapsed.to_sec(),
    )
    # 如果已经过去超过 time_duration 秒，返回 True 并重置状态
    if elapsed.to_sec() >= time_duration:
        hover_started = False  # Reset for next hover
        return True
    return False


# end header

# 全局变量定义
mission_num = 0
if_debug = 0
err_max = 0.2


def print_param():
    print("=== 控制参数 ===")
    print(f"err_max: {err_max}")
    print(f"altitude: {altitude}")
    print(f"waypoints: {waypoints}")
    print(f"expect: {expect}")
    print(f"if_debug: {if_debug}")
    if if_debug == 1:
        print("自动offboard")
    else:
        print("遥控器offboard")


# 图像回调与控制循环频率不同，用队列缓存最近收到、尚未处理的结果。
vision_results = deque(maxlen=20)
vision_lock = Lock()


def result_cb(msg):
    with vision_lock:
        vision_results.append(msg.data)


def take_vision_results():
    with vision_lock:
        results = list(vision_results)
        vision_results.clear()
    return results


def main():
    global mission_num, err_max, if_debug, lib_time_init_flag
    global altitude, waypoints, expect
    # 初始化ROS节点
    rospy.init_node("mission_control")

    # 订阅mavros相关话题
    rospy.Subscriber("mavros/state", State, state_cb, queue_size=10)
    rospy.Subscriber("/mavros/local_position/odom", Odometry, local_pos_cb, queue_size=10)
    rospy.Subscriber("/mavros/extended_state", ExtendedState, landed_state_cb, queue_size=10)

    # 订阅颜色检测话题
    rospy.Subscriber("/vision/result", String, result_cb, queue_size=1)

    # 发布无人机多维控制话题
    mavros_setpoint_pos_pub = rospy.Publisher(
        "/mavros/setpoint_raw/local", PositionTarget, queue_size=100
    )
    # 创建服务客户端
    # ros::ServiceClient arming_client = nh.serviceClient<mavros_msgs::CommandBool>("mavros/cmd/arming");
    # ros::ServiceClient set_mode_client = nh.serviceClient<mavros_msgs::SetMode>("mavros/set_mode");
    rospy.wait_for_service("mavros/set_mode")
    set_mode = rospy.ServiceProxy("mavros/set_mode", SetMode)
    rospy.wait_for_service("mavros/cmd/arming")
    arm = rospy.ServiceProxy("mavros/cmd/arming", CommandBool)

    # 设置话题发布频率，需要大于2Hz，飞控连接有500ms的心跳包
    rate = rospy.Rate(20)

    # 参数读取
    altitude = param_float("altitude", 1.5)
    err_max = param_float("err_max", 0.15)
    if_debug = param_float("if_debug", 1.0)
    _wp: Any = rospy.get_param("waypoints", [[1.0, -1.0], [1.0, 0.0], [1.0, 1.0]])
    waypoints = [[float(p[0]), float(p[1])] for p in _wp]
    _expect: Any = rospy.get_param("expect", ["red", "green", "blue"])
    expect = [str(s) for s in _expect]
    print_param()

    if rospy.get_param("~auto_start", False):
        choice = 1                      # launch 启动：免交互直接开始
    else:
        try:
            choice = int(input("1 to go on , else to quit: "))
        except (ValueError, EOFError):  # EOFError 也兜住
            choice = 0
    if choice != 1:
        return 0

    rate.sleep()

    # 等待连接到飞控
    while not rospy.is_shutdown() and not current_state.connected:
        rate.sleep()
    # 定义客户端变量，设置为offboard模式
    # mavros_msgs::SetMode offb_set_mode;
    # offb_set_mode.request.custom_mode = "OFFBOARD"
    # resp = set_mode(custom_mode="OFFBOARD")
    # if resp.mode_sent:
    #   rospy.loginfo("Offboard enabled")

    # 定义客户端变量，请求无人机解锁
    # mavros_msgs::CommandBool arm_cmd;
    # arm_cmd.request.value = True
    # resp = arm(value=True)
    # if resp.success:
    #   rospy.loginfo("Vehicle armed")

    # 记录当前时间，并赋值给变量last_request
    last_request = rospy.Time.now()

    while not rospy.is_shutdown():
        if current_state.mode != "OFFBOARD" and (
            rospy.Time.now() - last_request > rospy.Duration(3)
        ):
            if if_debug == 1:
                if set_mode(custom_mode="OFFBOARD").mode_sent:
                    rospy.loginfo("Offboard enabled")
            else:
                rospy.loginfo("Waiting for OFFBOARD mode")
            last_request = rospy.Time.now()
        else:
            if not current_state.armed and (
                rospy.Time.now() - last_request > rospy.Duration(3)
            ):
                if arm(value=True).success:
                    rospy.loginfo("Vehicle armed")
                last_request = rospy.Time.now()
        # 当无人机到达起飞点高度后，悬停3秒后进入任务模式，提高视觉效果
        if math.fabs(
            local_pos.pose.pose.position.z - altitude
        ) < 0.2 and rospy.Time.now() - last_request > rospy.Duration(1):
            mission_num = 1
            last_request = rospy.Time.now()
            break

        mission_pos_cruise(0, 0, altitude, 0, err_max)
        mavros_setpoint_pos_pub.publish(setpoint_raw)
        rate.sleep()
    wp_index = 0
    stable_count = 0
    was_at_waypoint = False
    hover_since = None
    landing_request_at = None
    while not rospy.is_shutdown():
        rospy.logwarn_throttle(1.0, f"mission_num = {mission_num}")

        if mission_num == 1:  # 起飞
            if mission_pos_cruise(0, 0, altitude, 0, err_max):
                if lib_time_record_func(1.0, rospy.Time.now()):
                    mission_num = 2
                    last_request = rospy.Time.now()
            elif rospy.Time.now() - last_request >= rospy.Duration(3):
                mission_num = 2
                last_request = rospy.Time.now()
                lib_time_init_flag = True
        elif mission_num == 2:
            x, y = waypoints[wp_index]
            at_waypoint = mission_pos_cruise(x, y, altitude, 0.0, err_max)
            results = take_vision_results()
            # 第一次进入航点容差时丢弃已积压的结果，只统计后续到达的消息。
            if not at_waypoint or not was_at_waypoint:
                stable_count = 0
            else:
                expected = expect[wp_index]
                for result in results:
                    matched = bool(result) if expected == "*" else result == expected
                    # 计数的是连续匹配的视觉消息，不是 20 Hz 控制循环次数。
                    stable_count = stable_count + 1 if matched else 0
                if stable_count >= 5:
                    rospy.loginfo("%s", results[-1])
                    wp_index += 1
                    stable_count = 0
                    at_waypoint = False
                    if wp_index >= len(waypoints):
                        mission_num = 4
            was_at_waypoint = at_waypoint
        elif mission_num == 4:  # 悬停
            x, y = waypoints[-1]
            if mission_pos_cruise(x, y, altitude, 0.0, err_max):
                now = rospy.Time.now()
                if hover_since is None:
                    hover_since = now
                # 要求在末航点容差内连续保持 3 秒；飞出容差会重新计时。
                elif now - hover_since >= rospy.Duration(3):
                    mission_num = 5
            else:
                hover_since = None
        elif mission_num == 5:  # 降落
            if landing_complete():
                rospy.loginfo("Landing complete: PX4 reports on ground and disarmed.")
                stop_mission_vision()
                return 0
            if current_state.mode != "AUTO.LAND" and current_state.armed:
                now = rospy.Time.now()
                if landing_request_at is None or now - landing_request_at >= rospy.Duration(1):
                    landing_request_at = now
                    try:
                        if not set_mode(custom_mode="AUTO.LAND").mode_sent:
                            rospy.logwarn_throttle(5, "PX4 did not accept AUTO.LAND request")
                    except rospy.ServiceException as error:
                        rospy.logwarn_throttle(5, "AUTO.LAND request failed: %s", error)
            rospy.loginfo_throttle(
                5, "Waiting for landing: mode=%s landed_state=%s armed=%s",
                current_state.mode, landed_state, current_state.armed,
            )

        # Keep the last hover target until PX4 takes over the descent.
        if mission_num != 5 or current_state.mode == "OFFBOARD":
            mavros_setpoint_pos_pub.publish(setpoint_raw)
        rate.sleep()
    return 0


if __name__ == "__main__":
    main()
