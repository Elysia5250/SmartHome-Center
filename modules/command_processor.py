"""
指令解析与设备控制模块
将语音/手势识别结果转换为设备控制指令
"""

import re
import json
from datetime import datetime
from typing import Optional, Callable
from modules.device_state import DeviceState

# 拼音匹配支持
try:
    from pypinyin import lazy_pinyin, Style
    PINYIN_AVAILABLE = True
except ImportError:
    PINYIN_AVAILABLE = False


class CommandProcessor:
    """指令处理器：解析指令并执行设备控制"""

    def __init__(self, log_callback: Optional[Callable] = None):
        """
        初始化指令处理器
        :param log_callback: 日志回调函数，接收 (message, level) level: 'info'/'success'/'warning'
        """
        self.device = DeviceState()
        self.log_callback = log_callback

        # 指令字典：语音文本 -> (动作函数, 指令描述)
        # 包含多种表达方式，适配 Vosk 的识别特性
        self.command_map = {
            # 灯光控制
            "开灯": (self._light_on, "light_on"),
            "关灯": (self._light_off, "light_off"),
            "打开灯": (self._light_on, "light_on"),
            "关闭灯": (self._light_off, "light_off"),
            "打开灯光": (self._light_on, "light_on"),
            "关闭灯光": (self._light_off, "light_off"),
            "开一下灯": (self._light_on, "light_on"),
            "关一下灯": (self._light_off, "light_off"),
            "把灯打开": (self._light_on, "light_on"),
            "把灯关了": (self._light_off, "light_off"),
            "灯打开": (self._light_on, "light_on"),
            "灯关掉": (self._light_off, "light_off"),
            "亮度加": (self._brightness_up, "brightness_up"),
            "亮度减": (self._brightness_down, "brightness_down"),
            "亮度调高": (self._brightness_up, "brightness_up"),
            "亮度调低": (self._brightness_down, "brightness_down"),
            "亮一点": (self._brightness_up, "brightness_up"),
            "暗一点": (self._brightness_down, "brightness_down"),
            "灯光亮一点": (self._brightness_up, "brightness_up"),
            "灯光暗一点": (self._brightness_down, "brightness_down"),
            "调亮": (self._brightness_up, "brightness_up"),
            "调暗": (self._brightness_down, "brightness_down"),

            # 空调控制
            "打开空调": (self._ac_on, "ac_on"),
            "关闭空调": (self._ac_off, "ac_off"),
            "开空调": (self._ac_on, "ac_on"),
            "关空调": (self._ac_off, "ac_off"),
            "空调打开": (self._ac_on, "ac_on"),
            "空调关掉": (self._ac_off, "ac_off"),
            "把空调打开": (self._ac_on, "ac_on"),
            "把空调关了": (self._ac_off, "ac_off"),
            "开一下空调": (self._ac_on, "ac_on"),
            "关一下空调": (self._ac_off, "ac_off"),
            "打开冷气": (self._ac_on, "ac_on"),
            "关闭冷气": (self._ac_off, "ac_off"),
            "开冷气": (self._ac_on, "ac_on"),
            "关冷气": (self._ac_off, "ac_off"),

            # 窗帘控制
            "打开窗帘": (self._curtain_on, "curtain_on"),
            "关闭窗帘": (self._curtain_off, "curtain_off"),
            "开窗帘": (self._curtain_on, "curtain_on"),
            "关窗帘": (self._curtain_off, "curtain_off"),
            "窗帘打开": (self._curtain_on, "curtain_on"),
            "窗帘关掉": (self._curtain_off, "curtain_off"),
            "把窗帘打开": (self._curtain_on, "curtain_on"),
            "把窗帘关了": (self._curtain_off, "curtain_off"),
            "开一下窗帘": (self._curtain_on, "curtain_on"),
            "关一下窗帘": (self._curtain_off, "curtain_off"),
            "拉开窗帘": (self._curtain_on, "curtain_on"),
            "拉上窗帘": (self._curtain_off, "curtain_off"),

            # 电视控制
            "打开电视": (self._tv_on, "tv_on"),
            "关闭电视": (self._tv_off, "tv_off"),
            "开电视": (self._tv_on, "tv_on"),
            "关电视": (self._tv_off, "tv_off"),
            "电视打开": (self._tv_on, "tv_on"),
            "电视关掉": (self._tv_off, "tv_off"),
            "把电视打开": (self._tv_on, "tv_on"),
            "把电视关了": (self._tv_off, "tv_off"),
            "开一下电视": (self._tv_on, "tv_on"),
            "关一下电视": (self._tv_off, "tv_off"),
        }

        # 正则匹配的指令（如"调到\d+度"）
        self.regex_commands = [
            (re.compile(r"调到(\d+)度"), self._set_ac_temperature, "set_ac_temperature"),
            (re.compile(r"温度调到(\d+)度"), self._set_ac_temperature, "set_ac_temperature"),
            (re.compile(r"温度设为(\d+)度"), self._set_ac_temperature, "set_ac_temperature"),
            (re.compile(r"设为(\d+)度"), self._set_ac_temperature, "set_ac_temperature"),
            (re.compile(r"(\d+)度"), self._set_ac_temperature, "set_ac_temperature"),
            (re.compile(r"调到(\d+)"), self._set_ac_temperature, "set_ac_temperature"),
        ]

        # 构建拼音索引（用于模糊匹配）
        self._pinyin_map = {}  # 拼音 -> (action, action_name)
        if PINYIN_AVAILABLE:
            self._build_pinyin_index()

    def _log(self, message: str, level: str = "info"):
        """输出日志"""
        if self.log_callback:
            self.log_callback(message, level)
        else:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] {message}")

    # 中文数字映射
    _CN_NUM_MAP = {
        '零': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4,
        '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
        '十一': 11, '十二': 12, '十三': 13, '十四': 14, '十五': 15,
        '十六': 16, '十七': 17, '十八': 18, '十九': 19, '二十': 20,
        '二十一': 21, '二十二': 22, '二十三': 23, '二十四': 24, '二十五': 25,
        '二十六': 26, '二十七': 27, '二十八': 28, '二十九': 29, '三十': 30,
    }

    # 同音字/近音字替换
    _HOMOPHONE_MAP = {
        '条': '调', '挑': '调', '眺': '调', '跳': '调',
        '开': '开', '凯': '开',
        '关': '关', '官': '关', '观': '关',
        '灯': '灯', '登': '灯',
        '窗': '窗', '创': '窗',
        '帘': '帘', '连': '帘', '联': '帘',
        '电': '电', '店': '电', '殿': '电',
        '视': '视', '是': '视', '事': '视',
        '空': '空', '孔': '空', '控': '空',
        '调': '调', '条': '调',
    }

    @staticmethod
    def _cn_to_num(text: str) -> str:
        """将中文数字转换为阿拉伯数字"""
        # 按长度从长到短替换，避免部分匹配问题
        cn_nums = sorted(CommandProcessor._CN_NUM_MAP.keys(), key=len, reverse=True)
        for cn in cn_nums:
            text = text.replace(cn, str(CommandProcessor._CN_NUM_MAP[cn]))
        return text

    @staticmethod
    def _replace_homophones(text: str) -> str:
        """替换同音字为正确的目标字"""
        result = []
        for char in text:
            if char in CommandProcessor._HOMOPHONE_MAP:
                result.append(CommandProcessor._HOMOPHONE_MAP[char])
            else:
                result.append(char)
        return ''.join(result)

    @staticmethod
    def _preprocess_text(text: str) -> str:
        """预处理识别文本，提高匹配率"""
        if not text:
            return text
        # 删除中文之间的空格
        for _ in range(3):
            text = re.sub(r'([\u4e00-\u9fff])\s+([\u4e00-\u9fff])', r'\1\2', text)
        # 同音字替换（如"条到" -> "调到"）
        text = CommandProcessor._replace_homophones(text)
        # 中文数字转换为阿拉伯数字
        text = CommandProcessor._cn_to_num(text)
        # 去除首尾空格
        text = text.strip()
        return text

    def _build_pinyin_index(self):
        """构建拼音索引，用于模糊匹配"""
        # 核心指令（较短、发音明确的）才加入拼音索引
        core_commands = {
            "开灯": "kai_deng",
            "关灯": "guan_deng",
            "开空调": "kai_kong_tiao",
            "关空调": "guan_kong_tiao",
            "开窗帘": "kai_chuang_lian",
            "关窗帘": "guan_chuang_lian",
            "开电视": "kai_dian_shi",
            "关电视": "guan_dian_shi",
        }
        for cmd, (action, action_name) in self.command_map.items():
            if cmd in core_commands:
                pinyin = core_commands[cmd]
                self._pinyin_map[pinyin] = (action, action_name)

    @staticmethod
    def _text_to_pinyin(text: str) -> str:
        """将文本转换为拼音（无空格、无音调）"""
        if not PINYIN_AVAILABLE or not text:
            return ""
        # 转换为拼音，不带音调，用下划线连接
        pinyin_list = lazy_pinyin(text, style=Style.NORMAL)
        return "_".join(pinyin_list)

    def _fuzzy_match_pinyin(self, text: str):
        """通过拼音进行模糊匹配"""
        if not PINYIN_AVAILABLE or not self._pinyin_map:
            return None
        
        text_pinyin = self._text_to_pinyin(text)
        if not text_pinyin:
            return None

        # 精确拼音匹配
        for pinyin_key, (action, action_name) in self._pinyin_map.items():
            if pinyin_key in text_pinyin or text_pinyin in pinyin_key:
                return action, action_name

        # 计算编辑距离进行模糊匹配
        best_match = None
        best_distance = float('inf')
        for pinyin_key, (action, action_name) in self._pinyin_map.items():
            distance = self._edit_distance(text_pinyin, pinyin_key)
            # 如果编辑距离小于拼音长度的40%，认为匹配
            max_len = max(len(text_pinyin), len(pinyin_key))
            if distance <= max_len * 0.4 and distance < best_distance:
                best_distance = distance
                best_match = (action, action_name)

        return best_match

    @staticmethod
    def _edit_distance(s1: str, s2: str) -> int:
        """计算两个字符串的编辑距离"""
        m, n = len(s1), len(s2)
        dp = [[0] * (n + 1) for _ in range(m + 1)]
        for i in range(m + 1):
            dp[i][0] = i
        for j in range(n + 1):
            dp[0][j] = j
        for i in range(1, m + 1):
            for j in range(1, n + 1):
                if s1[i-1] == s2[j-1]:
                    dp[i][j] = dp[i-1][j-1]
                else:
                    dp[i][j] = min(dp[i-1][j] + 1, dp[i][j-1] + 1, dp[i-1][j-1] + 1)
        return dp[m][n]

    # ---- 灯光控制动作 ----
    def _light_on(self):
        self.device.set_light_on(True)

    def _light_off(self):
        self.device.set_light_on(False)

    def _brightness_up(self):
        self.device.adjust_light_brightness(10)

    def _brightness_down(self):
        self.device.adjust_light_brightness(-10)

    # ---- 空调控制动作 ----
    def _ac_on(self):
        self.device.set_ac_on(True)

    def _ac_off(self):
        self.device.set_ac_on(False)

    def _set_ac_temperature(self, temp_str: str):
        try:
            temp = int(temp_str)
            self.device.set_ac_temperature(temp)
        except ValueError:
            self._log(f"无效的温度值: {temp_str}", "warning")

    # ---- 窗帘控制动作 ----
    def _curtain_on(self):
        self.device.set_curtain_on(True)

    def _curtain_off(self):
        self.device.set_curtain_on(False)

    # ---- 电视控制动作 ----
    def _tv_on(self):
        self.device.set_tv_on(True)

    def _tv_off(self):
        self.device.set_tv_on(False)

    def process_voice_command(self, text: str, user: str = "unknown", auth_score: float = 0.0,
                              confidence: float = 0.0) -> bool:
        """
        处理语音指令
        :param text: 识别文本
        :param user: 用户ID
        :param auth_score: 声纹认证分数
        :param confidence: 语音识别置信度
        :return: 是否成功执行指令
        """
        if not text or not text.strip():
            self._log("未检测到语音内容", "warning")
            return False

        # 预处理文本
        text = self._preprocess_text(text)
        if not text:
            return False

        # 1. 先在精确匹配字典中查找
        for keyword, (action, action_name) in self.command_map.items():
            if keyword in text:
                action()
                self._log_command_log("voice", user, auth_score, action_name, confidence)
                status = self.device.get_status_dict()
                self._log(f"当前设备状态: {json.dumps(status, ensure_ascii=False)}", "info")
                return True

        # 2. 拼音模糊匹配（解决"开灯"识别为"哎灯"等问题）
        pinyin_match = self._fuzzy_match_pinyin(text)
        if pinyin_match:
            action, action_name = pinyin_match
            action()
            self._log(f"拼音匹配成功: '{text}' -> {action_name}", "info")
            self._log_command_log("voice", user, auth_score, action_name, confidence)
            status = self.device.get_status_dict()
            self._log(f"当前设备状态: {json.dumps(status, ensure_ascii=False)}", "info")
            return True

        # 3. 正则匹配（如"调到26度"）
        for pattern, action, action_name in self.regex_commands:
            match = pattern.search(text)
            if match:
                action(match.group(1))
                self._log_command_log("voice", user, auth_score, action_name, confidence)
                status = self.device.get_status_dict()
                self._log(f"当前设备状态: {json.dumps(status, ensure_ascii=False)}", "info")
                return True

        # 未匹配到任何指令
        self._log(f"未识别的指令: '{text}'", "warning")
        return False

    def process_gesture_command(self, gesture_name: str, confidence: float = 0.0):
        """
        处理手势指令
        :param gesture_name: 手势名称（格式: 手侧_手势，如 R_open_palm）
        :param confidence: 置信度
        """
        # 手势映射字典：手势命令 -> (动作函数, 动作描述)
        gesture_map = {
            "R_open_palm": (self._toggle_light, "light_toggle"),    # 右手张开 → 开关灯
            "L_open_palm": (self._toggle_curtain, "curtain_toggle"),# 左手张开 → 开关窗帘
            "R_thumb_up": (self._brightness_up_10, "brightness_up_10"),   # 右手拇指上 → 亮度+10
            "R_thumb_down": (self._brightness_down_10, "brightness_down_10"), # 右手拇指下 → 亮度-10
            "L_thumb_up": (self._ac_temp_up, "ac_temp_up_1"),       # 左手拇指上 → 空调+1
            "L_thumb_down": (self._ac_temp_down, "ac_temp_down_1"), # 左手拇指下 → 空调-1
            "R_index_up": (self._toggle_tv, "tv_toggle"),           # 右手食指上 → 开关电视
            "L_index_up": (self._toggle_ac, "ac_toggle"),           # 左手食指上 → 开关空调
        }

        if gesture_name in gesture_map:
            action_func, action_desc = gesture_map[gesture_name]
            action_func()
            self._log_command_log("gesture", "gesture", 0.0, action_desc, confidence)
            status = self.device.get_status_dict()
            self._log(f"当前设备状态: {json.dumps(status, ensure_ascii=False)}", "info")
            return True
        else:
            self._log(f"未识别的手势: '{gesture_name}'", "warning")
            return False

    def _toggle_light(self):
        """切换灯光开关"""
        self.device.toggle_light()

    def _toggle_ac(self):
        """切换空调开关"""
        self.device.toggle_ac()

    def _toggle_tv(self):
        """切换电视开关"""
        self.device.toggle_tv()

    def _toggle_curtain(self):
        """切换窗帘开关"""
        self.device.toggle_curtain()

    def _brightness_up_10(self):
        """灯光亮度+10"""
        self.device.adjust_light_brightness(10)

    def _brightness_down_10(self):
        """灯光亮度-10"""
        self.device.adjust_light_brightness(-10)

    def _ac_temp_up(self):
        """空调温度+1"""
        self.device.adjust_ac_temperature(1)

    def _ac_temp_down(self):
        """空调温度-1"""
        self.device.adjust_ac_temperature(-1)

    def _log_command_log(self, source: str, user: str, auth_score: float,
                         action: str, confidence: float):
        """输出标准指令日志（JSON 格式）"""
        log_entry = {
            "source": source,
            "user": user,
            "auth_score": round(auth_score, 2),
            "action": action,
            "confidence": round(confidence, 2),
            "timestamp": datetime.now().strftime("%H:%M:%S")
        }
        self._log(json.dumps(log_entry, ensure_ascii=False), "success")
