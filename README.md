# 智能家居控制中心

全离线运行的 Windows 桌面应用程序，支持语音控制、手势控制、声纹认证。

## 运行环境要求

- Python 3.8+
- Windows 10/11
- 麦克风（语音控制必备）
- 摄像头（手势控制可选）

## 快速启动

```bash
pip install -r requirements.txt
python main.py
```

## 模型文件下载说明

### 1. Vosk 中文语音模型
- 下载地址：https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip
- 下载后解压到 `models/vosk-model/` 目录
- 最终路径应为：`models/vosk-model-small-cn-0.22/`

### 2. CAM++ 声纹识别模型
- 通过 ModelScope 自动下载，首次运行时会自动下载到本地缓存
- 如果自动下载失败，请手动运行：
  ```bash
  python -c "from modelscope.hub.snapshot_download import snapshot_download; snapshot_download('iic/speech_campplus_sv_zh-cn_16k-common', cache_dir='models/campplus')"
  ```

## 功能说明

### 语音控制
- 支持中文语音指令：灯光控制、空调控制、窗帘控制、电视控制
- 声纹认证：首次使用需注册声纹，后续控制需通过声纹验证
- 示例指令：
  - "开灯" / "关灯" / "亮度加" / "亮度减"
  - "打开空调" / "关闭空调" / "调到26度"
  - "打开窗帘" / "关闭窗帘"
  - "打开电视" / "关闭电视"

### 手势控制
- 耶（食指+中指伸出）：切换空调开关
- 赞（大拇指伸出）：切换灯光开关
- 食指上指：空调温度 +1℃
- 食指下指：空调温度 -1℃
- OK（拇指+食指圆圈）：切换电视开关

### 声纹认证
- 首次使用点击"声纹注册"按钮录入声纹
- 第一个注册用户自动设为管理员
- 语音控制前需通过声纹验证（阈值 0.65）

## 项目结构

```
智能家居控制中心/
├── main.py                 # 程序入口
├── gui/
│   ├── __init__.py
│   ├── main_window.py      # 主窗口布局
│   ├── device_panel.py     # 设备状态面板
│   └── log_panel.py        # 日志面板
├── modules/
│   ├── __init__.py
│   ├── device_state.py     # 设备状态管理
│   ├── command_processor.py# 指令解析
│   ├── voice_module.py     # 语音识别+声纹
│   └── gesture_module.py   # 手势识别
├── models/                 # 模型文件
├── data/speaker_db/        # 声纹数据
├── requirements.txt
└── README.md