"""Descarga el CSV de la estación desde dpsproserver.com (DPS-Promatic) y actualiza data/lecturas.csv y data/reciente.json."""
import csv, io, json, os, re, time
import datetime as dt
from zoneinfo import ZoneInfo
import requests

STATION = os.getenv("STATION", "PERU")                  # nombre con el que la estación firma cada lectura
PAGINA = "https://dpsproserver.com/station/1151"        # página pública: indica en qué zona horaria muestra los datos
URL = "https://dpsproserver.com/grep.php"               # descarga del CSV; respeta el rango de fechas que se le pide
TZ_LOCAL = ZoneInfo("America/Lima")                     # todo se guarda en hora de Perú, igual que el historial anterior
COLS = ["smsc","si","was","press","wmins","wgust","dwgust","leaf","wdir","wdsd","sun","temp","dmintemp",
        "dmaxtemp","soilt","rf","drf","soilw","dp","rh","dminrh","dmaxrh","pwr","vbatt"]
PANTALLA = ["ts"] + COLS   # todos los parámetros que envía la estación
DIAS = 35   # días que la página puede mostrar en pantalla (el historial completo queda en lecturas.csv)
BAJAR = 7   # días que se piden en cada actualización (recupera solas las lecturas que falten)
CABECERA = {"User-Agent": "EstacionMeteoProyecto/1.0"}
RUTA_EST = "data/horas_estimadas.csv"   # lecturas que la estación envió juntas y se reubicaron con hora estimada
ESTIMADAS = None   # None = no se recalcularon en esta ejecución: se conservan las del archivo

def zona_servidor():
    """El servidor ha cambiado de zona horaria (primero Europe/Rome, luego America/Lima) y la indica en su página
    («Fuso: <strong>America/Lima</strong>»). Se lee en cada actualización; si no se puede, se asume hora de Perú."""
    try:
        r = requests.get(PAGINA, headers=CABECERA, timeout=(10, 30)); r.raise_for_status()
        m = re.search(r"(?:Fuso|Time zone|Zona horaria):\s*<strong>\s*([A-Za-z_]+/[A-Za-z_]+)\s*</strong>", r.text)
        if m: return ZoneInfo(m.group(1))
        print("La página no indica la zona horaria; se asume America/Lima")
    except Exception as e:
        print(f"No se pudo leer la zona horaria ({e}); se asume America/Lima")
    return TZ_LOCAL

def _descargar_una_vez(desde, hasta, limite):
    rango = {"tcsid": STATION, "aada": desde.year, "mmda": desde.month, "ggda": desde.day,
             "aaa": hasta.year, "mma": hasta.month, "gga": hasta.day}
    r = requests.get(URL, params=rango, headers=CABECERA, timeout=(10, limite))
    r.raise_for_status()
    if "$DPTAW" not in r.text and r.text.strip(): raise RuntimeError("el servidor no devolvió un CSV de la estación")
    return r.text

def descargar(desde=None, hasta=None, zona=TZ_LOCAL, intentos=3, limite=60):
    """Pide las lecturas entre dos fechas (en el calendario del servidor). Por defecto, los últimos BAJAR días.
    Si el servidor está lento o falla, reintenta en vez de quedarse colgado."""
    hasta = hasta or dt.datetime.now(zona).date()
    desde = desde or hasta - dt.timedelta(days=BAJAR)
    ultimo = None
    for i in range(1, intentos + 1):
        try:
            return _descargar_una_vez(desde, hasta, limite)
        except Exception as e:
            ultimo = e; print(f"Intento {i}/{intentos} falló: {e}")
            time.sleep(3)
    raise SystemExit(f"dpsproserver.com no respondió tras {intentos} intentos: {ultimo}")

def leer_dps(texto, zona=TZ_LOCAL):
    """Cada fila: "$DPTAW",fecha,hora,estación, 24 valores en el orden de COLS, suma de control.
    La fecha y hora vienen en la zona del servidor y se pasan a hora de Perú."""
    for f in csv.reader(io.StringIO(texto)):
        if len(f) < 4 + len(COLS) or f[0] != "$DPTAW" or f[3] != STATION: continue
        hora = dt.datetime.strptime(f[1] + " " + f[2], "%Y/%m/%d %H:%M").replace(tzinfo=zona)
        ts = hora.astimezone(TZ_LOCAL).replace(tzinfo=None).isoformat(timespec="minutes")
        yield {"ts": ts, **dict(zip(COLS, (v.strip() for v in f[4:4 + len(COLS)])))}

def reubicar(lista):
    """Cuando la estación pierde la conexión, guarda las lecturas en su memoria y al recuperarla las manda
    todas juntas con la hora del envío: el servidor muestra varias filas con la misma hora.
    De cada grupo repetido, la lectura real de esa hora es la que llegó primero (el servidor la lista al final);
    las demás se reubican, de la más antigua a la más reciente, en los huecos que siguen a la última lectura
    normal anterior, una por intervalo (si, 30 min). Devuelve las lecturas y el conjunto de horas estimadas."""
    grupos = {}
    for r in lista: grupos.setdefault(r["ts"], []).append(r)
    unicas = {ts: g[-1] for ts, g in grupos.items()}
    estimadas = set()
    for ts in sorted(grupos):
        g = grupos[ts]
        if len(g) < 2: continue
        previas = [k for k in unicas if k < ts]
        if not previas: continue
        try: paso = dt.timedelta(minutes=float(g[-1].get("si") or 30) or 30)
        except ValueError: paso = dt.timedelta(minutes=30)
        # solo en funcionamiento normal (una lectura cada 30 min o más); con intervalos cortos de prueba
        # (1 o 10 min, configurados por SMS) no se puede saber a qué hora fue cada lectura repetida
        if paso < dt.timedelta(minutes=30): continue
        hueco = dt.datetime.fromisoformat(max(previas)) + paso
        fin = dt.datetime.fromisoformat(ts)
        # solo si antes hubo un hueco sin datos (la estación estuvo sin conexión); si no, es un envío repetido
        # suelto (p. ej. pruebas por SMS con intervalo de 1 o 10 min) y se queda solo la lectura real
        if fin - (hueco - paso) < max(2 * paso, dt.timedelta(hours=1)): continue
        for r in reversed(g[:-1]):           # de la más antigua a la más reciente
            while hueco.isoformat(timespec="minutes") in unicas: hueco += paso
            if hueco >= fin: break           # no caben más antes de la lectura real: se descartan
            k = hueco.isoformat(timespec="minutes")
            unicas[k] = {**r, "ts": k}; estimadas.add(k); hueco += paso
    return unicas, estimadas

def cargar_estimadas():
    if not os.path.exists(RUTA_EST): return set()
    with open(RUTA_EST, encoding="utf-8", newline="") as f: return {r["ts"] for r in csv.DictReader(f)}

def numero(v):
    if v == "": return None
    try: return float(v)
    except ValueError: return v

def main():
    os.makedirs("data", exist_ok=True)
    ruta = "data/lecturas.csv"
    filas = {}
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f): filas[r["ts"]] = r
    est = cargar_estimadas()
    zona = zona_servidor(); print("Zona horaria del servidor:", zona.key)
    bajadas, nuevas_est = reubicar(list(leer_dps(descargar(zona=zona), zona)))
    if nuevas_est: print("Lecturas enviadas juntas, reubicadas con hora estimada:", ", ".join(sorted(nuevas_est)))
    if bajadas:   # en el tramo bajado, las horas estimadas se recalculan desde cero
        lo, hi = min(bajadas), max(bajadas)
        est = {k for k in est if not lo <= k <= hi} | nuevas_est
    global ESTIMADAS; ESTIMADAS = est
    nuevas = corregidas = 0
    if bajadas:
        # en el tramo que se acaba de bajar, manda el servidor: se quitan las lecturas locales que él no tiene
        # (p. ej. copias con la hora corrida) y se reemplazan las que cambiaron
        lo, hi = min(bajadas), max(bajadas)
        for k in [k for k in filas if lo <= k <= hi and k not in bajadas]:
            del filas[k]; corregidas += 1
        for k, r in bajadas.items():
            if k not in filas: nuevas += 1
            elif any(filas[k].get(c, "") != r[c] for c in COLS): corregidas += 1
            else: continue
            filas[k] = r
    try:   # si la página pide columnas nuevas, se reescribe aunque no haya lecturas nuevas
        al_dia = json.load(open("data/reciente.json", encoding="utf-8"))["cols"] == PANTALLA
    except Exception:
        al_dia = False
    if not nuevas and not corregidas and al_dia:
        print("Sin lecturas nuevas"); return
    guardar(filas)
    print(nuevas, "lecturas nuevas,", corregidas, "corregidas; total", len(filas))

def guardar(filas):
    """Escribe el historial completo (lecturas.csv) y la ventana reciente que lee la página (reciente.json)."""
    orden = sorted(filas)
    with open("data/lecturas.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["ts"] + COLS); w.writeheader()
        for k in orden: w.writerow(filas[k])
    corte = (dt.datetime.fromisoformat(orden[-1]) - dt.timedelta(days=DIAS)).isoformat(timespec="minutes")
    rows = [[k] + [numero(filas[k][c]) for c in PANTALLA[1:]] for k in orden if k >= corte]
    est = sorted(k for k in (ESTIMADAS if ESTIMADAS is not None else cargar_estimadas()) if k in filas)
    with open(RUTA_EST, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["ts"]); w.writerows([k] for k in est)
    with open("data/reciente.json", "w", encoding="utf-8") as f:
        json.dump({"cols": PANTALLA, "rows": rows, "estimadas": [k for k in est if k >= corte]}, f, separators=(",", ":"))
    import eto; eto.main()   # recalcula data/diario.csv (ETo diaria FAO-56) con el historial completo

if __name__ == "__main__":
    main()
