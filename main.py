#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
智能家居控制中心 - 程序入口
在终端执行 python main.py 即可启动
"""

import sys
import os

# 确保项目根目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    """程序主入口"""
    try:
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QFont

        # 创建 Qt 应用
        app = QApplication(sys.argv)
        app.setApplicationName("智能家居控制中心")
        app.setStyle("Fusion")  # 使用 Fusion 风格作为基础（QSS 覆盖）

        # 设置全局字体
        font = QFont("Segoe UI Variable Display", 10)
        font.setStyleHint(QFont.SansSerif)
        app.setFont(font)

        # 创建并显示主窗口
        from gui.main_window import MainWindow
        window = MainWindow()
        window.fade_in(500)  # 500ms 淡入
        window.show()

        sys.exit(app.exec())
    except ImportError as e:
        print(f"=" * 60)
        print(f" 智能家居控制中心 - 启动失败")
        print(f"=" * 60)
        print(f"\n导入错误: {e}\n")
        print(f"请确保已安装所有依赖:")
        print(f"  pip install -r requirements.txt")
        print(f"\n如果缺少模型文件:")
        print(f"  1. Vosk 模型: https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip")
        print(f"     下载后解压到 models/vosk-model-small-cn-0.22/")
        print(f"  2. CAM++ 模型: 首次运行自动下载，或手动执行:")
        print(f'     python -c "from modelscope.hub.snapshot_download import snapshot_download; snapshot_download(\'iic/speech_campplus_sv_zh-cn_16k-common\', cache_dir=\'models/campplus\')"')
        print(f"\n更多信息请查看 README.md")
        sys.exit(1)
    except Exception as e:
        print(f"程序运行异常: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()