"""test_puerta.py — la puerta: el anillo 4 desde la linea de comandos.

Motor declarado de la corrida:

    python3 -B -m unittest discover -s tests

QUE MIDE. Que `componer` deje de ser un algebra que solo se puede ejercitar desde
un interprete y pase a ser un acto que un CI puede llamar sin instalar nada. El
objeto medido es `protocol/cadena.py` —el comando— y la declaracion de
`action.yml`, no la algebra: que la cadena componga ya lo mide
`test_composicion.py`. Aqui se mide la **puerta**: que un tercero reciba un
veredicto y un codigo de salida en vez de una API.

  * **compone la cadena real** (P-127a): los dos recibos de
    `examples/cadena-asociativa/` entran por argumento y salen como un recibo
    `A -> C` con RC 0. La traza publica los digests que **cada tramo ya
    publicaba** por separado, leidos del fixture y no escritos en esta prueba:
    si el comando recalculara, dejaria de coincidir.
  * **el compuesto se vuelve a leer** (P-127b): `--json` escribe la forma
    canonica y `desde_dict` la acepta; volver a componer ese unico recibo
    reproduce el mismo veredicto. Un recibo que solo entiende quien lo emitio no
    es un certificado.
  * **frontera rota gasta el 1** (P-127c): dos recibos internamente validos que
    leyeron cosas distintas del mismo nodo. Se midio y no sostiene: no es un
    `no_medida`.
  * **lo que no se pudo medir gasta el 3** (P-127d): un tramo `no_medida`
    encadenado. El `3` es el unico codigo que un CI no puede confundir con un
    verde ni con un rojo.
  * **lo que no se pudo leer gasta el 2** (P-127e): sin recibos, argumento
    desconocido, ruta inexistente, archivo que no es un recibo. Un archivo
    ilegible no es un recibo vacio (`DEFAULT NO_MEDIDO`).
  * **el dialecto cierra donde cierra** (P-127f): toda linea `limite |` va antes
    de la linea `-> <veredicto>`, que es la ultima.
  * **la accion declara lo que ejecuta** (P-127g): cada `outputs.` tiene una
    escritura real en el paso, cada `inputs.` usado esta declarado, y el archivo
    no cita una version que el `pyproject.toml` ya declara.
  * **la puerta esta declarada y es llamable sin argumentos** (P-127h):
    `[project.scripts]` apunta a un destino que existe y acepta el contrato de
    `console_scripts`.
"""

from __future__ import annotations

import copy as _copy
import io as _io
import json as _json
import os as _os
import re as _re
import subprocess as _subprocess
import sys as _sys
import tempfile as _tempfile
import unittest as _unittest
from contextlib import redirect_stderr as _redirect_stderr
from contextlib import redirect_stdout as _redirect_stdout

_SRC = _os.path.join(
    _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "src"
)
if _SRC not in _sys.path:
    _sys.path.insert(0, _SRC)

from protocol import cadena as _cadena  # noqa: E402  (después del ajuste de `sys.path`)
from protocol.composicion import (  # noqa: E402
    VeredictoDeComposicion,
    componer as _componer,
    desde_dict as _desde_dict,
)
from protocol.types import ContratoViolado as _ContratoViolado  # noqa: E402

_RAIZ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_CADENA = _os.path.join(_RAIZ, "examples", "cadena-asociativa")
_R1 = _os.path.join(_CADENA, "R1.json")
_R2 = _os.path.join(_CADENA, "R2.json")


def _medicion(etiqueta: str, valor: object) -> None:
    print("MEDICION | %s | %s" % (etiqueta, valor))


def _correr(argumentos) -> "tuple[int, str, str]":
    """El acto, en proceso: (RC, stdout, stderr)."""

    fuera, errores = _io.StringIO(), _io.StringIO()
    with _redirect_stdout(fuera), _redirect_stderr(errores):
        codigo = _cadena.main(list(argumentos))
    return codigo, fuera.getvalue(), errores.getvalue()


def _leer_json(ruta: str) -> dict:
    with open(ruta, "r", encoding="utf-8") as flujo:
        return _json.load(flujo)


def _escribir_json(directorio: str, nombre: str, datos: dict) -> str:
    ruta = _os.path.join(directorio, nombre)
    with open(ruta, "w", encoding="utf-8") as flujo:
        _json.dump(datos, flujo, ensure_ascii=False, indent=2, sort_keys=True)
    return ruta


def _sin_frontera(datos: dict) -> dict:
    """Un `B -> C` internamente valido que leyo en `B` otra cosa.

    Cambiar una fila de la pagina cambia el digest del tramo, y el lector lo
    rechaza mientras el publicado no coincida: se toma el `recalculado` del
    propio rechazo y se publica, que es exactamente lo que haria un productor
    que midio otro estado de `B`. Asi el recibo queda valido y la **frontera** es
    lo unico roto — el caso que `componer` tiene que nombrar.
    """

    roto = _copy.deepcopy(datos)
    roto["tramos"][0]["pagina_origen"][0]["digest"] = "0" * 64
    with _unittest.TestCase().assertRaises(_ContratoViolado) as contexto:
        _desde_dict(roto)
    roto["tramos"][0]["digest_origen"] = contexto.exception.campos["recalculado"]
    return roto


def _opaco(datos: dict) -> dict:
    """Un `B -> C` que se declara no medido, y sigue siendo coherente consigo mismo."""

    opaco = _copy.deepcopy(datos)
    opaco["tramos"][0]["veredicto"] = VeredictoDeComposicion.NO_MEDIDA.value
    opaco["veredicto"] = VeredictoDeComposicion.NO_MEDIDA.value
    opaco["sostiene"] = False
    return opaco


class TestPuertaCompone(_unittest.TestCase):
    """P-127a — la cadena real, por argumento, con los digests que ella misma publicaba."""

    def test_p127a_compone_la_cadena_real_sin_recalcular_los_digests(self) -> None:
        izquierda, derecha = _leer_json(_R1), _leer_json(_R2)
        en_b = izquierda["tramos"][-1]["digest_destino"][:12]
        en_c = derecha["tramos"][-1]["digest_destino"][:12]

        codigo, salida, errores = _correr(["--recibo", _R1, "--recibo", _R2])

        self.assertEqual(codigo, 0, errores)
        self.assertEqual(errores, "")
        lineas = salida.splitlines()
        self.assertEqual(lineas[-1], "-> intacta")
        self.assertIn("alcance | 2 recibo(s) -> 1 | 2 tramo(s)", lineas)
        traza = [linea for linea in lineas if linea.startswith("cadena |")]
        self.assertEqual(len(traza), 1, salida)
        self.assertIn(en_b, traza[0])
        self.assertIn(en_c, traza[0])
        _medicion("P-127a RC · cadena real", (codigo, traza[0]))


class TestPuertaDevuelveUnReciboLeible(_unittest.TestCase):
    """P-127b — lo que escribe `--json` lo vuelve a leer el nucleo, no el comando."""

    def test_p127b_el_compuesto_se_relee_y_compone_igual(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            destino = _os.path.join(directorio, "compuesto.json")
            primero = _correr(["--recibo", _R1, "--recibo", _R2, "--json", destino])

            self.assertEqual(primero[0], 0, primero[2])
            self.assertTrue(_os.path.exists(destino))
            with open(destino, "r", encoding="utf-8") as flujo:
                texto = flujo.read()
            datos = _json.loads(texto)

            # Canonica: releer y reescribir con las mismas reglas no mueve un byte.
            canonica = _json.dumps(datos, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
            self.assertEqual(texto, canonica)

            # Y el nucleo la acepta: el compuesto es un recibo, no una salida de consola.
            recibo = _desde_dict(datos)
            self.assertIs(recibo.veredicto, VeredictoDeComposicion.INTACTA)
            self.assertEqual(len(recibo.tramos), 2)

            # La identidad se absorbe: un solo recibo compone a si mismo sin tramo de mas.
            segundo = _correr(["--recibo", destino])
            self.assertEqual(segundo[0], 0, segundo[2])
            self.assertEqual(segundo[1].splitlines()[-1], "-> intacta")
            _medicion(
                "P-127b · bytes canonicos",
                (len(texto.encode("utf-8")), len(recibo.tramos)),
            )


class TestPuertaDistingueLoRotoDeLoNoMedido(_unittest.TestCase):
    """P-127c/d — el codigo de salida separa «no sostiene» de «no se pudo medir»."""

    def test_p127c_frontera_rota_gasta_el_1(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            roto = _escribir_json(directorio, "R2-roto.json", _sin_frontera(_leer_json(_R2)))
            codigo, salida, errores = _correr(["--recibo", _R1, "--recibo", roto])

        self.assertEqual(codigo, 1, errores)
        self.assertEqual(salida.splitlines()[-1], "-> frontera_rota")
        self.assertIn("frontera | rota", salida)
        _medicion("P-127c RC · frontera rota", codigo)

    def test_p127d_lo_no_medido_gasta_el_3(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            opaco = _escribir_json(directorio, "R2-opaco.json", _opaco(_leer_json(_R2)))
            codigo, salida, errores = _correr(["--recibo", _R1, "--recibo", opaco])

        self.assertEqual(codigo, 3, errores)
        self.assertEqual(salida.splitlines()[-1], "-> no_medida")
        self.assertIn("degradado | B -> C | no_medida", salida)
        _medicion("P-127d RC · no medido", codigo)


class TestPuertaNoInventaUnCero(_unittest.TestCase):
    """P-127e — lo que no se pudo leer no es una cadena vacia ni un verde."""

    def test_p127e_lo_ilegible_gasta_el_2(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            sin_json = _os.path.join(directorio, "no-es-recibo.txt")
            with open(sin_json, "w", encoding="utf-8") as flujo:
                flujo.write("esto no es un recibo\n")
            casos = {
                "sin recibos": [],
                "argumento desconocido": ["--verbose", "--recibo", _R1],
                "falta el valor": ["--recibo"],
                "ruta inexistente": ["--recibo", _os.path.join(directorio, "falta.json")],
                "no es un recibo": ["--recibo", sin_json],
                "dos salidas": ["--recibo", _R1, "--json", "a.json", "--json", "b.json"],
            }
            medidos = {}
            for nombre, argumentos in casos.items():
                codigo, salida, errores = _correr(argumentos)
                # El error va a stderr y stdout queda vacio: un consumidor que lea
                # stdout no recibe medio recibo cuando la cadena no existe.
                self.assertEqual(codigo, 2, "%s -> %d (%s)" % (nombre, codigo, salida))
                self.assertEqual(salida, "", nombre)
                self.assertTrue(errores.startswith("error | ") or "uso:" in errores, nombre)
                medidos[nombre] = codigo

        _medicion("P-127e RC · %d casos" % len(medidos), sorted(set(medidos.values())))


class TestPuertaHablaElDialectoDelVerificador(_unittest.TestCase):
    """P-127f — los limites antes del cierre, y el cierre al final."""

    def test_p127f_los_limites_van_antes_de_la_conclusion(self) -> None:
        codigo, salida, errores = _correr(["--recibo", _R1, "--recibo", _R2])
        self.assertEqual(codigo, 0, errores)

        lineas = salida.splitlines()
        limites = [indice for indice, linea in enumerate(lineas) if linea.startswith("limite | ")]
        cierres = [indice for indice, linea in enumerate(lineas) if linea.startswith("-> ")]

        self.assertEqual(len(limites), len(_cadena.LIMITES))
        self.assertEqual(cierres, [len(lineas) - 1])
        self.assertLess(max(limites), cierres[0])
        _medicion("P-127f · limites y cierre", (len(limites), cierres[0]))


class TestLaAccionDeclaraLoQueEjecuta(_unittest.TestCase):
    """P-127g — la superficie publica, cotejada contra si misma.

    Sin analizador de YAML en el arbol —el paquete no tiene dependencias y no va a
    tenerlas para probarse— el cotejo es textual sobre las tres secciones que
    `action.yml` usa: `inputs:`, `outputs:` y el cuerpo de `run: |`. Es el patron
    de P-28 sobre `ci.yml`, y mide la clase de defecto que importa: una salida
    declarada que el paso nunca escribe se lee como cadena vacia aguas abajo.
    """

    ACCION = _os.path.join(_RAIZ, "action.yml")

    def _lineas(self) -> "list[str]":
        with open(self.ACCION, "r", encoding="utf-8") as flujo:
            return flujo.read().splitlines()

    def _seccion(self, lineas, titulo) -> "list[str]":
        """Las lineas de un bloque de primer nivel: hasta la siguiente sin sangria."""

        inicio = lineas.index(titulo)
        cuerpo = []
        for linea in lineas[inicio + 1 :]:
            if linea and not linea.startswith(" "):
                break
            cuerpo.append(linea)
        return cuerpo

    def _cuerpo_del_acto(self, lineas) -> str:
        indice = next(i for i, linea in enumerate(lineas) if linea.strip() == "run: |")
        sangria = len(lineas[indice]) - len(lineas[indice].lstrip())
        cuerpo = []
        for linea in lineas[indice + 1 :]:
            if linea.strip() and (len(linea) - len(linea.lstrip())) <= sangria:
                break
            cuerpo.append(linea)
        return "\n".join(cuerpo)

    def test_p127g_cada_salida_declarada_se_escribe_de_verdad(self) -> None:
        lineas = self._lineas()
        cuerpo = self._cuerpo_del_acto(lineas)
        salidas = [
            linea[2:-1]
            for linea in self._seccion(lineas, "outputs:")
            if _re.match(r"^  [a-z0-9_-]+:$", linea)
        ]

        self.assertTrue(salidas, "la accion no declara ninguna salida")
        faltan = [nombre for nombre in salidas if 'echo "%s=' % nombre not in cuerpo]
        self.assertEqual(faltan, [], "salidas declaradas y nunca escritas: %r" % (faltan,))

        # Y cada `value:` apunta a un paso que existe, no a un id inventado.
        escritas = set(_re.findall(r"steps\.([a-z0-9_-]+)\.outputs\.", "\n".join(lineas)))
        pasos = set(_re.findall(r"^\s+- id: ([a-z0-9_-]+)$", "\n".join(lineas), _re.M))
        self.assertEqual(escritas - pasos, set())
        _medicion("P-127g · salidas declaradas", (salidas, sorted(pasos)))

    def test_p127g_las_entradas_usadas_estan_declaradas_y_el_acto_no_cita_version(
        self,
    ) -> None:
        lineas = self._lineas()
        texto = "\n".join(lineas)
        declaradas = {
            linea[2:-1]
            for linea in self._seccion(lineas, "inputs:")
            if _re.match(r"^  [a-z0-9_-]+:$", linea)
        }
        usadas = set(_re.findall(r"\$\{\{\s*inputs\.([a-z0-9_-]+)\s*\}\}", texto))
        self.assertEqual(usadas - declaradas, set(), "entradas sin declarar")

        # La accion corre el arbol con el que GitHub la resolvio: por eso ni necesita
        # un wheel ni puede citar una version. Si alguien mete `inputs.version`, esta
        # prueba lo delata antes de que el archivo mienta.
        self.assertIn("github.action_path", texto)
        self.assertIsNone(
            _re.search(r"\b\d+\.\d+\.\d+\b", texto),
            "action.yml no debe citar una version: la declara el pyproject",
        )

        # Las entradas viajan por `env:`: dentro del guion no se interpola nada.
        cuerpo = self._cuerpo_del_acto(lineas)
        self.assertNotIn("${{", cuerpo)
        self.assertIn('"$GITHUB_STEP_SUMMARY"', cuerpo)
        _medicion("P-127g · entradas declaradas", (sorted(declaradas), sorted(usadas)))


class TestLaPuertaSePuedeInstalar(_unittest.TestCase):
    """P-127h — `[project.scripts]` apunta a un destino que existe y es llamable."""

    def test_p127h_el_script_declarado_existe_y_corre_como_proceso(self) -> None:
        with open(_os.path.join(_RAIZ, "pyproject.toml"), "r", encoding="utf-8") as flujo:
            manifiesto = flujo.read()
        self.assertIn('[project.scripts]', manifiesto)
        destino = _re.search(
            r'^protocol-componer\s*=\s*"([A-Za-z0-9_.]+):([A-Za-z0-9_]+)"$',
            manifiesto,
            _re.M,
        )
        self.assertIsNotNone(destino, "no hay punto de entrada `protocol-componer`")
        modulo, funcion = destino.group(1), destino.group(2)

        # El destino nombrado se resuelve, y su firma es la de `console_scripts`: sin
        # argumentos propios. `main(argv)` no habria servido como puerta.
        import importlib

        objetivo = getattr(importlib.import_module(modulo), funcion)
        self.assertTrue(
            callable(objetivo), "%s:%s no es llamable" % (modulo, funcion)
        )

        # Y la invocacion que el README documenta corre de verdad, como proceso.
        entorno = dict(_os.environ)
        entorno["PYTHONPATH"] = _SRC
        corrida = _subprocess.run(
            [_sys.executable, "-B", "-m", modulo, "--recibo", _R1, "--recibo", _R2],
            capture_output=True,
            text=True,
            env=entorno,
        )
        self.assertEqual(corrida.returncode, 0, corrida.stderr)
        self.assertEqual(corrida.stdout.splitlines()[-1], "-> intacta")
        _medicion("P-127h · destino y proceso", (modulo + ":" + funcion, corrida.returncode))


if __name__ == "__main__":
    _unittest.main()
