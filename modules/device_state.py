"""
设备状态全局管理类
管理灯光、空调、窗帘、电视的状态
"""

import json
from typing import Callable


class DeviceState:
    """设备状态管理单例类"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        # 灯光状态
        self.light_on = False
        self.light_brightness = 50  # 0-100

        # 空调状态
        self.ac_on = False
        self.ac_temperature = 24  # 16-30

        # 窗帘状态
        self.curtain_on = False

        # 电视状态
        self.tv_on = False

        # 状态变更回调列表
        self._callbacks: list[Callable] = []

    def register_callback(self, callback: Callable):
        """注册状态变更回调函数"""
        if callback not in self._callbacks:
            self._callbacks.append(callback)

    def unregister_callback(self, callback: Callable):
        """注销状态变更回调函数"""
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    def _notify(self):
        """通知所有回调设备状态已变更"""
        for callback in self._callbacks:
            try:
                callback(self)
            except Exception as e:
                print(f"[DeviceState] 回调执行出错: {e}")

    # ---- 灯光控制 ----
    def set_light_on(self, value: bool):
        if self.light_on != value:
            self.light_on = value
            self._notify()

    def toggle_light(self):
        self.light_on = not self.light_on
        self._notify()

    def set_light_brightness(self, value: int):
        """设置灯光亮度，范围 0-100"""
        value = max(0, min(100, value))
        if self.light_brightness != value:
            self.light_brightness = value
            self._notify()

    def adjust_light_brightness(self, delta: int):
        """调整灯光亮度（步进）"""
        self.set_light_brightness(self.light_brightness + delta)

    # ---- 空调控制 ----
    def set_ac_on(self, value: bool):
        if self.ac_on != value:
            self.ac_on = value
            self._notify()

    def toggle_ac(self):
        self.ac_on = not self.ac_on
        self._notify()

    def set_ac_temperature(self, value: int):
        """设置空调温度，范围 16-30"""
        value = max(16, min(30, value))
        if self.ac_temperature != value:
            self.ac_temperature = value
            self._notify()

    def adjust_ac_temperature(self, delta: int):
        """调整空调温度（步进）"""
        self.set_ac_temperature(self.ac_temperature + delta)

    # ---- 窗帘控制 ----
    def set_curtain_on(self, value: bool):
        if self.curtain_on != value:
            self.curtain_on = value
            self._notify()

    def toggle_curtain(self):
        self.curtain_on = not self.curtain_on
        self._notify()

    # ---- 电视控制 ----
    def set_tv_on(self, value: bool):
        if self.tv_on != value:
            self.tv_on = value
            self._notify()

    def toggle_tv(self):
        self.tv_on = not self.tv_on
        self._notify()

    def get_status_dict(self) -> dict:
        """获取所有设备状态的字典表示"""
        return {
            "light": {
                "on": self.light_on,
                "brightness": self.light_brightness
            },
            "ac": {
                "on": self.ac_on,
                "temperature": self.ac_temperature
            },
            "curtain": {
                "on": self.curtain_on
            },
            "tv": {
                "on": self.tv_on
            }
        }

    def __str__(self):
        return json.dumps(self.get_status_dict(), ensure_ascii=False, indent=2)