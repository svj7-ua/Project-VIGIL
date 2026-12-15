@echo off
rem Doble clic: abre el menu de VIGIL (instalar, iniciar, actualizar, copia...).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0vigil.ps1" %*
pause
