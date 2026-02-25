@echo off
echo.
echo  ======================================
echo   🧈 ButterTrade Pro - Docker Launcher
echo  ======================================
echo.

:: Check if Docker is running
docker info >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker is not running!
    echo    Please start Docker Desktop first.
    echo.
    pause
    exit /b 1
)

echo ✅ Docker is running
echo.

:: Check what to do
if "%1"=="stop" goto stop
if "%1"=="logs" goto logs
if "%1"=="rebuild" goto rebuild

:start
echo 🚀 Starting ButterTrade Pro...
docker-compose up -d
echo.
echo ✅ ButterTrade Pro is running!
echo.
echo    Open your browser to: http://localhost:8501
echo.
echo    Commands:
echo      buttertrade.bat stop    - Stop the app
echo      buttertrade.bat logs    - View logs
echo      buttertrade.bat rebuild - Rebuild after code changes
echo.
goto end

:stop
echo 🛑 Stopping ButterTrade Pro...
docker-compose down
echo ✅ Stopped!
goto end

:logs
echo 📋 Showing logs (Ctrl+C to exit)...
docker-compose logs -f
goto end

:rebuild
echo 🔧 Rebuilding ButterTrade Pro...
docker-compose up -d --build
echo ✅ Rebuilt and running!
echo    Open: http://localhost:8501
goto end

:end
echo.
