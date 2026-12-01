import os
import sys
from PySide6.QtWidgets import *
from PySide6.QtCore import QTimer, QDateTime, Qt
from PySide6.QtGui import QIcon
from ui.intro_screen import IntroScreen
from ui.history_sidebar import HistorySidebar

app = QApplication(sys.argv)

base_dir = os.path.dirname(os.path.abspath(__file__))
logo_path = os.path.join(base_dir, "assets", "logo1.png")

window = QMainWindow()
window.setWindowTitle("PyConvert")
if os.path.exists(logo_path):
    window.setWindowIcon(QIcon(logo_path))
window.resize(1100, 650)

stacked_widget = QStackedWidget()
window.setCentralWidget(stacked_widget)

# --- СЦЕНА 1: Анімована заставка ---
intro_screen = IntroScreen()
stacked_widget.addWidget(intro_screen)

# --- СЦЕНА 2: Основний екран конвертера ---
converter_screen = QWidget()
converter_screen.setStyleSheet("background-color: #a7ff91; color: #132a0e;")

root_h_layout = QHBoxLayout(converter_screen)
root_h_layout.setContentsMargins(0, 0, 0, 0)
root_h_layout.setSpacing(0)

# 1. Бокова панель історії
history_sidebar = HistorySidebar()
root_h_layout.addWidget(history_sidebar)

# 2. Права основна частина екрана
content_widget = QWidget()
main_layout = QVBoxLayout(content_widget)
main_layout.setContentsMargins(15, 12, 15, 15)
main_layout.setSpacing(12)
root_h_layout.addWidget(content_widget)

# --- ВЕРХНЯ ПАНЕЛЬ ---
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

# Лівий блок "PyConvert"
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

# Центральний подвійний блок [Час | Дата] з чіткими чорними смугами з обох боків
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

# Правий комбобокс меню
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

# --- РОБОЧА ЗОНА ---
workspace_layout = QHBoxLayout()
workspace_layout.setSpacing(12)

column_frame_style = """
    QFrame#bordered_column {
        border: 2px solid #000000;
        border-radius: 8px;
        background-color: #68a858;
    }
"""

# Ліва колонка (#68a858)
left_frame = QFrame()
left_frame.setObjectName("bordered_column")
left_frame.setStyleSheet(column_frame_style)

left_layout = QVBoxLayout(left_frame)
left_layout.setContentsMargins(10, 10, 10, 10)

py_label = QLabel("Python 3.14")
py_label.setStyleSheet("font-weight: bold; font-size: 14px; border: none; background: transparent; color: #132a0e;")
left_layout.addWidget(py_label)

# Поле вводу тексту — світло-світло-зелене (#ecffe7)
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

# Центральна колонка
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

# Права колонка (#68a858)
right_frame = QFrame()
right_frame.setObjectName("bordered_column")
right_frame.setStyleSheet(column_frame_style)

right_layout = QVBoxLayout(right_frame)
right_layout.setContentsMargins(10, 10, 10, 10)

lang_combo = QComboBox()
lang_combo.addItems(["C++ (soon)", "C# (soon)", "C (soon)"])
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

# Поле виводу коду — теж світло-світло-зелене (#ecffe7)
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
output_editor.setPlaceholderText("your translated code will appear here")
right_layout.addWidget(output_editor)

workspace_layout.addWidget(left_frame)
workspace_layout.addLayout(center_layout)
workspace_layout.addWidget(right_frame)
main_layout.addLayout(workspace_layout)

# --- ЛОГІКА МЕНЮ ТА ІСТОРІЇ ---

def handle_menu_selection(index):
    selected = menu_combo.itemText(index)
    if selected == "History":
        history_sidebar.setVisible(not history_sidebar.isVisible())
    menu_combo.blockSignals(True)
    menu_combo.setCurrentIndex(0)
    menu_combo.blockSignals(False)

menu_combo.activated.connect(handle_menu_selection)

def handle_translate():
    code = input_editor.toPlainText().strip()
    target_lang = lang_combo.currentText()

    if not code:
        output_editor.setPlainText("// Введіть код Python зліва для перекладу")
        return

    result_text = f"// Target: {target_lang}\n// Translation engine coming soon...\n\n{code}"
    output_editor.setPlainText(result_text)

    first_line = code.splitlines()[0][:20]
    time_tag = QDateTime.currentDateTime().toString("HH:mm")
    entry_title = f"[{time_tag}] {first_line}..."

    history_sidebar.add_entry(entry_title, code, target_lang, result_text)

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

def go_to_converter():
    stacked_widget.setCurrentWidget(converter_screen)

intro_screen.finished.connect(go_to_converter)

window.show()
sys.exit(app.exec())