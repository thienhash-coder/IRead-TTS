@echo off
REM Cài PyTorch bản CUDA 12.8 để chạy GPU khi chạy app từ mã nguồn.
REM Cần card NVIDIA + driver mới. Chạy trong thư mục dự án.
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
python -m pip install -U pip
pip uninstall -y torch torchaudio
pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128 || goto :err
pip install "transformers==4.57.6" || goto :err
pip install -r requirements.txt || goto :err
REM transformers 4.57.6 yeu cau huggingface-hub >=0.34,<1.0; ghim lai de khoi bi goi khac nang cap len 1.x
pip install "huggingface-hub>=0.34.0,<1.0" || goto :err
pip check
echo.
echo === Kiem tra GPU ===
python app\main.py --check-gpu
goto :eof
:err
echo Cai dat loi.
exit /b 1
