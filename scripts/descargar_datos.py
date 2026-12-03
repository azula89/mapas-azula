"""Descarga los datos del proyecto en la carpeta datos/ y descomprime los .zip.

Uso (desde la raíz del repositorio, con el entorno activado):
    python scripts/descargar_datos.py

Si un archivo ya existe en datos/, no se vuelve a descargar.
Al final muestra el tamaño de cada archivo y qué descargas fallaron.
"""

import sys
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"

URLS = [
    "https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif",
]

CABECERAS = {"User-Agent": "Mozilla/5.0 (descarga de datos para proyecto de mapas)"}
INTENTOS = 3


def tamano(bytes_: int) -> str:
    for unidad in ["B", "KB", "MB", "GB"]:
        if bytes_ < 1024 or unidad == "GB":
            return f"{bytes_:.1f} {unidad}" if unidad != "B" else f"{bytes_} B"
        bytes_ /= 1024


def descargar(url: str, destino: Path) -> None:
    """Descarga url en destino. Usa un archivo .part para no dejar archivos a medias."""
    temporal = destino.with_suffix(destino.suffix + ".part")
    ultimo_error = None
    for intento in range(1, INTENTOS + 1):
        try:
            with requests.get(url, headers=CABECERAS, stream=True, timeout=(15, 120)) as r:
                r.raise_for_status()
                tipo = r.headers.get("Content-Type", "")
                if "text/html" in tipo and not destino.suffix.lower() in (".html", ".htm"):
                    raise RuntimeError(f"el servidor devolvió una página HTML en lugar del archivo ({tipo})")
                total = int(r.headers.get("Content-Length", 0))
                bajado = 0
                with open(temporal, "wb") as f:
                    for trozo in r.iter_content(chunk_size=1024 * 256):
                        f.write(trozo)
                        bajado += len(trozo)
                        if total:
                            print(f"\r   {bajado / total:6.1%} de {tamano(total)}", end="", flush=True)
                print()
                if total and bajado != total:
                    raise RuntimeError(f"descarga incompleta ({bajado} de {total} bytes)")
            temporal.replace(destino)
            return
        except (requests.RequestException, RuntimeError) as e:
            ultimo_error = e
            print(f"\n   intento {intento}/{INTENTOS} falló: {e}")
            temporal.unlink(missing_ok=True)
    raise RuntimeError(ultimo_error)


def descomprimir(zip_path: Path, carpeta: Path) -> list[Path]:
    """Extrae el zip en carpeta, rechazando rutas que intenten salir de ella."""
    extraidos = []
    with zipfile.ZipFile(zip_path) as z:
        for miembro in z.infolist():
            ruta = (carpeta / miembro.filename).resolve()
            if not ruta.is_relative_to(carpeta.resolve()):
                raise RuntimeError(f"ruta no permitida dentro del zip: {miembro.filename}")
            z.extract(miembro, carpeta)
            if not miembro.is_dir():
                extraidos.append(ruta)
    return extraidos


def main() -> int:
    DATOS.mkdir(exist_ok=True)
    fallos = []
    archivos = []

    for url in URLS:
        nombre = unquote(Path(urlparse(url).path).name)
        destino = DATOS / nombre
        print(f"-> {nombre}")
        if destino.exists() and destino.stat().st_size > 0:
            print("   ya existe, no se descarga de nuevo")
        else:
            try:
                descargar(url, destino)
            except Exception as e:
                fallos.append((nombre, url, str(e)))
                continue
        archivos.append(destino)

        if destino.suffix.lower() == ".zip":
            try:
                for ext in descomprimir(destino, DATOS):
                    print(f"   descomprimido: {ext.name}")
                    archivos.append(ext)
            except (zipfile.BadZipFile, RuntimeError) as e:
                fallos.append((nombre, url, f"no se pudo descomprimir: {e}"))

    print("\n=== Archivos en datos/ ===")
    for a in archivos:
        print(f"{tamano(a.stat().st_size):>10}  {a.name}")

    if fallos:
        print("\n=== Fallaron ===")
        for nombre, url, error in fallos:
            print(f"- {nombre}\n  {url}\n  motivo: {error}")
        return 1
    print("\nTodo descargado correctamente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
