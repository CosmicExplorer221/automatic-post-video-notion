#!/bin/bash
# Quick start script for Mac/Linux

echo "========================================"
echo "Reddit to Notion Content Pipeline"
echo "========================================"
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo ""
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate
echo ""

# Install/update dependencies
echo "Checking dependencies..."
pip install -q -r requirements.txt
echo ""

# Launch Streamlit
echo "Launching Streamlit GUI..."
echo "Access the app at: http://localhost:8501"
echo "Press Ctrl+C to stop the server"
echo ""
streamlit run src/gui/app.py
