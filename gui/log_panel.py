"""
调试日志面板（PySide6）
实时显示识别结果和指令输出
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTextEdit, QPushButton, QScrollArea, QFrame
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QTextCharFormat, QColor, QTextCursor, QFont

from gui.styles import Win11Colors, get_status_color


class LogEntry(QFrame):
    """单条日志条目"""

    def __init__(self, timestamp: str, level: str, message: str, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent; border: none;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)

        # 时间戳
        time_label = QLabel(f"[{timestamp}]")
        time_label.setStyleSheet(f"color: {Win11Colors.TEXT_TERTIARY}; font-size: 11px;")
        time_label.setFixedWidth(65)
        layout.addWidget(time_label)

        # 级别标记
        level_icons = {
            "info": "ℹ️",
            "success": "✅",
            "warning": "⚠️",
            "error": "❌"
        }
        icon_label = QLabel(level_icons.get(level, "ℹ️"))
        icon_label.setStyleSheet("font-size: 11px;")
        icon_label.setFixedWidth(22)
        layout.addWidget(icon_label)

        # 消息内容
        msg_label = QLabel(message)
        msg_label.setWordWrap(True)
        msg_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        color = get_status_color(level)
        msg_label.setStyleSheet(f"color: {color}; font-size: 12px; background: transparent;")
        layout.addWidget(msg_label, 1)


class LogPanel(QWidget):
    """日志面板组件"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._log_entries = []
        self._max_entries = 200

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(8)

        # 标题栏
        header = QHBoxLayout()
        title = QLabel("📋 调试日志")
        title.setObjectName("subheading")
        header.addWidget(title)
        header.addStretch()

        clear_btn = QPushButton("清空日志")
        clear_btn.setObjectName("secondaryBtn")
        clear_btn.setFixedWidth(80)
        clear_btn.setFixedHeight(28)
        clear_btn.clicked.connect(self.clear_logs)
        header.addWidget(clear_btn)

        main_layout.addLayout(header)

        # 日志滚动区域
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self._scroll_content = QWidget()
        self._scroll_content.setStyleSheet("background: transparent;")
        self._log_layout = QVBoxLayout(self._scroll_content)
        self._log_layout.setContentsMargins(0, 0, 4, 0)
        self._log_layout.setSpacing(2)
        self._log_layout.addStretch()

        self._scroll.setWidget(self._scroll_content)
        main_layout.addWidget(self._scroll, 1)

        # 添加初始日志
        self.add_log("系统初始化完成，等待操作...", "info")

    def add_log(self, message: str, level: str = "info"):
        """添加一条日志"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")

        entry = LogEntry(timestamp, level, message)

        # 插入到 stretch 之前
        idx = self._log_layout.count() - 1
        self._log_layout.insertWidget(idx, entry)
        self._log_entries.append(entry)

        # 超过上限时移除最早的
        if len(self._log_entries) > self._max_entries:
            old = self._log_entries.pop(0)
            self._log_layout.removeWidget(old)
            old.deleteLater()

        # 滚动到底部
        QTimer.singleShot(30, self._scroll_to_bottom)

    def _scroll_to_bottom(self):
        """滚动到底部"""
        sb = self._scroll.verticalScrollBar()
        sb.setValue(sb.maximum())

    def clear_logs(self):
        """清空日志"""
        for entry in self._log_entries:
            self._log_layout.removeWidget(entry)
            entry.deleteLater()
        self._log_entries.clear()
        self.add_log("日志已清空", "info")