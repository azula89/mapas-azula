"""Mapa coroplético: número de compromisos abiertos por departamento.

Cuenta los compromisos por la columna REGIÓN del CSV (no por la ubicación del
punto, así que los errores de coordenadas no afectan el conteo), los une a los
límites de GADM nivel 1 y guarda mapas/mapa2_coropleta.png a 200 ppp.
Los departamentos sin compromisos se pintan en gris.

Uso (desde la raíz del repositorio, con el entorno activado):
    python scripts/mapa2_coropleta.py
"""

import sys
import unicodedata
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import mapclassify
import matplotlib.pyplot as plt
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
CSV = RAIZ / "datos" / "Compromisos Abiertos en Espacios de Dialogo_Jun2026.csv"
REGIONES = RAIZ / "datos" / "gadm41_PER_1.json"
SALIDA = RAIZ / "mapas" / "mapa2_coropleta.png"

# GADM escribe algunos nombres sin espacios; así se muestran en el mapa.
NOMBRES = {
    "LaLibertad": "La Libertad",
    "MadredeDios": "Madre de Dios",
    "SanMartín": "San Martín",
    "LimaProvince": "Lima Metropolitana",
    "Ancash": "Áncash",
}


def normalizar(texto: str) -> str:
    """Mayúsculas, sin tildes ni espacios, para unir nombres de departamentos."""
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return texto.upper().replace(" ", "")


def clases(valores: pd.Series) -> tuple[list[int], list[str]]:
    """Cortes naturales (Fisher-Jenks, 5 clases) y sus etiquetas.

    Como son conteos enteros, cada clase empieza en el límite superior de la
    anterior + 1 (así los rangos no se superponen).
    """
    valores = valores.dropna()
    cortes = [int(c) for c in mapclassify.FisherJenks(valores, k=5).bins]
    inicios = [int(valores.min())] + [c + 1 for c in cortes[:-1]]
    etiquetas = [f"{a}" if a == b else f"{a} – {b}" for a, b in zip(inicios, cortes)]
    return cortes, etiquetas


def compromisos_por_departamento() -> gpd.GeoDataFrame:
    """Límites de GADM nivel 1 con el número de compromisos de cada departamento."""
    df = pd.read_csv(CSV, sep=";", encoding="latin-1", dtype=str)
    conteo = df["REGIÓN"].map(normalizar).value_counts().rename("compromisos")
    print(f"Compromisos en el CSV: {len(df)} en {len(conteo)} departamentos")

    deptos = gpd.read_file(REGIONES)[["NAME_1", "geometry"]]
    deptos["clave"] = deptos["NAME_1"].map(normalizar)
    deptos["nombre"] = deptos["NAME_1"].replace(NOMBRES)
    deptos = deptos.merge(conteo, left_on="clave", right_index=True, how="left")

    sin_par = sorted(set(conteo.index) - set(deptos["clave"]))
    if sin_par:
        print(f"ATENCIÓN: regiones del CSV que no se unieron a GADM: {sin_par}")
    print(f"Compromisos unidos al mapa: {int(deptos['compromisos'].sum())}")
    print(f"Departamentos con datos: {deptos['compromisos'].notna().sum()} | sin datos: {deptos['compromisos'].isna().sum()}")
    print(deptos.sort_values("compromisos", ascending=False)[["nombre", "compromisos"]].to_string(index=False))
    return deptos


def main() -> int:
    deptos = compromisos_por_departamento().to_crs(32718)  # UTM 18S: el Perú se ve sin deformarse
    cortes, etiquetas = clases(deptos["compromisos"])

    fig, ax = plt.subplots(figsize=(8, 10))
    deptos.plot(
        ax=ax,
        column="compromisos",
        cmap="YlOrRd",
        scheme="UserDefined",
        classification_kwds={"bins": list(cortes)},
        edgecolor="white",
        linewidth=0.6,
        legend=True,
        legend_kwds={"title": "Compromisos", "loc": "lower left", "frameon": False, "labels": etiquetas,
                     "fontsize": 9, "title_fontsize": 10},
        missing_kwds={"color": "#d9d9d9", "edgecolor": "white", "linewidth": 0.6, "label": "Sin compromisos"},
    )

    for _, f in deptos[deptos["compromisos"].notna()].iterrows():
        p = f.geometry.representative_point()
        oscuro = f["compromisos"] > cortes[-2]
        ax.annotate(f"{f['nombre']}\n{int(f['compromisos'])}", (p.x, p.y), ha="center", va="center", fontsize=6.5,
                    color="white" if oscuro else "#222222", fontweight="bold")

    ax.set_title("Compromisos abiertos en espacios de diálogo por departamento\nPerú, junio 2026",
                 fontsize=13, loc="left", fontweight="bold")
    fig.text(0.02, 0.02,
             "Fuente: Plataforma Nacional de Datos Abiertos (datosabiertos.gob.pe), "
             "«Compromisos Abiertos en Espacios de Diálogo», jun. 2026.\n"
             "Límites departamentales: GADM 4.1. Clases por cortes naturales (Fisher-Jenks).",
             fontsize=7, color="#555555", va="bottom")
    ax.set_axis_off()
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.07)

    SALIDA.parent.mkdir(exist_ok=True)
    fig.savefig(SALIDA, dpi=200, facecolor="white")
    plt.close(fig)
    print(f"Guardado en {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
