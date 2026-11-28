"""examples/paquete-de-auditoria/reemitir.py — la receta del paquete, ejecutable.

Uso:

    python3 -B examples/paquete-de-auditoria/reemitir.py [--destino DIR]

QUE HACE. Reconstruye el paquete entero desde lo que viaja en git —las tres
versiones del sujeto (`v1/`, `v2/`, `v3/`) y las dos reglas declaradas— y escribe
en DESTINO las seis piezas derivadas: las tres paginas `entrega-A|B|C.txt` y el
trio firmado `recibo.json`, `recibo.firma`, `recibo.pub`. DESTINO por defecto es
el directorio de este archivo.

POR QUE ES UNA RECETA Y NO UN EJEMPLO DE ADORNO. Un ejemplo que solo se mira
envejece: se cambia el serializador y el recibo commiteado sigue ahi, verde,
describiendo un arbol que ya no existe. Con la receta ejecutable,
`tests/test_paquete.py` la corre en un directorio temporal y compara los bytes
con los commiteados: la capsula no puede envejecer sin que un test lo nombre.

POR QUE LOS BYTES COINCIDEN. El recibo no lleva reloj —`t_utc` no esta entre sus
campos—, las filas van en el orden canonico y Ed25519 es determinista (RFC 8032
§5.1.6). Reemitir no produce «otro recibo equivalente»: produce el mismo
archivo, y por eso su `sha256` puede publicarse como identificador del acto.

LA SEMILLA ES UN VECTOR PUBLICO, NO UN SECRETO. `_SEMILLA` es la semilla de
prueba de RFC 8032 §7.1, publicada en el propio RFC: cualquiera puede firmar con
ella, y el paquete no pretende otra cosa que demostrar la forma del acto. En un
acto real la semilla no viaja con el paquete: vive donde vive la clave, y el
comprador solo recibe la clave **publica**.

LO QUE ESTE SCRIPT NO HACE. No verifica lo que emite: verificar es el acto del
comprador y corre en `examples/verificar_recibo_externo.py`, que no importa nada
de aqui. Y no decide si el paquete esta bien: si `emitir_recibo.py` devuelve un
RC distinto de 0, publica ese RC y no escribe nada mas.
"""

from __future__ import annotations

import hashlib as _hashlib
import os as _os
import subprocess as _subprocess
import sys as _sys
import tempfile as _tempfile

AQUI = _os.path.dirname(_os.path.abspath(__file__))
RAIZ = _os.path.dirname(_os.path.dirname(AQUI))

#: Vector de prueba de RFC 8032 §7.1. Publico por definicion; no es una clave.
_SEMILLA = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"

#: version del sujeto -> pagina que la describe. El orden es el de la cadena.
_PAGINAS = (("v1", "entrega-A.txt"), ("v2", "entrega-B.txt"), ("v3", "entrega-C.txt"))

#: Las dos superficies fuera de la entrega final, con el motivo que las declara.
_EXCLUSIONES = (
    ("--excluir-prefijo", "borradores/", "borradores sin publicar"),
    ("--excluir-ruta", "informe-interno.txt", "informe interno, no se entrega"),
)


def _rutas(version: str) -> list:
    """Las rutas del sujeto, relativas a su version y en el orden canonico."""

    base = _os.path.join(AQUI, version)
    encontradas = []
    for raiz, directorios, ficheros in _os.walk(base):
        directorios.sort()
        for fichero in ficheros:
            absoluta = _os.path.join(raiz, fichero)
            encontradas.append(_os.path.relpath(absoluta, base).replace(_os.sep, "/"))
    return sorted(encontradas)


def _pagina(version: str) -> bytes:
    """La pagina de la version: una fila `sha256  ruta` por archivo del sujeto."""

    base = _os.path.join(AQUI, version)
    lineas = []
    for relativa in _rutas(version):
        with open(_os.path.join(base, relativa), "rb") as flujo:
            digest = _hashlib.sha256(flujo.read()).hexdigest()
        lineas.append("%s  %s\n" % (digest, relativa))
    return "".join(lineas).encode("utf-8")


def _escribir(ruta: str, datos: bytes) -> None:
    with open(ruta, "wb") as flujo:
        flujo.write(datos)
    print(
        "pieza | %s | %d bytes | sha256 %s"
        % (_os.path.basename(ruta), len(datos), _hashlib.sha256(datos).hexdigest()[:12])
    )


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

    paginas = []
    for version, nombre in _PAGINAS:
        ruta = _os.path.join(destino, nombre)
        _escribir(ruta, _pagina(version))
        paginas.append(ruta)

    descriptor, semilla = _tempfile.mkstemp(suffix=".hex")
    _os.close(descriptor)
    try:
        with open(semilla, "w", encoding="utf-8") as flujo:
            flujo.write(_SEMILLA + "\n")
        orden = [
            _sys.executable, "-B", _os.path.join(RAIZ, "examples", "emitir_recibo.py"),
            "--tramo", "A=B", "--paginas", "%s,%s" % (paginas[0], paginas[1]),
            "--regla", _os.path.join(AQUI, "regla-A-B.txt"),
            "--tramo", "B=C", "--paginas", "%s,%s" % (paginas[1], paginas[2]),
            "--regla", _os.path.join(AQUI, "regla-B-C.txt"),
        ]
        for bandera, valor, motivo in _EXCLUSIONES:
            orden += [bandera, valor, "--motivo", motivo]
        orden += [
            "--salida", _os.path.join(destino, "recibo.json"),
            "--semilla", semilla,
            "--firma-salida", _os.path.join(destino, "recibo.firma"),
            "--clave-salida", _os.path.join(destino, "recibo.pub"),
        ]
        entorno = dict(_os.environ)
        entorno["PYTHONPATH"] = _os.path.join(RAIZ, "src")
        entorno["PYTHONDONTWRITEBYTECODE"] = "1"
        corrida = _subprocess.run(orden, cwd=RAIZ, env=entorno, check=False)
    finally:
        _os.unlink(semilla)
    return corrida.returncode


if __name__ == "__main__":
    _sys.exit(main(_sys.argv[1:]))
