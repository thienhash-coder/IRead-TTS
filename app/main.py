"""IRead TTS - ứng dụng chuyển văn bản tiếng Việt thành giọng nói (pywebview + SDK vieneu, v3 Turbo).

Lưu ý: mọi thuộc tính của lớp Api đều bắt đầu bằng dấu gạch dưới, vì pywebview
quét các thuộc tính công khai để đưa sang JavaScript và sẽ lỗi/chậm nếu gặp object phức tạp.
"""
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import wave
from pathlib import Path

from version import APP_DISPLAY_NAME, __version__  # noqa: E402

APP_NAME = "IReadTTS"
_BASE = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
DATA_DIR, _OLD_DIR = _BASE / APP_NAME, _BASE / "VieNeuTTS"
if _OLD_DIR.exists() and not DATA_DIR.exists():  # đổi tên từ bản cũ: giữ nguyên model và giọng đã lưu
    try:
        _OLD_DIR.rename(DATA_DIR)
    except Exception:
        DATA_DIR = _OLD_DIR
MODELS_DIR, OUT_DIR = DATA_DIR / "models", DATA_DIR / "outputs"
REFS_DIR, PREV_DIR = DATA_DIR / "refs", DATA_DIR / "previews"
LIB_FILE = DATA_DIR / "voices.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
for _d in (MODELS_DIR, OUT_DIR, REFS_DIR, PREV_DIR):
    _d.mkdir(parents=True, exist_ok=True)
# Model tải về thư mục người dùng (thư mục cài đặt có thể không ghi được).
# Phải đặt TRƯỚC khi import vieneu / huggingface_hub.
os.environ.setdefault("HF_HOME", str(MODELS_DIR))

try:
    import webview  # noqa: E402
except ImportError:  # vẫn chạy được --check-gpu khi chưa cài pywebview
    webview = None

SAMPLE_RATE = 48000
DEFAULT_VOICE = "Hải Đăng"
SAFE_AUDIO_DIRS = (OUT_DIR, PREV_DIR)


_HW = None


def explain_error(e):
    """Dịch các lỗi môi trường hay gặp sang lời khuyên dễ hiểu (giữ kèm lỗi gốc)."""
    m = str(e)
    low = m.lower()
    if "huggingface-hub" in low and "required for a normal functioning" in low:
        tip = ('Phiên bản huggingface-hub không khớp với transformers. Chạy: '
               'pip install "huggingface-hub>=0.34.0,<1.0" (install_gpu.bat đã làm sẵn bước này) rồi mở lại app.')
    elif "out of memory" in low:
        tip = "GPU hết bộ nhớ (VRAM). Hãy chuyển sang CPU hoặc đọc đoạn ngắn hơn."
    elif "no kernel image" in low:
        tip = "PyTorch không hỗ trợ kiến trúc của card này (card quá cũ). Hãy dùng CPU."
    else:
        return m
    return f"{tip} [{m[:160]}]"


def _smi():
    """Hỏi nvidia-smi: (danh sách card, phiên bản driver). Không có nvidia-smi -> ([], None)."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return [], None
    try:
        kw = {"creationflags": 0x08000000} if sys.platform == "win32" else {}  # không bật cửa sổ console
        out = subprocess.run([exe, "--query-gpu=name,driver_version", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=8, **kw).stdout
        rows = [[c.strip() for c in ln.split(",")] for ln in out.strip().splitlines() if ln.strip()]
        return [r[0] for r in rows], (rows[0][1] if rows and len(rows[0]) > 1 else None)
    except Exception:
        return [], None


def detect_hw(force=False):
    """Kiểm tra card NVIDIA, driver, PyTorch và CUDA; kèm lý do + cách khắc phục. Có cache."""
    global _HW
    if _HW is not None and not force:
        return dict(_HW)
    gpus, driver = _smi()
    hw = {"torch": False, "cuda": False, "gpu_name": None, "nvidia_smi": bool(gpus), "smi_gpus": gpus,
          "driver": driver, "torch_version": None, "cuda_build": None, "torch_error": None,
          "gpu_cc": None, "gpu_vram_mb": None, "weak": False, "arch_bad": None,
          "frozen": bool(getattr(sys, "frozen", False)), "reason": "", "reason_text": "", "fix": ""}
    try:
        import torch

        hw["torch"], hw["torch_version"] = True, str(getattr(torch, "__version__", "?"))
        hw["cuda_build"] = getattr(getattr(torch, "version", None), "cuda", None)
        hw["cuda"] = bool(torch.cuda.is_available())
        if hw["cuda"]:
            hw["gpu_name"] = torch.cuda.get_device_name(0)
            try:
                cc = tuple(torch.cuda.get_device_capability(0))
                hw["gpu_cc"] = f"{cc[0]}.{cc[1]}"
                hw["gpu_vram_mb"] = int(torch.cuda.get_device_properties(0).total_memory // (1024 * 1024))
                hw["weak"] = cc < (7, 0) or hw["gpu_vram_mb"] < 4000
                archs = list(torch.cuda.get_arch_list())
                okc = any((a.startswith("sm_") and int(a[3]) == cc[0] and int(a[4:]) <= cc[1]) or
                          (a.startswith("compute_") and (int(a[8]), int(a[9:])) <= cc) for a in archs)
                if archs and not okc:  # bản PyTorch này không có mã chạy được trên kiến trúc card
                    hw["arch_bad"], hw["cuda"] = f"{cc[0]}.{cc[1]}", False
            except Exception:
                pass
    except Exception as e:
        hw["torch_error"] = f"{type(e).__name__}: {e}"
    if hw["torch"] and hw["cuda"]:
        r = ("ok", "Dùng được GPU NVIDIA.", "")
    elif hw["arch_bad"]:
        r = ("arch_unsupported", f"PyTorch này không có mã cho kiến trúc GPU {hw['arch_bad']} (card quá cũ).",
             "Hãy dùng chế độ CPU.")
    elif not gpus and not hw["cuda"]:
        r = ("no_nvidia", "Không thấy card NVIDIA (không chạy được nvidia-smi). GPU AMD/Intel không được hỗ trợ.",
             "Nếu máy có card NVIDIA, hãy cài driver mới nhất rồi mở lại app.")
    elif not hw["torch"] and hw["torch_error"] and "No module named" not in hw["torch_error"]:
        r = ("torch_error", "Không nạp được PyTorch: " + hw["torch_error"],
             "Cài Microsoft Visual C++ Redistributable 2015-2022 (x64), hoặc cài lại PyTorch bằng install_gpu.bat.")
    elif not hw["torch"] and hw["frozen"]:
        r = ("cpu_build", "Đây là bản app CPU, không kèm PyTorch/CUDA.", "Cài bản GPU (IReadTTS-Setup-…-gpu.exe).")
    elif not hw["torch"]:
        r = ("no_torch", "Môi trường Python này chưa cài PyTorch.", "Chạy install_gpu.bat rồi mở lại app.")
    elif not hw["cuda_build"]:
        r = ("torch_cpu", f"PyTorch {hw['torch_version']} đang cài là bản CPU (không có CUDA).",
             "Chạy install_gpu.bat để thay bằng bản CUDA 12.8.")
    else:
        r = ("no_cuda", f"PyTorch (CUDA {hw['cuda_build']}) không thấy GPU.",
             "Cập nhật driver NVIDIA mới nhất rồi khởi động lại máy.")
    hw["reason"], hw["reason_text"], hw["fix"] = r
    _HW = hw
    return dict(hw)


# ---------- tiện ích âm thanh / văn bản ----------
def _to_pcm16(a):
    import numpy as np

    if hasattr(a, "detach"):
        a = a.detach().cpu().numpy()
    a = np.asarray(a).reshape(-1)
    if a.dtype.kind == "f":
        return (np.clip(a, -1.0, 1.0) * 32767).astype("<i2")
    return a.astype("<i2")


class WavOut:
    """Ghi wav 16-bit mono 48 kHz theo từng đoạn (không giữ cả file trong RAM)."""

    def __init__(self, path):
        self.path, self.frames = Path(path), 0
        self._w = wave.open(str(path), "wb")
        self._w.setnchannels(1)
        self._w.setsampwidth(2)
        self._w.setframerate(SAMPLE_RATE)

    def write(self, audio):
        pcm = _to_pcm16(audio)
        self._w.writeframes(pcm.tobytes())
        self.frames += len(pcm)

    def silence(self, sec):
        n = int(max(0.0, sec) * SAMPLE_RATE)
        if n:
            self._w.writeframes(bytes(n * 2))
            self.frames += n

    def close(self):
        self._w.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def mp3_available():
    try:
        import lameenc  # noqa: F401
        return True
    except Exception:
        return False


class Mp3Out:
    """Ghi mp3 theo từng đoạn bằng lameenc (LAME), cùng giao diện với WavOut."""

    def __init__(self, path, kbps=128, rate=SAMPLE_RATE, channels=1):
        try:
            import lameenc
        except Exception:
            raise RuntimeError("Thiếu thư viện lameenc nên chưa xuất được MP3.")
        self.path, self.frames = Path(path), 0
        self._e = lameenc.Encoder()
        self._e.set_bit_rate(int(kbps))
        self._e.set_in_sample_rate(int(rate))
        self._e.set_channels(int(channels))
        self._e.set_quality(2)
        self._f = open(path, "wb")

    def _put(self, data):
        if data:
            self._f.write(self._e.encode(data))

    def write(self, audio):
        pcm = _to_pcm16(audio)
        self._put(pcm.tobytes())
        self.frames += len(pcm)

    def silence(self, sec):
        n = int(max(0.0, sec) * SAMPLE_RATE)
        if n:
            self._put(bytes(n * 2))
            self.frames += n

    def close(self):
        try:
            self._f.write(self._e.flush())
        finally:
            self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def parse_fmt(fmt):
    fmt = (fmt or "wav").lower()
    if fmt.startswith("mp3"):
        try:
            kbps = int(fmt.split(":")[1])
        except Exception:
            kbps = 128
        return "mp3", (kbps if kbps in (96, 128, 192, 256) else 128)
    return "wav", 0


def open_writer(path, fmt):
    kind, kbps = parse_fmt(fmt)
    return Mp3Out(path, kbps) if kind == "mp3" else WavOut(path)


def out_name(folder, stem, fmt):
    return unique_path(Path(folder) / (stem + (".mp3" if parse_fmt(fmt)[0] == "mp3" else ".wav")))


def wav_to_mp3(src, dst, kbps=192):
    with wave.open(str(src), "rb") as r:
        if r.getsampwidth() != 2:
            raise ValueError("Chỉ chuyển được file wav 16-bit.")
        w = Mp3Out(dst, kbps, r.getframerate(), r.getnchannels())
        try:
            while True:
                b = r.readframes(r.getframerate())
                if not b:
                    break
                w._put(b)
        finally:
            w.close()


def unique_path(p):
    p = Path(p)
    if not p.exists():
        return p
    for i in range(2, 10000):
        q = p.with_name(f"{p.stem}_{i}{p.suffix}")
        if not q.exists():
            return q
    return p


def read_text_file(path):
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "utf-16", "cp1258"):
        try:
            return raw.decode(enc)
        except Exception:
            pass
    return raw.decode("utf-8", errors="replace")


def split_segments(text, limit=700):
    """Tách văn bản thành các đoạn (text, hết_đoạn_văn). Mỗi dòng là một đoạn văn."""
    segs = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = line.strip()
        if not line:
            continue
        pieces = [line]
        if len(line) > limit:
            pieces, cur = [], ""
            for sent in re.split(r"(?<=[.!?…])\s+", line):
                while len(sent) > limit:
                    cut = sent.rfind(" ", 0, limit)
                    cut = cut if cut > 0 else limit
                    if cur:
                        pieces.append(cur)
                        cur = ""
                    pieces.append(sent[:cut].strip())
                    sent = sent[cut:].strip()
                if cur and len(cur) + 1 + len(sent) > limit:
                    pieces.append(cur)
                    cur = sent
                else:
                    cur = (cur + " " + sent).strip()
            if cur:
                pieces.append(cur)
        pieces = [x for x in pieces if x]
        for k, piece in enumerate(pieces):
            segs.append((piece, k == len(pieces) - 1))
    return segs


def resource_path(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    return str(Path(base) / rel)


def _b64(path) -> str:
    return base64.b64encode(Path(path).read_bytes()).decode("ascii")


class Api:
    def __init__(self):
        self._window = None
        self._tts = None
        self._lock = threading.Lock()
        self._status, self._message = "loading", "Đang tải model lần đầu (cần Internet, có thể vài phút)..."
        self._presets = []
        self._dev, self._notice = "cpu", None
        self._job = None
        self._settings = self._read_settings()
        self._lib = self._read_lib()
        threading.Thread(target=self._load, args=(True,), daemon=True).start()

    # ---------- thư viện giọng clone ----------
    def _read_lib(self):
        try:
            lib = json.loads(LIB_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
        for v in lib:  # sau khi đổi tên thư mục dữ liệu, đường dẫn cũ có thể không còn đúng
            if not Path(v["file"]).exists():
                alt = REFS_DIR / Path(v["file"]).name
                if alt.exists():
                    v["file"] = str(alt)
        return lib

    def _write_lib(self):
        LIB_FILE.write_text(json.dumps(self._lib, ensure_ascii=False, indent=1), encoding="utf-8")

    def _custom(self):
        return [{"name": v["name"], "ok": v.get("ok", False)} for v in self._lib]

    # ---------- cài đặt thiết bị ----------
    def _read_settings(self):
        s = {"device": "auto", "precision": "fp32"}
        try:
            s.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
        if s["device"] not in ("auto", "cpu", "gpu"):
            s["device"] = "auto"
        if s["precision"] not in ("fp32", "int8"):
            s["precision"] = "fp32"
        return {"device": s["device"], "precision": s["precision"]}

    def _save_settings(self):
        SETTINGS_FILE.write_text(json.dumps(self._settings), encoding="utf-8")

    def get_settings(self):
        return dict(self._settings)

    def get_hw(self):
        return detect_hw()

    def recheck_hw(self):
        return detect_hw(force=True)

    def apply_settings(self, device, precision):
        if device not in ("auto", "cpu", "gpu") or precision not in ("fp32", "int8"):
            return {"ok": False, "error": "Giá trị không hợp lệ."}
        if self._status == "loading":
            return {"ok": False, "error": "Model đang được nạp, hãy đợi xong."}
        if self._job and self._job["running"]:
            return {"ok": False, "error": "Đang có tác vụ chạy, hãy đợi xong hoặc huỷ trước."}
        if device == "gpu":
            hw = detect_hw()
            if not (hw["torch"] and hw["cuda"]):
                return {"ok": False, "error": f'{hw["reason_text"]} {hw["fix"]}'.strip()}
        self._prev = dict(self._settings)
        self._settings = {"device": device, "precision": precision}
        self._save_settings()
        self._status, self._message = "loading", "Đang nạp lại model..."
        threading.Thread(target=self._load, args=(False,), daemon=True).start()
        return {"ok": True}

    # ---------- model ----------
    def _resolve(self):
        dev, hw = self._settings["device"], detect_hw()
        gpu_ok = hw["torch"] and hw["cuda"]
        if dev == "gpu" and not gpu_ok:
            raise RuntimeError(f'{hw["reason_text"]} {hw["fix"]}'.strip())
        return "gpu" if (dev == "gpu" or (dev == "auto" and gpu_ok)) else "cpu"

    def _make(self, dev):
        from vieneu import Vieneu

        if dev == "gpu":
            return Vieneu(mode="v3turbo")  # SDK tự dùng PyTorch + CUDA khi có GPU
        kw = {"mode": "v3turbo", "backend": "onnx"}  # ONNX Runtime, chạy CPU
        if self._settings["precision"] == "int8":
            kw["precision"] = "int8"  # chỉ CPU; cần VNNI
        return Vieneu(**kw)

    def _label(self):
        if self._dev == "gpu":
            return "GPU · " + (detect_hw().get("gpu_name") or "NVIDIA")
        return "CPU" + (" · int8" if self._settings["precision"] == "int8" else "")

    def _load(self, first):
        notice, dev = None, "cpu"
        try:
            try:
                dev = self._resolve()
                new = self._make(dev)
                if dev == "gpu":
                    try:
                        import torch

                        if torch.cuda.memory_reserved() == 0:
                            notice = "Đã chọn GPU nhưng chưa thấy model dùng bộ nhớ GPU, có thể SDK đang chạy bằng CPU."
                    except Exception:
                        pass
            except Exception as e:
                if not first or self._settings["device"] == "cpu":
                    raise
                notice = f"Không dùng được GPU, đã chuyển sang CPU ({explain_error(e)})."
                dev = "cpu"
                new = self._make("cpu")
            presets = [{"id": i, "label": l} for l, i in new.list_preset_voices()]
            for v in self._lib:  # đăng ký lại giọng clone đã lưu
                try:
                    new.add_voice(v["name"], v["file"], denoise=v.get("denoise", True))
                    v["ok"] = True
                except Exception:
                    v["ok"] = False
            with self._lock:
                old, self._tts = self._tts, new
            self._dev, self._presets, self._notice = dev, presets, notice
            if old is not None:
                del old
                try:
                    import torch

                    torch.cuda.empty_cache()
                except Exception:
                    pass
            self._status, self._message = "ready", "Sẵn sàng"
        except Exception as e:
            if self._tts is None:
                self._status, self._message = "error", f"Không tải được model: {explain_error(e)}"
            else:  # giữ model cũ, hoàn tác cài đặt
                self._settings = getattr(self, "_prev", self._settings)
                self._save_settings()
                self._notice = f"Không đổi được thiết bị: {explain_error(e)}"
                self._status, self._message = "ready", "Sẵn sàng"

    def get_status(self):
        return {"status": self._status, "message": self._message, "presets": self._presets,
                "custom": self._custom(), "default_voice": DEFAULT_VOICE,
                "device": self._dev, "device_label": self._label(), "notice": self._notice,
                "mp3": mp3_available(), "version": __version__}

    def get_about(self):
        return {"name": APP_DISPLAY_NAME, "version": __version__, "model": "VieNeu-TTS v3 Turbo",
                "sample_rate": SAMPLE_RATE, "data_dir": str(DATA_DIR),
                "device_label": self._label() if self._status == "ready" else None}

    def open_url(self, url):
        if url == "https://github.com/pnnbao97/VieNeu-TTS":  # chỉ mở trang ghi công
            import webbrowser

            webbrowser.open(url)

    # ---------- sinh âm thanh ----------
    def _generate(self, out_path, fn):
        with self._lock:
            audio = fn()
        with WavOut(out_path) as w:  # wav 16-bit mono 48 kHz, đồng nhất với các màn khác
            w.write(audio)
        return w.frames / SAMPLE_RATE

    def _check(self, text=None):
        if self._status != "ready":
            return "Model chưa sẵn sàng."
        if text is not None and not text.strip():
            return "Hãy nhập văn bản."
        return None

    def synthesize(self, text, voice_id, kind):
        err = self._check(text or "")
        if err:
            return {"ok": False, "error": err}
        try:
            t0 = time.time()
            out = OUT_DIR / f"tts_{time.strftime('%Y%m%d_%H%M%S')}.wav"

            def fn():
                if kind == "custom":
                    try:
                        return self._tts.infer(text.strip(), voice=voice_id)
                    except Exception:  # dự phòng: dùng thẳng file mẫu
                        e = next(v for v in self._lib if v["name"] == voice_id)
                        return self._tts.infer(text.strip(), ref_audio=e["file"], denoise=e.get("denoise", True))
                return self._tts.infer(text.strip(), voice=voice_id or DEFAULT_VOICE)

            dur = self._generate(out, fn)
            return {"ok": True, "path": str(out), "name": out.name, "duration": round(dur, 1),
                    "elapsed": round(time.time() - t0, 1), "audio": _b64(out)}
        except Exception as e:
            return {"ok": False, "error": explain_error(e)}

    def preview_voice(self, voice_id, label, kind):
        """Nghe thử một giọng: câu mẫu cố định, tạo một lần rồi lưu cache."""
        err = self._check()
        if err:
            return {"ok": False, "error": err}
        try:
            key = hashlib.sha1(f"{kind}:{voice_id}".encode()).hexdigest()[:16]
            out = PREV_DIR / f"pv_{key}.wav"
            if not out.exists():
                text = (f"Xin chào, mình là {label}." if kind == "preset"
                        else "Xin chào, đây là giọng của tôi.")
                self._generate(out, lambda: self._tts.infer(text, voice=voice_id))
            return {"ok": True, "audio": _b64(out)}
        except Exception as e:
            return {"ok": False, "error": explain_error(e)}

    def test_clone(self, text, ref_path, denoise):
        err = self._check(text or "")
        if err:
            return {"ok": False, "error": err}
        if not ref_path:
            return {"ok": False, "error": "Hãy chọn file mẫu."}
        try:
            out = PREV_DIR / "clone_test.wav"
            self._generate(out, lambda: self._tts.infer(text.strip(), ref_audio=ref_path, denoise=bool(denoise)))
            return {"ok": True, "audio": _b64(out)}
        except Exception as e:
            return {"ok": False, "error": explain_error(e)}

    def save_clone(self, name, ref_path, denoise):
        err = self._check()
        name = (name or "").strip()
        if err or not ref_path:
            return {"ok": False, "error": err or "Hãy chọn file mẫu."}
        if not name or len(name) > 40:
            return {"ok": False, "error": "Tên giọng cần từ 1 đến 40 ký tự."}
        if name in {v["name"] for v in self._lib} | {p["id"] for p in self._presets} | {p["label"] for p in self._presets}:
            return {"ok": False, "error": "Tên này đã được dùng."}
        try:
            dest = REFS_DIR / f"{uuid.uuid4().hex[:8]}{Path(ref_path).suffix.lower()}"
            shutil.copyfile(ref_path, dest)
            with self._lock:
                self._tts.add_voice(name, str(dest), denoise=bool(denoise))
            self._lib.append({"name": name, "file": str(dest), "denoise": bool(denoise), "ok": True})
            self._write_lib()
            return {"ok": True, "custom": self._custom()}
        except Exception as e:
            return {"ok": False, "error": explain_error(e)}

    def delete_clone(self, name):
        for v in list(self._lib):
            if v["name"] == name:
                try:
                    self._tts.remove_voice(name)
                except Exception:
                    pass
                Path(v["file"]).unlink(missing_ok=True)
                self._lib.remove(v)
        self._write_lib()
        return self._custom()

    # ---------- tác vụ nền: hội thoại & đọc hàng loạt ----------
    def _synth_many(self, texts, kind, vid):
        try:
            return list(self._tts.infer_batch(texts, voice=vid))
        except Exception:
            if kind != "custom":
                raise
            e = next(v for v in self._lib if v["name"] == vid)  # dự phòng: dùng thẳng file mẫu
            return [self._tts.infer(t, ref_audio=e["file"], denoise=e.get("denoise", True)) for t in texts]

    def _step(self):
        return 8 if self._dev == "gpu" else 1  # GPU: gom nhiều đoạn một lượt

    def _start_job(self, kind, fn):
        err = self._check()
        if err:
            return {"ok": False, "error": err}
        if self._job and self._job["running"]:
            return {"ok": False, "error": "Đang có tác vụ khác chạy."}
        job = {"kind": kind, "running": True, "cancel": False, "cancelled": False, "done": 0, "total": 0,
               "part": 0.0, "message": "Đang bắt đầu…", "files": [], "result": None, "error": None}
        self._job = job

        def run():
            try:
                fn(job)
            except Exception as e:
                job["error"] = explain_error(e)
            finally:
                job["cancelled"] = job["cancel"]
                job["running"] = False

        threading.Thread(target=run, daemon=True).start()
        return {"ok": True}

    def job_status(self):
        return dict(self._job) if self._job else None

    def cancel_job(self):
        if self._job and self._job["running"]:
            self._job["cancel"] = True
            self._job["message"] = "Đang huỷ…"
        return True

    def start_dialogue(self, lines, voices, gap, fmt="wav"):
        lines = [{"speaker": str(l["speaker"]), "text": str(l["text"]).strip()} for l in (lines or []) if str(l.get("text", "")).strip()]
        if not lines:
            return {"ok": False, "error": "Chưa có lời thoại."}
        if len(lines) > 500:
            return {"ok": False, "error": "Tối đa 500 câu mỗi lần."}
        speakers = list(dict.fromkeys(l["speaker"] for l in lines))
        if len(speakers) > 8 or any(sp not in (voices or {}) for sp in speakers):
            return {"ok": False, "error": "Tối đa 8 người nói và mỗi người cần một giọng."}
        gap = min(3.0, max(0.0, float(gap or 0)))
        if parse_fmt(fmt)[0] == "mp3" and not mp3_available():
            return {"ok": False, "error": "Thiếu thư viện lameenc nên chưa xuất được MP3."}
        out = out_name(OUT_DIR, f"hoithoai_{time.strftime('%Y%m%d_%H%M%S')}", fmt)

        def fn(job):
            job["total"] = len(lines)
            groups = {}
            for idx, l in enumerate(lines):
                groups.setdefault(l["speaker"], []).append((idx, l["text"]))
            pcm, done, step = [None] * len(lines), 0, self._step()
            for sp, items in groups.items():
                v = voices[sp]
                for j in range(0, len(items), step):
                    if job["cancel"]:
                        return
                    sub = items[j:j + step]
                    job["message"] = f"Đang đọc lời của {sp}…"
                    with self._lock:
                        auds = self._synth_many([t for _, t in sub], v["kind"], v["id"])
                    for (idx, _), a in zip(sub, auds):
                        pcm[idx] = _to_pcm16(a)
                    done += len(sub)
                    job["done"] = done
            job["message"] = "Đang ghép file…"
            with open_writer(out, fmt) as w:
                for i, a in enumerate(pcm):
                    w.write(a)
                    if i < len(pcm) - 1:
                        w.silence(gap)
            job["result"] = {"path": str(out), "name": out.name, "duration": round(w.frames / SAMPLE_RATE, 1)}

        return self._start_job("dialogue", fn)

    def pick_text_files(self):
        r = self._dialog("OPEN", allow_multiple=True, file_types=("Văn bản (*.txt;*.md)",))
        return self._file_info(r or [])

    def pick_folder(self):
        r = self._dialog("FOLDER")
        return (r[0] if not isinstance(r, str) else r) if r else None

    def scan_folder(self, folder):
        files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in (".txt", ".md") and p.is_file())
        return self._file_info(files)

    def _file_info(self, paths):
        return [{"path": str(p), "name": Path(p).name, "size": Path(p).stat().st_size} for p in paths
                if Path(p).suffix.lower() in (".txt", ".md")]

    def start_batch(self, paths, voice_kind, voice_id, out_dir, gap, fmt="wav"):
        paths = [Path(p) for p in (paths or [])]
        if not paths:
            return {"ok": False, "error": "Chưa chọn file nào."}
        gap = min(3.0, max(0.0, float(gap if gap is not None else 0.3)))
        if parse_fmt(fmt)[0] == "mp3" and not mp3_available():
            return {"ok": False, "error": "Thiếu thư viện lameenc nên chưa xuất được MP3."}
        out_dir = Path(out_dir) if out_dir else OUT_DIR / f"batch_{time.strftime('%Y%m%d_%H%M%S')}"
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            return {"ok": False, "error": f"Không tạo được thư mục lưu: {e}"}

        def fn(job):
            job["total"], job["result"] = len(paths), {"dir": str(out_dir)}
            step = self._step()
            for i, path in enumerate(paths):
                if job["cancel"]:
                    break
                job["message"], job["part"] = f"Đang đọc {path.name}", 0.0
                out = out_name(out_dir, path.stem, fmt)
                try:
                    segs = split_segments(read_text_file(path))
                    if not segs:
                        raise ValueError("File trống.")
                    w = open_writer(out, fmt)
                    try:
                        for j in range(0, len(segs), step):
                            if job["cancel"]:
                                break
                            chunk = segs[j:j + step]
                            with self._lock:
                                auds = self._synth_many([t for t, _ in chunk], voice_kind, voice_id)
                            for (_, para_end), a in zip(chunk, auds):
                                w.write(a)
                                w.silence(gap if para_end else 0.08)
                            job["part"] = min(1.0, (j + len(chunk)) / len(segs))
                    finally:
                        w.close()
                    if job["cancel"]:
                        out.unlink(missing_ok=True)
                        break
                    job["files"].append({"name": path.name, "ok": True, "out": out.name,
                                         "duration": round(w.frames / SAMPLE_RATE, 1)})
                except Exception as e:
                    out.unlink(missing_ok=True)
                    job["files"].append({"name": path.name, "ok": False, "error": explain_error(e)})
                job["done"], job["part"] = i + 1, 0.0

        return self._start_job("batch", fn)

    def open_dir(self, path):
        p = Path(path)
        if p.is_dir():
            if sys.platform == "win32":
                os.startfile(p)  # noqa
            else:
                subprocess.Popen(["xdg-open", str(p)])

    # ---------- file / lịch sử ----------
    def _dialog(self, kind, **kw):
        try:
            kind = getattr(webview.FileDialog, kind)      # pywebview >= 5.x
        except AttributeError:
            kind = getattr(webview, kind + "_DIALOG")      # bản cũ
        return self._window.create_file_dialog(kind, **kw)

    def pick_audio(self):
        r = self._dialog("OPEN", file_types=("Audio (*.wav;*.mp3;*.flac;*.m4a)",))
        return r[0] if r else None

    def save_as(self, path):
        src = Path(path)
        if src.parent not in SAFE_AUDIO_DIRS:
            return False
        is_mp3 = src.suffix.lower() == ".mp3"
        types = ("MP3 (*.mp3)",) if is_mp3 else (("WAV (*.wav)", "MP3 (*.mp3)") if mp3_available() else ("WAV (*.wav)",))
        r = self._dialog("SAVE", save_filename=src.name, file_types=types)
        if not r:
            return False
        dest = Path(r if isinstance(r, str) else r[0])
        if dest.suffix.lower() not in (".wav", ".mp3"):
            dest = dest.with_name(dest.name + src.suffix)
        if dest.suffix.lower() == ".mp3" and not is_mp3:
            wav_to_mp3(src, dest, 192)  # chuyển wav -> mp3 khi người dùng chọn đuôi .mp3
        else:
            if dest.suffix.lower() != src.suffix.lower():
                dest = dest.with_suffix(src.suffix)  # không chuyển mp3 -> wav
            shutil.copyfile(src, dest)
        return True

    def list_history(self):
        files = sorted([*OUT_DIR.glob("*.wav"), *OUT_DIR.glob("*.mp3")], key=lambda p: p.stat().st_mtime, reverse=True)[:50]
        return [{"name": p.name, "path": str(p),
                 "time": time.strftime("%d/%m/%Y %H:%M", time.localtime(p.stat().st_mtime))} for p in files]

    def get_audio(self, path):
        p = Path(path)
        if p.parent in SAFE_AUDIO_DIRS and p.exists() and p.stat().st_size <= 25_000_000:
            mime = "audio/mpeg" if p.suffix.lower() == ".mp3" else "audio/wav"
            return f"data:{mime};base64,{_b64(p)}"
        return None

    def delete_history(self, path):
        p = Path(path)
        if p.parent == OUT_DIR:
            p.unlink(missing_ok=True)
        return self.list_history()

    def open_folder(self):
        if sys.platform == "win32":
            os.startfile(OUT_DIR)  # noqa
        else:
            subprocess.Popen(["xdg-open", str(OUT_DIR)])


def main():
    if "--check-gpu" in sys.argv:  # chẩn đoán nhanh: python app\\main.py --check-gpu
        print(json.dumps(detect_hw(), ensure_ascii=False, indent=1))
        return
    if webview is None:
        print("Thiếu pywebview. Chạy: pip install -r requirements.txt")
        sys.exit(1)
    api = Api()
    api._window = webview.create_window(
        APP_DISPLAY_NAME, resource_path("ui/index.html"), js_api=api,
        width=1100, height=740, min_size=(900, 620), background_color="#0F1115")
    icon = Path(resource_path("assets/icon.png"))
    webview.start(icon=str(icon)) if icon.exists() else webview.start()


if __name__ == "__main__":
    main()
