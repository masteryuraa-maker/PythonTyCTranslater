import sys
from PySide6.QtWidgets import *
from ui.intro_screen import IntroScreen

app = QApplication(sys.argv)

# Створюємо ЄДИНЕ головне вікно на всю програму
window = QMainWindow()
window.setWindowTitle("PyConvert")
window.resize(1000, 600)

# QStackedWidget — менеджер сцен усередині одного вікна
stacked_widget = QStackedWidget()
window.setCentralWidget(stacked_widget)

# --- СЦЕНА 1: Анімована заставка (логотип + підпис) ---
intro_screen = IntroScreen()
stacked_widget.addWidget(intro_screen)  # Індекс 0

# --- СЦЕНА 2: Основний екран конвертера ---
converter_screen = QWidget()
converter_screen.setStyleSheet("background-color:#00ebeb; color: #ff7f48;")

main_layout = QVBoxLayout()
converter_screen.setLayout(main_layout)

top_layout = QHBoxLayout()

title_label = QLabel("PyConvert")
title_label.setStyleSheet('font-family: "Comic Sans MS"; font-size: 14px; font-weight: bold;')

top_layout.addWidget(title_label)
top_layout.addStretch()
top_layout.addWidget(QPushButton("History"))

main_layout.addLayout(top_layout)

# Ліва колонка
workspace_layout = QHBoxLayout()
left_layout = QVBoxLayout()
left_layout.addWidget(QLabel("Python 3.14"))
input_editor = QPlainTextEdit()
input_editor.setStyleSheet("background-color: #ffffff; color: #000000;")
input_editor.setPlaceholderText("Enter your Python code here...")
left_layout.addWidget(input_editor)

# Переклад (центральна колонка)
center_layout = QVBoxLayout()
center_layout.addStretch()
translate_btn = QPushButton("Translate →")
center_layout.addWidget(translate_btn)
center_layout.addStretch()

# Права колонка
right_layout = QVBoxLayout()
lang_combo = QComboBox()
lang_combo.addItems(["C++(soon)", "C# (soon)", "C (soon)"])
right_layout.addWidget(lang_combo)
output_editor = QPlainTextEdit()
output_editor.setStyleSheet("background-color: #ffffff; color: #000000;")
output_editor.setReadOnly(True)
output_editor.setPlaceholderText("your translated code will appear here")
right_layout.addWidget(output_editor)

# Збірка робочої зони
workspace_layout.addLayout(left_layout)
workspace_layout.addLayout(center_layout)
workspace_layout.addLayout(right_layout)
main_layout.addLayout(workspace_layout)

# Логіка кнопки перекладу
def handle_translate():
    code = input_editor.toPlainText()
    target_lang = lang_combo.currentText()
    output_editor.setPlainText("soon3")

translate_btn.clicked.connect(handle_translate)

# Додаємо сцену конвертера в стек (Індекс 1)
stacked_widget.addWidget(converter_screen)

# Коли заставка закінчила анімацію — перемикаємо екран на конвертер
def go_to_converter():
    stacked_widget.setCurrentWidget(converter_screen)

intro_screen.finished.connect(go_to_converter)

# Відкриваємо єдине вікно (воно автоматично почне зі Сцени 1)
window.show()
sys.exit(app.exec())