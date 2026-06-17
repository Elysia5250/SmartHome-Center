"""
设置对话框（PySide6）
语音识别引擎选择 + 百度 API 配置
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QRadioButton, QFrame, QWidget, QButtonGroup,
    QScrollArea, QCheckBox
)
from PySide6.QtCore import Qt, QTimer
from gui.styles import Win11Colors, WINDOW_STYLE


class SettingsDialog(QDialog):
    """设置对话框"""

    def __init__(self, parent, config_manager, log_callback):
        super().__init__(parent)
        self.config_manager = config_manager
        self.log_callback = log_callback

        self.setWindowTitle("设置")
        self.setFixedSize(520, 580)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self._build_ui()
        self.setStyleSheet(WINDOW_STYLE)

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter, QColor, QPainterPath, QBrush, QPen
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 12, 12)
        painter.setBrush(QBrush(QColor(45, 45, 45, 245)))
        painter.setPen(Qt.NoPen)
        painter.drawPath(path)
        border = QColor(80, 80, 80, 100)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(border, 1))
        painter.drawPath(path)
        painter.end()

    def _build_ui(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(20, 16, 20, 16)
        main.setSpacing(12)

        # 标题
        title = QLabel("⚙️ 设置")
        title.setObjectName("heading")
        main.addWidget(title)

        # ===== 界面显示设置 =====
        display_card = QFrame()
        display_card.setObjectName("card")
        display_layout = QVBoxLayout(display_card)
        display_layout.setContentsMargins(16, 12, 16, 12)
        display_layout.setSpacing(8)

        display_label = QLabel("📺 界面显示")
        display_label.setStyleSheet(f"color: {Win11Colors.TEXT_PRIMARY}; font-weight: bold; font-size: 13px;")
        display_layout.addWidget(display_label)

        display_desc = QLabel("设置标题栏主标题右侧的自定义小字，留空则不显示")
        display_desc.setStyleSheet(f"color: {Win11Colors.TEXT_TERTIARY}; font-size: 11px;")
        display_layout.addWidget(display_desc)

        # 自定义标题文字
        self.custom_title_entry = QLineEdit()
        self.custom_title_entry.setPlaceholderText("输入自定义文字（例如: 测试版 v1.0）")
        self.custom_title_entry.setText(self.config_manager.custom_title or "")
        display_layout.addWidget(self.custom_title_entry)

        main.addWidget(display_card)

        # ===== 语音识别设置 =====

        # 引擎选择
        engine_card = QFrame()
        engine_card.setObjectName("card")
        engine_layout = QVBoxLayout(engine_card)
        engine_layout.setContentsMargins(16, 12, 16, 12)
        engine_layout.setSpacing(8)

        engine_label = QLabel("语音识别引擎")
        engine_label.setStyleSheet(f"color: {Win11Colors.TEXT_PRIMARY}; font-weight: bold; font-size: 13px;")
        engine_layout.addWidget(engine_label)

        engine_desc = QLabel("选择语音识别方式：本地离线识别或百度云端识别")
        engine_desc.setStyleSheet(f"color: {Win11Colors.TEXT_TERTIARY}; font-size: 11px;")
        engine_layout.addWidget(engine_desc)

        self.engine_group = QButtonGroup(self)
        self.radio_local = QRadioButton("Vosk 本地识别（离线，无需网络）")
        self.radio_baidu = QRadioButton("百度云端识别（需配置API，识别率更高）")
        self.engine_group.addButton(self.radio_local, 0)
        self.engine_group.addButton(self.radio_baidu, 1)

        if self.config_manager.speech_engine == "baidu":
            self.radio_baidu.setChecked(True)
        else:
            self.radio_local.setChecked(True)

        engine_layout.addWidget(self.radio_local)
        engine_layout.addWidget(self.radio_baidu)
        main.addWidget(engine_card)

        # 百度 API 配置
        self.baidu_card = QFrame()
        self.baidu_card.setObjectName("card")
        baidu_layout = QVBoxLayout(self.baidu_card)
        baidu_layout.setContentsMargins(16, 12, 16, 12)
        baidu_layout.setSpacing(8)

        baidu_title = QLabel("百度智能云 API 配置")
        baidu_title.setStyleSheet(f"color: {Win11Colors.TEXT_PRIMARY}; font-weight: bold; font-size: 13px;")
        baidu_layout.addWidget(baidu_title)

        # App ID
        lbl = QLabel("App ID（可选）:")
        lbl.setStyleSheet(f"color: {Win11Colors.TEXT_SECONDARY}; font-size: 12px;")
        baidu_layout.addWidget(lbl)

        self.appid_entry = QLineEdit()
        self.appid_entry.setPlaceholderText("输入 App ID")
        self.appid_entry.setText(self.config_manager.baidu_app_id or "")
        baidu_layout.addWidget(self.appid_entry)

        # API Key
        lbl2 = QLabel("API Key:*")
        lbl2.setStyleSheet(f"color: {Win11Colors.TEXT_SECONDARY}; font-size: 12px;")
        baidu_layout.addWidget(lbl2)

        self.ak_entry = QLineEdit()
        self.ak_entry.setPlaceholderText("输入 API Key（必填）")
        self.ak_entry.setText(self.config_manager.baidu_api_key or "")
        baidu_layout.addWidget(self.ak_entry)

        # Secret Key
        lbl3 = QLabel("Secret Key:*")
        lbl3.setStyleSheet(f"color: {Win11Colors.TEXT_SECONDARY}; font-size: 12px;")
        baidu_layout.addWidget(lbl3)

        self.sk_entry = QLineEdit()
        self.sk_entry.setPlaceholderText("输入 Secret Key（必填）")
        self.sk_entry.setText(self.config_manager.baidu_secret_key or "")
        self.sk_entry.setEchoMode(QLineEdit.Password)
        baidu_layout.addWidget(self.sk_entry)

        # 显示/隐藏密钥
        self.show_sk_check = QCheckBox("显示 Secret Key")
        self.show_sk_check.setStyleSheet(f"color: {Win11Colors.TEXT_SECONDARY}; font-size: 11px;")
        self.show_sk_check.toggled.connect(self._toggle_sk_visibility)
        baidu_layout.addWidget(self.show_sk_check)

        main.addWidget(self.baidu_card)

        # 状态
        self.status_label = QLabel("* 标记为必填项")
        self.status_label.setStyleSheet(f"color: {Win11Colors.TEXT_TERTIARY}; font-size: 10px;")
        main.addWidget(self.status_label)

        # 按钮行
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.test_btn = QPushButton("🔗 测试连接")
        self.test_btn.setObjectName("accentBtn")
        self.test_btn.clicked.connect(self._test_connection)
        btn_row.addWidget(self.test_btn)

        btn_row.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("secondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("💾 保存")
        save_btn.setObjectName("successBtn")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)

        main.addLayout(btn_row)
        main.addStretch()

        # 监听引擎变化
        self.engine_group.buttonClicked.connect(self._on_engine_change)
        self._on_engine_change()

    def _on_engine_change(self):
        is_baidu = self.radio_baidu.isChecked()
        self.baidu_card.setEnabled(is_baidu)

    def _toggle_sk_visibility(self, checked):
        self.sk_entry.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password)

    def _test_connection(self):
        api_key = self.ak_entry.text().strip()
        secret_key = self.sk_entry.text().strip()

        if not api_key or not secret_key:
            self.status_label.setText("❌ 请先输入 API Key 和 Secret Key")
            self.status_label.setStyleSheet("color: #FF99A4; font-size: 10px;")
            return

        self.test_btn.setEnabled(False)
        self.test_btn.setText("⏳ 测试中...")
        self.status_label.setText("正在测试连接...")
        self.status_label.setStyleSheet(f"color: {Win11Colors.TEXT_TERTIARY}; font-size: 10px;")

        def test_thread():
            try:
                from modules.baidu_speech import BaiduSpeechRecognizer
                recognizer = BaiduSpeechRecognizer(
                    api_key=api_key, secret_key=secret_key,
                    app_id=self.appid_entry.text().strip()
                )
                success, msg = recognizer.test_connection()
                QTimer.singleShot(0, lambda: self._show_test_result(success, msg))
            except Exception as e:
                QTimer.singleShot(0, lambda: self._show_test_result(False, str(e)))

        import threading
        threading.Thread(target=test_thread, daemon=True).start()

    def _show_test_result(self, success, msg):
        self.test_btn.setEnabled(True)
        self.test_btn.setText("🔗 测试连接")
        if success:
            self.status_label.setText(f"✅ {msg}")
            self.status_label.setStyleSheet("color: #6CCB5F; font-size: 10px;")
        else:
            self.status_label.setText(f"❌ {msg}")
            self.status_label.setStyleSheet("color: #FF99A4; font-size: 10px;")

    def _save(self):
        self.config_manager.speech_engine = "baidu" if self.radio_baidu.isChecked() else "local"
        self.config_manager.baidu_app_id = self.appid_entry.text().strip()
        self.config_manager.baidu_api_key = self.ak_entry.text().strip()
        self.config_manager.baidu_secret_key = self.sk_entry.text().strip()
        self.config_manager.custom_title = self.custom_title_entry.text().strip()

        self.status_label.setText("✅ 配置已保存")
        self.status_label.setStyleSheet("color: #6CCB5F; font-size: 10px;")
        if self.log_callback:
            self.log_callback("配置已保存", "success")

        QTimer.singleShot(300, self.accept)
