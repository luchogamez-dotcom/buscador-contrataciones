@echo off
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
  .venv\Scripts\python -m playwright install chromium
)
.venv\Scripts\python scraper\scrape.py --salida site\data\menores.json
.venv\Scripts\python scraper\scrape_procesos.py --salida site\data\procesos.json
if "%1"=="solo-datos" goto :eof
start "" http://localhost:8000
.venv\Scripts\python -m http.server 8000 --directory site
