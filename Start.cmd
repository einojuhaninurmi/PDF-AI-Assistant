@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Install the project dependencies first. See README.md.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8517 --server.headless true --browser.gatherUsageStats false
