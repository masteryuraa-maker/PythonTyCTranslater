from transpiler.cpp_transpiler import CppTranspiler
import os
import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QStackedWidget, QWidget,
    QHBoxLayout, QVBoxLayout, QFrame, QLabel, QComboBox,
    QPlainTextEdit, QPushButton
)
from PySide6.QtCore import (
    QTimer, QDateTime, Qt, QPropertyAnimation,
    QEasingCurve, Property
)
from PySide6.QtGui import QIcon, QPainter, QColor
from ui.intro_screen import IntroScreen
from ui.history_sidebar import HistorySidebar


class WhiteFadeOverlay(QWidget):
    """Непрозора біла шторка всередині вікна: плавно розчиняє заставку у білий і відкриває конвертер."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._alpha = 0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()

    def get_alpha(self):
        return self._alpha

    def set_alpha(self, value):
        self._alpha = int(value)
        self.update()

    alpha = Property(int, get_alpha, set_alpha)

    def paintEvent(self, event):
        if self._alpha > 0:
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor(255, 255, 255, self._alpha))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.overlay = WhiteFadeOverlay(self)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.overlay.setGeometry(self.rect())


app = QApplication(sys.argv)

if getattr(sys, 'frozen', False):
    base_dir = sys._MEIPASS
else:
    base_dir = os.path.dirname(os.path.abspath(__file__))

icon_path = os.path.join(base_dir, "assets", "logo2.ico")

window = MainWindow()
window.setWindowTitle("PyConvert")
if os.path.exists(icon_path):
    window.setWindowIcon(QIcon(icon_path))
window.resize(1100, 650)

stacked_widget = QStackedWidget()
window.setCentralWidget(stacked_widget)

# --- SCENE 1: Intro Screen ---
intro_screen = IntroScreen()
stacked_widget.addWidget(intro_screen)

# --- SCENE 2: Main Converter Screen ---
converter_screen = QWidget()
converter_screen.setStyleSheet("background-color: #a7ff91; color: #132a0e;")

root_h_layout = QHBoxLayout(converter_screen)
root_h_layout.setContentsMargins(0, 0, 0, 0)
root_h_layout.setSpacing(0)

# 1. History Sidebar (collapsible)
history_sidebar = HistorySidebar()
root_h_layout.addWidget(history_sidebar)

# 2. Main Workspace Area
content_widget = QWidget()
main_layout = QVBoxLayout(content_widget)
main_layout.setContentsMargins(15, 12, 15, 15)
main_layout.setSpacing(12)
root_h_layout.addWidget(content_widget)

# --- TOP BAR ---
top_bar = QFrame()
top_bar.setObjectName("top_bar")
top_bar.setStyleSheet("""
    QFrame#top_bar {
        background-color: #a7ff91;
        border: 2px solid #000000;
        border-radius: 6px;
    }
""")
top_layout = QHBoxLayout(top_bar)
top_layout.setContentsMargins(0, 0, 10, 0)
top_layout.setSpacing(0)

# Left block "PyConvert"
title_box = QFrame()
title_box.setStyleSheet("""
    QFrame {
        background-color: #68a858;
        border-right: 2px solid #000000;
        border-top-left-radius: 4px;
        border-bottom-left-radius: 4px;
    }
""")
title_box_layout = QHBoxLayout(title_box)
title_box_layout.setContentsMargins(16, 6, 16, 6)

title_label = QLabel("PyConvert")
title_label.setStyleSheet('font-family: "Comic Sans MS"; font-size: 16px; font-weight: bold; color: #000000; border: none;')
title_box_layout.addWidget(title_label)

# Center double block [Time | Date]
clock_box = QFrame()
clock_box.setStyleSheet("""
    QFrame {
        background-color: #68a858;
        border: none;
    }
""")
clock_box_layout = QHBoxLayout(clock_box)
clock_box_layout.setContentsMargins(0, 0, 0, 0)
clock_box_layout.setSpacing(0)

time_label = QLabel()
time_label.setAlignment(Qt.AlignCenter)
time_label.setStyleSheet("""
    font-family: "Consolas";
    font-size: 14px;
    font-weight: bold;
    color: #000000;
    padding: 6px 14px;
    border-left: 2px solid #000000;
    border-right: 2px solid #000000;
""")

date_label = QLabel()
date_label.setAlignment(Qt.AlignCenter)
date_label.setStyleSheet("""
    font-family: "Consolas";
    font-size: 14px;
    font-weight: bold;
    color: #000000;
    padding: 6px 14px;
    border-right: 2px solid #000000;
""")

clock_box_layout.addWidget(time_label)
clock_box_layout.addWidget(date_label)

def update_clock():
    now = QDateTime.currentDateTime()
    time_label.setText(now.toString("HH:mm:ss"))
    date_label.setText(now.toString("dd.MM.yyyy"))

update_clock()
clock_timer = QTimer()
clock_timer.timeout.connect(update_clock)
clock_timer.start(1000)

# Right menu combobox
menu_combo = QComboBox()
menu_combo.addItems(["Menu ▾", "History", "Settings (soon)", "About (soon)"])
menu_combo.setStyleSheet("""
    QComboBox {
        background-color: #ffffff;
        color: #000000;
        border: 2px solid #000000;
        border-radius: 6px;
        padding: 4px 12px;
        font-family: "Segoe UI";
        font-size: 13px;
        font-weight: bold;
        min-width: 115px;
    }
    QComboBox:hover {
        background-color: #2d5a27;
        color: #ffffff;
    }
    QComboBox QAbstractItemView {
        background-color: #ecffe7;
        color: #000000;
        border: 2px solid #000000;
        selection-background-color: #68a858;
        selection-color: #ffffff;
    }
""")

top_layout.addWidget(title_box)
top_layout.addStretch()
top_layout.addWidget(clock_box)
top_layout.addStretch()
top_layout.addWidget(menu_combo)

main_layout.addWidget(top_bar)

# --- WORKSPACE ---
workspace_layout = QHBoxLayout()
workspace_layout.setSpacing(12)

column_frame_style = """
    QFrame#bordered_column {
        border: 2px solid #000000;
        border-radius: 8px;
        background-color: #68a858;
    }
"""

# Left column
left_frame = QFrame()
left_frame.setObjectName("bordered_column")
left_frame.setStyleSheet(column_frame_style)

left_layout = QVBoxLayout(left_frame)
left_layout.setContentsMargins(10, 10, 10, 10)

py_label = QLabel("Python 3.14")
py_label.setStyleSheet("font-weight: bold; font-size: 14px; border: none; background: transparent; color: #132a0e;")
left_layout.addWidget(py_label)

input_editor = QPlainTextEdit()
input_editor.setStyleSheet("""
    background-color: #ecffe7;
    color: #000000;
    border: 2px solid #000000;
    border-radius: 4px;
    font-family: "Consolas";
    font-size: 14px;
""")
input_editor.setPlaceholderText("Enter your Python code here...")
left_layout.addWidget(input_editor)

# Center column
center_layout = QVBoxLayout()
center_layout.addStretch()
translate_btn = QPushButton("Translate →")
translate_btn.setStyleSheet("""
    QPushButton {
        background-color: #ffffff;
        color: #000000;
        border: 2px solid #000000;
        border-radius: 6px;
        padding: 10px 16px;
        font-weight: bold;
        font-size: 14px;
    }
    QPushButton:hover {
        background-color: #2d5a27;
        color: #ffffff;
    }
""")
center_layout.addWidget(translate_btn)
center_layout.addStretch()

# Right column
right_frame = QFrame()
right_frame.setObjectName("bordered_column")
right_frame.setStyleSheet(column_frame_style)

right_layout = QVBoxLayout(right_frame)
right_layout.setContentsMargins(10, 10, 10, 10)

lang_combo = QComboBox()
lang_combo.addItems(["C++ (Basic)", "C# (soon)", "C (soon)", "Delphi (soon)"])
lang_combo.setStyleSheet("""
    QComboBox {
        background-color: #ffffff;
        color: #000000;
        border: 2px solid #000000;
        border-radius: 4px;
        padding: 4px 8px;
        font-weight: bold;
    }
    QComboBox:hover {
        background-color: #2d5a27;
        color: #ffffff;
    }
    QComboBox QAbstractItemView {
        background-color: #ecffe7;
        color: #000000;
        border: 2px solid #000000;
        selection-background-color: #68a858;
        selection-color: #ffffff;
    }
""")
right_layout.addWidget(lang_combo)

output_editor = QPlainTextEdit()
output_editor.setStyleSheet("""
    background-color: #ecffe7;
    color: #000000;
    border: 2px solid #000000;
    border-radius: 4px;
    font-family: "Consolas";
    font-size: 14px;
""")
output_editor.setReadOnly(True)
output_editor.setPlaceholderText("Your translated code will appear here...")
right_layout.addWidget(output_editor)

workspace_layout.addWidget(left_frame)
workspace_layout.addLayout(center_layout)
workspace_layout.addWidget(right_frame)
main_layout.addLayout(workspace_layout)

# --- MENU & HISTORY LOGIC ---

def handle_menu_selection(index):
    selected = menu_combo.itemText(index)
    if selected == "History":
        history_sidebar.toggle_panel()
    menu_combo.blockSignals(True)
    menu_combo.setCurrentIndex(0)
    menu_combo.blockSignals(False)

menu_combo.activated.connect(handle_menu_selection)

cpp_transpiler = CppTranspiler()

def handle_translate():
    code = input_editor.toPlainText().strip()
    target_lang = lang_combo.currentText()

    if not code:
        output_editor.setPlainText("// Enter Python code on the left to translate")
        return

    if target_lang.startswith("C++"):
        result = cpp_transpiler.transpile(code)
        output_editor.setPlainText(result.code)
        if not result.success:
            return
    else:
        result_text = f"// Target: {target_lang}\n// Translation engine coming soon...\n\n{code}"
        output_editor.setPlainText(result_text)
        
    final_code = output_editor.toPlainText()
    first_line = code.splitlines()[0][:20]
    time_tag = QDateTime.currentDateTime().toString("HH:mm")
    entry_title = f"[{time_tag}] {first_line}..."

    history_sidebar.add_entry(entry_title, code, target_lang, final_code)

translate_btn.clicked.connect(handle_translate)

def load_chat_from_history(data):
    input_editor.setPlainText(data["source_code"])
    output_editor.setPlainText(data["translated_code"])
    index = lang_combo.findText(data["target_lang"])
    if index >= 0:
        lang_combo.setCurrentIndex(index)

history_sidebar.chat_selected.connect(load_chat_from_history)

def start_new_chat():
    input_editor.clear()
    output_editor.clear()
    history_sidebar.chat_list.clearSelection()

history_sidebar.new_chat_clicked.connect(start_new_chat)

stacked_widget.addWidget(converter_screen)
window.overlay.raise_()

def go_to_converter():
    window.overlay.setGeometry(window.rect())
    window.overlay.raise_()
    window.overlay.show()

    window.fade_out_anim = QPropertyAnimation(window.overlay, b"alpha")
    window.fade_out_anim.setDuration(600)
    window.fade_out_anim.setStartValue(0)
    window.fade_out_anim.setEndValue(255)
    window.fade_out_anim.setEasingCurve(QEasingCurve.InOutQuad)

    def reveal_converter():
        stacked_widget.setCurrentWidget(converter_screen)
        window.overlay.raise_()

        window.fade_in_anim = QPropertyAnimation(window.overlay, b"alpha")
        window.fade_in_anim.setDuration(800)
        window.fade_in_anim.setStartValue(255)
        window.fade_in_anim.setEndValue(0)
        window.fade_in_anim.setEasingCurve(QEasingCurve.OutCubic)
        window.fade_in_anim.finished.connect(window.overlay.hide)
        window.fade_in_anim.start()

    window.fade_out_anim.finished.connect(reveal_converter)
    window.fade_out_anim.start()

intro_screen.finished.connect(go_to_converter)

window.show()
sys.exit(app.exec())