import re
from PySide6.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QFont


def _make_format(color_hex: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    fmt = QTextCharFormat()
    fmt.setForeground(QColor(color_hex))
    if bold:
        fmt.setFontWeight(QFont.Bold)
    if italic:
        fmt.setFontItalic(True)
    return fmt


class PythonHighlighter(QSyntaxHighlighter):
    """VS Code-style syntax highlighter for Python with light/dark theme support."""
    def __init__(self, parent=None, dark_mode: bool = False):
        super().__init__(parent)
        self.rules = []
        self.set_dark_mode(dark_mode)

    def set_dark_mode(self, dark_mode: bool):
        self.rules.clear()

        if dark_mode:
            c_var = "#9cdcfe"
            c_attr = "#4fc1ff"
            c_def = "#569cd6"
            c_ctrl = "#c586c0"
            c_builtin = "#4ec9b0"
            c_func = "#dcdcaa"
            c_num = "#b5cea8"
            c_str = "#ce9178"
            c_comment = "#6a9955"
        else:
            c_var = "#005cc5"
            c_attr = "#032f62"
            c_def = "#b31d28"
            c_ctrl = "#7b2cbf"
            c_builtin = "#a626a4"
            c_func = "#5a189a"
            c_num = "#116329"
            c_str = "#a34700"
            c_comment = "#5c7a56"

        self.rules.append((re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b"), _make_format(c_var)))
        self.rules.append((re.compile(r"(?<=\.)[A-Za-z_][A-Za-z0-9_]*"), _make_format(c_attr)))

        def_kw_fmt = _make_format(c_def, bold=True)
        for kw in ["def", "class", "lambda", "global", "nonlocal", "del", "import", "from", "as"]:
            self.rules.append((re.compile(rf"\b{kw}\b"), def_kw_fmt))

        ctrl_kw_fmt = _make_format(c_ctrl, bold=True)
        for kw in [
            "if", "elif", "else", "for", "while", "break", "continue",
            "return", "yield", "try", "except", "finally", "raise",
            "with", "pass", "assert", "in", "is", "not", "and", "or"
        ]:
            self.rules.append((re.compile(rf"\b{kw}\b"), ctrl_kw_fmt))

        builtin_fmt = _make_format(c_builtin, bold=True)
        for b in [
            "True", "False", "None", "self", "cls",
            "int", "float", "str", "bool", "list", "dict", "set", "tuple",
            "print", "input", "len", "range", "abs", "min", "max", "sum", "enumerate", "zip"
        ]:
            self.rules.append((re.compile(rf"\b{b}\b"), builtin_fmt))

        func_name_fmt = _make_format(c_func, bold=True)
        self.rules.append((re.compile(r"(?<=\bdef\s)[A-Za-z_][A-Za-z0-9_]*"), func_name_fmt))
        self.rules.append((re.compile(r"(?<=\bclass\s)[A-Za-z_][A-Za-z0-9_]*"), func_name_fmt))

        self.rules.append((re.compile(r"\b\d+(\.\d+)?\b"), _make_format(c_num, bold=True)))
        str_fmt = _make_format(c_str)
        self.rules.append((re.compile(r'[fFrRbB]?"[^"\\]*(\\.[^"\\]*)*"'), str_fmt))
        self.rules.append((re.compile(r"[fFrRbB]?'[^'\\]*(\\.[^'\\]*)*'"), str_fmt))
        self.rules.append((re.compile(r"#[^\n]*"), _make_format(c_comment, italic=True)))
        self.rehighlight()

    def highlightBlock(self, text: str):
        for pattern, fmt in self.rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


class CppHighlighter(QSyntaxHighlighter):
    """VS Code-style syntax highlighter for C++ with light/dark theme support."""
    def __init__(self, parent=None, dark_mode: bool = False):
        super().__init__(parent)
        self.rules = []
        self.set_dark_mode(dark_mode)

    def set_dark_mode(self, dark_mode: bool):
        self.rules.clear()

        if dark_mode:
            c_var = "#9cdcfe"
            c_type = "#569cd6"
            c_ctrl = "#c586c0"
            c_prep = "#c586c0"
            c_std = "#4ec9b0"
            c_num = "#b5cea8"
            c_str = "#ce9178"
            c_comment = "#6a9955"
        else:
            c_var = "#005cc5"
            c_type = "#b31d28"
            c_ctrl = "#7b2cbf"
            c_prep = "#5a189a"
            c_std = "#0e7490"
            c_num = "#116329"
            c_str = "#a34700"
            c_comment = "#5c7a56"

        self.rules.append((re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b"), _make_format(c_var)))

        type_fmt = _make_format(c_type, bold=True)
        for t in [
            "int", "double", "float", "bool", "void", "char", "auto",
            "class", "struct", "public", "private", "protected",
            "template", "typename", "const", "static", "virtual", "override",
            "true", "false", "nullptr", "this", "new", "delete"
        ]:
            self.rules.append((re.compile(rf"\b{t}\b"), type_fmt))

        ctrl_fmt = _make_format(c_ctrl, bold=True)
        for kw in [
            "if", "else", "for", "while", "do", "switch", "case", "default",
            "break", "continue", "return", "try", "catch", "throw"
        ]:
            self.rules.append((re.compile(rf"\b{kw}\b"), ctrl_fmt))

        self.rules.append((re.compile(r"^\s*#[a-zA-Z_]+.*"), _make_format(c_prep, bold=True)))
        self.rules.append((re.compile(r"\bstd::[A-Za-z_][A-Za-z0-9_]*"), _make_format(c_std, bold=True)))
        self.rules.append((re.compile(r"\b\d+(\.\d+)?\b"), _make_format(c_num, bold=True)))
        self.rules.append((re.compile(r'"[^"\\]*(\\.[^"\\]*)*"'), _make_format(c_str)))
        self.rules.append((re.compile(r"//[^\n]*"), _make_format(c_comment, italic=True)))
        self.rehighlight()

    def highlightBlock(self, text: str):
        for pattern, fmt in self.rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)