#!/usr/bin/env python3
"""verificar_recibo.py — verificador autonomo de un paquete `recibo-dag/1`.

No importa `protocol`, no lee red y no abre relojes. Solo la biblioteca estandar.
Recalcula, de las filas que el propio documento trae:

  - el digesto de la pagina del nodo y el de cada rama;
  - el veredicto de cada recibo y el estado de cada frontera;
  - la invariante de conservacion y el veredicto agregado;
  - las ramas y los tramos exactos que no sostienen la convergencia;
  - el digesto canonico del documento entero;
  - los digestos de los recibos externos publicados en `procedencia.json`,
    contrastados con los metadatos del DAG y con las filas de evidencia.

Codigos de retorno:
  0 · el documento es valido y conserva.
  1 · el documento es valido y NO conserva (una frontera rota o sin medir).
  2 · el documento no cierra: campo manipulado, digesto que no se sigue de sus
      filas, esquema desconocido o error de lectura.
"""

from __future__ import annotations

import hashlib as _hashlib
import itertools as _itertools
import json as _json
import os as _os
import sys as _sys
from fractions import Fraction
from math import factorial as _factorial
from math import gcd as _gcd
from math import isqrt as _isqrt
from typing import Dict, List, Mapping, Sequence, Tuple

FORMATO_DAG = "recibo-dag/1"
FORMATO_RED = "recibo-red/1"
FORMATO_PROCEDENCIA = "procedencia-b2b/1"
FORMATO_PROCEDENCIA_RED = "procedencia-red-b2b/1"
FUENTE = "examples/generar_dictamen_b2b.py"
LIMITE_DAG = (
    "limite | comprueba que las k ramas y la salida hablan de la misma pagina; "
    "no que cada proveedor hiciera bien su trabajo"
)
LIMITE_RED = (
    "limite | comprueba que cada etapa conserva su pagina, que el borde entre "
    "etapas lee lo que la etapa anterior declaro y que cada fuente raiz se "
    "cuenta una vez; no prueba que ninguna transformacion fuera la correcta"
)
FORMATO_CANONICO = "%s  %s\n"
RANGO: Tuple[str, ...] = (
    "intacta",
    "reubicada",
    "no_medida",
    "intercambiada",
    "suplantada",
    "divergente",
    "frontera_rota",
)
SOSTIENEN = ("intacta", "reubicada")
RUTA_EVIDENCIA = "auditoria/%s"


def _canonico(objeto: object) -> str:
    return _json.dumps(objeto, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest_de_filas(filas: object) -> str:
    if not filas:
        return ""
    if not isinstance(filas, list):
        raise ValueError("la pagina no es una lista")
    texto: List[str] = []
    previa = None
    for fila in filas:
        if not isinstance(fila, dict) or "ruta" not in fila or "digest" not in fila:
            raise ValueError("la fila no trae ruta y digest")
        ruta = str(fila["ruta"])
        digest = str(fila["digest"])
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("el digest de la fila no es un sha256")
        clave = ruta.encode("utf-8")
        if previa is not None and not previa < clave:
            raise ValueError("la pagina no esta en orden canonico")
        previa = clave
        texto.append(FORMATO_CANONICO % (digest, ruta))
    return _hashlib.sha256("".join(texto).encode("utf-8")).hexdigest()


def _posicion(veredicto: str) -> int:
    try:
        return RANGO.index(veredicto)
    except ValueError:
        raise ValueError("veredicto fuera del orden declarado: %r" % veredicto) from None


def _estado(esperado: str, leido: str) -> str:
    if not leido:
        return "sin_medir"
    return "cierra" if leido == esperado else "rota"


def _veredicto_del_recibo(recibo: Dict[str, object]) -> str:
    if recibo.get("frontera") is not None:
        return "frontera_rota"
    tramos = recibo.get("tramos")
    if not isinstance(tramos, list) or not tramos:
        raise ValueError("el recibo no trae tramos")
    peor = "intacta"
    for tramo in tramos:
        if not isinstance(tramo, dict):
            raise ValueError("el tramo no es un objeto")
        veredicto = str(tramo.get("veredicto", ""))
        if _posicion(veredicto) > _posicion(peor):
            peor = veredicto
    if recibo.get("frontera_vacua") and _posicion(peor) < _posicion("no_medida"):
        peor = "no_medida"
    return peor


def _tramo_degradado(recibo: Dict[str, object]) -> Dict[str, object]:
    if recibo.get("frontera") is not None:
        return {}
    tramos = recibo.get("tramos") or []
    tope = _posicion(_veredicto_del_recibo(recibo))
    for tramo in tramos:
        if _posicion(str(tramo.get("veredicto", ""))) == tope:
            return tramo
    return {}


def _etiquetas(ramas: Sequence[Dict[str, object]]) -> Tuple[str, ...]:
    bases = [
        "%s->%s" % (rama["recibo"]["origen"], rama["recibo"]["destino"])
        for rama in ramas  # type: ignore[index]
    ]
    cuentas: Dict[str, int] = {}
    for base in bases:
        cuentas[base] = cuentas.get(base, 0) + 1
    vistas: Dict[str, int] = {}
    salida: List[str] = []
    for base in bases:
        if cuentas[base] == 1:
            salida.append(base)
        else:
            vistas[base] = vistas.get(base, 0) + 1
            salida.append("%s#%d" % (base, vistas[base]))
    return tuple(salida)


def _hallazgos(
    ramas: Sequence[Dict[str, object]],
    etiquetas: Sequence[str],
    esperado: str,
    salida: object,
) -> Tuple[List[str], List[str]]:
    no_soportadas: List[str] = []
    tramos: List[str] = []
    for rama, etiqueta in zip(ramas, etiquetas):
        recibo = rama["recibo"]  # type: ignore[index]
        leido = str((recibo.get("tramos") or [{}])[-1].get("digest_destino", ""))
        estado = _estado(esperado, leido)
        veredicto = _veredicto_del_recibo(recibo)
        motivos: List[str] = []
        if estado != "cierra":
            motivos.append("frontera:%s" % estado)
        if veredicto not in SOSTIENEN:
            degradado = _tramo_degradado(recibo)
            if degradado:
                motivos.append(
                    "tramo:%s->%s:%s"
                    % (
                        degradado.get("origen"),
                        degradado.get("destino"),
                        degradado.get("veredicto"),
                    )
                )
            elif recibo.get("frontera") is not None:
                motivos.append("frontera interna rota")
            else:
                motivos.append("veredicto:%s" % veredicto)
        if motivos:
            no_soportadas.append(etiqueta)
            tramos.append("%s | %s" % (etiqueta, " + ".join(motivos)))
    if isinstance(salida, dict):
        recibo = salida["recibo"]  # type: ignore[index]
        leido = str((recibo.get("tramos") or [{}])[0].get("digest_origen", ""))
        estado = _estado(esperado, leido)
        veredicto = _veredicto_del_recibo(recibo)
        motivos = []
        etiqueta = "salida:%s->%s" % (recibo.get("origen"), recibo.get("destino"))
        if estado != "cierra":
            motivos.append("frontera:%s" % estado)
        if veredicto not in SOSTIENEN:
            degradado = _tramo_degradado(recibo)
            if degradado:
                motivos.append(
                    "tramo:%s->%s:%s"
                    % (
                        degradado.get("origen"),
                        degradado.get("destino"),
                        degradado.get("veredicto"),
                    )
                )
            else:
                motivos.append("veredicto:%s" % veredicto)
        if motivos:
            tramos.append("%s | %s" % (etiqueta, " + ".join(motivos)))
    return no_soportadas, tramos


def _digesto_externo(recibo: Dict[str, object]) -> str:
    carga = {clave: valor for clave, valor in recibo.items() if clave != "digesto"}
    return _hashlib.sha256(_canonico(carga).encode("utf-8")).hexdigest()


def _digesto_declarado(recibo: Dict[str, object]) -> str:
    crudo = recibo.get("digesto")
    if isinstance(crudo, str):
        valor = crudo
    elif isinstance(crudo, dict):
        if set(crudo) != {"algoritmo", "sha256"}:
            raise ValueError("el digesto del recibo no declara sus dos campos")
        if crudo.get("algoritmo") not in (
            "sha256",
            "sha256(utf8(json_canonico_sin_digesto))",
        ):
            raise ValueError("el digesto del recibo no es sha256")
        valor = crudo.get("sha256")
    else:
        raise ValueError("el recibo no declara digesto")
    if not isinstance(valor, str) or len(valor) != 64 or any(
        caracter not in "0123456789abcdef" for caracter in valor
    ):
        raise ValueError("el digesto del recibo no es un sha256 hexadecimal")
    return valor


def _mapa_procedencia(procedencia: Dict[str, object]) -> Dict[str, Tuple[Dict[str, object], str]]:
    if procedencia.get("esquema") != FORMATO_PROCEDENCIA:
        raise ValueError("la procedencia no declara %s" % FORMATO_PROCEDENCIA)
    if procedencia.get("fuente") != FUENTE:
        raise ValueError("la procedencia no declara su fuente")
    mapa: Dict[str, Tuple[Dict[str, object], str]] = {}

    def insertar(entrada: object) -> None:
        if not isinstance(entrada, dict):
            raise ValueError("la entrada de procedencia no es un objeto")
        etiqueta = entrada.get("etiqueta")
        fuente = entrada.get("recibo")
        declarado = entrada.get("digesto")
        if not isinstance(etiqueta, str) or not etiqueta:
            raise ValueError("la procedencia no nombra la rama")
        if etiqueta in mapa:
            raise ValueError("la procedencia repite la rama %s" % etiqueta)
        if not isinstance(fuente, dict):
            raise ValueError("la procedencia no trae el recibo de %s" % etiqueta)
        calculado = _digesto_externo(fuente)
        if declarado != calculado:
            raise ValueError("el digesto de procedencia de %s no se sigue" % etiqueta)
        publicado = _digesto_declarado(fuente)
        if publicado != calculado:
            raise ValueError("el recibo externo de %s fue manipulado" % etiqueta)
        mapa[etiqueta] = (fuente, calculado)

    for entrada in procedencia.get("ramas") or []:
        insertar(entrada)
    if procedencia.get("salida") is not None:
        insertar(procedencia.get("salida"))
    return mapa


def _verificar_metadatos(
    datos: Dict[str, object],
    ramas: Sequence[Dict[str, object]],
    salida: object,
    procedencia: Dict[str, object],
) -> int:
    metadatos = datos.get("metadatos") or {}
    if not isinstance(metadatos, dict):
        raise ValueError("los metadatos del dag no son un objeto")
    mapa = _mapa_procedencia(procedencia)
    if set(metadatos) != set(mapa):
        raise ValueError("los metadatos no nombran las mismas fuentes que la procedencia")
    for etiqueta, valor in metadatos.items():
        if not isinstance(valor, str):
            raise ValueError("el metadato %s no es una cadena" % etiqueta)
        if mapa[etiqueta][1] != valor:
            raise ValueError("el metadato %s no coincide con la procedencia" % etiqueta)
    por_etiqueta = {rama["etiqueta"]: rama["recibo"] for rama in ramas}  # type: ignore[index]
    for etiqueta, (_fuente, digesto) in mapa.items():
        recibo = por_etiqueta.get(etiqueta)
        if recibo is None:
            if not isinstance(salida, dict):
                raise ValueError("la procedencia nombra una salida que el dag no trae")
            recibo = salida["recibo"]  # type: ignore[index]
            filas = (recibo.get("tramos") or [{}])[0].get("pagina_origen") or []
        else:
            filas = (recibo.get("tramos") or [{}])[-1].get("pagina_destino") or []
        origen = str(recibo.get("origen"))
        if len(filas) == 1 and str(filas[0].get("ruta")) == RUTA_EVIDENCIA % origen:
            if filas[0].get("digest") != digesto:
                raise ValueError("la fila de evidencia de %s no es el recibo externo" % etiqueta)
    return len(mapa)


def verificar_documento(
    datos: Dict[str, object], procedencia: Dict[str, object]
) -> Tuple[List[str], bool]:
    if not isinstance(datos, dict) or datos.get("formato") != FORMATO_DAG:
        raise ValueError("el documento no declara %s" % FORMATO_DAG)
    nodo = datos.get("nodo")
    if not isinstance(nodo, str) or not nodo:
        raise ValueError("el documento no declara nodo")
    pagina = datos.get("pagina")
    if not isinstance(pagina, list) or not pagina:
        raise ValueError("el documento no declara pagina de convergencia")
    esperado = _digest_de_filas(pagina)
    if datos.get("digest_consumidor") != esperado:
        raise ValueError("el digest del consumidor no se sigue de la pagina")
    ramas = datos.get("ramas")
    if not isinstance(ramas, list) or len(ramas) < 2:
        raise ValueError("el documento no trae al menos dos ramas")
    ordenadas = sorted(
        ramas,
        key=lambda rama: (
            str(rama["recibo"]["origen"]),
            str(rama["recibo"]["destino"]),
            _canonico(rama["recibo"]),
        ),
    )
    if ramas != ordenadas:
        raise ValueError("las ramas no estan en orden canonico")
    etiquetas = _etiquetas(ramas)
    for rama, etiqueta in zip(ramas, etiquetas):
        if not isinstance(rama, dict) or "recibo" not in rama:
            raise ValueError("la rama no trae su recibo")
        recibo = rama["recibo"]
        if recibo.get("destino") != nodo:
            raise ValueError("la rama no termina en el nodo")
        if recibo.get("origen") == nodo:
            raise ValueError("una rama de identidad no aporta un camino")
        tramos = recibo.get("tramos")
        if not isinstance(tramos, list) or not tramos:
            raise ValueError("el recibo de la rama no trae tramos")
        for tramo in tramos:
            if _digest_de_filas(tramo.get("pagina_origen")) != tramo.get("digest_origen"):
                raise ValueError("el digest de origen no se sigue de sus filas")
            if _digest_de_filas(tramo.get("pagina_destino")) != tramo.get("digest_destino"):
                raise ValueError("el digest de destino no se sigue de sus filas")
        veredicto = _veredicto_del_recibo(recibo)
        if recibo.get("veredicto") != veredicto:
            raise ValueError("el veredicto de la rama no se sigue de sus tramos")
        if recibo.get("sostiene") is not (veredicto in SOSTIENEN):
            raise ValueError("la bandera sostiene de la rama no se sigue de su veredicto")
        leido = str(tramos[-1].get("digest_destino", ""))
        estado = _estado(esperado, leido)
        frontera = rama.get("frontera")
        if not isinstance(frontera, dict) or frontera.get("estado") != estado:
            raise ValueError("el estado de la frontera no se sigue de los digests")
        if frontera.get("esperado") != esperado or frontera.get("leido") != leido:
            raise ValueError("la frontera publicada no nombra sus digests")
        if rama.get("etiqueta") != etiqueta:
            raise ValueError("la etiqueta de la rama no es la canonica")
    salida = datos.get("salida")
    if salida is not None:
        if not isinstance(salida, dict) or "recibo" not in salida:
            raise ValueError("la salida no trae su recibo")
        recibo = salida["recibo"]
        if recibo.get("origen") != nodo:
            raise ValueError("la salida no empieza en el nodo")
        tramos = recibo.get("tramos")
        if not isinstance(tramos, list) or not tramos:
            raise ValueError("la salida no trae tramos")
        for tramo in tramos:
            if _digest_de_filas(tramo.get("pagina_origen")) != tramo.get("digest_origen"):
                raise ValueError("el digest de origen de la salida no se sigue de sus filas")
            if _digest_de_filas(tramo.get("pagina_destino")) != tramo.get("digest_destino"):
                raise ValueError("el digest de destino de la salida no se sigue de sus filas")
        veredicto = _veredicto_del_recibo(recibo)
        if recibo.get("veredicto") != veredicto:
            raise ValueError("el veredicto de la salida no se sigue de sus tramos")
        if recibo.get("sostiene") is not (veredicto in SOSTIENEN):
            raise ValueError("la bandera sostiene de la salida no se sigue de su veredicto")
        leido = str(tramos[0].get("digest_origen", ""))
        estado = _estado(esperado, leido)
        frontera = salida.get("frontera")
        if not isinstance(frontera, dict) or frontera.get("estado") != estado:
            raise ValueError("el estado de la frontera de salida no se sigue de los digests")
        if frontera.get("esperado") != esperado or frontera.get("leido") != leido:
            raise ValueError("la frontera de salida no nombra sus digests")
    no_soportadas, tramos_no_soportados = _hallazgos(ramas, etiquetas, esperado, salida)
    if datos.get("no_soportadas") != no_soportadas:
        raise ValueError("la lista de ramas no soportadas no se sigue de las fronteras")
    if datos.get("tramos_no_soportados") != tramos_no_soportados:
        raise ValueError("la lista de tramos no soportados no se sigue de las ramas")
    conservado = all(
        _estado(
            esperado,
            str((rama["recibo"].get("tramos") or [{}])[-1].get("digest_destino", "")),
        )
        == "cierra"
        for rama in ramas
    )
    if isinstance(salida, dict):
        conservado = conservado and _estado(
            esperado,
            str((salida["recibo"].get("tramos") or [{}])[0].get("digest_origen", "")),
        ) == "cierra"
    if datos.get("conservado") is not conservado:
        raise ValueError("la invariante declarada no se sigue de las fronteras")
    peor = "intacta"
    for rama in ramas:
        candidato = _veredicto_del_recibo(rama["recibo"])
        if _posicion(candidato) > _posicion(peor):
            peor = candidato
        estado = _estado(
            esperado,
            str((rama["recibo"].get("tramos") or [{}])[-1].get("digest_destino", "")),
        )
        if estado == "rota":
            peor = "frontera_rota" if _posicion("frontera_rota") > _posicion(peor) else peor
        elif estado == "sin_medir" and _posicion(peor) < _posicion("no_medida"):
            peor = "no_medida"
    if isinstance(salida, dict):
        candidato = _veredicto_del_recibo(salida["recibo"])
        if _posicion(candidato) > _posicion(peor):
            peor = candidato
        estado = _estado(
            esperado,
            str((salida["recibo"].get("tramos") or [{}])[0].get("digest_origen", "")),
        )
        if estado == "rota":
            peor = "frontera_rota" if _posicion("frontera_rota") > _posicion(peor) else peor
        elif estado == "sin_medir" and _posicion(peor) < _posicion("no_medida"):
            peor = "no_medida"
    if datos.get("veredicto") != peor:
        raise ValueError("el veredicto agregado no se sigue de las ramas y las fronteras")
    if datos.get("sostiene") is not (peor in SOSTIENEN and conservado):
        raise ValueError("la bandera sostiene del dag no se sigue de su veredicto")
    fuentes = _verificar_metadatos(datos, ramas, salida, procedencia)
    if datos.get("limite") != LIMITE_DAG:
        raise ValueError("el limite del dag no es el declarado")
    cuerpo = {clave: valor for clave, valor in datos.items() if clave not in ("digest_dag", "limite")}
    recalculado = _hashlib.sha256(_canonico(cuerpo).encode("utf-8")).hexdigest()
    if datos.get("digest_dag") != recalculado:
        raise ValueError("el digest del dag no se sigue de su cuerpo")
    lineas = [
        "dag | %s | %d ramas | %d cierran | %d no soportan | salida %s"
        % (
            nodo,
            len(ramas),
            sum(
                1
                for rama in ramas
                if _estado(
                    esperado,
                    str((rama["recibo"].get("tramos") or [{}])[-1].get("digest_destino", "")),
                )
                == "cierra"
            ),
            len(no_soportadas),
            salida["recibo"].get("destino") if isinstance(salida, dict) else "ninguna",
        ),
        "invariante | %s | digest consumidor %s"
        % ("conservada" if conservado else "no conservada", esperado[:12]),
        "procedencia | %d fuentes | digests preservados" % fuentes,
    ]
    for rama, etiqueta in zip(ramas, etiquetas):
        recibo = rama["recibo"]
        leido = str((recibo.get("tramos") or [{}])[-1].get("digest_destino", ""))
        estado = _estado(esperado, leido)
        if estado != "cierra":
            lineas.append(
                "frontera | %s | %s | esperado %s | leido %s"
                % (etiqueta, estado, esperado[:12] or "vacio", leido[:12] or "vacio")
            )
    for hallazgo in tramos_no_soportados:
        lineas.append("no soportado | %s" % hallazgo)
    lineas.append("digest | %s" % datos["digest_dag"])
    lineas.append("-> %s" % peor)
    return lineas, conservado


def _caudal(valor: object) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise ValueError("el caudal no declara un entero no negativo")
    return valor


def _etiquetas_dag(ramas: Sequence[Dict[str, object]]) -> Tuple[str, ...]:
    bases = [
        "%s->%s" % (rama["recibo"]["origen"], rama["recibo"]["destino"])  # type: ignore[index]
        for rama in ramas
    ]
    cuentas: Dict[str, int] = {}
    for base in bases:
        cuentas[base] = cuentas.get(base, 0) + 1
    vistas: Dict[str, int] = {}
    salida: List[str] = []
    for base in bases:
        if cuentas[base] == 1:
            salida.append(base)
        else:
            vistas[base] = vistas.get(base, 0) + 1
            salida.append("%s#%d" % (base, vistas[base]))
    return tuple(salida)


def _digesto_origen(recibo: Dict[str, object]) -> str:
    tramos = recibo.get("tramos") or [{}]
    return str(tramos[0].get("digest_origen", ""))


def _bareiss(matriz: Sequence[Sequence[int]]) -> Tuple[int, Tuple[int, ...]]:
    """Rango entero y columnas pivote por eliminacion fraccionaria.

    Sin `float` y sin red: cada division es exacta y se comprueba. Las columnas
    que el algoritmo no elige son las variables libres de la matriz; su numero
    es la nulidad y sirven para publicar `pivotes_para_cerrar`.
    """

    if not matriz:
        return 0, ()
    filas = [list(fila) for fila in matriz]
    columnas = len(filas[0])
    if any(len(fila) != columnas for fila in filas):
        raise ValueError("la matriz de incidencia no es rectangular")
    for fila in filas:
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ValueError("la matriz de incidencia no es entera")
    fila_pivote = 0
    columna = 0
    pivote_previo = 1
    pivotes: List[int] = []
    while fila_pivote < len(filas) and columna < columnas:
        elegida = None
        for candidata in range(fila_pivote, len(filas)):
            if filas[candidata][columna] != 0:
                elegida = candidata
                break
        if elegida is None:
            columna += 1
            continue
        if elegida != fila_pivote:
            filas[fila_pivote], filas[elegida] = filas[elegida], filas[fila_pivote]
        pivote = filas[fila_pivote][columna]
        for i in range(fila_pivote + 1, len(filas)):
            for j in range(columna + 1, columnas):
                numerador = filas[i][j] * pivote - filas[i][columna] * filas[fila_pivote][j]
                if numerador % pivote_previo != 0:
                    raise ValueError("la eliminacion entera no fue exacta")
                filas[i][j] = numerador // pivote_previo
            filas[i][columna] = 0
        pivotes.append(columna)
        pivote_previo = pivote
        fila_pivote += 1
        columna += 1
    return fila_pivote, tuple(pivotes)


def _rango_bareiss(matriz: Sequence[Sequence[int]]) -> int:
    """Rango entero por eliminacion fraccionaria, sin `float` y sin red."""

    return _bareiss(matriz)[0]


def _aristas_de_red(
    indices: Dict[str, Dict[str, object]]
) -> Tuple[Tuple[str, str, str], ...]:
    aristas: List[Tuple[str, str, str]] = []
    for nombre, dag in indices.items():
        for etiqueta, rama in zip(
            _etiquetas_dag(dag.get("ramas") or []), dag.get("ramas") or []
        ):
            aristas.append((etiqueta, str(rama["recibo"]["origen"]), nombre))  # type: ignore[index]
    return tuple(sorted(aristas))


def _incidencia_red(
    indices: Dict[str, Dict[str, object]],
    medidos: Sequence[str],
    deducidos: Sequence[Dict[str, object]] = (),
) -> Dict[str, object]:
    aristas = _aristas_de_red(indices)
    vertices = tuple(
        sorted({origen for _etiqueta, origen, _destino in aristas}
               | {destino for _etiqueta, _origen, destino in aristas})
    )
    posicion = {nombre: indice for indice, nombre in enumerate(vertices)}
    matriz = [[0 for _ in aristas] for _ in vertices]
    for columna, (_etiqueta, origen, destino) in enumerate(aristas):
        matriz[posicion[origen]][columna] = -1
        matriz[posicion[destino]][columna] = 1
    conjunto = set(medidos)
    columnas_sin_medir = [
        columna
        for columna, (etiqueta, _origen, _destino) in enumerate(aristas)
        if etiqueta not in conjunto
    ]
    submatriz = [
        [fila[columna] for columna in columnas_sin_medir] for fila in matriz
    ]
    rango, _pivotes = _bareiss(matriz)
    rango_sin_medir, pivotes_sin_medir = _bareiss(submatriz)
    columnas_pivote = {columnas_sin_medir[pos] for pos in pivotes_sin_medir}
    pivotes_para_cerrar = [
        etiqueta
        for columna, (etiqueta, _origen, _destino) in enumerate(aristas)
        if columna in set(columnas_sin_medir) and columna not in columnas_pivote
    ]
    grados_libertad = len(columnas_sin_medir) - rango_sin_medir
    if len(pivotes_para_cerrar) != grados_libertad:
        raise ValueError("los pivotes para cerrar no son la nulidad sin medir")
    resultado: Dict[str, object] = {
        "vertices": list(vertices),
        "bordes": [
            {
                "etiqueta": etiqueta,
                "origen": origen,
                "destino": destino,
                "estado": "medido" if etiqueta in conjunto else "sin_medir",
            }
            for etiqueta, origen, destino in aristas
        ],
        "matriz": matriz,
        "filas": len(vertices),
        "columnas": len(aristas),
        "rango": rango,
        "nucleo": len(aristas) - rango,
        "sin_medir": [
            etiqueta for etiqueta, _origen, _destino in aristas
            if etiqueta not in conjunto
        ],
        "rango_sin_medir": rango_sin_medir,
        "grados_libertad_no_medidos": grados_libertad,
    }
    if grados_libertad:
        resultado["pivotes_para_cerrar"] = pivotes_para_cerrar
    if deducidos:
        forzadas = {str(deducido["etiqueta"]) for deducido in deducidos}
        filtrados = [
            etiqueta
            for etiqueta in resultado.get("pivotes_para_cerrar", [])
            if etiqueta not in forzadas
        ]
        if len(filtrados) != len(resultado.get("pivotes_para_cerrar", [])):
            resultado["grados_libertad_estructurales"] = grados_libertad
            resultado["grados_libertad_no_medidos"] = len(filtrados)
            resultado["pivotes_para_cerrar"] = filtrados
    if resultado["grados_libertad_no_medidos"] == 0:
        resultado.pop("pivotes_para_cerrar", None)
    return resultado


def _texto_canonico(valor: object, nombre: str) -> str:
    if not isinstance(valor, str) or not valor.strip() or valor != valor.strip():
        raise ValueError("la conversion no nombra su %s" % nombre)
    return valor


def _grafo_de_conversiones(
    flujo_tipado: Dict[str, object],
) -> Tuple[List[Dict[str, object]], Dict[str, Dict[str, Tuple[str, int]]]]:
    """Valida la tabla de conversiones y la deja como `origen -> (destino, factor)`.

    Cada origen tiene a lo sumo una salida y ningun camino se repite: dos
    destinos o un ciclo convierten el factor en una eleccion, no en una regla.
    El factor es entero positivo; `bool` no cuenta como entero.
    """

    crudas = flujo_tipado.get("conversiones", [])
    if not isinstance(crudas, list):
        raise ValueError("las conversiones del caudal no son una lista")
    reglas: List[Dict[str, object]] = []
    grafos: Dict[str, Dict[str, Tuple[str, int]]] = {}
    for cruda in crudas:
        if not isinstance(cruda, dict) or set(cruda) != {
            "sku",
            "unidad_origen",
            "unidad_destino",
            "factor_entero",
        }:
            raise ValueError("la conversion no declara solo sus campos")
        sku = _texto_canonico(cruda["sku"], "sku")
        origen = _texto_canonico(cruda["unidad_origen"], "unidad de origen")
        destino = _texto_canonico(cruda["unidad_destino"], "unidad de destino")
        if origen != origen.lower() or destino != destino.lower():
            raise ValueError("la conversion no esta canonizada en minusculas")
        if origen == destino:
            raise ValueError("la conversion une una unidad consigo misma")
        factor = cruda["factor_entero"]
        if isinstance(factor, bool) or not isinstance(factor, int) or factor <= 0:
            raise ValueError("el factor de conversion no es un entero positivo")
        grafo = grafos.setdefault(sku, {})
        if origen in grafo:
            raise ValueError("el SKU declara dos conversiones para la misma unidad")
        grafo[origen] = (destino, factor)
        reglas.append(
            {
                "sku": sku,
                "unidad_origen": origen,
                "unidad_destino": destino,
                "factor_entero": factor,
            }
        )
    if reglas != sorted(
        reglas,
        key=lambda regla: (
            str(regla["sku"]),
            str(regla["unidad_origen"]),
            str(regla["unidad_destino"]),
            int(regla["factor_entero"]),
        ),
    ):
        raise ValueError("las conversiones no estan en orden canonico")
    for sku, grafo in grafos.items():
        for inicio in grafo:
            vistas = set()
            actual = inicio
            while actual in grafo:
                if actual in vistas:
                    raise ValueError("las conversiones de %s forman un ciclo" % sku)
                vistas.add(actual)
                actual = grafo[actual][0]
    return reglas, grafos


def _unidad_terminal(
    sku: str,
    unidad: str,
    grafos: Dict[str, Dict[str, Tuple[str, int]]],
) -> str:
    grafo = grafos.get(sku)
    if not grafo:
        return unidad
    actual = unidad
    vistas = set()
    while actual in grafo:
        if actual in vistas:
            raise ValueError("las conversiones de %s forman un ciclo" % sku)
        vistas.add(actual)
        actual = grafo[actual][0]
    return actual


def _fugas_nodales(
    indices: Dict[str, Dict[str, object]],
    partidas: Sequence[Dict[str, object]],
) -> List[Dict[str, object]]:
    """Recomputa `(partial_1 f)_v` por fibra en cada vertice interior medido."""

    aristas = _aristas_de_red(indices)
    entrantes: Dict[str, List[str]] = {}
    salientes: Dict[str, List[str]] = {}
    for etiqueta, origen, destino in aristas:
        salientes.setdefault(origen, []).append(etiqueta)
        entrantes.setdefault(destino, []).append(etiqueta)
    interiores = sorted(set(entrantes) & set(salientes))
    medido = {
        (str(partida["etiqueta"]), str(partida["sku"]), str(partida["unidad"])): partida
        for partida in partidas
    }
    fibras = sorted({(str(partida["sku"]), str(partida["unidad"])) for partida in partidas})
    fugas: List[Dict[str, object]] = []
    for nodo in interiores:
        entradas = entrantes.get(nodo, [])
        salidas = salientes.get(nodo, [])
        for sku, unidad in fibras:
            if any(
                (etiqueta, sku, unidad) not in medido
                for etiqueta in entradas + salidas
            ):
                continue
            entra = sum(
                int(medido[(etiqueta, sku, unidad)]["cantidad_entregada"])
                for etiqueta in entradas
            )
            sale = sum(
                int(medido[(etiqueta, sku, unidad)]["cantidad_declarada"])
                for etiqueta in salidas
            )
            delta = entra - sale
            if delta:
                fugas.append(
                    {"nodo": nodo, "sku": sku, "unidad": unidad, "delta": delta}
                )
    return fugas


def _entero_del_corte(valor: Fraction) -> int:
    if valor.denominator != 1:
        raise ValueError("la deduccion del corte no es entera")
    return int(valor)


def _lp_max(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    objetivo: Sequence[int],
) -> Tuple[str, object, object]:
    """Maximiza `c . x` con `A x = b`, `x >= 0`, con aritmetica exacta."""

    n = len(matriz)
    m = len(objetivo)
    if len(terminos) != n:
        raise ValueError("el corte no tiene un termino por ecuacion")
    for fila in matriz:
        if len(fila) != m:
            raise ValueError("la matriz del corte no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
                raise ValueError("la matriz del corte no es exacta")
    for valor in terminos:
        if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
            raise ValueError("el termino del corte no es exacto")
    for valor in objetivo:
        if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
            raise ValueError("el objetivo del corte no es exacto")
    if m == 0:
        if any(Fraction(termino) != 0 for termino in terminos):
            return "infactible", None, None
        return "optimo", Fraction(0), ()
    if n == 0:
        if any(Fraction(valor) > 0 for valor in objetivo):
            return "ilimitado", None, None
        return "optimo", Fraction(0), tuple(Fraction(0) for _ in range(m))

    filas: List[List[Fraction]] = []
    for indice in range(n):
        fila = [Fraction(valor) for valor in matriz[indice]]
        derecho = Fraction(terminos[indice])
        if derecho < 0:
            fila = [-valor for valor in fila]
            derecho = -derecho
        artificial = [
            Fraction(1) if columna == indice else Fraction(0)
            for columna in range(n)
        ]
        filas.append(fila + artificial + [derecho])
    base = [m + indice for indice in range(n)]
    total = m + n

    def pivota(fila_pivote: int, columna: int) -> None:
        pivote = filas[fila_pivote][columna]
        filas[fila_pivote] = [valor / pivote for valor in filas[fila_pivote]]
        for indice in range(len(filas)):
            if indice == fila_pivote:
                continue
            factor = filas[indice][columna]
            if factor:
                filas[indice] = [
                    valor - factor * referencia
                    for valor, referencia in zip(filas[indice], filas[fila_pivote])
                ]
        base[fila_pivote] = columna

    def itera(costes: Sequence[Fraction], columnas: int) -> Tuple[str, object]:
        while True:
            reducido = [Fraction(valor) for valor in costes] + [Fraction(0)]
            basicas = set(base)
            for indice, columna_basica in enumerate(base):
                coste = costes[columna_basica]
                if coste:
                    fila = filas[indice]
                    for columna in range(columnas):
                        reducido[columna] -= coste * fila[columna]
            entra = None
            for columna in range(columnas):
                if columna not in basicas and reducido[columna] > 0:
                    entra = columna
                    break
            if entra is None:
                valor = sum(
                    (
                        costes[base[indice]] * filas[indice][-1]
                        for indice in range(len(filas))
                    ),
                    Fraction(0),
                )
                return "optimo", valor
            salida = None
            mejor = None
            for indice in range(len(filas)):
                coeficiente = filas[indice][entra]
                if coeficiente > 0:
                    cociente = filas[indice][-1] / coeficiente
                    if (
                        mejor is None
                        or cociente < mejor
                        or (
                            cociente == mejor
                            and salida is not None
                            and base[indice] < base[salida]
                        )
                    ):
                        mejor = cociente
                        salida = indice
            if salida is None:
                return "ilimitado", None
            pivota(salida, entra)

    fase_uno = [Fraction(0)] * m + [Fraction(-1)] * n
    estado, valor = itera(fase_uno, total)
    if estado == "ilimitado":
        raise ValueError("la fase uno del corte no se acoto")
    if valor is None or valor < 0:
        return "infactible", None, None

    conservadas: List[int] = []
    for indice in range(len(filas)):
        if base[indice] >= m:
            columna = None
            for candidata in range(m):
                if filas[indice][candidata] != 0:
                    columna = candidata
                    break
            if columna is None:
                continue
            pivota(indice, columna)
        conservadas.append(indice)
    filas = [filas[indice] for indice in conservadas]
    base = [base[indice] for indice in conservadas]
    filas = [fila[:m] + [fila[-1]] for fila in filas]

    estado, valor = itera([Fraction(valor) for valor in objetivo], m)
    if estado == "ilimitado":
        return "ilimitado", None, None
    solucion = [Fraction(0)] * m
    for indice, columna_basica in enumerate(base):
        solucion[columna_basica] = filas[indice][-1]
    return "optimo", valor, tuple(solucion)


def _lp_max_con_cotas(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    objetivo: Sequence[int],
    cotas: Sequence[object],
) -> Tuple[str, object, object]:
    """`_lp_max` con techos exactos `x_j <= cotas[j]` (anillo 11b).

    Cada cota se introduce como una ecuacion `x_j + s_j = cota_j` con holgura
    no negativa. Una cota incompatible se detecta como `infactible`; ninguna
    cota se redondea.
    """

    n = len(matriz)
    m = len(objetivo)
    if len(terminos) != n:
        raise ValueError("el corte no tiene un termino por ecuacion")
    if len(cotas) != m:
        raise ValueError("el corte no tiene una cota por variable")
    for fila in matriz:
        if len(fila) != m:
            raise ValueError("la matriz del corte no es rectangular")
    acotadas = [indice for indice, cota in enumerate(cotas) if cota is not None]
    if not acotadas:
        return _lp_max(matriz, terminos, objetivo)
    extra = len(acotadas)
    filas: List[List[object]] = [
        [Fraction(valor) for valor in fila] + [Fraction(0)] * extra
        for fila in matriz
    ]
    derechos: List[object] = [Fraction(valor) for valor in terminos]
    for posicion, columna in enumerate(acotadas):
        cota = cotas[columna]
        if isinstance(cota, bool) or not isinstance(cota, (int, Fraction)):
            raise ValueError("la cota del corte no es exacta")
        if Fraction(cota) < 0:
            raise ValueError("la cota del corte es negativa")
        fila = [Fraction(0)] * (m + extra)
        fila[columna] = Fraction(1)
        fila[m + posicion] = Fraction(1)
        filas.append(fila)
        derechos.append(Fraction(cota))
    estado, valor, solucion = _lp_max(
        filas, derechos, [Fraction(valor) for valor in objetivo] + [Fraction(0)] * extra
    )
    if estado != "optimo" or solucion is None:
        return estado, valor, None
    return "optimo", valor, solucion[:m]


def _lp_con_cotas_equilibrio(
    matriz: Sequence[Sequence[object]],
    terminos: Sequence[object],
    objetivo: Sequence[object],
    cotas: Sequence[object],
) -> Tuple[str, object, object]:
    """Nucleo de techos exactos; acepta `int` y `Fraction` ya validados."""

    n = len(matriz)
    m = len(objetivo)
    if len(terminos) != n:
        raise ValueError("el corte no tiene un termino por ecuacion")
    if len(cotas) != m:
        raise ValueError("el corte no tiene una cota por variable")
    for fila in matriz:
        if len(fila) != m:
            raise ValueError("la matriz del corte no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
                raise ValueError("la matriz del corte no es exacta")
    for valor in terminos:
        if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
            raise ValueError("el termino del corte no es exacto")
    for valor in objetivo:
        if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
            raise ValueError("el objetivo del corte no es exacto")
    acotadas = [indice for indice, cota in enumerate(cotas) if cota is not None]
    if not acotadas:
        return _lp_max(matriz, terminos, objetivo)
    extra = len(acotadas)
    filas: List[List[object]] = [
        [Fraction(valor) for valor in fila] + [Fraction(0)] * extra
        for fila in matriz
    ]
    derechos: List[object] = [Fraction(valor) for valor in terminos]
    for posicion, columna in enumerate(acotadas):
        cota = cotas[columna]
        if isinstance(cota, bool) or not isinstance(cota, (int, Fraction)):
            raise ValueError("la cota del corte no es exacta")
        if Fraction(cota) < 0:
            raise ValueError("la cota del corte es negativa")
        fila = [Fraction(0)] * (m + extra)
        fila[columna] = Fraction(1)
        fila[m + posicion] = Fraction(1)
        filas.append(fila)
        derechos.append(Fraction(cota))
    estado, valor, solucion = _lp_max(
        filas,
        derechos,
        [Fraction(valor) for valor in objetivo] + [Fraction(0)] * extra,
    )
    if estado != "optimo" or solucion is None:
        return estado, valor, None
    return "optimo", valor, solucion[:m]


def _lp_max_con_rango(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    objetivo: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[object],
) -> Tuple[str, object, object]:
    """`_lp_max` con piso `x_j >= l_j` y techo `x_j <= u_j`.

    El cambio `x = l + z` deja `z >= 0`, `z <= u - l` y un derecho `b - M l`;
    el valor devuelto vuelve al espacio original sumando `c . l`.
    """

    n = len(matriz)
    m = len(objetivo)
    if len(terminos) != n:
        raise ValueError("el corte no tiene un termino por ecuacion")
    if len(inferiores) != m or len(superiores) != m:
        raise ValueError("el corte no tiene una cota por variable")
    for fila in matriz:
        if len(fila) != m:
            raise ValueError("la matriz del corte no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ValueError("la matriz del corte no es entera")
    for valor in terminos:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ValueError("el termino del corte no es entero")
    for valor in objetivo:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ValueError("el objetivo del corte no es entero")
    pisos: List[Fraction] = []
    for valor in inferiores:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ValueError("el piso del corte no es entero")
        if valor < 0:
            raise ValueError("el piso del corte es negativo")
        pisos.append(Fraction(valor))
    cotas: List[object] = []
    for columna, valor in enumerate(superiores):
        if valor is not None:
            if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
                raise ValueError("la cota del corte no es exacta")
            if Fraction(valor) < pisos[columna]:
                raise ValueError("la cota del corte es menor que su piso")
            cotas.append(Fraction(valor) - pisos[columna])
        else:
            cotas.append(None)
    derechos = [
        Fraction(terminos[indice])
        - sum(
            (
                Fraction(matriz[indice][columna]) * pisos[columna]
                for columna in range(m)
            ),
            Fraction(0),
        )
        for indice in range(n)
    ]
    estado, valor, solucion = _lp_con_cotas_equilibrio(
        matriz, derechos, objetivo, cotas
    )
    if estado != "optimo" or valor is None or solucion is None:
        return estado, valor, None
    original = valor + sum(
        (Fraction(objetivo[columna]) * pisos[columna] for columna in range(m)),
        Fraction(0),
    )
    return "optimo", original, tuple(
        pisos[columna] + solucion[columna] for columna in range(m)
    )


def _lp_rango(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    columna: int,
) -> Tuple[str, object, object]:
    """Rango exacto de una variable sobre `A x = b`, `x >= 0`."""

    m = len(matriz[0]) if matriz else 0
    estado, _valor, _solucion = _lp_max(matriz, terminos, [0] * m)
    if estado != "optimo":
        return estado, None, None
    maximo_c = [1 if indice == columna else 0 for indice in range(m)]
    estado, maximo, _solucion = _lp_max(matriz, terminos, maximo_c)
    if estado != "optimo":
        return estado, None, None
    minimo_c = [-1 if indice == columna else 0 for indice in range(m)]
    estado, negativo, _solucion = _lp_max(matriz, terminos, minimo_c)
    if estado != "optimo":
        return estado, None, None
    if maximo is None or negativo is None:
        return "ilimitado", None, None
    return "optimo", -negativo, maximo


def _lp_rango_ext(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    columna: int,
    cotas: Sequence[object] = (),
    inferiores: Sequence[int] = (),
) -> Tuple[str, object, object]:
    """Rango exacto `[minimo, maximo]`, con `maximo = None` cuando es `inf`.

    A diferencia de `_lp_rango`, no pierde el minimo cuando la variable es
    ilimitada por arriba. Con `cotas` (techo) e `inferiores` (piso) un corte
    declarado convierte el rayo en banda finita o vuelve el corte infactible.
    """

    m = len(matriz[0]) if matriz else 0
    if not cotas:
        cotas = [None] * m
    if not inferiores:
        inferiores = [0] * m

    def resolver(objetivo: Sequence[int]):
        return _lp_max_con_rango(matriz, terminos, objetivo, inferiores, cotas)

    estado, _valor, _solucion = resolver([0] * m)
    if estado != "optimo":
        return estado, None, None
    negativo_c = [-1 if indice == columna else 0 for indice in range(m)]
    estado, negativo, _solucion = resolver(negativo_c)
    if estado != "optimo" or negativo is None:
        return estado, None, None
    positivo_c = [1 if indice == columna else 0 for indice in range(m)]
    estado, maximo, _solucion = resolver(positivo_c)
    if estado == "ilimitado":
        return "optimo", -negativo, None
    if estado != "optimo":
        return estado, None, None
    return "optimo", -negativo, maximo


def _texto_cota(valor: object) -> str:
    """Serializa una cota exacta: `"p/q"` para racionales y `"inf"` sin techo."""

    return "inf" if valor is None else str(valor)


def _granularidad_de_red(
    grafos: Dict[str, Dict[str, Tuple[str, int]]],
) -> Dict[str, int]:
    """La unidad mayor de cada SKU como divisor exacto de la terminal (anillo 10).

    `1 caja = 12 pieza` fija `g = 12`; una cadena `caja -> docena -> pieza`
    fija el mcd de los factores de sus unidades no terminales. Dos terminales
    incompatibles no fijan granularidad: `1` evita una obstruccion falsa.
    """

    granularidades: Dict[str, int] = {}
    for sku, grafo in grafos.items():
        destinos = {destino for destino, _factor in grafo.values()}
        terminales = sorted(destinos - set(grafo))
        if len(terminales) != 1:
            granularidades[sku] = 1
            continue
        terminal = terminales[0]
        granularidad = 0
        for origen in grafo:
            actual = origen
            factor = 1
            vistas = set()
            while actual in grafo:
                if actual in vistas:
                    break
                vistas.add(actual)
                actual, multiplicador = grafo[actual]
                factor *= multiplicador
            if actual == terminal and factor > 1:
                granularidad = (
                    factor if granularidad == 0 else _gcd(granularidad, factor)
                )
        granularidades[sku] = granularidad or 1
    return granularidades


def _mcm(valores: Sequence[int]) -> int:
    """Minimo comun multiplo exacto de enteros positivos."""

    resultado = 1
    for valor in valores:
        resultado = resultado * valor // _gcd(resultado, valor)
    return resultado


def _semigrupo_contiene(generadores: Sequence[int], objetivo: int) -> bool:
    """¿Es `objetivo` una combinacion no negativa entera de `generadores`?

    Semigrupo numerico por caminos minimos entre residuos modulo el menor
    generador. Los generadores deben ser positivos; cero es la combinacion
    vacia y un objetivo negativo no se representa.
    """

    if objetivo < 0:
        return False
    limpios = sorted({int(generador) for generador in generadores if generador > 0})
    if not limpios:
        return objetivo == 0
    if objetivo == 0:
        return True
    modulo = limpios[0]
    if modulo == 1:
        return True
    infinito = objetivo + 1
    distancia = [infinito] * modulo
    distancia[0] = 0
    cambio = True
    while cambio:
        cambio = False
        for residuo in range(modulo):
            base = distancia[residuo]
            if base >= infinito:
                continue
            for generador in limpios[1:]:
                siguiente = (residuo + generador) % modulo
                candidato = base + generador
                if candidato < distancia[siguiente]:
                    distancia[siguiente] = candidato
                    cambio = True
    return distancia[objetivo % modulo] <= objetivo


#: Tope de estados de la proyeccion entera de una fila. Un corte ciego tiene
#: pocas variables y numeros chicos; si el producto de rangos lo supera, el
#: anillo 12 se calla en vez de publicar una contraccion que no puede probar.
_TOPE_PROYECCION = 200000


def _piso_fraccion(valor: Fraction) -> int:
    """Mayor entero `<= valor`, exacto y sin `float`."""

    return valor.numerator // valor.denominator


def _techo_fraccion(valor: Fraction) -> int:
    """Menor entero `>= valor`, exacto y sin `float`."""

    return -((-valor.numerator) // valor.denominator)


def _cotas_implicadas(
    coeficientes: Sequence[int],
    objetivo: int,
    inferiores: Sequence[int],
    superiores: Sequence[object],
) -> Tuple[List[int], List[object]]:
    """Aprieta `l_j <= x_j <= u_j` usando una fila y las cotas de las demas."""

    lows = [int(valor) for valor in inferiores]
    highs: List[object] = list(superiores)
    for _ in range(len(coeficientes) + 1):
        cambio = False
        for indice, coeficiente in enumerate(coeficientes):
            if coeficiente == 0:
                continue
            minimo = Fraction(0)
            maximo = Fraction(0)
            infinito_abajo = False
            infinito_arriba = False
            for otro, otro_coeficiente in enumerate(coeficientes):
                if otro == indice or otro_coeficiente == 0:
                    continue
                piso = lows[otro]
                techo = highs[otro]
                if otro_coeficiente > 0:
                    minimo += otro_coeficiente * piso
                    if techo is None:
                        infinito_arriba = True
                    else:
                        maximo += otro_coeficiente * techo
                else:
                    if techo is None:
                        infinito_abajo = True
                    else:
                        minimo += otro_coeficiente * techo
                    maximo += otro_coeficiente * piso
            if coeficiente > 0:
                bajo = (
                    None
                    if infinito_arriba
                    else (Fraction(objetivo) - maximo) / coeficiente
                )
                alto = (
                    None
                    if infinito_abajo
                    else (Fraction(objetivo) - minimo) / coeficiente
                )
            else:
                bajo = (
                    None
                    if infinito_abajo
                    else (Fraction(objetivo) - minimo) / coeficiente
                )
                alto = (
                    None
                    if infinito_arriba
                    else (Fraction(objetivo) - maximo) / coeficiente
                )
            nuevo_bajo = lows[indice]
            if bajo is not None:
                nuevo_bajo = max(nuevo_bajo, _techo_fraccion(bajo))
            nuevo_alto = highs[indice]
            if alto is not None:
                techo_entero = _piso_fraccion(alto)
                nuevo_alto = (
                    techo_entero
                    if nuevo_alto is None
                    else min(int(nuevo_alto), techo_entero)
                )
            if nuevo_bajo != lows[indice] or nuevo_alto != highs[indice]:
                lows[indice] = nuevo_bajo
                highs[indice] = nuevo_alto
                cambio = True
        if not cambio:
            break
    return lows, highs


def _proyeccion_entera_fila(
    coeficientes: Sequence[int],
    objetivo: int,
    inferiores: Sequence[int],
    superiores: Sequence[object],
) -> object:
    """Valores enteros que cada variable puede tomar en una fila.

    Devuelve `("factible", rangos)` con los extremos enteros alcanzables por
    cada variable, `("infactible", None)` si la fila no tiene solucion entera,
    o `None` si el espacio de busqueda supera `_TOPE_PROYECCION`.
    """

    lows, highs = _cotas_implicadas(
        coeficientes, objetivo, inferiores, superiores
    )
    for indice, alto in enumerate(highs):
        if alto is not None and lows[indice] > int(alto):
            return "infactible", None
    activos = [
        indice for indice, coeficiente in enumerate(coeficientes) if coeficiente != 0
    ]
    if not activos:
        if objetivo != 0:
            return "infactible", None
        return "factible", [
            (lows[indice], highs[indice]) for indice in range(len(coeficientes))
        ]
    if any(highs[indice] is None for indice in activos):
        return None
    tope = 1
    for indice in activos:
        alto = int(highs[indice])
        tope *= alto - lows[indice] + 1
        if tope > _TOPE_PROYECCION:
            return None
    sumas = {0}
    for indice in activos:
        coeficiente = coeficientes[indice]
        alto = int(highs[indice])
        nuevas = set()
        for suma in sumas:
            for valor in range(lows[indice], alto + 1):
                nuevas.add(suma + coeficiente * valor)
        sumas = nuevas
        if len(sumas) > _TOPE_PROYECCION:
            return None
    if objetivo not in sumas:
        return "infactible", None
    rangos: List[Tuple[int, object]] = []
    for indice, coeficiente in enumerate(coeficientes):
        if coeficiente == 0:
            rangos.append((lows[indice], highs[indice]))
            continue
        otros = {0}
        for otro in activos:
            if otro == indice:
                continue
            otro_coeficiente = coeficientes[otro]
            alto = int(highs[otro])
            nuevas = set()
            for suma in otros:
                for valor in range(lows[otro], alto + 1):
                    nuevas.add(suma + otro_coeficiente * valor)
            otros = nuevas
            if len(otros) > _TOPE_PROYECCION:
                return None
        valores = [
            valor
            for valor in range(lows[indice], int(highs[indice]) + 1)
            if objetivo - coeficiente * valor in otros
        ]
        if not valores:
            return "infactible", None
        rangos.append((valores[0], valores[-1]))
    return "factible", rangos


def _residuo_aislado(
    coeficientes: Sequence[int],
    objetivo: int,
    inferiores: Sequence[int],
    superiores: Sequence[object],
    indice: int,
) -> object:
    """Congruencia que refuta la fila aislando una variable, si existe."""

    coeficiente = coeficientes[indice]
    if coeficiente == 0:
        return None
    divisor_otros = 0
    for otro, otro_coeficiente in enumerate(coeficientes):
        if otro != indice and otro_coeficiente != 0:
            divisor_otros = _gcd(divisor_otros, abs(otro_coeficiente))
    comun = _gcd(abs(coeficiente), divisor_otros)
    if objetivo % comun != 0:
        return None, comun, objetivo % comun
    if divisor_otros == 0:
        return None
    modulo = divisor_otros // comun
    if modulo <= 1:
        return None
    factor = (coeficiente // comun) % modulo
    if _gcd(factor, modulo) != 1:
        return None
    inverso = pow(factor, -1, modulo)
    residuo = (((objetivo // comun) % modulo) * inverso) % modulo
    lows, highs = _cotas_implicadas(
        coeficientes, objetivo, inferiores, superiores
    )
    piso = lows[indice]
    techo = highs[indice]
    primero = piso + ((residuo - piso) % modulo)
    if techo is None or primero <= int(techo):
        return None
    return indice, modulo, residuo


def _certificado_congruencia(
    coeficientes: Sequence[int],
    objetivo: int,
    inferiores: Sequence[int],
    superiores: Sequence[object],
) -> object:
    """Primer residuo aislado que refuta la fila, probando cada variable."""

    for indice in range(len(coeficientes)):
        resultado = _residuo_aislado(
            coeficientes, objetivo, inferiores, superiores, indice
        )
        if resultado is not None:
            return resultado
    return None


def _testigo_gomory_de_fila(
    vertices: Sequence[str],
    sku: str,
    unidad: str,
    bordes: Sequence[str],
    coeficientes: Sequence[int],
    termino: int,
    inferiores: Sequence[int],
    superiores: Sequence[object],
    motivo: str,
) -> Dict[str, object]:
    """Certificado entero para una fila sin solucion entera (anillo 12c)."""

    coeficientes_enteros = tuple(int(valor) for valor in coeficientes)
    divisor = 0
    for coeficiente in coeficientes_enteros:
        divisor = _gcd(divisor, abs(coeficiente))

    def cuerpo(modulo: int, residuo: int, variable: str) -> Dict[str, object]:
        return {
            "vertices": list(vertices),
            "sku": sku,
            "unidad": unidad,
            "bordes": list(bordes),
            "motivo": motivo,
            "variable": variable,
            "coeficientes": list(coeficientes_enteros),
            "termino": termino,
            "modulo": modulo,
            "residuo": residuo,
            "inferiores": [int(valor) for valor in inferiores],
            "superiores": list(superiores),
        }

    if divisor > 0:
        residuo_total = termino % divisor
        if residuo_total != 0:
            return cuerpo(divisor, residuo_total, "")
    certificado = _certificado_congruencia(
        coeficientes_enteros, termino, inferiores, superiores
    )
    if certificado is not None:
        indice, modulo, residuo = certificado
        return cuerpo(modulo, residuo, "" if indice is None else bordes[indice])
    return cuerpo(0, 0, "")


def _testigo_gomory_cierra(testigo: Dict[str, object]) -> bool:
    """Comprueba un certificado de Chvatal-Gomory con enteros, sin LP.

    Una congruencia aislada se cierra comprobando que el residuo de la variable
    no cae dentro de su banda entera. El respaldo `modulo = 0` se cierra por
    semigrupo cuando todos los coeficientes tienen el mismo signo, o por
    proyeccion entera exacta cuando la fila esta acotada. Nunca se reempaqueta
    ni se ramifica: solo se suman enteros y se recorre un rango declarado.
    """

    if not isinstance(testigo, dict):
        return False
    claves = {
        "vertices",
        "sku",
        "unidad",
        "bordes",
        "motivo",
        "variable",
        "coeficientes",
        "termino",
        "modulo",
        "residuo",
        "inferiores",
        "superiores",
    }
    if set(testigo) != claves:
        return False
    bordes = testigo["bordes"]
    coeficientes = testigo["coeficientes"]
    inferiores = testigo["inferiores"]
    superiores = testigo["superiores"]
    if not isinstance(bordes, list) or not all(isinstance(x, str) for x in bordes):
        return False
    for lista in (coeficientes, inferiores):
        if not isinstance(lista, list):
            return False
        for valor in lista:
            if isinstance(valor, bool) or not isinstance(valor, int):
                return False
    if not isinstance(superiores, list):
        return False
    for valor in superiores:
        if valor is not None and (
            isinstance(valor, bool) or not isinstance(valor, int)
        ):
            return False
    termino = testigo["termino"]
    modulo = testigo["modulo"]
    residuo = testigo["residuo"]
    for valor in (termino, modulo, residuo):
        if isinstance(valor, bool) or not isinstance(valor, int):
            return False
    if not isinstance(testigo["variable"], str):
        return False
    if not isinstance(testigo["motivo"], str) or not testigo["motivo"]:
        return False
    if not isinstance(testigo["sku"], str) or not isinstance(testigo["unidad"], str):
        return False
    if not isinstance(testigo["vertices"], list):
        return False
    columnas = len(bordes)
    if not (
        len(coeficientes) == columnas
        and len(inferiores) == columnas
        and len(superiores) == columnas
    ):
        return False
    for indice in range(columnas):
        if inferiores[indice] < 0:
            return False
        alto = superiores[indice]
        if alto is not None and int(alto) < inferiores[indice]:
            return False
    if modulo < 0 or residuo < 0:
        return False
    if modulo == 0:
        if residuo != 0:
            return False
        activos = [
            (indice, coeficiente)
            for indice, coeficiente in enumerate(coeficientes)
            if coeficiente != 0
        ]
        if not activos:
            return termino != 0
        signos = {1 if coeficiente > 0 else -1 for _indice, coeficiente in activos}
        if len(signos) == 1:
            generadores = [abs(coeficiente) for _indice, coeficiente in activos]
            if not _semigrupo_contiene(generadores, abs(termino)):
                return True
        proyeccion = _proyeccion_entera_fila(
            coeficientes, termino, inferiores, superiores
        )
        return proyeccion is not None and proyeccion[0] == "infactible"
    if modulo == 1 or residuo >= modulo:
        return False
    variable = testigo["variable"]
    if variable:
        if bordes.count(variable) != 1:
            return False
        indice = bordes.index(variable)
        coeficiente = coeficientes[indice]
        if coeficiente == 0:
            return False
        divisor_otros = 0
        for otro, otro_coeficiente in enumerate(coeficientes):
            if otro != indice and otro_coeficiente != 0:
                divisor_otros = _gcd(divisor_otros, abs(otro_coeficiente))
        comun = _gcd(abs(coeficiente), divisor_otros)
        if termino % comun != 0:
            return False
        if divisor_otros == 0 or modulo != divisor_otros // comun:
            return False
        factor = (coeficiente // comun) % modulo
        if _gcd(factor, modulo) != 1:
            return False
        if (factor * residuo) % modulo != (termino // comun) % modulo:
            return False
        lows, highs = _cotas_implicadas(
            coeficientes, termino, inferiores, superiores
        )
        alto = highs[indice]
        if alto is None:
            return False
        piso = lows[indice]
        primero = piso + ((residuo - piso) % modulo)
        return primero > int(alto)
    divisor = 0
    for coeficiente in coeficientes:
        divisor = _gcd(divisor, abs(coeficiente))
    return divisor == modulo and termino % divisor == residuo != 0


def _farkas(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    cotas: Sequence[object] = (),
    inferiores: Sequence[int] = (),
) -> object:
    """Certificado entero de infactibilidad, escalado por el mcm.

    Busca `y` libre, `beta >= 0` (techos) y `alpha >= 0` (pisos) con
    `y^T M + beta^T - alpha^T >= 0` y `y^T b + beta^T u - alpha^T l = -1`;
    despues multiplica por el mcm de los denominadores y comprueba el cierre
    con multiplicacion entera. Devuelve `(y, beta, alpha)` o `None`.
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if len(terminos) != filas:
        return None
    if not cotas:
        cotas = [None] * columnas
    if not inferiores:
        inferiores = [0] * columnas
    if len(cotas) != columnas or len(inferiores) != columnas:
        return None
    acotadas = {
        indice: posicion
        for posicion, indice in enumerate(
            indice for indice, cota in enumerate(cotas) if cota is not None
        )
    }
    con_piso = {
        indice: posicion
        for posicion, indice in enumerate(
            indice for indice, piso in enumerate(inferiores) if piso > 0
        )
    }
    total_y = filas
    total_beta = len(acotadas)
    total_alpha = len(con_piso)
    base_beta = 2 * total_y
    base_alpha = base_beta + total_beta
    base_slack = base_alpha + total_alpha
    total_variables = base_slack + columnas
    matriz_lp: List[List[int]] = []
    derechos: List[int] = []
    for columna in range(columnas):
        fila = [0] * total_variables
        for indice in range(total_y):
            coeficiente = int(matriz[indice][columna])
            fila[indice] = coeficiente
            fila[total_y + indice] = -coeficiente
        if columna in acotadas:
            fila[base_beta + acotadas[columna]] = 1
        if columna in con_piso:
            fila[base_alpha + con_piso[columna]] = -1
        fila[base_slack + columna] = -1
        matriz_lp.append(fila)
        derechos.append(0)
    normalizacion = [0] * total_variables
    for indice in range(total_y):
        valor = int(terminos[indice])
        normalizacion[indice] = valor
        normalizacion[total_y + indice] = -valor
    for columna, posicion in acotadas.items():
        cota = cotas[columna]
        if cota is None:
            return None
        normalizacion[base_beta + posicion] = int(cota)
    for columna, posicion in con_piso.items():
        normalizacion[base_alpha + posicion] = -int(inferiores[columna])
    matriz_lp.append(normalizacion)
    derechos.append(-1)
    estado, _valor, solucion = _lp_max(
        matriz_lp, derechos, [0] * total_variables
    )
    if estado != "optimo" or solucion is None:
        return None
    y = tuple(
        solucion[indice] - solucion[total_y + indice] for indice in range(total_y)
    )
    beta = [Fraction(0)] * columnas
    for columna, posicion in acotadas.items():
        beta[columna] = solucion[base_beta + posicion]
    alpha = [Fraction(0)] * columnas
    for columna, posicion in con_piso.items():
        alpha[columna] = solucion[base_alpha + posicion]
    denominadores = [
        valor.denominator for valor in y + tuple(beta) + tuple(alpha) if valor
    ]
    escala = _mcm(denominadores) if denominadores else 1
    y_entero = tuple(int(valor * escala) for valor in y)
    beta_entero = tuple(int(valor * escala) for valor in beta)
    alpha_entero = tuple(int(valor * escala) for valor in alpha)
    if not _testigo_cierra(
        matriz, terminos, cotas, inferiores, y_entero, beta_entero, alpha_entero
    ):
        return None
    return y_entero, beta_entero, alpha_entero


def _testigo_cierra(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    cotas: Sequence[object],
    inferiores: Sequence[int],
    y: Sequence[int],
    beta: Sequence[int],
    alpha: Sequence[int],
) -> bool:
    """Comprueba un testigo de Farkas con multiplicacion entera, sin LP."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if len(y) != filas or len(beta) != columnas or len(alpha) != columnas:
        return False
    for columna in range(columnas):
        izquierda = (
            sum(
                int(y[indice]) * int(matriz[indice][columna])
                for indice in range(filas)
            )
            + int(beta[columna])
            - int(alpha[columna])
        )
        if izquierda < 0:
            return False
    derecha = sum(int(y[indice]) * int(terminos[indice]) for indice in range(filas))
    for columna in range(columnas):
        if cotas[columna] is not None:
            derecha += int(beta[columna]) * int(cotas[columna])
        derecha -= int(alpha[columna]) * int(inferiores[columna])
    return derecha < 0


def _exceso_de_capacidad(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    cotas: Sequence[object],
    inferiores: Sequence[int] = (),
) -> object:
    """Ampliacion total minima de los techos que devuelve factibilidad.

    Con pisos `x_j >= l_j` se resuelve en el espacio desplazado `x = l + z`,
    de modo que el techo efectivo es `u_j - l_j`.
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if not inferiores:
        inferiores = [0] * columnas
    if len(inferiores) != columnas:
        raise ValueError("el exceso no tiene un piso por variable")
    acotadas = [indice for indice, cota in enumerate(cotas) if cota is not None]
    if not acotadas:
        return Fraction(0)
    total = columnas + 2 * len(acotadas)
    nuevas_filas: List[List[int]] = []
    derechos: List[int] = []
    desplazamiento = [int(valor) for valor in inferiores]
    for indice in range(filas):
        fila = [int(valor) for valor in matriz[indice]] + [0] * (2 * len(acotadas))
        nuevas_filas.append(fila)
        derechos.append(
            int(terminos[indice])
            - sum(
                int(matriz[indice][columna]) * desplazamiento[columna]
                for columna in range(columnas)
            )
        )
    for posicion, columna in enumerate(acotadas):
        fila = [0] * total
        fila[columna] = 1
        fila[columnas + posicion] = -1
        fila[columnas + len(acotadas) + posicion] = 1
        nuevas_filas.append(fila)
        derechos.append(int(cotas[columna]) - desplazamiento[columna])
    objetivo = [0] * total
    for posicion in range(len(acotadas)):
        objetivo[columnas + posicion] = -1
    estado, valor, _solucion = _lp_max(nuevas_filas, derechos, objetivo)
    if estado != "optimo" or valor is None:
        return None
    return -valor


# ---------------------------------------------------------------------------
# Anillo 13: reticulo acoplado, casco entero y capacidades compartidas.
# ---------------------------------------------------------------------------

def _smith_con_transformaciones(
    matriz: Sequence[Sequence[int]],
) -> Tuple[List[List[int]], List[List[int]], List[List[int]]]:
    """Forma normal de Smith exacta con sus dos transformaciones unimodulares.

    Devuelve `(D, U, V)` con `D = U M V`, `D` diagonal, sus enteros no nulos
    en cadena de divisibilidad (`d_i | d_{i+1}`) y `U`, `V` unimodulares
    enteras. La eliminacion es entera en cada paso: no hay `float` ni
    redondeo. La forma se usa para decidir si `b` cae en el reticulo `M Z^n`
    y para construir un testigo de obstruccion cuando no cae.
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    for fila in matriz:
        if len(fila) != columnas:
            raise ValueError("la matriz del reticulo no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ValueError(
                    "la matriz del reticulo no es entera"
                )

    def identidad(n: int) -> List[List[int]]:
        return [[1 if i == j else 0 for j in range(n)] for i in range(n)]

    def coeficientes(a: int, b: int) -> Tuple[int, int, int]:
        if b == 0:
            if a == 0:
                return 0, 0, 0
            return abs(a), 1 if a > 0 else -1, 0
        viejo_r, r = a, b
        viejo_s, s = 1, 0
        viejo_t, t = 0, 1
        while r:
            cociente = viejo_r // r
            viejo_r, r = r, viejo_r - cociente * r
            viejo_s, s = s, viejo_s - cociente * s
            viejo_t, t = t, viejo_t - cociente * t
        if viejo_r < 0:
            return -viejo_r, -viejo_s, -viejo_t
        return viejo_r, viejo_s, viejo_t

    A = [list(fila) for fila in matriz]
    U = identidad(filas)
    V = identidad(columnas)
    pivote = 0
    vueltas = 0
    while pivote < min(filas, columnas):
        vueltas += 1
        if vueltas > 200000:  # pragma: no cover - salvaguarda de entrada enorme
            raise ValueError("la forma de Smith no convergio")
        if all(
            A[i][j] == 0
            for i in range(pivote, filas)
            for j in range(pivote, columnas)
        ):
            break
        if A[pivote][pivote] == 0:
            encontrado = False
            for i in range(pivote, filas):
                for j in range(pivote, columnas):
                    if A[i][j] == 0:
                        continue
                    if i != pivote:
                        A[pivote], A[i] = A[i], A[pivote]
                        U[pivote], U[i] = U[i], U[pivote]
                    if j != pivote:
                        for r in range(filas):
                            A[r][pivote], A[r][j] = A[r][j], A[r][pivote]
                        for r in range(columnas):
                            V[r][pivote], V[r][j] = V[r][j], V[r][pivote]
                    encontrado = True
                    break
                if encontrado:
                    break
        while True:
            for i in range(pivote + 1, filas):
                if A[i][pivote] == 0:
                    continue
                a, b = A[pivote][pivote], A[i][pivote]
                if b % a == 0:
                    cociente = b // a
                    A[i] = [
                        A[i][k] - cociente * A[pivote][k]
                        for k in range(columnas)
                    ]
                    U[i] = [
                        U[i][k] - cociente * U[pivote][k]
                        for k in range(filas)
                    ]
                else:
                    g, x, y = coeficientes(a, b)
                    fila_pivote = A[pivote][:]
                    fila_i = A[i][:]
                    A[pivote] = [
                        x * fila_pivote[k] + y * fila_i[k]
                        for k in range(columnas)
                    ]
                    A[i] = [
                        (-b // g) * fila_pivote[k] + (a // g) * fila_i[k]
                        for k in range(columnas)
                    ]
                    u_pivote = U[pivote][:]
                    u_i = U[i][:]
                    U[pivote] = [
                        x * u_pivote[k] + y * u_i[k] for k in range(filas)
                    ]
                    U[i] = [
                        (-b // g) * u_pivote[k] + (a // g) * u_i[k]
                        for k in range(filas)
                    ]
            for j in range(pivote + 1, columnas):
                if A[pivote][j] == 0:
                    continue
                a, b = A[pivote][pivote], A[pivote][j]
                if b % a == 0:
                    cociente = b // a
                    for r in range(filas):
                        A[r][j] -= cociente * A[r][pivote]
                    for r in range(columnas):
                        V[r][j] -= cociente * V[r][pivote]
                else:
                    g, x, y = coeficientes(a, b)
                    columna_pivote = [A[r][pivote] for r in range(filas)]
                    columna_j = [A[r][j] for r in range(filas)]
                    for r in range(filas):
                        A[r][pivote] = x * columna_pivote[r] + y * columna_j[r]
                        A[r][j] = (
                            (-b // g) * columna_pivote[r]
                            + (a // g) * columna_j[r]
                        )
                    v_pivote = [V[r][pivote] for r in range(columnas)]
                    v_j = [V[r][j] for r in range(columnas)]
                    for r in range(columnas):
                        V[r][pivote] = x * v_pivote[r] + y * v_j[r]
                        V[r][j] = (
                            (-b // g) * v_pivote[r]
                            + (a // g) * v_j[r]
                        )
            if all(
                A[i][pivote] == 0 for i in range(pivote + 1, filas)
            ) and all(
                A[pivote][j] == 0 for j in range(pivote + 1, columnas)
            ):
                break
        malo = None
        for i in range(pivote + 1, filas):
            for j in range(pivote + 1, columnas):
                if A[i][j] != 0 and A[i][j] % A[pivote][pivote] != 0:
                    malo = i
                    break
            if malo is not None:
                break
        if malo is not None:
            A[pivote] = [
                A[pivote][k] + A[malo][k] for k in range(columnas)
            ]
            U[pivote] = [
                U[pivote][k] + U[malo][k] for k in range(filas)
            ]
            continue
        if A[pivote][pivote] < 0:
            A[pivote] = [-valor for valor in A[pivote]]
            U[pivote] = [-valor for valor in U[pivote]]
        pivote += 1
    return A, U, V


def _hnf_filas(
    vectores: Sequence[Sequence[int]],
) -> Tuple[Tuple[int, ...], ...]:
    """Forma normal de Hermite por filas de un conjunto de vectores enteros.

    Elimina de abajo arriba y reduce tambien las filas superiores, de modo que
    la base del reticulo sea unica. Un vector nulo se descarta; una entrada no
    entera levanta.
    """

    filas = [list(vector) for vector in vectores if any(vector)]
    if not filas:
        return ()
    columnas = len(filas[0])
    for fila in filas:
        if len(fila) != columnas:
            raise ValueError("los vectores del reticulo no son rectangulares")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ValueError(
                    "el vector del reticulo no es entero"
                )

    def coeficientes(a: int, b: int) -> Tuple[int, int, int]:
        viejo_r, r = a, b
        viejo_s, s = 1, 0
        viejo_t, t = 0, 1
        while r:
            cociente = viejo_r // r
            viejo_r, r = r, viejo_r - cociente * r
            viejo_s, s = s, viejo_s - cociente * s
            viejo_t, t = t, viejo_t - cociente * t
        if viejo_r < 0:
            return -viejo_r, -viejo_s, -viejo_t
        return viejo_r, viejo_s, viejo_t

    rango = 0
    for columna in range(columnas):
        if rango >= len(filas):
            break
        pivote = next(
            (i for i in range(rango, len(filas)) if filas[i][columna] != 0),
            None,
        )
        if pivote is None:
            continue
        filas[rango], filas[pivote] = filas[pivote], filas[rango]
        for i in range(rango + 1, len(filas)):
            if filas[i][columna] == 0:
                continue
            a, b = filas[rango][columna], filas[i][columna]
            if b % a == 0:
                cociente = b // a
                filas[i] = [
                    filas[i][k] - cociente * filas[rango][k]
                    for k in range(columnas)
                ]
            else:
                g, x, y = coeficientes(a, b)
                fila_rango = filas[rango][:]
                fila_i = filas[i][:]
                filas[rango] = [
                    x * fila_rango[k] + y * fila_i[k]
                    for k in range(columnas)
                ]
                filas[i] = [
                    (-b // g) * fila_rango[k] + (a // g) * fila_i[k]
                    for k in range(columnas)
                ]
        if filas[rango][columna] < 0:
            filas[rango] = [-valor for valor in filas[rango]]
        for i in range(rango):
            cociente = filas[i][columna] // filas[rango][columna]
            if cociente:
                filas[i] = [
                    filas[i][k] - cociente * filas[rango][k]
                    for k in range(columnas)
                ]
        rango += 1
    return tuple(tuple(fila) for fila in filas[:rango])


def _nucleo_entero(matriz: Sequence[Sequence[int]]) -> Tuple[Tuple[int, ...], ...]:
    """Base entera del nucleo `{x en Z^n : M x = 0}`, en forma de filas.

    Las columnas libres de la transformacion `V` de Smith generan el nucleo
    sobre `Z`; la forma normal de Hermite las reordena para que dos corridas
    sobre la misma matriz produzcan la misma base.
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0:
        return ()
    D, _U, V = _smith_con_transformaciones(matriz)
    rango = 0
    while rango < min(filas, columnas) and D[rango][rango] != 0:
        rango += 1
    generadores = [
        tuple(V[i][j] for i in range(columnas)) for j in range(rango, columnas)
    ]
    return tuple(_hnf_filas(generadores))


def _primitivo(valores: Sequence[int]) -> Tuple[int, ...]:
    """Divide por el gcd y fija el signo del primer coeficiente no nulo."""

    divisor = 0
    for valor in valores:
        divisor = _gcd(divisor, abs(int(valor)))
    if divisor == 0:
        return tuple(int(valor) for valor in valores)
    normalizados = tuple(int(valor) // divisor for valor in valores)
    for valor in normalizados:
        if valor:
            return normalizados if valor > 0 else tuple(-x for x in normalizados)
    return normalizados


def _testigo_reticulo_acoplado(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    limite: int = 2,
) -> Optional[
    Tuple[Tuple[int, ...], Tuple[int, ...], int, int, int]
]:
    """Congruencia entera que ninguna combinacion de filas puede satisfacer.

    Busca un multiplicador entero `lambda` con `g = gcd(lambda^T M)` y
    `lambda^T b` no divisible por `g`. Primero prueba los `lambda` pequenos
    (primitivos y con el primer signo positivo) y, si no aparece, usa una fila
    de la transformacion `U` de Smith: esa fila siempre existe cuando `b` no
    cae en el reticulo `M Z^n`. Devuelve
    `(lambda, coeficientes, termino, modulo, residuo)`.
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if filas < 2 or columnas < 2 or len(terminos) != filas:
        return None
    if limite < 1:
        return None
    candidatos = []
    for lambda_ in _producto_entero(limite, filas):
        if not any(lambda_):
            continue
        divisor = 0
        for valor in lambda_:
            divisor = _gcd(divisor, abs(valor))
        if divisor != 1:
            continue
        primero = next(valor for valor in lambda_ if valor)
        if primero < 0:
            continue
        candidatos.append(lambda_)
    candidatos.sort(
        key=lambda lambda_: (
            max(abs(valor) for valor in lambda_),
            sum(abs(valor) for valor in lambda_),
            lambda_,
        )
    )
    for lambda_ in candidatos:
        coeficientes = tuple(
            sum(lambda_[i] * matriz[i][j] for i in range(filas))
            for j in range(columnas)
        )
        divisor = 0
        for coeficiente in coeficientes:
            divisor = _gcd(divisor, abs(coeficiente))
        termino = sum(lambda_[i] * terminos[i] for i in range(filas))
        if divisor > 0 and termino % divisor != 0:
            return lambda_, coeficientes, termino, divisor, termino % divisor
    D, U, _V = _smith_con_transformaciones(matriz)
    rango = 0
    while rango < min(filas, columnas) and D[rango][rango] != 0:
        rango += 1
    transformado = [
        sum(U[i][j] * terminos[j] for j in range(filas)) for i in range(filas)
    ]
    for i in range(filas):
        if i < rango:
            if D[i][i] == 0 or transformado[i] % D[i][i] == 0:
                continue
        elif transformado[i] == 0:
            continue
        lambda_ = tuple(U[i])
        coeficientes = tuple(
            sum(lambda_[k] * matriz[k][j] for k in range(filas))
            for j in range(columnas)
        )
        divisor = 0
        for coeficiente in coeficientes:
            divisor = _gcd(divisor, abs(coeficiente))
        termino = sum(lambda_[k] * terminos[k] for k in range(filas))
        if divisor > 0 and termino % divisor != 0:
            return lambda_, coeficientes, termino, divisor, termino % divisor
    return None


def _producto_entero(limite: int, largo: int) -> List[Tuple[int, ...]]:
    """`[-limite, limite]^largo` como lista de tuplas, sin `float`."""

    return list(_itertools.product(range(-limite, limite + 1), repeat=largo))


def _dimension_afin(
    puntos: Sequence[Sequence[int]],
) -> Tuple[int, Tuple[Tuple[Tuple[int, ...], int], ...]]:
    """Dimension exacta y relaciones implicitas de un conjunto finito entero.

    La dimension es el rango de las diferencias contra el primer punto; las
    relaciones son una base de Hermite del nucleo entero de esas diferencias,
    cada una primitiva y con el primer signo positivo. Un conjunto vacio tiene
    dimension `-1`; un unico punto tiene dimension `0`.
    """

    if not puntos:
        return -1, ()
    base = tuple(int(valor) for valor in puntos[0])
    diferencias = [
        tuple(int(valor) - base[indice] for indice, valor in enumerate(punto))
        for punto in puntos[1:]
        if tuple(int(valor) for valor in punto) != base
    ]
    if not diferencias:
        dimension = 0
    else:
        dimension, _pivotes = _bareiss(diferencias)
    relaciones = []
    for vector in _nucleo_entero(diferencias):
        primitivo = _primitivo(vector)
        termino = sum(
            primitivo[indice] * base[indice] for indice in range(len(base))
        )
        relaciones.append((primitivo, termino))
    relaciones.sort()
    return dimension, tuple(relaciones)


def _dimension_racional(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
) -> Optional[int]:
    """Dimension del sistema racional `M x = b`, `l <= x <= u`.

    Se obtiene quitando al rango de `M` las variables que el propio sistema
    fija (minimo y maximo iguales). Las cotas inactivas no reducen la
    dimension; las que si lo hacen aparecen como una fila unidad adicional.
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    cotas = [
        None if techo is None else Fraction(int(techo)) for techo in superiores
    ]
    estado, _valor, _solucion = _lp_max_con_rango(
        matriz, terminos, [0] * columnas, inferiores, cotas
    )
    if estado != "optimo":
        return None
    extendida = [list(fila) for fila in matriz]
    for indice in range(columnas):
        estado_j, minimo, maximo = _lp_rango_ext(
            matriz, terminos, indice, cotas, inferiores
        )
        if estado_j != "optimo" or minimo is None or maximo is None:
            return None
        if minimo == maximo:
            fila = [0] * columnas
            fila[indice] = 1
            extendida.append(fila)
    rango, _pivotes = _bareiss(extendida) if extendida else (0, ())
    return columnas - rango


def _banda_entera_de_corte(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
) -> Optional[Tuple[Tuple[int, ...], Tuple[int, ...]]]:
    """Banda entera `[l_e, u_e]` que la relajacion permite a cada variable."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    cotas = [
        None if techo is None else Fraction(int(techo)) for techo in superiores
    ]
    lows: List[int] = []
    highs: List[int] = []
    for indice in range(columnas):
        estado_j, minimo, maximo = _lp_rango_ext(
            matriz, terminos, indice, cotas, inferiores
        )
        if estado_j != "optimo" or minimo is None or maximo is None:
            return None
        bajo = max(int(inferiores[indice]), _techo_fraccion(minimo))
        alto = _piso_fraccion(maximo)
        if superiores[indice] is not None:
            alto = min(alto, int(superiores[indice]))  # type: ignore[arg-type]
        lows.append(bajo)
        highs.append(alto)
    return tuple(lows), tuple(highs)


def _volumen_de_caja(lows: Sequence[int], highs: Sequence[int]) -> int:
    """Producto `prod (u_e - l_e + 1)`; cero si alguna banda esta vacia."""

    volumen = 1
    for bajo, alto in zip(lows, highs):
        if bajo > alto:
            return 0
        volumen *= alto - bajo + 1
    return volumen


def _puntos_de_caja(
    lows: Sequence[int],
    highs: Sequence[int],
    limite_puntos: int = 200000,
) -> Optional[List[Tuple[int, ...]]]:
    """Enumera la caja entera; `None` si su volumen supera el limite."""

    if len(lows) != len(highs):
        return None
    if _volumen_de_caja(lows, highs) > limite_puntos:
        return None
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return []
    return [
        tuple(punto)
        for punto in _itertools.product(
            *(range(bajo, alto + 1) for bajo, alto in zip(lows, highs))
        )
    ]


def _puntos_enteros_de_corte(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    lows: Sequence[int],
    highs: Sequence[int],
    limite_puntos: int = 200000,
) -> Optional[List[Tuple[int, ...]]]:
    """Los puntos de la caja que satisfacen `M x = b`, en orden lexicografico."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if len(terminos) != filas:
        return None
    puntos = _puntos_de_caja(lows, highs, limite_puntos)
    if puntos is None:
        return None
    return [
        punto
        for punto in puntos
        if all(
            sum(matriz[i][j] * punto[j] for j in range(columnas)) == terminos[i]
            for i in range(filas)
        )
    ]


def _acoplamientos_no_rectangulares(
    puntos: Sequence[Sequence[int]],
) -> Tuple[Tuple[int, int], ...]:
    """Pares de coordenadas libres cuya proyeccion no es un producto."""

    if len(puntos) < 2:
        return ()
    columnas = len(puntos[0])
    libres = [
        indice
        for indice in range(columnas)
        if len({punto[indice] for punto in puntos}) > 1
    ]
    acoplamientos: List[Tuple[int, int]] = []
    for posicion, primero in enumerate(libres):
        for segundo in libres[posicion + 1 :]:
            valores_primero = {punto[primero] for punto in puntos}
            valores_segundo = {punto[segundo] for punto in puntos}
            reales = {(punto[primero], punto[segundo]) for punto in puntos}
            if len(reales) != len(valores_primero) * len(valores_segundo):
                acoplamientos.append((primero, segundo))
    return tuple(acoplamientos)


def _casco_entero(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    limite_puntos: int = 200000,
) -> Optional[
    Tuple[
        int,
        int,
        int,
        Tuple[Tuple[Tuple[int, ...], int], ...],
        Tuple[Tuple[int, int], ...],
        str,
        int,
        Fraction,
        Tuple[Tuple[int, int], ...],
    ]
]:
    """Dimension racional y entera de un corte ciego, con sus relaciones.

    Devuelve ademas `(volumen_caja, densidad_reticulo, acoplamientos)`: cuantas
    celdas enteras permite la relajacion, que fraccion ocupa `P_Z` y que pares
    de aristas libres no forman un producto (anillo 14a).
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    dimension_racional = _dimension_racional(
        matriz, terminos, inferiores, superiores
    )
    if dimension_racional is None:
        return None
    banda = _banda_entera_de_corte(matriz, terminos, inferiores, superiores)
    if banda is None:
        return None
    lows, highs = banda
    volumen = _volumen_de_caja(lows, highs)
    if volumen == 0:
        return (
            dimension_racional,
            -1,
            0,
            (),
            (),
            "casco_entero_vacio",
            0,
            Fraction(0),
            (),
        )
    if volumen > limite_puntos:
        return None
    puntos = _puntos_enteros_de_corte(
        matriz, terminos, lows, highs, limite_puntos
    )
    if puntos is None:  # pragma: no cover - el volumen ya se acoto
        return None
    if not puntos:
        return (
            dimension_racional,
            -1,
            0,
            (),
            (),
            "casco_entero_vacio",
            volumen,
            Fraction(0),
            (),
        )
    dimension, relaciones = _dimension_afin(puntos)
    fijas = []
    for indice in range(columnas):
        valores = {punto[indice] for punto in puntos}
        if len(valores) == 1:
            fijas.append((indice, valores.pop()))
    acoplamientos = _acoplamientos_no_rectangulares(puntos)
    return (
        dimension_racional,
        dimension,
        len(puntos),
        relaciones,
        tuple(fijas),
        "",
        volumen,
        Fraction(len(puntos), volumen),
        acoplamientos,
    )


def _lp_dual_de_corte(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    objetivo: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
) -> Optional[
    Tuple[
        Tuple[Fraction, ...],
        Tuple[Fraction, ...],
        Tuple[Fraction, ...],
        Fraction,
    ]
]:
    """Multiplicadores exactos del dual de `max c . x`, `M x = b`, `l <= x <= u`."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if len(objetivo) != columnas:
        return None
    if len(terminos) != filas:
        return None
    acotadas = [
        indice for indice in range(columnas) if superiores[indice] is not None
    ]
    total = 2 * filas + columnas + len(acotadas)
    filas_dual: List[List[int]] = []
    for columna in range(columnas):
        fila = [0] * total
        for indice in range(filas):
            fila[indice] = int(matriz[indice][columna])
            fila[filas + indice] = -int(matriz[indice][columna])
        fila[2 * filas + columna] = -1
        filas_dual.append(fila)
    for posicion, columna in enumerate(acotadas):
        filas_dual[columna][2 * filas + columnas + posicion] = 1
    objetivo_dual: List[int] = []
    for indice in range(filas):
        objetivo_dual.append(-int(terminos[indice]))
        objetivo_dual.append(int(terminos[indice]))
    for columna in range(columnas):
        objetivo_dual.append(int(inferiores[columna]))
    for columna in acotadas:
        objetivo_dual.append(-int(superiores[columna]))  # type: ignore[arg-type]
    estado, valor, solucion = _lp_max(
        filas_dual, list(objetivo), objetivo_dual
    )
    if estado != "optimo" or valor is None or solucion is None:
        return None
    y = tuple(
        solucion[indice] - solucion[filas + indice] for indice in range(filas)
    )
    alpha = tuple(
        solucion[2 * filas + columnas + posicion]
        for posicion in range(len(acotadas))
    )
    beta = tuple(solucion[2 * filas + columna] for columna in range(columnas))
    return y, alpha, beta, -valor


def _brecha_integralidad(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    sentido: str,
    limite_puntos: int = 200000,
) -> Optional[
    Tuple[
        Fraction,
        int,
        Fraction,
        Tuple[int, ...],
        Tuple[Fraction, ...],
        Tuple[Fraction, ...],
        Tuple[Fraction, ...],
        Fraction,
    ]
]:
    """Optimo racional, optimo entero, brecha, testigo y dual (anillo 14b)."""

    columnas = len(matriz[0]) if matriz else 0
    if len(pesos) != columnas:
        return None
    if sentido not in ("minimizar", "maximizar"):
        return None
    banda = _banda_entera_de_corte(matriz, terminos, inferiores, superiores)
    if banda is None:
        return None
    lows, highs = banda
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    puntos = _puntos_enteros_de_corte(
        matriz, terminos, lows, highs, limite_puntos
    )
    if not puntos:
        return None
    signo = 1 if sentido == "maximizar" else -1
    objetivo = [signo * int(peso) for peso in pesos]
    cotas = [
        None if techo is None else Fraction(int(techo)) for techo in superiores
    ]
    estado, valor_racional, _solucion = _lp_max_con_rango(
        matriz, terminos, objetivo, inferiores, cotas
    )
    if estado != "optimo" or valor_racional is None:
        return None
    if sentido == "minimizar":
        valor_racional = -valor_racional
    mejor: Optional[int] = None
    testigo: Optional[Tuple[int, ...]] = None
    for punto in puntos:
        valor = sum(
            int(pesos[indice]) * punto[indice] for indice in range(columnas)
        )
        if (
            mejor is None
            or (signo * valor > signo * mejor)
            or (valor == mejor and (testigo is None or punto < testigo))
        ):
            mejor = valor
            testigo = punto
    if mejor is None or testigo is None:  # pragma: no cover - puntos no vacio
        return None
    brecha = abs(Fraction(mejor) - valor_racional)
    dual = _lp_dual_de_corte(
        matriz, terminos, objetivo, inferiores, superiores
    )
    if dual is None:
        return None
    return (
        valor_racional,
        int(mejor),
        brecha,
        testigo,
        dual[0],
        dual[1],
        dual[2],
        dual[3],
    )


def _reparacion_entera(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    limite_puntos: int = 200000,
    pesos: Optional[Sequence[int]] = None,
) -> Optional[Tuple[int, Tuple[int, ...], Tuple[int, ...]]]:
    """Punto entero de la caja que minimiza la distancia L1 a las filas.

    Sin `pesos` minimiza `sum_i |(M x - b)_i|` (anillo 14c). Con `pesos`
    minimiza `sum_i w_i |(M x - b)_i|` con `w_i >= 1` (anillo 15a).
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if any(techo is None for techo in superiores):
        return None
    if pesos is not None:
        if len(pesos) != filas:
            return None
        if any(
            isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
            for peso in pesos
        ):
            return None
        pesos_filas = tuple(int(peso) for peso in pesos)
    else:
        pesos_filas = None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    puntos = _puntos_de_caja(lows, highs, limite_puntos)
    if not puntos:
        return None
    mejor_distancia: Optional[int] = None
    mejor_punto: Optional[Tuple[int, ...]] = None
    mejor_residuo: Optional[Tuple[int, ...]] = None
    for punto in puntos:
        residuo = tuple(
            sum(matriz[i][j] * punto[j] for j in range(columnas)) - terminos[i]
            for i in range(filas)
        )
        if pesos_filas is None:
            distancia = sum(abs(valor) for valor in residuo)
        else:
            distancia = sum(
                pesos_filas[i] * abs(residuo[i]) for i in range(filas)
            )
        if (
            mejor_distancia is None
            or distancia < mejor_distancia
            or (distancia == mejor_distancia and punto < mejor_punto)  # type: ignore[operator]
        ):
            mejor_distancia = distancia
            mejor_punto = punto
            mejor_residuo = residuo
    if mejor_distancia is None or mejor_punto is None or mejor_residuo is None:
        return None
    return mejor_distancia, mejor_punto, mejor_residuo


def _multiplo_en_banda(bajo: int, alto: int, modulo: int) -> bool:
    """¿Hay algun multiplo entero de `modulo` en `[bajo, alto]`?"""

    if modulo <= 0:
        return True
    primero = -((-bajo) // modulo) * modulo
    return primero <= alto


LIMITE_DUALES = 20000

#: Anillo 18a: producto maximo de rangos que se enumera para una pareja de filas.
LIMITE_FUERTE = 20000

#: Anillo 19a: techo del producto de rangos de la proyeccion de dos agregados.
LIMITE_RANGO2 = 20000


def _distancia_a_reticulo(
    objetivo: int, bajo: int, alto: int, modulo: int
) -> Optional[int]:
    """Distancia de `objetivo` a `{k * modulo} ∩ [bajo, alto]` (16a)."""

    if modulo == 0:
        if bajo <= 0 <= alto:
            return abs(objetivo)
        return None
    primero = -((-bajo) // modulo)
    ultimo = alto // modulo
    if primero > ultimo:
        return None
    piso = objetivo // modulo
    candidatos = []
    for factor in (piso, piso + 1):
        if factor < primero:
            factor = primero
        elif factor > ultimo:
            factor = ultimo
        candidatos.append(abs(objetivo - factor * modulo))
    return min(candidatos)


def _cota_dual_entera(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    limite_duales: int = LIMITE_DUALES,
) -> Optional[Tuple[int, Tuple[int, ...], int, int, int, int]]:
    """Mejor cota dual entera de la reparacion L1 ponderada (anillo 16a)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if len(pesos) != filas:
        return None
    if any(
        isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
        for peso in pesos
    ):
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    if limite_duales < 1:
        return None
    tamano = 1
    for peso in pesos:
        tamano *= 2 * int(peso) + 1
        if tamano > limite_duales:
            break
    if tamano <= limite_duales:
        candidatos = (
            lam
            for lam in _itertools.product(
                *(range(-int(peso), int(peso) + 1) for peso in pesos)
            )
            if any(valor != 0 for valor in lam)
        )
    else:
        candidatos = (
            lam
            for indice in range(filas)
            for paso in range(1, int(pesos[indice]) + 1)
            for lam in (
                tuple(
                    paso if posicion == indice else 0 for posicion in range(filas)
                ),
                tuple(
                    -paso if posicion == indice else 0 for posicion in range(filas)
                ),
            )
        )
    mejor: Optional[Tuple[int, Tuple[int, ...], int, int, int]] = None
    explorados = 0
    for lam in candidatos:
        if any(isinstance(valor, bool) or not isinstance(valor, int) for valor in lam):
            continue
        explorados += 1
        coeficientes = [
            sum(int(lam[i]) * int(matriz[i][j]) for i in range(filas))
            for j in range(columnas)
        ]
        bajo = sum(
            coeficiente * (lows[j] if coeficiente >= 0 else highs[j])
            for j, coeficiente in enumerate(coeficientes)
        )
        alto = sum(
            coeficiente * (highs[j] if coeficiente >= 0 else lows[j])
            for j, coeficiente in enumerate(coeficientes)
        )
        modulo = 0
        for coeficiente in coeficientes:
            modulo = _gcd(modulo, abs(coeficiente))
        objetivo = sum(int(lam[i]) * int(terminos[i]) for i in range(filas))
        distancia = _distancia_a_reticulo(objetivo, bajo, alto, modulo)
        if distancia is None:
            continue
        clave = (distancia, tuple(-valor for valor in lam))
        if mejor is None or clave > (
            mejor[0],
            tuple(-valor for valor in mejor[1]),
        ):
            mejor = (distancia, tuple(int(valor) for valor in lam), bajo, alto, modulo)
    if mejor is None:
        return None
    return mejor[0], mejor[1], mejor[2], mejor[3], mejor[4], explorados


#: Anillo 17a: ancho maximo de la caja de valores que se recorre con la
#: mochila acotada exacta. Por encima, el certificado cae al reticulado 16a.
LIMITE_CG = 20000

#: Anillo 17a: cuantos valores alcanzables se publican en el certificado.
LIMITE_ALCANZABLES_CG = 256


def _alcanzables_cg(
    coeficientes: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[int],
    limite_cg: int = LIMITE_CG,
) -> Optional[Tuple[int, int, Tuple[int, ...]]]:
    """Conjunto exacto de `c . x` con `x` entero en la caja (anillo 17a)."""

    columnas = len(coeficientes)
    if columnas == 0 or len(inferiores) != columnas or len(superiores) != columnas:
        return None
    pares = [
        (int(coeficientes[j]), int(inferiores[j]), int(superiores[j]))
        for j in range(columnas)
    ]
    if any(bajo > alto for _c, bajo, alto in pares):
        return None
    bajo = sum(c * (l if c >= 0 else u) for c, l, u in pares)
    alto = sum(c * (u if c >= 0 else l) for c, l, u in pares)
    ancho = alto - bajo
    if ancho < 0 or ancho + 1 > limite_cg:
        return None
    cero = sum(c * l for c, l, u in pares)
    bits = 1 << (cero - bajo)
    mascara = (1 << (ancho + 1)) - 1
    for c, l, u in pares:
        restantes = u - l
        if c == 0 or restantes == 0:
            continue
        paso = abs(c)
        bloque = 1
        while restantes > 0:
            toma = min(bloque, restantes)
            desplazamiento = paso * toma
            if c > 0:
                bits |= bits << desplazamiento
            else:
                bits |= bits >> desplazamiento
            bits &= mascara
            restantes -= toma
            bloque <<= 1
    valores: List[int] = []
    posicion = 0
    while bits:
        if bits & 1:
            valores.append(bajo + posicion)
        bits >>= 1
        posicion += 1
    return bajo, alto, tuple(valores)


def _cota_dual_cg(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    distancia: int,
    limite_duales: int = LIMITE_DUALES,
    limite_cg: int = LIMITE_CG,
) -> Optional[
    Tuple[int, Tuple[int, ...], int, int, int, int, int, Tuple[int, int], Tuple[int, ...]]
]:
    """Cota dual exacta por el semigrupo acotado de una fila (anillo 17a)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if len(pesos) != filas:
        return None
    if any(
        isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
        for peso in pesos
    ):
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    if limite_duales < 1 or limite_cg < 1:
        return None
    tamano = 1
    for peso in pesos:
        tamano *= 2 * int(peso) + 1
        if tamano > limite_duales:
            break
    if tamano <= limite_duales:
        candidatos = (
            lam
            for lam in _itertools.product(
                *(range(-int(peso), int(peso) + 1) for peso in pesos)
            )
            if any(valor != 0 for valor in lam)
        )
    else:
        candidatos = (
            lam
            for indice in range(filas)
            for paso in range(1, int(pesos[indice]) + 1)
            for lam in (
                tuple(
                    paso if posicion == indice else 0 for posicion in range(filas)
                ),
                tuple(
                    -paso if posicion == indice else 0 for posicion in range(filas)
                ),
            )
        )
    explorados = 0
    objetivo_buscado = int(distancia)
    for lam in candidatos:
        if any(isinstance(valor, bool) or not isinstance(valor, int) for valor in lam):
            continue
        explorados += 1
        coeficientes = tuple(
            sum(int(lam[i]) * int(matriz[i][j]) for i in range(filas))
            for j in range(columnas)
        )
        conjunto = _alcanzables_cg(coeficientes, lows, highs, limite_cg)
        if conjunto is None:
            continue
        bajo, alto, valores = conjunto
        if not valores:
            continue
        objetivo = sum(int(lam[i]) * int(terminos[i]) for i in range(filas))
        base = min(valores, key=lambda valor: (abs(objetivo - valor), valor))
        cota = abs(objetivo - base)
        if cota != objetivo_buscado:
            continue
        modulo = 0
        for coeficiente in coeficientes:
            modulo = _gcd(modulo, abs(coeficiente))
        return (
            cota,
            tuple(int(valor) for valor in lam),
            bajo,
            alto,
            modulo,
            explorados,
            base,
            (valores[0], valores[-1]),
            valores,
        )
    return None


def _proyeccion_dos_vectores(
    fila_p: Sequence[int],
    fila_q: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[int],
    limite_fuerte: int = LIMITE_FUERTE,
) -> Optional[Tuple[Tuple[int, int], ...]]:
    """Conjunto exacto de pares `(p . x, q . x)` sobre la caja (18a/19a)."""

    columnas = len(fila_p)
    if columnas == 0 or len(fila_q) != columnas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    vector_p = tuple(int(valor) for valor in fila_p)
    vector_q = tuple(int(valor) for valor in fila_q)
    rango_p = sum(abs(a) * (u - l) for a, l, u in zip(vector_p, lows, highs))
    rango_q = sum(abs(a) * (u - l) for a, l, u in zip(vector_q, lows, highs))
    if (rango_p + 1) * (rango_q + 1) > limite_fuerte:
        return None
    estados: set = {(0, 0)}
    for columna in range(columnas):
        a_p = vector_p[columna]
        a_q = vector_q[columna]
        bajo = lows[columna]
        ancho = highs[columna] - bajo
        nuevo: set = set()
        for paso in range(ancho + 1):
            desplazamiento_p = a_p * (bajo + paso)
            desplazamiento_q = a_q * (bajo + paso)
            for acumulado_p, acumulado_q in estados:
                nuevo.add(
                    (
                        acumulado_p + desplazamiento_p,
                        acumulado_q + desplazamiento_q,
                    )
                )
        estados = nuevo
        if len(estados) > (rango_p + 1) * (rango_q + 1):
            return None
    return tuple(sorted(estados))


def _proyeccion_pareja(
    matriz: Sequence[Sequence[int]],
    inferiores: Sequence[int],
    superiores: Sequence[int],
    primera: int,
    segunda: int,
    limite_fuerte: int = LIMITE_FUERTE,
) -> Optional[Tuple[Tuple[int, int], ...]]:
    """Conjunto exacto de pares `(M_p . x, M_q . x)` sobre la caja (18a)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if not (0 <= primera < filas) or not (0 <= segunda < filas):
        return None
    if primera == segunda:
        return None
    return _proyeccion_dos_vectores(
        matriz[primera],
        matriz[segunda],
        inferiores,
        superiores,
        limite_fuerte=limite_fuerte,
    )


def _cota_fuerte_cg(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    distancia: int,
    testigo: Sequence[int],
    limite_fuerte: int = LIMITE_FUERTE,
) -> Optional[Tuple[int, Tuple[int, ...], int, Tuple[int, int], int]]:
    """Cota fuerte de dos filas sobre la proyeccion exacta (anillo 18a)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if len(pesos) != filas or len(testigo) != columnas:
        return None
    if any(
        isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
        for peso in pesos
    ):
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    objetivo = int(distancia)
    if objetivo <= 0 or limite_fuerte < 1:
        return None
    residuo = tuple(
        sum(int(matriz[i][j]) * int(testigo[j]) for j in range(columnas))
        - int(terminos[i])
        for i in range(filas)
    )
    exploradas = 0
    for primera in range(filas):
        for segunda in range(primera + 1, filas):
            exploradas += 1
            pares = _proyeccion_pareja(
                matriz,
                lows,
                highs,
                primera,
                segunda,
                limite_fuerte=limite_fuerte,
            )
            if pares is None:
                continue
            coste = min(
                int(pesos[primera]) * abs(valor_p - int(terminos[primera]))
                + int(pesos[segunda]) * abs(valor_q - int(terminos[segunda]))
                for valor_p, valor_q in pares
            )
            if coste != objetivo:
                continue
            multiplicadores = [0] * filas
            for indice, peso in ((primera, pesos[primera]), (segunda, pesos[segunda])):
                valor = residuo[indice]
                multiplicadores[indice] = (
                    int(peso) if valor > 0 else (-int(peso) if valor < 0 else 0)
                )
            realizado = sum(
                multiplicadores[i] * residuo[i] for i in range(filas)
            )
            if realizado != coste:
                continue
            agregada = [
                sum(
                    multiplicadores[i] * int(matriz[i][j])
                    for i in range(filas)
                )
                for j in range(columnas)
            ]
            divisor = 0
            for coeficiente in agregada:
                divisor = _gcd(divisor, abs(coeficiente))
            return (
                coste,
                tuple(multiplicadores),
                divisor,
                (primera, segunda),
                exploradas,
            )
    return None


def _cota_fuerte_rango2(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    distancia: int,
    testigo: Sequence[int],
    limite_rango2: int = LIMITE_RANGO2,
) -> Optional[
    Tuple[int, Tuple[int, ...], int, Tuple[Tuple[int, ...], Tuple[int, ...]], int]
]:
    """Cota fuerte de rango 2 sobre una particion de filas (anillo 19a)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if filas < 3:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if len(pesos) != filas or len(testigo) != columnas:
        return None
    if any(
        isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
        for peso in pesos
    ):
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    objetivo = int(distancia)
    if objetivo <= 0 or limite_rango2 < 1:
        return None
    residuo = tuple(
        sum(int(matriz[i][j]) * int(testigo[j]) for j in range(columnas))
        - int(terminos[i])
        for i in range(filas)
    )
    multiplicadores = [
        int(pesos[i]) if residuo[i] > 0 else (-int(pesos[i]) if residuo[i] < 0 else 0)
        for i in range(filas)
    ]
    activas = tuple(i for i in range(filas) if multiplicadores[i] != 0)
    if len(activas) < 3:
        return None
    if (1 << (len(activas) - 1)) - 1 > limite_rango2:
        return None
    exploradas = 0
    total = 1 << len(activas)
    for mascara in range(1, total - 1, 2):
        if not (mascara & 1):
            continue
        exploradas += 1
        grupo_a = tuple(
            activas[pos] for pos in range(len(activas)) if mascara & (1 << pos)
        )
        grupo_b = tuple(
            activas[pos] for pos in range(len(activas)) if not mascara & (1 << pos)
        )
        if not grupo_a or not grupo_b:
            continue
        vector_p = [
            sum(multiplicadores[i] * int(matriz[i][j]) for i in grupo_a)
            for j in range(columnas)
        ]
        vector_q = [
            sum(multiplicadores[i] * int(matriz[i][j]) for i in grupo_b)
            for j in range(columnas)
        ]
        pares = _proyeccion_dos_vectores(
            vector_p,
            vector_q,
            lows,
            highs,
            limite_fuerte=limite_rango2,
        )
        if pares is None:
            continue
        agregado_p = sum(multiplicadores[i] * int(terminos[i]) for i in grupo_a)
        agregado_q = sum(multiplicadores[i] * int(terminos[i]) for i in grupo_b)
        coste = min(
            abs(valor_p - agregado_p) + abs(valor_q - agregado_q)
            for valor_p, valor_q in pares
        )
        if coste != objetivo:
            continue
        divisor = 0
        for coeficiente in tuple(vector_p) + tuple(vector_q):
            divisor = _gcd(divisor, abs(coeficiente))
        return (
            coste,
            tuple(multiplicadores),
            divisor,
            (grupo_a, grupo_b),
            exploradas,
        )
    return None


def _mejor_cota_dual_cg(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    distancia: int,
    limite_duales: int = LIMITE_DUALES,
    limite_cg: int = LIMITE_CG,
) -> Optional[
    Tuple[int, Tuple[int, ...], int, int, int, int, int, Tuple[int, int], Tuple[int, ...]]
]:
    """Mejor cota escalar CG, cierre o no la distancia (anillo 20a)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if len(pesos) != filas:
        return None
    if any(
        isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
        for peso in pesos
    ):
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    if limite_duales < 1 or limite_cg < 1:
        return None
    objetivo_buscado = int(distancia)
    if objetivo_buscado <= 0:
        return None
    tamano = 1
    for peso in pesos:
        tamano *= 2 * int(peso) + 1
        if tamano > limite_duales:
            break
    if tamano <= limite_duales:
        candidatos = (
            lam
            for lam in _itertools.product(
                *(range(-int(peso), int(peso) + 1) for peso in pesos)
            )
            if any(valor != 0 for valor in lam)
        )
    else:
        candidatos = (
            lam
            for indice in range(filas)
            for paso in range(1, int(pesos[indice]) + 1)
            for lam in (
                tuple(
                    paso if posicion == indice else 0 for posicion in range(filas)
                ),
                tuple(
                    -paso if posicion == indice else 0 for posicion in range(filas)
                ),
            )
        )
    mejor: Optional[
        Tuple[
            int,
            Tuple[int, ...],
            int,
            int,
            int,
            int,
            int,
            Tuple[int, int],
            Tuple[int, ...],
        ]
    ] = None
    explorados = 0
    for lam in candidatos:
        if any(
            isinstance(valor, bool) or not isinstance(valor, int) for valor in lam
        ):
            continue
        explorados += 1
        coeficientes = tuple(
            sum(int(lam[i]) * int(matriz[i][j]) for i in range(filas))
            for j in range(columnas)
        )
        conjunto = _alcanzables_cg(coeficientes, lows, highs, limite_cg)
        if conjunto is None:
            continue
        bajo, alto, valores = conjunto
        if not valores:
            continue
        objetivo = sum(int(lam[i]) * int(terminos[i]) for i in range(filas))
        base = min(valores, key=lambda valor: (abs(objetivo - valor), valor))
        cota = abs(objetivo - base)
        if cota > objetivo_buscado:
            raise ValueError("la cota CG excede la distancia minima")
        modulo = 0
        for coeficiente in coeficientes:
            modulo = _gcd(modulo, abs(coeficiente))
        candidato = (
            cota,
            tuple(int(valor) for valor in lam),
            bajo,
            alto,
            modulo,
            explorados,
            base,
            (valores[0], valores[-1]),
            valores,
        )
        if mejor is None or (
            cota,
            tuple(-valor for valor in lam),
        ) > (mejor[0], tuple(-valor for valor in mejor[1])):
            mejor = candidato
    return mejor


def _mejor_cota_fuerte_cg(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    distancia: int,
    limite_fuerte: int = LIMITE_FUERTE,
) -> Optional[Tuple[int, Tuple[int, int]]]:
    """Mejor cota fuerte de una pareja de filas, cierre o no (anillo 20a)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if filas < 2:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if len(pesos) != filas:
        return None
    if any(
        isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
        for peso in pesos
    ):
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    objetivo = int(distancia)
    if objetivo <= 0 or limite_fuerte < 1:
        return None
    mejor: Optional[Tuple[int, Tuple[int, int]]] = None
    for primera in range(filas):
        for segunda in range(primera + 1, filas):
            pares = _proyeccion_pareja(
                matriz,
                lows,
                highs,
                primera,
                segunda,
                limite_fuerte=limite_fuerte,
            )
            if pares is None:
                continue
            coste = min(
                int(pesos[primera]) * abs(valor_p - int(terminos[primera]))
                + int(pesos[segunda]) * abs(valor_q - int(terminos[segunda]))
                for valor_p, valor_q in pares
            )
            if coste > objetivo:
                raise ValueError("la cota fuerte CG excede la distancia minima")
            if mejor is None or (coste, primera, segunda) > (
                mejor[0],
                mejor[1][0],
                mejor[1][1],
            ):
                mejor = (coste, (primera, segunda))
    return mejor


def _mejor_cota_fuerte_rango2(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    distancia: int,
    testigo: Sequence[int],
    limite_rango2: int = LIMITE_RANGO2,
) -> Optional[Tuple[int, Tuple[Tuple[int, ...], Tuple[int, ...]]]]:
    """Mejor cota de rango 2 sobre una particion de filas (anillo 20a)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if filas < 3:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if len(pesos) != filas or len(testigo) != columnas:
        return None
    if any(
        isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
        for peso in pesos
    ):
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    objetivo = int(distancia)
    if objetivo <= 0 or limite_rango2 < 1:
        return None
    residuo = tuple(
        sum(int(matriz[i][j]) * int(testigo[j]) for j in range(columnas))
        - int(terminos[i])
        for i in range(filas)
    )
    multiplicadores = [
        int(pesos[i]) if residuo[i] > 0 else (-int(pesos[i]) if residuo[i] < 0 else 0)
        for i in range(filas)
    ]
    activas = tuple(i for i in range(filas) if multiplicadores[i] != 0)
    if len(activas) < 3:
        return None
    if (1 << (len(activas) - 1)) - 1 > limite_rango2:
        return None
    mejor: Optional[Tuple[int, Tuple[Tuple[int, ...], Tuple[int, ...]]]] = None
    for mascara in range(1, (1 << len(activas)) - 1, 2):
        grupo_a = tuple(
            activas[pos] for pos in range(len(activas)) if mascara & (1 << pos)
        )
        grupo_b = tuple(
            activas[pos] for pos in range(len(activas)) if not mascara & (1 << pos)
        )
        if not grupo_a or not grupo_b:
            continue
        vector_p = [
            sum(multiplicadores[i] * int(matriz[i][j]) for i in grupo_a)
            for j in range(columnas)
        ]
        vector_q = [
            sum(multiplicadores[i] * int(matriz[i][j]) for i in grupo_b)
            for j in range(columnas)
        ]
        pares = _proyeccion_dos_vectores(
            vector_p,
            vector_q,
            lows,
            highs,
            limite_fuerte=limite_rango2,
        )
        if pares is None:
            continue
        agregado_p = sum(multiplicadores[i] * int(terminos[i]) for i in grupo_a)
        agregado_q = sum(multiplicadores[i] * int(terminos[i]) for i in grupo_b)
        coste = min(
            abs(valor_p - agregado_p) + abs(valor_q - agregado_q)
            for valor_p, valor_q in pares
        )
        if coste > objetivo:
            raise ValueError("la cota de rango 2 excede la distancia minima")
        if mejor is None or (coste, grupo_a, grupo_b) > (
            mejor[0],
            mejor[1][0],
            mejor[1][1],
        ):
            mejor = (coste, (grupo_a, grupo_b))
    return mejor


def _rango_cg_minimal(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    distancia: int,
    testigo: Sequence[int],
    limite_duales: int = LIMITE_DUALES,
    limite_fuerte: int = LIMITE_FUERTE,
    limite_rango2: int = LIMITE_RANGO2,
    descomposicion_brecha_cg: bool = False,
) -> Optional[Dict[str, object]]:
    """Certifica el menor rango CG que alcanza la distancia (anillo 20a)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(pesos) != filas or len(testigo) != columnas:
        return None
    if any(
        isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
        for peso in pesos
    ):
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    objetivo = int(distancia)
    if objetivo <= 0:
        return None

    racional = _costo_racional_l1(matriz, terminos, lows, highs)
    cota_rango_0 = (
        0
        if racional is None
        else (racional.numerator + racional.denominator - 1)
        // racional.denominator
    )
    if cota_rango_0 > objetivo:
        raise ValueError("la cota de rango 0 excede la distancia minima")

    dual = _mejor_cota_dual_cg(
        matriz,
        terminos,
        inferiores,
        superiores,
        pesos,
        objetivo,
        limite_duales=limite_duales,
    )
    fuerte = _mejor_cota_fuerte_cg(
        matriz,
        terminos,
        inferiores,
        superiores,
        pesos,
        objetivo,
        limite_fuerte=limite_fuerte,
    )
    mejor_rango_1 = max(
        0 if dual is None else dual[0],
        0 if fuerte is None else fuerte[0],
    )
    if mejor_rango_1 > objetivo:
        raise ValueError("la cota de rango 1 excede la distancia minima")

    rango2 = _mejor_cota_fuerte_rango2(
        matriz,
        terminos,
        inferiores,
        superiores,
        pesos,
        objetivo,
        testigo,
        limite_rango2=limite_rango2,
    )
    cota_rango_2 = max(
        mejor_rango_1,
        0 if rango2 is None else rango2[0],
    )
    if cota_rango_2 > objetivo:
        raise ValueError("la cota de rango 2 excede la distancia minima")

    if cota_rango_0 == objetivo:
        rango = 0
    elif mejor_rango_1 == objetivo:
        rango = 1
    elif cota_rango_2 == objetivo:
        rango = 2
    else:
        return None

    cuerpo: Dict[str, object] = {
        "metodo": "rango_cg_minimal",
        "filas": filas,
        "columnas": columnas,
        "distancia": objetivo,
        "cota_dual": objetivo,
        "pasos_cg": rango,
        "rango_cg_minimal": rango,
        "cota_rango_0": cota_rango_0,
        "mejor_cota_rango_1": mejor_rango_1,
        "cota_rango_2": cota_rango_2,
        "irreducible_a_rango_inferior": rango > 0,
    }
    if descomposicion_brecha_cg and racional is not None:
        cota_0 = cota_rango_0
        cota_1 = max(cota_0, mejor_rango_1)
        cota_2 = max(cota_1, cota_rango_2)
        delta_0 = Fraction(cota_0) - racional
        delta_1 = cota_1 - cota_0
        delta_2 = cota_2 - cota_1
        delta_residual = objetivo - cota_2
        if (
            delta_0 + delta_1 + delta_2 + delta_residual
            != Fraction(objetivo) - racional
        ):
            raise ValueError("la descomposicion de brecha CG no cierra")
        if rango == 0:
            filas_activas = 0
        elif rango == 1 and fuerte is not None and fuerte[0] == objetivo:
            filas_activas = len(fuerte[1])
        elif rango == 1 and dual is not None:
            filas_activas = sum(
                1 for multiplicador in dual[1] if multiplicador != 0
            )
        elif rango2 is not None:
            filas_activas = sum(len(grupo) for grupo in rango2[1])
        else:
            filas_activas = 0
        cuerpo.update(
            {
                "delta_rango_0": [delta_0.numerator, delta_0.denominator],
                "delta_rango_1": delta_1,
                "delta_rango_2": delta_2,
                "delta_residual_superior": delta_residual,
                "filas_activas_cg": filas_activas,
            }
        )
    if rango == 0:
        cuerpo["puntos_explorados"] = 1
        cuerpo["limite_puntos"] = 0
    elif rango == 1 and fuerte is not None and fuerte[0] == objetivo:
        witness = _cota_fuerte_cg(
            matriz,
            terminos,
            inferiores,
            superiores,
            pesos,
            objetivo,
            testigo,
            limite_fuerte=limite_fuerte,
        )
        if witness is None:  # pragma: no cover - la cota ya se midio
            return None
        valor, multiplicadores, divisor, pareja, exploradas = witness
        cuerpo.update(
            {
                "multiplicadores": list(multiplicadores),
                "multiplicadores_filas": list(multiplicadores),
                "divisor_cg": divisor,
                "cota_fuerte_cg": valor,
                "pareja_fuerte": list(pareja),
                "igualdad_fuerte": True,
                "puntos_explorados": exploradas,
                "limite_puntos": limite_fuerte,
            }
        )
    elif rango == 1 and dual is not None and dual[0] == objetivo:
        (
            valor,
            multiplicadores,
            bajo,
            alto,
            modulo,
            explorados,
            base,
            rango_cg,
            valores,
        ) = dual
        cuerpo.update(
            {
                "multiplicadores": list(multiplicadores),
                "modulo": modulo,
                "divisor_cg": modulo,
                "rango_dual": list(rango_cg),
                "base_cg": base,
                "rango_cg": list(rango_cg),
                "puntos_explorados": explorados,
                "limite_puntos": limite_duales,
            }
        )
        if len(valores) <= LIMITE_ALCANZABLES_CG:
            cuerpo["alcanzables_cg"] = list(valores)
    else:
        witness = _cota_fuerte_rango2(
            matriz,
            terminos,
            inferiores,
            superiores,
            pesos,
            objetivo,
            testigo,
            limite_rango2=limite_rango2,
        )
        if witness is None:  # pragma: no cover - la cota ya se midio
            return None
        valor, multiplicadores, divisor, grupos, exploradas = witness
        cuerpo.update(
            {
                "multiplicadores": list(multiplicadores),
                "divisor_cg": divisor,
                "cota_cg_rango2": valor,
                "grupos_rango2": [list(grupo) for grupo in grupos],
                "igualdad_rango2": True,
                "puntos_explorados": exploradas,
                "limite_puntos": limite_rango2,
            }
        )
    return cuerpo


def _certificado_minimalidad(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    pesos: Sequence[int],
    distancia: int,
    testigo: Sequence[int],
    limite_puntos: int = 200000,
    dual: bool = False,
    limite_duales: int = LIMITE_DUALES,
    dual_cg: bool = False,
    dualidad_fuerte: bool = False,
    limite_fuerte: int = LIMITE_FUERTE,
    dualidad_fuerte_rango2: bool = False,
    limite_rango2: int = LIMITE_RANGO2,
    rango_cg_minimal: bool = False,
    descomposicion_brecha_cg: bool = False,
) -> Optional[Dict[str, object]]:
    """Certifica que ningun punto de la caja mejora la reparacion (15a/16a/17a/18a).

    Con una sola fila y una banda prohibida sin multiplos del `gcd`, la
    congruencia certifica el minimo. En cualquier otro caso se publica la
    constancia del barrido lexicografico completo. Con `dual` activo se
    intenta primero una cota dual entera multicelda (anillo 16a) y con
    `dualidad_fuerte` una cota de dos filas (anillo 18a).
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(pesos) != filas or len(testigo) != columnas:
        return None
    if any(
        isinstance(peso, bool) or not isinstance(peso, int) or peso < 1
        for peso in pesos
    ):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)
    if any(alto is None for alto in highs):
        return None
    if rango_cg_minimal:
        minimal = _rango_cg_minimal(
            matriz,
            terminos,
            inferiores,
            superiores,
            pesos,
            int(distancia),
            testigo,
            limite_duales=limite_duales,
            limite_fuerte=limite_fuerte,
            limite_rango2=limite_rango2,
            descomposicion_brecha_cg=descomposicion_brecha_cg,
        )
        if minimal is not None:
            return minimal
    if dualidad_fuerte_rango2:
        fuerte_rango2 = _cota_fuerte_rango2(
            matriz,
            terminos,
            inferiores,
            superiores,
            pesos,
            int(distancia),
            testigo,
            limite_rango2=limite_rango2,
        )
        if fuerte_rango2 is not None:
            valor, multiplicadores, divisor, grupos, exploradas = fuerte_rango2
            if valor > int(distancia):
                raise ValueError("la cota fuerte de rango 2 excede la distancia minima")
            if valor == int(distancia) and valor > 0:
                return {
                    "metodo": "dualidad_fuerte_rango2",
                    "filas": filas,
                    "columnas": columnas,
                    "distancia": int(distancia),
                    "limite_puntos": limite_rango2,
                    "multiplicadores": list(multiplicadores),
                    "cota_dual": valor,
                    "pasos_cg": 2,
                    "cota_cg_rango2": valor,
                    "grupos_rango2": [list(grupo) for grupo in grupos],
                    "igualdad_rango2": True,
                    "divisor_cg": divisor,
                }
    if dualidad_fuerte:
        fuerte = _cota_fuerte_cg(
            matriz,
            terminos,
            inferiores,
            superiores,
            pesos,
            int(distancia),
            testigo,
            limite_fuerte=limite_fuerte,
        )
        if fuerte is not None:
            valor, multiplicadores, divisor, pareja, exploradas = fuerte
            if valor > int(distancia):
                raise ValueError("la cota fuerte CG excede la distancia minima")
            if valor == int(distancia) and valor > 0:
                return {
                    "metodo": "dualidad_fuerte_cg",
                    "filas": filas,
                    "columnas": columnas,
                    "distancia": int(distancia),
                    "limite_puntos": limite_fuerte,
                    "multiplicadores": list(multiplicadores),
                    "cota_dual": valor,
                    "multiplicadores_filas": list(multiplicadores),
                    "divisor_cg": divisor,
                    "cota_fuerte_cg": valor,
                    "pareja_fuerte": list(pareja),
                    "igualdad_fuerte": True,
                }
    if dual_cg:
        cota_cg = _cota_dual_cg(
            matriz,
            terminos,
            inferiores,
            superiores,
            pesos,
            int(distancia),
            limite_duales=limite_duales,
        )
        if cota_cg is not None:
            (
                valor,
                multiplicadores,
                bajo,
                alto,
                _modulo,
                _explorados,
                base,
                rango_cg,
                valores,
            ) = cota_cg
            if valor > int(distancia):
                raise ValueError("la cota CG excede la distancia minima")
            if valor == int(distancia) and valor > 0:
                cuerpo: Dict[str, object] = {
                    "metodo": "dual_cg",
                    "filas": filas,
                    "columnas": columnas,
                    "distancia": int(distancia),
                    "limite_puntos": limite_duales,
                    "multiplicadores": list(multiplicadores),
                    "cota_dual": valor,
                    "rango_dual": [bajo, alto],
                    "base_cg": base,
                    "rango_cg": list(rango_cg),
                }
                if len(valores) <= LIMITE_ALCANZABLES_CG:
                    cuerpo["alcanzables_cg"] = list(valores)
                return cuerpo
    if dual:
        cota = _cota_dual_entera(
            matriz,
            terminos,
            inferiores,
            superiores,
            pesos,
            limite_duales=limite_duales,
        )
        if cota is not None:
            valor, multiplicadores, bajo, alto, _modulo, _explorados = cota
            if valor > int(distancia):
                raise ValueError("la cota dual excede la distancia minima")
            if valor == int(distancia) and valor > 0:
                return {
                    "metodo": "dual_entero",
                    "filas": filas,
                    "columnas": columnas,
                    "distancia": int(distancia),
                    "limite_puntos": limite_duales,
                    "multiplicadores": list(multiplicadores),
                    "cota_dual": valor,
                    "rango_dual": [bajo, alto],
                }
    if filas == 1:
        coeficientes = tuple(int(valor) for valor in matriz[0])
        divisor = 0
        for coeficiente in coeficientes:
            divisor = _gcd(divisor, abs(coeficiente))
        peso = int(pesos[0])
        banda_t = (int(distancia) - 1) // peso
        banda = (int(terminos[0]) - banda_t, int(terminos[0]) + banda_t)
        residuo = (
            sum(
                coeficientes[indice] * int(testigo[indice])
                for indice in range(columnas)
            )
            - int(terminos[0])
        )
        if divisor > 0 and not _multiplo_en_banda(banda[0], banda[1], divisor):
            return {
                "metodo": "congruencia",
                "filas": 1,
                "columnas": columnas,
                "distancia": int(distancia),
                "modulo": divisor,
                "residuo": residuo,
                "banda_prohibida": list(banda),
                "limite_puntos": limite_puntos,
            }
    return {
        "metodo": "barrido_lexicografico",
        "filas": filas,
        "columnas": columnas,
        "distancia": int(distancia),
        "puntos_explorados": min(_volumen_de_caja(lows, highs), limite_puntos),  # type: ignore[arg-type]
        "limite_puntos": limite_puntos,
    }


def _primer_punto_entero(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    lows: Sequence[int],
    highs: Sequence[int],
) -> Optional[Tuple[int, ...]]:
    """Primer punto de la caja, en orden lexicografico, que cierra `M x = b`."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    for punto in _itertools.product(
        *(range(bajo, alto + 1) for bajo, alto in zip(lows, highs))
    ):
        if all(
            sum(matriz[i][j] * punto[j] for j in range(columnas)) == terminos[i]
            for i in range(filas)
        ):
            return tuple(punto)
    return None


#: Anillo 17b: lado de la malla capacidad-balance. Al alcanzarlo, la caja
#: segura se publica con `motivo = "limite_de_malla"`.
LIMITE_MALLA = 8

#: Anillo 17b: techo de combinaciones del test de factibilidad racional.
LIMITE_RACIONAL = 200000


def _resolver_exacto(
    filas: Sequence[Sequence[Fraction]],
    terminos: Sequence[Fraction],
) -> Optional[Tuple[Fraction, ...]]:
    """Solucion particular exacta de `A x = b` por Gauss, sin `float` (17b)."""

    m = len(filas)
    if m == 0:
        return ()
    p = len(filas[0])
    if any(len(fila) != p for fila in filas) or len(terminos) != m:
        return None
    aumentada = [
        [Fraction(filas[i][j]) for j in range(p)] + [Fraction(terminos[i])]
        for i in range(m)
    ]
    pivote_fila = 0
    pivotes: List[int] = []
    for columna in range(p):
        eleccion = next(
            (
                fila
                for fila in range(pivote_fila, m)
                if aumentada[fila][columna] != 0
            ),
            None,
        )
        if eleccion is None:
            continue
        aumentada[pivote_fila], aumentada[eleccion] = (
            aumentada[eleccion],
            aumentada[pivote_fila],
        )
        pivote = aumentada[pivote_fila][columna]
        aumentada[pivote_fila] = [valor / pivote for valor in aumentada[pivote_fila]]
        for fila in range(m):
            if fila == pivote_fila:
                continue
            factor = aumentada[fila][columna]
            if factor != 0:
                aumentada[fila] = [
                    aumentada[fila][k] - factor * aumentada[pivote_fila][k]
                    for k in range(p + 1)
                ]
        pivotes.append(columna)
        pivote_fila += 1
        if pivote_fila == m:
            break
    for fila in range(m):
        if all(aumentada[fila][columna] == 0 for columna in range(p)):
            if aumentada[fila][p] != 0:
                return None
    solucion = [Fraction(0) for _ in range(p)]
    for fila, columna in enumerate(pivotes):
        solucion[columna] = aumentada[fila][p]
    return tuple(solucion)


def _columnas_independientes(
    matriz: Sequence[Sequence[int]], columnas: Sequence[int]
) -> bool:
    """¿Las columnas elegidas de `matriz` son linealmente independientes?"""

    if not columnas:
        return True
    filas = len(matriz)
    rango = 0
    copia = [
        [Fraction(matriz[i][j]) for j in columnas] for i in range(filas)
    ]
    if not copia:
        return False
    fila_pivote = 0
    for columna in range(len(columnas)):
        eleccion = next(
            (
                fila
                for fila in range(fila_pivote, filas)
                if copia[fila][columna] != 0
            ),
            None,
        )
        if eleccion is None:
            continue
        copia[fila_pivote], copia[eleccion] = copia[eleccion], copia[fila_pivote]
        pivote = copia[fila_pivote][columna]
        copia[fila_pivote] = [valor / pivote for valor in copia[fila_pivote]]
        for fila in range(filas):
            if fila == fila_pivote:
                continue
            factor = copia[fila][columna]
            if factor != 0:
                copia[fila] = [
                    copia[fila][k] - factor * copia[fila_pivote][k]
                    for k in range(len(columnas))
                ]
        rango += 1
        fila_pivote += 1
        if fila_pivote == filas:
            break
    return rango == len(columnas)


def _factible_racional(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[int],
    limite_racional: int = LIMITE_RACIONAL,
) -> Optional[bool]:
    """¿Tiene solucion racional `M x = b`, `l <= x <= u`? Exacto (17b)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0:
        return True if not filas else None
    if len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    lows = [int(valor) for valor in inferiores]
    highs = [int(valor) for valor in superiores]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return False
    combinaciones = 0
    tope = min(filas, columnas)
    for tamano in range(0, tope + 1):
        for libres in _itertools.combinations(range(columnas), tamano):
            if not _columnas_independientes(matriz, libres):
                continue
            fijas = [j for j in range(columnas) if j not in libres]
            for eleccion in _itertools.product((0, 1), repeat=len(fijas)):
                combinaciones += 1
                if combinaciones > limite_racional:
                    return None
                punto = [0] * columnas
                for indice, j in enumerate(fijas):
                    punto[j] = highs[j] if eleccion[indice] else lows[j]
                derecho = [
                    Fraction(int(terminos[i]))
                    - sum(
                        Fraction(int(matriz[i][j])) * punto[j] for j in fijas
                    )
                    for i in range(filas)
                ]
                submatriz = [
                    [Fraction(int(matriz[i][j])) for j in libres]
                    for i in range(filas)
                ]
                solucion = _resolver_exacto(submatriz, derecho)
                if solucion is None:
                    continue
                if all(
                    lows[j] <= solucion[indice] <= highs[j]
                    for indice, j in enumerate(libres)
                ):
                    return True
    return False


def _costo_racional_l1(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[int],
) -> Optional[Fraction]:
    """Distancia L1 racional minima a `M x = b` sobre la caja (anillo 18b)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0:
        return None if filas else Fraction(0)
    if len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    lows = [int(valor) for valor in inferiores]
    highs = [int(valor) for valor in superiores]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    total = 2 * columnas + 2 * filas
    ecuaciones: List[List[int]] = []
    derechos: List[int] = []
    for i in range(filas):
        fila = [0] * total
        for j in range(columnas):
            fila[j] = int(matriz[i][j])
        fila[2 * columnas + i] = -1
        fila[2 * columnas + filas + i] = 1
        ecuaciones.append(fila)
        derechos.append(
            int(terminos[i])
            - sum(int(matriz[i][j]) * lows[j] for j in range(columnas))
        )
    for j in range(columnas):
        fila = [0] * total
        fila[j] = 1
        fila[columnas + j] = 1
        ecuaciones.append(fila)
        derechos.append(highs[j] - lows[j])
    objetivo = [0] * (2 * columnas) + [-1] * (2 * filas)
    estado, valor, _solucion = _lp_max(ecuaciones, derechos, objetivo)
    if estado != "optimo" or valor is None:
        return None
    return -valor


def _detalle_de_malla(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    lows: Sequence[int],
    highs: Sequence[int],
    indice_vertice: int,
    direccion_balance: int,
    indice_borde: int,
    paso_capacidad: int,
    limite_balance: int,
    limite_capacidad: int,
    limite_puntos: int,
) -> Tuple[Dict[str, object], ...]:
    """Costo exacto por celda de la malla capacidad-balance (anillo 18b)."""

    detalles: List[Dict[str, object]] = []
    for balance in range(limite_balance + 1):
        terminos_celda = [int(valor) for valor in terminos]
        terminos_celda[indice_vertice] += balance * direccion_balance
        for capacidad in range(limite_capacidad + 1):
            techo = [int(valor) for valor in highs]
            techo[indice_borde] -= capacidad * paso_capacidad
            if techo[indice_borde] < lows[indice_borde]:
                detalles.append(
                    {
                        "capacidad": capacidad,
                        "balance": balance,
                        "estado": "vacia",
                        "costo_racional": None,
                        "costo_entero": None,
                        "brecha_celda": None,
                        "testigo_x": [],
                        "residuo": [],
                        "obstruccion_local": [],
                    }
                )
                continue
            reparacion = _reparacion_entera(
                matriz,
                terminos_celda,
                lows,
                techo,
                limite_puntos=limite_puntos,
            )
            if reparacion is None:
                detalles.append(
                    {
                        "capacidad": capacidad,
                        "balance": balance,
                        "estado": "vacia",
                        "costo_racional": None,
                        "costo_entero": None,
                        "brecha_celda": None,
                        "testigo_x": [],
                        "residuo": [],
                        "obstruccion_local": [],
                    }
                )
                continue
            costo_entero, testigo, residuo = reparacion
            costo_racional = _costo_racional_l1(
                matriz, terminos_celda, lows, techo
            )
            if costo_entero == 0:
                estado = "entera"
            elif costo_racional == 0:
                estado = "racional"
            else:
                estado = "vacia"
            brecha = (
                None
                if costo_racional is None
                else Fraction(costo_entero) - costo_racional
            )
            obstruccion = tuple(
                indice for indice, valor in enumerate(residuo) if valor != 0
            )
            detalles.append(
                {
                    "capacidad": capacidad,
                    "balance": balance,
                    "estado": estado,
                    "costo_racional": (
                        None
                        if costo_racional is None
                        else [
                            costo_racional.numerator,
                            costo_racional.denominator,
                        ]
                    ),
                    "costo_entero": costo_entero,
                    "brecha_celda": (
                        None
                        if brecha is None
                        else [brecha.numerator, brecha.denominator]
                    ),
                    "testigo_x": list(testigo),
                    "residuo": list(residuo),
                    "obstruccion_local": list(obstruccion),
                }
            )
    return tuple(detalles)


def _geometria_de_malla(
    detalles: Sequence[Dict[str, object]],
    limite_balance: int,
    limite_capacidad: int,
) -> Dict[str, object]:
    """Curvatura mixta discreta y frontera de Pareto de la malla (19b)."""

    costos: Dict[Tuple[int, int], int] = {}
    pares: set = set()
    for detalle in detalles:
        costo_entero = detalle.get("costo_entero")
        if costo_entero is None:
            continue
        capacidad = int(detalle["capacidad"])
        balance = int(detalle["balance"])
        costos[(capacidad, balance)] = int(costo_entero)
        crudo_racional = detalle.get("costo_racional")
        if crudo_racional is not None:
            pares.add(
                (
                    int(costo_entero),
                    Fraction(int(crudo_racional[0]), int(crudo_racional[1])),
                )
            )

    def monotonia(eje_capacidad: bool) -> str:
        comparables = 0
        for capacidad in range(limite_capacidad + 1):
            for balance in range(limite_balance + 1):
                actual = costos.get((capacidad, balance))
                if actual is None:
                    continue
                vecino = (
                    costos.get((capacidad + 1, balance))
                    if eje_capacidad
                    else costos.get((capacidad, balance + 1))
                )
                if vecino is None:
                    continue
                comparables += 1
                if vecino < actual:
                    return "no_monotona"
        return "no_decreciente" if comparables else "indefinida"

    choques: List[Tuple[int, int, int]] = []
    for capacidad in range(limite_capacidad):
        for balance in range(limite_balance):
            arriba = costos.get((capacidad, balance))
            derecha = costos.get((capacidad + 1, balance))
            abajo = costos.get((capacidad, balance + 1))
            diagonal = costos.get((capacidad + 1, balance + 1))
            if (
                arriba is None
                or derecha is None
                or abajo is None
                or diagonal is None
            ):
                continue
            curvatura = arriba + diagonal - derecha - abajo
            if curvatura > 0:
                choques.append((capacidad, balance, curvatura))
    choques.sort()

    def domina(primero: Tuple[int, Fraction], segundo: Tuple[int, Fraction]) -> bool:
        return (
            primero[0] <= segundo[0]
            and primero[1] <= segundo[1]
            and (primero[0] < segundo[0] or primero[1] < segundo[1])
        )

    frontera = tuple(
        sorted(
            par
            for par in pares
            if not any(domina(otro, par) for otro in pares if otro != par)
        )
    )
    return {
        "monotonia_capacidad": monotonia(True),
        "monotonia_balance": monotonia(False),
        "choques_superaditivos": [list(choque) for choque in choques],
        "frontera_pareto_entera": [
            [
                costo_entero,
                [costo_racional.numerator, costo_racional.denominator],
            ]
            for costo_entero, costo_racional in frontera
        ],
    }


def _energia_de_malla(
    detalles: Sequence[Dict[str, object]],
    limite_balance: int,
    limite_capacidad: int,
    caja_capacidad: int,
    caja_balance: int,
) -> Dict[str, object]:
    """Curvatura acumulada y teorema telescopico de la malla (20b)."""

    costos: Dict[Tuple[int, int], int] = {}
    pares: Dict[Tuple[int, int], Tuple[int, Fraction]] = {}
    for detalle in detalles:
        costo_entero = detalle.get("costo_entero")
        if costo_entero is None:
            continue
        celda = (int(detalle["capacidad"]), int(detalle["balance"]))
        costos[celda] = int(costo_entero)
        crudo_racional = detalle.get("costo_racional")
        if crudo_racional is not None:
            pares[celda] = (
                int(costo_entero),
                Fraction(int(crudo_racional[0]), int(crudo_racional[1])),
            )

    curvaturas: List[int] = []
    incidencia: Dict[Tuple[int, int], int] = {}
    for capacidad in range(limite_capacidad):
        for balance in range(limite_balance):
            esquinas = (
                (capacidad, balance),
                (capacidad + 1, balance),
                (capacidad, balance + 1),
                (capacidad + 1, balance + 1),
            )
            if any(esquina not in costos for esquina in esquinas):
                continue
            arriba, derecha, abajo, diagonal = (
                costos[esquina] for esquina in esquinas
            )
            curvaturas.append(arriba + diagonal - derecha - abajo)
            for esquina, coeficiente in zip(esquinas, (1, -1, -1, 1)):
                incidencia[esquina] = incidencia.get(esquina, 0) + coeficiente
    curvatura_acumulada = sum(curvaturas)
    borde_telescopico = sum(
        coeficiente * costos[esquina]
        for esquina, coeficiente in incidencia.items()
    )
    excedente_marginal = sum(valor for valor in curvaturas if valor > 0)
    deficit_marginal = sum(valor for valor in curvaturas if valor < 0)

    def domina(
        primero: Tuple[int, Fraction], segundo: Tuple[int, Fraction]
    ) -> bool:
        return (
            primero[0] <= segundo[0]
            and primero[1] <= segundo[1]
            and (primero[0] < segundo[0] or primero[1] < segundo[1])
        )

    frontera = {
        par
        for par in pares.values()
        if not any(
            domina(otro, par) for otro in pares.values() if otro != par
        )
    }
    celdas_envolvente = tuple(
        sorted(celda for celda, par in pares.items() if par in frontera)
    )
    excedente_pareto = sum(
        costos[celda]
        for celda in celdas_envolvente
        if not (celda[0] <= caja_capacidad and celda[1] <= caja_balance)
    )
    return {
        "curvatura_acumulada": curvatura_acumulada,
        "borde_telescopico": borde_telescopico,
        "identidad_telescopica": curvatura_acumulada == borde_telescopico,
        "excedente_marginal": excedente_marginal,
        "deficit_marginal": deficit_marginal,
        "excedente_neto": curvatura_acumulada,
        "celdas_envolvente_pareto": [
            list(celda) for celda in celdas_envolvente
        ],
        "excedente_pareto_vs_caja": excedente_pareto,
    }


def _regimen_de_malla(
    detalles: Sequence[Dict[str, object]],
    limite_balance: int,
    limite_capacidad: int,
    energia: Dict[str, object],
) -> Dict[str, object]:
    """Regimen global de curvatura y saltos de la frontera (anillo 21b)."""

    costos: Dict[Tuple[int, int], int] = {}
    pares: Dict[Tuple[int, int], Tuple[int, Fraction]] = {}
    for detalle in detalles:
        costo_entero = detalle.get("costo_entero")
        if costo_entero is None:
            continue
        celda = (int(detalle["capacidad"]), int(detalle["balance"]))
        costos[celda] = int(costo_entero)
        crudo_racional = detalle.get("costo_racional")
        if crudo_racional is not None:
            pares[celda] = (
                int(costo_entero),
                Fraction(int(crudo_racional[0]), int(crudo_racional[1])),
            )

    excedente = int(energia["excedente_marginal"])
    deficit = int(energia["deficit_marginal"])
    if excedente + deficit != int(energia["curvatura_acumulada"]):
        raise ValueError("el regimen de malla no separa la curvatura acumulada")
    if excedente == 0 and deficit == 0:
        regimen = "aditivo_separable"
    elif deficit == 0:
        regimen = "supermodular_global"
    elif excedente == 0:
        regimen = "submodular_global"
    else:
        regimen = "mixto"

    def domina(
        primero: Tuple[int, Fraction], segundo: Tuple[int, Fraction]
    ) -> bool:
        return (
            primero[0] <= segundo[0]
            and primero[1] <= segundo[1]
            and (primero[0] < segundo[0] or primero[1] < segundo[1])
        )

    pares_unicos = set(pares.values())
    frontera_pares = {
        par
        for par in pares_unicos
        if not any(otro != par and domina(otro, par) for otro in pares_unicos)
    }
    celdas_frontera = sorted(
        celda for celda, par in pares.items() if par in frontera_pares
    )
    en_frontera = set(celdas_frontera)
    saltos: List[List[int]] = []
    for celda in celdas_frontera:
        capacidad, balance = celda
        incrementos: List[int] = []
        for vecino in (
            (capacidad + 1, balance),
            (capacidad, balance + 1),
        ):
            if vecino not in costos or vecino in en_frontera:
                continue
            incremento = costos[vecino] - costos[celda]
            if incremento >= 0:
                incrementos.append(incremento)
        if incrementos:
            saltos.append([capacidad, balance, min(incrementos)])
    return {
        "regimen_curvatura": regimen,
        "flujo_superaditivo": excedente,
        "flujo_subaditivo": deficit,
        "saltos_frontera_pareto": saltos,
    }


def _radio_capacidad_balance(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    indice_vertice: int,
    direccion_balance: int,
    indice_borde: int,
    paso_capacidad: int,
    limite_balance: int = LIMITE_MALLA,
    limite_capacidad: int = LIMITE_MALLA,
    limite_puntos: int = 200000,
    detalle_celdas: bool = False,
    geometria_malla: bool = False,
    energia_malla: bool = False,
    regimen_malla: bool = False,
) -> Optional[Tuple[object, ...]]:
    """Malla exacta de capacidad y balance (anillo 17b/18b/19b)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if not (0 <= indice_vertice < filas) or not (0 <= indice_borde < columnas):
        return None
    if (
        isinstance(direccion_balance, bool)
        or not isinstance(direccion_balance, int)
        or direccion_balance == 0
    ):
        return None
    if (
        isinstance(paso_capacidad, bool)
        or not isinstance(paso_capacidad, int)
        or paso_capacidad < 1
    ):
        return None
    if limite_balance < 0 or limite_capacidad < 0:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    if _volumen_de_caja(lows, highs) > limite_puntos:
        return None
    if energia_malla and not geometria_malla:
        return None
    if regimen_malla and not energia_malla:
        return None

    def terminos_en(balance: int) -> List[int]:
        valores = [int(valor) for valor in terminos]
        valores[indice_vertice] += balance * direccion_balance
        return valores

    def superiores_en(capacidad: int) -> Optional[Tuple[int, ...]]:
        valores = list(highs)
        valores[indice_borde] -= capacidad * paso_capacidad
        if valores[indice_borde] < lows[indice_borde]:
            return None
        return tuple(valores)

    def entero(balance: int, capacidad: int) -> bool:
        techo = superiores_en(capacidad)
        if techo is None:
            return False
        return (
            _primer_punto_entero(
                matriz, terminos_en(balance), lows, techo
            )
            is not None
        )

    def racional(balance: int, capacidad: int) -> bool:
        techo = superiores_en(capacidad)
        if techo is None:
            return False
        resultado = _factible_racional(
            matriz, terminos_en(balance), lows, techo
        )
        return resultado is True

    enteras = {
        (balance, capacidad): entero(balance, capacidad)
        for balance in range(limite_balance + 1)
        for capacidad in range(limite_capacidad + 1)
    }
    celdas_enteras = sum(1 for valor in enteras.values() if valor)
    interferencias: List[Tuple[int, int]] = []
    celdas_racionales = 0
    for (balance, capacidad), es_entera in enteras.items():
        if es_entera:
            celdas_racionales += 1
        elif racional(balance, capacidad):
            celdas_racionales += 1
            interferencias.append((capacidad, balance))
    interferencias.sort()

    def prefijo_entero(crece_capacidad: bool) -> int:
        ultimo = -1
        for paso in range(0, (limite_capacidad if crece_capacidad else limite_balance) + 1):
            celda = (0, paso) if crece_capacidad else (paso, 0)
            if not enteras.get(celda, False):
                break
            ultimo = paso
        return max(ultimo, 0)

    radio_capacidad = prefijo_entero(True)
    radio_balance = prefijo_entero(False)

    mejor: Tuple[int, int, int] = (-1, -1, -1)
    for capacidad in range(limite_capacidad + 1):
        for balance in range(limite_balance + 1):
            if not all(
                enteras.get((t, s), False)
                for t in range(balance + 1)
                for s in range(capacidad + 1)
            ):
                continue
            area = (capacidad + 1) * (balance + 1)
            clave = (area, capacidad, balance)
            if clave > mejor:
                mejor = clave
    seguro = mejor[0] > 0
    if seguro:
        radio_capacidad_seguro = mejor[1]
        radio_balance_seguro = mejor[2]
    else:
        radio_capacidad_seguro = 0
        radio_balance_seguro = 0

    motivo = ""
    if not enteras.get((0, 0), False):
        motivo = "sin_plan_entero_inicial"
    elif (
        radio_capacidad_seguro >= limite_capacidad
        and radio_balance_seguro >= limite_balance
    ):
        motivo = "limite_de_malla"
    cuerpo = (
        radio_balance,
        radio_capacidad,
        radio_balance_seguro,
        radio_capacidad_seguro,
        seguro,
        celdas_racionales,
        celdas_enteras,
        tuple(interferencias),
        motivo,
    )
    if detalle_celdas or geometria_malla:
        detalle = _detalle_de_malla(
            matriz,
            terminos,
            lows,
            highs,
            indice_vertice,
            direccion_balance,
            indice_borde,
            paso_capacidad,
            limite_balance,
            limite_capacidad,
            limite_puntos,
        )
    else:
        detalle = ()
    if detalle_celdas:
        cuerpo = cuerpo + (detalle,)
    if geometria_malla:
        if not detalle_celdas:
            cuerpo = cuerpo + ((),)
        cuerpo = cuerpo + (
            _geometria_de_malla(detalle, limite_balance, limite_capacidad),
        )
    if energia_malla:
        energia = _energia_de_malla(
            detalle,
            limite_balance,
            limite_capacidad,
            radio_capacidad_seguro if seguro else -1,
            radio_balance_seguro if seguro else -1,
        )
        cuerpo = cuerpo + (energia,)
        if regimen_malla:
            cuerpo = cuerpo + (
                _regimen_de_malla(
                    detalle, limite_balance, limite_capacidad, energia
                ),
            )
    return cuerpo


LIMITE_RADIO = 16


def _radio_estabilidad(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    indice_vertice: int,
    direccion: int,
    limite_radio: int = LIMITE_RADIO,
    limite_puntos: int = 200000,
) -> Optional[
    Tuple[int, bool, Tuple[int, ...], int, str, Optional[Tuple[int, Tuple[int, ...], Tuple[int, ...]]]]
]:
    """Mayor paso `t` que conserva un plan entero bajo `b_i += t * direccion` (15b)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if indice_vertice < 0 or indice_vertice >= filas:
        return None
    if (
        isinstance(direccion, bool)
        or not isinstance(direccion, int)
        or direccion == 0
    ):
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    if _volumen_de_caja(lows, highs) > limite_puntos:
        return None

    def desplazados(paso: int) -> List[int]:
        valores = [int(valor) for valor in terminos]
        valores[indice_vertice] += paso * direccion
        return valores

    inicial = _primer_punto_entero(matriz, desplazados(0), lows, highs)
    if inicial is None:
        reparacion = _reparacion_entera(
            matriz, desplazados(0), inferiores, superiores, limite_puntos
        )
        return 0, False, (), 0, "sin_plan_entero_inicial", reparacion
    ultimo = inicial
    for paso in range(1, limite_radio + 1):
        punto = _primer_punto_entero(matriz, desplazados(paso), lows, highs)
        if punto is None:
            reparacion = _reparacion_entera(
                matriz, desplazados(paso), inferiores, superiores, limite_puntos
            )
            return paso - 1, True, ultimo, paso, "", reparacion
        ultimo = punto
    return limite_radio, True, ultimo, limite_radio + 1, "limite_de_radio", None


def _radio_bidireccional(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    primera: Tuple[int, int],
    segunda: Tuple[int, int],
    limite_radio: int = LIMITE_RADIO,
    limite_puntos: int = 200000,
) -> Optional[
    Tuple[
        int,
        int,
        int,
        int,
        Tuple[int, ...],
        int,
        str,
        Optional[Tuple[int, Tuple[int, ...], Tuple[int, ...]]],
    ]
]:
    """Radios de dos perturbaciones y su interferencia (anillo 16b)."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if columnas == 0 or len(terminos) != filas:
        return None
    if len(inferiores) != columnas or len(superiores) != columnas:
        return None
    for indice, direccion in (primera, segunda):
        if indice < 0 or indice >= filas:
            return None
        if (
            isinstance(direccion, bool)
            or not isinstance(direccion, int)
            or direccion == 0
        ):
            return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(bajo) for bajo in inferiores)
    highs = tuple(int(alto) for alto in superiores)  # type: ignore[arg-type]
    if any(bajo > alto for bajo, alto in zip(lows, highs)):
        return None
    if _volumen_de_caja(lows, highs) > limite_puntos:
        return None

    (indice_primera, direccion_primera) = primera
    (indice_segunda, direccion_segunda) = segunda

    def desplazados(paso_primera: int, paso_segunda: int) -> List[int]:
        valores = [int(valor) for valor in terminos]
        valores[indice_primera] += paso_primera * direccion_primera
        valores[indice_segunda] += paso_segunda * direccion_segunda
        return valores

    def plan(paso_primera: int, paso_segunda: int) -> Optional[Tuple[int, ...]]:
        return _primer_punto_entero(
            matriz, desplazados(paso_primera, paso_segunda), lows, highs
        )

    inicial = plan(0, 0)
    if inicial is None:
        reparacion = _reparacion_entera(
            matriz, desplazados(0, 0), inferiores, superiores, limite_puntos
        )
        return 0, 0, 0, 0, (), 0, "sin_plan_entero_inicial", reparacion

    def radio_de_eje(cual: str) -> Tuple[int, Tuple[int, ...]]:
        ultimo = inicial
        for paso in range(1, limite_radio + 1):
            punto = plan(paso, 0) if cual == "primera" else plan(0, paso)
            if punto is None:
                return paso - 1, ultimo
            ultimo = punto
        return limite_radio, ultimo

    radio_primera, _punto_primera = radio_de_eje("primera")
    radio_segunda, _punto_segunda = radio_de_eje("segunda")
    ultimo_diagonal = inicial
    for paso in range(1, limite_radio + 1):
        punto = plan(paso, paso)
        if punto is None:
            reparacion = _reparacion_entera(
                matriz,
                desplazados(paso, paso),
                inferiores,
                superiores,
                limite_puntos,
            )
            radio_diagonal = paso - 1
            interferencia = min(radio_primera, radio_segunda) - radio_diagonal
            return (
                radio_primera,
                radio_segunda,
                radio_diagonal,
                interferencia,
                ultimo_diagonal,
                paso,
                "",
                reparacion,
            )
        ultimo_diagonal = punto
    interferencia = min(radio_primera, radio_segunda) - limite_radio
    return (
        radio_primera,
        radio_segunda,
        limite_radio,
        interferencia,
        ultimo_diagonal,
        limite_radio + 1,
        "limite_de_radio",
        None,
    )


def _margen_entero_minimo(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    coeficientes: Sequence[int],
    capacidad: int,
    limite_puntos: int = 200000,
) -> Optional[Tuple[int, Tuple[int, ...]]]:
    """Menor decremento entero de `capacidad` que vacia `P_Z` (anillo 14c)."""

    columnas = len(matriz[0]) if matriz else 0
    if len(coeficientes) != columnas:
        return None
    banda = _banda_entera_de_corte(matriz, terminos, inferiores, superiores)
    if banda is None:
        return None
    lows, highs = banda
    puntos = _puntos_enteros_de_corte(
        matriz, terminos, lows, highs, limite_puntos
    )
    if not puntos:
        return 0, tuple()
    factibles = [
        punto
        for punto in puntos
        if sum(
            int(coeficientes[indice]) * punto[indice]
            for indice in range(columnas)
        )
        <= int(capacidad)
    ]
    if not factibles:
        return 0, tuple()
    valores = [
        sum(
            int(coeficientes[indice]) * punto[indice]
            for indice in range(columnas)
        )
        for punto in factibles
    ]
    minimo = min(valores)
    testigo = min(
        punto for punto, valor in zip(factibles, valores) if valor == minimo
    )
    margen = int(capacidad) - minimo + 1
    return (margen if margen > 0 else 0), tuple(testigo)


def _lp_factible_con_compartidas(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    cotas: Sequence[Optional[Fraction]],
    inferiores: Sequence[int],
    compartidas: Sequence[Tuple[Sequence[int], int]],
) -> str:
    """Factibilidad racional de `M x = b`, `l <= x <= u`, `C x <= d`.

    Cada restriccion compartida se vuelve una ecuacion con holgura no negativa
    `C x + s = d`; el simplex exacto no redondea ninguna cota. Devuelve el
    estado del simplex (`optimo`, `infactible` o `ilimitado`).
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if not compartidas:
        return _lp_max_con_rango(
            matriz, terminos, [0] * columnas, inferiores, cotas
        )
    extra = len(compartidas)
    nuevas_filas = [
        list(fila) + [0] * extra for fila in matriz
    ]
    derechos = list(terminos)
    for posicion, (coeficientes, capacidad) in enumerate(compartidas):
        if len(coeficientes) != columnas:
            return "infactible"
        fila = list(coeficientes) + [0] * extra
        fila[columnas + posicion] = 1
        nuevas_filas.append(fila)
        derechos.append(int(capacidad))
    nuevas_inferiores = list(inferiores) + [0] * extra
    nuevas_superiores: List[Optional[Fraction]] = list(cotas) + [None] * extra
    estado, _valor, _solucion = _lp_max_con_rango(
        nuevas_filas,
        derechos,
        [0] * (columnas + extra),
        nuevas_inferiores,
        nuevas_superiores,
    )
    return estado


def _farkas_extendido(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    cotas: Optional[Sequence[Optional[Fraction]]] = None,
    inferiores: Optional[Sequence[int]] = None,
    compartidas: Sequence[Tuple[Sequence[int], int]] = (),
) -> Optional[
    Tuple[Tuple[int, ...], Tuple[int, ...], Tuple[int, ...], Tuple[int, ...]]
]:
    """Farkas entero con multiplicadores no negativos de restricciones compartidas.

    Busca `y` libre, `beta >= 0` (techos), `alpha >= 0` (pisos) y `gamma >= 0`
    (capacidades compartidas) con
    `y^T M + beta^T - alpha^T + gamma^T C >= 0` y
    `y^T b + beta^T u - alpha^T l + gamma^T d < 0`. El resultado se escala por
    el mcm de los denominadores y se comprueba por multiplicacion entera antes
    de publicarse.
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if len(terminos) != filas:
        return None
    if cotas is None:
        cotas = [None] * columnas
    if inferiores is None:
        inferiores = [0] * columnas
    if len(cotas) != columnas or len(inferiores) != columnas:
        return None
    for coeficientes, _capacidad in compartidas:
        if len(coeficientes) != columnas:
            return None
    acotadas = {
        indice: posicion
        for posicion, indice in enumerate(
            indice for indice, cota in enumerate(cotas) if cota is not None
        )
    }
    con_piso = {
        indice: posicion
        for posicion, indice in enumerate(
            indice for indice, piso in enumerate(inferiores) if piso > 0
        )
    }
    total_y = filas
    total_beta = len(acotadas)
    total_alpha = len(con_piso)
    total_gamma = len(compartidas)
    base_beta = 2 * total_y
    base_alpha = base_beta + total_beta
    base_gamma = base_alpha + total_alpha
    base_slack = base_gamma + total_gamma
    total_variables = base_slack + columnas
    matriz_lp: List[List[int]] = []
    derechos: List[int] = []
    for columna in range(columnas):
        fila = [0] * total_variables
        for indice in range(total_y):
            coeficiente = int(matriz[indice][columna])
            fila[indice] = coeficiente
            fila[total_y + indice] = -coeficiente
        if columna in acotadas:
            fila[base_beta + acotadas[columna]] = 1
        if columna in con_piso:
            fila[base_alpha + con_piso[columna]] = -1
        for posicion, (coeficientes, _capacidad) in enumerate(compartidas):
            fila[base_gamma + posicion] = int(coeficientes[columna])
        fila[base_slack + columna] = -1
        matriz_lp.append(fila)
        derechos.append(0)
    normalizacion = [0] * total_variables
    for indice in range(total_y):
        valor = int(terminos[indice])
        normalizacion[indice] = valor
        normalizacion[total_y + indice] = -valor
    for columna, posicion in acotadas.items():
        cota = cotas[columna]
        if cota is None:  # pragma: no cover - por construccion
            return None
        normalizacion[base_beta + posicion] = int(cota)
    for columna, posicion in con_piso.items():
        normalizacion[base_alpha + posicion] = -int(inferiores[columna])
    for posicion, (_coeficientes, capacidad) in enumerate(compartidas):
        normalizacion[base_gamma + posicion] = int(capacidad)
    matriz_lp.append(normalizacion)
    derechos.append(-1)
    estado, _valor, solucion = _lp_max(
        matriz_lp, derechos, [0] * total_variables
    )
    if estado != "optimo" or solucion is None:
        return None
    y = tuple(
        solucion[indice] - solucion[total_y + indice] for indice in range(total_y)
    )
    beta = [Fraction(0)] * columnas
    for columna, posicion in acotadas.items():
        beta[columna] = solucion[base_beta + posicion]
    alpha = [Fraction(0)] * columnas
    for columna, posicion in con_piso.items():
        alpha[columna] = solucion[base_alpha + posicion]
    gamma = [
        solucion[base_gamma + posicion] for posicion in range(total_gamma)
    ]
    denominadores = [
        valor.denominator
        for valor in y + tuple(beta) + tuple(alpha) + tuple(gamma)
        if valor
    ]
    escala = _mcm(denominadores) if denominadores else 1
    y_entero = tuple(int(valor * escala) for valor in y)
    beta_entero = tuple(int(valor * escala) for valor in beta)
    alpha_entero = tuple(int(valor * escala) for valor in alpha)
    gamma_entero = tuple(int(valor * escala) for valor in gamma)
    for columna in range(columnas):
        izquierda = (
            sum(
                y_entero[indice] * int(matriz[indice][columna])
                for indice in range(filas)
            )
            + beta_entero[columna]
            - alpha_entero[columna]
            + sum(
                gamma_entero[posicion] * int(coeficientes[columna])
                for posicion, (coeficientes, _capacidad) in enumerate(compartidas)
            )
        )
        if izquierda < 0:
            return None
    derecha = sum(
        y_entero[indice] * int(terminos[indice]) for indice in range(filas)
    )
    for columna in range(columnas):
        cota = cotas[columna]
        if cota is not None:
            derecha += beta_entero[columna] * int(cota)
        derecha -= alpha_entero[columna] * int(inferiores[columna])
    for posicion, (_coeficientes, capacidad) in enumerate(compartidas):
        derecha += gamma_entero[posicion] * int(capacidad)
    if derecha >= 0:
        return None
    return y_entero, beta_entero, alpha_entero, gamma_entero


def _certificado_compartido(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    compartidas_alineadas: Sequence[Tuple[Tuple[int, ...], int, str]],
) -> object:
    """Congruencia entera que usa una capacidad compartida para fijar una variable.

    Recibe las capacidades ya alineadas con las columnas del corte:
    `(fila, capacidad, etiqueta)`. Combina una igualdad con una de ellas para
    obtener `z . x = 0` con un unico coeficiente no nulo; como `x >= 0`, esa
    variable queda en cero. Sustituida en las igualdades, si una fila residual
    tiene un gcd que no divide a su termino, el corte no tiene solucion entera.
    Devuelve `(combinacion, etiqueta, indice, coeficientes, termino, modulo,
    residuo)` o `None`.
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if filas == 0 or columnas == 0 or len(terminos) != filas:
        return None
    if not compartidas_alineadas:
        return None

    def forzado(
        coeficientes: Sequence[int], derecho: int, signo: int
    ):
        if derecho != 0:
            return None
        activos = [
            (indice, coeficiente)
            for indice, coeficiente in enumerate(coeficientes)
            if coeficiente
        ]
        if len(activos) != 1:
            return None
        indice, coeficiente = activos[0]
        if coeficiente * signo > 0:
            return indice
        return None

    def probar(
        combinacion: Tuple[int, ...],
        coeficientes: Sequence[int],
        derecho: int,
        signo: int,
        etiqueta: str,
    ):
        indice = forzado(coeficientes, derecho, signo)
        if indice is None:
            return None
        for fila in range(filas):
            residual = [
                0 if columna == indice else int(matriz[fila][columna])
                for columna in range(columnas)
            ]
            divisor = 0
            for valor in residual:
                divisor = _gcd(divisor, abs(valor))
            termino = int(terminos[fila])
            if divisor > 0 and termino % divisor != 0:
                return (
                    combinacion,
                    etiqueta,
                    indice,
                    tuple(residual),
                    termino,
                    divisor,
                    termino % divisor,
                )
        return None

    for fila in range(filas):
        for coeficientes_c, capacidad, etiqueta in compartidas_alineadas:
            combinacion = tuple(
                [1 if indice == fila else 0 for indice in range(filas)]
                + [-1]
            )
            resultado = probar(
                combinacion,
                [
                    int(matriz[fila][columna]) - coeficientes_c[columna]
                    for columna in range(columnas)
                ],
                int(terminos[fila]) - capacidad,
                -1,
                etiqueta,
            )
            if resultado is not None:
                return resultado
            combinacion = tuple(
                [1 if indice == fila else 0 for indice in range(filas)] + [1]
            )
            resultado = probar(
                combinacion,
                [
                    int(matriz[fila][columna]) + coeficientes_c[columna]
                    for columna in range(columnas)
                ],
                int(terminos[fila]) + capacidad,
                1,
                etiqueta,
            )
            if resultado is not None:
                return resultado
    if filas <= 3 and len(compartidas_alineadas) <= 3:
        for lambda_ in _producto_entero(1, filas):
            if not any(lambda_):
                continue
            for mu in _producto_entero(1, len(compartidas_alineadas)):
                if not any(valor for valor in mu):
                    continue
                for signo_global in (-1, 1):
                    coeficientes = [
                        sum(
                            lambda_[i] * int(matriz[i][columna])
                            for i in range(filas)
                        )
                        + signo_global
                        * sum(
                            mu[k] * compartidas_alineadas[k][0][columna]
                            for k in range(len(compartidas_alineadas))
                        )
                        for columna in range(columnas)
                    ]
                    derecho = sum(
                        lambda_[i] * int(terminos[i]) for i in range(filas)
                    ) + signo_global * sum(
                        mu[k] * compartidas_alineadas[k][1]
                        for k in range(len(compartidas_alineadas))
                    )
                    combinacion = tuple(lambda_) + tuple(
                        signo_global * valor for valor in mu
                    )
                    etiqueta = next(
                        (
                            compartidas_alineadas[k][2]
                            for k in range(len(compartidas_alineadas))
                            if mu[k]
                        ),
                        "",
                    )
                    resultado = probar(
                        combinacion,
                        coeficientes,
                        derecho,
                        signo_global,
                        etiqueta,
                    )
                    if resultado is not None:
                        return resultado
    return None

def _mobius_de_defectos(
    deficits: Mapping[int, Fraction],
    k: int,
    deficit_vacio: Fraction = Fraction(0),
) -> Dict[int, Fraction]:
    """Transformada de Mobius exacta sobre los subconjuntos de `k` modulos (17c/18c)."""

    if k not in (3, 4):
        raise ValueError("la transformada de Mobius solo cubre tres o cuatro modulos")
    if isinstance(deficit_vacio, float) or not isinstance(
        deficit_vacio, (int, Fraction)
    ):
        raise ValueError("la linea base de Mobius no es exacta")
    completo = (1 << k) - 1
    valores: Dict[int, Fraction] = {0: Fraction(deficit_vacio)}
    for mascara in range(1, completo + 1):
        if mascara not in deficits:
            raise ValueError("la transformada de Mobius no cubre un subconjunto")
        valor = deficits[mascara]
        if isinstance(valor, float) or not isinstance(valor, (int, Fraction)):
            raise ValueError("el defecto de Mobius no es exacto")
        valores[mascara] = Fraction(valor)
    resultado: Dict[int, Fraction] = {}
    for mascara in range(1, completo + 1):
        tamano = bin(mascara).count("1")
        acumulado = Fraction(0)
        subconjunto = mascara
        while True:
            signo = -1 if ((tamano - bin(subconjunto).count("1")) % 2) else 1
            acumulado += signo * valores[subconjunto]
            if subconjunto == 0:
                break
            subconjunto = (subconjunto - 1) & mascara
        resultado[mascara] = acumulado
    return resultado


def _cliques_de_acoplamiento(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[Tuple[int, ...], ...]:
    """Cliques maximales del grafo de acoplamiento de `k` modulos (17c/18c)."""

    if k not in (3, 4):
        raise ValueError("el acoplamiento solo cubre tres o cuatro modulos")
    adyacencia = [[False] * k for _ in range(k)]
    for arista in aristas:
        if not isinstance(arista, (tuple, list)) or len(arista) != 2:
            raise ValueError("la arista de acoplamiento no es un par")
        primero, segundo = int(arista[0]), int(arista[1])
        if (
            primero == segundo
            or not (0 <= primero < k)
            or not (0 <= segundo < k)
        ):
            raise ValueError("la arista de acoplamiento sale del grafo")
        adyacencia[primero][segundo] = True
        adyacencia[segundo][primero] = True
    cliques: List[Tuple[int, ...]] = []
    for mascara in range(1, 1 << k):
        miembros = tuple(
            indice for indice in range(k) if mascara & (1 << indice)
        )
        if all(
            adyacencia[miembros[i]][miembros[j]]
            for i in range(len(miembros))
            for j in range(i + 1, len(miembros))
        ):
            cliques.append(miembros)
    maximales = tuple(
        clique
        for clique in cliques
        if not any(set(clique) < set(otro) for otro in cliques)
    )
    return maximales


def _soporte_de_mobius(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[int, ...]:
    """Mascaras que la estructura de acoplamiento permite no nulas (17c/18c)."""

    soporte: set = set()
    for clique in _cliques_de_acoplamiento(aristas, k):
        mascara = 0
        for indice in clique:
            mascara |= 1 << indice
        subconjunto = mascara
        while True:
            soporte.add(subconjunto)
            if subconjunto == 0:
                break
            subconjunto = (subconjunto - 1) & mascara
    soporte.discard(0)
    return tuple(sorted(soporte))


def _criterio_de_acoplamiento(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[str, Tuple[int, ...], Tuple[int, ...]]:
    """Clasifica el acoplamiento y predice el soporte de Mobius (17c/18c)."""

    if k not in (3, 4):
        raise ValueError("el criterio de acoplamiento solo cubre tres o cuatro modulos")
    adyacencia = [set() for _ in range(k)]
    normalizadas: List[Tuple[int, int]] = []
    for arista in aristas:
        primero, segundo = int(arista[0]), int(arista[1])
        if primero == segundo or not (0 <= primero < k) or not (0 <= segundo < k):
            raise ValueError("la arista de acoplamiento sale del grafo")
        if primero > segundo:
            primero, segundo = segundo, primero
        normalizadas.append((primero, segundo))
    for primero, segundo in sorted(set(normalizadas)):
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
    vistas = {0}
    pila = [0]
    while pila:
        nodo = pila.pop()
        for vecino in adyacencia[nodo]:
            if vecino not in vistas:
                vistas.add(vecino)
                pila.append(vecino)
    conexo = len(vistas) == k
    aristas_unicas = set(normalizadas)
    if not conexo:
        clase = "otro"
    elif len(aristas_unicas) == k - 1:
        clase = "arbol"
    elif len(aristas_unicas) == k:
        clase = (
            "un_ciclo"
            if all(len(adyacencia[indice]) == 2 for indice in range(k))
            else "ciclo_parcial"
        )
    else:
        clase = "otro"
    soporte = _soporte_de_mobius(sorted(aristas_unicas), k)
    return clase, soporte, ()


def _bosque_y_ciclos_del_nervio(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[Tuple[Tuple[int, int], ...], Tuple[Tuple[int, ...], ...]]:
    """Bosque generador y ciclos fundamentales del nervio (anillo 20c)."""

    if k < 1:
        raise ValueError("el nervio no tiene modulos")
    padre = list(range(k))
    rango = [0] * k

    def raiz(nodo: int) -> int:
        while padre[nodo] != nodo:
            padre[nodo] = padre[padre[nodo]]
            nodo = padre[nodo]
        return nodo

    bosque: List[Tuple[int, int]] = []
    cuerdas: List[Tuple[int, int]] = []
    for primero, segundo in sorted(set(aristas)):
        izquierda, derecha = raiz(primero), raiz(segundo)
        if izquierda == derecha:
            cuerdas.append((primero, segundo))
            continue
        if rango[izquierda] < rango[derecha]:
            izquierda, derecha = derecha, izquierda
        padre[derecha] = izquierda
        if rango[izquierda] == rango[derecha]:
            rango[izquierda] += 1
        bosque.append((primero, segundo))
    adyacencia: Dict[int, List[int]] = {nodo: [] for nodo in range(k)}
    for primero, segundo in bosque:
        adyacencia[primero].append(segundo)
        adyacencia[segundo].append(primero)
    for nodo in adyacencia:
        adyacencia[nodo].sort()
    ciclos: List[Tuple[int, ...]] = []
    for primero, segundo in cuerdas:
        previo: Dict[int, Optional[int]] = {primero: None}
        cola = [primero]
        while cola:
            actual = cola.pop(0)
            if actual == segundo:
                break
            for vecino in adyacencia[actual]:
                if vecino not in previo:
                    previo[vecino] = actual
                    cola.append(vecino)
        camino: List[int] = []
        actual: Optional[int] = segundo
        while actual is not None:
            camino.append(actual)
            actual = previo[actual]
        camino.reverse()
        ciclos.append(tuple(camino))
    return tuple(bosque), tuple(ciclos)


def _gram_de_ciclos(
    ciclos: Sequence[Tuple[int, ...]],
    aristas: Sequence[Tuple[int, int]],
    betti_1: int,
) -> Tuple[Tuple[Tuple[int, ...], ...], int, bool, int]:
    """Matriz de Gram ciclo-arista y su rango sobre `F_2` (anillo 21c)."""

    aristas_orden = tuple(sorted(set(aristas)))
    posicion = {arista: indice for indice, arista in enumerate(aristas_orden)}
    filas: List[List[int]] = []
    for ciclo in ciclos:
        if len(ciclo) < 3:
            raise ValueError("el ciclo fundamental no tiene tres vertices")
        fila = [0] * len(aristas_orden)
        for izquierda, derecha in zip(ciclo, tuple(ciclo[1:]) + (ciclo[0],)):
            arista = (
                (izquierda, derecha)
                if izquierda < derecha
                else (derecha, izquierda)
            )
            if arista not in posicion:
                raise ValueError("el ciclo fundamental usa una arista del nervio")
            fila[posicion[arista]] = 1
        filas.append(fila)
    if len(filas) != betti_1:
        raise ValueError("los ciclos fundamentales no son una base")
    gram = tuple(
        tuple(
            sum(
                filas[i][columna] * filas[j][columna]
                for columna in range(len(aristas_orden))
            )
            for j in range(len(filas))
        )
        for i in range(len(filas))
    )
    for i, fila in enumerate(gram):
        if fila[i] < 1:
            raise ValueError("un ciclo fundamental no tiene aristas")
        for j in range(i + 1, len(gram)):
            if fila[j] != gram[j][i]:
                raise ValueError("la matriz de Gram de ciclos no es simetrica")
    solapamiento = 0
    if betti_1 > 1:
        solapamiento = max(
            gram[i][j]
            for i in range(betti_1)
            for j in range(betti_1)
            if i != j
        )
    disjuntos = all(
        gram[i][j] == 0
        for i in range(betti_1)
        for j in range(betti_1)
        if i != j
    )
    pivotes: Dict[int, int] = {}
    rango = 0
    for fila in filas:
        patron = 0
        for columna, valor in enumerate(fila):
            if valor & 1:
                patron |= 1 << columna
        while patron:
            posicion_pivote = patron.bit_length() - 1
            if posicion_pivote in pivotes:
                patron ^= pivotes[posicion_pivote]
                continue
            pivotes[posicion_pivote] = patron
            rango += 1
            break
    if rango != betti_1:
        raise ValueError("la incidencia de ciclos pierde rango sobre F_2")
    return gram, rango, disjuntos, solapamiento


def _homologia_del_nervio(
    aristas: Sequence[Tuple[int, int]],
    k: int,
    con_ciclos: bool = False,
    con_gram: bool = False,
) -> Tuple[object, ...]:
    """Primer numero de Betti del nervio de acoplamiento (anillo 19c/20c)."""

    if k < 1:
        raise ValueError("el nervio no tiene modulos")
    adyacencia = [set() for _ in range(k)]
    unicas: set = set()
    for arista in aristas:
        if not isinstance(arista, (tuple, list)) or len(arista) != 2:
            raise ValueError("la arista del nervio no es un par")
        primero, segundo = int(arista[0]), int(arista[1])
        if primero == segundo or not (0 <= primero < k) or not (0 <= segundo < k):
            raise ValueError("la arista del nervio sale del grafo")
        if primero > segundo:
            primero, segundo = segundo, primero
        unicas.add((primero, segundo))
    for primero, segundo in sorted(unicas):
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
    componentes = 0
    vistas: set = set()
    for inicio in range(k):
        if inicio in vistas:
            continue
        componentes += 1
        pila = [inicio]
        vistas.add(inicio)
        while pila:
            nodo = pila.pop()
            for vecino in adyacencia[nodo]:
                if vecino not in vistas:
                    vistas.add(vecino)
                    pila.append(vecino)
    betti_1 = len(unicas) - k + componentes
    es_bosque = betti_1 == 0
    if con_gram:
        con_ciclos = True
    if con_ciclos:
        bosque, ciclos = _bosque_y_ciclos_del_nervio(tuple(sorted(unicas)), k)
        if con_gram:
            gram, rango_f2, disjuntos, solapamiento = _gram_de_ciclos(
                ciclos, tuple(sorted(unicas)), betti_1
            )
            return (
                k,
                tuple(sorted(unicas)),
                componentes,
                betti_1,
                es_bosque,
                es_bosque,
                bosque,
                ciclos,
                gram,
                rango_f2,
                disjuntos,
                solapamiento,
            )
        return (
            k,
            tuple(sorted(unicas)),
            componentes,
            betti_1,
            es_bosque,
            es_bosque,
            bosque,
            ciclos,
        )
    return (
        k,
        tuple(sorted(unicas)),
        componentes,
        betti_1,
        es_bosque,
        es_bosque,
    )


def _anulamiento_de_cliques(
    dividendos: Dict[int, Fraction],
    aristas: Sequence[Tuple[int, int]],
    k: int,
    es_bosque: bool,
) -> bool:
    """Teorema de anulamiento del bosque sobre los dividendos (anillo 19c)."""

    if not es_bosque:
        return False
    adyacencia = {
        (min(primero, segundo), max(primero, segundo))
        for primero, segundo in aristas
    }

    def es_clique(mascara: int) -> bool:
        miembros = [indice for indice in range(k) if mascara & (1 << indice)]
        for posicion, primero in enumerate(miembros):
            for segundo in miembros[posicion + 1 :]:
                if (primero, segundo) not in adyacencia:
                    return False
        return True

    for mascara, valor in dividendos.items():
        if bin(mascara).count("1") < 3 or valor == 0:
            continue
        if es_clique(mascara):
            return False
    return True


def _determinante_entero(matriz: Sequence[Sequence[int]]) -> int:
    """Determinante exacto por eliminacion de Gauss sobre `Fraction`."""

    n = len(matriz)
    if n == 0:
        return 1
    if any(len(fila) != n for fila in matriz):
        raise ValueError("la matriz del determinante no es cuadrada")
    trabajo = [[Fraction(valor) for valor in fila] for fila in matriz]
    determinante = Fraction(1)
    for columna in range(n):
        pivote = None
        for fila in range(columna, n):
            if trabajo[fila][columna] != 0:
                pivote = fila
                break
        if pivote is None:
            return 0
        if pivote != columna:
            trabajo[columna], trabajo[pivote] = (
                trabajo[pivote],
                trabajo[columna],
            )
            determinante = -determinante
        pivote_valor = trabajo[columna][columna]
        determinante *= pivote_valor
        for fila in range(columna + 1, n):
            if trabajo[fila][columna] != 0:
                factor = trabajo[fila][columna] / pivote_valor
                for columna_actual in range(columna, n):
                    trabajo[fila][columna_actual] -= (
                        factor * trabajo[columna][columna_actual]
                    )
    if determinante.denominator != 1:
        raise ValueError("el determinante entero no cerro")
    return int(determinante)


def _producto_de_matrices(
    izquierda: Sequence[Sequence[int]], derecha: Sequence[Sequence[int]]
) -> List[List[int]]:
    """Producto entero de dos matrices rectangulares."""

    filas = len(izquierda)
    columnas = len(derecha[0]) if derecha else 0
    comun = len(derecha)
    return [
        [
            sum(izquierda[i][t] * derecha[t][j] for t in range(comun))
            for j in range(columnas)
        ]
        for i in range(filas)
    ]


def _polinomio_caracteristico(
    matriz: Sequence[Sequence[int]],
) -> Tuple[int, ...]:
    """Coeficientes enteros de `det(xI - A)` por las identidades de Newton."""

    n = len(matriz)
    if n == 0:
        return (1,)
    if any(len(fila) != n for fila in matriz):
        raise ValueError("la matriz del polinomio no es cuadrada")
    coeficientes: List[Fraction] = [Fraction(0)] * (n + 1)
    coeficientes[0] = Fraction(1)
    trazas: List[int] = []
    potencia: List[List[int]] = [
        [1 if i == j else 0 for j in range(n)] for i in range(n)
    ]
    for grado in range(1, n + 1):
        if grado == 1:
            potencia = [[int(valor) for valor in fila] for fila in matriz]
        else:
            potencia = _producto_de_matrices(potencia, matriz)
        trazas.append(sum(potencia[i][i] for i in range(n)))
        suma = sum(
            coeficientes[grado - i] * trazas[i - 1]
            for i in range(1, grado + 1)
        )
        coeficientes[grado] = -suma / Fraction(grado)
        if coeficientes[grado].denominator != 1:
            raise ValueError("el polinomio caracteristico no es entero")
    return tuple(int(valor) for valor in coeficientes)


def _menores_principales(
    matriz: Sequence[Sequence[int]],
) -> Tuple[int, ...]:
    """Determinantes de las submatrices principales `1..n`."""

    n = len(matriz)
    return tuple(
        _determinante_entero([fila[:k] for fila in matriz[:k]])
        for k in range(1, n + 1)
    )


def _congruencia_de_gram(
    matriz: Sequence[Sequence[int]],
) -> Tuple[Tuple[int, ...], Tuple[Fraction, ...], int, int, int]:
    """Menores, pivotes `D` de `G = L D L^T` e inercia de Sylvester."""

    n = len(matriz)
    menores = _menores_principales(matriz)
    pivotes: List[Fraction] = []
    anterior = 1
    for menor in menores:
        if menor == 0:
            raise ValueError("el Gram de ciclos tiene un menor principal nulo")
        pivotes.append(Fraction(menor, anterior))
        anterior = menor
    positivos = sum(1 for pivote in pivotes if pivote > 0)
    negativos = sum(1 for pivote in pivotes if pivote < 0)
    ceros = n - positivos - negativos
    return menores, tuple(pivotes), positivos, negativos, ceros


def _rango_modulo(
    matriz: Sequence[Sequence[int]], primo: int = 2
) -> int:
    """Rango de una matriz entera sobre el cuerpo `F_p`."""

    if not matriz:
        return 0
    columnas = len(matriz[0])
    if any(len(fila) != columnas for fila in matriz):
        raise ValueError("la matriz del rango modular no es rectangular")
    trabajo = [[valor % primo for valor in fila] for fila in matriz]
    fila_pivote = 0
    for columna in range(columnas):
        elegida = None
        for fila in range(fila_pivote, len(trabajo)):
            if trabajo[fila][columna] != 0:
                elegida = fila
                break
        if elegida is None:
            continue
        trabajo[fila_pivote], trabajo[elegida] = (
            trabajo[elegida],
            trabajo[fila_pivote],
        )
        inverso = pow(trabajo[fila_pivote][columna], -1, primo)
        for columna_actual in range(columna, columnas):
            trabajo[fila_pivote][columna_actual] = (
                trabajo[fila_pivote][columna_actual] * inverso
            ) % primo
        for fila in range(len(trabajo)):
            if fila == fila_pivote:
                continue
            factor = trabajo[fila][columna]
            if factor:
                for columna_actual in range(columna, columnas):
                    trabajo[fila][columna_actual] = (
                        trabajo[fila][columna_actual]
                        - factor * trabajo[fila_pivote][columna_actual]
                    ) % primo
        fila_pivote += 1
        if fila_pivote == len(trabajo):
            break
    return fila_pivote


def _smith_normal_form(
    matriz: Sequence[Sequence[int]],
) -> Tuple[int, ...]:
    """Invariantes de Smith `d_1 | ... | d_r` por divisores determinantes."""

    n = len(matriz)
    if n == 0:
        return ()
    if any(len(fila) != n for fila in matriz):
        raise ValueError("la matriz de Smith no es cuadrada")
    divisores: List[int] = [1]
    alcanzado = n
    for orden in range(1, n + 1):
        maximo = 0
        for filas in _itertools.combinations(range(n), orden):
            for columnas in _itertools.combinations(range(n), orden):
                submatriz = [
                    [matriz[i][j] for j in columnas] for i in filas
                ]
                maximo = _gcd(maximo, abs(_determinante_entero(submatriz)))
                if maximo == 1:
                    break
            if maximo == 1:
                break
        divisores.append(maximo)
        if maximo == 0:
            alcanzado = orden - 1
            break
    invariantes: List[int] = []
    for orden in range(1, alcanzado + 1):
        anterior = divisores[orden - 1]
        actual = divisores[orden]
        if anterior == 0 or actual % anterior != 0:
            raise ValueError("los divisores determinantes no encadenan")
        invariantes.append(actual // anterior)
    return tuple(invariantes)


def _cayley_hamilton(
    matriz: Sequence[Sequence[int]], coeficientes: Sequence[int]
) -> bool:
    """Comprueba `sum_k c_k A^{n-k} = 0` con aritmetica entera."""

    n = len(matriz)
    potencias: List[List[List[int]]] = [
        [[1 if i == j else 0 for j in range(n)] for i in range(n)]
    ]
    for _ in range(n):
        potencias.append(_producto_de_matrices(potencias[-1], matriz))
    total = [[0] * n for _ in range(n)]
    for grado, coeficiente in enumerate(coeficientes):
        potencia = potencias[n - grado]
        for i in range(n):
            for j in range(n):
                total[i][j] += coeficiente * potencia[i][j]
    return all(valor == 0 for fila in total for valor in fila)


def _valuacion_2(valor: int) -> int:
    """Exponente de 2 en la factorizacion de un entero no nulo."""

    valor = abs(valor)
    if valor == 0:
        raise ValueError("la valuacion 2 de cero no esta definida")
    exponente = 0
    while valor % 2 == 0:
        valor //= 2
        exponente += 1
    return exponente


def _espectro_de_gram(
    matriz: Sequence[Sequence[int]],
    betti_1: int,
    con_espectro: bool = False,
    con_congruencia: bool = False,
    con_smith: bool = False,
) -> Optional[Dict[str, object]]:
    """Espectro exacto del Gram de ciclos (anillo 22)."""

    if not con_espectro and not con_congruencia and not con_smith:
        return None
    n = len(matriz)
    if n == 0:
        return None
    if any(len(fila) != n for fila in matriz):
        raise ValueError("el Gram de ciclos no es cuadrado")
    if n != betti_1:
        raise ValueError("el Gram de ciclos no tiene el rango del nervio")
    for i in range(n):
        for j in range(n):
            valor = matriz[i][j]
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ValueError("el Gram de ciclos no es entero")
            if i == j and valor <= 0:
                raise ValueError("un ciclo no tiene aristas")
            if i != j and valor != matriz[j][i]:
                raise ValueError("el Gram de ciclos no es simetrico")
    determinante = _determinante_entero(matriz)
    if determinante <= 0:
        raise ValueError("el Gram de ciclos no es definido positivo")
    rango, columnas_pivote = _bareiss(matriz)
    if rango != n or len(columnas_pivote) != n:
        raise ValueError("el Gram de ciclos no tiene rango completo")
    traza = sum(matriz[i][i] for i in range(n))
    norma = sum(valor * valor for fila in matriz for valor in fila)
    polinomio: Tuple[int, ...] = ()
    if con_espectro:
        polinomio = _polinomio_caracteristico(matriz)
        if (
            len(polinomio) != n + 1
            or polinomio[0] != 1
            or polinomio[1] != -traza
            or polinomio[-1] != ((-1) ** n) * determinante
        ):
            raise ValueError("el polinomio caracteristico no cierra")
        if not _cayley_hamilton(matriz, polinomio):
            raise ValueError("el polinomio caracteristico no anula la matriz")
    menores: Tuple[int, ...] = ()
    pivotes: Tuple[Fraction, ...] = ()
    positivos = negativos = ceros = 0
    if con_congruencia:
        menores, pivotes, positivos, negativos, ceros = (
            _congruencia_de_gram(matriz)
        )
        if menores[-1] != determinante:
            raise ValueError("el ultimo menor principal no es el determinante")
        producto = Fraction(1)
        for pivote in pivotes:
            producto *= pivote
        if producto != Fraction(determinante):
            raise ValueError("los pivotes no multiplican el determinante")
        if (positivos, negativos, ceros) != (n, 0, 0):
            raise ValueError("la inercia del Gram no es definida positiva")
    invariantes: Tuple[int, ...] = ()
    rango_f2 = deficit = valuacion = 0
    if con_smith:
        invariantes = _smith_normal_form(matriz)
        if len(invariantes) != n or any(valor <= 0 for valor in invariantes):
            raise ValueError("los invariantes de Smith no son de rango completo")
        for anterior, actual in zip(invariantes, invariantes[1:]):
            if actual % anterior != 0:
                raise ValueError("los invariantes de Smith no encadenan")
        producto = 1
        for valor in invariantes:
            producto *= valor
        if producto != determinante:
            raise ValueError("los invariantes de Smith no multiplican el det")
        rango_f2 = sum(1 for valor in invariantes if valor % 2 == 1)
        if rango_f2 != _rango_modulo(matriz, 2):
            raise ValueError("el rango F_2 no coincide con los invariantes")
        deficit = n - rango_f2
        valuacion = sum(_valuacion_2(valor) for valor in invariantes)
        if valuacion != _valuacion_2(determinante):
            raise ValueError("la valuacion 2 no coincide con el determinante")
    return {
        "polinomio_caracteristico": polinomio,
        "traza": traza if con_espectro else 0,
        "determinante": determinante,
        "rango": n,
        "norma_frobenius": norma if con_espectro else 0,
        "menores_principales": menores,
        "pivotes_congruencia": pivotes,
        "inercia_positiva": positivos,
        "inercia_negativa": negativos,
        "inercia_cero": ceros,
        "invariantes_smith": invariantes,
        "rango_f2": rango_f2,
        "deficit_f2": deficit,
        "valuacion_2": valuacion,
    }


def _incidencia_orientada_de_ciclos(
    ciclos: Sequence[Tuple[int, ...]],
    aristas: Sequence[Tuple[int, int]],
    betti_1: int,
) -> Tuple[Tuple[int, ...], ...]:
    """Incidencia ciclo-arista con signos `B~_C` (anillo 23a)."""

    aristas_orden = tuple(sorted(set(aristas)))
    posicion = {arista: indice for indice, arista in enumerate(aristas_orden)}
    filas: List[Tuple[int, ...]] = []
    for ciclo in ciclos:
        if len(ciclo) < 3:
            raise ValueError("el ciclo fundamental no tiene tres vertices")
        fila = [0] * len(aristas_orden)
        pares = tuple(zip(ciclo, tuple(ciclo[1:]) + (ciclo[0],)))
        for izquierda, derecha in pares:
            if izquierda == derecha:
                raise ValueError("el ciclo fundamental repite un vertice")
            arista = (
                (izquierda, derecha)
                if izquierda < derecha
                else (derecha, izquierda)
            )
            if arista not in posicion:
                raise ValueError("el ciclo fundamental usa una arista del nervio")
            fila[posicion[arista]] += 1 if izquierda < derecha else -1
        if any(valor not in (-1, 0, 1) for valor in fila):
            raise ValueError("el ciclo fundamental repite una arista")
        if not any(fila):
            raise ValueError("el ciclo fundamental no tiene aristas")
        filas.append(tuple(fila))
    if len(filas) != betti_1:
        raise ValueError("los ciclos orientados no son una base")
    if filas:
        rango, _pivotes = _bareiss(filas)
        if rango != betti_1:
            raise ValueError("la incidencia orientada no tiene rango completo")
    return tuple(filas)


def _bosques_generadores_por_kirchhoff(
    aristas: Sequence[Tuple[int, int]], k: int
) -> int:
    """Numero de bosques generadores por el teorema de Kirchhoff."""

    if k < 1:
        raise ValueError("el nervio no tiene modulos")
    adyacencia: List[List[int]] = [[] for _ in range(k)]
    unicas = set()
    for primero, segundo in aristas:
        if primero == segundo:
            raise ValueError("la arista del nervio es un lazo")
        if not (0 <= primero < k) or not (0 <= segundo < k):
            raise ValueError("la arista del nervio sale del grafo")
        unicas.add(
            (primero, segundo) if primero < segundo else (segundo, primero)
        )
    for primero, segundo in sorted(unicas):
        adyacencia[primero].append(segundo)
        adyacencia[segundo].append(primero)
    vistos = set()
    total = 1
    for inicio in range(k):
        if inicio in vistos:
            continue
        componente: List[int] = []
        pila = [inicio]
        vistos.add(inicio)
        while pila:
            nodo = pila.pop()
            componente.append(nodo)
            for vecino in adyacencia[nodo]:
                if vecino not in vistos:
                    vistos.add(vecino)
                    pila.append(vecino)
        if len(componente) <= 1:
            continue
        componente.sort()
        indice = {nodo: posicion for posicion, nodo in enumerate(componente)}
        tamano = len(componente)
        laplaciano = [[0] * tamano for _ in range(tamano)]
        for primero, segundo in sorted(unicas):
            if primero not in indice or segundo not in indice:
                continue
            fila = indice[primero]
            columna = indice[segundo]
            laplaciano[fila][fila] += 1
            laplaciano[columna][columna] += 1
            laplaciano[fila][columna] -= 1
            laplaciano[columna][fila] -= 1
        menor = [fila[:-1] for fila in laplaciano[:-1]]
        tau_componente = _determinante_entero(menor)
        if tau_componente <= 0:
            raise ValueError("el menor del laplaciano no cuenta arboles")
        total *= tau_componente
    return total


def _gram_orientado(
    incidencia: Sequence[Sequence[int]],
    matriz_no_orientada: Sequence[Sequence[int]],
    aristas: Sequence[Tuple[int, int]],
    k: int,
    betti_1: int,
) -> Optional[Dict[str, object]]:
    """Gram orientado `G~ = B~_C B~_C^T` y conteo de bosques (anillo 23a)."""

    n = len(incidencia)
    if n != betti_1:
        raise ValueError("la incidencia orientada no tiene el rango del nervio")
    if n == 0:
        tau_vacio = _bosques_generadores_por_kirchhoff(aristas, k)
        if tau_vacio != 1:
            raise ValueError("un bosque no tiene un unico bosque generador")
        determinante_no_orientado = _determinante_entero(matriz_no_orientada)
        return {
            "matriz_incidencia": [],
            "matriz_gram": [],
            "bosques_generadores": 1,
            "determinante_no_orientado": determinante_no_orientado,
            "diferencia_det_paridad": determinante_no_orientado - 1,
            "invariantes_smith": [],
            "rango_orientado_f2": 0,
            "deficit_f2_orientado": 0,
            "rango_gram_orientado_f2": 0,
            "deficit_gram_orientado_f2": 0,
            "valuacion_2_orientada": 0,
        }
    columnas = len(incidencia[0])
    if any(len(fila) != columnas for fila in incidencia):
        raise ValueError("la incidencia orientada no es rectangular")
    gram = tuple(
        tuple(
            sum(
                incidencia[i][columna] * incidencia[j][columna]
                for columna in range(columnas)
            )
            for j in range(n)
        )
        for i in range(n)
    )
    for i in range(n):
        if gram[i][i] <= 0:
            raise ValueError("un ciclo orientado no tiene aristas")
        for j in range(i + 1, n):
            if gram[i][j] != gram[j][i]:
                raise ValueError("el Gram orientado no es simetrico")
    tau = _determinante_entero(gram)
    if tau <= 0:
        raise ValueError("el Gram orientado no es definido positivo")
    rango, pivotes = _bareiss(gram)
    if rango != n or len(pivotes) != n:
        raise ValueError("el Gram orientado no tiene rango completo")
    tau_kirchhoff = _bosques_generadores_por_kirchhoff(aristas, k)
    if tau != tau_kirchhoff:
        raise ValueError("el determinante del Gram orientado no cuenta bosques")
    invariantes = _smith_normal_form(gram)
    if len(invariantes) != n or any(valor <= 0 for valor in invariantes):
        raise ValueError("los invariantes de Smith orientados no son completos")
    for anterior, actual in zip(invariantes, invariantes[1:]):
        if actual % anterior != 0:
            raise ValueError("los invariantes de Smith orientados no encadenan")
    producto = 1
    for valor in invariantes:
        producto *= valor
    if producto != tau:
        raise ValueError("los invariantes orientados no multiplican el det")
    rango_orientado_f2 = _rango_modulo(incidencia, 2)
    if rango_orientado_f2 != n:
        raise ValueError("la incidencia orientada pierde rango sobre F_2")
    rango_gram_f2 = _rango_modulo(gram, 2)
    esperado_gram_f2 = sum(1 for valor in invariantes if valor % 2 == 1)
    if rango_gram_f2 != esperado_gram_f2:
        raise ValueError("el rango F_2 del Gram orientado no coincide con Smith")
    valuacion = sum(_valuacion_2(valor) for valor in invariantes)
    if valuacion != _valuacion_2(tau):
        raise ValueError("la valuacion 2 orientada no coincide con el det")
    determinante_no_orientado = _determinante_entero(matriz_no_orientada)
    return {
        "matriz_incidencia": [list(fila) for fila in incidencia],
        "matriz_gram": [list(fila) for fila in gram],
        "bosques_generadores": tau,
        "determinante_no_orientado": determinante_no_orientado,
        "diferencia_det_paridad": determinante_no_orientado - tau,
        "invariantes_smith": list(invariantes),
        "rango_orientado_f2": rango_orientado_f2,
        "deficit_f2_orientado": n - rango_orientado_f2,
        "rango_gram_orientado_f2": rango_gram_f2,
        "deficit_gram_orientado_f2": n - rango_gram_f2,
        "valuacion_2_orientada": valuacion,
    }


def _adjunta_entera(
    matriz: Sequence[Sequence[int]],
) -> Tuple[Tuple[int, ...], ...]:
    """Adjunta clasica entera, `adj(A)[i][j] = (-1)^(i+j) det(M_{j,i})`."""

    n = len(matriz)
    if n == 0:
        return ()
    if any(len(fila) != n for fila in matriz):
        raise ValueError("la matriz de la adjunta no es cuadrada")
    adjunta: List[Tuple[int, ...]] = []
    for i in range(n):
        fila: List[int] = []
        for j in range(n):
            menor = [
                [matriz[r][c] for c in range(n) if c != i]
                for r in range(n)
                if r != j
            ]
            signo = -1 if (i + j) % 2 else 1
            fila.append(signo * _determinante_entero(menor))
        adjunta.append(tuple(fila))
    return tuple(adjunta)


def _hodge_de_ciclos(
    incidencia: Sequence[Sequence[int]],
    gram: Sequence[Sequence[int]],
    adjunta: Sequence[Sequence[int]],
    tau: int,
    num_aristas: int,
) -> Dict[str, object]:
    """Flujo armonico minimo de `w = (1, ..., 1)` (anillo 23b)."""

    n = len(gram)
    if n == 0:
        return {
            "holonomia": [],
            "adjunta_gram": [],
            "flujo_armonico": [[0, 1] for _ in range(num_aristas)],
            "energia_hodge": [0, 1],
        }
    if tau <= 0:
        raise ValueError("la energia de Hodge exige determinante positivo")
    if len(adjunta) != n or any(len(fila) != n for fila in adjunta):
        raise ValueError("la adjunta del Gram orientado no es cuadrada")
    for i in range(n):
        for j in range(n):
            valor = sum(gram[i][t] * adjunta[t][j] for t in range(n))
            if valor != (tau if i == j else 0):
                raise ValueError("la adjunta no invierte el Gram orientado")
    holonomia = tuple(1 for _ in range(n))
    if any(len(fila) != num_aristas for fila in incidencia):
        raise ValueError("la incidencia orientada no cubre las aristas")
    adj_w = [
        sum(adjunta[i][j] * holonomia[j] for j in range(n))
        for i in range(n)
    ]
    flujo: List[Fraction] = []
    for columna in range(num_aristas):
        numerador = sum(
            incidencia[i][columna] * adj_w[i] for i in range(n)
        )
        flujo.append(Fraction(numerador, tau))
    for i in range(n):
        circulacion = sum(
            incidencia[i][columna] * flujo[columna]
            for columna in range(num_aristas)
        )
        if circulacion != holonomia[i]:
            raise ValueError("el flujo armonico no reproduce la holonomia")
    energia = Fraction(sum(holonomia[i] * adj_w[i] for i in range(n)), tau)
    if energia != sum(valor * valor for valor in flujo):
        raise ValueError("la energia de Hodge no coincide con la norma")
    if energia < 0:
        raise ValueError("la energia de Hodge es negativa")
    return {
        "holonomia": list(holonomia),
        "adjunta_gram": [list(fila) for fila in adjunta],
        "flujo_armonico": [
            [valor.numerator, valor.denominator] for valor in flujo
        ],
        "energia_hodge": [energia.numerator, energia.denominator],
    }


def _cotas_espectrales_gram(
    gram: Sequence[Sequence[int]],
    adjunta: Sequence[Sequence[int]],
    tau: int,
) -> Optional[Dict[str, object]]:
    """Cotas racionales exactas del espectro de `G~` (anillo 23c)."""

    n = len(gram)
    if n == 0:
        return None
    if tau <= 0:
        raise ValueError("las cotas espectrales exigen determinante positivo")
    polinomio = _polinomio_caracteristico(gram)
    if len(polinomio) != n + 1 or polinomio[0] != 1:
        raise ValueError("el polinomio caracteristico orientado no es monico")
    if polinomio[-1] != ((-1) ** n) * tau:
        raise ValueError("el termino constante no es (-1)^n tau")
    if not _cayley_hamilton(gram, polinomio):
        raise ValueError("el polinomio caracteristico no anula la matriz")
    traza = sum(gram[i][i] for i in range(n))
    if polinomio[1] != -traza:
        raise ValueError("la traza no coincide con el segundo coeficiente")
    traza_adjunta = sum(adjunta[i][i] for i in range(n))
    if traza_adjunta <= 0:
        raise ValueError("la traza de la adjunta no es positiva")
    lambda_min_cota = Fraction(tau, traza_adjunta)
    lambda_max_cota = traza
    if not (Fraction(0) < lambda_min_cota <= Fraction(lambda_max_cota)):
        raise ValueError("las cotas espectrales no se ordenan")
    kappa_cota = Fraction(lambda_max_cota) / lambda_min_cota
    if kappa_cota < 1:
        raise ValueError("el numero de condicion acotado es menor que uno")
    return {
        "lambda_min_cota": lambda_min_cota,
        "lambda_max_cota": lambda_max_cota,
        "kappa_cota": kappa_cota,
        "polinomio_caracteristico": list(polinomio),
    }


def _techo_raiz_entera(valor: int) -> int:
    """Menor entero `q >= 0` con `q^2 >= valor`, sin `float` (anillo 24)."""

    if valor < 0:
        raise ValueError("la raiz techo exige un valor no negativo")
    raiz = _isqrt(valor)
    return raiz if raiz * raiz == valor else raiz + 1


def _incidencia_nodo_arista(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[Tuple[int, ...], ...]:
    """Incidencia nodo-arista orientada `(min, max)` (anillo 24a)."""

    if k < 1:
        raise ValueError("el nervio no tiene modulos")
    aristas_orden = tuple(sorted(set(aristas)))
    incidencia = [[0] * len(aristas_orden) for _ in range(k)]
    for columna, (primero, segundo) in enumerate(aristas_orden):
        if primero == segundo or not (0 <= primero < k) or not (0 <= segundo < k):
            raise ValueError("la arista del nervio sale del grafo")
        minimo, maximo = (
            (primero, segundo) if primero < segundo else (segundo, primero)
        )
        incidencia[minimo][columna] = -1
        incidencia[maximo][columna] = 1
    return tuple(tuple(fila) for fila in incidencia)


def _hodge_helmholtz(
    incidencia_nodos: Sequence[Sequence[int]],
    incidencia_ciclos: Sequence[Sequence[int]],
    gram: Sequence[Sequence[int]],
    adjunta: Sequence[Sequence[int]],
    tau: int,
    num_aristas: int,
    num_vertices: int,
) -> Dict[str, object]:
    """Descompone `f = (1, ..., 1)` en gradiente y ciclo (anillo 24a)."""

    n = len(incidencia_ciclos)
    if len(incidencia_nodos) != num_vertices:
        raise ValueError("la incidencia nodal no cubre los vertices")
    for fila in incidencia_nodos:
        if len(fila) != num_aristas:
            raise ValueError("la incidencia nodal no cubre las aristas")
    if n != len(gram):
        raise ValueError("la incidencia ciclica no concuerda con el Gram")
    for fila in incidencia_ciclos:
        if len(fila) != num_aristas:
            raise ValueError("la incidencia ciclica no cubre las aristas")
    for vertice in range(num_vertices):
        for ciclo in range(n):
            producto = sum(
                incidencia_nodos[vertice][columna]
                * incidencia_ciclos[ciclo][columna]
                for columna in range(num_aristas)
            )
            if producto != 0:
                raise ValueError("la incidencia nodal no anula los ciclos")
    flujo = tuple(1 for _ in range(num_aristas))
    if n == 0:
        flujo_ciclico = tuple(Fraction(0) for _ in range(num_aristas))
    else:
        if tau <= 0:
            raise ValueError("la descomposicion de Hodge exige determinante positivo")
        holonomia = [
            sum(incidencia_ciclos[i][columna] for columna in range(num_aristas))
            for i in range(n)
        ]
        adj_w = [
            sum(adjunta[i][j] * holonomia[j] for j in range(n))
            for i in range(n)
        ]
        flujo_ciclico = tuple(
            Fraction(
                sum(
                    incidencia_ciclos[i][columna] * adj_w[i] for i in range(n)
                ),
                tau,
            )
            for columna in range(num_aristas)
        )
    flujo_gradiente = tuple(
        Fraction(flujo[columna]) - flujo_ciclico[columna]
        for columna in range(num_aristas)
    )
    conservacion = all(
        sum(
            incidencia_nodos[vertice][columna] * flujo_ciclico[columna]
            for columna in range(num_aristas)
        )
        == 0
        for vertice in range(num_vertices)
    )
    holonomia_nula = all(
        sum(
            incidencia_ciclos[i][columna] * flujo_gradiente[columna]
            for columna in range(num_aristas)
        )
        == 0
        for i in range(n)
    )
    ortogonalidad = (
        sum(
            flujo_ciclico[columna] * flujo_gradiente[columna]
            for columna in range(num_aristas)
        )
        == 0
    )
    energia_total = sum(valor * valor for valor in flujo)
    energia_gradiente = sum(valor * valor for valor in flujo_gradiente)
    energia_ciclica = sum(valor * valor for valor in flujo_ciclico)
    pitagoras = Fraction(energia_total) == energia_gradiente + energia_ciclica
    razon = (
        Fraction(0)
        if energia_total == 0
        else energia_ciclica / Fraction(energia_total)
    )
    if not (Fraction(0) <= razon <= Fraction(1)):
        raise ValueError("la razon de frustracion ciclica sale de la unidad")
    if not (conservacion and holonomia_nula and ortogonalidad and pitagoras):
        raise ValueError("la descomposicion de Hodge no cierra")
    return {
        "incidencia_nodos": [list(fila) for fila in incidencia_nodos],
        "flujo_interfaz": list(flujo),
        "flujo_ciclico": [
            [valor.numerator, valor.denominator] for valor in flujo_ciclico
        ],
        "flujo_gradiente": [
            [valor.numerator, valor.denominator] for valor in flujo_gradiente
        ],
        "energia_total": energia_total,
        "energia_gradiente": [
            energia_gradiente.numerator,
            energia_gradiente.denominator,
        ],
        "energia_ciclica": [
            energia_ciclica.numerator,
            energia_ciclica.denominator,
        ],
        "razon_frustracion_ciclica": [razon.numerator, razon.denominator],
        "conservacion_nodal": conservacion,
        "holonomia_nula_gradiente": holonomia_nula,
        "ortogonalidad_hodge": ortogonalidad,
        "pitagoras_discreto": pitagoras,
    }


def _proyector_hodge_foster(
    incidencia_ciclos: Sequence[Sequence[int]],
    gram: Sequence[Sequence[int]],
    adjunta: Sequence[Sequence[int]],
    tau: int,
    num_aristas: int,
    num_vertices: int,
    componentes: int,
) -> Dict[str, object]:
    """Proyector ciclico entero escalado y ley exacta de Foster (24b)."""

    n = len(incidencia_ciclos)
    if len(gram) != n:
        raise ValueError("la incidencia ciclica no concuerda con el Gram")
    if tau <= 0:
        raise ValueError("el proyector de Hodge exige determinante positivo")
    if num_vertices < 1 or componentes < 1:
        raise ValueError("el nervio no tiene vertices o componentes")
    proyector = [[0] * num_aristas for _ in range(num_aristas)]
    for a in range(num_aristas):
        for b in range(num_aristas):
            total = 0
            for i in range(n):
                izquierda = incidencia_ciclos[i][a]
                if izquierda == 0:
                    continue
                for j in range(n):
                    total += izquierda * adjunta[i][j] * incidencia_ciclos[j][b]
            proyector[a][b] = total
    gradiente = [
        [(tau if a == b else 0) - proyector[a][b] for b in range(num_aristas)]
        for a in range(num_aristas)
    ]

    def producto(izquierda, derecha):
        return [
            [
                sum(
                    izquierda[i][t] * derecha[t][j] for t in range(num_aristas)
                )
                for j in range(num_aristas)
            ]
            for i in range(num_aristas)
        ]

    cuadrado_ciclico = producto(proyector, proyector)
    cuadrado_gradiente = producto(gradiente, gradiente)
    cruzado = producto(proyector, gradiente)
    idempotencia_ciclica = all(
        cuadrado_ciclico[i][j] == tau * proyector[i][j]
        for i in range(num_aristas)
        for j in range(num_aristas)
    )
    idempotencia_gradiente = all(
        cuadrado_gradiente[i][j] == tau * gradiente[i][j]
        for i in range(num_aristas)
        for j in range(num_aristas)
    )
    ortogonalidad = all(
        cruzado[i][j] == 0
        for i in range(num_aristas)
        for j in range(num_aristas)
    )
    traza_ciclica = sum(proyector[i][i] for i in range(num_aristas))
    traza_gradiente = sum(gradiente[i][i] for i in range(num_aristas))
    traza_ciclica_esperada = tau * n
    traza_gradiente_esperada = tau * (num_vertices - componentes)
    resistencias = tuple(
        Fraction(gradiente[i][i], tau) for i in range(num_aristas)
    )
    if any(not (Fraction(0) <= valor <= Fraction(1)) for valor in resistencias):
        raise ValueError("una resistencia efectiva sale de [0, 1]")
    suma_resistencias = sum(resistencias, Fraction(0))
    suma_esperada = num_vertices - componentes
    ley_foster = suma_resistencias == Fraction(suma_esperada)
    if not (
        idempotencia_ciclica
        and idempotencia_gradiente
        and ortogonalidad
        and traza_ciclica == traza_ciclica_esperada
        and traza_gradiente == traza_gradiente_esperada
        and ley_foster
    ):
        raise ValueError("el proyector de Hodge no cierra")
    return {
        "proyector_ciclico": [list(fila) for fila in proyector],
        "proyector_gradiente": [list(fila) for fila in gradiente],
        "tau": tau,
        "idempotencia_ciclica": idempotencia_ciclica,
        "idempotencia_gradiente": idempotencia_gradiente,
        "ortogonalidad_proyectores": ortogonalidad,
        "traza_ciclica": traza_ciclica,
        "traza_gradiente": traza_gradiente,
        "traza_ciclica_esperada": traza_ciclica_esperada,
        "traza_gradiente_esperada": traza_gradiente_esperada,
        "resistencias_efectivas": [
            [valor.numerator, valor.denominator] for valor in resistencias
        ],
        "suma_resistencias": [
            suma_resistencias.numerator,
            suma_resistencias.denominator,
        ],
        "suma_resistencias_esperada": suma_esperada,
        "ley_foster": ley_foster,
    }


def _matriz_unimodular_de_gauge(n: int) -> Tuple[Tuple[int, ...], ...]:
    """Cambio de base determinista `U in GL_n(Z)` para el gauge (24c)."""

    if n == 1:
        return ((-1,),)
    if n < 1:
        return ()
    matriz = [[1 if i == j else 0 for j in range(n)] for i in range(n)]
    matriz[0][1] = 1
    return tuple(tuple(fila) for fila in matriz)


def _cotas_potencia_gram(
    incidencia_ciclos: Sequence[Sequence[int]],
    gram: Sequence[Sequence[int]],
    adjunta: Sequence[Sequence[int]],
    tau: int,
    proyector: Dict[str, object],
    lambda_min_lin: Fraction,
    lambda_max_lin: int,
) -> Optional[Dict[str, object]]:
    """Invariancia de gauge y refinamiento cuadratico del espectro (24c)."""

    n = len(gram)
    if n == 0:
        return None
    if tau <= 0:
        raise ValueError("las cotas de potencia exigen determinante positivo")
    if len(incidencia_ciclos) != n:
        raise ValueError("la incidencia ciclica no concuerda con el Gram")
    num_aristas = len(incidencia_ciclos[0]) if incidencia_ciclos else 0
    gauge = _matriz_unimodular_de_gauge(n)
    if _determinante_entero(gauge) not in (-1, 1):
        raise ValueError("la matriz de gauge no es unimodular")
    incidencia_gauge = tuple(
        tuple(
            sum(gauge[i][t] * incidencia_ciclos[t][columna] for t in range(n))
            for columna in range(num_aristas)
        )
        for i in range(n)
    )
    gram_gauge = tuple(
        tuple(
            sum(
                incidencia_gauge[i][columna]
                * incidencia_gauge[j][columna]
                for columna in range(num_aristas)
            )
            for j in range(n)
        )
        for i in range(n)
    )
    if _determinante_entero(gram_gauge) != tau:
        raise ValueError("el cambio unimodular no conserva el Gram")
    adjunta_gauge = _adjunta_entera(gram_gauge)
    proyector_gauge = [[0] * num_aristas for _ in range(num_aristas)]
    for a in range(num_aristas):
        for b in range(num_aristas):
            total = 0
            for i in range(n):
                izquierda = incidencia_gauge[i][a]
                if izquierda == 0:
                    continue
                for j in range(n):
                    total += izquierda * adjunta_gauge[i][j] * incidencia_gauge[j][b]
            proyector_gauge[a][b] = total
    proyector_ciclico = proyector["proyector_ciclico"]
    proyector_invariante = all(
        proyector_gauge[a][b] == proyector_ciclico[a][b]
        for a in range(num_aristas)
        for b in range(num_aristas)
    )
    proyector_gradiente_gauge = [
        [(tau if a == b else 0) - proyector_gauge[a][b] for b in range(num_aristas)]
        for a in range(num_aristas)
    ]
    resistencias_gauge = tuple(
        Fraction(proyector_gradiente_gauge[i][i], tau)
        for i in range(num_aristas)
    )
    resistencias_publicadas = tuple(
        Fraction(valor[0], valor[1])
        for valor in proyector["resistencias_efectivas"]
    )
    resistencias_invariantes = resistencias_gauge == resistencias_publicadas
    if not (proyector_invariante and resistencias_invariantes):
        raise ValueError("el cambio de base de ciclos mueve el proyector")
    gram_cuadrado = _producto_de_matrices(gram, gram)
    traza_gram_cuadrado = sum(gram_cuadrado[i][i] for i in range(n))
    adjunta_cuadrado = _producto_de_matrices(adjunta, adjunta)
    traza_adjunta_cuadrado = sum(adjunta_cuadrado[i][i] for i in range(n))
    raiz_techo_gram = _techo_raiz_entera(traza_gram_cuadrado)
    raiz_techo_adjunta = _techo_raiz_entera(traza_adjunta_cuadrado)
    if raiz_techo_adjunta <= 0:
        raise ValueError("la traza cuadrada de la adjunta es nula")
    lambda_min_cuad = Fraction(tau, raiz_techo_adjunta)
    lambda_max_cuad = raiz_techo_gram
    kappa_cuad = Fraction(lambda_max_cuad) / lambda_min_cuad
    if not (
        lambda_min_lin
        <= lambda_min_cuad
        <= lambda_max_cuad
        <= lambda_max_lin
    ):
        raise ValueError("el refinamiento cuadratico sale de las cotas lineales")
    polinomio = _polinomio_caracteristico(gram)

    def evaluar(coeficientes, punto):
        total = 0
        for coeficiente in coeficientes:
            total = total * punto + coeficiente
        return total

    x_alto = lambda_max_cuad + 1
    x_bajo = lambda_min_cuad.numerator // lambda_min_cuad.denominator - 1
    signo_alto_positivo = evaluar(polinomio, x_alto) > 0
    signo_bajo_positivo = ((-1) ** n) * evaluar(polinomio, x_bajo) > 0
    if not (signo_alto_positivo and signo_bajo_positivo):
        raise ValueError("el signo del polinomio caracteristico no es constante")
    return {
        "matriz_gauge": [list(fila) for fila in gauge],
        "proyector_ciclico_invariante": proyector_invariante,
        "resistencias_invariantes": resistencias_invariantes,
        "traza_gram_cuadrado": traza_gram_cuadrado,
        "traza_adjunta_cuadrado": traza_adjunta_cuadrado,
        "raiz_techo_gram": raiz_techo_gram,
        "raiz_techo_adjunta": raiz_techo_adjunta,
        "lambda_min_cuad": [
            lambda_min_cuad.numerator,
            lambda_min_cuad.denominator,
        ],
        "lambda_max_cuad": lambda_max_cuad,
        "kappa_cuad": [kappa_cuad.numerator, kappa_cuad.denominator],
        "signo_bajo_positivo": signo_bajo_positivo,
        "signo_alto_positivo": signo_alto_positivo,
    }


def _componentes_del_nervio(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[Tuple[int, ...], ...]:
    """Particion determinista del nervio en componentes conexas (25a)."""

    if k < 1:
        raise ValueError("el nervio no tiene modulos")
    adyacencia: List[set] = [set() for _ in range(k)]
    for primero, segundo in aristas:
        if primero == segundo:
            raise ValueError("la arista del nervio es un lazo")
        if not (0 <= primero < k) or not (0 <= segundo < k):
            raise ValueError("la arista del nervio sale del grafo")
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
    vistos: set = set()
    componentes: List[Tuple[int, ...]] = []
    for inicio in range(k):
        if inicio in vistos:
            continue
        pila = [inicio]
        vistos.add(inicio)
        miembros: List[int] = []
        while pila:
            nodo = pila.pop()
            miembros.append(nodo)
            for vecino in sorted(adyacencia[nodo]):
                if vecino not in vistos:
                    vistos.add(vecino)
                    pila.append(vecino)
        componentes.append(tuple(sorted(miembros)))
    return tuple(componentes)


def _inversa_racional(
    matriz: Sequence[Sequence[Fraction]],
) -> List[List[Fraction]]:
    """Inversa exacta de una matriz cuadrada por Gauss-Jordan (25a)."""

    n = len(matriz)
    if n == 0:
        return []
    if any(len(fila) != n for fila in matriz):
        raise ValueError("la matriz de la inversa no es cuadrada")
    trabajo = [
        [Fraction(valor) for valor in fila]
        + [Fraction(1 if i == j else 0) for j in range(n)]
        for i, fila in enumerate(matriz)
    ]
    for columna in range(n):
        pivote = None
        for fila in range(columna, n):
            if trabajo[fila][columna] != 0:
                pivote = fila
                break
        if pivote is None:
            raise ValueError("la matriz de la inversa es singular")
        if pivote != columna:
            trabajo[columna], trabajo[pivote] = (
                trabajo[pivote],
                trabajo[columna],
            )
        pivote_valor = trabajo[columna][columna]
        trabajo[columna] = [
            valor / pivote_valor for valor in trabajo[columna]
        ]
        for fila in range(n):
            if fila == columna:
                continue
            factor = trabajo[fila][columna]
            if factor == 0:
                continue
            trabajo[fila] = [
                trabajo[fila][j] - factor * trabajo[columna][j]
                for j in range(2 * n)
            ]
    return [fila[n:] for fila in trabajo]


def _pseudoinversa_laplaciana(
    laplaciano: Sequence[Sequence[int]],
    componentes: Sequence[Sequence[int]],
) -> List[List[Fraction]]:
    """Pseudoinversa de Moore-Penrose exacta de `L = D D^T` (25a)."""

    n = len(laplaciano)
    if any(len(fila) != n for fila in laplaciano):
        raise ValueError("el laplaciano nodal no es cuadrado")
    cubiertos: List[int] = []
    pseudo = [[Fraction(0)] * n for _ in range(n)]
    for componente in componentes:
        miembros = tuple(componente)
        if any(not (0 <= vertice < n) for vertice in miembros):
            raise ValueError("la componente nodal sale del laplaciano")
        cubiertos.extend(miembros)
        m = len(miembros)
        if m <= 1:
            continue
        bloque = [
            [
                Fraction(laplaciano[miembros[i]][miembros[j]])
                + Fraction(1, m)
                for j in range(m)
            ]
            for i in range(m)
        ]
        inversa = _inversa_racional(bloque)
        for i in range(m):
            for j in range(m):
                pseudo[miembros[i]][miembros[j]] = (
                    inversa[i][j] - Fraction(1, m)
                )
    if sorted(cubiertos) != list(range(n)):
        raise ValueError("las componentes nodales no cubren el laplaciano")
    return pseudo


def _laplaciano_foster_global(
    incidencia_nodos: Sequence[Sequence[int]],
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    componentes: Sequence[Sequence[int]],
    helmholtz: Dict[str, object],
    proyector: Dict[str, object],
) -> Dict[str, object]:
    """Laplaciano nodal, pseudoinversa y metrica de resistencia (25a)."""

    aristas_orden = tuple(sorted(set(aristas)))
    num_aristas = len(aristas_orden)
    if len(incidencia_nodos) != num_vertices:
        raise ValueError("la incidencia nodal no cubre los vertices")
    for fila in incidencia_nodos:
        if len(fila) != num_aristas:
            raise ValueError("la incidencia nodal no cubre las aristas")
    laplaciano = [
        [
            sum(
                incidencia_nodos[i][columna]
                * incidencia_nodos[j][columna]
                for columna in range(num_aristas)
            )
            for j in range(num_vertices)
        ]
        for i in range(num_vertices)
    ]
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)

    def producto(izquierda, derecha):
        filas = len(izquierda)
        columnas = len(derecha[0]) if derecha else 0
        comun = len(derecha)
        return [
            [
                sum(izquierda[i][t] * derecha[t][j] for t in range(comun))
                for j in range(columnas)
            ]
            for i in range(filas)
        ]

    doble = producto(producto(laplaciano, pseudo), laplaciano)
    pseudoinversa_valida = all(
        doble[i][j] == laplaciano[i][j]
        for i in range(num_vertices)
        for j in range(num_vertices)
    ) and all(
        producto(producto(pseudo, laplaciano), pseudo)[i][j] == pseudo[i][j]
        for i in range(num_vertices)
        for j in range(num_vertices)
    )
    simetria = all(
        pseudo[i][j] == pseudo[j][i]
        for i in range(num_vertices)
        for j in range(num_vertices)
    )
    filas_nulas = all(
        sum(pseudo[i][j] for j in range(num_vertices)) == 0
        for i in range(num_vertices)
    )
    divergencia = tuple(
        sum(incidencia_nodos[vertice][columna] for columna in range(num_aristas))
        for vertice in range(num_vertices)
    )
    potencial = tuple(
        sum(pseudo[i][j] * divergencia[j] for j in range(num_vertices))
        for i in range(num_vertices)
    )
    reconstruido = tuple(
        sum(
            incidencia_nodos[vertice][columna] * potencial[vertice]
            for vertice in range(num_vertices)
        )
        for columna in range(num_aristas)
    )
    reconstruye = list(reconstruido) == [
        Fraction(par[0], par[1])
        for par in helmholtz["flujo_gradiente"]  # type: ignore[union-attr]
    ]
    resistencia_nodal = [
        [
            pseudo[i][i] + pseudo[j][j] - 2 * pseudo[i][j]
            for j in range(num_vertices)
        ]
        for i in range(num_vertices)
    ]
    resistencias = [
        Fraction(valor[0], valor[1])
        for valor in proyector["resistencias_efectivas"]  # type: ignore[union-attr]
    ]
    identidad_arista = all(
        resistencia_nodal[primero][segundo] == resistencias[columna]
        for columna, (primero, segundo) in enumerate(aristas_orden)
    )
    triangular = True
    for componente in componentes:
        miembros = tuple(componente)
        for i in miembros:
            for j in miembros:
                for l in miembros:
                    if len({i, j, l}) < 3:
                        continue
                    if resistencia_nodal[i][j] > (
                        resistencia_nodal[i][l] + resistencia_nodal[l][j]
                    ):
                        triangular = False
    kirchhoff: List[Fraction] = []
    esperado: List[Fraction] = []
    for componente in componentes:
        miembros = tuple(componente)
        suma = sum(
            (
                resistencia_nodal[miembros[i]][miembros[j]]
                for i in range(len(miembros))
                for j in range(i + 1, len(miembros))
            ),
            Fraction(0),
        )
        traza = sum(
            (pseudo[vertice][vertice] for vertice in miembros), Fraction(0)
        )
        kirchhoff.append(suma)
        esperado.append(Fraction(len(miembros)) * traza)
    indice = sum(kirchhoff, Fraction(0))
    cierra = tuple(kirchhoff) == tuple(esperado)
    if not (
        pseudoinversa_valida
        and simetria
        and filas_nulas
        and reconstruye
        and identidad_arista
        and triangular
        and cierra
    ):
        raise ValueError("el laplaciano nodal no cierra")
    return {
        "laplaciano_nodos": [list(fila) for fila in laplaciano],
        "pseudoinversa_laplaciana": pseudo,
        "divergencia_nodal": list(divergencia),
        "potencial_armonico": list(potencial),
        "flujo_gradiente_reconstruido": list(reconstruido),
        "matriz_resistencia_nodal": resistencia_nodal,
        "kirchhoff_por_componente": kirchhoff,
        "kirchhoff_esperado_por_componente": esperado,
        "indice_kirchhoff": indice,
        "pseudoinversa_valida": pseudoinversa_valida,
        "simetria_pseudoinversa": simetria,
        "filas_nulas_pseudoinversa": filas_nulas,
        "potencial_reconstruye_gradiente": reconstruye,
        "desigualdad_triangular": triangular,
        "identidad_arista": identidad_arista,
        "indice_kirchhoff_cerrado": cierra,
    }


def _conteo_de_arboles_conexo(
    aristas: Sequence[Tuple[int, int]], k: int
) -> int:
    """Numero de arboles de expansion, `0` si el grafo desconecta (25b)."""

    if k < 1:
        raise ValueError("el grafo no tiene vertices")
    aristas_validas: List[Tuple[int, int]] = []
    adyacencia: List[set] = [set() for _ in range(k)]
    for primero, segundo in aristas:
        if primero == segundo:
            continue
        if not (0 <= primero < k) or not (0 <= segundo < k):
            raise ValueError("la arista del grafo sale del grafo")
        arista = (
            (primero, segundo) if primero < segundo else (segundo, primero)
        )
        aristas_validas.append(arista)
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
    vistos: set = set()
    componentes: List[List[int]] = []
    for inicio in range(k):
        if inicio in vistos:
            continue
        pila = [inicio]
        vistos.add(inicio)
        miembros: List[int] = []
        while pila:
            nodo = pila.pop()
            miembros.append(nodo)
            for vecino in adyacencia[nodo]:
                if vecino not in vistos:
                    vistos.add(vecino)
                    pila.append(vecino)
        componentes.append(miembros)
    if len(componentes) > 1:
        return 0
    if k == 1:
        return 1
    laplaciano = [[0] * k for _ in range(k)]
    for primero, segundo in aristas_validas:
        laplaciano[primero][primero] += 1
        laplaciano[segundo][segundo] += 1
        laplaciano[primero][segundo] -= 1
        laplaciano[segundo][primero] -= 1
    menor = [fila[:-1] for fila in laplaciano[:-1]]
    return _determinante_entero(menor)


def _contraer_arista(
    aristas: Sequence[Tuple[int, int]], arista: Tuple[int, int], k: int
) -> Tuple[Tuple[Tuple[int, int], ...], int]:
    """Contrae una arista y devuelve el multigrafo reetiquetado (25b)."""

    primero, segundo = arista
    if primero == segundo:
        raise ValueError("no se contrae un lazo")
    if not (0 <= primero < k) or not (0 <= segundo < k):
        raise ValueError("la arista a contraer sale del grafo")
    raiz = min(primero, segundo)
    absorbido = max(primero, segundo)

    def destino(vertice: int) -> int:
        return raiz if vertice == absorbido else vertice

    contraidas: List[Tuple[int, int]] = []
    for actual in aristas:
        if (min(actual), max(actual)) == (min(arista), max(arista)):
            continue
        izquierda = destino(actual[0])
        derecha = destino(actual[1])
        if izquierda == derecha:
            continue
        contraidas.append(
            (izquierda, derecha)
            if izquierda < derecha
            else (derecha, izquierda)
        )
    remapeo: Dict[int, int] = {}
    siguiente = 0
    for vertice in range(k):
        if vertice == absorbido:
            continue
        remapeo[vertice] = siguiente
        siguiente += 1
    return (
        tuple(
            (remapeo[izquierda], remapeo[derecha])
            for izquierda, derecha in contraidas
        ),
        k - 1,
    )


def _cirugia_kirchhoff(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    componentes: Sequence[Sequence[int]],
    tau: int,
    proyector: Dict[str, object],
) -> Dict[str, object]:
    """Borrado-contraccion de aristas con conteo exacto de arboles (25b)."""

    aristas_orden = tuple(sorted(set(aristas)))
    if num_vertices < 1:
        raise ValueError("el nervio no tiene vertices")
    local_de: List[Tuple[int, ...]] = []
    arboles_componente: List[int] = []
    for componente in componentes:
        miembros = tuple(componente)
        conjunto = set(miembros)
        posicion = {vertice: indice for indice, vertice in enumerate(miembros)}
        locales = tuple(
            sorted(
                (posicion[primero], posicion[segundo])
                for primero, segundo in aristas_orden
                if primero in conjunto and segundo in conjunto
            )
        )
        local_de.append(locales)
        arboles_componente.append(
            _conteo_de_arboles_conexo(locales, len(miembros))
        )
    producto_total = 1
    for arboles in arboles_componente:
        producto_total *= arboles
    if producto_total != tau:
        raise ValueError("el conteo de arboles no coincide con el Gram")
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    tau_borrada: List[int] = []
    tau_contraida: List[int] = []
    puentes: List[bool] = []
    for arista in aristas_orden:
        indice_componente = componente_de[arista[0]]
        locales = local_de[indice_componente]
        tamano = len(componentes[indice_componente])
        posicion = {
            vertice: indice
            for indice, vertice in enumerate(componentes[indice_componente])
        }
        local = (posicion[arista[0]], posicion[arista[1]])
        resto = tuple(actual for actual in locales if actual != local)
        borrada = _conteo_de_arboles_conexo(resto, tamano)
        contraido, tamano_contraido = _contraer_arista(locales, local, tamano)
        contraida = _conteo_de_arboles_conexo(contraido, tamano_contraido)
        factor = 1
        for indice, arboles in enumerate(arboles_componente):
            if indice == indice_componente:
                continue
            factor *= arboles
        tau_borrada.append(factor * borrada)
        tau_contraida.append(factor * contraida)
        puentes.append(borrada == 0)
    cierra = all(
        tau_borrada[indice] + tau_contraida[indice] == producto_total
        for indice in range(len(aristas_orden))
    )
    resistencias = [
        Fraction(valor[0], valor[1])
        for valor in proyector["resistencias_efectivas"]  # type: ignore[union-attr]
    ]
    ley = True
    for indice in range(len(aristas_orden)):
        esperado = Fraction(producto_total) * resistencias[indice]
        if esperado.denominator != 1 or int(esperado) != tau_contraida[indice]:
            ley = False
    if not (cierra and ley):
        raise ValueError("la cirugia de Kirchhoff no cierra")
    return {
        "aristas": [list(arista) for arista in aristas_orden],
        "bosques_totales": producto_total,
        "bosques_por_componente": list(arboles_componente),
        "tau_borrada": tau_borrada,
        "tau_contraida": tau_contraida,
        "es_puente": puentes,
        "resistencias_efectivas_cirugia": [
            [valor.numerator, valor.denominator] for valor in resistencias
        ],
        "cirugia_cierra": cierra,
        "identidad_resistencia": ley,
    }


def _dualidad_matrix_tree(
    incidencia_nodos: Sequence[Sequence[int]],
    incidencia_ciclos: Sequence[Sequence[int]],
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    componentes: Sequence[Sequence[int]],
) -> Dict[str, object]:
    """Cofactores uniformes del laplaciano nodal frente a `det(G~)` (25c)."""

    aristas_orden = tuple(sorted(set(aristas)))
    num_aristas = len(aristas_orden)
    cofactores: List[List[int]] = []
    determinantes: List[int] = []
    uniformes = True
    equivalencia = True
    for componente in componentes:
        miembros = tuple(componente)
        m = len(miembros)
        laplaciano = [
            [
                sum(
                    incidencia_nodos[miembros[i]][columna]
                    * incidencia_nodos[miembros[j]][columna]
                    for columna in range(num_aristas)
                )
                for j in range(m)
            ]
            for i in range(m)
        ]
        valores: List[int] = []
        for removido in range(m):
            menor = [
                [laplaciano[i][j] for j in range(m) if j != removido]
                for i in range(m)
                if i != removido
            ]
            valores.append(_determinante_entero(menor))
        conjunto = set(miembros)
        columnas = [
            columna
            for columna, (primero, segundo) in enumerate(aristas_orden)
            if primero in conjunto and segundo in conjunto
        ]
        filas_ciclo = [
            fila
            for fila in incidencia_ciclos
            if any(fila[columna] != 0 for columna in columnas)
        ]
        gram = [
            [
                sum(
                    filas_ciclo[i][columna] * filas_ciclo[j][columna]
                    for columna in columnas
                )
                for j in range(len(filas_ciclo))
            ]
            for i in range(len(filas_ciclo))
        ]
        determinante = _determinante_entero(gram)
        if len(set(valores)) != 1:
            uniformes = False
        if valores and valores[0] != determinante:
            equivalencia = False
        cofactores.append(valores)
        determinantes.append(determinante)
    if not (uniformes and equivalencia):
        raise ValueError("la dualidad nodal-ciclica no cierra")
    return {
        "componentes": [len(componente) for componente in componentes],
        "cofactores": cofactores,
        "determinantes_gram": determinantes,
        "cofactores_uniformes": uniformes,
        "equivalencia_nodal_ciclica": equivalencia,
    }


def _poli_limpiar(coeficientes: Sequence[int]) -> Tuple[int, ...]:
    lista = [int(valor) for valor in coeficientes]
    while lista and lista[-1] == 0:
        lista.pop()
    return tuple(lista)


def _poli_es_cero(poli: Sequence[int]) -> bool:
    return all(valor == 0 for valor in poli)


def _poli_suma(izquierda: Sequence[int], derecha: Sequence[int]) -> Tuple[int, ...]:
    largo = max(len(izquierda), len(derecha))
    return _poli_limpiar(
        tuple(
            (izquierda[i] if i < len(izquierda) else 0)
            + (derecha[i] if i < len(derecha) else 0)
            for i in range(largo)
        )
    )


def _poli_resta(izquierda: Sequence[int], derecha: Sequence[int]) -> Tuple[int, ...]:
    largo = max(len(izquierda), len(derecha))
    return _poli_limpiar(
        tuple(
            (izquierda[i] if i < len(izquierda) else 0)
            - (derecha[i] if i < len(derecha) else 0)
            for i in range(largo)
        )
    )


def _poli_escala(poli: Sequence[int], factor: int) -> Tuple[int, ...]:
    return _poli_limpiar(tuple(int(valor) * factor for valor in poli))


def _poli_mul(izquierda: Sequence[int], derecha: Sequence[int]) -> Tuple[int, ...]:
    if not izquierda or not derecha:
        return ()
    resultado = [0] * (len(izquierda) + len(derecha) - 1)
    for i, primero in enumerate(izquierda):
        if primero == 0:
            continue
        for j, segundo in enumerate(derecha):
            resultado[i + j] += primero * segundo
    return _poli_limpiar(tuple(resultado))


def _poli_eval(poli: Sequence[int], punto: int) -> int:
    valor = 0
    for coeficiente in reversed(poli):
        valor = valor * punto + coeficiente
    return valor


def _poli_potencia(poli: Sequence[int], exponente: int) -> Tuple[int, ...]:
    resultado: Tuple[int, ...] = (1,)
    base = _poli_limpiar(poli)
    for _ in range(exponente):
        resultado = _poli_mul(resultado, base)
    return resultado


def _poli_derivada(poli: Sequence[int]) -> Tuple[int, ...]:
    return _poli_limpiar(
        tuple(indice * poli[indice] for indice in range(1, len(poli)))
    )


def _poli_division_con_resto(
    dividendo: Sequence[int], divisor: Sequence[int]
) -> Tuple[Tuple[int, ...], Tuple[int, ...]]:
    resto = [Fraction(valor) for valor in dividendo]
    base = [Fraction(valor) for valor in divisor]
    while resto and resto[-1] == 0:
        resto.pop()
    while base and base[-1] == 0:
        base.pop()
    if not base:
        raise ValueError("la division polinomica usa un divisor nulo")
    if len(resto) < len(base):
        return (), tuple(int(valor) for valor in resto)
    cociente = [Fraction(0)] * (len(resto) - len(base) + 1)
    while len(resto) >= len(base) and any(valor != 0 for valor in resto):
        factor = resto[-1] / base[-1]
        desplazamiento = len(resto) - len(base)
        cociente[desplazamiento] = factor
        for indice in range(len(base)):
            resto[desplazamiento + indice] -= factor * base[indice]
        while resto and resto[-1] == 0:
            resto.pop()
    if any(valor.denominator != 1 for valor in cociente) or any(
        valor.denominator != 1 for valor in resto
    ):
        raise ValueError("la division polinomica no es entera")
    return (
        _poli_limpiar(tuple(int(valor) for valor in cociente)),
        _poli_limpiar(tuple(int(valor) for valor in resto)),
    )


def _poli_division_exacta(
    dividendo: Sequence[int], divisor: Sequence[int]
) -> Tuple[int, ...]:
    cociente, resto = _poli_division_con_resto(dividendo, divisor)
    if not _poli_es_cero(resto):
        raise ValueError("la division polinomica dejo resto")
    return cociente


def _determinante_polinomio(
    matriz: Sequence[Sequence[Sequence[int]]],
) -> Tuple[int, ...]:
    n = len(matriz)
    if n == 0:
        return (1,)
    trabajo = [
        [_poli_limpiar(entrada) for entrada in fila] for fila in matriz
    ]
    signo = 1
    anterior: Tuple[int, ...] = (1,)
    for columna in range(n - 1):
        if _poli_es_cero(trabajo[columna][columna]):
            pivote = None
            for fila in range(columna + 1, n):
                if not _poli_es_cero(trabajo[fila][columna]):
                    pivote = fila
                    break
            if pivote is None:
                return ()
            trabajo[columna], trabajo[pivote] = (
                trabajo[pivote],
                trabajo[columna],
            )
            signo = -signo
        pivote_valor = trabajo[columna][columna]
        for fila in range(columna + 1, n):
            for columna_actual in range(columna + 1, n):
                numerador = _poli_resta(
                    _poli_mul(
                        trabajo[fila][columna_actual], pivote_valor
                    ),
                    _poli_mul(
                        trabajo[fila][columna],
                        trabajo[columna][columna_actual],
                    ),
                )
                trabajo[fila][columna_actual] = _poli_division_exacta(
                    numerador, anterior
                )
            trabajo[fila][columna] = ()
        anterior = pivote_valor
    determinante = trabajo[n - 1][n - 1]
    if signo < 0:
        determinante = _poli_escala(determinante, -1)
    return _poli_limpiar(determinante)


def _matriz_bass_entera(
    aristas: Sequence[Tuple[int, int]], num_vertices: int, punto: int
) -> List[List[int]]:
    aristas_validas = tuple(
        (min(primero, segundo), max(primero, segundo))
        for primero, segundo in aristas
        if primero != segundo
    )
    adyacencia = [[0] * num_vertices for _ in range(num_vertices)]
    grados = [0] * num_vertices
    for primero, segundo in aristas_validas:
        adyacencia[primero][segundo] += 1
        adyacencia[segundo][primero] += 1
        grados[primero] += 1
        grados[segundo] += 1
    return [
        [
            (1 if i == j else 0)
            - punto * adyacencia[i][j]
            + punto * punto * ((grados[i] - 1) if i == j else 0)
            for j in range(num_vertices)
        ]
        for i in range(num_vertices)
    ]


def _matriz_bass_polinomio(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> List[List[Tuple[int, ...]]]:
    aristas_validas = tuple(
        (min(primero, segundo), max(primero, segundo))
        for primero, segundo in aristas
        if primero != segundo
    )
    adyacencia = [[0] * num_vertices for _ in range(num_vertices)]
    grados = [0] * num_vertices
    for primero, segundo in aristas_validas:
        adyacencia[primero][segundo] += 1
        adyacencia[segundo][primero] += 1
        grados[primero] += 1
        grados[segundo] += 1
    return [
        [
            _poli_limpiar(
                (
                    (1 if i == j else 0),
                    -adyacencia[i][j],
                    (grados[i] - 1) if i == j else 0,
                )
            )
            for j in range(num_vertices)
        ]
        for i in range(num_vertices)
    ]


def _aristas_locales_de_componente(
    aristas: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> Tuple[Tuple[int, int], ...]:
    miembros = tuple(componente)
    posicion = {vertice: indice for indice, vertice in enumerate(miembros)}
    conjunto = set(miembros)
    return tuple(
        sorted(
            (posicion[primero], posicion[segundo])
            for primero, segundo in aristas
            if primero in conjunto
            and segundo in conjunto
            and primero != segundo
        )
    )


def _zeta_espectral_laplaciano_dict(
    laplaciano: Sequence[Sequence[int]],
    pseudoinversa: Sequence[Sequence[Fraction]],
    aristas: Sequence[Tuple[int, int]],
    componentes: Sequence[Sequence[int]],
    determinantes_gram: Sequence[int],
) -> Dict[str, object]:
    n = len(laplaciano)
    aristas_orden = tuple(sorted(set(aristas)))
    num_aristas = len(aristas_orden)
    grados = [int(laplaciano[i][i]) for i in range(n)]
    cuadrado = _producto_de_matrices(laplaciano, laplaciano)
    cubo = _producto_de_matrices(cuadrado, laplaciano)
    momento_uno = sum(laplaciano[i][i] for i in range(n))
    momento_dos = sum(cuadrado[i][i] for i in range(n))
    momento_tres = sum(cubo[i][i] for i in range(n))
    momento_uno_cierra = momento_uno == 2 * num_aristas
    momento_dos_cierra = momento_dos == (
        sum(grado * grado for grado in grados) + 2 * num_aristas
    )
    traza_pseudo = sum(
        (pseudoinversa[i][i] for i in range(n)), Fraction(0)
    )
    determinante = 1
    producto_arboles = 1
    indice = Fraction(0)
    polar_cierra = True
    for indice_componente, componente in enumerate(componentes):
        miembros = tuple(componente)
        m = len(miembros)
        local = [
            [laplaciano[miembros[i]][miembros[j]] for j in range(m)]
            for i in range(m)
        ]
        caracteristico = _polinomio_caracteristico(local)
        coeficiente = caracteristico[m - 1] if m >= 2 else 1
        det_componente = abs(coeficiente)
        tau = int(determinantes_gram[indice_componente])
        determinante *= det_componente
        producto_arboles *= m * tau
        traza_local = sum(
            (pseudoinversa[vertice][vertice] for vertice in miembros),
            Fraction(0),
        )
        resistencia = Fraction(0)
        for i in range(m):
            for j in range(i + 1, m):
                resistencia += (
                    pseudoinversa[miembros[i]][miembros[i]]
                    + pseudoinversa[miembros[j]][miembros[j]]
                    - 2 * pseudoinversa[miembros[i]][miembros[j]]
                )
        indice += resistencia
        if resistencia != Fraction(m) * traza_local:
            polar_cierra = False
    determinante_cierra = determinante == producto_arboles
    if not (
        momento_uno_cierra
        and momento_dos_cierra
        and determinante_cierra
        and polar_cierra
    ):
        raise ValueError("la zeta espectral del laplaciano no cierra")
    return {
        "componentes": [len(componente) for componente in componentes],
        "zeta_cero": n - len(componentes),
        "momentos": [momento_uno, momento_dos, momento_tres],
        "traza_pseudoinversa": [
            traza_pseudo.numerator,
            traza_pseudo.denominator,
        ],
        "determinante_regularizado": determinante,
        "producto_arboles": producto_arboles,
        "indice_kirchhoff": [indice.numerator, indice.denominator],
        "momento_uno_cierra": momento_uno_cierra,
        "momento_dos_cierra": momento_dos_cierra,
        "determinante_cierra": determinante_cierra,
        "polar_cierra": polar_cierra,
    }


def _zeta_ihara_bass_dict(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    componentes: Sequence[Sequence[int]],
) -> Dict[str, object]:
    aristas_orden = tuple(sorted(set(aristas)))
    polinomio: Tuple[int, ...] = (1,)
    identidad = True
    identidad_arboles = True
    for componente in componentes:
        miembros = tuple(componente)
        m = len(miembros)
        locales = _aristas_locales_de_componente(aristas_orden, miembros)
        num_aristas = len(locales)
        betti = num_aristas - m + 1
        determinante = _determinante_polinomio(
            _matriz_bass_polinomio(locales, m)
        )
        if betti == 0:
            if _poli_limpiar(determinante) != (1, 0, -1):
                identidad_arboles = False
            for punto in range(2 * m + 1):
                if _determinante_entero(
                    _matriz_bass_entera(locales, m, punto)
                ) != 1 - punto * punto:
                    identidad_arboles = False
            componente_poli: Tuple[int, ...] = (1,)
        else:
            exponente = num_aristas - m
            componente_poli = _poli_mul(
                _poli_potencia((1, 0, -1), exponente), determinante
            )
            for punto in range(2 * num_aristas + 1):
                esperado = (1 - punto * punto) ** exponente * (
                    _determinante_entero(
                        _matriz_bass_entera(locales, m, punto)
                    )
                )
                if _poli_eval(componente_poli, punto) != esperado:
                    identidad = False
        polinomio = _poli_mul(polinomio, componente_poli)
    polinomio = _poli_limpiar(polinomio)
    grado = len(polinomio) - 1 if polinomio else 0
    cota_grado = 2 * len(aristas_orden)
    constante = polinomio[0] if polinomio else 0
    valor_en_uno = _poli_eval(polinomio, 1)
    orden = 0
    reducido: Tuple[int, ...] = polinomio
    while True:
        cociente, resto = _poli_division_con_resto(reducido, (-1, 1))
        if not _poli_es_cero(resto):
            break
        reducido = cociente
        orden += 1
        if _poli_es_cero(reducido):
            break
    coeficiente_orden = _poli_eval(reducido, 1)
    tiene_ciclos = any(
        len(_aristas_locales_de_componente(aristas_orden, componente))
        - len(componente)
        + 1
        > 0
        for componente in componentes
    )
    anula_en_uno = valor_en_uno == (0 if tiene_ciclos else 1)
    grado_cierra = 0 <= grado <= cota_grado
    constante_unidad = constante == 1
    if not (
        identidad
        and identidad_arboles
        and grado_cierra
        and constante_unidad
        and anula_en_uno
    ):
        raise ValueError("la zeta de Ihara-Bass no cierra")
    return {
        "coeficientes": list(polinomio),
        "grado": grado,
        "cota_grado": cota_grado,
        "constante": constante,
        "valor_en_uno": valor_en_uno,
        "orden_en_uno": orden,
        "coeficiente_orden": coeficiente_orden,
        "identidad_bass": identidad,
        "identidad_arboles": identidad_arboles,
        "grado_cierra": grado_cierra,
        "constante_unidad": constante_unidad,
        "anula_en_uno": anula_en_uno,
    }


def _curvatura_ricci_forman_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden = tuple(
        sorted(
            {
                (min(primero, segundo), max(primero, segundo))
                for primero, segundo in aristas
                if primero != segundo
            }
        )
    )
    adyacencia = [set() for _ in range(num_vertices)]
    grados = [0] * num_vertices
    for primero, segundo in aristas_orden:
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
        grados[primero] += 1
        grados[segundo] += 1
    triangulos_por_arista = [
        len(adyacencia[primero] & adyacencia[segundo])
        for primero, segundo in aristas_orden
    ]
    curvaturas = [
        4
        - grados[primero]
        - grados[segundo]
        + 3 * triangulos_por_arista[indice]
        for indice, (primero, segundo) in enumerate(aristas_orden)
    ]
    escalares = [
        sum(
            curvaturas[indice]
            for indice, (primero, segundo) in enumerate(aristas_orden)
            if primero == vertice or segundo == vertice
        )
        for vertice in range(num_vertices)
    ]
    total = sum(curvaturas)
    triangulos = sum(triangulos_por_arista) // 3
    formula = (
        4 * len(aristas_orden)
        - sum(grado * grado for grado in grados)
        + 9 * triangulos
    )
    aristas_cierran = all(
        curvaturas[indice]
        == 4
        - grados[aristas_orden[indice][0]]
        - grados[aristas_orden[indice][1]]
        + 3 * triangulos_por_arista[indice]
        for indice in range(len(aristas_orden))
    )
    escalares_cierran = all(
        escalares[vertice]
        == sum(
            curvaturas[indice]
            for indice, (primero, segundo) in enumerate(aristas_orden)
            if primero == vertice or segundo == vertice
        )
        for vertice in range(num_vertices)
    )
    total_cierra = total == formula
    if not (aristas_cierran and escalares_cierran and total_cierra):
        raise ValueError("la curvatura de Ricci-Forman no cierra")
    return {
        "aristas": [list(arista) for arista in aristas_orden],
        "curvaturas": curvaturas,
        "escalares": escalares,
        "total": total,
        "formula_total": formula,
        "triangulos": triangulos,
        "aristas_cierran": aristas_cierran,
        "escalares_cierran": escalares_cierran,
        "total_cierra": total_cierra,
    }


def _adyacencia_de_arcos(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Tuple[
    List[List[int]],
    List[List[int]],
    Tuple[Tuple[int, int], ...],
    List[int],
]:
    aristas_orden = tuple(
        sorted(
            {
                (min(primero, segundo), max(primero, segundo))
                for primero, segundo in aristas
                if primero != segundo
            }
        )
    )
    grados = [0] * num_vertices
    for primero, segundo in aristas_orden:
        if not (0 <= primero < num_vertices) or not (
            0 <= segundo < num_vertices
        ):
            raise ValueError("la arista de Hashimoto sale del grafo")
        grados[primero] += 1
        grados[segundo] += 1
    arcos: List[List[int]] = []
    for primero, segundo in aristas_orden:
        arcos.append([primero, segundo])
        arcos.append([segundo, primero])
    matriz: List[List[int]] = []
    for origen, destino in arcos:
        fila = []
        for paso_origen, paso_destino in arcos:
            fila.append(
                1
                if paso_origen == destino and paso_destino != origen
                else 0
            )
        matriz.append(fila)
    return arcos, matriz, aristas_orden, grados


def _operador_hashimoto_dict(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    coeficientes_bass: Sequence[int],
) -> Dict[str, object]:
    arcos, matriz, aristas_orden, grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    n = len(arcos)
    matriz_poli = [
        [
            _poli_limpiar(((1 if i == j else 0), -matriz[i][j]))
            for j in range(n)
        ]
        for i in range(n)
    ]
    determinante = _poli_limpiar(_determinante_polinomio(matriz_poli))
    grado = len(determinante) - 1 if determinante else 0
    cota_grado = 2 * len(aristas_orden)
    esperado = sum(
        grados[primero] + grados[segundo] - 2
        for primero, segundo in aristas_orden
    )
    suma_salidas = sum(sum(fila) for fila in matriz)
    matriz_cierra = suma_salidas == esperado
    bass = _poli_limpiar(tuple(int(valor) for valor in coeficientes_bass))
    coincide_con_bass = determinante == bass
    if not (matriz_cierra and coincide_con_bass):
        raise ValueError(
            "el operador de Hashimoto no coincide con la zeta de Ihara-Bass"
        )
    return {
        "arcos": [list(arco) for arco in arcos],
        "matriz": [list(fila) for fila in matriz],
        "coeficientes": list(determinante),
        "grado": grado,
        "cota_grado": cota_grado,
        "numero_arcos": n,
        "suma_salidas": suma_salidas,
        "coincide_con_bass": coincide_con_bass,
        "matriz_cierra": matriz_cierra,
    }


def _formula_explicita_ihara_dict(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    coeficientes_bass: Sequence[int],
) -> Dict[str, object]:
    _, matriz, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    n = len(matriz)
    base = [list(fila) for fila in matriz]
    potencia: List[List[int]] = [
        [1 if i == j else 0 for j in range(n)] for i in range(n)
    ]
    momentos: List[int] = []
    for _exponente in range(6):
        potencia = _producto_de_matrices(potencia, base)
        momentos.append(sum(potencia[i][i] for i in range(n)))
    adyacencia = [set() for _ in range(num_vertices)]
    for primero, segundo in aristas_orden:
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
    triangulos = (
        sum(
            len(adyacencia[primero] & adyacencia[segundo])
            for primero, segundo in aristas_orden
        )
        // 3
    )
    primeros_cierran = (
        momentos[0] == 0
        and momentos[1] == 0
        and momentos[2] == 6 * triangulos
    )
    serie = tuple(momentos)
    bass = _poli_limpiar(tuple(int(valor) for valor in coeficientes_bass))
    producto = _poli_mul(bass, serie)
    derivada = _poli_derivada(bass)
    diferencia = _poli_suma(producto, derivada)
    identidad_cierra = all(
        (diferencia[indice] if indice < len(diferencia) else 0) == 0
        for indice in range(6)
    )
    if not (primeros_cierran and identidad_cierra):
        raise ValueError("la formula explicita de Ihara no cierra")
    return {
        "momentos": momentos,
        "orden_truncado": 6,
        "identidad_cierra": identidad_cierra,
        "primeros_cierran": primeros_cierran,
    }


def _gauss_bonnet_2d_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    adyacencia = [set() for _ in range(num_vertices)]
    for primero, segundo in aristas_orden:
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
    triangulos_por_arista = [
        len(adyacencia[primero] & adyacencia[segundo])
        for primero, segundo in aristas_orden
    ]
    triangulos = sum(triangulos_por_arista) // 3
    suma_vertice = [0] * num_vertices
    for indice, (primero, segundo) in enumerate(aristas_orden):
        suma_vertice[primero] += triangulos_por_arista[indice]
        suma_vertice[segundo] += triangulos_por_arista[indice]
    curvaturas = [
        6 - 2 * grados[vertice] + suma_vertice[vertice] // 2
        for vertice in range(num_vertices)
    ]
    total = sum(curvaturas)
    chi_2 = num_vertices - len(aristas_orden) + triangulos
    delta_2d = 2 * len(aristas_orden) - 3 * triangulos
    formula_total = 6 * chi_2 + delta_2d
    curvaturas_cierran = all(
        valor % 2 == 0 for valor in suma_vertice
    ) and total == sum(curvaturas)
    total_cierra = total == formula_total
    aristas_en_dos_triangulos = (
        len(aristas_orden) > 0
        and all(valor == 2 for valor in triangulos_por_arista)
    )
    es_superficie = (
        delta_2d == 0
        and aristas_en_dos_triangulos
        and len(aristas_orden) > 0
    )
    if not (curvaturas_cierran and total_cierra):
        raise ValueError("la curvatura de Gauss-Bonnet 2D no cierra")
    return {
        "curvaturas": curvaturas,
        "total": total,
        "chi_2": chi_2,
        "delta_2d": delta_2d,
        "formula_total": formula_total,
        "triangulos": triangulos,
        "aristas_en_dos_triangulos": aristas_en_dos_triangulos,
        "curvaturas_cierran": curvaturas_cierran,
        "total_cierra": total_cierra,
        "es_superficie_triangular_cerrada": es_superficie,
    }


def _mobius_entero(n: int) -> int:
    if n < 1:
        raise ValueError("la funcion de Mobius exige un entero positivo")
    if n == 1:
        return 1
    resto = n
    factores = 0
    candidato = 2
    while candidato * candidato <= resto:
        if resto % candidato == 0:
            resto //= candidato
            factores += 1
            if resto % candidato == 0:
                return 0
        candidato += 1
    if resto > 1:
        factores += 1
    return -1 if factores % 2 else 1


def _determinante_hashimoto_polinomio(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Tuple[int, ...]:
    _, matriz, _, _ = _adyacencia_de_arcos(aristas, num_vertices)
    n = len(matriz)
    matriz_poli = [
        [
            _poli_limpiar(((1 if i == j else 0), -matriz[i][j]))
            for j in range(n)
        ]
        for i in range(n)
    ]
    return _poli_limpiar(_determinante_polinomio(matriz_poli))


def _geodesicas_primas_ihara_dict(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    coeficientes_bass: Sequence[int],
) -> Dict[str, object]:
    _, matriz, _, _ = _adyacencia_de_arcos(aristas, num_vertices)
    n = len(matriz)
    base = [list(fila) for fila in matriz]
    potencia: List[List[int]] = [
        [1 if i == j else 0 for j in range(n)] for i in range(n)
    ]
    momentos: List[int] = []
    for _exponente in range(6):
        potencia = _producto_de_matrices(potencia, base)
        momentos.append(sum(potencia[i][i] for i in range(n)))
    primas: List[int] = []
    transformada_cierra = True
    for k in range(1, 7):
        suma = sum(
            _mobius_entero(k // divisor) * momentos[divisor - 1]
            for divisor in range(1, k + 1)
            if k % divisor == 0
        )
        if suma % k != 0:
            transformada_cierra = False
            primas.append(0)
        else:
            primas.append(suma // k)
    primas_pares = all(valor % 2 == 0 for valor in primas)
    producto: Tuple[int, ...] = (1,)
    for k in range(1, 7):
        exponente = primas[k - 1]
        if exponente < 0:
            raise ValueError("una geodesica prima negativa no cierra")
        factor = tuple(
            1 if indice == 0 else (-1 if indice == k else 0)
            for indice in range(k + 1)
        )
        producto = _poli_mul(producto, _poli_potencia(factor, exponente))
    producto = _poli_limpiar(producto)
    producto_euler = [
        (producto[indice] if indice < len(producto) else 0)
        for indice in range(7)
    ]
    determinante = _poli_limpiar(
        tuple(int(valor) for valor in coeficientes_bass)
    )
    truncado = [
        (determinante[indice] if indice < len(determinante) else 0)
        for indice in range(7)
    ]
    euler_cierra = producto_euler == truncado
    if not (transformada_cierra and primas_pares and euler_cierra):
        raise ValueError("las geodesicas primas de Ihara no cierran")
    return {
        "geodesicas_momentos": momentos,
        "geodesicas_primas": primas,
        "geodesicas_sin_orientar": [valor // 2 for valor in primas],
        "geodesicas_producto_euler": producto_euler,
        "geodesicas_determinante": list(determinante),
        "geodesicas_orden": 6,
        "geodesicas_transformada_cierra": transformada_cierra,
        "geodesicas_primas_pares": primas_pares,
        "geodesicas_euler_cierra": euler_cierra,
    }


def _ecuacion_funcional_ihara_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    q0 = _poli_limpiar(
        _determinante_polinomio(
            _matriz_bass_polinomio(aristas_orden, num_vertices)
        )
    )
    determinante = _determinante_hashimoto_polinomio(
        aristas_orden, num_vertices
    )
    exponente = len(aristas_orden) - num_vertices
    if exponente >= 0:
        izquierda = _poli_limpiar(
            _poli_mul(_poli_potencia((1, 0, -1), exponente), q0)
        )
        bass_cierra = izquierda == determinante
    else:
        izquierda = _poli_limpiar(
            _poli_mul(_poli_potencia((1, 0, -1), -exponente), determinante)
        )
        bass_cierra = izquierda == q0
    es_regular = num_vertices > 0 and len(set(grados)) <= 1
    grado_regular = grados[0] if es_regular else 0
    coeficientes = [
        (q0[indice] if indice < len(q0) else 0)
        for indice in range(2 * num_vertices + 1)
    ]
    defecto_funcional = 0
    if es_regular:
        for k in range(num_vertices + 1):
            izquierda_k = coeficientes[2 * num_vertices - k]
            derecha_k = (
                (grado_regular - 1) ** (num_vertices - k)
                * coeficientes[k]
            )
            defecto_funcional += abs(izquierda_k - derecha_k)
    funcional_cierra = defecto_funcional == 0
    if es_regular:
        defecto_regularidad = 0
    else:
        defecto_regularidad = max(grados) - min(grados) if grados else 0
    simetria_cierra = funcional_cierra and es_regular
    if not (bass_cierra and funcional_cierra):
        raise ValueError("la ecuacion funcional de Ihara no cierra")
    return {
        "funcional_q0": list(q0),
        "funcional_coeficientes": coeficientes,
        "funcional_exponente": exponente,
        "funcional_grado": len(q0) - 1 if q0 else 0,
        "funcional_es_regular": es_regular,
        "funcional_grado_regular": grado_regular,
        "funcional_defecto_regularidad": defecto_regularidad,
        "funcional_defecto": defecto_funcional,
        "funcional_bass_cierra": bass_cierra,
        "funcional_cierra": funcional_cierra,
        "funcional_simetria_cierra": simetria_cierra,
    }


def _triangulos_del_grafo(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Tuple[Tuple[int, int, int], ...]:
    adyacencia = [set() for _ in range(num_vertices)]
    for primero, segundo in aristas:
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
    triangulos: List[Tuple[int, int, int]] = []
    for primero in range(num_vertices):
        for segundo in range(primero + 1, num_vertices):
            if segundo not in adyacencia[primero]:
                continue
            for tercero in range(segundo + 1, num_vertices):
                if (
                    tercero in adyacencia[primero]
                    and tercero in adyacencia[segundo]
                ):
                    triangulos.append((primero, segundo, tercero))
    return tuple(triangulos)


def _matriz_incidencia_1(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> List[List[int]]:
    incidencia = [[0] * len(aristas) for _ in range(num_vertices)]
    for indice, (primero, segundo) in enumerate(aristas):
        incidencia[primero][indice] = -1
        incidencia[segundo][indice] = 1
    return incidencia


def _matriz_borde_2(
    aristas: Sequence[Tuple[int, int]],
    triangulos: Sequence[Tuple[int, int, int]],
) -> List[List[int]]:
    posicion = {
        (min(primero, segundo), max(primero, segundo)): indice
        for indice, (primero, segundo) in enumerate(aristas)
    }
    borde = [[0] * len(triangulos) for _ in range(len(aristas))]
    for columna, (primero, segundo, tercero) in enumerate(triangulos):
        borde[posicion[(primero, segundo)]][columna] += 1
        borde[posicion[(primero, tercero)]][columna] -= 1
        borde[posicion[(segundo, tercero)]][columna] += 1
    return borde


def _traspuesta(matriz: Sequence[Sequence[int]]) -> List[List[int]]:
    if not matriz:
        return []
    return [list(fila) for fila in zip(*matriz)]


def _columnas_independientes_hodge(
    matriz: Sequence[Sequence[int]],
) -> Tuple[int, ...]:
    filas = len(matriz)
    if filas == 0:
        return ()
    elegidas: List[int] = []
    for columna in range(len(matriz[0])):
        prueba = elegidas + [columna]
        submatriz = [[matriz[i][j] for j in prueba] for i in range(filas)]
        if _rango_bareiss(submatriz) == len(prueba):
            elegidas.append(columna)
    return tuple(elegidas)


def _proyeccion_exacta(
    matriz: Sequence[Sequence[int]], vector: Sequence[Fraction]
) -> Tuple[Tuple[Fraction, ...], Tuple[Fraction, ...]]:
    filas = len(matriz)
    indices = _columnas_independientes_hodge(matriz)
    if not indices:
        return tuple(Fraction(0) for _ in range(filas)), ()
    base = [[matriz[i][j] for j in indices] for i in range(filas)]
    gram = [
        [
            sum(base[k][i] * base[k][j] for k in range(filas))
            for j in range(len(indices))
        ]
        for i in range(len(indices))
    ]
    terminos = [
        sum(base[k][i] * vector[k] for k in range(filas))
        for i in range(len(indices))
    ]
    solucion = _resolver_exacto(
        [[Fraction(valor) for valor in fila] for fila in gram],
        [Fraction(valor) for valor in terminos],
    )
    if solucion is None:
        raise ValueError("la proyeccion de Hodge no tiene solucion exacta")
    proyeccion = tuple(
        Fraction(
            sum(base[i][t] * solucion[t] for t in range(len(indices)))
        )
        for i in range(filas)
    )
    return proyeccion, tuple(Fraction(valor) for valor in solucion)


def _producto_punto(
    izquierda: Sequence[Fraction], derecha: Sequence[Fraction]
) -> Fraction:
    return sum(
        (Fraction(a) * Fraction(b) for a, b in zip(izquierda, derecha)),
        Fraction(0),
    )


def _matriz_por_vector(
    matriz: Sequence[Sequence[int]], vector: Sequence[Fraction]
) -> List[Fraction]:
    return [
        sum(
            (
                Fraction(matriz[i][j]) * Fraction(vector[j])
                for j in range(len(vector))
            ),
            Fraction(0),
        )
        for i in range(len(matriz))
    ]


def _hodge_simplicial_2d_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    triangulos = _triangulos_del_grafo(aristas_orden, num_vertices)
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    borde_2 = _matriz_borde_2(aristas_orden, triangulos)
    num_aristas = len(aristas_orden)
    rango_d = _rango_bareiss(incidencia) if num_vertices else 0
    rango_b2 = _rango_bareiss(borde_2) if num_aristas else 0
    betti = (
        num_vertices - rango_d,
        num_aristas - rango_d - rango_b2,
        len(triangulos) - rango_b2,
    )
    chi = num_vertices - num_aristas + len(triangulos)
    traspuesta_d = _traspuesta(incidencia)
    laplaciano_1 = _producto_de_matrices(traspuesta_d, incidencia)
    laplaciano_1 = [
        [
            laplaciano_1[i][j]
            + sum(
                borde_2[i][t] * borde_2[j][t]
                for t in range(len(triangulos))
            )
            for j in range(num_aristas)
        ]
        for i in range(num_aristas)
    ]
    laplaciano_2 = _producto_de_matrices(_traspuesta(borde_2), borde_2)
    flujo = tuple(Fraction(1) for _ in range(num_aristas))
    gradiente, _ = _proyeccion_exacta(traspuesta_d, flujo)
    rizo, _ = _proyeccion_exacta(borde_2, flujo)
    armonico = tuple(
        flujo[i] - gradiente[i] - rizo[i] for i in range(num_aristas)
    )
    energia_total = _producto_punto(flujo, flujo)
    energia_gradiente = _producto_punto(gradiente, gradiente)
    energia_rizo = _producto_punto(rizo, rizo)
    energia_armonica = _producto_punto(armonico, armonico)
    producto_borde = _producto_de_matrices(incidencia, borde_2)
    borde_anula = all(
        valor == 0 for fila in producto_borde for valor in fila
    )
    euler_poincare = betti[0] - betti[1] + betti[2] == chi
    gradiente_exacto = _matriz_por_vector(
        incidencia, gradiente
    ) == _matriz_por_vector(incidencia, flujo)
    rizo_exacto = _matriz_por_vector(
        _traspuesta(borde_2), rizo
    ) == _matriz_por_vector(_traspuesta(borde_2), flujo)
    armonico_en_nucleo = all(
        valor == 0 for valor in _matriz_por_vector(incidencia, armonico)
    ) and all(
        valor == 0
        for valor in _matriz_por_vector(_traspuesta(borde_2), armonico)
    )
    ortogonalidades_cierran = (
        _producto_punto(gradiente, rizo) == 0
        and _producto_punto(gradiente, armonico) == 0
        and _producto_punto(rizo, armonico) == 0
    )
    pitagoras_cierra = energia_total == (
        energia_gradiente + energia_rizo + energia_armonica
    )
    descomposicion_cierra = all(
        (
            borde_anula,
            euler_poincare,
            gradiente_exacto,
            rizo_exacto,
            armonico_en_nucleo,
            ortogonalidades_cierran,
            pitagoras_cierra,
            all(
                flujo[i] == gradiente[i] + rizo[i] + armonico[i]
                for i in range(num_aristas)
            ),
        )
    )
    if not descomposicion_cierra:
        raise ValueError("la descomposicion de Hodge simplicial no cierra")
    return {
        "hodge_simplicial_aristas": [list(arista) for arista in aristas_orden],
        "hodge_simplicial_triangulos": [
            list(triangulo) for triangulo in triangulos
        ],
        "hodge_simplicial_incidencia": [
            list(fila) for fila in incidencia
        ],
        "hodge_simplicial_borde_2": [list(fila) for fila in borde_2],
        "hodge_simplicial_laplaciano_1": [
            list(fila) for fila in laplaciano_1
        ],
        "hodge_simplicial_laplaciano_2": [
            list(fila) for fila in laplaciano_2
        ],
        "hodge_simplicial_betti": list(betti),
        "hodge_simplicial_chi": chi,
        "hodge_simplicial_gradiente": [
            [valor.numerator, valor.denominator] for valor in gradiente
        ],
        "hodge_simplicial_rizo": [
            [valor.numerator, valor.denominator] for valor in rizo
        ],
        "hodge_simplicial_armonico": [
            [valor.numerator, valor.denominator] for valor in armonico
        ],
        "hodge_simplicial_energia_total": [
            energia_total.numerator,
            energia_total.denominator,
        ],
        "hodge_simplicial_energia_gradiente": [
            energia_gradiente.numerator,
            energia_gradiente.denominator,
        ],
        "hodge_simplicial_energia_rizo": [
            energia_rizo.numerator,
            energia_rizo.denominator,
        ],
        "hodge_simplicial_energia_armonica": [
            energia_armonica.numerator,
            energia_armonica.denominator,
        ],
        "hodge_simplicial_borde_anula": borde_anula,
        "hodge_simplicial_euler_poincare": euler_poincare,
        "hodge_simplicial_gradiente_exacto": gradiente_exacto,
        "hodge_simplicial_rizo_exacto": rizo_exacto,
        "hodge_simplicial_armonico_en_nucleo": armonico_en_nucleo,
        "hodge_simplicial_ortogonalidades": ortogonalidades_cierran,
        "hodge_simplicial_pitagoras": pitagoras_cierra,
        "hodge_simplicial_cierra": descomposicion_cierra,
    }


def _laplaciano_nodal(
    incidencia: Sequence[Sequence[int]], num_vertices: int
) -> List[List[int]]:
    """`L = D D^T` cuadrado, incluso sin aristas (anillo 29a)."""

    columnas = len(incidencia[0]) if incidencia else 0
    return [
        [
            sum(
                incidencia[i][columna] * incidencia[j][columna]
                for columna in range(columnas)
            )
            for j in range(num_vertices)
        ]
        for i in range(num_vertices)
    ]


def _flujo_maximo_entero(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    origen: int,
    destino: int,
) -> Tuple[int, Tuple[int, ...]]:
    """Flujo maximo entero Edmonds-Karp en capacidad unitaria (anillo 29b)."""

    if not (0 <= origen < num_vertices) or not (0 <= destino < num_vertices):
        raise ValueError("el par de flujo sale del grafo")
    if origen == destino:
        return 0, (origen,)
    aristas_orden = tuple(sorted(set(aristas)))
    grafo: List[List[List[int]]] = [[] for _ in range(num_vertices)]
    for primero, segundo in aristas_orden:
        if primero == segundo:
            continue
        if not (0 <= primero < num_vertices) or not (0 <= segundo < num_vertices):
            raise ValueError("la arista del flujo sale del grafo")
        grafo[primero].append([segundo, 1, len(grafo[segundo])])
        grafo[segundo].append([primero, 1, len(grafo[primero]) - 1])
    flujo = 0
    while True:
        padre: List[Tuple[int, int]] = [(-1, -1)] * num_vertices
        padre[origen] = (origen, -1)
        cola = [origen]
        cabeza = 0
        while cabeza < len(cola) and padre[destino][0] < 0:
            actual = cola[cabeza]
            cabeza += 1
            for indice, (vecino, capacidad, _reverso) in enumerate(
                grafo[actual]
            ):
                if capacidad > 0 and padre[vecino][0] < 0:
                    padre[vecino] = (actual, indice)
                    cola.append(vecino)
        if padre[destino][0] < 0:
            break
        aumento: Optional[int] = None
        vertice = destino
        while vertice != origen:
            anterior, indice = padre[vertice]
            capacidad = grafo[anterior][indice][1]
            aumento = (
                capacidad if aumento is None else min(aumento, capacidad)
            )
            vertice = anterior
        if aumento is None or aumento <= 0:
            raise ValueError("el flujo maximo no encontro aumento positivo")
        vertice = destino
        while vertice != origen:
            anterior, indice = padre[vertice]
            arco = grafo[anterior][indice]
            arco[1] -= aumento
            grafo[vertice][arco[2]][1] += aumento
            vertice = anterior
        flujo += aumento
    visto = [False] * num_vertices
    visto[origen] = True
    cola = [origen]
    cabeza = 0
    while cabeza < len(cola):
        actual = cola[cabeza]
        cabeza += 1
        for vecino, capacidad, _reverso in grafo[actual]:
            if capacidad > 0 and not visto[vecino]:
                visto[vecino] = True
                cola.append(vecino)
    lado = tuple(indice for indice in range(num_vertices) if visto[indice])
    return flujo, lado


def _energia_dirichlet_tellegen_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    num_aristas = len(aristas_orden)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    flujo = tuple(Fraction(1) for _ in range(num_aristas))
    divergencia = tuple(
        sum(
            (incidencia[vertice][columna] for columna in range(num_aristas)),
            0,
        )
        for vertice in range(num_vertices)
    )
    potencial = tuple(
        sum(
            (pseudo[i][j] * divergencia[j] for j in range(num_vertices)),
            Fraction(0),
        )
        for i in range(num_vertices)
    )
    gradiente = tuple(
        sum(
            (
                incidencia[vertice][columna] * potencial[vertice]
                for vertice in range(num_vertices)
            ),
            Fraction(0),
        )
        for columna in range(num_aristas)
    )
    parasita = tuple(flujo[i] - gradiente[i] for i in range(num_aristas))
    energia_total = _producto_punto(flujo, flujo)
    energia_util = _producto_punto(gradiente, gradiente)
    energia_parasita = _producto_punto(parasita, parasita)
    tellegen = sum(
        (potencial[i] * divergencia[i] for i in range(num_vertices)),
        Fraction(0),
    )
    hodge = _hodge_simplicial_2d_dict(aristas_orden, num_vertices)
    rizo = tuple(
        Fraction(valor[0], valor[1])
        for valor in hodge["hodge_simplicial_rizo"]  # type: ignore[union-attr]
    )
    armonico = tuple(
        Fraction(valor[0], valor[1])
        for valor in hodge["hodge_simplicial_armonico"]  # type: ignore[union-attr]
    )
    gradiente_reconstruye = gradiente == tuple(
        Fraction(valor[0], valor[1])
        for valor in hodge["hodge_simplicial_gradiente"]  # type: ignore[union-attr]
    )
    energia_rizo_h = Fraction(
        hodge["hodge_simplicial_energia_rizo"][0],  # type: ignore[index]
        hodge["hodge_simplicial_energia_rizo"][1],  # type: ignore[index]
    )
    energia_armonica_h = Fraction(
        hodge["hodge_simplicial_energia_armonica"][0],  # type: ignore[index]
        hodge["hodge_simplicial_energia_armonica"][1],  # type: ignore[index]
    )
    divergencia_nula = sum(divergencia, 0) == 0
    pitagoras_cierra = energia_total == energia_util + energia_parasita
    tellegen_cierra = energia_util == tellegen
    rizo_cierra = (
        all(
            parasita[i] == rizo[i] + armonico[i]
            for i in range(num_aristas)
        )
        and energia_parasita == energia_rizo_h + energia_armonica_h
    )
    descomposicion_cierra = all(
        (
            gradiente_reconstruye,
            divergencia_nula,
            pitagoras_cierra,
            tellegen_cierra,
            rizo_cierra,
        )
    )
    if not descomposicion_cierra:
        raise ValueError("la energia de Tellegen no cierra")
    return {
        "energia_tellegen_aristas": [
            list(arista) for arista in aristas_orden
        ],
        "energia_tellegen_divergencia": list(divergencia),
        "energia_tellegen_potencial": [
            [valor.numerator, valor.denominator] for valor in potencial
        ],
        "energia_tellegen_gradiente": [
            [valor.numerator, valor.denominator] for valor in gradiente
        ],
        "energia_tellegen_parasita": [
            [valor.numerator, valor.denominator] for valor in parasita
        ],
        "energia_tellegen_total": [
            energia_total.numerator,
            energia_total.denominator,
        ],
        "energia_tellegen_util": [
            energia_util.numerator,
            energia_util.denominator,
        ],
        "energia_tellegen_parasita_total": [
            energia_parasita.numerator,
            energia_parasita.denominator,
        ],
        "energia_tellegen_rizo": [
            energia_rizo_h.numerator,
            energia_rizo_h.denominator,
        ],
        "energia_tellegen_armonica": [
            energia_armonica_h.numerator,
            energia_armonica_h.denominator,
        ],
        "energia_tellegen_tellegen": [
            tellegen.numerator,
            tellegen.denominator,
        ],
        "energia_tellegen_gradiente_reconstruye": gradiente_reconstruye,
        "energia_tellegen_divergencia_nula": divergencia_nula,
        "energia_tellegen_pitagoras": pitagoras_cierra,
        "energia_tellegen_identidad": tellegen_cierra,
        "energia_tellegen_rizo_cierra": rizo_cierra,
        "energia_tellegen_cierra": descomposicion_cierra,
    }


def _capacidad_corte_energia_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    componente_de = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    pares: List[Tuple[int, int]] = []
    flujos: List[int] = []
    resistencias: List[Fraction] = []
    productos: List[Fraction] = []
    lados: List[Tuple[int, ...]] = []
    tamanos: List[int] = []
    for primero in range(num_vertices):
        for segundo in range(primero + 1, num_vertices):
            if componente_de[primero] != componente_de[segundo]:
                continue
            flujo, lado = _flujo_maximo_entero(
                aristas_orden, num_vertices, primero, segundo
            )
            resistencia = (
                pseudo[primero][primero]
                + pseudo[segundo][segundo]
                - 2 * pseudo[primero][segundo]
            )
            corte = tuple(
                (a, b)
                for a, b in aristas_orden
                if ((a in lado) != (b in lado))
            )
            pares.append((primero, segundo))
            flujos.append(flujo)
            resistencias.append(resistencia)
            productos.append(resistencia * flujo)
            lados.append(lado)
            tamanos.append(len(corte))
    if pares:
        indice_critico = 0
        for indice in range(1, len(pares)):
            if flujos[indice] < flujos[indice_critico]:
                indice_critico = indice
        flujo_global = flujos[indice_critico]
        par_critico = pares[indice_critico]
        corte_global = tamanos[indice_critico]
    else:
        flujo_global = 0
        par_critico = (-1, -1)
        corte_global = 0
    foster_cierra = all(producto >= 1 for producto in productos)
    cota_grado_cierra = all(
        flujos[indice] <= min(grados[pares[indice][0]], grados[pares[indice][1]])
        for indice in range(len(pares))
    )
    corte_cierra = all(
        tamanos[indice] == flujos[indice] for indice in range(len(pares))
    )
    global_cierra = corte_global == flujo_global
    capacidad_cierra = all(
        (foster_cierra, cota_grado_cierra, corte_cierra, global_cierra)
    )
    if not capacidad_cierra:
        raise ValueError("la capacidad de corte no cierra")
    return {
        "capacidad_corte_aristas": [
            list(arista) for arista in aristas_orden
        ],
        "capacidad_corte_grados": list(grados),
        "capacidad_corte_pares": [list(par) for par in pares],
        "capacidad_corte_flujos": list(flujos),
        "capacidad_corte_resistencias": [
            [valor.numerator, valor.denominator] for valor in resistencias
        ],
        "capacidad_corte_productos": [
            [valor.numerator, valor.denominator] for valor in productos
        ],
        "capacidad_corte_lados": [list(lado) for lado in lados],
        "capacidad_corte_tamanos": list(tamanos),
        "capacidad_corte_flujo_global": flujo_global,
        "capacidad_corte_par_critico": list(par_critico),
        "capacidad_corte_corte_global": corte_global,
        "capacidad_corte_foster": foster_cierra,
        "capacidad_corte_cota_grado": cota_grado_cierra,
        "capacidad_corte_corte_cierra": corte_cierra,
        "capacidad_corte_global_cierra": global_cierra,
        "capacidad_corte_cierra": capacidad_cierra,
    }


def _autonomia_cheeger_modular_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    volumen = sum(grados, 0)
    candidatos: List[Tuple[Fraction, Tuple[int, ...], int, int, int]] = []
    if volumen > 0:
        for mascara in range(1, (1 << num_vertices) - 1):
            conjunto = tuple(
                vertice
                for vertice in range(num_vertices)
                if mascara & (1 << vertice)
            )
            volumen_conjunto = sum(grados[vertice] for vertice in conjunto)
            if volumen_conjunto == 0:
                continue
            if 2 * volumen_conjunto > volumen:
                continue
            corte = sum(
                1
                for a, b in aristas_orden
                if ((mascara >> a) & 1) != ((mascara >> b) & 1)
            )
            internas = sum(
                1
                for a, b in aristas_orden
                if ((mascara >> a) & 1) and ((mascara >> b) & 1)
            )
            candidatos.append(
                (
                    Fraction(corte, volumen_conjunto),
                    conjunto,
                    volumen_conjunto,
                    corte,
                    internas,
                )
            )
    candidatos.sort(key=lambda fila: (fila[0], fila[1]))
    conjuntos = tuple(fila[1] for fila in candidatos)
    cortes = tuple(fila[3] for fila in candidatos)
    ratios = tuple(fila[0] for fila in candidatos)
    if not candidatos:
        h = Fraction(0)
        autonomia = Fraction(1)
        conjunto_critico: Tuple[int, ...] = ()
        volumen_critico = 0
        corte_critico = 0
        internas_criticas = 0
        vector_prueba: Tuple[Fraction, ...] = ()
        rayleigh = Fraction(0)
    else:
        h, conjunto_critico, volumen_critico, corte_critico, internas_criticas = (
            candidatos[0]
        )
        autonomia = 1 - h
        critico = set(conjunto_critico)
        fraccion = Fraction(volumen_critico, volumen)
        vector_prueba = tuple(
            (Fraction(1) - fraccion if vertice in critico else -fraccion)
            for vertice in range(num_vertices)
        )
        numerador = _producto_punto(
            vector_prueba, _matriz_por_vector(laplaciano, vector_prueba)
        )
        denominador = sum(
            (
                Fraction(grados[vertice]) * vector_prueba[vertice] ** 2
                for vertice in range(num_vertices)
            ),
            Fraction(0),
        )
        rayleigh = numerador / denominador
    cota_inferior = h * h / 2
    cota_superior = 2 * h
    if candidatos:
        rayleigh_cierra = rayleigh == Fraction(
            corte_critico * volumen,
            volumen_critico * (volumen - volumen_critico),
        )
        identidad_internas = (
            2 * internas_criticas + corte_critico == volumen_critico
        )
        identidad_autonomia = autonomia == Fraction(
            2 * internas_criticas, volumen_critico
        )
        rayleigh_en_banda = cota_inferior <= rayleigh <= cota_superior
    else:
        rayleigh_cierra = True
        identidad_internas = True
        identidad_autonomia = True
        rayleigh_en_banda = cota_inferior <= rayleigh <= cota_superior
    autonomia_cierra = (
        identidad_internas
        and identidad_autonomia
        and Fraction(0) <= h <= Fraction(1)
    )
    cheeger_cierra = all(
        (rayleigh_en_banda, rayleigh_cierra, autonomia_cierra)
    )
    if not cheeger_cierra:
        raise ValueError("la autonomia de Cheeger no cierra")
    return {
        "autonomia_cheeger_grados": list(grados),
        "autonomia_cheeger_volumen": volumen,
        "autonomia_cheeger_conjuntos": [
            list(conjunto) for conjunto in conjuntos
        ],
        "autonomia_cheeger_cortes": list(cortes),
        "autonomia_cheeger_ratios": [
            [valor.numerator, valor.denominator] for valor in ratios
        ],
        "autonomia_cheeger_h": [h.numerator, h.denominator],
        "autonomia_cheeger_autonomia": [
            autonomia.numerator,
            autonomia.denominator,
        ],
        "autonomia_cheeger_conjunto_critico": list(conjunto_critico),
        "autonomia_cheeger_volumen_critico": volumen_critico,
        "autonomia_cheeger_corte_critico": corte_critico,
        "autonomia_cheeger_internas_criticas": internas_criticas,
        "autonomia_cheeger_vector_prueba": [
            [valor.numerator, valor.denominator] for valor in vector_prueba
        ],
        "autonomia_cheeger_rayleigh": [
            rayleigh.numerator,
            rayleigh.denominator,
        ],
        "autonomia_cheeger_cota_inferior": [
            cota_inferior.numerator,
            cota_inferior.denominator,
        ],
        "autonomia_cheeger_cota_superior": [
            cota_superior.numerator,
            cota_superior.denominator,
        ],
        "autonomia_cheeger_rayleigh_en_banda": rayleigh_en_banda,
        "autonomia_cheeger_rayleigh_cierra": rayleigh_cierra,
        "autonomia_cheeger_autonomia_cierra": autonomia_cierra,
        "autonomia_cheeger_cierra": cheeger_cierra,
    }


def _sensibilidad_energetica_enlace_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    num_aristas = len(aristas_orden)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    divergencia = tuple(
        sum(
            (incidencia[vertice][columna] for columna in range(num_aristas)),
            0,
        )
        for vertice in range(num_vertices)
    )
    potencial = tuple(
        sum(
            (pseudo[i][j] * divergencia[j] for j in range(num_vertices)),
            Fraction(0),
        )
        for i in range(num_vertices)
    )
    gradiente = tuple(
        sum(
            (
                incidencia[vertice][columna] * potencial[vertice]
                for vertice in range(num_vertices)
            ),
            Fraction(0),
        )
        for columna in range(num_aristas)
    )
    potencias = tuple(g * g for g in gradiente)
    energias: List[Fraction] = []
    resistencias: List[Fraction] = []
    es_puente: List[bool] = []
    for indice, (primero, segundo) in enumerate(aristas_orden):
        resistencia = (
            pseudo[primero][primero]
            + pseudo[segundo][segundo]
            - 2 * pseudo[primero][segundo]
        )
        resistencias.append(resistencia)
        puente = resistencia == 1
        es_puente.append(puente)
        if puente:
            energias.append(Fraction(0))
        else:
            energias.append(potencias[indice] / (1 - resistencia))
    suma_potencias = sum(potencias, Fraction(0))
    energia_util = _producto_punto(gradiente, gradiente)
    potencias_suman = suma_potencias == energia_util
    indice_critico = -1
    for indice in range(num_aristas):
        if es_puente[indice]:
            continue
        if indice_critico < 0 or energias[indice] > energias[indice_critico]:
            indice_critico = indice
    if indice_critico < 0:
        arista_critica: Tuple[int, int] = (-1, -1)
        potencia_critica = Fraction(0)
        energia_critica = Fraction(0)
        n1_cierra = True
    else:
        arista_critica = aristas_orden[indice_critico]
        potencia_critica = potencias[indice_critico]
        energia_critica = energias[indice_critico]
        restantes = tuple(
            arista
            for indice, arista in enumerate(aristas_orden)
            if indice != indice_critico
        )
        _, _, restantes_orden, _ = _adyacencia_de_arcos(
            restantes, num_vertices
        )
        incidencia_reducida = _matriz_incidencia_1(
            restantes_orden, num_vertices
        )
        componentes_reducidas = _componentes_del_nervio(
            restantes_orden, num_vertices
        )
        laplaciano_reducido = _laplaciano_nodal(
            incidencia_reducida, num_vertices
        )
        pseudo_reducida = _pseudoinversa_laplaciana(
            laplaciano_reducido, componentes_reducidas
        )
        energia_reducida = _producto_punto(
            divergencia, _matriz_por_vector(pseudo_reducida, divergencia)
        )
        n1_cierra = energia_reducida - energia_util == energia_critica
    sensibilidad_cierra = (
        potencias_suman
        and n1_cierra
        and all(
            (es_puente[indice] and energias[indice] == 0)
            or (
                not es_puente[indice]
                and energias[indice]
                == potencias[indice] / (1 - resistencias[indice])
            )
            for indice in range(num_aristas)
        )
    )
    if not sensibilidad_cierra:
        raise ValueError("la sensibilidad energetica no cierra")
    return {
        "sensibilidad_enlace_aristas": [
            list(arista) for arista in aristas_orden
        ],
        "sensibilidad_enlace_potencias": [
            [valor.numerator, valor.denominator] for valor in potencias
        ],
        "sensibilidad_enlace_resistencias": [
            [valor.numerator, valor.denominator]
            for valor in resistencias
        ],
        "sensibilidad_enlace_energias": [
            [valor.numerator, valor.denominator] for valor in energias
        ],
        "sensibilidad_enlace_es_puente": list(es_puente),
        "sensibilidad_enlace_suma_potencias": [
            suma_potencias.numerator,
            suma_potencias.denominator,
        ],
        "sensibilidad_enlace_energia_util": [
            energia_util.numerator,
            energia_util.denominator,
        ],
        "sensibilidad_enlace_arista_critica": list(arista_critica),
        "sensibilidad_enlace_potencia_critica": [
            potencia_critica.numerator,
            potencia_critica.denominator,
        ],
        "sensibilidad_enlace_energia_critica": [
            energia_critica.numerator,
            energia_critica.denominator,
        ],
        "sensibilidad_enlace_potencias_suman": potencias_suman,
        "sensibilidad_enlace_n1_cierra": n1_cierra,
        "sensibilidad_enlace_cierra": sensibilidad_cierra,
    }


def _centralidad_informacion_red_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    resistencias_totales = [Fraction(0) for _ in range(num_vertices)]
    centralidades = [Fraction(0) for _ in range(num_vertices)]
    kirchhoff: List[Fraction] = []
    for componente in componentes:
        tamano = len(componente)
        for u in componente:
            total = Fraction(0)
            for v in componente:
                if u == v:
                    continue
                total += (
                    pseudo[u][u]
                    + pseudo[v][v]
                    - 2 * pseudo[u][v]
                )
            resistencias_totales[u] = total
        if tamano < 2:
            kirchhoff.append(Fraction(0))
            continue
        traza = sum((pseudo[u][u] for u in componente), Fraction(0))
        indice = tamano * traza
        kirchhoff.append(indice)
        for u in componente:
            centralidades[u] = Fraction(tamano) / resistencias_totales[u]
    nodo_central = -1
    centralidad_maxima = Fraction(0)
    for vertice in range(num_vertices):
        if nodo_central < 0 or centralidades[vertice] > centralidad_maxima:
            nodo_central = vertice
            centralidad_maxima = centralidades[vertice]
    kirchhoff_cierra = True
    identidad_cierra = True
    centralidad_cierra = True
    for indice_componente, componente in enumerate(componentes):
        tamano = len(componente)
        if tamano < 2:
            continue
        indice = kirchhoff[indice_componente]
        suma = sum(
            (resistencias_totales[u] for u in componente), Fraction(0)
        )
        if suma != 2 * indice:
            kirchhoff_cierra = False
        if suma != 2 * tamano * sum(
            (pseudo[u][u] for u in componente), Fraction(0)
        ):
            kirchhoff_cierra = False
        for u in componente:
            if resistencias_totales[u] != (
                tamano * pseudo[u][u] + indice / tamano
            ):
                identidad_cierra = False
            esperada = Fraction(1) / (
                pseudo[u][u] + indice / (tamano * tamano)
            )
            if centralidades[u] != esperada:
                centralidad_cierra = False
    if not (kirchhoff_cierra and identidad_cierra and centralidad_cierra):
        raise ValueError("la centralidad de informacion no cierra")
    return {
        "centralidad_informacion_componentes": [
            list(componente) for componente in componentes
        ],
        "centralidad_informacion_resistencias_totales": [
            [valor.numerator, valor.denominator]
            for valor in resistencias_totales
        ],
        "centralidad_informacion_centralidades": [
            [valor.numerator, valor.denominator]
            for valor in centralidades
        ],
        "centralidad_informacion_kirchhoff": [
            [valor.numerator, valor.denominator] for valor in kirchhoff
        ],
        "centralidad_informacion_nodo_central": nodo_central,
        "centralidad_informacion_maxima": [
            centralidad_maxima.numerator,
            centralidad_maxima.denominator,
        ],
        "centralidad_informacion_suma_resistencias": [
            sum(resistencias_totales, Fraction(0)).numerator,
            sum(resistencias_totales, Fraction(0)).denominator,
        ],
        "centralidad_informacion_kirchhoff_total": [
            sum(kirchhoff, Fraction(0)).numerator,
            sum(kirchhoff, Fraction(0)).denominator,
        ],
        "centralidad_informacion_kirchhoff_cierra": kirchhoff_cierra,
        "centralidad_informacion_identidad_cierra": identidad_cierra,
        "centralidad_informacion_cierra": centralidad_cierra,
    }


def _particion_autonomia_dual_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    num_aristas = len(aristas_orden)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    divergencia = tuple(
        sum(
            (incidencia[vertice][columna] for columna in range(num_aristas)),
            0,
        )
        for vertice in range(num_vertices)
    )
    componentes_elegidas: List[Tuple[int, ...]] = []
    conjuntos: List[Tuple[int, ...]] = []
    complementos: List[Tuple[int, ...]] = []
    cortes: List[int] = []
    volumenes: List[int] = []
    volumenes_complemento: List[int] = []
    autonomias: List[Fraction] = []
    autonomias_complemento: List[Fraction] = []
    flujos_gauss: List[int] = []
    flujos_frontera: List[int] = []
    gauss_cierra = True
    dual_cierra = True
    for componente in componentes:
        tamano = len(componente)
        if tamano < 2:
            continue
        volumen_componente = sum(grados[v] for v in componente)
        if volumen_componente == 0:
            continue
        mejor: Optional[
            Tuple[Fraction, Tuple[int, ...], int, int, frozenset]
        ] = None
        for mascara in range(1, (1 << tamano) - 1):
            subconjunto = tuple(
                componente[indice]
                for indice in range(tamano)
                if mascara & (1 << indice)
            )
            volumen_s = sum(grados[v] for v in subconjunto)
            if volumen_s == 0:
                continue
            if 2 * volumen_s > volumen_componente:
                continue
            conjunto_s = frozenset(subconjunto)
            corte = sum(
                1
                for primero, segundo in aristas_orden
                if (primero in conjunto_s) != (segundo in conjunto_s)
            )
            clave = (Fraction(corte, volumen_s), subconjunto)
            if mejor is None or clave < (mejor[0], mejor[1]):
                mejor = (clave[0], subconjunto, volumen_s, corte, conjunto_s)
        if mejor is None:
            continue
        _, conjunto_s_tupla, volumen_s, corte, conjunto_s = mejor
        complemento = tuple(
            vertice for vertice in componente if vertice not in conjunto_s
        )
        volumen_t = volumen_componente - volumen_s
        internas_s = sum(
            1
            for primero, segundo in aristas_orden
            if primero in conjunto_s and segundo in conjunto_s
        )
        conjunto_t = frozenset(complemento)
        internas_t = sum(
            1
            for primero, segundo in aristas_orden
            if primero in conjunto_t and segundo in conjunto_t
        )
        autonomia_s = Fraction(2 * internas_s, volumen_s)
        autonomia_t = Fraction(2 * internas_t, volumen_t)
        flujo_gauss = sum(divergencia[v] for v in conjunto_s_tupla)
        flujo_frontera = 0
        for primero, segundo in aristas_orden:
            if (primero in conjunto_s) == (segundo in conjunto_s):
                continue
            if segundo in conjunto_s:
                flujo_frontera += 1
            else:
                flujo_frontera -= 1
        componentes_elegidas.append(componente)
        conjuntos.append(conjunto_s_tupla)
        complementos.append(complemento)
        cortes.append(corte)
        volumenes.append(volumen_s)
        volumenes_complemento.append(volumen_t)
        autonomias.append(autonomia_s)
        autonomias_complemento.append(autonomia_t)
        flujos_gauss.append(flujo_gauss)
        flujos_frontera.append(flujo_frontera)
        if flujo_gauss != flujo_frontera:
            gauss_cierra = False
        diferencia = Fraction(corte) * (volumen_t - volumen_s) / (
            volumen_s * volumen_t
        )
        if autonomia_t - autonomia_s != diferencia:
            dual_cierra = False
        if volumen_s <= volumen_t:
            if autonomia_s > autonomia_t:
                dual_cierra = False
            if (autonomia_s == autonomia_t) != (volumen_s == volumen_t):
                dual_cierra = False
    particion_cierra = gauss_cierra and dual_cierra
    if not particion_cierra:
        raise ValueError("la particion de autonomia dual no cierra")
    return {
        "particion_autonoma_componentes": [
            list(componente) for componente in componentes_elegidas
        ],
        "particion_autonoma_conjuntos": [
            list(conjunto) for conjunto in conjuntos
        ],
        "particion_autonoma_complementos": [
            list(complemento) for complemento in complementos
        ],
        "particion_autonoma_cortes": list(cortes),
        "particion_autonoma_volumenes": list(volumenes),
        "particion_autonoma_volumenes_complemento": list(
            volumenes_complemento
        ),
        "particion_autonoma_autonomias": [
            [valor.numerator, valor.denominator] for valor in autonomias
        ],
        "particion_autonoma_autonomias_complemento": [
            [valor.numerator, valor.denominator]
            for valor in autonomias_complemento
        ],
        "particion_autonoma_flujos_gauss": list(flujos_gauss),
        "particion_autonoma_flujos_frontera": list(flujos_frontera),
        "particion_autonoma_gauss_cierra": gauss_cierra,
        "particion_autonoma_dual_cierra": dual_cierra,
        "particion_autonoma_cierra": particion_cierra,
    }


def _distribucion_contingencia_lodf_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    num_aristas = len(aristas_orden)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    matriz_x: List[List[Fraction]] = []
    for fila in range(num_aristas):
        valores: List[Fraction] = []
        for columna in range(num_aristas):
            total = Fraction(0)
            for i in range(num_vertices):
                if incidencia[i][fila] == 0:
                    continue
                for j in range(num_vertices):
                    if incidencia[j][columna] == 0:
                        continue
                    total += (
                        Fraction(incidencia[i][fila])
                        * pseudo[i][j]
                        * Fraction(incidencia[j][columna])
                    )
            valores.append(total)
        matriz_x.append(valores)
    resistencias = tuple(
        pseudo[primero][primero]
        + pseudo[segundo][segundo]
        - 2 * pseudo[primero][segundo]
        for primero, segundo in aristas_orden
    )
    simetria_x_cierra = all(
        matriz_x[fila][columna] == matriz_x[columna][fila]
        for fila in range(num_aristas)
        for columna in range(num_aristas)
    )
    idempotencia_x_cierra = all(
        sum(
            (
                matriz_x[fila][paso] * matriz_x[paso][columna]
                for paso in range(num_aristas)
            ),
            Fraction(0),
        )
        == matriz_x[fila][columna]
        for fila in range(num_aristas)
        for columna in range(num_aristas)
    )
    diagonal_x_cierra = all(
        matriz_x[indice][indice] == resistencias[indice]
        for indice in range(num_aristas)
    )
    es_puente = tuple(resistencia == 1 for resistencia in resistencias)

    def lodf(fila: int, columna: int) -> Fraction:
        return matriz_x[fila][columna] / (1 - resistencias[columna])

    entradas: List[Tuple[int, int, Fraction]] = []
    for columna in range(num_aristas):
        if es_puente[columna]:
            continue
        for fila in range(num_aristas):
            if fila == columna:
                continue
            entradas.append((fila, columna, lodf(fila, columna)))
    divergencia = tuple(
        sum(
            (incidencia[vertice][columna] for columna in range(num_aristas)),
            0,
        )
        for vertice in range(num_vertices)
    )
    potencial = _matriz_por_vector(pseudo, divergencia)
    gradiente = tuple(
        sum(
            (
                incidencia[vertice][columna] * potencial[vertice]
                for vertice in range(num_vertices)
            ),
            Fraction(0),
        )
        for columna in range(num_aristas)
    )
    conservacion_cierra = True
    for columna, (primero, segundo) in enumerate(aristas_orden):
        if es_puente[columna]:
            continue
        for extremo in range(num_vertices):
            total = Fraction(0)
            for fila, (origen, destino) in enumerate(aristas_orden):
                if fila == columna:
                    continue
                if origen != extremo and destino != extremo:
                    continue
                salida = 1 if origen == extremo else -1
                total += salida * lodf(fila, columna)
            salida_de_e = 0
            if primero == extremo:
                salida_de_e = 1
            elif segundo == extremo:
                salida_de_e = -1
            if total != salida_de_e:
                conservacion_cierra = False
    contingencia_cierra = True
    reducidos: Dict[
        int, Tuple[Tuple[Tuple[int, int], ...], Tuple[Fraction, ...]]
    ] = {}
    for columna in range(num_aristas):
        if es_puente[columna]:
            continue
        restantes = tuple(
            arista
            for indice, arista in enumerate(aristas_orden)
            if indice != columna
        )
        _, _, restantes_orden, _ = _adyacencia_de_arcos(
            restantes, num_vertices
        )
        incidencia_reducida = _matriz_incidencia_1(
            restantes_orden, num_vertices
        )
        componentes_reducidas = _componentes_del_nervio(
            restantes_orden, num_vertices
        )
        laplaciano_reducido = _laplaciano_nodal(
            incidencia_reducida, num_vertices
        )
        pseudo_reducida = _pseudoinversa_laplaciana(
            laplaciano_reducido, componentes_reducidas
        )
        potencial_reducido = _matriz_por_vector(
            pseudo_reducida, divergencia
        )
        gradiente_reducido = tuple(
            sum(
                (
                    incidencia_reducida[vertice][indice]
                    * potencial_reducido[vertice]
                    for vertice in range(num_vertices)
                ),
                Fraction(0),
            )
            for indice in range(len(restantes_orden))
        )
        reducidos[columna] = (restantes_orden, gradiente_reducido)
        posicion = {
            arista: indice for indice, arista in enumerate(restantes_orden)
        }
        for fila, arista in enumerate(aristas_orden):
            if fila == columna:
                continue
            predicho = (
                gradiente[fila] + lodf(fila, columna) * gradiente[columna]
            )
            if predicho != gradiente_reducido[posicion[arista]]:
                contingencia_cierra = False
    indice_critico = -1
    redistribucion = Fraction(-1)
    for columna in range(num_aristas):
        if es_puente[columna]:
            continue
        total = sum(
            (
                abs(lodf(fila, columna) * gradiente[columna])
                for fila in range(num_aristas)
                if fila != columna
            ),
            Fraction(0),
        )
        if (
            indice_critico < 0
            or total > redistribucion
            or (
                total == redistribucion
                and aristas_orden[columna] < aristas_orden[indice_critico]
            )
        ):
            indice_critico = columna
            redistribucion = total
    if indice_critico < 0:
        arista_critica: Tuple[int, int] = (-1, -1)
        contingencia_critica: Tuple[Tuple[int, int, Fraction], ...] = ()
        contingencia_critica_cierra = True
    else:
        arista_critica = aristas_orden[indice_critico]
        restantes_orden, gradiente_reducido = reducidos[indice_critico]
        posicion = {
            arista: indice for indice, arista in enumerate(restantes_orden)
        }
        contingencia_critica = tuple(
            (arista[0], arista[1], gradiente_reducido[posicion[arista]])
            for arista in restantes_orden
        )
        contingencia_critica_cierra = all(
            gradiente[fila]
            + lodf(fila, indice_critico) * gradiente[indice_critico]
            == gradiente_reducido[posicion[aristas_orden[fila]]]
            for fila in range(num_aristas)
            if fila != indice_critico
        )
    lodf_cierra = (
        simetria_x_cierra
        and idempotencia_x_cierra
        and diagonal_x_cierra
        and conservacion_cierra
        and contingencia_cierra
        and contingencia_critica_cierra
    )
    if not lodf_cierra:
        raise ValueError("la distribucion de contingencias no cierra")
    return {
        "contingencia_aristas": [
            list(arista) for arista in aristas_orden
        ],
        "contingencia_resistencias": [
            [valor.numerator, valor.denominator]
            for valor in resistencias
        ],
        "contingencia_es_puente": list(es_puente),
        "contingencia_matriz_x": [
            [[valor.numerator, valor.denominator] for valor in fila]
            for fila in matriz_x
        ],
        "contingencia_lodf": [
            [fila, columna, valor.numerator, valor.denominator]
            for fila, columna, valor in entradas
        ],
        "contingencia_flujo_base": [
            [valor.numerator, valor.denominator] for valor in gradiente
        ],
        "contingencia_simetria_x_cierra": simetria_x_cierra,
        "contingencia_idempotencia_x_cierra": idempotencia_x_cierra,
        "contingencia_diagonal_x_cierra": diagonal_x_cierra,
        "contingencia_conservacion_cierra": conservacion_cierra,
        "contingencia_cierra": contingencia_cierra,
        "contingencia_arista_critica": list(arista_critica),
        "contingencia_critica": [
            [primero, segundo, valor.numerator, valor.denominator]
            for primero, segundo, valor in contingencia_critica
        ],
        "contingencia_critica_cierra": contingencia_critica_cierra,
        "contingencia_lodf_cierra": lodf_cierra,
    }


def _metrica_biarmonica_red_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    matriz_m2: List[List[Fraction]] = [
        [
            sum(
                (
                    pseudo[fila][paso] * pseudo[paso][columna]
                    for paso in range(num_vertices)
                ),
                Fraction(0),
            )
            for columna in range(num_vertices)
        ]
        for fila in range(num_vertices)
    ]
    pares: List[Tuple[int, int]] = []
    distancias: List[Fraction] = []
    resistencias: List[Fraction] = []
    cotas: List[bool] = []
    trazas: List[Fraction] = []
    sumas: List[Fraction] = []
    for componente in componentes:
        traza = sum(
            (matriz_m2[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        suma = Fraction(0)
        for posicion, primero in enumerate(componente):
            for segundo in componente[posicion + 1 :]:
                distancia = (
                    matriz_m2[primero][primero]
                    + matriz_m2[segundo][segundo]
                    - 2 * matriz_m2[primero][segundo]
                )
                resistencia = (
                    pseudo[primero][primero]
                    + pseudo[segundo][segundo]
                    - 2 * pseudo[primero][segundo]
                )
                pares.append((primero, segundo))
                distancias.append(distancia)
                resistencias.append(resistencia)
                cotas.append(2 * distancia >= resistencia * resistencia)
                suma += distancia
        trazas.append(traza)
        sumas.append(suma)
    cota_cierra = all(cotas)
    identidad_cierra = all(
        sumas[indice] == len(componente) * trazas[indice]
        for indice, componente in enumerate(componentes)
    )
    metrica_cierra = cota_cierra and identidad_cierra
    if not metrica_cierra:
        raise ValueError("la metrica biarmonica no cierra")
    return {
        "metrica_biarmonica_componentes": [
            list(componente) for componente in componentes
        ],
        "metrica_biarmonica_pares": [list(par) for par in pares],
        "metrica_biarmonica_distancias_cuadradas": [
            [valor.numerator, valor.denominator] for valor in distancias
        ],
        "metrica_biarmonica_resistencias": [
            [valor.numerator, valor.denominator] for valor in resistencias
        ],
        "metrica_biarmonica_cotas": list(cotas),
        "metrica_biarmonica_trazas": [
            [valor.numerator, valor.denominator] for valor in trazas
        ],
        "metrica_biarmonica_sumas": [
            [valor.numerator, valor.denominator] for valor in sumas
        ],
        "metrica_biarmonica_suma_total": [
            sum(distancias, Fraction(0)).numerator,
            sum(distancias, Fraction(0)).denominator,
        ],
        "metrica_biarmonica_cota_cierra": cota_cierra,
        "metrica_biarmonica_identidad_cierra": identidad_cierra,
        "metrica_biarmonica_cierra": metrica_cierra,
    }


def _amortiguamiento_capacitivo_red_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    matriz_m2: List[List[Fraction]] = [
        [
            sum(
                (
                    pseudo[fila][paso] * pseudo[paso][columna]
                    for paso in range(num_vertices)
                ),
                Fraction(0),
            )
            for columna in range(num_vertices)
        ]
        for fila in range(num_vertices)
    ]
    kirchhoff: List[Fraction] = []
    sumas: List[Fraction] = []
    amortiguamientos: List[Fraction] = []
    cotas: List[bool] = []
    isotropias: List[bool] = []
    for componente in componentes:
        tamano = len(componente)
        traza = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        traza_biarmonica = sum(
            (matriz_m2[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        indice = tamano * traza
        suma = tamano * traza_biarmonica
        amortiguamiento = Fraction(0) if suma == 0 else indice / suma
        izquierda = indice * indice
        derecha = tamano * (tamano - 1) * suma
        kirchhoff.append(indice)
        sumas.append(suma)
        amortiguamientos.append(amortiguamiento)
        cotas.append(izquierda <= derecha)
        isotropias.append(izquierda == derecha)
    cota_cierra = all(cotas)
    if not cota_cierra:
        raise ValueError("el amortiguamiento capacitivo no cierra")
    return {
        "amortiguamiento_componentes": [
            list(componente) for componente in componentes
        ],
        "amortiguamiento_kirchhoff": [
            [valor.numerator, valor.denominator] for valor in kirchhoff
        ],
        "amortiguamiento_sumas": [
            [valor.numerator, valor.denominator] for valor in sumas
        ],
        "amortiguamiento_amortiguamientos": [
            [valor.numerator, valor.denominator]
            for valor in amortiguamientos
        ],
        "amortiguamiento_cotas": list(cotas),
        "amortiguamiento_isotropias": list(isotropias),
        "amortiguamiento_cota_cierra": cota_cierra,
        "amortiguamiento_cierra": cota_cierra,
    }


def _contingencia_doble_woodbury_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    num_aristas = len(aristas_orden)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    matriz_x: List[List[Fraction]] = []
    for fila in range(num_aristas):
        valores: List[Fraction] = []
        for columna in range(num_aristas):
            total = Fraction(0)
            for i in range(num_vertices):
                if incidencia[i][fila] == 0:
                    continue
                for j in range(num_vertices):
                    if incidencia[j][columna] == 0:
                        continue
                    total += (
                        Fraction(incidencia[i][fila])
                        * pseudo[i][j]
                        * Fraction(incidencia[j][columna])
                    )
            valores.append(total)
        matriz_x.append(valores)
    divergencia = tuple(
        sum(
            (incidencia[vertice][columna] for columna in range(num_aristas)),
            0,
        )
        for vertice in range(num_vertices)
    )
    potencial = _matriz_por_vector(pseudo, divergencia)
    gradiente = tuple(
        sum(
            (
                incidencia[vertice][columna] * potencial[vertice]
                for vertice in range(num_vertices)
            ),
            0,
        )
        for columna in range(num_aristas)
    )
    energia_base = sum((Fraction(valor) ** 2 for valor in gradiente), Fraction(0))
    pares: List[Tuple[int, int]] = []
    determinantes: List[Fraction] = []
    desconectan: List[bool] = []
    sobrecostos: List[Optional[Fraction]] = []
    for primera in range(num_aristas):
        for segunda in range(primera + 1, num_aristas):
            determinante = (
                (1 - matriz_x[primera][primera])
                * (1 - matriz_x[segunda][segunda])
                - matriz_x[primera][segunda]
                * matriz_x[segunda][primera]
            )
            restantes = tuple(
                arista
                for indice, arista in enumerate(aristas_orden)
                if indice not in (primera, segunda)
            )
            componentes_reducidas = _componentes_del_nervio(
                restantes, num_vertices
            )
            desconecta = len(componentes_reducidas) > len(componentes)
            if (determinante == 0) != desconecta:
                raise ValueError("el criterio de corte doble no cierra")
            sobrecosto: Optional[Fraction] = None
            if not desconecta:
                incidencia_reducida = _matriz_incidencia_1(
                    restantes, num_vertices
                )
                laplaciano_reducido = _laplaciano_nodal(
                    incidencia_reducida, num_vertices
                )
                pseudo_reducida = _pseudoinversa_laplaciana(
                    laplaciano_reducido, componentes_reducidas
                )
                potencial_reducido = _matriz_por_vector(
                    pseudo_reducida, divergencia
                )
                gradiente_reducido = tuple(
                    sum(
                        (
                            incidencia_reducida[vertice][columna]
                            * potencial_reducido[vertice]
                            for vertice in range(num_vertices)
                        ),
                        0,
                    )
                    for columna in range(len(restantes))
                )
                energia_reducida = sum(
                    (Fraction(valor) ** 2 for valor in gradiente_reducido),
                    Fraction(0),
                )
                directo = energia_reducida - energia_base
                predicho = (
                    (1 - matriz_x[segunda][segunda])
                    * gradiente[primera] ** 2
                    + 2
                    * matriz_x[primera][segunda]
                    * gradiente[primera]
                    * gradiente[segunda]
                    + (1 - matriz_x[primera][primera])
                    * gradiente[segunda] ** 2
                ) / determinante
                if directo != predicho:
                    raise ValueError("el sobrecosto doble no cierra")
                sobrecosto = predicho
            pares.append((primera, segunda))
            determinantes.append(determinante)
            desconectan.append(desconecta)
            sobrecostos.append(sobrecosto)
    par_critico: Tuple[int, int] = (-1, -1)
    sobrecosto_critico = Fraction(0)
    for par, sobrecosto in zip(pares, sobrecostos):
        if sobrecosto is None:
            continue
        if par_critico == (-1, -1) or sobrecosto > sobrecosto_critico:
            par_critico = par
            sobrecosto_critico = sobrecosto
    return {
        "contingencia_doble_aristas": [
            list(arista) for arista in aristas_orden
        ],
        "contingencia_doble_pares": [list(par) for par in pares],
        "contingencia_doble_determinantes": [
            [valor.numerator, valor.denominator]
            for valor in determinantes
        ],
        "contingencia_doble_desconectan": list(desconectan),
        "contingencia_doble_sobrecostos": [
            None
            if valor is None
            else [valor.numerator, valor.denominator]
            for valor in sobrecostos
        ],
        "contingencia_doble_energia_base": [
            energia_base.numerator,
            energia_base.denominator,
        ],
        "contingencia_doble_par_critico": list(par_critico),
        "contingencia_doble_sobrecosto_critico": [
            sobrecosto_critico.numerator,
            sobrecosto_critico.denominator,
        ],
        "contingencia_doble_criterio_cierra": True,
        "contingencia_doble_sobrecosto_cierra": True,
        "contingencia_doble_cierra": True,
    }


def _curvatura_resistencia_devriendt_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    curvaturas: List[Tuple[Fraction, ...]] = []
    totales: List[Fraction] = []
    expuestos: List[Tuple[int, ...]] = []
    planos: List[Tuple[int, ...]] = []
    identidades: List[bool] = []
    positividades: List[bool] = []
    for componente in componentes:
        indices = tuple(componente)
        if len(indices) < 2:
            curvaturas.append(())
            totales.append(Fraction(0))
            expuestos.append(())
            planos.append(indices)
            identidades.append(True)
            positividades.append(False)
            continue
        matriz_r: List[List[Fraction]] = []
        for primero in indices:
            fila: List[Fraction] = []
            for segundo in indices:
                if primero == segundo:
                    fila.append(Fraction(0))
                else:
                    fila.append(
                        pseudo[primero][primero]
                        + pseudo[segundo][segundo]
                        - 2 * pseudo[primero][segundo]
                    )
            matriz_r.append(fila)
        inversa = _inversa_racional(matriz_r)
        kappa = tuple(
            sum(
                (
                    inversa[fila][columna]
                    for columna in range(len(indices))
                ),
                Fraction(0),
            )
            for fila in range(len(indices))
        )
        total = sum(kappa, Fraction(0))
        identidad = all(
            sum(
                (
                    matriz_r[fila][columna] * kappa[columna]
                    for columna in range(len(indices))
                ),
                Fraction(0),
            )
            == 1
            for fila in range(len(indices))
        )
        if not identidad:
            raise ValueError("la curvatura de resistencia no cierra")
        identidades.append(identidad)
        positividades.append(total > 0)
        curvaturas.append(kappa)
        totales.append(total)
        expuestos.append(
            tuple(
                vertice
                for vertice, valor in zip(indices, kappa)
                if valor > 0
            )
        )
        planos.append(
            tuple(
                vertice
                for vertice, valor in zip(indices, kappa)
                if valor == 0
            )
        )
    return {
        "curvatura_resistencia_componentes": [
            list(componente) for componente in componentes
        ],
        "curvatura_resistencia_valores": [
            [[valor.numerator, valor.denominator] for valor in kappa]
            for kappa in curvaturas
        ],
        "curvatura_resistencia_totales": [
            [valor.numerator, valor.denominator] for valor in totales
        ],
        "curvatura_resistencia_expuestos": [
            list(nodos) for nodos in expuestos
        ],
        "curvatura_resistencia_planos": [list(nodos) for nodos in planos],
        "curvatura_resistencia_identidades": list(identidades),
        "curvatura_resistencia_positividades": list(positividades),
        "curvatura_resistencia_identidad_cierra": all(identidades),
        "curvatura_resistencia_cierra": True,
    }


def _momentos_espectrales_superiores_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    pseudo_2: List[List[Fraction]] = [
        [
            sum(
                (
                    pseudo[fila][paso] * pseudo[paso][columna]
                    for paso in range(num_vertices)
                ),
                Fraction(0),
            )
            for columna in range(num_vertices)
        ]
        for fila in range(num_vertices)
    ]
    pseudo_3: List[List[Fraction]] = [
        [
            sum(
                (
                    pseudo_2[fila][paso] * pseudo[paso][columna]
                    for paso in range(num_vertices)
                ),
                Fraction(0),
            )
            for columna in range(num_vertices)
        ]
        for fila in range(num_vertices)
    ]
    trazas_1: List[Fraction] = []
    trazas_2: List[Fraction] = []
    trazas_3: List[Fraction] = []
    dispersiones: List[Fraction] = []
    cotas: List[bool] = []
    isotropias: List[bool] = []
    for componente in componentes:
        t1 = sum((pseudo[v][v] for v in componente), Fraction(0))
        t2 = sum((pseudo_2[v][v] for v in componente), Fraction(0))
        t3 = sum((pseudo_3[v][v] for v in componente), Fraction(0))
        izquierda = t2 * t2
        derecha = t1 * t3
        if izquierda > derecha:
            raise ValueError("la desigualdad de momentos no cierra")
        dispersion = Fraction(0) if t2 == 0 else derecha / izquierda
        trazas_1.append(t1)
        trazas_2.append(t2)
        trazas_3.append(t3)
        dispersiones.append(dispersion)
        cotas.append(izquierda <= derecha)
        isotropias.append(izquierda == derecha)
    return {
        "momentos_espectrales_componentes": [
            list(componente) for componente in componentes
        ],
        "momentos_espectrales_trazas_1": [
            [valor.numerator, valor.denominator] for valor in trazas_1
        ],
        "momentos_espectrales_trazas_2": [
            [valor.numerator, valor.denominator] for valor in trazas_2
        ],
        "momentos_espectrales_trazas_3": [
            [valor.numerator, valor.denominator] for valor in trazas_3
        ],
        "momentos_espectrales_dispersiones": [
            [valor.numerator, valor.denominator]
            for valor in dispersiones
        ],
        "momentos_espectrales_cotas": list(cotas),
        "momentos_espectrales_isotropias": list(isotropias),
        "momentos_espectrales_cota_cierra": all(cotas),
        "momentos_espectrales_cierra": all(cotas),
    }


def _pseudo_de_la_red(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Tuple[
    Tuple[Tuple[int, int], ...],
    Tuple[Tuple[int, ...], ...],
    List[int],
    List[List[Fraction]],
]:
    _, _, aristas_orden, grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    return aristas_orden, componentes, grados, pseudo


def _resistencia_efectiva(
    pseudo: Sequence[Sequence[Fraction]], primero: int, segundo: int
) -> Fraction:
    return (
        pseudo[primero][primero]
        + pseudo[segundo][segundo]
        - 2 * pseudo[primero][segundo]
    )


def _cuadrado_de_la_pseudo(
    pseudo: Sequence[Sequence[Fraction]],
) -> List[List[Fraction]]:
    num_vertices = len(pseudo)
    return [
        [
            sum(
                (
                    pseudo[fila][paso] * pseudo[paso][columna]
                    for paso in range(num_vertices)
                ),
                Fraction(0),
            )
            for columna in range(num_vertices)
        ]
        for fila in range(num_vertices)
    ]


def _distancia_biarmonica_cuadrada(
    cuadrado: Sequence[Sequence[Fraction]], primero: int, segundo: int
) -> Fraction:
    return (
        cuadrado[primero][primero]
        + cuadrado[segundo][segundo]
        - 2 * cuadrado[primero][segundo]
    )


def _impacto_medio(
    pseudo: Sequence[Sequence[Fraction]],
    grados: Sequence[int],
    componente: Sequence[int],
    origen: int,
    destino: int,
) -> Fraction:
    numero_aristas = sum(grados[vertice] for vertice in componente) // 2
    total = (
        2
        * numero_aristas
        * (pseudo[destino][destino] - pseudo[origen][destino])
    )
    for paso in componente:
        total += grados[paso] * (
            pseudo[origen][paso] - pseudo[destino][paso]
        )
    return total


def _kemeny_de_componente(
    pseudo: Sequence[Sequence[Fraction]],
    grados: Sequence[int],
    componente: Sequence[int],
) -> Tuple[Fraction, bool]:
    numero_aristas = sum(grados[vertice] for vertice in componente) // 2
    if numero_aristas == 0:
        return Fraction(0), True
    valores: List[Fraction] = []
    for origen in componente:
        total = Fraction(0)
        for destino in componente:
            if destino == origen:
                continue
            total += Fraction(grados[destino], 2 * numero_aristas) * (
                _impacto_medio(
                    pseudo, grados, componente, origen, destino
                )
            )
        valores.append(total)
    return valores[0], len(set(valores)) == 1


def _kirchhoff_de_componente(
    pseudo: Sequence[Sequence[Fraction]], componente: Sequence[int]
) -> Fraction:
    return len(componente) * sum(
        (pseudo[vertice][vertice] for vertice in componente), Fraction(0)
    )


def _kirchhoff_total_de_aristas(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Fraction:
    _, componentes, _, pseudo = _pseudo_de_la_red(aristas, num_vertices)
    return sum(
        (
            _kirchhoff_de_componente(pseudo, componente)
            for componente in componentes
        ),
        Fraction(0),
    )


def _kemeny_de_la_componente(
    aristas: Sequence[Tuple[int, int]], num_vertices: int, vertice: int
) -> Fraction:
    _, componentes, grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    for componente in componentes:
        if vertice in componente:
            return _kemeny_de_componente(pseudo, grados, componente)[0]
    return Fraction(0)


def _metrica_resistencia_foster_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    resistencias = tuple(
        _resistencia_efectiva(pseudo, primero, segundo)
        for primero, segundo in aristas_orden
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    foster = [Fraction(0)] * len(componentes)
    for indice, (primero, _segundo) in enumerate(aristas_orden):
        foster[componente_de[primero]] += resistencias[indice]
    objetivos = [Fraction(len(componente) - 1) for componente in componentes]
    traza_x = sum(resistencias, Fraction(0))
    traza_objetivo = Fraction(num_vertices - len(componentes))
    adyacencia: List[set] = [set() for _ in range(num_vertices)]
    for primero, segundo in aristas_orden:
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
    separaciones: List[Tuple[int, int, int]] = []
    defectos: List[Fraction] = []
    estrictas: List[bool] = []
    separa_cierra = True
    for componente in componentes:
        if len(componente) < 3:
            continue
        for vertice in componente:
            grupo: Dict[int, int] = {}
            sello = 0
            for inicio in componente:
                if inicio == vertice or inicio in grupo:
                    continue
                pila = [inicio]
                grupo[inicio] = sello
                while pila:
                    nodo = pila.pop()
                    for vecino in sorted(adyacencia[nodo]):
                        if vecino == vertice or vecino in grupo:
                            continue
                        grupo[vecino] = sello
                        pila.append(vecino)
                sello += 1
            resto = [otro for otro in componente if otro != vertice]
            for posicion, primero in enumerate(resto):
                for segundo in resto[posicion + 1 :]:
                    defecto = (
                        _resistencia_efectiva(pseudo, primero, vertice)
                        + _resistencia_efectiva(pseudo, vertice, segundo)
                        - _resistencia_efectiva(pseudo, primero, segundo)
                    )
                    separa = grupo[primero] != grupo[segundo]
                    separaciones.append((vertice, primero, segundo))
                    defectos.append(defecto)
                    estrictas.append(separa)
                    if defecto < 0 or (defecto == 0) != separa:
                        separa_cierra = False
    foster_cierra = all(
        suma == objetivo for suma, objetivo in zip(foster, objetivos)
    ) and traza_x == traza_objetivo
    metrica_cierra = foster_cierra and separa_cierra
    if not metrica_cierra:
        raise ValueError("la metrica de resistencia de Foster no cierra")
    return {
        "metrica_resistencia_componentes": [
            list(componente) for componente in componentes
        ],
        "metrica_resistencia_aristas": [
            list(arista) for arista in aristas_orden
        ],
        "metrica_resistencia_valores": [
            [valor.numerator, valor.denominator] for valor in resistencias
        ],
        "foster_componentes": [
            [valor.numerator, valor.denominator] for valor in foster
        ],
        "foster_objetivos": [
            [valor.numerator, valor.denominator] for valor in objetivos
        ],
        "foster_traza": [traza_x.numerator, traza_x.denominator],
        "foster_objetivo": [
            traza_objetivo.numerator,
            traza_objetivo.denominator,
        ],
        "foster_separaciones": [
            list(separacion) for separacion in separaciones
        ],
        "foster_defectos": [
            [valor.numerator, valor.denominator] for valor in defectos
        ],
        "foster_separaciones_estrictas": list(estrictas),
        "foster_separa_cierra": separa_cierra,
        "foster_cierra": foster_cierra,
        "metrica_resistencia_cierra": metrica_cierra,
    }


def _tiempos_impacto_kemeny_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    adyacencia: List[set] = [set() for _ in range(num_vertices)]
    for primero, segundo in aristas_orden:
        adyacencia[primero].add(segundo)
        adyacencia[segundo].add(primero)
    pares: List[Tuple[int, int]] = []
    directos: List[Fraction] = []
    inversos: List[Fraction] = []
    conmutaciones: List[Fraction] = []
    resistencias: List[Fraction] = []
    kirchhoff: List[Fraction] = []
    kemeny: List[Fraction] = []
    recurrencia_cierra = True
    conmutacion_cierra = True
    kemeny_cierra = True
    tiempos_cierran = True
    for componente in componentes:
        numero_aristas = sum(grados[vertice] for vertice in componente) // 2
        for origen in componente:
            if grados[origen] == 0:
                continue
            for destino in componente:
                if destino == origen:
                    continue
                izquierda = (
                    sum(
                        (
                            _impacto_medio(
                                pseudo,
                                grados,
                                componente,
                                vecino,
                                destino,
                            )
                            for vecino in adyacencia[origen]
                        ),
                        Fraction(0),
                    )
                    / grados[origen]
                )
                derecha = (
                    _impacto_medio(
                        pseudo, grados, componente, origen, destino
                    )
                    - 1
                )
                if izquierda != derecha:
                    recurrencia_cierra = False
                if derecha < 0 or izquierda < 0:
                    tiempos_cierran = False
        for posicion, primero in enumerate(componente):
            for segundo in componente[posicion + 1 :]:
                directo = _impacto_medio(
                    pseudo, grados, componente, primero, segundo
                )
                inverso = _impacto_medio(
                    pseudo, grados, componente, segundo, primero
                )
                resistencia = _resistencia_efectiva(
                    pseudo, primero, segundo
                )
                pares.append((primero, segundo))
                directos.append(directo)
                inversos.append(inverso)
                conmutaciones.append(directo + inverso)
                resistencias.append(resistencia)
                if directo + inverso != 2 * numero_aristas * resistencia:
                    conmutacion_cierra = False
        valor, constante = _kemeny_de_componente(
            pseudo, grados, componente
        )
        kemeny.append(valor)
        if not constante:
            kemeny_cierra = False
        kirchhoff.append(_kirchhoff_de_componente(pseudo, componente))
    total = sum(kirchhoff, Fraction(0))
    if not (
        recurrencia_cierra
        and conmutacion_cierra
        and kemeny_cierra
        and tiempos_cierran
    ):
        raise ValueError("los tiempos de impacto no cierran")
    return {
        "kemeny_componentes": [
            list(componente) for componente in componentes
        ],
        "kemeny_pares": [list(par) for par in pares],
        "kemeny_tiempos_directos": [
            [valor.numerator, valor.denominator] for valor in directos
        ],
        "kemeny_tiempos_inversos": [
            [valor.numerator, valor.denominator] for valor in inversos
        ],
        "kemeny_conmutaciones": [
            [valor.numerator, valor.denominator]
            for valor in conmutaciones
        ],
        "kemeny_resistencias": [
            [valor.numerator, valor.denominator] for valor in resistencias
        ],
        "kemeny_kirchhoff_componentes": [
            [valor.numerator, valor.denominator] for valor in kirchhoff
        ],
        "kemeny_kirchhoff": [total.numerator, total.denominator],
        "kemeny_valores": [
            [valor.numerator, valor.denominator] for valor in kemeny
        ],
        "kemeny_recurrencia_cierra": recurrencia_cierra,
        "kemeny_conmutacion_cierra": conmutacion_cierra,
        "kemeny_cierra": kemeny_cierra,
        "tiempos_impacto_cierra": tiempos_cierran,
    }


def _sensibilidad_kirchhoff_braess_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    cuadrado = _cuadrado_de_la_pseudo(pseudo)
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    base = sum(
        (
            _kirchhoff_de_componente(pseudo, componente)
            for componente in componentes
        ),
        Fraction(0),
    )
    retiros: List[Tuple[int, int]] = []
    sensibilidad_retiro: List[Fraction] = []
    directo_retiro: List[Fraction] = []
    retiro_cierra = True
    for indice, (primero, segundo) in enumerate(aristas_orden):
        resistencia = _resistencia_efectiva(pseudo, primero, segundo)
        if resistencia == 1:
            continue
        componente = componentes[componente_de[primero]]
        sensibilidad = (
            len(componente)
            * _distancia_biarmonica_cuadrada(cuadrado, primero, segundo)
            / (1 - resistencia)
        )
        resto = tuple(
            arista
            for posicion, arista in enumerate(aristas_orden)
            if posicion != indice
        )
        directo = _kirchhoff_total_de_aristas(resto, num_vertices) - base
        retiros.append((primero, segundo))
        sensibilidad_retiro.append(sensibilidad)
        directo_retiro.append(directo)
        if sensibilidad != directo or sensibilidad <= 0:
            retiro_cierra = False
    presentes = set(aristas_orden)
    anadidos: List[Tuple[int, int]] = []
    sensibilidad_anadido: List[Fraction] = []
    directo_anadido: List[Fraction] = []
    anadido_cierra = True
    for componente in componentes:
        for posicion, primero in enumerate(componente):
            for segundo in componente[posicion + 1 :]:
                if (primero, segundo) in presentes:
                    continue
                resistencia = _resistencia_efectiva(
                    pseudo, primero, segundo
                )
                sensibilidad = (
                    -len(componente)
                    * _distancia_biarmonica_cuadrada(
                        cuadrado, primero, segundo
                    )
                    / (1 + resistencia)
                )
                directo = (
                    _kirchhoff_total_de_aristas(
                        aristas_orden + ((primero, segundo),),
                        num_vertices,
                    )
                    - base
                )
                anadidos.append((primero, segundo))
                sensibilidad_anadido.append(sensibilidad)
                directo_anadido.append(directo)
                if sensibilidad != directo or sensibilidad >= 0:
                    anadido_cierra = False
    braess: List[Tuple[int, int]] = []
    testigo: Tuple[int, int] = (-1, -1)
    mejor_delta: Optional[Fraction] = None
    kemeny_antes = Fraction(0)
    kemeny_despues = Fraction(0)
    for primero, segundo in anadidos:
        antes = _kemeny_de_la_componente(
            aristas_orden, num_vertices, primero
        )
        despues = _kemeny_de_la_componente(
            aristas_orden + ((primero, segundo),), num_vertices, primero
        )
        delta = despues - antes
        if delta <= 0:
            continue
        braess.append((primero, segundo))
        if (
            mejor_delta is None
            or delta > mejor_delta
            or (
                delta == mejor_delta
                and (primero, segundo) < testigo
            )
        ):
            mejor_delta = delta
            testigo = (primero, segundo)
            kemeny_antes = antes
            kemeny_despues = despues
    if testigo != (-1, -1):
        posicion = anadidos.index(testigo)
        kf_antes = base
        kf_despues = base + directo_anadido[posicion]
        delta_kf = directo_anadido[posicion]
        delta_kemeny = kemeny_despues - kemeny_antes
    else:
        kf_antes = base
        kf_despues = base
        delta_kf = Fraction(0)
        delta_kemeny = Fraction(0)
    braess_cierra = (testigo != (-1, -1)) == bool(braess)
    if braess_cierra and testigo != (-1, -1):
        braess_cierra = delta_kf < 0 and delta_kemeny > 0
    sensibilidad_cierra = (
        retiro_cierra and anadido_cierra and braess_cierra
    )
    if not sensibilidad_cierra:
        raise ValueError("la sensibilidad de Kirchhoff no cierra")
    return {
        "kirchhoff_retiros": [list(arista) for arista in retiros],
        "kirchhoff_retiro_sensibilidades": [
            [valor.numerator, valor.denominator]
            for valor in sensibilidad_retiro
        ],
        "kirchhoff_retiro_directos": [
            [valor.numerator, valor.denominator]
            for valor in directo_retiro
        ],
        "kirchhoff_retiro_cierra": retiro_cierra,
        "kirchhoff_anadidos": [list(arista) for arista in anadidos],
        "kirchhoff_anadido_sensibilidades": [
            [valor.numerator, valor.denominator]
            for valor in sensibilidad_anadido
        ],
        "kirchhoff_anadido_directos": [
            [valor.numerator, valor.denominator]
            for valor in directo_anadido
        ],
        "kirchhoff_anadido_cierra": anadido_cierra,
        "braess_pares": [list(par) for par in braess],
        "braess_testigo": list(testigo),
        "braess_kf_antes": [kf_antes.numerator, kf_antes.denominator],
        "braess_kf_despues": [
            kf_despues.numerator,
            kf_despues.denominator,
        ],
        "braess_kemeny_antes": [
            kemeny_antes.numerator,
            kemeny_antes.denominator,
        ],
        "braess_kemeny_despues": [
            kemeny_despues.numerator,
            kemeny_despues.denominator,
        ],
        "braess_delta_kf": [delta_kf.numerator, delta_kf.denominator],
        "braess_delta_kemeny": [
            delta_kemeny.numerator,
            delta_kemeny.denominator,
        ],
        "braess_cierra": braess_cierra,
        "sensibilidad_kirchhoff_cierra": sensibilidad_cierra,
    }


def _corriente_unitaria(
    pseudo: Sequence[Sequence[Fraction]],
    primero: int,
    segundo: int,
    origen: int,
    destino: int,
) -> Fraction:
    return (
        pseudo[primero][origen]
        - pseudo[primero][destino]
        - pseudo[segundo][origen]
        + pseudo[segundo][destino]
    )


def _atribucion_energia_kirchhoff_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    cuadrado = _cuadrado_de_la_pseudo(pseudo)
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    trazas = [
        sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        for componente in componentes
    ]
    biarmonicas: List[Fraction] = []
    energias: List[Fraction] = []
    corrientes: List[Fraction] = []
    corriente_cierra = True
    energia_cierra = True
    for primero, segundo in aristas_orden:
        componente = componentes[componente_de[primero]]
        distancia = _distancia_biarmonica_cuadrada(
            cuadrado, primero, segundo
        )
        energia = Fraction(len(componente)) * distancia
        corriente = Fraction(0)
        for inicio, final in _itertools.combinations(componente, 2):
            intensidad = _corriente_unitaria(
                pseudo, primero, segundo, inicio, final
            )
            corriente += intensidad * intensidad
        if corriente != energia:
            corriente_cierra = False
        if distancia < 0:
            energia_cierra = False
        biarmonicas.append(distancia)
        energias.append(energia)
        corrientes.append(corriente)
    kirchhoff = [Fraction(0)] * len(componentes)
    objetivos = [Fraction(0)] * len(componentes)
    sumas = [Fraction(0)] * len(componentes)
    atribuciones: List[Fraction] = []
    for indice, (primero, _segundo) in enumerate(aristas_orden):
        componente = componente_de[primero]
        kirchhoff[componente] += energias[indice]
        traza = trazas[componente]
        if traza > 0:
            atribucion = biarmonicas[indice] / traza
        else:
            atribucion = Fraction(0)
        atribuciones.append(atribucion)
        sumas[componente] += atribucion
    for indice, componente in enumerate(componentes):
        suma_biarmonica = sum(
            (
                biarmonicas[posicion]
                for posicion, (primero, _segundo) in enumerate(aristas_orden)
                if componente_de[primero] == indice
            ),
            Fraction(0),
        )
        objetivos[indice] = Fraction(len(componente)) * trazas[indice]
        if suma_biarmonica != trazas[indice]:
            energia_cierra = False
        if kirchhoff[indice] != objetivos[indice]:
            energia_cierra = False
        cantidad = sum(
            1
            for posicion, (primero, _segundo) in enumerate(aristas_orden)
            if componente_de[primero] == indice
        )
        if cantidad and sumas[indice] != 1:
            energia_cierra = False
        if not cantidad and sumas[indice] != 0:
            energia_cierra = False
    atribucion_cierra = corriente_cierra and energia_cierra
    if not atribucion_cierra:
        raise ValueError("la atribucion de energia de Kirchhoff no cierra")
    return {
        "atribucion_componentes": [
            list(componente) for componente in componentes
        ],
        "atribucion_aristas": [list(arista) for arista in aristas_orden],
        "atribucion_energias": [
            [valor.numerator, valor.denominator] for valor in energias
        ],
        "atribucion_corrientes": [
            [valor.numerator, valor.denominator] for valor in corrientes
        ],
        "atribucion_atribuciones": [
            [valor.numerator, valor.denominator] for valor in atribuciones
        ],
        "atribucion_sumas": [
            [valor.numerator, valor.denominator] for valor in sumas
        ],
        "atribucion_kirchhoff": [
            [valor.numerator, valor.denominator] for valor in kirchhoff
        ],
        "atribucion_objetivos": [
            [valor.numerator, valor.denominator] for valor in objetivos
        ],
        "atribucion_trazas": [
            [valor.numerator, valor.denominator] for valor in trazas
        ],
        "atribucion_corriente_cierra": corriente_cierra,
        "atribucion_energia_cierra": energia_cierra,
        "atribucion_cierra": atribucion_cierra,
    }


def _kkt_de_terminales(
    pseudo: Sequence[Sequence[Fraction]],
    primera: Sequence[int],
    segunda: Sequence[int],
) -> Fraction:
    conjunto = tuple(sorted(set(primera) | set(segunda)))
    izquierda = set(primera)
    derecha = set(segunda)
    tamano = len(conjunto)
    dimension = tamano + 2
    matriz = [[Fraction(0)] * dimension for _ in range(dimension)]
    for fila, primero in enumerate(conjunto):
        for columna, segundo in enumerate(conjunto):
            if fila != columna:
                matriz[fila][columna] = (
                    -_resistencia_efectiva(pseudo, primero, segundo) / 2
                )
        if primero in izquierda:
            matriz[fila][tamano] = Fraction(-1)
        if primero in derecha:
            matriz[fila][tamano + 1] = Fraction(-1)
    for fila, primero in enumerate(conjunto):
        matriz[tamano][fila] = (
            Fraction(1) if primero in izquierda else Fraction(0)
        )
        matriz[tamano + 1][fila] = (
            Fraction(1) if primero in derecha else Fraction(0)
        )
    terminos = [Fraction(0)] * tamano + [Fraction(1), Fraction(-1)]
    solucion = _resolver_exacto(matriz, terminos)
    if solucion is None:
        raise ValueError("el sistema KKT multi-terminal es singular")
    cargas = solucion[:tamano]
    izquierda_carga = sum(
        (
            cargas[fila]
            for fila, primero in enumerate(conjunto)
            if primero in izquierda
        ),
        Fraction(0),
    )
    derecha_carga = sum(
        (
            cargas[fila]
            for fila, primero in enumerate(conjunto)
            if primero in derecha
        ),
        Fraction(0),
    )
    if izquierda_carga != 1 or derecha_carga != -1:
        raise ValueError("la solucion KKT no satisface las cargas")
    return solucion[tamano] - solucion[tamano + 1]


def _impedancia_multiterminal_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    _aristas, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    terminales: List[Tuple[Tuple[int, ...], Tuple[int, ...]]] = []
    resistencias: List[Fraction] = []
    conductancias: List[Fraction] = []
    pares: List[Tuple[int, int]] = []
    directos: List[Fraction] = []
    singleton_cierra = True
    conductancia_cierra = True
    impedancia_cierra = True
    for componente in componentes:
        elementos = list(componente)
        for tamano in range(1, len(elementos)):
            for primera in _itertools.combinations(elementos, tamano):
                grupo = set(primera)
                resto = [
                    vertice for vertice in elementos if vertice not in grupo
                ]
                for segundo_tamano in range(1, len(resto) + 1):
                    for segunda in _itertools.combinations(
                        resto, segundo_tamano
                    ):
                        if min(primera) > min(segunda):
                            continue
                        valor = _kkt_de_terminales(
                            pseudo, primera, segunda
                        )
                        terminales.append(
                            (tuple(primera), tuple(segunda))
                        )
                        resistencias.append(valor)
                        if valor <= 0:
                            impedancia_cierra = False
                        if valor > 0:
                            conductancias.append(Fraction(1) / valor)
                        else:
                            conductancias.append(Fraction(0))
                            conductancia_cierra = False
                        if len(primera) == 1 and len(segunda) == 1:
                            directo = _resistencia_efectiva(
                                pseudo, primera[0], segunda[0]
                            )
                            pares.append((primera[0], segunda[0]))
                            directos.append(directo)
                            if valor != directo:
                                singleton_cierra = False
    comparaciones = 0
    rayleigh_cierra = True
    for indice, (primera, segunda) in enumerate(terminales):
        for otro, (primera_otra, segunda_otra) in enumerate(terminales):
            if not set(primera) <= set(primera_otra):
                continue
            if not set(segunda) <= set(segunda_otra):
                continue
            comparaciones += 1
            if resistencias[otro] > resistencias[indice]:
                rayleigh_cierra = False
    if not (
        singleton_cierra
        and conductancia_cierra
        and rayleigh_cierra
        and impedancia_cierra
    ):
        raise ValueError("la impedancia multi-terminal no cierra")
    return {
        "impedancia_componentes": [
            list(componente) for componente in componentes
        ],
        "impedancia_terminales": [
            [list(primera), list(segunda)]
            for primera, segunda in terminales
        ],
        "impedancia_resistencias": [
            [valor.numerator, valor.denominator]
            for valor in resistencias
        ],
        "impedancia_conductancias": [
            [valor.numerator, valor.denominator]
            for valor in conductancias
        ],
        "impedancia_pares": [list(par) for par in pares],
        "impedancia_directos": [
            [valor.numerator, valor.denominator] for valor in directos
        ],
        "impedancia_comparaciones": comparaciones,
        "impedancia_singleton_cierra": singleton_cierra,
        "impedancia_conductancia_cierra": conductancia_cierra,
        "impedancia_rayleigh_cierra": rayleigh_cierra,
        "impedancia_cierra": impedancia_cierra,
    }


def _cheeger_resistivo_corte_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    valores: List[Fraction] = []
    conjuntos: List[Tuple[int, ...]] = []
    componentes_de_corte: List[int] = []
    fronteras: List[int] = []
    resistencias: List[Fraction] = []
    inferiores: List[Fraction] = []
    superiores: List[Fraction] = []
    sandwich: List[bool] = []
    equipotenciales: List[bool] = []
    sandwich_cierra = True
    equipotencia_cierra = True
    cheeger_cierra = True
    for indice, componente in enumerate(componentes):
        elementos = list(componente)
        tamano_componente = len(elementos)
        if tamano_componente < 2:
            valores.append(Fraction(0))
            continue
        mejor: Optional[Fraction] = None
        for tamano in range(1, tamano_componente // 2 + 1):
            for primera in _itertools.combinations(elementos, tamano):
                grupo = set(primera)
                resto = tuple(
                    vertice for vertice in elementos if vertice not in grupo
                )
                frontera = tuple(
                    arista
                    for arista in aristas_orden
                    if arista[0] in componente
                    and (arista[0] in grupo) != (arista[1] in grupo)
                )
                cantidad = len(frontera)
                if cantidad == 0:
                    cheeger_cierra = False
                    continue
                cociente = Fraction(cantidad, tamano)
                if mejor is None or cociente < mejor:
                    mejor = cociente
                valor = _kkt_de_terminales(pseudo, primera, resto)
                inferior = Fraction(1, cantidad)
                superior = sum(
                    (
                        _resistencia_efectiva(
                            pseudo, izquierda, derecha
                        )
                        for izquierda in primera
                        for derecha in resto
                    ),
                    Fraction(0),
                ) / (tamano * len(resto))
                conjunto = tuple(sorted(set(primera) | set(resto)))
                posicion = {
                    vertice: orden
                    for orden, vertice in enumerate(conjunto)
                }
                cargas = _cargas_de_terminales(
                    pseudo, primera, resto
                )
                voltajes = {
                    vertice: sum(
                        (
                            pseudo[vertice][otro] * cargas[posicion[otro]]
                            for otro in conjunto
                        ),
                        Fraction(0),
                    )
                    for vertice in componente
                }
                internas = tuple(
                    arista
                    for arista in aristas_orden
                    if arista[0] in componente
                    and (arista[0] in grupo) == (arista[1] in grupo)
                )
                caidas = tuple(
                    abs(voltajes[primero_arista] - voltajes[segundo_arista])
                    for primero_arista, segundo_arista in frontera
                )
                equipotencial = all(
                    voltajes[primero_arista] == voltajes[segundo_arista]
                    for primero_arista, segundo_arista in internas
                ) and all(caida == inferior for caida in caidas)
                valido = inferior <= valor <= superior
                if not valido:
                    sandwich_cierra = False
                if valor != inferior:
                    sandwich_cierra = False
                if equipotencial != (valor == inferior):
                    equipotencia_cierra = False
                if not equipotencial:
                    equipotencia_cierra = False
                conjuntos.append(tuple(primera))
                componentes_de_corte.append(indice)
                fronteras.append(cantidad)
                resistencias.append(valor)
                inferiores.append(inferior)
                superiores.append(superior)
                sandwich.append(valido)
                equipotenciales.append(equipotencial)
        if mejor is None:
            cheeger_cierra = False
        else:
            valores.append(mejor)
    if not (cheeger_cierra and sandwich_cierra and equipotencia_cierra):
        raise ValueError("el corte resistivo de Cheeger no cierra")
    return {
        "cheeger_componentes": [
            list(componente) for componente in componentes
        ],
        "cheeger_valores": [
            [valor.numerator, valor.denominator] for valor in valores
        ],
        "cheeger_conjuntos": [
            list(conjunto) for conjunto in conjuntos
        ],
        "cheeger_componentes_de_corte": componentes_de_corte,
        "cheeger_fronteras": fronteras,
        "cheeger_resistencias": [
            [valor.numerator, valor.denominator]
            for valor in resistencias
        ],
        "cheeger_inferiores": [
            [valor.numerator, valor.denominator]
            for valor in inferiores
        ],
        "cheeger_superiores": [
            [valor.numerator, valor.denominator]
            for valor in superiores
        ],
        "cheeger_sandwich": sandwich,
        "cheeger_equipotenciales": equipotenciales,
        "cheeger_cierra": cheeger_cierra,
        "cheeger_sandwich_cierra": sandwich_cierra,
        "cheeger_equipotencia_cierra": equipotencia_cierra,
    }


def _cheeger_exhaustivo_dict(
    aristas: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> Tuple[Fraction, int]:
    local = {vertice: indice for indice, vertice in enumerate(componente)}
    tamano = len(componente)
    if tamano < 2:
        return Fraction(0), 0
    grados = [0] * tamano
    adyacencia = [0] * tamano
    for primero, segundo in aristas:
        if primero not in local or segundo not in local:
            continue
        izquierda = local[primero]
        derecha = local[segundo]
        grados[izquierda] += 1
        grados[derecha] += 1
        adyacencia[izquierda] |= 1 << derecha
        adyacencia[derecha] |= 1 << izquierda
    mitad = tamano // 2
    mejor_numero: Optional[int] = None
    mejor_denominador = 1
    mejor_mascara = 0
    mascara = 0
    cantidad = 0
    frontera = 0
    anterior = 0
    for paso in range(1 << tamano):
        if paso:
            gris = paso ^ (paso >> 1)
            cambio = gris ^ anterior
            bit = cambio.bit_length() - 1
            if gris & cambio:
                frontera += grados[bit] - 2 * bin(
                    adyacencia[bit] & mascara
                ).count("1")
                cantidad += 1
                mascara |= 1 << bit
            else:
                mascara ^= 1 << bit
                cantidad -= 1
                frontera -= grados[bit] - 2 * bin(
                    adyacencia[bit] & mascara
                ).count("1")
            anterior = gris
        if 0 < cantidad <= mitad and frontera > 0:
            if mejor_numero is None or (
                frontera * mejor_denominador < mejor_numero * cantidad
            ):
                mejor_numero = frontera
                mejor_denominador = cantidad
                mejor_mascara = mascara
    if mejor_numero is None:
        return Fraction(0), 0
    return Fraction(mejor_numero, mejor_denominador), mejor_mascara


def _reducido_del_laplaciano_dict(
    laplaciano: Sequence[Sequence[int]],
) -> Tuple[int, ...]:
    descendente = _polinomio_caracteristico(laplaciano)
    if descendente[-1] != 0:
        raise ValueError("el laplaciano de la componente no es singular")
    return tuple(int(valor) for valor in reversed(descendente[:-1]))


def _participacion_biarmonica_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    cuadrado = _cuadrado_de_la_pseudo(pseudo)
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    trazas = [
        sum((pseudo[vertice][vertice] for vertice in componente), Fraction(0))
        for componente in componentes
    ]
    participaciones: List[Fraction] = []
    foster: List[Fraction] = []
    aristas_publicadas: List[Tuple[int, int]] = []
    sumas: List[Fraction] = []
    sumas_foster: List[Fraction] = []
    numeros: List[Fraction] = []
    concentraciones: List[Fraction] = []
    variaciones: List[Fraction] = []
    chi_cuadrados: List[Fraction] = []
    participacion_cierra = True
    foster_cierra = True
    variacion_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        traza = trazas[indice]
        locales = por_componente[indice]
        etas: List[Fraction] = []
        phis: List[Fraction] = []
        for primero, segundo in locales:
            distancia = _distancia_biarmonica_cuadrada(
                cuadrado, primero, segundo
            )
            participacion = (
                distancia / traza if traza != 0 else Fraction(0)
            )
            resistencia = _resistencia_efectiva(pseudo, primero, segundo)
            phi = (
                resistencia / Fraction(tamano - 1)
                if tamano > 1
                else Fraction(0)
            )
            etas.append(participacion)
            phis.append(phi)
            aristas_publicadas.append((primero, segundo))
            participaciones.append(participacion)
            foster.append(phi)
        suma = sum(etas, Fraction(0))
        suma_phi = sum(phis, Fraction(0))
        sumas.append(suma)
        sumas_foster.append(suma_phi)
        if locales:
            if suma != 1:
                participacion_cierra = False
            if suma_phi != 1:
                foster_cierra = False
        cuadrado_suma = sum((valor * valor for valor in etas), Fraction(0))
        numeros.append(
            Fraction(1) / cuadrado_suma if cuadrado_suma != 0 else Fraction(0)
        )
        if etas and min(etas) != 0:
            concentraciones.append(max(etas) / min(etas))
        else:
            concentraciones.append(Fraction(0))
        variacion = sum(
            (abs(a - b) for a, b in zip(etas, phis)), Fraction(0)
        ) / 2
        chi_cuadrado = sum(
            (
                (a - b) * (a - b) / b
                for a, b in zip(etas, phis)
                if b != 0
            ),
            Fraction(0),
        )
        variaciones.append(variacion)
        chi_cuadrados.append(chi_cuadrado)
        if variacion < 0 or chi_cuadrado < 0:
            variacion_cierra = False
    if not (
        participacion_cierra and foster_cierra and variacion_cierra
    ):
        raise ValueError("la participacion biarmonica no cierra")
    return {
        "participacion_componentes": [
            list(componente) for componente in componentes
        ],
        "participacion_aristas": [
            list(arista) for arista in aristas_publicadas
        ],
        "participacion_valores": [
            [valor.numerator, valor.denominator]
            for valor in participaciones
        ],
        "participacion_foster": [
            [valor.numerator, valor.denominator] for valor in foster
        ],
        "participacion_sumas": [
            [valor.numerator, valor.denominator] for valor in sumas
        ],
        "participacion_sumas_foster": [
            [valor.numerator, valor.denominator] for valor in sumas_foster
        ],
        "participacion_numeros_efectivos": [
            [valor.numerator, valor.denominator] for valor in numeros
        ],
        "participacion_concentraciones": [
            [valor.numerator, valor.denominator]
            for valor in concentraciones
        ],
        "participacion_variaciones": [
            [valor.numerator, valor.denominator] for valor in variaciones
        ],
        "participacion_chi_cuadrados": [
            [valor.numerator, valor.denominator] for valor in chi_cuadrados
        ],
        "participacion_cierra": participacion_cierra,
        "participacion_foster_cierra": foster_cierra,
        "participacion_variacion_cierra": variacion_cierra,
    }


def _divergencia_foster_kirchhoff_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    foster: List[Fraction] = []
    uniformes: List[Fraction] = []
    aristas_publicadas: List[Tuple[int, int]] = []
    sumas: List[Fraction] = []
    variaciones: List[Fraction] = []
    chi_cuadrados: List[Fraction] = []
    desviaciones: List[Fraction] = []
    isotropias: List[bool] = []
    foster_cierra = True
    divergencia_cierra = True
    isotropia_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        uniforme = (
            Fraction(1, len(locales)) if locales else Fraction(0)
        )
        phis: List[Fraction] = []
        for primero, segundo in locales:
            resistencia = _resistencia_efectiva(pseudo, primero, segundo)
            phi = (
                resistencia / Fraction(tamano - 1)
                if tamano > 1
                else Fraction(0)
            )
            phis.append(phi)
            aristas_publicadas.append((primero, segundo))
            foster.append(phi)
            uniformes.append(uniforme)
        suma = sum(phis, Fraction(0))
        sumas.append(suma)
        if locales and suma != 1:
            foster_cierra = False
        variacion = sum(
            (abs(valor - uniforme) for valor in phis), Fraction(0)
        ) / 2
        chi_cuadrado = Fraction(len(locales)) * sum(
            (
                (valor - uniforme) * (valor - uniforme)
                for valor in phis
            ),
            Fraction(0),
        )
        desviacion = max(
            (abs(valor - uniforme) for valor in phis), default=Fraction(0)
        )
        isotropia = bool(locales) and all(
            valor == uniforme for valor in phis
        )
        if not locales:
            isotropia = True
        variaciones.append(variacion)
        chi_cuadrados.append(chi_cuadrado)
        desviaciones.append(desviacion)
        isotropias.append(isotropia)
        if variacion < 0 or chi_cuadrado < 0 or desviacion < 0:
            divergencia_cierra = False
        if isotropia != (variacion == 0) or isotropia != (
            chi_cuadrado == 0
        ):
            isotropia_cierra = False
    if not (foster_cierra and divergencia_cierra and isotropia_cierra):
        raise ValueError("la divergencia de Foster no cierra")
    return {
        "divergencia_componentes": [
            list(componente) for componente in componentes
        ],
        "divergencia_aristas": [
            list(arista) for arista in aristas_publicadas
        ],
        "divergencia_foster": [
            [valor.numerator, valor.denominator] for valor in foster
        ],
        "divergencia_uniformes": [
            [valor.numerator, valor.denominator] for valor in uniformes
        ],
        "divergencia_sumas": [
            [valor.numerator, valor.denominator] for valor in sumas
        ],
        "divergencia_variaciones": [
            [valor.numerator, valor.denominator] for valor in variaciones
        ],
        "divergencia_chi_cuadrados": [
            [valor.numerator, valor.denominator] for valor in chi_cuadrados
        ],
        "divergencia_desviaciones": [
            [valor.numerator, valor.denominator] for valor in desviaciones
        ],
        "divergencia_isotropias": list(isotropias),
        "divergencia_foster_cierra": foster_cierra,
        "divergencia_cierra": divergencia_cierra,
        "divergencia_isotropia_cierra": isotropia_cierra,
    }


def _dualidad_platonicas_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, _pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    bettis: List[int] = []
    caras: List[int] = []
    vertices_duales: List[int] = []
    bettis_duales: List[int] = []
    reducidos: List[Tuple[int, ...]] = []
    grados_maximos: List[int] = []
    cheegers: List[Fraction] = []
    inferiores: List[Fraction] = []
    superiores: List[Fraction] = []
    testigos: List[Fraction] = []
    psd: List[bool] = []
    sandwich: List[bool] = []
    euler_cierra = True
    reducido_cierra = True
    psd_cierra = True
    sandwich_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        posicion = {
            vertice: orden for orden, vertice in enumerate(componente)
        }
        grados = [0] * tamano
        laplaciano = [[0] * tamano for _ in range(tamano)]
        for primero, segundo in locales:
            izquierda = posicion[primero]
            derecha = posicion[segundo]
            grados[izquierda] += 1
            grados[derecha] += 1
            laplaciano[izquierda][izquierda] += 1
            laplaciano[derecha][derecha] += 1
            laplaciano[izquierda][derecha] -= 1
            laplaciano[derecha][izquierda] -= 1
        cantidad = len(locales)
        betti = cantidad - tamano + 1
        caras_componente = betti + 1
        reducido = _reducido_del_laplaciano_dict(laplaciano)
        if not reducido or reducido[-1] != 1 or reducido[0] == 0:
            reducido_cierra = False
        grado_maximo = max(grados, default=0)
        cheeger, mascara = _cheeger_exhaustivo_dict(locales, componente)
        if grado_maximo == 0:
            inferior = Fraction(0)
        else:
            inferior = cheeger * cheeger / Fraction(2 * grado_maximo)
        superior = 2 * cheeger
        cantidad_testigo = bin(mascara).count("1")
        if tamano >= 2 and 0 < cantidad_testigo < tamano:
            complemento = tamano - cantidad_testigo
            valores = [
                (complemento if mascara >> orden & 1 else -cantidad_testigo)
                for orden in range(tamano)
            ]
            numerador = sum(
                (
                    (valores[posicion[primero]]
                     - valores[posicion[segundo]])
                    * (valores[posicion[primero]]
                       - valores[posicion[segundo]])
                    for primero, segundo in locales
                ),
                0,
            )
            denominador = sum(valor * valor for valor in valores)
            testigo = (
                Fraction(numerador, denominador)
                if denominador != 0
                else Fraction(0)
            )
        else:
            testigo = Fraction(0)
        semidefinida = True
        if grado_maximo != 0:
            p = inferior.numerator
            q = inferior.denominator
            matriz = [
                [
                    q * tamano * laplaciano[fila][columna]
                    - (p * tamano if fila == columna else 0)
                    + p
                    for columna in range(tamano)
                ]
                for fila in range(tamano)
            ]
            opuesta = [
                [-matriz[fila][columna] for columna in range(tamano)]
                for fila in range(tamano)
            ]
            coeficientes = _polinomio_caracteristico(opuesta)
            semidefinida = all(valor >= 0 for valor in coeficientes)
        if not semidefinida:
            psd_cierra = False
        cierra_sandwich = semidefinida and testigo <= superior
        if not cierra_sandwich:
            sandwich_cierra = False
        euler = tamano - cantidad + caras_componente
        if euler != 2:
            euler_cierra = False
        vertices.append(tamano)
        cardinalidades.append(cantidad)
        bettis.append(betti)
        caras.append(caras_componente)
        vertices_duales.append(caras_componente)
        bettis_duales.append(tamano - 1)
        reducidos.append(reducido)
        grados_maximos.append(grado_maximo)
        cheegers.append(cheeger)
        inferiores.append(inferior)
        superiores.append(superior)
        testigos.append(testigo)
        psd.append(semidefinida)
        sandwich.append(cierra_sandwich)
    if not (euler_cierra and reducido_cierra and psd_cierra and sandwich_cierra):
        raise ValueError("el sandwich de Cheeger-Buser no cierra")
    return {
        "dualidad_componentes": [
            list(componente) for componente in componentes
        ],
        "dualidad_vertices": vertices,
        "dualidad_aristas": cardinalidades,
        "dualidad_betti": bettis,
        "dualidad_caras": caras,
        "dualidad_vertices_duales": vertices_duales,
        "dualidad_betti_dual": bettis_duales,
        "dualidad_reducidos": [
            list(reducido) for reducido in reducidos
        ],
        "dualidad_grados_maximos": grados_maximos,
        "dualidad_cheegers": [
            [valor.numerator, valor.denominator] for valor in cheegers
        ],
        "dualidad_inferiores": [
            [valor.numerator, valor.denominator] for valor in inferiores
        ],
        "dualidad_superiores": [
            [valor.numerator, valor.denominator] for valor in superiores
        ],
        "dualidad_testigos": [
            [valor.numerator, valor.denominator] for valor in testigos
        ],
        "dualidad_psd": psd,
        "dualidad_sandwich": sandwich,
        "dualidad_euler_cierra": euler_cierra,
        "dualidad_reducido_cierra": reducido_cierra,
        "dualidad_psd_cierra": psd_cierra,
        "dualidad_sandwich_cierra": sandwich_cierra,
    }


def _laplaciano_de_componente_dict(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> List[List[int]]:
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    tamano = len(componente)
    laplaciano = [[0] * tamano for _ in range(tamano)]
    for primero, segundo in locales:
        izquierda = posicion[primero]
        derecha = posicion[segundo]
        laplaciano[izquierda][izquierda] += 1
        laplaciano[derecha][derecha] += 1
        laplaciano[izquierda][derecha] -= 1
        laplaciano[derecha][izquierda] -= 1
    return laplaciano


def _arboles_de_componente_dict(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> int:
    tamano = len(componente)
    if tamano <= 1:
        return 1
    laplaciano = _laplaciano_de_componente_dict(locales, componente)
    menor = [fila[:-1] for fila in laplaciano[:-1]]
    return _determinante_entero(menor)


def _arboles_generadores_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    totales: List[int] = []
    aristas_publicadas: List[Tuple[int, int]] = []
    aristas_componente: List[int] = []
    decomposiciones: List[int] = []
    resistencias: List[Fraction] = []
    sumas: List[int] = []
    esperadas: List[int] = []
    puentes: List[bool] = []
    arboles_cierra = True
    descomposicion_cierra = True
    ley_cierra = True
    puente_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        total = _arboles_de_componente_dict(locales, componente)
        if total <= 0:
            arboles_cierra = False
        suma = 0
        for posicion, (primero, segundo) in enumerate(locales):
            restantes = locales[:posicion] + locales[posicion + 1:]
            sin_arista = _arboles_de_componente_dict(restantes, componente)
            contribucion = total - sin_arista
            resistencia = _resistencia_efectiva(pseudo, primero, segundo)
            if contribucion != total * resistencia:
                descomposicion_cierra = False
            es_puente = sin_arista == 0
            if es_puente != (contribucion == total):
                puente_cierra = False
            suma += contribucion
            aristas_publicadas.append((primero, segundo))
            aristas_componente.append(indice)
            decomposiciones.append(contribucion)
            resistencias.append(resistencia)
            puentes.append(es_puente)
        esperada = (tamano - 1) * total
        sumas.append(suma)
        esperadas.append(esperada)
        if suma != esperada:
            ley_cierra = False
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        totales.append(total)
    if not (
        arboles_cierra
        and descomposicion_cierra
        and ley_cierra
        and puente_cierra
    ):
        raise ValueError("el conteo de arboles no cierra")
    return {
        "arboles_componentes": [
            list(componente) for componente in componentes
        ],
        "arboles_vertices": vertices,
        "arboles_aristas": cardinalidades,
        "arboles_totales": totales,
        "arboles_aristas_ordenadas": [
            list(par) for par in aristas_publicadas
        ],
        "arboles_aristas_componente": aristas_componente,
        "arboles_decomposiciones": decomposiciones,
        "arboles_resistencias": [
            [valor.numerator, valor.denominator] for valor in resistencias
        ],
        "arboles_sumas": sumas,
        "arboles_esperadas": esperadas,
        "arboles_puentes": puentes,
        "arboles_cierra": arboles_cierra,
        "arboles_decomposicion_cierra": descomposicion_cierra,
        "arboles_ley_cierra": ley_cierra,
        "arboles_puente_cierra": puente_cierra,
    }


def _invariantes_vieta_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    reducidos: List[Tuple[int, ...]] = []
    totales: List[int] = []
    productos: List[int] = []
    productos_esperados: List[int] = []
    trazas: List[Fraction] = []
    kemenys: List[Fraction] = []
    kemenys_directos: List[Fraction] = []
    momentos: List[Fraction] = []
    momentos_directos: List[Fraction] = []
    producto_cierra = True
    traza_cierra = True
    kemeny_cierra = True
    momento_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        total = _arboles_de_componente_dict(locales, componente)
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        reducido = _reducido_del_laplaciano_dict(laplaciano)
        constante = reducido[0] if len(reducido) > 0 else 0
        lineal = reducido[1] if len(reducido) > 1 else 0
        cuadratico = reducido[2] if len(reducido) > 2 else 0
        producto = abs(constante)
        esperado = tamano * total
        if producto != esperado:
            producto_cierra = False
        if constante == 0:
            traza_cierra = False
            traza_inversa = Fraction(0)
            segundo = Fraction(0)
        else:
            traza_inversa = Fraction(-lineal, constante)
            segundo = Fraction(
                lineal * lineal - 2 * constante * cuadratico,
                constante * constante,
            )
        kemeny = Fraction(tamano) * traza_inversa
        kemeny_directo = Fraction(tamano) * sum(
            (pseudo[vertice][vertice] for vertice in componente), Fraction(0)
        )
        if kemeny != kemeny_directo:
            kemeny_cierra = False
        segundo_directo = sum(
            (
                pseudo[primero][segundo_vertice]
                * pseudo[segundo_vertice][primero]
                for primero in componente
                for segundo_vertice in componente
            ),
            Fraction(0),
        )
        if segundo != segundo_directo:
            momento_cierra = False
        vertices.append(tamano)
        reducidos.append(tuple(int(valor) for valor in reducido))
        totales.append(total)
        productos.append(producto)
        productos_esperados.append(esperado)
        trazas.append(traza_inversa)
        kemenys.append(kemeny)
        kemenys_directos.append(kemeny_directo)
        momentos.append(segundo)
        momentos_directos.append(segundo_directo)
    if not (
        producto_cierra and traza_cierra and kemeny_cierra and momento_cierra
    ):
        raise ValueError("las identidades de Vieta no cierran")
    return {
        "vieta_componentes": [
            list(componente) for componente in componentes
        ],
        "vieta_vertices": vertices,
        "vieta_reducidos": [list(reducido) for reducido in reducidos],
        "vieta_totales": totales,
        "vieta_productos": productos,
        "vieta_productos_esperados": productos_esperados,
        "vieta_trazas_inversas": [
            [valor.numerator, valor.denominator] for valor in trazas
        ],
        "vieta_kemenys": [
            [valor.numerator, valor.denominator] for valor in kemenys
        ],
        "vieta_kemenys_directos": [
            [valor.numerator, valor.denominator]
            for valor in kemenys_directos
        ],
        "vieta_segundos_momentos": [
            [valor.numerator, valor.denominator] for valor in momentos
        ],
        "vieta_segundos_directos": [
            [valor.numerator, valor.denominator]
            for valor in momentos_directos
        ],
        "vieta_producto_cierra": producto_cierra,
        "vieta_traza_cierra": traza_cierra,
        "vieta_kemeny_cierra": kemeny_cierra,
        "vieta_momento_cierra": momento_cierra,
    }


_CLASES_PLATONICAS_DICT = {
    (4, 6, 16): "tetraedro",
    (8, 12, 384): "cubo",
    (6, 12, 384): "octaedro",
    (12, 30, 5184000): "icosaedro",
    (20, 30, 5184000): "dodecaedro",
}

_DUAL_PLATONICO_DICT = {
    "tetraedro": "tetraedro",
    "cubo": "octaedro",
    "octaedro": "cubo",
    "icosaedro": "dodecaedro",
    "dodecaedro": "icosaedro",
}


def _dualidad_resistiva_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    clases: List[str] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    totales: List[int] = []
    aristas_publicadas: List[Tuple[int, int]] = []
    aristas_componente: List[int] = []
    resistencias: List[Fraction] = []
    decomposiciones: List[int] = []
    uniformes: List[bool] = []
    edges_por_componente: List[List[Tuple[int, int]]] = []
    decomps_por_componente: List[List[int]] = []
    resistencias_por_componente: List[List[Fraction]] = []
    uniformidad_cierra = True
    descomposicion_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        total = _arboles_de_componente_dict(locales, componente)
        clase = _CLASES_PLATONICAS_DICT.get(
            (tamano, len(locales), total), "otro"
        )
        locales_edges: List[Tuple[int, int]] = []
        locales_decomps: List[int] = []
        locales_resistencias: List[Fraction] = []
        for posicion, (primero, segundo) in enumerate(locales):
            restantes = locales[:posicion] + locales[posicion + 1:]
            sin_arista = _arboles_de_componente_dict(restantes, componente)
            contribucion = total - sin_arista
            resistencia = _resistencia_efectiva(pseudo, primero, segundo)
            if contribucion != total * resistencia:
                descomposicion_cierra = False
            locales_edges.append((primero, segundo))
            locales_decomps.append(contribucion)
            locales_resistencias.append(resistencia)
            aristas_publicadas.append((primero, segundo))
            aristas_componente.append(indice)
            decomposiciones.append(contribucion)
            resistencias.append(resistencia)
        uniforme = len(set(locales_resistencias)) <= 1
        if clase != "otro" and not uniforme:
            uniformidad_cierra = False
        if sum(locales_decomps, 0) != (tamano - 1) * total:
            descomposicion_cierra = False
        clases.append(clase)
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        totales.append(total)
        uniformes.append(uniforme)
        edges_por_componente.append(locales_edges)
        decomps_por_componente.append(locales_decomps)
        resistencias_por_componente.append(locales_resistencias)
    pares: List[Tuple[int, int]] = []
    usados: set = set()
    for indice, clase in enumerate(clases):
        if indice in usados or clase == "otro":
            continue
        dual = _DUAL_PLATONICO_DICT[clase]
        if dual == clase:
            pares.append((indice, indice))
            usados.add(indice)
            continue
        for otro in range(indice + 1, len(clases)):
            if otro in usados:
                continue
            if clases[otro] == dual:
                pares.append((indice, otro))
                usados.add(indice)
                usados.add(otro)
                break
    tau_dual_cierra = True
    resistencia_dual_cierra = True
    arista_dual_cierra = True
    for izquierda, derecha in pares:
        total_izquierda = totales[izquierda]
        if total_izquierda != totales[derecha]:
            tau_dual_cierra = False
        if izquierda == derecha:
            if any(
                2 * valor != 1
                for valor in resistencias_por_componente[izquierda]
            ):
                resistencia_dual_cierra = False
            for contribucion in decomps_por_componente[izquierda]:
                if 2 * contribucion != total_izquierda:
                    arista_dual_cierra = False
            continue
        resistencias_izquierda = resistencias_por_componente[izquierda]
        resistencias_derecha = resistencias_por_componente[derecha]
        if len(resistencias_izquierda) != len(resistencias_derecha):
            resistencia_dual_cierra = False
        else:
            for valor_izquierda, valor_derecha in zip(
                resistencias_izquierda, resistencias_derecha
            ):
                if valor_izquierda + valor_derecha != 1:
                    resistencia_dual_cierra = False
        decomps_izquierda = decomps_por_componente[izquierda]
        decomps_derecha = decomps_por_componente[derecha]
        if len(decomps_izquierda) != len(decomps_derecha):
            arista_dual_cierra = False
        else:
            for valor_izquierda, valor_derecha in zip(
                decomps_izquierda, decomps_derecha
            ):
                if valor_izquierda + valor_derecha != total_izquierda:
                    arista_dual_cierra = False
    if not (
        uniformidad_cierra
        and descomposicion_cierra
        and tau_dual_cierra
        and resistencia_dual_cierra
        and arista_dual_cierra
    ):
        raise ValueError("la dualidad resistiva no cierra")
    return {
        "dualidad_resistiva_componentes": [
            list(componente) for componente in componentes
        ],
        "dualidad_resistiva_clases": clases,
        "dualidad_resistiva_vertices": vertices,
        "dualidad_resistiva_aristas": cardinalidades,
        "dualidad_resistiva_totales": totales,
        "dualidad_resistiva_aristas_ordenadas": [
            list(par) for par in aristas_publicadas
        ],
        "dualidad_resistiva_aristas_componente": aristas_componente,
        "dualidad_resistiva_resistencias": [
            [valor.numerator, valor.denominator] for valor in resistencias
        ],
        "dualidad_resistiva_decomposiciones": decomposiciones,
        "dualidad_resistiva_uniformes": uniformes,
        "dualidad_resistiva_pares": [list(par) for par in pares],
        "dualidad_resistiva_uniformidad_cierra": uniformidad_cierra,
        "dualidad_resistiva_decomposicion_cierra": descomposicion_cierra,
        "dualidad_resistiva_tau_dual_cierra": tau_dual_cierra,
        "dualidad_resistiva_resistencia_dual_cierra": (
            resistencia_dual_cierra
        ),
        "dualidad_resistiva_arista_dual_cierra": arista_dual_cierra,
    }


def _producto_racional_dict(
    izquierda: Sequence[Sequence[Fraction]],
    derecha: Sequence[Sequence[Fraction]],
) -> List[List[Fraction]]:
    filas = len(izquierda)
    columnas = len(derecha[0]) if derecha else 0
    comun = len(derecha)
    return [
        [
            sum(
                (
                    izquierda[i][t] * derecha[t][j]
                    for t in range(comun)
                ),
                Fraction(0),
            )
            for j in range(columnas)
        ]
        for i in range(filas)
    ]


def _ciclos_fundamentales_dict(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> Tuple[Tuple[Tuple[int, int], ...], ...]:
    tamano = len(componente)
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    adyacencia: List[List[Tuple[int, int]]] = [[] for _ in range(tamano)]
    for indice, (primero, segundo) in enumerate(locales):
        adyacencia[posicion[primero]].append((posicion[segundo], indice))
        adyacencia[posicion[segundo]].append((posicion[primero], indice))
    if tamano == 0:
        return tuple()
    padre: Dict[int, Tuple[Optional[int], Optional[int]]] = {
        0: (None, None)
    }
    arbol: set = set()
    cola = [0]
    visto = {0}
    while cola:
        actual = cola.pop(0)
        for vecino, indice in adyacencia[actual]:
            if vecino in visto:
                continue
            visto.add(vecino)
            padre[vecino] = (actual, indice)
            arbol.add(indice)
            cola.append(vecino)
    if len(visto) != tamano:
        raise ValueError(
            "la componente no es conexa al construir sus ciclos"
        )
    ciclos: List[Tuple[Tuple[int, int], ...]] = []
    for indice, (primero, segundo) in enumerate(locales):
        if indice in arbol:
            continue
        izquierda = posicion[primero]
        derecha = posicion[segundo]
        ancestros = {izquierda}
        actual = izquierda
        while padre[actual][0] is not None:
            actual = padre[actual][0]  # type: ignore[assignment]
            ancestros.add(actual)
        coeficientes: Dict[int, int] = {indice: -1}
        actual = derecha
        while actual not in ancestros:
            anterior, paso = padre[actual]
            origen, destino = locales[paso]  # type: ignore[index]
            marca = 1 if (
                posicion[origen], posicion[destino]
            ) == (anterior, actual) else -1
            coeficientes[paso] = coeficientes.get(paso, 0) + marca
            actual = anterior  # type: ignore[assignment]
        comun = actual
        actual = izquierda
        while actual != comun:
            anterior, paso = padre[actual]
            origen, destino = locales[paso]  # type: ignore[index]
            marca = 1 if (
                posicion[origen], posicion[destino]
            ) == (actual, anterior) else -1
            coeficientes[paso] = coeficientes.get(paso, 0) + marca
            actual = anterior  # type: ignore[assignment]
        ciclos.append(
            tuple(
                sorted(
                    (paso, signo)
                    for paso, signo in coeficientes.items()
                    if signo != 0
                )
            )
        )
    return tuple(ciclos)


def _potencias_directas_dict(
    laplaciano: Sequence[Sequence[int]], grados: int
) -> Tuple[int, ...]:
    tamano = len(laplaciano)
    potencia = [
        [1 if i == j else 0 for j in range(tamano)]
        for i in range(tamano)
    ]
    trazas: List[int] = []
    for _ in range(grados):
        potencia = _producto_de_matrices(potencia, laplaciano)
        trazas.append(sum(potencia[i][i] for i in range(tamano)))
    return tuple(trazas)


def _impedancia_transferencia_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    aristas_publicadas: List[Tuple[int, int]] = []
    aristas_componente: List[int] = []
    totales: List[int] = []
    deleciones: List[int] = []
    contracciones: List[int] = []
    impedancias: List[Fraction] = []
    trazas_corte: List[int] = []
    ciclos_publicados: List[int] = []
    ortogonalidades: List[bool] = []
    residuos_ciclo: List[int] = []
    contraccion_cierra = True
    diagonal_cierra = True
    idempotencia_cierra = True
    traza_cierra = True
    ortogonalidad_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        cantidad = len(locales)
        total = _arboles_de_componente_dict(locales, componente)
        posicion = {
            vertice: orden for orden, vertice in enumerate(componente)
        }
        incidencia = [[0] * cantidad for _ in range(tamano)]
        for paso, (primero, segundo) in enumerate(locales):
            incidencia[posicion[primero]][paso] = -1
            incidencia[posicion[segundo]][paso] = 1
        pseudo_local = [
            [pseudo[componente[i]][componente[j]] for j in range(tamano)]
            for i in range(tamano)
        ]
        intermedio = _producto_racional_dict(pseudo_local, incidencia)
        transpuesta = [
            [incidencia[i][j] for i in range(tamano)]
            for j in range(cantidad)
        ]
        impedancia = _producto_racional_dict(transpuesta, intermedio)
        for paso, (primero, segundo) in enumerate(locales):
            esperada = _resistencia_efectiva(pseudo, primero, segundo)
            if impedancia[paso][paso] != esperada:
                diagonal_cierra = False
            restantes = [
                locales[otro]
                for otro in range(cantidad)
                if otro != paso
            ]
            delecion = _arboles_de_componente_dict(restantes, componente)
            contraido = posicion[primero]
            fusionado = posicion[segundo]
            mapa: Dict[int, int] = {}
            siguiente = 0
            for vertice in range(tamano):
                if vertice == fusionado:
                    continue
                mapa[vertice] = siguiente
                siguiente += 1
            mapa[fusionado] = mapa[contraido]
            contraidas = [
                (mapa[posicion[origen]], mapa[posicion[destino]])
                for otro, (origen, destino) in enumerate(locales)
                if otro != paso
            ]
            contraccion = _arboles_de_componente_dict(
                contraidas, tuple(range(siguiente))
            )
            if total != delecion + contraccion:
                contraccion_cierra = False
            aristas_publicadas.append((primero, segundo))
            aristas_componente.append(indice)
            deleciones.append(delecion)
            contracciones.append(contraccion)
        for fila in impedancia:
            for valor in fila:
                impedancias.append(valor)
        cuadrado = _producto_racional_dict(impedancia, impedancia)
        if cuadrado != impedancia:
            idempotencia_cierra = False
        traza = sum(
            (impedancia[paso][paso] for paso in range(cantidad)),
            Fraction(0),
        )
        if traza != tamano - 1:
            traza_cierra = False
        ciclos = _ciclos_fundamentales_dict(locales, componente)
        residuo = 0
        for ciclo in ciclos:
            for paso in range(cantidad):
                suma = sum(
                    (
                        signo * impedancia[paso][otro]
                        for otro, signo in ciclo
                    ),
                    Fraction(0),
                )
                if suma != 0:
                    residuo += 1
        if residuo != 0:
            ortogonalidad_cierra = False
        vertices.append(tamano)
        cardinalidades.append(cantidad)
        totales.append(total)
        trazas_corte.append(int(traza))
        ciclos_publicados.append(len(ciclos))
        ortogonalidades.append(residuo == 0)
        residuos_ciclo.append(residuo)
    if not (
        contraccion_cierra
        and diagonal_cierra
        and idempotencia_cierra
        and traza_cierra
        and ortogonalidad_cierra
    ):
        raise ValueError("la impedancia de transferencia no cierra")
    return {
        "impedancia_transferencia_componentes": [
            list(componente) for componente in componentes
        ],
        "impedancia_transferencia_vertices": vertices,
        "impedancia_transferencia_aristas": cardinalidades,
        "impedancia_transferencia_aristas_ordenadas": [
            list(par) for par in aristas_publicadas
        ],
        "impedancia_transferencia_aristas_componente": (
            aristas_componente
        ),
        "impedancia_transferencia_totales": totales,
        "impedancia_transferencia_deleciones": deleciones,
        "impedancia_transferencia_contracciones": contracciones,
        "impedancia_transferencia_matriz": [
            [valor.numerator, valor.denominator]
            for valor in impedancias
        ],
        "impedancia_transferencia_trazas_corte": trazas_corte,
        "impedancia_transferencia_ciclos_fundamentales": (
            ciclos_publicados
        ),
        "impedancia_transferencia_ortogonalidades": ortogonalidades,
        "impedancia_transferencia_residuos_ciclo": residuos_ciclo,
        "impedancia_transferencia_contraccion_cierra": (
            contraccion_cierra
        ),
        "impedancia_transferencia_diagonal_cierra": diagonal_cierra,
        "impedancia_transferencia_idempotencia_cierra": (
            idempotencia_cierra
        ),
        "impedancia_transferencia_traza_cierra": traza_cierra,
        "impedancia_transferencia_ortogonalidad_cierra": (
            ortogonalidad_cierra
        ),
    }


def _momentos_newton_girard_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    reducidos: List[Tuple[int, ...]] = []
    potencias: List[Tuple[int, int, int, int]] = []
    directas: List[Tuple[int, int, int, int]] = []
    trazas_inversas: List[Fraction] = []
    productos: List[Fraction] = []
    cotas: List[int] = []
    isotropias: List[bool] = []
    igualdades: List[bool] = []
    completos: List[bool] = []
    newton_cierra = True
    isotropia_cierra = True
    igualdad_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        reducido = _reducido_del_laplaciano_dict(laplaciano)
        grado = len(reducido) - 1
        coeficientes = [
            (
                ((-1) ** orden) * reducido[grado - orden]
                if grado - orden >= 0
                else 0
            )
            for orden in range(5)
        ]
        _cero, c1, c2, c3, c4 = coeficientes
        calculadas = (
            c1,
            c1 * c1 - 2 * c2,
            c1 * c1 * c1 - 3 * c1 * c2 + 3 * c3,
            c1 ** 4
            - 4 * c1 * c1 * c2
            + 4 * c1 * c3
            + 2 * c2 * c2
            - 4 * c4,
        )
        directas_componente = _potencias_directas_dict(laplaciano, 4)
        if calculadas != directas_componente:
            newton_cierra = False
        traza = sum(
            (
                pseudo[vertice][vertice]
                for vertice in componente
            ),
            Fraction(0),
        )
        traza_laplaciano = sum(laplaciano[i][i] for i in range(tamano))
        producto = Fraction(traza_laplaciano) * traza
        cota = (tamano - 1) * (tamano - 1)
        completo = len(locales) == tamano * (tamano - 1) // 2
        igualdad = producto == cota
        if producto < cota:
            isotropia_cierra = False
        if igualdad != completo:
            igualdad_cierra = False
        vertices.append(tamano)
        reducidos.append(reducido)
        potencias.append(tuple(int(valor) for valor in calculadas))
        directas.append(
            tuple(int(valor) for valor in directas_componente)
        )
        trazas_inversas.append(traza)
        productos.append(producto)
        cotas.append(cota)
        isotropias.append(producto >= cota)
        igualdades.append(igualdad)
        completos.append(completo)
    if not (newton_cierra and isotropia_cierra and igualdad_cierra):
        raise ValueError("los momentos de Newton-Girard no cierran")
    return {
        "newton_girard_componentes": [
            list(componente) for componente in componentes
        ],
        "newton_girard_vertices": vertices,
        "newton_girard_reducidos": [
            list(reducido) for reducido in reducidos
        ],
        "newton_girard_potencias": [
            list(valores) for valores in potencias
        ],
        "newton_girard_potencias_directas": [
            list(valores) for valores in directas
        ],
        "newton_girard_trazas_inversas": [
            [valor.numerator, valor.denominator]
            for valor in trazas_inversas
        ],
        "newton_girard_productos_isotropia": [
            [valor.numerator, valor.denominator] for valor in productos
        ],
        "newton_girard_cotas": cotas,
        "newton_girard_isotropias": isotropias,
        "newton_girard_igualdades": igualdades,
        "newton_girard_completos": completos,
        "newton_girard_newton_cierra": newton_cierra,
        "newton_girard_isotropia_cierra": isotropia_cierra,
        "newton_girard_igualdad_cierra": igualdad_cierra,
    }


def _euler_resistivo_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    clases: List[str] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    totales: List[int] = []
    resistencias: List[Fraction] = []
    por_componente_resistencias: List[List[Fraction]] = []
    trazas_inversas: List[Fraction] = []
    kemenys: List[Fraction] = []
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        total = _arboles_de_componente_dict(locales, componente)
        clase = _CLASES_PLATONICAS_DICT.get(
            (tamano, len(locales), total), "otro"
        )
        locales_resistencias: List[Fraction] = []
        for primero, segundo in locales:
            valor = _resistencia_efectiva(pseudo, primero, segundo)
            locales_resistencias.append(valor)
            resistencias.append(valor)
        traza = sum(
            (
                pseudo[vertice][vertice]
                for vertice in componente
            ),
            Fraction(0),
        )
        clases.append(clase)
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        totales.append(total)
        por_componente_resistencias.append(locales_resistencias)
        trazas_inversas.append(traza)
        kemenys.append(Fraction(tamano) * traza)
    pares: List[Tuple[int, int]] = []
    usados: set = set()
    platonicas_cierra = True
    for indice, clase in enumerate(clases):
        if indice in usados or clase == "otro":
            continue
        dual = _DUAL_PLATONICO_DICT[clase]
        if dual == clase:
            pares.append((indice, indice))
            usados.add(indice)
            continue
        for otro in range(indice + 1, len(clases)):
            if otro in usados:
                continue
            if clases[otro] == dual:
                pares.append((indice, otro))
                usados.add(indice)
                usados.add(otro)
                break
    caras: List[int] = [0] * len(clases)
    sumas: List[Fraction] = []
    lados: List[int] = []
    euler: List[int] = []
    resistencia_dual_cierra = True
    euler_cierra = True
    for izquierda, derecha in pares:
        caras[izquierda] = vertices[derecha]
        caras[derecha] = vertices[izquierda]
        if cardinalidades[izquierda] != cardinalidades[derecha]:
            resistencia_dual_cierra = False
        if izquierda == derecha:
            suma = sum(
                (
                    2 * valor
                    for valor in por_componente_resistencias[izquierda]
                ),
                Fraction(0),
            )
        else:
            suma = sum(
                (
                    valor_izquierda + valor_derecha
                    for valor_izquierda, valor_derecha in zip(
                        por_componente_resistencias[izquierda],
                        por_componente_resistencias[derecha],
                    )
                ),
                Fraction(0),
            )
        esperada = Fraction(cardinalidades[izquierda])
        if suma != esperada:
            resistencia_dual_cierra = False
        lado = vertices[izquierda] - 1 + vertices[derecha] - 1
        if lado != cardinalidades[izquierda]:
            euler_cierra = False
        valor_euler = (
            vertices[izquierda]
            - cardinalidades[izquierda]
            + vertices[derecha]
        )
        if valor_euler != 2:
            euler_cierra = False
        sumas.append(suma)
        lados.append(lado)
        euler.append(valor_euler)
    for indice, clase in enumerate(clases):
        if clase != "otro" and caras[indice] == 0:
            platonicas_cierra = False
    if not (
        euler_cierra
        and resistencia_dual_cierra
        and platonicas_cierra
    ):
        raise ValueError("el Euler resistivo no cierra")
    return {
        "euler_resistivo_componentes": [
            list(componente) for componente in componentes
        ],
        "euler_resistivo_clases": clases,
        "euler_resistivo_pares": [list(par) for par in pares],
        "euler_resistivo_vertices": vertices,
        "euler_resistivo_aristas": cardinalidades,
        "euler_resistivo_caras": caras,
        "euler_resistivo_totales": totales,
        "euler_resistivo_resistencias": [
            [valor.numerator, valor.denominator]
            for valor in resistencias
        ],
        "euler_resistivo_sumas_resistencia": [
            [valor.numerator, valor.denominator] for valor in sumas
        ],
        "euler_resistivo_lados": lados,
        "euler_resistivo_euler": euler,
        "euler_resistivo_trazas_inversas": [
            [valor.numerator, valor.denominator]
            for valor in trazas_inversas
        ],
        "euler_resistivo_kemenys": [
            [valor.numerator, valor.denominator] for valor in kemenys
        ],
        "euler_resistivo_euler_cierra": euler_cierra,
        "euler_resistivo_resistencia_dual_cierra": (
            resistencia_dual_cierra
        ),
        "euler_resistivo_platonicas_cierra": platonicas_cierra,
        "euler_resistivo_kemeny_cierra": all(
            kemenys[indice] == vertices[indice] * trazas_inversas[indice]
            for indice in range(len(kemenys))
        ),
    }


def _evaluar_polinomio_dict(
    coeficientes: Sequence[Fraction], punto: Fraction
) -> Fraction:
    valor = Fraction(0)
    for coeficiente in reversed(coeficientes):
        valor = valor * punto + coeficiente
    return valor


def _derivar_polinomio_dict(
    coeficientes: Sequence[Fraction],
) -> List[Fraction]:
    return [
        Fraction(indice) * coeficientes[indice]
        for indice in range(1, len(coeficientes))
    ]


def _resto_polinomio_dict(
    dividendo: Sequence[Fraction], divisor: Sequence[Fraction]
) -> List[Fraction]:
    resto = [Fraction(valor) for valor in dividendo]
    while resto and resto[-1] == 0:
        resto.pop()
    normalizado = [Fraction(valor) for valor in divisor]
    while normalizado and normalizado[-1] == 0:
        normalizado.pop()
    if not normalizado:
        raise ValueError("la division polinomica exige divisor no nulo")
    grado = len(normalizado) - 1
    while resto and len(resto) - 1 >= grado:
        factor = resto[-1] / normalizado[-1]
        desplazamiento = len(resto) - 1 - grado
        if factor != 0:
            for indice in range(len(normalizado)):
                resto[indice + desplazamiento] -= (
                    factor * normalizado[indice]
                )
        while resto and resto[-1] == 0:
            resto.pop()
    return resto if resto else [Fraction(0)]


def _secuencia_sturm_dict(
    coeficientes: Sequence[int],
) -> List[List[Fraction]]:
    principal = [Fraction(valor) for valor in coeficientes]
    while len(principal) > 1 and principal[-1] == 0:
        principal.pop()
    if len(principal) <= 1:
        return [principal]
    secuencia = [principal, _derivar_polinomio_dict(principal)]
    while len(secuencia[-1]) > 1:
        resto = _resto_polinomio_dict(secuencia[-2], secuencia[-1])
        if resto == [Fraction(0)]:
            break
        secuencia.append([-valor for valor in resto])
    return secuencia


def _variaciones_de_signo_dict(
    secuencia: Sequence[Sequence[Fraction]], punto: Fraction
) -> int:
    signos: List[int] = []
    for polinomio in secuencia:
        valor = _evaluar_polinomio_dict(polinomio, punto)
        if valor > 0:
            signos.append(1)
        elif valor < 0:
            signos.append(-1)
    return sum(
        1
        for indice in range(1, len(signos))
        if signos[indice] != signos[indice - 1]
    )


def _raices_estrictas_dict(
    coeficientes: Sequence[int], cota: Fraction
) -> int:
    if cota <= 0:
        return 0
    secuencia = _secuencia_sturm_dict(coeficientes)
    if len(secuencia) == 1:
        return 0
    antes = _variaciones_de_signo_dict(
        secuencia, Fraction(0)
    ) - _variaciones_de_signo_dict(secuencia, cota)
    if _evaluar_polinomio_dict(secuencia[0], cota) == 0 and antes > 0:
        antes -= 1
    return antes


def _distancias_de_componente_dict(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> List[List[int]]:
    tamano = len(componente)
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    adyacencia: List[List[int]] = [[] for _ in range(tamano)]
    for primero, segundo in locales:
        izquierda = posicion[primero]
        derecha = posicion[segundo]
        if derecha not in adyacencia[izquierda]:
            adyacencia[izquierda].append(derecha)
        if izquierda not in adyacencia[derecha]:
            adyacencia[derecha].append(izquierda)
    distancias: List[List[int]] = []
    for origen in range(tamano):
        distancia = [-1] * tamano
        distancia[origen] = 0
        pendientes = [origen]
        siguiente = 0
        while siguiente < len(pendientes):
            actual = pendientes[siguiente]
            siguiente += 1
            for vecino in adyacencia[actual]:
                if distancia[vecino] == -1:
                    distancia[vecino] = distancia[actual] + 1
                    pendientes.append(vecino)
        distancias.append(distancia)
    return distancias


def _puentes_de_componente_dict(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> Tuple[bool, ...]:
    tamano = len(componente)
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    adyacencia: List[List[Tuple[int, int]]] = [[] for _ in range(tamano)]
    for indice, (primero, segundo) in enumerate(locales):
        izquierda = posicion[primero]
        derecha = posicion[segundo]
        adyacencia[izquierda].append((derecha, indice))
        adyacencia[derecha].append((izquierda, indice))
    descubierto = [-1] * tamano
    bajo = [0] * tamano
    puentes = [False] * len(locales)
    tiempo = 0
    for raiz in range(tamano):
        if descubierto[raiz] != -1:
            continue
        descubierto[raiz] = tiempo
        bajo[raiz] = tiempo
        tiempo += 1
        pila = [(raiz, -1, 0)]
        while pila:
            nodo, arista_padre, siguiente = pila[-1]
            if siguiente < len(adyacencia[nodo]):
                vecino, arista = adyacencia[nodo][siguiente]
                pila[-1] = (nodo, arista_padre, siguiente + 1)
                if arista == arista_padre:
                    continue
                if descubierto[vecino] == -1:
                    descubierto[vecino] = tiempo
                    bajo[vecino] = tiempo
                    tiempo += 1
                    pila.append((vecino, arista, 0))
                elif descubierto[vecino] < bajo[nodo]:
                    bajo[nodo] = descubierto[vecino]
            else:
                pila.pop()
                if pila:
                    padre = pila[-1][0]
                    if bajo[nodo] < bajo[padre]:
                        bajo[padre] = bajo[nodo]
                    if bajo[nodo] > descubierto[padre]:
                        puentes[arista_padre] = True
    return tuple(puentes)


def _tellegen_ortogonal_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    trazas_ciclo: List[int] = []
    diagonales: List[Fraction] = []
    totales: List[int] = []
    deleciones: List[int] = []
    residuos: List[int] = []
    ortogonalidades: List[bool] = []
    idempotencia_cierra = True
    anulacion_cierra = True
    traza_cierra = True
    diagonal_cierra = True
    tellegen_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        cantidad = len(locales)
        total = _arboles_de_componente_dict(locales, componente)
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        incidencia = [[0] * cantidad for _ in range(tamano)]
        for paso, (primero, segundo) in enumerate(locales):
            incidencia[posicion[primero]][paso] = -1
            incidencia[posicion[segundo]][paso] = 1
        pseudo_local = [
            [pseudo[componente[i]][componente[j]] for j in range(tamano)]
            for i in range(tamano)
        ]
        intermedio = _producto_racional_dict(pseudo_local, incidencia)
        transpuesta = [
            [incidencia[i][j] for i in range(tamano)]
            for j in range(cantidad)
        ]
        corte = _producto_racional_dict(transpuesta, intermedio)
        ciclo = [
            [
                (1 if i == j else 0) - corte[i][j]
                for j in range(cantidad)
            ]
            for i in range(cantidad)
        ]
        cuadrado = _producto_racional_dict(ciclo, ciclo)
        if cuadrado != ciclo:
            idempotencia_cierra = False
        for matriz in (
            _producto_racional_dict(corte, ciclo),
            _producto_racional_dict(ciclo, corte),
        ):
            for fila in matriz:
                for valor in fila:
                    if valor != 0:
                        anulacion_cierra = False
        traza = sum(
            (ciclo[paso][paso] for paso in range(cantidad)), Fraction(0)
        )
        if traza != cantidad - tamano + 1:
            traza_cierra = False
        residuo = 0
        for columna in range(cantidad):
            for fila in range(cantidad):
                esperado = 1 if fila == columna else 0
                if corte[fila][columna] + ciclo[fila][columna] != esperado:
                    residuo += 1
            producto = sum(
                (
                    corte[fila][columna] * ciclo[fila][columna]
                    for fila in range(cantidad)
                ),
                Fraction(0),
            )
            if producto != 0:
                residuo += 1
        if residuo != 0:
            tellegen_cierra = False
        for paso, (primero, segundo) in enumerate(locales):
            restantes = [
                locales[otro]
                for otro in range(cantidad)
                if otro != paso
            ]
            delecion = _arboles_de_componente_dict(restantes, componente)
            if ciclo[paso][paso] != Fraction(delecion, total):
                diagonal_cierra = False
            if ciclo[paso][paso] != 1 - _resistencia_efectiva(
                pseudo, primero, segundo
            ):
                diagonal_cierra = False
            diagonales.append(ciclo[paso][paso])
            deleciones.append(delecion)
        vertices.append(tamano)
        cardinalidades.append(cantidad)
        totales.append(total)
        trazas_ciclo.append(int(traza))
        residuos.append(residuo)
        ortogonalidades.append(residuo == 0)
    if not (
        idempotencia_cierra
        and anulacion_cierra
        and traza_cierra
        and diagonal_cierra
        and tellegen_cierra
    ):
        raise ValueError("la descomposicion de Tellegen no cierra")
    return {
        "tellegen_componentes": [
            list(componente) for componente in componentes
        ],
        "tellegen_vertices": vertices,
        "tellegen_aristas": cardinalidades,
        "tellegen_trazas_ciclo": trazas_ciclo,
        "tellegen_diagonales": [
            [valor.numerator, valor.denominator] for valor in diagonales
        ],
        "tellegen_totales": totales,
        "tellegen_deleciones": deleciones,
        "tellegen_residuos": residuos,
        "tellegen_ortogonalidades": ortogonalidades,
        "tellegen_idempotencia_cierra": idempotencia_cierra,
        "tellegen_anulacion_cierra": anulacion_cierra,
        "tellegen_traza_cierra": traza_cierra,
        "tellegen_diagonal_cierra": diagonal_cierra,
        "tellegen_tellegen_cierra": tellegen_cierra,
    }


def _cota_kirchhoff_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    trazas: List[int] = []
    trazas_inversas: List[Fraction] = []
    cotas: List[Fraction] = []
    raices_antes: List[int] = []
    estrictas: List[bool] = []
    igualdades: List[bool] = []
    completos: List[bool] = []
    kappas: List[Fraction] = []
    cota_cierra = True
    dispersion_cierra = True
    igualdad_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        traza = sum(laplaciano[i][i] for i in range(tamano))
        inversa = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        completo = len(locales) == tamano * (tamano - 1) // 2
        if tamano == 1:
            cota = Fraction(0)
            antes = 0
            estricta = False
            igualdad = True
            kappa = Fraction(1)
        else:
            cota = Fraction(tamano - 1) / inversa
            reducido = _reducido_del_laplaciano_dict(laplaciano)
            antes = _raices_estrictas_dict(reducido, cota)
            estricta = antes >= 1
            igualdad = (
                not estricta
                and _evaluar_polinomio_dict(
                    [Fraction(valor) for valor in reducido], cota
                )
                == 0
            )
            kappa = (
                Fraction(traza)
                * inversa
                / Fraction((tamano - 1) * (tamano - 1))
            )
        if not (estricta or igualdad):
            cota_cierra = False
        if kappa < 1:
            dispersion_cierra = False
        if (kappa == 1) != completo:
            igualdad_cierra = False
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        trazas.append(traza)
        trazas_inversas.append(inversa)
        cotas.append(cota)
        raices_antes.append(antes)
        estrictas.append(estricta)
        igualdades.append(igualdad)
        completos.append(completo)
        kappas.append(kappa)
    if not (cota_cierra and dispersion_cierra and igualdad_cierra):
        raise ValueError("la cota de Kirchhoff no cierra")
    return {
        "cota_kirchhoff_componentes": [
            list(componente) for componente in componentes
        ],
        "cota_kirchhoff_vertices": vertices,
        "cota_kirchhoff_aristas": cardinalidades,
        "cota_kirchhoff_trazas": trazas,
        "cota_kirchhoff_trazas_inversas": [
            [valor.numerator, valor.denominator]
            for valor in trazas_inversas
        ],
        "cota_kirchhoff_cotas": [
            [valor.numerator, valor.denominator] for valor in cotas
        ],
        "cota_kirchhoff_raices_antes": raices_antes,
        "cota_kirchhoff_estrictas": estrictas,
        "cota_kirchhoff_igualdades": igualdades,
        "cota_kirchhoff_completos": completos,
        "cota_kirchhoff_kappas": [
            [valor.numerator, valor.denominator] for valor in kappas
        ],
        "cota_kirchhoff_cota_cierra": cota_cierra,
        "cota_kirchhoff_dispersion_cierra": dispersion_cierra,
        "cota_kirchhoff_igualdad_cierra": igualdad_cierra,
    }


def _wiener_kirchhoff_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    diametros: List[int] = []
    distancias: List[int] = []
    kemenys: List[Fraction] = []
    holguras: List[Fraction] = []
    igualdades: List[bool] = []
    arboles: List[bool] = []
    pares_iguales: List[int] = []
    pares_unicos: List[int] = []
    cota_pares_cierra = True
    igualdad_pares_cierra = True
    cota_wiener_cierra = True
    holgura_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        matriz = _distancias_de_componente_dict(locales, componente)
        puentes = _puentes_de_componente_dict(locales, componente)
        padre = list(range(tamano))

        def raiz_de(nodo: int) -> int:
            while padre[nodo] != nodo:
                padre[nodo] = padre[padre[nodo]]
                nodo = padre[nodo]
            return nodo

        for paso, (primero, segundo) in enumerate(locales):
            if not puentes[paso]:
                continue
            izquierda = raiz_de(posicion[primero])
            derecha = raiz_de(posicion[segundo])
            if izquierda != derecha:
                padre[derecha] = izquierda
        diametro = max(max(fila) for fila in matriz)
        suma = sum(
            matriz[i][j]
            for i in range(tamano)
            for j in range(i + 1, tamano)
        )
        inversa = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        kemeny = Fraction(tamano) * inversa
        holgura = Fraction(suma) - kemeny
        arbol = len(locales) == tamano - 1
        igualdad = kemeny == Fraction(suma)
        iguales = 0
        unicos = 0
        for i in range(tamano):
            for j in range(i + 1, tamano):
                valor = _resistencia_efectiva(
                    pseudo, componente[i], componente[j]
                )
                if valor > matriz[i][j]:
                    cota_pares_cierra = False
                if valor == matriz[i][j]:
                    iguales += 1
                if raiz_de(i) == raiz_de(j):
                    unicos += 1
        if iguales != unicos:
            igualdad_pares_cierra = False
        if holgura < 0:
            cota_wiener_cierra = False
        if (holgura == 0) != arbol:
            holgura_cierra = False
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        diametros.append(diametro)
        distancias.append(suma)
        kemenys.append(kemeny)
        holguras.append(holgura)
        igualdades.append(igualdad)
        arboles.append(arbol)
        pares_iguales.append(iguales)
        pares_unicos.append(unicos)
    if not (
        cota_pares_cierra
        and igualdad_pares_cierra
        and cota_wiener_cierra
        and holgura_cierra
    ):
        raise ValueError("el indice de Wiener no cierra")
    return {
        "wiener_componentes": [
            list(componente) for componente in componentes
        ],
        "wiener_vertices": vertices,
        "wiener_aristas": cardinalidades,
        "wiener_diametros": diametros,
        "wiener_distancias": distancias,
        "wiener_kemenys": [
            [valor.numerator, valor.denominator] for valor in kemenys
        ],
        "wiener_holguras": [
            [valor.numerator, valor.denominator] for valor in holguras
        ],
        "wiener_igualdades": igualdades,
        "wiener_arboles": arboles,
        "wiener_pares_iguales": pares_iguales,
        "wiener_pares_unicos": pares_unicos,
        "wiener_cota_pares_cierra": cota_pares_cierra,
        "wiener_igualdad_pares_cierra": igualdad_pares_cierra,
        "wiener_cota_wiener_cierra": cota_wiener_cierra,
        "wiener_holgura_cierra": holgura_cierra,
    }


def _valores_de_shapley_dict(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> List[Fraction]:
    tamano = len(componente)
    cantidad = len(locales)
    if cantidad == 0:
        return []
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    pares = [
        (posicion[primero], posicion[segundo])
        for primero, segundo in locales
    ]
    valores = [Fraction(0)] * cantidad
    denominador = _factorial(cantidad)
    padre = list(range(tamano))
    for mascara in range(1 << cantidad):
        for nodo in range(tamano):
            padre[nodo] = nodo

        def raiz_de(nodo: int) -> int:
            while padre[nodo] != nodo:
                padre[nodo] = padre[padre[nodo]]
                nodo = padre[nodo]
            return nodo

        for paso, (primero, segundo) in enumerate(pares):
            if not (mascara >> paso) & 1:
                continue
            izquierda = raiz_de(primero)
            derecha = raiz_de(segundo)
            if izquierda != derecha:
                padre[derecha] = izquierda
        incluidas = bin(mascara).count("1")
        if incluidas == cantidad:
            continue
        peso = Fraction(
            _factorial(incluidas) * _factorial(cantidad - incluidas - 1),
            denominador,
        )
        for paso, (primero, segundo) in enumerate(pares):
            if (mascara >> paso) & 1:
                continue
            if raiz_de(primero) != raiz_de(segundo):
                valores[paso] += peso
    return valores


def _shapley_resistivo_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    enumeradas: List[bool] = []
    shapleys: List[List[Fraction]] = []
    resistencias: List[List[Fraction]] = []
    eficiencias: List[Fraction] = []
    fosters: List[Fraction] = []
    separaciones: List[bool] = []
    igualdades: List[bool] = []
    simetrias: List[bool] = []
    eficiencia_cierra = True
    foster_cierra = True
    puente_cierra = True
    simetria_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        cantidad = len(locales)
        valores_r = [
            _resistencia_efectiva(pseudo, primero, segundo)
            for primero, segundo in locales
        ]
        foster = sum(valores_r, Fraction(0))
        if foster != tamano - 1:
            foster_cierra = False
        enumerada = cantidad <= 12
        valores = (
            _valores_de_shapley_dict(locales, componente)
            if enumerada
            else []
        )
        eficiencia = sum(valores, Fraction(0))
        if enumerada and eficiencia != tamano - 1:
            eficiencia_cierra = False
        puentes = _puentes_de_componente_dict(locales, componente)
        for paso in range(cantidad):
            if not puentes[paso]:
                continue
            if valores_r[paso] != 1:
                puente_cierra = False
            if enumerada and valores[paso] != 1:
                puente_cierra = False
        if enumerada:
            igualdad = all(
                valores[paso] == valores_r[paso]
                for paso in range(cantidad)
            )
            separacion = any(
                valores[paso] != valores_r[paso]
                for paso in range(cantidad)
            )
            constante = cantidad > 0 and all(
                valor == valores_r[0] for valor in valores_r
            )
            simetria = True
            if constante:
                simetria = all(
                    valor == valores_r[0] for valor in valores
                )
                if not simetria:
                    simetria_cierra = False
        else:
            igualdad = False
            separacion = False
            simetria = False
        vertices.append(tamano)
        cardinalidades.append(cantidad)
        enumeradas.append(enumerada)
        shapleys.append(valores)
        resistencias.append(valores_r)
        eficiencias.append(eficiencia)
        fosters.append(foster)
        separaciones.append(separacion)
        igualdades.append(igualdad)
        simetrias.append(simetria)
    if not (
        eficiencia_cierra
        and foster_cierra
        and puente_cierra
        and simetria_cierra
    ):
        raise ValueError("los valores de Shapley no cierran")

    def _par(valor: Fraction) -> List[int]:
        return [valor.numerator, valor.denominator]

    return {
        "shapley_componentes": [
            list(componente) for componente in componentes
        ],
        "shapley_vertices": vertices,
        "shapley_aristas": cardinalidades,
        "shapley_enumeradas": enumeradas,
        "shapley_valores": [
            [_par(valor) for valor in componente] for componente in shapleys
        ],
        "shapley_resistencias": [
            [_par(valor) for valor in componente]
            for componente in resistencias
        ],
        "shapley_eficiencias": [_par(valor) for valor in eficiencias],
        "shapley_fosters": [_par(valor) for valor in fosters],
        "shapley_separaciones": separaciones,
        "shapley_igualdades": igualdades,
        "shapley_simetrias": simetrias,
        "shapley_eficiencia_cierra": eficiencia_cierra,
        "shapley_foster_cierra": foster_cierra,
        "shapley_puente_cierra": puente_cierra,
        "shapley_simetria_cierra": simetria_cierra,
    }


def _raices_hasta_dict(
    coeficientes: Sequence[int], cota: Fraction
) -> int:
    if cota <= 0:
        return 0
    total = _raices_estrictas_dict(coeficientes, cota)
    if _evaluar_polinomio_dict(
        [Fraction(valor) for valor in coeficientes], cota
    ) == 0:
        total += 1
    return total


def _sandwich_sturm_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    trazas_inversas: List[Fraction] = []
    kfs: List[Fraction] = []
    inferiores: List[Fraction] = []
    superiores: List[Fraction] = []
    raices_inferiores: List[int] = []
    raices_entre: List[int] = []
    estrictas: List[bool] = []
    igualdades: List[bool] = []
    completos: List[bool] = []
    degenerados: List[bool] = []
    sandwich_cierra = True
    igualdad_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        inversa = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        completo = len(locales) == tamano * (tamano - 1) // 2
        reducido: List[int] = []
        if tamano <= 1:
            kf = Fraction(0)
            inferior = Fraction(0)
            superior = Fraction(0)
            antes_inferior = 0
            entre = 0
            estricta = False
            igualdad = True
            degenerado = True
        else:
            kf = Fraction(tamano) * inversa
            inferior = Fraction(tamano) / kf
            superior = Fraction(tamano * (tamano - 1)) / kf
            reducido = _reducido_del_laplaciano_dict(laplaciano)
            antes_inferior = _raices_hasta_dict(reducido, inferior)
            entre = (
                _raices_hasta_dict(reducido, superior) - antes_inferior
            )
            estricta = antes_inferior == 0
            igualdad = (
                _raices_estrictas_dict(reducido, superior) == 0
                and _evaluar_polinomio_dict(
                    [Fraction(valor) for valor in reducido], superior
                )
                == 0
            )
            degenerado = tamano == 2
        if tamano >= 3:
            if not (estricta and entre >= 1):
                sandwich_cierra = False
        elif tamano == 2:
            if not (
                inferior == superior
                and _evaluar_polinomio_dict(
                    [Fraction(valor) for valor in reducido], superior
                )
                == 0
            ):
                sandwich_cierra = False
        if igualdad != completo:
            igualdad_cierra = False
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        trazas_inversas.append(inversa)
        kfs.append(kf)
        inferiores.append(inferior)
        superiores.append(superior)
        raices_inferiores.append(antes_inferior)
        raices_entre.append(entre)
        estrictas.append(estricta)
        igualdades.append(igualdad)
        completos.append(completo)
        degenerados.append(degenerado)
    if not (sandwich_cierra and igualdad_cierra):
        raise ValueError("el sandwich de Sturm no cierra")

    def _par(valor: Fraction) -> List[int]:
        return [valor.numerator, valor.denominator]

    return {
        "sandwich_componentes": [
            list(componente) for componente in componentes
        ],
        "sandwich_vertices": vertices,
        "sandwich_aristas": cardinalidades,
        "sandwich_trazas_inversas": [
            _par(valor) for valor in trazas_inversas
        ],
        "sandwich_kfs": [_par(valor) for valor in kfs],
        "sandwich_inferiores": [_par(valor) for valor in inferiores],
        "sandwich_superiores": [_par(valor) for valor in superiores],
        "sandwich_raices_inferiores": raices_inferiores,
        "sandwich_raices_entre": raices_entre,
        "sandwich_estrictas": estrictas,
        "sandwich_igualdades": igualdades,
        "sandwich_completos": completos,
        "sandwich_degenerados": degenerados,
        "sandwich_sandwich_cierra": sandwich_cierra,
        "sandwich_igualdad_cierra": igualdad_cierra,
    }


def _flujo_thomson_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    pares: List[List[Tuple[int, int]]] = []
    resistencias: List[List[Fraction]] = []
    distancias: List[List[int]] = []
    disipaciones: List[List[Fraction]] = []
    eficiencias: List[List[Fraction]] = []
    kcl_cierra = True
    kvl_cierra = True
    disipacion_cierra = True
    cota_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        cardinalidad = len(locales)
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        pares_componente: List[Tuple[int, int]] = []
        valores_r: List[Fraction] = []
        valores_d: List[int] = []
        valores_e: List[Fraction] = []
        valores_eta: List[Fraction] = []
        if tamano >= 2 and cardinalidad >= 1:
            matriz = _distancias_de_componente_dict(locales, componente)
            fila = matriz[0]
            mayor = max(fila)
            candidatos = [
                orden
                for orden, valor in enumerate(fila)
                if valor == mayor
            ]
            elegido = min(
                candidatos, key=lambda orden: componente[orden]
            )
            pares_componente.append(locales[0])
            pares_componente.append(
                (componente[0], componente[elegido])
            )
            incidencia = [[0] * cardinalidad for _ in range(tamano)]
            for paso, (primero, segundo) in enumerate(locales):
                incidencia[posicion[primero]][paso] = -1
                incidencia[posicion[segundo]][paso] = 1
            pseudo_local = [
                [
                    pseudo[componente[i]][componente[j]]
                    for j in range(tamano)
                ]
                for i in range(tamano)
            ]
            intermedio = _producto_racional_dict(pseudo_local, incidencia)
            transpuesta = [
                [incidencia[i][j] for i in range(tamano)]
                for j in range(cardinalidad)
            ]
            corte = _producto_racional_dict(transpuesta, intermedio)
            for primero, segundo in pares_componente:
                potencial = [
                    pseudo[componente[i]][primero]
                    - pseudo[componente[i]][segundo]
                    for i in range(tamano)
                ]
                corrientes = [
                    potencial[posicion[derecha]]
                    - potencial[posicion[izquierda]]
                    for izquierda, derecha in locales
                ]
                for vertice in range(tamano):
                    flujo = Fraction(0)
                    for paso, (izquierda, derecha) in enumerate(locales):
                        if posicion[izquierda] == vertice:
                            flujo -= corrientes[paso]
                        if posicion[derecha] == vertice:
                            flujo += corrientes[paso]
                    if componente[vertice] == primero:
                        esperado = Fraction(1)
                    elif componente[vertice] == segundo:
                        esperado = Fraction(-1)
                    else:
                        esperado = Fraction(0)
                    if flujo != esperado:
                        kcl_cierra = False
                for fila_corte in range(cardinalidad):
                    corte_i = sum(
                        (
                            corte[fila_corte][columna]
                            * corrientes[columna]
                            for columna in range(cardinalidad)
                        ),
                        Fraction(0),
                    )
                    if corrientes[fila_corte] - corte_i != 0:
                        kvl_cierra = False
                energia = sum(
                    (corriente * corriente for corriente in corrientes),
                    Fraction(0),
                )
                resistencia = _resistencia_efectiva(
                    pseudo, primero, segundo
                )
                distancia = matriz[posicion[primero]][posicion[segundo]]
                if energia != resistencia:
                    disipacion_cierra = False
                if energia > distancia:
                    cota_cierra = False
                valores_r.append(resistencia)
                valores_d.append(distancia)
                valores_e.append(energia)
                valores_eta.append(
                    resistencia / distancia if distancia else Fraction(0)
                )
        vertices.append(tamano)
        cardinalidades.append(cardinalidad)
        pares.append(pares_componente)
        resistencias.append(valores_r)
        distancias.append(valores_d)
        disipaciones.append(valores_e)
        eficiencias.append(valores_eta)
    if not (kcl_cierra and kvl_cierra and disipacion_cierra and cota_cierra):
        raise ValueError("el flujo de Thomson no cierra")

    def _par(valor: Fraction) -> List[int]:
        return [valor.numerator, valor.denominator]

    return {
        "thomson_componentes": [
            list(componente) for componente in componentes
        ],
        "thomson_vertices": vertices,
        "thomson_aristas": cardinalidades,
        "thomson_pares": [
            [[primero, segundo] for primero, segundo in componente]
            for componente in pares
        ],
        "thomson_resistencias": [
            [_par(valor) for valor in componente]
            for componente in resistencias
        ],
        "thomson_distancias": [
            list(componente) for componente in distancias
        ],
        "thomson_disipaciones": [
            [_par(valor) for valor in componente]
            for componente in disipaciones
        ],
        "thomson_eficiencias": [
            [_par(valor) for valor in componente]
            for componente in eficiencias
        ],
        "thomson_kcl_cierra": kcl_cierra,
        "thomson_kvl_cierra": kvl_cierra,
        "thomson_disipacion_cierra": disipacion_cierra,
        "thomson_cota_cierra": cota_cierra,
    }


def _interpolar_coeficientes_dict(
    valores: Sequence[int],
) -> Tuple[int, ...]:
    grado = len(valores) - 1
    if grado < 0:
        raise ValueError("la interpolacion exige al menos un punto")
    coeficientes = [Fraction(0)] * (grado + 1)
    for indice, valor in enumerate(valores):
        numerador = [Fraction(1)]
        denominador = Fraction(1)
        for otro in range(grado + 1):
            if otro == indice:
                continue
            nuevo = [Fraction(0)] * (len(numerador) + 1)
            for posicion, coeficiente in enumerate(numerador):
                nuevo[posicion] += -Fraction(otro) * coeficiente
                nuevo[posicion + 1] += coeficiente
            numerador = nuevo
            denominador *= Fraction(indice - otro)
        factor = Fraction(valor) / denominador
        for posicion, coeficiente in enumerate(numerador):
            coeficientes[posicion] += factor * coeficiente
    if any(coeficiente.denominator != 1 for coeficiente in coeficientes):
        raise ValueError(
            "la interpolacion del polinomio normalizado no es entera"
        )
    return tuple(int(coeficiente) for coeficiente in coeficientes)


def _reducido_normalizado_dict(
    laplaciano: Sequence[Sequence[int]],
    grados: Sequence[int],
) -> Tuple[int, ...]:
    tamano = len(laplaciano)
    if tamano <= 1:
        return tuple()
    valores: List[int] = []
    for punto in range(tamano + 1):
        matriz = [
            [
                (punto * grados[i] if i == j else 0) - laplaciano[i][j]
                for j in range(tamano)
            ]
            for i in range(tamano)
        ]
        valores.append(_determinante_entero(matriz))
    coeficientes = _interpolar_coeficientes_dict(valores)
    if coeficientes[0] != 0:
        raise ValueError("el polinomio normalizado no se anula en cero")
    return tuple(coeficientes[1:])


def _conductancia_de_componente_dict(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> Fraction:
    tamano = len(componente)
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    grados = [0] * tamano
    adyacencia = [0] * tamano
    for primero, segundo in locales:
        izquierda = posicion[primero]
        derecha = posicion[segundo]
        grados[izquierda] += 1
        grados[derecha] += 1
        adyacencia[izquierda] |= 1 << derecha
        adyacencia[derecha] |= 1 << izquierda
    total = sum(grados)
    if total == 0:
        return Fraction(0)
    volumen = [0] * (1 << tamano)
    interior = [0] * (1 << tamano)
    mejor: Optional[Fraction] = None
    for mascara in range(1, 1 << tamano):
        bajo = mascara & -mascara
        vertice = bajo.bit_length() - 1
        resto = mascara ^ bajo
        volumen[mascara] = volumen[resto] + grados[vertice]
        interior[mascara] = interior[resto] + bin(
            adyacencia[vertice] & resto
        ).count("1")
        if volumen[mascara] * 2 > total:
            continue
        corte = volumen[mascara] - 2 * interior[mascara]
        valor = Fraction(corte, volumen[mascara])
        if mejor is None or valor < mejor:
            mejor = valor
    return mejor if mejor is not None else Fraction(0)


def _kemeny_hitting_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    pares: List[Tuple[int, int]] = []
    hitting: List[Fraction] = []
    conmutaciones: List[Fraction] = []
    resistencias: List[Fraction] = []
    faraday: List[Fraction] = []
    kemenys: List[Fraction] = []
    dos_vias_cierra = True
    recurrencia_cierra = True
    conmutacion_cierra = True
    kemeny_cierra = True
    resistencia_simetrica = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        if tamano <= 1:
            kemenys.append(Fraction(0))
            continue
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        adyacencia = [[0] * tamano for _ in range(tamano)]
        for primero, segundo in locales:
            izquierda = posicion[primero]
            derecha = posicion[segundo]
            adyacencia[izquierda][derecha] += 1
            adyacencia[derecha][izquierda] += 1
        numero_aristas = (
            sum(grados[vertice] for vertice in componente) // 2
        )
        impactos: Dict[Tuple[int, int], Fraction] = {}
        for destino in range(tamano):
            incognitas = [orden for orden in range(tamano) if orden != destino]
            columnas = {
                orden: columna for columna, orden in enumerate(incognitas)
            }
            filas: List[List[Fraction]] = []
            terminos: List[Fraction] = []
            for origen in incognitas:
                fila = [Fraction(0)] * len(incognitas)
                fila[columnas[origen]] = Fraction(
                    grados[componente[origen]]
                )
                for vecino in range(tamano):
                    if vecino == destino:
                        continue
                    if adyacencia[origen][vecino]:
                        fila[columnas[vecino]] -= Fraction(
                            adyacencia[origen][vecino]
                        )
                filas.append(fila)
                terminos.append(Fraction(grados[componente[origen]]))
            solucion = _resolver_exacto(filas, terminos)
            if solucion is None:
                raise ValueError("el sistema de impactos no tiene solucion")
            for columna, origen in enumerate(incognitas):
                impactos[(componente[origen], componente[destino])] = (
                    solucion[columna]
                )
        for vertice in componente:
            impactos[(vertice, vertice)] = Fraction(0)
        kemeny_valor, constante = _kemeny_de_componente(
            pseudo, grados, componente
        )
        kemenys.append(kemeny_valor)
        if not constante:
            kemeny_cierra = False
        for origen in componente:
            for destino in componente:
                if origen == destino:
                    continue
                valor = impactos[(origen, destino)]
                if valor != _impacto_medio(
                    pseudo, grados, componente, origen, destino
                ):
                    dos_vias_cierra = False
                fila_origen = adyacencia[posicion[origen]]
                izquierda = sum(
                    (
                        Fraction(fila_origen[vecino])
                        * impactos[(componente[vecino], destino)]
                        for vecino in range(tamano)
                        if fila_origen[vecino]
                    ),
                    Fraction(0),
                )
                if izquierda != Fraction(grados[origen]) * (valor - 1):
                    recurrencia_cierra = False
                resistencia = _resistencia_efectiva(
                    pseudo, origen, destino
                )
                if resistencia != _resistencia_efectiva(
                    pseudo, destino, origen
                ):
                    resistencia_simetrica = False
                conmutacion = valor + impactos[(destino, origen)]
                producto = 2 * numero_aristas * resistencia
                if conmutacion != producto:
                    conmutacion_cierra = False
                pares.append((origen, destino))
                hitting.append(valor)
                conmutaciones.append(conmutacion)
                resistencias.append(resistencia)
                faraday.append(producto)
        for origen in componente:
            total = sum(
                (
                    Fraction(grados[destino], 2 * numero_aristas)
                    * impactos[(origen, destino)]
                    for destino in componente
                    if destino != origen
                ),
                Fraction(0),
            )
            if total != kemeny_valor:
                kemeny_cierra = False
    if not (
        dos_vias_cierra
        and recurrencia_cierra
        and conmutacion_cierra
        and kemeny_cierra
        and resistencia_simetrica
    ):
        raise ValueError("los tiempos de impacto del anillo 40 no cierran")

    def _par(valor: Fraction) -> List[int]:
        return [valor.numerator, valor.denominator]

    return {
        "hitting_componentes": [
            list(componente) for componente in componentes
        ],
        "hitting_pares": [
            [origen, destino] for origen, destino in pares
        ],
        "hitting_valores": [_par(valor) for valor in hitting],
        "hitting_conmutaciones": [_par(valor) for valor in conmutaciones],
        "hitting_resistencias": [_par(valor) for valor in resistencias],
        "hitting_faraday": [_par(valor) for valor in faraday],
        "hitting_kemenys": [_par(valor) for valor in kemenys],
        "hitting_dos_vias_cierra": dos_vias_cierra,
        "hitting_recurrencia_cierra": recurrencia_cierra,
        "hitting_conmutacion_cierra": conmutacion_cierra,
        "hitting_kemeny_cierra": kemeny_cierra,
        "hitting_resistencia_simetrica": resistencia_simetrica,
    }


def _sturm_normalizado_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    kemenys: List[Fraction] = []
    inferiores: List[Fraction] = []
    superiores: List[Fraction] = []
    raices_inferiores: List[int] = []
    raices_entre: List[int] = []
    igualdades: List[bool] = []
    degenerados: List[bool] = []
    enumeradas: List[bool] = []
    conductancias: List[Fraction] = []
    cheegers_inferiores: List[Fraction] = []
    cheegers_superiores: List[Fraction] = []
    raices_cheeger_inferiores: List[int] = []
    raices_cheeger: List[int] = []
    sandwich_cierra = True
    cheeger_cierra = True
    igualdad_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        completo = len(locales) == tamano * (tamano - 1) // 2
        reducido: Tuple[int, ...] = tuple()
        if tamano <= 1:
            kemeny = Fraction(0)
            inferior = Fraction(0)
            superior = Fraction(0)
            antes_inferior = 0
            entre = 0
            igualdad = True
            degenerado = True
            enumerada = False
            conductancia = Fraction(0)
            cheeger_inferior = Fraction(0)
            cheeger_superior = Fraction(0)
            antes_cheeger = 0
            entre_cheeger = 0
        else:
            kemeny, _constante = _kemeny_de_componente(
                pseudo, grados, componente
            )
            reducido = _reducido_normalizado_dict(
                laplaciano, [grados[vertice] for vertice in componente]
            )
            inferior = Fraction(1) / kemeny
            superior = Fraction(tamano - 1) / kemeny
            antes_inferior = _raices_hasta_dict(reducido, inferior)
            entre = _raices_hasta_dict(reducido, superior) - antes_inferior
            igualdad = (
                _raices_estrictas_dict(reducido, superior) == 0
                and _evaluar_polinomio_dict(
                    [Fraction(valor) for valor in reducido], superior
                )
                == 0
            )
            degenerado = tamano == 2
            enumerada = 2 <= tamano <= 12
            if enumerada:
                conductancia = _conductancia_de_componente_dict(
                    locales, componente
                )
                cheeger_inferior = conductancia * conductancia / 2
                cheeger_superior = 2 * conductancia
                antes_cheeger = _raices_hasta_dict(reducido, cheeger_inferior)
                entre_cheeger = (
                    _raices_hasta_dict(reducido, cheeger_superior)
                    - antes_cheeger
                )
            else:
                conductancia = Fraction(0)
                cheeger_inferior = Fraction(0)
                cheeger_superior = Fraction(0)
                antes_cheeger = 0
                entre_cheeger = 0
        if tamano >= 3:
            if not (antes_inferior == 0 and entre >= 1):
                sandwich_cierra = False
        elif tamano == 2:
            if not (
                inferior == superior
                and _evaluar_polinomio_dict(
                    [Fraction(valor) for valor in reducido], inferior
                )
                == 0
            ):
                sandwich_cierra = False
        if enumerada:
            if not (antes_cheeger == 0 and entre_cheeger >= 1):
                cheeger_cierra = False
        if igualdad != completo:
            igualdad_cierra = False
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        kemenys.append(kemeny)
        inferiores.append(inferior)
        superiores.append(superior)
        raices_inferiores.append(antes_inferior)
        raices_entre.append(entre)
        igualdades.append(igualdad)
        degenerados.append(degenerado)
        enumeradas.append(enumerada)
        conductancias.append(conductancia)
        cheegers_inferiores.append(cheeger_inferior)
        cheegers_superiores.append(cheeger_superior)
        raices_cheeger_inferiores.append(antes_cheeger)
        raices_cheeger.append(entre_cheeger)
    if not (sandwich_cierra and cheeger_cierra and igualdad_cierra):
        raise ValueError("el sandwich del laplaciano normalizado no cierra")

    def _par(valor: Fraction) -> List[int]:
        return [valor.numerator, valor.denominator]

    return {
        "normalizado_componentes": [
            list(componente) for componente in componentes
        ],
        "normalizado_vertices": vertices,
        "normalizado_aristas": cardinalidades,
        "normalizado_kemenys": [_par(valor) for valor in kemenys],
        "normalizado_inferiores": [_par(valor) for valor in inferiores],
        "normalizado_superiores": [_par(valor) for valor in superiores],
        "normalizado_raices_inferiores": raices_inferiores,
        "normalizado_raices_entre": raices_entre,
        "normalizado_igualdades": igualdades,
        "normalizado_degenerados": degenerados,
        "normalizado_enumeradas": enumeradas,
        "normalizado_conductancias": [
            _par(valor) for valor in conductancias
        ],
        "normalizado_cheegers_inferiores": [
            _par(valor) for valor in cheegers_inferiores
        ],
        "normalizado_cheegers_superiores": [
            _par(valor) for valor in cheegers_superiores
        ],
        "normalizado_raices_cheeger_inferiores": (
            raices_cheeger_inferiores
        ),
        "normalizado_raices_cheeger": raices_cheeger,
        "normalizado_sandwich_cierra": sandwich_cierra,
        "normalizado_cheeger_cierra": cheeger_cierra,
        "normalizado_igualdad_cierra": igualdad_cierra,
    }


def _kemeny_platonicos_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    kemenys: List[Fraction] = []
    trazas_inversas: List[Fraction] = []
    regulares: List[bool] = []
    espectrales: List[Fraction] = []
    distancias: List[List[int]] = []
    perfiles: List[List[Fraction]] = []
    minimos: List[Fraction] = []
    maximos: List[Fraction] = []
    medias: List[Fraction] = []
    uniformidades: List[bool] = []
    simetrias: List[bool] = []
    conmutacion_cierra = True
    espectral_cierra = True
    kemeny_cierra = True
    simetria_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        if tamano <= 1:
            kemenys.append(Fraction(0))
            trazas_inversas.append(Fraction(0))
            regulares.append(True)
            espectrales.append(Fraction(0))
            distancias.append([])
            perfiles.append([])
            minimos.append(Fraction(0))
            maximos.append(Fraction(0))
            medias.append(Fraction(0))
            uniformidades.append(True)
            simetrias.append(True)
            continue
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        matriz = _distancias_de_componente_dict(locales, componente)
        numero_aristas = (
            sum(grados[vertice] for vertice in componente) // 2
        )
        kemeny_valor, constante = _kemeny_de_componente(
            pseudo, grados, componente
        )
        if not constante:
            kemeny_cierra = False
        inversa = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        regular = all(
            grados[vertice] == grados[componente[0]]
            for vertice in componente
        )
        espectral = (
            grados[componente[0]] * inversa if regular else Fraction(0)
        )
        if regular and espectral != kemeny_valor:
            espectral_cierra = False
        por_distancia: Dict[int, List[Fraction]] = {}
        valores: List[Fraction] = []
        simetrico = True
        for origen in componente:
            for destino in componente:
                if origen == destino:
                    continue
                valor = _impacto_medio(
                    pseudo, grados, componente, origen, destino
                )
                valores.append(valor)
                distancia = matriz[posicion[origen]][posicion[destino]]
                por_distancia.setdefault(distancia, []).append(valor)
                if valor != _impacto_medio(
                    pseudo, grados, componente, destino, origen
                ):
                    simetrico = False
                resistencia = _resistencia_efectiva(
                    pseudo, origen, destino
                )
                if valor + _impacto_medio(
                    pseudo, grados, componente, destino, origen
                ) != 2 * numero_aristas * resistencia:
                    conmutacion_cierra = False
        uniforme = all(
            all(valor == valores_distancia[0] for valor in valores_distancia)
            for valores_distancia in por_distancia.values()
        )
        claves = sorted(por_distancia)
        perfil = [por_distancia[clave][0] for clave in claves]
        for origen in componente:
            total = sum(
                (
                    Fraction(grados[destino], 2 * numero_aristas)
                    * _impacto_medio(
                        pseudo, grados, componente, origen, destino
                    )
                    for destino in componente
                    if destino != origen
                ),
                Fraction(0),
            )
            if total != kemeny_valor:
                kemeny_cierra = False
        kemenys.append(kemeny_valor)
        trazas_inversas.append(inversa)
        regulares.append(regular)
        espectrales.append(espectral)
        distancias.append(claves)
        perfiles.append(perfil)
        minimos.append(min(valores))
        maximos.append(max(valores))
        medias.append(sum(valores, Fraction(0)) / len(valores))
        uniformidades.append(uniforme)
        simetrias.append(simetrico)
    simetria_cierra = conmutacion_cierra
    if not (
        conmutacion_cierra
        and espectral_cierra
        and kemeny_cierra
        and simetria_cierra
    ):
        raise ValueError("la simetria impacto-resistencia no cierra")

    def _par(valor: Fraction) -> List[int]:
        return [valor.numerator, valor.denominator]

    return {
        "platonicos_componentes": [
            list(componente) for componente in componentes
        ],
        "platonicos_vertices": vertices,
        "platonicos_aristas": cardinalidades,
        "platonicos_kemenys": [_par(valor) for valor in kemenys],
        "platonicos_trazas_inversas": [
            _par(valor) for valor in trazas_inversas
        ],
        "platonicos_regulares": regulares,
        "platonicos_espectrales": [_par(valor) for valor in espectrales],
        "platonicos_distancias": [list(clave) for clave in distancias],
        "platonicos_perfiles": [
            [_par(valor) for valor in componente] for componente in perfiles
        ],
        "platonicos_minimos": [_par(valor) for valor in minimos],
        "platonicos_maximos": [_par(valor) for valor in maximos],
        "platonicos_medias": [_par(valor) for valor in medias],
        "platonicos_uniformidades": uniformidades,
        "platonicos_simetrias": simetrias,
        "platonicos_conmutacion_cierra": conmutacion_cierra,
        "platonicos_espectral_cierra": espectral_cierra,
        "platonicos_kemeny_cierra": kemeny_cierra,
        "platonicos_simetria_cierra": simetria_cierra,
    }


def _rayleigh_arboles_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    arboles: List[int] = []
    contribuciones: List[List[int]] = []
    resistencias: List[List[Fraction]] = []
    trazas: List[Fraction] = []
    cortes: List[List[List[Fraction]]] = []
    determinantes: List[List[Fraction]] = []
    foster_cierra = True
    corte_cierra = True
    menor_cierra = True
    arbol_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        aristas_componente = len(locales)
        vertices.append(tamano)
        cardinalidades.append(aristas_componente)
        if tamano <= 1:
            arboles.append(1)
            contribuciones.append([])
            resistencias.append([])
            trazas.append(Fraction(0))
            cortes.append([])
            determinantes.append([])
            continue
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        incidencia = [[0] * aristas_componente for _ in range(tamano)]
        for columna, (primero, segundo) in enumerate(locales):
            incidencia[posicion[primero]][columna] = -1
            incidencia[posicion[segundo]][columna] = 1
        local_pseudo = [
            [pseudo[primero][segundo] for segundo in componente]
            for primero in componente
        ]
        intermedio = [
            [
                sum(
                    (
                        local_pseudo[fila][paso] * incidencia[paso][columna]
                        for paso in range(tamano)
                    ),
                    Fraction(0),
                )
                for columna in range(aristas_componente)
            ]
            for fila in range(tamano)
        ]
        corte: List[List[Fraction]] = [
            [
                sum(
                    (
                        incidencia[paso][izquierda] * intermedio[paso][derecha]
                        for paso in range(tamano)
                    ),
                    Fraction(0),
                )
                for derecha in range(aristas_componente)
            ]
            for izquierda in range(aristas_componente)
        ]
        for izquierda in range(aristas_componente):
            primero, segundo = locales[izquierda]
            valor = _resistencia_efectiva(pseudo, primero, segundo)
            if corte[izquierda][izquierda] != valor:
                corte_cierra = False
        for izquierda in range(aristas_componente):
            for derecha in range(izquierda + 1, aristas_componente):
                if corte[izquierda][derecha] != corte[derecha][izquierda]:
                    corte_cierra = False
                u1, v1 = locales[izquierda]
                u2, v2 = locales[derecha]
                expandido = (
                    local_pseudo[posicion[u1]][posicion[u2]]
                    - local_pseudo[posicion[u1]][posicion[v2]]
                    - local_pseudo[posicion[v1]][posicion[u2]]
                    + local_pseudo[posicion[v1]][posicion[v2]]
                )
                if expandido != corte[izquierda][derecha]:
                    corte_cierra = False
        total = _arboles_de_componente_dict(locales, componente)
        if total <= 0:
            raise ValueError("una componente conexa no tiene arboles")
        menos: List[int] = []
        aportes: List[int] = []
        probabilidades: List[Fraction] = []
        for borrada in range(aristas_componente):
            filtradas = [
                arista
                for posicion_arista, arista in enumerate(locales)
                if posicion_arista != borrada
            ]
            restantes = _arboles_de_componente_dict(filtradas, componente)
            menos.append(restantes)
            aportes.append(total - restantes)
            probabilidad = Fraction(total - restantes, total)
            primero, segundo = locales[borrada]
            if probabilidad != _resistencia_efectiva(
                pseudo, primero, segundo
            ):
                arbol_cierra = False
            probabilidades.append(probabilidad)
        menores: List[Fraction] = []
        for izquierda in range(aristas_componente):
            for derecha in range(izquierda + 1, aristas_componente):
                filtradas = [
                    arista
                    for posicion_arista, arista in enumerate(locales)
                    if posicion_arista not in (izquierda, derecha)
                ]
                ambas = _arboles_de_componente_dict(filtradas, componente)
                con_ambas = total - menos[izquierda] - menos[derecha] + ambas
                determinante = Fraction(con_ambas, total)
                producto = (
                    probabilidades[izquierda] * probabilidades[derecha]
                )
                cuadrado = corte[izquierda][derecha] ** 2
                if determinante != producto - cuadrado:
                    arbol_cierra = False
                if determinante < 0 or determinante > producto:
                    menor_cierra = False
                if (determinante == producto) != (
                    corte[izquierda][derecha] == 0
                ):
                    menor_cierra = False
                menores.append(determinante)
        traza = sum(probabilidades, Fraction(0))
        if traza != Fraction(tamano - 1):
            foster_cierra = False
        if sum(aportes) != (tamano - 1) * total:
            foster_cierra = False
        arboles.append(total)
        contribuciones.append(aportes)
        resistencias.append(probabilidades)
        trazas.append(traza)
        cortes.append(corte)
        determinantes.append(menores)
    if not (
        foster_cierra and corte_cierra and menor_cierra and arbol_cierra
    ):
        raise ValueError("la correlacion de Rayleigh no cierra")

    def _par(valor: Fraction) -> List[int]:
        return [valor.numerator, valor.denominator]

    return {
        "rayleigh_componentes": [
            list(componente) for componente in componentes
        ],
        "rayleigh_vertices": vertices,
        "rayleigh_aristas": cardinalidades,
        "rayleigh_arboles": arboles,
        "rayleigh_contribuciones": contribuciones,
        "rayleigh_resistencias": [
            [_par(valor) for valor in componente]
            for componente in resistencias
        ],
        "rayleigh_trazas": [_par(valor) for valor in trazas],
        "rayleigh_cortes": [
            [[_par(valor) for valor in fila] for fila in matriz]
            for matriz in cortes
        ],
        "rayleigh_determinantes": [
            [_par(valor) for valor in componente]
            for componente in determinantes
        ],
        "rayleigh_foster_cierra": foster_cierra,
        "rayleigh_corte_cierra": corte_cierra,
        "rayleigh_menor_cierra": menor_cierra,
        "rayleigh_arbol_cierra": arbol_cierra,
    }


def _tetali_biarmonico_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    cuadrado = _cuadrado_de_la_pseudo(pseudo)
    vertices: List[int] = []
    cardinalidades: List[int] = []
    asimetrias: List[List[Fraction]] = []
    identidades: List[List[Fraction]] = []
    trazas: List[Fraction] = []
    trazas_cuadradas: List[Fraction] = []
    mitades: List[Fraction] = []
    inferiores: List[Fraction] = []
    superiores: List[Fraction] = []
    degenerados: List[bool] = []
    igualdades: List[bool] = []
    regulares: List[bool] = []
    simetricas: List[bool] = []
    diagonales_constantes: List[bool] = []
    tetali_cierra = True
    biarmonico_cierra = True
    sandwich_cierra = True
    estricto_cierra = True
    igualdad_cierra = True
    simetria_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        if tamano <= 1:
            asimetrias.append([])
            identidades.append([])
            trazas.append(Fraction(0))
            trazas_cuadradas.append(Fraction(0))
            mitades.append(Fraction(0))
            inferiores.append(Fraction(0))
            superiores.append(Fraction(0))
            degenerados.append(True)
            igualdades.append(False)
            regulares.append(True)
            simetricas.append(True)
            diagonales_constantes.append(True)
            continue
        asimetria_local: List[Fraction] = []
        identidad_local: List[Fraction] = []
        for origen in componente:
            for destino in componente:
                if origen == destino:
                    continue
                izquierda = _impacto_medio(
                    pseudo, grados, componente, origen, destino
                ) - _impacto_medio(
                    pseudo, grados, componente, destino, origen
                )
                derecha = sum(
                    (
                        Fraction(grados[intermedio])
                        * (
                            _resistencia_efectiva(
                                pseudo, destino, intermedio
                            )
                            - _resistencia_efectiva(
                                pseudo, origen, intermedio
                            )
                        )
                        for intermedio in componente
                    ),
                    Fraction(0),
                )
                if izquierda != derecha:
                    tetali_cierra = False
                asimetria_local.append(izquierda)
                identidad_local.append(derecha)
        traza = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        traza_cuadrada = sum(
            (cuadrado[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        mitad = Fraction(0)
        for origen in componente:
            for destino in componente:
                mitad += sum(
                    (
                        (
                            pseudo[intermedio][origen]
                            - pseudo[intermedio][destino]
                        )
                        ** 2
                        for intermedio in componente
                    ),
                    Fraction(0),
                )
        mitad = mitad / 2
        if mitad != tamano * traza_cuadrada:
            biarmonico_cierra = False
        inferior = (
            traza * traza / Fraction(tamano - 1)
            if tamano >= 2
            else Fraction(0)
        )
        superior = traza * traza
        degenerado = tamano < 3
        igualdad = traza_cuadrada == inferior
        simple = len(locales) == len(
            {
                (min(primero, segundo), max(primero, segundo))
                for primero, segundo in locales
            }
        )
        completo = simple and len(locales) == tamano * (tamano - 1) // 2
        if not degenerado:
            if not (inferior <= traza_cuadrada < superior):
                sandwich_cierra = False
            if simple and (igualdad != completo):
                igualdad_cierra = False
            if not (traza_cuadrada < superior):
                estricto_cierra = False
        regular = all(
            grados[vertice] == grados[componente[0]]
            for vertice in componente
        )
        diagonal_constante = (
            len({pseudo[vertice][vertice] for vertice in componente}) == 1
        )
        simetrico = all(valor == 0 for valor in asimetria_local)
        if regular and (simetrico != diagonal_constante):
            simetria_cierra = False
        asimetrias.append(asimetria_local)
        identidades.append(identidad_local)
        trazas.append(traza)
        trazas_cuadradas.append(traza_cuadrada)
        mitades.append(mitad)
        inferiores.append(inferior)
        superiores.append(superior)
        degenerados.append(degenerado)
        igualdades.append(igualdad)
        regulares.append(regular)
        simetricas.append(simetrico)
        diagonales_constantes.append(diagonal_constante)
    if not (
        tetali_cierra
        and biarmonico_cierra
        and sandwich_cierra
        and estricto_cierra
        and igualdad_cierra
        and simetria_cierra
    ):
        raise ValueError("la asimetria biarmonica no cierra")

    def _par(valor: Fraction) -> List[int]:
        return [valor.numerator, valor.denominator]

    return {
        "tetali_componentes": [
            list(componente) for componente in componentes
        ],
        "tetali_vertices": vertices,
        "tetali_aristas": cardinalidades,
        "tetali_asimetrias": [
            [_par(valor) for valor in componente]
            for componente in asimetrias
        ],
        "tetali_identidades": [
            [_par(valor) for valor in componente]
            for componente in identidades
        ],
        "tetali_trazas": [_par(valor) for valor in trazas],
        "tetali_trazas_cuadradas": [
            _par(valor) for valor in trazas_cuadradas
        ],
        "tetali_mitades": [_par(valor) for valor in mitades],
        "tetali_inferiores": [_par(valor) for valor in inferiores],
        "tetali_superiores": [_par(valor) for valor in superiores],
        "tetali_degenerados": degenerados,
        "tetali_igualdades": igualdades,
        "tetali_regulares": regulares,
        "tetali_simetricas": simetricas,
        "tetali_diagonales_constantes": diagonales_constantes,
        "tetali_tetali_cierra": tetali_cierra,
        "tetali_biarmonico_cierra": biarmonico_cierra,
        "tetali_sandwich_cierra": sandwich_cierra,
        "tetali_estricto_cierra": estricto_cierra,
        "tetali_igualdad_cierra": igualdad_cierra,
        "tetali_simetria_cierra": simetria_cierra,
    }


def _perfil_distancia_regular_dict(
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    matriz: Sequence[Sequence[int]],
    base: int,
    posicion: Dict[int, int],
) -> Tuple[int, List[int], List[List[Tuple[int, int, int]]]]:
    distancia_maxima = max(matriz[posicion[base]])
    capas = [0] * (distancia_maxima + 1)
    for vertice in componente:
        capas[matriz[posicion[base]][posicion[vertice]]] += 1
    triples: List[List[Tuple[int, int, int]]] = []
    for nivel in range(distancia_maxima + 1):
        conjunto: List[Tuple[int, int, int]] = []
        for vertice in componente:
            if matriz[posicion[base]][posicion[vertice]] != nivel:
                continue
            atras = 0
            igual = 0
            adelante = 0
            for vecino in componente:
                if vecino == vertice:
                    continue
                multiplicidad = sum(
                    1
                    for primero, segundo in locales
                    if (primero, segundo)
                    in ((vertice, vecino), (vecino, vertice))
                )
                if multiplicidad == 0:
                    continue
                distancia = matriz[posicion[base]][posicion[vecino]]
                if distancia == nivel - 1:
                    atras += multiplicidad
                elif distancia == nivel:
                    igual += multiplicidad
                elif distancia == nivel + 1:
                    adelante += multiplicidad
                else:
                    adelante += 1000 * multiplicidad
            conjunto.append((atras, igual, adelante))
        triples.append(conjunto)
    return distancia_maxima, capas, triples


def _distancia_regular_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    diametros: List[int] = []
    capas_publicadas: List[List[int]] = []
    intersecciones_b: List[List[int]] = []
    intersecciones_c: List[List[int]] = []
    adyacencias_a: List[List[int]] = []
    resistencias_capa: List[List[Fraction]] = []
    impactos_capa: List[List[Fraction]] = []
    deltas_publicados: List[List[Fraction]] = []
    recurrencias: List[List[Fraction]] = []
    objetivos: List[List[Fraction]] = []
    regulares: List[bool] = []
    uniformidades_resistencia: List[List[bool]] = []
    uniformidades_impacto: List[List[bool]] = []
    regular_cierra = True
    recurrencia_cierra = True
    radial_cierra = True
    estructura_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        if tamano <= 1:
            diametros.append(0)
            capas_publicadas.append([tamano])
            intersecciones_b.append([0])
            intersecciones_c.append([0])
            adyacencias_a.append([0])
            resistencias_capa.append([Fraction(0)])
            impactos_capa.append([Fraction(0)])
            deltas_publicados.append([])
            recurrencias.append([])
            objetivos.append([])
            regulares.append(True)
            uniformidades_resistencia.append([True])
            uniformidades_impacto.append([True])
            continue
        matriz = _distancias_de_componente_dict(locales, componente)
        perfiles = [
            _perfil_distancia_regular_dict(
                locales, componente, matriz, base, posicion
            )
            for base in componente
        ]
        diametro, capas, triples = perfiles[0]
        regular = True
        for otro_diametro, otras_capas, otros_triples in perfiles:
            if otro_diametro != diametro or otras_capas != capas:
                regular = False
                continue
            for nivel in range(diametro + 1):
                if len(set(otros_triples[nivel])) > 1:
                    regular = False
        if sum(capas) != tamano:
            estructura_cierra = False
        interseccion_c: List[int] = []
        interseccion_a: List[int] = []
        interseccion_b: List[int] = []
        for nivel in range(diametro + 1):
            valores = set(triples[nivel])
            if len(valores) == 1:
                atras, igual, adelante = next(iter(valores))
            else:
                atras = igual = adelante = -1
            interseccion_c.append(atras)
            interseccion_a.append(igual)
            interseccion_b.append(adelante)
        if regular:
            grado = grados[componente[0]]
            if interseccion_b[0] != grado:
                estructura_cierra = False
            if interseccion_c[0] != 0 or interseccion_a[0] != 0:
                estructura_cierra = False
            if diametro >= 1 and interseccion_c[1] != 1:
                estructura_cierra = False
            if interseccion_b[diametro] != 0:
                estructura_cierra = False
            for nivel in range(diametro + 1):
                if (
                    interseccion_c[nivel]
                    + interseccion_a[nivel]
                    + interseccion_b[nivel]
                    != grado
                ):
                    estructura_cierra = False
        resistencias_nivel: List[Fraction] = []
        impactos_nivel: List[Fraction] = []
        uniforme_resistencia: List[bool] = []
        uniforme_impacto: List[bool] = []
        for nivel in range(diametro + 1):
            valores_resistencia: List[Fraction] = []
            valores_impacto: List[Fraction] = []
            for origen in componente:
                for destino in componente:
                    if origen == destino:
                        continue
                    if matriz[posicion[origen]][posicion[destino]] != nivel:
                        continue
                    valores_resistencia.append(
                        _resistencia_efectiva(pseudo, origen, destino)
                    )
                    valores_impacto.append(
                        _impacto_medio(
                            pseudo, grados, componente, origen, destino
                        )
                    )
            if valores_resistencia:
                uniforme_r = len(set(valores_resistencia)) == 1
                uniforme_h = len(set(valores_impacto)) == 1
                resistencia = (
                    valores_resistencia[0]
                    if uniforme_r
                    else sum(valores_resistencia, Fraction(0))
                    / len(valores_resistencia)
                )
                impacto = (
                    valores_impacto[0]
                    if uniforme_h
                    else sum(valores_impacto, Fraction(0))
                    / len(valores_impacto)
                )
            else:
                uniforme_r = True
                uniforme_h = True
                resistencia = Fraction(0)
                impacto = Fraction(0)
            resistencias_nivel.append(resistencia)
            impactos_nivel.append(impacto)
            uniforme_resistencia.append(uniforme_r)
            uniforme_impacto.append(uniforme_h)
        deltas_nivel = [
            resistencias_nivel[nivel + 1] - resistencias_nivel[nivel]
            for nivel in range(diametro)
        ]
        recurrencia_nivel: List[Fraction] = []
        objetivo_nivel: List[Fraction] = []
        for nivel in range(1, diametro):
            valor = (
                interseccion_c[nivel] * deltas_nivel[nivel - 1]
                - interseccion_b[nivel] * deltas_nivel[nivel]
            )
            recurrencia_nivel.append(valor)
            objetivo_nivel.append(Fraction(2, tamano))
            if regular and valor != Fraction(2, tamano):
                recurrencia_cierra = False
        if regular:
            if not all(uniforme_resistencia) or not all(uniforme_impacto):
                recurrencia_cierra = False
            if (
                diametro >= 1
                and resistencias_nivel[1] != Fraction(tamano - 1, len(locales))
            ):
                radial_cierra = False
        if not regular:
            regular_cierra = False
        diametros.append(diametro)
        capas_publicadas.append(capas)
        intersecciones_b.append(interseccion_b)
        intersecciones_c.append(interseccion_c)
        adyacencias_a.append(interseccion_a)
        resistencias_capa.append(resistencias_nivel)
        impactos_capa.append(impactos_nivel)
        deltas_publicados.append(deltas_nivel)
        recurrencias.append(recurrencia_nivel)
        objetivos.append(objetivo_nivel)
        regulares.append(regular)
        uniformidades_resistencia.append(uniforme_resistencia)
        uniformidades_impacto.append(uniforme_impacto)
    if not estructura_cierra:
        raise ValueError("la estructura distancia-regular no cierra")
    if regular_cierra and not recurrencia_cierra:
        raise ValueError("la recurrencia radial no cierra")
    if regular_cierra and not radial_cierra:
        raise ValueError("la semilla radial no cierra")

    def _par(valor: Fraction) -> List[int]:
        return [valor.numerator, valor.denominator]

    return {
        "distancia_componentes": [
            list(componente) for componente in componentes
        ],
        "distancia_vertices": vertices,
        "distancia_aristas": cardinalidades,
        "distancia_diametros": diametros,
        "distancia_capas": capas_publicadas,
        "distancia_intersecciones_b": intersecciones_b,
        "distancia_intersecciones_c": intersecciones_c,
        "distancia_adyacencias_a": adyacencias_a,
        "distancia_resistencias_capa": [
            [_par(valor) for valor in componente]
            for componente in resistencias_capa
        ],
        "distancia_impactos_capa": [
            [_par(valor) for valor in componente]
            for componente in impactos_capa
        ],
        "distancia_deltas": [
            [_par(valor) for valor in componente]
            for componente in deltas_publicados
        ],
        "distancia_recurrencias": [
            [_par(valor) for valor in componente]
            for componente in recurrencias
        ],
        "distancia_objetivos": [
            [_par(valor) for valor in componente]
            for componente in objetivos
        ],
        "distancia_regulares": regulares,
        "distancia_uniformidades_resistencia": uniformidades_resistencia,
        "distancia_uniformidades_impacto": uniformidades_impacto,
        "distancia_regular_cierra": regular_cierra,
        "distancia_recurrencia_cierra": recurrencia_cierra,
        "distancia_radial_cierra": radial_cierra,
        "distancia_estructura_cierra": estructura_cierra,
    }


def _kirchhoff_menor_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    arboles: List[int] = []
    cofactores: List[int] = []
    dos_forestales: List[int] = []
    trazas: List[Fraction] = []
    resistencias: List[Fraction] = []
    caracteristicas: List[int] = []
    menor_cierra = True
    traza_cierra = True
    dos_forestal_cierra = True
    resistencia_cierra = True
    caracteristica_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        if tamano <= 1:
            arboles.append(1)
            cofactores.append(1)
            dos_forestales.append(0)
            trazas.append(Fraction(0))
            resistencias.append(Fraction(0))
            caracteristicas.append(0)
            continue
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        arbol = _arboles_de_componente_dict(locales, componente)
        suma_cofactores = 0
        for borrado in range(tamano):
            filas = [fila for fila in range(tamano) if fila != borrado]
            cofactor = _determinante_entero(
                [
                    [laplaciano[fila][columna] for columna in filas]
                    for fila in filas
                ]
            )
            if cofactor != arbol:
                menor_cierra = False
            suma_cofactores += cofactor
        pares = [
            (primero, segundo)
            for primero in range(tamano)
            for segundo in range(primero + 1, tamano)
        ]
        dos = 0
        for primero, segundo in pares:
            filas = [
                fila
                for fila in range(tamano)
                if fila not in (primero, segundo)
            ]
            dos += _determinante_entero(
                [
                    [laplaciano[fila][columna] for columna in filas]
                    for fila in filas
                ]
            )
        traza = Fraction(dos, suma_cofactores)
        resistencia = sum(
            (
                _resistencia_efectiva(
                    pseudo, componente[primero], componente[segundo]
                )
                for primero, segundo in pares
            ),
            Fraction(0),
        )
        traza_directa = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        matriz_poli: List[List[Tuple[int, ...]]] = []
        for fila in range(tamano):
            renglon: List[Tuple[int, ...]] = []
            for columna in range(tamano):
                if fila == columna:
                    renglon.append((-laplaciano[fila][columna], 1))
                else:
                    renglon.append((-laplaciano[fila][columna],))
            matriz_poli.append(renglon)
        polinomio = _determinante_polinomio(matriz_poli)
        caracteristica = (
            polinomio[2] * (-1 if (tamano - 2) % 2 else 1)
            if len(polinomio) > 2
            else 0
        )
        if suma_cofactores != tamano * arbol:
            menor_cierra = False
        if traza != traza_directa:
            traza_cierra = False
        if dos != arbol * resistencia:
            dos_forestal_cierra = False
        if resistencia != tamano * traza_directa:
            resistencia_cierra = False
        if caracteristica != dos:
            caracteristica_cierra = False
        arboles.append(arbol)
        cofactores.append(suma_cofactores)
        dos_forestales.append(dos)
        trazas.append(traza)
        resistencias.append(resistencia)
        caracteristicas.append(caracteristica)
    if not (
        menor_cierra
        and traza_cierra
        and dos_forestal_cierra
        and resistencia_cierra
        and caracteristica_cierra
    ):
        raise ValueError("los cofactores de Kirchhoff no cierran")
    return {
        "menor_componentes": [
            list(componente) for componente in componentes
        ],
        "menor_vertices": vertices,
        "menor_aristas": cardinalidades,
        "menor_arboles": arboles,
        "menor_cofactores": cofactores,
        "menor_dos_forestales": dos_forestales,
        "menor_trazas": [
            [valor.numerator, valor.denominator] for valor in trazas
        ],
        "menor_resistencias": [
            [valor.numerator, valor.denominator] for valor in resistencias
        ],
        "menor_caracteristicas": caracteristicas,
        "menor_cofactor_cierra": menor_cierra,
        "menor_traza_cierra": traza_cierra,
        "menor_dos_forestal_cierra": dos_forestal_cierra,
        "menor_resistencia_cierra": resistencia_cierra,
        "menor_caracteristica_cierra": caracteristica_cierra,
    }


def _energia_dirichlet_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    diametros: List[int] = []
    capas_publicadas: List[List[int]] = []
    pares_capa: List[List[int]] = []
    energias_capa: List[List[Fraction]] = []
    resistencias_capa: List[List[Fraction]] = []
    uniformidades_energia: List[List[bool]] = []
    uniformidades_resistencia: List[List[bool]] = []
    armonicas: List[bool] = []
    extensiones: List[bool] = []
    dirichlet: List[bool] = []
    conductancias: List[bool] = []
    variacionales: List[bool] = []
    armonica_cierra = True
    extension_cierra = True
    dirichlet_cierra = True
    conductancia_cierra = True
    variacional_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        if tamano <= 1:
            diametros.append(0)
            capas_publicadas.append([tamano])
            pares_capa.append([0])
            energias_capa.append([Fraction(0)])
            resistencias_capa.append([Fraction(0)])
            uniformidades_energia.append([True])
            uniformidades_resistencia.append([True])
            armonicas.append(True)
            extensiones.append(True)
            dirichlet.append(True)
            conductancias.append(True)
            variacionales.append(True)
            continue
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        matriz = _distancias_de_componente_dict(locales, componente)
        diametro = max(max(fila) for fila in matriz)
        capas = [0] * (diametro + 1)
        for vertice in componente:
            capas[matriz[0][posicion[vertice]]] += 1
        vecinos: Dict[int, List[int]] = {vertice: [] for vertice in componente}
        for izquierda, derecha in locales:
            vecinos[izquierda].append(derecha)
            vecinos[derecha].append(izquierda)
        armonica = True
        extension = True
        dirichlet_local = True
        conductancia = True
        variacional = True
        energias: List[List[Fraction]] = [[] for _ in range(diametro + 1)]
        resistencias: List[List[Fraction]] = [
            [] for _ in range(diametro + 1)
        ]
        for primero in range(tamano):
            for segundo in range(primero + 1, tamano):
                origen = componente[primero]
                destino = componente[segundo]
                resistencia = _resistencia_efectiva(pseudo, origen, destino)
                nivel = matriz[primero][segundo]
                corrimiento = (
                    pseudo[origen][origen] - pseudo[origen][destino]
                ) / resistencia
                valores: Dict[int, Fraction] = {}
                for vertice in componente:
                    valores[vertice] = (
                        pseudo[vertice][origen] - pseudo[vertice][destino]
                    ) / resistencia + 1 - corrimiento
                if valores[origen] != 1 or valores[destino] != 0:
                    extension = False
                for vertice in componente:
                    if vertice in (origen, destino):
                        continue
                    residual = Fraction(len(vecinos[vertice])) * valores[vertice]
                    for vecino in vecinos[vertice]:
                        residual -= valores[vecino]
                    if residual != 0:
                        armonica = False
                energia = sum(
                    (
                        (valores[izquierda] - valores[derecha]) ** 2
                        for izquierda, derecha in locales
                    ),
                    Fraction(0),
                )
                if energia * resistencia != 1:
                    dirichlet_local = False
                corrientes: Dict[int, Fraction] = {}
                for vertice in componente:
                    corrientes[vertice] = (
                        pseudo[vertice][origen] - pseudo[vertice][destino]
                    )
                energia_corriente = sum(
                    (
                        (corrientes[izquierda] - corrientes[derecha]) ** 2
                        for izquierda, derecha in locales
                    ),
                    Fraction(0),
                )
                if (
                    corrientes[origen] - corrientes[destino] != resistencia
                    or energia_corriente != resistencia
                ):
                    conductancia = False
                if tamano > 2:
                    interior = next(
                        vertice
                        for vertice in componente
                        if vertice not in (origen, destino)
                    )
                    desplazada = sum(
                        (
                            (
                                valores[izquierda]
                                + (1 if izquierda == interior else 0)
                                - valores[derecha]
                                - (1 if derecha == interior else 0)
                            )
                            ** 2
                            for izquierda, derecha in locales
                        ),
                        Fraction(0),
                    )
                    if (
                        desplazada
                        != energia + len(vecinos[interior])
                        or len(vecinos[interior]) <= 0
                    ):
                        variacional = False
                energias[nivel].append(energia)
                resistencias[nivel].append(resistencia)
        sumas_energia = [
            sum(valores_nivel, Fraction(0)) for valores_nivel in energias
        ]
        sumas_resistencia = [
            sum(valores_nivel, Fraction(0)) for valores_nivel in resistencias
        ]
        conteos = [len(valores_nivel) for valores_nivel in resistencias]
        uniforme_energia = [
            len(set(valores_nivel)) <= 1 for valores_nivel in energias
        ]
        uniforme_resistencia = [
            len(set(valores_nivel)) <= 1 for valores_nivel in resistencias
        ]
        if not armonica:
            armonica_cierra = False
        if not extension:
            extension_cierra = False
        if not dirichlet_local:
            dirichlet_cierra = False
        if not conductancia:
            conductancia_cierra = False
        if not variacional:
            variacional_cierra = False
        diametros.append(diametro)
        capas_publicadas.append(capas)
        pares_capa.append(conteos)
        energias_capa.append(sumas_energia)
        resistencias_capa.append(sumas_resistencia)
        uniformidades_energia.append(uniforme_energia)
        uniformidades_resistencia.append(uniforme_resistencia)
        armonicas.append(armonica)
        extensiones.append(extension)
        dirichlet.append(dirichlet_local)
        conductancias.append(conductancia)
        variacionales.append(variacional)
    if not (
        armonica_cierra
        and extension_cierra
        and dirichlet_cierra
        and conductancia_cierra
        and variacional_cierra
    ):
        raise ValueError("el principio de Dirichlet no cierra")
    return {
        "dirichlet_componentes": [
            list(componente) for componente in componentes
        ],
        "dirichlet_vertices": vertices,
        "dirichlet_aristas": cardinalidades,
        "dirichlet_diametros": diametros,
        "dirichlet_capas": capas_publicadas,
        "dirichlet_pares_capa": pares_capa,
        "dirichlet_energias_capa": [
            [[valor.numerator, valor.denominator] for valor in componente]
            for componente in energias_capa
        ],
        "dirichlet_resistencias_capa": [
            [[valor.numerator, valor.denominator] for valor in componente]
            for componente in resistencias_capa
        ],
        "dirichlet_uniformidades_energia": uniformidades_energia,
        "dirichlet_uniformidades_resistencia": uniformidades_resistencia,
        "dirichlet_armonicas": armonicas,
        "dirichlet_extensiones": extensiones,
        "dirichlet_dirichlet": dirichlet,
        "dirichlet_conductancias": conductancias,
        "dirichlet_variacionales": variacionales,
        "dirichlet_armonica_cierra": armonica_cierra,
        "dirichlet_extension_cierra": extension_cierra,
        "dirichlet_dirichlet_cierra": dirichlet_cierra,
        "dirichlet_conductancia_cierra": conductancia_cierra,
        "dirichlet_variacional_cierra": variacional_cierra,
    }


def _arboles_platonicos_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    clases: List[str] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    arboles: List[int] = []
    diametros: List[int] = []
    capas_publicadas: List[List[int]] = []
    pares_capa: List[List[int]] = []
    forestales_capa: List[List[int]] = []
    resistencias_capa: List[List[Fraction]] = []
    borde_forestal: List[int] = []
    borde_resistencia: List[Fraction] = []
    dos_forestales: List[int] = []
    uniformidades_forestal: List[List[bool]] = []
    uniformidades_resistencia: List[List[bool]] = []
    pares_publicados: List[List[int]] = []
    forestal_cierra = True
    dos_forestal_cierra = True
    uniformidad_cierra = True
    tau_dual_cierra = True
    borde_dual_cierra = True
    arbol_dual_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        if tamano <= 1:
            clases.append("otro")
            arboles.append(1)
            diametros.append(0)
            capas_publicadas.append([tamano])
            pares_capa.append([0])
            forestales_capa.append([0])
            resistencias_capa.append([Fraction(0)])
            borde_forestal.append(0)
            borde_resistencia.append(Fraction(0))
            dos_forestales.append(0)
            uniformidades_forestal.append([True])
            uniformidades_resistencia.append([True])
            pares_publicados.append([0, 0])
            continue
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        arbol = _arboles_de_componente_dict(locales, componente)
        clases.append(
            _CLASES_PLATONICAS_DICT.get((tamano, len(locales), arbol), "otro")
        )
        matriz = _distancias_de_componente_dict(locales, componente)
        diametro = max(max(fila) for fila in matriz)
        capas = [0] * (diametro + 1)
        for vertice in componente:
            capas[matriz[0][posicion[vertice]]] += 1
        forestal_nivel = [0] * (diametro + 1)
        resistencia_nivel = [Fraction(0)] * (diametro + 1)
        conteo_nivel = [0] * (diametro + 1)
        valores_forestal: List[List[int]] = [
            [] for _ in range(diametro + 1)
        ]
        valores_resistencia: List[List[Fraction]] = [
            [] for _ in range(diametro + 1)
        ]
        pares = [
            (primero, segundo)
            for primero in range(tamano)
            for segundo in range(primero + 1, tamano)
        ]
        for primero, segundo in pares:
            filas = [
                fila
                for fila in range(tamano)
                if fila not in (primero, segundo)
            ]
            menor = _determinante_entero(
                [
                    [laplaciano[fila][columna] for columna in filas]
                    for fila in filas
                ]
            )
            resistencia = _resistencia_efectiva(
                pseudo, componente[primero], componente[segundo]
            )
            nivel = matriz[primero][segundo]
            forestal_nivel[nivel] += menor
            resistencia_nivel[nivel] += resistencia
            conteo_nivel[nivel] += 1
            valores_forestal[nivel].append(menor)
            valores_resistencia[nivel].append(resistencia)
            if menor != arbol * resistencia:
                forestal_cierra = False
        dos = sum(forestal_nivel)
        traza_directa = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        if dos != tamano * arbol * traza_directa:
            dos_forestal_cierra = False
        uniforme_forestal = [
            len(set(valores_nivel)) <= 1
            for valores_nivel in valores_forestal
        ]
        uniforme_resistencia = [
            len(set(valores_nivel)) <= 1
            for valores_nivel in valores_resistencia
        ]
        if not all(uniforme_forestal) or not all(uniforme_resistencia):
            uniformidad_cierra = False
        arboles.append(arbol)
        diametros.append(diametro)
        capas_publicadas.append(capas)
        pares_capa.append(conteo_nivel)
        forestales_capa.append(forestal_nivel)
        resistencias_capa.append(resistencia_nivel)
        borde_forestal.append(forestal_nivel[1] if diametro >= 1 else 0)
        borde_resistencia.append(
            resistencia_nivel[1] if diametro >= 1 else Fraction(0)
        )
        dos_forestales.append(dos)
        uniformidades_forestal.append(uniforme_forestal)
        uniformidades_resistencia.append(uniforme_resistencia)
        pares_publicados.append([len(pares), diametro])
    ubicacion: Dict[str, int] = {}
    for indice, clase in enumerate(clases):
        if clase in _DUAL_PLATONICO_DICT and clase not in ubicacion:
            ubicacion[clase] = indice
    for clase, indice in ubicacion.items():
        dual = _DUAL_PLATONICO_DICT[clase]
        if dual not in ubicacion:
            continue
        companero = ubicacion[dual]
        if clase == dual:
            if 2 * borde_forestal[indice] != (
                cardinalidades[indice] * arboles[indice]
            ):
                arbol_dual_cierra = False
            if 2 * borde_resistencia[indice] != cardinalidades[indice]:
                borde_dual_cierra = False
            continue
        if clase > dual:
            continue
        if arboles[indice] != arboles[companero]:
            tau_dual_cierra = False
        if borde_forestal[indice] + borde_forestal[companero] != (
            cardinalidades[indice] * arboles[indice]
        ):
            arbol_dual_cierra = False
        if borde_resistencia[indice] + borde_resistencia[companero] != (
            cardinalidades[indice]
        ):
            borde_dual_cierra = False
    if not (
        forestal_cierra
        and dos_forestal_cierra
        and tau_dual_cierra
        and borde_dual_cierra
        and arbol_dual_cierra
    ):
        raise ValueError("el perfil forestal no cierra")
    return {
        "forestal_componentes": [
            list(componente) for componente in componentes
        ],
        "forestal_clases": clases,
        "forestal_vertices": vertices,
        "forestal_aristas": cardinalidades,
        "forestal_arboles": arboles,
        "forestal_diametros": diametros,
        "forestal_capas": capas_publicadas,
        "forestal_pares_capa": pares_capa,
        "forestal_forestales_capa": forestales_capa,
        "forestal_resistencias_capa": [
            [[valor.numerator, valor.denominator] for valor in componente]
            for componente in resistencias_capa
        ],
        "forestal_borde_forestal": borde_forestal,
        "forestal_borde_resistencia": [
            [valor.numerator, valor.denominator]
            for valor in borde_resistencia
        ],
        "forestal_dos_forestales": dos_forestales,
        "forestal_uniformidades_forestal": uniformidades_forestal,
        "forestal_uniformidades_resistencia": uniformidades_resistencia,
        "forestal_pares": pares_publicados,
        "forestal_forestal_cierra": forestal_cierra,
        "forestal_dos_forestal_cierra": dos_forestal_cierra,
        "forestal_uniformidad_cierra": uniformidad_cierra,
        "forestal_tau_dual_cierra": tau_dual_cierra,
        "forestal_borde_dual_cierra": borde_dual_cierra,
        "forestal_arbol_dual_cierra": arbol_dual_cierra,
    }


def _determinante_racional(
    matriz: Sequence[Sequence[Fraction]],
) -> Fraction:
    """Determinante exacto de una matriz racional (43a)."""

    n = len(matriz)
    if n == 0:
        return Fraction(1)
    trabajo = [[Fraction(valor) for valor in fila] for fila in matriz]
    determinante = Fraction(1)
    for columna in range(n):
        pivote = None
        for fila in range(columna, n):
            if trabajo[fila][columna] != 0:
                pivote = fila
                break
        if pivote is None:
            return Fraction(0)
        if pivote != columna:
            trabajo[columna], trabajo[pivote] = (
                trabajo[pivote],
                trabajo[columna],
            )
            determinante = -determinante
        pivote_valor = trabajo[columna][columna]
        determinante *= pivote_valor
        for fila in range(columna + 1, n):
            if trabajo[fila][columna] != 0:
                factor = trabajo[fila][columna] / pivote_valor
                for columna_actual in range(columna, n):
                    trabajo[fila][columna_actual] -= (
                        factor * trabajo[columna][columna_actual]
                    )
    return determinante


def _cofactor_de_laplaciano_dict(
    matriz: Sequence[Sequence[Fraction]],
) -> Fraction:
    tamano = len(matriz)
    if tamano <= 1:
        return Fraction(1)
    menor = [
        [matriz[fila][columna] for columna in range(tamano - 1)]
        for fila in range(tamano - 1)
    ]
    return _determinante_racional(menor)


def _resistencias_del_reducido_dict(
    matriz: Sequence[Sequence[Fraction]],
) -> List[Fraction]:
    tamano = len(matriz)
    if tamano <= 1:
        return []
    tau = _cofactor_de_laplaciano_dict(matriz)
    valores: List[Fraction] = []
    for primero in range(tamano):
        for segundo in range(primero + 1, tamano):
            conservadas = [
                indice
                for indice in range(tamano)
                if indice not in (primero, segundo)
            ]
            menor = [
                [matriz[fila][columna] for columna in conservadas]
                for fila in conservadas
            ]
            valores.append(_determinante_racional(menor) / tau)
    return valores


def _schur_de_componente_dict(
    laplaciano: Sequence[Sequence[int]], terminales: Sequence[int]
) -> Tuple[List[List[Fraction]], Fraction]:
    tamano = len(laplaciano)
    interior = [
        indice for indice in range(tamano) if indice not in terminales
    ]
    terminales_tabla = [
        [Fraction(laplaciano[i][j]) for j in terminales] for i in terminales
    ]
    if not interior:
        return [list(fila) for fila in terminales_tabla], Fraction(1)
    matriz_ii = [
        [Fraction(laplaciano[i][j]) for j in interior] for i in interior
    ]
    matriz_ti = [
        [Fraction(laplaciano[i][j]) for j in interior] for i in terminales
    ]
    matriz_it = [
        [Fraction(laplaciano[i][j]) for j in terminales] for i in interior
    ]
    inversa = _inversa_racional(matriz_ii)
    ajuste = _producto_racional_dict(
        _producto_racional_dict(matriz_ti, inversa), matriz_it
    )
    reducido = [
        [
            terminales_tabla[i][j] - ajuste[i][j]
            for j in range(len(terminales))
        ]
        for i in range(len(terminales))
    ]
    determinante = Fraction(
        _determinante_entero(
            [[laplaciano[i][j] for j in interior] for i in interior]
        )
    )
    return reducido, determinante


def _reduccion_kron_schur_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    terminales: List[List[int]] = []
    terminales_tres: List[List[int]] = []
    reducidos: List[List[List[List[int]]]] = []
    reducidos_tres: List[List[List[List[int]]]] = []
    resistencias: List[List[List[int]]] = []
    resistencias_tres: List[List[List[int]]] = []
    determinantes: List[List[int]] = []
    determinantes_tres: List[List[int]] = []
    forestales: List[int] = []
    tau_reducido: List[List[int]] = []
    tau_reducido_tres: List[List[int]] = []
    simetria_cierra = True
    anulacion_cierra = True
    negatividad_cierra = True
    resistencia_cierra = True
    forestal_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        arbol = _arboles_de_componente_dict(locales, componente)
        forestales.append(arbol)
        if tamano >= 2:
            elegidas: Tuple[int, ...] = (0, 1)
        elif tamano == 1:
            elegidas = (0,)
        else:
            elegidas = tuple()
        if tamano >= 3:
            elegidas_tres: Tuple[int, ...] = (0, 1, 2)
        else:
            elegidas_tres = tuple()
        reducido, determinante = _schur_de_componente_dict(
            laplaciano, elegidas
        )
        tau = _cofactor_de_laplaciano_dict(reducido)
        valores = _resistencias_del_reducido_dict(reducido)
        directoras: List[Fraction] = []
        for primero in range(len(elegidas)):
            for segundo in range(primero + 1, len(elegidas)):
                directoras.append(
                    _resistencia_efectiva(
                        pseudo,
                        componente[elegidas[primero]],
                        componente[elegidas[segundo]],
                    )
                )
        if tuple(directoras) != tuple(valores):
            resistencia_cierra = False
        if Fraction(arbol) != tau * determinante:
            forestal_cierra = False
        if any(
            reducido[i][j] != reducido[j][i]
            for i in range(len(reducido))
            for j in range(len(reducido))
        ):
            simetria_cierra = False
        if any(sum(fila) != 0 for fila in reducido):
            anulacion_cierra = False
        if any(
            reducido[i][j] > 0
            for i in range(len(reducido))
            for j in range(len(reducido))
            if i != j
        ):
            negatividad_cierra = False
        terminales.append(list(elegidas))
        reducidos.append(
            [
                [
                    [valor.numerator, valor.denominator]
                    for valor in fila
                ]
                for fila in reducido
            ]
        )
        resistencias.append(
            [[valor.numerator, valor.denominator] for valor in valores]
        )
        determinantes.append(
            [determinante.numerator, determinante.denominator]
        )
        tau_reducido.append([tau.numerator, tau.denominator])
        if elegidas_tres:
            reducido_tres, determinante_tres = _schur_de_componente_dict(
                laplaciano, elegidas_tres
            )
            tau_tres = _cofactor_de_laplaciano_dict(reducido_tres)
            valores_tres = _resistencias_del_reducido_dict(reducido_tres)
            directoras_tres: List[Fraction] = []
            for primero in range(len(elegidas_tres)):
                for segundo in range(primero + 1, len(elegidas_tres)):
                    directoras_tres.append(
                        _resistencia_efectiva(
                            pseudo,
                            componente[elegidas_tres[primero]],
                            componente[elegidas_tres[segundo]],
                        )
                    )
            if tuple(directoras_tres) != tuple(valores_tres):
                resistencia_cierra = False
            if Fraction(arbol) != tau_tres * determinante_tres:
                forestal_cierra = False
            if any(
                reducido_tres[i][j] != reducido_tres[j][i]
                for i in range(len(reducido_tres))
                for j in range(len(reducido_tres))
            ):
                simetria_cierra = False
            if any(sum(fila) != 0 for fila in reducido_tres):
                anulacion_cierra = False
            if any(
                reducido_tres[i][j] > 0
                for i in range(len(reducido_tres))
                for j in range(len(reducido_tres))
                if i != j
            ):
                negatividad_cierra = False
            terminales_tres.append(list(elegidas_tres))
            reducidos_tres.append(
                [
                    [
                        [valor.numerator, valor.denominator]
                        for valor in fila
                    ]
                    for fila in reducido_tres
                ]
            )
            resistencias_tres.append(
                [
                    [valor.numerator, valor.denominator]
                    for valor in valores_tres
                ]
            )
            determinantes_tres.append(
                [determinante_tres.numerator, determinante_tres.denominator]
            )
            tau_reducido_tres.append(
                [tau_tres.numerator, tau_tres.denominator]
            )
        else:
            terminales_tres.append([])
            reducidos_tres.append([])
            resistencias_tres.append([])
            determinantes_tres.append([1, 1])
            tau_reducido_tres.append([1, 1])
    if not (
        simetria_cierra
        and anulacion_cierra
        and negatividad_cierra
        and resistencia_cierra
        and forestal_cierra
    ):
        raise ValueError("la reduccion de Kron no cierra")
    return {
        "kron_componentes": [list(componente) for componente in componentes],
        "kron_vertices": vertices,
        "kron_aristas": cardinalidades,
        "kron_terminales": terminales,
        "kron_terminales_tres": terminales_tres,
        "kron_reducidos": reducidos,
        "kron_reducidos_tres": reducidos_tres,
        "kron_resistencias": resistencias,
        "kron_resistencias_tres": resistencias_tres,
        "kron_determinantes": determinantes,
        "kron_determinantes_tres": determinantes_tres,
        "kron_forestales": forestales,
        "kron_tau_reducido": tau_reducido,
        "kron_tau_reducido_tres": tau_reducido_tres,
        "kron_simetria_cierra": simetria_cierra,
        "kron_anulacion_cierra": anulacion_cierra,
        "kron_negatividad_cierra": negatividad_cierra,
        "kron_resistencia_cierra": resistencia_cierra,
        "kron_forestal_cierra": forestal_cierra,
    }


def _cuerdas_de_componente_dict(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> Tuple[int, ...]:
    tamano = len(componente)
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    adyacencia: List[List[Tuple[int, int]]] = [[] for _ in range(tamano)]
    for indice, (primero, segundo) in enumerate(locales):
        adyacencia[posicion[primero]].append((posicion[segundo], indice))
        adyacencia[posicion[segundo]].append((posicion[primero], indice))
    if tamano == 0:
        return tuple()
    arbol: set = set()
    cola = [0]
    visto = {0}
    while cola:
        actual = cola.pop(0)
        for vecino, indice in adyacencia[actual]:
            if vecino in visto:
                continue
            visto.add(vecino)
            arbol.add(indice)
            cola.append(vecino)
    return tuple(
        indice for indice in range(len(locales)) if indice not in arbol
    )


def _foster_ciclos_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    betti_1: List[int] = []
    bosques: List[int] = []
    cuerdas: List[List[int]] = []
    soportes: List[List[List[List[int]]]] = []
    trazas_corte: List[int] = []
    conservaciones: List[bool] = []
    cierres: List[bool] = []
    anulaciones: List[bool] = []
    fijaciones: List[bool] = []
    conservacion_cierra = True
    cierre_cierra = True
    anulacion_cierra = True
    fijacion_cierra = True
    foster_cierra = True
    ortogonalidad_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        cuerdas_componente = _cuerdas_de_componente_dict(
            locales, componente
        )
        cuerdas.append(list(cuerdas_componente))
        betti_1.append(len(locales) - tamano + 1)
        bosques.append(1 if len(cuerdas_componente) == 0 else 0)
        incidencia = _matriz_incidencia_1(locales, num_vertices)
        traspuesta = _traspuesta(incidencia)
        corte = _producto_racional_dict(
            traspuesta, _producto_racional_dict(pseudo, incidencia)
        )
        ciclo = [
            [
                (Fraction(1 if i == j else 0) - corte[i][j])
                for j in range(len(locales))
            ]
            for i in range(len(locales))
        ]
        producto = _producto_racional_dict(incidencia, corte)
        nodal = _producto_racional_dict(producto, traspuesta)
        grados_locales: List[int] = []
        for vertice in componente:
            grados_locales.append(
                sum(
                    1
                    for primero, segundo in locales
                    if primero == vertice or segundo == vertice
                )
            )
        conserva = (
            all(
                nodal[vertice][vertice] == grados_locales[posicion]
                for posicion, vertice in enumerate(componente)
            )
            if locales
            else all(grado == 0 for grado in grados_locales)
        )
        conservaciones.append(conserva)
        if not conserva:
            conservacion_cierra = False
        traza_corte = sum(
            (corte[i][i] for i in range(len(locales))), Fraction(0)
        )
        if traza_corte != tamano - 1:
            foster_cierra = False
        trazas_corte.append(int(traza_corte))
        ciclos = _ciclos_fundamentales_dict(locales, componente)
        cierres_componente: List[bool] = []
        anulaciones_componente: List[bool] = []
        fijaciones_componente: List[bool] = []
        soportes_componente: List[List[List[int]]] = []
        for ciclo_fundamental in ciclos:
            vector = [0] * len(locales)
            for posicion, signo in ciclo_fundamental:
                vector[posicion] = signo
            imagen = [
                sum(
                    (
                        incidencia[fila][columna] * vector[columna]
                        for columna in range(len(locales))
                    ),
                    0,
                )
                for fila in range(num_vertices)
            ]
            corte_imagen = [
                sum(
                    (
                        corte[fila][columna] * vector[columna]
                        for columna in range(len(locales))
                    ),
                    Fraction(0),
                )
                for fila in range(len(locales))
            ]
            ciclo_imagen = [
                sum(
                    (
                        ciclo[fila][columna] * vector[columna]
                        for columna in range(len(locales))
                    ),
                    Fraction(0),
                )
                for fila in range(len(locales))
            ]
            cierra = all(valor == 0 for valor in imagen)
            anula = all(valor == 0 for valor in corte_imagen)
            fija = all(
                ciclo_imagen[fila] == vector[fila]
                for fila in range(len(locales))
            )
            cierres_componente.append(cierra)
            anulaciones_componente.append(anula)
            fijaciones_componente.append(fija)
            if not cierra:
                cierre_cierra = False
            if not anula:
                anulacion_cierra = False
            if not fija:
                fijacion_cierra = False
            soportes_componente.append(
                [
                    [posicion, signo]
                    for posicion, signo in ciclo_fundamental
                ]
            )
        if len(ciclos) != len(cuerdas_componente):
            ortogonalidad_cierra = False
        soportes.append(soportes_componente)
        cierres.extend(cierres_componente)
        anulaciones.extend(anulaciones_componente)
        fijaciones.extend(fijaciones_componente)
    if not (
        conservacion_cierra
        and cierre_cierra
        and anulacion_cierra
        and fijacion_cierra
        and foster_cierra
        and ortogonalidad_cierra
    ):
        raise ValueError("la ortogonalidad de Foster no cierra")
    return {
        "foster_componentes": [
            list(componente) for componente in componentes
        ],
        "foster_vertices": vertices,
        "foster_aristas": cardinalidades,
        "foster_betti_1": betti_1,
        "foster_bosques": bosques,
        "foster_cuerdas": cuerdas,
        "foster_soportes": soportes,
        "foster_trazas_corte": trazas_corte,
        "foster_conservaciones": conservaciones,
        "foster_cierres": cierres,
        "foster_anulaciones": anulaciones,
        "foster_fijaciones": fijaciones,
        "foster_conservacion_cierra": conservacion_cierra,
        "foster_cierre_cierra": cierre_cierra,
        "foster_anulacion_cierra": anulacion_cierra,
        "foster_fijacion_cierra": fijacion_cierra,
        "foster_foster_cierra": foster_cierra,
        "foster_ortogonalidad_cierra": ortogonalidad_cierra,
    }


def _antipodal_espectral_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    clases: List[str] = []
    polinomios: List[List[int]] = []
    grados: List[int] = []
    derivadas: List[int] = []
    forestales: List[int] = []
    capas: List[List[int]] = []
    pares_capa: List[List[int]] = []
    resistencias_capa: List[List[List[int]]] = []
    uniformidades_capa: List[List[bool]] = []
    foster_radial: List[List[int]] = []
    trazas: List[List[int]] = []
    antipodales: List[List[List[int]]] = []
    antipodal_uniforme: List[bool] = []
    espectro_cierra = True
    derivada_cierra = True
    foster_cierra = True
    antipodal_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        matriz: List[List[Tuple[int, ...]]] = []
        for fila in range(tamano):
            actual: List[Tuple[int, ...]] = []
            for columna in range(tamano):
                if fila == columna:
                    actual.append((-laplaciano[fila][columna], 1))
                else:
                    actual.append((-laplaciano[fila][columna],))
            matriz.append(actual)
        polinomio = _determinante_polinomio(matriz)
        arbol = _arboles_de_componente_dict(locales, componente)
        clase = _CLASES_PLATONICAS_DICT.get(
            (tamano, len(locales), arbol), "otro"
        )
        clases.append(clase)
        forestales.append(arbol)
        polinomios.append(list(polinomio))
        grado = len(polinomio) - 1
        grados.append(grado)
        derivada = abs(polinomio[1]) if len(polinomio) > 1 else 0
        derivadas.append(derivada)
        if grado != tamano or polinomio[0] != 0:
            espectro_cierra = False
        if derivada != tamano * arbol:
            derivada_cierra = False
        matriz_distancias = _distancias_de_componente_dict(
            locales, componente
        )
        diametro = max(max(fila) for fila in matriz_distancias)
        conteo_capa = [0] * (diametro + 1)
        valores_capa: List[List[Fraction]] = [
            [] for _ in range(diametro + 1)
        ]
        for posicion, vertice in enumerate(componente):
            distancia = matriz_distancias[0][posicion]
            conteo_capa[distancia] += 1
            if posicion != 0:
                valores_capa[distancia].append(
                    _resistencia_efectiva(pseudo, componente[0], vertice)
                )
        conteo_capa[0] = 1
        sumas = [
            sum(valores, Fraction(0)) for valores in valores_capa
        ]
        uniformes = [
            len(set(valores)) <= 1 for valores in valores_capa
        ]
        radial = sum(
            (
                _resistencia_efectiva(pseudo, componente[0], vertice)
                for vertice in componente
            ),
            Fraction(0),
        )
        traza = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        capas.append(conteo_capa)
        pares_capa.append(
            [
                len(valores_capa[nivel])
                for nivel in range(diametro + 1)
            ]
        )
        resistencias_capa.append(
            [[valor.numerator, valor.denominator] for valor in sumas]
        )
        uniformidades_capa.append(uniformes)
        foster_radial.append([radial.numerator, radial.denominator])
        trazas.append([traza.numerator, traza.denominator])
        if radial != tamano * pseudo[componente[0]][componente[0]] + traza:
            foster_cierra = False
        if clase in _DUAL_PLATONICO_DICT:
            if radial != 2 * traza:
                foster_cierra = False
            if not all(uniformes):
                antipodal_cierra = False
        far_vertices = [
            vertice
            for posicion, vertice in enumerate(componente)
            if matriz_distancias[0][posicion] == diametro
            and posicion != 0
        ]
        valores_antipodales = [
            _resistencia_efectiva(pseudo, componente[0], vertice)
            for vertice in far_vertices
        ]
        antipodales.append(
            [
                [valor.numerator, valor.denominator]
                for valor in valores_antipodales
            ]
        )
        uniforme = len(set(valores_antipodales)) <= 1
        antipodal_uniforme.append(uniforme)
        if clase in _DUAL_PLATONICO_DICT and not uniforme:
            antipodal_cierra = False
        if any(valor <= 0 for valor in valores_antipodales):
            antipodal_cierra = False
    if not (
        espectro_cierra
        and derivada_cierra
        and foster_cierra
        and antipodal_cierra
    ):
        raise ValueError("el espectro antipodal no cierra")
    return {
        "antipodal_componentes": [
            list(componente) for componente in componentes
        ],
        "antipodal_vertices": vertices,
        "antipodal_aristas": cardinalidades,
        "antipodal_clases": clases,
        "antipodal_polinomios": polinomios,
        "antipodal_grados": grados,
        "antipodal_derivadas": derivadas,
        "antipodal_forestales": forestales,
        "antipodal_capas": capas,
        "antipodal_pares_capa": pares_capa,
        "antipodal_resistencias_capa": resistencias_capa,
        "antipodal_uniformidades_capa": uniformidades_capa,
        "antipodal_foster_radial": foster_radial,
        "antipodal_trazas": trazas,
        "antipodal_antipodales": antipodales,
        "antipodal_antipodal_uniforme": antipodal_uniforme,
        "antipodal_espectro_cierra": espectro_cierra,
        "antipodal_derivada_cierra": derivada_cierra,
        "antipodal_foster_cierra": foster_cierra,
        "antipodal_antipodal_cierra": antipodal_cierra,
    }


def _alcanzables_sin_dict(
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    origen: int,
    prohibido: int,
) -> set:
    """Vertices locales alcanzables desde `origen` sin pasar por `prohibido`."""

    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    if origen not in posicion or prohibido not in posicion:
        raise ValueError("el vertice de la terna sale de la componente")
    adyacencia: List[List[int]] = [[] for _ in range(len(componente))]
    for primero, segundo in locales:
        adyacencia[posicion[primero]].append(posicion[segundo])
        adyacencia[posicion[segundo]].append(posicion[primero])
    inicio = posicion[origen]
    bloqueo = posicion[prohibido]
    visto = {inicio}
    pila = [inicio]
    while pila:
        actual = pila.pop()
        if actual == bloqueo:
            continue
        for vecino in adyacencia[actual]:
            if vecino not in visto:
                visto.add(vecino)
                pila.append(vecino)
    return visto


def _sendero_bfs_dict(
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    origen: int,
    destino: int,
) -> Tuple[int, ...]:
    """El unico camino de un arbol entre dos vertices, en vertices globales."""

    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    adyacencia: List[List[int]] = [[] for _ in range(len(componente))]
    for primero, segundo in locales:
        adyacencia[posicion[primero]].append(posicion[segundo])
        adyacencia[posicion[segundo]].append(posicion[primero])
    previo = {posicion[origen]: -1}
    cola = [posicion[origen]]
    while cola:
        actual = cola.pop(0)
        if actual == posicion[destino]:
            break
        for vecino in adyacencia[actual]:
            if vecino not in previo:
                previo[vecino] = actual
                cola.append(vecino)
    if posicion[destino] not in previo:
        raise ValueError("el arbol no conecta la terna")
    camino = [posicion[destino]]
    while camino[-1] != posicion[origen]:
        camino.append(previo[camino[-1]])
    return tuple(componente[indice] for indice in reversed(camino))


def _conductancias_desde_resistencias_dict(
    resistencia_uv: Fraction,
    resistencia_vw: Fraction,
    resistencia_uw: Fraction,
) -> Optional[Tuple[Fraction, Fraction, Fraction, Fraction]]:
    """Recupera `(c_uv, c_vw, c_uw, S)` del triangulo a partir de `R_eff` (44a)."""

    x = resistencia_vw + resistencia_uw - resistencia_uv
    y = resistencia_uv + resistencia_uw - resistencia_vw
    z = resistencia_uv + resistencia_vw - resistencia_uw
    d = x * y + y * z + z * x
    if d == 0:
        return None
    return (
        Fraction(2) * x / d,
        Fraction(2) * y / d,
        Fraction(2) * z / d,
        Fraction(4) / d,
    )


def _multiplicar_polinomios_dict(
    izquierda: Sequence[int], derecha: Sequence[int]
) -> Tuple[int, ...]:
    """Producto exacto de polinomios con coeficientes ascendentes (44c)."""

    producto = [0] * (len(izquierda) + len(derecha) - 1)
    for indice, valor in enumerate(izquierda):
        for orden, otro in enumerate(derecha):
            producto[indice + orden] += valor * otro
    while len(producto) > 1 and producto[-1] == 0:
        producto.pop()
    return tuple(producto)


def _dividir_polinomios_dict(
    dividendo: Sequence[int], divisor: Sequence[int]
) -> Tuple[Tuple[int, ...], Tuple[int, ...]]:
    """Division exacta de polinomios enteros con coeficientes ascendentes."""

    resto = list(dividendo)
    while len(resto) > 1 and resto[-1] == 0:
        resto.pop()
    base = list(divisor)
    while len(base) > 1 and base[-1] == 0:
        base.pop()
    if not base or (len(base) == 1 and base[0] == 0):
        raise ValueError("el divisor polinomico es nulo")
    grado = len(base) - 1
    if grado == 0:
        if any(valor % base[0] != 0 for valor in resto):
            return tuple(), tuple(resto)
        return tuple(valor // base[0] for valor in resto), tuple()
    cociente = [0] * max(1, len(resto) - grado)
    while len(resto) > grado and resto:
        while resto and resto[-1] == 0:
            resto.pop()
        if len(resto) <= grado:
            break
        if resto[-1] % base[-1] != 0:
            break
        coeficiente = resto[-1] // base[-1]
        desplazamiento = len(resto) - len(base)
        cociente[desplazamiento] = coeficiente
        for orden in range(len(base)):
            resto[desplazamiento + orden] -= coeficiente * base[orden]
        while resto and resto[-1] == 0:
            resto.pop()
    while len(cociente) > 1 and cociente[-1] == 0:
        cociente.pop()
    return tuple(cociente), tuple(resto)


def _ley_triangulo_kron_arboles_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    ternas: List[int] = []
    separaciones: List[int] = []
    positivas: List[int] = []
    anulaciones: List[int] = []
    canonicas: List[List[int]] = []
    conductancias: List[List[List[int]]] = []
    deltas: List[List[int]] = []
    separa_canonica: List[bool] = []
    reconstruccion_cierra = True
    triangulo_cierra = True
    separacion_cierra = True
    puente_cierra = True
    aditividad_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        resistencias = [[Fraction(0)] * tamano for _ in range(tamano)]
        for primero in range(tamano):
            for segundo in range(primero + 1, tamano):
                valor = _resistencia_efectiva(
                    pseudo, componente[primero], componente[segundo]
                )
                resistencias[primero][segundo] = valor
                resistencias[segundo][primero] = valor
        conteo_ternas = tamano * (tamano - 1) * (tamano - 2)
        conteo_separaciones = 0
        conteo_positivas = 0
        for primero in range(tamano):
            for segundo in range(tamano):
                if segundo == primero:
                    continue
                alcanzables = _alcanzables_sin_dict(
                    locales,
                    componente,
                    componente[primero],
                    componente[segundo],
                )
                for tercero in range(tamano):
                    if tercero == primero or tercero == segundo:
                        continue
                    exceso = (
                        resistencias[primero][segundo]
                        + resistencias[segundo][tercero]
                        - resistencias[primero][tercero]
                    )
                    separa = tercero not in alcanzables
                    if exceso < 0:
                        triangulo_cierra = False
                    if (exceso == 0) != separa:
                        separacion_cierra = False
                    if separa:
                        conteo_separaciones += 1
                    if exceso > 0:
                        conteo_positivas += 1
        ternas.append(conteo_ternas)
        separaciones.append(conteo_separaciones)
        positivas.append(conteo_positivas)
        anulaciones.append(conteo_separaciones)
        if conteo_positivas + conteo_separaciones != conteo_ternas:
            separacion_cierra = False
        es_arbol = len(locales) == tamano - 1
        todos_puente = all(
            resistencias[posicion[primero]][posicion[segundo]] == 1
            for primero, segundo in locales
        )
        if es_arbol != todos_puente:
            puente_cierra = False
        if es_arbol:
            for primero in range(tamano):
                for segundo in range(primero + 1, tamano):
                    sendero = _sendero_bfs_dict(
                        locales,
                        componente,
                        componente[primero],
                        componente[segundo],
                    )
                    suma = sum(
                        (
                            resistencias[posicion[sendero[orden]]][
                                posicion[sendero[orden + 1]]
                            ]
                            for orden in range(len(sendero) - 1)
                        ),
                        Fraction(0),
                    )
                    if suma != resistencias[primero][segundo]:
                        aditividad_cierra = False
        if tamano >= 3:
            laplaciano = _laplaciano_de_componente_dict(locales, componente)
            reducido, _determinante = _schur_de_componente_dict(
                laplaciano, (0, 1, 2)
            )
            c_uv = -reducido[0][1]
            c_vw = -reducido[1][2]
            c_uw = -reducido[0][2]
            suma_conductancias = c_uv * c_vw + c_vw * c_uw + c_uw * c_uv
            exceso = (
                resistencias[0][1]
                + resistencias[1][2]
                - resistencias[0][2]
            )
            recuperado = _conductancias_desde_resistencias_dict(
                resistencias[0][1],
                resistencias[1][2],
                resistencias[0][2],
            )
            if recuperado is None:
                reconstruccion_cierra = False
            else:
                if (
                    recuperado[0] != c_uv
                    or recuperado[1] != c_vw
                    or recuperado[2] != c_uw
                    or recuperado[3] != suma_conductancias
                ):
                    reconstruccion_cierra = False
            if suma_conductancias == 0:
                reconstruccion_cierra = False
            elif exceso != 2 * c_uw / suma_conductancias:
                reconstruccion_cierra = False
            canonicas.append(
                [componente[0], componente[1], componente[2]]
            )
            conductancias.append(
                [
                    [c_uv.numerator, c_uv.denominator],
                    [c_vw.numerator, c_vw.denominator],
                    [c_uw.numerator, c_uw.denominator],
                ]
            )
            deltas.append([exceso.numerator, exceso.denominator])
            separa_canonica.append(exceso == 0)
        else:
            canonicas.append([])
            conductancias.append([])
            deltas.append([0, 1])
            separa_canonica.append(False)
    if not (
        reconstruccion_cierra
        and triangulo_cierra
        and separacion_cierra
        and puente_cierra
        and aditividad_cierra
    ):
        raise ValueError("la ley del triangulo no cierra")
    return {
        "ley_componentes": [
            list(componente) for componente in componentes
        ],
        "ley_vertices": vertices,
        "ley_aristas": cardinalidades,
        "ley_ternas": ternas,
        "ley_separaciones": separaciones,
        "ley_positivas": positivas,
        "ley_anulaciones": anulaciones,
        "ley_canonicas": canonicas,
        "ley_conductancias": conductancias,
        "ley_deltas": deltas,
        "ley_separa_canonica": separa_canonica,
        "ley_reconstruccion_cierra": reconstruccion_cierra,
        "ley_triangulo_cierra": triangulo_cierra,
        "ley_separacion_cierra": separacion_cierra,
        "ley_puente_cierra": puente_cierra,
        "ley_aditividad_cierra": aditividad_cierra,
    }


def _dirichlet_neumann_rayleigh_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    terminales: List[List[int]] = []
    energias: List[List[int]] = []
    fronteras: List[List[int]] = []
    aristas_perturbadas: List[List[int]] = []
    resistencias: List[List[int]] = []
    resistencias_perturbadas: List[List[int]] = []
    forestales: List[int] = []
    forestales_perturbados: List[int] = []
    energia_cierra = True
    rayleigh_cierra = True
    forestal_cierra = True
    monotonia_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        elegidos = tuple(range(min(3, tamano)))
        terminales.append(list(elegidos))
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        reducido, _determinante = _schur_de_componente_dict(
            laplaciano, elegidos
        )
        frontera = reducido[0][0]
        fronteras.append([frontera.numerator, frontera.denominator])
        dato = [
            Fraction(1 if orden == 0 else 0)
            for orden in range(len(elegidos))
        ]
        extension = [Fraction(0)] * tamano
        for orden, terminal in enumerate(elegidos):
            extension[terminal] = dato[orden]
        interior = [
            vertice for vertice in range(tamano) if vertice not in elegidos
        ]
        if interior:
            matriz_ii = [
                [Fraction(laplaciano[i][j]) for j in interior]
                for i in interior
            ]
            matriz_it = [
                [Fraction(laplaciano[i][j]) for j in elegidos]
                for i in interior
            ]
            inversa = _inversa_racional(matriz_ii)
            producto = _producto_racional_dict(inversa, matriz_it)
            for orden, vertice in enumerate(interior):
                extension[vertice] = -sum(
                    (
                        producto[orden][columna] * dato[columna]
                        for columna in range(len(elegidos))
                    ),
                    Fraction(0),
                )
        energia = Fraction(0)
        for i in range(tamano):
            corriente = sum(
                (
                    Fraction(laplaciano[i][j]) * extension[j]
                    for j in range(tamano)
                ),
                Fraction(0),
            )
            energia += extension[i] * corriente
        borde = sum(
            (
                dato[i] * reducido[i][j] * dato[j]
                for i in range(len(elegidos))
                for j in range(len(elegidos))
            ),
            Fraction(0),
        )
        energias.append([energia.numerator, energia.denominator])
        if energia != frontera or borde != frontera:
            energia_cierra = False
        arbol = _arboles_de_componente_dict(locales, componente)
        if tamano >= 2 and locales:
            primera = locales[0]
            izquierda = posicion[primera[0]]
            derecha = posicion[primera[1]]
            perturbado = [fila[:] for fila in laplaciano]
            perturbado[izquierda][izquierda] += 1
            perturbado[derecha][derecha] += 1
            perturbado[izquierda][derecha] -= 1
            perturbado[derecha][izquierda] -= 1
            tau = int(
                _cofactor_de_laplaciano_dict(
                    [[Fraction(valor) for valor in fila] for fila in laplaciano]
                )
            )
            tau_perturbado = int(
                _cofactor_de_laplaciano_dict(
                    [[Fraction(valor) for valor in fila] for fila in perturbado]
                )
            )
            if tau != arbol:
                forestal_cierra = False
            base = _resistencia_efectiva(
                pseudo,
                componente[izquierda],
                componente[derecha],
            )
            pseudo_perturbado = _pseudoinversa_laplaciana(
                perturbado, [tuple(range(tamano))]
            )
            despues = _resistencia_efectiva(
                pseudo_perturbado, izquierda, derecha
            )
            if despues != base / (1 + base):
                rayleigh_cierra = False
            if tau_perturbado != tau * (1 + base):
                forestal_cierra = False
            for primero in range(tamano):
                for segundo in range(primero + 1, tamano):
                    antes_par = _resistencia_efectiva(
                        pseudo, componente[primero], componente[segundo]
                    )
                    despues_par = _resistencia_efectiva(
                        pseudo_perturbado, primero, segundo
                    )
                    if despues_par > antes_par:
                        monotonia_cierra = False
            aristas_perturbadas.append(
                [componente[izquierda], componente[derecha]]
            )
            resistencias.append([base.numerator, base.denominator])
            resistencias_perturbadas.append(
                [despues.numerator, despues.denominator]
            )
            forestales.append(tau)
            forestales_perturbados.append(tau_perturbado)
        else:
            aristas_perturbadas.append([])
            resistencias.append([0, 1])
            resistencias_perturbadas.append([0, 1])
            forestales.append(arbol)
            forestales_perturbados.append(arbol)
    if not (
        energia_cierra
        and rayleigh_cierra
        and forestal_cierra
        and monotonia_cierra
    ):
        raise ValueError("la sensibilidad de Rayleigh-Foster no cierra")
    return {
        "neumann_componentes": [
            list(componente) for componente in componentes
        ],
        "neumann_vertices": vertices,
        "neumann_aristas": cardinalidades,
        "neumann_terminales": terminales,
        "neumann_energias": energias,
        "neumann_fronteras": fronteras,
        "neumann_aristas_perturbadas": aristas_perturbadas,
        "neumann_resistencias": resistencias,
        "neumann_resistencias_perturbadas": resistencias_perturbadas,
        "neumann_forestales": forestales,
        "neumann_forestales_perturbados": forestales_perturbados,
        "neumann_energia_cierra": energia_cierra,
        "neumann_rayleigh_cierra": rayleigh_cierra,
        "neumann_forestal_cierra": forestal_cierra,
        "neumann_monotonia_cierra": monotonia_cierra,
    }


def _polinomio_bosques_platonicos_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    clases: List[str] = []
    polinomios: List[List[int]] = []
    grados: List[int] = []
    forestales: List[int] = []
    primeros: List[int] = []
    totales: List[int] = []
    derivadas: List[int] = []
    trazas: List[List[int]] = []
    cuadraticas: List[List[int]] = []
    multiplicidades: List[int] = []
    discriminantes: List[int] = []
    cocientes: List[List[int]] = []
    bosque_cierra = True
    derivada_cierra = True
    total_cierra = True
    cuadratica_cierra = True
    discriminante_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        matriz: List[List[Tuple[int, ...]]] = []
        for fila in range(tamano):
            actual: List[Tuple[int, ...]] = []
            for columna in range(tamano):
                if fila == columna:
                    actual.append((-laplaciano[fila][columna], 1))
                else:
                    actual.append((-laplaciano[fila][columna],))
            matriz.append(actual)
        caracteristico = _determinante_polinomio(matriz)
        desplazado = tuple(
            coeficiente * ((-1) ** orden)
            for orden, coeficiente in enumerate(caracteristico)
        )
        bosques = tuple(
            coeficiente * ((-1) ** tamano) for coeficiente in desplazado
        )
        if not bosques or bosques[0] != 0:
            bosque_cierra = False
            polinomio: Tuple[int, ...] = tuple()
        else:
            polinomio = bosques[1:]
        arbol = _arboles_de_componente_dict(locales, componente)
        clase = _CLASES_PLATONICAS_DICT.get(
            (tamano, len(locales), arbol), "otro"
        )
        clases.append(clase)
        forestales.append(arbol)
        polinomios.append(list(polinomio))
        grados.append(len(polinomio) - 1 if polinomio else 0)
        primero = polinomio[0] if polinomio else 0
        primeros.append(primero)
        if primero != tamano * arbol:
            bosque_cierra = False
        mayor = [
            [(1 if i == j else 0) + laplaciano[i][j] for j in range(tamano)]
            for i in range(tamano)
        ]
        total = _determinante_entero(mayor)
        totales.append(total)
        if sum(polinomio, 0) != total:
            total_cierra = False
        traza = sum(
            (pseudo[vertice][vertice] for vertice in componente),
            Fraction(0),
        )
        trazas.append([traza.numerator, traza.denominator])
        derivada = polinomio[1] if len(polinomio) > 1 else 0
        derivadas.append(derivada)
        if Fraction(derivada) != Fraction(primero) * traza:
            derivada_cierra = False
        if clase == "icosaedro":
            factor: Tuple[int, ...] = (20, 10, 1)
        elif clase == "dodecaedro":
            factor = (4, 6, 1)
        else:
            factor = tuple()
        if factor:
            potencia = _multiplicar_polinomios_dict(
                _multiplicar_polinomios_dict(factor, factor), factor
            )
            cociente, resto = _dividir_polinomios_dict(polinomio, potencia)
            if resto:
                cuadratica_cierra = False
            elif _multiplicar_polinomios_dict(cociente, potencia) != polinomio:
                cuadratica_cierra = False
            discriminante = (
                factor[1] * factor[1] - 4 * factor[0] * factor[2]
            )
            if discriminante != 20:
                discriminante_cierra = False
            cuadraticas.append(list(factor))
            multiplicidades.append(3)
            discriminantes.append(discriminante)
            cocientes.append(list(cociente))
        else:
            cuadraticas.append([])
            multiplicidades.append(0)
            discriminantes.append(0)
            cocientes.append([])
    if not (
        bosque_cierra
        and derivada_cierra
        and total_cierra
        and cuadratica_cierra
        and discriminante_cierra
    ):
        raise ValueError("el polinomio de bosques no cierra")
    return {
        "polinomio_bosques_componentes": [
            list(componente) for componente in componentes
        ],
        "polinomio_bosques_vertices": vertices,
        "polinomio_bosques_aristas": cardinalidades,
        "polinomio_bosques_clases": clases,
        "polinomio_bosques_polinomios": polinomios,
        "polinomio_bosques_grados": grados,
        "polinomio_bosques_forestales": forestales,
        "polinomio_bosques_primeros": primeros,
        "polinomio_bosques_totales": totales,
        "polinomio_bosques_derivadas": derivadas,
        "polinomio_bosques_trazas": trazas,
        "polinomio_bosques_cuadraticas": cuadraticas,
        "polinomio_bosques_multiplicidades": multiplicidades,
        "polinomio_bosques_discriminantes": discriminantes,
        "polinomio_bosques_cocientes": cocientes,
        "polinomio_bosques_bosque_cierra": bosque_cierra,
        "polinomio_bosques_derivada_cierra": derivada_cierra,
        "polinomio_bosques_total_cierra": total_cierra,
        "polinomio_bosques_cuadratica_cierra": cuadratica_cierra,
        "polinomio_bosques_discriminante_cierra": discriminante_cierra,
    }


class _DualKronDict:
    """Numero dual exacto `r + d * epsilon` con `epsilon^2 = 0` (45c)."""

    __slots__ = ("real", "epsilon")

    def __init__(self, real: object, epsilon: object = 0) -> None:
        self.real = Fraction(real)
        self.epsilon = Fraction(epsilon)

    def __add__(self, otro: object) -> "_DualKronDict":
        otro = otro if isinstance(otro, _DualKronDict) else _DualKronDict(otro)
        return _DualKronDict(
            self.real + otro.real, self.epsilon + otro.epsilon
        )

    __radd__ = __add__

    def __sub__(self, otro: object) -> "_DualKronDict":
        otro = otro if isinstance(otro, _DualKronDict) else _DualKronDict(otro)
        return _DualKronDict(
            self.real - otro.real, self.epsilon - otro.epsilon
        )

    def __rsub__(self, otro: object) -> "_DualKronDict":
        return _DualKronDict(otro) - self

    def __neg__(self) -> "_DualKronDict":
        return _DualKronDict(-self.real, -self.epsilon)

    def __mul__(self, otro: object) -> "_DualKronDict":
        otro = otro if isinstance(otro, _DualKronDict) else _DualKronDict(otro)
        return _DualKronDict(
            self.real * otro.real,
            self.real * otro.epsilon + self.epsilon * otro.real,
        )

    __rmul__ = __mul__

    def __truediv__(self, otro: object) -> "_DualKronDict":
        otro = otro if isinstance(otro, _DualKronDict) else _DualKronDict(otro)
        if otro.real == 0:
            raise ValueError("la division dual tiene divisor nulo")
        return _DualKronDict(
            self.real / otro.real,
            (
                self.epsilon * otro.real - self.real * otro.epsilon
            )
            / (otro.real * otro.real),
        )

    def __eq__(self, otro: object) -> bool:
        if not isinstance(otro, _DualKronDict):
            otro = _DualKronDict(otro)
        return self.real == otro.real and self.epsilon == otro.epsilon

    def __hash__(self) -> int:
        return hash((self.real, self.epsilon))

    def __bool__(self) -> bool:
        return bool(self.real or self.epsilon)


class _HiperDualKronDict:
    """Numero hiperdual bivariado `f0 + f1 e1 + f2 e2 + f12 e1 e2` (46b)."""

    __slots__ = ("real", "e1", "e2", "e12")

    def __init__(
        self,
        real: object = 0,
        e1: object = 0,
        e2: object = 0,
        e12: object = 0,
    ) -> None:
        self.real = Fraction(real)
        self.e1 = Fraction(e1)
        self.e2 = Fraction(e2)
        self.e12 = Fraction(e12)

    def __add__(self, otro: object) -> "_HiperDualKronDict":
        otro = (
            otro
            if isinstance(otro, _HiperDualKronDict)
            else _HiperDualKronDict(otro)
        )
        return _HiperDualKronDict(
            self.real + otro.real,
            self.e1 + otro.e1,
            self.e2 + otro.e2,
            self.e12 + otro.e12,
        )

    __radd__ = __add__

    def __sub__(self, otro: object) -> "_HiperDualKronDict":
        otro = (
            otro
            if isinstance(otro, _HiperDualKronDict)
            else _HiperDualKronDict(otro)
        )
        return _HiperDualKronDict(
            self.real - otro.real,
            self.e1 - otro.e1,
            self.e2 - otro.e2,
            self.e12 - otro.e12,
        )

    def __rsub__(self, otro: object) -> "_HiperDualKronDict":
        return _HiperDualKronDict(otro) - self

    def __neg__(self) -> "_HiperDualKronDict":
        return _HiperDualKronDict(-self.real, -self.e1, -self.e2, -self.e12)

    def __mul__(self, otro: object) -> "_HiperDualKronDict":
        otro = (
            otro
            if isinstance(otro, _HiperDualKronDict)
            else _HiperDualKronDict(otro)
        )
        return _HiperDualKronDict(
            self.real * otro.real,
            self.real * otro.e1 + self.e1 * otro.real,
            self.real * otro.e2 + self.e2 * otro.real,
            self.real * otro.e12
            + self.e1 * otro.e2
            + self.e2 * otro.e1
            + self.e12 * otro.real,
        )

    __rmul__ = __mul__

    def inverso(self) -> "_HiperDualKronDict":
        if self.real == 0:
            raise ValueError("la division hiperdual tiene parte real nula")
        real = Fraction(1) / self.real
        cuadratico = self.real * self.real
        cubico = cuadratico * self.real
        return _HiperDualKronDict(
            real,
            -self.e1 / cuadratico,
            -self.e2 / cuadratico,
            Fraction(2) * self.e1 * self.e2 / cubico
            - self.e12 / cuadratico,
        )

    def __truediv__(self, otro: object) -> "_HiperDualKronDict":
        otro = (
            otro
            if isinstance(otro, _HiperDualKronDict)
            else _HiperDualKronDict(otro)
        )
        return self * otro.inverso()

    def __eq__(self, otro: object) -> bool:
        if not isinstance(otro, _HiperDualKronDict):
            otro = _HiperDualKronDict(otro)
        return (
            self.real == otro.real
            and self.e1 == otro.e1
            and self.e2 == otro.e2
            and self.e12 == otro.e12
        )

    def __hash__(self) -> int:
        return hash((self.real, self.e1, self.e2, self.e12))

    def __bool__(self) -> bool:
        return bool(self.real or self.e1 or self.e2 or self.e12)


def _producto_exacto_dict(
    izquierda: Sequence[Sequence[object]],
    derecha: Sequence[Sequence[object]],
) -> List[List[object]]:
    if not izquierda or not derecha:
        return []
    filas = len(izquierda)
    columnas = len(derecha[0])
    cero = izquierda[0][0] * 0
    producto: List[List[object]] = [
        [cero for _ in range(columnas)] for _ in range(filas)
    ]
    for fila in range(filas):
        for columna in range(columnas):
            suma = cero
            for paso in range(len(derecha)):
                suma = suma + izquierda[fila][paso] * derecha[paso][columna]
            producto[fila][columna] = suma
    return producto


def _inversa_exacta_dict(
    matriz: Sequence[Sequence[object]],
) -> List[List[object]]:
    tamano = len(matriz)
    if tamano == 0:
        return []
    if any(len(fila) != tamano for fila in matriz):
        raise ValueError("la matriz de la inversa exacta no es cuadrada")
    cero = matriz[0][0] * 0
    uno = cero + 1
    trabajo = [
        [matriz[fila][columna] for columna in range(tamano)]
        + [uno if fila == columna else cero for columna in range(tamano)]
        for fila in range(tamano)
    ]
    for columna in range(tamano):
        pivote = None
        for fila in range(columna, tamano):
            if trabajo[fila][columna] != cero:
                pivote = fila
                break
        if pivote is None:
            raise ValueError("la matriz de la inversa exacta es singular")
        if pivote != columna:
            trabajo[columna], trabajo[pivote] = (
                trabajo[pivote],
                trabajo[columna],
            )
        pivote_valor = trabajo[columna][columna]
        trabajo[columna] = [
            valor / pivote_valor for valor in trabajo[columna]
        ]
        for fila in range(tamano):
            if fila == columna:
                continue
            factor = trabajo[fila][columna]
            if factor == cero:
                continue
            trabajo[fila] = [
                trabajo[fila][indice]
                - factor * trabajo[columna][indice]
                for indice in range(2 * tamano)
            ]
    return [fila[tamano:] for fila in trabajo]


def _schur_exacto_dict(
    matriz: Sequence[Sequence[object]],
    terminales: Sequence[int],
) -> List[List[object]]:
    tamano = len(matriz)
    interior = [
        indice for indice in range(tamano) if indice not in terminales
    ]
    terminales_tabla = [
        [matriz[i][j] for j in terminales] for i in terminales
    ]
    if not interior:
        return [list(fila) for fila in terminales_tabla]
    matriz_ii = [
        [matriz[i][j] for j in interior] for i in interior
    ]
    matriz_ti = [
        [matriz[i][j] for j in interior] for i in terminales
    ]
    matriz_it = [
        [matriz[i][j] for j in terminales] for i in interior
    ]
    inversa = _inversa_exacta_dict(matriz_ii)
    ajuste = _producto_exacto_dict(
        _producto_exacto_dict(matriz_ti, inversa), matriz_it
    )
    return [
        [
            terminales_tabla[i][j] - ajuste[i][j]
            for j in range(len(terminales))
        ]
        for i in range(len(terminales))
    ]


def _laplaciano_ponderado_dict(
    num_vertices: int,
    aristas: Sequence[Tuple[int, int, object]],
) -> List[List[Fraction]]:
    laplaciano = [
        [Fraction(0)] * num_vertices for _ in range(num_vertices)
    ]
    for primero, segundo, peso in aristas:
        valor = Fraction(peso)
        laplaciano[primero][primero] += valor
        laplaciano[segundo][segundo] += valor
        laplaciano[primero][segundo] -= valor
        laplaciano[segundo][primero] -= valor
    return laplaciano


def _rango_exacto_dict(matriz: Sequence[Sequence[object]]) -> int:
    if not matriz:
        return 0
    filas = len(matriz)
    columnas = len(matriz[0])
    if any(len(fila) != columnas for fila in matriz):
        raise ValueError("la matriz del rango no es rectangular")
    trabajo = [[Fraction(valor) for valor in fila] for fila in matriz]
    rango = 0
    for columna in range(columnas):
        pivote = None
        for fila in range(rango, filas):
            if trabajo[fila][columna] != 0:
                pivote = fila
                break
        if pivote is None:
            continue
        trabajo[rango], trabajo[pivote] = (
            trabajo[pivote],
            trabajo[rango],
        )
        pivote_valor = trabajo[rango][columna]
        trabajo[rango] = [
            valor / pivote_valor for valor in trabajo[rango]
        ]
        for fila in range(filas):
            if fila == rango:
                continue
            factor = trabajo[fila][columna]
            if factor == 0:
                continue
            trabajo[fila] = [
                trabajo[fila][indice]
                - factor * trabajo[rango][indice]
                for indice in range(columnas)
            ]
        rango += 1
        if rango == filas:
            break
    return rango


def _terminales_canonicos_kron_dict(tamano: int) -> Tuple[int, ...]:
    if tamano >= 3:
        return (0, 1, 2)
    if tamano == 2:
        return (0, 1)
    if tamano == 1:
        return (0,)
    return ()


def _pares_kron_dict(cantidad: int) -> Tuple[Tuple[int, int], ...]:
    return tuple(
        (primero, segundo)
        for primero in range(cantidad)
        for segundo in range(primero + 1, cantidad)
    )


def _seccion_de_la_reduccion_dict(
    laplaciano: Sequence[Sequence[int]],
    terminales: Sequence[int],
) -> Tuple[List[List[Fraction]], Tuple[Tuple[int, int], ...]]:
    reducido, _determinante = _schur_de_componente_dict(
        laplaciano, terminales
    )
    return reducido, _pares_kron_dict(len(terminales))


def _laplaciano_de_la_seccion_dict(
    tamano: int,
    pares: Sequence[Tuple[int, int]],
    conductancias: Sequence[Fraction],
) -> List[List[Fraction]]:
    seccion = [[Fraction(0)] * tamano for _ in range(tamano)]
    for (primero, segundo), valor in zip(pares, conductancias):
        if valor == 0:
            continue
        seccion[primero][primero] += valor
        seccion[segundo][segundo] += valor
        seccion[primero][segundo] -= valor
        seccion[segundo][primero] -= valor
    return seccion


def _fraccion_dict(valor: Fraction) -> List[int]:
    return [valor.numerator, valor.denominator]


def _seccion_canonica_kron_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    vertices: List[int] = []
    cardinalidades: List[int] = []
    terminales: List[List[int]] = []
    interiores: List[int] = []
    pares_totales: List[int] = []
    aristas_seccion: List[int] = []
    conductancias: List[List[List[int]]] = []
    reducidos: List[List[List[int]]] = []
    resistencias: List[List[List[int]]] = []
    no_inyectiva: List[bool] = []
    seccion_cierra = True
    resistencia_cierra = True
    positividad_cierra = True
    anulacion_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        terminales.append([componente[posicion] for posicion in elegidas])
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        reducido, pares = _seccion_de_la_reduccion_dict(
            laplaciano, elegidas
        )
        valores = tuple(
            -reducido[primero][segundo] for primero, segundo in pares
        )
        seccion = _laplaciano_de_la_seccion_dict(
            len(elegidas), pares, valores
        )
        if seccion != reducido:
            seccion_cierra = False
        if any(valor < 0 for valor in valores):
            positividad_cierra = False
        if any(sum(fila) != 0 for fila in reducido):
            anulacion_cierra = False
        resistencias_reducidas = _resistencias_del_reducido_dict(reducido)
        resistencias_seccion = _resistencias_del_reducido_dict(seccion)
        if resistencias_reducidas != resistencias_seccion:
            resistencia_cierra = False
        interiores.append(tamano - len(elegidas))
        pares_totales.append(len(pares))
        aristas_seccion.append(sum(1 for valor in valores if valor != 0))
        conductancias.append([_fraccion_dict(valor) for valor in valores])
        reducidos.append(
            [_fraccion_dict(valor) for fila in reducido for valor in fila]
        )
        resistencias.append(
            [_fraccion_dict(valor) for valor in resistencias_reducidas]
        )
        no_inyectiva.append(tamano > len(elegidas))
    if not (
        seccion_cierra
        and resistencia_cierra
        and positividad_cierra
        and anulacion_cierra
    ):
        raise ValueError("la seccion canonica de Kron no cierra")
    return {
        "seccion_componentes": [list(componente) for componente in componentes],
        "seccion_vertices": vertices,
        "seccion_aristas": cardinalidades,
        "seccion_terminales": terminales,
        "seccion_interiores": interiores,
        "seccion_pares": pares_totales,
        "seccion_aristas_seccion": aristas_seccion,
        "seccion_conductancias": conductancias,
        "seccion_reducidos": reducidos,
        "seccion_resistencias": resistencias,
        "seccion_no_inyectiva": no_inyectiva,
        "seccion_seccion_cierra": seccion_cierra,
        "seccion_resistencia_cierra": resistencia_cierra,
        "seccion_positividad_cierra": positividad_cierra,
        "seccion_anulacion_cierra": anulacion_cierra,
    }


def _testigos_fibra_kron_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    terminales: List[List[int]] = []
    interiores: List[int] = []
    fibras: List[bool] = []
    secciones_iguales: List[bool] = []
    tipos: List[str] = []
    fibra_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        terminales.append([componente[posicion] for posicion in elegidas])
        interior = tamano - len(elegidas)
        interiores.append(interior)
        fibras.append(interior > 0)
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        reducido, pares = _seccion_de_la_reduccion_dict(
            laplaciano, elegidas
        )
        valores = tuple(
            -reducido[primero][segundo] for primero, segundo in pares
        )
        seccion = _laplaciano_de_la_seccion_dict(
            len(elegidas), pares, valores
        )
        if seccion != reducido:
            secciones_iguales.append(False)
            fibra_cierra = False
        else:
            secciones_iguales.append(True)
        posicion = {
            vertice: orden for orden, vertice in enumerate(componente)
        }
        grados = [0] * tamano
        for primero, segundo in locales:
            grados[posicion[primero]] += 1
            grados[posicion[segundo]] += 1
        es_estrella = (
            tamano == 4
            and len(elegidas) == 3
            and len(locales) == 3
            and sorted(grados) == [1, 1, 1, 3]
        )
        es_camino = (
            len(elegidas) == 2
            and tamano >= 3
            and len(locales) == tamano - 1
            and max(grados) <= 2
            and sum(1 for grado in grados if grado == 1) == 2
        )
        if es_estrella:
            tipos.append("y_delta")
        elif es_camino:
            tipos.append("camino_oculto")
        else:
            tipos.append("trivial")
    wye = (
        (0, 3, Fraction(1)),
        (1, 3, Fraction(2)),
        (2, 3, Fraction(3)),
    )
    delta = (
        (0, 1, Fraction(1, 3)),
        (0, 2, Fraction(1, 2)),
        (1, 2, Fraction(1)),
    )
    wye_reducido = _schur_exacto_dict(
        _laplaciano_ponderado_dict(4, wye), (0, 1, 2)
    )
    delta_reducido = _schur_exacto_dict(
        _laplaciano_ponderado_dict(3, delta), (0, 1, 2)
    )
    wye_resistencias = _resistencias_del_reducido_dict(wye_reducido)
    delta_resistencias = _resistencias_del_reducido_dict(delta_reducido)
    wye_delta_cierra = (
        wye_reducido == delta_reducido
        and wye_resistencias == delta_resistencias
    )
    camino_a = (
        (0, 1, Fraction(1)),
        (1, 2, Fraction(2)),
    )
    camino_b = (
        (0, 1, Fraction(3, 4)),
        (1, 2, Fraction(6)),
    )
    camino_a_reducido = _schur_exacto_dict(
        _laplaciano_ponderado_dict(3, camino_a), (0, 2)
    )
    camino_b_reducido = _schur_exacto_dict(
        _laplaciano_ponderado_dict(3, camino_b), (0, 2)
    )
    camino_a_resistencia = _resistencias_del_reducido_dict(
        camino_a_reducido
    )
    camino_b_resistencia = _resistencias_del_reducido_dict(
        camino_b_reducido
    )
    camino_cierra = (
        camino_a_reducido == camino_b_reducido
        and camino_a_resistencia == camino_b_resistencia
    )
    if not (wye_delta_cierra and camino_cierra):
        fibra_cierra = False
    if not fibra_cierra:
        raise ValueError("los testigos de la fibra de Kron no cierran")
    return {
        "fibra_componentes": [list(componente) for componente in componentes],
        "fibra_terminales": terminales,
        "fibra_interiores": interiores,
        "fibra_fibras": fibras,
        "fibra_secciones_iguales": secciones_iguales,
        "fibra_tipos": tipos,
        "fibra_wye_conductancias": [
            _fraccion_dict(Fraction(peso)) for _a, _b, peso in wye
        ],
        "fibra_delta_conductancias": [
            _fraccion_dict(Fraction(peso)) for _a, _b, peso in delta
        ],
        "fibra_wye_delta_resistencias": [
            _fraccion_dict(valor) for valor in wye_resistencias
        ],
        "fibra_wye_delta_cierra": wye_delta_cierra,
        "fibra_camino_conductancias": [
            [_fraccion_dict(Fraction(peso)) for _a, _b, peso in camino]
            for camino in (camino_a, camino_b)
        ],
        "fibra_camino_resistencias": [
            _fraccion_dict(camino_a_resistencia[0]),
            _fraccion_dict(camino_b_resistencia[0]),
        ],
        "fibra_camino_cierra": camino_cierra,
        "fibra_fibra_cierra": fibra_cierra,
    }


def _jacobiano_de_la_reduccion_dict(
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    terminales: Sequence[int],
) -> Tuple[List[List[Fraction]], Tuple[Tuple[int, int], ...]]:
    tamano = len(componente)
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    pares = _pares_kron_dict(len(terminales))
    filas: List[List[Fraction]] = [[] for _ in pares]
    for arista in range(len(locales)):
        laplaciano = [
            [_DualKronDict(0)] * tamano for _ in range(tamano)
        ]
        for orden, (primero, segundo) in enumerate(locales):
            izquierda = posicion[primero]
            derecha = posicion[segundo]
            peso = _DualKronDict(1, 1 if orden == arista else 0)
            laplaciano[izquierda][izquierda] = (
                laplaciano[izquierda][izquierda] + peso
            )
            laplaciano[derecha][derecha] = (
                laplaciano[derecha][derecha] + peso
            )
            laplaciano[izquierda][derecha] = (
                laplaciano[izquierda][derecha] - peso
            )
            laplaciano[derecha][izquierda] = (
                laplaciano[derecha][izquierda] - peso
            )
        reducido = _schur_exacto_dict(laplaciano, terminales)
        for fila, (primero, segundo) in enumerate(pares):
            filas[fila].append(-reducido[primero][segundo].epsilon)
    return [list(fila) for fila in filas], pares


def _rango_jacobiano_kron_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    terminales: List[List[int]] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    pares_totales: List[int] = []
    rangos: List[int] = []
    grados_libertad: List[int] = []
    jacobianos: List[List[List[int]]] = []
    rango_cierra = True
    dof_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        terminales.append([componente[posicion] for posicion in elegidas])
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        jacobiano, pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        rango = _rango_exacto_dict(jacobiano)
        grados = len(locales) - rango
        pares_totales.append(len(pares))
        rangos.append(rango)
        grados_libertad.append(grados)
        jacobianos.append(
            [
                [_fraccion_dict(valor) for valor in fila]
                for fila in jacobiano
            ]
        )
        if rango > min(len(pares), len(locales)):
            rango_cierra = False
        if grados < 0:
            dof_cierra = False
    testigos = (
        ("estrella_3", 4, ((0, 3), (1, 3), (2, 3)), (0, 1, 2), 3, 0),
        ("camino_oculto", 3, ((0, 1), (1, 2)), (0, 2), 1, 1),
        (
            "rueda_5",
            5,
            (
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 0),
                (4, 0),
                (4, 1),
                (4, 2),
                (4, 3),
            ),
            (0, 1, 2, 3),
            6,
            2,
        ),
    )
    nombres: List[str] = []
    testigos_vertices: List[int] = []
    testigos_aristas: List[int] = []
    testigos_terminales: List[List[int]] = []
    testigos_pares: List[int] = []
    testigos_rangos: List[int] = []
    testigos_grados: List[int] = []
    testigos_jacobianos: List[List[List[int]]] = []
    for (
        nombre,
        tamano,
        locales,
        elegidas,
        rango_esperado,
        grados_esperados,
    ) in testigos:
        componente = tuple(range(tamano))
        jacobiano, pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        rango = _rango_exacto_dict(jacobiano)
        grados = len(locales) - rango
        nombres.append(nombre)
        testigos_vertices.append(tamano)
        testigos_aristas.append(len(locales))
        testigos_terminales.append(list(elegidas))
        testigos_pares.append(len(pares))
        testigos_rangos.append(rango)
        testigos_grados.append(grados)
        testigos_jacobianos.append(
            [
                [_fraccion_dict(valor) for valor in fila]
                for fila in jacobiano
            ]
        )
        if rango != rango_esperado:
            rango_cierra = False
        if grados != grados_esperados:
            dof_cierra = False
    if not (rango_cierra and dof_cierra):
        raise ValueError("el rango jacobiano de Kron no cierra")
    return {
        "jacobiano_componentes": [
            list(componente) for componente in componentes
        ],
        "jacobiano_terminales": terminales,
        "jacobiano_vertices": vertices,
        "jacobiano_aristas": cardinalidades,
        "jacobiano_pares": pares_totales,
        "jacobiano_rangos": rangos,
        "jacobiano_grados_libertad": grados_libertad,
        "jacobiano_matrices": jacobianos,
        "jacobiano_testigos": nombres,
        "jacobiano_testigos_vertices": testigos_vertices,
        "jacobiano_testigos_aristas": testigos_aristas,
        "jacobiano_testigos_terminales": testigos_terminales,
        "jacobiano_testigos_pares": testigos_pares,
        "jacobiano_testigos_rangos": testigos_rangos,
        "jacobiano_testigos_grados": testigos_grados,
        "jacobiano_testigos_matrices": testigos_jacobianos,
        "jacobiano_rango_cierra": rango_cierra,
        "jacobiano_dof_cierra": dof_cierra,
    }


def _componentes_del_nervio_kron_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Tuple[
    Tuple[Tuple[int, ...], ...],
    Dict[int, List[Tuple[int, int]]],
]:
    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    por_componente: Dict[int, List[Tuple[int, int]]] = {
        indice: [] for indice in range(len(componentes))
    }
    for primero, segundo in aristas_orden:
        por_componente[componente_de[primero]].append((primero, segundo))
    return componentes, por_componente


def _armonica_de_componente_dict(
    laplaciano: Sequence[Sequence[int]],
    terminales: Sequence[int],
) -> Tuple[
    Tuple[Fraction, ...],
    Tuple[Fraction, ...],
    Tuple[Fraction, ...],
    Fraction,
    Fraction,
    Fraction,
    Fraction,
]:
    tamano = len(laplaciano)
    frontera = tuple(terminales)
    interior = [
        indice for indice in range(tamano) if indice not in frontera
    ]
    cuantos = len(frontera)
    u_frontera = tuple(Fraction(indice) for indice in range(cuantos))
    reducido, _pares = _seccion_de_la_reduccion_dict(laplaciano, frontera)
    energia_seccion = sum(
        u_frontera[i] * reducido[i][j] * u_frontera[j]
        for i in range(cuantos)
        for j in range(cuantos)
    )
    if not interior:
        u = list(u_frontera)
        equilibrio: Tuple[Fraction, ...] = tuple()
        brecha = Fraction(0)
    else:
        matriz_ii = [
            [Fraction(laplaciano[i][j]) for j in interior]
            for i in interior
        ]
        matriz_it = [
            [Fraction(laplaciano[i][j]) for j in frontera]
            for i in interior
        ]
        inversa = _inversa_exacta_dict(matriz_ii)
        terminos = [
            -sum(
                matriz_it[fila][columna] * u_frontera[columna]
                for columna in range(cuantos)
            )
            for fila in range(len(interior))
        ]
        solucion = [
            sum(
                inversa[fila][indice] * terminos[indice]
                for indice in range(len(interior))
            )
            for fila in range(len(interior))
        ]
        u = [Fraction(0)] * tamano
        for posicion, valor in zip(frontera, u_frontera):
            u[posicion] = valor
        for posicion, valor in zip(interior, solucion):
            u[posicion] = valor
        equilibrio = tuple(
            sum(
                Fraction(laplaciano[i][j]) * u[j]
                for j in range(tamano)
            )
            for i in interior
        )
        brecha = Fraction(laplaciano[interior[0]][interior[0]])
    energia = sum(
        u[i] * Fraction(laplaciano[i][j]) * u[j]
        for i in range(tamano)
        for j in range(tamano)
    )
    if interior:
        perturbado = list(u)
        perturbado[interior[0]] += 1
        energia_perturbada = sum(
            perturbado[i]
            * Fraction(laplaciano[i][j])
            * perturbado[j]
            for i in range(tamano)
            for j in range(tamano)
        )
    else:
        energia_perturbada = energia
    return (
        u_frontera,
        tuple(u),
        equilibrio,
        energia,
        energia_seccion,
        brecha,
        energia_perturbada,
    )


def _energia_armonica_schur_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    componentes, por_componente = _componentes_del_nervio_kron_dict(
        aristas, num_vertices
    )
    terminales: List[List[int]] = []
    interiores: List[int] = []
    potenciales: List[List[List[int]]] = []
    extensiones: List[List[List[int]]] = []
    equilibrios: List[List[List[int]]] = []
    energias: List[List[int]] = []
    energias_seccion: List[List[int]] = []
    brechas: List[List[int]] = []
    perturbadas: List[List[int]] = []
    equilibrio_cierra = True
    energia_cierra = True
    pitagoras_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        terminales.append([componente[posicion] for posicion in elegidas])
        interiores.append(tamano - len(elegidas))
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        (
            u_frontera,
            u,
            equilibrio,
            energia,
            energia_seccion,
            brecha,
            perturbada,
        ) = _armonica_de_componente_dict(laplaciano, elegidas)
        potenciales.append([_fraccion_dict(valor) for valor in u_frontera])
        extensiones.append([_fraccion_dict(valor) for valor in u])
        equilibrios.append([_fraccion_dict(valor) for valor in equilibrio])
        energias.append(_fraccion_dict(energia))
        energias_seccion.append(_fraccion_dict(energia_seccion))
        brechas.append(_fraccion_dict(brecha))
        perturbadas.append(_fraccion_dict(perturbada))
        if any(valor != 0 for valor in equilibrio):
            equilibrio_cierra = False
        if energia != energia_seccion:
            energia_cierra = False
        if perturbada != energia + brecha:
            pitagoras_cierra = False
        if tamano > len(elegidas):
            if brecha <= 0:
                pitagoras_cierra = False
        elif brecha != 0:
            pitagoras_cierra = False
    if not (equilibrio_cierra and energia_cierra and pitagoras_cierra):
        raise ValueError("la energia armonica de Schur no cierra")
    return {
        "armonica_componentes": [
            list(componente) for componente in componentes
        ],
        "armonica_terminales": terminales,
        "armonica_interiores": interiores,
        "armonica_potenciales_frontera": potenciales,
        "armonica_extensiones": extensiones,
        "armonica_equilibrios": equilibrios,
        "armonica_energias": energias,
        "armonica_energias_seccion": energias_seccion,
        "armonica_brechas": brechas,
        "armonica_energias_perturbadas": perturbadas,
        "armonica_equilibrio_cierra": equilibrio_cierra,
        "armonica_energia_cierra": energia_cierra,
        "armonica_pitagoras_cierra": pitagoras_cierra,
    }


def _hessiano_de_schur_dict(
    num_vertices: int,
    aristas: Sequence[Tuple[int, int, Fraction]],
    terminales: Sequence[int],
) -> Tuple[List[List[List[int]]], Tuple[Tuple[int, int], ...]]:
    pares = _pares_kron_dict(len(terminales))
    if not pares:
        return [], pares
    primera, segunda = pares[0]
    total = len(aristas)
    hessiano = [[Fraction(0)] * total for _ in range(total)]
    for izquierda in range(total):
        for derecha in range(izquierda, total):
            laplaciano = [
                [_HiperDualKronDict(0)] * num_vertices
                for _ in range(num_vertices)
            ]
            for orden, (vertice_a, vertice_b, peso) in enumerate(aristas):
                semilla = _HiperDualKronDict(
                    peso,
                    Fraction(1) if orden == izquierda else 0,
                    Fraction(1) if orden == derecha else 0,
                    0,
                )
                laplaciano[vertice_a][vertice_a] = (
                    laplaciano[vertice_a][vertice_a] + semilla
                )
                laplaciano[vertice_b][vertice_b] = (
                    laplaciano[vertice_b][vertice_b] + semilla
                )
                laplaciano[vertice_a][vertice_b] = (
                    laplaciano[vertice_a][vertice_b] - semilla
                )
                laplaciano[vertice_b][vertice_a] = (
                    laplaciano[vertice_b][vertice_a] - semilla
                )
            reducido = _schur_exacto_dict(laplaciano, terminales)
            valor = reducido[primera][segunda].e12
            hessiano[izquierda][derecha] = valor
            hessiano[derecha][izquierda] = valor
    return (
        [[_fraccion_dict(valor) for valor in fila] for fila in hessiano],
        pares,
    )


def _curvatura_hiperdual_kron_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    componentes, por_componente = _componentes_del_nervio_kron_dict(
        aristas, num_vertices
    )
    terminales: List[List[int]] = []
    interiores: List[int] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    pares_totales: List[int] = []
    curvaturas: List[List[List[List[int]]]] = []
    lineales: List[bool] = []
    curvos: List[bool] = []
    lineal_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        posicion = {
            vertice: orden for orden, vertice in enumerate(componente)
        }
        ponderadas = [
            (posicion[primero], posicion[segundo], Fraction(1))
            for primero, segundo in locales
        ]
        hessiano, pares = _hessiano_de_schur_dict(
            tamano, ponderadas, elegidas
        )
        interior = tamano - len(elegidas)
        lineal = all(
            valor[0] == 0 for fila in hessiano for valor in fila
        )
        terminales.append([componente[posicion] for posicion in elegidas])
        interiores.append(interior)
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        pares_totales.append(len(pares))
        curvaturas.append(hessiano)
        lineales.append(lineal)
        curvos.append(interior > 0 and not lineal)
        if interior == 0 and not lineal:
            lineal_cierra = False
    testigos = (
        (
            "delta_3",
            3,
            (
                (0, 1, Fraction(1, 3)),
                (0, 2, Fraction(1, 2)),
                (1, 2, Fraction(1)),
            ),
            (0, 1, 2),
        ),
        (
            "estrella_3",
            4,
            (
                (0, 3, Fraction(1)),
                (1, 3, Fraction(2)),
                (2, 3, Fraction(3)),
            ),
            (0, 1, 2),
        ),
        (
            "camino_oculto",
            3,
            (
                (0, 1, Fraction(1)),
                (1, 2, Fraction(2)),
            ),
            (0, 2),
        ),
    )
    nombres: List[str] = []
    testigos_vertices: List[int] = []
    testigos_aristas: List[int] = []
    testigos_terminales: List[List[int]] = []
    testigos_pares: List[int] = []
    testigos_curvaturas: List[List[List[List[int]]]] = []
    testigos_lineales: List[bool] = []
    testigos_curvos: List[bool] = []
    curvatura_cierra = True
    for nombre, tamano, ponderadas, elegidas in testigos:
        hessiano, pares = _hessiano_de_schur_dict(
            tamano, ponderadas, elegidas
        )
        lineal = all(
            valor[0] == 0 for fila in hessiano for valor in fila
        )
        nombres.append(nombre)
        testigos_vertices.append(tamano)
        testigos_aristas.append(len(ponderadas))
        testigos_terminales.append(list(elegidas))
        testigos_pares.append(len(pares))
        testigos_curvaturas.append(hessiano)
        testigos_lineales.append(lineal)
        testigos_curvos.append(not lineal)
        if nombre == "delta_3" and not lineal:
            curvatura_cierra = False
    if testigos_lineales[1] or testigos_lineales[2]:
        curvatura_cierra = False
    if not curvatura_cierra or not lineal_cierra:
        raise ValueError("la curvatura hiperdual de Kron no cierra")
    return {
        "curvatura_componentes": [
            list(componente) for componente in componentes
        ],
        "curvatura_terminales": terminales,
        "curvatura_interiores": interiores,
        "curvatura_vertices": vertices,
        "curvatura_aristas": cardinalidades,
        "curvatura_pares": pares_totales,
        "curvatura_hessianos": curvaturas,
        "curvatura_lineales": lineales,
        "curvatura_curvos": curvos,
        "curvatura_testigos": nombres,
        "curvatura_testigos_vertices": testigos_vertices,
        "curvatura_testigos_aristas": testigos_aristas,
        "curvatura_testigos_terminales": testigos_terminales,
        "curvatura_testigos_pares": testigos_pares,
        "curvatura_testigos_hessianos": testigos_curvaturas,
        "curvatura_testigos_lineales": testigos_lineales,
        "curvatura_testigos_curvos": testigos_curvos,
        "curvatura_lineal_cierra": lineal_cierra,
        "curvatura_curvatura_cierra": curvatura_cierra,
    }


def _foster_de_la_seccion_dict(
    conductancias: Sequence[Fraction],
    resistencias: Sequence[Fraction],
) -> Fraction:
    return sum(
        (
            conductancia * resistencia
            for conductancia, resistencia in zip(
                conductancias, resistencias
            )
        ),
        Fraction(0),
    )


def _balance_grados_libertad_kron_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    componentes, por_componente = _componentes_del_nervio_kron_dict(
        aristas, num_vertices
    )
    terminales: List[List[int]] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    pares_totales: List[int] = []
    rangos: List[int] = []
    grados: List[int] = []
    bettis: List[int] = []
    conductancias_seccion: List[List[List[int]]] = []
    resistencias_seccion: List[List[List[int]]] = []
    fosters: List[List[int]] = []
    esperados: List[int] = []
    balance_cierra = True
    betti_cierra = True
    foster_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        terminales.append([componente[posicion] for posicion in elegidas])
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        jacobiano, pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        rango = _rango_exacto_dict(jacobiano)
        grados_libertad = len(locales) - rango
        betti = len(locales) - tamano + 1
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        reducido, pares_seccion = _seccion_de_la_reduccion_dict(
            laplaciano, elegidas
        )
        conductancias = tuple(
            -reducido[primero][segundo]
            for primero, segundo in pares_seccion
        )
        resistencias = _resistencias_del_reducido_dict(reducido)
        foster = _foster_de_la_seccion_dict(
            conductancias, resistencias
        )
        esperado = len(elegidas) - 1
        pares_totales.append(len(pares))
        rangos.append(rango)
        grados.append(grados_libertad)
        bettis.append(betti)
        conductancias_seccion.append(
            [_fraccion_dict(valor) for valor in conductancias]
        )
        resistencias_seccion.append(
            [_fraccion_dict(valor) for valor in resistencias]
        )
        fosters.append(_fraccion_dict(foster))
        esperados.append(esperado)
        if grados_libertad < 0 or rango > len(locales):
            balance_cierra = False
        if len(locales) != rango + grados_libertad:
            balance_cierra = False
        if betti != len(locales) - tamano + 1 or betti < 0:
            betti_cierra = False
        if foster != esperado:
            foster_cierra = False
    testigos = (
        ("estrella_3", 4, ((0, 3), (1, 3), (2, 3)), (0, 1, 2), 3, 0, 0, 2),
        ("delta_3", 3, ((0, 1), (0, 2), (1, 2)), (0, 1, 2), 3, 0, 1, 2),
        ("camino_oculto", 3, ((0, 1), (1, 2)), (0, 2), 1, 1, 0, 1),
        (
            "rueda_5",
            5,
            (
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 0),
                (4, 0),
                (4, 1),
                (4, 2),
                (4, 3),
            ),
            (0, 1, 2, 3),
            6,
            2,
            4,
            3,
        ),
    )
    nombres: List[str] = []
    testigos_vertices: List[int] = []
    testigos_aristas: List[int] = []
    testigos_terminales: List[List[int]] = []
    testigos_rangos: List[int] = []
    testigos_grados: List[int] = []
    testigos_betti: List[int] = []
    testigos_foster: List[List[int]] = []
    testigos_esperado: List[int] = []
    for (
        nombre,
        tamano,
        locales,
        elegidas,
        rango_esperado,
        grados_esperados,
        betti_esperado,
        foster_esperado,
    ) in testigos:
        componente = tuple(range(tamano))
        jacobiano, _pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        rango = _rango_exacto_dict(jacobiano)
        grados_libertad = len(locales) - rango
        betti = len(locales) - tamano + 1
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        reducido, pares_seccion = _seccion_de_la_reduccion_dict(
            laplaciano, elegidas
        )
        conductancias = tuple(
            -reducido[primero][segundo]
            for primero, segundo in pares_seccion
        )
        resistencias = _resistencias_del_reducido_dict(reducido)
        foster = _foster_de_la_seccion_dict(
            conductancias, resistencias
        )
        nombres.append(nombre)
        testigos_vertices.append(tamano)
        testigos_aristas.append(len(locales))
        testigos_terminales.append(list(elegidas))
        testigos_rangos.append(rango)
        testigos_grados.append(grados_libertad)
        testigos_betti.append(betti)
        testigos_foster.append(_fraccion_dict(foster))
        testigos_esperado.append(len(elegidas) - 1)
        if rango != rango_esperado or grados_libertad != grados_esperados:
            balance_cierra = False
        if betti != betti_esperado:
            betti_cierra = False
        if foster != foster_esperado:
            foster_cierra = False
    if not (balance_cierra and betti_cierra and foster_cierra):
        raise ValueError(
            "el balance de grados de libertad de Kron no cierra"
        )
    return {
        "balance_componentes": [
            list(componente) for componente in componentes
        ],
        "balance_terminales": terminales,
        "balance_vertices": vertices,
        "balance_aristas": cardinalidades,
        "balance_pares": pares_totales,
        "balance_rangos": rangos,
        "balance_dof": grados,
        "balance_betti": bettis,
        "balance_conductancias_seccion": conductancias_seccion,
        "balance_resistencias_seccion": resistencias_seccion,
        "balance_foster": fosters,
        "balance_foster_esperado": esperados,
        "balance_testigos": nombres,
        "balance_testigos_vertices": testigos_vertices,
        "balance_testigos_aristas": testigos_aristas,
        "balance_testigos_terminales": testigos_terminales,
        "balance_testigos_rangos": testigos_rangos,
        "balance_testigos_grados": testigos_grados,
        "balance_testigos_betti": testigos_betti,
        "balance_testigos_foster": testigos_foster,
        "balance_testigos_esperado": testigos_esperado,
        "balance_balance_cierra": balance_cierra,
        "balance_betti_cierra": betti_cierra,
        "balance_foster_cierra": foster_cierra,
    }


def _nucleo_exacto_dict(
    matriz: Sequence[Sequence[object]], columnas: int
) -> Tuple[Tuple[Fraction, ...], ...]:
    if columnas < 0:
        raise ValueError("el nucleo pide columnas negativas")
    filas = len(matriz)
    trabajo = [[Fraction(valor) for valor in fila] for fila in matriz]
    if any(len(fila) != columnas for fila in trabajo):
        raise ValueError("la matriz del nucleo no es rectangular")
    pivotes: List[int] = []
    rango = 0
    for columna in range(columnas):
        pivote = None
        for fila in range(rango, filas):
            if trabajo[fila][columna] != 0:
                pivote = fila
                break
        if pivote is None:
            continue
        trabajo[rango], trabajo[pivote] = (
            trabajo[pivote],
            trabajo[rango],
        )
        pivote_valor = trabajo[rango][columna]
        trabajo[rango] = [
            valor / pivote_valor for valor in trabajo[rango]
        ]
        for fila in range(filas):
            if fila == rango:
                continue
            factor = trabajo[fila][columna]
            if factor == 0:
                continue
            trabajo[fila] = [
                trabajo[fila][indice]
                - factor * trabajo[rango][indice]
                for indice in range(columnas)
            ]
        pivotes.append(columna)
        rango += 1
        if rango == filas:
            break
    libres = [
        columna for columna in range(columnas) if columna not in pivotes
    ]
    base: List[Tuple[Fraction, ...]] = []
    for libre in libres:
        vector = [Fraction(0)] * columnas
        vector[libre] = Fraction(1)
        for fila, columna in enumerate(pivotes):
            vector[columna] = -trabajo[fila][libre]
        base.append(tuple(vector))
    return tuple(base)


def _polinomio_caracteristico_racional_dict(
    matriz: Sequence[Sequence[Fraction]],
) -> Tuple[Fraction, ...]:
    tamano = len(matriz)
    if any(len(fila) != tamano for fila in matriz):
        raise ValueError("la matriz del polinomio no es cuadrada")
    ascendentes = [Fraction(0)] * (tamano + 1)
    if tamano == 0:
        ascendentes[0] = Fraction(1)
        return tuple(ascendentes)

    def producto(
        izquierda: Sequence[Sequence[Fraction]],
        derecha: Sequence[Sequence[Fraction]],
    ) -> List[List[Fraction]]:
        return [
            [
                sum(
                    (
                        izquierda[fila][intermedio]
                        * derecha[intermedio][columna]
                        for intermedio in range(tamano)
                    ),
                    Fraction(0),
                )
                for columna in range(tamano)
            ]
            for fila in range(tamano)
        ]

    actual = [
        [Fraction(1 if fila == columna else 0) for columna in range(tamano)]
        for fila in range(tamano)
    ]
    potencias = [Fraction(0)] * (tamano + 1)
    for orden in range(1, tamano + 1):
        actual = producto(actual, matriz)
        potencias[orden] = sum(
            (actual[fila][fila] for fila in range(tamano)), Fraction(0)
        )
    ascendentes[tamano] = Fraction(1)
    for orden in range(1, tamano + 1):
        suma = potencias[orden] + sum(
            (
                ascendentes[tamano - orden + indice] * potencias[indice]
                for indice in range(1, orden)
            ),
            Fraction(0),
        )
        ascendentes[tamano - orden] = -suma / orden
    return tuple(ascendentes)


def _kirchhoff_de_frontera_dict(
    reducido: Sequence[Sequence[Fraction]],
) -> Fraction:
    return sum(_resistencias_del_reducido_dict(reducido), Fraction(0))


def _clasificar_aristas_kron_dict(
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    terminales: Sequence[int],
) -> Tuple[
    int,
    Tuple[Tuple[Fraction, ...], ...],
    Tuple[str, ...],
    Tuple[int, ...],
]:
    jacobiano, _pares = _jacobiano_de_la_reduccion_dict(
        locales, componente, terminales
    )
    cantidad = len(locales)
    filas = len(jacobiano)
    rango = _rango_exacto_dict(jacobiano)
    nucleo = _nucleo_exacto_dict(jacobiano, cantidad)
    etiquetas: List[str] = []
    for arista in range(cantidad):
        if all(vector[arista] == 0 for vector in nucleo):
            etiquetas.append("identificable")
        else:
            etiquetas.append("acoplada_a_fibra_interior")
    columnas_nulas = tuple(
        arista
        for arista in range(cantidad)
        if all(jacobiano[fila][arista] == 0 for fila in range(filas))
    )
    return rango, nucleo, tuple(etiquetas), columnas_nulas


def _identificabilidad_aristas_kron_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    componentes, por_componente = _componentes_del_nervio_kron_dict(
        aristas, num_vertices
    )
    terminales: List[List[int]] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    pares_totales: List[int] = []
    rangos: List[int] = []
    grados: List[int] = []
    nucleos: List[List[List[List[int]]]] = []
    etiquetas: List[List[str]] = []
    identificables: List[int] = []
    acopladas: List[int] = []
    nulas: List[List[int]] = []
    particion_cierra = True
    nucleo_cierra = True
    rango_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        jacobiano, pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        cantidad = len(locales)
        filas = len(jacobiano)
        rango, nucleo, marcas, columnas_nulas = (
            _clasificar_aristas_kron_dict(locales, componente, elegidas)
        )
        terminales.append(
            [componente[posicion] for posicion in elegidas]
        )
        vertices.append(tamano)
        cardinalidades.append(cantidad)
        pares_totales.append(len(pares))
        rangos.append(rango)
        grados.append(cantidad - rango)
        nucleos.append(
            [
                [_fraccion_dict(valor) for valor in vector]
                for vector in nucleo
            ]
        )
        etiquetas.append(list(marcas))
        identificables.append(
            sum(1 for marca in marcas if marca == "identificable")
        )
        acopladas.append(
            sum(
                1
                for marca in marcas
                if marca == "acoplada_a_fibra_interior"
            )
        )
        nulas.append(list(columnas_nulas))
        if len(nucleo) != cantidad - rango:
            nucleo_cierra = False
        for vector in nucleo:
            for fila in range(filas):
                producto = sum(
                    (
                        jacobiano[fila][columna] * vector[columna]
                        for columna in range(cantidad)
                    ),
                    Fraction(0),
                )
                if producto != 0:
                    nucleo_cierra = False
        for arista in range(cantidad):
            menor = [
                [
                    jacobiano[fila][columna]
                    for columna in range(cantidad)
                    if columna != arista
                ]
                for fila in range(filas)
            ]
            esperada = (
                "identificable"
                if _rango_exacto_dict(menor) == rango - 1
                else "acoplada_a_fibra_interior"
            )
            if esperada != marcas[arista]:
                rango_cierra = False
        if identificables[-1] + acopladas[-1] != cantidad:
            particion_cierra = False
        for arista in columnas_nulas:
            if marcas[arista] != "acoplada_a_fibra_interior":
                particion_cierra = False
    testigos = (
        (
            "estrella_3",
            4,
            ((0, 3), (1, 3), (2, 3)),
            (0, 1, 2),
            ("identificable",) * 3,
        ),
        (
            "delta_3",
            3,
            ((0, 1), (0, 2), (1, 2)),
            (0, 1, 2),
            ("identificable",) * 3,
        ),
        (
            "camino_oculto",
            3,
            ((0, 1), (1, 2)),
            (0, 2),
            ("acoplada_a_fibra_interior",) * 2,
        ),
        (
            "rueda_5",
            5,
            (
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 0),
                (4, 0),
                (4, 1),
                (4, 2),
                (4, 3),
            ),
            (0, 1, 2, 3),
            ("acoplada_a_fibra_interior",) * 8,
        ),
        (
            "mezcla_b",
            4,
            ((0, 1), (1, 2), (0, 3), (2, 3)),
            (0, 1, 2),
            (
                "identificable",
                "identificable",
                "acoplada_a_fibra_interior",
                "acoplada_a_fibra_interior",
            ),
        ),
        (
            "apendice",
            4,
            ((0, 1), (1, 2), (2, 3)),
            (0, 1, 2),
            (
                "identificable",
                "identificable",
                "acoplada_a_fibra_interior",
            ),
        ),
    )
    nombres: List[str] = []
    testigos_vertices: List[int] = []
    testigos_aristas: List[int] = []
    testigos_terminales: List[List[int]] = []
    testigos_etiquetas: List[List[str]] = []
    testigos_identificables: List[int] = []
    testigos_grados: List[int] = []
    for nombre, tamano, locales, elegidas, esperadas in testigos:
        componente = tuple(range(tamano))
        rango, _nucleo, marcas, _nulas = _clasificar_aristas_kron_dict(
            locales, componente, elegidas
        )
        nombres.append(nombre)
        testigos_vertices.append(tamano)
        testigos_aristas.append(len(locales))
        testigos_terminales.append(list(elegidas))
        testigos_etiquetas.append(list(marcas))
        testigos_identificables.append(
            sum(1 for marca in marcas if marca == "identificable")
        )
        testigos_grados.append(len(locales) - rango)
        if marcas != esperadas:
            particion_cierra = False
    return {
        "id_aristas_componentes": [
            list(componente) for componente in componentes
        ],
        "id_aristas_terminales": terminales,
        "id_aristas_vertices": vertices,
        "id_aristas_total": cardinalidades,
        "id_aristas_pares": pares_totales,
        "id_aristas_rangos": rangos,
        "id_aristas_dof": grados,
        "id_aristas_nucleos": nucleos,
        "id_aristas_etiquetas": etiquetas,
        "id_aristas_identificables": identificables,
        "id_aristas_acopladas": acopladas,
        "id_aristas_columnas_nulas": nulas,
        "id_aristas_testigos": nombres,
        "id_aristas_testigos_vertices": testigos_vertices,
        "id_aristas_testigos_aristas": testigos_aristas,
        "id_aristas_testigos_terminales": testigos_terminales,
        "id_aristas_testigos_etiquetas": testigos_etiquetas,
        "id_aristas_testigos_identificables": testigos_identificables,
        "id_aristas_testigos_grados": testigos_grados,
        "id_aristas_particion_cierra": particion_cierra,
        "id_aristas_nucleo_cierra": nucleo_cierra,
        "id_aristas_rango_cierra": rango_cierra,
    }


def _monotonicidad_rayleigh_schur_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    componentes, por_componente = _componentes_del_nervio_kron_dict(
        aristas, num_vertices
    )
    terminales: List[List[int]] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    pares_totales: List[int] = []
    kirchhoff: List[List[int]] = []
    kirchhoff_perturbado: List[List[List[int]]] = []
    deltas: List[List[List[int]]] = []
    estrictos: List[List[bool]] = []
    nulas: List[List[int]] = []
    resistencias: List[List[List[int]]] = []
    resistencias_perturbadas: List[List[List[List[int]]]] = []
    monotonias: List[bool] = []
    resistencias_monotonas: List[bool] = []
    monotonia_cierra = True
    estricto_cierra = True
    resistencia_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        cantidad = len(locales)
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        base, _pares = _seccion_de_la_reduccion_dict(
            laplaciano, elegidas
        )
        base_resistencias = _resistencias_del_reducido_dict(base)
        base_kirchhoff = _kirchhoff_de_frontera_dict(base)
        _rango, _nucleo, _marcas, columnas_nulas = (
            _clasificar_aristas_kron_dict(locales, componente, elegidas)
        )
        jacobiano, pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        posicion = {
            vertice: orden for orden, vertice in enumerate(componente)
        }
        filas = len(jacobiano)
        valores: List[List[int]] = []
        caidas: List[List[int]] = []
        marcas: List[bool] = []
        resistencias_arista: List[List[List[int]]] = []
        monotona = True
        monotona_resistencia = True
        for arista in range(cantidad):
            ponderadas = [
                (
                    posicion[primero],
                    posicion[segundo],
                    Fraction(2 if orden == arista else 1),
                )
                for orden, (primero, segundo) in enumerate(locales)
            ]
            laplaciano_perturbado = _laplaciano_ponderado_dict(
                tamano, ponderadas
            )
            reducido = _schur_exacto_dict(laplaciano_perturbado, elegidas)
            resistencias_nuevas = _resistencias_del_reducido_dict(reducido)
            kirchhoff_nuevo = _kirchhoff_de_frontera_dict(reducido)
            caida = kirchhoff_nuevo - base_kirchhoff
            valores.append(_fraccion_dict(kirchhoff_nuevo))
            caidas.append(_fraccion_dict(caida))
            marcas.append(caida < 0)
            resistencias_arista.append(
                [_fraccion_dict(valor) for valor in resistencias_nuevas]
            )
            columna_nula = all(
                jacobiano[fila][arista] == 0 for fila in range(filas)
            )
            if (caida < 0) != (not columna_nula):
                estricto_cierra = False
            if caida > 0:
                monotona = False
            if any(
                nueva > previa
                for nueva, previa in zip(
                    resistencias_nuevas, base_resistencias
                )
            ):
                monotona_resistencia = False
        if not monotona:
            monotonia_cierra = False
        if not monotona_resistencia:
            resistencia_cierra = False
        if tuple(
            arista for arista in range(cantidad) if not marcas[arista]
        ) != columnas_nulas:
            estricto_cierra = False
        terminales.append([componente[posicion] for posicion in elegidas])
        vertices.append(tamano)
        cardinalidades.append(cantidad)
        pares_totales.append(len(pares))
        kirchhoff.append(_fraccion_dict(base_kirchhoff))
        kirchhoff_perturbado.append(valores)
        deltas.append(caidas)
        estrictos.append(marcas)
        nulas.append(list(columnas_nulas))
        resistencias.append(
            [_fraccion_dict(valor) for valor in base_resistencias]
        )
        resistencias_perturbadas.append(resistencias_arista)
        monotonias.append(monotona)
        resistencias_monotonas.append(monotona_resistencia)
    testigos = (
        (
            "estrella_3",
            4,
            ((0, 3), (1, 3), (2, 3)),
            (0, 1, 2),
            (Fraction(-1),) * 3,
        ),
        (
            "delta_3",
            3,
            ((0, 1), (0, 2), (1, 2)),
            (0, 1, 2),
            (Fraction(-2, 5),) * 3,
        ),
        (
            "camino_oculto",
            3,
            ((0, 1), (1, 2)),
            (0, 2),
            (Fraction(-1, 2),) * 2,
        ),
        (
            "rueda_5",
            5,
            (
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 0),
                (4, 0),
                (4, 1),
                (4, 2),
                (4, 3),
            ),
            (0, 1, 2, 3),
            (Fraction(-136, 345),) * 4 + (Fraction(-59, 330),) * 4,
        ),
        (
            "mezcla_b",
            4,
            ((0, 1), (1, 2), (0, 3), (2, 3)),
            (0, 1, 2),
            (
                Fraction(-1, 2),
                Fraction(-1, 2),
                Fraction(-3, 14),
                Fraction(-3, 14),
            ),
        ),
        (
            "apendice",
            4,
            ((0, 1), (1, 2), (2, 3)),
            (0, 1, 2),
            (Fraction(-1), Fraction(-1), Fraction(0)),
        ),
    )
    nombres: List[str] = []
    testigos_vertices: List[int] = []
    testigos_aristas: List[int] = []
    testigos_terminales: List[List[int]] = []
    testigos_kirchhoff: List[List[int]] = []
    testigos_deltas: List[List[List[int]]] = []
    testigos_estrictos: List[List[bool]] = []
    for nombre, tamano, locales, elegidas, esperadas in testigos:
        componente = tuple(range(tamano))
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        base, _pares = _seccion_de_la_reduccion_dict(
            laplaciano, elegidas
        )
        base_kirchhoff = _kirchhoff_de_frontera_dict(base)
        caidas: List[Fraction] = []
        for arista in range(len(locales)):
            ponderadas = [
                (
                    primero,
                    segundo,
                    Fraction(2 if orden == arista else 1),
                )
                for orden, (primero, segundo) in enumerate(locales)
            ]
            reducido = _schur_exacto_dict(
                _laplaciano_ponderado_dict(tamano, ponderadas), elegidas
            )
            caidas.append(
                _kirchhoff_de_frontera_dict(reducido) - base_kirchhoff
            )
        marcas = tuple(caida < 0 for caida in caidas)
        nombres.append(nombre)
        testigos_vertices.append(tamano)
        testigos_aristas.append(len(locales))
        testigos_terminales.append(list(elegidas))
        testigos_kirchhoff.append(_fraccion_dict(base_kirchhoff))
        testigos_deltas.append([_fraccion_dict(caida) for caida in caidas])
        testigos_estrictos.append(list(marcas))
        if tuple(caidas) != esperadas:
            monotonia_cierra = False
        if marcas != tuple(caida < 0 for caida in esperadas):
            estricto_cierra = False
    return {
        "monotonia_componentes": [
            list(componente) for componente in componentes
        ],
        "monotonia_terminales": terminales,
        "monotonia_vertices": vertices,
        "monotonia_aristas": cardinalidades,
        "monotonia_pares": pares_totales,
        "monotonia_kirchhoff": kirchhoff,
        "monotonia_kirchhoff_perturbado": kirchhoff_perturbado,
        "monotonia_deltas": deltas,
        "monotonia_estrictos": estrictos,
        "monotonia_columnas_nulas": nulas,
        "monotonia_resistencias": resistencias,
        "monotonia_resistencias_perturbadas": resistencias_perturbadas,
        "monotonia_componentes_monotonas": monotonias,
        "monotonia_resistencias_monotonas": resistencias_monotonas,
        "monotonia_testigos": nombres,
        "monotonia_testigos_vertices": testigos_vertices,
        "monotonia_testigos_aristas": testigos_aristas,
        "monotonia_testigos_terminales": testigos_terminales,
        "monotonia_testigos_kirchhoff": testigos_kirchhoff,
        "monotonia_testigos_deltas": testigos_deltas,
        "monotonia_testigos_estrictos": testigos_estrictos,
        "monotonia_monotonia_cierra": monotonia_cierra,
        "monotonia_estricto_cierra": estricto_cierra,
        "monotonia_resistencia_cierra": resistencia_cierra,
    }


def _espectro_steklov_frontera_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    componentes, por_componente = _componentes_del_nervio_kron_dict(
        aristas, num_vertices
    )
    terminales: List[List[int]] = []
    interiores: List[int] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    pares_totales: List[int] = []
    grados: List[int] = []
    polinomios: List[List[List[int]]] = []
    trazas: List[List[int]] = []
    taus: List[List[int]] = []
    kirchhoff: List[List[int]] = []
    formulas: List[List[int]] = []
    inferiores: List[List[int]] = []
    superiores: List[List[int]] = []
    certificados: List[bool] = []
    espectro_cierra = True
    kirchhoff_cierra = True
    rayleigh_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        laplaciano = _laplaciano_de_componente_dict(locales, componente)
        reducido, pares = _seccion_de_la_reduccion_dict(
            laplaciano, elegidas
        )
        lado = len(elegidas)
        polinomio = _polinomio_caracteristico_racional_dict(reducido)
        traza = sum(
            (reducido[posicion][posicion] for posicion in range(lado)),
            Fraction(0),
        )
        tau = _cofactor_de_laplaciano_dict(reducido)
        base_kirchhoff = _kirchhoff_de_frontera_dict(reducido)
        formula = Fraction(0)
        inferior = Fraction(0)
        superior = Fraction(0)
        certificado = True
        if lado >= 2:
            if polinomio[0] != 0 or polinomio[lado] != 1:
                espectro_cierra = False
            if polinomio[lado - 1] != -traza:
                espectro_cierra = False
            if polinomio[1] != (-1) ** (lado - 1) * lado * tau:
                espectro_cierra = False
            if polinomio[1] == 0:
                espectro_cierra = False
                formula = Fraction(0)
            else:
                formula = -Fraction(lado) * polinomio[2] / polinomio[1]
            if formula != base_kirchhoff:
                kirchhoff_cierra = False
            if base_kirchhoff > 0:
                inferior = Fraction(lado) / base_kirchhoff
                superior = Fraction(lado * (lado - 1)) / base_kirchhoff
            resto = polinomio[1:]
            valor = Fraction(0)
            for coeficiente in reversed(resto):
                valor = valor * inferior + coeficiente
            certificado = (-1) ** (lado - 1) * valor >= 0
            if not certificado:
                rayleigh_cierra = False
            if not (inferior <= superior and inferior > 0):
                rayleigh_cierra = False
        else:
            if polinomio != (Fraction(0), Fraction(1)):
                espectro_cierra = False
            if base_kirchhoff != 0:
                kirchhoff_cierra = False
        terminales.append([componente[posicion] for posicion in elegidas])
        interiores.append(tamano - lado)
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        pares_totales.append(len(pares))
        grados.append(lado)
        polinomios.append([_fraccion_dict(valor) for valor in polinomio])
        trazas.append(_fraccion_dict(traza))
        taus.append(_fraccion_dict(tau))
        kirchhoff.append(_fraccion_dict(base_kirchhoff))
        formulas.append(_fraccion_dict(formula))
        inferiores.append(_fraccion_dict(inferior))
        superiores.append(_fraccion_dict(superior))
        certificados.append(certificado)
    testigos = (
        (
            "estrella_3",
            4,
            ((0, 3), (1, 3), (2, 3)),
            (0, 1, 2),
            (Fraction(0), Fraction(1), Fraction(-2), Fraction(1)),
            Fraction(6),
            Fraction(1, 2),
            Fraction(1),
        ),
        (
            "delta_3",
            3,
            ((0, 1), (0, 2), (1, 2)),
            (0, 1, 2),
            (Fraction(0), Fraction(9), Fraction(-6), Fraction(1)),
            Fraction(2),
            Fraction(3, 2),
            Fraction(3),
        ),
        (
            "camino_oculto",
            3,
            ((0, 1), (1, 2)),
            (0, 2),
            (Fraction(0), Fraction(-1), Fraction(1)),
            Fraction(2),
            Fraction(1),
            Fraction(1),
        ),
        (
            "rueda_5",
            5,
            (
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 0),
                (4, 0),
                (4, 1),
                (4, 2),
                (4, 3),
            ),
            (0, 1, 2, 3),
            (
                Fraction(0),
                Fraction(-45),
                Fraction(39),
                Fraction(-11),
                Fraction(1),
            ),
            Fraction(52, 15),
            Fraction(15, 13),
            Fraction(45, 13),
        ),
        (
            "mezcla_b",
            4,
            ((0, 1), (1, 2), (0, 3), (2, 3)),
            (0, 1, 2),
            (Fraction(0), Fraction(6), Fraction(-5), Fraction(1)),
            Fraction(5, 2),
            Fraction(6, 5),
            Fraction(12, 5),
        ),
        (
            "apendice",
            4,
            ((0, 1), (1, 2), (2, 3)),
            (0, 1, 2),
            (Fraction(0), Fraction(3), Fraction(-4), Fraction(1)),
            Fraction(4),
            Fraction(3, 4),
            Fraction(3, 2),
        ),
    )
    nombres: List[str] = []
    testigos_vertices: List[int] = []
    testigos_terminales: List[List[int]] = []
    testigos_polinomios: List[List[List[int]]] = []
    testigos_kirchhoff: List[List[int]] = []
    testigos_inferiores: List[List[int]] = []
    testigos_superiores: List[List[int]] = []
    for (
        nombre,
        tamano,
        locales,
        elegidas,
        polinomio_esperado,
        kirchhoff_esperado,
        inferior_esperada,
        superior_esperada,
    ) in testigos:
        componente = tuple(range(tamano))
        reducido, _pares = _seccion_de_la_reduccion_dict(
            _laplaciano_de_componente_dict(locales, componente), elegidas
        )
        lado = len(elegidas)
        polinomio = _polinomio_caracteristico_racional_dict(reducido)
        base_kirchhoff = _kirchhoff_de_frontera_dict(reducido)
        inferior = (
            Fraction(lado) / base_kirchhoff if lado >= 2 else Fraction(0)
        )
        superior = (
            Fraction(lado * (lado - 1)) / base_kirchhoff
            if lado >= 2
            else Fraction(0)
        )
        nombres.append(nombre)
        testigos_vertices.append(tamano)
        testigos_terminales.append(list(elegidas))
        testigos_polinomios.append(
            [_fraccion_dict(valor) for valor in polinomio]
        )
        testigos_kirchhoff.append(_fraccion_dict(base_kirchhoff))
        testigos_inferiores.append(_fraccion_dict(inferior))
        testigos_superiores.append(_fraccion_dict(superior))
        if polinomio != polinomio_esperado:
            espectro_cierra = False
        if base_kirchhoff != kirchhoff_esperado:
            kirchhoff_cierra = False
        if inferior != inferior_esperada or superior != superior_esperada:
            rayleigh_cierra = False
    return {
        "steklov_componentes": [
            list(componente) for componente in componentes
        ],
        "steklov_terminales": terminales,
        "steklov_interiores": interiores,
        "steklov_vertices": vertices,
        "steklov_aristas": cardinalidades,
        "steklov_pares": pares_totales,
        "steklov_grados": grados,
        "steklov_polinomios": polinomios,
        "steklov_trazas": trazas,
        "steklov_taus": taus,
        "steklov_kirchhoff": kirchhoff,
        "steklov_kirchhoff_formula": formulas,
        "steklov_cotas_inferiores": inferiores,
        "steklov_cotas_superiores": superiores,
        "steklov_certificados": certificados,
        "steklov_testigos": nombres,
        "steklov_testigos_vertices": testigos_vertices,
        "steklov_testigos_terminales": testigos_terminales,
        "steklov_testigos_polinomios": testigos_polinomios,
        "steklov_testigos_kirchhoff": testigos_kirchhoff,
        "steklov_testigos_cotas_inferiores": testigos_inferiores,
        "steklov_testigos_cotas_superiores": testigos_superiores,
        "steklov_espectro_cierra": espectro_cierra,
        "steklov_kirchhoff_cierra": kirchhoff_cierra,
        "steklov_rayleigh_cierra": rayleigh_cierra,
    }


def _podar_polinomio_dict(
    coeficientes: Sequence[Fraction],
) -> Tuple[Fraction, ...]:
    """Quita los ceros de mayor grado; el polinomio cero es `(0,)` (48a)."""

    podado = [Fraction(valor) for valor in coeficientes]
    while len(podado) > 1 and podado[-1] == 0:
        podado.pop()
    return tuple(podado) if podado else (Fraction(0),)


def _sumar_polinomios_dict(
    izquierda: Sequence[Fraction], derecha: Sequence[Fraction]
) -> Tuple[Fraction, ...]:
    """Suma exacta de polinomios en coeficientes ascendentes (48a)."""

    largo = max(len(izquierda), len(derecha))
    return _podar_polinomio_dict(
        tuple(
            (izquierda[indice] if indice < len(izquierda) else Fraction(0))
            + (derecha[indice] if indice < len(derecha) else Fraction(0))
            for indice in range(largo)
        )
    )


def _restar_polinomios_dict(
    izquierda: Sequence[Fraction], derecha: Sequence[Fraction]
) -> Tuple[Fraction, ...]:
    """Resta exacta de polinomios en coeficientes ascendentes (48a)."""

    largo = max(len(izquierda), len(derecha))
    return _podar_polinomio_dict(
        tuple(
            (izquierda[indice] if indice < len(izquierda) else Fraction(0))
            - (derecha[indice] if indice < len(derecha) else Fraction(0))
            for indice in range(largo)
        )
    )


def _multiplicar_polinomios_racionales_dict(
    izquierda: Sequence[Fraction], derecha: Sequence[Fraction]
) -> Tuple[Fraction, ...]:
    """Producto exacto de polinomios en coeficientes ascendentes (48a)."""

    producto = [Fraction(0)] * (len(izquierda) + len(derecha) - 1)
    for fila, primero in enumerate(izquierda):
        if primero == 0:
            continue
        for columna, segundo in enumerate(derecha):
            producto[fila + columna] += primero * segundo
    return _podar_polinomio_dict(producto)


def _dividir_polinomios_racionales_dict(
    dividendo: Sequence[Fraction], divisor: Sequence[Fraction]
) -> Tuple[Tuple[Fraction, ...], Tuple[Fraction, ...]]:
    """Division exacta larga: devuelve `(cociente, resto)` (48a)."""

    resto = [Fraction(valor) for valor in dividendo]
    while len(resto) > 1 and resto[-1] == 0:
        resto.pop()
    normalizado = [Fraction(valor) for valor in divisor]
    while len(normalizado) > 1 and normalizado[-1] == 0:
        normalizado.pop()
    if not normalizado or normalizado == [Fraction(0)]:
        raise ValueError("la division polinomica exige divisor no nulo")
    if not resto:
        resto = [Fraction(0)]
    grado_divisor = len(normalizado) - 1
    cociente = [Fraction(0)] * max(0, len(resto) - grado_divisor)
    while len(resto) - 1 >= grado_divisor and resto != [Fraction(0)]:
        factor = resto[-1] / normalizado[-1]
        desplazamiento = len(resto) - 1 - grado_divisor
        cociente[desplazamiento] = factor
        if factor != 0:
            for indice in range(len(normalizado)):
                resto[indice + desplazamiento] -= (
                    factor * normalizado[indice]
                )
        while len(resto) > 1 and resto[-1] == 0:
            resto.pop()
    return _podar_polinomio_dict(cociente), _podar_polinomio_dict(resto)


def _monico_polinomio_dict(
    coeficientes: Sequence[Fraction],
) -> Tuple[Fraction, ...]:
    """Normaliza a coeficiente principal `1`; el cero queda `(0,)` (48a)."""

    podado = _podar_polinomio_dict(coeficientes)
    if podado == (Fraction(0),):
        return podado
    principal = podado[-1]
    return tuple(valor / principal for valor in podado)


def _mcd_polinomios_dict(
    izquierda: Sequence[Fraction], derecha: Sequence[Fraction]
) -> Tuple[Fraction, ...]:
    """Maximo comun divisor monico exacto por Euclides (48a)."""

    primero = _podar_polinomio_dict(izquierda)
    segundo = _podar_polinomio_dict(derecha)
    while segundo != (Fraction(0),):
        _cociente, resto = _dividir_polinomios_racionales_dict(
            primero, segundo
        )
        primero, segundo = segundo, resto
    return _monico_polinomio_dict(primero)


def _polinomio_libre_de_cuadrados_dict(
    coeficientes: Sequence[Fraction],
) -> Tuple[Fraction, ...]:
    """Parte libre de cuadrados monica `p / gcd(p, p')` (48a)."""

    podado = _podar_polinomio_dict(coeficientes)
    if len(podado) <= 1:
        return podado
    derivada = _podar_polinomio_dict(_derivar_polinomio_dict(podado))
    comun = _mcd_polinomios_dict(podado, derivada)
    if comun == (Fraction(0),):
        return _monico_polinomio_dict(podado)
    cociente, _resto = _dividir_polinomios_racionales_dict(podado, comun)
    return _monico_polinomio_dict(cociente)


def _cadena_sturm_dict(
    coeficientes: Sequence[Fraction],
) -> Tuple[Tuple[Fraction, ...], ...]:
    """Cadena de Sturm de la parte libre de cuadrados (48a)."""

    base = _polinomio_libre_de_cuadrados_dict(coeficientes)
    if len(base) <= 1:
        return (base,)
    cadena: List[Tuple[Fraction, ...]] = [
        base,
        _podar_polinomio_dict(_derivar_polinomio_dict(base)),
    ]
    while len(cadena[-1]) > 1:
        _cociente, resto = _dividir_polinomios_racionales_dict(
            cadena[-2], cadena[-1]
        )
        resto = _podar_polinomio_dict(resto)
        if resto == (Fraction(0),):
            break
        cadena.append(tuple(-valor for valor in resto))
    return tuple(cadena)


def _variaciones_de_la_cadena_dict(
    cadena: Sequence[Sequence[Fraction]], punto: Fraction
) -> int:
    """Cambios de signo de una cadena de Sturm en `punto` (48a)."""

    signos: List[int] = []
    for polinomio in cadena:
        valor = _evaluar_polinomio_dict(polinomio, punto)
        if valor > 0:
            signos.append(1)
        elif valor < 0:
            signos.append(-1)
    return sum(
        1
        for indice in range(1, len(signos))
        if signos[indice] != signos[indice - 1]
    )


def _contar_raices_abiertas_dict(
    cadena: Sequence[Sequence[Fraction]],
    inferior: Fraction,
    superior: Fraction,
) -> int:
    """Raices distintas en `(inferior, superior)` por Sturm (48a)."""

    if inferior == superior:
        return 0
    total = _variaciones_de_la_cadena_dict(
        cadena, inferior
    ) - _variaciones_de_la_cadena_dict(cadena, superior)
    if _evaluar_polinomio_dict(cadena[0], superior) == 0:
        total -= 1
    return total


def _aislar_raiz_minima_dict(
    coeficientes: Sequence[Fraction], cota: Fraction
) -> Tuple[Fraction, Fraction]:
    """Intervalo racional que aisla la menor raiz positiva (48a)."""

    cadena = _cadena_sturm_dict(coeficientes)
    inferior = Fraction(0)
    superior = Fraction(cota)
    if superior <= 0:
        return Fraction(0), Fraction(0)
    while _contar_raices_abiertas_dict(cadena, inferior, superior) == 0:
        superior = superior * 2
    if (
        _evaluar_polinomio_dict(cadena[0], superior) == 0
        and _contar_raices_abiertas_dict(cadena, inferior, superior) == 0
    ):
        return superior, superior
    for _paso in range(400):
        if superior - inferior <= Fraction(1, 64):
            break
        medio = (inferior + superior) / 2
        if (
            _evaluar_polinomio_dict(cadena[0], medio) == 0
            and _contar_raices_abiertas_dict(cadena, inferior, medio) == 0
        ):
            return medio, medio
        if _contar_raices_abiertas_dict(cadena, inferior, medio) == 0:
            inferior = medio
        else:
            superior = medio
    return inferior, superior


def _multiplicidad_de_la_raiz_dict(
    coeficientes: Sequence[Fraction],
    inferior: Fraction,
    superior: Fraction,
) -> int:
    """Multiplicidad de la unica raiz de `p` en el intervalo (48a)."""

    actual = _podar_polinomio_dict(coeficientes)
    multiplicidad = 0
    while len(actual) > 1:
        if inferior == superior:
            if _evaluar_polinomio_dict(actual, inferior) != 0:
                break
        else:
            if (
                _contar_raices_abiertas_dict(
                    _cadena_sturm_dict(actual), inferior, superior
                )
                == 0
            ):
                break
        multiplicidad += 1
        actual = _mcd_polinomios_dict(
            actual, _podar_polinomio_dict(_derivar_polinomio_dict(actual))
        )
    return multiplicidad


def _jacobiano_ponderado_de_la_reduccion_dict(
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    terminales: Sequence[int],
    pesos: Sequence[Fraction],
) -> Tuple[List[List[Fraction]], Tuple[Tuple[int, int], ...]]:
    """Jacobiano exacto `-d(L_red(w))/dw_e` en pesos racionales (48c)."""

    tamano = len(componente)
    if len(pesos) != len(locales):
        raise ValueError("el jacobiano ponderado exige un peso por arista")
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    pares = _pares_kron_dict(len(terminales))
    filas: List[List[Fraction]] = [[] for _ in pares]
    for arista in range(len(locales)):
        laplaciano = [
            [_DualKronDict(0)] * tamano for _ in range(tamano)
        ]
        for orden, (primero, segundo) in enumerate(locales):
            izquierda = posicion[primero]
            derecha = posicion[segundo]
            peso = _DualKronDict(
                pesos[orden], 1 if orden == arista else 0
            )
            laplaciano[izquierda][izquierda] = (
                laplaciano[izquierda][izquierda] + peso
            )
            laplaciano[derecha][derecha] = (
                laplaciano[derecha][derecha] + peso
            )
            laplaciano[izquierda][derecha] = (
                laplaciano[izquierda][derecha] - peso
            )
            laplaciano[derecha][izquierda] = (
                laplaciano[derecha][izquierda] - peso
            )
        reducido = _schur_exacto_dict(laplaciano, terminales)
        for fila, (primero, segundo) in enumerate(pares):
            filas[fila].append(-reducido[primero][segundo].epsilon)
    return filas, pares


def _matroide_de_columnas_dict(
    matriz: Sequence[Sequence[Fraction]], columnas: int
) -> Tuple[int, Tuple[int, ...], Tuple[Tuple[int, ...], ...]]:
    """Rango, coloops y clases acopladas de las columnas de una matriz (48b)."""

    if columnas < 0:
        raise ValueError("el matroide pide columnas negativas")
    trabajo = [[Fraction(valor) for valor in fila] for fila in matriz]
    if any(len(fila) != columnas for fila in trabajo):
        raise ValueError("la matriz del matroide no es rectangular")
    filas = len(trabajo)
    pivotes: List[int] = []
    rango = 0
    for columna in range(columnas):
        pivote = None
        for fila in range(rango, filas):
            if trabajo[fila][columna] != 0:
                pivote = fila
                break
        if pivote is None:
            continue
        trabajo[rango], trabajo[pivote] = trabajo[pivote], trabajo[rango]
        principal = trabajo[rango][columna]
        trabajo[rango] = [valor / principal for valor in trabajo[rango]]
        for fila in range(filas):
            if fila == rango:
                continue
            factor = trabajo[fila][columna]
            if factor == 0:
                continue
            trabajo[fila] = [
                trabajo[fila][indice] - factor * trabajo[rango][indice]
                for indice in range(columnas)
            ]
        pivotes.append(columna)
        rango += 1
        if rango == filas:
            break
    fila_de = {columna: fila for fila, columna in enumerate(pivotes)}
    libres = [
        columna for columna in range(columnas) if columna not in fila_de
    ]
    padre = list(range(columnas))

    def encontrar(elemento: int) -> int:
        while padre[elemento] != elemento:
            padre[elemento] = padre[padre[elemento]]
            elemento = padre[elemento]
        return elemento

    def unir(primero: int, segundo: int) -> None:
        raiz_primera = encontrar(primero)
        raiz_segunda = encontrar(segundo)
        if raiz_primera != raiz_segunda:
            padre[raiz_segunda] = raiz_primera

    en_circuito: set = set()
    for libre in libres:
        soporte = {libre}
        for columna in pivotes:
            if trabajo[fila_de[columna]][libre] != 0:
                soporte.add(columna)
        en_circuito |= soporte
        base = min(soporte)
        for elemento in soporte:
            unir(base, elemento)
    grupos: Dict[int, List[int]] = {}
    for elemento in range(columnas):
        grupos.setdefault(encontrar(elemento), []).append(elemento)
    clases = tuple(
        sorted(tuple(sorted(grupo)) for grupo in grupos.values())
    )
    coloops = tuple(
        elemento
        for elemento in range(columnas)
        if elemento not in en_circuito
    )
    return rango, coloops, clases


def _certificado_sturm_steklov_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    componentes, por_componente = _componentes_del_nervio_kron_dict(
        aristas, num_vertices
    )
    terminales: List[List[int]] = []
    interiores: List[int] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    grados: List[int] = []
    polinomios: List[List[List[int]]] = []
    libres: List[List[List[int]]] = []
    cuentas: List[int] = []
    t0s: List[List[int]] = []
    inferiores: List[List[int]] = []
    superiores: List[List[int]] = []
    anchos: List[List[int]] = []
    multiplicidades: List[int] = []
    certificados: List[bool] = []
    sturm_cierra = True
    aislamiento_cierra = True
    multiplicidad_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        reducido, _pares = _seccion_de_la_reduccion_dict(
            _laplaciano_de_componente_dict(locales, componente), elegidas
        )
        lado = len(elegidas)
        polinomio = _polinomio_caracteristico_racional_dict(reducido)
        base_kirchhoff = _kirchhoff_de_frontera_dict(reducido)
        libre = _polinomio_libre_de_cuadrados_dict(
            _podar_polinomio_dict(polinomio[1:])
        )
        cuenta = 0
        t0 = Fraction(0)
        inferior = Fraction(0)
        superior = Fraction(0)
        multiplicidad = 0
        certificado = True
        if lado >= 2:
            if polinomio[0] != 0:
                sturm_cierra = False
            if base_kirchhoff <= 0:
                sturm_cierra = False
            else:
                t0 = Fraction(lado) / base_kirchhoff
                cuenta = _contar_raices_abiertas_dict(
                    _cadena_sturm_dict(_podar_polinomio_dict(polinomio[1:])),
                    Fraction(0),
                    t0,
                )
                certificado = cuenta == 0
                if not certificado:
                    sturm_cierra = False
                inferior, superior = _aislar_raiz_minima_dict(
                    _podar_polinomio_dict(polinomio[1:]),
                    Fraction(lado * (lado - 1)) / base_kirchhoff,
                )
                multiplicidad = _multiplicidad_de_la_raiz_dict(
                    _podar_polinomio_dict(polinomio[1:]), inferior, superior
                )
                if inferior > superior:
                    aislamiento_cierra = False
                if superior - inferior > Fraction(1, 64):
                    aislamiento_cierra = False
                if multiplicidad < 1:
                    multiplicidad_cierra = False
        else:
            if polinomio != (Fraction(0), Fraction(1)):
                sturm_cierra = False
            if base_kirchhoff != 0:
                sturm_cierra = False
        terminales.append([componente[posicion] for posicion in elegidas])
        interiores.append(tamano - lado)
        vertices.append(tamano)
        cardinalidades.append(len(locales))
        grados.append(lado)
        polinomios.append([_fraccion_dict(valor) for valor in polinomio])
        libres.append([_fraccion_dict(valor) for valor in libre])
        cuentas.append(cuenta)
        t0s.append(_fraccion_dict(t0))
        inferiores.append(_fraccion_dict(inferior))
        superiores.append(_fraccion_dict(superior))
        anchos.append(_fraccion_dict(superior - inferior))
        multiplicidades.append(multiplicidad)
        certificados.append(certificado)
    testigos = (
        (
            "estrella_3",
            4,
            ((0, 3), (1, 3), (2, 3)),
            (0, 1, 2),
            (Fraction(0), Fraction(1), Fraction(-2), Fraction(1)),
            Fraction(6),
            Fraction(1, 2),
            Fraction(1),
            Fraction(1),
            2,
        ),
        (
            "delta_3",
            3,
            ((0, 1), (0, 2), (1, 2)),
            (0, 1, 2),
            (Fraction(0), Fraction(9), Fraction(-6), Fraction(1)),
            Fraction(2),
            Fraction(3, 2),
            Fraction(3),
            Fraction(3),
            2,
        ),
        (
            "camino_oculto",
            3,
            ((0, 1), (1, 2)),
            (0, 2),
            (Fraction(0), Fraction(-1), Fraction(1)),
            Fraction(2),
            Fraction(1),
            Fraction(1),
            Fraction(1),
            1,
        ),
        (
            "rueda_5",
            5,
            (
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 0),
                (4, 0),
                (4, 1),
                (4, 2),
                (4, 3),
            ),
            (0, 1, 2, 3),
            (
                Fraction(0),
                Fraction(-45),
                Fraction(39),
                Fraction(-11),
                Fraction(1),
            ),
            Fraction(52, 15),
            Fraction(15, 13),
            Fraction(765, 256),
            Fraction(4995, 1664),
            2,
        ),
        (
            "mezcla_b",
            4,
            ((0, 1), (1, 2), (0, 3), (2, 3)),
            (0, 1, 2),
            (Fraction(0), Fraction(6), Fraction(-5), Fraction(1)),
            Fraction(5, 2),
            Fraction(6, 5),
            Fraction(639, 320),
            Fraction(321, 160),
            1,
        ),
        (
            "apendice",
            4,
            ((0, 1), (1, 2), (2, 3)),
            (0, 1, 2),
            (Fraction(0), Fraction(3), Fraction(-4), Fraction(1)),
            Fraction(4),
            Fraction(3, 4),
            Fraction(255, 256),
            Fraction(129, 128),
            1,
        ),
    )
    nombres: List[str] = []
    testigos_vertices: List[int] = []
    testigos_terminales: List[List[int]] = []
    testigos_polinomios: List[List[List[int]]] = []
    testigos_libres: List[List[List[int]]] = []
    testigos_cuentas: List[int] = []
    testigos_inferiores: List[List[int]] = []
    testigos_superiores: List[List[int]] = []
    testigos_anchos: List[List[int]] = []
    testigos_multiplicidades: List[int] = []
    for (
        nombre,
        tamano,
        locales,
        elegidas,
        polinomio_esperado,
        kirchhoff_esperado,
        t0_esperado,
        inferior_esperada,
        superior_esperada,
        multiplicidad_esperada,
    ) in testigos:
        componente = tuple(range(tamano))
        reducido, _pares = _seccion_de_la_reduccion_dict(
            _laplaciano_de_componente_dict(locales, componente), elegidas
        )
        lado = len(elegidas)
        polinomio = _polinomio_caracteristico_racional_dict(reducido)
        base_kirchhoff = _kirchhoff_de_frontera_dict(reducido)
        t0 = Fraction(lado) / base_kirchhoff
        libre = _polinomio_libre_de_cuadrados_dict(
            _podar_polinomio_dict(polinomio[1:])
        )
        cuenta = _contar_raices_abiertas_dict(
            _cadena_sturm_dict(_podar_polinomio_dict(polinomio[1:])),
            Fraction(0),
            t0,
        )
        inferior, superior = _aislar_raiz_minima_dict(
            _podar_polinomio_dict(polinomio[1:]),
            Fraction(lado * (lado - 1)) / base_kirchhoff,
        )
        multiplicidad = _multiplicidad_de_la_raiz_dict(
            _podar_polinomio_dict(polinomio[1:]), inferior, superior
        )
        nombres.append(nombre)
        testigos_vertices.append(tamano)
        testigos_terminales.append(list(elegidas))
        testigos_polinomios.append(
            [_fraccion_dict(valor) for valor in polinomio]
        )
        testigos_libres.append(
            [_fraccion_dict(valor) for valor in libre]
        )
        testigos_cuentas.append(cuenta)
        testigos_inferiores.append(_fraccion_dict(inferior))
        testigos_superiores.append(_fraccion_dict(superior))
        testigos_anchos.append(_fraccion_dict(superior - inferior))
        testigos_multiplicidades.append(multiplicidad)
        if polinomio != polinomio_esperado:
            sturm_cierra = False
        if base_kirchhoff != kirchhoff_esperado or t0 != t0_esperado:
            sturm_cierra = False
        if cuenta != 0:
            sturm_cierra = False
        if inferior != inferior_esperada or superior != superior_esperada:
            aislamiento_cierra = False
        if multiplicidad != multiplicidad_esperada:
            multiplicidad_cierra = False
    return {
        "sturm_componentes": [
            list(componente) for componente in componentes
        ],
        "sturm_terminales": terminales,
        "sturm_interiores": interiores,
        "sturm_vertices": vertices,
        "sturm_aristas": cardinalidades,
        "sturm_grados": grados,
        "sturm_polinomios": polinomios,
        "sturm_libres": libres,
        "sturm_cuentas": cuentas,
        "sturm_t0s": t0s,
        "sturm_inferiores": inferiores,
        "sturm_superiores": superiores,
        "sturm_anchos": anchos,
        "sturm_multiplicidades": multiplicidades,
        "sturm_certificados": certificados,
        "sturm_testigos": nombres,
        "sturm_testigos_vertices": testigos_vertices,
        "sturm_testigos_terminales": testigos_terminales,
        "sturm_testigos_polinomios": testigos_polinomios,
        "sturm_testigos_libres": testigos_libres,
        "sturm_testigos_cuentas": testigos_cuentas,
        "sturm_testigos_inferiores": testigos_inferiores,
        "sturm_testigos_superiores": testigos_superiores,
        "sturm_testigos_anchos": testigos_anchos,
        "sturm_testigos_multiplicidades": testigos_multiplicidades,
        "sturm_sturm_cierra": sturm_cierra,
        "sturm_aislamiento_cierra": aislamiento_cierra,
        "sturm_multiplicidad_cierra": multiplicidad_cierra,
    }


def _matroide_circuitos_kron_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    componentes, por_componente = _componentes_del_nervio_kron_dict(
        aristas, num_vertices
    )
    terminales: List[List[int]] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    rangos: List[int] = []
    grados: List[int] = []
    coloops: List[List[int]] = []
    clases: List[List[List[int]]] = []
    coloops_cierra = True
    circuitos_cierra = True
    particion_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        cantidad = len(locales)
        jacobiano, _pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        rango, propios, particion = _matroide_de_columnas_dict(
            jacobiano, cantidad
        )
        terminales.append([componente[posicion] for posicion in elegidas])
        vertices.append(tamano)
        cardinalidades.append(cantidad)
        rangos.append(rango)
        grados.append(cantidad - rango)
        coloops.append(list(propios))
        clases.append([list(clase) for clase in particion])
        for arista in range(cantidad):
            menor = [
                [
                    jacobiano[fila][columna]
                    for columna in range(cantidad)
                    if columna != arista
                ]
                for fila in range(len(jacobiano))
            ]
            es_coloop = _rango_exacto_dict(menor) == rango - 1
            if es_coloop != (arista in propios):
                coloops_cierra = False
        if sum(len(clase) for clase in particion) != cantidad:
            particion_cierra = False
        for clase in particion:
            if not clase:
                circuitos_cierra = False
        if sorted(
            elemento for clase in particion for elemento in clase
        ) != list(range(cantidad)):
            circuitos_cierra = False
    estrella = (
        4,
        ((0, 3), (1, 3), (2, 3)),
        (Fraction(3), Fraction(3), Fraction(3)),
    )
    triangulo = (
        3,
        ((0, 1), (0, 2), (1, 2)),
        (Fraction(1), Fraction(1), Fraction(1)),
    )
    medidos: List[
        Tuple[
            Tuple[Fraction, ...],
            Fraction,
            Tuple[int, ...],
            Tuple[Tuple[int, ...], ...],
        ]
    ] = []
    for tamano, locales, pesos in (estrella, triangulo):
        componente = tuple(range(tamano))
        elegidas = (0, 1, 2)
        jacobiano, _pares = _jacobiano_ponderado_de_la_reduccion_dict(
            locales, componente, elegidas, pesos
        )
        _rango, propios, particion = _matroide_de_columnas_dict(
            jacobiano, len(locales)
        )
        ponderadas = [
            (primero, segundo, pesos[orden])
            for orden, (primero, segundo) in enumerate(locales)
        ]
        reducido = _schur_exacto_dict(
            _laplaciano_ponderado_dict(tamano, ponderadas), elegidas
        )
        polinomio = _polinomio_caracteristico_racional_dict(reducido)
        base_kirchhoff = _kirchhoff_de_frontera_dict(reducido)
        medidos.append((polinomio, base_kirchhoff, propios, particion))
    yd_polinomios = [medido[0] for medido in medidos]
    yd_kirchhoff = [medido[1] for medido in medidos]
    yd_coloops = [list(medido[2]) for medido in medidos]
    yd_clases = [
        [list(clase) for clase in medido[3]] for medido in medidos
    ]
    yd_cierra = (
        yd_polinomios[0] == yd_polinomios[1]
        and yd_kirchhoff[0] == yd_kirchhoff[1]
        and yd_coloops[0] == yd_coloops[1]
        and yd_clases[0] == yd_clases[1]
        and yd_polinomios[0]
        == (Fraction(0), Fraction(9), Fraction(-6), Fraction(1))
        and yd_kirchhoff[0] == Fraction(2)
    )
    testigos = (
        (
            "estrella_3",
            4,
            ((0, 3), (1, 3), (2, 3)),
            (0, 1, 2),
            3,
            (0, 1, 2),
            ((0,), (1,), (2,)),
        ),
        (
            "delta_3",
            3,
            ((0, 1), (0, 2), (1, 2)),
            (0, 1, 2),
            3,
            (0, 1, 2),
            ((0,), (1,), (2,)),
        ),
        (
            "camino_oculto",
            3,
            ((0, 1), (1, 2)),
            (0, 2),
            1,
            (),
            ((0, 1),),
        ),
        (
            "rueda_5",
            5,
            (
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 0),
                (4, 0),
                (4, 1),
                (4, 2),
                (4, 3),
            ),
            (0, 1, 2, 3),
            6,
            (),
            ((0, 1, 2, 3, 4, 5, 6, 7),),
        ),
        (
            "mezcla_b",
            4,
            ((0, 1), (1, 2), (0, 3), (2, 3)),
            (0, 1, 2),
            3,
            (0, 1),
            ((0,), (1,), (2, 3)),
        ),
        (
            "apendice",
            4,
            ((0, 1), (1, 2), (2, 3)),
            (0, 1, 2),
            2,
            (0, 1),
            ((0,), (1,), (2,)),
        ),
    )
    nombres: List[str] = []
    testigos_vertices: List[int] = []
    testigos_rangos: List[int] = []
    testigos_coloops: List[List[int]] = []
    testigos_clases: List[List[List[int]]] = []
    for (
        nombre,
        tamano,
        locales,
        elegidas,
        rango_esperado,
        coloops_esperados,
        clases_esperadas,
    ) in testigos:
        componente = tuple(range(tamano))
        jacobiano, _pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        rango, propios, particion = _matroide_de_columnas_dict(
            jacobiano, len(locales)
        )
        nombres.append(nombre)
        testigos_vertices.append(tamano)
        testigos_rangos.append(rango)
        testigos_coloops.append(list(propios))
        testigos_clases.append([list(clase) for clase in particion])
        if rango != rango_esperado:
            circuitos_cierra = False
        if propios != coloops_esperados:
            coloops_cierra = False
        if particion != clases_esperadas:
            particion_cierra = False
    return {
        "matroide_componentes": [
            list(componente) for componente in componentes
        ],
        "matroide_terminales": terminales,
        "matroide_vertices": vertices,
        "matroide_aristas": cardinalidades,
        "matroide_rangos": rangos,
        "matroide_grados_libertad": grados,
        "matroide_coloops": coloops,
        "matroide_clases": clases,
        "matroide_yd_polinomios": [
            [_fraccion_dict(valor) for valor in fila]
            for fila in yd_polinomios
        ],
        "matroide_yd_kirchhoff": [
            _fraccion_dict(valor) for valor in yd_kirchhoff
        ],
        "matroide_yd_coloops": yd_coloops,
        "matroide_yd_clases": yd_clases,
        "matroide_testigos": nombres,
        "matroide_testigos_vertices": testigos_vertices,
        "matroide_testigos_rangos": testigos_rangos,
        "matroide_testigos_coloops": testigos_coloops,
        "matroide_testigos_clases": testigos_clases,
        "matroide_coloops_cierra": coloops_cierra,
        "matroide_circuitos_cierra": circuitos_cierra,
        "matroide_particion_cierra": particion_cierra,
        "matroide_yd_cierra": yd_cierra,
    }


_PRIMOS_48_DICT: Tuple[int, ...] = (
    2,
    3,
    5,
    7,
    11,
    13,
    17,
    19,
    23,
    29,
)


def _invariancia_pesos_primos_dict(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Dict[str, object]:
    componentes, por_componente = _componentes_del_nervio_kron_dict(
        aristas, num_vertices
    )
    terminales: List[List[int]] = []
    vertices: List[int] = []
    cardinalidades: List[int] = []
    primos: List[List[int]] = []
    rangos: List[int] = []
    rangos_primos: List[int] = []
    coloops: List[List[int]] = []
    coloops_primos: List[List[int]] = []
    clases: List[List[List[int]]] = []
    clases_primos: List[List[List[int]]] = []
    rango_invariante: List[bool] = []
    coloops_invariante: List[bool] = []
    clases_invariante: List[bool] = []
    divergen: List[int] = []
    rango_cierra = True
    coloops_cierra = True
    for indice, componente in enumerate(componentes):
        tamano = len(componente)
        locales = por_componente[indice]
        elegidas = _terminales_canonicos_kron_dict(tamano)
        cantidad = len(locales)
        jacobiano, _pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        rango, propios, particion = _matroide_de_columnas_dict(
            jacobiano, cantidad
        )
        pesos = tuple(
            Fraction(_PRIMOS_48_DICT[arista % len(_PRIMOS_48_DICT)])
            for arista in range(cantidad)
        )
        jacobiano_primo, _pares_primos = (
            _jacobiano_ponderado_de_la_reduccion_dict(
                locales, componente, elegidas, pesos
            )
        )
        rango_primo, propios_primos, particion_prima = (
            _matroide_de_columnas_dict(jacobiano_primo, cantidad)
        )
        terminales.append([componente[posicion] for posicion in elegidas])
        vertices.append(tamano)
        cardinalidades.append(cantidad)
        primos.append(
            [
                _PRIMOS_48_DICT[arista % len(_PRIMOS_48_DICT)]
                for arista in range(cantidad)
            ]
        )
        rangos.append(rango)
        rangos_primos.append(rango_primo)
        coloops.append(list(propios))
        coloops_primos.append(list(propios_primos))
        clases.append([list(clase) for clase in particion])
        clases_primos.append([list(clase) for clase in particion_prima])
        rango_invariante.append(rango == rango_primo)
        coloops_invariante.append(propios == propios_primos)
        clases_invariante.append(particion == particion_prima)
        if rango != rango_primo:
            rango_cierra = False
        if propios != propios_primos:
            coloops_cierra = False
        if particion != particion_prima:
            divergen.append(indice)
    testigos = (
        ("estrella_3", 4, ((0, 3), (1, 3), (2, 3)), (0, 1, 2)),
        ("delta_3", 3, ((0, 1), (0, 2), (1, 2)), (0, 1, 2)),
        ("camino_oculto", 3, ((0, 1), (1, 2)), (0, 2)),
        (
            "rueda_5",
            5,
            (
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 0),
                (4, 0),
                (4, 1),
                (4, 2),
                (4, 3),
            ),
            (0, 1, 2, 3),
        ),
        ("mezcla_b", 4, ((0, 1), (1, 2), (0, 3), (2, 3)), (0, 1, 2)),
        ("apendice", 4, ((0, 1), (1, 2), (2, 3)), (0, 1, 2)),
    )
    nombres: List[str] = []
    testigos_vertices: List[int] = []
    testigos_invariantes: List[bool] = []
    testigos_cierra = True
    for nombre, tamano, locales, elegidas in testigos:
        componente = tuple(range(tamano))
        cantidad = len(locales)
        jacobiano, _pares = _jacobiano_de_la_reduccion_dict(
            locales, componente, elegidas
        )
        rango, propios, particion = _matroide_de_columnas_dict(
            jacobiano, cantidad
        )
        pesos = tuple(
            Fraction(_PRIMOS_48_DICT[arista % len(_PRIMOS_48_DICT)])
            for arista in range(cantidad)
        )
        jacobiano_primo, _pares_primos = (
            _jacobiano_ponderado_de_la_reduccion_dict(
                locales, componente, elegidas, pesos
            )
        )
        rango_primo, propios_primos, particion_prima = (
            _matroide_de_columnas_dict(jacobiano_primo, cantidad)
        )
        invariante = (
            rango == rango_primo
            and propios == propios_primos
            and particion == particion_prima
        )
        nombres.append(nombre)
        testigos_vertices.append(tamano)
        testigos_invariantes.append(invariante)
        if not invariante:
            testigos_cierra = False
    return {
        "primos_componentes": [
            list(componente) for componente in componentes
        ],
        "primos_terminales": terminales,
        "primos_vertices": vertices,
        "primos_aristas": cardinalidades,
        "primos_pesos": primos,
        "primos_rangos": rangos,
        "primos_rangos_primos": rangos_primos,
        "primos_coloops": coloops,
        "primos_coloops_primos": coloops_primos,
        "primos_clases": clases,
        "primos_clases_primos": clases_primos,
        "primos_rango_invariante": rango_invariante,
        "primos_coloops_invariante": coloops_invariante,
        "primos_clases_invariante": clases_invariante,
        "primos_clases_divergen": divergen,
        "primos_testigos": nombres,
        "primos_testigos_vertices": testigos_vertices,
        "primos_testigos_invariantes": testigos_invariantes,
        "primos_rango_cierra": rango_cierra,
        "primos_coloops_cierra": coloops_cierra,
        "primos_testigos_cierra": testigos_cierra,
    }


def _cargas_de_terminales(
    pseudo: Sequence[Sequence[Fraction]],
    primera: Sequence[int],
    segunda: Sequence[int],
) -> Tuple[Fraction, ...]:
    conjunto = tuple(sorted(set(primera) | set(segunda)))
    izquierda = set(primera)
    derecha = set(segunda)
    tamano = len(conjunto)
    dimension = tamano + 2
    matriz = [[Fraction(0)] * dimension for _ in range(dimension)]
    for fila, primero in enumerate(conjunto):
        for columna, segundo in enumerate(conjunto):
            if fila != columna:
                matriz[fila][columna] = (
                    -_resistencia_efectiva(pseudo, primero, segundo) / 2
                )
        if primero in izquierda:
            matriz[fila][tamano] = Fraction(-1)
        if primero in derecha:
            matriz[fila][tamano + 1] = Fraction(-1)
    for fila, primero in enumerate(conjunto):
        matriz[tamano][fila] = (
            Fraction(1) if primero in izquierda else Fraction(0)
        )
        matriz[tamano + 1][fila] = (
            Fraction(1) if primero in derecha else Fraction(0)
        )
    terminos = [Fraction(0)] * tamano + [Fraction(1), Fraction(-1)]
    solucion = _resolver_exacto(matriz, terminos)
    if solucion is None:
        raise ValueError("el sistema KKT multi-terminal es singular")
    return tuple(solucion[:tamano])


def _descomposicion_mobius_de_corte(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    vertices: Sequence[str],
    sku: str,
    unidad: str,
    bordes: Sequence[str],
    modulos: Sequence[Tuple[str, int]],
    acopladas: Sequence[Tuple[Tuple[str, int], Tuple[str, int]]],
    limite_puntos: int = 200000,
    con_gram: bool = False,
    con_espectro: bool = False,
    con_congruencia: bool = False,
    con_smith: bool = False,
    con_orientado: bool = False,
    con_hodge: bool = False,
    con_cotas: bool = False,
    con_helmholtz: bool = False,
    con_proyector: bool = False,
    con_potencias: bool = False,
    con_laplaciano: bool = False,
    con_cirugia: bool = False,
    con_dualidad: bool = False,
    con_zeta_espectral: bool = False,
    con_ihara: bool = False,
    con_ricci: bool = False,
    con_hashimoto: bool = False,
    con_formula: bool = False,
    con_gauss: bool = False,
    con_geodesicas: bool = False,
    con_funcional: bool = False,
    con_hodge_simplicial: bool = False,
    con_energia_tellegen: bool = False,
    con_capacidad_corte: bool = False,
    con_autonomia_cheeger: bool = False,
    con_sensibilidad_enlace: bool = False,
    con_centralidad_informacion: bool = False,
    con_particion_autonoma: bool = False,
    con_distribucion_lodf: bool = False,
    con_metrica_biarmonica: bool = False,
    con_amortiguamiento: bool = False,
    con_contingencia_doble: bool = False,
    con_curvatura_resistencia: bool = False,
    con_momentos_espectrales: bool = False,
    con_metrica_resistencia: bool = False,
    con_tiempos_impacto: bool = False,
    con_sensibilidad_braess: bool = False,
    con_atribucion_energia: bool = False,
    con_impedancia_multiterminal: bool = False,
    con_cheeger_resistivo: bool = False,
    con_participacion_biarmonica: bool = False,
    con_divergencia_foster: bool = False,
    con_dualidad_platonicas: bool = False,
    con_arboles_generadores: bool = False,
    con_vieta: bool = False,
    con_dualidad_resistiva: bool = False,
    con_impedancia_transferencia: bool = False,
    con_momentos_newton: bool = False,
    con_euler_resistivo: bool = False,
    con_tellegen_ciclo: bool = False,
    con_cota_kirchhoff: bool = False,
    con_wiener_kirchhoff: bool = False,
    con_shapley_resistivo: bool = False,
    con_sandwich_sturm: bool = False,
    con_thomson: bool = False,
    con_kemeny_hitting: bool = False,
    con_sturm_normalizado: bool = False,
    con_kemeny_platonicos: bool = False,
    con_rayleigh: bool = False,
    con_tetali: bool = False,
    con_distancia: bool = False,
    con_kirchhoff_menor: bool = False,
    con_dirichlet_armonicas: bool = False,
    con_arboles_platonicos: bool = False,
    con_kron_schur: bool = False,
    con_foster_ciclos: bool = False,
    con_antipodal_espectral: bool = False,
    con_ley_triangulo: bool = False,
    con_dirichlet_neumann: bool = False,
    con_polinomio_bosques: bool = False,
    con_seccion_kron: bool = False,
    con_testigos_fibra: bool = False,
    con_rango_jacobiano: bool = False,
    con_energia_armonica: bool = False,
    con_curvatura_hiperdual: bool = False,
    con_balance_grados: bool = False,
    con_identificabilidad_aristas: bool = False,
    con_monotonicidad_rayleigh: bool = False,
    con_espectro_steklov: bool = False,
    con_certificado_sturm: bool = False,
    con_matroide_circuitos: bool = False,
    con_invariancia_pesos: bool = False,
) -> Optional[Dict[str, object]]:
    """Descompone el defecto de una perturbacion multiple (anillo 18c)."""

    if len(modulos) not in (3, 4):
        return None
    if any(techo is None for techo in superiores):
        return None
    lows = tuple(int(valor) for valor in inferiores)
    highs = tuple(int(valor) for valor in superiores)  # type: ignore[arg-type]
    indice_de_vertice = {vertice: indice for indice, vertice in enumerate(vertices)}
    if any(vertice not in indice_de_vertice for vertice, _ in modulos):
        return None
    base = _reparacion_entera(
        matriz, terminos, lows, highs, limite_puntos=limite_puntos
    )
    if base is None:
        return None
    distancia_base = base[0]
    k = len(modulos)
    completo = (1 << k) - 1
    defectos: Dict[int, Fraction] = {}
    for mascara in range(1, completo + 1):
        terminos_mascara = [int(valor) for valor in terminos]
        for indice, (vertice, direccion) in enumerate(modulos):
            if mascara & (1 << indice):
                terminos_mascara[indice_de_vertice[vertice]] += int(direccion)
        reparacion = _reparacion_entera(
            matriz,
            terminos_mascara,
            lows,
            highs,
            limite_puntos=limite_puntos,
        )
        if reparacion is None:
            return None
        defectos[mascara] = Fraction(reparacion[0] - distancia_base)
    dividendos = _mobius_de_defectos(defectos, k, Fraction(0))
    posicion = {modulo: indice for indice, modulo in enumerate(modulos)}
    aristas: List[Tuple[int, int]] = []
    for primera, segunda in acopladas:
        if primera not in posicion or segunda not in posicion:
            continue
        izquierda = posicion[primera]
        derecha = posicion[segunda]
        if izquierda == derecha:
            continue
        if izquierda > derecha:
            izquierda, derecha = derecha, izquierda
        aristas.append((izquierda, derecha))
    clase, soporte, _violaciones = _criterio_de_acoplamiento(aristas, k)
    (
        _vertices_nervio,
        aristas_nervio,
        componentes,
        betti_1,
        es_bosque,
        _anulamiento_esperado,
        bosque_generador,
        ciclos_fundamentales,
        *gram,
    ) = _homologia_del_nervio(aristas, k, con_ciclos=True, con_gram=con_gram)
    if con_gram:
        (
            matriz_gram_ciclos,
            rango_ciclos_f2,
            ciclos_disjuntos_en_aristas,
            solapamiento_maximo_aristas,
        ) = gram
    else:
        matriz_gram_ciclos = ()
        rango_ciclos_f2 = 0
        ciclos_disjuntos_en_aristas = False
        solapamiento_maximo_aristas = 0
    espectro_gram = None
    if con_gram and (con_espectro or con_congruencia or con_smith):
        espectro_gram = _espectro_de_gram(
            matriz_gram_ciclos,
            betti_1,
            con_espectro=con_espectro,
            con_congruencia=con_congruencia,
            con_smith=con_smith,
        )
    orientado = None
    hodge = None
    cotas = None
    helmholtz = None
    proyector = None
    potencias = None
    laplaciano = None
    cirugia = None
    dualidad = None
    zeta_espectral = None
    zeta_ihara = None
    curvatura_ricci = None
    operador_hashimoto = None
    formula_explicita = None
    gauss_bonnet = None
    geodesicas_primas = None
    ecuacion_funcional = None
    hodge_simplicial = None
    energia_tellegen = None
    capacidad_corte = None
    autonomia_cheeger = None
    sensibilidad_enlace = None
    centralidad_informacion = None
    particion_autonoma = None
    distribucion_lodf = None
    metrica_biarmonica = None
    amortiguamiento = None
    contingencia_doble = None
    curvatura_resistencia = None
    momentos_espectrales = None
    metrica_resistencia = None
    tiempos_impacto = None
    sensibilidad_braess = None
    atribucion_energia = None
    impedancia_multiterminal = None
    cheeger_resistivo = None
    participacion_biarmonica = None
    divergencia_foster = None
    platonicas = None
    arboles = None
    vieta = None
    resistiva = None
    transferencia = None
    newton = None
    euler = None
    tellegen = None
    cota = None
    wiener = None
    shapley = None
    sandwich = None
    thomson = None
    kemeny_hitting = None
    sturm_normalizado = None
    kemeny_platonicos = None
    rayleigh = None
    tetali = None
    distancia_regular = None
    kirchhoff_menor = None
    dirichlet_armonicas = None
    arboles_platonicos = None
    kron_schur = None
    foster_ciclos = None
    antipodal_espectral = None
    ley_triangulo = None
    dirichlet_neumann = None
    polinomio_bosques = None
    seccion_kron = None
    testigos_kron = None
    rango_kron = None
    armonica_kron = None
    curvatura_kron = None
    balance_kron = None
    identificabilidad_kron = None
    monotonia_kron = None
    steklov_kron = None
    sturm_kron = None
    matroide_kron = None
    primos_kron = None
    if con_gram and con_orientado:
        incidencia_orientada = _incidencia_orientada_de_ciclos(
            ciclos_fundamentales, aristas_nervio, betti_1
        )
        orientado = _gram_orientado(
            incidencia_orientada,
            matriz_gram_ciclos,
            aristas_nervio,
            k,
            betti_1,
        )
        if orientado is not None and con_hodge:
            adjunta = _adjunta_entera(orientado["matriz_gram"])  # type: ignore[arg-type]
            hodge = _hodge_de_ciclos(
                incidencia_orientada,
                orientado["matriz_gram"],  # type: ignore[arg-type]
                adjunta,
                int(orientado["bosques_generadores"]),
                len(aristas_nervio),
            )
            if con_cotas:
                cotas = _cotas_espectrales_gram(
                    orientado["matriz_gram"],  # type: ignore[arg-type]
                    adjunta,
                    int(orientado["bosques_generadores"]),
                )
            if con_helmholtz and con_cotas:
                incidencia_nodos = _incidencia_nodo_arista(aristas_nervio, k)
                helmholtz = _hodge_helmholtz(
                    incidencia_nodos,
                    incidencia_orientada,
                    orientado["matriz_gram"],  # type: ignore[arg-type]
                    adjunta,
                    int(orientado["bosques_generadores"]),
                    len(aristas_nervio),
                    k,
                )
                if con_proyector:
                    proyector = _proyector_hodge_foster(
                        incidencia_orientada,
                        orientado["matriz_gram"],  # type: ignore[arg-type]
                        adjunta,
                        int(orientado["bosques_generadores"]),
                        len(aristas_nervio),
                        k,
                        componentes,
                    )
                    if con_potencias and cotas is not None:
                        potencias = _cotas_potencia_gram(
                            incidencia_orientada,
                            orientado["matriz_gram"],  # type: ignore[arg-type]
                            adjunta,
                            int(orientado["bosques_generadores"]),
                            proyector,
                            cotas["lambda_min_cota"],  # type: ignore[arg-type]
                            cotas["lambda_max_cota"],  # type: ignore[arg-type]
                        )
                if (
                    con_laplaciano
                    and con_potencias
                    and helmholtz is not None
                    and proyector is not None
                ):
                    componentes_nervio = _componentes_del_nervio(
                        aristas_nervio, k
                    )
                    laplaciano = _laplaciano_foster_global(
                        incidencia_nodos,
                        aristas_nervio,
                        k,
                        componentes_nervio,
                        helmholtz,
                        proyector,
                    )
                    if con_cirugia:
                        cirugia = _cirugia_kirchhoff(
                            aristas_nervio,
                            k,
                            componentes_nervio,
                            int(orientado["bosques_generadores"]),
                            proyector,
                        )
                        if con_dualidad:
                            dualidad = _dualidad_matrix_tree(
                                incidencia_nodos,
                                incidencia_orientada,
                                aristas_nervio,
                                k,
                                componentes_nervio,
                            )
                            if con_zeta_espectral and laplaciano is not None:
                                zeta_espectral = (
                                    _zeta_espectral_laplaciano_dict(
                                        laplaciano["laplaciano_nodos"],
                                        laplaciano[
                                            "pseudoinversa_laplaciana"
                                        ],
                                        aristas_nervio,
                                        componentes_nervio,
                                        dualidad["determinantes_gram"],
                                    )
                                )
                                if con_ihara:
                                    zeta_ihara = _zeta_ihara_bass_dict(
                                        aristas_nervio,
                                        k,
                                        componentes_nervio,
                                    )
                                    if con_ricci:
                                        curvatura_ricci = (
                                            _curvatura_ricci_forman_dict(
                                                aristas_nervio, k
                                            )
                                        )
                                        if con_hashimoto:
                                            operador_hashimoto = (
                                                _operador_hashimoto_dict(
                                                    aristas_nervio,
                                                    k,
                                                    zeta_ihara[
                                                        "coeficientes"
                                                    ],  # type: ignore[index]
                                                )
                                            )
                                            if con_formula:
                                                formula_explicita = (
                                                    _formula_explicita_ihara_dict(
                                                        aristas_nervio,
                                                        k,
                                                        zeta_ihara[
                                                            "coeficientes"
                                                        ],  # type: ignore[index]
                                                    )
                                                )
                                                if con_gauss:
                                                    gauss_bonnet = (
                                                        _gauss_bonnet_2d_dict(
                                                            aristas_nervio, k
                                                        )
                                                    )
                                                    if con_geodesicas:
                                                        geodesicas_primas = (
                                                            _geodesicas_primas_ihara_dict(
                                                                aristas_nervio,
                                                                k,
                                                                zeta_ihara[
                                                                    "coeficientes"
                                                                ],  # type: ignore[index]
                                                            )
                                                        )
                                                        if con_funcional:
                                                            ecuacion_funcional = (
                                                                _ecuacion_funcional_ihara_dict(
                                                                    aristas_nervio,
                                                                    k,
                                                                )
                                                            )
                                                            if con_hodge_simplicial:
                                                                hodge_simplicial = (
                                                                    _hodge_simplicial_2d_dict(
                                                                        aristas_nervio,
                                                                        k,
                                                                    )
                                                                )
                                                                if con_energia_tellegen:
                                                                    energia_tellegen = (
                                                                        _energia_dirichlet_tellegen_dict(
                                                                            aristas_nervio,
                                                                            k,
                                                                        )
                                                                    )
                                                                    if con_capacidad_corte:
                                                                        capacidad_corte = (
                                                                            _capacidad_corte_energia_dict(
                                                                                aristas_nervio,
                                                                                k,
                                                                            )
                                                                        )
                                                                        if con_autonomia_cheeger:
                                                                            autonomia_cheeger = (
                                                                                _autonomia_cheeger_modular_dict(
                                                                                    aristas_nervio,
                                                                                    k,
                                                                                )
                                                                            )
                                                                            if con_sensibilidad_enlace:
                                                                                sensibilidad_enlace = (
                                                                                    _sensibilidad_energetica_enlace_dict(
                                                                                        aristas_nervio,
                                                                                        k,
                                                                                    )
                                                                                )
                                                                                if con_centralidad_informacion:
                                                                                    centralidad_informacion = (
                                                                                        _centralidad_informacion_red_dict(
                                                                                            aristas_nervio,
                                                                                            k,
                                                                                        )
                                                                                    )
                                                                                    if con_particion_autonoma:
                                                                                        particion_autonoma = (
                                                                                            _particion_autonomia_dual_dict(
                                                                                                aristas_nervio,
                                                                                                k,
                                                                                            )
                                                                                        )
    if con_distribucion_lodf:
        distribucion_lodf = _distribucion_contingencia_lodf_dict(
            aristas_nervio, k
        )
        if con_metrica_biarmonica:
            metrica_biarmonica = _metrica_biarmonica_red_dict(
                aristas_nervio, k
            )
            if con_amortiguamiento:
                amortiguamiento = _amortiguamiento_capacitivo_red_dict(
                    aristas_nervio, k
                )
                if con_contingencia_doble:
                    contingencia_doble = (
                        _contingencia_doble_woodbury_dict(
                            aristas_nervio, k
                        )
                    )
                    if con_curvatura_resistencia:
                        curvatura_resistencia = (
                            _curvatura_resistencia_devriendt_dict(
                                aristas_nervio, k
                            )
                        )
                        if con_momentos_espectrales:
                            momentos_espectrales = (
                                _momentos_espectrales_superiores_dict(
                                    aristas_nervio, k
                                )
                            )
                            if con_metrica_resistencia:
                                metrica_resistencia = (
                                    _metrica_resistencia_foster_dict(
                                        aristas_nervio, k
                                    )
                                )
                                if con_tiempos_impacto:
                                    tiempos_impacto = (
                                        _tiempos_impacto_kemeny_dict(
                                            aristas_nervio, k
                                        )
                                    )
                                    if con_sensibilidad_braess:
                                        sensibilidad_braess = (
                                            _sensibilidad_kirchhoff_braess_dict(
                                                aristas_nervio, k
                                            )
                                        )
                                        if con_atribucion_energia:
                                            atribucion_energia = (
                                                _atribucion_energia_kirchhoff_dict(
                                                    aristas_nervio, k
                                                )
                                            )
                                            if con_impedancia_multiterminal:
                                                impedancia_multiterminal = (
                                                    _impedancia_multiterminal_dict(
                                                        aristas_nervio, k
                                                    )
                                                )
                                                if con_cheeger_resistivo:
                                                    cheeger_resistivo = (
                                                        _cheeger_resistivo_corte_dict(
                                                            aristas_nervio, k
                                                        )
                                                    )
                                                    if con_participacion_biarmonica:
                                                        participacion_biarmonica = (
                                                            _participacion_biarmonica_dict(
                                                                aristas_nervio, k
                                                            )
                                                        )
                                                        if con_divergencia_foster:
                                                            divergencia_foster = (
                                                                _divergencia_foster_kirchhoff_dict(
                                                                    aristas_nervio, k
                                                                )
                                                            )
                                                            if con_dualidad_platonicas:
                                                                platonicas = (
                                                                    _dualidad_platonicas_dict(
                                                                        aristas_nervio, k
                                                                    )
                                                                )
                                                                if con_arboles_generadores:
                                                                    arboles = (
                                                                        _arboles_generadores_dict(
                                                                            aristas_nervio, k
                                                                        )
                                                                    )
                                                                    if con_vieta:
                                                                        vieta = (
                                                                            _invariantes_vieta_dict(
                                                                                aristas_nervio, k
                                                                            )
                                                                        )
                                                                        if con_dualidad_resistiva:
                                                                            resistiva = (
                                                                                _dualidad_resistiva_dict(
                                                                                    aristas_nervio, k
                                                                                )
                                                                            )
                                                                            if con_impedancia_transferencia:
                                                                                transferencia = (
                                                                                    _impedancia_transferencia_dict(
                                                                                        aristas_nervio, k
                                                                                    )
                                                                                )
                                                                                if con_momentos_newton:
                                                                                    newton = (
                                                                                        _momentos_newton_girard_dict(
                                                                                            aristas_nervio, k
                                                                                        )
                                                                                    )
                                                                                    if con_euler_resistivo:
                                                                                        euler = (
                                                                                            _euler_resistivo_dict(
                                                                                                aristas_nervio, k
                                                                                            )
                                                                                        )
                                                                                        if con_tellegen_ciclo:
                                                                                            tellegen = (
                                                                                                _tellegen_ortogonal_dict(
                                                                                                    aristas_nervio, k
                                                                                                )
                                                                                            )
                                                                                            if con_cota_kirchhoff:
                                                                                                cota = (
                                                                                                    _cota_kirchhoff_dict(
                                                                                                        aristas_nervio, k
                                                                                                    )
                                                                                                )
                                                                                                if con_wiener_kirchhoff:
                                                                                                    wiener = (
                                                                                                        _wiener_kirchhoff_dict(
                                                                                                            aristas_nervio, k
                                                                                                        )
                                                                                                    )
                                                                                                    if con_shapley_resistivo:
                                                                                                        shapley = (
                                                                                                            _shapley_resistivo_dict(
                                                                                                                aristas_nervio, k
                                                                                                            )
                                                                                                        )
                                                                                                        if con_sandwich_sturm:
                                                                                                            sandwich = (
                                                                                                                _sandwich_sturm_dict(
                                                                                                                    aristas_nervio, k
                                                                                                                )
                                                                                                            )
                                                                                                            if con_thomson:
                                                                                                                thomson = (
                                                                                                                    _flujo_thomson_dict(
                                                                                                                        aristas_nervio, k
                                                                                                                    )
                                                                                                                )
                                                                                                                if con_kemeny_hitting:
                                                                                                                    kemeny_hitting = (
                                                                                                                        _kemeny_hitting_dict(
                                                                                                                            aristas_nervio, k
                                                                                                                        )
                                                                                                                    )
                                                                                                                    if con_sturm_normalizado:
                                                                                                                        sturm_normalizado = (
                                                                                                                            _sturm_normalizado_dict(
                                                                                                                                aristas_nervio, k
                                                                                                                            )
                                                                                                                        )
                                                                                                                        if con_kemeny_platonicos:
                                                                                                                            kemeny_platonicos = (
                                                                                                                                _kemeny_platonicos_dict(
                                                                                                                                    aristas_nervio, k
                                                                                                                                )
                                                                                                                            )
                                                                                                                            if con_rayleigh:
                                                                                                                                rayleigh = (
                                                                                                                                    _rayleigh_arboles_dict(
                                                                                                                                        aristas_nervio, k
                                                                                                                                    )
                                                                                                                                )
                                                                                                                                if con_tetali:
                                                                                                                                    tetali = (
                                                                                                                                        _tetali_biarmonico_dict(
                                                                                                                                            aristas_nervio, k
                                                                                                                                        )
                                                                                                                                    )
                                                                                                                                    if con_distancia:
                                                                                                                                        distancia_regular = (
                                                                                                                                            _distancia_regular_dict(
                                                                                                                                                aristas_nervio, k
                                                                                                                                            )
                                                                                                                                        )
                                                                                                                                    if con_kirchhoff_menor:
                                                                                                                                        kirchhoff_menor = (
                                                                                                                                            _kirchhoff_menor_dict(
                                                                                                                                                aristas_nervio, k
                                                                                                                                            )
                                                                                                                                        )
                                                                                                                                    if con_dirichlet_armonicas:
                                                                                                                                        dirichlet_armonicas = (
                                                                                                                                            _energia_dirichlet_dict(
                                                                                                                                                aristas_nervio, k
                                                                                                                                            )
                                                                                                                                        )
                                                                                                                                    if con_arboles_platonicos:
                                                                                                                                        arboles_platonicos = (
                                                                                                                                            _arboles_platonicos_dict(
                                                                                                                                                aristas_nervio, k
                                                                                                                                            )
                                                                                                                                        )
    if con_kron_schur:
        kron_schur = _reduccion_kron_schur_dict(aristas_nervio, k)
    if con_foster_ciclos:
        foster_ciclos = _foster_ciclos_dict(aristas_nervio, k)
    if con_antipodal_espectral:
        antipodal_espectral = _antipodal_espectral_dict(aristas_nervio, k)
    if con_ley_triangulo:
        ley_triangulo = _ley_triangulo_kron_arboles_dict(aristas_nervio, k)
    if con_dirichlet_neumann:
        dirichlet_neumann = _dirichlet_neumann_rayleigh_dict(aristas_nervio, k)
    if con_polinomio_bosques:
        polinomio_bosques = _polinomio_bosques_platonicos_dict(
            aristas_nervio, k
        )
    if con_seccion_kron:
        seccion_kron = _seccion_canonica_kron_dict(aristas_nervio, k)
    if con_testigos_fibra:
        testigos_kron = _testigos_fibra_kron_dict(aristas_nervio, k)
    if con_rango_jacobiano:
        rango_kron = _rango_jacobiano_kron_dict(aristas_nervio, k)
    if con_energia_armonica:
        armonica_kron = _energia_armonica_schur_dict(aristas_nervio, k)
    if con_curvatura_hiperdual:
        curvatura_kron = _curvatura_hiperdual_kron_dict(aristas_nervio, k)
    if con_balance_grados:
        balance_kron = _balance_grados_libertad_kron_dict(
            aristas_nervio, k
        )
    if con_identificabilidad_aristas:
        identificabilidad_kron = _identificabilidad_aristas_kron_dict(
            aristas_nervio, k
        )
    if con_monotonicidad_rayleigh:
        monotonia_kron = _monotonicidad_rayleigh_schur_dict(
            aristas_nervio, k
        )
    if con_espectro_steklov:
        steklov_kron = _espectro_steklov_frontera_dict(aristas_nervio, k)
    if con_certificado_sturm:
        sturm_kron = _certificado_sturm_steklov_dict(aristas_nervio, k)
    if con_matroide_circuitos:
        matroide_kron = _matroide_circuitos_kron_dict(aristas_nervio, k)
    if con_invariancia_pesos:
        primos_kron = _invariancia_pesos_primos_dict(aristas_nervio, k)
    anulamiento_orden_superior = _anulamiento_de_cliques(
        dividendos, aristas_nervio, k, es_bosque
    )
    mascaras_de_ciclo = []
    for ciclo in ciclos_fundamentales:
        mascara = 0
        for indice in ciclo:
            mascara |= 1 << indice
        mascaras_de_ciclo.append(mascara)
    soporte_en_ciclos = tuple(
        sorted(
            mascara
            for mascara, valor in dividendos.items()
            if valor != 0
            and any(mascara & ~de_ciclo == 0 for de_ciclo in mascaras_de_ciclo)
        )
    )
    cuerpo: Dict[str, object] = {
        "vertices": list(vertices),
        "sku": sku,
        "unidad": unidad,
        "bordes": list(bordes),
        "modulos": [
            {"vertice": vertice, "direccion": direccion}
            for vertice, direccion in modulos
        ],
        "defectos_subconjuntos": [
            {
                "mascara": mascara,
                "valor": [valor.numerator, valor.denominator],
            }
            for mascara, valor in sorted(defectos.items())
        ],
        "dividendos_mobius": [
            {
                "mascara": mascara,
                "valor": [valor.numerator, valor.denominator],
            }
            for mascara, valor in sorted(dividendos.items())
        ],
        "clase_topologica": clase,
        "soporte_en_cliques": list(soporte),
        "acoplamientos": [list(par) for par in sorted(set(aristas))],
        "componentes": componentes,
        "betti_1": betti_1,
        "es_bosque": es_bosque,
        "anulamiento_orden_superior": anulamiento_orden_superior,
        "bosque_generador": [list(par) for par in bosque_generador],
        "ciclos_fundamentales": [
            list(ciclo) for ciclo in ciclos_fundamentales
        ],
        "soporte_en_ciclos": list(soporte_en_ciclos),
        **(
            {
                "matriz_gram_ciclos": [
                    list(fila) for fila in matriz_gram_ciclos
                ],
                "rango_ciclos_f2": rango_ciclos_f2,
                "ciclos_disjuntos_en_aristas": ciclos_disjuntos_en_aristas,
                "solapamiento_maximo_aristas": solapamiento_maximo_aristas,
            }
            if con_gram
            else {}
        ),
    }
    if orientado is not None:
        cuerpo["incidencia_orientada_ciclos"] = [
            list(fila) for fila in orientado["matriz_incidencia"]  # type: ignore[union-attr]
        ]
        cuerpo["matriz_gram_orientado"] = [
            list(fila) for fila in orientado["matriz_gram"]  # type: ignore[union-attr]
        ]
        cuerpo["bosques_generadores"] = orientado["bosques_generadores"]
        cuerpo["determinante_no_orientado_gram"] = orientado[
            "determinante_no_orientado"
        ]
        cuerpo["diferencia_det_paridad"] = orientado["diferencia_det_paridad"]
        cuerpo["invariantes_smith_orientado"] = list(
            orientado["invariantes_smith"]  # type: ignore[arg-type]
        )
        cuerpo["rango_orientado_f2"] = orientado["rango_orientado_f2"]
        cuerpo["deficit_f2_orientado"] = orientado["deficit_f2_orientado"]
        cuerpo["rango_gram_orientado_f2"] = orientado[
            "rango_gram_orientado_f2"
        ]
        cuerpo["deficit_gram_orientado_f2"] = orientado[
            "deficit_gram_orientado_f2"
        ]
        cuerpo["valuacion_2_orientada"] = orientado["valuacion_2_orientada"]
    if hodge is not None:
        cuerpo["holonomia_hodge"] = list(hodge["holonomia"])  # type: ignore[arg-type]
        cuerpo["adjunta_gram_orientado"] = [
            list(fila) for fila in hodge["adjunta_gram"]  # type: ignore[union-attr]
        ]
        cuerpo["flujo_armonico_hodge"] = [
            list(par) for par in hodge["flujo_armonico"]  # type: ignore[union-attr]
        ]
        cuerpo["energia_hodge"] = list(hodge["energia_hodge"])  # type: ignore[arg-type]
    if cotas is not None:
        minimo = cotas["lambda_min_cota"]
        maximo = cotas["kappa_cota"]
        cuerpo["lambda_min_cota_gram"] = [
            minimo.numerator,  # type: ignore[union-attr]
            minimo.denominator,  # type: ignore[union-attr]
        ]
        cuerpo["lambda_max_cota_gram"] = cotas["lambda_max_cota"]
        cuerpo["kappa_cota_gram"] = [
            maximo.numerator,  # type: ignore[union-attr]
            maximo.denominator,  # type: ignore[union-attr]
        ]
        cuerpo["polinomio_caracteristico_orientado"] = list(
            cotas["polinomio_caracteristico"]  # type: ignore[arg-type]
        )
    if helmholtz is not None:
        cuerpo["incidencia_nodos_helmholtz"] = [
            list(fila)
            for fila in helmholtz["incidencia_nodos"]  # type: ignore[union-attr]
        ]
        cuerpo["flujo_interfaz_helmholtz"] = list(
            helmholtz["flujo_interfaz"]  # type: ignore[arg-type]
        )
        cuerpo["flujo_ciclico_helmholtz"] = [
            list(par)
            for par in helmholtz["flujo_ciclico"]  # type: ignore[union-attr]
        ]
        cuerpo["flujo_gradiente_helmholtz"] = [
            list(par)
            for par in helmholtz["flujo_gradiente"]  # type: ignore[union-attr]
        ]
        cuerpo["energia_total_helmholtz"] = helmholtz["energia_total"]
        cuerpo["energia_gradiente_helmholtz"] = list(
            helmholtz["energia_gradiente"]  # type: ignore[arg-type]
        )
        cuerpo["energia_ciclica_helmholtz"] = list(
            helmholtz["energia_ciclica"]  # type: ignore[arg-type]
        )
        cuerpo["razon_frustracion_ciclica"] = list(
            helmholtz["razon_frustracion_ciclica"]  # type: ignore[arg-type]
        )
        cuerpo["conservacion_nodal_helmholtz"] = helmholtz[
            "conservacion_nodal"
        ]
        cuerpo["holonomia_nula_gradiente"] = helmholtz[
            "holonomia_nula_gradiente"
        ]
        cuerpo["ortogonalidad_hodge"] = helmholtz["ortogonalidad_hodge"]
        cuerpo["pitagoras_discreto"] = helmholtz["pitagoras_discreto"]
    if proyector is not None:
        cuerpo["proyector_ciclico"] = [
            list(fila)
            for fila in proyector["proyector_ciclico"]  # type: ignore[union-attr]
        ]
        cuerpo["proyector_gradiente"] = [
            list(fila)
            for fila in proyector["proyector_gradiente"]  # type: ignore[union-attr]
        ]
        cuerpo["tau_proyector"] = proyector["tau"]
        cuerpo["idempotencia_ciclica"] = proyector["idempotencia_ciclica"]
        cuerpo["idempotencia_gradiente"] = proyector[
            "idempotencia_gradiente"
        ]
        cuerpo["ortogonalidad_proyectores"] = proyector[
            "ortogonalidad_proyectores"
        ]
        cuerpo["traza_ciclica"] = proyector["traza_ciclica"]
        cuerpo["traza_gradiente"] = proyector["traza_gradiente"]
        cuerpo["traza_ciclica_esperada"] = proyector["traza_ciclica_esperada"]
        cuerpo["traza_gradiente_esperada"] = proyector[
            "traza_gradiente_esperada"
        ]
        cuerpo["resistencias_efectivas"] = [
            list(par)
            for par in proyector["resistencias_efectivas"]  # type: ignore[union-attr]
        ]
        cuerpo["suma_resistencias"] = list(
            proyector["suma_resistencias"]  # type: ignore[arg-type]
        )
        cuerpo["suma_resistencias_esperada"] = proyector[
            "suma_resistencias_esperada"
        ]
        cuerpo["ley_foster"] = proyector["ley_foster"]
    if potencias is not None:
        cuerpo["matriz_gauge"] = [
            list(fila)
            for fila in potencias["matriz_gauge"]  # type: ignore[union-attr]
        ]
        cuerpo["proyector_ciclico_invariante"] = potencias[
            "proyector_ciclico_invariante"
        ]
        cuerpo["resistencias_invariantes"] = potencias[
            "resistencias_invariantes"
        ]
        cuerpo["traza_gram_cuadrado"] = potencias["traza_gram_cuadrado"]
        cuerpo["traza_adjunta_cuadrado"] = potencias[
            "traza_adjunta_cuadrado"
        ]
        cuerpo["raiz_techo_gram"] = potencias["raiz_techo_gram"]
        cuerpo["raiz_techo_adjunta"] = potencias["raiz_techo_adjunta"]
        cuerpo["lambda_min_cuad"] = list(
            potencias["lambda_min_cuad"]  # type: ignore[arg-type]
        )
        cuerpo["lambda_max_cuad"] = potencias["lambda_max_cuad"]
        cuerpo["kappa_cuad"] = list(
            potencias["kappa_cuad"]  # type: ignore[arg-type]
        )
        cuerpo["signo_bajo_positivo"] = potencias["signo_bajo_positivo"]
        cuerpo["signo_alto_positivo"] = potencias["signo_alto_positivo"]
    if laplaciano is not None:
        cuerpo["laplaciano_nodos"] = [
            list(fila)
            for fila in laplaciano["laplaciano_nodos"]  # type: ignore[union-attr]
        ]
        cuerpo["pseudoinversa_laplaciana"] = [
            [
                [valor.numerator, valor.denominator] for valor in fila
            ]
            for fila in laplaciano["pseudoinversa_laplaciana"]  # type: ignore[union-attr]
        ]
        cuerpo["divergencia_nodal"] = list(
            laplaciano["divergencia_nodal"]  # type: ignore[arg-type]
        )
        cuerpo["potencial_armonico"] = [
            [valor.numerator, valor.denominator]
            for valor in laplaciano["potencial_armonico"]  # type: ignore[union-attr]
        ]
        cuerpo["flujo_gradiente_reconstruido"] = [
            [valor.numerator, valor.denominator]
            for valor in laplaciano["flujo_gradiente_reconstruido"]  # type: ignore[union-attr]
        ]
        cuerpo["matriz_resistencia_nodal"] = [
            [
                [valor.numerator, valor.denominator] for valor in fila
            ]
            for fila in laplaciano["matriz_resistencia_nodal"]  # type: ignore[union-attr]
        ]
        cuerpo["kirchhoff_por_componente"] = [
            [valor.numerator, valor.denominator]
            for valor in laplaciano["kirchhoff_por_componente"]  # type: ignore[union-attr]
        ]
        cuerpo["kirchhoff_esperado_por_componente"] = [
            [valor.numerator, valor.denominator]
            for valor in laplaciano["kirchhoff_esperado_por_componente"]  # type: ignore[union-attr]
        ]
        indice = laplaciano["indice_kirchhoff"]
        cuerpo["indice_kirchhoff"] = [indice.numerator, indice.denominator]  # type: ignore[union-attr]
        cuerpo["pseudoinversa_valida"] = laplaciano["pseudoinversa_valida"]
        cuerpo["simetria_pseudoinversa"] = laplaciano[
            "simetria_pseudoinversa"
        ]
        cuerpo["filas_nulas_pseudoinversa"] = laplaciano[
            "filas_nulas_pseudoinversa"
        ]
        cuerpo["potencial_reconstruye_gradiente"] = laplaciano[
            "potencial_reconstruye_gradiente"
        ]
        cuerpo["desigualdad_triangular"] = laplaciano[
            "desigualdad_triangular"
        ]
        cuerpo["identidad_arista"] = laplaciano["identidad_arista"]
        cuerpo["indice_kirchhoff_cerrado"] = laplaciano[
            "indice_kirchhoff_cerrado"
        ]
    if cirugia is not None:
        cuerpo["aristas_cirugia"] = [
            list(arista)
            for arista in cirugia["aristas"]  # type: ignore[union-attr]
        ]
        cuerpo["bosques_totales"] = cirugia["bosques_totales"]
        cuerpo["bosques_por_componente"] = list(
            cirugia["bosques_por_componente"]  # type: ignore[arg-type]
        )
        cuerpo["tau_borrada"] = list(cirugia["tau_borrada"])  # type: ignore[arg-type]
        cuerpo["tau_contraida"] = list(
            cirugia["tau_contraida"]  # type: ignore[arg-type]
        )
        cuerpo["es_puente"] = list(cirugia["es_puente"])  # type: ignore[arg-type]
        cuerpo["resistencias_efectivas_cirugia"] = [
            list(par)
            for par in cirugia["resistencias_efectivas_cirugia"]  # type: ignore[union-attr]
        ]
        cuerpo["cirugia_cierra"] = cirugia["cirugia_cierra"]
        cuerpo["identidad_resistencia"] = cirugia["identidad_resistencia"]
    if dualidad is not None:
        cuerpo["componentes_dualidad"] = list(
            dualidad["componentes"]  # type: ignore[arg-type]
        )
        cuerpo["cofactores_nodales"] = [
            list(valores)
            for valores in dualidad["cofactores"]  # type: ignore[union-attr]
        ]
        cuerpo["determinantes_gram_dualidad"] = list(
            dualidad["determinantes_gram"]  # type: ignore[arg-type]
        )
        cuerpo["cofactores_uniformes"] = dualidad["cofactores_uniformes"]
        cuerpo["equivalencia_nodal_ciclica"] = dualidad[
            "equivalencia_nodal_ciclica"
        ]
    if zeta_espectral is not None:
        cuerpo["zeta_componentes"] = list(
            zeta_espectral["componentes"]  # type: ignore[arg-type]
        )
        cuerpo["zeta_cero"] = zeta_espectral["zeta_cero"]
        cuerpo["zeta_momentos"] = list(
            zeta_espectral["momentos"]  # type: ignore[arg-type]
        )
        cuerpo["zeta_traza_pseudoinversa"] = list(
            zeta_espectral["traza_pseudoinversa"]  # type: ignore[arg-type]
        )
        cuerpo["zeta_determinante_regularizado"] = zeta_espectral[
            "determinante_regularizado"
        ]
        cuerpo["zeta_producto_arboles"] = zeta_espectral[
            "producto_arboles"
        ]
        cuerpo["zeta_indice_kirchhoff"] = list(
            zeta_espectral["indice_kirchhoff"]  # type: ignore[arg-type]
        )
        cuerpo["zeta_momento_uno_cierra"] = zeta_espectral[
            "momento_uno_cierra"
        ]
        cuerpo["zeta_momento_dos_cierra"] = zeta_espectral[
            "momento_dos_cierra"
        ]
        cuerpo["zeta_determinante_cierra"] = zeta_espectral[
            "determinante_cierra"
        ]
        cuerpo["zeta_polar_cierra"] = zeta_espectral["polar_cierra"]
    if zeta_ihara is not None:
        cuerpo["ihara_coeficientes"] = list(
            zeta_ihara["coeficientes"]  # type: ignore[arg-type]
        )
        cuerpo["ihara_grado"] = zeta_ihara["grado"]
        cuerpo["ihara_cota_grado"] = zeta_ihara["cota_grado"]
        cuerpo["ihara_constante"] = zeta_ihara["constante"]
        cuerpo["ihara_valor_en_uno"] = zeta_ihara["valor_en_uno"]
        cuerpo["ihara_orden_en_uno"] = zeta_ihara["orden_en_uno"]
        cuerpo["ihara_coeficiente_orden"] = zeta_ihara[
            "coeficiente_orden"
        ]
        cuerpo["ihara_identidad_bass"] = zeta_ihara["identidad_bass"]
        cuerpo["ihara_identidad_arboles"] = zeta_ihara[
            "identidad_arboles"
        ]
        cuerpo["ihara_grado_cierra"] = zeta_ihara["grado_cierra"]
        cuerpo["ihara_constante_unidad"] = zeta_ihara[
            "constante_unidad"
        ]
        cuerpo["ihara_anula_en_uno"] = zeta_ihara["anula_en_uno"]
    if curvatura_ricci is not None:
        cuerpo["ricci_aristas"] = [
            list(arista)
            for arista in curvatura_ricci["aristas"]  # type: ignore[union-attr]
        ]
        cuerpo["ricci_curvaturas"] = list(
            curvatura_ricci["curvaturas"]  # type: ignore[arg-type]
        )
        cuerpo["ricci_escalares"] = list(
            curvatura_ricci["escalares"]  # type: ignore[arg-type]
        )
        cuerpo["ricci_total"] = curvatura_ricci["total"]
        cuerpo["ricci_formula_total"] = curvatura_ricci["formula_total"]
        cuerpo["ricci_triangulos"] = curvatura_ricci["triangulos"]
        cuerpo["ricci_aristas_cierran"] = curvatura_ricci[
            "aristas_cierran"
        ]
        cuerpo["ricci_escalares_cierran"] = curvatura_ricci[
            "escalares_cierran"
        ]
        cuerpo["ricci_total_cierra"] = curvatura_ricci["total_cierra"]
    if operador_hashimoto is not None:
        cuerpo["hashimoto_arcos"] = [
            list(arco)
            for arco in operador_hashimoto["arcos"]  # type: ignore[union-attr]
        ]
        cuerpo["hashimoto_matriz"] = [
            list(fila)
            for fila in operador_hashimoto["matriz"]  # type: ignore[union-attr]
        ]
        cuerpo["hashimoto_coeficientes"] = list(
            operador_hashimoto["coeficientes"]  # type: ignore[arg-type]
        )
        cuerpo["hashimoto_grado"] = operador_hashimoto["grado"]
        cuerpo["hashimoto_cota_grado"] = operador_hashimoto["cota_grado"]
        cuerpo["hashimoto_numero_arcos"] = operador_hashimoto[
            "numero_arcos"
        ]
        cuerpo["hashimoto_suma_salidas"] = operador_hashimoto[
            "suma_salidas"
        ]
        cuerpo["hashimoto_coincide_con_bass"] = operador_hashimoto[
            "coincide_con_bass"
        ]
        cuerpo["hashimoto_matriz_cierra"] = operador_hashimoto[
            "matriz_cierra"
        ]
    if formula_explicita is not None:
        cuerpo["formula_momentos"] = list(
            formula_explicita["momentos"]  # type: ignore[arg-type]
        )
        cuerpo["formula_orden_truncado"] = formula_explicita[
            "orden_truncado"
        ]
        cuerpo["formula_identidad_cierra"] = formula_explicita[
            "identidad_cierra"
        ]
        cuerpo["formula_primeros_cierran"] = formula_explicita[
            "primeros_cierran"
        ]
    if gauss_bonnet is not None:
        cuerpo["gauss_curvaturas"] = list(
            gauss_bonnet["curvaturas"]  # type: ignore[arg-type]
        )
        cuerpo["gauss_total"] = gauss_bonnet["total"]
        cuerpo["gauss_chi_2"] = gauss_bonnet["chi_2"]
        cuerpo["gauss_delta_2d"] = gauss_bonnet["delta_2d"]
        cuerpo["gauss_formula_total"] = gauss_bonnet["formula_total"]
        cuerpo["gauss_triangulos"] = gauss_bonnet["triangulos"]
        cuerpo["gauss_aristas_en_dos_triangulos"] = gauss_bonnet[
            "aristas_en_dos_triangulos"
        ]
        cuerpo["gauss_curvaturas_cierran"] = gauss_bonnet[
            "curvaturas_cierran"
        ]
        cuerpo["gauss_total_cierra"] = gauss_bonnet["total_cierra"]
        cuerpo["gauss_es_superficie_triangular_cerrada"] = gauss_bonnet[
            "es_superficie_triangular_cerrada"
        ]
    if geodesicas_primas is not None:
        cuerpo["geodesicas_momentos"] = list(
            geodesicas_primas["geodesicas_momentos"]  # type: ignore[arg-type]
        )
        cuerpo["geodesicas_primas"] = list(
            geodesicas_primas["geodesicas_primas"]  # type: ignore[arg-type]
        )
        cuerpo["geodesicas_sin_orientar"] = list(
            geodesicas_primas["geodesicas_sin_orientar"]  # type: ignore[arg-type]
        )
        cuerpo["geodesicas_producto_euler"] = list(
            geodesicas_primas["geodesicas_producto_euler"]  # type: ignore[arg-type]
        )
        cuerpo["geodesicas_determinante"] = list(
            geodesicas_primas["geodesicas_determinante"]  # type: ignore[arg-type]
        )
        cuerpo["geodesicas_orden"] = geodesicas_primas["geodesicas_orden"]
        cuerpo["geodesicas_transformada_cierra"] = geodesicas_primas[
            "geodesicas_transformada_cierra"
        ]
        cuerpo["geodesicas_primas_pares"] = geodesicas_primas[
            "geodesicas_primas_pares"
        ]
        cuerpo["geodesicas_euler_cierra"] = geodesicas_primas[
            "geodesicas_euler_cierra"
        ]
    if ecuacion_funcional is not None:
        cuerpo["funcional_q0"] = list(
            ecuacion_funcional["funcional_q0"]  # type: ignore[arg-type]
        )
        cuerpo["funcional_coeficientes"] = list(
            ecuacion_funcional["funcional_coeficientes"]  # type: ignore[arg-type]
        )
        cuerpo["funcional_exponente"] = ecuacion_funcional[
            "funcional_exponente"
        ]
        cuerpo["funcional_grado"] = ecuacion_funcional["funcional_grado"]
        cuerpo["funcional_es_regular"] = ecuacion_funcional[
            "funcional_es_regular"
        ]
        cuerpo["funcional_grado_regular"] = ecuacion_funcional[
            "funcional_grado_regular"
        ]
        cuerpo["funcional_defecto_regularidad"] = ecuacion_funcional[
            "funcional_defecto_regularidad"
        ]
        cuerpo["funcional_defecto"] = ecuacion_funcional["funcional_defecto"]
        cuerpo["funcional_bass_cierra"] = ecuacion_funcional[
            "funcional_bass_cierra"
        ]
        cuerpo["funcional_cierra"] = ecuacion_funcional["funcional_cierra"]
        cuerpo["funcional_simetria_cierra"] = ecuacion_funcional[
            "funcional_simetria_cierra"
        ]
    if hodge_simplicial is not None:
        cuerpo["hodge_simplicial_aristas"] = [
            list(arista)
            for arista in hodge_simplicial["hodge_simplicial_aristas"]  # type: ignore[union-attr]
        ]
        cuerpo["hodge_simplicial_triangulos"] = [
            list(triangulo)
            for triangulo in hodge_simplicial[  # type: ignore[union-attr]
                "hodge_simplicial_triangulos"
            ]
        ]
        cuerpo["hodge_simplicial_incidencia"] = [
            list(fila)
            for fila in hodge_simplicial[  # type: ignore[union-attr]
                "hodge_simplicial_incidencia"
            ]
        ]
        cuerpo["hodge_simplicial_borde_2"] = [
            list(fila)
            for fila in hodge_simplicial[  # type: ignore[union-attr]
                "hodge_simplicial_borde_2"
            ]
        ]
        cuerpo["hodge_simplicial_laplaciano_1"] = [
            list(fila)
            for fila in hodge_simplicial[  # type: ignore[union-attr]
                "hodge_simplicial_laplaciano_1"
            ]
        ]
        cuerpo["hodge_simplicial_laplaciano_2"] = [
            list(fila)
            for fila in hodge_simplicial[  # type: ignore[union-attr]
                "hodge_simplicial_laplaciano_2"
            ]
        ]
        cuerpo["hodge_simplicial_betti"] = list(
            hodge_simplicial["hodge_simplicial_betti"]  # type: ignore[arg-type]
        )
        cuerpo["hodge_simplicial_chi"] = hodge_simplicial[
            "hodge_simplicial_chi"
        ]
        cuerpo["hodge_simplicial_gradiente"] = [
            list(valor)
            for valor in hodge_simplicial[  # type: ignore[union-attr]
                "hodge_simplicial_gradiente"
            ]
        ]
        cuerpo["hodge_simplicial_rizo"] = [
            list(valor)
            for valor in hodge_simplicial[  # type: ignore[union-attr]
                "hodge_simplicial_rizo"
            ]
        ]
        cuerpo["hodge_simplicial_armonico"] = [
            list(valor)
            for valor in hodge_simplicial[  # type: ignore[union-attr]
                "hodge_simplicial_armonico"
            ]
        ]
        cuerpo["hodge_simplicial_energia_total"] = list(
            hodge_simplicial[  # type: ignore[arg-type]
                "hodge_simplicial_energia_total"
            ]
        )
        cuerpo["hodge_simplicial_energia_gradiente"] = list(
            hodge_simplicial[  # type: ignore[arg-type]
                "hodge_simplicial_energia_gradiente"
            ]
        )
        cuerpo["hodge_simplicial_energia_rizo"] = list(
            hodge_simplicial[  # type: ignore[arg-type]
                "hodge_simplicial_energia_rizo"
            ]
        )
        cuerpo["hodge_simplicial_energia_armonica"] = list(
            hodge_simplicial[  # type: ignore[arg-type]
                "hodge_simplicial_energia_armonica"
            ]
        )
        cuerpo["hodge_simplicial_borde_anula"] = hodge_simplicial[
            "hodge_simplicial_borde_anula"
        ]
        cuerpo["hodge_simplicial_euler_poincare"] = hodge_simplicial[
            "hodge_simplicial_euler_poincare"
        ]
        cuerpo["hodge_simplicial_gradiente_exacto"] = hodge_simplicial[
            "hodge_simplicial_gradiente_exacto"
        ]
        cuerpo["hodge_simplicial_rizo_exacto"] = hodge_simplicial[
            "hodge_simplicial_rizo_exacto"
        ]
        cuerpo["hodge_simplicial_armonico_en_nucleo"] = hodge_simplicial[
            "hodge_simplicial_armonico_en_nucleo"
        ]
        cuerpo["hodge_simplicial_ortogonalidades"] = hodge_simplicial[
            "hodge_simplicial_ortogonalidades"
        ]
        cuerpo["hodge_simplicial_pitagoras"] = hodge_simplicial[
            "hodge_simplicial_pitagoras"
        ]
        cuerpo["hodge_simplicial_cierra"] = hodge_simplicial[
            "hodge_simplicial_cierra"
        ]
    if energia_tellegen is not None:
        for clave, valor in energia_tellegen.items():
            cuerpo[clave] = valor
    if capacidad_corte is not None:
        for clave, valor in capacidad_corte.items():
            cuerpo[clave] = valor
    if autonomia_cheeger is not None:
        for clave, valor in autonomia_cheeger.items():
            cuerpo[clave] = valor
    if sensibilidad_enlace is not None:
        for clave, valor in sensibilidad_enlace.items():
            cuerpo[clave] = valor
    if centralidad_informacion is not None:
        for clave, valor in centralidad_informacion.items():
            cuerpo[clave] = valor
    if particion_autonoma is not None:
        for clave, valor in particion_autonoma.items():
            cuerpo[clave] = valor
    if distribucion_lodf is not None:
        for clave, valor in distribucion_lodf.items():
            cuerpo[clave] = valor
    if metrica_biarmonica is not None:
        for clave, valor in metrica_biarmonica.items():
            cuerpo[clave] = valor
    if amortiguamiento is not None:
        for clave, valor in amortiguamiento.items():
            cuerpo[clave] = valor
    if contingencia_doble is not None:
        for clave, valor in contingencia_doble.items():
            cuerpo[clave] = valor
    if curvatura_resistencia is not None:
        for clave, valor in curvatura_resistencia.items():
            cuerpo[clave] = valor
    if momentos_espectrales is not None:
        for clave, valor in momentos_espectrales.items():
            cuerpo[clave] = valor
    if metrica_resistencia is not None:
        for clave, valor in metrica_resistencia.items():
            cuerpo[clave] = valor
    if tiempos_impacto is not None:
        for clave, valor in tiempos_impacto.items():
            cuerpo[clave] = valor
    if sensibilidad_braess is not None:
        for clave, valor in sensibilidad_braess.items():
            cuerpo[clave] = valor
    if atribucion_energia is not None:
        for clave, valor in atribucion_energia.items():
            cuerpo[clave] = valor
    if impedancia_multiterminal is not None:
        for clave, valor in impedancia_multiterminal.items():
            cuerpo[clave] = valor
    if cheeger_resistivo is not None:
        for clave, valor in cheeger_resistivo.items():
            cuerpo[clave] = valor
    if participacion_biarmonica is not None:
        for clave, valor in participacion_biarmonica.items():
            cuerpo[clave] = valor
    if divergencia_foster is not None:
        for clave, valor in divergencia_foster.items():
            cuerpo[clave] = valor
    if platonicas is not None:
        for clave, valor in platonicas.items():
            cuerpo[clave] = valor
    if arboles is not None:
        for clave, valor in arboles.items():
            cuerpo[clave] = valor
    if vieta is not None:
        for clave, valor in vieta.items():
            cuerpo[clave] = valor
    if resistiva is not None:
        for clave, valor in resistiva.items():
            cuerpo[clave] = valor
    if transferencia is not None:
        for clave, valor in transferencia.items():
            cuerpo[clave] = valor
    if newton is not None:
        for clave, valor in newton.items():
            cuerpo[clave] = valor
    if euler is not None:
        for clave, valor in euler.items():
            cuerpo[clave] = valor
    if tellegen is not None:
        for clave, valor in tellegen.items():
            cuerpo[clave] = valor
    if cota is not None:
        for clave, valor in cota.items():
            cuerpo[clave] = valor
    if wiener is not None:
        for clave, valor in wiener.items():
            cuerpo[clave] = valor
    if shapley is not None:
        for clave, valor in shapley.items():
            cuerpo[clave] = valor
    if sandwich is not None:
        for clave, valor in sandwich.items():
            cuerpo[clave] = valor
    if thomson is not None:
        for clave, valor in thomson.items():
            cuerpo[clave] = valor
    if kemeny_hitting is not None:
        for clave, valor in kemeny_hitting.items():
            cuerpo[clave] = valor
    if sturm_normalizado is not None:
        for clave, valor in sturm_normalizado.items():
            cuerpo[clave] = valor
    if kemeny_platonicos is not None:
        for clave, valor in kemeny_platonicos.items():
            cuerpo[clave] = valor
    if rayleigh is not None:
        for clave, valor in rayleigh.items():
            cuerpo[clave] = valor
    if tetali is not None:
        for clave, valor in tetali.items():
            cuerpo[clave] = valor
    if distancia_regular is not None:
        for clave, valor in distancia_regular.items():
            cuerpo[clave] = valor
    if kirchhoff_menor is not None:
        for clave, valor in kirchhoff_menor.items():
            cuerpo[clave] = valor
    if dirichlet_armonicas is not None:
        for clave, valor in dirichlet_armonicas.items():
            cuerpo[clave] = valor
    if arboles_platonicos is not None:
        for clave, valor in arboles_platonicos.items():
            cuerpo[clave] = valor
    if kron_schur is not None:
        for clave, valor in kron_schur.items():
            cuerpo[clave] = valor
    if foster_ciclos is not None:
        for clave, valor in foster_ciclos.items():
            cuerpo[clave] = valor
    if antipodal_espectral is not None:
        for clave, valor in antipodal_espectral.items():
            cuerpo[clave] = valor
    if ley_triangulo is not None:
        for clave, valor in ley_triangulo.items():
            cuerpo[clave] = valor
    if dirichlet_neumann is not None:
        for clave, valor in dirichlet_neumann.items():
            cuerpo[clave] = valor
    if polinomio_bosques is not None:
        for clave, valor in polinomio_bosques.items():
            cuerpo[clave] = valor
    if seccion_kron is not None:
        for clave, valor in seccion_kron.items():
            cuerpo[clave] = valor
    if testigos_kron is not None:
        for clave, valor in testigos_kron.items():
            cuerpo[clave] = valor
    if rango_kron is not None:
        for clave, valor in rango_kron.items():
            cuerpo[clave] = valor
    if armonica_kron is not None:
        for clave, valor in armonica_kron.items():
            cuerpo[clave] = valor
    if curvatura_kron is not None:
        for clave, valor in curvatura_kron.items():
            cuerpo[clave] = valor
    if balance_kron is not None:
        for clave, valor in balance_kron.items():
            cuerpo[clave] = valor
    if identificabilidad_kron is not None:
        for clave, valor in identificabilidad_kron.items():
            cuerpo[clave] = valor
    if monotonia_kron is not None:
        for clave, valor in monotonia_kron.items():
            cuerpo[clave] = valor
    if steklov_kron is not None:
        for clave, valor in steklov_kron.items():
            cuerpo[clave] = valor
    if sturm_kron is not None:
        for clave, valor in sturm_kron.items():
            cuerpo[clave] = valor
    if matroide_kron is not None:
        for clave, valor in matroide_kron.items():
            cuerpo[clave] = valor
    if primos_kron is not None:
        for clave, valor in primos_kron.items():
            cuerpo[clave] = valor
    espectro = espectro_gram
    if espectro is not None:
        if con_espectro:
            cuerpo["polinomio_caracteristico_gram"] = list(
                espectro["polinomio_caracteristico"]  # type: ignore[arg-type]
            )
            cuerpo["traza_gram"] = espectro["traza"]
            cuerpo["determinante_gram"] = espectro["determinante"]
            cuerpo["rango_gram"] = espectro["rango"]
            cuerpo["norma_frobenius_gram"] = espectro["norma_frobenius"]
        if con_congruencia:
            cuerpo["menores_principales_gram"] = list(
                espectro["menores_principales"]  # type: ignore[arg-type]
            )
            cuerpo["pivotes_congruencia_gram"] = [
                [pivote.numerator, pivote.denominator]
                for pivote in espectro["pivotes_congruencia"]  # type: ignore[union-attr]
            ]
            cuerpo["inercia_positiva_gram"] = espectro["inercia_positiva"]
            cuerpo["inercia_negativa_gram"] = espectro["inercia_negativa"]
            cuerpo["inercia_cero_gram"] = espectro["inercia_cero"]
        if con_smith:
            cuerpo["invariantes_smith_gram"] = list(
                espectro["invariantes_smith"]  # type: ignore[arg-type]
            )
            cuerpo["rango_gram_f2"] = espectro["rango_f2"]
            cuerpo["deficit_f2_gram"] = espectro["deficit_f2"]
            cuerpo["valuacion_2_gram"] = espectro["valuacion_2"]
    return cuerpo


def _analisis_cortes_red(
    indices: Dict[str, Dict[str, object]],
    partidas: Sequence[Dict[str, object]],
    grafos: Dict[str, Dict[str, Tuple[str, int]]],
    empaques: Dict[Tuple[str, str, str], int],
    capacidades: Dict[Tuple[str, str, str], Tuple[int, object]],
    compartidas: Sequence[Dict[str, object]] = (),
    objetivo_declarado: Optional[Dict[str, object]] = None,
    ponderaciones_declaradas: Sequence[Dict[str, object]] = (),
    perturbaciones_declaradas: Sequence[Dict[str, object]] = (),
    dual_entero: bool = False,
    perturbaciones_acopladas: Sequence[Dict[str, object]] = (),
    dual_cg: bool = False,
    capacidades_balance: Sequence[Dict[str, object]] = (),
    dualidad_fuerte: bool = False,
    descomposicion_mobius: bool = False,
    dualidad_fuerte_rango2: bool = False,
    rango_cg_minimal: bool = False,
    descomposicion_brecha_cg: bool = False,
    gram_ciclos: bool = False,
    espectro_gram: bool = False,
    congruencia_gram: bool = False,
    smith_gram: bool = False,
    gram_orientado: bool = False,
    hodge_ciclos: bool = False,
    cotas_espectrales_gram: bool = False,
    hodge_helmholtz: bool = False,
    proyector_hodge_foster: bool = False,
    cotas_potencia_gram: bool = False,
    laplaciano_foster_global: bool = False,
    cirugia_kirchhoff: bool = False,
    dualidad_matrix_tree: bool = False,
    zeta_espectral_laplaciano: bool = False,
    zeta_ihara_bass: bool = False,
    curvatura_ricci_forman: bool = False,
    operador_hashimoto: bool = False,
    formula_explicita_ihara: bool = False,
    gauss_bonnet_2d: bool = False,
    geodesicas_primas_ihara: bool = False,
    ecuacion_funcional_ihara: bool = False,
    hodge_simplicial_2d: bool = False,
    energia_dirichlet_tellegen: bool = False,
    capacidad_corte_energia: bool = False,
    autonomia_cheeger_modular: bool = False,
    sensibilidad_energetica_enlace: bool = False,
    centralidad_informacion_red: bool = False,
    particion_autonomia_dual: bool = False,
    distribucion_contingencia_lodf: bool = False,
    metrica_biarmonica_red: bool = False,
    amortiguamiento_capacitivo_red: bool = False,
    contingencia_doble_woodbury: bool = False,
    curvatura_resistencia_devriendt: bool = False,
    momentos_espectrales_superiores: bool = False,
    metrica_resistencia_foster: bool = False,
    tiempos_impacto_kemeny: bool = False,
    sensibilidad_kirchhoff_braess: bool = False,
    atribucion_energia_kirchhoff: bool = False,
    impedancia_multiterminal: bool = False,
    cheeger_resistivo_corte: bool = False,
    participacion_biarmonica: bool = False,
    divergencia_foster_kirchhoff: bool = False,
    dualidad_platonicas: bool = False,
    arboles_generadores_kirchhoff: bool = False,
    invariantes_vieta_espectrales: bool = False,
    dualidad_resistiva_planar: bool = False,
    impedancia_transferencia_kirchhoff: bool = False,
    momentos_newton_girard: bool = False,
    euler_resistivo_platonicos: bool = False,
    tellegen_ortogonal_ciclo_corte: bool = False,
    cota_kirchhoff_conectividad: bool = False,
    wiener_kirchhoff_platonicos: bool = False,
    shapley_resistivo_foster: bool = False,
    sandwich_sturm_conectividad: bool = False,
    flujo_thomson_platonicos: bool = False,
    kemeny_hitting_commute: bool = False,
    sturm_normalizado_cheeger: bool = False,
    kemeny_hitting_platonicos: bool = False,
    rayleigh_arboles_generadores: bool = False,
    tetali_biarmonico: bool = False,
    distancia_regular_platonicos: bool = False,
    kirchhoff_menor_forests: bool = False,
    energia_dirichlet_armonicas: bool = False,
    arboles_generadores_platonicos: bool = False,
    reduccion_kron_schur: bool = False,
    foster_ciclos_ortogonalidad: bool = False,
    antipodal_espectral_platonicos: bool = False,
    ley_triangulo_kron_arboles: bool = False,
    dirichlet_neumann_rayleigh: bool = False,
    polinomio_bosques_platonicos: bool = False,
    seccion_canonica_kron: bool = False,
    testigos_fibra_kron: bool = False,
    rango_jacobiano_kron: bool = False,
    energia_armonica_schur: bool = False,
    curvatura_hiperdual_kron: bool = False,
    balance_grados_libertad_kron: bool = False,
    identificabilidad_aristas_kron: bool = False,
    monotonicidad_rayleigh_schur: bool = False,
    espectro_steklov_frontera: bool = False,
    certificado_sturm_steklov: bool = False,
    matroide_circuitos_kron: bool = False,
    invariancia_pesos_primos: bool = False,
) -> Tuple[
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
    List[Dict[str, object]],
]:
    """Recomputa cortes ciegos, obstrucciones, cotas y testigos (9 a 18)."""

    aristas = _aristas_de_red(indices)
    arista_por_etiqueta = {
        etiqueta: (origen, destino) for etiqueta, origen, destino in aristas
    }
    ponderaciones_por_vertice = {
        str(ponderacion["etiqueta"]): int(ponderacion["peso"])
        for ponderacion in ponderaciones_declaradas
    }
    perturbaciones_declaradas = tuple(perturbaciones_declaradas)
    perturbaciones_acopladas = tuple(perturbaciones_acopladas)
    medido = {
        (str(partida["etiqueta"]), str(partida["sku"]), str(partida["unidad"])): partida
        for partida in partidas
    }
    etiquetas_medidas = {str(partida["etiqueta"]) for partida in partidas}
    por_etiqueta: Dict[str, List[Dict[str, object]]] = {}
    for partida in partidas:
        por_etiqueta.setdefault(str(partida["etiqueta"]), []).append(partida)

    entrantes: Dict[str, List[str]] = {}
    salientes: Dict[str, List[str]] = {}
    for etiqueta, origen, destino in aristas:
        salientes.setdefault(origen, []).append(etiqueta)
        entrantes.setdefault(destino, []).append(etiqueta)
    interiores = sorted(set(entrantes) & set(salientes))

    padre = {nodo: nodo for nodo in interiores}

    def raiz(nodo: str) -> str:
        while padre[nodo] != nodo:
            padre[nodo] = padre[padre[nodo]]
            nodo = padre[nodo]
        return nodo

    def une(primero: str, segundo: str) -> None:
        raiz_primero = raiz(primero)
        raiz_segundo = raiz(segundo)
        if raiz_primero == raiz_segundo:
            return
        menor, mayor = sorted((raiz_primero, raiz_segundo))
        padre[mayor] = menor

    for etiqueta, origen, destino in aristas:
        if etiqueta in etiquetas_medidas:
            continue
        if origen in padre and destino in padre:
            une(origen, destino)

    grupos: Dict[str, List[str]] = {}
    for nodo in interiores:
        grupos.setdefault(raiz(nodo), []).append(nodo)

    cortes: List[Dict[str, object]] = []
    obstrucciones: List[Dict[str, object]] = []
    deducidos: List[Dict[str, object]] = []
    intervalos: List[Dict[str, object]] = []
    no_acotadas: List[Dict[str, object]] = []
    integridad: List[Dict[str, object]] = []
    capacidad: List[Dict[str, object]] = []
    testigos: List[Dict[str, object]] = []
    testigos_gomory: List[Dict[str, object]] = []
    cascos: List[Dict[str, object]] = []
    brechas: List[Dict[str, object]] = []
    reparaciones: List[Dict[str, object]] = []
    margenes: List[Dict[str, object]] = []
    radios: List[Dict[str, object]] = []
    estabilidades: List[Dict[str, object]] = []
    estabilidades_capacidad: List[Dict[str, object]] = []
    descomposiciones_mobius: List[Dict[str, object]] = []
    granularidades = _granularidad_de_red(grafos)

    for miembros in grupos.values():
        vertices = tuple(sorted(miembros))
        dentro = set(vertices)
        incidentes = [
            etiqueta
            for etiqueta, origen, destino in aristas
            if origen in dentro or destino in dentro
        ]
        ciegas = [etiqueta for etiqueta in incidentes if etiqueta not in etiquetas_medidas]
        if not ciegas:
            continue
        frontera = [
            etiqueta
            for etiqueta, origen, destino in aristas
            if (origen in dentro) != (destino in dentro)
        ]
        tipos = sorted(
            {
                (str(partida["sku"]), str(partida["unidad"]))
                for etiqueta in incidentes
                if etiqueta in etiquetas_medidas
                for partida in por_etiqueta.get(etiqueta, ())
            }
        )
        for sku, unidad in tipos:
            bordes_medidos = [
                etiqueta for etiqueta in frontera if (etiqueta, sku, unidad) in medido
            ]
            if len(bordes_medidos) == len(frontera):
                residual = 0
                for etiqueta in frontera:
                    partida = medido[(etiqueta, sku, unidad)]
                    _origen, destino = arista_por_etiqueta[etiqueta]
                    if destino in dentro:
                        residual += int(partida["cantidad_entregada"])
                    else:
                        residual -= int(partida["cantidad_declarada"])
                if residual:
                    cortes.append(
                        {
                            "vertices": list(vertices),
                            "sku": sku,
                            "unidad": unidad,
                            "residual": residual,
                            "frontera": list(frontera),
                        }
                    )
                continue

            variables = [
                etiqueta
                for etiqueta in incidentes
                if (etiqueta, sku, unidad) not in medido
            ]
            matriz: List[List[int]] = []
            terminos: List[int] = []
            for vertice in vertices:
                fila = []
                for etiqueta in variables:
                    origen, destino = arista_por_etiqueta[etiqueta]
                    coeficiente = 0
                    if origen == vertice:
                        coeficiente += 1
                    if destino == vertice:
                        coeficiente -= 1
                    fila.append(coeficiente)
                matriz.append(fila)
                derecho = 0
                for etiqueta in incidentes:
                    partida = medido.get((etiqueta, sku, unidad))
                    if partida is None:
                        continue
                    origen, destino = arista_por_etiqueta[etiqueta]
                    if destino == vertice:
                        derecho += int(partida["cantidad_entregada"])
                    if origen == vertice:
                        derecho -= int(partida["cantidad_declarada"])
                terminos.append(derecho)

            granularidad = granularidades.get(sku, 1)
            factores = [
                empaques.get((etiqueta, sku, unidad), granularidad)
                for etiqueta in variables
            ]
            matriz_lp = [
                [
                    coeficiente * factor
                    for coeficiente, factor in zip(fila, factores)
                ]
                for fila in matriz
            ]
            declaradas = [
                capacidades.get((etiqueta, sku, unidad))
                for etiqueta in variables
            ]
            inferiores = [
                int(declarada[0]) if declarada is not None else 0
                for declarada in declaradas
            ]
            superiores: List[object] = [
                declarada[1] if declarada is not None else None
                for declarada in declaradas
            ]
            cotas: List[object] = [
                None if techo is None else Fraction(int(techo))
                for techo in superiores
            ]
            # Anillo 13: capacidades que ligan varios bordes de la misma fibra.
            indice_de_borde = {
                etiqueta: posicion for posicion, etiqueta in enumerate(variables)
            }
            compartidas_alineadas: List[Tuple[Tuple[int, ...], int, str]] = []
            for restriccion in compartidas:
                if (
                    str(restriccion["sku"]),
                    str(restriccion["unidad"]),
                ) != (sku, unidad):
                    continue
                bordes_compartidos = restriccion["bordes"]
                if not isinstance(bordes_compartidos, list) or any(
                    borde not in indice_de_borde for borde in bordes_compartidos
                ):
                    continue
                fila_compartida = [0] * len(variables)
                for borde, coeficiente in zip(
                    bordes_compartidos, restriccion["coeficientes"]
                ):
                    fila_compartida[indice_de_borde[borde]] += int(coeficiente)
                compartidas_alineadas.append(
                    (
                        tuple(fila_compartida),
                        int(restriccion["capacidad"]),
                        str(restriccion["etiqueta"]),
                    )
                )
            sin_cotas: List[object] = [None] * len(variables)
            estado_libre, _valor, _solucion = _lp_max(
                matriz_lp, terminos, [0] * len(variables)
            )
            if estado_libre == "infactible":
                obstrucciones.append(
                    {
                        "vertices": list(vertices),
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "delta_agregado": sum(terminos),
                    }
                )
                testigo = _farkas(matriz_lp, terminos, sin_cotas)
                if testigo is not None:
                    testigos.append(
                        {
                            "vertices": list(vertices),
                            "sku": sku,
                            "unidad": unidad,
                            "bordes": list(variables),
                            "y": list(testigo[0]),
                            "motivo": "positividad",
                        }
                    )
                continue
            if estado_libre != "optimo":
                continue
            estado, _valor, _solucion = _lp_max_con_rango(
                matriz_lp,
                terminos,
                [0] * len(variables),
                inferiores,
                cotas,
            )
            if estado == "infactible":
                exceso = _exceso_de_capacidad(
                    matriz_lp, terminos, cotas, inferiores
                )
                exceso_entero = 0
                if exceso is not None:
                    exceso_entero = -(-exceso.numerator // exceso.denominator)
                capacidad_total = sum(
                    int(cota) for cota in cotas if cota is not None
                )
                capacidad.append(
                    {
                        "vertices": list(vertices),
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "capacidad_total": capacidad_total,
                        "exceso": exceso_entero,
                    }
                )
                testigo = _farkas(matriz_lp, terminos, cotas, inferiores)
                if testigo is not None:
                    entrada: Dict[str, object] = {
                        "vertices": list(vertices),
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "y": list(testigo[0]),
                        "motivo": "capacidad",
                    }
                    if any(testigo[1]):
                        entrada["beta"] = list(testigo[1])
                    if any(testigo[2]):
                        entrada["alpha"] = list(testigo[2])
                    testigos.append(entrada)
                continue
            if estado != "optimo":
                continue
            residuos: List[Tuple[str, int]] = []
            frobenius: List[Tuple[str, int, Tuple[Tuple[str, int], ...], int]] = []
            for posicion, vertice in enumerate(vertices):
                activos = [
                    (variables[indice], factores[indice], matriz[posicion][indice])
                    for indice in range(len(variables))
                    if matriz[posicion][indice] != 0
                ]
                generadores = [factor for _etiqueta, factor, _coef in activos]
                divisor = 0
                for factor in generadores:
                    divisor = _gcd(divisor, factor)
                if divisor > 0 and terminos[posicion] % divisor != 0:
                    residuos.append((vertice, terminos[posicion] % divisor))
                    continue
                if not activos:
                    continue
                signos = {
                    1 if coeficiente > 0 else -1
                    for _etiqueta, _factor, coeficiente in activos
                }
                if len(signos) != 1:
                    continue
                objetivo = abs(terminos[posicion])
                if not _semigrupo_contiene(generadores, objetivo):
                    frobenius.append(
                        (
                            vertice,
                            objetivo,
                            tuple(
                                (etiqueta, factor)
                                for etiqueta, factor, _coef in sorted(activos)
                            ),
                            divisor,
                        )
                    )
            posicion_de_vertice = {
                vertice: posicion for posicion, vertice in enumerate(vertices)
            }
            if residuos:
                integridad.append(
                    {
                        "vertices": list(vertices),
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "granularidad": granularidad,
                        "residuos": [[vertice, resto] for vertice, resto in residuos],
                        "delta_agregado": sum(terminos),
                    }
                )
                posicion = posicion_de_vertice[residuos[0][0]]
                testigos_gomory.append(
                    _testigo_gomory_de_fila(
                        vertices,
                        sku,
                        unidad,
                        variables,
                        matriz_lp[posicion],
                        terminos[posicion],
                        inferiores,
                        superiores,
                        "residuo",
                    )
                )
            for vertice, objetivo, empaques_fila, divisor in frobenius:
                integridad.append(
                    {
                        "vertices": [vertice],
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "granularidad": divisor or 1,
                        "residuos": [],
                        "delta_agregado": terminos[vertices.index(vertice)],
                        "motivo": "frobenius_no_representable",
                        "objetivo": objetivo,
                        "empaques": [
                            [etiqueta, factor]
                            for etiqueta, factor in empaques_fila
                        ],
                    }
                )
                posicion = posicion_de_vertice[vertice]
                testigos_gomory.append(
                    _testigo_gomory_de_fila(
                        (vertice,),
                        sku,
                        unidad,
                        variables,
                        matriz_lp[posicion],
                        terminos[posicion],
                        inferiores,
                        superiores,
                        "frobenius_no_representable",
                    )
                )

            proyecciones = [
                _proyeccion_entera_fila(
                    matriz_lp[posicion],
                    terminos[posicion],
                    inferiores,
                    superiores,
                )
                for posicion in range(len(vertices))
            ]
            hay_cotas = any(
                piso > 0 or techo is not None
                for piso, techo in zip(inferiores, superiores)
            )
            fila_mochila = next(
                (
                    posicion
                    for posicion, proyeccion in enumerate(proyecciones)
                    if proyeccion is not None and proyeccion[0] == "infactible"
                ),
                None,
            )
            if (
                fila_mochila is not None
                and hay_cotas
                and not residuos
                and not frobenius
            ):
                integridad.append(
                    {
                        "vertices": list(vertices),
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "granularidad": granularidad,
                        "residuos": [],
                        "delta_agregado": sum(terminos),
                        "motivo": "mochila_acotada_infactible",
                        "objetivo": abs(terminos[fila_mochila]),
                        "empaques": [
                            [etiqueta, factor]
                            for etiqueta, factor in zip(variables, factores)
                        ],
                        "cotas": [
                            [variables[indice], inferiores[indice], superiores[indice]]
                            for indice in range(len(variables))
                        ],
                    }
                )
                testigos_gomory.append(
                    _testigo_gomory_de_fila(
                        vertices,
                        sku,
                        unidad,
                        variables,
                        matriz_lp[fila_mochila],
                        terminos[fila_mochila],
                        inferiores,
                        superiores,
                        "mochila_acotada_infactible",
                    )
                )
                pesos_de_filas = (
                    tuple(ponderaciones_por_vertice[vertice] for vertice in vertices)
                    if ponderaciones_por_vertice
                    else None
                )
                reparacion = _reparacion_entera(
                    matriz_lp,
                    terminos,
                    inferiores,
                    superiores,
                    pesos=pesos_de_filas,
                )
                if reparacion is not None and reparacion[0] > 0:
                    entrada_reparacion: Dict[str, object] = {
                        "vertices": list(vertices),
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "distancia_l1_minima": reparacion[0],
                        "testigo_x": list(reparacion[1]),
                        "residuo_filas": list(reparacion[2]),
                    }
                    if pesos_de_filas is not None:
                        entrada_reparacion["ponderaciones"] = [
                            [vertice, peso]
                            for vertice, peso in zip(vertices, pesos_de_filas)
                        ]
                        certificado = _certificado_minimalidad(
                            matriz_lp,
                            terminos,
                            inferiores,
                            superiores,
                            pesos_de_filas,
                            reparacion[0],
                            reparacion[1],
                            dual=dual_entero,
                            dual_cg=dual_cg,
                            dualidad_fuerte=dualidad_fuerte,
                            dualidad_fuerte_rango2=dualidad_fuerte_rango2,
                            rango_cg_minimal=rango_cg_minimal,
                            descomposicion_brecha_cg=descomposicion_brecha_cg,
                        )
                        if certificado is not None:
                            entrada_reparacion["certificado"] = certificado
                    reparaciones.append(entrada_reparacion)
            for perturbacion in perturbaciones_declaradas:
                vertice_perturbado = str(perturbacion["vertice"])
                if vertice_perturbado not in vertices:
                    continue
                indice_vertice = vertices.index(vertice_perturbado)
                radio = _radio_estabilidad(
                    matriz_lp,
                    terminos,
                    inferiores,
                    superiores,
                    indice_vertice,
                    int(perturbacion["direccion"]),
                )
                if radio is None:
                    continue
                (
                    paso_estable,
                    estable,
                    punto_estable,
                    ruptura,
                    motivo,
                    reparacion_ruptura,
                ) = radio
                distancia_ruptura = 0
                testigo_ruptura: Tuple[int, ...] = ()
                residuo_ruptura: Tuple[int, ...] = ()
                if reparacion_ruptura is not None:
                    distancia_ruptura = reparacion_ruptura[0]
                    testigo_ruptura = reparacion_ruptura[1]
                    residuo_ruptura = reparacion_ruptura[2]
                radios.append(
                    {
                        "vertices": list(vertices),
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "vertice": vertice_perturbado,
                        "direccion": int(perturbacion["direccion"]),
                        "radio": paso_estable,
                        "estable": estable,
                        "punto_estable": list(punto_estable),
                        "ruptura": ruptura,
                        "motivo": motivo,
                        "distancia_ruptura": distancia_ruptura,
                        "testigo_ruptura": list(testigo_ruptura),
                        "residuo_ruptura": list(residuo_ruptura),
                    }
                )

            for acoplada in perturbaciones_acopladas:
                primera = acoplada["primera"]
                segunda = acoplada["segunda"]
                primera_vertice = str(primera["vertice"])
                segunda_vertice = str(segunda["vertice"])
                if primera_vertice not in vertices or segunda_vertice not in vertices:
                    continue
                radio = _radio_bidireccional(
                    matriz_lp,
                    terminos,
                    inferiores,
                    superiores,
                    (
                        vertices.index(primera_vertice),
                        int(primera["direccion"]),
                    ),
                    (
                        vertices.index(segunda_vertice),
                        int(segunda["direccion"]),
                    ),
                )
                if radio is None:
                    continue
                (
                    radio_primera,
                    radio_segunda,
                    radio_diagonal,
                    interferencia,
                    punto_diagonal,
                    ruptura_diagonal,
                    motivo_diagonal,
                    reparacion_diagonal,
                ) = radio
                distancia_diagonal = 0
                testigo_diagonal: Tuple[int, ...] = ()
                residuo_diagonal: Tuple[int, ...] = ()
                if reparacion_diagonal is not None:
                    distancia_diagonal = reparacion_diagonal[0]
                    testigo_diagonal = reparacion_diagonal[1]
                    residuo_diagonal = reparacion_diagonal[2]
                estabilidades.append(
                    {
                        "vertices": list(vertices),
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "primera_vertice": primera_vertice,
                        "primera_direccion": int(primera["direccion"]),
                        "segunda_vertice": segunda_vertice,
                        "segunda_direccion": int(segunda["direccion"]),
                        "radio_primera": radio_primera,
                        "radio_segunda": radio_segunda,
                        "radio_diagonal": radio_diagonal,
                        "interferencia": interferencia,
                        "punto_diagonal": list(punto_diagonal),
                        "ruptura_diagonal": ruptura_diagonal,
                        "motivo": motivo_diagonal,
                        "distancia_diagonal": distancia_diagonal,
                        "testigo_diagonal": list(testigo_diagonal),
                        "residuo_diagonal": list(residuo_diagonal),
                    }
                )

            # 17b: perturbacion conjunta de capacidad y balance. Opt-in; sin
            # declaracion el cuerpo del anillo 16 no cambia.
            for conjunta in capacidades_balance:
                vertice_conjunto = str(conjunta["vertice"])
                borde_conjunto = str(conjunta["borde"])
                if (
                    vertice_conjunto not in vertices
                    or borde_conjunto not in variables
                ):
                    continue
                radio_conjunto = _radio_capacidad_balance(
                    matriz_lp,
                    terminos,
                    inferiores,
                    superiores,
                    vertices.index(vertice_conjunto),
                    int(conjunta["delta_balance"]),
                    variables.index(borde_conjunto),
                    int(conjunta["delta_capacidad"]),
                    limite_balance=int(conjunta["limite_balance"]),
                    limite_capacidad=int(conjunta["limite_capacidad"]),
                    detalle_celdas=bool(conjunta.get("detalle_celdas", False)),
                    geometria_malla=bool(conjunta.get("geometria_malla", False)),
                    energia_malla=bool(conjunta.get("energia_malla", False)),
                    regimen_malla=bool(conjunta.get("regimen_malla", False)),
                )
                if radio_conjunto is None:
                    continue
                (
                    radio_balance,
                    radio_capacidad,
                    radio_balance_seguro,
                    radio_capacidad_seguro,
                    seguro,
                    celdas_racionales,
                    celdas_enteras,
                    interferencias,
                    motivo_malla,
                ) = radio_conjunto[:9]
                detalle_malla = (
                    radio_conjunto[9] if len(radio_conjunto) > 9 else ()
                )
                geometria_malla = (
                    radio_conjunto[10] if len(radio_conjunto) > 10 else None
                )
                energia_malla = (
                    radio_conjunto[11] if len(radio_conjunto) > 11 else None
                )
                regimen_malla = (
                    radio_conjunto[12] if len(radio_conjunto) > 12 else None
                )
                entrada_malla: Dict[str, object] = {
                    "vertices": list(vertices),
                    "sku": sku,
                    "unidad": unidad,
                    "bordes": list(variables),
                    "vertice": vertice_conjunto,
                    "borde": borde_conjunto,
                    "delta_balance": int(conjunta["delta_balance"]),
                    "delta_capacidad": int(conjunta["delta_capacidad"]),
                    "limite_balance": int(conjunta["limite_balance"]),
                    "limite_capacidad": int(conjunta["limite_capacidad"]),
                    "radio_balance": radio_balance,
                    "radio_capacidad": radio_capacidad,
                    "radio_balance_seguro": radio_balance_seguro,
                    "radio_capacidad_seguro": radio_capacidad_seguro,
                    "seguro": seguro,
                    "celdas_racionales": celdas_racionales,
                    "celdas_enteras": celdas_enteras,
                    "interferencias_reticulares": [
                        list(celda) for celda in interferencias
                    ],
                    "motivo": motivo_malla,
                }
                if detalle_malla:
                    entrada_malla["detalle_celdas"] = list(detalle_malla)
                if geometria_malla is not None:
                    entrada_malla["geometria_malla"] = geometria_malla
                if energia_malla is not None:
                    entrada_malla["energia_malla"] = energia_malla
                if regimen_malla is not None:
                    entrada_malla["regimen_malla"] = regimen_malla
                estabilidades_capacidad.append(entrada_malla)

            # 18c: descomposicion de Mobius del defecto de las perturbaciones
            # declaradas. Opt-in; con menos de tres o mas de cuatro modulos no
            # se publica una transformada parcial.
            if descomposicion_mobius:
                modulos = tuple(
                    sorted(
                        (
                            (str(perturbacion["vertice"]), int(perturbacion["direccion"]))
                            for perturbacion in perturbaciones_declaradas
                            if str(perturbacion["vertice"]) in vertices
                        ),
                        key=lambda modulo: (modulo[0], modulo[1]),
                    )
                )
                if len(modulos) in (3, 4):
                    acopladas: List[
                        Tuple[Tuple[str, int], Tuple[str, int]]
                    ] = []
                    for acoplada in perturbaciones_acopladas:
                        primera = acoplada["primera"]
                        segunda = acoplada["segunda"]
                        acopladas.append(
                            (
                                (
                                    str(primera["vertice"]),
                                    int(primera["direccion"]),
                                ),
                                (
                                    str(segunda["vertice"]),
                                    int(segunda["direccion"]),
                                ),
                            )
                        )
                    descomposicion = _descomposicion_mobius_de_corte(
                        matriz_lp,
                        terminos,
                        inferiores,
                        superiores,
                        vertices,
                        sku,
                        unidad,
                        variables,
                        modulos,
                        acopladas,
                        con_gram=gram_ciclos,
                        con_espectro=espectro_gram,
                        con_congruencia=congruencia_gram,
                        con_smith=smith_gram,
                        con_orientado=gram_orientado,
                        con_hodge=hodge_ciclos,
                        con_cotas=cotas_espectrales_gram,
                        con_helmholtz=hodge_helmholtz,
                        con_proyector=proyector_hodge_foster,
                        con_potencias=cotas_potencia_gram,
                        con_laplaciano=laplaciano_foster_global,
                        con_cirugia=cirugia_kirchhoff,
                        con_dualidad=dualidad_matrix_tree,
                        con_zeta_espectral=zeta_espectral_laplaciano,
                        con_ihara=zeta_ihara_bass,
                        con_ricci=curvatura_ricci_forman,
                        con_hashimoto=operador_hashimoto,
                        con_formula=formula_explicita_ihara,
                        con_gauss=gauss_bonnet_2d,
                        con_geodesicas=geodesicas_primas_ihara,
                        con_funcional=ecuacion_funcional_ihara,
                        con_hodge_simplicial=hodge_simplicial_2d,
                        con_energia_tellegen=energia_dirichlet_tellegen,
                        con_capacidad_corte=capacidad_corte_energia,
                        con_autonomia_cheeger=autonomia_cheeger_modular,
                        con_sensibilidad_enlace=(
                            sensibilidad_energetica_enlace
                        ),
                        con_centralidad_informacion=(
                            centralidad_informacion_red
                        ),
                        con_particion_autonoma=particion_autonomia_dual,
                        con_distribucion_lodf=(
                            distribucion_contingencia_lodf
                        ),
                        con_metrica_biarmonica=metrica_biarmonica_red,
                        con_amortiguamiento=(
                            amortiguamiento_capacitivo_red
                        ),
                        con_contingencia_doble=(
                            contingencia_doble_woodbury
                        ),
                        con_curvatura_resistencia=(
                            curvatura_resistencia_devriendt
                        ),
                        con_momentos_espectrales=(
                            momentos_espectrales_superiores
                        ),
                        con_metrica_resistencia=(
                            metrica_resistencia_foster
                        ),
                        con_tiempos_impacto=(
                            tiempos_impacto_kemeny
                        ),
                        con_sensibilidad_braess=(
                            sensibilidad_kirchhoff_braess
                        ),
                        con_atribucion_energia=(
                            atribucion_energia_kirchhoff
                        ),
                        con_impedancia_multiterminal=(
                            impedancia_multiterminal
                        ),
                        con_cheeger_resistivo=(
                            cheeger_resistivo_corte
                        ),
                        con_participacion_biarmonica=(
                            participacion_biarmonica
                        ),
                        con_divergencia_foster=(
                            divergencia_foster_kirchhoff
                        ),
                        con_dualidad_platonicas=(
                            dualidad_platonicas
                        ),
                        con_arboles_generadores=(
                            arboles_generadores_kirchhoff
                        ),
                        con_vieta=(
                            invariantes_vieta_espectrales
                        ),
                        con_dualidad_resistiva=(
                            dualidad_resistiva_planar
                        ),
                        con_impedancia_transferencia=(
                            impedancia_transferencia_kirchhoff
                        ),
                        con_momentos_newton=(
                            momentos_newton_girard
                        ),
                        con_euler_resistivo=(
                            euler_resistivo_platonicos
                        ),
                        con_tellegen_ciclo=(
                            tellegen_ortogonal_ciclo_corte
                        ),
                        con_cota_kirchhoff=(
                            cota_kirchhoff_conectividad
                        ),
                        con_wiener_kirchhoff=(
                            wiener_kirchhoff_platonicos
                        ),
                        con_shapley_resistivo=(
                            shapley_resistivo_foster
                        ),
                        con_sandwich_sturm=(
                            sandwich_sturm_conectividad
                        ),
                        con_thomson=flujo_thomson_platonicos,
                        con_kemeny_hitting=(
                            kemeny_hitting_commute
                        ),
                        con_sturm_normalizado=(
                            sturm_normalizado_cheeger
                        ),
                        con_kemeny_platonicos=(
                            kemeny_hitting_platonicos
                        ),
                        con_rayleigh=rayleigh_arboles_generadores,
                        con_tetali=tetali_biarmonico,
                        con_distancia=distancia_regular_platonicos,
                        con_kirchhoff_menor=kirchhoff_menor_forests,
                        con_dirichlet_armonicas=(
                            energia_dirichlet_armonicas
                        ),
                        con_arboles_platonicos=(
                            arboles_generadores_platonicos
                        ),
                        con_kron_schur=reduccion_kron_schur,
                        con_foster_ciclos=foster_ciclos_ortogonalidad,
                        con_antipodal_espectral=(
                            antipodal_espectral_platonicos
                        ),
                        con_ley_triangulo=ley_triangulo_kron_arboles,
                        con_dirichlet_neumann=(
                            dirichlet_neumann_rayleigh
                        ),
                        con_polinomio_bosques=(
                            polinomio_bosques_platonicos
                        ),
                        con_seccion_kron=seccion_canonica_kron,
                        con_testigos_fibra=testigos_fibra_kron,
                        con_rango_jacobiano=rango_jacobiano_kron,
                        con_energia_armonica=energia_armonica_schur,
                        con_curvatura_hiperdual=curvatura_hiperdual_kron,
                        con_balance_grados=balance_grados_libertad_kron,
                        con_identificabilidad_aristas=(
                            identificabilidad_aristas_kron
                        ),
                        con_monotonicidad_rayleigh=(
                            monotonicidad_rayleigh_schur
                        ),
                        con_espectro_steklov=espectro_steklov_frontera,
                        con_certificado_sturm=certificado_sturm_steklov,
                        con_matroide_circuitos=matroide_circuitos_kron,
                        con_invariancia_pesos=invariancia_pesos_primos,
                    )
                    if descomposicion is not None:
                        descomposiciones_mobius.append(descomposicion)

            if fila_mochila is not None:
                continue

            # Anillo 13. Igual que el publicador: solo cuando las
            # comprobaciones de fila no hallaron nada, para que un recibo de
            # los anillos 5 a 12 conserve su cuerpo byte a byte.
            if not residuos and not frobenius:
                if compartidas_alineadas:
                    estado_compartido = _lp_factible_con_compartidas(
                        matriz_lp,
                        terminos,
                        cotas,
                        inferiores,
                        [
                            (fila, capacidad)
                            for fila, capacidad, _etiqueta in compartidas_alineadas
                        ],
                    )
                    if estado_compartido == "infactible":
                        testigo = _farkas_extendido(
                            matriz_lp,
                            terminos,
                            cotas,
                            inferiores,
                            [
                                (fila, capacidad)
                                for fila, capacidad, _etiqueta in compartidas_alineadas
                            ],
                        )
                        integridad.append(
                            {
                                "vertices": list(vertices),
                                "sku": sku,
                                "unidad": unidad,
                                "bordes": list(variables),
                                "granularidad": granularidad,
                                "residuos": [],
                                "delta_agregado": sum(terminos),
                                "motivo": "restriccion_compartida_infactible",
                                "restriccion": compartidas_alineadas[0][2],
                            }
                        )
                        if testigo is not None:
                            entrada_farkas: Dict[str, object] = {
                                "vertices": list(vertices),
                                "sku": sku,
                                "unidad": unidad,
                                "bordes": list(variables),
                                "y": list(testigo[0]),
                                "motivo": "restriccion_compartida",
                            }
                            if any(testigo[1]):
                                entrada_farkas["beta"] = list(testigo[1])
                            if any(testigo[2]):
                                entrada_farkas["alpha"] = list(testigo[2])
                            if any(testigo[3]):
                                entrada_farkas["gamma"] = list(testigo[3])
                            testigos.append(entrada_farkas)
                        continue
                    certificado = _certificado_compartido(
                        matriz_lp, terminos, compartidas_alineadas
                    )
                    if certificado is not None:
                        (
                            combinacion_compartida,
                            etiqueta_compartida,
                            _indice_forzado,
                            residual,
                            termino_residual,
                            modulo,
                            residuo,
                        ) = certificado
                        integridad.append(
                            {
                                "vertices": list(vertices),
                                "sku": sku,
                                "unidad": unidad,
                                "bordes": list(variables),
                                "granularidad": granularidad,
                                "residuos": [],
                                "delta_agregado": sum(terminos),
                                "motivo": "restriccion_compartida_infactible",
                                "combinacion": list(combinacion_compartida),
                                "restriccion": etiqueta_compartida,
                            }
                        )
                        testigos_gomory.append(
                            {
                                "vertices": list(vertices),
                                "sku": sku,
                                "unidad": unidad,
                                "bordes": list(variables),
                                "motivo": "restriccion_compartida_infactible",
                                "variable": "",
                                "coeficientes": list(residual),
                                "termino": termino_residual,
                                "modulo": modulo,
                                "residuo": residuo,
                                "inferiores": list(inferiores),
                                "superiores": list(superiores),
                            }
                        )
                        continue

                acoplado = _testigo_reticulo_acoplado(matriz_lp, terminos)
                if acoplado is not None:
                    (
                        combinacion_acoplada,
                        coeficientes_acoplados,
                        termino_acoplado,
                        modulo,
                        residuo,
                    ) = acoplado
                    integridad.append(
                        {
                            "vertices": list(vertices),
                            "sku": sku,
                            "unidad": unidad,
                            "bordes": list(variables),
                            "granularidad": granularidad,
                            "residuos": [],
                            "delta_agregado": sum(terminos),
                            "motivo": "obstruccion_reticulo_acoplado",
                            "combinacion": list(combinacion_acoplada),
                        }
                    )
                    testigos_gomory.append(
                        {
                            "vertices": list(vertices),
                            "sku": sku,
                            "unidad": unidad,
                            "bordes": list(variables),
                            "motivo": "obstruccion_reticulo_acoplado",
                            "variable": "",
                            "coeficientes": list(coeficientes_acoplados),
                            "termino": termino_acoplado,
                            "modulo": modulo,
                            "residuo": residuo,
                            "inferiores": list(inferiores),
                            "superiores": list(superiores),
                        }
                    )
                    continue

                casco = _casco_entero(matriz_lp, terminos, inferiores, superiores)
                if (
                    casco is not None
                    and casco[1] >= 1
                    and casco[1] < casco[0]
                ):
                    entrada_casco: Dict[str, object] = {
                        "vertices": list(vertices),
                        "sku": sku,
                        "unidad": unidad,
                        "bordes": list(variables),
                        "dimension_racional": casco[0],
                        "dimension_entera": casco[1],
                        "puntos": casco[2],
                        "relaciones": [
                            [list(coeficientes), termino]
                            for coeficientes, termino in casco[3]
                        ],
                        "fijas": [
                            [variables[indice], valor]
                            for indice, valor in casco[4]
                        ],
                        "volumen_caja": casco[6],
                        "densidad_reticulo": [
                            casco[7].numerator,
                            casco[7].denominator,
                        ],
                        "acoplamientos": [
                            [variables[primero], variables[segundo]]
                            for primero, segundo in casco[8]
                        ],
                    }
                    if casco[5]:
                        entrada_casco["motivo"] = casco[5]
                    cascos.append(entrada_casco)

                if objetivo_declarado is not None:
                    pesos_objetivo = {
                        str(etiqueta): int(peso)
                        for etiqueta, peso in objetivo_declarado.get("pesos") or []
                    }
                    sentido = objetivo_declarado.get("sentido")
                    pesos = [pesos_objetivo.get(etiqueta, 0) for etiqueta in variables]
                    if any(pesos):
                        brecha = _brecha_integralidad(
                            matriz_lp,
                            terminos,
                            inferiores,
                            superiores,
                            pesos,
                            str(sentido),
                        )
                        if brecha is not None and brecha[2] > 0:
                            brechas.append(
                                {
                                    "vertices": list(vertices),
                                    "sku": sku,
                                    "unidad": unidad,
                                    "bordes": list(variables),
                                    "sentido": str(sentido),
                                    "optimo_racional": [
                                        brecha[0].numerator,
                                        brecha[0].denominator,
                                    ],
                                    "optimo_entero": brecha[1],
                                    "brecha": [
                                        brecha[2].numerator,
                                        brecha[2].denominator,
                                    ],
                                    "testigo_entero": list(brecha[3]),
                                    "dual_y": [
                                        [valor.numerator, valor.denominator]
                                        for valor in brecha[4]
                                    ],
                                    "dual_alpha": [
                                        [valor.numerator, valor.denominator]
                                        for valor in brecha[5]
                                    ],
                                    "dual_beta": [
                                        [valor.numerator, valor.denominator]
                                        for valor in brecha[6]
                                    ],
                                    "dual_valor": [
                                        brecha[7].numerator,
                                        brecha[7].denominator,
                                    ],
                                }
                            )

                for (
                    fila_compartida,
                    capacidad_compartida,
                    etiqueta_compartida,
                ) in compartidas_alineadas:
                    margen = _margen_entero_minimo(
                        matriz_lp,
                        terminos,
                        inferiores,
                        superiores,
                        fila_compartida,
                        capacidad_compartida,
                    )
                    if margen is not None and margen[0] > 0:
                        margenes.append(
                            {
                                "vertices": list(vertices),
                                "sku": sku,
                                "unidad": unidad,
                                "bordes": list(variables),
                                "etiqueta": etiqueta_compartida,
                                "margen_entero_minimo": margen[0],
                                "testigo": list(margen[1]),
                            }
                        )

            rangos_enteros: List[Tuple[int, object]] = [
                (inferiores[indice], superiores[indice])
                for indice in range(len(variables))
            ]
            for proyeccion in proyecciones:
                if proyeccion is None or proyeccion[1] is None:
                    continue
                for indice, (bajo, alto) in enumerate(proyeccion[1]):
                    piso, techo = rangos_enteros[indice]
                    piso = max(piso, bajo)
                    if alto is not None:
                        techo = alto if techo is None else min(int(techo), alto)
                    rangos_enteros[indice] = (piso, techo)

            for posicion, etiqueta in enumerate(variables):
                estado_j, minimo, maximo = _lp_rango_ext(
                    matriz_lp, terminos, posicion, cotas, inferiores
                )
                if estado_j != "optimo" or minimo is None:
                    continue
                if etiqueta in etiquetas_medidas:
                    continue
                factor = factores[posicion]
                minimo_terminal = minimo * factor
                if minimo == maximo:
                    if minimo_terminal.denominator == 1:
                        deducidos.append(
                            {
                                "etiqueta": etiqueta,
                                "sku": sku,
                                "unidad": unidad,
                                "cantidad": _entero_del_corte(minimo_terminal),
                            }
                        )
                    continue
                bajo_entero, alto_entero = rangos_enteros[posicion]
                bajo_entero = max(bajo_entero, _techo_fraccion(minimo))
                if maximo is not None:
                    techo_racional = _piso_fraccion(maximo)
                    alto_entero = (
                        techo_racional
                        if alto_entero is None
                        else min(int(alto_entero), techo_racional)
                    )
                if alto_entero is not None and bajo_entero > int(alto_entero):
                    continue
                estrecho = bajo_entero > _techo_fraccion(minimo) or (
                    maximo is None
                ) or (
                    alto_entero is not None
                    and maximo is not None
                    and int(alto_entero) < _piso_fraccion(maximo)
                )
                if alto_entero is not None and int(alto_entero) == bajo_entero:
                    deducidos.append(
                        {
                            "etiqueta": etiqueta,
                            "sku": sku,
                            "unidad": unidad,
                            "cantidad": bajo_entero * factor,
                            "motivo": "deduccion_diofantica",
                        }
                    )
                    continue
                minimo_terminal = Fraction(bajo_entero * factor)
                maximo_terminal = (
                    None if alto_entero is None else Fraction(int(alto_entero) * factor)
                )
                if maximo is None and maximo_terminal is None:
                    no_acotadas.append(
                        {
                            "vertices": list(vertices),
                            "etiqueta": etiqueta,
                            "sku": sku,
                            "unidad": unidad,
                            "minimo": _texto_cota(minimo_terminal),
                            "maximo": "inf",
                            "motivo": "circulacion_libre",
                        }
                    )
                    continue
                if maximo_terminal is None:
                    continue
                if estrecho:
                    if maximo_terminal > minimo_terminal:
                        intervalos.append(
                            {
                                "vertices": list(vertices),
                                "etiqueta": etiqueta,
                                "sku": sku,
                                "unidad": unidad,
                                "minimo": _texto_cota(minimo_terminal),
                                "maximo": _texto_cota(maximo_terminal),
                            }
                        )
                    continue
                if minimo_terminal > 0 and maximo_terminal > minimo_terminal:
                    intervalos.append(
                        {
                            "vertices": list(vertices),
                            "etiqueta": etiqueta,
                            "sku": sku,
                            "unidad": unidad,
                            "minimo": _texto_cota(minimo_terminal),
                            "maximo": _texto_cota(maximo_terminal),
                        }
                    )

    cortes.sort(
        key=lambda corte: (
            tuple(corte["vertices"]),
            str(corte["sku"]),
            str(corte["unidad"]),
        )
    )
    obstrucciones.sort(
        key=lambda obstruccion: (
            tuple(obstruccion["vertices"]),
            str(obstruccion["sku"]),
            str(obstruccion["unidad"]),
        )
    )
    deducidos.sort(
        key=lambda deducido: (
            str(deducido["etiqueta"]),
            str(deducido["sku"]),
            str(deducido["unidad"]),
        )
    )
    intervalos.sort(
        key=lambda intervalo: (
            str(intervalo["etiqueta"]),
            str(intervalo["sku"]),
            str(intervalo["unidad"]),
        )
    )
    no_acotadas.sort(
        key=lambda arista: (
            str(arista["etiqueta"]),
            str(arista["sku"]),
            str(arista["unidad"]),
        )
    )
    integridad.sort(
        key=lambda obstruccion: (
            tuple(obstruccion["vertices"]),
            str(obstruccion["sku"]),
            str(obstruccion["unidad"]),
            str(obstruccion.get("motivo", "")),
            int(obstruccion.get("objetivo", 0)),
        )
    )
    capacidad.sort(
        key=lambda obstruccion: (
            tuple(obstruccion["vertices"]),
            str(obstruccion["sku"]),
            str(obstruccion["unidad"]),
        )
    )
    testigos.sort(
        key=lambda testigo: (
            tuple(testigo["vertices"]),
            str(testigo["sku"]),
            str(testigo["unidad"]),
            str(testigo["motivo"]),
        )
    )
    testigos_gomory.sort(
        key=lambda testigo: (
            tuple(testigo["vertices"]),
            str(testigo["sku"]),
            str(testigo["unidad"]),
            str(testigo["motivo"]),
            str(testigo["variable"]),
            int(testigo["modulo"]),
        )
    )
    cascos.sort(
        key=lambda casco: (
            tuple(casco["vertices"]),
            str(casco["sku"]),
            str(casco["unidad"]),
        )
    )
    brechas.sort(
        key=lambda brecha: (
            tuple(brecha["vertices"]),
            str(brecha["sku"]),
            str(brecha["unidad"]),
            str(brecha["sentido"]),
        )
    )
    reparaciones.sort(
        key=lambda reparacion: (
            tuple(reparacion["vertices"]),
            str(reparacion["sku"]),
            str(reparacion["unidad"]),
        )
    )
    margenes.sort(
        key=lambda margen: (
            tuple(margen["vertices"]),
            str(margen["sku"]),
            str(margen["unidad"]),
            str(margen["etiqueta"]),
        )
    )
    radios.sort(
        key=lambda radio: (
            tuple(radio["vertices"]),
            str(radio["sku"]),
            str(radio["unidad"]),
            str(radio["vertice"]),
            int(radio["direccion"]),  # type: ignore[arg-type]
        )
    )
    estabilidades.sort(
        key=lambda estabilidad: (
            tuple(estabilidad["vertices"]),
            str(estabilidad["sku"]),
            str(estabilidad["unidad"]),
            str(estabilidad["primera_vertice"]),
            int(estabilidad["primera_direccion"]),  # type: ignore[arg-type]
            str(estabilidad["segunda_vertice"]),
            int(estabilidad["segunda_direccion"]),  # type: ignore[arg-type]
        )
    )
    estabilidades_capacidad.sort(
        key=lambda estabilidad: (
            tuple(estabilidad["vertices"]),
            str(estabilidad["sku"]),
            str(estabilidad["unidad"]),
            str(estabilidad["vertice"]),
            str(estabilidad["borde"]),
            int(estabilidad["delta_balance"]),  # type: ignore[arg-type]
            int(estabilidad["delta_capacidad"]),  # type: ignore[arg-type]
        )
    )
    descomposiciones_mobius.sort(
        key=lambda descomposicion: (
            tuple(descomposicion["vertices"]),
            str(descomposicion["sku"]),
            str(descomposicion["unidad"]),
            tuple(
                (str(modulo["vertice"]), int(modulo["direccion"]))
                for modulo in descomposicion["modulos"]
            ),
        )
    )
    return (
        cortes,
        obstrucciones,
        deducidos,
        intervalos,
        no_acotadas,
        integridad,
        capacidad,
        testigos,
        testigos_gomory,
        cascos,
        brechas,
        reparaciones,
        margenes,
        radios,
        estabilidades,
        estabilidades_capacidad,
        descomposiciones_mobius,
    )


def verificar_red(
    datos: Dict[str, object], procedencia: Dict[str, object]
) -> Tuple[List[str], bool]:
    """Verifica una red `recibo-red/1` sin importar `protocol`.

    Rehace cada etapa con `verificar_documento`, reconstruye el borde interno
    contra la pagina que la etapa de arriba declaro, recalcula el linaje y la
    masa, y suma el caudal exacto del nodo final. Cualquier campo que no se
    siga de las etapas o de la procedencia es un `REFUTA` (RC 2).
    """

    if not isinstance(datos, dict) or datos.get("formato") != FORMATO_RED:
        raise ValueError("el documento no declara %s" % FORMATO_RED)
    if datos.get("limite") != LIMITE_RED:
        raise ValueError("el limite de la red no es el declarado")
    if not isinstance(procedencia, dict) or procedencia.get("esquema") != FORMATO_PROCEDENCIA_RED:
        raise ValueError("la procedencia no declara %s" % FORMATO_PROCEDENCIA_RED)
    if set(procedencia) != {"esquema", "fuente", "etapas"}:
        raise ValueError("la procedencia de la red no declara solo sus campos")
    if procedencia.get("fuente") != FUENTE:
        raise ValueError("la procedencia de la red no declara su fuente")
    nodo = datos.get("nodo")
    if not isinstance(nodo, str) or not nodo:
        raise ValueError("la red no declara nodo final")
    etapas = datos.get("etapas")
    if not isinstance(etapas, list) or len(etapas) < 2:
        raise ValueError("la red no trae al menos dos etapas")
    crudas_proc = procedencia.get("etapas")
    if not isinstance(crudas_proc, list):
        raise ValueError("la procedencia no trae etapas")
    por_nodo: Dict[str, Dict[str, object]] = {}
    for entrada in crudas_proc:
        if not isinstance(entrada, dict) or not isinstance(entrada.get("nodo"), str):
            raise ValueError("la etapa de procedencia no nombra su nodo")
        if set(entrada) != {"nodo", "ramas", "salida"}:
            raise ValueError("la etapa de procedencia no declara solo sus campos")
        if entrada["nodo"] in por_nodo:
            raise ValueError("la procedencia repite la etapa %s" % entrada["nodo"])
        por_nodo[entrada["nodo"]] = entrada
    indices: Dict[str, Dict[str, object]] = {}
    conservados: Dict[str, bool] = {}
    veredictos: Dict[str, str] = {}
    for etapa in etapas:
        if not isinstance(etapa, dict):
            raise ValueError("la etapa de la red no es un objeto")
        nombre = etapa.get("nodo")
        if not isinstance(nombre, str) or not nombre:
            raise ValueError("la etapa de la red no declara nodo")
        if nombre in indices:
            raise ValueError("la red repite la etapa %s" % nombre)
        dag = etapa.get("dag")
        if not isinstance(dag, dict) or dag.get("nodo") != nombre:
            raise ValueError("la etapa %s no trae su dag" % nombre)
        if etapa.get("digest_dag") != dag.get("digest_dag"):
            raise ValueError("el digest de la etapa %s no coincide con su dag" % nombre)
        if nombre not in por_nodo:
            raise ValueError("la procedencia no trae la etapa %s" % nombre)
        entrada = por_nodo[nombre]
        recorte = {
            "esquema": FORMATO_PROCEDENCIA,
            "fuente": FUENTE,
            "ramas": entrada.get("ramas") or [],
            "salida": entrada.get("salida"),
        }
        _lineas, conservado_etapa = verificar_documento(dag, recorte)
        indices[nombre] = dag
        conservados[nombre] = conservado_etapa
        veredictos[nombre] = str(dag.get("veredicto"))
    if set(por_nodo) != set(indices):
        raise ValueError("la procedencia nombra etapas que la red no trae")
    ordenadas = sorted(etapas, key=lambda etapa: (str(etapa["nodo"]), str(etapa["digest_dag"])))
    if etapas != ordenadas:
        raise ValueError("las etapas de la red no estan en orden canonico")
    if nodo not in indices:
        raise ValueError("el nodo final no es una etapa")
    paginas = {nombre: _digest_de_filas(dag.get("pagina")) for nombre, dag in indices.items()}
    for nombre, dag in indices.items():
        if nombre != nodo and dag.get("salida") is not None:
            raise ValueError("solo la etapa final puede declarar salida")

    dependencias: Dict[str, set] = {nombre: set() for nombre in indices}
    for nombre, dag in indices.items():
        for rama in dag.get("ramas") or []:
            origen = rama["recibo"]["origen"]  # type: ignore[index]
            if origen in indices:
                dependencias[nombre].add(origen)
    grado = {nombre: len(dependencias[nombre]) for nombre in indices}
    cola = sorted(nombre for nombre in indices if grado[nombre] == 0)
    visitados: List[str] = []
    while cola:
        actual = cola.pop(0)
        visitados.append(actual)
        for candidato in indices:
            if actual in dependencias[candidato]:
                grado[candidato] -= 1
                if grado[candidato] == 0:
                    cola.append(candidato)
    if len(visitados) != len(indices):
        raise ValueError("la red tiene un ciclo entre etapas")
    alcanzables = {nodo}
    pendientes = [nodo]
    while pendientes:
        actual = pendientes.pop()
        for origen in dependencias[actual]:
            if origen not in alcanzables:
                alcanzables.add(origen)
                pendientes.append(origen)
    if alcanzables != set(indices):
        raise ValueError("la red tiene una etapa que no alimenta al nodo final")

    final = indices[nodo]
    if datos.get("pagina") != final.get("pagina"):
        raise ValueError("la pagina publicada no es la de la etapa final")
    if datos.get("digest_consumidor") != paginas[nodo]:
        raise ValueError("el digest del consumidor no se sigue de la pagina final")

    fronteras: List[Dict[str, object]] = []
    for nombre in sorted(indices):
        dag = indices[nombre]
        etiquetas = _etiquetas_dag(dag.get("ramas") or [])
        for etiqueta, rama in zip(etiquetas, dag.get("ramas") or []):
            origen = rama["recibo"]["origen"]  # type: ignore[index]
            if origen not in indices:
                continue
            esperado = paginas[origen]
            leido = _digesto_origen(rama["recibo"])  # type: ignore[index]
            estado = (
                "sin_medir"
                if not leido
                else "cierra"
                if leido == esperado
                else "rota"
            )
            fronteras.append(
                {
                    "etiqueta": etiqueta,
                    "origen": origen,
                    "destino": nombre,
                    "estado": estado,
                    "esperado": esperado,
                    "leido": leido,
                }
            )
    fronteras.sort(key=lambda f: (str(f["destino"]), str(f["origen"]), str(f["etiqueta"])))
    if datos.get("fronteras") != fronteras:
        raise ValueError("las fronteras de etapa no se siguen de las etapas")

    memo: Dict[str, Tuple[str, ...]] = {}

    def linaje_de(nombre: str) -> Tuple[str, ...]:
        if nombre in memo:
            return memo[nombre]
        if nombre not in indices:
            return (nombre,)
        raices = set()
        for rama in indices[nombre].get("ramas") or []:
            raices.update(linaje_de(rama["recibo"]["origen"]))  # type: ignore[index]
        memo[nombre] = tuple(sorted(raices))
        return memo[nombre]

    linaje = {nombre: list(linaje_de(nombre)) for nombre in indices}
    fuentes = {
        rama["recibo"]["origen"]  # type: ignore[index]
        for dag in indices.values()
        for rama in dag.get("ramas") or []
        if rama["recibo"]["origen"] not in indices  # type: ignore[index]
    }
    fuentes_raiz = sorted(fuentes)
    masa = len(fuentes_raiz)
    masa_ingenua = sum(
        len(linaje_de(rama["recibo"]["origen"]))  # type: ignore[index]
        for rama in final.get("ramas") or []
    )
    if datos.get("linaje") != linaje:
        raise ValueError("el linaje publicado no se sigue de las etapas")
    if datos.get("fuentes_raiz") != fuentes_raiz:
        raise ValueError("las fuentes raiz no se siguen de las etapas")
    if datos.get("masa") != masa or datos.get("masa_ingenua") != masa_ingenua:
        raise ValueError("la masa publicada no se sigue del linaje")
    if datos.get("doble_conteo") != masa_ingenua - masa:
        raise ValueError("el doble conteo no se sigue de la masa")

    digests: Dict[str, set] = {}
    for dag in indices.values():
        for rama in dag.get("ramas") or []:
            origen = rama["recibo"]["origen"]  # type: ignore[index]
            if origen in indices:
                continue
            digesto = _digesto_origen(rama["recibo"])  # type: ignore[index]
            if digesto:
                digests.setdefault(origen, set()).add(digesto)
    contradicciones = [
        {"fuente": fuente, "digests": sorted(valores)}
        for fuente, valores in sorted(digests.items())
        if len(valores) > 1
    ]
    if datos.get("contradicciones") != contradicciones:
        raise ValueError("las contradicciones publicadas no se siguen de las etapas")

    flujo = datos.get("flujo")
    flujo_tipado = datos.get("flujo_tipado")
    if flujo is not None and flujo_tipado is not None:
        raise ValueError("la red declara caudal escalar y tipado a la vez")
    flujo_cierra = flujo is None
    if flujo is not None:
        if not isinstance(flujo, dict):
            raise ValueError("el caudal de la red no es un objeto")
        ramas_flujo = flujo.get("ramas")
        if not isinstance(ramas_flujo, list) or not ramas_flujo:
            raise ValueError("el caudal no declara ramas")
        etiquetas_flujo = []
        total_declarado = 0
        total_entregado = 0
        recomputadas = []
        for rama in ramas_flujo:
            if not isinstance(rama, dict) or not isinstance(rama.get("etiqueta"), str):
                raise ValueError("la rama del caudal no nombra su borde")
            etiqueta = rama["etiqueta"]
            if etiqueta in etiquetas_flujo:
                raise ValueError("el caudal repite el borde %s" % etiqueta)
            etiquetas_flujo.append(etiqueta)
            declarado = _caudal(rama.get("cantidad_declarada"))
            entregado = _caudal(rama.get("cantidad_entregada"))
            if rama.get("delta") != entregado - declarado:
                raise ValueError("el delta del borde %s no se sigue" % etiqueta)
            total_declarado += declarado
            total_entregado += entregado
            recomputadas.append(
                {
                    "etiqueta": etiqueta,
                    "cantidad_declarada": declarado,
                    "cantidad_entregada": entregado,
                    "delta": entregado - declarado,
                }
            )
        if etiquetas_flujo != sorted(etiquetas_flujo):
            raise ValueError("las ramas del caudal no estan en orden canonico")
        activas = sorted(_etiquetas_dag(final.get("ramas") or []))
        if etiquetas_flujo != activas:
            raise ValueError("el caudal no cubre los bordes del nodo final")
        delta = total_entregado - total_declarado
        flujo_cierra = delta == 0 and all(rama["delta"] == 0 for rama in recomputadas)
        if flujo.get("cantidad_declarada") != total_declarado:
            raise ValueError("la cantidad declarada no es la suma de sus ramas")
        if flujo.get("cantidad_entregada") != total_entregado:
            raise ValueError("la cantidad entregada no es la suma de sus ramas")
        if flujo.get("delta_flujo") != delta:
            raise ValueError("el delta del flujo no se sigue de sus ramas")
        if flujo.get("cierra") is not flujo_cierra:
            raise ValueError("la frontera del caudal no se sigue de sus ramas")
        if flujo.get("ramas") != recomputadas:
            raise ValueError("las ramas del caudal no son las declaradas")

    fugas: List[Dict[str, object]] = []
    cortes: List[Dict[str, object]] = []
    obstrucciones: List[Dict[str, object]] = []
    deducidos: List[Dict[str, object]] = []
    intervalos: List[Dict[str, object]] = []
    no_acotadas: List[Dict[str, object]] = []
    integridad: List[Dict[str, object]] = []
    capacidad: List[Dict[str, object]] = []
    testigos: List[Dict[str, object]] = []
    tipado_cierra = flujo_tipado is None
    if flujo_tipado is not None:
        if not isinstance(flujo_tipado, dict):
            raise ValueError("el caudal tipado no es un objeto")
        permitidas = {
            "cantidad_declarada",
            "cantidad_entregada",
            "delta_flujo",
            "cierra",
            "partidas",
            "por_tipo",
            "conversiones",
            "empaques",
            "capacidades",
            "restricciones_compartidas",
            "objetivo",
            "ponderaciones",
            "perturbaciones",
            "dual_entero",
            "perturbaciones_acopladas",
            "dual_cg",
            "perturbaciones_capacidad_balance",
            "dualidad_fuerte",
            "descomposicion_mobius",
            "dualidad_fuerte_rango2",
            "rango_cg_minimal",
            "descomposicion_brecha_cg",
            "gram_ciclos",
            "espectro_gram",
            "congruencia_gram",
            "smith_gram",
            "gram_orientado",
            "hodge_ciclos",
            "cotas_espectrales_gram",
            "hodge_helmholtz",
            "proyector_hodge_foster",
            "cotas_potencia_gram",
            "laplaciano_foster_global",
            "cirugia_kirchhoff",
            "dualidad_matrix_tree",
            "zeta_espectral_laplaciano",
            "zeta_ihara_bass",
            "curvatura_ricci_forman",
            "operador_hashimoto",
            "formula_explicita_ihara",
            "gauss_bonnet_2d",
            "geodesicas_primas_ihara",
            "ecuacion_funcional_ihara",
            "hodge_simplicial_2d",
            "energia_dirichlet_tellegen",
            "capacidad_corte_energia",
            "autonomia_cheeger_modular",
            "sensibilidad_energetica_enlace",
            "centralidad_informacion_red",
            "particion_autonomia_dual",
            "distribucion_contingencia_lodf",
            "metrica_biarmonica_red",
            "amortiguamiento_capacitivo_red",
            "contingencia_doble_woodbury",
            "curvatura_resistencia_devriendt",
            "momentos_espectrales_superiores",
            "metrica_resistencia_foster",
            "tiempos_impacto_kemeny",
            "sensibilidad_kirchhoff_braess",
            "atribucion_energia_kirchhoff",
            "impedancia_multiterminal",
            "cheeger_resistivo_corte",
            "participacion_biarmonica",
            "divergencia_foster_kirchhoff",
            "dualidad_platonicas",
            "arboles_generadores_kirchhoff",
            "invariantes_vieta_espectrales",
            "dualidad_resistiva_planar",
            "impedancia_transferencia_kirchhoff",
            "momentos_newton_girard",
            "euler_resistivo_platonicos",
            "tellegen_ortogonal_ciclo_corte",
            "cota_kirchhoff_conectividad",
            "wiener_kirchhoff_platonicos",
            "shapley_resistivo_foster",
            "sandwich_sturm_conectividad",
            "flujo_thomson_platonicos",
            "kemeny_hitting_commute",
            "sturm_normalizado_cheeger",
            "kemeny_hitting_platonicos",
            "rayleigh_arboles_generadores",
            "tetali_biarmonico",
            "distancia_regular_platonicos",
            "kirchhoff_menor_forests",
            "energia_dirichlet_armonicas",
            "arboles_generadores_platonicos",
            "reduccion_kron_schur",
            "foster_ciclos_ortogonalidad",
            "antipodal_espectral_platonicos",
            "ley_triangulo_kron_arboles",
            "dirichlet_neumann_rayleigh",
            "polinomio_bosques_platonicos",
            "seccion_canonica_kron",
            "testigos_fibra_kron",
            "rango_jacobiano_kron",
            "energia_armonica_schur",
            "curvatura_hiperdual_kron",
            "balance_grados_libertad_kron",
            "identificabilidad_aristas_kron",
            "monotonicidad_rayleigh_schur",
            "espectro_steklov_frontera",
            "certificado_sturm_steklov",
            "matroide_circuitos_kron",
            "invariancia_pesos_primos",
        }
        if not set(flujo_tipado) <= permitidas:
            raise ValueError("el caudal tipado no declara solo sus campos")
        for obligatoria in (
            "cantidad_declarada",
            "cantidad_entregada",
            "delta_flujo",
            "cierra",
            "partidas",
            "por_tipo",
        ):
            if obligatoria not in flujo_tipado:
                raise ValueError("el caudal tipado no declara %s" % obligatoria)
        reglas, grafos = _grafo_de_conversiones(flujo_tipado)
        if reglas:
            if flujo_tipado.get("conversiones") != reglas:
                raise ValueError("las conversiones publicadas no son las declaradas")
        elif "conversiones" in flujo_tipado:
            raise ValueError("el caudal tipado publica una tabla de conversiones vacia")
        partidas = flujo_tipado.get("partidas")
        if not isinstance(partidas, list) or not partidas:
            raise ValueError("el caudal tipado no declara partidas")
        claves: List[Tuple[str, str, str]] = []
        unidades: Dict[str, str] = {}
        recomputadas = []
        acumulado: Dict[Tuple[str, str], List[int]] = {}
        total_declarado = 0
        total_entregado = 0
        for partida in partidas:
            if not isinstance(partida, dict) or set(partida) != {
                "etiqueta",
                "sku",
                "unidad",
                "cantidad_declarada",
                "cantidad_entregada",
                "delta",
                "actor_declarante",
                "actor_receptor",
            }:
                raise ValueError("la partida tipada no declara solo sus campos")
            etiqueta = partida["etiqueta"]
            sku = partida["sku"]
            unidad = partida["unidad"]
            for valor, nombre in ((etiqueta, "borde"), (sku, "sku"), (unidad, "unidad")):
                if not isinstance(valor, str) or not valor.strip():
                    raise ValueError("la partida tipada no nombra su %s" % nombre)
            if etiqueta != etiqueta.strip() or sku != sku.strip() or unidad != unidad.strip():
                raise ValueError("la partida tipada no esta canonizada")
            if unidad != unidad.lower():
                raise ValueError("la unidad de la partida no esta en minusculas")
            if _unidad_terminal(str(sku), str(unidad), grafos) != unidad:
                raise ValueError("la partida tipada no esta en la unidad terminal")
            for campo in ("actor_declarante", "actor_receptor"):
                if not isinstance(partida[campo], str) or partida[campo] != partida[campo].strip():
                    raise ValueError("la procedencia de la partida no es texto canonico")
            declarado = _caudal(partida["cantidad_declarada"])
            entregado = _caudal(partida["cantidad_entregada"])
            if partida["delta"] != entregado - declarado:
                raise ValueError("el delta de la partida %s no se sigue" % etiqueta)
            clave = (etiqueta, sku, unidad)
            if clave in claves:
                raise ValueError("el caudal tipado repite la partida %s/%s" % (sku, unidad))
            claves.append(clave)
            previa = unidades.setdefault(sku, unidad)
            if previa != unidad:
                raise ValueError("el SKU %s mezcla unidades incompatibles" % sku)
            montos = acumulado.setdefault((sku, unidad), [0, 0])
            montos[0] += declarado
            montos[1] += entregado
            total_declarado += declarado
            total_entregado += entregado
            recomputadas.append(
                {
                    "etiqueta": etiqueta,
                    "sku": sku,
                    "unidad": unidad,
                    "cantidad_declarada": declarado,
                    "cantidad_entregada": entregado,
                    "delta": entregado - declarado,
                    "actor_declarante": partida["actor_declarante"],
                    "actor_receptor": partida["actor_receptor"],
                }
            )
        if claves != sorted(claves):
            raise ValueError("las partidas tipadas no estan en orden canonico")
        por_tipo = [
            {
                "sku": sku,
                "unidad": unidad,
                "cantidad_declarada": montos[0],
                "cantidad_entregada": montos[1],
                "delta_flujo": montos[1] - montos[0],
                "cierra": montos[1] == montos[0],
            }
            for (sku, unidad), montos in sorted(acumulado.items())
        ]
        etiquetas_tipadas = sorted({partida["etiqueta"] for partida in recomputadas})
        etiquetas_red = sorted({etiqueta for etiqueta, _o, _d in _aristas_de_red(indices)})
        if any(etiqueta not in etiquetas_red for etiqueta in etiquetas_tipadas):
            raise ValueError("el caudal tipado nombra bordes que la red no tiene")
        activas = sorted(_etiquetas_dag(final.get("ramas") or []))
        if any(etiqueta not in etiquetas_tipadas for etiqueta in activas):
            raise ValueError("el caudal tipado no cubre los bordes del nodo final")
        delta = total_entregado - total_declarado
        tipado_cierra = all(partida["delta"] == 0 for partida in recomputadas)
        if flujo_tipado.get("cantidad_declarada") != total_declarado:
            raise ValueError("la cantidad tipada declarada no es la suma de sus partidas")
        if flujo_tipado.get("cantidad_entregada") != total_entregado:
            raise ValueError("la cantidad tipada entregada no es la suma de sus partidas")
        if flujo_tipado.get("delta_flujo") != delta:
            raise ValueError("el delta tipado no se sigue de sus partidas")
        if flujo_tipado.get("cierra") is not tipado_cierra:
            raise ValueError("la frontera tipada no se sigue de sus partidas")
        if flujo_tipado.get("partidas") != recomputadas:
            raise ValueError("las partidas tipadas no son las declaradas")
        if flujo_tipado.get("por_tipo") != por_tipo:
            raise ValueError("las fibras (sku, unidad) no se siguen de las partidas")

        # Anillo 11: empaques heterogeneos y techos por arista. Son metadatos
        # declarados (no se derivan de las etapas) pero deben ser canonicos,
        # enteros positivos y nombrar bordes de la red.
        empaques_declarados = flujo_tipado.get("empaques", [])
        if not isinstance(empaques_declarados, list):
            raise ValueError("los empaques del caudal no son una lista")
        if "empaques" in flujo_tipado and not empaques_declarados:
            raise ValueError("el caudal tipado publica una tabla de empaques vacia")
        empaques_map: Dict[Tuple[str, str, str], int] = {}
        orden_empaques = []
        for empaque in empaques_declarados:
            if not isinstance(empaque, dict) or set(empaque) != {
                "etiqueta",
                "sku",
                "unidad",
                "factor_entero",
            }:
                raise ValueError("el empaque de arista no declara solo sus campos")
            etiqueta = empaque["etiqueta"]
            sku = empaque["sku"]
            unidad = empaque["unidad"]
            for valor, nombre in ((etiqueta, "borde"), (sku, "sku"), (unidad, "unidad")):
                if not isinstance(valor, str) or not valor.strip():
                    raise ValueError("el empaque no nombra su %s" % nombre)
            if etiqueta != etiqueta.strip() or sku != sku.strip() or unidad != unidad.strip():
                raise ValueError("el empaque no esta canonizado")
            if unidad != unidad.lower():
                raise ValueError("la unidad del empaque no esta en minusculas")
            factor = empaque["factor_entero"]
            if isinstance(factor, bool) or not isinstance(factor, int) or factor <= 0:
                raise ValueError("el factor del empaque no es un entero positivo")
            if etiqueta not in etiquetas_red:
                raise ValueError("el empaque nombra un borde que la red no tiene")
            clave = (etiqueta, sku, unidad)
            if clave in empaques_map:
                raise ValueError("el caudal tipado declara dos empaques para un borde")
            empaques_map[clave] = factor
            orden_empaques.append((etiqueta, sku, unidad, factor))
        if orden_empaques != sorted(orden_empaques):
            raise ValueError("los empaques no estan en orden canonico")

        capacidades_declaradas = flujo_tipado.get("capacidades", [])
        if not isinstance(capacidades_declaradas, list):
            raise ValueError("las capacidades del caudal no son una lista")
        if "capacidades" in flujo_tipado and not capacidades_declaradas:
            raise ValueError("el caudal tipado publica una tabla de capacidades vacia")
        capacidades_map: Dict[Tuple[str, str, str], Tuple[int, object]] = {}
        orden_capacidades = []
        for capacidad in capacidades_declaradas:
            if not isinstance(capacidad, dict):
                raise ValueError("la capacidad de arista no es un objeto")
            permitidas = {
                "etiqueta",
                "sku",
                "unidad",
                "capacidad_maxima",
                "capacidad_minima",
            }
            if not {"etiqueta", "sku", "unidad", "capacidad_maxima"} <= set(capacidad):
                raise ValueError("la capacidad de arista no declara sus campos")
            if not set(capacidad) <= permitidas:
                raise ValueError("la capacidad de arista declara campos de mas")
            etiqueta = capacidad["etiqueta"]
            sku = capacidad["sku"]
            unidad = capacidad["unidad"]
            for valor, nombre in ((etiqueta, "borde"), (sku, "sku"), (unidad, "unidad")):
                if not isinstance(valor, str) or not valor.strip():
                    raise ValueError("la capacidad no nombra su %s" % nombre)
            if etiqueta != etiqueta.strip() or sku != sku.strip() or unidad != unidad.strip():
                raise ValueError("la capacidad no esta canonizada")
            if unidad != unidad.lower():
                raise ValueError("la unidad de la capacidad no esta en minusculas")
            techo = capacidad["capacidad_maxima"]
            if techo is not None:
                if isinstance(techo, bool) or not isinstance(techo, int) or techo <= 0:
                    raise ValueError("la capacidad no es un entero positivo")
            piso = capacidad.get("capacidad_minima", 0)
            if isinstance(piso, bool) or not isinstance(piso, int) or piso < 0:
                raise ValueError("el piso de capacidad no es un entero no negativo")
            if techo is None and piso == 0:
                raise ValueError("la capacidad no declara ni piso ni techo")
            if techo is not None and piso > techo:
                raise ValueError("el piso de capacidad supera el techo")
            if etiqueta not in etiquetas_red:
                raise ValueError("la capacidad nombra un borde que la red no tiene")
            clave = (etiqueta, sku, unidad)
            if clave in capacidades_map:
                raise ValueError("el caudal tipado declara dos capacidades para un borde")
            capacidades_map[clave] = (piso, techo)
            orden_capacidades.append(
                (etiqueta, sku, unidad, -1 if techo is None else techo, piso)
            )
        if orden_capacidades != sorted(orden_capacidades):
            raise ValueError("las capacidades no estan en orden canonico")

        # Anillo 13: capacidades compartidas `C x <= capacidad` por fibra.
        compartidas_declaradas = flujo_tipado.get("restricciones_compartidas", [])
        if not isinstance(compartidas_declaradas, list):
            raise ValueError("las restricciones compartidas del caudal no son una lista")
        if "restricciones_compartidas" in flujo_tipado and not compartidas_declaradas:
            raise ValueError(
                "el caudal tipado publica una tabla de restricciones compartidas vacia"
            )
        compartidas_red: List[Dict[str, object]] = []
        orden_compartidas = []
        etiquetas_compartidas = set()
        for restriccion in compartidas_declaradas:
            if not isinstance(restriccion, dict):
                raise ValueError("la restriccion compartida no es un objeto")
            permitidas = {
                "etiqueta",
                "sku",
                "unidad",
                "bordes",
                "coeficientes",
                "capacidad",
            }
            if set(restriccion) != permitidas:
                raise ValueError("la restriccion compartida no declara solo sus campos")
            etiqueta_c = restriccion["etiqueta"]
            sku_c = restriccion["sku"]
            unidad_c = restriccion["unidad"]
            for valor, nombre in (
                (etiqueta_c, "etiqueta"),
                (sku_c, "sku"),
                (unidad_c, "unidad"),
            ):
                if not isinstance(valor, str) or not valor.strip():
                    raise ValueError("la restriccion compartida no nombra su %s" % nombre)
            if (
                etiqueta_c != etiqueta_c.strip()
                or sku_c != sku_c.strip()
                or unidad_c != unidad_c.strip()
            ):
                raise ValueError("la restriccion compartida no esta canonizada")
            if unidad_c != unidad_c.lower():
                raise ValueError("la unidad de la restriccion compartida no esta en minusculas")
            if etiqueta_c in etiquetas_compartidas:
                raise ValueError("el caudal tipado declara dos restricciones con la misma etiqueta")
            etiquetas_compartidas.add(etiqueta_c)
            bordes_c = restriccion["bordes"]
            coeficientes_c = restriccion["coeficientes"]
            if not isinstance(bordes_c, list) or not bordes_c:
                raise ValueError("la restriccion compartida no liga ningun borde")
            if not isinstance(coeficientes_c, list) or len(coeficientes_c) != len(bordes_c):
                raise ValueError(
                    "la restriccion compartida no tiene un coeficiente por borde"
                )
            if len(set(bordes_c)) != len(bordes_c):
                raise ValueError("la restriccion compartida repite un borde")
            if bordes_c != sorted(bordes_c):
                raise ValueError("los bordes de la restriccion compartida no estan ordenados")
            for borde in bordes_c:
                if not isinstance(borde, str) or not borde.strip():
                    raise ValueError("la restriccion compartida no nombra un borde")
                if borde not in etiquetas_red:
                    raise ValueError("la restriccion compartida nombra un borde que la red no tiene")
            for coeficiente in coeficientes_c:
                if (
                    isinstance(coeficiente, bool)
                    or not isinstance(coeficiente, int)
                    or coeficiente <= 0
                ):
                    raise ValueError(
                        "el coeficiente de la restriccion compartida no es un entero positivo"
                    )
            capacidad_c = restriccion["capacidad"]
            if (
                isinstance(capacidad_c, bool)
                or not isinstance(capacidad_c, int)
                or capacidad_c <= 0
            ):
                raise ValueError(
                    "la capacidad de la restriccion compartida no es un entero positivo"
                )
            compartidas_red.append(
                {
                    "etiqueta": etiqueta_c,
                    "sku": sku_c,
                    "unidad": unidad_c,
                    "bordes": list(bordes_c),
                    "coeficientes": list(coeficientes_c),
                    "capacidad": capacidad_c,
                }
            )
            orden_compartidas.append(
                (etiqueta_c, sku_c, unidad_c, tuple(bordes_c))
            )
        if orden_compartidas != sorted(orden_compartidas):
            raise ValueError("las restricciones compartidas no estan en orden canonico")

        objetivo_red: Optional[Dict[str, object]] = None
        if "objetivo" in flujo_tipado:
            crudo_objetivo = flujo_tipado["objetivo"]
            if not isinstance(crudo_objetivo, dict):
                raise ValueError("el objetivo del caudal no es un objeto")
            if set(crudo_objetivo) != {"sentido", "pesos"}:
                raise ValueError("el objetivo del caudal no declara solo sus campos")
            sentido_red = crudo_objetivo["sentido"]
            if sentido_red not in ("minimizar", "maximizar"):
                raise ValueError("el sentido del objetivo no es minimizar ni maximizar")
            crudos_pesos = crudo_objetivo["pesos"]
            if not isinstance(crudos_pesos, list) or not crudos_pesos:
                raise ValueError("el objetivo no declara ningun peso")
            pares_objetivo: List[Tuple[str, int]] = []
            for crudo_peso in crudos_pesos:
                if (
                    not isinstance(crudo_peso, list)
                    or len(crudo_peso) != 2
                    or not isinstance(crudo_peso[0], str)
                ):
                    raise ValueError("el peso del objetivo no es un par etiqueta/peso")
                etiqueta_peso = crudo_peso[0]
                peso = crudo_peso[1]
                if (
                    isinstance(peso, bool)
                    or not isinstance(peso, int)
                    or not etiqueta_peso.strip()
                ):
                    raise ValueError("el peso del objetivo no es un entero")
                if etiqueta_peso != etiqueta_peso.strip():
                    raise ValueError("el borde del objetivo no esta canonizado")
                if etiqueta_peso not in etiquetas_red:
                    raise ValueError("el objetivo nombra un borde que la red no tiene")
                pares_objetivo.append((etiqueta_peso, peso))
            if len({etiqueta for etiqueta, _peso in pares_objetivo}) != len(
                pares_objetivo
            ):
                raise ValueError("el objetivo repite un borde")
            if pares_objetivo != sorted(pares_objetivo):
                raise ValueError("los pesos del objetivo no estan en orden canonico")
            objetivo_red = {
                "sentido": sentido_red,
                "pesos": [[etiqueta, peso] for etiqueta, peso in pares_objetivo],
            }

        ponderaciones_red: List[Dict[str, object]] = []
        if "ponderaciones" in flujo_tipado:
            crudas_ponderaciones = flujo_tipado["ponderaciones"]
            if not isinstance(crudas_ponderaciones, list) or not crudas_ponderaciones:
                raise ValueError("las ponderaciones no declaran ninguna entrada")
            etiquetas_ponderadas: List[str] = []
            for crudo in crudas_ponderaciones:
                if (
                    not isinstance(crudo, dict)
                    or set(crudo) != {"etiqueta", "peso"}
                    or not isinstance(crudo.get("etiqueta"), str)
                ):
                    raise ValueError("la ponderacion no declara solo etiqueta/peso")
                etiqueta_p = crudo["etiqueta"]
                peso_p = crudo["peso"]
                if not etiqueta_p.strip() or etiqueta_p != etiqueta_p.strip():
                    raise ValueError("el vertice de la ponderacion no esta canonizado")
                if etiqueta_p not in indices:
                    raise ValueError("la ponderacion nombra un vertice que la red no tiene")
                if (
                    isinstance(peso_p, bool)
                    or not isinstance(peso_p, int)
                    or peso_p < 1
                ):
                    raise ValueError("el peso de la reparacion no es un entero positivo")
                etiquetas_ponderadas.append(etiqueta_p)
                ponderaciones_red.append({"etiqueta": etiqueta_p, "peso": peso_p})
            if len(set(etiquetas_ponderadas)) != len(etiquetas_ponderadas):
                raise ValueError("las ponderaciones repiten un vertice")
            if etiquetas_ponderadas != sorted(etiquetas_ponderadas):
                raise ValueError("las ponderaciones no estan en orden canonico")

        perturbaciones_red: List[Dict[str, object]] = []
        if "perturbaciones" in flujo_tipado:
            crudas_perturbaciones = flujo_tipado["perturbaciones"]
            if not isinstance(crudas_perturbaciones, list) or not crudas_perturbaciones:
                raise ValueError("las perturbaciones no declaran ninguna entrada")
            claves_perturbacion: List[Tuple[str, int]] = []
            for crudo in crudas_perturbaciones:
                if (
                    not isinstance(crudo, dict)
                    or set(crudo) != {"vertice", "direccion"}
                    or not isinstance(crudo.get("vertice"), str)
                ):
                    raise ValueError("la perturbacion no declara solo vertice/direccion")
                vertice_p = crudo["vertice"]
                direccion_p = crudo["direccion"]
                if not vertice_p.strip() or vertice_p != vertice_p.strip():
                    raise ValueError("el vertice de la perturbacion no esta canonizado")
                if vertice_p not in indices:
                    raise ValueError("la perturbacion nombra un vertice que la red no tiene")
                if (
                    isinstance(direccion_p, bool)
                    or not isinstance(direccion_p, int)
                    or direccion_p == 0
                ):
                    raise ValueError("la direccion de la perturbacion no es un entero no nulo")
                claves_perturbacion.append((vertice_p, direccion_p))
                perturbaciones_red.append(
                    {"vertice": vertice_p, "direccion": direccion_p}
                )
            if len(set(claves_perturbacion)) != len(claves_perturbacion):
                raise ValueError("las perturbaciones repiten una entrada")
            if claves_perturbacion != sorted(claves_perturbacion):
                raise ValueError("las perturbaciones no estan en orden canonico")

        dual_red = flujo_tipado.get("dual_entero", False)
        if not isinstance(dual_red, bool):
            raise ValueError("el dual entero del caudal no es un booleano")

        acopladas_red: List[Dict[str, object]] = []
        if "perturbaciones_acopladas" in flujo_tipado:
            crudas_acopladas = flujo_tipado["perturbaciones_acopladas"]
            if not isinstance(crudas_acopladas, list) or not crudas_acopladas:
                raise ValueError(
                    "las perturbaciones acopladas no declaran ninguna entrada"
                )
            claves_acopladas: List[Tuple[str, int, str, int]] = []
            for crudo in crudas_acopladas:
                if not isinstance(crudo, dict) or set(crudo) != {
                    "primera",
                    "segunda",
                }:
                    raise ValueError(
                        "la perturbacion acoplada no declara solo primera/segunda"
                    )
                componentes: List[Dict[str, object]] = []
                claves_componente: List[Tuple[str, int]] = []
                for clave in ("primera", "segunda"):
                    componente = crudo[clave]
                    if (
                        not isinstance(componente, dict)
                        or set(componente) != {"vertice", "direccion"}
                        or not isinstance(componente.get("vertice"), str)
                    ):
                        raise ValueError(
                            "la componente acoplada no declara solo vertice/direccion"
                        )
                    vertice_a = componente["vertice"]
                    direccion_a = componente["direccion"]
                    if not vertice_a.strip() or vertice_a != vertice_a.strip():
                        raise ValueError(
                            "el vertice de la acoplada no esta canonizado"
                        )
                    if vertice_a not in indices:
                        raise ValueError(
                            "la acoplada nombra un vertice que la red no tiene"
                        )
                    if (
                        isinstance(direccion_a, bool)
                        or not isinstance(direccion_a, int)
                        or direccion_a == 0
                    ):
                        raise ValueError(
                            "la direccion de la acoplada no es un entero no nulo"
                        )
                    componentes.append(
                        {"vertice": vertice_a, "direccion": direccion_a}
                    )
                    claves_componente.append((vertice_a, direccion_a))
                primera_clave, segunda_clave = claves_componente
                if primera_clave == segunda_clave:
                    raise ValueError("la perturbacion acoplada repite la componente")
                claves_acopladas.append(
                    (primera_clave[0], primera_clave[1], segunda_clave[0], segunda_clave[1])
                )
                acopladas_red.append(
                    {"primera": componentes[0], "segunda": componentes[1]}
                )
            if len(set(claves_acopladas)) != len(claves_acopladas):
                raise ValueError("las perturbaciones acopladas repiten una entrada")
            if claves_acopladas != sorted(claves_acopladas):
                raise ValueError(
                    "las perturbaciones acopladas no estan en orden canonico"
                )

        dual_cg_red = flujo_tipado.get("dual_cg", False)
        if not isinstance(dual_cg_red, bool):
            raise ValueError("el dual CG del caudal no es un booleano")

        dualidad_fuerte_red = flujo_tipado.get("dualidad_fuerte", False)
        if not isinstance(dualidad_fuerte_red, bool):
            raise ValueError("la dualidad fuerte del caudal no es un booleano")

        descomposicion_mobius_red = flujo_tipado.get(
            "descomposicion_mobius", False
        )
        if not isinstance(descomposicion_mobius_red, bool):
            raise ValueError(
                "la descomposicion de Mobius del caudal no es un booleano"
            )

        dualidad_fuerte_rango2_red = flujo_tipado.get(
            "dualidad_fuerte_rango2", False
        )
        if not isinstance(dualidad_fuerte_rango2_red, bool):
            raise ValueError(
                "la dualidad fuerte de rango 2 del caudal no es un booleano"
            )

        rango_cg_minimal_red = flujo_tipado.get("rango_cg_minimal", False)
        if not isinstance(rango_cg_minimal_red, bool):
            raise ValueError(
                "el rango CG minimal del caudal no es un booleano"
            )

        descomposicion_brecha_cg_red = flujo_tipado.get(
            "descomposicion_brecha_cg", False
        )
        if not isinstance(descomposicion_brecha_cg_red, bool):
            raise ValueError(
                "la descomposicion de brecha CG del caudal no es un booleano"
            )
        if descomposicion_brecha_cg_red and not rango_cg_minimal_red:
            raise ValueError(
                "la descomposicion de brecha CG exige el rango CG minimal"
            )

        gram_ciclos_red = flujo_tipado.get("gram_ciclos", False)
        if not isinstance(gram_ciclos_red, bool):
            raise ValueError("el gram de ciclos del caudal no es un booleano")
        if gram_ciclos_red and not descomposicion_mobius_red:
            raise ValueError(
                "el gram de ciclos exige la descomposicion de Mobius"
            )
        espectro_gram_red = flujo_tipado.get("espectro_gram", False)
        if not isinstance(espectro_gram_red, bool):
            raise ValueError("el espectro del gram del caudal no es un booleano")
        if espectro_gram_red and not gram_ciclos_red:
            raise ValueError("el espectro del gram exige el gram de ciclos")
        congruencia_gram_red = flujo_tipado.get("congruencia_gram", False)
        if not isinstance(congruencia_gram_red, bool):
            raise ValueError("la congruencia del gram no es un booleano")
        if congruencia_gram_red and not gram_ciclos_red:
            raise ValueError("la congruencia del gram exige el gram de ciclos")
        smith_gram_red = flujo_tipado.get("smith_gram", False)
        if not isinstance(smith_gram_red, bool):
            raise ValueError("los invariantes de Smith no son un booleano")
        if smith_gram_red and not gram_ciclos_red:
            raise ValueError(
                "los invariantes de Smith exigen el gram de ciclos"
            )
        gram_orientado_red = flujo_tipado.get("gram_orientado", False)
        if not isinstance(gram_orientado_red, bool):
            raise ValueError("el gram orientado del caudal no es un booleano")
        if gram_orientado_red and not gram_ciclos_red:
            raise ValueError("el gram orientado exige el gram de ciclos")
        hodge_ciclos_red = flujo_tipado.get("hodge_ciclos", False)
        if not isinstance(hodge_ciclos_red, bool):
            raise ValueError("la energia de Hodge del caudal no es un booleano")
        if hodge_ciclos_red and not gram_orientado_red:
            raise ValueError("la energia de Hodge exige el gram orientado")
        cotas_espectrales_gram_red = flujo_tipado.get(
            "cotas_espectrales_gram", False
        )
        if not isinstance(cotas_espectrales_gram_red, bool):
            raise ValueError(
                "las cotas espectrales del caudal no son un booleano"
            )
        if cotas_espectrales_gram_red and not hodge_ciclos_red:
            raise ValueError(
                "las cotas espectrales exigen la energia de Hodge"
            )
        hodge_helmholtz_red = flujo_tipado.get("hodge_helmholtz", False)
        if not isinstance(hodge_helmholtz_red, bool):
            raise ValueError(
                "la descomposicion de Hodge-Helmholtz no es un booleano"
            )
        if hodge_helmholtz_red and not cotas_espectrales_gram_red:
            raise ValueError(
                "la descomposicion de Hodge-Helmholtz exige las cotas espectrales"
            )
        proyector_hodge_foster_red = flujo_tipado.get(
            "proyector_hodge_foster", False
        )
        if not isinstance(proyector_hodge_foster_red, bool):
            raise ValueError("el proyector de Hodge-Foster no es un booleano")
        if proyector_hodge_foster_red and not hodge_helmholtz_red:
            raise ValueError(
                "el proyector de Hodge-Foster exige Hodge-Helmholtz"
            )
        cotas_potencia_gram_red = flujo_tipado.get(
            "cotas_potencia_gram", False
        )
        if not isinstance(cotas_potencia_gram_red, bool):
            raise ValueError("las cotas de potencia no son un booleano")
        if cotas_potencia_gram_red and not proyector_hodge_foster_red:
            raise ValueError(
                "las cotas de potencia exigen el proyector de Hodge-Foster"
            )
        laplaciano_foster_global_red = flujo_tipado.get(
            "laplaciano_foster_global", False
        )
        if not isinstance(laplaciano_foster_global_red, bool):
            raise ValueError("el laplaciano global no es un booleano")
        if laplaciano_foster_global_red and not cotas_potencia_gram_red:
            raise ValueError(
                "el laplaciano global exige las cotas de potencia"
            )
        cirugia_kirchhoff_red = flujo_tipado.get("cirugia_kirchhoff", False)
        if not isinstance(cirugia_kirchhoff_red, bool):
            raise ValueError("la cirugia de Kirchhoff no es un booleano")
        if cirugia_kirchhoff_red and not laplaciano_foster_global_red:
            raise ValueError(
                "la cirugia de Kirchhoff exige el laplaciano global"
            )
        dualidad_matrix_tree_red = flujo_tipado.get(
            "dualidad_matrix_tree", False
        )
        if not isinstance(dualidad_matrix_tree_red, bool):
            raise ValueError("la dualidad nodal-ciclica no es un booleano")
        if dualidad_matrix_tree_red and not cirugia_kirchhoff_red:
            raise ValueError(
                "la dualidad nodal-ciclica exige la cirugia de Kirchhoff"
            )
        zeta_espectral_laplaciano_red = flujo_tipado.get(
            "zeta_espectral_laplaciano", False
        )
        if not isinstance(zeta_espectral_laplaciano_red, bool):
            raise ValueError("la zeta espectral no es un booleano")
        if zeta_espectral_laplaciano_red and not dualidad_matrix_tree_red:
            raise ValueError(
                "la zeta espectral exige la dualidad nodal-ciclica"
            )
        zeta_ihara_bass_red = flujo_tipado.get("zeta_ihara_bass", False)
        if not isinstance(zeta_ihara_bass_red, bool):
            raise ValueError("la zeta de Ihara-Bass no es un booleano")
        if zeta_ihara_bass_red and not zeta_espectral_laplaciano_red:
            raise ValueError(
                "la zeta de Ihara-Bass exige la zeta espectral"
            )
        curvatura_ricci_forman_red = flujo_tipado.get(
            "curvatura_ricci_forman", False
        )
        if not isinstance(curvatura_ricci_forman_red, bool):
            raise ValueError("la curvatura de Ricci-Forman no es un booleano")
        if curvatura_ricci_forman_red and not zeta_ihara_bass_red:
            raise ValueError(
                "la curvatura de Ricci-Forman exige la zeta de Ihara-Bass"
            )
        operador_hashimoto_red = flujo_tipado.get(
            "operador_hashimoto", False
        )
        if not isinstance(operador_hashimoto_red, bool):
            raise ValueError("el operador de Hashimoto no es un booleano")
        if operador_hashimoto_red and not curvatura_ricci_forman_red:
            raise ValueError(
                "el operador de Hashimoto exige la curvatura de Ricci-Forman"
            )
        formula_explicita_ihara_red = flujo_tipado.get(
            "formula_explicita_ihara", False
        )
        if not isinstance(formula_explicita_ihara_red, bool):
            raise ValueError(
                "la formula explicita de Ihara no es un booleano"
            )
        if formula_explicita_ihara_red and not operador_hashimoto_red:
            raise ValueError(
                "la formula explicita de Ihara exige el operador de Hashimoto"
            )
        gauss_bonnet_2d_red = flujo_tipado.get("gauss_bonnet_2d", False)
        if not isinstance(gauss_bonnet_2d_red, bool):
            raise ValueError(
                "la curvatura de Gauss-Bonnet no es un booleano"
            )
        if gauss_bonnet_2d_red and not formula_explicita_ihara_red:
            raise ValueError(
                "la curvatura de Gauss-Bonnet exige la formula explicita"
            )
        geodesicas_primas_ihara_red = flujo_tipado.get(
            "geodesicas_primas_ihara", False
        )
        if not isinstance(geodesicas_primas_ihara_red, bool):
            raise ValueError(
                "las geodesicas primas de Ihara no son un booleano"
            )
        if geodesicas_primas_ihara_red and not gauss_bonnet_2d_red:
            raise ValueError(
                "las geodesicas primas de Ihara exigen Gauss-Bonnet"
            )
        ecuacion_funcional_ihara_red = flujo_tipado.get(
            "ecuacion_funcional_ihara", False
        )
        if not isinstance(ecuacion_funcional_ihara_red, bool):
            raise ValueError(
                "la ecuacion funcional de Ihara no es un booleano"
            )
        if (
            ecuacion_funcional_ihara_red
            and not geodesicas_primas_ihara_red
        ):
            raise ValueError(
                "la ecuacion funcional de Ihara exige las geodesicas primas"
            )
        hodge_simplicial_2d_red = flujo_tipado.get(
            "hodge_simplicial_2d", False
        )
        if not isinstance(hodge_simplicial_2d_red, bool):
            raise ValueError("el Hodge simplicial 2D no es un booleano")
        if hodge_simplicial_2d_red and not ecuacion_funcional_ihara_red:
            raise ValueError(
                "el Hodge simplicial 2D exige la ecuacion funcional"
            )
        energia_dirichlet_tellegen_red = flujo_tipado.get(
            "energia_dirichlet_tellegen", False
        )
        if not isinstance(energia_dirichlet_tellegen_red, bool):
            raise ValueError("la energia de Dirichlet-Tellegen no es un booleano")
        if energia_dirichlet_tellegen_red and not hodge_simplicial_2d_red:
            raise ValueError(
                "la energia de Dirichlet-Tellegen exige el Hodge simplicial"
            )
        capacidad_corte_energia_red = flujo_tipado.get(
            "capacidad_corte_energia", False
        )
        if not isinstance(capacidad_corte_energia_red, bool):
            raise ValueError("la capacidad de corte no es un booleano")
        if (
            capacidad_corte_energia_red
            and not energia_dirichlet_tellegen_red
        ):
            raise ValueError(
                "la capacidad de corte exige la energia de Dirichlet-Tellegen"
            )
        autonomia_cheeger_modular_red = flujo_tipado.get(
            "autonomia_cheeger_modular", False
        )
        if not isinstance(autonomia_cheeger_modular_red, bool):
            raise ValueError("la autonomia de Cheeger no es un booleano")
        if (
            autonomia_cheeger_modular_red
            and not capacidad_corte_energia_red
        ):
            raise ValueError(
                "la autonomia de Cheeger exige la capacidad de corte"
            )
        sensibilidad_energetica_enlace_red = flujo_tipado.get(
            "sensibilidad_energetica_enlace", False
        )
        if not isinstance(sensibilidad_energetica_enlace_red, bool):
            raise ValueError(
                "la sensibilidad energetica del enlace no es un booleano"
            )
        if (
            sensibilidad_energetica_enlace_red
            and not autonomia_cheeger_modular_red
        ):
            raise ValueError(
                "la sensibilidad energetica exige la autonomia de Cheeger"
            )
        centralidad_informacion_red_red = flujo_tipado.get(
            "centralidad_informacion_red", False
        )
        if not isinstance(centralidad_informacion_red_red, bool):
            raise ValueError(
                "la centralidad de informacion no es un booleano"
            )
        if (
            centralidad_informacion_red_red
            and not sensibilidad_energetica_enlace_red
        ):
            raise ValueError(
                "la centralidad de informacion exige la sensibilidad energetica"
            )
        particion_autonomia_dual_red = flujo_tipado.get(
            "particion_autonomia_dual", False
        )
        if not isinstance(particion_autonomia_dual_red, bool):
            raise ValueError(
                "la particion de autonomia dual no es un booleano"
            )
        if (
            particion_autonomia_dual_red
            and not centralidad_informacion_red_red
        ):
            raise ValueError(
                "la particion de autonomia dual exige la centralidad de informacion"
            )
        distribucion_contingencia_lodf_red = flujo_tipado.get(
            "distribucion_contingencia_lodf", False
        )
        if not isinstance(distribucion_contingencia_lodf_red, bool):
            raise ValueError(
                "la distribucion de contingencia no es un booleano"
            )
        if (
            distribucion_contingencia_lodf_red
            and not particion_autonomia_dual_red
        ):
            raise ValueError(
                "la distribucion de contingencia exige la particion de autonomia dual"
            )
        metrica_biarmonica_red_red = flujo_tipado.get(
            "metrica_biarmonica_red", False
        )
        if not isinstance(metrica_biarmonica_red_red, bool):
            raise ValueError("la metrica biarmonica no es un booleano")
        if (
            metrica_biarmonica_red_red
            and not distribucion_contingencia_lodf_red
        ):
            raise ValueError(
                "la metrica biarmonica exige la distribucion de contingencia"
            )
        amortiguamiento_capacitivo_red_red = flujo_tipado.get(
            "amortiguamiento_capacitivo_red", False
        )
        if not isinstance(amortiguamiento_capacitivo_red_red, bool):
            raise ValueError(
                "el amortiguamiento capacitivo no es un booleano"
            )
        if (
            amortiguamiento_capacitivo_red_red
            and not metrica_biarmonica_red_red
        ):
            raise ValueError(
                "el amortiguamiento capacitivo exige la metrica biarmonica"
            )
        contingencia_doble_woodbury_red = flujo_tipado.get(
            "contingencia_doble_woodbury", False
        )
        if not isinstance(contingencia_doble_woodbury_red, bool):
            raise ValueError(
                "la contingencia doble no es un booleano"
            )
        if (
            contingencia_doble_woodbury_red
            and not amortiguamiento_capacitivo_red_red
        ):
            raise ValueError(
                "la contingencia doble exige el amortiguamiento capacitivo"
            )
        curvatura_resistencia_devriendt_red = flujo_tipado.get(
            "curvatura_resistencia_devriendt", False
        )
        if not isinstance(curvatura_resistencia_devriendt_red, bool):
            raise ValueError(
                "la curvatura de resistencia no es un booleano"
            )
        if (
            curvatura_resistencia_devriendt_red
            and not contingencia_doble_woodbury_red
        ):
            raise ValueError(
                "la curvatura de resistencia exige la contingencia doble"
            )
        momentos_espectrales_superiores_red = flujo_tipado.get(
            "momentos_espectrales_superiores", False
        )
        if not isinstance(momentos_espectrales_superiores_red, bool):
            raise ValueError(
                "los momentos espectrales no son un booleano"
            )
        if (
            momentos_espectrales_superiores_red
            and not curvatura_resistencia_devriendt_red
        ):
            raise ValueError(
                "los momentos espectrales exigen la curvatura de resistencia"
            )
        metrica_resistencia_foster_red = flujo_tipado.get(
            "metrica_resistencia_foster", False
        )
        if not isinstance(metrica_resistencia_foster_red, bool):
            raise ValueError(
                "la metrica de Foster no es un booleano"
            )
        if (
            metrica_resistencia_foster_red
            and not momentos_espectrales_superiores_red
        ):
            raise ValueError(
                "la metrica de Foster exige los momentos espectrales"
            )
        tiempos_impacto_kemeny_red = flujo_tipado.get(
            "tiempos_impacto_kemeny", False
        )
        if not isinstance(tiempos_impacto_kemeny_red, bool):
            raise ValueError(
                "los tiempos de impacto no son un booleano"
            )
        if (
            tiempos_impacto_kemeny_red
            and not metrica_resistencia_foster_red
        ):
            raise ValueError(
                "los tiempos de impacto exigen la metrica de Foster"
            )
        sensibilidad_kirchhoff_braess_red = flujo_tipado.get(
            "sensibilidad_kirchhoff_braess", False
        )
        if not isinstance(sensibilidad_kirchhoff_braess_red, bool):
            raise ValueError(
                "la sensibilidad de Kirchhoff no es un booleano"
            )
        if (
            sensibilidad_kirchhoff_braess_red
            and not tiempos_impacto_kemeny_red
        ):
            raise ValueError(
                "la sensibilidad de Kirchhoff exige los tiempos de impacto"
            )
        atribucion_energia_kirchhoff_red = flujo_tipado.get(
            "atribucion_energia_kirchhoff", False
        )
        if not isinstance(atribucion_energia_kirchhoff_red, bool):
            raise ValueError(
                "la atribucion de energia de Kirchhoff no es un booleano"
            )
        if (
            atribucion_energia_kirchhoff_red
            and not sensibilidad_kirchhoff_braess_red
        ):
            raise ValueError(
                "la atribucion de energia exige la sensibilidad de Kirchhoff"
            )
        impedancia_multiterminal_red = flujo_tipado.get(
            "impedancia_multiterminal", False
        )
        if not isinstance(impedancia_multiterminal_red, bool):
            raise ValueError(
                "la impedancia multiterminal no es un booleano"
            )
        if (
            impedancia_multiterminal_red
            and not atribucion_energia_kirchhoff_red
        ):
            raise ValueError(
                "la impedancia multiterminal exige la atribucion de energia"
            )
        cheeger_resistivo_corte_red = flujo_tipado.get(
            "cheeger_resistivo_corte", False
        )
        if not isinstance(cheeger_resistivo_corte_red, bool):
            raise ValueError(
                "el corte resistivo de Cheeger no es un booleano"
            )
        if (
            cheeger_resistivo_corte_red
            and not impedancia_multiterminal_red
        ):
            raise ValueError(
                "el corte resistivo de Cheeger exige la impedancia "
                "multiterminal"
            )
        participacion_biarmonica_red = flujo_tipado.get(
            "participacion_biarmonica", False
        )
        if not isinstance(participacion_biarmonica_red, bool):
            raise ValueError(
                "la participacion biarmonica no es un booleano"
            )
        if (
            participacion_biarmonica_red
            and not cheeger_resistivo_corte_red
        ):
            raise ValueError(
                "la participacion biarmonica exige el corte resistivo de Cheeger"
            )
        divergencia_foster_kirchhoff_red = flujo_tipado.get(
            "divergencia_foster_kirchhoff", False
        )
        if not isinstance(divergencia_foster_kirchhoff_red, bool):
            raise ValueError(
                "la divergencia de Foster no es un booleano"
            )
        if (
            divergencia_foster_kirchhoff_red
            and not participacion_biarmonica_red
        ):
            raise ValueError(
                "la divergencia de Foster exige la participacion biarmonica"
            )
        dualidad_platonicas_red = flujo_tipado.get(
            "dualidad_platonicas", False
        )
        if not isinstance(dualidad_platonicas_red, bool):
            raise ValueError(
                "la dualidad de platonicas no es un booleano"
            )
        if (
            dualidad_platonicas_red
            and not divergencia_foster_kirchhoff_red
        ):
            raise ValueError(
                "la dualidad de platonicas exige la divergencia de Foster"
            )
        arboles_generadores_kirchhoff_red = flujo_tipado.get(
            "arboles_generadores_kirchhoff", False
        )
        if not isinstance(arboles_generadores_kirchhoff_red, bool):
            raise ValueError(
                "los arboles de Kirchhoff no son un booleano"
            )
        if (
            arboles_generadores_kirchhoff_red
            and not dualidad_platonicas_red
        ):
            raise ValueError(
                "los arboles de Kirchhoff exigen la dualidad de platonicas"
            )
        invariantes_vieta_espectrales_red = flujo_tipado.get(
            "invariantes_vieta_espectrales", False
        )
        if not isinstance(invariantes_vieta_espectrales_red, bool):
            raise ValueError(
                "las identidades de Vieta no son un booleano"
            )
        if (
            invariantes_vieta_espectrales_red
            and not arboles_generadores_kirchhoff_red
        ):
            raise ValueError(
                "las identidades de Vieta exigen los arboles de Kirchhoff"
            )
        dualidad_resistiva_planar_red = flujo_tipado.get(
            "dualidad_resistiva_planar", False
        )
        if not isinstance(dualidad_resistiva_planar_red, bool):
            raise ValueError(
                "la dualidad resistiva no es un booleano"
            )
        if (
            dualidad_resistiva_planar_red
            and not invariantes_vieta_espectrales_red
        ):
            raise ValueError(
                "la dualidad resistiva exige las identidades de Vieta"
            )
        impedancia_transferencia_kirchhoff_red = flujo_tipado.get(
            "impedancia_transferencia_kirchhoff", False
        )
        if not isinstance(impedancia_transferencia_kirchhoff_red, bool):
            raise ValueError(
                "la impedancia de transferencia no es un booleano"
            )
        if (
            impedancia_transferencia_kirchhoff_red
            and not dualidad_resistiva_planar_red
        ):
            raise ValueError(
                "la impedancia de transferencia exige la dualidad resistiva"
            )
        momentos_newton_girard_red = flujo_tipado.get(
            "momentos_newton_girard", False
        )
        if not isinstance(momentos_newton_girard_red, bool):
            raise ValueError(
                "los momentos de Newton-Girard no son un booleano"
            )
        if (
            momentos_newton_girard_red
            and not impedancia_transferencia_kirchhoff_red
        ):
            raise ValueError(
                "los momentos de Newton-Girard exigen la impedancia "
                "de transferencia"
            )
        euler_resistivo_platonicos_red = flujo_tipado.get(
            "euler_resistivo_platonicos", False
        )
        if not isinstance(euler_resistivo_platonicos_red, bool):
            raise ValueError(
                "el Euler resistivo no es un booleano"
            )
        if (
            euler_resistivo_platonicos_red
            and not momentos_newton_girard_red
        ):
            raise ValueError(
                "el Euler resistivo exige los momentos de Newton-Girard"
            )
        tellegen_ortogonal_ciclo_corte_red = flujo_tipado.get(
            "tellegen_ortogonal_ciclo_corte", False
        )
        if not isinstance(tellegen_ortogonal_ciclo_corte_red, bool):
            raise ValueError(
                "la descomposicion de Tellegen no es un booleano"
            )
        if (
            tellegen_ortogonal_ciclo_corte_red
            and not euler_resistivo_platonicos_red
        ):
            raise ValueError(
                "la descomposicion de Tellegen exige el Euler resistivo"
            )
        cota_kirchhoff_conectividad_red = flujo_tipado.get(
            "cota_kirchhoff_conectividad", False
        )
        if not isinstance(cota_kirchhoff_conectividad_red, bool):
            raise ValueError(
                "la cota de Kirchhoff no es un booleano"
            )
        if (
            cota_kirchhoff_conectividad_red
            and not tellegen_ortogonal_ciclo_corte_red
        ):
            raise ValueError(
                "la cota de Kirchhoff exige la descomposicion de Tellegen"
            )
        wiener_kirchhoff_platonicos_red = flujo_tipado.get(
            "wiener_kirchhoff_platonicos", False
        )
        if not isinstance(wiener_kirchhoff_platonicos_red, bool):
            raise ValueError(
                "el indice de Wiener no es un booleano"
            )
        if (
            wiener_kirchhoff_platonicos_red
            and not cota_kirchhoff_conectividad_red
        ):
            raise ValueError(
                "el indice de Wiener exige la cota de Kirchhoff"
            )
        shapley_resistivo_foster_red = flujo_tipado.get(
            "shapley_resistivo_foster", False
        )
        if not isinstance(shapley_resistivo_foster_red, bool):
            raise ValueError(
                "los valores de Shapley no son un booleano"
            )
        if (
            shapley_resistivo_foster_red
            and not wiener_kirchhoff_platonicos_red
        ):
            raise ValueError(
                "los valores de Shapley exigen el indice de Wiener"
            )
        sandwich_sturm_conectividad_red = flujo_tipado.get(
            "sandwich_sturm_conectividad", False
        )
        if not isinstance(sandwich_sturm_conectividad_red, bool):
            raise ValueError(
                "el sandwich de Sturm no es un booleano"
            )
        if (
            sandwich_sturm_conectividad_red
            and not shapley_resistivo_foster_red
        ):
            raise ValueError(
                "el sandwich de Sturm exige los valores de Shapley"
            )
        flujo_thomson_platonicos_red = flujo_tipado.get(
            "flujo_thomson_platonicos", False
        )
        if not isinstance(flujo_thomson_platonicos_red, bool):
            raise ValueError(
                "el flujo de Thomson no es un booleano"
            )
        if (
            flujo_thomson_platonicos_red
            and not sandwich_sturm_conectividad_red
        ):
            raise ValueError(
                "el flujo de Thomson exige el sandwich de Sturm"
            )
        kemeny_hitting_commute_red = flujo_tipado.get(
            "kemeny_hitting_commute", False
        )
        if not isinstance(kemeny_hitting_commute_red, bool):
            raise ValueError(
                "los tiempos de impacto no son un booleano"
            )
        if (
            kemeny_hitting_commute_red
            and not flujo_thomson_platonicos_red
        ):
            raise ValueError(
                "los tiempos de impacto exigen el flujo de Thomson"
            )
        sturm_normalizado_cheeger_red = flujo_tipado.get(
            "sturm_normalizado_cheeger", False
        )
        if not isinstance(sturm_normalizado_cheeger_red, bool):
            raise ValueError(
                "el sandwich normalizado no es un booleano"
            )
        if (
            sturm_normalizado_cheeger_red
            and not kemeny_hitting_commute_red
        ):
            raise ValueError(
                "el sandwich normalizado exige los tiempos de impacto"
            )
        kemeny_hitting_platonicos_red = flujo_tipado.get(
            "kemeny_hitting_platonicos", False
        )
        if not isinstance(kemeny_hitting_platonicos_red, bool):
            raise ValueError(
                "el Kemeny de las platonicas no es un booleano"
            )
        if (
            kemeny_hitting_platonicos_red
            and not sturm_normalizado_cheeger_red
        ):
            raise ValueError(
                "el Kemeny de las platonicas exige el sandwich normalizado"
            )
        rayleigh_arboles_generadores_red = flujo_tipado.get(
            "rayleigh_arboles_generadores", False
        )
        if not isinstance(rayleigh_arboles_generadores_red, bool):
            raise ValueError(
                "la correlacion de Rayleigh no es un booleano"
            )
        if (
            rayleigh_arboles_generadores_red
            and not kemeny_hitting_platonicos_red
        ):
            raise ValueError(
                "la correlacion de Rayleigh exige el Kemeny de las platonicas"
            )
        tetali_biarmonico_red = flujo_tipado.get("tetali_biarmonico", False)
        if not isinstance(tetali_biarmonico_red, bool):
            raise ValueError(
                "la asimetria de Tetali no es un booleano"
            )
        if tetali_biarmonico_red and not rayleigh_arboles_generadores_red:
            raise ValueError(
                "la asimetria de Tetali exige la correlacion de Rayleigh"
            )
        distancia_regular_platonicos_red = flujo_tipado.get(
            "distancia_regular_platonicos", False
        )
        if not isinstance(distancia_regular_platonicos_red, bool):
            raise ValueError(
                "la distancia regular no es un booleano"
            )
        if (
            distancia_regular_platonicos_red
            and not tetali_biarmonico_red
        ):
            raise ValueError(
                "la distancia regular exige la asimetria de Tetali"
            )
        kirchhoff_menor_forests_red = flujo_tipado.get(
            "kirchhoff_menor_forests", False
        )
        if not isinstance(kirchhoff_menor_forests_red, bool):
            raise ValueError(
                "los cofactores de Kirchhoff no son un booleano"
            )
        if (
            kirchhoff_menor_forests_red
            and not distancia_regular_platonicos_red
        ):
            raise ValueError(
                "los cofactores de Kirchhoff exigen la distancia regular"
            )
        energia_dirichlet_armonicas_red = flujo_tipado.get(
            "energia_dirichlet_armonicas", False
        )
        if not isinstance(energia_dirichlet_armonicas_red, bool):
            raise ValueError(
                "la energia de Dirichlet no es un booleano"
            )
        if (
            energia_dirichlet_armonicas_red
            and not kirchhoff_menor_forests_red
        ):
            raise ValueError(
                "la energia de Dirichlet exige los cofactores de Kirchhoff"
            )
        arboles_generadores_platonicos_red = flujo_tipado.get(
            "arboles_generadores_platonicos", False
        )
        if not isinstance(arboles_generadores_platonicos_red, bool):
            raise ValueError(
                "los arboles generadores no son un booleano"
            )
        if (
            arboles_generadores_platonicos_red
            and not energia_dirichlet_armonicas_red
        ):
            raise ValueError(
                "los arboles generadores exigen la energia de Dirichlet"
            )
        reduccion_kron_schur_red = flujo_tipado.get(
            "reduccion_kron_schur", False
        )
        if not isinstance(reduccion_kron_schur_red, bool):
            raise ValueError(
                "la reduccion de Kron no es un booleano"
            )
        if (
            reduccion_kron_schur_red
            and not arboles_generadores_platonicos_red
        ):
            raise ValueError(
                "la reduccion de Kron exige los arboles generadores"
            )
        foster_ciclos_ortogonalidad_red = flujo_tipado.get(
            "foster_ciclos_ortogonalidad", False
        )
        if not isinstance(foster_ciclos_ortogonalidad_red, bool):
            raise ValueError(
                "la conservacion de Foster no es un booleano"
            )
        if (
            foster_ciclos_ortogonalidad_red
            and not reduccion_kron_schur_red
        ):
            raise ValueError(
                "la conservacion de Foster exige la reduccion de Kron"
            )
        antipodal_espectral_platonicos_red = flujo_tipado.get(
            "antipodal_espectral_platonicos", False
        )
        if not isinstance(antipodal_espectral_platonicos_red, bool):
            raise ValueError(
                "el espectro antipodal no es un booleano"
            )
        if (
            antipodal_espectral_platonicos_red
            and not foster_ciclos_ortogonalidad_red
        ):
            raise ValueError(
                "el espectro antipodal exige la conservacion de Foster"
            )
        ley_triangulo_kron_arboles_red = flujo_tipado.get(
            "ley_triangulo_kron_arboles", False
        )
        if not isinstance(ley_triangulo_kron_arboles_red, bool):
            raise ValueError("la ley del triangulo no es un booleano")
        if (
            ley_triangulo_kron_arboles_red
            and not antipodal_espectral_platonicos_red
        ):
            raise ValueError(
                "la ley del triangulo exige el espectro antipodal"
            )
        dirichlet_neumann_rayleigh_red = flujo_tipado.get(
            "dirichlet_neumann_rayleigh", False
        )
        if not isinstance(dirichlet_neumann_rayleigh_red, bool):
            raise ValueError(
                "la sensibilidad de Rayleigh no es un booleano"
            )
        if (
            dirichlet_neumann_rayleigh_red
            and not ley_triangulo_kron_arboles_red
        ):
            raise ValueError(
                "la sensibilidad de Rayleigh exige la ley del triangulo"
            )
        polinomio_bosques_platonicos_red = flujo_tipado.get(
            "polinomio_bosques_platonicos", False
        )
        if not isinstance(polinomio_bosques_platonicos_red, bool):
            raise ValueError("el polinomio de bosques no es un booleano")
        if (
            polinomio_bosques_platonicos_red
            and not dirichlet_neumann_rayleigh_red
        ):
            raise ValueError(
                "el polinomio de bosques exige la sensibilidad de Rayleigh"
            )
        seccion_canonica_kron_red = flujo_tipado.get(
            "seccion_canonica_kron", False
        )
        if not isinstance(seccion_canonica_kron_red, bool):
            raise ValueError("la seccion canonica de Kron no es un booleano")
        if (
            seccion_canonica_kron_red
            and not polinomio_bosques_platonicos_red
        ):
            raise ValueError(
                "la seccion canonica de Kron exige el polinomio de bosques"
            )
        testigos_fibra_kron_red = flujo_tipado.get(
            "testigos_fibra_kron", False
        )
        if not isinstance(testigos_fibra_kron_red, bool):
            raise ValueError(
                "los testigos de la fibra de Kron no son un booleano"
            )
        if testigos_fibra_kron_red and not seccion_canonica_kron_red:
            raise ValueError(
                "los testigos de la fibra de Kron exigen la seccion canonica"
            )
        rango_jacobiano_kron_red = flujo_tipado.get(
            "rango_jacobiano_kron", False
        )
        if not isinstance(rango_jacobiano_kron_red, bool):
            raise ValueError(
                "el rango jacobiano de Kron no es un booleano"
            )
        if rango_jacobiano_kron_red and not testigos_fibra_kron_red:
            raise ValueError(
                "el rango jacobiano de Kron exige los testigos de la fibra"
            )
        energia_armonica_schur_red = flujo_tipado.get(
            "energia_armonica_schur", False
        )
        if not isinstance(energia_armonica_schur_red, bool):
            raise ValueError(
                "la energia armonica de Schur no es un booleano"
            )
        if energia_armonica_schur_red and not rango_jacobiano_kron_red:
            raise ValueError(
                "la energia armonica de Schur exige el rango jacobiano"
            )
        curvatura_hiperdual_kron_red = flujo_tipado.get(
            "curvatura_hiperdual_kron", False
        )
        if not isinstance(curvatura_hiperdual_kron_red, bool):
            raise ValueError(
                "la curvatura hiperdual de Kron no es un booleano"
            )
        if curvatura_hiperdual_kron_red and not energia_armonica_schur_red:
            raise ValueError(
                "la curvatura hiperdual de Kron exige la energia armonica"
            )
        balance_grados_libertad_kron_red = flujo_tipado.get(
            "balance_grados_libertad_kron", False
        )
        if not isinstance(balance_grados_libertad_kron_red, bool):
            raise ValueError(
                "el balance de grados de libertad de Kron no es un booleano"
            )
        if (
            balance_grados_libertad_kron_red
            and not curvatura_hiperdual_kron_red
        ):
            raise ValueError(
                "el balance de grados de libertad exige la curvatura hiperdual"
            )
        identificabilidad_aristas_kron_red = flujo_tipado.get(
            "identificabilidad_aristas_kron", False
        )
        if not isinstance(identificabilidad_aristas_kron_red, bool):
            raise ValueError(
                "la identificabilidad de aristas de Kron no es un booleano"
            )
        if (
            identificabilidad_aristas_kron_red
            and not balance_grados_libertad_kron_red
        ):
            raise ValueError(
                "la identificabilidad de aristas exige el balance de grados"
            )
        monotonicidad_rayleigh_schur_red = flujo_tipado.get(
            "monotonicidad_rayleigh_schur", False
        )
        if not isinstance(monotonicidad_rayleigh_schur_red, bool):
            raise ValueError(
                "la monotonia de Rayleigh-Schur no es un booleano"
            )
        if (
            monotonicidad_rayleigh_schur_red
            and not identificabilidad_aristas_kron_red
        ):
            raise ValueError(
                "la monotonia de Rayleigh-Schur exige la identificabilidad"
            )
        espectro_steklov_frontera_red = flujo_tipado.get(
            "espectro_steklov_frontera", False
        )
        if not isinstance(espectro_steklov_frontera_red, bool):
            raise ValueError(
                "el espectro de Steklov de frontera no es un booleano"
            )
        if (
            espectro_steklov_frontera_red
            and not monotonicidad_rayleigh_schur_red
        ):
            raise ValueError(
                "el espectro de Steklov exige la monotonia de Rayleigh-Schur"
            )
        certificado_sturm_steklov_red = flujo_tipado.get(
            "certificado_sturm_steklov", False
        )
        if not isinstance(certificado_sturm_steklov_red, bool):
            raise ValueError(
                "el certificado de Sturm de Steklov no es un booleano"
            )
        if (
            certificado_sturm_steklov_red
            and not espectro_steklov_frontera_red
        ):
            raise ValueError(
                "el certificado de Sturm exige el espectro de Steklov"
            )
        matroide_circuitos_kron_red = flujo_tipado.get(
            "matroide_circuitos_kron", False
        )
        if not isinstance(matroide_circuitos_kron_red, bool):
            raise ValueError(
                "el matroide de circuitos de Kron no es un booleano"
            )
        if (
            matroide_circuitos_kron_red
            and not certificado_sturm_steklov_red
        ):
            raise ValueError(
                "el matroide de circuitos exige el certificado de Sturm"
            )
        invariancia_pesos_primos_red = flujo_tipado.get(
            "invariancia_pesos_primos", False
        )
        if not isinstance(invariancia_pesos_primos_red, bool):
            raise ValueError(
                "la invariancia de pesos primos no es un booleano"
            )
        if (
            invariancia_pesos_primos_red
            and not matroide_circuitos_kron_red
        ):
            raise ValueError(
                "la invariancia de pesos primos exige el matroide"
            )

        capacidad_balance_red: List[Dict[str, object]] = []
        if "perturbaciones_capacidad_balance" in flujo_tipado:
            crudas_cb = flujo_tipado["perturbaciones_capacidad_balance"]
            if not isinstance(crudas_cb, list) or not crudas_cb:
                raise ValueError(
                    "las perturbaciones capacidad-balance no declaran ninguna entrada"
                )
            claves_cb: List[Tuple[str, str, int, int, int, int]] = []
            for crudo in crudas_cb:
                permitidas_cb = {
                    "vertice",
                    "borde",
                    "delta_balance",
                    "delta_capacidad",
                    "limite_balance",
                    "limite_capacidad",
                    "detalle_celdas",
                    "geometria_malla",
                    "energia_malla",
                    "regimen_malla",
                }
                if not isinstance(crudo, dict):
                    raise ValueError(
                        "la perturbacion capacidad-balance no declara solo sus campos"
                    )
                if not {
                    "vertice",
                    "borde",
                    "delta_balance",
                    "delta_capacidad",
                    "limite_balance",
                    "limite_capacidad",
                } <= set(crudo) or not set(crudo) <= permitidas_cb:
                    raise ValueError(
                        "la perturbacion capacidad-balance no declara solo sus campos"
                    )
                if "detalle_celdas" in crudo and not isinstance(
                    crudo["detalle_celdas"], bool
                ):
                    raise ValueError(
                        "la bandera de detalle de la malla no es un booleano"
                    )
                if "geometria_malla" in crudo and not isinstance(
                    crudo["geometria_malla"], bool
                ):
                    raise ValueError(
                        "la bandera de geometria de la malla no es un booleano"
                    )
                if "energia_malla" in crudo and not isinstance(
                    crudo["energia_malla"], bool
                ):
                    raise ValueError(
                        "la bandera de energia de la malla no es un booleano"
                    )
                if "regimen_malla" in crudo and not isinstance(
                    crudo["regimen_malla"], bool
                ):
                    raise ValueError(
                        "la bandera de regimen de la malla no es un booleano"
                    )
                if crudo.get("geometria_malla", False) and not crudo.get(
                    "detalle_celdas", False
                ):
                    raise ValueError(
                        "la geometria de malla exige el detalle de celdas"
                    )
                if crudo.get("energia_malla", False) and not crudo.get(
                    "geometria_malla", False
                ):
                    raise ValueError(
                        "la energia de malla exige la geometria de malla"
                    )
                if crudo.get("regimen_malla", False) and not crudo.get(
                    "energia_malla", False
                ):
                    raise ValueError(
                        "el regimen de malla exige la energia de malla"
                    )
                vertice_cb = crudo["vertice"]
                borde_cb = crudo["borde"]
                for nombre_cb, valor_cb in (
                    ("vertice", vertice_cb),
                    ("borde", borde_cb),
                ):
                    if (
                        not isinstance(valor_cb, str)
                        or not valor_cb.strip()
                        or valor_cb != valor_cb.strip()
                    ):
                        raise ValueError(
                            "el %s de la capacidad-balance no esta canonizado"
                            % nombre_cb
                        )
                if vertice_cb not in indices:
                    raise ValueError(
                        "la capacidad-balance nombra un vertice que la red no tiene"
                    )
                delta_balance_cb = crudo["delta_balance"]
                if (
                    isinstance(delta_balance_cb, bool)
                    or not isinstance(delta_balance_cb, int)
                    or delta_balance_cb == 0
                ):
                    raise ValueError(
                        "el delta de balance no es un entero no nulo"
                    )
                delta_capacidad_cb = crudo["delta_capacidad"]
                if (
                    isinstance(delta_capacidad_cb, bool)
                    or not isinstance(delta_capacidad_cb, int)
                    or delta_capacidad_cb < 1
                ):
                    raise ValueError(
                        "el delta de capacidad no es un entero positivo"
                    )
                limites_cb = []
                for nombre_limite in ("limite_balance", "limite_capacidad"):
                    limite_cb = crudo[nombre_limite]
                    if (
                        isinstance(limite_cb, bool)
                        or not isinstance(limite_cb, int)
                        or limite_cb < 0
                    ):
                        raise ValueError(
                            "el %s de la malla no es un entero no negativo"
                            % nombre_limite
                        )
                    limites_cb.append(limite_cb)
                claves_cb.append(
                    (
                        vertice_cb,
                        borde_cb,
                        delta_balance_cb,
                        delta_capacidad_cb,
                        limites_cb[0],
                        limites_cb[1],
                    )
                )
                entrada_cb: Dict[str, object] = {
                    "vertice": vertice_cb,
                    "borde": borde_cb,
                    "delta_balance": delta_balance_cb,
                    "delta_capacidad": delta_capacidad_cb,
                    "limite_balance": limites_cb[0],
                    "limite_capacidad": limites_cb[1],
                }
                if crudo.get("detalle_celdas", False):
                    entrada_cb["detalle_celdas"] = True
                if crudo.get("geometria_malla", False):
                    entrada_cb["geometria_malla"] = True
                if crudo.get("energia_malla", False):
                    entrada_cb["energia_malla"] = True
                if crudo.get("regimen_malla", False):
                    entrada_cb["regimen_malla"] = True
                capacidad_balance_red.append(entrada_cb)
            if len(set(claves_cb)) != len(claves_cb):
                raise ValueError(
                    "las perturbaciones capacidad-balance repiten una entrada"
                )
            if claves_cb != sorted(claves_cb):
                raise ValueError(
                    "las perturbaciones capacidad-balance no estan en orden canonico"
                )

        fugas = _fugas_nodales(indices, recomputadas)
        if fugas:
            if datos.get("nodos_con_fuga") != fugas:
                raise ValueError("las fugas nodales no se siguen de las partidas")
        elif "nodos_con_fuga" in datos:
            raise ValueError("la red declara fugas nodales sin fuga medible")
        (
            cortes,
            obstrucciones,
            deducidos,
            intervalos,
            no_acotadas,
            integridad,
            capacidad,
            testigos,
            testigos_gomory,
            cascos_enteros,
            brechas_integralidad,
            reparaciones_enteras,
            margenes_enteros,
            radios_estabilidad,
            estabilidades_bidireccionales,
            estabilidades_capacidad_balance,
            descomposiciones_mobius,
        ) = _analisis_cortes_red(
            indices,
            recomputadas,
            grafos,
            empaques_map,
            capacidades_map,
            compartidas_red,
            objetivo_red,
            ponderaciones_red,
            perturbaciones_red,
            dual_red,
            acopladas_red,
            dual_cg_red,
            capacidad_balance_red,
            dualidad_fuerte_red,
            descomposicion_mobius_red,
            dualidad_fuerte_rango2_red,
            rango_cg_minimal_red,
            descomposicion_brecha_cg_red,
            gram_ciclos_red,
            espectro_gram_red,
            congruencia_gram_red,
            smith_gram_red,
            gram_orientado_red,
            hodge_ciclos_red,
            cotas_espectrales_gram_red,
            hodge_helmholtz_red,
            proyector_hodge_foster_red,
            cotas_potencia_gram_red,
            laplaciano_foster_global_red,
            cirugia_kirchhoff_red,
            dualidad_matrix_tree_red,
            zeta_espectral_laplaciano_red,
            zeta_ihara_bass_red,
            curvatura_ricci_forman_red,
            operador_hashimoto_red,
            formula_explicita_ihara_red,
            gauss_bonnet_2d_red,
            geodesicas_primas_ihara_red,
            ecuacion_funcional_ihara_red,
            hodge_simplicial_2d_red,
            energia_dirichlet_tellegen_red,
            capacidad_corte_energia_red,
            autonomia_cheeger_modular_red,
            sensibilidad_energetica_enlace_red,
            centralidad_informacion_red_red,
            particion_autonomia_dual_red,
            distribucion_contingencia_lodf_red,
            metrica_biarmonica_red_red,
            amortiguamiento_capacitivo_red_red,
            contingencia_doble_woodbury_red,
            curvatura_resistencia_devriendt_red,
            momentos_espectrales_superiores_red,
            metrica_resistencia_foster_red,
            tiempos_impacto_kemeny_red,
            sensibilidad_kirchhoff_braess_red,
            atribucion_energia_kirchhoff_red,
            impedancia_multiterminal_red,
            cheeger_resistivo_corte_red,
            participacion_biarmonica_red,
            divergencia_foster_kirchhoff_red,
            dualidad_platonicas_red,
            arboles_generadores_kirchhoff_red,
            invariantes_vieta_espectrales_red,
            dualidad_resistiva_planar_red,
            impedancia_transferencia_kirchhoff_red,
            momentos_newton_girard_red,
            euler_resistivo_platonicos_red,
            tellegen_ortogonal_ciclo_corte_red,
            cota_kirchhoff_conectividad_red,
            wiener_kirchhoff_platonicos_red,
            shapley_resistivo_foster_red,
            sandwich_sturm_conectividad_red,
            flujo_thomson_platonicos_red,
            kemeny_hitting_commute_red,
            sturm_normalizado_cheeger_red,
            kemeny_hitting_platonicos_red,
            rayleigh_arboles_generadores_red,
            tetali_biarmonico_red,
            distancia_regular_platonicos_red,
            kirchhoff_menor_forests_red,
            energia_dirichlet_armonicas_red,
            arboles_generadores_platonicos_red,
            reduccion_kron_schur_red,
            foster_ciclos_ortogonalidad_red,
            antipodal_espectral_platonicos_red,
            ley_triangulo_kron_arboles_red,
            dirichlet_neumann_rayleigh_red,
            polinomio_bosques_platonicos_red,
            seccion_canonica_kron_red,
            testigos_fibra_kron_red,
            rango_jacobiano_kron_red,
            energia_armonica_schur_red,
            curvatura_hiperdual_kron_red,
            balance_grados_libertad_kron_red,
            identificabilidad_aristas_kron_red,
            monotonicidad_rayleigh_schur_red,
            espectro_steklov_frontera_red,
            certificado_sturm_steklov_red,
            matroide_circuitos_kron_red,
            invariancia_pesos_primos_red,
        )
        for clave, recomputado in (
            ("cortes_con_fuga", cortes),
            ("obstrucciones_positividad", obstrucciones),
            ("flujos_deducidos", deducidos),
            ("intervalos_flujo_ciego", intervalos),
            ("aristas_no_acotadas", no_acotadas),
            ("obstrucciones_integridad", integridad),
            ("obstrucciones_capacidad", capacidad),
            ("testigos_farkas", testigos),
            ("testigos_gomory", testigos_gomory),
            ("cascos_enteros", cascos_enteros),
            ("brechas_integralidad", brechas_integralidad),
            ("reparaciones_enteras", reparaciones_enteras),
            ("margenes_enteros", margenes_enteros),
            ("radios_estabilidad", radios_estabilidad),
            ("estabilidades_bidireccionales", estabilidades_bidireccionales),
            (
                "estabilidades_capacidad_balance",
                estabilidades_capacidad_balance,
            ),
            ("descomposiciones_mobius", descomposiciones_mobius),
        ):
            if recomputado:
                if datos.get(clave) != recomputado:
                    raise ValueError(
                        "los campos del corte ciego no se siguen de las partidas: %s"
                        % clave
                    )
            elif clave in datos:
                raise ValueError(
                    "la red publica %s sin corte ciego que lo sostenga" % clave
                )
        for testigo in datos.get("testigos_gomory") or []:
            if not _testigo_gomory_cierra(testigo):
                raise ValueError("el testigo de gomory no cierra por enteros")
        if datos.get("incidencia") != _incidencia_red(
            indices, etiquetas_tipadas, deducidos
        ):
            raise ValueError("la matriz de incidencia no se sigue de las etapas")
    elif (
        "incidencia" in datos
        or "nodos_con_fuga" in datos
        or "cortes_con_fuga" in datos
        or "obstrucciones_positividad" in datos
        or "flujos_deducidos" in datos
        or "intervalos_flujo_ciego" in datos
        or "aristas_no_acotadas" in datos
        or "obstrucciones_integridad" in datos
        or "obstrucciones_capacidad" in datos
        or "testigos_farkas" in datos
        or "testigos_gomory" in datos
        or "cascos_enteros" in datos
        or "brechas_integralidad" in datos
        or "reparaciones_enteras" in datos
        or "margenes_enteros" in datos
        or "estabilidades_bidireccionales" in datos
        or "estabilidades_capacidad_balance" in datos
        or "descomposiciones_mobius" in datos
    ):
        raise ValueError("la red publica incidencia o cortes sin caudal tipado")

    conservado = (
        not contradicciones
        and all(conservados.values())
        and all(frontera["estado"] == "cierra" for frontera in fronteras)
        and flujo_cierra
        and tipado_cierra
        and not fugas
        and not cortes
        and not obstrucciones
        and not integridad
        and not capacidad
    )
    if datos.get("conservado") is not conservado:
        raise ValueError("la invariante de la red no se sigue de sus etapas")

    peor = "intacta"
    for nombre in indices:
        if _posicion(veredictos[nombre]) > _posicion(peor):
            peor = veredictos[nombre]
    for frontera in fronteras:
        if frontera["estado"] == "rota" and _posicion("frontera_rota") > _posicion(peor):
            peor = "frontera_rota"
        elif frontera["estado"] == "sin_medir" and _posicion(peor) < _posicion("no_medida"):
            peor = "no_medida"
    if contradicciones and _posicion("frontera_rota") > _posicion(peor):
        peor = "frontera_rota"
    if flujo is not None and not flujo_cierra and _posicion("frontera_rota") > _posicion(peor):
        peor = "frontera_rota"
    if flujo_tipado is not None and not tipado_cierra and _posicion("frontera_rota") > _posicion(peor):
        peor = "frontera_rota"
    if fugas and _posicion("frontera_rota") > _posicion(peor):
        peor = "frontera_rota"
    if (cortes or obstrucciones or integridad or capacidad) and _posicion("frontera_rota") > _posicion(peor):
        peor = "frontera_rota"
    if datos.get("veredicto") != peor:
        raise ValueError("el veredicto de la red no se sigue de sus etapas y su caudal")
    if datos.get("sostiene") is not (peor in SOSTIENEN and conservado):
        raise ValueError("la bandera sostiene de la red no se sigue de su veredicto")

    cuerpo = {
        clave: valor for clave, valor in datos.items() if clave not in ("digest_red", "limite")
    }
    recalculado = _hashlib.sha256(_canonico(cuerpo).encode("utf-8")).hexdigest()
    if datos.get("digest_red") != recalculado:
        raise ValueError("el digest de la red no se sigue de su cuerpo")

    lineas = [
        "red | %s | %d etapas | %d fuentes raiz | masa %d | ingenua %d | doble conteo %d"
        % (nodo, len(indices), masa, masa, masa_ingenua, masa_ingenua - masa),
        "invariante | %s | digest consumidor %s"
        % ("conservada" if conservado else "no conservada", paginas[nodo][:12]),
        "procedencia | %d etapas | digests preservados" % len(indices),
    ]
    for frontera in fronteras:
        if frontera["estado"] != "cierra":
            lineas.append(
                "frontera | %s | %s | esperado %s | leido %s"
                % (
                    frontera["etiqueta"],
                    frontera["estado"],
                    str(frontera["esperado"])[:12] or "vacio",
                    str(frontera["leido"])[:12] or "vacio",
                )
            )
    for contradiccion in contradicciones:
        lineas.append(
            "fuente | %s | %d paginas distintas"
            % (contradiccion["fuente"], len(contradiccion["digests"]))
        )
    if flujo is not None:
        lineas.append(
            "flujo | declarado %d | entregado %d | delta_flujo %d | %s"
            % (
                flujo["cantidad_declarada"],
                flujo["cantidad_entregada"],
                flujo["delta_flujo"],
                "cierra" if flujo_cierra else "rota",
            )
        )
    if flujo_tipado is not None:
        lineas.append(
            "flujo tipado | %d partidas | declarado %d | entregado %d | delta_flujo %d | %s"
            % (
                len(flujo_tipado["partidas"]),
                flujo_tipado["cantidad_declarada"],
                flujo_tipado["cantidad_entregada"],
                flujo_tipado["delta_flujo"],
                "cierra" if tipado_cierra else "rota",
            )
        )
        for tipo in flujo_tipado["por_tipo"]:
            lineas.append(
                "tipo | %s | %s | declarado %d | entregado %d | delta %+d | %s"
                % (
                    tipo["sku"],
                    tipo["unidad"],
                    tipo["cantidad_declarada"],
                    tipo["cantidad_entregada"],
                    tipo["delta_flujo"],
                    "cierra" if tipo["cierra"] else "rota",
                )
            )
        incidencia = datos["incidencia"]
        lineas.append(
            "incidencia | %d vertices | %d bordes | rango %d | nucleo %d | sin medir %d | grados_libertad_no_medidos %d"
            % (
                incidencia["filas"],
                incidencia["columnas"],
                incidencia["rango"],
                incidencia["nucleo"],
                len(incidencia["sin_medir"]),
                incidencia["grados_libertad_no_medidos"],
            )
        )
        for fuga in datos.get("nodos_con_fuga") or []:
            lineas.append(
                "fuga nodal | %s | %s | %s | delta %+d"
                % (fuga["nodo"], fuga["sku"], fuga["unidad"], fuga["delta"])
            )
        for corte in datos.get("cortes_con_fuga") or []:
            lineas.append(
                "corte con fuga | %s | %s | %s | residual %+d"
                % (
                    " ".join(corte["vertices"]),
                    corte["sku"],
                    corte["unidad"],
                    corte["residual"],
                )
            )
        for obstruccion in datos.get("obstrucciones_positividad") or []:
            lineas.append(
                "obstruccion de positividad | %s | %s | %s | delta_agregado %+d"
                % (
                    " ".join(obstruccion["vertices"]),
                    obstruccion["sku"],
                    obstruccion["unidad"],
                    obstruccion["delta_agregado"],
                )
            )
        for deducido in datos.get("flujos_deducidos") or []:
            linea = "flujo deducido | %s | %s | %s | cantidad %d" % (
                deducido["etiqueta"],
                deducido["sku"],
                deducido["unidad"],
                deducido["cantidad"],
            )
            if deducido.get("motivo"):
                linea += " | %s" % deducido["motivo"]
            lineas.append(linea)
        for intervalo in datos.get("intervalos_flujo_ciego") or []:
            lineas.append(
                "intervalo de flujo ciego | %s | %s | %s | [%s, %s]"
                % (
                    intervalo["etiqueta"],
                    intervalo["sku"],
                    intervalo["unidad"],
                    intervalo["minimo"],
                    intervalo["maximo"],
                )
            )
        for arista in datos.get("aristas_no_acotadas") or []:
            lineas.append(
                "arista no acotada | %s | %s | %s | minimo %s | maximo inf | %s"
                % (
                    arista["etiqueta"],
                    arista["sku"],
                    arista["unidad"],
                    arista["minimo"],
                    arista["motivo"],
                )
            )
        for obstruccion in datos.get("obstrucciones_integridad") or []:
            if obstruccion.get("motivo"):
                linea = "obstruccion de integridad | %s | %s | %s | %s" % (
                    obstruccion["motivo"],
                    " ".join(obstruccion["vertices"]),
                    obstruccion["sku"],
                    obstruccion["unidad"],
                )
                if obstruccion.get("empaques"):
                    linea += " | objetivo %d | empaques %s" % (
                        obstruccion["objetivo"],
                        " ".join(
                            "%s:%d" % (etiqueta, factor)
                            for etiqueta, factor in obstruccion["empaques"]
                        ),
                    )
                if obstruccion.get("combinacion"):
                    linea += " | combinacion %s" % " ".join(
                        str(valor) for valor in obstruccion["combinacion"]
                    )
                if obstruccion.get("restriccion"):
                    linea += " | restriccion %s" % obstruccion["restriccion"]
                linea += " | bordes %s" % " ".join(obstruccion["bordes"])
                lineas.append(linea)
                continue
            lineas.append(
                "obstruccion de integridad | %s | %s | %s | granularidad %d"
                % (
                    " ".join(obstruccion["vertices"]),
                    obstruccion["sku"],
                    obstruccion["unidad"],
                    obstruccion["granularidad"],
                )
            )
        for obstruccion in datos.get("obstrucciones_capacidad") or []:
            lineas.append(
                "obstruccion de capacidad | %s | %s | %s | capacidad_total %d | exceso %d"
                % (
                    " ".join(obstruccion["vertices"]),
                    obstruccion["sku"],
                    obstruccion["unidad"],
                    obstruccion["capacidad_total"],
                    obstruccion["exceso"],
                )
            )
        for testigo in datos.get("testigos_farkas") or []:
            linea = "testigo de farkas | %s | %s | %s | %s | y %s | beta %s | alpha %s" % (
                testigo["motivo"],
                " ".join(testigo["vertices"]),
                testigo["sku"],
                testigo["unidad"],
                " ".join(str(valor) for valor in testigo["y"]),
                " ".join(str(valor) for valor in testigo.get("beta", ())) or "-",
                " ".join(str(valor) for valor in testigo.get("alpha", ())) or "-",
            )
            if testigo.get("gamma"):
                linea += " | gamma %s" % " ".join(
                    str(valor) for valor in testigo["gamma"]
                )
            lineas.append(linea)
        for testigo in datos.get("testigos_gomory") or []:
            lineas.append(
                "testigo de gomory | %s | %s | %s | %s | variable %s | modulo %d | residuo %d"
                % (
                    testigo["motivo"],
                    " ".join(testigo["vertices"]),
                    testigo["sku"],
                    testigo["unidad"],
                    testigo["variable"] or "-",
                    testigo["modulo"],
                    testigo["residuo"],
                )
            )
        for casco in datos.get("cascos_enteros") or []:
            linea = "casco entero | %s | %s | %s | dim_Q %d | dim_Z %d | puntos %d" % (
                " ".join(casco["vertices"]),
                casco["sku"],
                casco["unidad"],
                casco["dimension_racional"],
                casco["dimension_entera"],
                casco["puntos"],
            )
            if casco.get("relaciones"):
                linea += " | relaciones %s" % "; ".join(
                    "%s = %d"
                    % (" ".join(str(valor) for valor in coeficientes), termino)
                    for coeficientes, termino in casco["relaciones"]
                )
            if casco.get("fijas"):
                linea += " | fijas %s" % " ".join(
                    "%s:%d" % (borde, valor) for borde, valor in casco["fijas"]
                )
            if casco.get("motivo"):
                linea += " | %s" % casco["motivo"]
            lineas.append(linea)
        if "pivotes_para_cerrar" in incidencia:
            lineas.append(
                "pivotes para cerrar | %s"
                % " ".join(incidencia["pivotes_para_cerrar"])
            )
        for conversion in flujo_tipado.get("conversiones") or []:
            lineas.append(
                "conversion | %s | %s -> %s | x%d"
                % (
                    conversion["sku"],
                    conversion["unidad_origen"],
                    conversion["unidad_destino"],
                    conversion["factor_entero"],
                )
            )
    lineas.append("digest | %s" % datos["digest_red"])
    lineas.append("-> %s" % peor)
    return lineas, conservado


def _leer(ruta: str) -> Dict[str, object]:
    with open(ruta, "rb") as flujo:
        datos = _json.loads(flujo.read().decode("utf-8"))
    if not isinstance(datos, dict):
        raise ValueError("el documento no es un objeto")
    return datos


def main(argumentos: Sequence[str]) -> int:
    aqui = _os.path.dirname(_os.path.abspath(__file__))
    recibo = ""
    for candidato in ("recibo_dag.json", "recibo.json"):
        ruta = _os.path.join(aqui, candidato)
        if _os.path.exists(ruta):
            recibo = ruta
            break
    procedencia = _os.path.join(aqui, "procedencia.json")
    resto = list(argumentos)
    i = 0
    while i < len(resto):
        token = resto[i]
        if token in ("--recibo", "--procedencia"):
            i += 1
            if i >= len(resto):
                _sys.stderr.write("falta el valor de %s\n" % token)
                return 2
            if token == "--recibo":
                recibo = resto[i]
            else:
                procedencia = resto[i]
        elif token in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            _sys.stderr.write("bandera desconocida: %s\n" % token)
            return 2
        i += 1
    if not recibo:
        _sys.stderr.write("no hay recibo_dag.json ni recibo.json\n")
        return 2
    try:
        datos = _leer(recibo)
        fuentes = _leer(procedencia)
        if datos.get("formato") == FORMATO_RED:
            lineas, conservado = verificar_red(datos, fuentes)
        else:
            lineas, conservado = verificar_documento(datos, fuentes)
    except (OSError, ValueError, KeyError, TypeError) as fallo:
        print("REFUTA | %s" % fallo)
        return 2
    for linea in lineas:
        print(linea)
    print("verifica | el documento se sigue de sus filas y de su procedencia")
    return 0 if conservado else 1


if __name__ == "__main__":
    raise SystemExit(main(tuple(_sys.argv[1:])))
