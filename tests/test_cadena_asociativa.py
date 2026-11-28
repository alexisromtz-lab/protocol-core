"""test_cadena_asociativa.py — P-124: dos actos separados que componen.

QUE MIDE. `examples/cadena-asociativa/` es el unico objeto del repositorio que
se parece a lo que se vende **recurrente**: dos recibos emitidos y firmados por
separado —`R1` cubre A->B, `R2` cubre B->C— que un tercero verifica de una sola
corrida y cuyo enlace se mide. Cada eslabon entero, mas la frontera.

  * **viaja y cierra** (P-124a): nueve archivos —el verificador, los dos trios
    firmados y las dos reglas— copiados a un directorio ajeno y corridos sin
    entorno contestan `-> cierra` con RC 0 y `frontera de cadena | continua`.
  * **es asociativa, y se mide** (P-124b): el tramo `A->B` de `R1` es el **mismo
    objeto** que el primer tramo del recibo unico de al lado, y el `B->C` de `R2`
    el segundo. Componer no recalcula: si algun dia deja de coincidir, el fallo
    nombra la pieza.
  * **se reproduce** (P-124c): la receta commiteada reemite los seis archivos en
    un directorio temporal y son identicos byte a byte.
  * **el enlace se mide** (P-124d): dos eslabones que no continuan el nodo dan
    `NO ENLAZA` y RC 1. Es el salto omitido, el caso que el recibo unico no puede
    expresar porque ahi la frontera es interior.
  * **la autoria por eslabon se mide** (P-124e): un byte de la firma del segundo
    eslabon da `divergente` y RC 1, sin tocar la firma del primero.

LO QUE ESTAS PRUEBAS NO MIDEN. Que el nodo intermedio hiciera su trabajo, ni que
el segundo acto ocurriera despues del primero: el recibo no lleva reloj. Y no
miden si el eslabon declara todos los tramos que corrio — un eslabon puede
declarar un tramo y haber hecho dos; la cadena mide el nodo compartido, no el
trabajo omitido.
"""

from __future__ import annotations

import io as _io
import json as _json
import os as _os
import shutil as _shutil
import subprocess as _subprocess
import sys as _sys
import tempfile as _tempfile
import unittest as _unittest
from typing import Tuple

_RAIZ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_CADENA = _os.path.join(_RAIZ, "examples", "cadena-asociativa")
_CAPSULA = _os.path.join(_RAIZ, "examples", "paquete-de-auditoria")
_VERIFICADOR = _os.path.join(_RAIZ, "examples", "verificar_recibo_externo.py")

#: Lo que viaja al comprador: el verificador, dos trios firmados y dos reglas.
_VIAJA = (
    "R1.json", "R1.firma", "R1.pub",
    "R2.json", "R2.firma", "R2.pub",
    "regla-A-B.txt", "regla-B-C.txt",
)

#: Lo que la receta deriva: los dos trios, y nada mas.
_DERIVA = ("R1.json", "R1.firma", "R1.pub", "R2.json", "R2.firma", "R2.pub")


def _correr(*argumentos: str, cwd: str) -> Tuple[int, str]:
    """Corre un script como lo correria un tercero: sin entorno y fuera del arbol."""

    corrida = _subprocess.run(
        [_sys.executable, "-B"] + list(argumentos),
        cwd=cwd,
        env={},
        stdout=_subprocess.PIPE,
        stderr=_subprocess.STDOUT,
        text=True,
    )
    return corrida.returncode, corrida.stdout


def _recibido(directorio: str) -> str:
    """Deja en `directorio` exactamente lo que el comprador recibe de una cadena."""

    for nombre in _VIAJA:
        origen = _CADENA if nombre.startswith("R") else _CAPSULA
        _shutil.copy2(_os.path.join(origen, nombre), _os.path.join(directorio, nombre))
    _shutil.copy2(_VERIFICADOR, _os.path.join(directorio, "verificar_recibo_externo.py"))
    return directorio


def _verificar(directorio: str, *, cadena: str = "R1.json,R2.json",
               claves: str = "R1.pub,R2.pub", firmas: str = "R1.firma,R2.firma") -> Tuple[int, str]:
    return _correr(
        "verificar_recibo_externo.py",
        "--cadena", cadena,
        "--clave", claves,
        "--firma", firmas,
        "--regla", "regla-A-B.txt",
        "--regla", "regla-B-C.txt",
        cwd=directorio,
    )


def _leer_json(ruta: str) -> dict:
    with _io.open(ruta, encoding="utf-8") as flujo:
        return _json.load(flujo)


class TestCadenaAsociativa(_unittest.TestCase):
    """P-124 — dos eslabones, dos firmas, una frontera medida."""

    def test_p124a_nueve_archivos_bastan_para_cerrar_la_cadena(self) -> None:
        """La cadena verifica con `env -i` lejos del arbol, y son nueve archivos."""

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            self.assertEqual(
                sorted(_os.listdir(directorio)),
                sorted(list(_VIAJA) + ["verificar_recibo_externo.py"]),
                "lo que viaja son nueve archivos: el verificador, dos trios y dos reglas",
            )
            self.assertFalse(_os.path.exists(_os.path.join(directorio, "src")))
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 0, salida)
            self.assertIn("eslabon | 1 de 2 | A -> B | 1 tramo(s) | cierra", salida)
            self.assertIn("eslabon | 2 de 2 | B -> C | 1 tramo(s) | cierra", salida)
            self.assertIn("frontera de cadena | continua", salida)
            self.assertIn("cadena | 2 eslabones | 1 enlace(s) | 0 sin medir", salida)
            self.assertIn("-> cierra", salida)
            _sys.stderr.write("MEDICION | P-124a RC | cadena de nueve archivos | %d\n" % codigo)

    def test_p124b_los_eslabones_son_los_tramos_del_recibo_unico(self) -> None:
        """Componer no recalcula: cada eslabon es el tramo que ya estaba en el recibo unico.

        Y el limite que la cadena agrega no vive en ningun campo del eslabon: el
        recibo declara `frontera` solo para sus empalmes **interiores**, y un
        eslabon de un tramo no tiene ninguno. El nodo compartido se recalcula
        aqui desde los dos recibos, como lo recalcula el verificador.
        """

        unico = _leer_json(_os.path.join(_CAPSULA, "recibo.json"))
        primero = _leer_json(_os.path.join(_CADENA, "R1.json"))
        segundo = _leer_json(_os.path.join(_CADENA, "R2.json"))
        self.assertEqual(len(unico["tramos"]), 2)
        self.assertEqual(primero["tramos"][0], unico["tramos"][0],
                         "el eslabon A->B dejo de ser el primer tramo del recibo unico")
        self.assertEqual(segundo["tramos"][0], unico["tramos"][1],
                         "el eslabon B->C dejo de ser el segundo tramo del recibo unico")
        # Cada eslabon declara el empalme interior vacio: no tiene ninguno, y por
        # eso la frontera entre los dos actos solo puede medirla quien los junta.
        self.assertIsNone(primero["frontera"])
        self.assertIsNone(segundo["frontera"])
        nodo = primero["tramos"][0]["digest_destino"]
        self.assertEqual(segundo["tramos"][0]["digest_origen"], nodo,
                         "el nodo compartido no encaja: la cadena no compondria")
        self.assertEqual(primero["tramos"][0]["destino"], "B")
        self.assertEqual(segundo["tramos"][0]["origen"], "B")
        _sys.stderr.write("MEDICION | P-124b | asociatividad | 2 tramos iguales | 0\n")

    def test_p124c_la_receta_reproduce_los_seis_archivos(self) -> None:
        """Reemitir la cadena da los mismos seis archivos, byte a byte."""

        with _tempfile.TemporaryDirectory() as destino:
            codigo, salida = _correr(
                _os.path.join(_CADENA, "reemitir.py"), "--destino", destino, cwd=destino
            )
            self.assertEqual(codigo, 0, salida)
            for nombre in _DERIVA:
                with open(_os.path.join(destino, nombre), "rb") as flujo:
                    reemitido = flujo.read()
                with open(_os.path.join(_CADENA, nombre), "rb") as flujo:
                    commiteado = flujo.read()
                self.assertEqual(
                    reemitido,
                    commiteado,
                    "%s no se reproduce: la cadena commiteada ya no describe este arbol" % nombre,
                )
            _sys.stderr.write("MEDICION | P-124c RC | receta reproduce %d piezas | %d\n"
                              % (len(_DERIVA), codigo))

    def test_p124d_el_eslabon_que_no_continua_el_nodo_no_cierra(self) -> None:
        """Dos eslabones que no comparten nodo: el enlace se nombra y no cierra.

        Es el salto omitido. Con un solo recibo de dos tramos este caso no tiene
        forma de escribirse: la frontera ahi es interior y nadie la declara.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            codigo, salida = _verificar(
                directorio, cadena="R1.json,R1.json", claves="R1.pub,R1.pub",
                firmas="R1.firma,R1.firma",
            )
            self.assertEqual(codigo, 1, salida)
            self.assertIn(
                "frontera de cadena | NO ENLAZA | el eslabon 1 acaba en B y el 2 empieza en A",
                salida,
            )
            self.assertIn("veredicto frontera_rota | sostiene no", salida)
            self.assertIn("-> no cierra", salida)
            _sys.stderr.write("MEDICION | P-124d RC | salto omitido | %d\n" % codigo)

    def test_p124e_un_byte_de_la_firma_del_segundo_eslabon_no_cierra(self) -> None:
        """La autoria se mide por eslabon: la firma del primero sigue valida."""

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            ruta = _os.path.join(directorio, "R2.firma")
            with _io.open(ruta, encoding="utf-8") as flujo:
                original = flujo.read().strip()
            ultimo = "0" if original[-1] != "0" else "1"
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(original[:-1] + ultimo + "\n")
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("eslabon | 1 de 2 | A -> B | 1 tramo(s) | cierra", salida)
            self.assertIn("veredicto divergente | sostiene no", salida)
            self.assertIn("-> no cierra", salida)
            _sys.stderr.write("MEDICION | P-124e RC | firma del eslabon 2 mutada | %d\n" % codigo)


if __name__ == "__main__":
    _unittest.main()
