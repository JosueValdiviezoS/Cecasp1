# CECASP · Sitio web

Sitio web del **CECASP (Centro de Experimentación y Capacitación en Agricultura Sostenible y de Precisión)**, en el campus de la Universidad Nacional de Piura, Perú.

Página publicada: **https://cecasp.github.io/cecasp/**

El sitio tiene dos páginas:

| Página | Archivo | Para qué sirve |
|---|---|---|
| Página principal | `index.html` | Presenta el centro: invernaderos en 3D, líneas de trabajo, la estación, quiénes somos y el formulario para agendar visitas. |
| Estación meteorológica | `estacion.html` | Clima de hoy, gráficas, ETo y ETc por cultivo, historial descargable y novedades de las redes. |

Es un sitio estático: no tiene servidor ni base de datos. GitHub Pages sirve los archivos y GitHub Actions actualiza los datos del clima de forma automática.

---

## 1. Página principal (`index.html`)

### Secciones

1. **Inicio:** la portada, con el nombre del centro y cifras en vivo: la temperatura actual y la ETo de ayer, leídas de `data/reciente.json` y `data/diario.csv`.
2. **Qué hacemos:** cuatro tarjetas con las líneas de trabajo (experimentación, capacitación, agricultura de precisión y producción sostenible).
3. **Invernaderos (visor 3D):** recorrido interactivo de los 4 invernaderos.
4. **Estación:** explica en 4 pasos cómo un dato del clima se convierte en litros de riego (medir → enviar → calcular ETo → regar), con un glosario y un ejemplo calculado con la ETo real de ayer. Enlaza a `estacion.html`.
5. **Nosotros:** la alianza UNP, IILA y Cooperación Italiana.
6. **Visitas:** el formulario para solicitar una visita guiada (ver más abajo).
7. **Pie de página:** contacto, redes sociales (Facebook, Instagram, canal de WhatsApp) y ubicación en Google Maps.

### Visor 3D de los invernaderos

- Usa la librería **Three.js**, cargada desde un CDN, con su `GLTFLoader`.
- Los modelos están en la carpeta `modelos/`:

  | Invernadero | Archivo |
  |---|---|
  | Bambú | `modelos/bambu.glb` |
  | Fertirriego | `modelos/ferti.glb` |
  | Vivero | `modelos/vivero.glb` |
  | Hidroponía | `modelos/hidro.glb` |

- Para cambiar un modelo, reemplaza el `.glb` por otro con el mismo nombre. La lista está en la constante `M` dentro de `index.html`.
- Controles: arrastrar para girar, rueda o pellizco para zoom, clic derecho o Mayús para mover y doble clic para restablecer. Los botones **Cartel**, **Interior** (vista por dentro) y **pantalla completa** están sobre el visor.

### Formulario de visitas

- Cuando alguien envía el formulario, la página manda los datos (nombre, correo, institución, fecha propuesta y motivo) al servicio gratuito **[Web3Forms](https://web3forms.com)**.
- Web3Forms los reenvía como correo a la cuenta con la que se creó la clave: **cecaspvisitas@gmail.com**.
- La configuración está en `index.html`, dentro del bloque `CONFIGURACIÓN DEL FORMULARIO DE VISITAS`:

  ```js
  const VISIT_KEY='…', VISIT_MAIL='…';
  ```

  - `VISIT_KEY` es la clave de acceso (el "token") de Web3Forms. **Ella decide a qué correo llegan las solicitudes.**
  - `VISIT_MAIL` es solo el correo que se muestra al visitante si el envío falla, para que escriba directamente.
- **Para cambiar el correo de destino:** crea una clave nueva en web3forms.com con el correo nuevo y pégala en `VISIT_KEY`.
- Si `VISIT_KEY` empieza con `PEGA` (sin clave), el formulario abre el programa de correo del visitante con el mensaje listo para enviar a `VISIT_MAIL`.

### Imágenes y otros archivos

- `img/`: fotos de la página (portada, invernaderos, capacitación, etc.).
- `logo.png`, `logo-completo.jpg`, `favicon.png`: logos e ícono de la pestaña. `logo-completo.jpg` también es la imagen que aparece al compartir el enlace en redes.

---

## 2. Estación meteorológica (`estacion.html` y datos)

### Cómo se actualizan los datos

- `.github/workflows/actualizar.yml` ejecuta `actualizar.py` **cada 10 minutos**. El script baja las lecturas nuevas de la estación y las agrega a `data/lecturas.csv`, que guarda el historial completo y nunca se recorta. Las lecturas se guardan con el autor `robot-meteo`.
- Desde el 19/11/2026 los datos vienen de https://dpsproserver.com/station/1151 (antes venían del sitio AWX de dps-promatic.com). Ese servidor entrega la hora de Italia; `actualizar.py` la convierte a hora de Perú al guardarla, igual que el historial anterior.
- Cuando la estación envía varias lecturas juntas, `actualizar.py` les asigna una hora estimada y las anota en `data/horas_estimadas.csv`.
- `actualizar.py` también escribe `data/reciente.json` (los últimos 35 días, que es lo que leen las páginas) y llama a `eto.py`.

### Cálculos (`eto.py`)

`eto.py` usa las mismas fórmulas del Excel de la estación (FAO-56 Penman-Monteith) y genera:

- `data/diario.csv`: resumen diario y ETo (mm/día). Los días con menos de 44 de las 48 lecturas salen marcados como `completo = False`.
- `data/etc_diaria.csv`: ETc por lote, calculada como Kc × ETo × factor de ambiente.

`data/cultivos.csv` es la tabla de lotes (fechas, etapas y Kc). **Si cambia la hoja CULTIVOS del Excel, hay que actualizar este archivo.**

### Recuperar historial antiguo

`.github/workflows/rellenar.yml` (**Actions → "Recuperar historial anterior" → Run workflow**) ejecuta `rellenar.py` para un rango de fechas. Baja las lecturas por tramos de 30 días y solo agrega las que faltan. Se ejecuta a mano; no corre solo.

### La página `estacion.html`

Lee `data/reciente.json`, `data/diario.csv` y `data/etc_diaria.csv`. Muestra el resumen del día, gráficas por parámetro, ETo y ETc por cultivo, la descarga del historial y una sección de **Novedades** con enlaces a Facebook e Instagram.

> ⚠️ No reemplaces `data/lecturas.csv` por una versión más corta: se perdería el historial.

---

## 3. Configuración en GitHub

- **Settings → Pages:** publicar desde la rama `main`, carpeta raíz.
- **Settings → Actions → General → Workflow permissions:** marcar **Read and write**. Sin esto, el robot no puede guardar las lecturas nuevas.

## Estructura de archivos

```
index.html            Página principal
estacion.html         Página de la estación meteorológica
img/                  Fotos
modelos/              Modelos 3D de los invernaderos (.glb)
data/                 Lecturas y cálculos del clima (los actualiza el robot)
actualizar.py         Descarga lecturas nuevas
eto.py                Calcula ETo y ETc
rellenar.py           Recupera historial antiguo
.github/workflows/    Tareas automáticas (actualizar.yml, rellenar.yml)
```
