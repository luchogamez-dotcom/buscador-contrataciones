"""Abre o cierra el issue de aviso segun la antiguedad de los datos publicados."""
import json, os, urllib.request
from datetime import datetime, timedelta, timezone

TITULO = "La PC dejó de actualizar el buscador"
LIMITE_H = 8
PE = timezone(timedelta(hours=-5))
API = f"https://api.github.com/repos/{os.environ['REPO']}"
HDR = {"Authorization": f"Bearer {os.environ['GH_TOKEN']}", "Accept": "application/vnd.github+json",
       "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "vigilar-buscador"}


def api(metodo, ruta, cuerpo=None):
    req = urllib.request.Request(API + ruta, method=metodo, headers=HDR,
                                 data=json.dumps(cuerpo).encode() if cuerpo is not None else None)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"null")


def edad(ruta):
    with open(ruta, encoding="utf-8") as f:
        cab = f.read(4000)  # el campo "actualizado" va al inicio del archivo
    a = json.loads(cab.split(',"items"')[0] + "}")["actualizado"]
    t = datetime.strptime(a[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=PE)
    return a, (datetime.now(PE) - t).total_seconds() / 3600


fuentes = {n: edad(f"site/data/{n}.json") for n in ("menores", "procesos")}
for n, (a, h) in fuentes.items():
    print(f"{n}: actualizado {a} (hace {h:.1f} h)")
peor = max(h for _, h in fuentes.values())
abiertos = [i for i in api("GET", "/issues?state=open&per_page=100") if i["title"] == TITULO and "pull_request" not in i]

if peor > LIMITE_H and not abiertos:
    cuerpo = ("Los datos del buscador no se actualizan desde hace más de "
              f"{LIMITE_H} horas.\n\n" + "\n".join(f"- {n}: última actualización {a} (hora de Lima), hace {h:.0f} h"
                                                     for n, (a, h) in fuentes.items()) +
              "\n\nRevisa que la PC esté encendida, conectada a internet y con la sesión de Windows abierta. "
              "Para forzar una actualización, haz doble clic en `actualizar_en_pc.bat`.\n\n"
              "Este aviso se cierra solo cuando los datos vuelvan a actualizarse.")
    i = api("POST", "/issues", {"title": TITULO, "body": cuerpo})
    print("Issue abierto:", i["html_url"])
elif peor <= LIMITE_H and abiertos:
    for i in abiertos:
        api("POST", f"/issues/{i['number']}/comments", {"body": "Los datos volvieron a actualizarse. Cierro el aviso."})
        api("PATCH", f"/issues/{i['number']}", {"state": "closed"})
        print("Issue cerrado:", i["html_url"])
else:
    print("Sin cambios.")
