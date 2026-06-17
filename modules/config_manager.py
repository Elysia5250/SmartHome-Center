"""
配置管理模块
负责加载和保存应用配置（包括百度语音API配置）
"""

import os
import json
from typing import Optional, Dict, Any
from datetime import datetime


# 默认配置文件路径
CONFIG_FILE = "config.json"

# 默认配置
DEFAULT_CONFIG = {
    # 语音识别引擎配置
    "speech": {
        "engine": "local",  # "local" 或 "baidu"
        "baidu": {
            "api_key": "",
            "secret_key": "",
            "app_id": "",
        }
    },
    # 界面显示配置
    "display": {
        "custom_title": "",
    },
    # 其他配置可以在这里扩展
}


class ConfigManager:
    """配置管理器"""

    def __init__(self, config_path: str = CONFIG_FILE):
        self.config_path = config_path
        self.config = {}
        self._load()

    def _load(self):
        """加载配置文件"""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
                # 确保所有必要的键都存在
                self._ensure_defaults()
            except Exception as e:
                print(f"加载配置文件失败: {e}，使用默认配置")
                self.config = DEFAULT_CONFIG.copy()
        else:
            self.config = DEFAULT_CONFIG.copy()
            self._save()

    def _ensure_defaults(self):
        """确保配置中包含所有必要的默认值"""
        for key, value in DEFAULT_CONFIG.items():
            if key not in self.config:
                self.config[key] = value
            elif isinstance(value, dict):
                for sub_key, sub_value in value.items():
                    if sub_key not in self.config[key]:
                        self.config[key][sub_key] = sub_value

    def _save(self):
        """保存配置到文件"""
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置文件失败: {e}")

    def get(self, key_path: str, default: Any = None) -> Any:
        """
        获取配置值（支持点号分隔的路径）
        例如: get("speech.engine") 返回 speech.engine 的值
        """
        keys = key_path.split('.')
        value = self.config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value

    def set(self, key_path: str, value: Any):
        """
        设置配置值（支持点号分隔的路径）
        """
        keys = key_path.split('.')
        config = self.config
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        config[keys[-1]] = value
        self._save()

    @property
    def speech_engine(self) -> str:
        """获取当前语音识别引擎"""
        return self.get("speech.engine", "local")

    @speech_engine.setter
    def speech_engine(self, engine: str):
        """设置语音识别引擎"""
        self.set("speech.engine", engine)

    @property
    def baidu_api_key(self) -> str:
        """获取百度API Key"""
        return self.get("speech.baidu.api_key", "")

    @baidu_api_key.setter
    def baidu_api_key(self, value: str):
        """设置百度API Key"""
        self.set("speech.baidu.api_key", value)

    @property
    def baidu_secret_key(self) -> str:
        """获取百度Secret Key"""
        return self.get("speech.baidu.secret_key", "")

    @baidu_secret_key.setter
    def baidu_secret_key(self, value: str):
        """设置百度Secret Key"""
        self.set("speech.baidu.secret_key", value)

    @property
    def baidu_app_id(self) -> str:
        """获取百度App ID"""
        return self.get("speech.baidu.app_id", "")

    @baidu_app_id.setter
    def baidu_app_id(self, value: str):
        """设置百度App ID"""
        self.set("speech.baidu.app_id", value)

    @property
    def custom_title(self) -> str:
        """获取自定义标题文字"""
        return self.get("display.custom_title", "")

    @custom_title.setter
    def custom_title(self, value: str):
        """设置自定义标题文字"""
        self.set("display.custom_title", value)

    def is_baidu_configured(self) -> bool:
        """检查百度语音API是否已配置"""
        return bool(self.baidu_api_key and self.baidu_secret_key)

    def get_all_config(self) -> Dict:
        """获取所有配置（用于GUI显示）"""
        return self.config.copy()
