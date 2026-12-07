"""Recolecta procedimientos de seleccion (mayores a 8 UIT) de la API OCDS del OECE.

Uso:  python scraper/scrape_procesos.py [--salida site/data/procesos.json] [--previo URL_O_RUTA]
Variables opcionales: PAGINAS_P (max paginas por corrida, 150), DIAS (dias a conservar, 120).
"""
import argparse, json, os, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

# /releases viene ordenado por fecha descendente (20 por pagina, paginacion con links.next).
# /releasesAfter NO esta ordenado por fecha: devolvia releases de 2024 en la primera pagina.
API = "https://contratacionesabiertas.oece.gob.pe/api/v1/releases?format=json"
MAXPAG = int(os.environ.get("PAGINAS_P", "150"))
DIAS = int(os.environ.get("DIAS", "120"))
PE = timezone(timedelta(hours=-5))
UA = "Mozilla/5.0 (compatible; buscador-contrataciones/1.0)"
CAT = {"goods": "Bien", "services": "Servicio", "works": "Obra", "consultingservices": "Consultoría"}
ST = {"planning": "Planificado", "planned": "Planificado", "active": "Convocado", "complete": "Culminado",
      "cancelled": "Cancelado", "unsuccessful": "Desierto", "withdrawn": "Retirado"}


def fecha(v):
    if not v:
        return ""
    s = str(v)
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?", s)
    if not m:
        return ""
    try:  # pasar a hora de Lima si trae zona horaria
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo:
            return d.astimezone(PE).strftime("%Y-%m-%dT%H:%M")
    except ValueError:
        pass
    return f"{m[1]}-{m[2]}-{m[3]}T{m[4] or '00'}:{m[5] or '00'}"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for intento in range(4):
        try:
            with urllib.request.urlopen(req, timeout=90) as f:
                return json.load(f)
        except Exception as e:
            print("reintento", intento + 1, e)
            time.sleep(5 * (intento + 1))
    raise RuntimeError("No se pudo leer " + url)


def fusionar(x, r):
    """Actualiza el registro x (por ocid) con lo que traiga la release r."""
    t = r.get("tender") or {}
    buyer = r.get("buyer") or {}
    if buyer.get("name"):
        x["ent"] = buyer["name"].strip()
    for p in r.get("parties") or []:
        if p.get("id") == buyer.get("id") or "buyer" in (p.get("roles") or []):
            a = p.get("address") or {}
            reg = a.get("department") or a.get("region")
            if isinstance(reg, dict):
                reg = reg.get("name") or reg.get("description")
            if reg:
                x["reg"] = str(reg).strip().title()
    if t:
        v = t.get("value") or {}
        # En esta API tenderPeriod trae solo el dia de la convocatoria (inicio = fin); el plazo real
        # que se publica es enquiryPeriod (registro de participantes / consultas).
        tp, ep = t.get("tenderPeriod") or {}, t.get("enquiryPeriod") or {}
        fin = tp.get("endDate") if tp.get("endDate") and tp.get("endDate") != tp.get("startDate") else ep.get("endDate") or tp.get("endDate")
        for k, val in {
            "id": t.get("id"), "nro": t.get("title"), "desc": (t.get("description") or "").strip(),
            "obj": CAT.get(re.sub(r"[^a-z]", "", str(t.get("mainProcurementCategory", "")).lower()), t.get("mainProcurementCategory")),
            "met": t.get("procurementMethodDetails"), "monto": v.get("amount"), "mon": v.get("currency"),
            "pub": fecha(t.get("datePublished") or (t.get("tenderPeriod") or {}).get("startDate")),
            "fin": fecha(fin),
            "est": ST.get(str(t.get("status", "")).lower(), t.get("status")),
        }.items():
            if val not in (None, ""):
                x[k] = val
    aw = [a for a in r.get("awards") or [] if a.get("status") in ("active", None)]
    if aw:
        prov = ", ".join(sorted({s.get("name", "") for a in aw for s in a.get("suppliers") or [] if s.get("name")}))
        if prov:
            x["prov"] = prov
            if x.get("est") in (None, "Convocado"):
                x["est"] = "Adjudicado"
        tot = sum((a.get("value") or {}).get("amount") or 0 for a in aw)
        if tot:
            x["adj"] = tot
    if not x.get("pub"):
        x["pub"] = fecha(r.get("date"))
    if not x.get("est") and x.get("id"):  # la API ya no trae tender.status
        x["est"] = "Convocado"
    return x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="site/data/procesos.json")
    ap.add_argument("--previo", default="")
    a = ap.parse_args()
    datos, hasta = {}, ""
    try:
        src = a.previo or a.salida
        if src.startswith("http"):
            with urllib.request.urlopen(src, timeout=60) as f:
                d = json.load(f)
        else:
            with open(src, encoding="utf-8") as f:
                d = json.load(f)
        datos = {x["ocid"]: x for x in d.get("items", [])}
        hasta = d.get("ultima_release", "")
    except Exception as e:
        print("Sin datos previos:", e)
    print("Procesos previos:", len(datos), "| ultima release vista:", hasta or "-")
    ahora = datetime.now(PE)
    corte = (ahora - timedelta(days=DIAS)).strftime("%Y-%m-%d")
    url, pag, nueva_ultima, vistas = API, 0, "", 0
    while url and pag < MAXPAG:
        pag += 1
        j = get(url)
        rels = j.get("releases") or []
        if not rels:
            break
        parar = False
        for r in rels:
            f = r.get("date") or ""
            nueva_ultima = nueva_ultima or f
            if hasta and f and f <= hasta:
                parar = True
                break
            if f and f[:10] < corte:
                parar = True
                break
            oc = r.get("ocid")
            if not oc:
                continue
            vistas += 1
            datos[oc] = fusionar(datos.get(oc, {"ocid": oc}), r)
        print(f"pagina {pag}: {len(rels)} releases, fecha {rels[-1].get('date', '')[:16]}")
        if parar:
            break
        url = (j.get("links") or {}).get("next")
        time.sleep(0.5)
    items = [x for x in datos.values() if (x.get("pub") or "9") >= corte]
    items.sort(key=lambda x: x.get("pub", ""), reverse=True)
    os.makedirs(os.path.dirname(a.salida) or ".", exist_ok=True)
    cab = {"actualizado": ahora.strftime("%Y-%m-%dT%H:%M"), "ultima_release": nueva_ultima or hasta}
    tmp = a.salida + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:  # un registro por linea: GitHub guarda solo las diferencias
        f.write(json.dumps(cab, ensure_ascii=False, separators=(",", ":"))[:-1] + ',"items":[\n')
        f.write(",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items))
        f.write("\n]}\n")
    os.replace(tmp, a.salida)
    print(f"Guardados {len(items)} procesos ({vistas} releases nuevas) en {a.salida}")
    if not items:
        sys.exit("No se obtuvo ningun proceso")


if __name__ == "__main__":
    main()
