@echo off
rem Baut KerCom-Patcher.exe (eine Datei) nach "Kercom Patcher\dist"
cd /d "%~dp0"
python -m pip install --quiet --upgrade pywebview pyinstaller brotli pefile || goto :fehler
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "KerCom-Patcher" ^
  --add-data "%~dp0src\ui;ui" ^
  --distpath "%~dp0dist" --workpath "%~dp0build\work" --specpath "%~dp0build" ^
  "%~dp0src\app.py" || goto :fehler
echo.
echo Fertig: dist\KerCom-Patcher.exe
pause
exit /b 0
:fehler
echo.
echo FEHLER beim Bauen.
pause
exit /b 1
