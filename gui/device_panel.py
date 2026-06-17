"""
设备状态面板（PySide6）
显示灯光、空调、窗帘、电视等设备的实时状态与控制
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
    QCheckBox, QSlider, QScrollArea
)
from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, Property
from PySide6.QtGui import QColor, QPalette

from modules.device_state import DeviceState


def _lerp_color(c1: str, c2: str, t: float) -> str:
    """在两个 #RRGGBB 颜色之间插值"""
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


class DeviceCard(QFrame):
    """单个设备控制卡片"""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setMinimumHeight(80)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        # 设备标题
        self.title_label = QLabel(title)
        self.title_label.setObjectName("subheading")
        layout.addWidget(self.title_label)

        # 控制行（子类填充）
        self.control_layout = QHBoxLayout()
        self.control_layout.setSpacing(12)
        layout.addLayout(self.control_layout)

    def set_active(self, active: bool):
        """切换卡片激活状态样式"""
        self.setObjectName("cardActive" if active else "card")
        self.style().unpolish(self)
        self.style().polish(self)


class DevicePanel(QWidget):
    """设备状态面板组件"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.device = DeviceState()

        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(8)

        # 标题
        title = QLabel("🏠 设备控制面板")
        title.setObjectName("heading")
        main_layout.addWidget(title)

        # 滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        self._cards_layout = QVBoxLayout(scroll_content)
        self._cards_layout.setContentsMargins(0, 0, 4, 0)
        self._cards_layout.setSpacing(10)

        # ===== 灯光卡片 =====
        self.light_card = DeviceCard("💡 灯光")
        self.light_switch = QCheckBox("关闭")
        self.light_switch.setObjectName("switch")
        self.light_switch.toggled.connect(self._on_light_toggle)
        self.light_card.control_layout.addWidget(self.light_switch)

        self.light_brightness_label = QLabel("亮度: 50%")
        self.light_card.control_layout.addWidget(self.light_brightness_label)

        self.light_slider = QSlider(Qt.Horizontal)
        self.light_slider.setRange(0, 100)
        self.light_slider.setValue(50)
        self.light_slider.valueChanged.connect(self._on_light_slider)
        self.light_card.control_layout.addWidget(self.light_slider, 1)
        self._cards_layout.addWidget(self.light_card)

        # ===== 空调卡片 =====
        self.ac_card = DeviceCard("❄️ 空调")
        self.ac_switch = QCheckBox("关闭")
        self.ac_switch.setObjectName("switch")
        self.ac_switch.toggled.connect(self._on_ac_toggle)
        self.ac_card.control_layout.addWidget(self.ac_switch)

        self.ac_temp_label = QLabel("温度: 24℃")
        self.ac_card.control_layout.addWidget(self.ac_temp_label)

        self.ac_slider = QSlider(Qt.Horizontal)
        self.ac_slider.setRange(16, 30)
        self.ac_slider.setValue(24)
        self.ac_slider.valueChanged.connect(self._on_ac_slider)
        self.ac_card.control_layout.addWidget(self.ac_slider, 1)
        self._cards_layout.addWidget(self.ac_card)

        # ===== 窗帘卡片 =====
        self.curtain_card = DeviceCard("🪟 窗帘")
        self.curtain_switch = QCheckBox("关闭")
        self.curtain_switch.setObjectName("switch")
        self.curtain_switch.toggled.connect(self._on_curtain_toggle)
        self.curtain_card.control_layout.addWidget(self.curtain_switch)

        self.curtain_status_label = QLabel("")
        self.curtain_card.control_layout.addWidget(self.curtain_status_label)
        self.curtain_card.control_layout.addStretch()
        self._cards_layout.addWidget(self.curtain_card)

        # ===== 电视卡片 =====
        self.tv_card = DeviceCard("📺 电视")
        self.tv_switch = QCheckBox("关闭")
        self.tv_switch.setObjectName("switch")
        self.tv_switch.toggled.connect(self._on_tv_toggle)
        self.tv_card.control_layout.addWidget(self.tv_switch)

        self.tv_status_label = QLabel("")
        self.tv_card.control_layout.addWidget(self.tv_status_label)
        self.tv_card.control_layout.addStretch()
        self._cards_layout.addWidget(self.tv_card)

        self._cards_layout.addStretch()

        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll, 1)

        # 注册回调
        self.device.register_callback(self._on_device_state_changed)
        self._sync_ui()

    # ===== 控制事件 =====
    def _on_light_toggle(self, checked):
        self.device.toggle_light()

    def _on_light_slider(self, value):
        self.device.set_light_brightness(value)

    def _on_ac_toggle(self, checked):
        self.device.toggle_ac()

    def _on_ac_slider(self, value):
        self.device.set_ac_temperature(value)

    def _on_curtain_toggle(self, checked):
        self.device.toggle_curtain()

    def _on_tv_toggle(self, checked):
        self.device.toggle_tv()

    # ===== 状态同步 =====
    def _on_device_state_changed(self, state: DeviceState):
        # 使用 QTimer.single_shot 确保在 GUI 线程中更新
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self._sync_ui)

    def _sync_ui(self):
        """从 DeviceState 同步 UI"""
        # 灯光
        self.light_switch.blockSignals(True)
        self.light_switch.setChecked(self.device.light_on)
        self.light_switch.setText("开启" if self.device.light_on else "关闭")
        self.light_switch.blockSignals(False)
        self.light_brightness_label.setText(f"亮度: {self.device.light_brightness}%")
        self.light_slider.blockSignals(True)
        self.light_slider.setValue(self.device.light_brightness)
        self.light_slider.blockSignals(False)
        self.light_card.set_active(self.device.light_on)

        # 空调
        self.ac_switch.blockSignals(True)
        self.ac_switch.setChecked(self.device.ac_on)
        self.ac_switch.setText("开启" if self.device.ac_on else "关闭")
        self.ac_switch.blockSignals(False)
        self.ac_temp_label.setText(f"温度: {self.device.ac_temperature}℃")
        self.ac_slider.blockSignals(True)
        self.ac_slider.setValue(self.device.ac_temperature)
        self.ac_slider.blockSignals(False)
        self.ac_card.set_active(self.device.ac_on)

        # 窗帘
        self.curtain_switch.blockSignals(True)
        self.curtain_switch.setChecked(self.device.curtain_on)
        self.curtain_switch.setText("开启" if self.device.curtain_on else "关闭")
        self.curtain_switch.blockSignals(False)
        self.curtain_card.set_active(self.device.curtain_on)

        # 电视
        self.tv_switch.blockSignals(True)
        self.tv_switch.setChecked(self.device.tv_on)
        self.tv_switch.setText("开启" if self.device.tv_on else "关闭")
        self.tv_switch.blockSignals(False)
        self.tv_card.set_active(self.device.tv_on)

    def cleanup(self):
        """注销回调"""
        try:
            self.device.unregister_callback(self._on_device_state_changed)
        except Exception:
            pass