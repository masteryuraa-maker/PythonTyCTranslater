from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QListWidget, QListWidgetItem
)
from PySide6.QtCore import Qt, Signal


class HistorySidebar(QFrame):
    """Бокова панель історії перекладів у фірмовій зеленій гамі PyConvert."""
    chat_selected = Signal(dict)
    new_chat_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(250)
        self.setObjectName("history_panel")
        self.setStyleSheet("""
            QFrame#history_panel {
                background-color: #68a858;
                border-right: 2px solid #000000;
            }
            QLabel {
                border: none;
                background: transparent;
                font-family: "Comic Sans MS";
                font-size: 16px;
                font-weight: bold;
                color: #132a0e;
            }
            QPushButton#new_btn, QPushButton#close_btn {
                background-color: #ecffe7;
                color: #000000;
                border: 2px solid #000000;
                border-radius: 6px;
                font-family: "Segoe UI";
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton#new_btn {
                padding: 6px 10px;
            }
            QPushButton#new_btn:hover, QPushButton#close_btn:hover {
                background-color: #2d5a27;
                color: #ffffff;
            }
            QListWidget {
                background-color: transparent;
                border: none;
                outline: none;
                font-family: "Consolas";
                font-size: 12px;
            }
            QListWidget::item {
                background-color: #ecffe7;
                color: #000000;
                border: 2px solid #000000;
                border-radius: 6px;
                padding: 8px;
                margin-bottom: 6px;
            }
            QListWidget::item:hover {
                background-color: #d8ffce;
            }
            QListWidget::item:selected {
                background-color: #2d5a27;
                color: #ffffff;
                font-weight: bold;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        header_layout = QHBoxLayout()
        title = QLabel("History")

        close_btn = QPushButton("✕")
        close_btn.setObjectName("close_btn")
        close_btn.setFixedSize(26, 26)
        close_btn.clicked.connect(self.hide)

        header_layout.addWidget(title)
        header_layout.addStretch()
        header_layout.addWidget(close_btn)
        layout.addLayout(header_layout)

        new_btn = QPushButton("+ New")
        new_btn.setObjectName("new_btn")
        new_btn.clicked.connect(self.new_chat_clicked.emit)
        layout.addWidget(new_btn)

        self.chat_list = QListWidget()
        self.chat_list.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.chat_list)

        self.hide()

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