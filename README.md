<p align="center"><img src="assets/icon.png" alt="IRead TTS" width="96"></p>

<h1 align="center">IRead TTS</h1>

<p align="center">Chuyển văn bản tiếng Việt thành giọng nói tự nhiên, xử lý ngay trên máy của bạn.</p>

IRead TTS là ứng dụng Windows có giao diện riêng, xây dựng trên mô hình mã nguồn mở [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) (v3 Turbo, âm thanh 48 kHz). Văn bản của bạn không bị gửi lên server nào; chỉ lần chạy đầu tiên cần Internet để tải model.

> IRead TTS là dự án độc lập, không phải sản phẩm chính thức của tác giả VieNeu-TTS.

## Tính năng

| | |
|---|---|
| **Văn bản → Giọng nói** | 25 giọng có sẵn, nghe thử từng giọng, chèn biểu cảm `[cười]`, `[thở dài]`, `[hắng giọng]` (thử nghiệm). Nhấn Ctrl+Enter để tạo nhanh. |
| **Hội thoại nhiều người** | Viết kịch bản dạng `Tên: lời thoại`, mỗi người một giọng, ghép thành một file. Tối đa 8 người nói và 500 câu mỗi lần. |
| **Đọc file hàng loạt** | Chọn nhiều file `.txt`, `.md` hoặc cả thư mục; mỗi file ra một file âm thanh. Có thanh tiến trình và nút huỷ. |
| **Clone giọng** | Nhân bản giọng từ file mẫu 3–8 giây, nghe thử rồi lưu vào thư viện để dùng như giọng có sẵn. |
| **Xuất WAV hoặc MP3** | WAV 16-bit mono 48 kHz, hoặc MP3 128/192 kbps. "Lưu thành…" cho chọn đuôi `.wav` / `.mp3`. |
| **CPU, GPU hoặc Tự động** | Chạy được ở mọi máy bằng CPU; có card NVIDIA thì tăng tốc bằng GPU. Có chẩn đoán chi tiết khi GPU chưa dùng được. |
| **Lịch sử** | Nghe lại, lưu lại, xoá file đã tạo. |

## Tải về và cài đặt

Bộ cài sẽ được đăng ở mục [Releases](https://github.com/thienhash-coder/IRead-TTS/releases):

- `IReadTTS-Setup-<phiên bản>-cpu.exe`: bản nhẹ, chạy bằng CPU, dùng được trên mọi máy.
- `IReadTTS-Setup-<phiên bản>-gpu.exe`: bản kèm PyTorch và CUDA, nặng hơn nhiều, chạy được CPU, GPU và Tự động. Cần card NVIDIA và driver mới.

**Yêu cầu:** Windows 10/11 64-bit và Microsoft Edge WebView2 Runtime (thường đã có sẵn; bộ cài sẽ cảnh báo nếu thiếu).

Lần chạy đầu app tải model về `%LOCALAPPDATA%\IReadTTS\models`, có thể mất vài phút. Bộ cài chưa được ký số, nên Windows SmartScreen có thể hiện cảnh báo; chọn "Chạy tiếp" nếu bạn tin nguồn tải.

## Chạy từ mã nguồn

Cần Python 3.10–3.12 (64-bit).

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app\main.py
```

Muốn chạy GPU khi chạy từ mã nguồn: chạy `install_gpu.bat` (cài PyTorch CUDA 12.8 và ghim `huggingface-hub` cho khớp `transformers`). Chẩn đoán nhanh bằng `python app\main.py --check-gpu`.

## Đóng gói

Cần [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```bat
build.bat        :: bản CPU  -> installer_output\IReadTTS-Setup-<phiên bản>-cpu.exe
build.bat gpu    :: bản GPU  -> installer_output\IReadTTS-Setup-<phiên bản>-gpu.exe
```

Số phiên bản đặt ở một chỗ duy nhất: `app/version.py`. `build.bat` tự đưa số đó vào bộ cài và thuộc tính file `.exe`.

## Cấu trúc dự án

```
app/main.py        backend (pywebview, SDK vieneu, tác vụ nền, chẩn đoán GPU)
app/ui/index.html  giao diện
app/version.py     tên và phiên bản
assets/            icon (make_icon.py tạo lại app.ico và icon.png)
iread_tts.spec     cấu hình PyInstaller (CPU/GPU)
installer.iss      script Inno Setup
build.bat, install_gpu.bat
```

## Dữ liệu người dùng

Lưu tại `%LOCALAPPDATA%\IReadTTS`: `models\` (model), `outputs\` (file đã tạo), `refs\` và `voices.json` (giọng clone), `previews\` (cache nghe thử), `settings.json`. Gỡ cài đặt không xoá thư mục này, để khỏi phải tải lại model.

## Khắc phục sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Không tải được model | Lần đầu cần Internet; kiểm tra tường lửa hoặc proxy rồi mở lại app. |
| Chọn GPU nhưng không dùng được | Mở **Cài đặt → Tình trạng máy**: app nêu lý do (bản CPU, thiếu driver, PyTorch bản CPU…) và cách sửa, có nút **Kiểm tra lại**. |
| Lỗi `huggingface-hub ... is required for a normal functioning` | Chạy `pip install "huggingface-hub>=0.34.0,<1.0"` (hoặc `install_gpu.bat`). |
| GPU yếu chạy chậm hơn CPU | Card đời cũ hoặc ít VRAM có thể không nhanh hơn CPU. Thử cả hai chế độ và so sánh thời gian xử lý. |
| Ô MP3 báo "không khả dụng" | Thiếu thư viện `lameenc`; chạy `pip install lameenc` (bản đóng gói đã kèm sẵn). |
| Cửa sổ trắng khi mở | Cài Microsoft Edge WebView2 Runtime. |

## Giới hạn hiện tại

- Chỉ hỗ trợ tăng tốc bằng card NVIDIA (CUDA). GPU AMD/Intel chưa được hỗ trợ.
- Đọc file hàng loạt hiện nhận `.txt` và `.md`.
- Biểu cảm `[cười]`, `[thở dài]`, `[hắng giọng]` là tính năng thử nghiệm của model.
- Chưa có chỉnh tốc độ đọc.

## Sử dụng giọng clone có trách nhiệm

Chỉ clone giọng của chính bạn hoặc khi có sự đồng ý rõ ràng của người đó. Không dùng để mạo danh, lừa đảo hay tạo nội dung gây hiểu nhầm. Khi công bố nội dung do AI tạo, nên nói rõ đó là giọng tổng hợp.

## Ghi công và giấy phép

- Mô hình và SDK: [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) của Phạm Nguyễn Ngọc Bảo. Giấy phép của file model có thể khác giấy phép SDK, hãy đọc thẻ model trước khi dùng thương mại.
- Xuất MP3: bộ mã hoá LAME qua thư viện lameenc (LGPL).
- Mã nguồn IRead TTS: giấy phép MIT, xem [LICENSE](LICENSE). Các thành phần bên thứ ba xem [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
