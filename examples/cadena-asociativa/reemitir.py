"""examples/cadena-asociativa/reemitir.py — la receta de la cadena, ejecutable.

Uso:

    python3 -B examples/cadena-asociativa/reemitir.py [--destino DIR]

QUE HACE. Emite los dos eslabones de la cadena —`R1.json`, `R1.firma`,
`R1.pub`, `R2.json`, `R2.firma`, `R2.pub`— sobre las **mismas** paginas y las
**mismas** reglas que usa la capsula de al lado (`../paquete-de-auditoria/`).
Cada eslabon se emite y se firma en un acto propio: dos emisiones, dos firmas.

POR QUE DOS ESLABONES Y NO UN RECIBO DE DOS TRAMOS. Un recibo de dos tramos
prueba que el sujeto conservo sus bytes entre A, B y C **en un solo acto**: la
frontera entre los tramos es interior y la firma es una. Una cadena prueba lo
otro: que dos actos separados —dos fechas, dos firmas, quiza dos emisores—
componen, y que el nodo donde se tocan es el mismo nombre y los mismos bytes.
Lo que un recibo unico no puede decir es si el segundo acto continuo al primero.

POR QUE LOS BYTES COINCIDEN CON LOS DEL RECIBO UNICO. Porque el eslabon no
recalcula nada que dependa de cuantos tramos lleve el recibo: `componer()` es
asociativa, y el tramo `A->B` de `R1` es **el mismo objeto** que el primer tramo
de `../paquete-de-auditoria/recibo.json`. `tests/test_cadena_asociativa.py`
compara los dos y falla si dejan de ser iguales: es la asociatividad medida, no
afirmada.

LA SEMILLA ES UN VECTOR PUBLICO, NO UN SECRETO. `_SEMILLA` es la semilla de
prueba de RFC 8032 §7.1, publicada en el propio RFC, y los dos eslabones firman
con ella porque el paquete demuestra la forma del acto, no custodia una clave.
En un acto real cada eslabon lo firma quien lo emite y el comprador recibe solo
la clave publica de cada uno.

LO QUE ESTE SCRIPT NO HACE. No verifica lo que emite: verificar es el acto del
comprador y corre en `examples/verificar_recibo_externo.py --cadena`, que no
importa nada de aqui. Si `emitir_recibo.py` devuelve un RC distinto de 0, la
receta publica ese RC y no sigue con el segundo eslabon.
"""

from __future__ import annotations

import os as _os
import subprocess as _subprocess
import sys as _sys
import tempfile as _tempfile

AQUI = _os.path.dirname(_os.path.abspath(__file__))
RAIZ = _os.path.dirname(_os.path.dirname(AQUI))
CAPSULA = _os.path.join(RAIZ, "examples", "paquete-de-auditoria")

#: Vector de prueba de RFC 8032 §7.1. Publico por definicion; no es una clave.
_SEMILLA = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"

#: Los dos eslabones, en el orden de la cadena: nombre, tramo, paginas, regla.
_ESLABONES = (
    ("R1", "A=B", ("entrega-A.txt", "entrega-B.txt"), "regla-A-B.txt"),
    ("R2", "B=C", ("entrega-B.txt", "entrega-C.txt"), "regla-B-C.txt"),
)


def _emitir(nombre: str, tramo: str, paginas: tuple, regla: str, destino: str, semilla: str) -> int:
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


def main(argv: list) -> int:
    destino = AQUI
    if "--destino" in argv:
        posicion = argv.index("--destino")
        if posicion + 1 >= len(argv):
            print("uso: reemitir.py [--destino DIR]", file=_sys.stderr)
            return 2
        destino = _os.path.abspath(argv[posicion + 1])
    if not _os.path.isdir(destino):
        _os.makedirs(destino)

    descriptor, semilla = _tempfile.mkstemp(suffix=".hex")
    _os.close(descriptor)
    codigo = 0
    try:
        with open(semilla, "w", encoding="utf-8") as flujo:
            flujo.write(_SEMILLA + "\n")
        for nombre, tramo, paginas, regla in _ESLABONES:
            codigo = _emitir(nombre, tramo, paginas, regla, destino, semilla)
            print("eslabon | %s | %s | RC %d" % (nombre, tramo, codigo))
            if codigo != 0:
                return codigo
    finally:
        _os.unlink(semilla)
    return codigo


if __name__ == "__main__":
    _sys.exit(main(_sys.argv[1:]))
