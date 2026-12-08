# -*- mode: python ; coding: utf-8 -*-
# Build: pyinstaller iread_tts.spec --noconfirm
import os
import sys

sys.path.insert(0, "app")
from version import __version__, APP_DISPLAY_NAME  # noqa: E402
from PyInstaller.utils.hooks import collect_all

# VIENEU_BUILD=gpu -> kèm PyTorch/CUDA (bản GPU, rất nặng); mặc định là bản CPU (ONNX, không torch)
GPU = os.environ.get("VIENEU_BUILD", "cpu").lower() == "gpu"

datas, binaries, hiddenimports = [("app/ui", "ui"), ("assets/icon.png", "assets")], [], []
pkgs = ["vieneu", "onnxruntime", "soxr", "kaldi_native_fbank", "sea_g2p", "huggingface_hub", "webview", "lameenc"]
if GPU:
    pkgs += ["torch", "torchaudio", "transformers"]
for pkg in pkgs:
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hiddenimports += h
    except Exception as e:
        print(f"[spec] bỏ qua {pkg}: {e}")

icon = "assets/app.ico" if os.path.exists("assets/app.ico") else None

# Thông tin phiên bản hiện trong Properties của file .exe (viết bằng mẫu văn bản chuẩn của PyInstaller)
_v4 = tuple((list(int(x) for x in __version__.split(".")) + [0, 0, 0, 0])[:4])
VERSION_TEMPLATE = """VSVersionInfo(
  ffi=FixedFileInfo(filevers=%(v4)s, prodvers=%(v4)s, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', '%(name)s'), StringStruct('ProductName', '%(name)s'),
      StringStruct('InternalName', 'IReadTTS'), StringStruct('OriginalFilename', 'IReadTTS.exe'),
      StringStruct('FileVersion', '%(ver)s'), StringStruct('ProductVersion', '%(ver)s')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
version_file = "version_info.txt"
with open(version_file, "w", encoding="utf-8") as _f:
    _f.write(VERSION_TEMPLATE % {"v4": repr(_v4), "name": APP_DISPLAY_NAME, "ver": __version__})

a = Analysis(["app/main.py"], pathex=["app"], binaries=binaries, datas=datas,
             hiddenimports=hiddenimports, excludes=(["gradio", "tkinter"] if GPU else ["torch", "torchaudio", "gradio", "tkinter"]))
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="IReadTTS",
          console=False, icon=icon, version=version_file)          # đổi console=True để xem log khi gỡ lỗi
coll = COLLECT(exe, a.binaries, a.datas, name="IReadTTS")
