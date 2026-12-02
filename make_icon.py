import os
from PIL import Image

if os.path.exists("assets/logo2.ico"):
    os.remove("assets/logo2.ico")

img = Image.open("assets/logo2.png")
img.save(
    "assets/logo2.ico",
    format="ICO",
    sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
)
print("Створено новий logo2.ico з logo2.png")