@echo off
REM Configura el correo Gmail para las alertas de tu rubro y envia un correo de prueba.
cd /d "%~dp0"
title Configurar alertas por correo
.venv\Scripts\python scraper\configurar_correo.py
echo.
pause
