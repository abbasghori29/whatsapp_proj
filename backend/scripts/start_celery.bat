@echo off
echo Starting WhatsApp CRM Celery Services...

REM Start Celery Worker
echo Starting Celery Worker...
start "Celery Worker" cmd /k "cd /d %~dp0.. && celery -A config.celery_config worker --loglevel=info --pool=solo"

REM Wait a moment for worker to start
timeout /t 3 /nobreak > nul

REM Start Celery Beat Scheduler  
echo Starting Celery Beat Scheduler...
start "Celery Beat" cmd /k "cd /d %~dp0.. && celery -A config.celery_config beat --loglevel=info"

echo.
echo ✅ Celery services started successfully!
echo.
echo 📋 Running Services:
echo   - Celery Worker: Processing background tasks
echo   - Celery Beat: Scheduling automatic attachment cleanup (daily at 2:00 AM)
echo.
echo 🔧 To stop services, close the opened command windows
echo 📊 Monitor tasks at: http://localhost:8000/api/attachments/cleanup/info
echo.
pause