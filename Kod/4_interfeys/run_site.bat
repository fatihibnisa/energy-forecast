@echo off
chcp 65001 >nul
title Elektr iste'moli prognozi
cd /d "%~dp0"
set "KOD=%~dp0.."
set "VENV=%KOD%\.venv"
set "PYEXE=%VENV%\Scripts\python.exe"

rem --- 0. Fleshkada tayyor Python bo'lsa (BMI_loyihalar\python) - hech narsa o'rnatilmaydi ---
set "PORTABLE=%~dp0..\..\..\python\python.exe"
if exist "%PORTABLE%" (
    set "PYEXE=%PORTABLE%"
    set "PYTHONHOME="
    set "PYTHONPATH="
    set "PYTHONNOUSERSITE=1"
    goto ishga_tushirish
)

rem --- 1. Python bormi? ---
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo.
    echo [!] Kompyuterda Python topilmadi.
    echo     python.org saytidan Python 3.10 yoki undan yangi versiyani o'rnating.
    echo     O'rnatishda "Add python.exe to PATH" belgisini qo'ying, keyin shu faylni qayta oching.
    start "" https://www.python.org/downloads/
    pause
    exit /b 1
)

rem --- 2. Birinchi ishga tushishda kutubxonalarni o'rnatish (internet kerak, bir marta) ---
if not exist "%VENV%\Scripts\python.exe" (
    echo Birinchi ishga tushirish: kerakli kutubxonalar o'rnatilmoqda, 3-10 daqiqa kuting...
    %PY% -m venv "%VENV%"
    "%VENV%\Scripts\python.exe" -m pip install --upgrade pip >nul
    "%VENV%\Scripts\python.exe" -m pip install --retries 10 --timeout 60 -r "%~dp0requirements_site.txt"
    if errorlevel 1 (
        echo [!] Kutubxonalarni o'rnatib bo'lmadi. Internet aloqasini tekshirib, qayta urinib ko'ring.
        rmdir /s /q "%VENV%"
        pause
        exit /b 1
    )
)

:ishga_tushirish
rem --- 3. Saytni ishga tushirish va brauzerda ochish ---
echo.
echo Sayt ishga tushmoqda: http://127.0.0.1:8002
echo Yopish uchun shu oynani yoping yoki Ctrl+C bosing.
start "" cmd /c "timeout /t 6 >nul & start http://127.0.0.1:8002"
"%PYEXE%" -m uvicorn app:app --host 127.0.0.1 --port 8002
pause
