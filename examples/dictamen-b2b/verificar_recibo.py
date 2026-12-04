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
import json as _json
import os as _os
import sys as _sys
from typing import Dict, List, Sequence, Tuple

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
    flujo_cierra = False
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

    conservado = (
        not contradicciones
        and all(conservados.values())
        and all(frontera["estado"] == "cierra" for frontera in fronteras)
        and (flujo is None or flujo_cierra)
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
