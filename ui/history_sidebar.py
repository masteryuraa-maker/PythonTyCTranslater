from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem
)
from PySide6.QtCore import Signal, Qt, QPropertyAnimation, QEasingCurve


class HistorySidebar(QFrame):
    chat_selected = Signal(dict)
    new_chat_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.target_width = 260
        self.is_expanded = False

        self.setMinimumWidth(0)
        self.setMaximumWidth(0)

        self.setStyleSheet("""
            HistorySidebar {
                background-color: #68a858;
                border-right: 2px solid #000000;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(10)

        header_label = QLabel("Translation History")
        header_label.setStyleSheet("""
            font-family: "Segoe UI";
            font-size: 15px;
            font-weight: bold;
            color: #000000;
            border: none;
            background: transparent;
        """)
        layout.addWidget(header_label)

        self.new_chat_btn = QPushButton("+ New Translation")
        self.new_chat_btn.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #000000;
                border: 2px solid #000000;
                border-radius: 6px;
                padding: 8px 10px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #2d5a27;
                color: #ffffff;
            }
        """)
        self.new_chat_btn.clicked.connect(self.new_chat_clicked.emit)
        layout.addWidget(self.new_chat_btn)

        self.chat_list = QListWidget()
        self.chat_list.setStyleSheet("""
            QListWidget {
                background-color: #ecffe7;
                color: #000000;
                border: 2px solid #000000;
                border-radius: 6px;
                padding: 6px;
                font-family: "Consolas";
                font-size: 13px;
                outline: none;
            }
            QListWidget::item {
                background-color: #b8f2aa;
                color: #000000;
                border: 2px solid #000000;
                border-radius: 6px;
                padding: 8px 10px;
                margin-bottom: 6px;
                font-weight: bold;
            }
            QListWidget::item:hover {
                background-color: #96e084;
            }
            QListWidget::item:selected {
                background-color: #2d5a27;
                color: #ffffff;
                border: 2px solid #000000;
            }
        """)
        self.chat_list.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.chat_list)

        self.anim = QPropertyAnimation(self, b"maximumWidth")
        self.anim.setDuration(300)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)

    def toggle_panel(self):
        """Плавно відкриває або закриває панель збоку."""
        self.anim.stop()
        if not self.is_expanded:
            self.is_expanded = True
            self.anim.setStartValue(self.width())
            self.anim.setEndValue(self.target_width)
        else:
            self.is_expanded = False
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