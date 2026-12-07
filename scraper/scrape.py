"""Recolecta contrataciones menores (<= 8 UIT) del buscador publico del SEACE / Pladicop.

Uso:  python scraper/scrape.py [--salida site/data/menores.json] [--previo URL_O_RUTA]
Variables opcionales: PAGINAS (max paginas por corrida, 450), DIAS (dias a conservar, 120),
DETALLES (max fichas de detalle por corrida para obtener la region, 600).
"""
import argparse, json, os, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import detalles

PAGE = "https://prod6.seace.gob.pe/buscador-publico/contrataciones"
API = "https://prod6.seace.gob.pe/v1/s8uit-services/buscadorpublico/contrataciones/buscador"
PER = 100
MAXPAG = int(os.environ.get("PAGINAS", "450"))
DIAS = int(os.environ.get("DIAS", "120"))
PE = timezone(timedelta(hours=-5))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36"


def fecha(v):
    """Devuelve 'YYYY-MM-DDTHH:MM' o ''."""
    if v in (None, ""):
        return ""
    if isinstance(v, (int, float)) and v > 1e11:
        return datetime.fromtimestamp(v / 1000, PE).strftime("%Y-%m-%dT%H:%M")
    s = str(v).strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?", s)
    if m:
        return f"{m[1]}-{m[2]}-{m[3]}T{m[4] or '00'}:{m[5] or '00'}"
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?", s)
    if m:
        return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}T{int(m[4] or 0):02d}:{m[5] or '00'}"
    return ""


def buscar(d, *pats):
    for k, v in d.items():
        kl = k.lower()
        if any(p in kl for p in pats) and v not in (None, ""):
            return v
    return None


def compacto(r):
    monto = buscar(r, "monto", "valor")
    try:
        monto = float(monto) if monto is not None else None
    except (TypeError, ValueError):
        monto = None
    return {k: v for k, v in {
        "id": r.get("idContrato") or r.get("id"),
        # En la API, desContratacion es la nomenclatura (CM-941-2026-...) y desObjetoContrato la descripcion.
        "nro": (r.get("desContratacion") or str(r.get("nroContratacion") or "")).strip(),
        "desc": (r.get("desObjetoContrato") or "").strip(),
        "obj": r.get("nomObjetoContrato") or "",
        "ent": (r.get("nomEntidad") or "").strip(),
        "est": r.get("nomEstadoContrato") or "",
        "pub": fecha(r.get("fecPublica")),
        "ini": fecha(r.get("fecIniCotizacion")),
        "fin": fecha(r.get("fecFinCotizacion")),
        "reg": buscar(r, "departamento", "region") or "",
        "monto": monto,
    }.items() if v not in (None, "")}


class Cliente:
    """Primero intenta con requests; si el servidor lo rechaza, usa un navegador real (Playwright)."""

    def __init__(self):
        import requests
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept": "application/json, text/plain, */*", "Referer": PAGE, "Accept-Language": "es-PE,es;q=0.9"})
        self.pw = None
        try:
            self.s.get(PAGE, timeout=60)
        except Exception as e:
            print("Aviso al abrir la pagina:", e)

    def _navegador(self):
        from playwright.sync_api import sync_playwright
        self._p = sync_playwright().start()
        b = self._p.chromium.launch()
        ctx = b.new_context(user_agent=UA, locale="es-PE", ignore_https_errors=True)
        self.pw = ctx.new_page()
        self.pw.goto(PAGE, wait_until="networkidle", timeout=90000)
        self.pw.wait_for_timeout(2500)
        print("Usando navegador (Playwright)")

    def get(self, params, url=API):
        if self.pw is None:
            try:
                r = self.s.get(url, params=params, timeout=60)
                if r.status_code == 200 and r.headers.get("content-type", "").startswith("application/json"):
                    return r.json()
                print("requests devolvio", r.status_code, r.headers.get("content-type"))
            except Exception as e:
                print("requests fallo:", e)
            self._navegador()
        r = self.pw.request.get(url, params=params, timeout=60000)
        if r.status != 200:
            raise RuntimeError(f"HTTP {r.status}")
        return r.json()


CAB_PREVIA = {}


def cargar_previo(ruta):
    if not ruta:
        return {}
    try:
        if ruta.startswith("http"):
            with urllib.request.urlopen(ruta, timeout=60) as f:
                d = json.load(f)
        else:
            with open(ruta, encoding="utf-8") as f:
                d = json.load(f)
        global CAB_PREVIA
        CAB_PREVIA = {k: v for k, v in d.items() if k != "items"}
        return {str(x["id"]): x for x in d.get("items", []) if x.get("id") is not None}
    except Exception as e:
        print("Sin datos previos:", e)
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="site/data/menores.json")
    ap.add_argument("--previo", default="")
    a = ap.parse_args()
    datos = cargar_previo(a.previo or a.salida)
    previos = len(datos)
    print("Registros previos:", previos)
    c = Cliente()
    ahora = datetime.now(PE)
    corte = (ahora - timedelta(days=DIAS)).strftime("%Y-%m-%d")
    # Si lo guardado aun no llega hasta el corte (p. ej. al ampliar el historial), se sigue
    # paginando hacia atras en vez de parar tras 5 paginas sin novedades.
    desde = CAB_PREVIA.get("historial_desde") or ""
    cubierto = bool(datos) and bool(desde) and desde <= corte
    print("Historial completo hasta", corte, ":", "si" if cubierto else "no, completando hacia atras")
    total, nuevos, campos, pag_total = None, 0, None, 0
    for anio in range(ahora.year, int(corte[:4]) - 1, -1):
        sin_nuevos = 0
        for pag in range(1, MAXPAG + 1):
            if pag_total >= MAXPAG:
                break
            pag_total += 1
            try:
                j = c.get({"anio": anio, "palabra_clave": "", "orden": 2, "page": pag, "page_size": PER})
            except Exception as e:  # se guarda lo obtenido hasta aqui
                print("Error al leer la pagina", pag, "-", str(e).splitlines()[0][:200])
                pag_total = MAXPAG
                break
            filas = j.get("data") or []
            if total is None:
                total = (j.get("pageable") or {}).get("totalElements")
                campos = sorted(filas[0].keys()) if filas else []
                print("Total en el buscador:", total)
            n = 0
            for r in filas:
                x = compacto(r)
                if x.get("id") is None:
                    continue
                k = str(x["id"])
                n += k not in datos
                datos[k] = {**datos.get(k, {}), **x}  # conserva region ya obtenida
            nuevos += n
            mas_vieja = min((fecha(r.get("fecPublica")) or "9") for r in filas) if filas else ""
            print(f"{anio} pagina {pag}: {len(filas)} filas, {n} nuevas, hasta {mas_vieja[:10]}")
            sin_nuevos = sin_nuevos + 1 if n == 0 else 0
            if mas_vieja and mas_vieja[:10] < corte:
                desde = mas_vieja[:10]
                break
            if len(filas) < PER:
                break
            # Con historial completo, 5 paginas seguidas sin novedades bastan (ya se refrescaron sus estados).
            if cubierto and sin_nuevos >= 5:
                break
            time.sleep(0.6)
        if cubierto or pag_total >= MAXPAG:
            break
    hoy = ahora.strftime("%Y-%m-%dT%H:%M")
    items = [x for x in datos.values() if (x.get("pub") or "9") >= corte or (x.get("fin") or "") >= hoy]
    items.sort(key=lambda x: x.get("pub", ""), reverse=True)
    detalles.completar(c, items)
    guardar(a.salida, {"actualizado": hoy, "historial_desde": desde, "total_buscador": total, "campos_origen": campos}, items)
    print(f"Guardados {len(items)} registros ({nuevos} nuevos) en {a.salida}")
    if not items:
        sys.exit("No se obtuvo ningun registro")


def guardar(ruta, cab, items):
    """Un registro por linea: GitHub guarda solo las diferencias entre versiones."""
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(cab, ensure_ascii=False, separators=(",", ":"))[:-1] + ',"items":[\n')
        f.write(",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items))
        f.write("\n]}\n")
    os.replace(tmp, ruta)


if __name__ == "__main__":
    main()
