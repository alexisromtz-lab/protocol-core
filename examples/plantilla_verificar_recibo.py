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
FORMATO_PROCEDENCIA = "procedencia-b2b/1"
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


def _digesto_declarado(recibo: Dict[str, object]) -> object:
    crudo = recibo.get("digesto")
    if isinstance(crudo, dict):
        return crudo.get("sha256")
    if isinstance(crudo, str):
        return crudo
    return None


def _mapa_procedencia(procedencia: Dict[str, object]) -> Dict[str, Tuple[Dict[str, object], str]]:
    if procedencia.get("esquema") != FORMATO_PROCEDENCIA:
        raise ValueError("la procedencia no declara %s" % FORMATO_PROCEDENCIA)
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
        if publicado is not None and publicado != calculado:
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


def _leer(ruta: str) -> Dict[str, object]:
    with open(ruta, "rb") as flujo:
        datos = _json.loads(flujo.read().decode("utf-8"))
    if not isinstance(datos, dict):
        raise ValueError("el documento no es un objeto")
    return datos


def main(argumentos: Sequence[str]) -> int:
    aqui = _os.path.dirname(_os.path.abspath(__file__))
    recibo = _os.path.join(aqui, "recibo_dag.json")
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
    try:
        datos = _leer(recibo)
        fuentes = _leer(procedencia)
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
