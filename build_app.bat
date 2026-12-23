@echo off
rem build ddz.exe first with build_solver.bat; needs requirements.txt + pyinstaller
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean --windowed --uac-admin --name EndfieldCardBot ^
  --add-data "landlord_tpl.npz;." --add-data "sorter_tpl.npz;." --add-data "sorter_belt.png;." --add-binary "ddz.exe;." --collect-all rapidocr ^
  --hidden-import landlord --hidden-import darkjack --hidden-import sorter main.py
rem drop the unused video decoder to save space
del /q dist\EndfieldCardBot\_internal\cv2\opencv_videoio_ffmpeg*.dll 2>nul
copy /y LICENSE dist\EndfieldCardBot\ >nul
copy /y README.md dist\EndfieldCardBot\ >nul
