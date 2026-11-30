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
probar de si mismo, pero **no** coteja reglas ni el arbol — eso es
`examples/verificar_recibo_externo.py`, que a proposito no importa este paquete.
No decide si el nodo intermedio hizo bien su trabajo. Componer responde una sola
pregunta: *lo que salio de A es lo que se leyo en C, salvo lo que el recibo
declara opaco*. Las lineas `limite` viajan en cada corrida para que nadie lea mas
de lo que dice.

LA ATRIBUCION SE COTEJA, NO SE EMITE. Con `--firma` y `--clave` el acto verifica
la firma Ed25519 que su emisor puso al lado del compuesto: lo que no coteja gasta
el `1` —se midio y no sostiene— y un archivo de firma o de clave que no se puede
leer gasta el `2`. **Este acto no firma.** Firmar exige la semilla privada, y una
puerta que sabe firmar invita a dejar la semilla en el CI del comprador; el acto
del emisor es `examples/firmar_recibo.py`, que corre donde vive la llave. Sin
`--firma` la salida dice `atribucion | ausente`: el recibo no finge autor. Con
`--exigir-firma` esa ausencia gasta el `1`, porque una atribucion que se pidio y
no llego es una afirmacion que no sostiene, no un archivo ilegible.
"""

from __future__ import annotations

import hashlib as _hashlib
import json as _json
import sys as _sys
from typing import List, Optional, Sequence, Tuple

from .composicion import Recibo, VeredictoDeComposicion, a_dict, componer, desde_dict
from .firma import verificar_recibo
from .types import ContratoViolado

#: Los limites del compuesto, en el dialecto de `verificar_recibo_externo`. No se
#: reescriben aqui por gusto: un comprador que lea los dos actos tiene que leer la
#: misma frase, o creera que son dos limites distintos.
LIMITES = (
    "limite | compone continuidad de bytes entre tramos; no que el nodo intermedio hiciera su trabajo",
    "limite | sin --firma y --clave no autentica quien emitio los eslabones; con ellas coteja la firma, no la verdad del emisor",
)

USO = (
    "uso: protocol-componer --recibo RUTA [--recibo RUTA ...] [--json RUTA]\n"
    "                       [--firma RUTA --clave RUTA | --exigir-firma]\n"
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


def _leer_hex(ruta: str, que: str, bytes_esperados: int) -> str:
    """Los bytes hex de un archivo de firma o de clave, con sus comentarios fuera.

    La forma se lee igual que en `examples/firmar_recibo.py` —lineas `#` fuera,
    espacios fuera— para que un archivo escrito por el emisor se lea aqui sin
    traduccion. Un archivo que no mide lo que su tipo mide es un `2`: no se puede
    leer, y no hay firma que valga sobre bytes que no son una firma.
    """

    try:
        with open(ruta, "r", encoding="utf-8") as flujo:
            crudo = "".join(linea.split("#", 1)[0] for linea in flujo.read().splitlines())
    except OSError as fallo:
        raise ContratoViolado("%s no se puede leer" % que, ruta=ruta, motivo=str(fallo)) from None
    limpio = "".join(crudo.split())
    if len(limpio) != 2 * bytes_esperados:
        raise ContratoViolado(
            "%s declara %d bytes hex y trae %d" % (que, bytes_esperados, len(limpio)),
            ruta=ruta,
        )
    try:
        bytes.fromhex(limpio)
    except ValueError:
        raise ContratoViolado("%s no es hex" % que, ruta=ruta) from None
    return limpio


def atribucion(
    recibo: Recibo,
    firma_ruta: Optional[str],
    clave_ruta: Optional[str],
    exigida: bool,
) -> Tuple[str, bool]:
    """(linea publicada, si la atribucion sostiene). El acto coteja; nunca firma.

    Tres estados y ninguno se disfraza de otro: `ausente` cuando no se pidio
    firma, `coteja` cuando la firma y la clave del emisor reconocen estos mismos
    bytes, y `no_coteja` cuando hay firma y no reconoce el compuesto. El `False`
    del ultimo caso sube el codigo de salida a `1` aunque la cadena este intacta:
    el comprador pidio autor, y lo que llego no es autor.
    """

    if firma_ruta is None and clave_ruta is None:
        if exigida:
            return (
                "atribucion | ausente · se exigio firma y este compuesto no trae ninguna",
                False,
            )
        return ("atribucion | ausente · sin --firma este compuesto acredita continuidad, no autor", True)

    if firma_ruta is None or clave_ruta is None:
        raise ContratoViolado(
            "la firma y la clave se pasan juntas o no se pasa ninguna",
            firma=firma_ruta is not None,
            clave=clave_ruta is not None,
        )

    firma_hex = _leer_hex(firma_ruta, "la firma", 64)
    clave_hex = _leer_hex(clave_ruta, "la clave", 32)
    try:
        sostiene = verificar_recibo(a_dict(recibo), firma_hex, clave_hex)
    except ContratoViolado as fallo:
        # El compuesto no se puede ni firmar: el canon lo rechaza antes de cotejar.
        raise ContratoViolado(
            "la firma no se puede cotejar sobre este compuesto",
            motivo=fallo.mensaje,
        ) from None
    if sostiene:
        return ("atribucion | coteja · ed25519 %s" % clave_hex[:12], True)
    return (
        "atribucion | no_coteja · la clave %s no reconoce estos bytes" % clave_hex[:12],
        False,
    )


def publicar(recibo: Recibo, linea_atribucion: Optional[str] = None) -> List[str]:
    """El recibo rodeado de sus limites, cerrado por su veredicto.

    `Recibo.lineas()` termina en `-> <veredicto>`; la atribucion y los limites
    entran **antes** de esa linea para que el cierre siga siendo el cierre y no
    un comentario colgado despues de la conclusion.
    """

    lineas = recibo.lineas()
    cuerpo = lineas[:-1] + ([linea_atribucion] if linea_atribucion is not None else [])
    return cuerpo + list(LIMITES) + lineas[-1:]


def escribir(ruta: str, recibo: Recibo) -> str:
    """La forma canonica: llaves ordenadas, sangria de dos, UTF-8 sin escapar."""

    texto = _json.dumps(a_dict(recibo), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    with open(ruta, "w", encoding="utf-8") as flujo:
        flujo.write(texto)
    return texto


def partir(argv: Sequence[str]) -> Tuple[List[str], Optional[str], Optional[str], Optional[str], bool]:
    """(recibos, ruta del JSON, firma, clave, si la firma se exige).

    Un argumento desconocido no se adivina: se rechaza con `2`.
    """

    recibos: List[str] = []
    salida: List[str] = []
    exigida = False
    destinos: dict = {"--recibo": recibos, "--json": salida}
    pendiente: Optional[str] = None
    for argumento in argv:
        if pendiente is not None:
            destinos[pendiente].append(argumento)
            pendiente = None
            continue
        if argumento in destinos:
            pendiente = argumento
            continue
        if argumento == "--firma":
            if "--firma" in destinos:
                raise ContratoViolado("--firma se declara una sola vez")
            destinos["--firma"] = []
            pendiente = "--firma"
            continue
        if argumento == "--clave":
            if "--clave" in destinos:
                raise ContratoViolado("--clave se declara una sola vez")
            destinos["--clave"] = []
            pendiente = "--clave"
            continue
        if argumento == "--exigir-firma":
            exigida = True
            continue
        raise ContratoViolado("argumento desconocido", argumento=argumento)
    if pendiente is not None:
        raise ContratoViolado("falta el valor de %s" % pendiente)
    if not recibos:
        raise ContratoViolado("no hay ningun recibo que componer")
    if len(salida) > 1:
        raise ContratoViolado("--json se declara una sola vez")

    def _una(senal: str) -> Optional[str]:
        valores = destinos.get(senal) or []
        if len(valores) > 1:
            raise ContratoViolado("%s se declara una sola vez" % senal)
        return valores[0] if valores else None

    return recibos, _una("--json"), _una("--firma"), _una("--clave"), exigida


def main(argv: Sequence[str]) -> int:
    try:
        rutas, destino, firma_ruta, clave_ruta, exigida = partir(argv)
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

    try:
        linea_atribucion, atribucion_sostiene = atribucion(compuesto, firma_ruta, clave_ruta, exigida)
    except ContratoViolado as fallo:
        print("error | %s" % _texto(fallo), file=_sys.stderr)
        return 2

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
    for linea in publicar(compuesto, linea_atribucion):
        print(linea)

    # La cadena y la atribucion son dos afirmaciones: la peor de las dos manda, porque
    # un compuesto que no sostiene no se arregla con una firma impecable.
    if not atribucion_sostiene:
        return 1
    return codigo(compuesto)


def cli() -> int:
    """El punto de entrada que declara `[project.scripts]`; sin argumentos propios."""

    return main(_sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main(_sys.argv[1:]))
