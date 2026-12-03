"""Mapa interactivo de los compromisos abiertos en espacios de diálogo.

Un punto por compromiso, con popup (caso, región y tipo de compromiso),
sobre OpenStreetMap. Resultado: mapas/mapa1_puntos.html

Uso (desde la raíz del repositorio, con el entorno activado):
    python scripts/mapa1_puntos.py

Limpieza de coordenadas que hace este script:
- Quita caracteres sobrantes en LONGITUD/LATITUD (p. ej. "?-14.8818" en filas de Puno).
- Si un punto cae fuera de Perú pero con la latitud en negativo cae dentro
  (p. ej. 3.48972 en filas de Loreto), corrige el signo.
- Los puntos que aun así no caigan en Perú se dejan fuera del mapa y se listan.
- Si un punto cae en una región distinta a la del CSV y el CSV nombra un
  distrito que existe en esa región y provincia, el punto se mueve al centro
  de ese distrito (p. ej. Asillo, Puno, que aparecía en Áncash).
"""

import html
import sys
import unicodedata
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
from folium.plugins import MarkerCluster

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
REGIONES = RAIZ / "datos" / "gadm41_PER_1.json"
DISTRITOS = RAIZ / "datos" / "gadm41_PER_3.json"
SALIDA = RAIZ / "mapas" / "mapa1_puntos.html"


def a_numero(serie: pd.Series) -> pd.Series:
    limpio = serie.astype(str).str.strip().str.replace(",", ".", regex=False)
    limpio = limpio.str.replace(r"[^0-9.\-]", "", regex=True)
    return pd.to_numeric(limpio, errors="coerce")


def normalizar(texto: str) -> str:
    """Mayúsculas, sin tildes ni espacios, para comparar nombres de regiones."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return texto.upper().replace(" ", "")


def cargar_puntos() -> gpd.GeoDataFrame:
    """Lee el CSV, corrige las coordenadas y devuelve un punto por compromiso."""
    df = pd.read_csv(CSV, sep=";", encoding="latin-1", dtype=str)
    print(f"Filas en el CSV: {len(df)}")

    df["lon"] = a_numero(df["LONGITUD"])
    df["lat"] = a_numero(df["LATITUD"])
    raras = df["LONGITUD"].str.contains(r"[^0-9.,\-\s]") | df["LATITUD"].str.contains(r"[^0-9.,\-\s]")
    print(f"Filas con caracteres sobrantes en las coordenadas (corregidas): {int(raras.sum())}")

    peru = gpd.read_file(REGIONES)[["NAME_1", "geometry"]]
    contorno = peru.union_all()

    def en_peru(lon, lat):
        return gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=4326).within(contorno).to_numpy()

    validas = df["lon"].notna() & df["lat"].notna()
    dentro = pd.Series(False, index=df.index)
    dentro[validas] = en_peru(df.loc[validas, "lon"], df.loc[validas, "lat"])

    # Latitud positiva que con signo negativo cae en Perú: falta el signo.
    candidatas = validas & ~dentro & (df["lat"] > 0)
    if candidatas.any():
        ok = en_peru(df.loc[candidatas, "lon"], -df.loc[candidatas, "lat"])
        idx = df.index[candidatas][ok]
        df.loc[idx, "lat"] = -df.loc[idx, "lat"]
        dentro[idx] = True
        print(f"Latitudes con signo corregido: {len(idx)}")

    fuera = df[~dentro]
    if len(fuera):
        print(f"Filas sin coordenadas válidas en Perú (no van al mapa): {len(fuera)}")
        print(fuera[["ID", "REGIÓN", "LONGITUD", "LATITUD"]].to_string(index=False))

    puntos = gpd.GeoDataFrame(df[dentro], geometry=gpd.points_from_xy(df.loc[dentro, "lon"], df.loc[dentro, "lat"]), crs=4326)

    # Control: ¿el punto cae en la región que dice el CSV?
    # Si no, y el CSV nombra un distrito que existe en esa región y provincia,
    # se mueve el punto al centro de ese distrito (según GADM nivel 3).
    cruce = gpd.sjoin(puntos, peru, how="left", predicate="within")
    distinta = cruce["REGIÓN"].map(normalizar) != cruce["NAME_1"].map(normalizar)
    distritos = gpd.read_file(DISTRITOS)[["NAME_1", "NAME_2", "NAME_3", "geometry"]]
    distritos["clave"] = distritos["NAME_1"].map(normalizar) + "|" + distritos["NAME_2"].map(normalizar) + "|" + distritos["NAME_3"].map(normalizar)
    centros = dict(zip(distritos["clave"], distritos.geometry.representative_point()))

    movidos = []
    for i in cruce.index[distinta]:
        f = puntos.loc[i]
        clave = f"{normalizar(f['REGIÓN'])}|{normalizar(f['PROVINCIA'])}|{normalizar(f['DISTRITO(S)'])}"
        if clave in centros:
            c = centros[clave]
            movidos.append((f["ID"], f["REGIÓN"], f["DISTRITO(S)"], cruce.at[i, "NAME_1"], f["lon"], f["lat"], round(c.x, 4), round(c.y, 4)))
            puntos.loc[i, ["lon", "lat"]] = [c.x, c.y]
            distinta[i] = False
    if movidos:
        print(f"Puntos movidos al centro de su distrito: {len(movidos)}")
        print(pd.DataFrame(movidos, columns=["ID", "REGIÓN", "DISTRITO", "caía en", "lon antes", "lat antes", "lon nueva", "lat nueva"]).to_string(index=False))
        puntos = puntos.set_geometry(gpd.points_from_xy(puntos["lon"], puntos["lat"]), crs=4326)
    if distinta.any():
        print(f"Aviso: {int(distinta.sum())} puntos siguen en una región distinta a la del CSV (sin distrito único para corregir):")
        print(cruce.loc[distinta, ["ID", "REGIÓN", "PROVINCIA", "DISTRITO(S)", "NAME_1"]].to_string(index=False))
    return puntos


def mapa_puntos(puntos: gpd.GeoDataFrame) -> folium.Map:
    """Mapa folium con un marcador por compromiso, agrupados en clusters."""
    mapa = folium.Map(location=[-9.2, -75.0], zoom_start=5, tiles="OpenStreetMap")
    grupo = MarkerCluster(name="Compromisos").add_to(mapa)
    for _, f in puntos.iterrows():
        contenido = (
            f"<b>Caso:</b> {html.escape(str(f['NOMBRE DEL CASO']))}<br>"
            f"<b>Región:</b> {html.escape(str(f['REGIÓN']))}<br>"
            f"<b>Tipo de compromiso:</b> {html.escape(str(f['TIPO DE COMPROMISO']))}"
        )
        folium.Marker(
            location=[f["lat"], f["lon"]],
            popup=folium.Popup(contenido, max_width=350),
            tooltip=f"Compromiso {f['ID']}",
        ).add_to(grupo)

    mapa.fit_bounds([[puntos["lat"].min(), puntos["lon"].min()], [puntos["lat"].max(), puntos["lon"].max()]])
    return mapa


def main() -> int:
    puntos = cargar_puntos()
    mapa = mapa_puntos(puntos)
    SALIDA.parent.mkdir(exist_ok=True)
    mapa.save(SALIDA)
    print(f"Puntos en el mapa: {len(puntos)}")
    print(f"Ubicaciones distintas: {puntos[['lon', 'lat']].drop_duplicates().shape[0]}")
    print(f"Guardado en {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
