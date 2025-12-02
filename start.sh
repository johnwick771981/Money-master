#!/bin/bash
echo "Starting Survival API Server..."
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt
echo ""
echo "Setting up database..."
python -c "from app import app, db; app.app_context().push(); db.create_all()"
echo ""
echo "Starting server on http://localhost:5000"
echo "Press Ctrl+C to stop"
echo ""
python app.py

