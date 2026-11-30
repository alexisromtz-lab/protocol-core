"""capsula.py — el sobre: un compuesto firmado y lo que hace falta para cotejarlo.

QUE HACE. Escribe en un directorio las piezas que un tercero necesita para
verificar un recibo de composicion **sin red, sin el repositorio que lo emitio y
sin instalar nada**: el verificador, el compuesto tal como se firmo, su firma, su
clave publica, una regla declarada por tramo, un LEEME con la orden exacta y un
MANIFIESTO con el `sha256` de cada pieza.

POR QUE ES UN SOBRE Y NO UN EMISOR. La capsula no compone ni firma: transporta.
El compuesto entra byte a byte y sale byte a byte. Si esta capa reescribiera el
recibo, el comprador recibiria un objeto que ya no es el que la llave del
proveedor reconocio, y el acto de verificacion acusaria a un proveedor honesto
del dano que hizo el transporte. Componer y firmar viven en otro sitio y aqui no
se llaman.

POR QUE FALLA ANTES DE ESCRIBIR. Todas las piezas se leen y se calculan en
memoria antes de tocar el disco: un verificador que no esta, una regla que falta
o un destino ajeno se rechazan sin dejar un directorio a medias. Un sobre
incompleto que parece completo es peor que ningun sobre.

LO QUE NO HACE. No verifica la capsula que emite —verificar es el acto del
comprador, y el verificador viaja dentro— ni decide si el sujeto era el bueno.
Que el sobre cierre lo mide `tests/test_capsula.py` bajo `env -i`, que es el
unico lector que no comparte nada con el emisor.
"""

from __future__ import annotations

import hashlib as _hashlib
import os as _os
import shutil as _shutil
from typing import Dict, List, Optional, Sequence, Tuple

from .types import ContratoViolado

#: La raiz del arbol que contiene este paquete: `src/protocol/capsula.py` -> raiz.
_RAIZ = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

#: El verificador es **un** archivo y viaja en el paquete: desde el arbol y desde
#: un wheel instalado, esta ruta es la misma. `examples/verificar_recibo_externo.py`
#: es un enlace a el, para que el acto del repositorio y el del comprador midan los
#: mismos bytes en vez de dos copias que pueden divergir.
_VERIFICADOR_EMPACADO = _os.path.join(
    _os.path.dirname(_os.path.abspath(__file__)), "_datos", "verificar.py"
)

NOMBRE_VERIFICADOR = "verificar.py"
NOMBRE_COMPUESTO = "compuesto.json"
NOMBRE_FIRMA = "compuesto.firma"
NOMBRE_CLAVE = "compuesto.pub"
NOMBRE_LEEME = "LEEME.txt"
NOMBRE_MANIFIESTO = "MANIFIESTO.txt"


def _sano(nombre: str) -> str:
    """Un nodo convertido en nombre de archivo: sin `/`, sin espacio, sin sorpresa."""

    limpio = "".join(caracter if caracter.isalnum() or caracter in "-_" else "_" for caracter in nombre)
    return limpio or "nodo"


def nombres_de_reglas(tramos: Sequence[object]) -> List[str]:
    """Un nombre por tramo, en el orden de la cadena, derivado del tramo mismo."""

    return [
        "regla-%d-%s-%s.txt" % (indice, _sano(tramo.origen), _sano(tramo.destino))
        for indice, tramo in enumerate(tramos, start=1)
    ]


def verificador(declarada: Optional[str] = None) -> str:
    """La ruta del verificador que viaja en la capsula.

    Orden: `--verificador`, `PROTOCOL_VERIFICADOR`, el que viaja dentro del
    paquete —el mismo en el arbol y en un wheel instalado— y, por ultimo, el
    `examples/` del arbol. Un `--verificador` declarado y ausente **no** cae al
    siguiente candidato: se declaro una ruta y no llego, que es un `2` y no una
    busqueda que elige por su cuenta.
    """

    if declarada is not None:
        if not _os.path.isfile(declarada):
            raise ContratoViolado("el verificador declarado no existe", ruta=declarada)
        return declarada
    del_entorno = _os.environ.get("PROTOCOL_VERIFICADOR")
    if del_entorno:
        if not _os.path.isfile(del_entorno):
            raise ContratoViolado(
                "PROTOCOL_VERIFICADOR no apunta a un archivo", ruta=del_entorno
            )
        return del_entorno
    for candidato in (
        _VERIFICADOR_EMPACADO,
        _os.path.join(_RAIZ, "examples", "verificar_recibo_externo.py"),
    ):
        if _os.path.isfile(candidato):
            return candidato
    raise ContratoViolado(
        "no se encontro el verificador que viaja en la capsula",
        buscado=_VERIFICADOR_EMPACADO,
        remedio="declare --verificador RUTA o PROTOCOL_VERIFICADOR",
    )


def _orden_de_verificacion(tiene_firma: bool, nombres: Sequence[str]) -> str:
    partes = ["--recibo", NOMBRE_COMPUESTO]
    if tiene_firma:
        partes += ["--firma", NOMBRE_FIRMA, "--clave", NOMBRE_CLAVE]
    for nombre in nombres:
        partes += ["--regla", nombre]
    return " ".join(partes)


def leeme(*, lineas: Sequence[str], nombres: Sequence[str], tiene_firma: bool, interprete: str) -> bytes:
    """La hoja que el comprador lee primero: que es, que afirma, como se verifica.

    Las lineas `-> …` y `limite | …` no se escriben aqui: se copian del acto que
    emitio el sobre. Un LEEME que parafrasea el veredicto es un segundo sujeto.
    """

    cuerpo = "\n".join(lineas)
    orden = _orden_de_verificacion(tiene_firma, nombres)
    texto = (
        "CAPSULA DE AUDITORIA — protocol-core\n"
        "emitida por `protocol-componer --capsula`\n"
        "\n"
        "QUE ES. Una carpeta autocontenida: el recibo compuesto, su atribucion\n"
        "—firma y clave publica— y una regla declarada por tramo, con el verificador\n"
        "que los coteja. No necesita red, ni el repositorio que la emitio, ni nada\n"
        "instalado: un interprete de Python 3 y estos archivos.\n"
        "\n"
        "QUE AFIRMA. Esto es lo que el acto publico al emitirla, palabra por palabra:\n"
        "\n"
        "%s\n"
        "\n"
        "COMO SE VERIFICA. Desde esta carpeta, en una linea:\n"
        "\n"
        "    env -i %s -B %s %s\n"
        "\n"
        "`env -i` corre sin entorno heredado: si el verificador necesitara algo de la\n"
        "maquina que lo emitio, aqui se cae. El interprete de arriba es el que midio\n"
        "la emision; cualquiera de Python 3 sirve.\n"
        "\n"
        "LO QUE NO AFIRMA. Que el nodo intermedio hiciera bien su trabajo: la capsula\n"
        "certifica continuidad, autoria y alcance, no correccion. Las lineas `limite`\n"
        "de arriba son la lista cerrada.\n"
        "\n"
        "PROCEDENCIA. `%s` publica el sha256 de cada pieza; ninguna se edita despues\n"
        "de emitida, porque el compuesto es el que la llave reconocio.\n"
        % (cuerpo, interprete, NOMBRE_VERIFICADOR, orden, NOMBRE_MANIFIESTO)
    )
    return texto.encode("utf-8")


def manifiesto(piezas: Sequence[Tuple[str, bytes]]) -> bytes:
    """`sha256  nombre` por pieza, ordenado. El manifiesto no se incluye a si mismo."""

    lineas = ["# sha256 de cada pieza · protocol-componer --capsula", "# el manifiesto no se incluye a si mismo"]
    for nombre, datos in sorted(piezas, key=lambda par: par[0]):
        lineas.append("%s  %s" % (_hashlib.sha256(datos).hexdigest(), nombre))
    return ("\n".join(lineas) + "\n").encode("utf-8")


def piezas(
    *,
    compuesto: bytes,
    firma: Optional[bytes],
    clave: Optional[bytes],
    reglas: Sequence[Tuple[str, bytes]],
    verificador_texto: bytes,
    lineas: Sequence[str],
    interprete: str,
) -> List[Tuple[str, bytes]]:
    """El sobre entero, en memoria, sin tocar el disco.

    El orden es el de lectura del comprador y no se reordena al escribir: el
    verificador primero porque es lo unico que hay que ejecutar.
    """

    nombres = [nombre for nombre, _ in reglas]
    cuerpo: List[Tuple[str, bytes]] = [(NOMBRE_VERIFICADOR, verificador_texto), (NOMBRE_COMPUESTO, compuesto)]
    if firma is not None and clave is not None:
        cuerpo += [(NOMBRE_FIRMA, firma), (NOMBRE_CLAVE, clave)]
    cuerpo += list(reglas)
    cuerpo.append(
        (
            NOMBRE_LEEME,
            leeme(
                lineas=lineas,
                nombres=nombres,
                tiene_firma=firma is not None and clave is not None,
                interprete=interprete,
            ),
        )
    )
    cuerpo.append((NOMBRE_MANIFIESTO, manifiesto(cuerpo)))
    return cuerpo


def _escribir_en(destino: str, cuerpo: Sequence[Tuple[str, bytes]]) -> None:
    for nombre, datos in cuerpo:
        with open(_os.path.join(destino, nombre), "wb") as flujo:
            flujo.write(datos)


def emitir(destino: str, cuerpo: Sequence[Tuple[str, bytes]], forzar: bool = False) -> List[str]:
    """Escribe el sobre. Un destino ajeno se respeta salvo `--forzar`, y aun asi se nombra.

    Si el directorio no existe, se construye al lado y se renombra: o queda el
    sobre entero o no queda nada. Sobre un directorio que ya existe no hay
    renombrado atomico posible, asi que ahi se escribe pieza a pieza —y por eso
    el aviso de las entradas que ya estaban.
    """

    destino = _os.path.abspath(destino)
    existe = _os.path.exists(destino)
    if existe and not _os.path.isdir(destino):
        raise ContratoViolado("el destino de la capsula no es un directorio", ruta=destino)
    if existe:
        entradas = sorted(_os.listdir(destino))
        if entradas and not forzar:
            raise ContratoViolado(
                "el destino de la capsula no esta vacio y no se declaro --forzar",
                ruta=destino,
                entradas=len(entradas),
            )
        _escribir_en(destino, cuerpo)
        return [nombre for nombre, _ in cuerpo]

    temporal = destino + ".tmp"
    if _os.path.exists(temporal):
        _shutil.rmtree(temporal, ignore_errors=True)
    _os.makedirs(temporal)
    try:
        _escribir_en(temporal, cuerpo)
    except OSError:
        _shutil.rmtree(temporal, ignore_errors=True)
        raise
    _os.replace(temporal, destino)
    return [nombre for nombre, _ in cuerpo]


def leer_bytes(ruta: str, que: str) -> bytes:
    """Un archivo de la capsula, leido tal cual. Ausente es un `2`, no un vacio."""

    try:
        with open(ruta, "rb") as flujo:
            return flujo.read()
    except OSError as fallo:
        raise ContratoViolado("%s no se puede leer" % que, ruta=ruta, motivo=str(fallo)) from None


def resumen(nombres: Sequence[str]) -> Dict[str, int]:
    """Conteo por clase, para que la linea `capsula |` no sea una lista sin forma.

    Las tres clases se cuentan sobre la lista que se acaba de escribir —`len` de
    lo enumerado, no un valor por defecto—: un `conteo.get(clave, 0)` inventaria
    un cero que nadie midio cuando la clase no aparece.
    """

    reglas = [nombre for nombre in nombres if nombre.startswith("regla-")]
    atribucion = [
        nombre for nombre in nombres if nombre in (NOMBRE_FIRMA, NOMBRE_CLAVE)
    ]
    return {
        "acto": len(nombres) - len(reglas) - len(atribucion),
        "atribucion": len(atribucion),
        "regla": len(reglas),
    }
