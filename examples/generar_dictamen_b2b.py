"""examples/generar_dictamen_b2b.py — de un caso externo a un paquete B2B.

Uso:

    python3 -B examples/generar_dictamen_b2b.py
    python3 -B examples/generar_dictamen_b2b.py --entrada caso.json --salida-dir out/
    python3 -B examples/generar_dictamen_b2b.py --check
    python3 -B examples/generar_dictamen_b2b.py --self-test

QUE EMITE. Cuatro artefactos autocontenidos listos para enviar a un prospecto:

  1. `recibo_dag.json`      el `recibo-dag/1` canonico, con los digestos de las
                            fuentes externas en `metadatos`;
  2. `procedencia.json`     los recibos externos completos, para que un tercero
                            rehaga el digesto en vez de creerlo;
  3. `verificar_recibo.py`  un verificador autonomo, stdlib puro, que no importa
                            `protocol` y recalcula todo desde las filas;
  4. `DICTAMEN_EJECUTIVO.md` la lectura de una pagina: ramas, aristas rotas,
                            impacto operativo y veredicto binario.

RC:   0 emite, reproduce o pasa el autotest · 1 no reproduce o el autotest
      fallo · 2 no hay caso que leer o la bandera no se entiende.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Dict, List, Sequence, Tuple

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASO = os.path.join(RAIZ, "examples", "caso-b2b-proveedores.json")
SALIDA = os.path.join(RAIZ, "examples", "dictamen-b2b")
PLANTILLA = os.path.join(RAIZ, "examples", "plantilla_verificar_recibo.py")
ARTEFACTOS = (
    "recibo_dag.json",
    "procedencia.json",
    "verificar_recibo.py",
    "DICTAMEN_EJECUTIVO.md",
)

if os.path.join(RAIZ, "src") not in sys.path:
    sys.path.insert(0, os.path.join(RAIZ, "src"))

from protocol.composicion import (  # noqa: E402
    ReciboDag,
    a_dict_dag,
    componer_desde_externos,
    desde_dict_dag,
    procedencia_de_externos,
)


def _leer(ruta: str) -> Dict[str, object]:
    with open(ruta, "rb") as flujo:
        datos = json.loads(flujo.read().decode("utf-8"))
    if not isinstance(datos, dict):
        raise ValueError("el caso no es un objeto")
    return datos


def _escribir(ruta: str, texto: str) -> int:
    with open(ruta, "wb") as flujo:
        flujo.write(texto.encode("utf-8"))
    return len(texto.encode("utf-8"))


def _json_canonico(datos: object) -> str:
    return json.dumps(datos, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _procedencia(caso: Dict[str, object]) -> Dict[str, object]:
    entradas = procedencia_de_externos(caso)
    ramas = []
    salida = None
    for etiqueta, fuente, digesto in entradas:
        registro = {"etiqueta": etiqueta, "digesto": digesto, "recibo": fuente}
        if etiqueta.startswith("salida:"):
            salida = registro
        else:
            ramas.append(registro)
    return {
        "esquema": "procedencia-b2b/1",
        "fuente": "examples/generar_dictamen_b2b.py",
        "ramas": sorted(ramas, key=lambda entrada: entrada["etiqueta"]),
        "salida": salida,
    }


def _tabla(dag: ReciboDag) -> List[str]:
    lineas = [
        "| rama | frontera | veredicto | ¿sostiene? |",
        "|---|---|---|---|",
    ]
    for frontera, rama in zip(dag.fronteras, dag.ramas):
        lineas.append(
            "| `%s` | %s | %s | %s |"
            % (
                frontera.etiqueta,
                frontera.estado.value,
                rama.veredicto.value,
                "si" if rama.sostiene and frontera.cierra else "no",
            )
        )
    if dag.salida is not None and dag.frontera_salida is not None:
        lineas.append(
            "| `%s` | %s | %s | %s |"
            % (
                dag.frontera_salida.etiqueta,
                dag.frontera_salida.estado.value,
                dag.salida.veredicto.value,
                "si" if dag.salida.sostiene and dag.frontera_salida.cierra else "no",
            )
        )
    return lineas


def _dictamen(caso: Dict[str, object], dag: ReciboDag) -> str:
    titulo = str(caso.get("titulo", "Dictamen de convergencia"))
    cliente = str(caso.get("cliente", "cliente no declarado"))
    veredicto = dag.veredicto.value
    binario = "CONSERVA" if dag.conservado else "NO CONSERVA"
    lineas = [
        "# %s" % titulo,
        "",
        "**Cliente:** %s  " % cliente,
        "**Nodo de convergencia:** `%s`  " % dag.nodo,
        "**Veredicto:** `%s` — **%s**  " % (veredicto, binario),
        "**Digest del dictamen:** `%s`" % dag.digest(),
        "",
        "## Tabla de ramas",
        "",
        *_tabla(dag),
        "",
        "## Aristas que no sostienen",
        "",
    ]
    if dag.tramos_no_soportados:
        for hallazgo in dag.tramos_no_soportados:
            lineas.append("- `%s`" % hallazgo)
    else:
        lineas.append("- ninguna: todas las ramas y la salida hablan de la misma pagina.")
    lineas.extend(
        [
            "",
            "## Impacto operativo",
            "",
        ]
    )
    if dag.conservado:
        lineas.append(
            "La convergencia conserva: lo que el nodo entrego es el mismo objeto que "
            "leyeron todas las ramas, salvo lo que cada recibo declare opaco. El gate "
            "de CI puede desplegar o cargar el catalogo."
        )
    else:
        lineas.append(
            "La convergencia **no** conserva. Cargar el catalogo o desplegar con este "
            "dictamen deja pasar un objeto que no es el que el nodo declaro; el gate "
            "de CI debe detenerse en RC 1. La lista de arriba nombra la rama y, cuando "
            "existe, el tramo exacto que rompe la conservacion."
        )
    lineas.extend(
        [
            "",
            "## Verificacion independiente",
            "",
            "```",
            "python3 verificar_recibo.py",
            "```",
            "",
            "`RC 0` si el documento es valido y conserva; `RC 1` si es valido y no "
            "conserva; `RC 2` si un digesto, una fila o los metadatos no se siguen de "
            "sus fuentes. El verificador no importa `protocol`: reescribe el formato "
            "canonico y la tabla de degradacion desde cero.",
            "",
            "## Limite",
            "",
            "El dictamen prueba **continuidad de bytes en la convergencia**; no prueba "
            "que cada proveedor hiciera bien su transformacion ni que su catalogo sea "
            "correcto. Un `intacta` aqui no es un certificado de calidad del dato.",
            "",
        ]
    )
    return "\n".join(lineas)


def generar(caso: Dict[str, object], directorio: str) -> List[int]:
    dag = componer_desde_externos(caso)
    os.makedirs(directorio, exist_ok=True)
    escritos = []
    escritos.append(
        _escribir(
            os.path.join(directorio, "recibo_dag.json"), _json_canonico(a_dict_dag(dag))
        )
    )
    escritos.append(
        _escribir(
            os.path.join(directorio, "procedencia.json"), _json_canonico(_procedencia(caso))
        )
    )
    with open(PLANTILLA, "rb") as flujo:
        plantilla = flujo.read()
    with open(os.path.join(directorio, "verificar_recibo.py"), "wb") as flujo:
        flujo.write(plantilla)
    escritos.append(len(plantilla))
    escritos.append(
        _escribir(
            os.path.join(directorio, "DICTAMEN_EJECUTIVO.md"), _dictamen(caso, dag)
        )
    )
    return escritos


def _correr_verificador(directorio: str) -> Tuple[int, str]:
    corrida = subprocess.run(
        [sys.executable, "-B", os.path.join(directorio, "verificar_recibo.py")],
        cwd=directorio,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    return corrida.returncode, corrida.stdout


def _bytes(directorio: str, nombre: str) -> bytes:
    with open(os.path.join(directorio, nombre), "rb") as flujo:
        return flujo.read()


def auto_test(caso: Dict[str, object]) -> int:
    """Cinco comprobaciones, sin red y sin relojes."""

    primero = tempfile.mkdtemp(prefix="dictamen-b2b-a-")
    segundo = tempfile.mkdtemp(prefix="dictamen-b2b-b-")
    try:
        generar(caso, primero)
        generar(caso, segundo)
        # 1 · el paquete se emite completo y es determinista byte a byte.
        for nombre in ARTEFACTOS:
            if _bytes(primero, nombre) != _bytes(segundo, nombre):
                print("AUTOTEST | fallo | %s no es determinista" % nombre)
                return 1
        # 2 · el recibo vuelve a entrar por la puerta de atras y se revalida.
        datos = _leer(os.path.join(primero, "recibo_dag.json"))
        vuelta = desde_dict_dag(datos)
        if vuelta.digest() != datos.get("digest_dag"):
            print("AUTOTEST | fallo | el recibo no revalida")
            return 1
        # 3 · el verificador autonomo acepta el documento y lo declara no conservado.
        codigo, salida = _correr_verificador(primero)
        if codigo != 1:
            print("AUTOTEST | fallo | el verificador devolvio RC %d" % codigo)
            print(salida)
            return 1
        if "proveedor-sur->conciliador | frontera:rota" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la rama rota")
            return 1
        # 4 · un digesto manipulado no pasa por el verificador.
        manipulado = dict(datos)
        manipulado["digest_dag"] = "0" * 64
        with open(os.path.join(primero, "recibo_dag.json"), "w", encoding="utf-8") as flujo:
            json.dump(manipulado, flujo, ensure_ascii=False, sort_keys=True)
        codigo, salida = _correr_verificador(primero)
        if codigo != 2 or "REFUTA |" not in salida:
            print("AUTOTEST | fallo | el digesto manipulado no refuto (RC %d)" % codigo)
            return 1
        # 5 · la plantilla emitida no importa `protocol`.
        with open(os.path.join(segundo, "verificar_recibo.py"), encoding="utf-8") as flujo:
            fuente = flujo.read()
        if "import protocol" in fuente or "from protocol" in fuente:
            print("AUTOTEST | fallo | el verificador emitido importa protocol")
            return 1
        print("AUTOTEST | 5 comprobaciones | conforme")
        return 0
    finally:
        shutil.rmtree(primero, ignore_errors=True)
        shutil.rmtree(segundo, ignore_errors=True)


def comprobar(caso: Dict[str, object], directorio: str) -> int:
    temporal = tempfile.mkdtemp(prefix="dictamen-b2b-check-")
    try:
        generar(caso, temporal)
        for nombre in ARTEFACTOS:
            ruta = os.path.join(directorio, nombre)
            try:
                previo = _bytes(directorio, nombre)
            except OSError as fallo:
                print("NO_MEDIDO | %s" % fallo)
                return 2
            actual = _bytes(temporal, nombre)
            if previo != actual:
                print("REFUTA | %s no es el que el arbol produce" % nombre)
                return 1
        print("REPRODUCE | %s" % os.path.basename(directorio))
        return 0
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def main(argumentos: Sequence[str]) -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--entrada", default=CASO, help="caso JSON de ramas externas")
    analizador.add_argument("--salida-dir", default=SALIDA, help="directorio del paquete")
    analizador.add_argument("--check", action="store_true", help="re-emite y coteja")
    analizador.add_argument("--self-test", action="store_true", help="autotest del generador")
    opciones = analizador.parse_args(argumentos)
    try:
        caso = _leer(opciones.entrada)
    except (OSError, ValueError) as fallo:
        print("NO_MEDIDO | %s" % fallo)
        return 2
    if opciones.self_test:
        return auto_test(caso)
    if opciones.check:
        return comprobar(caso, opciones.salida_dir)
    try:
        tamanos = generar(caso, opciones.salida_dir)
    except (OSError, ValueError) as fallo:
        print("NO_MEDIDO | %s" % fallo)
        return 2
    for nombre, tamano in zip(ARTEFACTOS, tamanos):
        print("pagina | %s | %d bytes" % (nombre, tamano))
    print("EMITE | %s" % os.path.basename(opciones.salida_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(tuple(sys.argv[1:])))
