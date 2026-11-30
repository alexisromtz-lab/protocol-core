"""cadena.py — la puerta: componer una cadena de recibos desde la linea de comandos.

QUE HACE. Lee N recibos de composicion (`recibo-de-composicion/1` o `/2`), los
pliega de izquierda a derecha con `composicion.componer` y publica **un** recibo
de extremo a extremo con su veredicto, su traza y sus limites. Con `--json`
escribe ademas ese recibo en disco, en la forma canonica que un tercero puede
volver a leer con `composicion.desde_dict`.

POR QUE EXISTE. `componer` era un algebra sin puerta: el anillo 4 estaba medido
y probado, y para ejercitarlo habia que escribir Python. Un certificado que solo
se puede emitir desde un interprete no se entrega a un comprador; se le entrega
la receta y la corre el. Este acto es la receta: la misma funcion, sin estado,
sin red, sin dependencias, con un codigo de salida que un CI puede leer.

LO QUE ESTE ACTO NO HACE (lista cerrada). No verifica los recibos que compone:
`desde_dict` revalida filas y recalcula digests, que es lo que un recibo puede
probar de si mismo, pero **no** coteja firmas, ni reglas, ni el arbol — eso es
`examples/verificar_recibo_externo.py`, que a proposito no importa este paquete.
No autentica quien emitio los eslabones. No decide si el nodo intermedio hizo
bien su trabajo. Componer responde una sola pregunta: *lo que salio de A es lo
que se leyo en C, salvo lo que el recibo declara opaco*. Las lineas `limite`
viajan en cada corrida para que nadie lea mas de lo que dice.
"""

from __future__ import annotations

import hashlib as _hashlib
import json as _json
import sys as _sys
from typing import List, Optional, Sequence, Tuple

from .composicion import Recibo, VeredictoDeComposicion, a_dict, componer, desde_dict
from .types import ContratoViolado

#: Los limites del compuesto, en el dialecto de `verificar_recibo_externo`. No se
#: reescriben aqui por gusto: un comprador que lea los dos actos tiene que leer la
#: misma frase, o creera que son dos limites distintos.
LIMITES = (
    "limite | compone continuidad de bytes entre tramos; no que el nodo intermedio hiciera su trabajo",
    "limite | no coteja firmas ni reglas: componer no autentica quien emitio los eslabones",
)

USO = (
    "uso: protocol-componer --recibo RUTA [--recibo RUTA ...] [--json RUTA]\n"
    "     python3 -B -m protocol.cadena --recibo RUTA --recibo RUTA"
)


def _texto(fallo: Exception) -> str:
    """Un fallo con sus campos: el nombre del campo es lo que lo vuelve citable."""

    campos = getattr(fallo, "campos", None) or {}
    detalle = " ".join("%s=%s" % (clave, campos[clave]) for clave in sorted(campos))
    mensaje = getattr(fallo, "mensaje", "") or str(fallo)
    return "%s · %s" % (mensaje, detalle) if detalle else mensaje


def leer(ruta: str) -> Recibo:
    """Un recibo de disco, revalidado. Un archivo ilegible no es un recibo vacio."""

    with open(ruta, "r", encoding="utf-8") as flujo:
        crudo = flujo.read()
    try:
        datos = _json.loads(crudo)
    except ValueError as fallo:
        raise ContratoViolado("el recibo no es JSON", ruta=ruta, motivo=str(fallo)) from None
    try:
        return desde_dict(datos)
    except ContratoViolado as fallo:
        raise ContratoViolado("el recibo no se puede leer", ruta=ruta, motivo=fallo.mensaje) from None


def plegar(recibos: Sequence[Recibo]) -> Recibo:
    """El monoide aplicado a una lista.

    `componer` es asociativa (P-81), asi que el resultado no depende de como se
    agrupe y se puede plegar sin parentesis. Un solo recibo se devuelve tal cual:
    el neutro del plegado es el recibo, no un compuesto vacio.
    """

    compuesto = recibos[0]
    for siguiente in recibos[1:]:
        compuesto = componer(compuesto, siguiente)
    return compuesto


def codigo(recibo: Recibo) -> int:
    """La escalera de siempre: `0` sostiene · `1` no sostiene · `3` no se pudo medir.

    `frontera_rota` gasta el `1` y no el `3`: dos tramos que no hablan del mismo
    objeto **se midieron** y discreparon; llamarlo no medido esconderia el
    hallazgo. `no_medida` —la pagina que falta en el empalme— si es un `3`.
    """

    if recibo.frontera is not None:
        return 1
    if recibo.sostiene:
        return 0
    if recibo.veredicto is VeredictoDeComposicion.NO_MEDIDA:
        return 3
    return 1


def publicar(recibo: Recibo) -> List[str]:
    """El recibo rodeado de sus limites, cerrado por su veredicto.

    `Recibo.lineas()` termina en `-> <veredicto>`; los limites entran **antes**
    de esa linea para que el cierre siga siendo el cierre y no un comentario
    colgado despues de la conclusion.
    """

    lineas = recibo.lineas()
    return lineas[:-1] + list(LIMITES) + lineas[-1:]


def escribir(ruta: str, recibo: Recibo) -> str:
    """La forma canonica: llaves ordenadas, sangria de dos, UTF-8 sin escapar."""

    texto = _json.dumps(a_dict(recibo), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    with open(ruta, "w", encoding="utf-8") as flujo:
        flujo.write(texto)
    return texto


def partir(argv: Sequence[str]) -> Tuple[List[str], Optional[str]]:
    """(recibos, ruta del JSON o None). Un argumento desconocido no se adivina."""

    recibos: List[str] = []
    salida: List[str] = []
    pendiente: Optional[str] = None
    for argumento in argv:
        if pendiente is not None:
            (recibos if pendiente == "--recibo" else salida).append(argumento)
            pendiente = None
            continue
        if argumento in ("--recibo", "--json"):
            pendiente = argumento
            continue
        raise ContratoViolado("argumento desconocido", argumento=argumento)
    if pendiente is not None:
        raise ContratoViolado("falta el valor de %s" % pendiente)
    if not recibos:
        raise ContratoViolado("no hay ningun recibo que componer")
    if len(salida) > 1:
        raise ContratoViolado("--json se declara una sola vez")
    return recibos, (salida[0] if salida else None)


def main(argv: Sequence[str]) -> int:
    try:
        rutas, destino = partir(argv)
    except ContratoViolado as fallo:
        print(USO, file=_sys.stderr)
        print("error | %s" % _texto(fallo), file=_sys.stderr)
        return 2

    try:
        recibos = [leer(ruta) for ruta in rutas]
    except (ContratoViolado, OSError) as fallo:
        print("error | %s" % _texto(fallo), file=_sys.stderr)
        return 2

    try:
        compuesto = plegar(recibos)
    except ContratoViolado as fallo:
        # Un tramo que no comparte nodo con el anterior no es un recibo peor: es una
        # cadena que no existe. Se publica como `1` (se midio y no sostiene) y no como
        # `2`: el archivo se pudo leer, lo que no cierra es el empalme.
        print("error | %s" % _texto(fallo), file=_sys.stderr)
        return 1

    # El orden de la salida no es estetico: `-> <veredicto>` es la linea que cierra el
    # dialecto, y todo lo que el acto anade por su cuenta —donde escribio, cuanto compuso—
    # va **antes**. Un lector que sepa leer un recibo lee el bloque entero y no encuentra
    # basura despues de la conclusion.
    if destino is not None:
        try:
            texto = escribir(destino, compuesto)
        except OSError as fallo:
            print("error | no se pudo escribir %s · %s" % (destino, fallo), file=_sys.stderr)
            return 2
        print(
            "salida | %s | %d bytes | sha256 %s"
            % (destino, len(texto.encode("utf-8")), _hashlib.sha256(texto.encode("utf-8")).hexdigest()[:12])
        )

    print("alcance | %d recibo(s) -> 1 | %d tramo(s)" % (len(recibos), len(compuesto.tramos)))
    for linea in publicar(compuesto):
        print(linea)
    return codigo(compuesto)


def cli() -> int:
    """El punto de entrada que declara `[project.scripts]`; sin argumentos propios."""

    return main(_sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main(_sys.argv[1:]))
