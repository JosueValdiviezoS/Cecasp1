"""Lee los avisos meteorológicos de SENAMHI para Piura y guarda los de lluvia vigentes o próximos en data/avisos.json.

Es un paso aparte del robot: si SENAMHI no responde o cambia su página, el archivo no se toca y la estación
sigue actualizándose igual. La página web solo muestra los avisos cuya fecha de fin no ha pasado."""
import html, json, re, sys
import requests

FUENTE = "https://www.senamhi.gob.pe/?dp=piura&p=avisos-meteorologicos"
RUTA = "data/avisos.json"
CABECERA = {"User-Agent": "Mozilla/5.0 (EstacionMeteoCECASP; +https://cecasp.github.io/cecasp/estacion.html)"}
NIVELES = {"uno": "VERDE", "dos": "AMARILLO", "tres": "NARANJA", "cuatro": "ROJO"}
LLUVIA = re.compile(r"PRECIPITACI|LLUVIA|TORMENTA", re.I)
FILA = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
CELDA = re.compile(r"<td([^>]*)>(.*?)</td>", re.S | re.I)
FECHA = re.compile(r"\d{4}-\d{2}-\d{2}")


def texto(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def leer(pagina):
    avisos = []
    for fila in FILA.findall(pagina):
        celdas = CELDA.findall(fila)
        if len(celdas) < 7:
            continue
        estado = re.search(r'class="(vigente|emitido)"', celdas[0][0])
        if not estado:   # sin esa clase el aviso ya terminó
            continue
        titulo, nro = texto(celdas[0][1]), re.match(r"\d+", texto(celdas[1][1]))
        emision, inicio, fin = (texto(c[1]) for c in celdas[2:5])
        if not LLUVIA.search(titulo) or not nro or not all(FECHA.fullmatch(f) for f in (emision, inicio, fin)):
            continue
        clase = re.search(r'<span class="(\w+)"', celdas[6][1])
        nivel = texto(celdas[6][1]).upper() or NIVELES.get(clase.group(1) if clase else "", "")
        if nivel not in NIVELES.values():
            continue
        avisos.append({"nro": int(nro.group()), "titulo": titulo.capitalize(), "estado": estado.group(1),
                       "emision": emision, "inicio": inicio, "fin": fin, "nivel": nivel})
    return avisos


def main():
    try:
        r = requests.get(FUENTE, headers=CABECERA, timeout=(10, 30))
        r.raise_for_status()
        if "avisos" not in r.text.lower() or "<table" not in r.text.lower():
            raise RuntimeError("la respuesta no es la tabla de avisos (¿bloqueo del servidor?)")
        avisos = leer(r.text)
    except Exception as e:
        print(f"Avisos SENAMHI: no se pudieron leer ({e}); se deja el archivo como estaba")
        return 0
    nuevo = {"fuente": FUENTE, "avisos": avisos}
    try:
        with open(RUTA, encoding="utf-8") as f:
            if json.load(f) == nuevo:
                print(f"Avisos SENAMHI: sin cambios ({len(avisos)} de lluvia)")
                return 0
    except (OSError, ValueError):
        pass
    with open(RUTA, "w", encoding="utf-8") as f:
        json.dump(nuevo, f, ensure_ascii=False, indent=1)
    print(f"Avisos SENAMHI: {len(avisos)} aviso(s) de lluvia guardados")
    return 0


if __name__ == "__main__":
    sys.exit(main())
