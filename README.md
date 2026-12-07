# Buscador de contrataciones del Estado (≤ 8 UIT y > 8 UIT)

Buscador de las contrataciones de hasta 8 UIT que las entidades publican en la Pladicop
(buscador público de contratos menores del SEACE). Se actualiza solo cada 3 horas, gratis,
con GitHub Actions, y la página se sirve con GitHub Pages.

## Opción A: servidor gratuito en GitHub (recomendada, tu PC puede estar apagada)

1. Crea un repositorio **público** en GitHub y sube estos archivos (o pide a Claude que lo haga).
2. En el repositorio: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. En **Actions → Actualizar contrataciones → Run workflow** lanza la primera carga.
4. Tu buscador queda en `https://TU-USUARIO.github.io/NOMBRE-DEL-REPO/`.

La primera corrida trae hasta 8,000 contrataciones recientes (variable `PAGINAS`, 80 páginas de 100).
Las siguientes solo traen lo nuevo y refrescan estados. Se conservan 120 días (`DIAS`).

## Opción B: tu PC como servidor (Windows)

1. Instala Python 3.12 desde python.org (marca "Add Python to PATH").
2. Doble clic en `actualizar_en_pc.bat`: instala lo necesario, descarga los datos y abre el buscador
   en http://localhost:8000.
3. Para que se actualice solo: Programador de tareas → Crear tarea básica → cada 3 horas →
   acción: `actualizar_en_pc.bat solo-datos`.

Con la opción B el buscador solo se ve en tu PC (o en tu red local), y tu PC debe estar encendida.

## Archivos

- `scraper/scrape.py`: recolector. Escribe `site/data/menores.json`.
- `scraper/scrape_procesos.py`: recolector de procedimientos de selección (> 8 UIT) desde la API OCDS del OECE. Escribe `site/data/procesos.json`.
- `site/procesos.html`: buscador de procedimientos de selección (filtros: plazo abierto, palabra clave, entidad, objeto, procedimiento, monto, fechas, región, estado).
- `site/index.html`: el buscador de contratos menores (filtros: abiertas para cotizar, palabra clave, entidad, objeto, estado, fechas).
- `.github/workflows/actualizar.yml`: la tarea programada.
