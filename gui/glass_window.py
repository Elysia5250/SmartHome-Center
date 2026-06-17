"""
半透明窗口基类
实现 Win11 风格的半透明背景 + 圆角 + 淡入淡出 + 最小化动画
"""

from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QRect, QTimer
from PySide6.QtGui import QPainter, QColor, QPainterPath, QBrush, QPen


class GlassWindow(QWidget):
    """
    半透明圆角窗口基类
    - 无边框窗口 + 自绘背景
    - 启动淡入 + 关闭淡出
    - 最小化缩小动画 + 恢复淡入
    - 可拖动
    """

    def __init__(self, parent=None, width=1280, height=720,
                 bg_color=QColor(32, 32, 32, 230),
                 border_radius=12):
        super().__init__(parent)
        self._bg_color = bg_color
        self._border_radius = border_radius
        self._drag_pos = None
        self._drag_offset = None
        self._saved_geometry = None  # 保存最大化前的几何

        # 无边框 + 半透明背景
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowMinimizeButtonHint |
            Qt.WindowCloseButtonHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)

        # 设置初始大小
        self.resize(width, height)

        # 窗口 opacity 动画（用于淡入淡出）
        self._opacity_anim = QPropertyAnimation(self, b"windowOpacity")
        self._opacity_anim.setDuration(350)

        # 最小化动画
        self._min_anim = None
        self._restore_geom = None

    # ===== 自绘背景 =====
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # 绘制半透明圆角背景
        path = QPainterPath()
        r = self._border_radius
        w, h = self.width(), self.height()
        path.addRoundedRect(0, 0, w, h, r, r)

        # 背景填充
        painter.setBrush(QBrush(self._bg_color))
        painter.setPen(Qt.NoPen)
        painter.drawPath(path)

        # 细微边框
        border_color = QColor(80, 80, 80, 100)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(border_color, 1))
        painter.drawPath(path)

        painter.end()

    # ===== 主题切换 =====
    def set_bg_color(self, color: QColor):
        """切换背景色并重绘"""
        self._bg_color = color
        self.update()

    # ===== 淡入效果 =====
    def fade_in(self, duration_ms=400):
        """启动时淡入"""
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self.activateWindow()
        self._opacity_anim.stop()
        self._opacity_anim.setDuration(duration_ms)
        self._opacity_anim.setStartValue(0.0)
        self._opacity_anim.setEndValue(1.0)
        self._opacity_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._opacity_anim.start()

    # ===== 淡出并关闭 =====
    def fade_out_and_close(self, duration_ms=300):
        """关闭时淡出"""
        self._opacity_anim.stop()
        self._opacity_anim.setDuration(duration_ms)
        self._opacity_anim.setStartValue(self.windowOpacity())
        self._opacity_anim.setEndValue(0.0)
        self._opacity_anim.setEasingCurve(QEasingCurve.InCubic)
        self._opacity_anim.finished.connect(self._on_fade_out_done)
        self._opacity_anim.start()

    def _on_fade_out_done(self):
        try:
            self._opacity_anim.finished.disconnect(self._on_fade_out_done)
        except RuntimeError:
            pass
        # 真正退出，不再触发 closeEvent
        self._is_closing = True
        QApplication.quit()

    # ===== 最小化动画（与关闭相同：淡出→最小化→恢复时淡入） =====
    def animate_minimize(self):
        """淡出 + 最小化"""
        if self.isMinimized():
            return
        self._restore_geom = self.geometry()
        self._opacity_anim.stop()
        self._opacity_anim.setDuration(300)
        self._opacity_anim.setStartValue(self.windowOpacity())
        self._opacity_anim.setEndValue(0.0)
        self._opacity_anim.setEasingCurve(QEasingCurve.InCubic)
        self._opacity_anim.finished.connect(self._do_minimize)
        self._opacity_anim.start()

    def _do_minimize(self):
        try:
            self._opacity_anim.finished.disconnect(self._do_minimize)
        except RuntimeError:
            pass
        self.setWindowOpacity(1.0)
        self.showMinimized()

    def showEvent(self, event):
        super().showEvent(event)
        if self._restore_geom is not None:
            geom = self._restore_geom
            self._restore_geom = None
            QTimer.singleShot(50, lambda: self._restore_with_fade(geom))

    def _restore_with_fade(self, geom):
        self.setGeometry(geom)
        self.fade_in(300)

    # ===== 拖动支持 =====
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().y() < 40:
            self._drag_pos = event.globalPosition().toPoint()
            self._drag_offset = event.position().toPoint()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None:
            new_pos = event.globalPosition().toPoint() - self._drag_offset
            self.move(new_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        self._drag_offset = None

    # ===== 子类可覆盖 =====
    def closeEvent(self, event):
        """拦截关闭事件，播放淡出动画"""
        if hasattr(self, '_is_closing') and self._is_closing:
            event.accept()
            return
        if self._opacity_anim.state() == QPropertyAnimation.Running:
            event.ignore()
            return
        self.fade_out_and_close()
        event.ignore()

    def _actual_close(self):
        """实际关闭窗口"""
        super().close()