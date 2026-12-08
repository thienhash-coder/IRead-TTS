# Thông báo về phần mềm bên thứ ba

Mã nguồn của IRead TTS dùng giấy phép MIT (xem `LICENSE`). Ứng dụng và bộ cài còn chứa hoặc dùng các thành phần dưới đây, mỗi thành phần theo giấy phép riêng của nó.
Thông tin giấy phép lấy từ trang PyPI của từng gói; hãy đối chiếu lại với nguồn gốc khi phát hành.

| Thành phần | Dùng để | Giấy phép |
|---|---|---|
| [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) (gói `vieneu`) | Mô hình và SDK chuyển văn bản thành giọng nói | Apache-2.0 (SDK) |
| onnxruntime | Chạy model trên CPU | MIT |
| numpy | Xử lý âm thanh | BSD-3-Clause và các giấy phép kèm theo |
| pywebview | Cửa sổ ứng dụng | BSD-3-Clause |
| lameenc (kèm bộ mã hoá LAME) | Xuất MP3 | LGPL-3.0-or-later |
| PyTorch, transformers, huggingface-hub | Chạy GPU (chỉ có trong bản GPU) | BSD-style / Apache-2.0 / Apache-2.0 |
| PyInstaller | Công cụ đóng gói (không phải thành phần chạy) | GPLv2-or-later kèm ngoại lệ cho phép phát hành ứng dụng đóng gói theo giấy phép bất kỳ |

## Ghi chú

- **Trọng số model:** giấy phép của file model (tải từ Hugging Face) có thể khác giấy phép của SDK và khác nhau giữa các phiên bản model. Hãy đọc thẻ model trước khi dùng thương mại.
- **lameenc / LAME (LGPL):** bộ cài được đóng gói dạng thư mục (không gộp thành một file), nên thư viện này nằm riêng và có thể thay bằng phiên bản khác. Mã nguồn có tại <https://pypi.org/project/lameenc/>.
- **Icon và hình ảnh trong `assets/`:** do dự án tự tạo (`assets/make_icon.py`), cùng giấy phép MIT.
