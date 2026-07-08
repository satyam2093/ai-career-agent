@echo off
title Job-Scout Startup Runner
echo ===================================================
echo  Job-Scout: Waiting 60s for internet to connect...
echo ===================================================
timeout /t 60 /nobreak
cd /d C:\Users\satya\OneDrive\Desktop\ai-career-agent
set PYTHONPATH=C:\Users\satya\OneDrive\Desktop\ai-career-agent
venv\Scripts\python run_scout.py --run-now
echo ===================================================
echo  Scout digest sent! Closing window in 10 seconds...
echo ===================================================
timeout /t 10
