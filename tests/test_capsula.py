"""test_capsula.py — P-129: la puerta emite el sobre, en vez de que lo arme a mano.

QUE MIDE. `examples/paquete-de-auditoria/` ya era una capsula verificable
(`test_paquete.py`, P-122): seis archivos copiados a mano, con seis `cp`. Lo que
estas pruebas miden es otra cosa — que **el comando publicado** la emita, y que
al emitirla no cambie el articulo. Son dos afirmaciones distintas y por eso no
se solapan: alli el objeto es la capsula commiteada, aqui el acto que la produce.

  * **el canon es el objeto que viajo, no su reconstruccion** (P-129a): el
    `alcance` declarado no vive en el tipo `Recibo`, asi que `a_dict(desde_dict(x))`
    lo pierde y `verificar_recibo` —que firma sobre bytes— dice `no_coteja` sobre
    un emisor honesto. Es el falso rojo mas caro del catalogo: acusa al que
    firmo. Se coteja contra los bytes leidos y el mismo acto pasa a `coteja`.
  * **el pliegue no calla lo que pierde** (P-129b): `--recibo` recompone y con
    ello omite el `alcance`; el acto lo nombra en `aviso | alcance |`, la
    atribucion pasa a `no_coteja` —recompilar no es transportar, y el articulo ya
    no es el firmado— y el codigo es `1`. El mismo archivo por las dos puertas da
    dos veredictos, y esa diferencia es el hallazgo: un sobre que parece completo
    y ya no es el firmado no se detecta despues.
  * **el sobre transporta, no recompone** (P-129c): `compuesto.json` es byte por
    byte el recibo entregado —3172 B, no los 2904 B del pliegue— y
    `MANIFIESTO.txt` publica el sha256 de cada una de las otras piezas y no de si
    mismo. Si el manifiesto se incluyera, no habria forma de firmarlo.
  * **verifica en una carpeta vacia de entorno** (P-129d): `env -i` sobre el
    sobre emitido contesta `-> cierra` con RC 0. Es la unica prueba que un
    comprador puede repetir sin instalar nada.
  * **compromete** (P-129e, P-129f): un byte del compuesto o de una regla,
    cambiado ya recibido el sobre, devuelve `-> no cierra` con RC 1.
  * **no pisa evidencia ajena** (P-129g): un destino con entradas y sin
    `--forzar` gasta el `2` sin escribir una sola pieza; con `--forzar` escribe
    el sobre y deja intacto lo que ya estaba.
  * **falla cerrado antes de escribir** (P-129h): una regla menos que tramos
    gasta el `1` (`REGLA_NO_APORTADA`) y un verificador declarado que no existe
    gasta el `2`; en los dos casos el directorio no llega a crearse, asi que no
    queda un sobre a medias que alguien pueda entregar.

LO QUE ESTAS PRUEBAS NO MIDEN. Que la transformacion del nodo intermedio sea
correcta: el sobre certifica continuidad, autoria y alcance. Y no miden el
verificador —`tests/test_paquete.py` y los suyos ya lo hacen—: aqui solo se
comprueba que el que viaja es el mismo que el repositorio publica.
"""

from __future__ import annotations

import hashlib as _hashlib
import io as _io
import json as _json
import os as _os
import shutil as _shutil
import subprocess as _subprocess
import sys as _sys
import tempfile as _tempfile
import unittest as _unittest
from contextlib import redirect_stderr as _redirect_stderr
from contextlib import redirect_stdout as _redirect_stdout
from typing import Dict, List, Tuple

_RAIZ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_SRC = _os.path.join(_RAIZ, "src")
if _SRC not in _sys.path:
    _sys.path.insert(0, _SRC)

from protocol import cadena as _cadena  # noqa: E402  (despues del ajuste de `sys.path`)
from protocol import capsula as _capsula  # noqa: E402
from protocol.composicion import a_dict as _a_dict  # noqa: E402
from protocol.composicion import desde_dict as _desde_dict  # noqa: E402
from protocol.firma import verificar_recibo as _verificar_recibo  # noqa: E402

_PAQUETE = _os.path.join(_RAIZ, "examples", "paquete-de-auditoria")
_RECIBO = _os.path.join(_PAQUETE, "recibo.json")
_FIRMA = _os.path.join(_PAQUETE, "recibo.firma")
_CLAVE = _os.path.join(_PAQUETE, "recibo.pub")
_REGLA_AB = _os.path.join(_PAQUETE, "regla-A-B.txt")
_REGLA_BC = _os.path.join(_PAQUETE, "regla-B-C.txt")
_VERIFICADOR = _os.path.join(_RAIZ, "examples", "verificar_recibo_externo.py")

#: La capsula que el sobre produce para este paquete: verificador, compuesto,
#: firma, clave, dos reglas, LEEME y manifiesto.
_PIEZAS = 8

#: Un digest que el recibo ya pedia prestado a la cadena real. Se muta aqui un
#: digito para que el JSON siga siendo JSON y lo unico roto sea el enlace.
_DIGEST = b"1cf8137"


def _correr(argumentos: List[str]) -> Tuple[int, str, str]:
    """El acto, en proceso: (RC, stdout, stderr)."""

    fuera, errores = _io.StringIO(), _io.StringIO()
    with _redirect_stdout(fuera), _redirect_stderr(errores):
        codigo = _cadena.main(list(argumentos))
    return codigo, fuera.getvalue(), errores.getvalue()


def _transportar(directorio: str, *extra: str) -> List[str]:
    """La orden minima que emite el sobre: transportar y declarar las dos reglas."""

    return (
        ["--compuesto", _RECIBO, "--firma", _FIRMA, "--clave", _CLAVE, "--capsula", directorio]
        + ["--regla", _REGLA_AB, "--regla", _REGLA_BC]
        + list(extra)
    )


def _verificar_hermetico(directorio: str) -> Tuple[int, str]:
    """Lo que hace el comprador: sin entorno, dentro de la carpeta, un interprete."""

    corrida = _subprocess.run(
        [
            _sys.executable, "-B", _capsula.NOMBRE_VERIFICADOR,
            "--recibo", _capsula.NOMBRE_COMPUESTO,
            "--firma", _capsula.NOMBRE_FIRMA,
            "--clave", _capsula.NOMBRE_CLAVE,
            "--regla", "regla-1-A-B.txt",
            "--regla", "regla-2-B-C.txt",
        ],
        cwd=directorio,
        env={},
        stdout=_subprocess.PIPE,
        stderr=_subprocess.STDOUT,
        text=True,
    )
    return corrida.returncode, corrida.stdout


def _bytes(ruta: str) -> bytes:
    with open(ruta, "rb") as flujo:
        return flujo.read()


def _mutar(ruta: str, aguja: bytes, sustituto: bytes) -> None:
    """Cambia **un** byte sobre el archivo ya escrito, como lo haria un tercero."""

    datos = bytearray(_bytes(ruta))
    indice = datos.index(aguja)
    datos[indice : indice + len(aguja)] = sustituto
    with open(ruta, "wb") as flujo:
        flujo.write(bytes(datos))


def _mutar_primero(ruta: str) -> None:
    """Un byte distinto en la posicion 0, sin suponer que alfabeto trae el archivo."""

    datos = bytearray(_bytes(ruta))
    datos[0] = ord("X") if datos[0] != ord("X") else ord("Y")
    with open(ruta, "wb") as flujo:
        flujo.write(bytes(datos))


def _manifiesto(directorio: str) -> Dict[str, str]:
    """{nombre: sha256} de lo que el manifiesto declara."""

    lineas: Dict[str, str] = {}
    with open(_os.path.join(directorio, _capsula.NOMBRE_MANIFIESTO), encoding="utf-8") as flujo:
        for linea in flujo.read().splitlines():
            if not linea or linea.startswith("#"):
                continue
            digest, nombre = linea.split("  ", 1)
            lineas[nombre] = digest
    return lineas


class TestCapsulaTransportada(_unittest.TestCase):
    """P-129 — el acto que emite el sobre, medido sobre el articulo que entrega."""

    def test_p129a_el_canon_son_los_bytes_que_viajaron(self) -> None:
        """Reconstruir el recibo pierde `alcance`: la atribucion se coteja sobre lo leido."""

        crudo = _json.loads(_bytes(_RECIBO).decode("utf-8"))
        firma = _bytes(_FIRMA).decode("utf-8").strip()
        clave = _bytes(_CLAVE).decode("utf-8").strip()
        self.assertIn("alcance", crudo, "el recibo entregado declara exclusiones")
        self.assertTrue(
            _verificar_recibo(crudo, firma, clave), "sobre los bytes leidos, la firma coteja"
        )

        reconstruido = _a_dict(_desde_dict(crudo))
        self.assertNotIn(
            "alcance",
            reconstruido,
            "el tipo `Recibo` no transporta `alcance`: reconstruirlo lo omite",
        )
        self.assertFalse(
            _verificar_recibo(reconstruido, firma, clave),
            "cotejar la reconstruccion acusa a un emisor honesto (falso rojo)",
        )

        codigo, salida, _ = _correr(
            ["--compuesto", _RECIBO, "--firma", _FIRMA, "--clave", _CLAVE]
        )
        self.assertEqual(codigo, 0, salida)
        self.assertIn("atribucion | coteja", salida)
        self.assertNotIn("no_coteja", salida)

    def test_p129b_el_pliegue_nombra_el_alcance_que_pierde(self) -> None:
        """`--recibo` recompone: el acto lo dice, y la atribucion lo refuta con `1`."""

        with _tempfile.TemporaryDirectory() as directorio:
            destino = _os.path.join(directorio, "plegado.json")
            codigo, salida, errores = _correr(
                ["--recibo", _RECIBO, "--json", destino, "--firma", _FIRMA, "--clave", _CLAVE]
            )
            self.assertEqual(codigo, 1, salida + errores)
            self.assertIn("aviso | alcance |", errores, errores)
            self.assertIn("no_coteja", salida, "recomponer cambia el articulo firmado")
            self.assertNotIn("alcance", _json.loads(_bytes(destino).decode("utf-8")))
            self.assertLess(len(_bytes(destino)), len(_bytes(_RECIBO)), "el pliegue acorta el recibo")

            # El mismo archivo, transportado, sostiene: la diferencia entre las dos
            # puertas es el hallazgo, no el recibo.
            transportado = _os.path.join(directorio, "transportado")
            codigo, salida, errores = _correr(_transportar(transportado))
            self.assertEqual(codigo, 0, salida + errores)
            self.assertEqual(
                _bytes(_os.path.join(transportado, _capsula.NOMBRE_COMPUESTO)), _bytes(_RECIBO)
            )

            _, _, sin_pistas = _correr(["--recibo", _RECIBO])
            self.assertIn("aviso | alcance |", sin_pistas, "el aviso no depende de --json")

    def test_p129c_el_sobre_transporta_los_bytes_entregados(self) -> None:
        """`compuesto.json` es el recibo tal cual, y el manifiesto no se incluye a si mismo."""

        with _tempfile.TemporaryDirectory() as directorio:
            sobre = _os.path.join(directorio, "sobre")
            codigo, salida, errores = _correr(_transportar(sobre))
            self.assertEqual(codigo, 0, salida + errores)
            self.assertIn("capsula | %s | %d pieza(s)" % (_os.path.abspath(sobre), _PIEZAS), salida)

            self.assertEqual(
                _bytes(_os.path.join(sobre, _capsula.NOMBRE_COMPUESTO)),
                _bytes(_RECIBO),
                "el sobre transporta los bytes firmados, no su reescritura",
            )
            self.assertEqual(
                _bytes(_os.path.join(sobre, _capsula.NOMBRE_VERIFICADOR)),
                _bytes(_VERIFICADOR),
                "el verificador que viaja es el que el repositorio publica",
            )

            declarado = _manifiesto(sobre)
            self.assertNotIn(_capsula.NOMBRE_MANIFIESTO, declarado, "el manifiesto no se firma a si mismo")
            self.assertEqual(len(declarado), _PIEZAS - 1)
            self.assertEqual(
                sorted(declarado), sorted(set(_os.listdir(sobre)) - {_capsula.NOMBRE_MANIFIESTO})
            )
            for nombre, digest in declarado.items():
                with self.subTest(pieza=nombre):
                    self.assertEqual(
                        _hashlib.sha256(_bytes(_os.path.join(sobre, nombre))).hexdigest(), digest
                    )

    def test_p129d_el_sobre_cierra_sin_entorno(self) -> None:
        """Un interprete y la carpeta: ni red, ni repositorio, ni nada instalado."""

        with _tempfile.TemporaryDirectory() as directorio:
            sobre = _os.path.join(directorio, "sobre")
            codigo, salida, errores = _correr(_transportar(sobre))
            self.assertEqual(codigo, 0, salida + errores)

            codigo, traza = _verificar_hermetico(sobre)
            self.assertEqual(codigo, 0, traza)
            self.assertIn("firma | valida", traza)
            self.assertIn("alcance | ruta | informe-interno.txt | ausente", traza)
            self.assertTrue(traza.rstrip().endswith("-> cierra"), traza)

    def test_p129e_un_byte_del_compuesto_no_cierra(self) -> None:
        """Cambiado el recibo ya recibido, el sobre comprometido lo dice con `1`."""

        with _tempfile.TemporaryDirectory() as directorio:
            sobre = _os.path.join(directorio, "sobre")
            self.assertEqual(_correr(_transportar(sobre))[0], 0)
            _mutar(
                _os.path.join(sobre, _capsula.NOMBRE_COMPUESTO),
                _DIGEST,
                _DIGEST[:1].replace(b"1", b"9") + _DIGEST[1:],
            )

            codigo, traza = _verificar_hermetico(sobre)
            self.assertEqual(codigo, 1, traza)
            self.assertTrue(traza.rstrip().endswith("-> no cierra"), traza)

    def test_p129f_un_byte_de_una_regla_no_cierra(self) -> None:
        """La regla es lo que ata el tramo al artefacto: mutada, el tramo no sostiene."""

        with _tempfile.TemporaryDirectory() as directorio:
            sobre = _os.path.join(directorio, "sobre")
            self.assertEqual(_correr(_transportar(sobre))[0], 0)
            _mutar_primero(_os.path.join(sobre, "regla-2-B-C.txt"))

            codigo, traza = _verificar_hermetico(sobre)
            self.assertEqual(codigo, 1, traza)
            self.assertTrue(traza.rstrip().endswith("-> no cierra"), traza)

    def test_p129g_no_pisa_evidencia_ajena(self) -> None:
        """Un destino ocupado gasta el `2`; con `--forzar` escribe y respeta lo que habia."""

        with _tempfile.TemporaryDirectory() as directorio:
            sobre = _os.path.join(directorio, "sobre")
            _os.makedirs(sobre)
            ajeno = _os.path.join(sobre, "evidencia-ajena.txt")
            with open(ajeno, "w", encoding="utf-8") as flujo:
                flujo.write("no es mia\n")

            codigo, salida, errores = _correr(_transportar(sobre))
            self.assertEqual(codigo, 2, salida + errores)
            self.assertIn("no esta vacio", errores)
            self.assertIn("entradas=1", errores)
            self.assertEqual(_os.listdir(sobre), ["evidencia-ajena.txt"], "no se escribio nada")

            codigo, salida, errores = _correr(_transportar(sobre, "--forzar"))
            self.assertEqual(codigo, 0, salida + errores)
            self.assertEqual(_bytes(ajeno), b"no es mia\n", "lo que ya estaba se respeta")
            self.assertEqual(len(_os.listdir(sobre)), _PIEZAS + 1)

    def test_p129h_falla_cerrado_antes_de_escribir(self) -> None:
        """Sin regla por tramo o sin verificador no se crea la carpeta: no hay sobre a medias."""

        with _tempfile.TemporaryDirectory() as directorio:
            faltante = _os.path.join(directorio, "faltante")
            codigo, salida, errores = _correr(
                [
                    "--compuesto", _RECIBO, "--firma", _FIRMA, "--clave", _CLAVE,
                    "--capsula", faltante, "--regla", _REGLA_AB,
                ]
            )
            self.assertEqual(codigo, 1, salida + errores)
            self.assertIn("REGLA_NO_APORTADA", errores)
            self.assertFalse(_os.path.exists(faltante), "el destino no se crea si el acto no cierra")

            declarado = _os.path.join(directorio, "declarado")
            codigo, salida, errores = _correr(
                _transportar(declarado, "--verificador", _os.path.join(directorio, "no-existe.py"))
            )
            self.assertEqual(codigo, 2, salida + errores)
            self.assertIn("no existe", errores)
            self.assertFalse(_os.path.exists(declarado), "un verificador ausente no deja rastro")


    def test_p129i_el_verificador_viaja_en_el_paquete(self) -> None:
        """Un comprador que instala el paquete recibe el verificador: no hay `examples/`."""

        empacado = _os.path.join(_SRC, "protocol", "_datos", "verificar.py")
        self.assertTrue(_os.path.isfile(empacado), empacado)
        self.assertEqual(_capsula.verificador(), empacado, "sin declaracion, gana el del paquete")
        self.assertEqual(
            _bytes(empacado),
            _bytes(_VERIFICADOR),
            "el `examples/` del arbol es un enlace al mismo archivo, no una copia",
        )
        self.assertTrue(_os.path.islink(_VERIFICADOR), "una copia divergiria sin que nadie lo notara")

        with open(_os.path.join(_RAIZ, "pyproject.toml"), encoding="utf-8") as flujo:
            manifiesto = flujo.read()
        self.assertIn('protocol = ["_datos/*.py"]', manifiesto, "el wheel tiene que llevarselo")


if __name__ == "__main__":
    _unittest.main()
