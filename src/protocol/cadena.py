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

SE COTEJA SOBRE LOS BYTES QUE VIAJARON. `desde_dict` reconstruye el recibo de lo
que el algebra sabe componer, y esa reconstruccion **no** incluye `alcance`: la
declaracion de lo que no se entrego no vuelve. Cotejar sobre `a_dict(recibo)`
acusaria de falsificacion a un proveedor honesto cuyo recibo declaro exclusiones,
que es el falso rojo mas caro del catalogo. Por eso `leer_crudo` devuelve tres
cosas —el `Recibo`, el objeto JSON y los bytes— y la firma se coteja contra el
objeto que se firmo.

TRANSPORTAR NO ES RECOMPONER. `--compuesto` lee un recibo de extremo a extremo y
lo transporta **byte a byte**; replegarlo con `--recibo` lo degradaria. Con
`--capsula DIR` las piezas que un tercero necesita —verificador, compuesto,
firma, clave, una regla por tramo, LEEME y MANIFIESTO— se escriben de una vez, y
solo de un acto que sostiene: una capsula es un entregable, no un borrador. Que
ese sobre cierre bajo `env -i` no lo mide este acto, lo mide el comprador.
"""

from __future__ import annotations

import hashlib as _hashlib
import json as _json
import os as _os
import sys as _sys
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

from . import capsula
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
    "     protocol-componer --compuesto RUTA [--firma RUTA --clave RUTA]\n"
    "                       --regla RUTA [--regla RUTA ...] --capsula DIR\n"
    "                       [--forzar] [--verificador RUTA]\n"
    "     python3 -B -m protocol.cadena --recibo RUTA --recibo RUTA"
)


def _texto(fallo: Exception) -> str:
    """Un fallo con sus campos: el nombre del campo es lo que lo vuelve citable."""

    campos = getattr(fallo, "campos", None) or {}
    detalle = " ".join("%s=%s" % (clave, campos[clave]) for clave in sorted(campos))
    mensaje = getattr(fallo, "mensaje", "") or str(fallo)
    return "%s · %s" % (mensaje, detalle) if detalle else mensaje


def leer_crudo(ruta: str) -> Tuple[Recibo, Dict[str, object], bytes]:
    """Un recibo de disco en sus tres lecturas. Un archivo ilegible no es un recibo vacio.

    Los tres, porque el mismo recibo se mide de tres maneras y confundirlas acusa
    al proveedor equivocado: el `Recibo` es lo que el algebra sabe componer, el
    objeto JSON es lo que una firma cubre —y `a_dict` no lo reproduce: `alcance`
    no vuelve— y los bytes son lo que un comprador recibe y compara.
    """

    datos_bytes = capsula.leer_bytes(ruta, "el recibo")
    try:
        crudo = datos_bytes.decode("utf-8")
    except UnicodeDecodeError as fallo:
        raise ContratoViolado("el recibo no es UTF-8", ruta=ruta, motivo=str(fallo)) from None
    try:
        datos = _json.loads(crudo)
    except ValueError as fallo:
        raise ContratoViolado("el recibo no es JSON", ruta=ruta, motivo=str(fallo)) from None
    try:
        return desde_dict(datos), datos, datos_bytes
    except ContratoViolado as fallo:
        raise ContratoViolado("el recibo no se puede leer", ruta=ruta, motivo=fallo.mensaje) from None


def leer(ruta: str) -> Recibo:
    """Un recibo de disco, revalidado. La forma corta de `leer_crudo`."""

    return leer_crudo(ruta)[0]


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
    datos: Optional[Dict[str, object]] = None,
) -> Tuple[str, bool]:
    """(linea publicada, si la atribucion sostiene). El acto coteja; nunca firma.

    Tres estados y ninguno se disfraza de otro: `ausente` cuando no se pidio
    firma, `coteja` cuando la firma y la clave del emisor reconocen estos mismos
    bytes, y `no_coteja` cuando hay firma y no reconoce el compuesto. El `False`
    del ultimo caso sube el codigo de salida a `1` aunque la cadena este intacta:
    el comprador pidio autor, y lo que llego no es autor.

    `datos` es el objeto JSON tal como viajo. Se coteja contra el y no contra
    `a_dict(recibo)`: esa reconstruccion omite `alcance`, asi que un recibo `/2`
    que declara exclusiones no cotejaria nunca —y la puerta acusaria al firmante
    de un dano del lector—. Sin `datos` —el compuesto nacio en memoria— se
    coteja contra `a_dict`, que es entonces lo unico que hay.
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
        sostiene = verificar_recibo(datos if datos is not None else a_dict(recibo), firma_hex, clave_hex)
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


class Orden(NamedTuple):
    """La linea de comandos ya leida, con sus dos modos ya separados.

    `--recibo` **pliega**: N tramos entran y sale un compuesto. `--compuesto`
    **transporta**: un recibo de extremo a extremo entra y sale igual. No se
    mezclan, porque un acto que a la vez recompone y transporta tiene que elegir
    cual de los dos objetos firma, y elegir en silencio es como se pierde un
    `alcance`.
    """

    recibos: List[str]
    destino: Optional[str]
    firma: Optional[str]
    clave: Optional[str]
    exigida: bool
    compuesto: Optional[str]
    capsula: Optional[str]
    reglas: List[str]
    forzar: bool
    verificador: Optional[str]


#: Las senales que se declaran una sola vez. `--regla` y `--recibo` no estan:
#: su aridad es la de la cadena.
_UNICAS = ("--json", "--firma", "--clave", "--compuesto", "--capsula", "--verificador")


def partir(argv: Sequence[str]) -> Orden:
    """La orden, ya validada. Un argumento desconocido no se adivina: se rechaza con `2`."""

    listas: Dict[str, List[str]] = {"--recibo": [], "--regla": []}
    unicos: Dict[str, Optional[str]] = {}
    exigida = False
    forzar = False
    pendiente: Optional[str] = None
    for argumento in argv:
        if pendiente is not None:
            if pendiente in listas:
                listas[pendiente].append(argumento)
            else:
                unicos[pendiente] = argumento
            pendiente = None
            continue
        if argumento in listas:
            pendiente = argumento
            continue
        if argumento in _UNICAS:
            if argumento in unicos:
                raise ContratoViolado("%s se declara una sola vez" % argumento)
            unicos[argumento] = None
            pendiente = argumento
            continue
        if argumento == "--exigir-firma":
            exigida = True
            continue
        if argumento == "--forzar":
            forzar = True
            continue
        raise ContratoViolado("argumento desconocido", argumento=argumento)
    if pendiente is not None:
        raise ContratoViolado("falta el valor de %s" % pendiente)

    compuesto = unicos.get("--compuesto")
    capsula_ruta = unicos.get("--capsula")
    if not listas["--recibo"] and compuesto is None:
        raise ContratoViolado("no hay ningun recibo que componer")
    if listas["--recibo"] and compuesto is not None:
        raise ContratoViolado(
            "--recibo y --compuesto se excluyen: uno se pliega y el otro se transporta",
            recibos=len(listas["--recibo"]),
        )
    if capsula_ruta is not None and compuesto is None:
        raise ContratoViolado(
            "la capsula transporta un compuesto: declare --compuesto RUTA",
            remedio="replegar con --recibo reescribiria el articulo firmado",
        )
    if listas["--regla"] and capsula_ruta is None:
        raise ContratoViolado("--regla solo se declara para emitir una capsula")

    return Orden(
        recibos=listas["--recibo"],
        destino=unicos.get("--json"),
        firma=unicos.get("--firma"),
        clave=unicos.get("--clave"),
        exigida=exigida,
        compuesto=compuesto,
        capsula=capsula_ruta,
        reglas=listas["--regla"],
        forzar=forzar,
        verificador=unicos.get("--verificador"),
    )


def _avisar_alcance(pares: Sequence[Tuple[Recibo, Dict[str, object], bytes]], compuesto: Recibo) -> None:
    """El pliegue no conserva `alcance`: si una entrada lo declaraba, se nombra.

    `desde_dict` reconstruye el recibo de lo que el algebra sabe componer, y la
    declaracion de lo que no se entrego no viaja en ese objeto. Perderla en
    silencio deja un recibo que parece completo y ya no es el que se firmo. El
    aviso no lo arregla: dice donde esta, y nombra el camino que si lo conserva.
    """

    declaraban = sum(1 for _, datos, _ in pares if datos.get("alcance"))
    if declaraban and not a_dict(compuesto).get("alcance"):
        print(
            "aviso | alcance | %d recibo(s) de entrada declaran exclusiones que el pliegue no "
            "conserva; transporte el compuesto con --compuesto en vez de replegarlo" % declaraban,
            file=_sys.stderr,
        )


def _emitir_capsula(
    orden: "Orden", compuesto: Recibo, lineas: Sequence[str], compuesto_bytes: bytes
) -> List[str]:
    """Las piezas se leen y se calculan enteras antes de que se escriba una sola."""

    nombradas = capsula.nombres_de_reglas(compuesto.tramos)
    reglas = [
        (nombradas[indice], capsula.leer_bytes(ruta, "la regla %s" % nombradas[indice]))
        for indice, ruta in enumerate(orden.reglas)
    ]
    cuerpo = capsula.piezas(
        compuesto=compuesto_bytes,
        firma=capsula.leer_bytes(orden.firma, "la firma") if orden.firma is not None else None,
        clave=capsula.leer_bytes(orden.clave, "la clave") if orden.clave is not None else None,
        reglas=reglas,
        verificador_texto=capsula.leer_bytes(
            capsula.verificador(orden.verificador), "el verificador"
        ),
        lineas=lineas,
        interprete=_sys.executable,
    )
    return capsula.emitir(orden.capsula, cuerpo, forzar=orden.forzar)


def main(argv: Sequence[str]) -> int:
    try:
        orden = partir(argv)
    except ContratoViolado as fallo:
        print(USO, file=_sys.stderr)
        print("error | %s" % _texto(fallo), file=_sys.stderr)
        return 2

    datos: Optional[Dict[str, object]] = None
    compuesto_bytes: Optional[bytes] = None
    try:
        if orden.compuesto is not None:
            compuesto, datos, compuesto_bytes = leer_crudo(orden.compuesto)
            leidos = 1
        else:
            pares = [leer_crudo(ruta) for ruta in orden.recibos]
            leidos = len(pares)
            try:
                compuesto = plegar([par[0] for par in pares])
            except ContratoViolado as fallo:
                # Un tramo que no comparte nodo con el anterior no es un recibo peor: es una
                # cadena que no existe. Se publica como `1` (se midio y no sostiene) y no como
                # `2`: el archivo se pudo leer, lo que no cierra es el empalme.
                print("error | %s" % _texto(fallo), file=_sys.stderr)
                return 1
            _avisar_alcance(pares, compuesto)
    except (ContratoViolado, OSError) as fallo:
        print("error | %s" % _texto(fallo), file=_sys.stderr)
        return 2

    try:
        linea_atribucion, atribucion_sostiene = atribucion(
            compuesto, orden.firma, orden.clave, orden.exigida, datos
        )
    except ContratoViolado as fallo:
        print("error | %s" % _texto(fallo), file=_sys.stderr)
        return 2

    lineas = publicar(compuesto, linea_atribucion)
    codigo_de_la_cadena = codigo(compuesto)

    # La capsula es un entregable y solo se emite de un acto que sostiene. Se valida
    # antes de escribir nada —ni el `--json`— para que un sobre que no se va a emitir
    # no deje rastro del intento.
    if orden.capsula is not None:
        if codigo_de_la_cadena != 0 or not atribucion_sostiene:
            print(
                "error | capsula | no se emite: el acto no sostiene (codigo %d)"
                % (codigo_de_la_cadena or 1),
                file=_sys.stderr,
            )
            return codigo_de_la_cadena or 1
        esperadas = capsula.nombres_de_reglas(compuesto.tramos)
        if len(orden.reglas) != len(esperadas):
            print(
                "error | regla | REGLA_NO_APORTADA · %d tramo(s) y %d regla(s)"
                % (len(esperadas), len(orden.reglas)),
                file=_sys.stderr,
            )
            return 1

    # El orden de la salida no es estetico: `-> <veredicto>` es la linea que cierra el
    # dialecto, y todo lo que el acto anade por su cuenta —donde escribio, cuanto compuso—
    # va **antes**. Un lector que sepa leer un recibo lee el bloque entero y no encuentra
    # basura despues de la conclusion.
    if orden.destino is not None:
        try:
            if compuesto_bytes is not None:
                texto_bytes = compuesto_bytes
                with open(orden.destino, "wb") as flujo:
                    flujo.write(texto_bytes)
            else:
                texto_bytes = escribir(orden.destino, compuesto).encode("utf-8")
        except OSError as fallo:
            print("error | no se pudo escribir %s · %s" % (orden.destino, fallo), file=_sys.stderr)
            return 2
        print(
            "salida | %s | %d bytes | sha256 %s"
            % (orden.destino, len(texto_bytes), _hashlib.sha256(texto_bytes).hexdigest()[:12])
        )

    if orden.capsula is not None:
        if compuesto_bytes is None:  # `partir` lo garantiza: la capsula exige --compuesto
            raise ContratoViolado("la capsula necesita los bytes del compuesto")
        try:
            nombres = _emitir_capsula(orden, compuesto, lineas, compuesto_bytes)
        except (ContratoViolado, OSError) as fallo:
            print("error | capsula | %s" % _texto(fallo), file=_sys.stderr)
            return 2
        conteo = capsula.resumen(nombres)
        print(
            "capsula | %s | %d pieza(s) | %s"
            % (
                _os.path.abspath(orden.capsula),
                len(nombres),
                " · ".join("%s %d" % (clave, conteo[clave]) for clave in sorted(conteo)),
            )
        )

    print("alcance | %d recibo(s) -> 1 | %d tramo(s)" % (leidos, len(compuesto.tramos)))
    for linea in lineas:
        print(linea)

    # La cadena y la atribucion son dos afirmaciones: la peor de las dos manda, porque
    # un compuesto que no sostiene no se arregla con una firma impecable.
    if not atribucion_sostiene:
        return 1
    return codigo_de_la_cadena


def cli() -> int:
    """El punto de entrada que declara `[project.scripts]`; sin argumentos propios."""

    return main(_sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main(_sys.argv[1:]))
