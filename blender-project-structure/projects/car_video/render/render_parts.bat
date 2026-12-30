@echo off
setlocal
set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
if not exist "%BLENDER%" goto noblender

set "FOLDER="
if not "%~1"=="" goto ask
set /p "FOLDER=Folder with the parts (Enter = this folder): "
if not defined FOLDER set "FOLDER=%~dp0."
set "FOLDER=%FOLDER:"=%"
if "%FOLDER:~-1%"=="\" set "FOLDER=%FOLDER%."

:ask
set "START=-"
set "END=-"
set "FPS=-"
set /p "START=Start time in seconds (Enter = beginning): "
set /p "END=End time in seconds (Enter = end): "
set /p "FPS=FPS (Enter = 24): "

if defined FOLDER goto folder
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0render_parts.py" -- "%START%" "%END%" "%FPS%" "%~dp0output" %*
goto check
:folder
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0render_parts.py" -- "%START%" "%END%" "%FPS%" "%~dp0output" "%FOLDER%"
:check
if errorlevel 1 goto failed
echo.
echo Finished. Your video is in "%~dp0output"
goto done

:noblender
echo Blender was not found. Edit the BLENDER line in this file.
goto done
:failed
echo.
echo Render failed. Read the message above.
:done
pause
