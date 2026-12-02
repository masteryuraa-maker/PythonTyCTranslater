import os
import sys
import io
import contextlib
import subprocess
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QStackedWidget, QWidget,
    QHBoxLayout, QVBoxLayout, QFrame, QLabel, QComboBox,
    QPlainTextEdit, QPushButton
)
from PySide6.QtCore import (
    QTimer, QDateTime, Qt, QPropertyAnimation,
    QVariantAnimation, QEasingCurve, Property
)
from PySide6.QtGui import QIcon, QPainter, QColor

from ui.intro_screen import IntroScreen
from ui.history_sidebar import HistorySidebar
from ui.settings_sidebar import SettingsSidebar, THEMES
from ui.syntax_highlighter import PythonHighlighter, CppHighlighter
from transpiler.cpp_transpiler import CppTranspiler


class WhiteFadeOverlay(QWidget):
    """Opaque white curtain inside the window for smooth scene transitions."""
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


def lerp_hex_color(hex1: str, hex2: str, t: float) -> str:
    """Linearly interpolates between two hex colors for smooth gradient theme morphing."""
    c1 = QColor(hex1)
    c2 = QColor(hex2)
    r = round(c1.red() + (c2.red() - c1.red()) * t)
    g = round(c1.green() + (c2.green() - c1.green()) * t)
    b = round(c1.blue() + (c2.blue() - c1.blue()) * t)
    return QColor(r, g, b).name()


def run_python_code(source_code: str) -> tuple[str, bool]:
    if getattr(sys, 'frozen', False):
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        try:
            compiled = compile(source_code, "<PyConvert>", "exec")
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                exec(compiled, {"__name__": "__main__"})
            out = stdout_buf.getvalue()
            err = stderr_buf.getvalue()
            if err:
                return f"# Error:\n{err.strip()}", False
            return out if out.strip() else "# Program finished with no output (exit code 0).", True
        except Exception as e:
            return f"# Error ({type(e).__name__}): {e}", False
    else:
        try:
            proc = subprocess.run(
                [sys.executable, "-c", source_code],
                capture_output=True,
                text=True,
                timeout=5
            )
            if proc.returncode != 0:
                err_text = proc.stderr.strip() or f"Process exited with code {proc.returncode}"
                return f"# Error:\n{err_text}", False
            out_text = proc.stdout
            return out_text if out_text.strip() else "# Program finished with no output (exit code 0).", True
        except subprocess.TimeoutExpired:
            return "# Error (TimeoutError): Execution exceeded 5 seconds limit.", False
        except Exception as e:
            return f"# Error ({type(e).__name__}): {e}", False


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

root_h_layout = QHBoxLayout(converter_screen)
root_h_layout.setContentsMargins(0, 0, 0, 0)
root_h_layout.setSpacing(0)

# 1. Left History Sidebar
history_sidebar = HistorySidebar()
root_h_layout.addWidget(history_sidebar)

# 2. Main Workspace Area
content_widget = QWidget()
main_layout = QVBoxLayout(content_widget)
main_layout.setContentsMargins(15, 12, 15, 15)
main_layout.setSpacing(12)
root_h_layout.addWidget(content_widget)

# 3. Right Settings Sidebar
settings_sidebar = SettingsSidebar()
root_h_layout.addWidget(settings_sidebar)

# --- TOP BAR ---
top_bar = QFrame()
top_bar.setObjectName("top_bar")
top_layout = QHBoxLayout(top_bar)
top_layout.setContentsMargins(0, 0, 10, 0)
top_layout.setSpacing(0)

title_box = QFrame()
title_box_layout = QHBoxLayout(title_box)
title_box_layout.setContentsMargins(16, 6, 16, 6)

title_label = QLabel("PyConvert")
title_box_layout.addWidget(title_label)

clock_box = QFrame()
clock_box_layout = QHBoxLayout(clock_box)
clock_box_layout.setContentsMargins(0, 0, 0, 0)
clock_box_layout.setSpacing(0)

time_label = QLabel()
time_label.setAlignment(Qt.AlignCenter)

date_label = QLabel()
date_label.setAlignment(Qt.AlignCenter)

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

menu_combo = QComboBox()
menu_combo.addItems(["Menu ▾", "History", "Settings", "About (soon)"])

top_layout.addWidget(title_box)
top_layout.addStretch()
top_layout.addWidget(clock_box)
top_layout.addStretch()
top_layout.addWidget(menu_combo)

main_layout.addWidget(top_bar)

# --- WORKSPACE ---
workspace_layout = QHBoxLayout()
workspace_layout.setSpacing(12)

left_frame = QFrame()
left_frame.setObjectName("bordered_column")
left_layout = QVBoxLayout(left_frame)
left_layout.setContentsMargins(10, 10, 10, 10)

py_label = QLabel("Python 3.14")
left_layout.addWidget(py_label)

input_editor = QPlainTextEdit()
input_editor.setPlaceholderText("Enter your Python code here...")
py_highlighter = PythonHighlighter(input_editor.document())
left_layout.addWidget(input_editor)

center_layout = QVBoxLayout()
center_layout.addStretch()
translate_btn = QPushButton("Translate →")
center_layout.addWidget(translate_btn)
center_layout.addStretch()

right_frame = QFrame()
right_frame.setObjectName("bordered_column")
right_layout = QVBoxLayout(right_frame)
right_layout.setContentsMargins(10, 10, 10, 10)

lang_combo = QComboBox()
lang_combo.addItems(["C++", "Python", "C# (soon)", "C (soon)", "Delphi (soon)"])
right_layout.addWidget(lang_combo)

output_editor = QPlainTextEdit()
output_editor.setReadOnly(True)
output_editor.setPlaceholderText("Your translated code or output will appear here...")
cpp_highlighter = CppHighlighter(output_editor.document())
right_layout.addWidget(output_editor)

workspace_layout.addWidget(left_frame)
workspace_layout.addLayout(center_layout)
workspace_layout.addWidget(right_frame)
main_layout.addLayout(workspace_layout)

# --- SMOOTH GRADIENT THEME ENGINE ---
active_palette = dict(THEMES["Basic"])

def render_palette(t: dict):
    converter_screen.setStyleSheet(f"background-color: {t['bg']}; color: {t['text']};")
    content_widget.setStyleSheet(f"background-color: {t['bg']};")

    top_bar.setStyleSheet(f"""
        QFrame#top_bar {{
            background-color: {t['bg']};
            border: 2px solid {t['border']};
            border-radius: 6px;
        }}
    """)
    title_box.setStyleSheet(f"""
        QFrame {{
            background-color: {t['panel']};
            border-right: 2px solid {t['border']};
            border-top-left-radius: 4px;
            border-bottom-left-radius: 4px;
        }}
    """)
    title_label.setStyleSheet(
        f'font-family: "Comic Sans MS"; font-size: 16px; font-weight: bold; color: {t["text"]}; border: none;'
    )
    clock_box.setStyleSheet(f"""
        QFrame {{
            background-color: {t['panel']};
            border: none;
        }}
    """)
    time_label.setStyleSheet(f"""
        font-family: "Consolas";
        font-size: 14px;
        font-weight: bold;
        color: {t['text']};
        padding: 6px 14px;
        border-left: 2px solid {t['border']};
        border-right: 2px solid {t['border']};
    """)
    date_label.setStyleSheet(f"""
        font-family: "Consolas";
        font-size: 14px;
        font-weight: bold;
        color: {t['text']};
        padding: 6px 14px;
        border-right: 2px solid {t['border']};
    """)

    combo_style = f"""
        QComboBox {{
            background-color: {t['btn_bg']};
            color: {t['btn_fg']};
            border: 2px solid {t['border']};
            border-radius: 6px;
            padding: 4px 12px;
            font-family: "Segoe UI";
            font-size: 13px;
            font-weight: bold;
            min-width: 115px;
        }}
        QComboBox:hover {{
            background-color: {t['btn_hover_bg']};
            color: {t['btn_hover_fg']};
        }}
        QComboBox QAbstractItemView {{
            background-color: {t['editor_bg']};
            color: {t['editor_fg']};
            border: 2px solid {t['border']};
            selection-background-color: {t['btn_hover_bg']};
            selection-color: {t['btn_hover_fg']};
        }}
    """
    menu_combo.setStyleSheet(combo_style)
    lang_combo.setStyleSheet(combo_style)

    column_style = f"""
        QFrame#bordered_column {{
            border: 2px solid {t['border']};
            border-radius: 8px;
            background-color: {t['panel']};
        }}
    """
    left_frame.setStyleSheet(column_style)
    right_frame.setStyleSheet(column_style)

    py_label.setStyleSheet(
        f"font-weight: bold; font-size: 14px; border: none; background: transparent; color: {t['text']};"
    )

    editor_style = f"""
        background-color: {t['editor_bg']};
        color: {t['editor_fg']};
        border: 2px solid {t['border']};
        border-radius: 4px;
        font-family: "Consolas";
        font-size: 14px;
    """
    input_editor.setStyleSheet(editor_style)
    output_editor.setStyleSheet(editor_style)

    translate_btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {t['btn_bg']};
            color: {t['btn_fg']};
            border: 2px solid {t['border']};
            border-radius: 6px;
            padding: 10px 16px;
            font-weight: bold;
            font-size: 14px;
        }}
        QPushButton:hover {{
            background-color: {t['btn_hover_bg']};
            color: {t['btn_hover_fg']};
        }}
    """)

    history_sidebar.apply_theme_styles(t)
    settings_sidebar.apply_theme_styles(t)


def transition_to_theme(theme_name: str):
    global active_palette
    start_p = dict(active_palette)
    target_p = dict(THEMES.get(theme_name, THEMES["Basic"]))

    py_highlighter.set_dark_mode(target_p["dark_syntax"])
    if lang_combo.currentText() != "Python":
        cpp_highlighter.set_dark_mode(target_p["dark_syntax"])

    if hasattr(window, "theme_anim") and window.theme_anim.state() == QVariantAnimation.Running:
        window.theme_anim.stop()

    window.theme_anim = QVariantAnimation()
    window.theme_anim.setDuration(450)
    window.theme_anim.setStartValue(0.0)
    window.theme_anim.setEndValue(1.0)
    window.theme_anim.setEasingCurve(QEasingCurve.InOutCubic)

    color_keys = [
        "bg", "panel", "editor_bg", "editor_fg", "text", "border",
        "btn_bg", "btn_fg", "btn_hover_bg", "btn_hover_fg", "item_bg", "item_hover"
    ]

    def on_step(progress):
        global active_palette
        blended = {}
        for k in color_keys:
            blended[k] = lerp_hex_color(start_p[k], target_p[k], progress)
        blended["dark_syntax"] = target_p["dark_syntax"]
        active_palette = blended
        render_palette(blended)

    window.theme_anim.valueChanged.connect(on_step)
    window.theme_anim.start()


settings_sidebar.theme_selected.connect(transition_to_theme)
render_palette(active_palette)

# --- TRANSPILER, PYTHON RUNNER, MENU & HISTORY LOGIC ---
cpp_transpiler = CppTranspiler()

def on_target_lang_changed(text: str):
    if text == "Python":
        translate_btn.setText("Run ▶")
        output_editor.setPlaceholderText("Program execution output will appear here...")
        cpp_highlighter.setDocument(None)
    else:
        translate_btn.setText("Translate →")
        output_editor.setPlaceholderText("Your translated code will appear here...")
        cpp_highlighter.setDocument(output_editor.document())
        t = THEMES.get(settings_sidebar.current_theme, THEMES["Basic"])
        cpp_highlighter.set_dark_mode(t["dark_syntax"])

lang_combo.currentTextChanged.connect(on_target_lang_changed)

def handle_menu_selection(index):
    selected = menu_combo.itemText(index)
    if selected == "History":
        history_sidebar.toggle_panel()
    elif selected == "Settings":
        settings_sidebar.toggle_panel()
    menu_combo.blockSignals(True)
    menu_combo.setCurrentIndex(0)
    menu_combo.blockSignals(False)

menu_combo.activated.connect(handle_menu_selection)

def handle_translate():
    code = input_editor.toPlainText().strip()
    target_lang = lang_combo.currentText()

    if not code:
        output_editor.setPlainText("// Enter Python code on the left first")
        return

    if target_lang == "Python":
        out_text, success = run_python_code(code)
        output_editor.setPlainText(out_text)
        if not success:
            return
    elif target_lang.startswith("C++"):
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
    mode_tag = "RUN" if target_lang == "Python" else "C++"
    entry_title = f"[{time_tag} {mode_tag}] {first_line}..."

    history_sidebar.add_entry(entry_title, code, target_lang, final_code)

translate_btn.clicked.connect(handle_translate)

def load_chat_from_history(data):
    input_editor.setPlainText(data["source_code"])
    index = lang_combo.findText(data["target_lang"])
    if index >= 0:
        lang_combo.setCurrentIndex(index)
    output_editor.setPlainText(data["translated_code"])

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