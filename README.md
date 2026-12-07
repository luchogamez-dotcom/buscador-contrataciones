# Buscador de contrataciones del Estado (≤ 8 UIT y > 8 UIT)

- `site/index.html`: contrataciones menores (≤ 8 UIT) de la Pladicop, desde el buscador público de contratos menores del SEACE.
- `site/procesos.html`: procedimientos de selección (> 8 UIT), desde la API de contrataciones abiertas (OCDS) del OECE.

## Cómo funciona

Los servidores del SEACE y del OECE rechazan las conexiones desde servidores en el extranjero
(probado: GitHub recibe HTTP 403). Por eso:

1. **Tu PC (en Perú) recolecta los datos** cada 3 horas con `actualizar_en_pc.bat` y los sube a este repositorio.
2. **GitHub Pages publica el buscador gratis** en `https://luchogamez-dotcom.github.io/buscador-contrataciones/`,
   así lo abres desde el celular aunque no estés en tu PC.

## Instalación (una sola vez)

1. Haz público el repositorio: *Settings → General → Danger Zone → Change visibility → Public*
   (GitHub Pages es gratis solo en repositorios públicos; los datos ya son públicos).
2. *Settings → Pages → Build and deployment → Source: GitHub Actions*.
3. En tu PC instala [Python 3.12](https://www.python.org/downloads/) (marca "Add Python to PATH") y
   [Git para Windows](https://git-scm.com/download/win).
4. Abre una ventana de comandos y ejecuta:
   ```
   cd %USERPROFILE%
   git clone https://github.com/luchogamez-dotcom/buscador-contrataciones
   cd buscador-contrataciones
   actualizar_en_pc.bat
   ```
   La primera vez Git te pedirá iniciar sesión en GitHub (se abre el navegador).
5. Programador de tareas de Windows → *Crear tarea básica* → diaria, repetir cada 3 horas →
   acción: iniciar `actualizar_en_pc.bat` con argumento `solo-datos`, "Iniciar en" la carpeta del repositorio.

Variables opcionales: `PAGINAS` (contratos menores, 80 páginas de 100), `PAGINAS_P` (procesos, 150), `DIAS` (días a conservar, 120).
