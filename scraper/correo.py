"""Configuracion y envio de correo (Gmail) para las alertas.

La contrasena de aplicacion se guarda en el Administrador de credenciales de Windows (keyring),
nunca en el repositorio. El resto (remitente y destino) va en %APPDATA%\\buscador-contrataciones\\correo.json.
"""
import json, os, smtplib, ssl
from email.mime.text import MIMEText
from email.utils import formataddr

SERVICIO = "buscador-contrataciones-gmail"
CONF = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "buscador-contrataciones", "correo.json")


def leer_conf():
    try:
        with open(CONF, encoding="utf-8") as f:
            c = json.load(f)
    except (OSError, ValueError):
        return None
    try:
        import keyring
        clave = keyring.get_password(SERVICIO, c.get("usuario", ""))
    except Exception as e:  # keyring no disponible
        print("Aviso: no se pudo leer la clave guardada:", e)
        return None
    if not clave or not c.get("usuario"):
        return None
    c["clave"] = clave
    c.setdefault("destino", c["usuario"])
    return c


def guardar_conf(usuario, destino, clave):
    import keyring
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, "w", encoding="utf-8") as f:
        json.dump({"usuario": usuario, "destino": destino}, f, ensure_ascii=False, indent=1)
    keyring.set_password(SERVICIO, usuario, clave)


def enviar(conf, asunto, html):
    msg = MIMEText(html, "html", "utf-8")
    msg["Subject"] = asunto
    msg["From"] = formataddr(("Buscador de contrataciones", conf["usuario"]))
    msg["To"] = conf["destino"]
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=60) as s:
        s.login(conf["usuario"], conf["clave"])
        s.sendmail(conf["usuario"], [d.strip() for d in conf["destino"].split(",") if d.strip()], msg.as_string())
