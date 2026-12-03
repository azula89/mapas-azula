# Mapas de compromisos y población

Mapas de los **compromisos abiertos en espacios de diálogo** registrados en el Perú (junio de 2026) y del **cambio de población 2000–2020 por distrito en Cusco**, hechos con Python (geopandas, folium, rasterio, rasterstats, mapclassify y matplotlib).

**Tablero:** https://azula89.github.io/mapas-azula/

## Qué hay en el repositorio

```
index.html                 Tablero (se publica con GitHub Pages)
mapas/
  mapa1_puntos.html        Mapa 1: un punto por compromiso (folium)
  mapa2_coropleta.png      Mapa 2: compromisos por departamento (200 ppp)
  mapa3_raster.png         Mapa 3: cambio de población por distrito, Cusco (200 ppp)
  indicadores.csv          Población 2000 y 2020, cambio % y densidad por distrito de Cusco
scripts/
  descargar_datos.py       Descarga las fuentes a datos/ y descomprime los .zip
  mapa1_puntos.py          Limpia las coordenadas y genera el mapa 1
  mapa2_coropleta.py       Cuenta compromisos por departamento y genera el mapa 2
  mapa3_raster.py          Recorta WorldPop a Cusco, calcula indicadores y genera el mapa 3
  tablero.py               Genera index.html
requirements.txt           Paquetes de Python con sus versiones
```

La carpeta `datos/` y el entorno de Python (`.venv/`) no se suben al repositorio. Los datos se recrean con `descargar_datos.py`.

### El tablero (`index.html`)

Una sola página con un título, cuatro cifras clave y cuatro mapas con fondo de OpenStreetMap:

1. **Compromisos, uno por punto.** Los puntos cercanos se agrupan. Cada punto tiene un popup con el caso, la región y el tipo de compromiso.
2. **Mapa de calor** de los mismos puntos, para ver dónde se concentran.
3. **Coropleta por departamento.** Al pasar el cursor se ve el número de compromisos.
4. **Cusco**, con dos capas que se prenden y se apagan: la grilla de población de 2020 (píxeles de ~1 km) y el cambio de población 2000–2020 por distrito, con sus cifras al pasar el cursor.

Los mapas se acercan con los botones + y −, con doble clic o con los dedos. La rueda del ratón está desactivada para que la página se pueda recorrer sin que los mapas se acerquen sin querer.

**El fondo de OpenStreetMap no se ve si abres `index.html` con doble clic** (sale "403 Access blocked"). OpenStreetMap solo entrega sus imágenes a páginas abiertas desde una dirección web. Usa el enlace de GitHub Pages o un servidor local:

```powershell
.venv\Scripts\python.exe -m http.server 8000 --bind 127.0.0.1
```

y abre http://localhost:8000.

### Mapa 1: puntos de compromisos (`mapas/mapa1_puntos.html`)

Mapa interactivo con los **506** compromisos del CSV, uno por punto. Los 506 están en 62 ubicaciones distintas, porque muchos compromisos comparten coordenadas; por eso se agrupan en clusters. El script corrige las coordenadas antes de dibujar (ver [Errores encontrados](#errores-encontrados-al-verificar)).

### Mapa 2: coropleta por departamento (`mapas/mapa2_coropleta.png`)

Número de compromisos por departamento, contados por la columna `REGIÓN` del CSV (no por la ubicación del punto). Los conteos se unen a los límites de GADM nivel 1 comparando los nombres sin tildes ni espacios. Se unieron los 506 compromisos de las 16 regiones del CSV y ninguna región quedó sin pareja. GADM trae 26 polígonos: los 24 departamentos, Callao y Lima Metropolitana. En el mapa, 16 tienen datos y 10 están en gris. Las clases se calcularon por cortes naturales (Fisher-Jenks): 2–4, 5–16, 17–30, 31–59 y 60–141.

### Mapa 3: población por distrito en Cusco (`mapas/mapa3_raster.png` y `mapas/indicadores.csv`)

Los rasters de WorldPop 2000 y 2020 se recortan al contorno de Cusco. Luego se suma la población de los píxeles de cada uno de los **109 distritos** de GADM; cada píxel se asigna al distrito donde cae su centro. La suma de los distritos coincide con el total del recorte (diferencia de 0,3–0,4 %).

`indicadores.csv` (UTF-8) tiene estas columnas: `gid_3`, `departamento`, `provincia`, `distrito`, `area_km2`, `pob_2000`, `pixeles`, `pob_2020`, `cambio_pct`, `densidad_2000` y `densidad_2020` (habitantes por km²).

Resultado: la población estimada de Cusco pasa de 1,09 a 1,41 millones (+29 %). El mayor crecimiento está en la provincia de Cusco (+71 %). 41 de los 109 distritos pierden población, y la provincia que más baja es Paruro (−12 %).

## Fuentes

Todas se descargaron el **2 de diciembre de 2026** con `scripts/descargar_datos.py`.

| Fuente | Archivo | Dirección |
|---|---|---|
| Plataforma Nacional de Datos Abiertos, «Compromisos Abiertos en Espacios de Diálogo», junio 2026 | `Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv` (220,8 KB) | https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv |
| GADM 4.1, límites departamentales (nivel 1) | `gadm41_PER_1.json` (679,5 KB) | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip |
| GADM 4.1, límites distritales (nivel 3) | `gadm41_PER_3.json` (4,2 MB) | https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip |
| WorldPop, Global 2000–2020, 1 km, población 2000 | `per_ppp_2000_1km_Aggregated.tif` (7,0 MB) | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif |
| WorldPop, Global 2000–2020, 1 km, población 2020 | `per_ppp_2020_1km_Aggregated.tif` (7,1 MB) | https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif |
| Mapa de fondo | Teselas de OpenStreetMap | https://www.openstreetmap.org/copyright (© colaboradores de OpenStreetMap) |

## Errores encontrados al verificar

### En el CSV de compromisos

El CSV usa `;` como separador y la codificación latin-1; hay que leerlo con `pd.read_csv(..., sep=";", encoding="latin-1")`.

| Problema | Filas | Región | Valor en el CSV | Qué hace el script |
|---|---|---|---|---|
| Latitud que no se puede leer como número: tiene un `?` delante (está en el archivo original, no es un problema de codificación) | 29 (IDs 374, 376, 377, 381, 384, 385, 388, 402 y 411–431) | Puno | `?-14.8818` | Quita el `?` |
| Punto fuera del Perú: falta el signo negativo en la latitud (cae en Colombia, a ~393 km del límite) | 13 (IDs 13, 20, 24–33, 47) | Loreto | `-74.7817`, `3.48972` | Pone el signo: `-3.48972` |
| Punto en otro departamento: tiene las coordenadas de Aquia (Áncash), a ~750 km de Asillo | 3 (IDs 387, 390, 399) | Puno, Azángaro, Asillo | `-77.145`, `-10.0744` | Lo mueve al centro del distrito de Asillo |
| Punto en otro departamento: tiene las coordenadas de Coporaque de Arequipa, un distrito con el mismo nombre | 1 (ID 149) | Cusco, Espinar, Coporaque | `-71.6461`, `-15.6272` | Lo mueve al centro del distrito de Coporaque (Cusco) |
| Punto justo al otro lado del límite, en Río Tambo (Junín) | 20 (IDs 60–79) | Ucayali, Atalaya | `-73.65`, `-10.96` | Lo deja igual: el CSV pone "TODOS" como distrito y no hay un distrito al cual moverlo |

Estas correcciones solo afectan la ubicación de los puntos (mapa 1 y mapas 1 y 2 del tablero). El conteo por departamento usa la columna `REGIÓN`, así que no depende de las coordenadas.

### En las otras fuentes

- **GADM 4.1 está desactualizado en distritos.** Trae 1 815 distritos para el Perú y 109 para Cusco; hoy existen algunos más. Los distritos creados recientemente no aparecen.
- **GADM escribe algunos nombres sin espacios** (`LaLibertad`, `SanMartín`, `SanSalvador`). Los scripts los comparan sin tildes ni espacios y los separan para mostrarlos.
- **WorldPop no coincide con las cifras oficiales.** Es la serie sin restricción y sin ajuste a la ONU. Para todo el Perú da 24,4 millones en 2000 y 35,9 millones en 2020; para Cusco, 1,41 millones en 2020, cuando el censo de 2017 contó unos 1,2 millones. El cambio de +29 % debe leerse como una tendencia, no como una cifra exacta.
- **En los distritos pequeños la estimación es menos precisa.** Wanchaq se calcula con solo 5 píxeles.

## Cómo reproducirlo

Con Python 3.13, desde la raíz del repositorio:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\descargar_datos.py
.venv\Scripts\python.exe scripts\mapa1_puntos.py
.venv\Scripts\python.exe scripts\mapa2_coropleta.py
.venv\Scripts\python.exe scripts\mapa3_raster.py
.venv\Scripts\python.exe scripts\tablero.py
```

`tablero.py` necesita los recortes y la tabla que genera `mapa3_raster.py`, así que debe ejecutarse al final.
