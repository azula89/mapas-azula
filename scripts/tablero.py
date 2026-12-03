"""Tablero en un solo archivo: index.html en la raíz del repositorio.

Contiene un título, cuatro cifras clave y cuatro mapas folium (OpenStreetMap):
1. Puntos de compromisos (con las mismas correcciones que mapa1_puntos.py).
2. Mapa de calor de esos mismos puntos.
3. Coropleta de compromisos por departamento, con el dato al pasar el cursor.
4. Cusco: grilla de población WorldPop 2020 y cambio 2000-2020 por distrito,
   como dos capas que se prenden y se apagan.

Requiere haber ejecutado antes descargar_datos.py y mapa3_raster.py
(usa datos/recortes/ y mapas/indicadores.csv).

Uso (desde la raíz del repositorio, con el entorno activado):
    python scripts/tablero.py
"""

import html
import sys
from pathlib import Path

import folium
import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import rasterio
from folium.plugins import HeatMap

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapa1_puntos import cargar_puntos, mapa_puntos  # noqa: E402
from mapa2_coropleta import clases, compromisos_por_departamento  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
INDICADORES = RAIZ / "mapas" / "indicadores.csv"
GRILLA = DATOS / "recortes" / "per_ppp_2020_1km_cusco.tif"
SALIDA = RAIZ / "index.html"
DEPARTAMENTO = "Cusco"

GRIS = "#d9d9d9"
# Mismas clases y colores que mapa3_raster.png
CAMBIO_CORTES = [-np.inf, -10, 0, 10, 25, 50, 100, np.inf]
CAMBIO_ETIQUETAS = ["Menos de -10 %", "-10 a 0 %", "0 a 10 %", "10 a 25 %", "25 a 50 %", "50 a 100 %", "Más de 100 %"]
CAMBIO_COLORES = ["#2166ac", "#92c5de", "#fddbc7", "#f4a582", "#d6604d", "#b2182b", "#67001f"]
# Grilla de población: personas por píxel de ~1 km²
GRILLA_CORTES = [0, 5, 25, 100, 500, 2000, np.inf]
GRILLA_ETIQUETAS = ["Menos de 5", "5 – 25", "25 – 100", "100 – 500", "500 – 2 000", "Más de 2 000"]
GRILLA_COLORES = [matplotlib.colors.to_hex(c) for c in matplotlib.colormaps["viridis"](np.linspace(0.05, 1, 6))]


def miles(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ")


def sin_rueda(mapa: folium.Map) -> folium.Map:
    """Desactiva el zoom con la rueda del ratón: así la página se puede recorrer
    sin que los mapas se acerquen sin querer. El zoom queda en los botones +/−,
    doble clic y gestos en pantallas táctiles."""
    mapa.options["scrollWheelZoom"] = False
    return mapa


def mapa_calor(puntos: gpd.GeoDataFrame) -> folium.Map:
    mapa = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
    HeatMap(puntos[["lat", "lon"]].to_numpy().tolist(), radius=22, blur=18, min_opacity=0.35).add_to(mapa)
    mapa.fit_bounds([[puntos["lat"].min(), puntos["lon"].min()], [puntos["lat"].max(), puntos["lon"].max()]])
    return mapa


def mapa_coropleta(deptos: gpd.GeoDataFrame) -> tuple[folium.Map, list[tuple[str, str]]]:
    cortes, etiquetas = clases(deptos["compromisos"])
    colores = [matplotlib.colors.to_hex(c) for c in matplotlib.colormaps["YlOrRd"](np.linspace(0, 1, len(cortes)))]

    def color(v):
        if pd.isna(v):
            return GRIS
        return colores[next(i for i, c in enumerate(cortes) if v <= c)]

    capa = deptos.copy()
    capa["geometry"] = capa.geometry.simplify(0.005, preserve_topology=True)
    capa["color"] = capa["compromisos"].map(color)
    capa["dato"] = capa["compromisos"].map(lambda v: "Sin compromisos" if pd.isna(v) else f"{int(v)} compromisos")
    capa = capa[["nombre", "dato", "color", "geometry"]]

    mapa = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
    folium.GeoJson(
        capa,
        name="Compromisos por departamento",
        style_function=lambda f: {"fillColor": f["properties"]["color"], "color": "white", "weight": 1, "fillOpacity": 0.8},
        highlight_function=lambda f: {"weight": 3, "color": "#333333", "fillOpacity": 0.9},
        tooltip=folium.GeoJsonTooltip(fields=["nombre", "dato"], aliases=["Departamento", "Compromisos"], sticky=True),
    ).add_to(mapa)
    mapa.fit_bounds([[-18.4, -81.4], [-0.03, -68.6]])
    leyenda = list(zip(colores, etiquetas)) + [(GRIS, "Sin compromisos")]
    return mapa, leyenda


def grilla_rgba(ruta: Path) -> tuple[np.ndarray, list[list[float]]]:
    """Colorea la grilla de población por clases; los píxeles sin dato quedan transparentes."""
    with rasterio.open(ruta) as r:
        banda = r.read(1, masked=True)
        b = r.bounds
    clase = np.digitize(banda.filled(0), GRILLA_CORTES[1:-1])
    paleta = np.array([matplotlib.colors.to_rgba(c) for c in GRILLA_COLORES], dtype=np.float32)
    rgba = paleta[clase]
    # Casi todo el territorio está en la clase más baja: se deja semitransparente
    # para que se vean el mapa de fondo y los centros poblados.
    rgba[clase == 0, 3] = 0.25
    rgba[np.ma.getmaskarray(banda), 3] = 0.0
    return rgba, [[b.bottom, b.left], [b.top, b.right]]


def mapa_region() -> tuple[folium.Map, dict]:
    tabla = pd.read_csv(INDICADORES, dtype={"gid_3": str})
    distritos = gpd.read_file(DATOS / "gadm41_PER_3.json")
    distritos = distritos[distritos["NAME_1"] == DEPARTAMENTO][["GID_3", "geometry"]]
    capa = distritos.merge(tabla, left_on="GID_3", right_on="gid_3")
    capa["geometry"] = capa.geometry.simplify(0.001, preserve_topology=True)
    clase = pd.cut(capa["cambio_pct"], CAMBIO_CORTES, labels=False, right=False)
    capa["color"] = [CAMBIO_COLORES[int(c)] for c in clase]
    capa["p2000"] = capa["pob_2000"].map(miles)
    capa["p2020"] = capa["pob_2020"].map(miles)
    capa["cambio"] = capa["cambio_pct"].map(lambda v: f"{v:+.1f} %".replace(".", ","))
    capa["densidad"] = capa["densidad_2020"].map(lambda v: f"{miles(v)} hab/km²")
    capa = capa[["distrito", "provincia", "p2000", "p2020", "cambio", "densidad", "color", "geometry"]]

    contorno = gpd.read_file(DATOS / "gadm41_PER_1.json")
    contorno = contorno[contorno["NAME_1"] == DEPARTAMENTO][["geometry"]]
    w, s, e, n = contorno.total_bounds

    mapa = folium.Map(location=[(s + n) / 2, (w + e) / 2], zoom_start=7, tiles=None)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap").add_to(mapa)
    rgba, limites = grilla_rgba(GRILLA)
    folium.raster_layers.ImageOverlay(
        image=rgba, bounds=limites, mercator_project=True, opacity=0.9,
        name="Población 2020 (grilla de 1 km)", show=True,
    ).add_to(mapa)
    folium.GeoJson(
        capa,
        name="Cambio de población 2000–2020 por distrito",
        show=False,
        style_function=lambda f: {"fillColor": f["properties"]["color"], "color": "white", "weight": 0.6, "fillOpacity": 0.8},
        highlight_function=lambda f: {"weight": 2.5, "color": "#222222"},
        tooltip=folium.GeoJsonTooltip(
            fields=["distrito", "provincia", "p2000", "p2020", "cambio", "densidad"],
            aliases=["Distrito", "Provincia", "Población 2000", "Población 2020", "Cambio", "Densidad 2020"],
            sticky=True,
        ),
    ).add_to(mapa)
    folium.GeoJson(
        contorno, name=f"Límite de {DEPARTAMENTO}", control=False,
        style_function=lambda f: {"fill": False, "color": "#222222", "weight": 2},
    ).add_to(mapa)
    folium.LayerControl(collapsed=False).add_to(mapa)
    mapa.fit_bounds([[s, w], [n, e]])

    resumen = {
        "pob_2000": tabla["pob_2000"].sum(),
        "pob_2020": tabla["pob_2020"].sum(),
        "distritos": len(tabla),
        "bajan": int((tabla["cambio_pct"] < 0).sum()),
    }
    resumen["cambio"] = (resumen["pob_2020"] / resumen["pob_2000"] - 1) * 100
    return mapa, resumen


def leyenda_html(items: list[tuple[str, str]], titulo: str) -> str:
    filas = "".join(
        f'<li><span class="sw" style="background:{c}"></span>{html.escape(t)}</li>' for c, t in items
    )
    return f'<div class="leyenda"><span class="lt">{html.escape(titulo)}</span><ul>{filas}</ul></div>'


def incrustar(mapa: folium.Map, titulo: str) -> str:
    """Cada mapa es un documento folium completo; va dentro de un iframe srcdoc
    para que todo quede en un solo archivo y los mapas no choquen entre sí."""
    sin_rueda(mapa)
    doc = mapa.get_root().render()
    return f'<iframe class="mapa" title="{html.escape(titulo)}" srcdoc="{html.escape(doc, quote=True)}" loading="lazy"></iframe>'


PLANTILLA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compromisos y población</title>
<style>
  :root {{
    --fondo: #f6f5f2; --tarjeta: #ffffff; --texto: #1f2328; --suave: #5b6168;
    --borde: #e3e1dc; --acento: #b2182b;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--fondo); color: var(--texto);
         font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
  .contenedor {{ max-width: 1100px; margin: 0 auto; padding: 32px 16px 48px; }}
  header h1 {{ font-size: clamp(1.5rem, 3.2vw, 2.1rem); line-height: 1.2; margin: 0 0 6px; }}
  header p {{ margin: 0; color: var(--suave); max-width: 70ch; }}
  .cifras {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 24px 0 28px; }}
  .cifra {{ background: var(--tarjeta); border: 1px solid var(--borde); border-radius: 10px; padding: 14px 16px; }}
  .cifra .valor {{ font-size: 1.9rem; font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1.1; }}
  .cifra .valor.sube {{ color: var(--acento); }}
  .cifra .rotulo {{ color: var(--suave); font-size: .88rem; margin-top: 4px; }}
  section {{ background: var(--tarjeta); border: 1px solid var(--borde); border-radius: 10px;
            padding: 18px 18px 14px; margin-bottom: 20px; }}
  section h2 {{ font-size: 1.15rem; margin: 0 0 2px; }}
  section .nota {{ color: var(--suave); font-size: .9rem; margin: 0 0 12px; }}
  .mapa {{ display: block; width: 100%; height: 520px; border: 0; border-radius: 6px; background: #e8e6e1; }}
  .leyendas {{ display: flex; flex-wrap: wrap; gap: 8px 32px; margin-top: 10px; }}
  .leyenda .lt {{ font-size: .82rem; font-weight: 600; color: var(--suave); }}
  .leyenda ul {{ list-style: none; display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 4px 0 0; padding: 0; font-size: .85rem; }}
  .leyenda li {{ display: flex; align-items: center; gap: 6px; }}
  .sw {{ width: 14px; height: 14px; border-radius: 3px; display: inline-block; border: 1px solid rgba(0,0,0,.08); }}
  footer {{ color: var(--suave); font-size: .85rem; border-top: 1px solid var(--borde); padding-top: 16px; margin-top: 28px; }}
  footer ul {{ padding-left: 18px; margin: 6px 0; }}
  footer a {{ color: inherit; }}
  @media (max-width: 760px) {{
    .cifras {{ grid-template-columns: repeat(2, 1fr); }}
    .mapa {{ height: 420px; }}
  }}
</style>
</head>
<body>
<div class="contenedor">
  <header>
    <h1>Compromisos abiertos en espacios de diálogo y población en {depto}</h1>
    <p>Dónde están los {n_puntos} compromisos abiertos registrados a junio de 2026 y cómo cambió la población de
       {depto} entre 2000 y 2020. Usa los botones + y − o doble clic para acercar los mapas.</p>
  </header>

  <div class="cifras">
    <div class="cifra"><div class="valor">{n_puntos}</div><div class="rotulo">compromisos abiertos en el Perú</div></div>
    <div class="cifra"><div class="valor">{n_deptos}</div><div class="rotulo">departamentos con al menos un compromiso</div></div>
    <div class="cifra"><div class="valor">{pob_2020}</div><div class="rotulo">habitantes estimados en {depto}, 2020</div></div>
    <div class="cifra"><div class="valor sube">{cambio}</div><div class="rotulo">cambio de población en {depto}, 2000–2020</div></div>
  </div>

  <section>
    <h2>1. Compromisos, uno por punto</h2>
    <p class="nota">Los puntos cercanos se agrupan; haz clic en un grupo para separarlo y en un punto para ver el caso,
       la región y el tipo de compromiso.</p>
    {mapa1}
  </section>

  <section>
    <h2>2. Dónde se concentran</h2>
    <p class="nota">Mapa de calor de los mismos {n_puntos} puntos: más intenso donde hay más compromisos juntos.</p>
    {mapa2}
  </section>

  <section>
    <h2>3. Compromisos por departamento</h2>
    <p class="nota">Pasa el cursor sobre un departamento para ver su número de compromisos. Clases por cortes naturales.</p>
    {mapa3}
    <div class="leyendas">{leyenda3}</div>
  </section>

  <section>
    <h2>4. {depto}: población 2020 y cambio 2000–2020</h2>
    <p class="nota">Arriba a la derecha prendes y apagas las capas. La grilla muestra personas por píxel de ~1 km²; la capa
       de distritos (apagada al inicio) muestra el cambio de población y, al pasar el cursor, sus cifras.
       {bajan} de {n_distritos} distritos perdieron población.</p>
    {mapa4}
    <div class="leyendas">{leyenda4a}{leyenda4b}</div>
  </section>

  <footer>
    <strong>Fuentes</strong>
    <ul>
      <li>Compromisos: Plataforma Nacional de Datos Abiertos,
          <a href="https://www.datosabiertos.gob.pe/">datosabiertos.gob.pe</a>,
          «Compromisos Abiertos en Espacios de Diálogo», junio de 2026. Se corrigieron coordenadas con errores
          (29 con caracteres sobrantes, 13 sin signo negativo y 4 ubicadas en otra región).</li>
      <li>Límites departamentales y distritales: <a href="https://gadm.org/">GADM 4.1</a>.</li>
      <li>Población: <a href="https://www.worldpop.org/">WorldPop</a>, Global 2000–2020, 1 km, sin restricción y sin
          ajuste a la ONU. Son estimaciones de un modelo y no coinciden con los censos del INEI.</li>
      <li>Mapa de fondo: © colaboradores de <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>.</li>
    </ul>
  </footer>
</div>
</body>
</html>
"""


def main() -> int:
    puntos = cargar_puntos()
    deptos = compromisos_por_departamento()
    mapa3, leyenda3 = mapa_coropleta(deptos)
    mapa4, resumen = mapa_region()

    pagina = PLANTILLA.format(
        depto=DEPARTAMENTO,
        n_puntos=len(puntos),
        n_deptos=int(deptos["compromisos"].notna().sum()),
        pob_2020=f"{resumen['pob_2020'] / 1e6:.2f} M".replace(".", ","),
        cambio=f"{resumen['cambio']:+.0f} %",
        bajan=resumen["bajan"],
        n_distritos=resumen["distritos"],
        mapa1=incrustar(mapa_puntos(puntos), "Mapa de puntos de compromisos"),
        mapa2=incrustar(mapa_calor(puntos), "Mapa de calor de compromisos"),
        mapa3=incrustar(mapa3, "Coropleta de compromisos por departamento"),
        leyenda3=leyenda_html(leyenda3, "Compromisos"),
        mapa4=incrustar(mapa4, f"Población y cambio por distrito en {DEPARTAMENTO}"),
        leyenda4a=leyenda_html(list(zip([GRILLA_COLORES[0] + "40"] + GRILLA_COLORES[1:], GRILLA_ETIQUETAS)),
                               "Personas por píxel (2020)"),
        leyenda4b=leyenda_html(list(zip(CAMBIO_COLORES, CAMBIO_ETIQUETAS)), "Cambio 2000–2020 por distrito"),
    )
    SALIDA.write_text(pagina, encoding="utf-8")
    print(f"Tablero: {SALIDA.relative_to(RAIZ)} ({SALIDA.stat().st_size / 1024:,.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
