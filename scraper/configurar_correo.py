"""Pide los datos de Gmail, los guarda de forma segura y envia un correo de prueba."""
import getpass, re, sys
sys.path.insert(0, __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0])
import correo

print("=" * 60)
print(" Configurar alertas por correo (Gmail)")
print("=" * 60)
print("Necesitas una CONTRASENA DE APLICACION de Google (16 letras).")
print("Se crea en: https://myaccount.google.com/apppasswords")
print("(requiere tener activada la verificacion en dos pasos)\n")

while True:
    usuario = input("Tu correo Gmail (remitente): ").strip()
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", usuario):
        break
    print("  Correo no valido, intenta de nuevo.")
destino = input(f"Correo donde recibir las alertas [Enter = {usuario}]: ").strip() or usuario
clave = getpass.getpass("Contrasena de aplicacion (no se vera al escribir): ").replace(" ", "")
if not clave:
    sys.exit("No escribiste la contrasena. Vuelve a abrir configurar_correo.bat.")

conf = {"usuario": usuario, "destino": destino, "clave": clave}
print("\nEnviando correo de prueba...")
try:
    correo.enviar(conf, "Prueba: alertas del buscador de contrataciones",
                  "<p>Las alertas de tu rubro quedaron configuradas.</p>"
                  "<p>Recibiras un correo cuando aparezcan contrataciones nuevas de tu rubro.</p>"
                  '<p><a href="https://luchogamez-dotcom.github.io/buscador-contrataciones/">Abrir el buscador</a></p>')
except Exception as e:
    print("\nNO se pudo enviar:", e)
    print("Revisa el correo y la contrasena de aplicacion y vuelve a abrir configurar_correo.bat.")
    sys.exit(1)
correo.guardar_conf(usuario, destino, clave)
print("\nListo: correo de prueba enviado a", destino)
print("La configuracion quedo guardada en esta PC.")
