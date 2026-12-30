@echo off
setlocal
set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

if not exist "%BLENDER%" goto noblender
set "BLEND=%~1"
if not defined BLEND set /p "BLEND=Drag your .blend file here and press Enter: "
if not defined BLEND goto nofile
set "BLEND=%BLEND:"=%"
if not exist "%BLEND%" goto nofile

set "START=-"
set "END=-"
set "FPS=-"
set /p "START=Start time in seconds (Enter = beginning): "
set /p "END=End time in seconds (Enter = end of file): "
set /p "FPS=FPS (Enter = same as file): "

if not exist "%~dp0output" mkdir "%~dp0output"
"%BLENDER%" -b "%BLEND%" --python-exit-code 1 --python "%~dp0render_helper.py" -- "%START%" "%END%" "%FPS%" "%~dp0output"
if errorlevel 1 goto failed
echo.
echo Finished. Your video is in "%~dp0output"
goto done

:noblender
echo Blender was not found. Edit the BLENDER line in this file.
goto done
:nofile
echo .blend file not found.
goto done
:failed
echo.
echo Render failed. Read the message above.
:done
pause
