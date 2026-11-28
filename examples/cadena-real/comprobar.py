"""examples/cadena-real/comprobar.py — ata una pagina a un arbol real.

Uso:

    python3 -B examples/cadena-real/comprobar.py --arbol DIR --pagina v2.32.0.txt
    python3 -B examples/cadena-real/comprobar.py --arbol DIR --reemitir

QUE PROBLEMA CONTESTA. Un recibo firmado prueba que una pagina no cambio desde
que se firmo. No prueba que esa pagina sea la de `psf/requests` en la etiqueta
`v2.32.0`: eso solo lo puede contestar quien tenga el arbol delante. Este
script es ese acto, y es el unico del paquete que mira bytes de tercero.

QUE NO HACE. No verifica recibos ni firmas: eso es
`examples/verificar_recibo_externo.py`, que no sabe nada de arboles. Los dos
instrumentos son ortogonales a proposito —uno contesta «la pagina es la que se
firmo», el otro «la pagina es la que el arbol tiene»— y la cadena de custodia
solo cierra cuando corren los dos, en ese orden o en el otro.

EL UNIVERSO ES EL DE LA REGLA, NO EL DE LA PAGINA. La regla de cada tramo
declara que el universo es *todo* `.py` bajo `src/requests/`, y este script lo
enumera por su cuenta en vez de creerle la lista a la pagina. De ahi salen
cuatro clases de fallo, y las cuatro son RC 1:

    falta   | la pagina declara una ruta que el arbol no tiene
    sobra   | el arbol tiene un `.py` que la pagina no declara
    fuera   | la pagina declara una ruta que no cae en el universo
    diverge | la ruta esta en los dos lados y los bytes no coinciden

`sobra` es el que importa hacia afuera: es la exclusion silenciosa —recortar el
denominador sin decirlo— y por eso no se puede cometer con la pagina sola.

CON `--reemitir` NO COMPARA: imprime la pagina que el arbol produce, por la
salida estandar, para que el tercero haga `... --reemitir | diff - v2.32.0.txt`
y vea con sus ojos que la receta es la que dice ser. En ese modo no escribe
ningun archivo y no necesita la pagina: basta el arbol.

RC:   0 la pagina y el arbol coinciden en las cuatro clases (o `--reemitir`
      imprimio la pagina) · 1 una divergencia · 2 uso, pagina mal formada o
      arbol sin el universo.
"""

from __future__ import annotations

import hashlib as _hashlib
import os as _os
import sys as _sys
from typing import Dict, List, Optional, Tuple

ANCHURA = 64
UNIVERSO = ("src", "requests")

USO = (
    "uso: comprobar.py --arbol DIR --pagina v2.32.0.txt\n"
    "     comprobar.py --arbol DIR --reemitir"
)


def _uso(motivo: Optional[str] = None) -> int:
    if motivo:
        print("entrada-invalida | %s" % motivo, file=_sys.stderr)
    print(USO, file=_sys.stderr)
    return 2


def _opcion(argv: List[str], nombre: str) -> Optional[str]:
    if nombre not in argv:
        return None
    posicion = argv.index(nombre)
    if posicion + 1 >= len(argv):
        return None
    return argv[posicion + 1]


def _fila_admisible(ruta: str) -> bool:
    """El manifiesto sellado no lleva rutas absolutas ni escapes hacia arriba."""

    if ruta.startswith("/") or "\\" in ruta:
        return False
    partes = ruta.split("/")
    return not any(parte in ("", ".", "..") for parte in partes)


def _leer_pagina(texto: str) -> Tuple[Dict[str, str], List[str]]:
    """Devuelve (filas, defectos). Una fila repetida es un defecto, no una suma."""

    filas: Dict[str, str] = {}
    defectos: List[str] = []
    for numero, linea in enumerate(texto.splitlines(), start=1):
        limpia = linea.strip()
        if limpia == "" or limpia.startswith("#"):
            continue
        if len(limpia) < ANCHURA + 2:
            defectos.append("linea %d: mas corta que %d + 2" % (numero, ANCHURA))
            continue
        digest = limpia[:ANCHURA]
        separador = limpia[ANCHURA : ANCHURA + 2]
        ruta = limpia[ANCHURA + 2 :]
        if separador[0] != " ":
            defectos.append("linea %d: el digest no va seguido de espacio" % numero)
            continue
        if any(caracter not in "0123456789abcdef" for caracter in digest):
            defectos.append("linea %d: el digest no es 64 hexadecimales en minusculas" % numero)
            continue
        if not _fila_admisible(ruta):
            defectos.append("linea %d: ruta no admisible %r" % (numero, ruta))
            continue
        if ruta in filas:
            defectos.append("linea %d: ruta repetida %s" % (numero, ruta))
            continue
        filas[ruta] = digest
    if not filas and not defectos:
        defectos.append("la pagina no declara ninguna fila")
    return filas, defectos


def _universo(arbol: str) -> List[str]:
    raiz = _os.path.join(arbol, *UNIVERSO)
    rutas: List[str] = []
    for directorio, _, ficheros in _os.walk(raiz):
        for fichero in ficheros:
            if not fichero.endswith(".py"):
                continue
            completo = _os.path.join(directorio, fichero)
            relativa = _os.path.relpath(completo, arbol).replace(_os.sep, "/")
            rutas.append(relativa)
    return sorted(rutas)


def _digest(ruta: str) -> str:
    with open(ruta, "rb") as flujo:
        return _hashlib.sha256(flujo.read()).hexdigest()


def main(argv: List[str]) -> int:
    arbol = _opcion(argv, "--arbol")
    pagina = _opcion(argv, "--pagina")
    reemitir = "--reemitir" in argv
    if not arbol:
        return _uso("falta --arbol")
    if not reemitir and not pagina:
        return _uso("falta --pagina: sin pagina no hay nada que comparar")
    if not _os.path.isdir(arbol):
        return _uso("el arbol no es un directorio: %s" % arbol)

    universo = _universo(arbol)
    if not universo:
        return _uso("el arbol no tiene ningun .py bajo %s/" % "/".join(UNIVERSO))

    if reemitir:
        # No compara: imprime la pagina que el arbol produce, y no escribe nada. La
        # pagina recibida, si viene, no se lee porque no hay contra que medirla.
        for ruta in universo:
            print("%s  %s" % (_digest(_os.path.join(arbol, ruta)), ruta))
        return 0

    if not _os.path.isfile(pagina):
        return _uso("la pagina no es un archivo: %s" % pagina)
    with open(pagina, "r", encoding="utf-8", errors="surrogateescape") as flujo:
        texto = flujo.read()
    filas, defectos = _leer_pagina(texto)
    if defectos:
        for defecto in defectos:
            print("pagina | invalida | %s" % defecto)
        return 2

    sobran = [ruta for ruta in universo if ruta not in filas]
    declaradas_fuera = [ruta for ruta in filas if ruta not in set(universo)]
    fuera = [ruta for ruta in declaradas_fuera if _os.path.isfile(_os.path.join(arbol, ruta))]
    ausentes = [ruta for ruta in declaradas_fuera if ruta not in set(fuera)]
    divergen = []
    for ruta in universo:
        if ruta not in filas:
            continue
        leido = _digest(_os.path.join(arbol, ruta))
        if leido != filas[ruta]:
            divergen.append((ruta, filas[ruta], leido))

    print("pagina | %d filas | sha256 %s" % (len(filas), _hashlib.sha256(
        texto.encode("utf-8", "surrogateescape")).hexdigest()[:16]))
    print("arbol | %d archivos | %s/**/*.py" % (len(universo), "/".join(UNIVERSO)))
    for ruta, esperado, leido in divergen:
        print("diverge | %s | %s | %s" % (ruta, esperado[:16], leido[:16]))
    for ruta in ausentes:
        print("falta | %s" % ruta)
    for ruta in fuera:
        print("fuera | %s" % ruta)
    for ruta in sobran:
        print("sobra | %s" % ruta)

    coinciden = len(universo) - len(sobran) - len(divergen)
    total = len(universo)
    if divergen or ausentes or fuera or sobran:
        print("comprobar | no coincide | %d/%d digests | %d faltan | %d sobran | %d fuera"
              % (coinciden, total, len(ausentes), len(sobran), len(fuera)))
        print("-> no cierra")
        return 1
    print("comprobar | coincide | %d/%d digests | 0 faltan | 0 sobran | 0 fuera"
          % (coinciden, total))
    print("-> cierra")
    return 0


if __name__ == "__main__":
    _sys.exit(main(_sys.argv[1:]))
