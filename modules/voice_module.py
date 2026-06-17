"""
语音识别与声纹认证模块
支持 Vosk 离线语音识别 + 百度云端语音识别 + CAM++ 声纹识别
"""

import os
import re
import json
import queue
import threading
import time
import wave
import struct
from typing import Optional, Callable
from datetime import datetime

import numpy as np
import pyaudio


class VoiceModule:
    """语音识别与声纹认证模块"""

    # 音频参数
    FORMAT = pyaudio.paInt16
    CHANNELS = 1
    RATE = 16000
    CHUNK = 1024
    RECORD_SECONDS = 4  # 声纹注册/验证录音时长

    def __init__(self, model_path: str = "models/vosk-model-small-cn-0.22",
                 campplus_dir: str = "models/campplus",
                 speaker_db_dir: str = "data/speaker_db",
                 log_callback: Optional[Callable] = None,
                 config_manager=None):
        """
        初始化语音模块
        :param model_path: Vosk 模型路径
        :param campplus_dir: CAM++ 模型缓存目录
        :param speaker_db_dir: 声纹存储目录
        :param log_callback: 日志回调
        :param config_manager: 配置管理器实例
        """
        self.model_path = model_path
        self.campplus_dir = campplus_dir
        self.speaker_db_dir = speaker_db_dir
        self.log_callback = log_callback
        self.config_manager = config_manager

        # 确保声纹目录存在
        os.makedirs(self.speaker_db_dir, exist_ok=True)

        # 语音识别相关
        self.vosk_model = None
        self.recognizer = None
        self.is_listening = False
        self.listen_thread = None
        self.audio_queue = queue.Queue()

        # 声纹相关
        self.speaker_model = None
        self._spk_model = None  # CAM++ pipeline
        self.speaker_db = {}  # user_id -> embedding

        # 识别结果回调
        self.on_result: Optional[Callable[[str, float], None]] = None
        # 带声纹验证的指令回调: (text, confidence, user_id, auth_score)
        self.on_command: Optional[Callable[[str, float, str, float], None]] = None

        # 音频接口（延迟初始化，避免启动时卡顿）
        self._audio = None
        self._stream = None

        # 初始化状态
        self._vosk_ready = False
        self._campplus_ready = False

        # 部分识别结果防抖
        self._partial_buffer = ""
        self._partial_timer = None
        self._partial_lock = threading.Lock()

        # 持续录音的环形缓冲区（存储 int16 bytes）
        self._audio_buffer = bytearray()
        self._audio_buffer_max_bytes = self.RATE * 5 * 2  # 5秒音频 buffer (16bit=2bytes/sample)
        self._audio_buffer_lock = threading.Lock()

        # 关闭事件（用于快速中断阻塞的stream.read）
        self._close_event = threading.Event()

        # 百度语音识别器
        self._baidu_recognizer = None
        self._init_baidu_if_configured()

    @property
    def audio(self):
        """延迟初始化 PyAudio（避免 __init__ 时卡顿 1-2 秒）"""
        if self._audio is None:
            self._audio = pyaudio.PyAudio()
        return self._audio

    def _log(self, message: str, level: str = "info"):
        """输出日志"""
        if self.log_callback:
            self.log_callback(message, level)
        else:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] {message}")

    def _init_baidu_if_configured(self):
        """如果已配置百度API，初始化百度语音识别器"""
        if self.config_manager and self.config_manager.is_baidu_configured():
            try:
                from modules.baidu_speech import BaiduSpeechRecognizer
                self._baidu_recognizer = BaiduSpeechRecognizer(
                    api_key=self.config_manager.baidu_api_key,
                    secret_key=self.config_manager.baidu_secret_key,
                    app_id=self.config_manager.baidu_app_id
                )
                self._log("百度语音识别器已初始化", "info")
            except Exception as e:
                self._log(f"百度语音识别器初始化失败: {e}", "warning")
                self._baidu_recognizer = None

    def update_baidu_config(self):
        """更新百度语音配置（配置变更后调用）"""
        if self.config_manager and self.config_manager.is_baidu_configured():
            self._init_baidu_if_configured()
        else:
            self._baidu_recognizer = None

    @property
    def _use_baidu(self) -> bool:
        """判断是否使用百度语音识别"""
        if not self.config_manager:
            return False
        engine = self.config_manager.speech_engine
        if engine == "baidu" and self._baidu_recognizer:
            return True
        return False

    def _recognize_with_baidu(self, audio_data: np.ndarray) -> Optional[str]:
        """使用百度API识别音频"""
        if not self._baidu_recognizer:
            return None
        try:
            text = self._baidu_recognizer.recognize(audio_data, self.RATE)
            return text
        except Exception as e:
            self._log(f"百度语音识别失败: {e}", "warning")
            return None

    @staticmethod
    def clean_text(text: str) -> str:
        """清理识别文本：删除中文字符之间的空格"""
        if not text:
            return text
        # 删除中文之间的空格（多次处理以覆盖连续情况）
        for _ in range(3):
            text = re.sub(r'([\u4e00-\u9fff])\s+([\u4e00-\u9fff])', r'\1\2', text)
        return text.strip()

    @staticmethod
    def _voice_activity_detection(audio: np.ndarray, sample_rate: int = 16000) -> np.ndarray:
        """
        语音端点检测：只保留有语音的片段，切除首尾静音
        :param audio: float32 numpy数组 [-1, 1]
        :param sample_rate: 采样率
        :return: 截取后的语音片段
        """
        # 分帧参数
        frame_length = int(sample_rate * 0.025)  # 25ms 每帧
        frame_shift = int(sample_rate * 0.010)   # 10ms 帧移

        # 计算短时能量
        energy = np.array([
            np.sqrt(np.mean(audio[i:i+frame_length] ** 2))
            for i in range(0, len(audio) - frame_length, frame_shift)
        ])

        # 动态阈值：取能量均值 * 0.3 作为阈值（排除静音段）
        if len(energy) == 0:
            return audio
        energy_threshold = max(np.mean(energy) * 0.3, 0.005)

        # 找到高于阈值的帧
        voice_frames = energy > energy_threshold
        if not np.any(voice_frames):
            # 没有检测到语音，返回原音频
            return audio

        # 找到首尾语音帧
        start_frame = np.argmax(voice_frames)  # 第一个语音帧
        end_frame = len(voice_frames) - 1 - np.argmax(voice_frames[::-1])  # 最后一个语音帧

        # 前后各扩展2帧（避免切掉语音开头/末尾的弱音）
        start_frame = max(0, start_frame - 2)
        end_frame = min(len(voice_frames) - 1, end_frame + 2)

        # 转换为音频采样点索引
        start_sample = start_frame * frame_shift
        end_sample = min(end_frame * frame_shift + frame_length, len(audio))

        return audio[start_sample:end_sample]

    def check_models(self) -> tuple:
        """
        检查模型文件是否存在
        :return: (vosk_ready, campplus_ready)
        """
        # 检查 Vosk 模型
        vosk_ready = os.path.isdir(self.model_path)
        if not vosk_ready:
            self._log(f"Vosk 模型未找到，请下载解压到: {self.model_path}", "warning")
            self._log("下载地址: https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip", "info")

        # 检查 CAM++
        from modules.campplus_check import check_campplus
        campplus_ready = check_campplus(self.campplus_dir, self._log)

        self._vosk_ready = vosk_ready
        self._campplus_ready = campplus_ready
        return vosk_ready, campplus_ready

    def init_vosk(self) -> bool:
        """初始化 Vosk 语音识别"""
        if self._vosk_ready and self.vosk_model is None:
            try:
                from vosk import Model, KaldiRecognizer
                self._log(f"正在加载 Vosk 模型: {self.model_path}", "info")
                self.vosk_model = Model(self.model_path)
                self.recognizer = KaldiRecognizer(self.vosk_model, self.RATE)
                self.recognizer.SetWords(True)
                self._log("Vosk 模型加载成功", "success")
                self._vosk_ready = True
                return True
            except Exception as e:
                self._log(f"Vosk 模型加载失败: {e}", "warning")
                self._vosk_ready = False
                return False
        return self._vosk_ready

    def init_campplus(self) -> bool:
        """初始化 CAM++ 声纹模型"""
        if self._campplus_ready and self._spk_model is None:
            try:
                self._log("正在加载 CAM++ 声纹模型...", "info")
                # 抑制 ModelScope 框架的 warning 日志，避免控制台刷屏
                import logging
                modelscope_logger = logging.getLogger('modelscope')
                old_level = modelscope_logger.level
                modelscope_logger.setLevel(logging.ERROR)

                from modelscope.pipelines import pipeline
                from modelscope.utils.constant import Tasks
                pipeline_kwargs = {}
                if os.path.isdir(self.campplus_dir):
                    pipeline_kwargs["model_dir"] = os.path.join(
                        self.campplus_dir,
                        "iic/speech_campplus_sv_zh-cn_16k-common"
                    )
                self._spk_model = pipeline(
                    Tasks.speaker_verification,
                    model='iic/speech_campplus_sv_zh-cn_16k-common',
                    **{k: v for k, v in pipeline_kwargs.items() if os.path.isdir(v)}
                )

                # 恢复 ModelScope 日志级别
                modelscope_logger.setLevel(old_level)
                self._log("CAM++ 声纹模型加载成功", "success")
                self._campplus_ready = True

                # 加载已注册的声纹
                self._load_speaker_db()
                return True
            except Exception as e:
                self._log(f"CAM++ 模型加载失败: {e}", "warning")
                self._log("可手动下载: python -c \"from modelscope.hub.snapshot_download import snapshot_download; snapshot_download('iic/speech_campplus_sv_zh-cn_16k-common', cache_dir='models/campplus')\"", "info")
                self._campplus_ready = False
                return False
        return self._campplus_ready

    def _load_speaker_db(self):
        """加载声纹库"""
        self.speaker_db = {}
        if not os.path.isdir(self.speaker_db_dir):
            return
        for fname in os.listdir(self.speaker_db_dir):
            if fname.endswith(".npy"):
                user_id = fname[:-4]
                try:
                    emb = np.load(os.path.join(self.speaker_db_dir, fname))
                    self.speaker_db[user_id] = emb
                    self._log(f"已加载声纹: {user_id}", "info")
                except Exception as e:
                    self._log(f"加载声纹文件 {fname} 失败: {e}", "warning")

    def _get_embedding(self, audio_data: np.ndarray) -> Optional[np.ndarray]:
        """提取声纹特征向量"""
        if self._spk_model is None:
            return None
        try:
            # Pipeline的preprocess要求传入list，每个元素是str(文件路径)或np.ndarray
            # 传入[audio]而不是直接传audio，避免len()取到音频长度
            # audio_data是float32[-1,1]，需转为int16(代码中dtype检查支持int16)
            audio_int16 = (audio_data * 32767).astype(np.int16) if audio_data.dtype == np.float32 else audio_data.astype(np.int16)
            # output_emb=True 会返回包含spk_embedding的字典
            result = self._spk_model([audio_int16], output_emb=True)
            if "embs" in result:
                # embs是torch tensor, shape (1, embedding_dim)
                emb = result["embs"]
                if hasattr(emb, 'numpy'):
                    emb = emb.numpy()
                emb = np.array(emb).flatten()
                # 归一化
                norm = np.linalg.norm(emb)
                if norm > 0:
                    emb = emb / norm
                return emb
            return None
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            self._log(f"声纹特征提取失败: {e}", "warning")
            self._log(f"详细错误:\n{tb}", "warning")
            return None
        finally:
            pass

    def _verify_from_buffer(self, audio_buffer: bytearray, duration_seconds: float = 3.0) -> tuple:
        """
        从音频缓冲区提取最近若干秒的音频做声纹验证（含语音端点检测）
        :param audio_buffer: 原始int16字节缓冲区
        :param duration_seconds: 提取的音频时长（秒）
        :return: (user_id, score) 或 (None, 0.0)
        """
        if not self._campplus_ready or len(self.speaker_db) == 0:
            return None, 0.0

        # 计算需要的字节数
        needed_bytes = int(self.RATE * duration_seconds) * 2  # 16bit = 2bytes
        if len(audio_buffer) < needed_bytes:
            needed_bytes = len(audio_buffer)

        # 取缓冲区末尾的音频
        audio_bytes = audio_buffer[-needed_bytes:]
        # 转为numpy float32
        audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
        audio_float32 = audio_int16.astype(np.float32) / 32767.0

        # 检查能量
        energy = np.sqrt(np.mean(audio_float32 ** 2))
        if energy < 0.005:
            return None, 0.0  # 静音，跳过

        # 语音端点检测：只截取有语音的片段
        voice_segment = self._voice_activity_detection(audio_float32)
        if len(voice_segment) < self.RATE * 0.3:  # 截取后少于0.3秒，忽略
            return None, 0.0

        self._log(f"VAD截取: {len(audio_float32)/self.RATE:.1f}s -> {len(voice_segment)/self.RATE:.1f}s 语音", "info")

        # 提取声纹
        embedding = self._get_embedding(voice_segment)
        if embedding is None:
            return None, 0.0

        # 比对声纹库
        best_score = 0.0
        best_user = None
        for user_id, ref_emb in self.speaker_db.items():
            score = np.dot(embedding, ref_emb)
            score = float(np.clip(score, -1.0, 1.0))
            if score > best_score:
                best_score = score
                best_user = user_id

        return best_user, best_score

    def _save_wav(self, filepath: str, audio_data: np.ndarray):
        """保存 numpy 数组为 WAV 文件"""
        with wave.open(filepath, 'wb') as wf:
            wf.setnchannels(self.CHANNELS)
            wf.setsampwidth(2)  # 16-bit
            wf.setframerate(self.RATE)
            # 确保数据类型为 int16
            audio_int16 = (audio_data * 32767).astype(np.int16) if audio_data.dtype == np.float32 else audio_data.astype(np.int16)
            wf.writeframes(audio_int16.tobytes())

    def record_audio(self, duration: float = None) -> Optional[np.ndarray]:
        """录制音频数据"""
        if duration is None:
            duration = self.RECORD_SECONDS
        try:
            self._log(f"开始录音 {duration} 秒...", "info")
            stream = self.audio.open(
                format=self.FORMAT,
                channels=self.CHANNELS,
                rate=self.RATE,
                input=True,
                frames_per_buffer=self.CHUNK
            )
            frames = []
            for _ in range(0, int(self.RATE / self.CHUNK * duration)):
                data = stream.read(self.CHUNK, exception_on_overflow=False)
                frames.append(data)
            stream.stop_stream()
            stream.close()
            self._log("录音完成", "info")

            # 转换为 numpy 数组
            audio_data = b''.join(frames)
            audio_np = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32767.0
            return audio_np
        except Exception as e:
            self._log(f"录音失败: {e}", "warning")
            return None

    def register_speaker(self, user_id: str) -> bool:
        """
        注册声纹（录制3次取平均 embedding）
        :param user_id: 用户ID
        :return: 是否成功
        """
        if not self._campplus_ready:
            self._log("声纹模型未加载，无法注册", "warning")
            return False

        embeddings = []
        for i in range(3):
            self._log(f"第 {i+1}/3 次录音...", "info")

            # 录音
            audio_data = self.record_audio(4)
            if audio_data is None:
                return False

            # 检查是否有足够能量
            energy = np.sqrt(np.mean(audio_data ** 2))
            if energy < 0.01:
                self._log(f"第 {i+1} 次未检测到语音，请靠近麦克风再试", "warning")
                return False

            # 语音端点检测：截取有效语音段
            voice_segment = self._voice_activity_detection(audio_data)
            if len(voice_segment) < self.RATE * 0.5:  # 少于0.5秒语音，忽略
                self._log(f"第 {i+1} 次有效语音不足 ({len(voice_segment)/self.RATE:.1f}s)，请说长一些", "warning")
                return False

            self._log(f"第 {i+1} 次有效语音: {len(voice_segment)/self.RATE:.1f}s", "info")

            # 提取声纹
            embedding = self._get_embedding(voice_segment)
            if embedding is None:
                self._log(f"第 {i+1} 次声纹特征提取失败", "warning")
                return False

            embeddings.append(embedding)

        # 3次 embedding 取平均
        avg_embedding = np.mean(embeddings, axis=0)
        # 重新归一化
        norm = np.linalg.norm(avg_embedding)
        if norm > 0:
            avg_embedding = avg_embedding / norm

        # 保存声纹
        save_path = os.path.join(self.speaker_db_dir, f"{user_id}.npy")
        np.save(save_path, avg_embedding)
        self.speaker_db[user_id] = avg_embedding
        self._log(f"声纹注册成功: {user_id} (3次录音取平均)", "success")

        # 如果是第一个用户，设为管理员
        if len(self.speaker_db) == 1:
            self._log(f"用户 {user_id} 被设为管理员", "success")
        return True

    def verify_speaker(self, threshold: float = 0.65) -> tuple:
        """
        声纹验证（单独录音方式，用于手动触发）
        :param threshold: 相似度阈值
        :return: (user_id, score) 或 (None, 0.0)
        """
        if not self._campplus_ready:
            self._log("声纹模型未加载，跳过验证", "warning")
            return "unknown", 0.0

        if len(self.speaker_db) == 0:
            self._log("声纹库为空，跳过验证", "warning")
            return "unknown", 0.0

        # 录音
        audio_data = self.record_audio(3)
        if audio_data is None:
            return None, 0.0

        # 检查能量
        energy = np.sqrt(np.mean(audio_data ** 2))
        if energy < 0.01:
            self._log("未检测到语音", "warning")
            return None, 0.0

        # 语音端点检测：截取有效语音段
        voice_segment = self._voice_activity_detection(audio_data)

        # 提取声纹
        embedding = self._get_embedding(voice_segment)
        if embedding is None:
            return None, 0.0

        # 比对声纹库
        best_score = 0.0
        best_user = None
        for user_id, ref_emb in self.speaker_db.items():
            # 余弦相似度
            score = np.dot(embedding, ref_emb)
            score = float(np.clip(score, -1.0, 1.0))
            if score > best_score:
                best_score = score
                best_user = user_id

        if best_score >= threshold:
            self._log(f"声纹验证通过: {best_user} (相似度: {best_score:.2f})", "success")
            return best_user, best_score
        else:
            self._log(f"声纹验证失败: 最高相似度 {best_score:.2f} (阈值 {threshold})", "warning")
            return None, best_score

    def _listen_worker(self):
        """后台语音监听工作线程 - 持续录音 + 实时语音识别 + 实时声纹验证"""
        if not self._vosk_ready:
            self._log("Vosk 模型未加载，无法开始语音识别", "warning")
            return

        # 更新百度配置
        self.update_baidu_config()

        # 清空音频缓冲区和关闭事件
        with self._audio_buffer_lock:
            self._audio_buffer = bytearray()
        self._close_event.clear()

        try:
            engine_type = "百度云端" if self._use_baidu else "Vosk本地"
            self._log(f"语音监听开始 (引擎: {engine_type}, 声纹: {'已启用' if self._campplus_ready else '未加载'})", "info")
            stream = self.audio.open(
                format=self.FORMAT,
                channels=self.CHANNELS,
                rate=self.RATE,
                input=True,
                frames_per_buffer=self.CHUNK
            )

            # 创建新的 recognizer 实例用于持续监听
            from vosk import KaldiRecognizer
            rec = KaldiRecognizer(self.vosk_model, self.RATE)
            rec.SetWords(True)

            # 部分结果防抖参数
            partial_delay = 0.5  # 部分结果延迟处理时间（秒）

            # 百度模式下收集音频数据
            baidu_audio_buffer = [] if self._use_baidu else None

            while self.is_listening:
                # 使用非阻塞方式读取，配合close_event实现快速退出
                if self._close_event.wait(timeout=0.01):
                    break

                try:
                    data = stream.read(self.CHUNK, exception_on_overflow=False)
                except Exception:
                    if not self.is_listening:
                        break
                    continue

                # ===== 持续录音：写入环形缓冲区 =====
                with self._audio_buffer_lock:
                    self._audio_buffer.extend(data)
                    if len(self._audio_buffer) > self._audio_buffer_max_bytes:
                        self._audio_buffer = self._audio_buffer[-self._audio_buffer_max_bytes:]

                if self._use_baidu:
                    # ===== 百度云端识别模式 =====
                    if rec.AcceptWaveform(data):
                        result = json.loads(rec.Result())
                        text = result.get("text", "").strip()
                        if text:
                            baidu_text = self._recognize_from_stream(baidu_audio_buffer)
                            baidu_audio_buffer = []
                            final_text = None
                            if baidu_text:
                                final_text = self.clean_text(baidu_text)
                            elif text:
                                final_text = self.clean_text(text)

                            if final_text:
                                # 从缓冲区做声纹验证（含VAD）
                                user_id, auth_score = None, 0.0
                                if self._campplus_ready and len(self.speaker_db) > 0:
                                    with self._audio_buffer_lock:
                                        buf_copy = bytearray(self._audio_buffer)
                                    user_id, auth_score = self._verify_from_buffer(buf_copy, 3.0)

                                # 通过on_command回调传递声纹结果
                                if self.on_command:
                                    self.on_command(final_text, 0.9, user_id or "unknown", auth_score)
                                elif self.on_result:
                                    self.on_result(final_text, 0.9)
                        else:
                            baidu_text = self._recognize_from_stream(baidu_audio_buffer)
                            baidu_audio_buffer = []
                            if baidu_text:
                                final_text = self.clean_text(baidu_text)
                                user_id, auth_score = None, 0.0
                                if self._campplus_ready and len(self.speaker_db) > 0:
                                    with self._audio_buffer_lock:
                                        buf_copy = bytearray(self._audio_buffer)
                                    user_id, auth_score = self._verify_from_buffer(buf_copy, 3.0)

                                if self.on_command:
                                    self.on_command(final_text, 0.85, user_id or "unknown", auth_score)
                                elif self.on_result:
                                    self.on_result(final_text, 0.85)
                    else:
                        if baidu_audio_buffer is not None:
                            baidu_audio_buffer.append(data)
                            if len(baidu_audio_buffer) > 500:
                                baidu_audio_buffer.pop(0)
                else:
                    # ===== Vosk本地识别模式 =====
                    if self.recognizer.AcceptWaveform(data):
                        # 取消部分结果定时器
                        with self._partial_lock:
                            if self._partial_timer:
                                self._partial_timer.cancel()
                                self._partial_timer = None
                            self._partial_buffer = ""

                        result = json.loads(self.recognizer.Result())
                        text = result.get("text", "").strip()
                        text = self.clean_text(text)
                        if text:
                            confidence = 0.0
                            if "result" in result and result["result"]:
                                confs = [w.get("conf", 0.0) for w in result["result"]]
                                confidence = sum(confs) / len(confs) if confs else 0.0

                            # ===== 实时声纹验证（含VAD） =====
                            user_id, auth_score = None, 0.0
                            if self._campplus_ready and len(self.speaker_db) > 0:
                                with self._audio_buffer_lock:
                                    buf_copy = bytearray(self._audio_buffer)
                                user_id, auth_score = self._verify_from_buffer(buf_copy, 3.0)

                            # ===== 通过on_command回调（含声纹信息）=====
                            if self.on_command:
                                self.on_command(text, confidence, user_id or "unknown", auth_score)
                            elif self.on_result:
                                self.on_result(text, confidence)
                    else:
                        partial = json.loads(self.recognizer.PartialResult())
                        p_text = partial.get("partial", "").strip()
                        p_text = self.clean_text(p_text)
                        if p_text:
                            with self._partial_lock:
                                if p_text != self._partial_buffer:
                                    self._partial_buffer = p_text
                                    if self._partial_timer:
                                        self._partial_timer.cancel()
                                    self._partial_timer = threading.Timer(
                                        partial_delay,
                                        self._process_partial,
                                        args=[p_text]
                                    )
                                    self._partial_timer.start()

            # 安全关闭音频流
            try:
                stream.stop_stream()
                stream.close()
            except Exception:
                pass
            self._log("语音监听已停止", "info")
        except Exception as e:
            self._log(f"语音监听异常: {e}", "warning")
        finally:
            with self._partial_lock:
                if self._partial_timer:
                    self._partial_timer.cancel()
                    self._partial_timer = None
            self._close_event.set()

    def _recognize_from_stream(self, audio_buffer: list) -> Optional[str]:
        """从音频缓冲区识别（用于百度云端识别）"""
        if not audio_buffer or not self._baidu_recognizer:
            return None
        try:
            audio_data = b''.join(audio_buffer)
            audio_np = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32767.0
            if len(audio_np) < self.RATE * 0.3:
                return None
            return self._recognize_with_baidu(audio_np)
        except Exception as e:
            self._log(f"音频识别失败: {e}", "warning")
            return None

    def _process_partial(self, text: str):
        """处理部分识别结果（防抖后调用）"""
        with self._partial_lock:
            self._partial_buffer = ""
            self._partial_timer = None
        if text and self.on_result:
            self.on_result(text, 0.5)

    def start_listening(self):
        """开始语音监听"""
        if self.is_listening:
            self._log("语音识别已在运行中", "info")
            return

        if not self._vosk_ready or self.vosk_model is None:
            self._log("Vosk 模型未就绪", "warning")
            return

        self.is_listening = True
        self.listen_thread = threading.Thread(target=self._listen_worker, daemon=True)
        self.listen_thread.start()

    def stop_listening(self):
        """停止语音监听"""
        self.is_listening = False
        self._close_event.set()  # 立即唤醒阻塞的stream.read
        self._log("正在停止语音监听...", "info")

    def cleanup(self):
        """清理资源"""
        self.stop_listening()
        # 等待监听线程结束
        if self.listen_thread and self.listen_thread.is_alive():
            self.listen_thread.join(timeout=1.0)
        if self._audio:
            try:
                self._audio.terminate()
            except Exception:
                pass
            self._audio = None