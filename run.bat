@echo off
REM Quick start script for Windows

echo ========================================
echo Reddit to Notion Content Pipeline
echo ========================================
echo.

REM Check if virtual environment exists
if not exist "venv\" (
    echo Creating virtual environment...
    python -m venv venv
    echo.
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate
echo.

REM Install/update dependencies
echo Checking dependencies...
pip install -q -r requirements.txt
echo.

REM Launch Streamlit
echo Launching Streamlit GUI...
echo Access the app at: http://localhost:8501
echo Press Ctrl+C to stop the server
echo.
streamlit run src/gui/app.py

pause
