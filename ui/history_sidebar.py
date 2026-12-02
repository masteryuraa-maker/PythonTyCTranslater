from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem
)
from PySide6.QtCore import Signal, Qt, QPropertyAnimation, QEasingCurve
from ui.settings_sidebar import THEMES


class HistorySidebar(QFrame):
    chat_selected = Signal(dict)
    new_chat_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.target_width = 260
        self.is_expanded = False

        self.setMinimumWidth(0)
        self.setMaximumWidth(0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(10)

        # Top header with title + close button [X]
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)

        self.header_label = QLabel("History")
        header_row.addWidget(self.header_label)
        header_row.addStretch()

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.clicked.connect(self.close_panel)
        header_row.addWidget(self.close_btn)

        layout.addLayout(header_row)

        self.new_chat_btn = QPushButton("+ New Translation")
        self.new_chat_btn.clicked.connect(self.new_chat_clicked.emit)
        layout.addWidget(self.new_chat_btn)

        self.chat_list = QListWidget()
        self.chat_list.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.chat_list)

        self.anim = QPropertyAnimation(self, b"maximumWidth")
        self.anim.setDuration(300)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)

        self.apply_theme_styles(THEMES["Basic"])

    def apply_theme_styles(self, t: dict):
        self.setStyleSheet(f"""
            HistorySidebar {{
                background-color: {t['panel']};
                border-right: 2px solid {t['border']};
            }}
        """)
        self.header_label.setStyleSheet(f"""
            font-family: "Segoe UI";
            font-size: 16px;
            font-weight: bold;
            color: {t['text']};
            border: none;
            background: transparent;
        """)
        self.close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {t['btn_bg']};
                color: {t['btn_fg']};
                border: 2px solid {t['border']};
                border-radius: 5px;
                font-weight: bold;
                font-size: 13px;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: #dc2626;
                color: #ffffff;
            }}
        """)
        self.new_chat_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {t['btn_bg']};
                color: {t['btn_fg']};
                border: 2px solid {t['border']};
                border-radius: 6px;
                padding: 8px 10px;
                font-weight: bold;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: {t['btn_hover_bg']};
                color: {t['btn_hover_fg']};
            }}
        """)
        self.chat_list.setStyleSheet(f"""
            QListWidget {{
                background-color: {t['editor_bg']};
                color: {t['editor_fg']};
                border: 2px solid {t['border']};
                border-radius: 6px;
                padding: 6px;
                font-family: "Consolas";
                font-size: 13px;
                outline: none;
            }}
            QListWidget::item {{
                background-color: {t['item_bg']};
                color: {t['text']};
                border: 2px solid {t['border']};
                border-radius: 6px;
                padding: 8px 10px;
                margin-bottom: 6px;
                font-weight: bold;
            }}
            QListWidget::item:hover {{
                background-color: {t['item_hover']};
            }}
            QListWidget::item:selected {{
                background-color: {t['btn_hover_bg']};
                color: {t['btn_hover_fg']};
                border: 2px solid {t['border']};
            }}
        """)

    def toggle_panel(self):
        if not self.is_expanded:
            self.open_panel()
        else:
            self.close_panel()

    def open_panel(self):
        if self.is_expanded:
            return
        self.is_expanded = True
        self.anim.stop()
        self.anim.setStartValue(self.width())
        self.anim.setEndValue(self.target_width)
        self.anim.start()

    def close_panel(self):
        if not self.is_expanded:
            return
        self.is_expanded = False
        self.anim.stop()
        self.anim.setStartValue(self.width())
        self.anim.setEndValue(0)
        self.anim.start()

    def add_entry(self, title, source_code, target_lang, translated_code):
        item = QListWidgetItem(title)
        item.setData(Qt.UserRole, {
            "source_code": source_code,
            "target_lang": target_lang,
            "translated_code": translated_code
        })
        self.chat_list.insertItem(0, item)
        self.chat_list.setCurrentItem(item)

    def _on_item_clicked(self, item):
        data = item.data(Qt.UserRole)
        if data:
            self.chat_selected.emit(data)