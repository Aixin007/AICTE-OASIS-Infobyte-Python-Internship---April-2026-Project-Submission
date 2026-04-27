@echo off
title J.A.R.V.I.S Setup ^& Launch
color 0B

echo.
echo  ╔══════════════════════════════════════════════════╗
echo  ║       J.A.R.V.I.S  —  SETUP ^& LAUNCH           ║
echo  ╚══════════════════════════════════════════════════╝
echo.

echo  [1/4] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo  ERROR: Python not found. Install from https://python.org
    pause
    exit /b
)
python --version

echo.
echo  [2/4] Installing required packages...
pip install SpeechRecognition pyttsx3 pygame pyaudio requests wikipedia --quiet
echo  Done.

echo.
echo  [3/4] Optional packages (for smarter math/AI)...
pip install wolframalpha --quiet 2>nul
echo  Done.

echo.
echo  [4/4] Launching J.A.R.V.I.S...
echo.
echo  ┌─ TIPS ────────────────────────────────────────────┐
echo  │  • Edit MUSIC_FOLDER in jarvis_assistant.py       │
echo  │  • Add GEMINI_API_KEY for full AI responses       │
echo  │  • Press Activate to use voice input              │
echo  │  • Or just type in the text box and hit Enter     │
echo  └───────────────────────────────────────────────────┘
echo.

python jarvis_assistant.py
pause
