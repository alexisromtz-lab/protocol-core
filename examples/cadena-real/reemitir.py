"""examples/cadena-real/reemitir.py — la receta de la cadena real, ejecutable.

Uso:

    python3 -B examples/cadena-real/reemitir.py [--destino DIR]

QUE HACE. Emite los dos eslabones —`R1.json`, `R1.firma`, `R1.pub`, `R2.json`,
`R2.firma`, `R2.pub`— sobre las tres paginas de `psf/requests` que viajan en
esta carpeta (`v2.32.0.txt`, `v2.32.1.txt`, `v2.32.2.txt`) y las dos reglas que
declaran el universo de cada salto. Cada eslabon se emite y se firma en un acto
propio. Y emite un tercer acto, `rotacion-v2.32.1.json`: la clave del primer
eslabon declara el relevo a la del segundo, atado al nodo y a la pagina que los
dos comparten.

POR QUE HAY RELEVO QUE DECLARAR. Los dos eslabones ya demuestran que las paginas
encadenan, y `autoria |` cuenta que son dos claves. Nada de eso dice que la
segunda clave **relevara** a la primera: sin el certificado, una tercera clave
cualquiera puede anadir un eslabon y la cadena lo lee como continuacion. El
relevo lo firma la clave que se va, y solo vale para esta frontera.

POR QUE DOS SEMILLAS Y NO UNA. En `../cadena-asociativa/` los dos eslabones
firman con la misma semilla publica porque el objeto es la forma del acto. Aqui
son dos, y las dos son vectores de prueba del RFC 8032 §7.1: el eslabon 1 firma
con el vector 1 y el eslabon 2 con el vector 2, de modo que `R1.pub` y `R2.pub`
**no coinciden** y el comprador ve dos emisores distintos encadenados. Un recibo
firmado dos veces por la misma clave prueba continuidad de bytes; dos claves
distintas prueban lo que una auditoria recurrente necesita: que el segundo acto
no lo firmo quien firmo el primero.

POR QUE LAS PAGINAS VIAJAN Y EL ARBOL NO. Un clon de `psf/requests` no viaja en
un paquete: pesa y caduca. Viaja la pagina —18 filas, 1 629 B— y el tercero la
ata al arbol que el se baje con `comprobar.py`, que es el acto que convierte
«estos digests no cambiaron desde que se firmaron» en «estos digests son los de
la etiqueta v2.32.0». Sin ese segundo acto la cadena seria coherente y no
estaria atada a nada.

LO QUE ESTE SCRIPT NO HACE. No verifica lo que emite —eso es
`../verificar_recibo_externo.py --cadena`— y no toca la red: si las paginas que
viajan no son las del arbol real, lo dice `comprobar.py`, no esto.
"""

from __future__ import annotations

import os as _os
import subprocess as _subprocess
import sys as _sys
import tempfile as _tempfile
from typing import List, Tuple

AQUI = _os.path.dirname(_os.path.abspath(__file__))
RAIZ = _os.path.dirname(_os.path.dirname(AQUI))
CAPSULA = AQUI

#: Vectores de prueba de RFC 8032 §7.1. Publicos por definicion; no son claves.
_SEMILLAS = (
    "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
    "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
)

#: La fecha del relevo es un dato **declarado**, no un reloj: si se leyera del
#: sistema, reemitir dejaria de reproducir los mismos bytes manana.
_FECHA_ROTACION = "2026-11-28"

#: Los dos eslabones en el orden de la cadena: nombre, tramo, paginas, regla.
_ESLABONES = (
    ("R1", "v2.32.0=v2.32.1", ("v2.32.0.txt", "v2.32.1.txt"), "regla-v2.32.0-v2.32.1.txt"),
    ("R2", "v2.32.1=v2.32.2", ("v2.32.1.txt", "v2.32.2.txt"), "regla-v2.32.1-v2.32.2.txt"),
)


def _emitir(nombre: str, tramo: str, paginas: Tuple[str, str], regla: str,
            destino: str, semilla: str) -> int:
    orden = [
        _sys.executable, "-B", _os.path.join(RAIZ, "examples", "emitir_recibo.py"),
        "--tramo", tramo,
        "--paginas", "%s,%s" % (
            _os.path.join(CAPSULA, paginas[0]),
            _os.path.join(CAPSULA, paginas[1]),
        ),
        "--regla", _os.path.join(CAPSULA, regla),
        "--salida", _os.path.join(destino, nombre + ".json"),
        "--semilla", semilla,
        "--firma-salida", _os.path.join(destino, nombre + ".firma"),
        "--clave-salida", _os.path.join(destino, nombre + ".pub"),
    ]
    entorno = dict(_os.environ)
    entorno["PYTHONPATH"] = _os.path.join(RAIZ, "src")
    entorno["PYTHONDONTWRITEBYTECODE"] = "1"
    return _subprocess.run(orden, cwd=RAIZ, env=entorno, check=False).returncode


def _rotar(destino: str, semilla: str) -> int:
    orden = [
        _sys.executable, "-B", _os.path.join(RAIZ, "examples", "firmar_rotacion.py"),
        "--recibo", _os.path.join(destino, "R1.json"),
        "--desde", _os.path.join(destino, "R1.pub"),
        "--hacia", _os.path.join(destino, "R2.pub"),
        "--semilla", semilla,
        "--fecha", _FECHA_ROTACION,
        "--salida", _os.path.join(destino, "rotacion-v2.32.1.json"),
    ]
    entorno = dict(_os.environ)
    entorno["PYTHONPATH"] = _os.path.join(RAIZ, "src")
    entorno["PYTHONDONTWRITEBYTECODE"] = "1"
    return _subprocess.run(orden, cwd=RAIZ, env=entorno, check=False).returncode


def main(argv: List[str]) -> int:
    destino = AQUI
    if "--destino" in argv:
        posicion = argv.index("--destino")
        if posicion + 1 >= len(argv):
            print("uso: reemitir.py [--destino DIR]", file=_sys.stderr)
            return 2
        destino = _os.path.abspath(argv[posicion + 1])
    if not _os.path.isdir(destino):
        _os.makedirs(destino)

    descriptor, archivo = _tempfile.mkstemp(suffix=".hex")
    _os.close(descriptor)
    codigo = 0
    try:
        with open(archivo, "w", encoding="utf-8") as flujo:
            flujo.write(_SEMILLAS[0] + "\n")
        codigo = _emitir(_ESLABONES[0][0], _ESLABONES[0][1], _ESLABONES[0][2],
                         _ESLABONES[0][3], destino, archivo)
        print("eslabon | %s | %s | RC %d" % (_ESLABONES[0][0], _ESLABONES[0][1], codigo))
        if codigo != 0:
            return codigo
        with open(archivo, "w", encoding="utf-8") as flujo:
            flujo.write(_SEMILLAS[1] + "\n")
        codigo = _emitir(_ESLABONES[1][0], _ESLABONES[1][1], _ESLABONES[1][2],
                         _ESLABONES[1][3], destino, archivo)
        print("eslabon | %s | %s | RC %d" % (_ESLABONES[1][0], _ESLABONES[1][1], codigo))
        if codigo != 0:
            return codigo
        with open(archivo, "w", encoding="utf-8") as flujo:
            flujo.write(_SEMILLAS[0] + "\n")
        codigo = _rotar(destino, archivo)
        print("rotacion | R1 -> R2 | fecha %s | RC %d" % (_FECHA_ROTACION, codigo))
    finally:
        _os.unlink(archivo)
    return codigo


if __name__ == "__main__":
    _sys.exit(main(_sys.argv[1:]))
