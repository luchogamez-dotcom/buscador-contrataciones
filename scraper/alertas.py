"""Envia por correo las contrataciones NUEVAS y abiertas que coinciden con tu rubro (site/rubro.json).

Uso:  python scraper/alertas.py [--probar]   (--probar: muestra lo que enviaria, sin enviar ni marcar)
Registro de ya avisados: alertas_enviadas.json (no se sube a GitHub).
"""
import html, json, os, re, sys, unicodedata
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scraper"))
import correo

PE = timezone(timedelta(hours=-5))
ESTADO = os.path.join(RAIZ, "alertas_enviadas.json")
WEB = "https://luchogamez-dotcom.github.io/buscador-contrataciones/"
MAX_FILAS = 150


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode()
    return s.lower()


def leer(ruta):
    with open(os.path.join(RAIZ, ruta), encoding="utf-8") as f:
        return json.load(f)


def rubros():
    d = leer("site/rubro.json").get("rubros", {})
    out = []
    for nombre, palabras in d.items():
        ws = [re.escape(norm(w).strip()) for w in palabras if norm(w).strip()]
        if ws:
            out.append((nombre, re.compile(r"(^|[^a-z0-9])(" + "|".join(ws) + ")")))
    return out


def fin_real(f):
    return f[:11] + "23:59" if f.endswith("T00:00") else f


def registros(ahora):
    out = []
    for x in leer("site/data/menores.json").get("items", []):
        fin = x.get("fin", "")
        if fin >= ahora and not re.search(r"culmin|desiert|cancel|anul|evalua", x.get("est", ""), re.I):
            out.append({"k": f"m{x.get('id')}", "tipo": "Menor ≤ 8 UIT", **x, "fin": fin,
                        "url": f"https://prod6.seace.gob.pe/buscador-publico/contrataciones/{x.get('id')}", "ver": "Ver en SEACE"})
    for x in leer("site/data/procesos.json").get("items", []):
        fin = fin_real(x.get("fin", ""))
        if fin >= ahora and x.get("est", "Convocado") == "Convocado":
            out.append({"k": f"p{x.get('ocid')}", "tipo": "Proceso > 8 UIT", **x, "fin": fin,
                        "url": f"https://contratacionesabiertas.oece.gob.pe/proceso/{x.get('ocid')}", "ver": "Ver ficha"})
    return out


def mostrar(f):
    return f"{f[8:10]}/{f[5:7]}/{f[:4]} {f[11:16]}" if f else "—"


def fallas(ahora_dt):
    """Fuentes cuya recoleccion fallo en esta corrida (su archivo no se renovo en la ultima hora)."""
    out = []
    for ruta, nombre in (("site/data/menores.json", "contrataciones menores (SEACE)"), ("site/data/procesos.json", "procesos mayores a 8 UIT (OECE)")):
        try:
            a = leer(ruta).get("actualizado", "")
            t = datetime.strptime(a[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=PE)
            if ahora_dt - t > timedelta(hours=1):
                out.append(f"No se pudo actualizar {nombre}: los datos son del {mostrar(a)}.")
        except Exception:
            out.append(f"No se pudo leer {nombre}.")
    return out


def armar_html(por_rubro, total, avisos=()):
    e = html.escape
    p = [f'<div style="font-family:Arial,sans-serif;font-size:14px;color:#14171c">',
         f'<h2 style="color:#c8102e;margin:0 0 8px">{total} contrataciones nuevas de tu rubro</h2>']
    for a in avisos:
        p.append(f'<p style="background:#fdf3dc;padding:8px 12px;border-radius:6px">Aviso: {e(a)}</p>')
    p.append(f'<p><a href="{WEB}">Abrir el buscador</a></p>')
    n = 0
    for rubro, filas in por_rubro.items():
        p.append(f'<h3 style="margin:18px 0 6px;border-bottom:2px solid #c8102e">{e(rubro)} ({len(filas)})</h3>')
        for x in filas:
            if n >= MAX_FILAS:
                break
            n += 1
            monto = x.get("monto")
            m = f" · S/ {monto:,.0f}" if isinstance(monto, (int, float)) and monto > 0 else ""
            p.append('<p style="margin:0 0 12px">'
                     f'<b>{e(x.get("desc") or "(sin descripción)")}</b><br>'
                     f'<span style="color:#5b6270">{e(x.get("ent", ""))}'
                     f'{(" · " + e(", ".join(x["regs"]) if x.get("regs") else x["reg"])) if x.get("reg") else ""}<br>'
                     f'{e(x["tipo"])} · {e(str(x.get("nro", "")))}{e(m)} · Cierra: {mostrar(x["fin"])}</span><br>'
                     f'<a href="{e(x["url"])}">{e(x["ver"])}</a></p>')
    if n >= MAX_FILAS:
        p.append(f'<p>… y más. <a href="{WEB}">Ver todas en el buscador</a> (activa «Mi rubro»).</p>')
    p.append("</div>")
    return "".join(p)


def main():
    probar = "--probar" in sys.argv
    conf = correo.leer_conf()
    if not conf and not probar:
        print("Alertas: el correo no esta configurado (abre configurar_correo.bat). No se envia nada.")
        return
    ahora_dt = datetime.now(PE)
    ahora = ahora_dt.strftime("%Y-%m-%dT%H:%M")
    rb = rubros()
    coinciden = []
    for x in registros(ahora):
        h = norm(x.get("desc"))
        x["rubros"] = [n for n, rx in rb if rx.search(h)]
        if x["rubros"]:
            coinciden.append(x)
    primera = not os.path.exists(ESTADO)
    avisados = set()
    if not primera:
        with open(ESTADO, encoding="utf-8") as f:
            avisados = set(json.load(f).get("avisados", []))
    if primera:  # no mandar todo el historico: solo lo publicado en las ultimas 24 h
        desde = (ahora_dt - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M")
        nuevas = [x for x in coinciden if x.get("pub", "") >= desde]
    else:
        nuevas = [x for x in coinciden if x["k"] not in avisados]
    nuevas.sort(key=lambda x: x.get("fin", ""))
    print(f"Alertas: {len(coinciden)} abiertas de tu rubro, {len(nuevas)} nuevas" + (" (primera vez: ultimas 24 h)" if primera else ""))
    if probar:
        for x in nuevas[:20]:
            print(" -", "/".join(x["rubros"]), "|", x.get("nro"), "|", (x.get("desc") or "")[:80], "| cierra", x["fin"])
        return
    if nuevas:
        por_rubro = {}
        for x in nuevas:
            por_rubro.setdefault(x["rubros"][0], []).append(x)
        asunto = f"Alertas SEACE: {len(nuevas)} nueva{'s' if len(nuevas) != 1 else ''} de tu rubro"
        av = fallas(ahora_dt)
        for a in av:
            print("Alertas:", a)
        correo.enviar(conf, asunto, armar_html(por_rubro, len(nuevas), av))
        print("Correo enviado a", conf["destino"])
    vigentes = {x["k"] for x in coinciden}
    with open(ESTADO, "w", encoding="utf-8") as f:
        json.dump({"actualizado": ahora, "avisados": sorted((avisados & vigentes) | vigentes)}, f)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # un fallo de correo no debe detener la actualizacion
        print("Alertas: error:", e)
