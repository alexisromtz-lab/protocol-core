"""examples/firmar_rotacion.py — el acto de la sucesion: la clave que se va firma a su relevo.

Uso:

    python3 -B examples/firmar_rotacion.py --recibo R1.json --desde R1.pub \\
        --hacia R2.pub --semilla semilla-1.hex [--fecha 2026-11-28] [--salida rotacion.json]

QUE COMPRA. Una cadena con dos claves dice que hubo dos identidades. No dice que
la segunda **relevara** a la primera: cualquiera con una clave nueva puede
anadir un eslabon y la cadena lo acepta como continuacion, porque el enlace de
frontera solo compara bytes. Este certificado es la frase que falta, firmada por
quien se va: «este nodo, con esta pagina, pasa a manos de esta clave». El tercero
lo coteja con `verificar_recibo_externo.py --rotacion` sin ejecutar nada de aqui.

POR QUE LA FRONTERA SE DERIVA Y NO SE TECLEA. El nodo y su digest se leen del
ultimo tramo del recibo saliente, con el mismo recalculo que usa el verificador
—se importa el verificador a proposito, no se reescribe su canon—: un digest
tecleado a mano seria una copia declarada de una cantidad recalculable, y el
tercero tendria que creerle a la copia. Si la pagina del recibo no viaja, no hay
frontera que atar y el acto se niega (RC 2) en vez de emitir un certificado
huerfano.

LA FECHA ES UN DATO DECLARADO. Los recibos no traen reloj: la fecha dice cuando
el emisor declara el relevo, y el verificador la publica como declarada. Se fija
en la receta (`reemitir.py`) para que reemitir sea determinista; un certificado
con fecha de hoy no se podria reproducir byte a byte manana.

RC:

    0  certificado emitido
    1  la clave de `--desde` no es la de esta semilla, o el relevo es la misma clave
    2  la entrada no se puede leer o el recibo no trae pagina que atar
"""

from __future__ import annotations

import hashlib as _hashlib
import importlib.util as _importlib_util
import json as _json
import os as _os
import sys as _sys
from typing import Dict, Sequence

AQUI = _os.path.dirname(_os.path.abspath(__file__))
RAIZ = _os.path.dirname(AQUI)
_sys.path.insert(0, _os.path.join(RAIZ, "src"))

from protocol.firma import clave_publica, firmar  # noqa: E402


def _verificador():
    """El verificador como modulo, para no tener una segunda copia de su canon."""

    ruta = _os.path.join(AQUI, "verificar_recibo_externo.py")
    especificacion = _importlib_util.spec_from_file_location("verificar_recibo_externo", ruta)
    if especificacion is None or especificacion.loader is None:
        raise OSError("no se puede cargar %s" % ruta)
    modulo = _importlib_util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def _leer_hex(ruta: str, que: str, bytes_esperados: int) -> bytes:
    with open(ruta, "r", encoding="utf-8") as flujo:
        crudo = "".join(linea.split("#", 1)[0] for linea in flujo.read().splitlines())
    limpio = "".join(crudo.split())
    if len(limpio) != 2 * bytes_esperados:
        raise ValueError("%s declara %d bytes hex y trae %d" % (que, 2 * bytes_esperados, len(limpio)))
    return bytes.fromhex(limpio)


def _uno(argumentos: Sequence[str], bandera: str) -> str:
    posicion = argumentos.index(bandera)
    if posicion + 1 >= len(argumentos):
        raise ValueError("%s sin valor" % bandera)
    return argumentos[posicion + 1]


def main(argv: Sequence[str]) -> int:
    argumentos = list(argv)
    for obligatoria in ("--recibo", "--desde", "--hacia", "--semilla"):
        if obligatoria not in argumentos:
            print(
                "uso: firmar_rotacion.py --recibo R1.json --desde R1.pub --hacia R2.pub"
                " --semilla SEMILLA.hex [--fecha AAAA-MM-DD] [--salida rotacion.json]"
            )
            return 2
    try:
        ruta_recibo = _uno(argumentos, "--recibo")
        salida = (
            _uno(argumentos, "--salida")
            if "--salida" in argumentos
            else (_os.path.splitext(ruta_recibo)[0] + "-rotacion.json")
        )
        fecha = _uno(argumentos, "--fecha") if "--fecha" in argumentos else "sin declarar"
        semilla = _leer_hex(_uno(argumentos, "--semilla"), "la semilla", 32)
        desde = _leer_hex(_uno(argumentos, "--desde"), "la clave que se va", 32)
        hacia = _leer_hex(_uno(argumentos, "--hacia"), "la clave que llega", 32)
        if desde == hacia:
            print("rotacion | REFUTA | una clave no se releva a si misma | %s" % desde.hex()[:12])
            print("-> no firma")
            return 1
        publica = clave_publica(semilla)
        if publica != desde:
            print(
                "rotacion | REFUTA | --desde nombra %s y esta semilla da %s"
                % (desde.hex()[:12], publica.hex()[:12])
            )
            print("-> no firma")
            return 1
        with open(ruta_recibo, "r", encoding="utf-8") as flujo:
            datos = _json.load(flujo)
        verificador = _verificador()
        nodo, frontera = verificador._extremo(datos, "destino")
        if not frontera:
            print("rotacion | sin medir | %s no trae pagina de destino: no hay frontera que atar" % ruta_recibo)
            print("-> no firma")
            return 2
    except (OSError, ValueError, _json.JSONDecodeError) as fallo:
        print("entrada-invalida | %s" % fallo)
        return 2
    cuerpo: Dict[str, object] = {
        "desde": desde.hex(),
        "fecha": fecha,
        "formato": verificador.FORMATO_ROTACION,
        "frontera": frontera,
        "hacia": hacia.hex(),
        "nodo": nodo,
    }
    mensaje = verificador.DOMINIO_ROTACION + verificador._canonizar(cuerpo)
    firma = firmar(mensaje, semilla).hex()
    certificado = dict(cuerpo, firma=firma)
    with open(salida, "w", encoding="utf-8") as flujo:
        _json.dump(certificado, flujo, ensure_ascii=False, indent=2, sort_keys=True)
        flujo.write("\n")
    with open(salida, "rb") as flujo:
        digest = _hashlib.sha256(flujo.read()).hexdigest()
    print(
        "rotacion | %s -> %s | nodo %s | frontera %s | fecha %s"
        % (desde.hex()[:12], hacia.hex()[:12], nodo, frontera[:12], fecha)
    )
    print("salida | %s | %d bytes | sha256 %s" % (salida, _os.path.getsize(salida), digest[:12]))
    print("limite | la firma acredita que esta clave declara el relevo; no que la fecha sea cierta ni que las dos claves esten en manos distintas")
    print("-> firmado")
    return 0


if __name__ == "__main__":
    _sys.exit(main(tuple(_sys.argv[1:])))
