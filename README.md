# IRead TTS

Chuyển văn bản tiếng Việt thành giọng nói, chạy trên máy bạn. Dựa trên mô hình mã nguồn mở VieNeu-TTS.
Phiên bản hiện tại: xem app\version.py (đổi số ở đó, build.bat tự đưa vào bộ cài và thuộc tính file .exe).

Màn hình: Văn bản → Giọng nói · Hội thoại · Đọc file hàng loạt · Clone giọng · Lịch sử · Cài đặt · Giới thiệu.
Xuất file: WAV (16-bit mono 48 kHz) hoặc MP3 (lameenc/LAME, LGPL). "Lưu thành…" cho chọn đuôi .wav/.mp3.

Chạy thử (chưa đóng gói):
   python -m venv .venv && .venv\Scripts\activate
   pip install -r requirements.txt
   python app\main.py

Đóng gói + tạo bộ cài (cần Inno Setup 6):
   build.bat        -> IReadTTS-Setup-<phiên bản>-cpu.exe  (nhẹ, chỉ chạy CPU)
   build.bat gpu    -> IReadTTS-Setup-<phiên bản>-gpu.exe  (kèm PyTorch + CUDA, vài GB)

GPU không chạy? Mở Cài đặt > Tình trạng máy (có nút "Kiểm tra lại"): app nói rõ lý do và cách khắc phục.
Chạy từ mã nguồn: install_gpu.bat cài PyTorch CUDA 12.8; python app\main.py --check-gpu in chẩn đoán.

Icon: assets\make_icon.py tạo lại assets\app.ico và icon.png (cần Pillow).

Dữ liệu người dùng: %LOCALAPPDATA%\IReadTTS
  models\ · outputs\ · refs\ + voices.json (giọng clone) · previews\ · settings.json
Bản cũ lưu ở %LOCALAPPDATA%\VieNeuTTS sẽ tự được chuyển sang thư mục mới (giữ model và giọng đã lưu).
Bộ cài mới có AppId khác bản cũ: hãy gỡ "VieNeu TTS" cũ trong Settings > Apps nếu đã cài.
