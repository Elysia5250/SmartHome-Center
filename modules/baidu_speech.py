"""
百度智能云语音识别模块
使用百度API进行在线语音识别
"""

import os
import json
import base64
import hashlib
import time
import wave
import struct
from typing import Optional
from datetime import datetime

import requests
import numpy as np


class BaiduSpeechRecognizer:
    """百度语音识别器"""

    # 百度API地址
    TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
    ASR_URL = "https://vop.baidu.com/server_api"

    def __init__(self, api_key: str = "", secret_key: str = "", app_id: str = ""):
        """
        初始化百度语音识别器
        :param api_key: API Key
        :param secret_key: Secret Key
        :param app_id: App ID
        """
        self.api_key = api_key
        self.secret_key = secret_key
        self.app_id = app_id

        # Token缓存
        self._token = ""
        self._token_expire_time = 0

        # 音频参数
        self.RATE = 16000
        self.CHANNELS = 1
        self.FORMAT = "pcm"

    def _get_token(self) -> str:
        """获取百度API的access_token"""
        # 检查token是否有效（提前5分钟过期）
        if self._token and time.time() < self._token_expire_time - 300:
            return self._token

        if not self.api_key or not self.secret_key:
            raise ValueError("未配置百度API Key或Secret Key")

        try:
            params = {
                "grant_type": "client_credentials",
                "client_id": self.api_key,
                "client_secret": self.secret_key
            }
            response = requests.post(self.TOKEN_URL, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            if "access_token" in data:
                self._token = data["access_token"]
                self._token_expire_time = time.time() + data.get("expires_in", 2592000)
                return self._token
            else:
                raise ValueError(f"获取Token失败: {data.get('error_description', '未知错误')}")
        except requests.RequestException as e:
            raise ConnectionError(f"网络请求失败: {e}")

    def recognize(self, audio_data: np.ndarray, sample_rate: int = 16000) -> Optional[str]:
        """
        识别语音数据
        :param audio_data: 音频数据（numpy数组，float32格式，值域-1~1）
        :param sample_rate: 采样率
        :return: 识别文本，失败返回None
        """
        try:
            token = self._get_token()

            # 将float32音频转换为int16 PCM
            if audio_data.dtype == np.float32:
                audio_int16 = (audio_data * 32767).astype(np.int16)
            else:
                audio_int16 = audio_data.astype(np.int16)

            # 转换为bytes
            audio_bytes = audio_int16.tobytes()

            # Base64编码
            audio_base64 = base64.b64encode(audio_bytes).decode("utf-8")

            # 计算音频长度（字节数）
            audio_length = len(audio_bytes)

            # 构建请求参数
            # cuid 只能包含字母和数字
            import hashlib
            cuid_hash = hashlib.md5(str(time.time()).encode()).hexdigest()[:16]
            
            params = {
                "format": self.FORMAT,
                "rate": sample_rate,
                "channel": self.CHANNELS,
                "token": token,
                "speech": audio_base64,
                "len": audio_length
            }

            # 根据是否有app_id选择不同的dev_pid和cuid
            if self.app_id:
                params["cuid"] = f"app{self.app_id}"
                params["dev_pid"] = 80001  # 带标点的普通话识别（有app_id时）
            else:
                params["cuid"] = f"sh{cuid_hash}"
                params["dev_pid"] = 1537  # 带标点的普通话识别（无app_id时）

            # 发送请求
            headers = {"Content-Type": "application/json"}
            response = requests.post(
                self.ASR_URL,
                data=json.dumps(params),
                headers=headers,
                timeout=10
            )
            response.raise_for_status()
            result = response.json()

            # 解析结果
            if result.get("err_no") == 0:
                text = "".join(result.get("result", []))
                return text.strip()
            else:
                error_msg = result.get("err_msg", "未知错误")
                print(f"百度语音识别错误: {error_msg}")
                return None

        except Exception as e:
            print(f"百度语音识别异常: {e}")
            return None

    def is_configured(self) -> bool:
        """检查是否已配置"""
        return bool(self.api_key and self.secret_key)

    def test_connection(self) -> tuple:
        """
        测试连接和配置是否正确
        :return: (success, message)
        """
        try:
            token = self._get_token()
            return True, "百度语音API连接成功"
        except Exception as e:
            return False, f"连接失败: {e}"


class BaiduSpeechListener:
    """
    百度语音持续监听器
    使用流式识别实现持续监听
    """

    # 流式识别URL
    STREAM_ASR_URL = "https://vop.baidu.com/pro_api"

    def __init__(self, api_key: str = "", secret_key: str = "", app_id: str = ""):
        self.api_key = api_key
        self.secret_key = secret_key
        self.app_id = app_id
        self._token = ""
        self._token_expire_time = 0

    def _get_token(self) -> str:
        """获取access_token"""
        if self._token and time.time() < self._token_expire_time - 300:
            return self._token

        if not self.api_key or not self.secret_key:
            raise ValueError("未配置百度API Key或Secret Key")

        params = {
            "grant_type": "client_credentials",
            "client_id": self.api_key,
            "client_secret": self.secret_key
        }
        response = requests.post(BaiduSpeechRecognizer.TOKEN_URL, params=params, timeout=10)
        data = response.json()

        if "access_token" in data:
            self._token = data["access_token"]
            self._token_expire_time = time.time() + data.get("expires_in", 2592000)
            return self._token
        else:
            raise ValueError(f"获取Token失败: {data}")

    def recognize_chunk(self, audio_chunk: bytes, is_last: bool = False) -> Optional[str]:
        """
        识别音频片段（简化版：将累积的音频一次性发送）
        注意：百度流式API需要完整的session管理，这里简化处理
        实际使用时可能需要更复杂的实现
        """
        # 这是一个简化实现
        # 完整的流式识别需要维护session状态
        return None