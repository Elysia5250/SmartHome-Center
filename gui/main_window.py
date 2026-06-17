"""
主窗口（PySide6）
Win11 风格半透明窗口 + 自定义标题栏 + 三栏布局
"""

import os
import sys
import threading
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QSizePolicy, QApplication
)
from PySide6.QtCore import Qt, QTimer, Signal, Slot, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QImage, QPixmap, QFont, QIcon, QColor

from gui.glass_window import GlassWindow
from gui.styles import Win11Colors, WINDOW_STYLE
from gui.device_panel import DevicePanel
from gui.log_panel import LogPanel
from modules.device_state import DeviceState
from modules.command_processor import CommandProcessor
from modules.voice_module import VoiceModule
from modules.gesture_module import GestureRecognizer
from modules.config_manager import ConfigManager


class TitleBar(QWidget):
    """Win11 风格自定义标题栏"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(40)
        self._drag_pos = None
        self._drag_offset = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 4, 0)
        layout.setSpacing(4)

        # 应用图标 + 标题
        self.title = QLabel("🏠 智能家居控制中心")
        self.title.setObjectName("titleLabel")
        layout.addWidget(self.title)

        # 自定义副标题（小字、不加粗）
        self.custom_label = QLabel("")
        self.custom_label.setObjectName("customSubtitle")
        layout.addWidget(self.custom_label)

        layout.addStretch()

        # 设置按钮
        self.settings_btn = QPushButton("⚙️")
        self.settings_btn.setObjectName("titleBtn")
        self.settings_btn.setFixedSize(40, 28)
        self.settings_btn.setToolTip("设置")
        layout.addWidget(self.settings_btn)

        # 主题切换按钮
        self.theme_btn = QPushButton("☀️")
        self.theme_btn.setObjectName("titleBtn")
        self.theme_btn.setFixedSize(40, 28)
        self.theme_btn.setToolTip("切换主题")
        layout.addWidget(self.theme_btn)

        # 最小化按钮
        self.min_btn = QPushButton("─")
        self.min_btn.setObjectName("titleBtn")
        self.min_btn.setFixedSize(40, 28)
        self.min_btn.clicked.connect(self._on_minimize)
        layout.addWidget(self.min_btn)

        # 关闭按钮
        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("closeBtn")
        self.close_btn.setFixedSize(36, 28)
        self.close_btn.clicked.connect(self._on_close)
        layout.addWidget(self.close_btn)

    def _on_minimize(self):
        window = self.window()
        if window and hasattr(window, 'animate_minimize'):
            window.animate_minimize()
        elif window:
            window.showMinimized()

    def _on_close(self):
        window = self.window()
        if window and hasattr(window, 'close'):
            window.close()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint()
            self._drag_offset = event.position().toPoint()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None:
            window = self.window()
            if window:
                new_pos = event.globalPosition().toPoint() - self._drag_offset
                window.move(new_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        self._drag_offset = None

    def mouseDoubleClickEvent(self, event):
        """双击标题栏最大化/还原"""
        window = self.window()
        if window:
            if window.isMaximized():
                window.showNormal()
            else:
                window.showMaximized()


class MainWindow(GlassWindow):
    """主窗口"""

    # 跨线程信号
    _log_signal = Signal(str, str)
    _voice_result_signal = Signal(str, float)
    _voice_command_signal = Signal(str, float, str, float)
    _gesture_result_signal = Signal(str, float)

    def __init__(self):
        super().__init__(width=1280, height=720,
                         bg_color=QColor(32, 32, 32, 230),
                         border_radius=12)
        self.setWindowTitle("智能家居控制中心")

        # 初始化核心模块
        self.config_manager = ConfigManager()
        self.device = DeviceState()
        self.cmd_processor = CommandProcessor(log_callback=self._log_signal.emit)
        self.voice_module = VoiceModule(log_callback=self._log_signal.emit, config_manager=self.config_manager)
        self.gesture = GestureRecognizer(log_callback=self._log_signal.emit)

        # 状态
        self._camera_running = True
        self._voice_listening = False
        self._gesture_running = False
        self._is_registering = False

        # 构建 UI（在连接信号之前，避免信号触发时 log_panel 还不存在）
        self._build_ui()

        # 连接信号到槽（必须在 _build_ui 之后）
        self._log_signal.connect(self._on_log_ui)
        self._voice_result_signal.connect(self._on_voice_result)
        self._voice_command_signal.connect(self._on_voice_command)
        self._gesture_result_signal.connect(self._on_gesture_result)

        # 回调（使用 Signal.emit 确保线程安全）
        self.voice_module.on_result = self._voice_result_signal.emit
        self.voice_module.on_command = self._voice_command_signal.emit
        self.gesture.on_gesture = self._gesture_result_signal.emit

        # 连接标题栏按钮
        self._title_bar.theme_btn.clicked.connect(self._toggle_theme)
        self._title_bar.settings_btn.clicked.connect(self._open_settings)
        self._is_dark_theme = True

        # 检查模型
        self._check_models()

        # 启动摄像头
        self._start_camera_timer()

    def _log(self, message: str, level: str = "info"):
        """线程安全的日志发送"""
        self._log_signal.emit(message, level)

    # ===== UI 构建 =====
    def _build_ui(self):
        # 主容器（在 GlassWindow 的半透明背景上绘制内容）
        central = QWidget()
        central.setObjectName("centralWidget")
        self._central_layout = QVBoxLayout(central)
        self._central_layout.setContentsMargins(10, 0, 10, 10)
        self._central_layout.setSpacing(0)

        # 标题栏
        self._title_bar = TitleBar()
        self._central_layout.addWidget(self._title_bar)

        # 内容区域
        content = QWidget()
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(0, 8, 0, 0)
        content_layout.setSpacing(10)

        # ===== 左栏：摄像头 + 控制按钮 =====
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        # 摄像头区域
        cam_card = QFrame()
        cam_card.setObjectName("card")
        cam_layout = QVBoxLayout(cam_card)
        cam_layout.setContentsMargins(12, 10, 12, 10)
        cam_layout.setSpacing(6)

        cam_title = QLabel("📷 摄像头预览")
        cam_title.setObjectName("subheading")
        cam_layout.addWidget(cam_title)

        self.camera_label = QLabel("等待摄像头启动...")
        self.camera_label.setAlignment(Qt.AlignCenter)
        self.camera_label.setMinimumSize(320, 200)
        self.camera_label.setStyleSheet(
            f"background-color: #1E1E1E; border-radius: 8px; color: {Win11Colors.TEXT_TERTIARY};"
        )
        cam_layout.addWidget(self.camera_label, 1)

        self.gesture_status = QLabel("手势状态: 等待启动")
        self.gesture_status.setStyleSheet(f"color: {Win11Colors.TEXT_TERTIARY}; font-size: 11px;")
        cam_layout.addWidget(self.gesture_status)

        left_layout.addWidget(cam_card, 3)

        # 控制按钮区域
        btn_card = QFrame()
        btn_card.setObjectName("card")
        btn_layout = QVBoxLayout(btn_card)
        btn_layout.setContentsMargins(12, 10, 12, 10)
        btn_layout.setSpacing(8)

        # 语音识别
        row1 = QHBoxLayout()
        row1.setSpacing(8)

        self.voice_btn = QPushButton("🎤 开始语音识别")
        self.voice_btn.setObjectName("accentBtn")
        self.voice_btn.setMinimumHeight(36)
        self.voice_btn.clicked.connect(self._toggle_voice)
        row1.addWidget(self.voice_btn)

        self.gesture_btn = QPushButton("✋ 开始手势识别")
        self.gesture_btn.setObjectName("successBtn")
        self.gesture_btn.setMinimumHeight(36)
        self.gesture_btn.clicked.connect(self._toggle_gesture)
        row1.addWidget(self.gesture_btn)

        btn_layout.addLayout(row1)

        # 状态标签
        row2 = QHBoxLayout()
        row2.setSpacing(8)

        self.voice_status = QLabel("语音: 未启动")
        self.voice_status.setStyleSheet(f"color: {Win11Colors.TEXT_TERTIARY}; font-size: 11px;")
        row2.addWidget(self.voice_status)

        self.gesture_status2 = QLabel("手势: 未启动")
        self.gesture_status2.setStyleSheet(f"color: {Win11Colors.TEXT_TERTIARY}; font-size: 11px;")
        row2.addWidget(self.gesture_status2)

        btn_layout.addLayout(row2)

        # 声纹注册
        self.register_btn = QPushButton("🔐 声纹注册（新用户）")
        self.register_btn.setObjectName("purpleBtn")
        self.register_btn.setMinimumHeight(36)
        self.register_btn.clicked.connect(self._register_speaker)
        btn_layout.addWidget(self.register_btn)

        left_layout.addWidget(btn_card)

        content_layout.addWidget(left, 4)

        # ===== 中间栏：设备面板 + 日志面板 =====
        center = QWidget()
        center_layout = QVBoxLayout(center)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(10)

        self.device_panel = DevicePanel()
        center_layout.addWidget(self.device_panel, 2)

        self.log_panel = LogPanel()
        center_layout.addWidget(self.log_panel, 1)

        content_layout.addWidget(center, 5)

        # ===== 右栏：操作说明 =====
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right_scroll.setMaximumWidth(260)
        right_scroll.setMinimumWidth(200)

        help_widget = QWidget()
        help_widget.setStyleSheet("background: transparent;")
        help_layout = QVBoxLayout(help_widget)
        help_layout.setContentsMargins(8, 4, 8, 4)
        help_layout.setSpacing(6)

        help_title = QLabel("📖 操作说明")
        help_title.setObjectName("subheading")
        help_layout.addWidget(help_title)

        # 手势控制说明
        gesture_h = QLabel("✋ 手势控制")
        gesture_h.setStyleSheet(f"color: {Win11Colors.TEXT_PRIMARY}; font-weight: bold; font-size: 13px;")
        help_layout.addWidget(gesture_h)

        gestures = [
            "🟢 右手张开  → 灯光开关",
            "🟢 左手张开  → 窗帘开关",
            "🔵 右手食指↑  → 电视开关",
            "🔵 左手食指↑  → 空调开关",
            "",
            "⚠️ 双手握拳为基准状态",
            "⚠️ 从握拳变手势触发一次",
            "⚠️ 保持手势不重复触发",
        ]
        for text in gestures:
            lbl = QLabel(text)
            lbl.setStyleSheet(f"color: {Win11Colors.TEXT_SECONDARY}; font-size: 11px;")
            lbl.setWordWrap(True)
            help_layout.addWidget(lbl)

        # 分隔线
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.HLine)
        sep1.setStyleSheet(f"background-color: {Win11Colors.BORDER_SUBTLE}; max-height: 1px;")
        help_layout.addWidget(sep1)

        # 语音控制说明
        voice_h = QLabel("🎤 语音控制")
        voice_h.setStyleSheet(f"color: {Win11Colors.TEXT_PRIMARY}; font-weight: bold; font-size: 13px;")
        help_layout.addWidget(voice_h)

        voice_cmds = [
            "🔆 「开灯」「关灯」",
            "🔆 「亮度加」「亮度减」",
            "❄️ 「打开空调」「关闭空调」",
            "❄️ 「调到26度」「26度」",
            "🪟 「打开窗帘」「关闭窗帘」",
            "📺 「打开电视」「关闭电视」",
            "",
            "🔐 首次使用先注册声纹",
            "🔐 语音控制需声纹验证",
        ]
        for text in voice_cmds:
            lbl = QLabel(text)
            lbl.setStyleSheet(f"color: {Win11Colors.TEXT_SECONDARY}; font-size: 11px;")
            lbl.setWordWrap(True)
            help_layout.addWidget(lbl)

        help_layout.addStretch()
        right_scroll.setWidget(help_widget)
        content_layout.addWidget(right_scroll, 2)

        self._central_layout.addWidget(content, 1)

        # 设置主布局
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(central)

        # 应用样式
        self.setStyleSheet(WINDOW_STYLE)

    # ===== 摄像头 =====
    def _start_camera_timer(self):
        self._camera_timer = QTimer(self)
        self._camera_timer.timeout.connect(self._update_camera_frame)
        self._camera_timer.start(50)

    def _update_camera_frame(self):
        if not self._camera_running:
            return
        try:
            if self._gesture_running:
                frame = self.gesture.get_current_frame()
                if frame is not None:
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    h, w, ch = frame_rgb.shape
                    bytes_per_line = ch * w
                    # 直接用 QImage，无需 PIL 中转
                    qimg = QImage(frame_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
                    pixmap = QPixmap.fromImage(qimg)
                    # 缩放
                    scaled = pixmap.scaled(
                        self.camera_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
                    self.camera_label.setPixmap(scaled)
            else:
                if self.camera_label.pixmap() is None or self.camera_label.pixmap().isNull():
                    self._show_placeholder()
        except Exception:
            pass

    def _show_placeholder(self):
        """显示摄像头占位画面"""
        pixmap = QPixmap(360, 240)
        pixmap.fill(QColor(30, 30, 30))
        self.camera_label.setPixmap(pixmap)

    # ===== 模型检查 =====
    def _check_models(self):
        self._log("正在检查模型文件...", "info")

        def check():
            vosk_ready, campplus_ready = self.voice_module.check_models()
            if vosk_ready:
                self.voice_module.init_vosk()
            if campplus_ready:
                self.voice_module.init_campplus()

        threading.Thread(target=check, daemon=True).start()

    # ===== 语音识别 =====
    def _toggle_voice(self):
        if self._voice_listening:
            self.voice_module.stop_listening()
            self._voice_listening = False
            self.voice_btn.setText("🎤 开始语音识别")
            self.voice_btn.setObjectName("accentBtn")
            self.voice_btn.style().unpolish(self.voice_btn)
            self.voice_btn.style().polish(self.voice_btn)
            self.voice_status.setText("语音: 已停止")
        else:
            if not self.voice_module._vosk_ready:
                self._log("Vosk 模型未加载，请先下载模型文件", "warning")
                return
            self.voice_module.start_listening()
            self._voice_listening = True
            self.voice_btn.setText("🛑 停止语音识别")
            self.voice_btn.setObjectName("dangerBtn")
            self.voice_btn.style().unpolish(self.voice_btn)
            self.voice_btn.style().polish(self.voice_btn)
            self.voice_status.setText("语音: 监听中...")

    # ===== 手势识别 =====
    def _toggle_gesture(self):
        if self._gesture_running:
            self.gesture.stop()
            self._gesture_running = False
            self.gesture_btn.setText("✋ 开始手势识别")
            self.gesture_btn.setObjectName("successBtn")
            self.gesture_btn.style().unpolish(self.gesture_btn)
            self.gesture_btn.style().polish(self.gesture_btn)
            self.gesture_status.setText("手势: 已停止")
            self.gesture_status2.setText("手势: 已停止")
        else:
            self.gesture.start()
            self._gesture_running = True
            self.gesture_btn.setText("🛑 停止手势识别")
            self.gesture_btn.setObjectName("dangerBtn")
            self.gesture_btn.style().unpolish(self.gesture_btn)
            self.gesture_btn.style().polish(self.gesture_btn)
            self.gesture_status.setText("手势: 运行中...")
            self.gesture_status2.setText("手势: 运行中...")

    # ===== 声纹注册 =====
    def _register_speaker(self):
        if self._is_registering:
            return
        if not self.voice_module._campplus_ready:
            self._log("CAM++ 声纹模型未加载，无法注册", "warning")
            return

        # 简单输入对话
        from PySide6.QtWidgets import QInputDialog
        user_id, ok = QInputDialog.getText(self, "声纹注册", "请输入用户名称（例如: admin）:")
        if not ok or not user_id.strip():
            return

        user_id = user_id.strip()
        self._is_registering = True
        self.register_btn.setEnabled(False)
        self.register_btn.setText("⏳ 录音中...")

        def register_thread():
            try:
                success = self.voice_module.register_speaker(user_id)
                if success:
                    self._log(f"用户 '{user_id}' 声纹注册完成", "success")
                else:
                    self._log(f"用户 '{user_id}' 声纹注册失败", "warning")
            finally:
                self._is_registering = False
                QTimer.singleShot(0, lambda: (
                    self.register_btn.setEnabled(True),
                    self.register_btn.setText("🔐 声纹注册（新用户）")
                ))

        threading.Thread(target=register_thread, daemon=True).start()

    # ===== 回调 =====
    @Slot(str, float)
    def _on_voice_result(self, text: str, confidence: float):
        self._log(f"语音识别: {text} (置信度: {confidence:.2f})", "info")

    @Slot(str, float, str, float)
    def _on_voice_command(self, text: str, confidence: float, user_id: str, auth_score: float):
        if auth_score >= 0.64:
            self._log(f"声纹验证通过: {user_id} (相似度: {auth_score:.2f})", "success")
        else:
            self._log(f"未授权用户，拒绝执行指令（相似度: {auth_score:.2f}）", "warning")
            return
        self.cmd_processor.process_voice_command(text, user=user_id, auth_score=auth_score, confidence=confidence)

    @Slot(str, float)
    def _on_gesture_result(self, gesture_name: str, confidence: float):
        try:
            self.cmd_processor.process_gesture_command(gesture_name, confidence)
        except Exception as e:
            self._log(f"手势处理异常: {e}", "error")

    @Slot(str, str)
    def _on_log_ui(self, message: str, level: str = "info"):
        self.log_panel.add_log(message, level)

    # ===== 主题切换 =====
    def _toggle_theme(self):
        """切换深色/浅色主题"""
        from gui.styles import get_theme_style, Win11Colors, Win11LightColors
        self._is_dark_theme = not self._is_dark_theme

        if self._is_dark_theme:
            self.set_bg_color(QColor(32, 32, 32, 230))
            self._title_bar.theme_btn.setText("☀️")
        else:
            self.set_bg_color(QColor(243, 243, 243, 230))
            self._title_bar.theme_btn.setText("🌙")

        self.setStyleSheet(get_theme_style(self._is_dark_theme))

    # ===== 设置对话框 =====
    def _open_settings(self):
        from gui.settings_dialog import SettingsDialog
        dlg = SettingsDialog(self, self.config_manager, self._log_signal.emit)
        dlg.exec()
        # 配置更新后同步自定义标题
        self._sync_custom_title()
        # 配置更新后通知语音模块
        if self.voice_module:
            self.voice_module.update_baidu_config()

    def _sync_custom_title(self):
        """同步自定义标题文字到标题栏"""
        title_text = self.config_manager.custom_title
        self._title_bar.custom_label.setText(title_text)
        # 如果没有文字，隐藏 label，避免占据空间
        self._title_bar.custom_label.setVisible(bool(title_text))

    # ===== 窗口关闭 =====
    def closeEvent(self, event):
        self._camera_running = False
        self._voice_listening = False
        self._gesture_running = False
        self._camera_timer.stop()

        try:
            self.gesture.cleanup()
        except Exception:
            pass
        try:
            self.voice_module.cleanup()
        except Exception:
            pass
        try:
            self.device_panel.cleanup()
        except Exception:
            pass

        super().closeEvent(event)
