"""test_cadena_real.py — P-125: la cadena compone sobre un sujeto que no es nuestro.

QUE MIDE. `examples/cadena-real/` es la misma forma que
`examples/cadena-asociativa/` —dos actos, dos firmas, una frontera— pero el nodo
compartido no lo fabricamos nosotros: son tres etiquetas consecutivas de
`psf/requests` (`v2.32.0 -> v2.32.1 -> v2.32.2`), medidas fuera del arbol. La
prueba de que la forma no era un dibujo es que mide bytes ajenos.

  * **viaja y cierra** (P-125a): catorce archivos —el verificador, dos trios
    firmados, un certificado de relevo, dos reglas, las tres paginas y el
    atador— copiados a un directorio ajeno contestan `-> cierra` con RC 0 y
    `frontera de cadena | continua`, con dos claves publicas **distintas**. El
    tercer `limite |` —la firma dice quien emitio, no que dijera la verdad—
    viaja una vez por eslabon, y se cuenta.
  * **el nodo compartido se recalcula desde la pagina que viaja** (P-125b): el
    `sha256` del archivo `v2.32.1.txt` es el `digest_destino` del eslabon 1 y el
    `digest_origen` del eslabon 2. El empalme no se cree de ningun campo: se
    recalcula sobre un archivo que el comprador tiene en la mano.
  * **la regla dice cuanto cambia y se comprueba** (P-125c): comparar las dos
    paginas da 1 archivo cambiado en el salto 1 y 2 en el salto 2, que es lo que
    las reglas declaran. Prosa falsable, no prosa.
  * **se reproduce** (P-125d): la receta commiteada reemite los seis archivos en
    un directorio temporal y son identicos byte a byte.
  * **el salto omitido no enlaza** (P-125e): un segundo eslabon emitido sobre
    `v2.32.0=v2.32.2` da `NO ENLAZA` y RC 1, con el primer eslabon cerrando.
  * **la autoria por eslabon se mide** (P-125f): un byte de `R2.firma` da
    `divergente` y RC 1 sin tocar la firma del primero.
  * **el atador** (P-125g): `comprobar.py` nombra las cuatro clases de fallo
    sobre un arbol de verdad, y `--reemitir` imprime la pagina sin escribir.
  * **el punto ciego declarado, ejercido** (P-125i): un falsificador que controla
    los dos archivos deja el nombre igual y la pagina compartida forjada igual en
    las dos puntas. La frontera imprime `continua` —es ciega, como su limite
    declara— pero las dos firmas dan `REFUTA` y el agregado `divergente | sostiene
    no`, RC 1. La ceguera no se propaga.
  * **el nombre igual no compra el enlace** (P-125j): la misma pagina tocada en
    una sola punta, con el nombre intacto, da `ROTA` y RC 1 — el empalme se mide
    sobre bytes recalculados, no sobre la etiqueta que el emisor escribio.
  * **la autoria se cuenta, no se supone** (P-125l): la cadena publica
    `autoria | 2 claves en 2 eslabones` con las mismas etiquetas que imprime cada
    eslabon, para que una firma se pueda seguir de una linea a otra. Dos firmas
    validas no son dos partes; que aqui las claves sean dos es lo que la linea
    mide. El complemento —una sola clave en dos eslabones— lo mide P-118a sobre
    su cadena de semilla unica, y el formato del archivo de clave no compra una
    segunda mano.

  * **el relevo se declara y se ata** (P-126a..f): la cadena publica
    `rotacion | declarada | k1 -> k2 | nodo ... | frontera ... | fecha ...` con el
    certificado que firma la clave **que se iba**, y refuta con RC 1 las tres
    formas de falsearlo: que se firme a si misma la que llega (P-126b), que se
    mude a la frontera de otro enlace (P-126d) y que se le cambie un caracter
    hexadecimal (P-126c). Sin `--rotacion` el informe es byte a byte el de antes
    (P-126e): la sucesion se anade, no se supone.

LO QUE ESTAS PRUEBAS NO MIDEN. Que las paginas commiteadas sean de verdad las de
`psf/requests` en esas etiquetas: eso exige el arbol de tercero y aqui no viaja
—por eso existe `comprobar.py`, y por eso P-125g mide el instrumento, no el
sujeto—. Que el nodo intermedio hiciera su trabajo: el recibo no lleva reloj. Ni
la estructura del codigo auditado: `platino-scan` mide ciclos y sobre estas tres
etiquetas devuelve RC 1; ese objeto se mide aparte y no se sella aqui.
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
import unicodedata as _unicodedata
import unittest as _unittest
from typing import Dict, Tuple

_RAIZ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_SRC = _os.path.join(_RAIZ, "src")
if _SRC not in _sys.path:
    _sys.path.insert(0, _SRC)

from protocol.firma import firmar as _firmar  # noqa: E402
_CADENA = _os.path.join(_RAIZ, "examples", "cadena-real")
_VERIFICADOR = _os.path.join(_RAIZ, "examples", "verificar_recibo_externo.py")
_EMISOR = _os.path.join(_RAIZ, "examples", "emitir_recibo.py")

#: Lo que viaja al comprador: verificador, dos trios, el certificado de relevo,
#: dos reglas, tres paginas y el atador. El arbol de `psf/requests` no viaja.
_VIAJA = (
    "R1.json", "R1.firma", "R1.pub",
    "R2.json", "R2.firma", "R2.pub",
    "rotacion-v2.32.1.json",
    "regla-v2.32.0-v2.32.1.txt", "regla-v2.32.1-v2.32.2.txt",
    "v2.32.0.txt", "v2.32.1.txt", "v2.32.2.txt",
    "comprobar.py",
)

#: Lo que la receta deriva: los dos trios, el certificado de relevo, y nada mas.
_DERIVA = ("R1.json", "R1.firma", "R1.pub", "R2.json", "R2.firma", "R2.pub",
           "rotacion-v2.32.1.json")

#: El certificado de relevo que firma la clave del primer eslabon.
_ROTACION = "rotacion-v2.32.1.json"

#: La semilla del primer eslabon (vector de prueba RFC 8032 §7.1): la unica que
#: puede declarar el relevo. La segunda sirve para probar la auto-coronacion.
_SEMILLA_1 = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
_SEMILLA_2 = "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb"

#: Los dos eslabones, en el orden de la cadena.
_REGLAS = ("regla-v2.32.0-v2.32.1.txt", "regla-v2.32.1-v2.32.2.txt")


def _correr(*argumentos: str, cwd: str, limpio: bool = True) -> Tuple[int, str]:
    """Corre un script como lo correria un tercero: fuera del arbol y sin entorno."""

    entorno = {} if limpio else None
    corrida = _subprocess.run(
        [_sys.executable, "-B"] + list(argumentos),
        cwd=cwd,
        env=entorno,
        stdout=_subprocess.PIPE,
        stderr=_subprocess.STDOUT,
        text=True,
    )
    return corrida.returncode, corrida.stdout


def _recibido(directorio: str) -> str:
    """Deja en `directorio` exactamente lo que el comprador recibe de esta cadena."""

    for nombre in _VIAJA:
        _shutil.copy2(_os.path.join(_CADENA, nombre), _os.path.join(directorio, nombre))
    _shutil.copy2(_VERIFICADOR, _os.path.join(directorio, "verificar_recibo_externo.py"))
    return directorio


def _verificar(directorio: str, *, cadena: str = "R1.json,R2.json",
               claves: str = "R1.pub,R2.pub",
               firmas: str = "R1.firma,R2.firma",
               rotacion: str = "") -> Tuple[int, str]:
    argumentos = ["verificar_recibo_externo.py", "--cadena", cadena, "--clave", claves,
                  "--firma", firmas]
    for regla in _REGLAS:
        argumentos.extend(["--regla", regla])
    if rotacion:
        argumentos.extend(["--rotacion", rotacion])
    return _correr(*argumentos, cwd=directorio)


def _filas(nombre: str) -> Dict[str, str]:
    """Lee una pagina como `{ruta: digest}`, sin creerle nada al lector del corpus."""

    filas: Dict[str, str] = {}
    with _io.open(_os.path.join(_CADENA, nombre), encoding="utf-8") as flujo:
        for linea in flujo:
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            digest, ruta = linea.split("  ", 1)
            filas[ruta] = digest
    return filas


def _leer_json(ruta: str) -> dict:
    with _io.open(ruta, encoding="utf-8") as flujo:
        return _json.load(flujo)


def _digest(ruta: str) -> str:
    with open(ruta, "rb") as flujo:
        return _hashlib.sha256(flujo.read()).hexdigest()


#: La forma canonica de una pagina, reescrita aqui y no importada del verificador:
#: dos modulos que importan el mismo patron siempre coinciden, y esa coincidencia
#: seria una tautologia en lugar de una medicion.
_FORMATO_PAGINA = "%s  %s\n"


def _digest_pagina(filas: list) -> str:
    """`sha256` de una pagina en el orden recibido, como la recalcula el verificador."""

    texto = "".join(_FORMATO_PAGINA % (fila["digest"], fila["ruta"]) for fila in filas)
    return _hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _alterar(filas: list) -> list:
    """Copia una pagina con un byte distinto en la primera fila: mismo numero de filas, mismo orden."""

    copia = _json.loads(_json.dumps(filas))
    primero = copia[0]["digest"]
    copia[0]["digest"] = ("0" if primero[0] != "0" else "1") + primero[1:]
    return copia


def _forja_consistente(directorio: str, nodo: str) -> str:
    """Toca la frontera en **las dos** puntas y corrige los declarados. Devuelve el digest forjado.

    Es lo que haria un falsificador que controla los dos archivos y quiere que
    cada eslabon cuadre consigo mismo: la pagina compartida cambia igual en el
    destino del eslabon 1 y en el origen del 2, y cada `digest_origen` /
    `digest_destino` declarado se reescribe al valor nuevo. El nombre no cambia.
    """

    recibos = [_leer_json(_os.path.join(directorio, ruta)) for ruta in ("R1.json", "R2.json")]
    if recibos[0]["tramos"][0]["destino"] != nodo or recibos[1]["tramos"][0]["origen"] != nodo:
        raise AssertionError("la premisa de la forja no se cumple: la frontera no es %r" % nodo)
    forjada = _alterar(recibos[0]["tramos"][0]["pagina_destino"])
    forjado = _digest_pagina(forjada)
    recibos[0]["tramos"][0]["pagina_destino"] = _json.loads(_json.dumps(forjada))
    recibos[0]["tramos"][0]["digest_destino"] = forjado
    recibos[1]["tramos"][0]["pagina_origen"] = _json.loads(_json.dumps(forjada))
    recibos[1]["tramos"][0]["digest_origen"] = forjado
    for ruta, recibo in zip(("R1.json", "R2.json"), recibos):
        with _io.open(_os.path.join(directorio, ruta), "w", encoding="utf-8") as flujo:
            _json.dump(recibo, flujo)
    return forjado


def _forja_una_punta(directorio: str) -> None:
    """Toca solo `R2.tramos[0].pagina_origen` y deja su declarado intacto: el eslabon diverge de si."""

    ruta = _os.path.join(directorio, "R2.json")
    recibo = _leer_json(ruta)
    recibo["tramos"][0]["pagina_origen"] = _alterar(recibo["tramos"][0]["pagina_origen"])
    with _io.open(ruta, "w", encoding="utf-8") as flujo:
        _json.dump(recibo, flujo)


class TestCadenaReal(_unittest.TestCase):
    """P-125 — dos actos sobre `psf/requests` y una frontera medida en bytes ajenos."""

    def test_p125a_catorce_archivos_bastan_para_cerrar_la_cadena(self) -> None:
        """La cadena verifica con `env -i` lejos del arbol, y son catorce archivos."""

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            self.assertEqual(
                sorted(_os.listdir(directorio)),
                sorted(list(_VIAJA) + ["verificar_recibo_externo.py"]),
                "lo que viaja son catorce archivos: verificador, dos trios, el "
                "certificado de relevo, dos reglas, tres paginas y el atador",
            )
            self.assertFalse(
                _os.path.exists(_os.path.join(directorio, "src")),
                "el arbol de psf/requests no viaja: atarlo es el acto de comprobar.py",
            )
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 0, salida)
            self.assertIn("eslabon | 1 de 2 | v2.32.0 -> v2.32.1 | 1 tramo(s) | cierra", salida)
            self.assertIn("eslabon | 2 de 2 | v2.32.1 -> v2.32.2 | 1 tramo(s) | cierra", salida)
            self.assertIn("frontera de cadena | continua | v2.32.1 | ", salida)
            self.assertIn("cadena | 2 eslabones | 1 enlace(s) | 0 sin medir | veredicto intacta", salida)
            self.assertIn("-> cierra", salida)
            # Dos emisores distintos: es lo que una auditoria recurrente necesita.
            self.assertIn("firma | valida | clave d75a980182b1", salida)
            self.assertIn("firma | valida | clave 3d4017c3e843", salida)
            # El tercer limite viaja en la cadena y en cada eslabon. Sin lector,
            # un refactor que adelgace el informe lo borra y nada se pone rojo.
            self.assertEqual(
                salida.count("limite | la firma dice quien emitio estos bytes"), 2, salida)
            _sys.stderr.write("MEDICION | P-125a RC | cadena real de catorce archivos | %d\n" % codigo)

    def test_p125b_el_nodo_compartido_se_recalcula_desde_la_pagina_que_viaja(self) -> None:
        """El empalme no se cree de ningun campo: es el `sha256` de `v2.32.1.txt`.

        Es la diferencia con `cadena-asociativa`, donde el nodo lo fabricamos
        nosotros. Aqui el nodo es un archivo que el comprador tiene en la mano, y
        el recibo declara `frontera` nula en los dos eslabones porque ninguno
        tiene empalme interior: la frontera solo existe para quien los junta.
        """

        pagina = _digest(_os.path.join(_CADENA, "v2.32.1.txt"))
        primero = _leer_json(_os.path.join(_CADENA, "R1.json"))
        segundo = _leer_json(_os.path.join(_CADENA, "R2.json"))
        self.assertIsNone(primero["frontera"])
        self.assertIsNone(segundo["frontera"])
        self.assertEqual(primero["tramos"][0]["digest_destino"], pagina,
                         "el eslabon 1 ya no acaba donde acaba la pagina que viaja")
        self.assertEqual(segundo["tramos"][0]["digest_origen"], pagina,
                         "el eslabon 2 ya no empieza donde empieza la pagina que viaja")
        self.assertEqual(primero["tramos"][0]["destino"], "v2.32.1")
        self.assertEqual(segundo["tramos"][0]["origen"], "v2.32.1")
        self.assertNotEqual(primero["tramos"][0]["digest_origen"], pagina,
                            "un eslabon que empieza y acaba en el mismo nodo no mide nada")
        _sys.stderr.write("MEDICION | P-125b | nodo compartido = sha256 de la pagina | 2 iguales\n")

    def test_p125c_la_regla_declara_el_cambio_y_la_pagina_lo_comprueba(self) -> None:
        """Cada regla dice cuantos archivos cambian; las paginas lo contestan solas.

        Sin esto la regla seria una frase: «en el salto cambia 1 de 18». Se
        compara fila a fila y se exige exactamente eso, y el nombre del archivo
        que cambia, para que un salto que moviera otra cosa no pasara por el
        mismo numero.
        """

        nodos = [_filas("v2.32.0.txt"), _filas("v2.32.1.txt"), _filas("v2.32.2.txt")]
        for filas in nodos:
            self.assertEqual(len(filas), 18, "el universo de la regla son 18 archivos .py")
        self.assertEqual(list(nodos[0]), list(nodos[1]), "el salto 1 cambio el conjunto de rutas")
        self.assertEqual(list(nodos[1]), list(nodos[2]), "el salto 2 cambio el conjunto de rutas")
        cambian = [
            [ruta for ruta in nodos[i] if nodos[i][ruta] != nodos[i + 1][ruta]]
            for i in (0, 1)
        ]
        self.assertEqual(cambian[0], ["src/requests/__version__.py"])
        self.assertEqual(sorted(cambian[1]),
                         ["src/requests/__version__.py", "src/requests/adapters.py"])
        for regla_nombre, rutas, frase in zip(
            _REGLAS,
            cambian,
            ("cambia 1 de 18 archivos", "cambian 2 de 18 archivos"),
        ):
            with _io.open(_os.path.join(_CADENA, regla_nombre), encoding="utf-8") as flujo:
                regla = flujo.read()
            self.assertIn(frase, regla, "la regla %s ya no declara el cambio medido" % regla_nombre)
        _sys.stderr.write("MEDICION | P-125c | cambios por salto | 1 de 18 y 2 de 18\n")

    def test_p125d_la_receta_reproduce_las_siete_piezas(self) -> None:
        """Reemitir la cadena da las mismas siete piezas, byte a byte.

        Las siete incluyen el certificado de relevo: si su fecha se leyera del
        reloj, este falsador se pondria rojo manana.
        """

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
                    "%s no se reproduce: la cadena commiteada ya no describe estas paginas" % nombre,
                )
            _sys.stderr.write("MEDICION | P-125d RC | receta reproduce %d piezas | %d\n"
                              % (len(_DERIVA), codigo))

    def test_p125e_el_salto_omitido_no_enlaza(self) -> None:
        """Un segundo eslabon que salta `v2.32.1` no compone con el primero.

        Es la version comercial del fallo: alguien corta `v2.32.0` y `v2.32.2`
        y presenta un solo salto como si la historia fuera continua. El primer
        eslabon sigue cerrando —la historia certificada no se invalida— y el
        enlace nombra el nodo que falta.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            with _io.open(_os.path.join(directorio, "semilla.hex"), "w", encoding="utf-8") as flujo:
                flujo.write("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb" + "\n")
            entorno = {
                "PYTHONPATH": _os.path.join(_RAIZ, "src"),
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            corrida = _subprocess.run(
                [
                    _sys.executable, "-B", _EMISOR,
                    "--tramo", "v2.32.0=v2.32.2",
                    "--paginas", "v2.32.0.txt,v2.32.2.txt",
                    "--regla", _REGLAS[0],
                    "--salida", "R2.json",
                    "--semilla", "semilla.hex",
                    "--firma-salida", "R2.firma",
                    "--clave-salida", "R2.pub",
                ],
                cwd=directorio,
                env=entorno,
                stdout=_subprocess.PIPE,
                stderr=_subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(corrida.returncode, 0, corrida.stdout)
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("eslabon | 1 de 2 | v2.32.0 -> v2.32.1 | 1 tramo(s) | cierra", salida)
            self.assertIn(
                "frontera de cadena | NO ENLAZA | el eslabon 1 acaba en v2.32.1 "
                "y el 2 empieza en v2.32.0",
                salida,
            )
            self.assertIn("veredicto frontera_rota | sostiene no", salida)
            self.assertIn("-> no cierra", salida)
            _sys.stderr.write("MEDICION | P-125e RC | salto omitido sobre sujeto ajeno | %d\n" % codigo)

    def test_p125f_un_byte_de_la_firma_del_segundo_eslabon_no_cierra(self) -> None:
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
            self.assertIn("eslabon | 1 de 2 | v2.32.0 -> v2.32.1 | 1 tramo(s) | cierra", salida)
            self.assertIn("veredicto divergente | sostiene no", salida)
            self.assertIn("-> no cierra", salida)
            _sys.stderr.write("MEDICION | P-125f RC | firma del eslabon 2 mutada | %d\n" % codigo)

    def test_p125i_la_frontera_es_ciega_si_el_nombre_y_la_pagina_coinciden(self) -> None:
        """El punto ciego declarado, ejercido: la frontera dice `continua` y aun asi no cierra.

        Es el unico caso que el verificador imprime como limite —«es ciega solo
        cuando la pagina y el nombre coinciden»— y hasta ahora ninguna prueba lo
        recorria. El falsificador controla **los dos** archivos: deja el nombre
        `v2.32.1` en las dos puntas, mete la misma fila alterada en
        `R1.tramos[0].pagina_destino` y en `R2.tramos[0].pagina_origen`, y corrige
        los declarados para que cada eslabon cuadre consigo mismo.

        QUE MIDE. Que la frontera de cadena **no** distingue ese caso —los bytes
        recalculados de las dos puntas coinciden, y la linea imprime `continua`
        junto a un digest que ningun recibo honesto lleva— y que la ceguera **no
        se propaga**: las dos firmas dan `REFUTA` y el agregado `divergente |
        sostiene no` con RC 1, nunca `-> cierra`. La linea de frontera es cierta
        sobre lo que mide —las dos puntas son la misma pagina—; lo que no puede
        ver es que la pagina la eligio el falsificador.

        LO QUE NO MIDE. Que la forja sea detectable sin las firmas: si el
        falsificador tuviera las dos claves privadas, re-firmaria y la cadena
        entera cerraria. Ese limite es el de `firma |` y esta impreso en la
        tercera linea `limite |` de cada corrida.
        """

        honesto = _digest(_os.path.join(_CADENA, "v2.32.1.txt"))
        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            forjado = _forja_consistente(directorio, "v2.32.1")
            self.assertNotEqual(forjado, honesto, "la forja no altero ningun byte")
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn(
                "frontera de cadena | continua | v2.32.1 | %s" % forjado[:12], salida
            )
            self.assertNotIn(honesto[:12], salida.split("frontera de cadena")[-1])
            self.assertEqual(salida.count("firma | REFUTA"), 2, salida)
            self.assertIn("veredicto divergente | sostiene no", salida)
            self.assertIn("-> no cierra", salida)
            _sys.stderr.write(
                "MEDICION | P-125i RC | frontera ciega con las dos puntas forjadas | %d\n" % codigo
            )

    def test_p125j_el_nombre_igual_no_compra_el_enlace(self) -> None:
        """Mismo nombre y una sola punta tocada: la frontera si lo ve y publica `ROTA`.

        Es la mitad complementaria de P-125i y la respuesta corta a quien crea
        que la cadena solo compara nombres. Aqui solo se altera
        `R2.tramos[0].pagina_origen` y su declarado se deja intacto, de modo que
        el eslabon 2 diverge de si mismo y la frontera nombra los dos digests.

        QUE MIDE. Que basta un byte en una punta para que el enlace se rompa con
        el nombre igual: el empalme se mide sobre bytes recalculados, no sobre la
        etiqueta que el emisor escribio.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            _forja_una_punta(directorio)
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("eslabon | 1 de 2 | v2.32.0 -> v2.32.1 | 1 tramo(s) | cierra", salida)
            self.assertIn("frontera de cadena | ROTA | v2.32.1 | el eslabon 1 dejo", salida)
            self.assertIn("veredicto frontera_rota | sostiene no", salida)
            self.assertIn("-> no cierra", salida)
            _sys.stderr.write(
                "MEDICION | P-125j RC | nombre igual, una punta tocada | %d\n" % codigo
            )


class TestRotacionDeClave(_unittest.TestCase):
    """P-126 — el relevo entre claves: lo declara la que se va, y solo vale aqui.

    QUE MIDE. `autoria |` cuenta identidades; no dice que la segunda **relevara**
    a la primera, y sin esa frase una tercera clave cualquiera puede anadir un
    eslabon y la cadena lo lee como continuacion. El certificado
    `rotacion-v2.32.1.json` es esa frase: la clave del primer eslabon firma el
    nodo y la pagina que los dos comparten, y nombra como relevo a la clave del
    segundo. El verificador la imprime como `rotacion | declarada`.

    QUE NO MIDE. La fecha: los recibos no traen reloj, asi que el certificado se
    fecha a si mismo y se publica como declarado. Ni que las dos claves esten en
    manos distintas. Las dos cosas viajan en la linea `limite |` que se cuenta
    aqui, para que un refactor que la borre ponga rojo algo.

    La forja que si se puede: la del que tiene una llave. Las tres formas
    —coronarse a si misma, mudarse a otra frontera y cambiar un caracter hex— se
    recorren en P-126b, P-126d y P-126c, y las tres devuelven RC 1.
    """

    #: El dominio con el que se firma un relevo. Se reescribe aqui, no se importa
    #: del verificador: dos modulos que leen la misma constante coinciden siempre
    #: y la coincidencia no seria una medicion.
    _DOMINIO_ROTACION = b"rotacion-de-clave/1\n"

    def _canon(self, cuerpo: Dict[str, object]) -> bytes:
        """El canon que se firma: claves ordenadas, sin espacios y sin el campo `firma`."""

        texto = _json.dumps(cuerpo, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return _unicodedata.normalize("NFC", texto).encode("utf-8")

    def _certificado(self, directorio: str, *, semilla: str = "", **cambios: object) -> str:
        """Escribe `rotacion-forjada.json` desde el certificado que viaja.

        Sin `semilla` el archivo sale con los campos cambiados y la firma
        original: es la forja del que edita el JSON a mano. Con `semilla` se
        vuelve a firmar el cuerpo, que es la forja del que tiene una llave —y la
        unica interesante, porque la firma entonces coteja—.
        """

        with _io.open(_os.path.join(_CADENA, _ROTACION), encoding="utf-8") as flujo:
            certificado = _json.load(flujo)
        certificado.update(cambios)
        if semilla:
            cuerpo = {clave: valor for clave, valor in certificado.items() if clave != "firma"}
            mensaje = self._DOMINIO_ROTACION + self._canon(cuerpo)
            certificado["firma"] = _firmar(mensaje, bytes.fromhex(semilla)).hex()
        ruta = _os.path.join(directorio, "rotacion-forjada.json")
        with _io.open(ruta, "w", encoding="utf-8") as flujo:
            _json.dump(certificado, flujo)
        return ruta

    def _mutar_un_hex(self, directorio: str) -> str:
        """Cambia un caracter de la firma del certificado y no la vuelve a firmar."""

        with _io.open(_os.path.join(_CADENA, _ROTACION), encoding="utf-8") as flujo:
            certificado = _json.load(flujo)
        firma = certificado["firma"]
        ultimo = "0" if firma[-1] != "0" else "1"
        certificado["firma"] = firma[:-1] + ultimo
        ruta = _os.path.join(directorio, "rotacion-forjada.json")
        with _io.open(ruta, "w", encoding="utf-8") as flujo:
            _json.dump(certificado, flujo)
        return ruta

    def test_p126a_la_clave_que_se_va_declara_su_relevo(self) -> None:
        """El certificado que viaja cierra: `rotacion | declarada` y RC 0."""

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            codigo, salida = _verificar(directorio, rotacion=_ROTACION)
            self.assertEqual(codigo, 0, salida)
            self.assertIn(
                "rotacion | declarada | d75a980182b1 -> 3d4017c3e843 | nodo v2.32.1 | "
                "frontera 73588f1c1f46 | fecha ",
                salida,
            )
            self.assertIn("-> cierra", salida)
            # La frontera del certificado es la que la cadena recalcula: si no
            # coincidiera, la linea no seria `declarada` sino `REFUTA`.
            self.assertIn("frontera de cadena | continua | v2.32.1 | 73588f1c1f46", salida)
            # La clausula que acota lo que se acaba de comprar, contada.
            self.assertEqual(salida.count("limite | la rotacion la firma la clave que se va"), 1, salida)
            self.assertIn("no que la fecha declarada sea cierta", salida)
            self.assertIn("ni que las dos claves esten en manos distintas", salida)
            _sys.stderr.write(
                "MEDICION | P-126a RC | relevo declarado por la clave que se va | %d\n" % codigo
            )

    def test_p126b_una_clave_no_se_corona_a_si_misma(self) -> None:
        """Firmar el relevo con la clave que **llega** no compra la sucesion.

        Es la forja obvia del que tiene una llave nueva: escribe el certificado
        con su propia clave y el nombre del que se va en el campo `desde`. La
        firma es valida —solo que de otra clave—, y el verificador lo nombra.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            forjada = self._certificado(directorio, semilla=_SEMILLA_2)
            codigo, salida = _verificar(directorio, rotacion="rotacion-forjada.json")
            self.assertEqual(codigo, 1, salida)
            self.assertIn(
                "rotacion | REFUTA | la firma la puso 3d4017c3e843, el relevo: "
                "una clave no se corona a si misma",
                salida,
            )
            self.assertIn("-> no cierra", salida)
            # Los dos eslabones siguen cerrando: el rojo es del relevo, no de la cadena.
            self.assertIn("eslabon | 1 de 2 | v2.32.0 -> v2.32.1 | 1 tramo(s) | cierra", salida)
            self.assertIn("eslabon | 2 de 2 | v2.32.1 -> v2.32.2 | 1 tramo(s) | cierra", salida)
            _sys.stderr.write(
                "MEDICION | P-126b RC | relevo firmado por la clave que llega | %d\n" % codigo
            )

    def test_p126c_un_caracter_de_la_firma_del_relevo_no_coteja(self) -> None:
        """Un caracter hexadecimal menos y el certificado deja de cotejar."""

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            self._mutar_un_hex(directorio)
            codigo, salida = _verificar(directorio, rotacion="rotacion-forjada.json")
            self.assertEqual(codigo, 1, salida)
            self.assertIn("rotacion | REFUTA | la firma no coteja con d75a980182b1", salida)
            self.assertIn("-> no cierra", salida)
            _sys.stderr.write(
                "MEDICION | P-126c RC | un caracter hex en la firma del relevo | %d\n" % codigo
            )

    def test_p126d_el_relevo_no_se_muda_a_otra_frontera(self) -> None:
        """Re-firmar el relevo con la clave que se va no lo muda de enlace.

        Es la forja que la firma sola no ataja: aqui **si** firma la clave que se
        va —la firma coteja— y aun asi el certificado no vale, porque ata otra
        pagina. Sin esta atadura, un certificado emitido para una transicion
        serviria para cualquier otra cadena del mismo par de claves.
        """

        otra_pagina = _digest(_os.path.join(_CADENA, "v2.32.2.txt"))
        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            self._certificado(directorio, semilla=_SEMILLA_1, frontera=otra_pagina)
            codigo, salida = _verificar(directorio, rotacion="rotacion-forjada.json")
            self.assertEqual(codigo, 1, salida)
            self.assertIn(
                "rotacion | REFUTA | ata la frontera %s y este enlace entrega 73588f1c1f46"
                % otra_pagina[:12],
                salida,
            )
            self.assertIn("-> no cierra", salida)

            # El mismo corte por el nombre: nodo de otro salto, firma legitima.
            self._certificado(directorio, semilla=_SEMILLA_1, nodo="v2.32.2")
            codigo, salida = _verificar(directorio, rotacion="rotacion-forjada.json")
            self.assertEqual(codigo, 1, salida)
            self.assertIn(
                "rotacion | REFUTA | ata el nodo v2.32.2 y este enlace entrega v2.32.1", salida
            )
            _sys.stderr.write(
                "MEDICION | P-126d RC | relevo mudado de frontera y de nodo | 1/1\n"
            )

    def test_p126e_sin_certificado_el_informe_es_el_de_antes(self) -> None:
        """La ausencia de relevo no cambia una linea: se anade, no se supone.

        Y el `-` explicito —«este enlace no declara relevo»— es la misma cosa, que
        es lo que permite declararlo en una cadena de tres eslabones donde solo
        uno rota.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            sin, salida_sin = _verificar(directorio)
            guion, salida_guion = _verificar(directorio, rotacion="-")
            self.assertEqual(sin, 0, salida_sin)
            self.assertEqual(salida_guion, salida_sin, "el guion no es lo mismo que el silencio")
            self.assertNotIn("rotacion |", salida_sin)
            self.assertEqual(
                salida_sin.count("limite | la firma dice quien emitio estos bytes"), 2, salida_sin)
            self.assertIn("autoria | 2 claves en 2 eslabones", salida_sin)
            _sys.stderr.write(
                "MEDICION | P-126e | sin relevo el informe no cambia | %d lineas\n"
                % len(salida_sin.splitlines())
            )

    def test_p126f_un_certificado_por_enlace_y_bien_formado(self) -> None:
        """Un certificado de mas, o con la firma a medias, no se lee: RC 2.

        No medir no es refutar: un archivo que no se puede leer se declara
        `entrada-invalida`, nunca se cuenta como cero.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            codigo, salida = _verificar(directorio, rotacion="%s,-" % _ROTACION)
            self.assertEqual(codigo, 2, salida)
            self.assertIn("rotacion", salida)
            self.assertIn("entrada-invalida", salida)

            with _io.open(_os.path.join(directorio, _ROTACION), encoding="utf-8") as flujo:
                certificado = _json.load(flujo)
            certificado["firma"] = certificado["firma"][:64]
            with _io.open(_os.path.join(directorio, "corta.json"), "w", encoding="utf-8") as flujo:
                _json.dump(certificado, flujo)
            codigo, salida = _verificar(directorio, rotacion="corta.json")
            self.assertEqual(codigo, 2, salida)
            self.assertIn("firma ilegible", salida)
            _sys.stderr.write("MEDICION | P-126f RC | certificado de mas y firma corta | 2/2\n")

    def test_p126g_el_relevo_roto_no_tapa_el_eslabon_refutado(self) -> None:
        """Dos rojos a la vez: manda el peor del orden declarado, no el ultimo escrito.

        La forja consistente de P-125i —las dos puntas tocadas, la frontera ciega—
        deja las dos firmas en `REFUTA` y el agregado en `divergente`. Con el
        relevo declarado, esa misma forja rompe tambien el certificado —ata una
        frontera que ya no es la del enlace—, y el agregado no puede bajar a
        `suplantada`: `divergente` es peor en `UBICACION.md` §4, y un veredicto
        leve que tape uno peor es el falso verde en la direccion peligrosa.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            forjado = _forja_consistente(directorio, "v2.32.1")
            codigo, salida = _verificar(directorio, rotacion=_ROTACION)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("frontera de cadena | continua | v2.32.1 | %s" % forjado[:12], salida)
            self.assertIn("rotacion | REFUTA |", salida)
            self.assertEqual(2, salida.count("firma | REFUTA"), salida)
            self.assertIn("veredicto divergente | sostiene no", salida)
            self.assertNotIn("veredicto suplantada", salida)
            _sys.stderr.write(
                "MEDICION | P-126g | dos rojos, manda divergente | %d\n" % codigo
            )


class TestAtadorDePaginaAArbol(_unittest.TestCase):
    """P-125g — `comprobar.py`: el unico acto que mira bytes de tercero.

    QUE MIDE. Que las cuatro clases de fallo se nombren sobre un arbol con los
    bytes delante: `sobra` —la exclusion silenciosa, recortar el denominador sin
    decirlo—, `diverge`, `falta` y `fuera`, cada una con RC 1. Y que
    `--reemitir` imprima la pagina del arbol sin escribir un solo archivo.

    LO QUE NO MIDE. Que las paginas commiteadas sean las de `psf/requests`: para
    eso hace falta el arbol de tercero, que no viaja. El universo se imita con
    dieciocho rutas bajo `src/requests/`, que es lo que la regla declara.
    """

    def _arbol(self, directorio: str) -> str:
        """Un arbol con el universo que la regla declara: `.py` bajo `src/requests/`."""

        arbol = _os.path.join(directorio, "arbol")
        rutas = ["src/requests/__init__.py"] + [
            "src/requests/modulo_%02d.py" % i for i in range(16)
        ] + ["src/requests/interno/adaptador.py"]
        for ruta in rutas:
            destino = _os.path.join(arbol, ruta)
            _os.makedirs(_os.path.dirname(destino), exist_ok=True)
            with _io.open(destino, "w", encoding="utf-8") as flujo:
                flujo.write("# %s\n" % ruta)
        return arbol

    def _trabajo(self, directorio: str) -> Tuple[str, str]:
        """Devuelve el arbol y una pagina emitida desde el, que es lo que se firma."""

        arbol = self._arbol(directorio)
        pagina = _os.path.join(directorio, "pagina.txt")
        codigo, salida = _correr(
            _os.path.join(_CADENA, "comprobar.py"), "--arbol", arbol, "--reemitir",
            cwd=directorio,
        )
        self.assertEqual(codigo, 0, salida)
        with _io.open(pagina, "w", encoding="utf-8") as flujo:
            flujo.write(salida)
        return arbol, pagina

    def test_p125g_las_cuatro_clases_de_fallo_se_nombran(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            arbol, pagina = self._trabajo(directorio)
            atador = _os.path.join(_CADENA, "comprobar.py")
            codigo, salida = _correr(atador, "--arbol", arbol, "--pagina", pagina, cwd=directorio)
            self.assertEqual(codigo, 0, salida)
            self.assertIn("comprobar | coincide | 18/18 digests | 0 faltan | 0 sobran | 0 fuera", salida)
            self.assertIn("-> cierra", salida)

            # `sobra`: el arbol gana un archivo que la pagina no declara.
            nuevo = _os.path.join(arbol, "src", "requests", "colado.py")
            with _io.open(nuevo, "w", encoding="utf-8") as flujo:
                flujo.write("# colado\n")
            codigo, salida = _correr(atador, "--arbol", arbol, "--pagina", pagina, cwd=directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("sobra | src/requests/colado.py", salida)
            _os.unlink(nuevo)

            # `diverge`: un byte cambia en una ruta declarada.
            mutado = _os.path.join(arbol, "src", "requests", "modulo_00.py")
            with _io.open(mutado, encoding="utf-8") as flujo:
                original = flujo.read()
            with _io.open(mutado, "a", encoding="utf-8") as flujo:
                flujo.write("# un byte mas\n")
            codigo, salida = _correr(atador, "--arbol", arbol, "--pagina", pagina, cwd=directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("diverge | src/requests/modulo_00.py", salida)
            with _io.open(mutado, "w", encoding="utf-8") as flujo:
                flujo.write(original)

            # `falta`: la pagina declara una ruta que el arbol no tiene.
            with _io.open(pagina, "a", encoding="utf-8") as flujo:
                flujo.write("%s  src/requests/inventado.py\n" % ("%064x" % 0))
            codigo, salida = _correr(atador, "--arbol", arbol, "--pagina", pagina, cwd=directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("falta | src/requests/inventado.py", salida)

            # `fuera`: la ruta existe pero no cae en el universo que la regla declara.
            with _io.open(_os.path.join(arbol, "setup.py"), "w", encoding="utf-8") as flujo:
                flujo.write("# fuera del universo\n")
            with _io.open(pagina, "a", encoding="utf-8") as flujo:
                flujo.write("%s  setup.py\n" % _digest(_os.path.join(arbol, "setup.py")))
            codigo, salida = _correr(atador, "--arbol", arbol, "--pagina", pagina, cwd=directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("fuera | setup.py", salida)
            self.assertIn("-> no cierra", salida)
            _sys.stderr.write("MEDICION | P-125g RC | cuatro clases de fallo | 0/1/1/1/1\n")

    def test_p125h_reemitir_imprime_y_no_escribe(self) -> None:
        """`--reemitir` da la pagina del arbol por la salida estandar y no toca el disco.

        Es lo que permite al tercero hacer `... --reemitir | diff - pagina.txt`
        y ver con sus ojos que la receta es la que dice ser.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            arbol, pagina = self._trabajo(directorio)
            atador = _os.path.join(_CADENA, "comprobar.py")
            antes = sorted(_os.listdir(directorio))
            codigo, salida = _correr(atador, "--arbol", arbol, "--reemitir", cwd=directorio)
            self.assertEqual(codigo, 0, salida)
            self.assertEqual(sorted(_os.listdir(directorio)), antes,
                             "--reemitir escribio un archivo: no es un acto de lectura")
            with _io.open(pagina, encoding="utf-8") as flujo:
                commiteada = flujo.read()
            self.assertEqual(salida, commiteada,
                             "la pagina impresa y la que se firmo no son el mismo texto")
            _sys.stderr.write("MEDICION | P-125h | reemitir estable y sin escrituras | 18 filas | 0\n")

    def test_p125l_la_cadena_cuenta_las_manos_que_la_firman(self) -> None:
        """Dos firmas validas no son dos partes: la cadena publica cuantas claves hay.

        QUE MIDE. Que el resumen agregado cuente **identidades** en lugar de dar
        por hecho que cada eslabon firmado es una mano. Sobre la cadena real son
        dos claves, y la linea las nombra con la misma etiqueta que imprime cada
        eslabon, para que una firma se pueda seguir de una linea a otra sin
        volver a calcular digests a mano.

        QUE NO MIDE. Que esas dos claves esten en dos manos distintas: eso no lo
        puede medir un verificador que solo ve bytes, y por eso la linea dice
        `claves` y no `partes`. El conteo tampoco cambia el veredicto: una cadena
        firmada dos veces por el mismo auditor es una bitacora valida —el
        complemento lo mide P-118a—.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            _recibido(directorio)
            codigo, salida = _verificar(directorio)
            self.assertEqual(codigo, 0, salida)
            self.assertIn(
                "autoria | 2 claves en 2 eslabones | d75a980182b1, 3d4017c3e843", salida
            )
            self.assertNotIn("autoria | 1 clave", salida, salida)
            # Las dos etiquetas de la linea de autoria son las de los eslabones:
            # el comprador puede unir las tres lineas sin recalcular nada.
            for etiqueta in ("d75a980182b1", "3d4017c3e843"):
                self.assertIn("firma | valida | clave %s" % etiqueta, salida)
            _sys.stderr.write(
                "MEDICION | P-125l | autoria de la cadena real | 2 claves en 2 eslabones | 0\n"
            )


if __name__ == "__main__":
    _unittest.main()
