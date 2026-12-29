@echo off
rem Refait le site apres un changement dans data, images ou templates : double-cliquez sur ce fichier.
cd /d "%~dp0"
python scripts\build.py
if errorlevel 1 (
  echo.
  echo Rien a publier : corrigez l'erreur ci-dessus, puis recommencez.
) else (
  python scripts\check_site.py
)
pause
