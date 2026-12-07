"""Region (lugar de entrega) de las contrataciones menores, leida de la ficha de detalle del SEACE.

La ficha (la misma que muestra prod6.seace.gob.pe/buscador-publico/contrataciones/{id}) trae los
items con su lugar, p. ej. "ANCASH/RECUAY/CATAC". Se guarda en una cache local para no volver a
pedirla, y se piden como maximo DETALLES fichas por corrida para no saturar el SEACE.
"""
import json, os, time

URL = "https://prod6.seace.gob.pe/v1/s8uit-services/buscadorpublico/contrataciones/listar-completo"
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "detalles.json")
TOPE = int(os.environ.get("DETALLES", "600"))
PAUSA = 2.0


def titulo(s):
    return " ".join(w.capitalize() for w in s.strip().split()) if s else ""


def lugar(j):
    """Devuelve {reg, prov, regs} a partir de los items de la ficha."""
    deps, prov = [], ""
    for it in j.get("uitContratoItemProjectionList") or []:
        partes = [p.strip() for p in str(it.get("nomDistritoExt") or it.get("nomDistrito") or "").split("/")]
        if partes and partes[0]:
            d = titulo(partes[0])
            if d not in deps:
                deps.append(d)
            if not prov and len(partes) > 1:
                prov = titulo(partes[1])
    out = {"reg": deps[0] if deps else "-"}  # "-" = ficha leida sin lugar
    if prov:
        out["prov"] = prov
    if len(deps) > 1:
        out["regs"] = deps
    return out


def cargar():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def guardar(cache):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, CACHE)


def completar(cliente, items, ahora=None):
    """Agrega reg/prov/regs a cada item; pide fichas nuevas hasta el tope (primero las abiertas y recientes)."""
    cache = cargar()
    faltan = [x for x in items if str(x.get("id")) not in cache]
    hoy = ahora or time.strftime("%Y-%m-%dT%H:%M")
    faltan.sort(key=lambda x: ((x.get("fin") or "") >= hoy, x.get("pub", "")), reverse=True)
    pedidas, errores = 0, 0
    for x in faltan[:TOPE]:
        try:
            r = cliente.s.get(URL, params={"id_contrato": x["id"]}, timeout=30)
            if r.status_code == 404:
                cache[str(x["id"])] = {"reg": "-"}
                continue
            if r.status_code in (403, 429):
                # El SEACE limita las consultas de fichas: se respeta y se sigue en la proxima corrida.
                print(f"Detalles: el SEACE respondio {r.status_code}; se continua en la proxima corrida.")
                break
            r.raise_for_status()
            cache[str(x["id"])] = lugar(r.json())
            pedidas += 1
        except Exception as e:
            errores += 1
            if errores >= 20:
                print("Detalles: demasiados errores, se continua en la proxima corrida:", e)
                break
        if pedidas and pedidas % 200 == 0:
            guardar(cache)
            print(f"Detalles: {pedidas} fichas leidas...")
        time.sleep(PAUSA)
    if pedidas:
        guardar(cache)
    con = 0
    for x in items:
        d = cache.get(str(x.get("id")))
        if d and d.get("reg") and d["reg"] != "-":
            x["reg"] = d["reg"]
            if d.get("prov"):
                x["prov"] = d["prov"]
            if d.get("regs"):
                x["regs"] = d["regs"]
            con += 1
    print(f"Detalles: {pedidas} fichas nuevas leidas; {con} de {len(items)} con region; faltan {max(0, len(faltan) - pedidas)}")
