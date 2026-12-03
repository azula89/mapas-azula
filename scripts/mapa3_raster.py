"""Población por distrito del departamento de Cusco con WorldPop 2000 y 2020.

Pasos:
1. Recorta los rasters de WorldPop (1 km, personas por píxel) al contorno de
   Cusco (GADM nivel 1) y los guarda en datos/recortes/.
2. Suma la población de los píxeles de cada distrito (GADM nivel 3) con
   rasterstats. Un píxel cuenta para el distrito donde cae su centro.
3. Calcula el cambio porcentual 2000-2020 y la densidad (hab/km²).
4. Guarda mapas/indicadores.csv y el mapa mapas/mapa3_raster.png (200 ppp).

Uso (desde la raíz del repositorio, con el entorno activado):
    python scripts/mapa3_raster.py
"""

import re
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from rasterio.mask import mask
from rasterstats import zonal_stats

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
RECORTES = DATOS / "recortes"
DEPARTAMENTO = "Cusco"
ANIOS = [2000, 2020]
TABLA = RAIZ / "mapas" / "indicadores.csv"
MAPA = RAIZ / "mapas" / "mapa3_raster.png"
CRS_AREA = 6933  # proyección de áreas iguales, para km²


def separar(nombre: str) -> str:
    """GADM junta palabras ('SanSalvador'); las separa ('San Salvador')."""
    return re.sub(r"(?<=[a-záéíóúñü])(?=[A-ZÁÉÍÓÚÑ])", " ", nombre)


def recortar(anio: int, contorno) -> Path:
    origen = DATOS / f"per_ppp_{anio}_1km_Aggregated.tif"
    destino = RECORTES / f"per_ppp_{anio}_1km_{DEPARTAMENTO.lower()}.tif"
    with rasterio.open(origen) as src:
        datos, transform = mask(src, [contorno], crop=True, nodata=src.nodata)
        perfil = src.profile | {"height": datos.shape[1], "width": datos.shape[2], "transform": transform,
                                "compress": "deflate"}
    RECORTES.mkdir(parents=True, exist_ok=True)
    with rasterio.open(destino, "w", **perfil) as dst:
        dst.write(datos)
    return destino


def main() -> int:
    depto = gpd.read_file(DATOS / "gadm41_PER_1.json")
    depto = depto[depto["NAME_1"] == DEPARTAMENTO]
    contorno = depto.geometry.iloc[0]

    distritos = gpd.read_file(DATOS / "gadm41_PER_3.json")
    distritos = distritos[distritos["NAME_1"] == DEPARTAMENTO].reset_index(drop=True)
    print(f"{DEPARTAMENTO}: {len(distritos)} distritos en {distritos['NAME_2'].nunique()} provincias (GADM 4.1)")

    tabla = pd.DataFrame({
        "gid_3": distritos["GID_3"],
        "departamento": DEPARTAMENTO,
        "provincia": distritos["NAME_2"].map(separar),
        "distrito": distritos["NAME_3"].map(separar),
        "area_km2": (distritos.to_crs(CRS_AREA).area / 1e6).round(1),
    })

    for anio in ANIOS:
        recorte = recortar(anio, contorno)
        with rasterio.open(recorte) as r:
            banda = r.read(1, masked=True)
            total = float(banda.sum())
        stats = zonal_stats(distritos, str(recorte), stats=["sum", "count"])
        tabla[f"pob_{anio}"] = [s["sum"] or 0.0 for s in stats]
        if anio == ANIOS[0]:
            tabla["pixeles"] = [s["count"] for s in stats]
        suma = tabla[f"pob_{anio}"].sum()
        print(f"{anio}: recorte {recorte.name} | población en el recorte {total:,.0f} | "
              f"suma de distritos {suma:,.0f} ({suma / total:.1%})")

    a, b = ANIOS
    tabla["cambio_pct"] = (tabla[f"pob_{b}"] - tabla[f"pob_{a}"]) / tabla[f"pob_{a}"] * 100
    tabla[f"densidad_{a}"] = tabla[f"pob_{a}"] / tabla["area_km2"]
    tabla[f"densidad_{b}"] = tabla[f"pob_{b}"] / tabla["area_km2"]

    sin_pixeles = tabla[tabla["pixeles"] == 0]
    if len(sin_pixeles):
        print(f"ATENCIÓN: {len(sin_pixeles)} distritos sin píxeles: {list(sin_pixeles['distrito'])}")

    salida = tabla.copy()
    for c in [f"pob_{a}", f"pob_{b}"]:
        salida[c] = salida[c].round(0).astype(int)
    for c in ["cambio_pct", f"densidad_{a}", f"densidad_{b}"]:
        salida[c] = salida[c].round(1)
    salida = salida.sort_values(["provincia", "distrito"])
    TABLA.parent.mkdir(exist_ok=True)
    salida.to_csv(TABLA, index=False, encoding="utf-8-sig")
    print(f"Tabla: {TABLA.relative_to(RAIZ)} ({len(salida)} filas)")
    print(f"Total {DEPARTAMENTO}: {tabla[f'pob_{a}'].sum():,.0f} ({a}) -> {tabla[f'pob_{b}'].sum():,.0f} ({b}), "
          f"{(tabla[f'pob_{b}'].sum() / tabla[f'pob_{a}'].sum() - 1) * 100:+.1f}%")
    print("Cambio % por distrito:", tabla["cambio_pct"].describe().round(1).to_dict())

    # Mapa: cambio porcentual por distrito, en clases fijas centradas en 0.
    mapa = distritos[["GID_3", "geometry"]].merge(tabla, left_on="GID_3", right_on="gid_3").to_crs(32719)
    cortes = [-np.inf, -10, 0, 10, 25, 50, 100, np.inf]
    etiquetas = ["Menos de -10 %", "-10 a 0 %", "0 a 10 %", "10 a 25 %", "25 a 50 %", "50 a 100 %", "Más de 100 %"]
    colores = ["#2166ac", "#92c5de", "#fddbc7", "#f4a582", "#d6604d", "#b2182b", "#67001f"]
    mapa["clase"] = pd.cut(mapa["cambio_pct"], cortes, labels=False, right=False)
    usadas = sorted(mapa["clase"].dropna().astype(int).unique())

    fig, ax = plt.subplots(figsize=(9, 9))
    cmap = ListedColormap(colores)
    mapa.plot(ax=ax, column="clase", cmap=cmap, norm=BoundaryNorm(np.arange(-0.5, len(colores)), cmap.N),
              edgecolor="white", linewidth=0.3)
    depto.to_crs(32719).boundary.plot(ax=ax, color="#333333", linewidth=0.8)
    mapa.dissolve("provincia").boundary.plot(ax=ax, color="#555555", linewidth=0.5)

    from matplotlib.patches import Patch
    leyenda = [Patch(facecolor=colores[i], edgecolor="none",
                     label=f"{etiquetas[i]} ({int((mapa['clase'] == i).sum())})") for i in usadas]
    ax.legend(handles=leyenda, title="Cambio de población\n2000–2020 (distritos)", loc="lower left",
              frameon=False, fontsize=8.5, title_fontsize=9.5)

    ax.set_title(f"Cambio de la población por distrito, {DEPARTAMENTO} 2000–2020",
                 fontsize=13, loc="left", fontweight="bold")
    fig.text(0.02, 0.02,
             "Fuente: WorldPop (2018), Global 2000–2020 1 km, población estimada por píxel (sin restricción, no ajustada a la ONU).\n"
             "Límites distritales y provinciales: GADM 4.1. La suma por distrito toma los píxeles cuyo centro cae en el distrito.",
             fontsize=7, color="#555555", va="bottom")
    ax.set_axis_off()
    fig.subplots_adjust(left=0.02, right=0.98, top=0.94, bottom=0.07)
    fig.savefig(MAPA, dpi=200, facecolor="white")
    plt.close(fig)
    print(f"Mapa: {MAPA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
