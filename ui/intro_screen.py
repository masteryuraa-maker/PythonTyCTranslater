import os
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QGraphicsOpacityEffect
from PySide6.QtCore import (
    Qt, QTimer, QPropertyAnimation, Property,
    QEasingCurve, Signal, QParallelAnimationGroup
)
from PySide6.QtGui import QPixmap, QPainter


class SpinningImageLogo(QWidget):
    """Віджет, який завантажує реальну картинку, крутить її та збільшує до 250x250."""
    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        self.setFixedSize(280, 280)  # Область із запасом під картинку 250x250
        self.pixmap = QPixmap(image_path)

        self._angle = 0.0
        self._logo_size = 15.0  # Стартує з маленького розміру 15x15 пікселів

    def get_angle(self):
        return self._angle

    def set_angle(self, val):
        self._angle = val
        self.update()

    angle = Property(float, get_angle, set_angle)

    def get_logo_size(self):
        return self._logo_size

    def set_logo_size(self, val):
        self._logo_size = val
        self.update()

    logo_size = Property(float, get_logo_size, set_logo_size)

    def paintEvent(self, event):
        if self.pixmap.isNull():
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        # Центруємо вісь обертання рівно посередині віджета
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate(self._angle)

        size = int(self._logo_size)
        if size > 0:
            scaled = self.pixmap.scaled(
                size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            painter.drawPixmap(-scaled.width() // 2, -scaled.height() // 2, scaled)


class IntroScreen(QWidget):
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background-color: #0d1117;")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(20)

        # Шлях до твоєї картинки assets/logo1.png
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        logo_path = os.path.join(base_dir, "assets", "logo1.png")

        # 1. Твоя картинка по центру, яка спочатку маленька, крутиться і росте
        self.logo_widget = SpinningImageLogo(logo_path)
        layout.addWidget(self.logo_widget, alignment=Qt.AlignCenter)

        # 2. Текст знизу, який плавно проявиться з прозорого у синій
        self.author_label = QLabel("Made by Yurii Mazurkevych")
        self.author_label.setAlignment(Qt.AlignCenter)
        self.author_label.setStyleSheet("""
            color: #2f81f7;
            font-family: "Segoe UI";
            font-size: 28px;
            font-weight: bold;
            letter-spacing: 1px;
            background: transparent;
        """)
        layout.addWidget(self.author_label)

        # Початкова прозорість тексту — 0.0 (невидимий)
        self.text_opacity = QGraphicsOpacityEffect(self.author_label)
        self.text_opacity.setOpacity(0.0)
        self.author_label.setGraphicsEffect(self.text_opacity)

        self.start_logo_animation()

    def start_logo_animation(self):
        # Анімація обертання (3 повні оберти)
        self.rotate_anim = QPropertyAnimation(self.logo_widget, b"angle")
        self.rotate_anim.setDuration(1800)
        self.rotate_anim.setStartValue(0.0)
        self.rotate_anim.setEndValue(1080.0)
        self.rotate_anim.setEasingCurve(QEasingCurve.OutCubic)

        # Анімація збільшення: від 15px до 250px 
        self.scale_anim = QPropertyAnimation(self.logo_widget, b"logo_size")
        self.scale_anim.setDuration(1800)
        self.scale_anim.setStartValue(15.0)
        self.scale_anim.setEndValue(250.0)
        self.scale_anim.setEasingCurve(QEasingCurve.OutBack)

        self.logo_group = QParallelAnimationGroup()
        self.logo_group.addAnimation(self.rotate_anim)
        self.logo_group.addAnimation(self.scale_anim)

        # Коли картинка виросла і зупинилась — плавно проявляємо текст
        self.logo_group.finished.connect(self.start_text_fade_in)
        self.logo_group.start()

    def start_text_fade_in(self):
        self.fade_in = QPropertyAnimation(self.text_opacity, b"opacity")
        self.fade_in.setDuration(1400)
        self.fade_in.setStartValue(0.0)
        self.fade_in.setEndValue(1.0)
        self.fade_in.setEasingCurve(QEasingCurve.InOutQuad)

        self.fade_in.finished.connect(self.wait_and_finish)
        self.fade_in.start()

    def wait_and_finish(self):
        # Пауза 1.2 секунди, після чого QStackedWidget у main.py перемкне на конвертер
        QTimer.singleShot(1200, self.finished.emit)