@echo off
rem compile the landlord solver, needs Visual Studio C++ tools
setlocal
cd /d "%~dp0"
where cl >nul 2>nul
if errorlevel 1 (
  for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath`) do call "%%i\VC\Auxiliary\Build\vcvars64.bat" >nul
)
cl /nologo /std:c++20 /O2 /EHsc /utf-8 /MT ddz.cpp /Fe:ddz.exe
del ddz.obj 2>nul
