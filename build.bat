@echo off
REM Cách dùng:  build.bat        -> bản CPU (nhẹ, không PyTorch)
REM             build.bat gpu    -> bản GPU (kèm PyTorch + CUDA, rất nặng)
REM Cần Python 3.10-3.12 (64-bit) và Inno Setup 6.
set VARIANT=%1
if "%VARIANT%"=="" set VARIANT=cpu
set VIENEU_BUILD=%VARIANT%
if not exist .venv-%VARIANT% python -m venv .venv-%VARIANT%
call .venv-%VARIANT%\Scripts\activate
python -m pip install -U pip
if /i "%VARIANT%"=="gpu" (
  pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128 || goto :err
  pip install "transformers==4.57.6" || goto :err
)
pip install -r requirements.txt || goto :err
if /i "%VARIANT%"=="gpu" pip install "huggingface-hub>=0.34.0,<1.0" || goto :err
pyinstaller iread_tts.spec --noconfirm --clean || goto :err
REM Thử chạy trước khi đóng gói: dist\IReadTTS\IReadTTS.exe
for /f %%v in ('python -c "import sys; sys.path.insert(0,'app'); import version; print(version.__version__)"') do set VER=%%v
echo Phien ban: %VER%
set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (%ISCC% /DVariant=%VARIANT% /DAppVersion=%VER% installer.iss) else echo Chua cai Inno Setup - mo installer.iss bang Inno Setup Compiler va them /DVariant=%VARIANT%.
goto :eof
:err
echo Build loi.
exit /b 1
