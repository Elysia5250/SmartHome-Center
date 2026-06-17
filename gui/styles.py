"""
Windows 11 Fluent Design 风格样式表
支持深色/浅色主题 + 圆角卡片 + 按钮动画
"""


class Win11Colors:
    """Windows 11 暗色主题调色板"""
    BG_SOLID = "#202020"
    BG_CARD = "#2D2D2D"
    BG_CARD_HOVER = "#383838"
    BG_ELEVATED = "#383838"
    BG_INPUT = "#3B3B3B"
    BORDER_DEFAULT = "#454545"
    BORDER_SUBTLE = "#3A3A3A"
    BORDER_FOCUS = "#60CDFF"
    TEXT_PRIMARY = "#FFFFFF"
    TEXT_SECONDARY = "#B3B3B3"
    TEXT_TERTIARY = "#8A8A8A"
    TEXT_DISABLED = "#6B6B6B"
    ACCENT = "#60CDFF"
    ACCENT_HOVER = "#78D4FF"
    SUCCESS = "#6CCB5F"
    WARNING = "#FCE100"
    ERROR = "#FF99A4"
    SLIDER_BG = "#505050"
    SLIDER_ACTIVE = "#60CDFF"
    TITLEBAR_BG = "#1C1C1C"
    TITLEBAR_CLOSE_HOVER = "#C42B1C"
    LOG_INFO = "#B3B3B3"
    LOG_SUCCESS = "#6CCB5F"
    LOG_WARNING = "#FCE100"
    LOG_ERROR = "#FF99A4"


class Win11LightColors:
    """Windows 11 浅色主题调色板"""
    BG_SOLID = "#F3F3F3"
    BG_CARD = "#FFFFFF"
    BG_CARD_HOVER = "#F0F0F0"
    BG_ELEVATED = "#FFFFFF"
    BG_INPUT = "#FFFFFF"
    BORDER_DEFAULT = "#E0E0E0"
    BORDER_SUBTLE = "#E8E8E8"
    BORDER_FOCUS = "#0078D4"
    TEXT_PRIMARY = "#1A1A1A"
    TEXT_SECONDARY = "#616161"
    TEXT_TERTIARY = "#9E9E9E"
    TEXT_DISABLED = "#BDBDBD"
    ACCENT = "#0078D4"
    ACCENT_HOVER = "#106EBE"
    SUCCESS = "#0F7B0F"
    WARNING = "#9D5D00"
    ERROR = "#C42B1C"
    SLIDER_BG = "#D6D6D6"
    SLIDER_ACTIVE = "#0078D4"
    TITLEBAR_BG = "#F0F0F0"
    TITLEBAR_CLOSE_HOVER = "#C42B1C"
    LOG_INFO = "#616161"
    LOG_SUCCESS = "#0F7B0F"
    LOG_WARNING = "#9D5D00"
    LOG_ERROR = "#C42B1C"


def get_status_color(level: str) -> str:
    return {
        "info": Win11Colors.LOG_INFO,
        "success": Win11Colors.LOG_SUCCESS,
        "warning": Win11Colors.LOG_WARNING,
        "error": Win11Colors.LOG_ERROR,
    }.get(level, Win11Colors.LOG_INFO)


# =====================================================================
# 深色主题 QSS
# =====================================================================
WINDOW_STYLE = """
QWidget#centralWidget {
    background-color: transparent;
    border-radius: 8px;
}
QWidget#titleBar {
    background-color: #1C1C1C;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    border-bottom: 1px solid #3A3A3A;
}
QLabel#titleLabel {
    color: #FFFFFF;
    font-family: "Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI", sans-serif;
    font-size: 14px; font-weight: 600;
}
QLabel#customSubtitle {
    color: #8A8A8A; font-size: 11px; font-weight: normal;
    margin-left: 4px;
}
QPushButton#titleBtn {
    background-color: transparent; color: #FFFFFF; border: none;
    border-radius: 4px; padding: 4px 12px; font-size: 11px;
}
QPushButton#titleBtn:hover { background-color: #3D3D3D; }
QPushButton#closeBtn {
    background-color: transparent; color: #FFFFFF; border: none;
    border-radius: 4px; padding: 4px 12px; font-size: 11px;
}
QPushButton#closeBtn:hover { background-color: #C42B1C; }
QPushButton#accentBtn {
    background-color: #60CDFF; color: #1C1C1C; border: none;
    border-radius: 4px; padding: 6px 16px; font-size: 12px; font-weight: 600;
}
QPushButton#accentBtn:hover { background-color: #78D4FF; }
QPushButton#accentBtn:pressed { background-color: #4CC2FF; }
QPushButton#secondaryBtn {
    background-color: #3B3B3B; color: #FFFFFF;
    border: 1px solid #454545; border-radius: 4px; padding: 6px 16px; font-size: 12px;
}
QPushButton#secondaryBtn:hover { background-color: #454545; }
QPushButton#dangerBtn {
    background-color: #C42B1C; color: #FFFFFF; border: none;
    border-radius: 4px; padding: 6px 16px; font-size: 12px; font-weight: 600;
}
QPushButton#dangerBtn:hover { background-color: #D43425; }
QPushButton#successBtn {
    background-color: #1A7A1A; color: #FFFFFF; border: none;
    border-radius: 4px; padding: 6px 16px; font-size: 12px; font-weight: 600;
}
QPushButton#successBtn:hover { background-color: #228B22; }
QPushButton#purpleBtn {
    background-color: #7B5EA7; color: #FFFFFF; border: none;
    border-radius: 4px; padding: 6px 16px; font-size: 12px; font-weight: 600;
}
QPushButton#purpleBtn:hover { background-color: #8B6EB7; }
QFrame#card {
    background-color: #2D2D2D; border: 1px solid #3A3A3A; border-radius: 8px;
}
QFrame#cardActive {
    background-color: #2D3A2D; border: 1px solid #3A5A3A; border-radius: 8px;
}
QScrollArea { background-color: transparent; border: none; }
QScrollArea > QWidget > QWidget { background-color: transparent; }
QScrollBar:vertical { background-color: transparent; width: 8px; }
QScrollBar::handle:vertical { background-color: #505050; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background-color: #6B6B6B; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
QCheckBox#switch { spacing: 8px; color: #B3B3B3; font-size: 12px; }
QCheckBox#switch::indicator {
    width: 40px; height: 20px; border-radius: 10px;
    background-color: #505050; border: 2px solid #505050;
}
QCheckBox#switch::indicator:checked { background-color: #60CDFF; border-color: #60CDFF; }
QCheckBox#switch::indicator:hover { border-color: #6B6B6B; }
QCheckBox#switch::indicator:checked:hover { border-color: #78D4FF; }
QSlider::groove:horizontal { border: none; height: 4px; background-color: #505050; border-radius: 2px; }
QSlider::handle:horizontal {
    background-color: #FFFFFF; border: none; width: 16px; height: 16px;
    margin: -6px 0; border-radius: 8px;
}
QSlider::handle:horizontal:hover { background-color: #60CDFF; }
QSlider::sub-page:horizontal { background-color: #60CDFF; border-radius: 2px; }
QLineEdit {
    background-color: #3B3B3B; color: #FFFFFF; border: 1px solid #454545;
    border-radius: 4px; padding: 6px 10px; font-size: 12px;
    selection-background-color: #60CDFF; selection-color: #1C1C1C;
}
QLineEdit:focus { border-color: #60CDFF; }
QLineEdit:disabled { background-color: #303030; color: #6B6B6B; border-color: #3A3A3A; }
QRadioButton { spacing: 8px; color: #B3B3B3; font-size: 12px; }
QRadioButton::indicator {
    width: 16px; height: 16px; border-radius: 8px;
    border: 2px solid #505050; background-color: transparent;
}
QRadioButton::indicator:checked { border-color: #60CDFF; background-color: #60CDFF; }
QRadioButton::indicator:hover { border-color: #6B6B6B; }
QTextEdit, QPlainTextEdit { background-color: transparent; color: #B3B3B3; border: none; font-size: 12px; }
QLabel { color: #B3B3B3; font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif; }
QLabel#heading { color: #FFFFFF; font-size: 20px; font-weight: 600; }
QLabel#subheading { color: #FFFFFF; font-size: 14px; font-weight: 600; }
QToolTip {
    background-color: #3B3B3B; color: #FFFFFF; border: 1px solid #454545;
    border-radius: 4px; padding: 4px 8px; font-size: 11px;
}
"""


# =====================================================================
# 浅色主题 QSS
# =====================================================================
WINDOW_STYLE_LIGHT = """
QWidget#centralWidget {
    background-color: transparent;
    border-radius: 8px;
}
QWidget#titleBar {
    background-color: #F0F0F0;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    border-bottom: 1px solid #E0E0E0;
}
QLabel#titleLabel {
    color: #1A1A1A;
    font-family: "Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI", sans-serif;
    font-size: 14px; font-weight: 600;
}
QLabel#customSubtitle {
    color: #9E9E9E; font-size: 11px; font-weight: normal;
    margin-left: 4px;
}
QPushButton#titleBtn {
    background-color: transparent; color: #1A1A1A; border: none;
    border-radius: 4px; padding: 4px 12px; font-size: 11px;
}
QPushButton#titleBtn:hover { background-color: #E0E0E0; }
QPushButton#closeBtn {
    background-color: transparent; color: #1A1A1A; border: none;
    border-radius: 4px; padding: 4px 12px; font-size: 11px;
}
QPushButton#closeBtn:hover { background-color: #C42B1C; color: #FFFFFF; }
QPushButton#accentBtn {
    background-color: #0078D4; color: #FFFFFF; border: none;
    border-radius: 4px; padding: 6px 16px; font-size: 12px; font-weight: 600;
}
QPushButton#accentBtn:hover { background-color: #106EBE; }
QPushButton#accentBtn:pressed { background-color: #005A9E; }
QPushButton#secondaryBtn {
    background-color: #FFFFFF; color: #1A1A1A;
    border: 1px solid #E0E0E0; border-radius: 4px; padding: 6px 16px; font-size: 12px;
}
QPushButton#secondaryBtn:hover { background-color: #F0F0F0; }
QPushButton#dangerBtn {
    background-color: #C42B1C; color: #FFFFFF; border: none;
    border-radius: 4px; padding: 6px 16px; font-size: 12px; font-weight: 600;
}
QPushButton#dangerBtn:hover { background-color: #D43425; }
QPushButton#successBtn {
    background-color: #0F7B0F; color: #FFFFFF; border: none;
    border-radius: 4px; padding: 6px 16px; font-size: 12px; font-weight: 600;
}
QPushButton#successBtn:hover { background-color: #148414; }
QPushButton#purpleBtn {
    background-color: #7B5EA7; color: #FFFFFF; border: none;
    border-radius: 4px; padding: 6px 16px; font-size: 12px; font-weight: 600;
}
QPushButton#purpleBtn:hover { background-color: #8B6EB7; }
QFrame#card {
    background-color: #FFFFFF; border: 1px solid #E0E0E0; border-radius: 8px;
}
QFrame#cardActive {
    background-color: #E8F5E9; border: 1px solid #A5D6A7; border-radius: 8px;
}
QScrollArea { background-color: transparent; border: none; }
QScrollArea > QWidget > QWidget { background-color: transparent; }
QScrollBar:vertical { background-color: transparent; width: 8px; }
QScrollBar::handle:vertical { background-color: #C0C0C0; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background-color: #A0A0A0; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
QCheckBox#switch { spacing: 8px; color: #616161; font-size: 12px; }
QCheckBox#switch::indicator {
    width: 40px; height: 20px; border-radius: 10px;
    background-color: #BDBDBD; border: 2px solid #BDBDBD;
}
QCheckBox#switch::indicator:checked { background-color: #0078D4; border-color: #0078D4; }
QCheckBox#switch::indicator:hover { border-color: #999999; }
QCheckBox#switch::indicator:checked:hover { border-color: #106EBE; }
QSlider::groove:horizontal { border: none; height: 4px; background-color: #D6D6D6; border-radius: 2px; }
QSlider::handle:horizontal {
    background-color: #1A1A1A; border: none; width: 16px; height: 16px;
    margin: -6px 0; border-radius: 8px;
}
QSlider::handle:horizontal:hover { background-color: #0078D4; }
QSlider::sub-page:horizontal { background-color: #0078D4; border-radius: 2px; }
QLineEdit {
    background-color: #FFFFFF; color: #1A1A1A; border: 1px solid #E0E0E0;
    border-radius: 4px; padding: 6px 10px; font-size: 12px;
    selection-background-color: #0078D4; selection-color: #FFFFFF;
}
QLineEdit:focus { border-color: #0078D4; }
QLineEdit:disabled { background-color: #F5F5F5; color: #BDBDBD; border-color: #E0E0E0; }
QRadioButton { spacing: 8px; color: #616161; font-size: 12px; }
QRadioButton::indicator {
    width: 16px; height: 16px; border-radius: 8px;
    border: 2px solid #BDBDBD; background-color: transparent;
}
QRadioButton::indicator:checked { border-color: #0078D4; background-color: #0078D4; }
QRadioButton::indicator:hover { border-color: #999999; }
QTextEdit, QPlainTextEdit { background-color: transparent; color: #616161; border: none; font-size: 12px; }
QLabel { color: #616161; font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif; }
QLabel#heading { color: #1A1A1A; font-size: 20px; font-weight: 600; }
QLabel#subheading { color: #1A1A1A; font-size: 14px; font-weight: 600; }
QToolTip {
    background-color: #FFFFFF; color: #1A1A1A; border: 1px solid #E0E0E0;
    border-radius: 4px; padding: 4px 8px; font-size: 11px;
}
"""


def get_theme_style(is_dark: bool = True) -> str:
    """根据主题返回对应 QSS"""
    return WINDOW_STYLE if is_dark else WINDOW_STYLE_LIGHT