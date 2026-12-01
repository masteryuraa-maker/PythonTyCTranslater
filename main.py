import sys 
from PySide6.QtWidgets import QApplication, QMainWindow 
app = QApplication(sys.argv)
window = QMainWindow()
window.setWindowTitle("Py to C++")
window.resize(1000, 600)
window.show()
sys.exit(app.exec())