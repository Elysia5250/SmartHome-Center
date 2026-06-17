"""
手势识别模块
使用 MediaPipe Hands 检测双手关键点并识别预设手势

手势映射（基于左右手区分）：
  基准状态：双手均为握拳
  - 右手张开手掌 → 开关灯
  - 左手张开手掌 → 开关窗帘
  - 右手食指朝上 → 开关电视
  - 左手食指朝上 → 开关空调

触发规则：仅当手势从"握拳"切换到具体手势时触发，不重复触发
"""

import threading
import time
from typing import Optional, Callable
from datetime import datetime

import cv2
import mediapipe as mp
import numpy as np


# 手势命令名称常量（格式: 手侧_手势）
GESTURE_R_OPEN_PALM = "R_open_palm"    # 右手张开 → 开关灯
GESTURE_L_OPEN_PALM = "L_open_palm"    # 左手张开 → 开关窗帘
GESTURE_R_INDEX_UP = "R_index_up"      # 右手食指上 → 开关电视
GESTURE_L_INDEX_UP = "L_index_up"      # 左手食指上 → 开关空调


class GestureRecognizer:
    """手势识别器：使用 MediaPipe 检测手势"""

    FIST = "fist"  # 基准状态：握拳

    def __init__(self, camera_id: int = 0, log_callback: Optional[Callable] = None):
        """
        初始化手势识别器
        :param camera_id: 摄像头ID
        :param log_callback: 日志回调
        """
        self.camera_id = camera_id
        self.log_callback = log_callback

        # MediaPipe 初始化（支持双手检测）
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5
        )

        # 摄像头相关
        self.cap = None
        self.is_running = False
        self.thread = None

        # 当前帧（用于 GUI 显示）
        self.current_frame = None
        self.current_frame_lock = threading.Lock()

        # 手势识别回调
        self.on_gesture: Optional[Callable[[str, float], None]] = None

        # 防抖：仅当手势从"握拳"切换到具体手势时触发一次
        self._last_hand_gestures = {}      # 手索引 -> 上次手势名
        self._triggered_gestures = set()   # 已触发过的(手索引, 手势)组合
        self._was_fist = {0: True, 1: True}  # 每只手是否处于握拳状态

        # 当前识别的状态（用于状态提示）
        self.current_gesture_text = "等待手势..."

    def _log(self, message: str, level: str = "info"):
        """输出日志"""
        if self.log_callback:
            self.log_callback(message, level)
        else:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] {message}")

    def _finger_extended(self, landmarks, finger_tip_idx, finger_pip_idx) -> bool:
        """判断手指是否伸直"""
        # 所有手指统一使用 y 坐标判断：指尖在关节上方时为伸直
        # 这种方式对镜像图像更稳定，不依赖左右手判断
        return landmarks[finger_tip_idx].y < landmarks[finger_pip_idx].y

    def _is_fist(self, landmarks) -> bool:
        """判断是否为握拳：所有手指均弯曲"""
        thumb_ext = self._finger_extended(landmarks, 4, 3)
        index_ext = self._finger_extended(landmarks, 8, 6)
        middle_ext = self._finger_extended(landmarks, 12, 10)
        ring_ext = self._finger_extended(landmarks, 16, 14)
        pinky_ext = self._finger_extended(landmarks, 20, 18)
        return not (thumb_ext or index_ext or middle_ext or ring_ext or pinky_ext)

    def _is_open_palm(self, landmarks) -> bool:
        """判断是否为手掌张开：主要手指伸直（放宽要求，提高识别率）"""
        thumb_ext = self._finger_extended(landmarks, 4, 3)
        index_ext = self._finger_extended(landmarks, 8, 6)
        middle_ext = self._finger_extended(landmarks, 12, 10)
        ring_ext = self._finger_extended(landmarks, 16, 14)
        # 放宽条件：只要拇指+3个手指伸直即判定为张开，提高识别率
        return thumb_ext and index_ext and middle_ext and ring_ext


    def _is_index_up(self, landmarks) -> bool:
        """判断食指朝上：食指伸直，其他主要手指弯曲"""
        index_ext = self._finger_extended(landmarks, 8, 6)
        middle_ext = self._finger_extended(landmarks, 12, 10)
        ring_ext = self._finger_extended(landmarks, 16, 14)
        pinky_ext = self._finger_extended(landmarks, 20, 18)
        # 只要食指伸直，中指、无名指、小指弯曲即可
        return index_ext and not middle_ext and not ring_ext and not pinky_ext

    def _classify_hand_gesture(self, landmarks) -> Optional[str]:
        """对手部关键点进行分类，返回手势名称或 None"""
        if landmarks is None:
            return None

        # 1. 检查握拳（基准状态）
        if self._is_fist(landmarks):
            return self.FIST

        # 2. 检查手掌张开
        if self._is_open_palm(landmarks):
            return "open_palm"

        # 3. 检查食指朝上
        if self._is_index_up(landmarks):
            return "index_up"

        return None

    def _determine_hand_side(self, hand_landmarks, image_width) -> str:
        """判断左右手：根据手腕相对图像中心的位置"""
        wrist_x = hand_landmarks.landmark[0].x
        # 前置摄像头镜像场景下：用户看到的右手在画面右侧（x>0.5），左手在画面左侧（x<0.5）
        if wrist_x < 0.5:
            return "L"  # 画面左侧 = 用户的左手
        else:
            return "R"  # 画面右侧 = 用户的右手

    def _build_command_name(self, hand_side: str, gesture: str) -> str:
        """组合命令名：手侧_手势"""
        if gesture == self.FIST:
            return f"{hand_side}_fist"
        return f"{hand_side}_{gesture}"

    def _process_frame(self, frame):
        """处理单帧图像"""
        # 水平镜像翻转（摄像头预览更自然）
        frame = cv2.flip(frame, 1)

        # BGR 转 RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame.flags.writeable = False

        # 检测手部
        results = self.hands.process(rgb_frame)

        rgb_frame.flags.writeable = True

        img_h, img_w = frame.shape[:2]
        triggered_commands = []  # 本帧触发的命令列表

        # 处理检测到的手
        if results.multi_hand_landmarks:
            for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                # 绘制关键点连线
                self.mp_drawing.draw_landmarks(
                    frame,
                    hand_landmarks,
                    self.mp_hands.HAND_CONNECTIONS,
                    self.mp_drawing.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=4),
                    self.mp_drawing.DrawingSpec(color=(255, 0, 0), thickness=2)
                )

                # 判断左右手
                hand_side = self._determine_hand_side(hand_landmarks, img_w)
                # 分类手势
                gesture = self._classify_hand_gesture(hand_landmarks.landmark)

                if gesture:
                    cmd_name = self._build_command_name(hand_side, gesture)
                    hand_gesture_key = (idx, hand_side)

                    # 显示手势文本
                    display_text = f"{'右' if hand_side == 'R' else '左'}手: {gesture}"
                    cv2.putText(
                        frame, display_text,
                        (10, 30 + idx * 30), cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (0, 255, 0), 2, cv2.LINE_AA
                    )

                    # ===== 触发逻辑：仅当从握拳切换到具体手势时触发 =====
                    prev_gesture = self._last_hand_gestures.get(hand_gesture_key, self.FIST)

                    if gesture == self.FIST:
                        # 当前为握拳：重置该手的触发状态
                        self._was_fist[hand_gesture_key] = True
                        # 清除该手的已触发记录
                        keys_to_remove = [k for k in self._triggered_gestures
                                          if k.startswith(f"{hand_side}_")]
                        for k in keys_to_remove:
                            self._triggered_gestures.discard(k)
                    else:
                        # 当前为具体手势
                        if prev_gesture == self.FIST and cmd_name not in self._triggered_gestures:
                            # 从握拳切到具体手势，且未触发过 → 触发
                            triggered_commands.append((cmd_name, 0.85))
                            self._triggered_gestures.add(cmd_name)
                            self._was_fist[hand_gesture_key] = False
                        # 如果之前已经是这个手势（手没变），不触发

                    # 记录当前手势
                    self._last_hand_gestures[hand_gesture_key] = gesture

        else:
            # 未检测到手：重置所有状态
            self._last_hand_gestures.clear()
            self._triggered_gestures.clear()
            self._was_fist = {0: True, 1: True}

        # 更新当前帧
        with self.current_frame_lock:
            self.current_frame = frame

        # 触发回调
        for cmd, confidence in triggered_commands:
            self.current_gesture_text = f"检测到: {cmd}"
            if self.on_gesture:
                self.on_gesture(cmd, confidence)

        if not triggered_commands and not results.multi_hand_landmarks:
            pass  # 保持上次状态文本

    def _camera_worker(self):
        """摄像头工作线程"""
        try:
            self.cap = cv2.VideoCapture(self.camera_id, cv2.CAP_DSHOW)
            if not self.cap.isOpened():
                self._log("无法打开摄像头", "warning")
                self.is_running = False
                return

            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

            self._log("摄像头已启动", "success")

            while self.is_running:
                ret, frame = self.cap.read()
                if not ret:
                    self._log("无法读取摄像头画面", "warning")
                    break

                self._process_frame(frame)

        except Exception as e:
            self._log(f"摄像头异常: {e}", "warning")
        finally:
            if self.cap:
                self.cap.release()
                self.cap = None
            self._log("摄像头已关闭", "info")

    def start(self):
        """启动手势识别"""
        if self.is_running:
            self._log("手势识别已在运行", "info")
            return

        self.is_running = True
        self.thread = threading.Thread(target=self._camera_worker, daemon=True)
        self.thread.start()

    def stop(self):
        """停止手势识别"""
        self.is_running = False
        self._log("正在停止手势识别...", "info")

    def get_current_frame(self):
        """获取当前帧（用于 GUI 显示）"""
        with self.current_frame_lock:
            if self.current_frame is not None:
                return self.current_frame.copy()
            return None

    def cleanup(self):
        """清理资源"""
        self.stop()
        if self.hands:
            self.hands.close()