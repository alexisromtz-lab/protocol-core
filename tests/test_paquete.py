"""test_paquete.py — P-122: la capsula que un tercero verifica sin instalar nada.

QUE MIDE. `examples/paquete-de-auditoria/` es el unico objeto del repositorio que
se parece a lo que se vende: un sujeto en tres versiones, las tres paginas de
digests que lo describen, dos reglas declaradas y un recibo `/2` firmado que lo
ata todo. Estas pruebas miden tres propiedades de ese mismo objeto, y cada una
refuta a un falsificador distinto:

  * **existe hacia afuera** (P-122a): seis archivos —el verificador y cinco del
    paquete— copiados a un directorio ajeno, sin `src` al lado y con `env -i`,
    contestan `-> cierra` con RC 0. Si el verificador necesitara el arbol, aqui
    se cae; `tests/test_composicion.py` corre desde el arbol y no lo veria.
  * **compromete** (P-122b, P-122d): un byte del motivo o del digest de una fila,
    cambiado sobre el archivo ya recibido, devuelve `firma | REFUTA` y RC 1. Es
    el fraude que el paquete existe para cerrar: recortar el denominador o
    maquillar un hallazgo sin que la autoria se entere.
  * **se reproduce** (P-122c): la receta commiteada (`reemitir.py`) reemite el
    paquete en un directorio temporal y los bytes son **identicos** a los
    commiteados. Sin esto el ejemplo envejece en verde: el serializador cambia,
    el recibo viejo sigue ahi y nadie lo nota.

LO QUE ESTAS PRUEBAS NO MIDEN. Que el nodo intermedio hiciera bien su trabajo, ni
que el sujeto sea interesante: la capsula certifica continuidad, autoria y
alcance, no correccion de la transformacion. Y no miden el coste de reemitir en
un sujeto grande: aqui el sujeto son once archivos de una linea.

EL OBJETO ES COMMITEADO, NO CONSTRUIDO AQUI. Si cada prueba emitiera su propio
recibo, el paquete de `examples/` podria estar roto y las pruebas verdes: se
mediria el emisor, que ya tiene sus pruebas, en vez del articulo que se entrega.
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
_PAQUETE = _os.path.join(_RAIZ, "examples", "paquete-de-auditoria")
_VERIFICADOR = _os.path.join(_RAIZ, "examples", "verificar_recibo_externo.py")

#: Lo que viaja al comprador. Cinco piezas del paquete, y ninguna mas.
_VIAJA = ("recibo.json", "recibo.firma", "recibo.pub", "regla-A-B.txt", "regla-B-C.txt")

#: Lo que la receta deriva: tres paginas, y el trio firmado que ya viaja.
_DERIVA = ("entrega-A.txt", "entrega-B.txt", "entrega-C.txt", "recibo.json",
           "recibo.firma", "recibo.pub")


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
    """Deja en `directorio` exactamente lo que el comprador recibe."""

    for nombre in _VIAJA:
        _shutil.copy2(_os.path.join(_PAQUETE, nombre), _os.path.join(directorio, nombre))
    _shutil.copy2(_VERIFICADOR, _os.path.join(directorio, "verificar_recibo_externo.py"))
    return directorio


def _verificar(directorio: str) -> Tuple[int, str]:
    return _correr(
        "verificar_recibo_externo.py",
        "--recibo", "recibo.json",
        "--firma", "recibo.firma",
        "--clave", "recibo.pub",
        "--regla", "regla-A-B.txt",
        "--regla", "regla-B-C.txt",
        cwd=directorio,
    )


def _leer_json(ruta: str) -> dict:
    with _io.open(ruta, encoding="utf-8") as flujo:
        return _json.load(flujo)


def _escribir_json(ruta: str, datos: dict) -> None:
    with _io.open(ruta, "w", encoding="utf-8") as flujo:
        flujo.write(_json.dumps(datos, ensure_ascii=False, sort_keys=True))


class TestPaqueteDeAuditoria(_unittest.TestCase):
    """P-122 — el articulo que se entrega, medido desde el lado del comprador."""

    def test_p122a_seis_archivos_bastan_para_cerrar(self) -> None:
        """La capsula completa verifica con `env -i` lejos del arbol, y son seis."""

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            self.assertEqual(
                sorted(_os.listdir(directorio)),
                sorted(list(_VIAJA) + ["verificar_recibo_externo.py"]),
                "lo que viaja son seis archivos: el verificador y cinco piezas",
            )
            self.assertFalse(_os.path.exists(_os.path.join(directorio, "src")))
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 0, salida)
            self.assertIn("firma | valida", salida)
            self.assertIn("tramo | A->B | intacta", salida)
            self.assertIn("tramo | B->C | intacta", salida)
            self.assertIn("veredicto | intacta | recalculado sobre 2 tramos", salida)
            self.assertIn(
                "alcance | prefijo | borradores/ | ausente | motivo: borradores sin publicar",
                salida,
            )
            self.assertIn(
                "alcance | ruta | informe-interno.txt | ausente | motivo: informe interno,"
                " no se entrega",
                salida,
            )
            self.assertIn("-> cierra", salida)
            _sys.stderr.write("MEDICION | P-122a RC | capsula de seis archivos | %d\n" % codigo)

    def test_p122b_un_byte_del_motivo_refuta_la_autoria(self) -> None:
        """El alcance vive dentro de la carga firmada: cambiar el motivo la rompe.

        El veredicto del tramo **no** se mueve: la cadena de bytes sigue intacta y
        lo unico que cambio es lo que alguien declaro al firmar. Un paquete que
        degradara las dos cosas a la vez no sabria decir cual de las dos fallo.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            ruta = _os.path.join(directorio, "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                texto = flujo.read()
            mutado = texto.replace("borradores sin publicar", "borradores sin publicar.", 1)
            self.assertNotEqual(texto, mutado, "el motivo tiene que estar en el archivo")
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(mutado)
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("firma | REFUTA", salida)
            self.assertIn("veredicto | intacta", salida)
            self.assertIn("-> no cierra", salida)
            _sys.stderr.write("MEDICION | P-122b RC | motivo mutado | %d\n" % codigo)

    def test_p122c_la_receta_reproduce_los_bytes_commiteados(self) -> None:
        """Reemitir el paquete da los mismos seis archivos, byte a byte.

        Sin reloj en el recibo y con Ed25519 determinista (RFC 8032 §5.1.6), el
        paquete es un punto fijo: cualquier cambio en `componer`, `a_dict` o
        `firma` mueve estos bytes y el fallo nombra la pieza que se movio.
        """

        with _tempfile.TemporaryDirectory() as destino:
            codigo, salida = _correr(
                _os.path.join(_PAQUETE, "reemitir.py"), "--destino", destino, cwd=destino
            )
            self.assertEqual(codigo, 0, salida)
            for nombre in _DERIVA:
                with open(_os.path.join(destino, nombre), "rb") as flujo:
                    reemitido = flujo.read()
                with open(_os.path.join(_PAQUETE, nombre), "rb") as flujo:
                    commiteado = flujo.read()
                self.assertEqual(
                    reemitido,
                    commiteado,
                    "%s no se reproduce: el paquete commiteado ya no describe este arbol"
                    % nombre,
                )
            _sys.stderr.write("MEDICION | P-122c RC | receta reproduce %d piezas | %d\n"
                              % (len(_DERIVA), codigo))

    def test_p122d_un_digest_de_fila_alterado_no_cierra(self) -> None:
        """Un hallazgo cambiado en el recibo recibido degrada el tramo y refuta."""

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            ruta = _os.path.join(directorio, "recibo.json")
            datos = _leer_json(ruta)
            fila = datos["tramos"][0]["pagina_origen"][0]
            original = fila["digest"]
            fila["digest"] = ("0" if original[0] != "0" else "1") + original[1:]
            _escribir_json(ruta, datos)
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("tramo | A->B | digest de origen alterado", salida)
            self.assertIn("tramo | A->B | divergente", salida)
            self.assertIn(
                "veredicto | alterado | declarado intacta | recalculado divergente", salida
            )
            self.assertIn("firma | REFUTA", salida)
            _sys.stderr.write("MEDICION | P-122d RC | digest de fila mutado | %d\n" % codigo)


if __name__ == "__main__":
    _unittest.main()
