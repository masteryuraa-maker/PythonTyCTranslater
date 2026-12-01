import sys
from PySide6.QtWidgets import *

app = QApplication(sys.argv)

window = QMainWindow()
window.setWindowTitle("PyConvert")
window.resize(1000, 600)
window.setStyleSheet("background-color:#00ebeb; color: #ff7f48;")

central_widget = QWidget()
window.setCentralWidget(central_widget)

main_layout = QVBoxLayout()
central_widget.setLayout(main_layout)

top_layout = QHBoxLayout()

title_label = QLabel("PyConvert")
title_label.setStyleSheet('font-family: "Comic Sans MS"; font-size: 14px; font-weight: bold;')

top_layout.addWidget(title_label)
top_layout.addStretch()
top_layout.addWidget(QPushButton("History"))

main_layout.addLayout(top_layout)
#ліва колонка
workspace_layout = QHBoxLayout()
left_layout = QVBoxLayout()
left_layout.addWidget(QLabel("Python 3.14"))
input_editor = QPlainTextEdit()
input_editor.setStyleSheet("background-color: #ffffff; color: #000000;")
input_editor.setPlaceholderText("Enter your Python code here...")
left_layout.addWidget(input_editor)
#перевод
center_layout = QVBoxLayout()
center_layout.addStretch()
translate_btn = QPushButton("Translate →")
center_layout.addWidget(translate_btn)
center_layout.addStretch()
#права колонка
right_layout = QVBoxLayout()
lang_combo = QComboBox()
lang_combo.addItems(["C++(soon)", "C# (soon)", "C (soon)"])
right_layout.addWidget(lang_combo)
output_editor = QPlainTextEdit()   
output_editor.setStyleSheet("background-color: #ffffff; color: #000000;")
output_editor.setReadOnly(True)
output_editor.setPlaceholderText("your translated code will appear here")
right_layout.addWidget(output_editor)
#all in 1
workspace_layout.addLayout(left_layout)
workspace_layout.addLayout(center_layout)
workspace_layout.addLayout(right_layout)
main_layout.addLayout(workspace_layout)
# get live to  button
def handle_translate():
    code = input_editor.toPlainText()
    target_lang = lang_combo.currentText()
    output_editor.setPlainText("soon3")

translate_btn.clicked.connect(handle_translate)

window.show()
sys.exit(app.exec())