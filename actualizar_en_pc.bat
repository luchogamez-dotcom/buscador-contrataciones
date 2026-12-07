@echo off
REM Recolecta los datos en esta PC y los sube a GitHub. Uso:
REM   actualizar_en_pc.bat            -> actualiza, sube y abre el buscador local
REM   actualizar_en_pc.bat solo-datos -> actualiza y sube (para el Programador de tareas)
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
  .venv\Scripts\python -m playwright install chromium
)
git pull --rebase --autostash -q
.venv\Scripts\python scraper\scrape.py --salida site\data\menores.json
.venv\Scripts\python scraper\scrape_procesos.py --salida site\data\procesos.json
git add site\data
git commit -q -m "Actualizar datos" && git push -q
REM Alertas por correo de tu rubro (un fallo aqui no detiene la actualizacion)
.venv\Scripts\python scraper\alertas.py
if "%1"=="solo-datos" goto :eof
start "" http://localhost:8000
.venv\Scripts\python -m http.server 8000 --directory site
