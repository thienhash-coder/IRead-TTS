"""Tạo icon IRead TTS: chữ "i" + sóng âm, nền vàng hổ phách. Chạy: python assets/make_icon.py"""
from pathlib import Path
from PIL import Image, ImageDraw

S, N = 16, 64                       # vẽ ở 1024 px rồi thu nhỏ cho mịn
BG, FG = (245, 181, 68, 255), (26, 20, 5, 255)
here = Path(__file__).resolve().parent
img = Image.new("RGBA", (N * S, N * S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([0, 0, N * S - 1, N * S - 1], radius=14 * S, fill=BG)
d.ellipse([(10 - 3.6) * S, (19.5 - 3.6) * S, (10 + 3.6) * S, (19.5 + 3.6) * S], fill=FG)   # chấm của chữ i
for x, h in ((7, 16), (18, 20), (29, 36), (40, 26), (51, 14)):                            # thân chữ i + 4 thanh sóng
    y0 = 36 - h / 2
    d.rounded_rectangle([x * S, y0 * S, (x + 6) * S, (y0 + h) * S], radius=3 * S, fill=FG)
img.resize((256, 256), Image.LANCZOS).save(here / "icon.png")
img.resize((256, 256), Image.LANCZOS).save(
    here / "app.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("OK")
