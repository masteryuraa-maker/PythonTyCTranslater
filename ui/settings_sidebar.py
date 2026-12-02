from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QButtonGroup, QWidget
)
from PySide6.QtCore import Signal, QPropertyAnimation, QEasingCurve


THEMES = {
    "Basic": {
        "bg": "#a7ff91",
        "panel": "#68a858",
        "editor_bg": "#ecffe7",
        "editor_fg": "#000000",
        "text": "#000000",
        "border": "#000000",
        "btn_bg": "#ffffff",
        "btn_fg": "#000000",
        "btn_hover_bg": "#2d5a27",
        "btn_hover_fg": "#ffffff",
        "item_bg": "#b8f2aa",
        "item_hover": "#96e084",
        "dark_syntax": False,
    },
    "Light": {
        "bg": "#f3f4f6",
        "panel": "#e5e7eb",
        "editor_bg": "#ffffff",
        "editor_fg": "#111827",
        "text": "#111827",
        "border": "#1f2937",
        "btn_bg": "#ffffff",
        "btn_fg": "#111827",
        "btn_hover_bg": "#2563eb",
        "btn_hover_fg": "#ffffff",
        "item_bg": "#f9fafb",
        "item_hover": "#dbeafe",
        "dark_syntax": False,
    },
    "Dark": {
        "bg": "#0d1117",
        "panel": "#161b22",
        "editor_bg": "#1e242c",
        "editor_fg": "#e6edf3",
        "text": "#e6edf3",
        "border": "#30363d",
        "btn_bg": "#21262d",
        "btn_fg": "#e6edf3",
        "btn_hover_bg": "#2f81f7",
        "btn_hover_fg": "#ffffff",
        "item_bg": "#21262d",
        "item_hover": "#30363d",
        "dark_syntax": True,
    },
    "Yellow": {
        "bg": "#fef08a",
        "panel": "#eab308",
        "editor_bg": "#fefce8",
        "editor_fg": "#1c1917",
        "text": "#1c1917",
        "border": "#1c1917",
        "btn_bg": "#ffffff",
        "btn_fg": "#1c1917",
        "btn_hover_bg": "#854d0e",
        "btn_hover_fg": "#ffffff",
        "item_bg": "#fde047",
        "item_hover": "#facc15",
        "dark_syntax": False,
    },
}


class SettingsSidebar(QFrame):
    theme_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.target_width = 250
        self.is_expanded = False
        self.themes_open = False
        self.current_theme = "Basic"

        self.setMinimumWidth(0)
        self.setMaximumWidth(0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Top header with title + close button [X]
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)

        self.header_label = QLabel("Settings")
        header_row.addWidget(self.header_label)
        header_row.addStretch()

        self.close_btn = QPushButton("✕")
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.clicked.connect(self.close_panel)
        header_row.addWidget(self.close_btn)

        layout.addLayout(header_row)

        # Collapsible section button (accordion / combobox style for future tabs)
        self.themes_toggle_btn = QPushButton("Themes ▸")
        self.themes_toggle_btn.clicked.connect(self.toggle_themes_section)
        layout.addWidget(self.themes_toggle_btn)

        # Container for theme choices
        self.themes_container = QWidget()
        self.themes_container.setMaximumHeight(0)
        themes_layout = QVBoxLayout(self.themes_container)
        themes_layout.setContentsMargins(6, 4, 0, 4)
        themes_layout.setSpacing(6)

        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)
        self.theme_buttons = {}

        for name in ["Basic", "Light", "Dark", "Yellow"]:
            btn = QPushButton(name)
            btn.setCheckable(True)
            if name == "Basic":
                btn.setChecked(True)
            btn.clicked.connect(lambda checked, t=name: self._on_theme_clicked(t))
            self.btn_group.addButton(btn)
            self.theme_buttons[name] = btn
            themes_layout.addWidget(btn)

        layout.addWidget(self.themes_container)
        layout.addStretch()

        # Sidebar slide animation
        self.anim = QPropertyAnimation(self, b"maximumWidth")
        self.anim.setDuration(300)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)

        # Themes section dropdown animation
        self.themes_anim = QPropertyAnimation(self.themes_container, b"maximumHeight")
        self.themes_anim.setDuration(240)
        self.themes_anim.setEasingCurve(QEasingCurve.OutCubic)

        self.apply_theme_styles(THEMES["Basic"])

    def toggle_themes_section(self):
        self.themes_anim.stop()
        if not self.themes_open:
            self.themes_open = True
            self.themes_toggle_btn.setText("Themes ▾")
            self.themes_anim.setStartValue(self.themes_container.height())
            self.themes_anim.setEndValue(185)
        else:
            self.themes_open = False
            self.themes_toggle_btn.setText("Themes ▸")
            self.themes_anim.setStartValue(self.themes_container.height())
            self.themes_anim.setEndValue(0)
        self.themes_anim.start()

    def _on_theme_clicked(self, theme_name: str):
        if theme_name == self.current_theme:
            return
        self.current_theme = theme_name
        self.theme_selected.emit(theme_name)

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

    def apply_theme_styles(self, t: dict):
        self.setStyleSheet(f"""
            SettingsSidebar {{
                background-color: {t['panel']};
                border-left: 2px solid {t['border']};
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
        self.themes_toggle_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {t['btn_bg']};
                color: {t['btn_fg']};
                border: 2px solid {t['border']};
                border-radius: 6px;
                padding: 8px 12px;
                font-family: "Segoe UI";
                font-size: 14px;
                font-weight: bold;
                text-align: left;
            }}
            QPushButton:hover {{
                background-color: {t['btn_hover_bg']};
                color: {t['btn_hover_fg']};
            }}
        """)
        for name, btn in self.theme_buttons.items():
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {t['btn_bg']};
                    color: {t['btn_fg']};
                    border: 2px solid {t['border']};
                    border-radius: 6px;
                    padding: 6px 12px;
                    font-family: "Segoe UI";
                    font-size: 13px;
                    font-weight: bold;
                    text-align: left;
                }}
                QPushButton:hover {{
                    background-color: {t['btn_hover_bg']};
                    color: {t['btn_hover_fg']};
                }}
                QPushButton:checked {{
                    background-color: {t['btn_hover_bg']};
                    color: {t['btn_hover_fg']};
                }}
            """)