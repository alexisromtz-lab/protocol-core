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
import csv
import hashlib as _hashlib
import importlib.util as _importlib_util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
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
ARTEFACTOS_RED = (
    "recibo.json",
    "procedencia.json",
    "verificar_recibo.py",
    "DICTAMEN_EJECUTIVO.md",
)
ESQUEMA_RED = "caso-red-b2b/1"
ESQUEMA_CSV = "caso-csv-b2b/1"
FORMATO_RED = "recibo-red/1"
FORMATO_PROCEDENCIA_RED = "procedencia-red-b2b/1"

if os.path.join(RAIZ, "src") not in sys.path:
    sys.path.insert(0, os.path.join(RAIZ, "src"))

from protocol.ausencia import pagina_desde_manifiesto  # noqa: E402
from protocol.composicion import (  # noqa: E402
    FORMATO_DAG,
    LIMITE_CG,
    LIMITE_FUERTE,
    LIMITE_MALLA,
    LIMITE_RANGO2,
    BrechaIntegralidad,
    CapacidadDeArista,
    CaudalDeRama,
    ConversionUnidad,
    EmpaqueDeArista,
    EnergiaMalla,
    FlujoDeRed,
    FlujoTipado,
    GeometriaMalla,
    ObjetivoDeAristas,
    PartidaTipada,
    PerturbacionBidireccional,
    PerturbacionCapacidadBalance,
    PerturbacionDeclarada,
    PonderacionDeVertice,
    Recibo,
    ReciboDag,
    ReciboRed,
    RegimenMalla,
    RestriccionCompartida,
    Tramo,
    VeredictoDeComposicion,
    a_dict_dag,
    _adjunta_entera,
    _alcanzables_cg,
    _bosques_generadores_por_kirchhoff,
    _certificado_minimalidad,
    _cliques_de_acoplamiento,
    _cota_dual_cg,
    _cota_fuerte_cg,
    _cota_fuerte_rango2,
    _cotas_espectrales_de_gram,
    _criterio_de_acoplamiento,
    _defecto_de_frontera,
    _defecto_ternario,
    _descomposicion_mobius_de_corte,
    _energia_de_malla,
    _espectro_de_gram,
    _gram_orientado,
    _hodge_de_ciclos,
    _homologia_del_nervio,
    _incidencia_orientada_de_ciclos,
    _smith_normal_form,
    _mobius_de_defectos,
    _radio_capacidad_balance,
    _rango_cg_minimal,
    a_dict_red,
    componer_dag,
    componer_desde_externos,
    componer_red_dag,
    desde_dict_dag,
    desde_dict_red,
    procedencia_de_externos,
)
from protocol.types import ContratoViolado  # noqa: E402
from protocol.ubicacion import leer_manifiesto  # noqa: E402


def _leer(ruta: str) -> Dict[str, object]:
    with open(ruta, "rb") as flujo:
        datos = json.loads(flujo.read().decode("utf-8"))
    if not isinstance(datos, dict):
        raise ValueError("el caso no es un objeto")
    return datos


def _leer_caso(ruta: str) -> Dict[str, object]:
    """Un JSON declara el caso; un CSV es el caso, sin envoltorio obligatorio."""

    if ruta.lower().endswith(".csv"):
        return {
            "esquema": ESQUEMA_CSV,
            "titulo": "Inventario B2B desde %s" % os.path.basename(ruta),
            "csv": ruta,
        }
    return _leer(ruta)


def _escribir(ruta: str, texto: str) -> int:
    with open(ruta, "wb") as flujo:
        flujo.write(texto.encode("utf-8"))
    return len(texto.encode("utf-8"))


def _json_canonico(datos: object) -> str:
    return json.dumps(datos, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _canonico(datos: object) -> str:
    return json.dumps(datos, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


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


def _es_red(caso: Dict[str, object]) -> bool:
    """La entrada es una red cuando trae etapas, un recibo-red o un CSV."""

    if caso.get("formato") == FORMATO_RED:
        return True
    if caso.get("esquema") in (ESQUEMA_RED, ESQUEMA_CSV):
        return True
    return isinstance(caso.get("etapas"), list)


def _entero_de_csv(valor: object, campo: str) -> int:
    if isinstance(valor, bool):
        raise ValueError("el CSV no declara un entero en %s" % campo)
    texto = str(valor).strip()
    if not texto or any(c not in "0123456789" for c in texto):
        raise ValueError("el CSV no declara un entero no negativo en %s" % campo)
    return int(texto)


def _pagina_del_csv(filas: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    """Una fila por SKU, con un digesto que se sigue de su propio total."""

    totales: Dict[str, int] = {}
    for fila in filas:
        sku = fila["sku"]
        totales[sku] = totales.get(sku, 0) + _entero_de_csv(fila["cantidad"], "cantidad")
    pagina = []
    for sku in sorted(totales):
        texto = "sku=%s;total=%d\n" % (sku, totales[sku])
        pagina.append(
            {
                "ruta": "%s.tsv" % sku,
                "digest": _hashlib.sha256(texto.encode("utf-8")).hexdigest(),
                "motivo": "",
            }
        )
    return pagina


def _recibo_del_csv(
    origen: str, destino: str, pagina: Sequence[Dict[str, str]], campo: str
) -> Dict[str, object]:
    carga: Dict[str, object] = {
        "esquema": "recibo-externo/1",
        "origen": origen,
        "destino": destino,
        campo: [dict(fila) for fila in pagina],
        "criticos": 0,
        "no_medidos": 0,
    }
    digesto = _hashlib.sha256(_canonico(carga).encode("utf-8")).hexdigest()
    carga["digesto"] = {"algoritmo": "sha256", "sha256": digesto}
    return carga


def _red_desde_csv(caso: Dict[str, object]) -> Dict[str, object]:
    """Convierte un inventario CSV en una red `Proveedores -> Bodegas -> Canal`.

    Columnas: `origen,destino,sku,cantidad[,cantidad_entregada]`. El caudal de
    cada borde es la suma exacta de `cantidad`; `cantidad_entregada` es opcional
    y por defecto igual a la declarada. La pagina del catalogo es comun a todas
    las etapas: dos etapas que declaran el mismo SKU declaran la misma fila, y
    la red mide la continuidad sin inventar un segundo objeto.

    Si el CSV trae `unidad`, el caudal del nodo final se publica **tipado** por
    `(sku, unidad)` y puede traer procedencia por borde con
    `actor_declarante`/`actor_receptor`. Las filas internas siguen siendo la
    estructura de la red, pero no se publican como medicion: la frontera que el
    CSV pesa es la del nodo final. Sin `unidad` el resultado es el `flujo`
    escalar del anillo 6, byte a byte.
    """

    ruta = caso.get("csv")
    if not isinstance(ruta, str) or not ruta.strip():
        raise ValueError("el caso CSV no declara archivo")
    if not os.path.isabs(ruta):
        ruta = os.path.join(RAIZ, ruta)
    with open(ruta, "r", encoding="utf-8", newline="") as flujo:
        lector = csv.DictReader(flujo)
        columnas = set(lector.fieldnames or ())
        faltan = {"origen", "destino", "sku", "cantidad"} - columnas
        if faltan:
            raise ValueError("el CSV no trae las columnas %s" % ", ".join(sorted(faltan)))
        crudas = list(lector)
    if not crudas:
        raise ValueError("el CSV no trae filas")
    tipado = "unidad" in columnas
    for fila in crudas:
        for campo in ("origen", "destino", "sku"):
            if not isinstance(fila.get(campo), str) or not fila[campo].strip():
                raise ValueError("el CSV no nombra %s" % campo)
        fila["cantidad_entregada"] = (fila.get("cantidad_entregada") or "").strip() or fila["cantidad"]
        if tipado:
            if not isinstance(fila.get("unidad"), str) or not fila["unidad"].strip():
                raise ValueError("el CSV no nombra unidad")
            fila["unidad"] = fila["unidad"].strip().lower()
            for actor in ("actor_declarante", "actor_receptor"):
                valor = fila.get(actor) or ""
                if not isinstance(valor, str):
                    raise ValueError("el CSV no declara texto en %s" % actor)
                fila[actor] = valor.strip()
    pagina = _pagina_del_csv(crudas)
    aristas: Dict[Tuple[str, str], List[int]] = {}
    for fila in crudas:
        clave = (fila["origen"].strip(), fila["destino"].strip())
        montos = aristas.setdefault(clave, [0, 0])
        montos[0] += _entero_de_csv(fila["cantidad"], "cantidad")
        montos[1] += _entero_de_csv(fila["cantidad_entregada"], "cantidad_entregada")
    nodos = {destino for _origen, destino in aristas}
    orden: List[str] = []
    pendientes = set(nodos)
    while pendientes:
        libres = sorted(
            nodo
            for nodo in pendientes
            if not any(origen in pendientes and destino == nodo for origen, destino in aristas)
        )
        if not libres:
            raise ValueError("el CSV describe un ciclo entre etapas")
        orden.extend(libres)
        pendientes -= set(libres)
    etapas = []
    for nodo in orden:
        origenes = sorted({origen for origen, destino in aristas if destino == nodo})
        etapas.append(
            {
                "esquema": "caso-b2b/1",
                "nodo": nodo,
                "pagina": [dict(fila) for fila in pagina],
                "ramas": [
                    _recibo_del_csv(origen, nodo, pagina, "pagina_destino")
                    for origen in origenes
                ],
            }
        )
    destinos = {destino for _origen, destino in aristas}
    origenes = {origen for origen, _destino in aristas}
    sumideros = sorted(destinos - origenes)
    if len(sumideros) != 1:
        raise ValueError(
            "el CSV no tiene un unico nodo final: %s"
            % (", ".join(sumideros) if sumideros else "ninguno")
        )
    final = sumideros[0]
    if orden[-1] != final:
        raise ValueError("el orden de etapas no termina en el nodo final")
    etapas[-1]["salida"] = _recibo_del_csv(final, "cliente", pagina, "pagina_origen")
    if tipado:
        flujo: Dict[str, object] = {
            "partidas": _partidas_finales_del_csv(crudas, final)
        }
        if caso.get("conversiones") is not None:
            flujo["conversiones"] = caso["conversiones"]
    else:
        flujo = {
            "ramas": [
                {
                    "etiqueta": "%s->%s" % (origen, destino),
                    "cantidad_declarada": aristas[(origen, destino)][0],
                    "cantidad_entregada": aristas[(origen, destino)][1],
                }
                for (origen, destino) in sorted(aristas)
                if destino == final
            ]
        }
    resultado: Dict[str, object] = {
        "esquema": ESQUEMA_RED,
        "titulo": caso.get("titulo", "Red de inventario desde CSV"),
        "cliente": caso.get("cliente", "cliente no declarado"),
        "etapas": etapas,
    }
    resultado["flujo_tipado" if tipado else "flujo"] = flujo
    return resultado


def _partidas_finales_del_csv(
    filas: Sequence[Dict[str, str]], final: str
) -> List[Dict[str, object]]:
    """Agrega las filas del nodo final por `(borde, sku, unidad)`.

    Un mismo borde puede traer varios SKU; cada uno es una partida distinta.
    Dos filas del mismo borde y SKU con unidades o actores distintos no se
    eligen: se rechazan como contradiccion del CSV. El orden es canonico para
    que el digesto no dependa de como se escribio el archivo.
    """

    acumulado: Dict[Tuple[str, str, str, str], List[object]] = {}
    for fila in filas:
        if fila["destino"].strip() != final:
            continue
        clave = (
            fila["origen"].strip(),
            final,
            fila["sku"].strip(),
            fila["unidad"],
        )
        montos = acumulado.setdefault(
            clave, [0, 0, fila["actor_declarante"], fila["actor_receptor"]]
        )
        if montos[2] != fila["actor_declarante"] or montos[3] != fila["actor_receptor"]:
            raise ValueError(
                "el CSV contradice la procedencia de %s->%s/%s"
                % (clave[0], clave[1], clave[2])
            )
        montos[0] = int(montos[0]) + _entero_de_csv(fila["cantidad"], "cantidad")
        montos[1] = int(montos[1]) + _entero_de_csv(
            fila["cantidad_entregada"], "cantidad_entregada"
        )
    partidas = [
        {
            "etiqueta": "%s->%s" % (origen, destino),
            "sku": sku,
            "unidad": unidad,
            "cantidad_declarada": int(montos[0]),
            "cantidad_entregada": int(montos[1]),
            "actor_declarante": str(montos[2]),
            "actor_receptor": str(montos[3]),
        }
        for (origen, destino, sku, unidad), montos in sorted(acumulado.items())
    ]
    if not partidas:
        raise ValueError("el CSV no declara partidas en el nodo final")
    return partidas



def _normalizar_red(caso: Dict[str, object]) -> Dict[str, object]:
    if caso.get("formato") == FORMATO_RED:
        return {"formato": FORMATO_RED, "recibo": caso}
    if caso.get("esquema") == ESQUEMA_CSV:
        return _red_desde_csv(caso)
    return caso


def _flujo_de_caso(caso: Dict[str, object]) -> object:
    crudo = caso.get("flujo")
    if crudo is None:
        return None
    if not isinstance(crudo, dict) or not isinstance(crudo.get("ramas"), list):
        raise ValueError("el caudal del caso no declara ramas")
    return FlujoDeRed(
        tuple(
            CaudalDeRama(
                str(rama.get("etiqueta")),
                rama.get("cantidad_declarada"),
                rama.get("cantidad_entregada"),
            )
            for rama in crudo["ramas"]
        )
    )


def _conversiones_de_caso(crudo: object) -> Tuple[ConversionUnidad, ...]:
    """Lee la tabla de conversiones de un caso sin elegir por el usuario.

    Cada regla nombra su SKU, su unidad de origen, su unidad de destino y un
    factor entero positivo. `FlujoTipado` valida despues el grafo: dos salidas
    para un mismo origen o un ciclo se rechazan como obstruccion, no se
    resuelven a conveniencia.
    """

    if crudo is None:
        return ()
    if not isinstance(crudo, list):
        raise ValueError("las conversiones del caso no son una lista")
    conversiones: List[ConversionUnidad] = []
    for regla in crudo:
        if not isinstance(regla, dict):
            raise ValueError("la conversion del caso no es un objeto")
        for campo in ("sku", "unidad_origen", "unidad_destino"):
            valor = regla.get(campo)
            if not isinstance(valor, str) or not valor.strip():
                raise ValueError("la conversion del caso no nombra %s" % campo)
        factor = regla.get("factor_entero")
        if isinstance(factor, bool) or not isinstance(factor, int):
            raise ValueError("el factor de conversion no es un entero")
        conversiones.append(
            ConversionUnidad(
                sku=regla["sku"],
                unidad_origen=regla["unidad_origen"],
                unidad_destino=regla["unidad_destino"],
                factor_entero=factor,
            )
        )
    return tuple(conversiones)


def _flujo_tipado_de_caso(caso: Dict[str, object]) -> object:
    crudo = caso.get("flujo_tipado")
    if crudo is None:
        return None
    if not isinstance(crudo, dict) or not isinstance(crudo.get("partidas"), list):
        raise ValueError("el caudal tipado del caso no declara partidas")
    partidas: List[PartidaTipada] = []
    for partida in crudo["partidas"]:
        if not isinstance(partida, dict):
            raise ValueError("la partida del caudal tipado no es un objeto")
        for campo in ("etiqueta", "sku", "unidad"):
            if not isinstance(partida.get(campo), str) or not partida[campo].strip():
                raise ValueError("la partida del caudal tipado no nombra %s" % campo)
        for campo in ("actor_declarante", "actor_receptor"):
            valor = partida.get(campo, "")
            if not isinstance(valor, str):
                raise ValueError("la procedencia del caudal tipado no es texto")
        partidas.append(
            PartidaTipada(
                etiqueta=partida["etiqueta"],
                sku=partida["sku"],
                unidad=partida["unidad"],
                cantidad_declarada=partida.get("cantidad_declarada"),
                cantidad_entregada=partida.get("cantidad_entregada"),
                actor_declarante=partida.get("actor_declarante", ""),
                actor_receptor=partida.get("actor_receptor", ""),
            )
        )
    return FlujoTipado(tuple(partidas), _conversiones_de_caso(crudo.get("conversiones")))


def _red(caso: Dict[str, object]) -> ReciboRed:
    caso = _normalizar_red(caso)
    if caso.get("formato") == FORMATO_RED:
        return desde_dict_red(caso["recibo"])
    etapas = caso.get("etapas")
    if not isinstance(etapas, list) or len(etapas) < 2:
        raise ValueError("la red no trae al menos dos etapas")
    compuestas = [componer_desde_externos(etapa) for etapa in etapas]
    nodo = caso.get("nodo")
    return componer_red_dag(
        tuple(compuestas),
        nodo if isinstance(nodo, str) and nodo.strip() else None,
        flujo=_flujo_de_caso(caso),
        flujo_tipado=_flujo_tipado_de_caso(caso),
    )


def _procedencia_red(caso: Dict[str, object]) -> Dict[str, object]:
    if caso.get("formato") == FORMATO_RED:
        recibo = caso["recibo"]
        etapas = [
            {"nodo": etapa["nodo"], "ramas": [], "salida": None}
            for etapa in recibo.get("etapas", [])
        ]
        return {
            "esquema": FORMATO_PROCEDENCIA_RED,
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": etapas,
        }
    etapas = caso.get("etapas")
    if not isinstance(etapas, list):
        raise ValueError("la red no trae etapas")
    salida_etapas = []
    for etapa in etapas:
        procedencia = _procedencia(etapa)
        salida_etapas.append(
            {
                "nodo": etapa.get("nodo"),
                "ramas": procedencia["ramas"],
                "salida": procedencia["salida"],
            }
        )
    return {
        "esquema": FORMATO_PROCEDENCIA_RED,
        "fuente": "examples/generar_dictamen_b2b.py",
        "etapas": sorted(salida_etapas, key=lambda etapa: str(etapa["nodo"])),
    }


def _tabla_red(red: ReciboRed) -> List[str]:
    lineas = [
        "| etapa | borde | frontera | veredicto | ¿sostiene? |",
        "|---|---|---|---|---|",
    ]
    etapas = {etapa.nodo: etapa for etapa in red.etapas}
    for frontera in red.fronteras:
        etapa = etapas[frontera.destino]
        lineas.append(
            "| `%s` | `%s` | %s | %s | %s |"
            % (
                frontera.destino,
                frontera.etiqueta,
                frontera.estado.value,
                etapa.veredicto.value,
                "si" if frontera.cierra and etapa.sostiene else "no",
            )
        )
    if red.flujo is not None:
        lineas.extend(
            [
                "",
                "| borde final | declarado | entregado | delta |",
                "|---|---|---|---|",
            ]
        )
        for rama in red.flujo.ramas:
            lineas.append(
                "| `%s` | %d | %d | %+d |"
                % (
                    rama.etiqueta,
                    rama.cantidad_declarada,
                    rama.cantidad_entregada,
                    rama.delta,
                )
            )
    if red.flujo_tipado is not None:
        lineas.extend(
            [
                "",
                "| borde | sku | unidad | declarado | entregado | delta | declarante | receptor |",
                "|---|---|---|---|---|---|---|---|",
            ]
        )
        for partida in red.flujo_tipado.partidas:
            lineas.append(
                "| `%s` | `%s` | %s | %d | %d | %+d | %s | %s |"
                % (
                    partida.etiqueta,
                    partida.sku,
                    partida.unidad,
                    partida.cantidad_declarada,
                    partida.cantidad_entregada,
                    partida.delta,
                    partida.actor_declarante or "—",
                    partida.actor_receptor or "—",
                )
            )
        lineas.extend(
            [
                "",
                "| fibra (sku, unidad) | declarado | entregado | delta_flujo | cierra |",
                "|---|---|---|---|---|",
            ]
        )
        for sku, unidad, declarado, entregado, delta in red.flujo_tipado.por_tipo:
            lineas.append(
                "| `%s` | %s | %d | %d | %+d | %s |"
                % (
                    sku,
                    unidad,
                    declarado,
                    entregado,
                    delta,
                    "si" if delta == 0 else "no",
                )
            )
        if red.flujo_tipado.conversiones:
            lineas.extend(
                [
                    "",
                    "| conversion | sku | origen | destino | factor entero |",
                    "|---|---|---|---|---|",
                ]
            )
            for conversion in red.flujo_tipado.conversiones:
                lineas.append(
                    "| `%s` | `%s` | %s | %s | %d |"
                    % (
                        "%s:%s->%s"
                        % (
                            conversion.sku,
                            conversion.unidad_origen,
                            conversion.unidad_destino,
                        ),
                        conversion.sku,
                        conversion.unidad_origen,
                        conversion.unidad_destino,
                        conversion.factor_entero,
                    )
                )
        incidencia = red.incidencia
        assert incidencia is not None
        lineas.extend(
            [
                "",
                "**Incidencia ∂₁:** %d vertices · %d bordes · rango %d · nucleo %d · "
                "sin medir %d · `grados_libertad_no_medidos = %d`"
                % (
                    incidencia["filas"],
                    incidencia["columnas"],
                    incidencia["rango"],
                    incidencia["nucleo"],
                    len(incidencia["sin_medir"]),
                    incidencia["grados_libertad_no_medidos"],
                ),
            ]
        )
        pivotes = red.pivotes_para_cerrar
        if pivotes:
            lineas.extend(
                [
                    "",
                    "**Pivotes para cerrar:** %s. Medir esos bordes deja "
                    "`grados_libertad_no_medidos = 0`."
                    % ", ".join("`%s`" % pivote for pivote in pivotes),
                ]
            )
        fugas = red.nodos_con_fuga
        if fugas:
            lineas.extend(
                [
                    "",
                    "| fuga nodal | sku | unidad | delta (entra - sale) |",
                    "|---|---|---|---|",
                ]
            )
            for nodo, sku, unidad, delta in fugas:
                lineas.append(
                    "| `%s` | `%s` | %s | %+d |" % (nodo, sku, unidad, delta)
                )
    return lineas


def _dictamen_red(caso: Dict[str, object], red: ReciboRed) -> str:
    titulo = str(caso.get("titulo", "Dictamen de red multi-etapa"))
    cliente = str(caso.get("cliente", "cliente no declarado"))
    binario = "CONSERVA" if red.conservado else "NO CONSERVA"
    lineas = [
        "# %s" % titulo,
        "",
        "**Cliente:** %s  " % cliente,
        "**Nodo final:** `%s`  " % red.nodo,
        "**Etapas:** %d · **fuentes raiz:** %d · **masa:** %d (ingenua %d)  "
        % (len(red.etapas), len(red.fuentes_raiz), red.masa, red.masa_ingenua),
        "**Veredicto:** `%s` — **%s**  " % (red.veredicto.value, binario),
        "**Digest de la red:** `%s`" % red.digest(),
        "",
        "## Tabla de etapas y caudal",
        "",
        *_tabla_red(red),
        "",
        "## Caudal del nodo final",
        "",
    ]
    if red.flujo_tipado is not None:
        lineas.append(
            "El caudal tipado declara **%d** y entrega **%d**; "
            "`delta_flujo = %+d` sobre %d partidas y la frontera global **%s**. "
            "Cada fibra `(sku, unidad)` se publica por separado: una ganancia en "
            "una fibra no compensa una perdida en otra."
            % (
                red.flujo_tipado.cantidad_declarada,
                red.flujo_tipado.cantidad_entregada,
                red.flujo_tipado.delta_flujo,
                len(red.flujo_tipado.partidas),
                "cierra" if red.flujo_tipado.cierra else "no cierra",
            )
        )
        if red.flujo_tipado.conversiones:
            reglas = ", ".join(
                "`%s` (%s→%s ×%d)"
                % (
                    conversion.sku,
                    conversion.unidad_origen,
                    conversion.unidad_destino,
                    conversion.factor_entero,
                )
                for conversion in red.flujo_tipado.conversiones
            )
            lineas.append(
                "La red declara conversiones enteras y lleva cada partida a su "
                "unidad terminal antes de sumar: %s. Sin esa regla, un SKU con dos "
                "unidades seria una obstruccion, no una eleccion." % reglas
            )
        fugas = red.nodos_con_fuga
        incidencia = red.incidencia
        assert incidencia is not None
        if fugas:
            detalles = ", ".join(
                "`%s` %s/%s %+d" % (nodo, sku, unidad, delta)
                for nodo, sku, unidad, delta in fugas
            )
            lineas.append(
                "**Hay fuga nodal** en %d vertice(s) interior(es): %s. La suma de "
                "saldos por vertice debe ser `∂₁f = 0`; una perdida intermedia no se "
                "compensa aunque el nodo final cuadre, y el veredicto cae a "
                "`frontera_rota`." % (len(fugas), detalles)
            )
        else:
            lineas.append(
                "En cada vertice interior con incidencia completa se cumple "
                "`∂₁f = 0`; no hay fuga nodal que el total final pueda esconder."
            )
        cortes = red.cortes_con_fuga
        if cortes:
            lineas.extend(
                [
                    "",
                    "**Cortes ciegos con fuga (anillo 9a).** Los vertices "
                    "interiores unidos por bordes que ninguna partida mide se "
                    "contraen en un solo `U`; si su borde medido no cierra, la "
                    "masa se pierde dentro del corte y el veredicto cae a "
                    "`frontera_rota`.",
                    "",
                    "| corte | sku | unidad | residual (entra - sale) | frontera |",
                    "|---|---|---|---|---|",
                ]
            )
            for corte in cortes:
                lineas.append(
                    "| `%s` | `%s` | %s | %+d | %s |"
                    % (
                        " ".join(corte.vertices),
                        corte.sku,
                        corte.unidad,
                        corte.residual,
                        ", ".join("`%s`" % etiqueta for etiqueta in corte.frontera),
                    )
                )
        obstrucciones = red.obstrucciones_positividad
        if obstrucciones:
            lineas.extend(
                [
                    "",
                    "**Obstrucciones de positividad (anillo 9b).** El sistema "
                    "`M x = b` del corte no tiene solucion con `x >= 0`: el "
                    "borde ciego tendria que transportar una cantidad negativa. "
                    "No es una eleccion entre flujos, es una frontera rota.",
                    "",
                    "| corte | sku | unidad | bordes ciegos | delta agregado |",
                    "|---|---|---|---|---|",
                ]
            )
            for obstruccion in obstrucciones:
                lineas.append(
                    "| `%s` | `%s` | %s | %s | %+d |"
                    % (
                        " ".join(obstruccion.vertices),
                        obstruccion.sku,
                        obstruccion.unidad,
                        ", ".join("`%s`" % etiqueta for etiqueta in obstruccion.bordes),
                        obstruccion.delta_agregado,
                    )
                )
        deducidos = red.flujos_deducidos
        if deducidos:
            lineas.extend(
                [
                    "",
                    "**Flujos deducidos (anillo 9b).** La no-negatividad y el "
                    "resto de la red fijan estos bordes ciegos; dejan de ser "
                    "grados de libertad. Deducir no convierte una fuga en "
                    "conservacion: solo retira la incertidumbre.",
                    "",
                    "| borde | sku | unidad | cantidad forzada |",
                    "|---|---|---|---|",
                ]
            )
            for deducido in deducidos:
                lineas.append(
                    "| `%s` | `%s` | %s | %d |"
                    % (
                        deducido.etiqueta,
                        deducido.sku,
                        deducido.unidad,
                        deducido.cantidad,
                    )
                )
        intervalos = red.intervalos_flujo_ciego
        if intervalos:
            lineas.extend(
                [
                    "",
                    "**Intervalos de flujo ciego (anillo 10a).** El corte no fija "
                    "estos bordes, pero el borde medido los acota. La banda es "
                    "exacta y el auditor puede afirmar que el caudal cae dentro "
                    "sin inventar un promedio; la incertidumbre no rompe la "
                    "frontera.",
                    "",
                    "| borde | sku | unidad | minimo | maximo |",
                    "|---|---|---|---|---|",
                ]
            )
            for intervalo in intervalos:
                lineas.append(
                    "| `%s` | `%s` | %s | %s | %s |"
                    % (
                        intervalo.etiqueta,
                        intervalo.sku,
                        intervalo.unidad,
                        intervalo.minimo,
                        intervalo.maximo,
                    )
                )
        no_acotadas = red.aristas_no_acotadas
        if no_acotadas:
            lineas.extend(
                [
                    "",
                    "**Aristas no acotadas (anillo 10a).** El sistema tiene una "
                    "direccion no negativa en su nucleo: el corte puede "
                    "transportar tanto como quiera sin mover un borde medido. "
                    "No es una fuga —no sobra ni falta masa— sino circulacion "
                    "libre que la red no fija.",
                    "",
                    "| borde | sku | unidad | minimo | maximo | motivo |",
                    "|---|---|---|---|---|---|",
                ]
            )
            for arista in no_acotadas:
                lineas.append(
                    "| `%s` | `%s` | %s | %s | inf | %s |"
                    % (
                        arista.etiqueta,
                        arista.sku,
                        arista.unidad,
                        arista.minimo,
                        arista.motivo,
                    )
                )
        integridad = red.obstrucciones_integridad
        if integridad:
            lineas.extend(
                [
                    "",
                    "**Obstrucciones de integridad (anillo 10b/10c).** El corte "
                    "es racionalmente factible, pero los bordes ciegos se "
                    "denominan en la unidad mayor declarada y el balance medido "
                    "no es multiplo de su granularidad: no hay un numero entero "
                    "de cajas que lo cierre. La frontera cae a `frontera_rota`.",
                    "",
                    "| corte | sku | unidad | granularidad | residuos | bordes |",
                    "|---|---|---|---|---|---|",
                ]
            )
            for obstruccion in integridad:
                lineas.append(
                    "| `%s` | `%s` | %s | %d | %s | %s |"
                    % (
                        " ".join(obstruccion.vertices),
                        obstruccion.sku,
                        obstruccion.unidad,
                        obstruccion.granularidad,
                        ", ".join(
                            "%s mod %d = %d"
                            % (vertice, obstruccion.granularidad, resto)
                            for vertice, resto in obstruccion.residuos
                        ),
                        ", ".join("`%s`" % etiqueta for etiqueta in obstruccion.bordes),
                    )
                )
        estructural = incidencia.get("grados_libertad_estructurales")
        if red.pivotes_para_cerrar:
            lineas.append(
                "Quedan **%d** grados de libertad no medidos. Los pivotes para "
                "cerrar son %s: medir esos bordes reduce la nulidad de la "
                "incidencia sin medir a cero."
                % (
                    incidencia["grados_libertad_no_medidos"],
                    ", ".join("`%s`" % pivote for pivote in red.pivotes_para_cerrar),
                )
            )
        elif estructural is not None:
            lineas.append(
                "La nulidad estructural era **%d**, pero la no-negatividad ya "
                "forzo **%d** borde(s) ciego(s): `grados_libertad_no_medidos = 0`."
                % (estructural, len(deducidos))
            )
        else:
            lineas.append(
                "`grados_libertad_no_medidos = 0`: la incidencia medida determina "
                "todos los bordes sin medir de la red."
            )
    elif red.flujo is None:
        lineas.append(
            "La red no declara caudal: certifica continuidad de bytes entre etapas, "
            "no cantidades. Un lote sin pesar no se publica como cuadrado."
        )
    else:
        lineas.append(
            "La particion declara **%d** y entrega **%d**; `delta_flujo = %+d` y la "
            "frontera global **%s**."
            % (
                red.flujo.cantidad_declarada,
                red.flujo.cantidad_entregada,
                red.flujo.delta_flujo,
                "cierra" if red.flujo.cierra else "no cierra",
            )
        )
    lineas.extend(
        [
            "",
            "## Impacto operativo",
            "",
        ]
    )
    if red.conservado:
        lineas.append(
            "La red conserva: cada etapa habla de la misma pagina que la anterior y, "
            "cuando hay caudal, cada borde final entrega lo que declaro. El gate de "
            "CI puede cargar el catalogo y cerrar la orden."
        )
    else:
        lineas.append(
            "La red **no** conserva. El gate de CI debe detenerse en RC 1: alguna "
            "etapa rompio la frontera, alguna rama no sostiene, la particion del "
            "nodo final no cuadra o una fuga nodal deja masa fuera de la red. La "
            "tabla nombra el borde o el vertice exacto."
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
            "`RC 0` si la red es valida y conserva; `RC 1` si es valida y no conserva; "
            "`RC 2` si un digesto, una etapa o el caudal no se siguen de sus fuentes.",
            "",
            "## Limite",
            "",
            "La red certifica continuidad de bytes entre etapas y aritmetica exacta del "
            "caudal declarado; no prueba que cada etapa pesara el lote. "
            + (
                "El caudal tipado exige una sola unidad terminal por SKU en las "
                "partidas medidas; solo convierte cuando el caso declara una tabla "
                "de conversion entera y aciclica, y no certifica los bordes que "
                "quedaron sin medir: `grados_libertad_no_medidos` publica cuantos, "
                "`pivotes_para_cerrar` nombra cuales medir para cerrarlos y un "
                "corte ciego se contrae en `U`: si su borde medido no cierra o "
                "exige un flujo negativo, se publica como corte con fuga u "
                "obstruccion de positividad y la red no conserva."
                if red.flujo_tipado is not None
                else "Sin caudal tipado, la unidad no se comprueba."
            ),
            "",
        ]
    )
    return "\n".join(lineas)


def _tabla(dag: ReciboDag) -> List[str]:
    lineas = [
        "| rama | frontera | veredicto | ¿sostiene? |",        "|---|---|---|---|",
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


def _nombres(caso: Dict[str, object]) -> Tuple[str, ...]:
    return ARTEFACTOS_RED if _es_red(caso) else ARTEFACTOS


def generar(
    caso: Dict[str, object], directorio: str
) -> Tuple[Tuple[str, ...], List[int]]:
    nombres = _nombres(caso)
    os.makedirs(directorio, exist_ok=True)
    if _es_red(caso):
        red = _red(caso)
        if caso.get("formato") == FORMATO_RED and any(
            etapa.metadatos for etapa in red.etapas
        ):
            raise ValueError("una red precompuesta con metadatos no trae su procedencia")
        normalizado = _normalizar_red(caso)
        cuerpo = a_dict_red(red)
        procedencia = _procedencia_red(normalizado)
        escritos = [
            _escribir(os.path.join(directorio, "recibo.json"), _json_canonico(cuerpo)),
            _escribir(
                os.path.join(directorio, "procedencia.json"),
                _json_canonico(procedencia),
            ),
        ]
        with open(PLANTILLA, "rb") as flujo:
            plantilla = flujo.read()
        with open(os.path.join(directorio, "verificar_recibo.py"), "wb") as flujo:
            flujo.write(plantilla)
        escritos.append(len(plantilla))
        escritos.append(
            _escribir(
                os.path.join(directorio, "DICTAMEN_EJECUTIVO.md"),
                _dictamen_red(normalizado, red),
            )
        )
        return nombres, escritos
    if caso.get("formato") == FORMATO_DAG:
        dag = desde_dict_dag(caso)
        if dag.metadatos:
            raise ValueError("un recibo precompuesto con metadatos no trae su procedencia")
        procedencia: Dict[str, object] = {
            "esquema": "procedencia-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "ramas": [],
            "salida": None,
        }
    else:
        dag = componer_desde_externos(caso)
        procedencia = _procedencia(caso)
    escritos = [
        _escribir(
            os.path.join(directorio, "recibo_dag.json"), _json_canonico(a_dict_dag(dag))
        ),
        _escribir(
            os.path.join(directorio, "procedencia.json"), _json_canonico(procedencia)
        ),
    ]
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
    return nombres, escritos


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
    """Cinco comprobaciones para el DAG; las de red para una red, sin relojes."""

    if _es_red(caso):
        return _auto_test_red(caso)
    return _auto_test_dag(caso)


def _auto_test_dag(caso: Dict[str, object]) -> int:
    primero = tempfile.mkdtemp(prefix="dictamen-b2b-a-")
    segundo = tempfile.mkdtemp(prefix="dictamen-b2b-b-")
    try:
        nombres, _ = generar(caso, primero)
        generar(caso, segundo)
        # 1 · el paquete se emite completo y es determinista byte a byte.
        for nombre in nombres:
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


def _cargar_verificador(directorio: str):
    ruta = os.path.join(directorio, "verificar_recibo.py")
    especificacion = _importlib_util.spec_from_file_location("verificador_red", ruta)
    if especificacion is None or especificacion.loader is None:
        raise RuntimeError("no se pudo cargar el verificador")
    modulo = _importlib_util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def _mutaciones_que_escapan(verificar, documento, referencia) -> int:
    """Cuenta mutaciones de un byte significativo que el verificador no ve.

    Se recorre la serializacion canonica y se cambia cada byte que no sea
    espacio por otro distinto: un cambio tiene que romper el JSON o el
    veredicto. Los bytes de espacio se omiten porque no son parte del
    documento, no de su representacion.
    """

    escapadas = 0
    texto = _json_canonico(documento)
    for indice in range(len(texto)):
        original = texto[indice]
        if original in " \n\t\r":
            continue
        reemplazo = "x" if original != "x" else "y"
        mutado = texto[:indice] + reemplazo + texto[indice + 1 :]
        try:
            datos = json.loads(mutado)
        except ValueError:
            continue
        try:
            verificar(datos, referencia)
        except Exception:  # noqa: BLE001 - cualquier rechazo cuenta
            continue
        escapadas += 1
    return escapadas


def _caso_csv_sintetico(
    directorio: str,
    nombre: str,
    filas: Sequence[Sequence[object]],
    conversiones: object = None,
) -> Dict[str, object]:
    """Escribe un CSV de autotest y devuelve el caso CSV que lo consume."""

    ruta = os.path.join(directorio, nombre)
    with open(ruta, "w", encoding="utf-8", newline="") as flujo:
        escritor = csv.writer(flujo)
        escritor.writerow(
            ["origen", "destino", "sku", "cantidad", "cantidad_entregada", "unidad"]
        )
        for fila in filas:
            escritor.writerow(list(fila))
    caso: Dict[str, object] = {
        "esquema": ESQUEMA_CSV,
        "csv": ruta,
        "titulo": "Red sintetica de autotest",
        "cliente": "autotest",
    }
    if conversiones is not None:
        caso["conversiones"] = conversiones
    return caso


def _auto_test_anillo8(directorio: str) -> int:
    """Ejercita fuga nodal, pivotes y conversion entera con recibos sinteticos.

    El diamante `a1,a2 -> b,c -> fin` deja cuatro bordes de entrada sin medir;
    su submatriz tiene nulidad uno y `pivotes_para_cerrar` debe nombrar el borde
    que la cierra. La conversion `1 caja = 12 pieza` debe sumar en la unidad
    terminal, y la misma red sin regla debe rechazarse. Nada de esto toca los
    paquetes versionados: son casos temporales del autotest.
    """

    diamante = [
        ("a1", "b", "SKU-1", 12, 12, "pieza"),
        ("a2", "b", "SKU-1", 12, 12, "pieza"),
        ("a1", "c", "SKU-1", 12, 12, "pieza"),
        ("a2", "c", "SKU-1", 12, 12, "pieza"),
        ("b", "fin", "SKU-1", 24, 24, "pieza"),
        ("c", "fin", "SKU-1", 24, 24, "pieza"),
    ]
    base = [
        ("a1", "b", "SKU-1", 1, 1, "caja"),
        ("a2", "b", "SKU-1", 1, 1, "caja"),
        ("a1", "c", "SKU-1", 12, 12, "pieza"),
        ("a2", "c", "SKU-1", 12, 12, "pieza"),
        ("b", "fin", "SKU-1", 2, 2, "caja"),
        ("c", "fin", "SKU-1", 24, 24, "pieza"),
    ]
    regla = [
        {
            "sku": "SKU-1",
            "unidad_origen": "caja",
            "unidad_destino": "pieza",
            "factor_entero": 12,
        }
    ]
    # 1 · pivotes: la nulidad sin medir es uno y el pivote es un borde real.
    pivotes = _caso_csv_sintetico(directorio, "autotest-pivotes.csv", diamante)
    red = _red(pivotes)
    incidencia = red.incidencia
    assert incidencia is not None
    if incidencia["grados_libertad_no_medidos"] != 1:
        print("AUTOTEST | fallo | el diamante no deja un grado de libertad")
        return 1
    if len(red.pivotes_para_cerrar) != 1:
        print("AUTOTEST | fallo | los pivotes no son la nulidad sin medir")
        return 1
    if red.pivotes_para_cerrar[0] not in incidencia["sin_medir"]:
        print("AUTOTEST | fallo | el pivote no es un borde sin medir")
        return 1
    # 2 · conversion entera: 1 caja = 12 pieza suma en pieza y conserva.
    convertido = _caso_csv_sintetico(directorio, "autotest-conversion.csv", base, regla)
    red_convertida = _red(convertido)
    if not red_convertida.conservado:
        print("AUTOTEST | fallo | la conversion no conserva")
        return 1
    tipos = {
        (sku, unidad)
        for sku, unidad, _d, _e, _delta in red_convertida.flujo_tipado.por_tipo
    }
    if tipos != {("SKU-1", "pieza")}:
        print("AUTOTEST | fallo | la conversion no unifica la unidad terminal")
        return 1
    # 3 · la misma conversion con merma no conserva.
    merma = [list(fila) for fila in base]
    merma[-1][4] = 23
    caso_merma = _caso_csv_sintetico(
        directorio, "autotest-merma.csv", merma, regla
    )
    red_merma = _red(caso_merma)
    if red_merma.conservado:
        print("AUTOTEST | fallo | la merma con conversion se declaro conservada")
        return 1
    # 4 · sin regla, dos unidades del mismo SKU son una obstruccion.
    try:
        _red(_caso_csv_sintetico(directorio, "autotest-sin-regla.csv", base))
    except Exception:  # noqa: BLE001 - cualquier rechazo tipado cuenta
        pass
    else:
        print("AUTOTEST | fallo | la red acepto dos unidades sin conversion")
        return 1
    # 5 · los tres recibos sinteticos pasan por el verificador autonomo.
    esperados = (
        (pivotes, 0),
        (convertido, 0),
        (caso_merma, 1),
    )
    for indice, (caso, rc) in enumerate(esperados):
        destino = os.path.join(directorio, "autotest-paquete-%d" % indice)
        generar(caso, destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete sintetico %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red sintetica %d" % indice)
            return 1
    return 0


def _auto_test_anillo9(directorio: str) -> int:
    """Ejercita corte contraido, obstruccion y flujo forzado (anillo 9).

    Tres redes sinteticas: un corte ciego cuyo borde medido pierde masa, un
    corte que exigiria un caudal negativo y un borde ciego que queda forzado a
    una cantidad unica. Las tres pasan por el verificador autonomo emitido: la
    fuga y la obstruccion devuelven RC 1, la deduccion RC 0. Nada de esto toca
    los paquetes versionados.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str, veredicto=VeredictoDeComposicion.INTACTA):
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=veredicto,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(etapas, partidas) -> ReciboRed:
        return componer_red_dag(
            tuple(etapas),
            flujo_tipado=FlujoTipado(
                tuple(PartidaTipada(*partida) for partida in partidas), ()
            ),
        )

    # 1 · 9a: {b,c} es un solo U; el borde medido entra 20 y sale 15.
    red_fuga = red_de(
        (
            etapa("b", ("a1", "a2")),
            etapa("c", ("b", "e")),
            etapa("d", ("c", "f")),
        ),
        (
            ("a1->b", "SKU-1", "pieza", 5, 5),
            ("a2->b", "SKU-1", "pieza", 5, 5),
            ("e->c", "SKU-1", "pieza", 10, 10),
            ("c->d", "SKU-1", "pieza", 15, 15),
            ("f->d", "SKU-1", "pieza", 10, 10),
        ),
    )
    if [corte.vertices for corte in red_fuga.cortes_con_fuga] != [("b", "c")]:
        print("AUTOTEST | fallo | el corte ciego no se contrajo en un vertice")
        return 1
    if red_fuga.cortes_con_fuga[0].residual != 5:
        print("AUTOTEST | fallo | el residual del corte no es el borde medido")
        return 1
    if red_fuga.conservado or red_fuga.veredicto.value != "frontera_rota":
        print("AUTOTEST | fallo | la fuga del corte no rompio la frontera")
        return 1
    # 2 · 9b: b recibe 120 medidos y declara 100; -x = 20 no tiene x >= 0.
    red_obstruccion = red_de(
        (etapa("b", ("u", "a")), etapa("d", ("b", "f"))),
        (
            ("a->b", "SKU-1", "pieza", 120, 120),
            ("b->d", "SKU-1", "pieza", 100, 100),
            ("f->d", "SKU-1", "pieza", 0, 0),
        ),
    )
    if [ob.bordes for ob in red_obstruccion.obstrucciones_positividad] != [("u->b",)]:
        print("AUTOTEST | fallo | la rama ciega negativa no se publico")
        return 1
    if red_obstruccion.conservado:
        print("AUTOTEST | fallo | la obstruccion de positividad conservo")
        return 1
    # 3 · 9b: b declara 30 sin recibir nada medido; su unica rama es 30.
    red_deduccion = red_de(
        (etapa("b", ("u", "a")), etapa("d", ("b", "f"))),
        (
            ("a->b", "SKU-1", "pieza", 0, 0),
            ("b->d", "SKU-1", "pieza", 30, 30),
            ("f->d", "SKU-1", "pieza", 0, 0),
        ),
    )
    if [
        (d.etiqueta, d.cantidad) for d in red_deduccion.flujos_deducidos
    ] != [("u->b", 30)]:
        print("AUTOTEST | fallo | la rama ciega no quedo forzada a 30")
        return 1
    incidencia = red_deduccion.incidencia
    assert incidencia is not None
    if incidencia["grados_libertad_no_medidos"] != 0:
        print("AUTOTEST | fallo | la deduccion no cerro los grados de libertad")
        return 1
    if not red_deduccion.conservado:
        print("AUTOTEST | fallo | la deduccion informativa rompio la red")
        return 1
    # 4 · el verificador autonomo reproduce el RC de cada red sintetica.
    esperados = ((red_fuga, 1), (red_obstruccion, 1), (red_deduccion, 0))
    for indice, (red, rc) in enumerate(esperados):
        caso = a_dict_red(red)
        destino = os.path.join(directorio, "autotest-anillo9-%d" % indice)
        generar(caso, destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete del anillo 9 %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red %d" % indice)
            return 1
    return 0


def _auto_test_anillo10(directorio: str) -> int:
    """Ejercita intervalo, circulacion libre e integridad (anillo 10).

    Cuatro redes sinteticas: una arista ciega acotada en `[10, 15]`, dos ramas
    ciegas paralelas con techo infinito, un corte `2x1 + 2x2 = 5` que solo se
    cierra con media caja y el mismo corte con `6`, que si tiene entero. Las
    cuatro pasan por el verificador autonomo emitido: la obstruccion devuelve
    RC 1 y las demas RC 0. Nada de esto toca los paquetes versionados.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str, veredicto=VeredictoDeComposicion.INTACTA):
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=veredicto,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(etapas, partidas, conversiones=()) -> ReciboRed:
        return componer_red_dag(
            tuple(etapas),
            flujo_tipado=FlujoTipado(
                tuple(PartidaTipada(*partida) for partida in partidas),
                tuple(conversiones),
            ),
        )

    # 1 · 10a: w y v son interiores; w->v no la mide nadie y el borde medido
    # entra 10 por w y sale 15 por v, asi que el caudal cae en [10, 15].
    red_intervalo = red_de(
        (
            etapa("w", ("u", "m")),
            etapa("v", ("w", "a")),
            etapa("z", ("v", "zz")),
        ),
        (
            ("m->w", "SKU-1", "pieza", 10, 10),
            ("v->z", "SKU-1", "pieza", 15, 15),
            ("zz->z", "SKU-1", "pieza", 0, 0),
        ),
    )
    if [
        (i.etiqueta, i.minimo, i.maximo) for i in red_intervalo.intervalos_flujo_ciego
    ] != [("w->v", 10, 15)]:
        print("AUTOTEST | fallo | la arista ciega no publico su banda [10, 15]")
        return 1
    if not red_intervalo.conservado:
        print("AUTOTEST | fallo | la incertidumbre acotada rompio la frontera")
        return 1

    # 2 · 10a: dos ramas ciegas del SKU-2 entran a b; la salida medida es del
    # SKU-1, asi que ninguna las acota: circulacion libre, techo infinito.
    red_no_acotada = red_de(
        (etapa("b", ("a", "u", "m")), etapa("d", ("b", "f"))),
        (
            ("m->b", "SKU-2", "pieza", 10, 10),
            ("b->d", "SKU-1", "pieza", 40, 40),
            ("f->d", "SKU-1", "pieza", 0, 0),
        ),
    )
    if [
        (arista.etiqueta, arista.motivo) for arista in red_no_acotada.aristas_no_acotadas
    ] != [("a->b", "circulacion_libre"), ("u->b", "circulacion_libre")]:
        print("AUTOTEST | fallo | las ramas paralelas no se declararon libres")
        return 1
    if not red_no_acotada.conservado:
        print("AUTOTEST | fallo | la circulacion libre se confundio con una fuga")
        return 1

    # 3 · 10b: v recibe dos bordes ciegos y declara 5 piezas; con 1 caja = 2
    # piezas, 2 x1 + 2 x2 = 5 es racionalmente factible y no tiene entero.
    def red_con_cantidad(cantidad: int) -> ReciboRed:
        return red_de(
            (etapa("v", ("a", "u")), etapa("z", ("v", "zz"))),
            (
                ("v->z", "SKU-1", "pieza", cantidad, cantidad),
                ("zz->z", "SKU-1", "pieza", 0, 0),
            ),
            (ConversionUnidad("SKU-1", "caja", "pieza", 2),),
        )

    red_integridad = red_con_cantidad(5)
    if [
        (o.granularidad, o.residuos, o.delta_agregado)
        for o in red_integridad.obstrucciones_integridad
    ] != [(2, (("v", 1),), -5)]:
        print("AUTOTEST | fallo | 2x1 + 2x2 = 5 no se publico como obstruccion")
        return 1
    if red_integridad.conservado:
        print("AUTOTEST | fallo | la obstruccion de integridad conservo")
        return 1
    # 4 · 10b: el mismo corte con 6 tiene 3 cajas enteras: cero falsos positivos.
    red_entera = red_con_cantidad(6)
    if red_entera.obstrucciones_integridad or not red_entera.conservado:
        print("AUTOTEST | fallo | 2x1 + 2x2 = 6 se marco como obstruccion")
        return 1

    # 5 · el verificador autonomo reproduce el RC de cada red sintetica.
    esperados = (
        (red_intervalo, 0),
        (red_no_acotada, 0),
        (red_integridad, 1),
        (red_entera, 0),
    )
    for indice, (red, rc) in enumerate(esperados):
        destino = os.path.join(directorio, "autotest-anillo10-%d" % indice)
        generar(a_dict_red(red), destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete del anillo 10 %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red %d" % indice)
            return 1
    return 0


def _auto_test_anillo11(directorio: str) -> int:
    """Ejercita empaques heterogeneos, techos y testigos de Farkas (anillo 11).

    Tres redes sinteticas sobre el mismo corte ciego: `12 x1 + 10 x2 = 14` no
    tiene combinacion entera no negativa (Frobenius), `= 22` si (`12 + 10`), y
    `= 30` con una caja por arista excede el techo y publica su certificado
    entero. La primera y la tercera devuelven RC 1; la segunda RC 0.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    v = etapa("v", ("a", "u"))
    z = etapa("z", ("v", "zz"))
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
    )

    def red_de(cantidad: int, capacidades=()) -> ReciboRed:
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                empaques,
                tuple(capacidades),
            ),
        )

    # 1 · 11a: 12 x1 + 10 x2 = 14 es factible en racionales (gcd 2 divide),
    # pero 14 < 22 y no es combinacion entera: obstruccion de Frobenius.
    red_frobenius = red_de(14)
    if [
        (o.motivo, o.granularidad, o.objetivo, o.empaques, o.vertices)
        for o in red_frobenius.obstrucciones_integridad
    ] != [
        (
            "frobenius_no_representable",
            2,
            14,
            (("a->v", 12), ("u->v", 10)),
            ("v",),
        )
    ]:
        print("AUTOTEST | fallo | 12x1 + 10x2 = 14 no se publico como Frobenius")
        return 1
    if red_frobenius.conservado:
        print("AUTOTEST | fallo | la obstruccion de Frobenius conservo")
        return 1

    # 2 · 11a: 22 = 12 + 10 si se representa: cero falsos positivos.
    red_representable = red_de(22)
    if red_representable.obstrucciones_integridad or not red_representable.conservado:
        print("AUTOTEST | fallo | 12 + 10 = 22 se marco como obstruccion")
        return 1

    # 3 · 11b y 11c: con una caja por arista, 12 x1 + 10 x2 = 30 no cabe en
    # los techos (maximo 22) y el certificado entero de Farkas lo demuestra.
    red_capacidad = red_de(
        30,
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 1),
        ),
    )
    if [
        (o.vertices, o.bordes, o.capacidad_total, o.exceso)
        for o in red_capacidad.obstrucciones_capacidad
    ] != [(("v",), ("a->v", "u->v"), 2, 1)]:
        print("AUTOTEST | fallo | el corte 12x1 + 10x2 = 30 no publico su exceso")
        return 1
    if [
        (t.motivo, t.y, t.beta) for t in red_capacidad.testigos_farkas
    ] != [("capacidad", (1,), (12, 10))]:
        print("AUTOTEST | fallo | el testigo de Farkas de capacidad no cerro")
        return 1
    if red_capacidad.conservado:
        print("AUTOTEST | fallo | la obstruccion de capacidad conservo")
        return 1

    # 4 · el verificador autonomo reproduce el RC de cada red sintetica.
    esperados = (
        (red_frobenius, 1),
        (red_representable, 0),
        (red_capacidad, 1),
    )
    for indice, (red, rc) in enumerate(esperados):
        destino = os.path.join(directorio, "autotest-anillo11-%d" % indice)
        generar(a_dict_red(red), destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete del anillo 11 %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red %d" % indice)
            return 1
    return 0


def _auto_test_anillo12(directorio: str) -> int:
    """Ejercita mochila acotada, deduccion diofantica y testigos de Gomory.

    Sobre el mismo corte ciego: `12 x1 + 10 x2 = 24` con techos `(1, 2)` pasa
    la LP y el Frobenius sin cotas, pero no tiene solucion entera; publica
    `mochila_acotada_infactible` con sus cotas y un testigo de Gomory. Con
    objetivo 32 la solucion entera existe y se deduce `(1, 2)`. Con empaques
    `(3, 2)` y objetivo 7 la banda racional es amplia, pero la congruencia
    entera fuerza `(1, 2)` y se publica `deduccion_diofantica`.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    v = etapa("v", ("a", "u"))
    z = etapa("z", ("v", "zz"))

    def red_de(cantidad: int, empaques, capacidades=()) -> ReciboRed:
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
            ),
        )

    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
    )
    techos = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )

    # 1 · 12a: 12 x1 + 10 x2 = 24 pasa la LP y el Frobenius, pero con techos
    # (1, 2) no hay entero: mochila acotada infactible con sus cotas.
    red_mochila = red_de(24, empaques, techos)
    if [
        (o.motivo, o.objetivo, o.cotas, o.vertices)
        for o in red_mochila.obstrucciones_integridad
    ] != [
        (
            "mochila_acotada_infactible",
            24,
            (("a->v", 0, 1), ("u->v", 0, 2)),
            ("v",),
        )
    ]:
        print("AUTOTEST | fallo | 12x1 + 10x2 = 24 con techos no se publico")
        return 1
    if red_mochila.conservado:
        print("AUTOTEST | fallo | la mochila acotada conservo")
        return 1

    # 2 · 12c: el testigo de Gomory aisla el residuo de a->v.
    if [
        (t.motivo, t.variable, t.modulo, t.residuo)
        for t in red_mochila.testigos_gomory
    ] != [("mochila_acotada_infactible", "a->v", 5, 2)]:
        print("AUTOTEST | fallo | el testigo de Gomory de la mochila no cerro")
        return 1

    # 3 · 12a: el mismo corte con 32 si tiene entero: (1, 2), sin obstruccion.
    red_representable = red_de(32, empaques, techos)
    if red_representable.obstrucciones_integridad or not red_representable.conservado:
        print("AUTOTEST | fallo | 12x1 + 10x2 = 32 se marco como obstruccion")
        return 1
    if [
        (d.etiqueta, d.cantidad, d.motivo) for d in red_representable.flujos_deducidos
    ] != [("a->v", 12, ""), ("u->v", 20, "")]:
        print("AUTOTEST | fallo | 12x1 + 10x2 = 32 no dedujo (1, 2)")
        return 1

    # 4 · 12b: 3 x1 + 2 x2 = 7 tiene banda racional amplia, pero fuerza (1, 1)
    # y (2, 2) en piezas: deduccion diofantica de 3 y 4.
    empaques_finos = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 3),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 2),
    )
    red_diofantica = red_de(7, empaques_finos)
    if red_diofantica.obstrucciones_integridad or not red_diofantica.conservado:
        print("AUTOTEST | fallo | 3x1 + 2x2 = 7 se marco como obstruccion")
        return 1
    if [
        (d.etiqueta, d.cantidad, d.motivo)
        for d in red_diofantica.flujos_deducidos
    ] != [("a->v", 3, "deduccion_diofantica"), ("u->v", 4, "deduccion_diofantica")]:
        print("AUTOTEST | fallo | 3x1 + 2x2 = 7 no dedujo (1, 2)")
        return 1

    # 5 · el verificador autonomo reproduce el RC de cada red sintetica.
    esperados = (
        (red_mochila, 1),
        (red_representable, 0),
        (red_diofantica, 0),
    )
    for indice, (red, rc) in enumerate(esperados):
        destino = os.path.join(directorio, "autotest-anillo12-%d" % indice)
        generar(a_dict_red(red), destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete del anillo 12 %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red %d" % indice)
            return 1
    return 0


def _auto_test_anillo13(directorio: str) -> int:
    """Ejercita reticulo acoplado, casco entero y capacidades compartidas.

    Sobre el mismo corte ciego: `3 x1 + 2 x2 = 5` con la capacidad compartida
    `3 x1 + 3 x2 <= 5` es racionalmente factible, pero la capacidad fuerza
    `x2 = 0` y deja `3 x1 = 5`, imposible: se publica
    `restriccion_compartida_infactible` con su combinacion y un testigo de
    Gomory. Con capacidad 1 la relajacion ya no tiene solucion y el testigo es
    un Farkas extendido con `gamma`. Y `2 x1 + 2 x2 + 3 x3 = 2` con techo 1
    tiene dos enteros: la dimension entera (1) cae por debajo de la racional
    (2), con la relacion implicita `x1 + x2 = 1`.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(
        origenes: Sequence[str],
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
    ) -> ReciboRed:
        v = etapa("v", origenes)
        z = etapa("z", ("v", "zz"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
            ),
        )

    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 3),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 2),
    )
    compartida = RestriccionCompartida(
        "vol", "SKU-1", "pieza", ("a->v", "u->v"), (3, 3), 5
    )

    # 1 · 3 x1 + 2 x2 = 5 con 3 x1 + 3 x2 <= 5: la capacidad fuerza x2 = 0 y
    # la fila residual 3 x1 = 5 no tiene entero.
    red_compartida = red_de(("a", "u"), 5, empaques, (), (compartida,))
    if [
        (o.motivo, o.combinacion, o.restriccion)
        for o in red_compartida.obstrucciones_integridad
    ] != [("restriccion_compartida_infactible", (1, 1), "vol")]:
        print("AUTOTEST | fallo | la capacidad compartida no se publico")
        return 1
    if [
        (t.motivo, t.modulo, t.residuo)
        for t in red_compartida.testigos_gomory
    ] != [("restriccion_compartida_infactible", 3, 1)]:
        print("AUTOTEST | fallo | el testigo de Gomory compartido no cerro")
        return 1
    if red_compartida.conservado:
        print("AUTOTEST | fallo | la capacidad compartida infactible conservo")
        return 1

    # 2 · con capacidad 1 la LP con la capacidad ya no tiene solucion: el
    # testigo es un Farkas extendido con gamma no negativo.
    apretada = RestriccionCompartida(
        "vol", "SKU-1", "pieza", ("a->v", "u->v"), (3, 3), 1
    )
    red_apretada = red_de(("a", "u"), 5, empaques, (), (apretada,))
    if [
        (t.motivo, t.y, t.gamma) for t in red_apretada.testigos_farkas
    ] != [("restriccion_compartida", (1,), (1,))]:
        print("AUTOTEST | fallo | el Farkas extendido no cerro")
        return 1
    if red_apretada.conservado:
        print("AUTOTEST | fallo | la LP compartida infactible conservo")
        return 1

    # 3 · 2 x1 + 2 x2 + 3 x3 = 2 con techo 1: dos enteros y una direccion
    # racional que ninguno recorre.
    empaques_tres = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("w->v", "SKU-1", "pieza", 3),
    )
    techos_tres = tuple(
        CapacidadDeArista(etiqueta, "SKU-1", "pieza", 1)
        for etiqueta in ("a->v", "u->v", "w->v")
    )
    red_casco = red_de(("a", "u", "w"), 2, empaques_tres, techos_tres)
    if red_casco.obstrucciones_integridad or not red_casco.conservado:
        print("AUTOTEST | fallo | el casco entero rompio la conservacion")
        return 1
    if [
        (c.dimension_racional, c.dimension_entera, c.puntos)
        for c in red_casco.cascos_enteros
    ] != [(2, 1, 2)]:
        print("AUTOTEST | fallo | la dimension del casco entero no cerro")
        return 1
    if ((1, 1, 0), 1) not in red_casco.cascos_enteros[0].relaciones:
        print("AUTOTEST | fallo | el casco no publico x1 + x2 = 1")
        return 1
    if red_casco.cascos_enteros[0].fijas != (("w->v", 0),):
        print("AUTOTEST | fallo | el casco no fijo w->v en cero")
        return 1

    # 4 · el verificador autonomo reproduce el RC de cada red sintetica.
    esperados = (
        (red_compartida, 1),
        (red_apretada, 1),
        (red_casco, 0),
    )
    for indice, (red, rc) in enumerate(esperados):
        destino = os.path.join(directorio, "autotest-anillo13-%d" % indice)
        generar(a_dict_red(red), destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete del anillo 13 %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red %d" % indice)
            return 1
    return 0


def _auto_test_anillo14(directorio: str) -> int:
    """Ejercita densidad entera, brecha de integralidad y reparacion L1.

    Sobre el mismo corte ciego: `2 x1 + 2 x2 + 3 x3 = 2` con techo 1 deja dos
    enteros en una caja de cuatro celdas (`rho = 1/2`) y acopla `x1` con `x2`.
    `2 x1 + 2 x2 + x3 = 3` con objetivo `min x1 + x2 + 10 x3` tiene optimo
    racional `3/2` y optimo entero `11`: brecha `19/2`. Y `12 x1 + 10 x2 = 24`
    con `x1 <= 1`, `x2 <= 2` no tiene entero; el plan mas barato de corregir es
    `(1, 1)` a distancia L1 `2`. La capacidad compartida `3 x1 + 3 x2 <= 9`
    sobre `3 x1 + 2 x2 = 5` deja margen entero `4` antes de vaciarse.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(
        origenes: Sequence[str],
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
    ) -> ReciboRed:
        v = etapa("v", origenes)
        z = etapa("z", ("v", "zz"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
                objetivo,
            ),
        )

    techos = tuple(
        CapacidadDeArista(etiqueta, "SKU-1", "pieza", 1)
        for etiqueta in ("a->v", "u->v", "w->v")
    )

    # 1 · 2 x1 + 2 x2 + 3 x3 = 2: caja de 4 celdas, 2 enteros, rho = 1/2 y
    # acoplamiento entre x1 y x2.
    empaques_casco = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("w->v", "SKU-1", "pieza", 3),
    )
    red_casco = red_de(("a", "u", "w"), 2, empaques_casco, techos)
    if red_casco.obstrucciones_integridad or not red_casco.conservado:
        print("AUTOTEST | fallo | la densidad entera rompio la conservacion")
        return 1
    if len(red_casco.cascos_enteros) != 1:
        print("AUTOTEST | fallo | el casco denso no se publico")
        return 1
    casco = red_casco.cascos_enteros[0]
    if (casco.volumen_caja, casco.puntos) != (4, 2):
        print("AUTOTEST | fallo | el volumen o el cardinal del casco no cerro")
        return 1
    if (casco.densidad_reticulo.numerator, casco.densidad_reticulo.denominator) != (1, 2):
        print("AUTOTEST | fallo | la densidad del reticulo no es 1/2")
        return 1
    if casco.acoplamientos != (("a->v", "u->v"),):
        print("AUTOTEST | fallo | el casco no publico el acoplamiento x1/x2")
        return 1

    # 2 · 2 x1 + 2 x2 + x3 = 3 minimizando x1 + x2 + 10 x3: la relajacion
    # alcanza 3/2 y el entero 11; la brecha es 19/2 y la conservacion no cambia.
    empaques_brecha = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("w->v", "SKU-1", "pieza", 1),
    )
    objetivo = ObjetivoDeAristas(
        "minimizar", (("a->v", 1), ("u->v", 1), ("w->v", 10))
    )
    red_brecha = red_de(
        ("a", "u", "w"), 3, empaques_brecha, techos, (), objetivo
    )
    if not red_brecha.conservado:
        print("AUTOTEST | fallo | la brecha de integralidad rompio la conservacion")
        return 1
    if len(red_brecha.brechas_integralidad) != 1:
        print("AUTOTEST | fallo | la brecha de integralidad no se publico")
        return 1
    brecha = red_brecha.brechas_integralidad[0]
    if (
        brecha.optimo_racional.numerator,
        brecha.optimo_racional.denominator,
        brecha.optimo_entero,
        brecha.brecha.numerator,
        brecha.brecha.denominator,
    ) != (3, 2, 11, 19, 2):
        print("AUTOTEST | fallo | la brecha racional/entera no es 19/2")
        return 1
    if brecha.testigo_entero not in ((1, 0, 1), (0, 1, 1)):
        print("AUTOTEST | fallo | el testigo entero no alcanza 11")
        return 1

    # 3 · 12 x1 + 10 x2 = 24 con x1 <= 1, x2 <= 2 no tiene entero: se publica
    # la reparacion L1 minima (1, 1) con residuo 2.
    empaques_reparacion = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
    )
    techos_reparacion = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    red_reparacion = red_de(
        ("a", "u"), 24, empaques_reparacion, techos_reparacion
    )
    if red_reparacion.conservado:
        print("AUTOTEST | fallo | la mochila infactible conservo")
        return 1
    if len(red_reparacion.reparaciones_enteras) != 1:
        print("AUTOTEST | fallo | la reparacion entera no se publico")
        return 1
    reparacion = red_reparacion.reparaciones_enteras[0]
    if (
        reparacion.distancia_l1_minima,
        reparacion.testigo_x,
        tuple(abs(valor) for valor in reparacion.residuo_filas),
    ) != (2, (1, 1), (2,)):
        print("AUTOTEST | fallo | la reparacion L1 no es (1, 1) a distancia 2")
        return 1

    # 4 · 3 x1 + 2 x2 = 5 con 3 x1 + 3 x2 <= 9 deja (1, 1): el margen entero
    # antes de vaciar la capacidad es 4.
    empaques_margen = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 3),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 2),
    )
    compartida = RestriccionCompartida(
        "vol", "SKU-1", "pieza", ("a->v", "u->v"), (3, 3), 9
    )
    red_margen = red_de(("a", "u"), 5, empaques_margen, (), (compartida,))
    if not red_margen.conservado:
        print("AUTOTEST | fallo | el margen entero rompio la conservacion")
        return 1
    if [
        (m.etiqueta, m.margen_entero_minimo, m.testigo)
        for m in red_margen.margenes_enteros
    ] != [("vol", 4, (1, 1))]:
        print("AUTOTEST | fallo | el margen entero de la capacidad no es 4")
        return 1

    # 5 · el verificador autonomo reproduce el RC de cada red sintetica.
    esperados = (
        (red_casco, 0),
        (red_brecha, 0),
        (red_reparacion, 1),
        (red_margen, 0),
    )
    for indice, (red, rc) in enumerate(esperados):
        destino = os.path.join(directorio, "autotest-anillo14-%d" % indice)
        generar(a_dict_red(red), destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete del anillo 14 %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red %d" % indice)
            return 1
    return 0


def _auto_test_anillo15(directorio: str) -> int:
    """Ejercita reparacion ponderada, radio direccional y defecto de frontera.

    Con `12 x1 + 10 x2 = 24`, `x1 <= 1`, `x2 <= 2` y peso `3` en el vertice,
    la reparacion mas barata pesa `6` y viaja con su certificado. Con
    `2 x1 + 3 x2 = 6`, `x1 <= 3`, `x2 <= 2` y la fila negativa, la direccion
    `+1` aguanta cuatro pasos y rompe en `t = 5`. Un corte `12 x1 + 10 x2 = 23`
    ya nace sin entero: radio `0` y motivo. El defecto de frontera del
    contraejemplo de superaditividad es `-1/2`.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(
        origenes: Sequence[str],
        cantidad: int,
        empaques,
        capacidades=(),
        ponderaciones=(),
        perturbaciones=(),
    ) -> ReciboRed:
        v = etapa("v", origenes)
        z = etapa("z", ("v", "zz"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                (),
                None,
                tuple(ponderaciones),
                tuple(perturbaciones),
            ),
        )

    empaques_pesados = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
    )
    techos_pesados = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )

    # 1 · reparacion ponderada: el peso 3 lleva la distancia de 2 a 6 y el
    # certificado por barrido acompana al testigo (1, 1).
    red_pesada = red_de(
        ("a", "u"),
        24,
        empaques_pesados,
        techos_pesados,
        ponderaciones=(PonderacionDeVertice("v", 3),),
    )
    if len(red_pesada.reparaciones_enteras) != 1:
        print("AUTOTEST | fallo | la reparacion ponderada no se publico")
        return 1
    reparacion = red_pesada.reparaciones_enteras[0]
    if (
        reparacion.distancia_l1_minima,
        reparacion.testigo_x,
        reparacion.ponderaciones,
    ) != (6, (1, 1), (("v", 3),)):
        print("AUTOTEST | fallo | la reparacion ponderada no es (1, 1) a 6")
        return 1
    certificado = reparacion.certificado
    if certificado is None or certificado.metodo != "barrido_lexicografico":
        print("AUTOTEST | fallo | el certificado ponderado no es el barrido")
        return 1
    if certificado.distancia != 6 or certificado.puntos_explorados != 6:
        print("AUTOTEST | fallo | el barrido del certificado no exploro 6 puntos")
        return 1

    # 2 · radio direccional: 2 x1 + 3 x2 = 6 aguanta 4 pasos y rompe en 5.
    red_radio = red_de(
        ("a", "u"),
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        perturbaciones=(PerturbacionDeclarada("v", 1),),
    )
    if len(red_radio.radios_estabilidad) != 1:
        print("AUTOTEST | fallo | el radio direccional no se publico")
        return 1
    radio = red_radio.radios_estabilidad[0]
    if (
        radio.radio,
        radio.estable,
        radio.ruptura,
        radio.punto_estable,
        radio.distancia_ruptura,
    ) != (4, True, 5, (1, 0), 1):
        print("AUTOTEST | fallo | el radio direccional no es 4 con ruptura en 5")
        return 1

    # 3 · un corte que nace roto publica radio cero y su motivo.
    red_rota = red_de(
        ("a", "u"),
        23,
        empaques_pesados,
        techos_pesados,
        perturbaciones=(PerturbacionDeclarada("v", 1),),
    )
    if len(red_rota.radios_estabilidad) != 1:
        print("AUTOTEST | fallo | el radio del corte roto no se publico")
        return 1
    radio_roto = red_rota.radios_estabilidad[0]
    if (
        radio_roto.radio,
        radio_roto.estable,
        radio_roto.motivo,
        radio_roto.distancia_ruptura,
    ) != (0, False, "sin_plan_entero_inicial", 1):
        print("AUTOTEST | fallo | el corte roto no publico radio cero y motivo")
        return 1

    # 4 · defecto de frontera: cada parte y la compuesta tienen deficit 1/2;
    # la superaditividad falla con Delta_I = -1/2.
    def brecha(nombre: str) -> BrechaIntegralidad:
        return BrechaIntegralidad(
            vertices=(nombre,),
            sku="SKU-1",
            unidad="pieza",
            bordes=(nombre + "->x",),
            sentido="maximizar",
            optimo_racional=Fraction(1, 2),
            optimo_entero=0,
            brecha=Fraction(1, 2),
            testigo_entero=(0,),
        )

    izquierda = brecha("g1")
    derecha = brecha("g2")
    compuesta = brecha("g1+g2")
    defecto = _defecto_de_frontera(izquierda, derecha, compuesta)
    if defecto != (Fraction(-1, 2), Fraction(1, 2), Fraction(0)):
        print("AUTOTEST | fallo | el defecto de frontera no es -1/2")
        return 1

    # 5 · el verificador autonomo reproduce el RC de cada red sintetica.
    esperados = (
        (red_pesada, 1),
        (red_radio, 0),
        (red_rota, 1),
    )
    for indice, (red, rc) in enumerate(esperados):
        destino = os.path.join(directorio, "autotest-anillo15-%d" % indice)
        generar(a_dict_red(red), destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete del anillo 15 %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red %d" % indice)
            return 1
    return 0


def _auto_test_anillo16(directorio: str) -> int:
    """Ejercita dual entero, interferencia acoplada y defecto ternario.

    Con `M = [[1,1],[1,2]]`, `b = (0,2)`, caja `[0,2]^2` y pesos `(3,1)`,
    el dual entero `(-3,1)` alcanza la distancia `2` y certifica sin barrer.
    Con `2 x1 + 3 x2 = 6`, `x1 <= 3`, `x2 <= 2` y las direcciones `+1` y `+2`,
    los radios son `4/3/2` y la interferencia `+1`. El defecto ternario de
    tres partes con deficit `1` y triple `3` vale `+1` (sinergia).
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(
        origenes: Sequence[str],
        cantidad: int,
        empaques,
        capacidades=(),
        ponderaciones=(),
        perturbaciones=(),
        dual_entero: bool = False,
        perturbaciones_acopladas=(),
    ) -> ReciboRed:
        v = etapa("v", origenes)
        z = etapa("z", ("v", "zz"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                (),
                None,
                tuple(ponderaciones),
                tuple(perturbaciones),
                dual_entero,
                tuple(perturbaciones_acopladas),
            ),
        )

    # 1 · el dual entero multicelda certifica la distancia 2 con (-3, 1).
    certificado = _certificado_minimalidad(
        [[1, 1], [1, 2]],
        [0, 2],
        [0, 0],
        [2, 2],
        [3, 1],
        2,
        (0, 0),
        dual=True,
    )
    if certificado is None or certificado.metodo != "dual_entero":
        print("AUTOTEST | fallo | el dual entero no certifico la distancia")
        return 1
    if (
        certificado.multiplicadores,
        certificado.cota_dual,
        certificado.rango_dual,
        certificado.puntos_explorados,
    ) != ((-3, 1), 2, (-6, 0), 20):
        print("AUTOTEST | fallo | el certificado dual no es (-3, 1) con cota 2")
        return 1

    # 2 · con el interruptor activo, el paquete viaja y se recomputa; como
    # la cota no alcanza, el certificado de la red conserva el barrido.
    red_dual = red_de(
        ("a", "u"),
        24,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        ponderaciones=(PonderacionDeVertice("v", 3),),
        dual_entero=True,
    )
    datos_dual = a_dict_red(red_dual)
    if datos_dual["flujo_tipado"].get("dual_entero") is not True:
        print("AUTOTEST | fallo | el interruptor dual no viajo")
        return 1
    if desde_dict_red(datos_dual).digest() != red_dual.digest():
        print("AUTOTEST | fallo | la red dual no revalida")
        return 1

    # 3 · dos perturbaciones acopladas publican radios 4/3/2 e interferencia
    # +1 cuando el par se estorba.
    primera = PerturbacionDeclarada("v", 1)
    segunda = PerturbacionDeclarada("v", 2)
    red_acoplada = red_de(
        ("a", "u"),
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        perturbaciones=(primera, segunda),
        perturbaciones_acopladas=(PerturbacionBidireccional(primera, segunda),),
    )
    if len(red_acoplada.estabilidades_bidireccionales) != 1:
        print("AUTOTEST | fallo | la interferencia acoplada no se publico")
        return 1
    estabilidad = red_acoplada.estabilidades_bidireccionales[0]
    if (
        estabilidad.radio_primera,
        estabilidad.radio_segunda,
        estabilidad.radio_diagonal,
        estabilidad.interferencia,
    ) != (4, 3, 2, 1):
        print("AUTOTEST | fallo | la interferencia acoplada no es +1")
        return 1

    # 4 · defecto ternario: con triple 3 el Delta_3 es +1 (sinergia); con
    # triple 1 es -1 (merma).
    def brecha(nombre: str, racional: int) -> BrechaIntegralidad:
        return BrechaIntegralidad(
            vertices=(nombre,),
            sku="SKU-1",
            unidad="pieza",
            bordes=(nombre + "->x",),
            sentido="maximizar",
            optimo_racional=Fraction(racional),
            optimo_entero=2,
            brecha=Fraction(racional) - 2,
            testigo_entero=(2,),
        )

    simple_a = brecha("a", 3)
    simple_b = brecha("b", 3)
    simple_c = brecha("c", 3)
    par_ab = brecha("ab", 3)
    par_ac = brecha("ac", 3)
    par_bc = brecha("bc", 3)
    sinergia = _defecto_ternario(
        simple_a, simple_b, simple_c, par_ab, par_ac, par_bc, brecha("abc", 3)
    )
    merma = _defecto_ternario(
        simple_a, simple_b, simple_c, par_ab, par_ac, par_bc, brecha("abc", 1)
    )
    if sinergia[0] != Fraction(1) or merma[0] != Fraction(-1):
        print("AUTOTEST | fallo | el defecto ternario no distingue +1 y -1")
        return 1
    if sinergia[1:] != (Fraction(-1), Fraction(-1), Fraction(-1)):
        print("AUTOTEST | fallo | el defecto ternario de los pares no es -1")
        return 1

    # 5 · el verificador autonomo reproduce el RC de cada red sintetica.
    esperados = ((red_dual, 1), (red_acoplada, 0))
    for indice, (red, rc) in enumerate(esperados):
        destino = os.path.join(directorio, "autotest-anillo16-%d" % indice)
        generar(a_dict_red(red), destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete del anillo 16 %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red %d" % indice)
            return 1
    return 0


def _auto_test_anillo17(directorio: str) -> int:
    """Ejercita el semigrupo CG, la malla conjunta y la descomposicion Mobius.

    Con la caja `[0,3] x [0,2]` y coeficientes `(2,3)` el semigrupo omite el
    `1` y el `11`, hueco que el reticulado del anillo 16 no ve. Con
    `M = [[2,3]]`, `b = 4` y caja `[0,1]^2` el reticulado dice `0` y el
    semigrupo acotado certifica `1`. La red con `dual_cg` publica el
    certificado exacto con `base_cg` y `rango_cg`. La malla conjunta
    `4 x 4` de `2 x1 + 3 x2 = 6` publica la caja segura `[0,3] x [0,4]` con
    cuatro interferencias reticulares. El arbol de tres modulos no genera
    triples; el triangulo si, y el triple mide `3`.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(
        cantidad: int,
        empaques,
        capacidades=(),
        ponderaciones=(),
        dual_cg: bool = False,
        capacidad_balance=(),
    ) -> ReciboRed:
        v = etapa("v", ("a", "u"))
        z = etapa("z", ("v", "zz"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                (),
                None,
                tuple(ponderaciones),
                (),
                False,
                (),
                dual_cg,
                tuple(capacidad_balance),
            ),
        )

    # 1 · el semigrupo acotado es exacto y declara su techo.
    if _alcanzables_cg((2, 3), (0, 0), (3, 2)) != (
        0,
        12,
        (0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12),
    ):
        print("AUTOTEST | fallo | el semigrupo acotado no es exacto")
        return 1
    if _alcanzables_cg((2, 3), (0, 0), (3, 2), limite_cg=5) is not None:
        print("AUTOTEST | fallo | el semigrupo no respeta su techo")
        return 1
    if LIMITE_CG != 20000 or LIMITE_MALLA != 8:
        print("AUTOTEST | fallo | los limites del anillo 17 no son los declarados")
        return 1

    # 2 · el semigrupo ve el hueco que el reticulado no ve, y el certificado
    # de la distancia 2 viaja con base y rango exactos.
    if _cota_dual_cg([[2, 3]], [4], [0, 0], [1, 1], [1], 1) != (
        1,
        (-1,),
        -5,
        0,
        1,
        1,
        -5,
        (-5, 0),
        (-5, -3, -2, 0),
    ):
        print("AUTOTEST | fallo | la cota CG no ve el hueco del reticulado")
        return 1
    certificado = _certificado_minimalidad(
        [[1, 1], [1, 2]],
        [0, 2],
        [0, 0],
        [2, 2],
        [3, 1],
        2,
        (0, 0),
        dual_cg=True,
    )
    if certificado is None or certificado.metodo != "dual_cg":
        print("AUTOTEST | fallo | el certificado CG no certifico la distancia")
        return 1
    if (
        certificado.multiplicadores,
        certificado.cota_dual,
        certificado.base_cg,
        certificado.rango_cg,
    ) != ((-3, -1), 2, -4, (-18, 0)):
        print("AUTOTEST | fallo | el certificado CG no es (-3, -1) con base -4")
        return 1

    # 3 · la red con `dual_cg` certifica la distancia 6 sin barrer.
    red_cg = red_de(
        24,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        ponderaciones=(PonderacionDeVertice("v", 3),),
        dual_cg=True,
    )
    certificado_red = red_cg.reparaciones_enteras[0].certificado
    if (
        certificado_red is None
        or certificado_red.metodo != "dual_cg"
        or certificado_red.distancia != 6
    ):
        print("AUTOTEST | fallo | la red no publica el certificado CG")
        return 1
    datos_cg = a_dict_red(red_cg)
    if datos_cg["flujo_tipado"].get("dual_cg") is not True:
        print("AUTOTEST | fallo | el interruptor CG no viajo")
        return 1
    if desde_dict_red(datos_cg).digest() != red_cg.digest():
        print("AUTOTEST | fallo | la red CG no revalida")
        return 1

    # 4 · la malla conjunta separa racional de entero y publica la caja segura.
    conjunta = PerturbacionCapacidadBalance("v", "a->v", 1, 1, 4, 4)
    red_malla = red_de(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        capacidad_balance=(conjunta,),
    )
    if len(red_malla.estabilidades_capacidad_balance) != 1:
        print("AUTOTEST | fallo | la malla conjunta no se publico")
        return 1
    estabilidad_malla = red_malla.estabilidades_capacidad_balance[0]
    if (
        estabilidad_malla.radio_balance,
        estabilidad_malla.radio_capacidad,
        estabilidad_malla.radio_balance_seguro,
        estabilidad_malla.radio_capacidad_seguro,
        estabilidad_malla.seguro,
        estabilidad_malla.celdas_racionales,
        estabilidad_malla.celdas_enteras,
        estabilidad_malla.interferencias_reticulares,
    ) != (4, 3, 4, 1, True, 20, 16, ((2, 2), (3, 1), (3, 2), (3, 4))):
        print("AUTOTEST | fallo | la malla conjunta no publica la caja segura")
        return 1
    datos_malla = a_dict_red(red_malla)
    if desde_dict_red(datos_malla).digest() != red_malla.digest():
        print("AUTOTEST | fallo | la red con malla no revalida")
        return 1

    # 5 · la descomposicion de Mobius distingue arbol de triangulo.
    if _mobius_de_defectos(
        {1: 0, 2: 0, 3: 2, 4: 0, 5: 0, 6: 5, 7: 7}, 3
    )[7] != 0:
        print("AUTOTEST | fallo | el arbol genero un triple")
        return 1
    if _mobius_de_defectos(
        {1: 0, 2: 0, 3: 2, 4: 0, 5: 3, 6: 5, 7: 13}, 3
    )[7] != 3:
        print("AUTOTEST | fallo | el triangulo no mide el triple 3")
        return 1
    if _criterio_de_acoplamiento(((0, 1), (1, 2)), 3)[:2] != (
        "arbol",
        (1, 2, 3, 4, 6),
    ):
        print("AUTOTEST | fallo | el criterio de arbol no poda los triples")
        return 1
    if _cliques_de_acoplamiento(((0, 1), (1, 2), (0, 2)), 3) != (
        (0, 1, 2),
    ):
        print("AUTOTEST | fallo | el triangulo no es su clique maximal")
        return 1

    # 6 · el verificador autonomo reproduce el RC de cada red sintetica.
    esperados = ((red_cg, 1), (red_malla, 0))
    for indice, (red, rc) in enumerate(esperados):
        destino = os.path.join(directorio, "autotest-anillo17-%d" % indice)
        generar(a_dict_red(red), destino)
        codigo, salida = _correr_verificador(destino)
        if codigo != rc:
            print(
                "AUTOTEST | fallo | el paquete del anillo 17 %d devolvio RC %d"
                % (indice, codigo)
            )
            print(salida)
            return 1
        if "red |" not in salida:
            print("AUTOTEST | fallo | el verificador no nombra la red %d" % indice)
            return 1
    return 0


def _auto_test_anillo18(directorio: str) -> int:
    """Ejercita la pareja fuerte, el costo por celda y la Mobius publicada.

    La pareja de filas `[[-4,-4],[-4,-4]]` con `b = [-1,1]`, caja `[0,1]^2`
    y pesos `[2,1]` certifica la distancia 3 que ninguna cota escalar ve; con
    cuatro filas `[1]` y `b = 0..3` la pareja no cierra y el 18a cede al
    barrido. La malla `2 x1 + 3 x2 = 5` publica sus 25 celdas con costo
    racional, entero y brecha exacta. La red con tres perturbaciones y el
    acoplamiento en arbol publica la transformada de Mobius y su soporte.
    El verificador autonomo recomputa las tres cosas y refuta su manipulacion.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(
        cantidad: int,
        empaques,
        capacidades=(),
        ponderaciones=(),
        perturbaciones=(),
        acopladas=(),
        capacidad_balance=(),
        dualidad_fuerte: bool = False,
        descomposicion_mobius: bool = False,
    ) -> ReciboRed:
        v = etapa("v", ("a", "u"))
        z = etapa("z", ("v", "zz"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                (),
                None,
                tuple(ponderaciones),
                tuple(perturbaciones),
                False,
                tuple(acopladas),
                False,
                tuple(capacidad_balance),
                dualidad_fuerte,
                descomposicion_mobius,
            ),
        )

    # 1 · la pareja fuerte domina a toda cota escalar y respeta su techo.
    if _cota_fuerte_cg(
        [[-4, -4], [-4, -4]], [-1, 1], [0, 0], [1, 1], [2, 1], 3, (0, 0)
    ) != (3, (2, -1), 4, (0, 1), 1):
        print("AUTOTEST | fallo | la pareja fuerte no certifica la distancia 3")
        return 1
    if LIMITE_FUERTE != 20000:
        print("AUTOTEST | fallo | el techo de la pareja fuerte no es 20000")
        return 1

    # 2 · sin pareja que cierre el 18a cede al barrido sin publicar una cota
    # floja; el certificado conserva el metodo del anillo 17.
    if (
        _cota_fuerte_cg(
            [[1], [1], [1], [1]], [0, 1, 2, 3], [0], [3], [1, 1, 1, 1], 4, (1,)
        )
        is not None
    ):
        print("AUTOTEST | fallo | la pareja floja se publico como fuerte")
        return 1
    certificado_cede = _certificado_minimalidad(
        [[1], [1], [1], [1]],
        [0, 1, 2, 3],
        [0],
        [3],
        [1, 1, 1, 1],
        4,
        (1,),
        dualidad_fuerte=True,
    )
    if (
        certificado_cede is None
        or certificado_cede.metodo != "barrido_lexicografico"
        or certificado_cede.igualdad_fuerte
        or certificado_cede.multiplicadores_filas
        or certificado_cede.pareja_fuerte
    ):
        print("AUTOTEST | fallo | el 18a no cede limpiamente al barrido")
        return 1

    # 3 · la malla conserva el cuerpo del anillo 17 y, con detalle, publica
    # costo racional, entero y brecha en cada una de sus 25 celdas.
    base_malla = _radio_capacidad_balance(
        [[2, 3]], [5], [0, 0], [2, 2], 0, 1, 0, 1, 4, 4
    )
    if base_malla != (
        3,
        1,
        1,
        1,
        True,
        11,
        8,
        ((0, 4), (1, 2), (2, 0)),
        "",
    ):
        print("AUTOTEST | fallo | la malla base no conserva el cuerpo 17")
        return 1
    detallada = _radio_capacidad_balance(
        [[2, 3]], [5], [0, 0], [2, 2], 0, 1, 0, 1, 4, 4, detalle_celdas=True
    )
    if detallada is None or detallada[:9] != base_malla or len(detallada) != 10:
        print("AUTOTEST | fallo | la malla detallada no conserva los radios 17")
        return 1
    celdas = {
        (celda.capacidad, celda.balance): celda for celda in detallada[9]
    }
    if len(celdas) != 25:
        print("AUTOTEST | fallo | la malla detallada no cubre 25 celdas")
        return 1
    if (
        celdas[(2, 0)].estado,
        celdas[(2, 0)].costo_racional,
        celdas[(2, 0)].costo_entero,
        celdas[(2, 0)].brecha_celda,
        celdas[(2, 0)].obstruccion_local,
    ) != ("racional", 0, 1, 1, (0,)):
        print("AUTOTEST | fallo | la celda racional no separa costo de brecha")
        return 1
    if (
        celdas[(0, 4)].estado,
        celdas[(0, 4)].costo_racional,
        celdas[(0, 4)].costo_entero,
        celdas[(0, 4)].brecha_celda,
    ) != ("racional", 0, 1, 1):
        print("AUTOTEST | fallo | la celda de balance no separa costo de brecha")
        return 1

    # 4 · la red publica el detalle, lo revalida y el verificador emitido
    # refuta un costo manipulado.
    conjunta = PerturbacionCapacidadBalance(
        "v", "a->v", 1, 1, 4, 4, detalle_celdas=True
    )
    red_malla = red_de(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        capacidad_balance=(conjunta,),
    )
    datos_malla = a_dict_red(red_malla)
    if (
        datos_malla["flujo_tipado"]["perturbaciones_capacidad_balance"][0].get(
            "detalle_celdas"
        )
        is not True
        or len(
            datos_malla["estabilidades_capacidad_balance"][0][
                "detalle_celdas"
            ]
        )
        != 25
    ):
        print("AUTOTEST | fallo | la red no publica las 25 celdas")
        return 1
    if desde_dict_red(datos_malla).digest() != red_malla.digest():
        print("AUTOTEST | fallo | la red con detalle por celda no revalida")
        return 1
    destino_malla = os.path.join(directorio, "autotest-anillo18-malla")
    generar(datos_malla, destino_malla)
    codigo, salida = _correr_verificador(destino_malla)
    if codigo != 0:
        print(
            "AUTOTEST | fallo | el paquete de la malla detallada devolvio RC %d"
            % codigo
        )
        print(salida)
        return 1
    ruta_malla = os.path.join(destino_malla, "recibo.json")
    with open(ruta_malla, encoding="utf-8") as flujo:
        manipulado_malla = json.load(flujo)
    manipulado_malla["estabilidades_capacidad_balance"][0]["detalle_celdas"][0][
        "costo_entero"
    ] = 7
    with open(ruta_malla, "w", encoding="utf-8") as flujo:
        json.dump(manipulado_malla, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino_malla)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | el costo por celda manipulado no refuto (RC %d)"
            % codigo
        )
        print(salida)
        return 1

    # 5 · la red con tres perturbaciones publica la Mobius del corte, su
    # soporte en el arbol y el verificador refuta un dividendo manipulado.
    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    red_mobius = red_de(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        perturbaciones=(p1, p2, p3),
        acopladas=(
            PerturbacionBidireccional(p1, p2),
            PerturbacionBidireccional(p2, p3),
        ),
        descomposicion_mobius=True,
    )
    if len(red_mobius.descomposiciones_mobius) != 1:
        print("AUTOTEST | fallo | la red no publica la Mobius del corte")
        return 1
    descomposicion = red_mobius.descomposiciones_mobius[0]
    if (
        dict(descomposicion.defectos_subconjuntos)[6],
        dict(descomposicion.dividendos_mobius)[7],
        descomposicion.clase_topologica,
        descomposicion.soporte_en_cliques,
    ) != (1, -1, "arbol", (1, 2, 3, 4, 6)):
        print("AUTOTEST | fallo | la Mobius del arbol no mide el par y el triple")
        return 1
    datos_mobius = a_dict_red(red_mobius)
    if desde_dict_red(datos_mobius).digest() != red_mobius.digest():
        print("AUTOTEST | fallo | la red con Mobius no revalida")
        return 1
    destino_mobius = os.path.join(directorio, "autotest-anillo18-mobius")
    generar(datos_mobius, destino_mobius)
    codigo, salida = _correr_verificador(destino_mobius)
    if codigo != 0:
        print(
            "AUTOTEST | fallo | el paquete de la Mobius devolvio RC %d" % codigo
        )
        print(salida)
        return 1
    ruta_mobius = os.path.join(destino_mobius, "recibo.json")
    with open(ruta_mobius, encoding="utf-8") as flujo:
        manipulado_mobius = json.load(flujo)
    manipulado_mobius["descomposiciones_mobius"][0]["dividendos_mobius"][0][
        "valor"
    ] = [1, 1]
    with open(ruta_mobius, "w", encoding="utf-8") as flujo:
        json.dump(manipulado_mobius, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino_mobius)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | el dividendo manipulado no refuto (RC %d)"
            % codigo
        )
        print(salida)
        return 1

    # 6 · la bandera de dualidad fuerte viaja y la red revalida; sin pareja
    # que cierre, el certificado conserva un metodo del anillo 17.
    red_fuerte = red_de(
        24,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        ponderaciones=(PonderacionDeVertice("v", 3),),
        dualidad_fuerte=True,
    )
    datos_fuerte = a_dict_red(red_fuerte)
    if datos_fuerte["flujo_tipado"].get("dualidad_fuerte") is not True:
        print("AUTOTEST | fallo | el interruptor de dualidad fuerte no viajo")
        return 1
    if desde_dict_red(datos_fuerte).digest() != red_fuerte.digest():
        print("AUTOTEST | fallo | la red de dualidad fuerte no revalida")
        return 1
    certificado_fuerte = datos_fuerte["reparaciones_enteras"][0]["certificado"]
    if certificado_fuerte["metodo"] not in (
        "dualidad_fuerte_cg",
        "dual_cg",
        "dual_entero",
        "barrido_lexicografico",
    ):
        print("AUTOTEST | fallo | el certificado fuerte no declara un metodo")
        return 1
    if certificado_fuerte["metodo"] == "dualidad_fuerte_cg" and (
        certificado_fuerte.get("igualdad_fuerte") is not True
        or len(certificado_fuerte.get("pareja_fuerte", [])) != 2
    ):
        print("AUTOTEST | fallo | el certificado fuerte no declara su pareja")
        return 1
    destino_fuerte = os.path.join(directorio, "autotest-anillo18-fuerte")
    generar(datos_fuerte, destino_fuerte)
    codigo, salida = _correr_verificador(destino_fuerte)
    if codigo != (0 if red_fuerte.conservado else 1) or "red |" not in salida:
        print(
            "AUTOTEST | fallo | el paquete de dualidad fuerte devolvio RC %d"
            % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo19(directorio: str) -> int:
    """Ejercita el rango 2, la geometria de malla y el nervio de acoplamiento.

    Tres filas `[-3]` con `b = [-2,-2,-2]`, caja `[0,2]` y pesos unitarios:
    la mejor pareja del 18a solo cierra 2 de 3, y la particion en dos grupos
    agregados certifica la distancia 3. La malla publica su curvatura mixta y
    su frontera de Pareto. El nervio de un arbol tiene `b_1 = 0` y anula los
    dividendos de clique de orden 3. El verificador autonomo recomputa las tres
    cosas y refuta su manipulacion.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(
        cantidad: int,
        empaques,
        capacidades=(),
        ponderaciones=(),
        perturbaciones=(),
        acopladas=(),
        capacidad_balance=(),
        dualidad_fuerte: bool = False,
        descomposicion_mobius: bool = False,
        dualidad_fuerte_rango2: bool = False,
    ) -> ReciboRed:
        v = etapa("v", ("a", "u"))
        z = etapa("z", ("v", "zz"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                (),
                None,
                tuple(ponderaciones),
                tuple(perturbaciones),
                False,
                tuple(acopladas),
                False,
                tuple(capacidad_balance),
                dualidad_fuerte,
                descomposicion_mobius,
                dualidad_fuerte_rango2,
            ),
        )

    # 1 · el rango 2 certifica lo que el 18a no alcanza.
    if _cota_fuerte_cg(
        [[-3], [-3], [-3]], [-2, -2, -2], [0], [2], [1, 1, 1], 3, (1,)
    ) is not None:
        print("AUTOTEST | fallo | el 18a cerro una distancia que no alcanza")
        return 1
    if _cota_fuerte_rango2(
        [[-3], [-3], [-3]], [-2, -2, -2], [0], [2], [1, 1, 1], 3, (1,)
    ) != (3, (-1, -1, -1), 3, ((0,), (1, 2)), 1):
        print("AUTOTEST | fallo | el rango 2 no certifica la distancia 3")
        return 1
    if LIMITE_RANGO2 != 20000:
        print("AUTOTEST | fallo | el techo del rango 2 no es 20000")
        return 1

    # 2 · la malla publica su geometria y conserva el cuerpo 17 sin bandera.
    base_geometria = _radio_capacidad_balance(
        [[2, 3]], [5], [0, 0], [2, 2], 0, 1, 0, 1, 4, 4
    )
    con_geometria = _radio_capacidad_balance(
        [[2, 3]],
        [5],
        [0, 0],
        [2, 2],
        0,
        1,
        0,
        1,
        4,
        4,
        detalle_celdas=True,
        geometria_malla=True,
    )
    if con_geometria is None or con_geometria[:9] != base_geometria:
        print("AUTOTEST | fallo | la malla con geometria no conserva los radios")
        return 1
    if len(con_geometria) != 11 or not isinstance(con_geometria[10], GeometriaMalla):
        print("AUTOTEST | fallo | la geometria de malla no se publica")
        return 1
    if con_geometria[10].choques_superaditivos != ((0, 1, 1), (1, 2, 2)):
        print("AUTOTEST | fallo | los choques superaditivos no son exactos")
        return 1

    # 3 · la geometria viaja en la red, el verificador la recomputa y refuta
    # una manipulacion.
    conjunta = PerturbacionCapacidadBalance(
        "v",
        "a->v",
        1,
        1,
        4,
        4,
        detalle_celdas=True,
        geometria_malla=True,
    )
    red_geometria = red_de(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        capacidad_balance=(conjunta,),
    )
    datos_geometria = a_dict_red(red_geometria)
    if (
        datos_geometria["flujo_tipado"]["perturbaciones_capacidad_balance"][0].get(
            "geometria_malla"
        )
        is not True
        or "geometria_malla"
        not in datos_geometria["estabilidades_capacidad_balance"][0]
    ):
        print("AUTOTEST | fallo | la geometria de malla no viaja en la red")
        return 1
    if desde_dict_red(datos_geometria).digest() != red_geometria.digest():
        print("AUTOTEST | fallo | la red con geometria no revalida")
        return 1
    destino_geometria = os.path.join(directorio, "autotest-anillo19-geometria")
    generar(datos_geometria, destino_geometria)
    codigo, salida = _correr_verificador(destino_geometria)
    if codigo != 0:
        print(
            "AUTOTEST | fallo | el paquete de la geometria devolvio RC %d" % codigo
        )
        print(salida)
        return 1
    ruta_geometria = os.path.join(destino_geometria, "recibo.json")
    with open(ruta_geometria, encoding="utf-8") as flujo:
        manipulado_geometria = json.load(flujo)
    manipulado_geometria["estabilidades_capacidad_balance"][0]["geometria_malla"][
        "choques_superaditivos"
    ] = [[9, 9, 9]]
    with open(ruta_geometria, "w", encoding="utf-8") as flujo:
        json.dump(
            manipulado_geometria, flujo, ensure_ascii=False, sort_keys=True
        )
    codigo, salida = _correr_verificador(destino_geometria)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | los choques manipulados no refutaron (RC %d)"
            % codigo
        )
        print(salida)
        return 1

    # 4 · el nervio del arbol publica `b_1 = 0`; el verificador lo recomputa
    # y refuta un Betti manipulado.
    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    red_nervio = red_de(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        perturbaciones=(p1, p2, p3),
        acopladas=(
            PerturbacionBidireccional(p1, p2),
            PerturbacionBidireccional(p2, p3),
        ),
        descomposicion_mobius=True,
    )
    if len(red_nervio.descomposiciones_mobius) != 1:
        print("AUTOTEST | fallo | la red no publica el nervio del corte")
        return 1
    nervio = red_nervio.descomposiciones_mobius[0]
    if (
        nervio.componentes,
        nervio.betti_1,
        nervio.es_bosque,
        nervio.anulamiento_orden_superior,
    ) != (1, 0, True, True):
        print("AUTOTEST | fallo | el nervio del arbol no mide b1 = 0")
        return 1
    datos_nervio = a_dict_red(red_nervio)
    if desde_dict_red(datos_nervio).digest() != red_nervio.digest():
        print("AUTOTEST | fallo | la red con nervio no revalida")
        return 1
    destino_nervio = os.path.join(directorio, "autotest-anillo19-nervio")
    generar(datos_nervio, destino_nervio)
    codigo, salida = _correr_verificador(destino_nervio)
    if codigo != 0:
        print(
            "AUTOTEST | fallo | el paquete del nervio devolvio RC %d" % codigo
        )
        print(salida)
        return 1
    ruta_nervio = os.path.join(destino_nervio, "recibo.json")
    with open(ruta_nervio, encoding="utf-8") as flujo:
        manipulado_nervio = json.load(flujo)
    manipulado_nervio["descomposiciones_mobius"][0]["betti_1"] = 1
    with open(ruta_nervio, "w", encoding="utf-8") as flujo:
        json.dump(manipulado_nervio, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino_nervio)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | el Betti manipulado no refuto (RC %d)" % codigo
        )
        print(salida)
        return 1

    # 5 · la bandera de rango 2 viaja y la red revalida.
    red_rango2 = red_de(
        24,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        ponderaciones=(PonderacionDeVertice("v", 3),),
        dualidad_fuerte=True,
        dualidad_fuerte_rango2=True,
    )
    datos_rango2 = a_dict_red(red_rango2)
    if datos_rango2["flujo_tipado"].get("dualidad_fuerte_rango2") is not True:
        print("AUTOTEST | fallo | el interruptor de rango 2 no viajo")
        return 1
    if desde_dict_red(datos_rango2).digest() != red_rango2.digest():
        print("AUTOTEST | fallo | la red de rango 2 no revalida")
        return 1
    destino_rango2 = os.path.join(directorio, "autotest-anillo19-rango2")
    generar(datos_rango2, destino_rango2)
    codigo, salida = _correr_verificador(destino_rango2)
    if codigo != (0 if red_rango2.conservado else 1) or "red |" not in salida:
        print(
            "AUTOTEST | fallo | el paquete de rango 2 devolvio RC %d" % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo20(directorio: str) -> int:
    """Ejercita el rango CG minimal, la energia de malla y los ciclos.

    El 20a certifica el menor rango que iguala la distancia: la pareja del 18a
    firma el rango 1 de dos filas y la clausura dual el de tres; una particion
    de dos grupos firma el rango 2. El 20b suma la curvatura de la malla y la
    ata al borde telescopico. El 20c publica el bosque generador y el ciclo
    fundamental del nervio. El verificador autonomo recomputa las tres piezas y
    refuta su manipulacion.
    """

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    def red_de(
        cantidad: int,
        empaques,
        capacidades=(),
        ponderaciones=(),
        perturbaciones=(),
        acopladas=(),
        capacidad_balance=(),
        descomposicion_mobius: bool = False,
        rango_cg_minimal: bool = False,
        descomposicion_brecha_cg: bool = False,
        gram_ciclos: bool = False,
    ) -> ReciboRed:
        v = etapa("v", ("a", "u"))
        z = etapa("z", ("v", "zz"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                (),
                None,
                tuple(ponderaciones),
                tuple(perturbaciones),
                False,
                tuple(acopladas),
                False,
                tuple(capacidad_balance),
                False,
                descomposicion_mobius,
                False,
                rango_cg_minimal,
                descomposicion_brecha_cg,
                gram_ciclos,
            ),
        )

    # 1 · el 20a certifica rango 1 por pareja, rango 1 por clausura dual y
    # rango 2 por particion; el rango 0 se queda sin cortes.
    rango_cero = _rango_cg_minimal([[2]], [-1], [0], [1], [1], 1, (0,))
    if (
        rango_cero is None
        or rango_cero.rango_cg_minimal != 0
        or rango_cero.cota_rango_0 != 1
        or rango_cero.irreducible_a_rango_inferior
    ):
        print("AUTOTEST | fallo | el rango 0 no se certifica sin cortes")
        return 1
    rango_uno = _rango_cg_minimal(
        [[-3], [-3]], [-2, -2], [0], [1], [1, 1], 2, (1,)
    )
    if (
        rango_uno is None
        or rango_uno.rango_cg_minimal != 1
        or (rango_uno.multiplicadores_filas, rango_uno.divisor_cg) != ((-1, -1), 6)
        or not rango_uno.igualdad_fuerte
    ):
        print("AUTOTEST | fallo | la pareja fuerte no firma el rango 1")
        return 1
    rango_dual = _rango_cg_minimal(
        [[-3, -3], [-3, -3], [-3, -3]],
        [-2, -2, -2],
        [0, 0],
        [1, 1],
        [1, 1, 1],
        3,
        (0, 0),
    )
    if (
        rango_dual is None
        or rango_dual.rango_cg_minimal != 1
        or (rango_dual.modulo, rango_dual.rango_cg, rango_dual.base_cg)
        != (9, (0, 18), 9)
        or rango_dual.alcanzables_cg != (0, 9, 18)
    ):
        print("AUTOTEST | fallo | la clausura dual no firma el rango 1")
        return 1
    rango_dos = _rango_cg_minimal(
        [[-3, -3], [-3, -3], [-3, -3]],
        [-2, -2, 1],
        [0, 0],
        [1, 1],
        [1, 1, 1],
        5,
        (0, 0),
    )
    if (
        rango_dos is None
        or rango_dos.rango_cg_minimal != 2
        or (
            rango_dos.cota_rango_0,
            rango_dos.mejor_cota_rango_1,
            rango_dos.cota_rango_2,
        )
        != (3, 3, 5)
        or rango_dos.grupos_rango2 != ((0, 1), (2,))
    ):
        print("AUTOTEST | fallo | el rango 2 no sube de 3 a 5")
        return 1
    if (
        _rango_cg_minimal(
            [[-4, -4], [-4, -4], [-4, -4], [-4, 1]],
            [-2, -2, 0, 1],
            [0, 0],
            [1, 1],
            [1, 1, 1, 1],
            5,
            (0, 0),
        )
        is not None
    ):
        print("AUTOTEST | fallo | el rango 2 certifico una distancia que no alcanza")
        return 1

    # 2 · la energia suma la curvatura y telescopa contra el borde.
    malla = _radio_capacidad_balance(
        [[2, 3]],
        [5],
        [0, 0],
        [2, 2],
        0,
        1,
        0,
        1,
        4,
        4,
        detalle_celdas=True,
        geometria_malla=True,
        energia_malla=True,
    )
    if malla is None or len(malla) != 12 or not isinstance(malla[11], EnergiaMalla):
        print("AUTOTEST | fallo | la energia de malla no se publica")
        return 1
    energia = malla[11]
    if (
        energia.curvatura_acumulada,
        energia.borde_telescopico,
        energia.identidad_telescopica,
        energia.excedente_marginal,
        energia.deficit_marginal,
        energia.excedente_neto,
    ) != (1, 1, True, 3, -2, 1):
        print("AUTOTEST | fallo | la curvatura de malla no telescopa")
        return 1
    if energia != _energia_de_malla(malla[9], 4, 4, malla[1], malla[2]):
        print("AUTOTEST | fallo | la energia no se recomputa desde el detalle")
        return 1

    # 3 · la bandera de rango viaja en la red, revalida y el verificador
    # refuta una cota movida a mano.
    red_rango = red_de(
        24,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        ponderaciones=(PonderacionDeVertice("v", 3),),
        rango_cg_minimal=True,
    )
    datos_rango = a_dict_red(red_rango)
    certificado = datos_rango["reparaciones_enteras"][0]["certificado"]
    if (
        datos_rango["flujo_tipado"].get("rango_cg_minimal") is not True
        or certificado.get("metodo") != "rango_cg_minimal"
        or certificado.get("rango_cg_minimal") != 1
        or certificado.get("cota_rango_0") != 0
        or certificado.get("mejor_cota_rango_1") != 6
    ):
        print("AUTOTEST | fallo | el rango minimal no viaja en la red")
        return 1
    if desde_dict_red(datos_rango).digest() != red_rango.digest():
        print("AUTOTEST | fallo | la red de rango minimal no revalida")
        return 1
    destino_rango = os.path.join(directorio, "autotest-anillo20-rango")
    generar(datos_rango, destino_rango)
    codigo, salida = _correr_verificador(destino_rango)
    if codigo != (0 if red_rango.conservado else 1) or "red |" not in salida:
        print(
            "AUTOTEST | fallo | el paquete de rango minimal devolvio RC %d" % codigo
        )
        print(salida)
        return 1
    ruta_rango = os.path.join(destino_rango, "recibo.json")
    with open(ruta_rango, encoding="utf-8") as flujo:
        manipulado_rango = json.load(flujo)
    manipulado_rango["reparaciones_enteras"][0]["certificado"]["cota_rango_0"] = 99
    with open(ruta_rango, "w", encoding="utf-8") as flujo:
        json.dump(manipulado_rango, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino_rango)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | la cota de rango manipulada no refuto (RC %d)"
            % codigo
        )
        print(salida)
        return 1

    # 4 · la energia viaja en la red, revalida y una curvatura movida levanta.
    conjunta = PerturbacionCapacidadBalance(
        "v",
        "a->v",
        1,
        1,
        4,
        4,
        detalle_celdas=True,
        geometria_malla=True,
        energia_malla=True,
    )
    red_energia = red_de(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        capacidad_balance=(conjunta,),
    )
    datos_energia = a_dict_red(red_energia)
    publicada = datos_energia["estabilidades_capacidad_balance"][0].get("energia_malla")
    if (
        datos_energia["flujo_tipado"]["perturbaciones_capacidad_balance"][0].get(
            "energia_malla"
        )
        is not True
        or publicada is None
        or publicada.get("curvatura_acumulada") != publicada.get("borde_telescopico")
    ):
        print("AUTOTEST | fallo | la energia de malla no viaja en la red")
        return 1
    if desde_dict_red(datos_energia).digest() != red_energia.digest():
        print("AUTOTEST | fallo | la red con energia no revalida")
        return 1
    destino_energia = os.path.join(directorio, "autotest-anillo20-energia")
    generar(datos_energia, destino_energia)
    codigo, salida = _correr_verificador(destino_energia)
    if codigo != (0 if red_energia.conservado else 1):
        print("AUTOTEST | fallo | el paquete de energia devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta_energia = os.path.join(destino_energia, "recibo.json")
    with open(ruta_energia, encoding="utf-8") as flujo:
        manipulado_energia = json.load(flujo)
    manipulado_energia["estabilidades_capacidad_balance"][0]["energia_malla"][
        "curvatura_acumulada"
    ] = 99
    with open(ruta_energia, "w", encoding="utf-8") as flujo:
        json.dump(manipulado_energia, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino_energia)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | la curvatura manipulada no refuto (RC %d)" % codigo
        )
        print(salida)
        return 1

    # 5 · los ciclos fundamentales del triangulo viajan y el verificador
    # refuta un ciclo movido a mano.
    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    if _homologia_del_nervio([(0, 1), (0, 2), (1, 2)], 3, con_ciclos=True)[-2:] != (
        ((0, 1), (0, 2)),
        ((1, 0, 2),),
    ):
        print("AUTOTEST | fallo | el ciclo fundamental del triangulo no es exacto")
        return 1
    red_ciclos = red_de(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        perturbaciones=(p1, p2, p3),
        acopladas=(
            PerturbacionBidireccional(p1, p2),
            PerturbacionBidireccional(p2, p3),
            PerturbacionBidireccional(p1, p3),
        ),
        descomposicion_mobius=True,
    )
    if len(red_ciclos.descomposiciones_mobius) != 1:
        print("AUTOTEST | fallo | la red no publica la descomposicion de ciclos")
        return 1
    descomposicion = red_ciclos.descomposiciones_mobius[0]
    if (
        descomposicion.bosque_generador,
        descomposicion.ciclos_fundamentales,
        descomposicion.soporte_en_ciclos,
    ) != (((0, 1), (0, 2)), ((1, 0, 2),), (6, 7)):
        print("AUTOTEST | fallo | el bosque o el ciclo fundamental no se publican")
        return 1
    datos_ciclos = a_dict_red(red_ciclos)
    if desde_dict_red(datos_ciclos).digest() != red_ciclos.digest():
        print("AUTOTEST | fallo | la red con ciclos no revalida")
        return 1
    destino_ciclos = os.path.join(directorio, "autotest-anillo20-ciclos")
    generar(datos_ciclos, destino_ciclos)
    codigo, salida = _correr_verificador(destino_ciclos)
    if codigo != (0 if red_ciclos.conservado else 1):
        print("AUTOTEST | fallo | el paquete de ciclos devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta_ciclos = os.path.join(destino_ciclos, "recibo.json")
    with open(ruta_ciclos, encoding="utf-8") as flujo:
        manipulado_ciclos = json.load(flujo)
    manipulado_ciclos["descomposiciones_mobius"][0]["ciclos_fundamentales"] = [
        [0, 1, 2]
    ]
    with open(ruta_ciclos, "w", encoding="utf-8") as flujo:
        json.dump(manipulado_ciclos, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino_ciclos)
    if codigo != 2 or "REFUTA |" not in salida:
        print("AUTOTEST | fallo | el ciclo manipulado no refuto (RC %d)" % codigo)
        print(salida)
        return 1
    return 0


def _red_de_prueba(
    cantidad: int,
    empaques,
    capacidades=(),
    ponderaciones=(),
    perturbaciones=(),
    acopladas=(),
    capacidad_balance=(),
    descomposicion_mobius: bool = False,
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
) -> ReciboRed:
    """La red de dos etapas que el autotest usa para ejercitar las banderas."""

    texto_manifiesto = "%s  a.tsv\n%s  b.tsv\n" % ("a" * 64, "b" * 64)
    pagina = pagina_desde_manifiesto(leer_manifiesto(texto_manifiesto))

    def salto(origen: str, destino: str) -> Recibo:
        return Recibo(
            tramos=(
                Tramo(
                    origen=origen,
                    destino=destino,
                    veredicto=VeredictoDeComposicion.INTACTA,
                    pagina_origen=pagina.filas,
                    pagina_destino=pagina.filas,
                    testigos=(),
                ),
            )
        )

    def etapa(nodo: str, origenes: Sequence[str]) -> ReciboDag:
        return componer_dag(
            [salto(origen, nodo) for origen in origenes], nodo, pagina.filas
        )

    v = etapa("v", ("a", "u"))
    z = etapa("z", ("v", "zz"))
    return componer_red_dag(
        (v, z),
        flujo_tipado=FlujoTipado(
            (
                PartidaTipada("v->z", "SKU-1", "pieza", cantidad, cantidad),
                PartidaTipada("zz->z", "SKU-1", "pieza", 0, 0),
            ),
            (),
            tuple(empaques),
            tuple(capacidades),
            (),
            None,
            tuple(ponderaciones),
            tuple(perturbaciones),
            False,
            tuple(acopladas),
            False,
            tuple(capacidad_balance),
            False,
            descomposicion_mobius,
            False,
            rango_cg_minimal,
            descomposicion_brecha_cg,
            gram_ciclos,
            espectro_gram,
            congruencia_gram,
            smith_gram,
            gram_orientado,
            hodge_ciclos,
            cotas_espectrales_gram,
            hodge_helmholtz,
            proyector_hodge_foster,
            cotas_potencia_gram,
            laplaciano_foster_global,
            cirugia_kirchhoff,
            dualidad_matrix_tree,
            zeta_espectral_laplaciano,
            zeta_ihara_bass,
            curvatura_ricci_forman,
            operador_hashimoto,
            formula_explicita_ihara,
            gauss_bonnet_2d,
            geodesicas_primas_ihara,
            ecuacion_funcional_ihara,
            hodge_simplicial_2d,
            energia_dirichlet_tellegen,
            capacidad_corte_energia,
            autonomia_cheeger_modular,
            sensibilidad_energetica_enlace,
            centralidad_informacion_red,
            particion_autonomia_dual,
            distribucion_contingencia_lodf,
            metrica_biarmonica_red,
            amortiguamiento_capacitivo_red,
            contingencia_doble_woodbury,
            curvatura_resistencia_devriendt,
            momentos_espectrales_superiores,
            metrica_resistencia_foster,
            tiempos_impacto_kemeny,
            sensibilidad_kirchhoff_braess,
            atribucion_energia_kirchhoff,
            impedancia_multiterminal,
            cheeger_resistivo_corte,
            participacion_biarmonica,
            divergencia_foster_kirchhoff,
            dualidad_platonicas,
            arboles_generadores_kirchhoff,
            invariantes_vieta_espectrales,
            dualidad_resistiva_planar,
            impedancia_transferencia_kirchhoff,
            momentos_newton_girard,
            euler_resistivo_platonicos,
            tellegen_ortogonal_ciclo_corte,
            cota_kirchhoff_conectividad,
            wiener_kirchhoff_platonicos,
            shapley_resistivo_foster,
            sandwich_sturm_conectividad,
            flujo_thomson_platonicos,
            kemeny_hitting_commute,
            sturm_normalizado_cheeger,
            kemeny_hitting_platonicos,
            rayleigh_arboles_generadores,
            tetali_biarmonico,
            distancia_regular_platonicos,
            kirchhoff_menor_forests,
            energia_dirichlet_armonicas,
            arboles_generadores_platonicos,
            reduccion_kron_schur,
            foster_ciclos_ortogonalidad,
            antipodal_espectral_platonicos,
            ley_triangulo_kron_arboles,
            dirichlet_neumann_rayleigh,
            polinomio_bosques_platonicos,
        ),
    )


def _auto_test_anillo21(directorio: str) -> int:
    """Ejercita la brecha CG, el regimen de malla y el Gram de ciclos.

    El 21a descompone la brecha entera en su parte racional y sus saltos de
    rango; el 21b clasifica la superficie de costo y publica el precio de
    romper su frontera; el 21c mide el solapamiento de los ciclos con la matriz
    de Gram y su rango sobre F_2. El verificador autonomo recomputa las tres
    piezas y refuta su manipulacion.
    """

    # 1 · el 21a aisla la parte racional y el salto de rango 1.
    fraccion = _rango_cg_minimal(
        [[-2], [-1]],
        (-1, -1),
        [0],
        [1],
        [1, 1],
        1,
        (1,),
        descomposicion_brecha_cg=True,
    )
    if (
        fraccion is None
        or fraccion.delta_rango_0 != Fraction(1, 2)
        or fraccion.delta_rango_1 != 0
        or fraccion.filas_activas_cg != 0
    ):
        print("AUTOTEST | fallo | la brecha racional 1/2 no se aisla")
        return 1
    pareja = _rango_cg_minimal(
        [[-3], [-3]],
        [-2, -2],
        [0],
        [1],
        [1, 1],
        2,
        (1,),
        descomposicion_brecha_cg=True,
    )
    if (
        pareja is None
        or pareja.delta_rango_1 != 2
        or pareja.delta_rango_2 != 0
        or pareja.filas_activas_cg != 2
    ):
        print("AUTOTEST | fallo | la pareja fuerte no firma su salto")
        return 1

    # 2 · el 21b publica el regimen mixto y sus cinco saltos de frontera.
    malla = _radio_capacidad_balance(
        [[2, 3]],
        [5],
        [0, 0],
        [2, 2],
        0,
        1,
        0,
        1,
        4,
        4,
        detalle_celdas=True,
        geometria_malla=True,
        energia_malla=True,
        regimen_malla=True,
    )
    if malla is None or len(malla) != 13 or not isinstance(malla[12], RegimenMalla):
        print("AUTOTEST | fallo | el regimen de malla no se publica")
        return 1
    regimen = malla[12]
    if (
        regimen.regimen_curvatura,
        regimen.flujo_superaditivo,
        regimen.flujo_subaditivo,
        regimen.saltos_frontera_pareto,
    ) != (
        "mixto",
        3,
        -2,
        ((0, 2, 1), (0, 3, 1), (1, 0, 1), (1, 1, 1), (1, 3, 1), (2, 1, 1)),
    ):
        print("AUTOTEST | fallo | el regimen mixto no publica sus saltos")
        return 1

    # 3 · el 21c publica el Gram del triangulo y su rango sobre F_2.
    if _homologia_del_nervio([(0, 1), (0, 2), (1, 2)], 3, con_gram=True)[8:] != (
        ((3,),),
        1,
        True,
        0,
    ):
        print("AUTOTEST | fallo | el Gram del triangulo no es exacto")
        return 1
    if _homologia_del_nervio(
        [(0, 1), (1, 2), (2, 0), (0, 3), (3, 1)], 4, con_gram=True
    )[8:] != (((3, 1), (1, 3)), 2, False, 1):
        print("AUTOTEST | fallo | el Gram compartido no mide el solapamiento")
        return 1

    # 4 · la brecha viaja en la red, revalida y un salto movido refuta.
    red_brecha = _red_de_prueba(
        24,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 12),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 10),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 1),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        ponderaciones=(PonderacionDeVertice("v", 3),),
        rango_cg_minimal=True,
        descomposicion_brecha_cg=True,
    )
    datos_brecha = a_dict_red(red_brecha)
    certificado = datos_brecha["reparaciones_enteras"][0]["certificado"]
    if (
        datos_brecha["flujo_tipado"].get("descomposicion_brecha_cg") is not True
        or (certificado.get("delta_rango_0"), certificado.get("delta_rango_1"))
        != ([0, 1], 6)
        or certificado.get("filas_activas_cg") != 1
    ):
        print("AUTOTEST | fallo | la brecha CG no viaja en la red")
        return 1
    if desde_dict_red(datos_brecha).digest() != red_brecha.digest():
        print("AUTOTEST | fallo | la red con brecha no revalida")
        return 1
    destino_brecha = os.path.join(directorio, "autotest-anillo21-brecha")
    generar(datos_brecha, destino_brecha)
    codigo, salida = _correr_verificador(destino_brecha)
    if codigo != (0 if red_brecha.conservado else 1) or "red |" not in salida:
        print("AUTOTEST | fallo | el paquete de brecha devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta_brecha = os.path.join(destino_brecha, "recibo.json")
    with open(ruta_brecha, encoding="utf-8") as flujo:
        manipulado_brecha = json.load(flujo)
    manipulado_brecha["reparaciones_enteras"][0]["certificado"]["delta_rango_1"] = 5
    with open(ruta_brecha, "w", encoding="utf-8") as flujo:
        json.dump(manipulado_brecha, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino_brecha)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | el salto de brecha manipulado no refuto (RC %d)"
            % codigo
        )
        print(salida)
        return 1

    # 5 · el regimen viaja en la red, revalida y un flujo movido refuta.
    conjunta = PerturbacionCapacidadBalance(
        "v",
        "a->v",
        1,
        1,
        4,
        4,
        detalle_celdas=True,
        geometria_malla=True,
        energia_malla=True,
        regimen_malla=True,
    )
    red_regimen = _red_de_prueba(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        capacidad_balance=(conjunta,),
    )
    datos_regimen = a_dict_red(red_regimen)
    if (
        datos_regimen["flujo_tipado"]["perturbaciones_capacidad_balance"][0].get(
            "regimen_malla"
        )
        is not True
        or datos_regimen["estabilidades_capacidad_balance"][0]
        .get("regimen_malla", {})
        .get("regimen_curvatura")
        != "mixto"
    ):
        print("AUTOTEST | fallo | el regimen de malla no viaja en la red")
        return 1
    if desde_dict_red(datos_regimen).digest() != red_regimen.digest():
        print("AUTOTEST | fallo | la red con regimen no revalida")
        return 1
    destino_regimen = os.path.join(directorio, "autotest-anillo21-regimen")
    generar(datos_regimen, destino_regimen)
    codigo, salida = _correr_verificador(destino_regimen)
    if codigo != (0 if red_regimen.conservado else 1):
        print("AUTOTEST | fallo | el paquete de regimen devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta_regimen = os.path.join(destino_regimen, "recibo.json")
    with open(ruta_regimen, encoding="utf-8") as flujo:
        manipulado_regimen = json.load(flujo)
    manipulado_regimen["estabilidades_capacidad_balance"][0]["regimen_malla"][
        "flujo_superaditivo"
    ] = 99
    with open(ruta_regimen, "w", encoding="utf-8") as flujo:
        json.dump(manipulado_regimen, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino_regimen)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | el flujo de regimen manipulado no refuto (RC %d)"
            % codigo
        )
        print(salida)
        return 1

    # 6 · el Gram viaja en la red, revalida y una matriz movida refuta.
    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    red_gram = _red_de_prueba(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        perturbaciones=(p1, p2, p3),
        acopladas=(
            PerturbacionBidireccional(p1, p2),
            PerturbacionBidireccional(p2, p3),
            PerturbacionBidireccional(p1, p3),
        ),
        descomposicion_mobius=True,
        gram_ciclos=True,
    )
    datos_gram = a_dict_red(red_gram)
    descomposicion = datos_gram["descomposiciones_mobius"][0]
    if (
        datos_gram["flujo_tipado"].get("gram_ciclos") is not True
        or descomposicion.get("matriz_gram_ciclos") != [[3]]
        or descomposicion.get("rango_ciclos_f2") != descomposicion.get("betti_1")
    ):
        print("AUTOTEST | fallo | el Gram de ciclos no viaja en la red")
        return 1
    if desde_dict_red(datos_gram).digest() != red_gram.digest():
        print("AUTOTEST | fallo | la red con Gram no revalida")
        return 1
    destino_gram = os.path.join(directorio, "autotest-anillo21-gram")
    generar(datos_gram, destino_gram)
    codigo, salida = _correr_verificador(destino_gram)
    if codigo != (0 if red_gram.conservado else 1):
        print("AUTOTEST | fallo | el paquete de Gram devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta_gram = os.path.join(destino_gram, "recibo.json")
    with open(ruta_gram, encoding="utf-8") as flujo:
        manipulado_gram = json.load(flujo)
    manipulado_gram["descomposiciones_mobius"][0]["matriz_gram_ciclos"] = [[9]]
    with open(ruta_gram, "w", encoding="utf-8") as flujo:
        json.dump(manipulado_gram, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino_gram)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | el Gram manipulado no refuto (RC %d)" % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo22(directorio: str) -> int:
    """Ejercita el espectro exacto del Gram: polinomio, congruencia y Smith.

    Sobre el Gram de K4, `((3,1,1),(1,3,1),(1,1,3))`, el polinomio es
    `x^3 - 9x^2 + 24x - 20`, los pivotes son `3, 8/3, 5/2` y los invariantes de
    Smith `(1, 2, 10)`: el rango entero es 3 pero sobre F_2 solo 1, de modo que
    dos unidades del reticulo de ciclos son torsion par. El verificador
    autonomo recomputa las tres piezas y refuta su manipulacion.
    """

    matriz = ((3, 1, 1), (1, 3, 1), (1, 1, 3))
    espectro = _espectro_de_gram(
        matriz,
        3,
        con_espectro=True,
        con_congruencia=True,
        con_smith=True,
    )
    if (
        espectro is None
        or espectro.polinomio_caracteristico != (1, -9, 24, -20)
        or espectro.traza != 9
        or espectro.determinante != 20
        or espectro.rango != 3
        or espectro.norma_frobenius != 33
        or espectro.menores_principales != (3, 8, 20)
        or tuple(str(pivote) for pivote in espectro.pivotes_congruencia)
        != ("3", "8/3", "5/2")
        or espectro.invariantes_smith != (1, 2, 10)
        or espectro.rango_f2 != 1
        or espectro.deficit_f2 != 2
        or espectro.valuacion_2 != 2
    ):
        print("AUTOTEST | fallo | el espectro de K4 no es exacto")
        return 1
    if _smith_normal_form(((3, 1), (1, 3))) != (1, 8):
        print("AUTOTEST | fallo | Smith del Gram compartido no da (1, 8)")
        return 1
    if _smith_normal_form(((3,),)) != (3,):
        print("AUTOTEST | fallo | Smith del triangulo no da (3)")
        return 1
    try:
        FlujoTipado(
            partidas=(PartidaTipada("v->z", "SKU-1", "pieza", 1, 1),),
            descomposicion_mobius=True,
            espectro_gram=True,
        )
    except ContratoViolado:
        pass
    else:
        print("AUTOTEST | fallo | el espectro acepto no tener Gram de ciclos")
        return 1

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    red_espectro = _red_de_prueba(
        6,
        (
            EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
            EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
        ),
        (
            CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
            CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
        ),
        perturbaciones=(p1, p2, p3, p4),
        acopladas=(
            PerturbacionBidireccional(p1, p2),
            PerturbacionBidireccional(p1, p3),
            PerturbacionBidireccional(p1, p4),
            PerturbacionBidireccional(p2, p3),
            PerturbacionBidireccional(p2, p4),
            PerturbacionBidireccional(p3, p4),
        ),
        descomposicion_mobius=True,
        gram_ciclos=True,
        espectro_gram=True,
        congruencia_gram=True,
        smith_gram=True,
    )
    datos_espectro = a_dict_red(red_espectro)
    descomposicion = datos_espectro["descomposiciones_mobius"][0]
    if (
        datos_espectro["flujo_tipado"].get("espectro_gram") is not True
        or datos_espectro["flujo_tipado"].get("congruencia_gram") is not True
        or datos_espectro["flujo_tipado"].get("smith_gram") is not True
        or descomposicion.get("polinomio_caracteristico_gram")
        != [1, -9, 24, -20]
        or descomposicion.get("determinante_gram") != 20
        or descomposicion.get("invariantes_smith_gram") != [1, 2, 10]
        or descomposicion.get("deficit_f2_gram") != 2
    ):
        print("AUTOTEST | fallo | el espectro del Gram no viaja en la red")
        return 1
    if desde_dict_red(datos_espectro).digest() != red_espectro.digest():
        print("AUTOTEST | fallo | la red con espectro no revalida")
        return 1
    destino_espectro = os.path.join(directorio, "autotest-anillo22-espectro")
    generar(datos_espectro, destino_espectro)
    codigo, salida = _correr_verificador(destino_espectro)
    if codigo != (0 if red_espectro.conservado else 1):
        print("AUTOTEST | fallo | el paquete de espectro devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta_espectro = os.path.join(destino_espectro, "recibo.json")
    with open(ruta_espectro, encoding="utf-8") as flujo:
        manipulado_espectro = json.load(flujo)
    manipulado_espectro["descomposiciones_mobius"][0][
        "invariantes_smith_gram"
    ] = [1, 2, 11]
    with open(ruta_espectro, "w", encoding="utf-8") as flujo:
        json.dump(
            manipulado_espectro, flujo, ensure_ascii=False, sort_keys=True
        )
    codigo, salida = _correr_verificador(destino_espectro)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | los invariantes manipulados no refutaron (RC %d)"
            % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo23(directorio: str) -> int:
    """Ejercita el Gram orientado, el flujo de Hodge y las cotas exactas.

    Sobre K4 la incidencia orientada `B~_C` (3 x 6) da
    `G~ = ((3,1,-1),(1,3,1),(-1,1,3))`, con `det(G~) = 16`, que es el numero
    de bosques generadores, frente al Gram no orientado de determinante 20.
    La adjunta entera `((8,-4,4),(-4,8,-4),(4,-4,8))` produce el flujo
    armonico minimo `(-1/2, 0, 1/2, -1/2, 0, -1/2)`, de energia 1, y las
    cotas `2/3 <= lambda <= 9`, con numero de condicion 27/2. El verificador
    autonomo recomputa todo y refuta su manipulacion.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    acopladas = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=acopladas,
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
    )
    datos = a_dict_red(red)
    descomposicion = datos["descomposiciones_mobius"][0]
    if (
        datos["flujo_tipado"].get("gram_orientado") is not True
        or datos["flujo_tipado"].get("hodge_ciclos") is not True
        or datos["flujo_tipado"].get("cotas_espectrales_gram") is not True
        or descomposicion.get("matriz_gram_orientado")
        != [[3, 1, -1], [1, 3, 1], [-1, 1, 3]]
        or descomposicion.get("bosques_generadores") != 16
        or descomposicion.get("determinante_no_orientado_gram") != 20
        or descomposicion.get("diferencia_det_paridad") != 4
        or descomposicion.get("invariantes_smith_orientado") != [1, 4, 4]
        or descomposicion.get("rango_orientado_f2") != 3
        or descomposicion.get("deficit_f2_orientado") != 0
        or descomposicion.get("rango_gram_orientado_f2") != 1
        or descomposicion.get("deficit_gram_orientado_f2") != 2
        or descomposicion.get("valuacion_2_orientada") != 4
        or descomposicion.get("holonomia_hodge") != [1, 1, 1]
        or descomposicion.get("adjunta_gram_orientado")
        != [[8, -4, 4], [-4, 8, -4], [4, -4, 8]]
        or descomposicion.get("flujo_armonico_hodge")
        != [[-1, 2], [0, 1], [1, 2], [-1, 2], [0, 1], [-1, 2]]
        or descomposicion.get("energia_hodge") != [1, 1]
        or descomposicion.get("lambda_min_cota_gram") != [2, 3]
        or descomposicion.get("lambda_max_cota_gram") != 9
        or descomposicion.get("kappa_cota_gram") != [27, 2]
        or descomposicion.get("polinomio_caracteristico_orientado")
        != [1, -9, 24, -16]
    ):
        print("AUTOTEST | fallo | el anillo 23 no es exacto en K4")
        return 1
    if _bosques_generadores_por_kirchhoff(
        ((0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3)), 4
    ) != 16:
        print("AUTOTEST | fallo | Kirchhoff no cuenta 16 bosques en K4")
        return 1
    if desde_dict_red(datos).digest() != red.digest():
        print("AUTOTEST | fallo | la red orientada no revalida")
        return 1
    try:
        FlujoTipado(
            partidas=(PartidaTipada("v->z", "SKU-1", "pieza", 1, 1),),
            descomposicion_mobius=True,
            gram_ciclos=True,
            hodge_ciclos=True,
        )
    except ContratoViolado:
        pass
    else:
        print("AUTOTEST | fallo | Hodge acepto no tener Gram orientado")
        return 1
    sin_orientado = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=acopladas,
        descomposicion_mobius=True,
        gram_ciclos=True,
        espectro_gram=True,
        congruencia_gram=True,
        smith_gram=True,
    )
    publicada = a_dict_red(sin_orientado)["descomposiciones_mobius"][0]
    if (
        "bosques_generadores" in publicada
        or "energia_hodge" in publicada
        or "kappa_cota_gram" in publicada
        or publicada.get("determinante_gram") != 20
        or publicada.get("polinomio_caracteristico_gram") != [1, -9, 24, -20]
    ):
        print("AUTOTEST | fallo | el anillo 23 cambio el anillo 22 apagado")
        return 1
    destino = os.path.join(directorio, "autotest-anillo23-orientado")
    generar(datos, destino)
    codigo, salida = _correr_verificador(destino)
    if codigo != (0 if red.conservado else 1):
        print("AUTOTEST | fallo | el paquete orientado devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta = os.path.join(destino, "recibo.json")
    with open(ruta, encoding="utf-8") as flujo:
        manipulado = json.load(flujo)
    manipulado["descomposiciones_mobius"][0]["bosques_generadores"] = 15
    with open(ruta, "w", encoding="utf-8") as flujo:
        json.dump(manipulado, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | los bosques manipulados no refutaron (RC %d)"
            % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo24(directorio: str) -> int:
    """Ejercita Hodge-Helmholtz, el proyector de Foster y el gauge.

    Sobre K4 la incidencia nodal `D` anula la incidencia de ciclos
    (`D B~_C^T = 0`); el flujo canonico `f = (1,...,1)` se parte en un ciclo
    de energia 1 y un gradiente de energia 5 (Pitagoras 6 = 5 + 1). El
    proyector escalado cumple `Pi_C^2 = 16 Pi_C`, sus trazas valen 48 y la ley
    de Foster cierra `6 x 1/2 = 3`. El cambio unimodular de base deja intactos
    el proyector y las resistencias, y afina las cotas a `16/17 <= lambda <= 6`
    con numero de condicion `51/8`. El verificador autonomo recomputa todo.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    acopladas = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=acopladas,
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
    )
    datos = a_dict_red(red)
    descomposicion = datos["descomposiciones_mobius"][0]
    if (
        datos["flujo_tipado"].get("hodge_helmholtz") is not True
        or datos["flujo_tipado"].get("proyector_hodge_foster") is not True
        or datos["flujo_tipado"].get("cotas_potencia_gram") is not True
        or descomposicion.get("incidencia_nodos_helmholtz")
        != [
            [-1, -1, -1, 0, 0, 0],
            [1, 0, 0, -1, -1, 0],
            [0, 1, 0, 1, 0, -1],
            [0, 0, 1, 0, 1, 1],
        ]
        or descomposicion.get("flujo_interfaz_helmholtz") != [1, 1, 1, 1, 1, 1]
        or descomposicion.get("flujo_ciclico_helmholtz")
        != [[1, 2], [0, 1], [-1, 2], [1, 2], [0, 1], [1, 2]]
        or descomposicion.get("flujo_gradiente_helmholtz")
        != [[1, 2], [1, 1], [3, 2], [1, 2], [1, 1], [1, 2]]
        or descomposicion.get("energia_total_helmholtz") != 6
        or descomposicion.get("energia_gradiente_helmholtz") != [5, 1]
        or descomposicion.get("energia_ciclica_helmholtz") != [1, 1]
        or descomposicion.get("razon_frustracion_ciclica") != [1, 6]
        or descomposicion.get("conservacion_nodal_helmholtz") is not True
        or descomposicion.get("holonomia_nula_gradiente") is not True
        or descomposicion.get("ortogonalidad_hodge") is not True
        or descomposicion.get("pitagoras_discreto") is not True
        or descomposicion.get("tau_proyector") != 16
        or descomposicion.get("traza_ciclica") != 48
        or descomposicion.get("traza_gradiente") != 48
        or descomposicion.get("resistencias_efectivas")
        != [[1, 2], [1, 2], [1, 2], [1, 2], [1, 2], [1, 2]]
        or descomposicion.get("suma_resistencias") != [3, 1]
        or descomposicion.get("ley_foster") is not True
        or descomposicion.get("matriz_gauge")
        != [[1, 1, 0], [0, 1, 0], [0, 0, 1]]
        or descomposicion.get("proyector_ciclico_invariante") is not True
        or descomposicion.get("resistencias_invariantes") is not True
        or descomposicion.get("traza_gram_cuadrado") != 33
        or descomposicion.get("traza_adjunta_cuadrado") != 288
        or descomposicion.get("lambda_min_cuad") != [16, 17]
        or descomposicion.get("lambda_max_cuad") != 6
        or descomposicion.get("kappa_cuad") != [51, 8]
        or descomposicion.get("signo_bajo_positivo") is not True
        or descomposicion.get("signo_alto_positivo") is not True
    ):
        print("AUTOTEST | fallo | el anillo 24 no es exacto en K4")
        return 1
    if desde_dict_red(datos).digest() != red.digest():
        print("AUTOTEST | fallo | la red de Hodge-Foster no revalida")
        return 1
    try:
        FlujoTipado(
            partidas=(PartidaTipada("v->z", "SKU-1", "pieza", 1, 1),),
            descomposicion_mobius=True,
            gram_ciclos=True,
            gram_orientado=True,
            hodge_ciclos=True,
            cotas_espectrales_gram=True,
            proyector_hodge_foster=True,
        )
    except ContratoViolado:
        pass
    else:
        print("AUTOTEST | fallo | el proyector acepto no tener Helmholtz")
        return 1
    try:
        FlujoTipado(
            partidas=(PartidaTipada("v->z", "SKU-1", "pieza", 1, 1),),
            descomposicion_mobius=True,
            gram_ciclos=True,
            gram_orientado=True,
            hodge_ciclos=True,
            hodge_helmholtz=True,
        )
    except ContratoViolado:
        pass
    else:
        print("AUTOTEST | fallo | Helmholtz acepto no tener cotas espectrales")
        return 1
    sin_potencias = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=acopladas,
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
    )
    publicada = a_dict_red(sin_potencias)["descomposiciones_mobius"][0]
    if (
        "incidencia_nodos_helmholtz" in publicada
        or "tau_proyector" in publicada
        or "lambda_min_cuad" in publicada
        or publicada.get("energia_hodge") != [1, 1]
    ):
        print("AUTOTEST | fallo | el anillo 24 cambio el anillo 23 apagado")
        return 1
    destino = os.path.join(directorio, "autotest-anillo24-hodge")
    generar(datos, destino)
    codigo, salida = _correr_verificador(destino)
    if codigo != (0 if red.conservado else 1):
        print("AUTOTEST | fallo | el paquete de Hodge devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta = os.path.join(destino, "recibo.json")
    with open(ruta, encoding="utf-8") as flujo:
        manipulado = json.load(flujo)
    manipulado["descomposiciones_mobius"][0]["tau_proyector"] = 15
    with open(ruta, "w", encoding="utf-8") as flujo:
        json.dump(manipulado, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | el proyector manipulado no refuto (RC %d)"
            % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo25(directorio: str) -> int:
    """Ejercita el laplaciano nodal, la cirugia y la dualidad (25).

    Sobre K4 la pseudoinversa de Moore-Penrose del laplaciano nodal
    `L = D D^T` reconstruye el gradiente del anillo 24a, la resistencia nodal
    coincide con `R_eff = 1/2` en las seis aristas y el indice de Kirchhoff
    vale `3`. La cirugia de borrado-contraccion cierra `16 = 8 + 8` en cada
    arista y los cofactores nodales uniformes valen `16 = det(G~)`. Sobre el
    triangulo K3 el indice vale `2` y la cirugia cierra `3 = 1 + 2`.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    triangulo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p2, p3),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    banderas = dict(
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        **banderas,
    )
    datos = a_dict_red(red)
    descomposicion = datos["descomposiciones_mobius"][0]
    if (
        datos["flujo_tipado"].get("laplaciano_foster_global") is not True
        or datos["flujo_tipado"].get("cirugia_kirchhoff") is not True
        or datos["flujo_tipado"].get("dualidad_matrix_tree") is not True
        or descomposicion.get("laplaciano_nodos")
        != [[3, -1, -1, -1], [-1, 3, -1, -1], [-1, -1, 3, -1], [-1, -1, -1, 3]]
        or descomposicion.get("indice_kirchhoff") != [3, 1]
        or descomposicion.get("kirchhoff_por_componente") != [[3, 1]]
        or descomposicion.get("kirchhoff_esperado_por_componente") != [[3, 1]]
        or descomposicion.get("pseudoinversa_valida") is not True
        or descomposicion.get("simetria_pseudoinversa") is not True
        or descomposicion.get("filas_nulas_pseudoinversa") is not True
        or descomposicion.get("potencial_reconstruye_gradiente") is not True
        or descomposicion.get("desigualdad_triangular") is not True
        or descomposicion.get("identidad_arista") is not True
        or descomposicion.get("indice_kirchhoff_cerrado") is not True
        or descomposicion.get("bosques_totales") != 16
        or descomposicion.get("bosques_por_componente") != [16]
        or descomposicion.get("tau_borrada") != [8, 8, 8, 8, 8, 8]
        or descomposicion.get("tau_contraida") != [8, 8, 8, 8, 8, 8]
        or descomposicion.get("es_puente") != [False] * 6
        or descomposicion.get("cirugia_cierra") is not True
        or descomposicion.get("identidad_resistencia") is not True
        or descomposicion.get("cofactores_nodales") != [[16, 16, 16, 16]]
        or descomposicion.get("determinantes_gram_dualidad") != [16]
        or descomposicion.get("cofactores_uniformes") is not True
        or descomposicion.get("equivalencia_nodal_ciclica") is not True
    ):
        print("AUTOTEST | fallo | el anillo 25 no es exacto en K4")
        return 1
    if desde_dict_red(datos).digest() != red.digest():
        print("AUTOTEST | fallo | la red nodal no revalida")
        return 1
    triangulo_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3),
        acopladas=triangulo,
        **banderas,
    )
    triangulo_datos = a_dict_red(triangulo_red)["descomposiciones_mobius"][0]
    if (
        triangulo_datos.get("indice_kirchhoff") != [2, 1]
        or triangulo_datos.get("bosques_totales") != 3
        or triangulo_datos.get("tau_borrada") != [1, 1, 1]
        or triangulo_datos.get("tau_contraida") != [2, 2, 2]
        or triangulo_datos.get("cofactores_nodales") != [[3, 3, 3]]
        or triangulo_datos.get("determinantes_gram_dualidad") != [3]
    ):
        print("AUTOTEST | fallo | el anillo 25 no es exacto en K3")
        return 1
    for base, argumentos, mensaje in (
        (
            dict(
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
            ),
            dict(laplaciano_foster_global=True),
            "el laplaciano acepto no tener cotas de potencia",
        ),
        (
            dict(
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
            ),
            dict(cirugia_kirchhoff=True),
            "la cirugia acepto no tener laplaciano global",
        ),
        (
            dict(
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
            ),
            dict(dualidad_matrix_tree=True),
            "la dualidad acepto no tener cirugia",
        ),
    ):
        try:
            FlujoTipado(
                partidas=(PartidaTipada("v->z", "SKU-1", "pieza", 1, 1),),
                **base,
                **argumentos,
            )
        except ContratoViolado:
            pass
        else:
            print("AUTOTEST | fallo | %s" % mensaje)
            return 1
    sin_anillo = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
    )
    publicada = a_dict_red(sin_anillo)["descomposiciones_mobius"][0]
    if (
        "laplaciano_nodos" in publicada
        or "bosques_totales" in publicada
        or "cofactores_nodales" in publicada
        or publicada.get("lambda_min_cuad") != [16, 17]
    ):
        print("AUTOTEST | fallo | el anillo 25 cambio el anillo 24 apagado")
        return 1
    destino = os.path.join(directorio, "autotest-anillo25-nodal")
    generar(datos, destino)
    codigo, salida = _correr_verificador(destino)
    if codigo != (0 if red.conservado else 1):
        print("AUTOTEST | fallo | el paquete nodal devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta = os.path.join(destino, "recibo.json")
    with open(ruta, encoding="utf-8") as flujo:
        manipulado = json.load(flujo)
    manipulado["descomposiciones_mobius"][0]["indice_kirchhoff"] = [2, 1]
    with open(ruta, "w", encoding="utf-8") as flujo:
        json.dump(manipulado, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | el indice manipulado no refuto (RC %d)"
            % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo26(directorio: str) -> int:
    """Ejercita la zeta espectral, la zeta de Ihara-Bass y Ricci-Forman (26).

    Sobre K4 la funcion zeta del laplaciano vale `zeta(0) = 3`, los momentos
    `tr(L) = 12`, `tr(L^2) = 48`, `tr(L^3) = 192`, la parte polar `3/4` y el
    determinante regularizado `64 = 4 * 16`. La zeta de Ihara-Bass anula en
    `u = 1` con orden `3` y coeficiente `256`, y la curvatura de Ricci-Forman
    da `+4` en cada una de las seis aristas, total `+24`. Sobre K3 el indice
    espectral vale `2`, la zeta anula con orden `2` y coeficiente `9`, y la
    curvatura da `+3` por arista con total `+9`.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    triangulo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p2, p3),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    banderas = dict(
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        **banderas,
    )
    datos = a_dict_red(red)
    descomposicion = datos["descomposiciones_mobius"][0]
    if (
        datos["flujo_tipado"].get("zeta_espectral_laplaciano") is not True
        or datos["flujo_tipado"].get("zeta_ihara_bass") is not True
        or datos["flujo_tipado"].get("curvatura_ricci_forman") is not True
        or descomposicion.get("zeta_componentes") != [4]
        or descomposicion.get("zeta_cero") != 3
        or descomposicion.get("zeta_momentos") != [12, 48, 192]
        or descomposicion.get("zeta_traza_pseudoinversa") != [3, 4]
        or descomposicion.get("zeta_determinante_regularizado") != 64
        or descomposicion.get("zeta_producto_arboles") != 64
        or descomposicion.get("zeta_indice_kirchhoff") != [3, 1]
        or descomposicion.get("zeta_momento_uno_cierra") is not True
        or descomposicion.get("zeta_momento_dos_cierra") is not True
        or descomposicion.get("zeta_determinante_cierra") is not True
        or descomposicion.get("zeta_polar_cierra") is not True
        or descomposicion.get("ihara_coeficientes")
        != [1, 0, 0, -8, -6, 0, 16, 24, -3, -16, -24, 0, 16]
        or descomposicion.get("ihara_grado") != 12
        or descomposicion.get("ihara_cota_grado") != 12
        or descomposicion.get("ihara_constante") != 1
        or descomposicion.get("ihara_valor_en_uno") != 0
        or descomposicion.get("ihara_orden_en_uno") != 3
        or descomposicion.get("ihara_coeficiente_orden") != 256
        or descomposicion.get("ihara_identidad_bass") is not True
        or descomposicion.get("ihara_identidad_arboles") is not True
        or descomposicion.get("ihara_grado_cierra") is not True
        or descomposicion.get("ihara_constante_unidad") is not True
        or descomposicion.get("ihara_anula_en_uno") is not True
        or descomposicion.get("ricci_curvaturas") != [4, 4, 4, 4, 4, 4]
        or descomposicion.get("ricci_escalares") != [12, 12, 12, 12]
        or descomposicion.get("ricci_total") != 24
        or descomposicion.get("ricci_formula_total") != 24
        or descomposicion.get("ricci_triangulos") != 4
        or descomposicion.get("ricci_aristas_cierran") is not True
        or descomposicion.get("ricci_escalares_cierran") is not True
        or descomposicion.get("ricci_total_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 26 no es exacto en K4")
        return 1
    if desde_dict_red(datos).digest() != red.digest():
        print("AUTOTEST | fallo | la red espectral no revalida")
        return 1
    triangulo_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3),
        acopladas=triangulo,
        **banderas,
    )
    triangulo_datos = a_dict_red(triangulo_red)["descomposiciones_mobius"][0]
    if (
        triangulo_datos.get("zeta_componentes") != [3]
        or triangulo_datos.get("zeta_cero") != 2
        or triangulo_datos.get("zeta_momentos") != [6, 18, 54]
        or triangulo_datos.get("zeta_traza_pseudoinversa") != [2, 3]
        or triangulo_datos.get("zeta_determinante_regularizado") != 9
        or triangulo_datos.get("zeta_producto_arboles") != 9
        or triangulo_datos.get("zeta_indice_kirchhoff") != [2, 1]
        or triangulo_datos.get("ihara_coeficientes") != [1, 0, 0, -2, 0, 0, 1]
        or triangulo_datos.get("ihara_grado") != 6
        or triangulo_datos.get("ihara_orden_en_uno") != 2
        or triangulo_datos.get("ihara_coeficiente_orden") != 9
        or triangulo_datos.get("ricci_curvaturas") != [3, 3, 3]
        or triangulo_datos.get("ricci_escalares") != [6, 6, 6]
        or triangulo_datos.get("ricci_total") != 9
        or triangulo_datos.get("ricci_formula_total") != 9
        or triangulo_datos.get("ricci_triangulos") != 1
    ):
        print("AUTOTEST | fallo | el anillo 26 no es exacto en K3")
        return 1
    for base, argumentos, mensaje in (
        (
            dict(
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
                laplaciano_foster_global=True,
                cirugia_kirchhoff=True,
            ),
            dict(zeta_espectral_laplaciano=True),
            "la zeta espectral acepto no tener dualidad",
        ),
        (
            dict(
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
                laplaciano_foster_global=True,
                cirugia_kirchhoff=True,
                dualidad_matrix_tree=True,
            ),
            dict(zeta_ihara_bass=True),
            "la zeta de Ihara-Bass acepto no tener la espectral",
        ),
        (
            dict(
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
                laplaciano_foster_global=True,
                cirugia_kirchhoff=True,
                dualidad_matrix_tree=True,
                zeta_espectral_laplaciano=True,
            ),
            dict(curvatura_ricci_forman=True),
            "la curvatura acepto no tener la zeta de Ihara-Bass",
        ),
    ):
        try:
            FlujoTipado(
                partidas=(PartidaTipada("v->z", "SKU-1", "pieza", 1, 1),),
                **base,
                **argumentos,
            )
        except ContratoViolado:
            pass
        else:
            print("AUTOTEST | fallo | %s" % mensaje)
            return 1
    sin_anillo = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
    )
    publicada = a_dict_red(sin_anillo)["descomposiciones_mobius"][0]
    if (
        "zeta_cero" in publicada
        or "ihara_grado" in publicada
        or "ricci_total" in publicada
        or publicada.get("lambda_min_cuad") != [16, 17]
    ):
        print("AUTOTEST | fallo | el anillo 26 cambio el anillo 24 apagado")
        return 1
    destino = os.path.join(directorio, "autotest-anillo26-espectral")
    generar(datos, destino)
    codigo, salida = _correr_verificador(destino)
    if codigo != (0 if red.conservado else 1):
        print("AUTOTEST | fallo | el paquete espectral devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta = os.path.join(destino, "recibo.json")
    with open(ruta, encoding="utf-8") as flujo:
        manipulado = json.load(flujo)
    manipulado["descomposiciones_mobius"][0]["ihara_orden_en_uno"] = 2
    with open(ruta, "w", encoding="utf-8") as flujo:
        json.dump(manipulado, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | la zeta manipulada no refuto (RC %d)"
            % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo27(directorio: str) -> int:
    """Ejercita Hashimoto, la formula explicita y Gauss-Bonnet 2D (27).

    Sobre K4 el operador de Hashimoto tiene `12` arcos, `24` unos y un
    `det(I - uB)` de grado `12` que coincide con la zeta de Ihara-Bass
    `(1, 0, 0, -8, -6, 0, 16, 24, -3, -16, -24, 0, 16)`. Los momentos
    `tr(B^k)` valen `(0, 0, 24, 24, 0, 96)` y la formula explicita cierra. Las
    cuatro curvaturas de Gauss-Bonnet valen `+3`, la identidad global da
    `12 = 6 * 2 + 0` y el nervio es una superficie triangular cerrada. Sobre
    K3 los arcos son `6`, los momentos `(0, 0, 6, 0, 0, 6)` y las curvaturas
    `(3, 3, 3)` con `delta_2d = 3` (no cerrada).
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    triangulo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p2, p3),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    banderas = dict(
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        **banderas,
    )
    datos = a_dict_red(red)
    descomposicion = datos["descomposiciones_mobius"][0]
    if (
        datos["flujo_tipado"].get("operador_hashimoto") is not True
        or datos["flujo_tipado"].get("formula_explicita_ihara") is not True
        or datos["flujo_tipado"].get("gauss_bonnet_2d") is not True
        or descomposicion.get("hashimoto_coeficientes")
        != [1, 0, 0, -8, -6, 0, 16, 24, -3, -16, -24, 0, 16]
        or descomposicion.get("hashimoto_grado") != 12
        or descomposicion.get("hashimoto_cota_grado") != 12
        or descomposicion.get("hashimoto_numero_arcos") != 12
        or descomposicion.get("hashimoto_suma_salidas") != 24
        or descomposicion.get("hashimoto_coincide_con_bass") is not True
        or descomposicion.get("hashimoto_matriz_cierra") is not True
        or descomposicion.get("formula_momentos") != [0, 0, 24, 24, 0, 96]
        or descomposicion.get("formula_orden_truncado") != 6
        or descomposicion.get("formula_identidad_cierra") is not True
        or descomposicion.get("formula_primeros_cierran") is not True
        or descomposicion.get("gauss_curvaturas") != [3, 3, 3, 3]
        or descomposicion.get("gauss_total") != 12
        or descomposicion.get("gauss_chi_2") != 2
        or descomposicion.get("gauss_delta_2d") != 0
        or descomposicion.get("gauss_formula_total") != 12
        or descomposicion.get("gauss_triangulos") != 4
        or descomposicion.get("gauss_aristas_en_dos_triangulos") is not True
        or descomposicion.get("gauss_curvaturas_cierran") is not True
        or descomposicion.get("gauss_total_cierra") is not True
        or descomposicion.get("gauss_es_superficie_triangular_cerrada")
        is not True
    ):
        print("AUTOTEST | fallo | el anillo 27 no es exacto en K4")
        return 1
    if len(descomposicion.get("hashimoto_arcos", [])) != 12:
        print("AUTOTEST | fallo | los arcos de Hashimoto no son doce")
        return 1
    if desde_dict_red(datos).digest() != red.digest():
        print("AUTOTEST | fallo | la red de Hashimoto no revalida")
        return 1
    triangulo_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3),
        acopladas=triangulo,
        **banderas,
    )
    triangulo_datos = a_dict_red(triangulo_red)["descomposiciones_mobius"][0]
    if (
        triangulo_datos.get("hashimoto_coeficientes") != [1, 0, 0, -2, 0, 0, 1]
        or triangulo_datos.get("hashimoto_grado") != 6
        or triangulo_datos.get("hashimoto_numero_arcos") != 6
        or triangulo_datos.get("hashimoto_suma_salidas") != 6
        or triangulo_datos.get("hashimoto_coincide_con_bass") is not True
        or triangulo_datos.get("formula_momentos") != [0, 0, 6, 0, 0, 6]
        or triangulo_datos.get("formula_identidad_cierra") is not True
        or triangulo_datos.get("gauss_curvaturas") != [3, 3, 3]
        or triangulo_datos.get("gauss_total") != 9
        or triangulo_datos.get("gauss_chi_2") != 1
        or triangulo_datos.get("gauss_delta_2d") != 3
        or triangulo_datos.get("gauss_formula_total") != 9
        or triangulo_datos.get("gauss_triangulos") != 1
        or triangulo_datos.get("gauss_es_superficie_triangular_cerrada")
        is not False
    ):
        print("AUTOTEST | fallo | el anillo 27 no es exacto en K3")
        return 1
    for base, argumentos, mensaje in (
        (
            dict(
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
                laplaciano_foster_global=True,
                cirugia_kirchhoff=True,
                dualidad_matrix_tree=True,
                zeta_espectral_laplaciano=True,
                zeta_ihara_bass=True,
            ),
            dict(operador_hashimoto=True),
            "el operador de Hashimoto acepto no tener la curvatura de Ricci",
        ),
        (
            dict(
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
                laplaciano_foster_global=True,
                cirugia_kirchhoff=True,
                dualidad_matrix_tree=True,
                zeta_espectral_laplaciano=True,
                zeta_ihara_bass=True,
                curvatura_ricci_forman=True,
            ),
            dict(formula_explicita_ihara=True),
            "la formula explicita acepto no tener el operador de Hashimoto",
        ),
        (
            dict(
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
                laplaciano_foster_global=True,
                cirugia_kirchhoff=True,
                dualidad_matrix_tree=True,
                zeta_espectral_laplaciano=True,
                zeta_ihara_bass=True,
                curvatura_ricci_forman=True,
                operador_hashimoto=True,
            ),
            dict(gauss_bonnet_2d=True),
            "Gauss-Bonnet acepto no tener la formula explicita",
        ),
    ):
        try:
            FlujoTipado(
                partidas=(PartidaTipada("v->z", "SKU-1", "pieza", 1, 1),),
                **base,
                **argumentos,
            )
        except ContratoViolado:
            pass
        else:
            print("AUTOTEST | fallo | %s" % mensaje)
            return 1
    sin_anillo = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
    )
    publicada = a_dict_red(sin_anillo)["descomposiciones_mobius"][0]
    if (
        "hashimoto_grado" in publicada
        or "formula_momentos" in publicada
        or "gauss_total" in publicada
        or publicada.get("ricci_total") != 24
    ):
        print("AUTOTEST | fallo | el anillo 27 cambio el anillo 26 apagado")
        return 1
    destino = os.path.join(directorio, "autotest-anillo27-hashimoto")
    generar(datos, destino)
    codigo, salida = _correr_verificador(destino)
    if codigo != (0 if red.conservado else 1):
        print("AUTOTEST | fallo | el paquete de Hashimoto devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta = os.path.join(destino, "recibo.json")
    with open(ruta, encoding="utf-8") as flujo:
        manipulado = json.load(flujo)
    manipulado["descomposiciones_mobius"][0]["hashimoto_grado"] = 11
    with open(ruta, "w", encoding="utf-8") as flujo:
        json.dump(manipulado, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | el Hashimoto manipulado no refuto (RC %d)"
            % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo28(directorio: str) -> int:
    """Ejercita primos, ecuacion funcional y Hodge simplicial (28).

    Sobre K4 las geodesicas primas valen `(0, 0, 8, 6, 0, 12)` y su mitad
    `(0, 0, 4, 3, 0, 6)`; el producto de Euler coincide con `det(I - uB)`.
    El polinomio de Bass `(1, 0, 2, -8, -3, -16, 8, 0, 16)` es palindromo de
    grado `8` con `q = 3`, y el Hodge simplicial da `beta = (1, 0, 1)`,
    `chi = 2` y energias `6 = 5 + 1 + 0`. Sobre K3 las primas valen
    `(0, 0, 2, 0, 0, 0)`, `beta = (1, 0, 0)` y `3 = 8/3 + 1/3 + 0`.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    triangulo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p2, p3),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
    )
    banderas = dict(
        base,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        **banderas,
    )
    datos = a_dict_red(red)
    descomposicion = datos["descomposiciones_mobius"][0]
    if (
        datos["flujo_tipado"].get("geodesicas_primas_ihara") is not True
        or datos["flujo_tipado"].get("ecuacion_funcional_ihara") is not True
        or datos["flujo_tipado"].get("hodge_simplicial_2d") is not True
        or descomposicion.get("geodesicas_primas")
        != [0, 0, 8, 6, 0, 12]
        or descomposicion.get("geodesicas_sin_orientar")
        != [0, 0, 4, 3, 0, 6]
        or descomposicion.get("geodesicas_momentos")
        != [0, 0, 24, 24, 0, 96]
        or descomposicion.get("geodesicas_producto_euler")
        != [1, 0, 0, -8, -6, 0, 16]
        or descomposicion.get("geodesicas_determinante")
        != [1, 0, 0, -8, -6, 0, 16, 24, -3, -16, -24, 0, 16]
        or descomposicion.get("geodesicas_transformada_cierra") is not True
        or descomposicion.get("geodesicas_primas_pares") is not True
        or descomposicion.get("geodesicas_euler_cierra") is not True
        or descomposicion.get("funcional_q0")
        != [1, 0, 2, -8, -3, -16, 8, 0, 16]
        or descomposicion.get("funcional_exponente") != 2
        or descomposicion.get("funcional_grado") != 8
        or descomposicion.get("funcional_es_regular") is not True
        or descomposicion.get("funcional_grado_regular") != 3
        or descomposicion.get("funcional_defecto_regularidad") != 0
        or descomposicion.get("funcional_defecto") != 0
        or descomposicion.get("funcional_bass_cierra") is not True
        or descomposicion.get("funcional_cierra") is not True
        or descomposicion.get("funcional_simetria_cierra") is not True
        or descomposicion.get("hodge_simplicial_betti") != [1, 0, 1]
        or descomposicion.get("hodge_simplicial_chi") != 2
        or descomposicion.get("hodge_simplicial_energia_total") != [6, 1]
        or descomposicion.get("hodge_simplicial_energia_gradiente")
        != [5, 1]
        or descomposicion.get("hodge_simplicial_energia_rizo") != [1, 1]
        or descomposicion.get("hodge_simplicial_energia_armonica")
        != [0, 1]
        or descomposicion.get("hodge_simplicial_borde_anula") is not True
        or descomposicion.get("hodge_simplicial_euler_poincare")
        is not True
        or descomposicion.get("hodge_simplicial_gradiente_exacto")
        is not True
        or descomposicion.get("hodge_simplicial_rizo_exacto") is not True
        or descomposicion.get("hodge_simplicial_armonico_en_nucleo")
        is not True
        or descomposicion.get("hodge_simplicial_ortogonalidades")
        is not True
        or descomposicion.get("hodge_simplicial_pitagoras") is not True
        or descomposicion.get("hodge_simplicial_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 28 no es exacto en K4")
        return 1
    if desde_dict_red(datos).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 28 no revalida")
        return 1
    triangulo_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3),
        acopladas=triangulo,
        **banderas,
    )
    triangulo_datos = a_dict_red(triangulo_red)["descomposiciones_mobius"][0]
    if (
        triangulo_datos.get("geodesicas_primas") != [0, 0, 2, 0, 0, 0]
        or triangulo_datos.get("geodesicas_sin_orientar")
        != [0, 0, 1, 0, 0, 0]
        or triangulo_datos.get("geodesicas_euler_cierra") is not True
        or triangulo_datos.get("funcional_q0") != [1, 0, 0, -2, 0, 0, 1]
        or triangulo_datos.get("funcional_exponente") != 0
        or triangulo_datos.get("funcional_es_regular") is not True
        or triangulo_datos.get("funcional_grado_regular") != 2
        or triangulo_datos.get("funcional_defecto") != 0
        or triangulo_datos.get("funcional_simetria_cierra") is not True
        or triangulo_datos.get("hodge_simplicial_betti") != [1, 0, 0]
        or triangulo_datos.get("hodge_simplicial_chi") != 1
        or triangulo_datos.get("hodge_simplicial_energia_total") != [3, 1]
        or triangulo_datos.get("hodge_simplicial_energia_gradiente")
        != [8, 3]
        or triangulo_datos.get("hodge_simplicial_energia_rizo") != [1, 3]
        or triangulo_datos.get("hodge_simplicial_energia_armonica")
        != [0, 1]
        or triangulo_datos.get("hodge_simplicial_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 28 no es exacto en K3")
        return 1
    hasta_formula = dict(base)
    hasta_formula.pop("gauss_bonnet_2d")
    for base_requisitos, argumentos, mensaje in (
        (
            hasta_formula,
            dict(geodesicas_primas_ihara=True),
            "las geodesicas primas aceptaron no tener Gauss-Bonnet",
        ),
        (
            base,
            dict(ecuacion_funcional_ihara=True),
            "la ecuacion funcional acepto no tener las geodesicas primas",
        ),
        (
            dict(base, geodesicas_primas_ihara=True),
            dict(hodge_simplicial_2d=True),
            "el Hodge simplicial acepto no tener la ecuacion funcional",
        ),
    ):
        try:
            FlujoTipado(
                partidas=(PartidaTipada("v->z", "SKU-1", "pieza", 1, 1),),
                **base_requisitos,
                **argumentos,
            )
        except ContratoViolado:
            pass
        else:
            print("AUTOTEST | fallo | %s" % mensaje)
            return 1
    sin_anillo = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        **base,
    )
    publicada = a_dict_red(sin_anillo)["descomposiciones_mobius"][0]
    if (
        "geodesicas_primas" in publicada
        or "funcional_q0" in publicada
        or "hodge_simplicial_betti" in publicada
        or publicada.get("gauss_total") != 12
    ):
        print("AUTOTEST | fallo | el anillo 28 cambio el anillo 27 apagado")
        return 1
    destino = os.path.join(directorio, "autotest-anillo28-primas")
    generar(datos, destino)
    codigo, salida = _correr_verificador(destino)
    if codigo != (0 if red.conservado else 1):
        print("AUTOTEST | fallo | el paquete del anillo 28 devolvio RC %d" % codigo)
        print(salida)
        return 1
    ruta = os.path.join(destino, "recibo.json")
    with open(ruta, encoding="utf-8") as flujo:
        manipulado = json.load(flujo)
    manipulado["descomposiciones_mobius"][0]["geodesicas_primas"][2] = 7
    with open(ruta, "w", encoding="utf-8") as flujo:
        json.dump(manipulado, flujo, ensure_ascii=False, sort_keys=True)
    codigo, salida = _correr_verificador(destino)
    if codigo != 2 or "REFUTA |" not in salida:
        print(
            "AUTOTEST | fallo | las primas manipuladas no refutaron (RC %d)"
            % codigo
        )
        print(salida)
        return 1
    return 0


def _auto_test_anillo29(directorio: str) -> int:
    """Ejercita la energia de Tellegen, el corte minimo y Cheeger (29).

    Sobre K4 la energia constante se parte como `6 = 5 + 1 + 0`, el flujo
    maximo global vale `3` y la autonomia modular es `1/3` con `h = 2/3`.
    Sobre K3 la energia vale `3 = 8/3 + 1/3 + 0`, el flujo maximo `2` y la
    autonomia `0` con `h = 1`. En ambos casos la cota de Foster `R Phi >= 1`
    y la banda `h^2/2 <= R <= 2h` cierran por enteros y fracciones.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    triangulo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p2, p3),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
    )
    banderas = dict(
        base,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        **banderas,
    )
    datos = a_dict_red(red)
    descomposicion = datos["descomposiciones_mobius"][0]
    if (
        datos["flujo_tipado"].get("energia_dirichlet_tellegen") is not True
        or datos["flujo_tipado"].get("capacidad_corte_energia") is not True
        or datos["flujo_tipado"].get("autonomia_cheeger_modular") is not True
        or descomposicion.get("energia_tellegen_total") != [6, 1]
        or descomposicion.get("energia_tellegen_util") != [5, 1]
        or descomposicion.get("energia_tellegen_rizo") != [1, 1]
        or descomposicion.get("energia_tellegen_armonica") != [0, 1]
        or descomposicion.get("energia_tellegen_tellegen") != [5, 1]
        or descomposicion.get("energia_tellegen_pitagoras") is not True
        or descomposicion.get("energia_tellegen_identidad") is not True
        or descomposicion.get("energia_tellegen_cierra") is not True
        or descomposicion.get("capacidad_corte_flujo_global") != 3
        or descomposicion.get("capacidad_corte_par_critico") != [0, 1]
        or descomposicion.get("capacidad_corte_foster") is not True
        or descomposicion.get("capacidad_corte_cota_grado") is not True
        or descomposicion.get("capacidad_corte_cierra") is not True
        or descomposicion.get("autonomia_cheeger_h") != [2, 3]
        or descomposicion.get("autonomia_cheeger_autonomia") != [1, 3]
        or descomposicion.get("autonomia_cheeger_rayleigh") != [4, 3]
        or descomposicion.get("autonomia_cheeger_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 29 no es exacto en K4")
        return 1
    if desde_dict_red(datos).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 29 no revalida")
        return 1
    triangulo_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3),
        acopladas=triangulo,
        **banderas,
    )
    triangulo_datos = a_dict_red(triangulo_red)["descomposiciones_mobius"][0]
    if (
        triangulo_datos.get("energia_tellegen_total") != [3, 1]
        or triangulo_datos.get("energia_tellegen_util") != [8, 3]
        or triangulo_datos.get("energia_tellegen_rizo") != [1, 3]
        or triangulo_datos.get("energia_tellegen_armonica") != [0, 1]
        or triangulo_datos.get("capacidad_corte_flujo_global") != 2
        or triangulo_datos.get("autonomia_cheeger_h") != [1, 1]
        or triangulo_datos.get("autonomia_cheeger_autonomia") != [0, 1]
        or triangulo_datos.get("autonomia_cheeger_rayleigh") != [3, 2]
        or triangulo_datos.get("autonomia_cheeger_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 29 no es exacto en K3")
        return 1
    if desde_dict_red(a_dict_red(triangulo_red)).digest() != (
        triangulo_red.digest()
    ):
        print("AUTOTEST | fallo | la red triangular del anillo 29 no revalida")
        return 1
    return 0


def _auto_test_anillo30(directorio: str) -> int:
    """Ejercita Rayleigh N-1, la centralidad de informacion y Gauss (30).

    Sobre K4 la potencia se reparte como `5 = 1/4 + 1 + 9/4 + 1/4 + 1 + 1/4`
    y la arista critica `(0, 3)` cuesta `9/2`; la resistencia total vale `3/2`
    y la centralidad de Stephenson-Zelen `8/3` con Kirchhoff `3`. Sobre K3 la
    arista critica `(0, 2)` cuesta `16/3`, la centralidad vale `9/4` y la
    particion de Cheeger separa un vertice con autonomias `0 <= 1/2`. El flujo
    de Gauss coincide con el de frontera en ambos grafos.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    triangulo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p2, p3),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        descomposicion_mobius=True,
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
    )
    banderas = dict(
        base,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        **banderas,
    )
    datos = a_dict_red(red)
    descomposicion = datos["descomposiciones_mobius"][0]
    if (
        datos["flujo_tipado"].get("sensibilidad_energetica_enlace") is not True
        or datos["flujo_tipado"].get("centralidad_informacion_red") is not True
        or datos["flujo_tipado"].get("particion_autonomia_dual") is not True
        or descomposicion.get("sensibilidad_enlace_suma_potencias") != [5, 1]
        or descomposicion.get("sensibilidad_enlace_energia_util") != [5, 1]
        or descomposicion.get("sensibilidad_enlace_arista_critica") != [0, 3]
        or descomposicion.get("sensibilidad_enlace_potencia_critica") != [9, 4]
        or descomposicion.get("sensibilidad_enlace_energia_critica") != [9, 2]
        or descomposicion.get("sensibilidad_enlace_potencias_suman") is not True
        or descomposicion.get("sensibilidad_enlace_n1_cierra") is not True
        or descomposicion.get("sensibilidad_enlace_cierra") is not True
        or descomposicion.get("centralidad_informacion_centralidades")
        != [[8, 3], [8, 3], [8, 3], [8, 3]]
        or descomposicion.get("centralidad_informacion_resistencias_totales")
        != [[3, 2], [3, 2], [3, 2], [3, 2]]
        or descomposicion.get("centralidad_informacion_kirchhoff") != [[3, 1]]
        or descomposicion.get("centralidad_informacion_maxima") != [8, 3]
        or descomposicion.get("centralidad_informacion_suma_resistencias")
        != [6, 1]
        or descomposicion.get("centralidad_informacion_kirchhoff_cierra")
        is not True
        or descomposicion.get("centralidad_informacion_identidad_cierra")
        is not True
        or descomposicion.get("centralidad_informacion_cierra") is not True
        or descomposicion.get("particion_autonoma_conjuntos") != [[0, 1]]
        or descomposicion.get("particion_autonoma_complementos") != [[2, 3]]
        or descomposicion.get("particion_autonoma_cortes") != [4]
        or descomposicion.get("particion_autonoma_autonomias") != [[1, 3]]
        or descomposicion.get("particion_autonoma_autonomias_complemento")
        != [[1, 3]]
        or descomposicion.get("particion_autonoma_flujos_gauss") != [-4]
        or descomposicion.get("particion_autonoma_flujos_frontera") != [-4]
        or descomposicion.get("particion_autonoma_gauss_cierra") is not True
        or descomposicion.get("particion_autonoma_dual_cierra") is not True
        or descomposicion.get("particion_autonoma_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 30 no es exacto en K4")
        return 1
    if desde_dict_red(datos).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 30 no revalida")
        return 1
    triangulo_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3),
        acopladas=triangulo,
        **banderas,
    )
    triangulo_datos = a_dict_red(triangulo_red)["descomposiciones_mobius"][0]
    if (
        triangulo_datos.get("sensibilidad_enlace_energia_util") != [8, 3]
        or triangulo_datos.get("sensibilidad_enlace_arista_critica") != [0, 2]
        or triangulo_datos.get("sensibilidad_enlace_potencia_critica")
        != [16, 9]
        or triangulo_datos.get("sensibilidad_enlace_energia_critica")
        != [16, 3]
        or triangulo_datos.get("sensibilidad_enlace_n1_cierra") is not True
        or triangulo_datos.get("centralidad_informacion_centralidades")
        != [[9, 4], [9, 4], [9, 4]]
        or triangulo_datos.get("centralidad_informacion_kirchhoff")
        != [[2, 1]]
        or triangulo_datos.get("centralidad_informacion_maxima") != [9, 4]
        or triangulo_datos.get("particion_autonoma_conjuntos") != [[0]]
        or triangulo_datos.get("particion_autonoma_complementos") != [[1, 2]]
        or triangulo_datos.get("particion_autonoma_cortes") != [2]
        or triangulo_datos.get("particion_autonoma_volumenes") != [2]
        or triangulo_datos.get("particion_autonoma_volumenes_complemento")
        != [4]
        or triangulo_datos.get("particion_autonoma_autonomias") != [[0, 1]]
        or triangulo_datos.get("particion_autonoma_autonomias_complemento")
        != [[1, 2]]
        or triangulo_datos.get("particion_autonoma_flujos_gauss") != [-2]
        or triangulo_datos.get("particion_autonoma_flujos_frontera") != [-2]
        or triangulo_datos.get("particion_autonoma_dual_cierra") is not True
        or triangulo_datos.get("particion_autonoma_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 30 no es exacto en K3")
        return 1
    if desde_dict_red(a_dict_red(triangulo_red)).digest() != (
        triangulo_red.digest()
    ):
        print("AUTOTEST | fallo | la red triangular del anillo 30 no revalida")
        return 1
    return 0


def _auto_test_anillo31(directorio: str) -> int:
    """Ejercita LODF, la metrica biarmonica y el amortiguamiento (31).

    Sobre `K4` la matriz `X = D^T L^+ D` tiene diagonal `1/2` y LODF `+-1/2`;
    la arista critica `(0, 3)` redistribuye el flujo, la metrica biarmonica
    suma `3/4` y el amortiguamiento vale `4`. Sobre `K3` los LODF valen `+-1`,
    la suma biarmonica `2/3` y el amortiguamiento `3`. La red revalida por la
    puerta de atras en ambos grafos.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    triangulo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p2, p3),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("contingencia_aristas")
        != [[0, 1], [0, 2], [0, 3], [1, 2], [1, 3], [2, 3]]
        or datos.get("contingencia_resistencias") != [[1, 2]] * 6
        or [1, 0, 1, 2] not in (
            datos.get("contingencia_lodf") or []
        )
        or [3, 0, -1, 2] not in (
            datos.get("contingencia_lodf") or []
        )
        or any(
            abs(Fraction(entrada[2], entrada[3])) > Fraction(1, 2)
            for entrada in (datos.get("contingencia_lodf") or [])
        )
        or datos.get("contingencia_simetria_x_cierra") is not True
        or datos.get("contingencia_idempotencia_x_cierra") is not True
        or datos.get("contingencia_diagonal_x_cierra") is not True
        or datos.get("contingencia_conservacion_cierra") is not True
        or datos.get("contingencia_cierra") is not True
        or datos.get("contingencia_arista_critica") != [0, 3]
        or datos.get("contingencia_critica_cierra") is not True
        or datos.get("contingencia_lodf_cierra") is not True
        or datos.get("metrica_biarmonica_suma_total") != [3, 4]
        or datos.get("metrica_biarmonica_trazas") != [[3, 16]]
        or datos.get("metrica_biarmonica_cota_cierra") is not True
        or datos.get("metrica_biarmonica_identidad_cierra") is not True
        or datos.get("amortiguamiento_kirchhoff") != [[3, 1]]
        or datos.get("amortiguamiento_amortiguamientos") != [[4, 1]]
        or datos.get("amortiguamiento_isotropias") != [True]
        or datos.get("amortiguamiento_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 31 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 31 no revalida")
        return 1
    triangulo_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3),
        acopladas=triangulo,
        descomposicion_mobius=True,
        **base,
    )
    triangulo_datos = a_dict_red(triangulo_red)["descomposiciones_mobius"][0]
    if (
        triangulo_datos.get("contingencia_aristas")
        != [[0, 1], [0, 2], [1, 2]]
        or triangulo_datos.get("contingencia_resistencias")
        != [[2, 3]] * 3
        or [1, 0, 1, 1] not in (
            triangulo_datos.get("contingencia_lodf") or []
        )
        or [2, 0, -1, 1] not in (
            triangulo_datos.get("contingencia_lodf") or []
        )
        or triangulo_datos.get("contingencia_conservacion_cierra")
        is not True
        or triangulo_datos.get("contingencia_arista_critica") != [0, 2]
        or triangulo_datos.get("contingencia_lodf_cierra") is not True
        or triangulo_datos.get("metrica_biarmonica_suma_total") != [2, 3]
        or triangulo_datos.get("amortiguamiento_kirchhoff") != [[2, 1]]
        or triangulo_datos.get("amortiguamiento_amortiguamientos") != [[3, 1]]
        or triangulo_datos.get("amortiguamiento_isotropias") != [True]
    ):
        print("AUTOTEST | fallo | el anillo 31 no es exacto en K3")
        return 1
    if desde_dict_red(a_dict_red(triangulo_red)).digest() != (
        triangulo_red.digest()
    ):
        print("AUTOTEST | fallo | la red triangular del anillo 31 no revalida")
        return 1
    return 0


def _auto_test_anillo32(directorio: str) -> int:
    """Ejercita las contingencias dobles, Devriendt y los momentos (32).

    Sobre `K4` ninguno de los quince pares desconecta, `Delta_2` vale `3/16` o
    `1/4` y el par critico `(1, 2)` sobrecuesta `38/3`; la curvatura de
    resistencia vale `(2/3) 1` con `K_tot = 8/3`; `T_3 = 3/64` y `rho = 1`.
    Sobre `K3` los tres pares desconectan, la curvatura vale `(3/4) 1` y
    `T_3 = 2/27`. La cascada rechaza una bandera sin su dependencia y las dos
    redes revalidan por la puerta de atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    triangulo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p2, p3),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    determinantes = {
        Fraction(entrada[0], entrada[1])
        for entrada in (datos.get("contingencia_doble_determinantes") or [])
    }
    if (
        len(datos.get("contingencia_doble_pares") or []) != 15
        or determinantes != {Fraction(3, 16), Fraction(1, 4)}
        or any(datos.get("contingencia_doble_desconectan") or [True])
        or datos.get("contingencia_doble_energia_base") != [5, 1]
        or datos.get("contingencia_doble_par_critico") != [1, 2]
        or datos.get("contingencia_doble_sobrecosto_critico") != [38, 3]
        or datos.get("contingencia_doble_criterio_cierra") is not True
        or datos.get("contingencia_doble_sobrecosto_cierra") is not True
        or datos.get("contingencia_doble_cierra") is not True
        or datos.get("curvatura_resistencia_valores")
        != [[[2, 3], [2, 3], [2, 3], [2, 3]]]
        or datos.get("curvatura_resistencia_totales") != [[8, 3]]
        or datos.get("curvatura_resistencia_identidades") != [True]
        or datos.get("curvatura_resistencia_cierra") is not True
        or datos.get("momentos_espectrales_trazas_1") != [[3, 4]]
        or datos.get("momentos_espectrales_trazas_2") != [[3, 16]]
        or datos.get("momentos_espectrales_trazas_3") != [[3, 64]]
        or datos.get("momentos_espectrales_dispersiones") != [[1, 1]]
        or datos.get("momentos_espectrales_isotropias") != [True]
        or datos.get("momentos_espectrales_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 32 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 32 no revalida")
        return 1
    triangulo_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3),
        acopladas=triangulo,
        descomposicion_mobius=True,
        **base,
    )
    triangulo_datos = a_dict_red(triangulo_red)["descomposiciones_mobius"][0]
    if (
        len(triangulo_datos.get("contingencia_doble_pares") or []) != 3
        or triangulo_datos.get("contingencia_doble_determinantes")
        != [[0, 1]] * 3
        or triangulo_datos.get("contingencia_doble_desconectan")
        != [True, True, True]
        or triangulo_datos.get("contingencia_doble_sobrecostos")
        != [None, None, None]
        or triangulo_datos.get("contingencia_doble_par_critico") != [-1, -1]
        or triangulo_datos.get("contingencia_doble_cierra") is not True
        or triangulo_datos.get("curvatura_resistencia_valores")
        != [[[3, 4], [3, 4], [3, 4]]]
        or triangulo_datos.get("curvatura_resistencia_totales") != [[9, 4]]
        or triangulo_datos.get("momentos_espectrales_trazas_1") != [[2, 3]]
        or triangulo_datos.get("momentos_espectrales_trazas_3") != [[2, 27]]
        or triangulo_datos.get("momentos_espectrales_dispersiones") != [[1, 1]]
    ):
        print("AUTOTEST | fallo | el anillo 32 no es exacto en K3")
        return 1
    if desde_dict_red(a_dict_red(triangulo_red)).digest() != (
        triangulo_red.digest()
    ):
        print("AUTOTEST | fallo | la red triangular del anillo 32 no revalida")
        return 1
    rota = dict(base)
    rota["contingencia_doble_woodbury"] = False
    try:
        _red_de_prueba(
            6,
            empaques,
            capacidades,
            perturbaciones=(p1, p2, p3, p4),
            acopladas=completo,
            descomposicion_mobius=True,
            **rota,
        )
    except ContratoViolado:
        pass
    else:
        print("AUTOTEST | fallo | la cascada del anillo 32 no refuta")
        return 1
    return 0


def _auto_test_anillo33(directorio: str) -> int:
    """Ejercita Foster, Kemeny y la sensibilidad de Kirchhoff (33).

    Sobre `K4` la traza de Foster vale `3` y ningun defecto de corte se anula;
    la constante de Kemeny vale `9/4` y `K_f = 3`; no hay arista que anadir.
    Sobre `K3` la traza vale `2`, `K = 4/3` y `K_f = 2`. Sobre la estrella
    `K_{1,3}` (centro el modulo `2`, hojas `0, 1, 3`) el centro anula los tres
    defectos de corte de sus hojas y `K = 5/2`, `K_f = 9`; anadir la arista
    `(0, 1)` produce la pata con `K_f = 19/3` (`Delta K_f = -8/3`) y
    `K = 61/24` (`Delta K = 1/24`): el detector de Braess la senala. La
    cascada rechaza una bandera sin su dependencia y las tres redes revalidan
    por la puerta de atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    triangulo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p2, p3),
    )
    estrella = (
        PerturbacionBidireccional(p3, p1),
        PerturbacionBidireccional(p3, p2),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("foster_traza") != [3, 1]
        or datos.get("foster_objetivo") != [3, 1]
        or datos.get("foster_componentes") != [[3, 1]]
        or datos.get("foster_separa_cierra") is not True
        or datos.get("foster_cierra") is not True
        or datos.get("metrica_resistencia_cierra") is not True
        or datos.get("kemeny_kirchhoff") != [3, 1]
        or datos.get("kemeny_valores") != [[9, 4]]
        or datos.get("kemeny_recurrencia_cierra") is not True
        or datos.get("kemeny_conmutacion_cierra") is not True
        or datos.get("kemeny_cierra") is not True
        or datos.get("tiempos_impacto_cierra") is not True
        or datos.get("kirchhoff_anadidos") != []
        or datos.get("braess_pares") != []
        or datos.get("braess_testigo") != [-1, -1]
        or datos.get("sensibilidad_kirchhoff_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 33 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 33 no revalida")
        return 1
    triangulo_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3),
        acopladas=triangulo,
        descomposicion_mobius=True,
        **base,
    )
    triangulo_datos = a_dict_red(triangulo_red)["descomposiciones_mobius"][0]
    if (
        triangulo_datos.get("foster_traza") != [2, 1]
        or triangulo_datos.get("foster_objetivo") != [2, 1]
        or triangulo_datos.get("kemeny_kirchhoff") != [2, 1]
        or triangulo_datos.get("kemeny_valores") != [[4, 3]]
        or triangulo_datos.get("metrica_resistencia_cierra") is not True
        or triangulo_datos.get("tiempos_impacto_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 33 no es exacto en K3")
        return 1
    if desde_dict_red(a_dict_red(triangulo_red)).digest() != (
        triangulo_red.digest()
    ):
        print("AUTOTEST | fallo | la red triangular del anillo 33 no revalida")
        return 1
    estrella_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=estrella,
        descomposicion_mobius=True,
        **base,
    )
    estrella_datos = a_dict_red(estrella_red)["descomposiciones_mobius"][0]
    if (
        estrella_datos.get("foster_traza") != [3, 1]
        or estrella_datos.get("kemeny_kirchhoff") != [9, 1]
        or estrella_datos.get("kemeny_valores") != [[5, 2]]
        or estrella_datos.get("kirchhoff_retiros") != []
        or estrella_datos.get("braess_testigo") != [0, 1]
        or estrella_datos.get("braess_kf_antes") != [9, 1]
        or estrella_datos.get("braess_kf_despues") != [19, 3]
        or estrella_datos.get("braess_kemeny_antes") != [5, 2]
        or estrella_datos.get("braess_kemeny_despues") != [61, 24]
        or estrella_datos.get("braess_delta_kf") != [-8, 3]
        or estrella_datos.get("braess_delta_kemeny") != [1, 24]
        or estrella_datos.get("braess_cierra") is not True
        or estrella_datos.get("sensibilidad_kirchhoff_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 33 no detecta Braess en K13")
        return 1
    if desde_dict_red(a_dict_red(estrella_red)).digest() != (
        estrella_red.digest()
    ):
        print("AUTOTEST | fallo | la red estrella del anillo 33 no revalida")
        return 1
    for rota_clave in (
        "metrica_resistencia_foster",
        "tiempos_impacto_kemeny",
    ):
        rota = dict(base)
        rota[rota_clave] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print("AUTOTEST | fallo | la cascada del anillo 33 no refuta")
            return 1
    return 0


def _auto_test_anillo34(directorio: str) -> int:
    """Ejercita la energia por arista, la impedancia y el corte (34).

    Sobre `K4` la atribucion reparte `1/6` por arista, la traza de Foster vale
    `3/4` y `K_f = 3`; la impedancia multiterminal devuelve `1/2` para dos
    hojas y `1/4` para los cortes bipartitos, y la constante de Cheeger vale
    `2` con todas las fronteras equipotenciales. Sobre la estrella `K_{1,3}`
    el reparto es `1/3`, `K_f = 9`, `T_1 = 9/4` y el Cheeger vale `1`. La
    cascada rechaza una bandera sin su dependencia y las dos redes revalidan
    por la puerta de atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    estrella = (
        PerturbacionBidireccional(p3, p1),
        PerturbacionBidireccional(p3, p2),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("atribucion_componentes") != [[0, 1, 2, 3]]
        or datos.get("atribucion_kirchhoff") != [[3, 1]]
        or datos.get("atribucion_trazas") != [[3, 4]]
        or datos.get("atribucion_sumas") != [[1, 1]]
        or datos.get("atribucion_atribuciones")
        != [[1, 6]] * 6
        or datos.get("atribucion_corriente_cierra") is not True
        or datos.get("atribucion_energia_cierra") is not True
        or datos.get("atribucion_cierra") is not True
        or datos.get("impedancia_resistencias") is None
        or [1, 2] not in datos.get("impedancia_resistencias", [])
        or [1, 4] not in datos.get("impedancia_resistencias", [])
        or datos.get("impedancia_directos") != [[1, 2]] * 6
        or datos.get("impedancia_singleton_cierra") is not True
        or datos.get("impedancia_conductancia_cierra") is not True
        or datos.get("impedancia_rayleigh_cierra") is not True
        or datos.get("impedancia_cierra") is not True
        or datos.get("cheeger_valores") != [[2, 1]]
        or datos.get("cheeger_fronteras") != [3, 3, 3, 3, 4, 4, 4, 4, 4, 4]
        or datos.get("cheeger_resistencias")
        != [[1, 3], [1, 3], [1, 3], [1, 3]] + [[1, 4]] * 6
        or datos.get("cheeger_sandwich_cierra") is not True
        or datos.get("cheeger_equipotencia_cierra") is not True
        or datos.get("cheeger_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 34 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 34 no revalida")
        return 1
    estrella_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=estrella,
        descomposicion_mobius=True,
        **base,
    )
    estrella_datos = a_dict_red(estrella_red)["descomposiciones_mobius"][0]
    if (
        estrella_datos.get("atribucion_atribuciones") != [[1, 3]] * 3
        or estrella_datos.get("atribucion_kirchhoff") != [[9, 1]]
        or estrella_datos.get("atribucion_trazas") != [[9, 4]]
        or estrella_datos.get("cheeger_valores") != [[1, 1]]
        or estrella_datos.get("cheeger_fronteras")
        != [1, 1, 3, 1, 2, 2, 2, 2, 2, 2]
        or estrella_datos.get("cheeger_cierra") is not True
        or estrella_datos.get("impedancia_directos")
        != [[2, 1], [1, 1], [2, 1], [1, 1], [2, 1], [1, 1]]
    ):
        print("AUTOTEST | fallo | el anillo 34 no es exacto en K13")
        return 1
    if desde_dict_red(a_dict_red(estrella_red)).digest() != (
        estrella_red.digest()
    ):
        print("AUTOTEST | fallo | la red estrella del anillo 34 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("atribucion_energia_kirchhoff", "sensibilidad_kirchhoff_braess"),
        ("impedancia_multiterminal", "atribucion_energia_kirchhoff"),
        ("cheeger_resistivo_corte", "impedancia_multiterminal"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 34 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo35(directorio: str) -> int:
    """Ejercita la participacion biarmonica, Foster y las platonicas (35).

    Sobre `K4` la participacion reparte `1/6` por arista, el numero efectivo
    vale `6`, la concentracion `1` y las dos divergencias contra Foster se
    anulan; el tetraedro publica `h = 2`, `lambda_2 = 4` y el sandwich cerrado.
    Sobre la estrella `K_{1,3}` la participacion es `1/3`, el numero efectivo
    `3` y la dualidad planar publica `f = 1` con `beta_1^* = 3`. La cascada
    rechaza una bandera sin su dependencia y las dos redes revalidan por la
    puerta de atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    estrella = (
        PerturbacionBidireccional(p3, p1),
        PerturbacionBidireccional(p3, p2),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("participacion_valores") != [[1, 6]] * 6
        or datos.get("participacion_numeros_efectivos") != [[6, 1]]
        or datos.get("participacion_concentraciones") != [[1, 1]]
        or datos.get("participacion_variaciones") != [[0, 1]]
        or datos.get("participacion_chi_cuadrados") != [[0, 1]]
        or datos.get("participacion_cierra") is not True
        or datos.get("participacion_foster_cierra") is not True
        or datos.get("participacion_variacion_cierra") is not True
        or datos.get("divergencia_uniformes") != [[1, 6]] * 6
        or datos.get("divergencia_variaciones") != [[0, 1]]
        or datos.get("divergencia_chi_cuadrados") != [[0, 1]]
        or datos.get("divergencia_desviaciones") != [[0, 1]]
        or datos.get("divergencia_isotropias") != [True]
        or datos.get("divergencia_foster_cierra") is not True
        or datos.get("divergencia_cierra") is not True
        or datos.get("divergencia_isotropia_cierra") is not True
        or datos.get("dualidad_vertices") != [4]
        or datos.get("dualidad_aristas") != [6]
        or datos.get("dualidad_betti") != [3]
        or datos.get("dualidad_caras") != [4]
        or datos.get("dualidad_vertices_duales") != [4]
        or datos.get("dualidad_betti_dual") != [3]
        or datos.get("dualidad_grados_maximos") != [3]
        or datos.get("dualidad_cheegers") != [[2, 1]]
        or datos.get("dualidad_inferiores") != [[2, 3]]
        or datos.get("dualidad_superiores") != [[4, 1]]
        or datos.get("dualidad_testigos") != [[4, 1]]
        or datos.get("dualidad_psd") != [True]
        or datos.get("dualidad_sandwich") != [True]
        or datos.get("dualidad_euler_cierra") is not True
        or datos.get("dualidad_reducido_cierra") is not True
        or datos.get("dualidad_psd_cierra") is not True
        or datos.get("dualidad_sandwich_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 35 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 35 no revalida")
        return 1
    estrella_red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=estrella,
        descomposicion_mobius=True,
        **base,
    )
    estrella_datos = a_dict_red(estrella_red)["descomposiciones_mobius"][0]
    if (
        estrella_datos.get("participacion_valores") != [[1, 3]] * 3
        or estrella_datos.get("participacion_numeros_efectivos") != [[3, 1]]
        or estrella_datos.get("participacion_concentraciones") != [[1, 1]]
        or estrella_datos.get("divergencia_isotropias") != [True]
        or estrella_datos.get("dualidad_vertices") != [4]
        or estrella_datos.get("dualidad_betti") != [0]
        or estrella_datos.get("dualidad_caras") != [1]
        or estrella_datos.get("dualidad_vertices_duales") != [1]
        or estrella_datos.get("dualidad_betti_dual") != [3]
        or estrella_datos.get("dualidad_cheegers") != [[1, 1]]
        or estrella_datos.get("dualidad_sandwich_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 35 no es exacto en K13")
        return 1
    if desde_dict_red(a_dict_red(estrella_red)).digest() != (
        estrella_red.digest()
    ):
        print("AUTOTEST | fallo | la red estrella del anillo 35 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("participacion_biarmonica", "cheeger_resistivo_corte"),
        ("divergencia_foster_kirchhoff", "participacion_biarmonica"),
        ("dualidad_platonicas", "divergencia_foster_kirchhoff"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 35 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo36(directorio: str) -> int:
    """Ejercita Kirchhoff, Vieta y la dualidad resistiva (36).

    Sobre el mismo `K4` sintetico el anillo 36 publica `tau = 16`, `tau_e = 8`
    por arista y `sum tau_e = 3 tau = 48`; el polinomio reducido tiene
    `|P~_L(0)| = 4 tau = 64`, traza inversa `3/4`, Kemeny `3` y segundo
    momento `3/16`; la dualidad resistiva reconoce el tetraedro con `R = 1/2`
    y la ley autodual `tau_e + tau_e = tau`. La cascada rechaza una bandera
    sin su dependencia y la red revalida por la puerta de atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
        arboles_generadores_kirchhoff=True,
        invariantes_vieta_espectrales=True,
        dualidad_resistiva_planar=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("arboles_vertices") != [4]
        or datos.get("arboles_aristas") != [6]
        or datos.get("arboles_totales") != [16]
        or datos.get("arboles_decomposiciones") != [8] * 6
        or datos.get("arboles_resistencias") != [[1, 2]] * 6
        or datos.get("arboles_sumas") != [48]
        or datos.get("arboles_esperadas") != [48]
        or datos.get("arboles_puentes") != [False] * 6
        or datos.get("arboles_cierra") is not True
        or datos.get("arboles_decomposicion_cierra") is not True
        or datos.get("arboles_ley_cierra") is not True
        or datos.get("arboles_puente_cierra") is not True
        or datos.get("vieta_vertices") != [4]
        or datos.get("vieta_totales") != [16]
        or datos.get("vieta_productos") != [64]
        or datos.get("vieta_productos_esperados") != [64]
        or datos.get("vieta_trazas_inversas") != [[3, 4]]
        or datos.get("vieta_kemenys") != [[3, 1]]
        or datos.get("vieta_kemenys_directos") != [[3, 1]]
        or datos.get("vieta_segundos_momentos") != [[3, 16]]
        or datos.get("vieta_segundos_directos") != [[3, 16]]
        or datos.get("vieta_producto_cierra") is not True
        or datos.get("vieta_traza_cierra") is not True
        or datos.get("vieta_kemeny_cierra") is not True
        or datos.get("vieta_momento_cierra") is not True
        or datos.get("dualidad_resistiva_clases") != ["tetraedro"]
        or datos.get("dualidad_resistiva_totales") != [16]
        or datos.get("dualidad_resistiva_resistencias") != [[1, 2]] * 6
        or datos.get("dualidad_resistiva_decomposiciones") != [8] * 6
        or datos.get("dualidad_resistiva_uniformes") != [True]
        or datos.get("dualidad_resistiva_pares") != [[0, 0]]
        or datos.get("dualidad_resistiva_uniformidad_cierra") is not True
        or datos.get("dualidad_resistiva_decomposicion_cierra") is not True
        or datos.get("dualidad_resistiva_tau_dual_cierra") is not True
        or datos.get("dualidad_resistiva_resistencia_dual_cierra") is not True
        or datos.get("dualidad_resistiva_arista_dual_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 36 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 36 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("arboles_generadores_kirchhoff", "dualidad_platonicas"),
        ("invariantes_vieta_espectrales", "arboles_generadores_kirchhoff"),
        ("dualidad_resistiva_planar", "invariantes_vieta_espectrales"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 36 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo37(directorio: str) -> int:
    """Ejercita la transferencia, Newton-Girard y el Euler resistivo (37).

    Sobre el mismo `K4` sintetico el anillo 37 publica `Z = B^T L^+ B` con
    diagonal `1/2`, idempotencia y traza `3 = n - 1` (los tres ciclos
    fundamentales); las potencias `p1..p4 = (12, 48, 192, 768)` salen de
    Newton-Girard y coinciden con las trazas directas, con la cota de
    isotropia `9 = 9` empatada porque `K4` es completo; el Euler resistivo
    reconoce el tetraedro autodual con `sumas = 6` y `V - E + F = 2`. La
    cascada rechaza una bandera sin su dependencia y la red revalida por la
    puerta de atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
        arboles_generadores_kirchhoff=True,
        invariantes_vieta_espectrales=True,
        dualidad_resistiva_planar=True,
        impedancia_transferencia_kirchhoff=True,
        momentos_newton_girard=True,
        euler_resistivo_platonicos=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    matriz = datos.get("impedancia_transferencia_matriz")
    diagonal = (
        [matriz[paso * 7] for paso in range(6)]
        if isinstance(matriz, list) and len(matriz) == 36
        else None
    )
    if (
        datos.get("impedancia_transferencia_vertices") != [4]
        or datos.get("impedancia_transferencia_aristas") != [6]
        or datos.get("impedancia_transferencia_totales") != [16]
        or datos.get("impedancia_transferencia_deleciones") != [8] * 6
        or datos.get("impedancia_transferencia_contracciones") != [8] * 6
        or diagonal != [[1, 2]] * 6
        or datos.get("impedancia_transferencia_trazas_corte") != [3]
        or datos.get("impedancia_transferencia_ciclos_fundamentales") != [3]
        or datos.get("impedancia_transferencia_residuos_ciclo") != [0]
        or datos.get("impedancia_transferencia_ortogonalidades") != [True]
        or datos.get("impedancia_transferencia_contraccion_cierra") is not True
        or datos.get("impedancia_transferencia_diagonal_cierra") is not True
        or datos.get("impedancia_transferencia_idempotencia_cierra") is not True
        or datos.get("impedancia_transferencia_traza_cierra") is not True
        or datos.get("impedancia_transferencia_ortogonalidad_cierra") is not True
        or datos.get("newton_girard_vertices") != [4]
        or datos.get("newton_girard_reducidos") != [[-64, 48, -12, 1]]
        or datos.get("newton_girard_potencias") != [[12, 48, 192, 768]]
        or datos.get("newton_girard_potencias_directas") != [[12, 48, 192, 768]]
        or datos.get("newton_girard_trazas_inversas") != [[3, 4]]
        or datos.get("newton_girard_productos_isotropia") != [[9, 1]]
        or datos.get("newton_girard_cotas") != [9]
        or datos.get("newton_girard_isotropias") != [True]
        or datos.get("newton_girard_igualdades") != [True]
        or datos.get("newton_girard_completos") != [True]
        or datos.get("newton_girard_newton_cierra") is not True
        or datos.get("newton_girard_isotropia_cierra") is not True
        or datos.get("newton_girard_igualdad_cierra") is not True
        or datos.get("euler_resistivo_clases") != ["tetraedro"]
        or datos.get("euler_resistivo_pares") != [[0, 0]]
        or datos.get("euler_resistivo_vertices") != [4]
        or datos.get("euler_resistivo_aristas") != [6]
        or datos.get("euler_resistivo_caras") != [4]
        or datos.get("euler_resistivo_lados") != [6]
        or datos.get("euler_resistivo_euler") != [2]
        or datos.get("euler_resistivo_sumas_resistencia") != [[6, 1]]
        or datos.get("euler_resistivo_trazas_inversas") != [[3, 4]]
        or datos.get("euler_resistivo_kemenys") != [[3, 1]]
        or datos.get("euler_resistivo_euler_cierra") is not True
        or datos.get("euler_resistivo_resistencia_dual_cierra") is not True
        or datos.get("euler_resistivo_platonicas_cierra") is not True
        or datos.get("euler_resistivo_kemeny_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 37 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 37 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("impedancia_transferencia_kirchhoff", "dualidad_resistiva_planar"),
        ("momentos_newton_girard", "impedancia_transferencia_kirchhoff"),
        ("euler_resistivo_platonicos", "momentos_newton_girard"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 37 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo38(directorio: str) -> int:
    """Ejercita Tellegen, la cota de Kirchhoff y Wiener (38).

    Sobre el mismo `K4` sintetico el anillo 38 publica `P_cyc = I - P_cut`
    con diagonal `1/2`, idempotencia, anulacion y traza `3 = beta_1`; la
    cota de Kirchhoff da `lambda_2 <= (n-1)/T1 = 4` con igualdad porque el
    grafo es completo y `kappa_spec = 1`; el indice de Wiener da `W = 6` y
    `K_f = 3` con `K_f < W` estricto. La cascada rechaza una bandera sin su
    dependencia y la red revalida por la puerta de atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
        arboles_generadores_kirchhoff=True,
        invariantes_vieta_espectrales=True,
        dualidad_resistiva_planar=True,
        impedancia_transferencia_kirchhoff=True,
        momentos_newton_girard=True,
        euler_resistivo_platonicos=True,
        tellegen_ortogonal_ciclo_corte=True,
        cota_kirchhoff_conectividad=True,
        wiener_kirchhoff_platonicos=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("tellegen_vertices") != [4]
        or datos.get("tellegen_aristas") != [6]
        or datos.get("tellegen_trazas_ciclo") != [3]
        or datos.get("tellegen_diagonales") != [[1, 2]] * 6
        or datos.get("tellegen_totales") != [16]
        or datos.get("tellegen_deleciones") != [8] * 6
        or datos.get("tellegen_residuos") != [0]
        or datos.get("tellegen_ortogonalidades") != [True]
        or datos.get("tellegen_idempotencia_cierra") is not True
        or datos.get("tellegen_anulacion_cierra") is not True
        or datos.get("tellegen_traza_cierra") is not True
        or datos.get("tellegen_diagonal_cierra") is not True
        or datos.get("tellegen_tellegen_cierra") is not True
        or datos.get("cota_kirchhoff_vertices") != [4]
        or datos.get("cota_kirchhoff_aristas") != [6]
        or datos.get("cota_kirchhoff_trazas") != [12]
        or datos.get("cota_kirchhoff_trazas_inversas") != [[3, 4]]
        or datos.get("cota_kirchhoff_cotas") != [[4, 1]]
        or datos.get("cota_kirchhoff_raices_antes") != [0]
        or datos.get("cota_kirchhoff_estrictas") != [False]
        or datos.get("cota_kirchhoff_igualdades") != [True]
        or datos.get("cota_kirchhoff_completos") != [True]
        or datos.get("cota_kirchhoff_kappas") != [[1, 1]]
        or datos.get("cota_kirchhoff_cota_cierra") is not True
        or datos.get("cota_kirchhoff_dispersion_cierra") is not True
        or datos.get("cota_kirchhoff_igualdad_cierra") is not True
        or datos.get("wiener_vertices") != [4]
        or datos.get("wiener_aristas") != [6]
        or datos.get("wiener_diametros") != [1]
        or datos.get("wiener_distancias") != [6]
        or datos.get("wiener_kemenys") != [[3, 1]]
        or datos.get("wiener_holguras") != [[3, 1]]
        or datos.get("wiener_igualdades") != [False]
        or datos.get("wiener_arboles") != [False]
        or datos.get("wiener_pares_iguales") != [0]
        or datos.get("wiener_pares_unicos") != [0]
        or datos.get("wiener_cota_pares_cierra") is not True
        or datos.get("wiener_igualdad_pares_cierra") is not True
        or datos.get("wiener_cota_wiener_cierra") is not True
        or datos.get("wiener_holgura_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 38 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 38 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("tellegen_ortogonal_ciclo_corte", "euler_resistivo_platonicos"),
        ("cota_kirchhoff_conectividad", "tellegen_ortogonal_ciclo_corte"),
        ("wiener_kirchhoff_platonicos", "cota_kirchhoff_conectividad"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 38 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo39(directorio: str) -> int:
    """Ejercita Shapley, el sandwich de Sturm y el flujo de Thomson (39).

    Sobre el mismo `K4` sintetico el anillo 39a enumera los `2^6` subconjuntos
    de aristas y obtiene `phi_e = 1/2` en las seis, igual a `R_eff` porque el
    grafo es transitivo de aristas, con eficiencia `sum phi = 3 = sum R_eff`.
    El 39b cierra el sandwich `4/3 < lambda_2 <= 4` con la igualdad superior
    del grafo completo. El 39c empuja una unidad de corriente entre los pares
    deterministas y certifica `P_Kirch = R_eff = 1/2 <= d = 1`, con
    `eta_par = 1/2`. La cascada rechaza una bandera sin su dependencia y la
    red revalida por la puerta de atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
        arboles_generadores_kirchhoff=True,
        invariantes_vieta_espectrales=True,
        dualidad_resistiva_planar=True,
        impedancia_transferencia_kirchhoff=True,
        momentos_newton_girard=True,
        euler_resistivo_platonicos=True,
        tellegen_ortogonal_ciclo_corte=True,
        cota_kirchhoff_conectividad=True,
        wiener_kirchhoff_platonicos=True,
        shapley_resistivo_foster=True,
        sandwich_sturm_conectividad=True,
        flujo_thomson_platonicos=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("shapley_vertices") != [4]
        or datos.get("shapley_aristas") != [6]
        or datos.get("shapley_enumeradas") != [True]
        or datos.get("shapley_valores") != [[[1, 2]] * 6]
        or datos.get("shapley_resistencias") != [[[1, 2]] * 6]
        or datos.get("shapley_eficiencias") != [[3, 1]]
        or datos.get("shapley_fosters") != [[3, 1]]
        or datos.get("shapley_separaciones") != [False]
        or datos.get("shapley_igualdades") != [True]
        or datos.get("shapley_simetrias") != [True]
        or datos.get("shapley_eficiencia_cierra") is not True
        or datos.get("shapley_foster_cierra") is not True
        or datos.get("shapley_puente_cierra") is not True
        or datos.get("shapley_simetria_cierra") is not True
        or datos.get("sandwich_vertices") != [4]
        or datos.get("sandwich_aristas") != [6]
        or datos.get("sandwich_trazas_inversas") != [[3, 4]]
        or datos.get("sandwich_kfs") != [[3, 1]]
        or datos.get("sandwich_inferiores") != [[4, 3]]
        or datos.get("sandwich_superiores") != [[4, 1]]
        or datos.get("sandwich_raices_inferiores") != [0]
        or datos.get("sandwich_raices_entre") != [1]
        or datos.get("sandwich_estrictas") != [True]
        or datos.get("sandwich_igualdades") != [True]
        or datos.get("sandwich_completos") != [True]
        or datos.get("sandwich_degenerados") != [False]
        or datos.get("sandwich_sandwich_cierra") is not True
        or datos.get("sandwich_igualdad_cierra") is not True
        or datos.get("thomson_vertices") != [4]
        or datos.get("thomson_aristas") != [6]
        or datos.get("thomson_pares") != [[[0, 1], [0, 1]]]
        or datos.get("thomson_resistencias") != [[[1, 2], [1, 2]]]
        or datos.get("thomson_distancias") != [[1, 1]]
        or datos.get("thomson_disipaciones") != [[[1, 2], [1, 2]]]
        or datos.get("thomson_eficiencias") != [[[1, 2], [1, 2]]]
        or datos.get("thomson_kcl_cierra") is not True
        or datos.get("thomson_kvl_cierra") is not True
        or datos.get("thomson_disipacion_cierra") is not True
        or datos.get("thomson_cota_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 39 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 39 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("shapley_resistivo_foster", "wiener_kirchhoff_platonicos"),
        ("sandwich_sturm_conectividad", "shapley_resistivo_foster"),
        ("flujo_thomson_platonicos", "sandwich_sturm_conectividad"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 39 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo40(directorio: str) -> int:
    """Ejercita impacto, sandwich normalizado y Kemeny platonico (40).

    Sobre el mismo `K4` sintetico el anillo 40a resuelve los sistemas de
    primer paso y obtiene `H(u, v) = 3` en las doce parejas ordenadas, con
    conmutacion `H + H = 6 = 2 m R_eff` y constante de Kemeny `9/4`. El 40b
    cierra `4/9 < mu_2 = 4/3 <= 4/3` con conductancia `phi = 2/3` y la cota de
    Cheeger-Mohar. El 40c certifica que el perfil de impacto es constante por
    distancia y que `K = d T_1 = 9/4`. La cascada rechaza una bandera sin su
    dependencia y la red revalida por la puerta de atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
        arboles_generadores_kirchhoff=True,
        invariantes_vieta_espectrales=True,
        dualidad_resistiva_planar=True,
        impedancia_transferencia_kirchhoff=True,
        momentos_newton_girard=True,
        euler_resistivo_platonicos=True,
        tellegen_ortogonal_ciclo_corte=True,
        cota_kirchhoff_conectividad=True,
        wiener_kirchhoff_platonicos=True,
        shapley_resistivo_foster=True,
        sandwich_sturm_conectividad=True,
        flujo_thomson_platonicos=True,
        kemeny_hitting_commute=True,
        sturm_normalizado_cheeger=True,
        kemeny_hitting_platonicos=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("hitting_kemenys") != [[9, 4]]
        or datos.get("hitting_valores") != [[3, 1]] * 12
        or datos.get("hitting_conmutaciones") != [[6, 1]] * 12
        or datos.get("hitting_resistencias") != [[1, 2]] * 12
        or datos.get("hitting_faraday") != [[6, 1]] * 12
        or datos.get("hitting_dos_vias_cierra") is not True
        or datos.get("hitting_recurrencia_cierra") is not True
        or datos.get("hitting_conmutacion_cierra") is not True
        or datos.get("hitting_kemeny_cierra") is not True
        or datos.get("hitting_resistencia_simetrica") is not True
        or datos.get("normalizado_vertices") != [4]
        or datos.get("normalizado_aristas") != [6]
        or datos.get("normalizado_kemenys") != [[9, 4]]
        or datos.get("normalizado_inferiores") != [[4, 9]]
        or datos.get("normalizado_superiores") != [[4, 3]]
        or datos.get("normalizado_raices_inferiores") != [0]
        or datos.get("normalizado_raices_entre") != [1]
        or datos.get("normalizado_igualdades") != [True]
        or datos.get("normalizado_degenerados") != [False]
        or datos.get("normalizado_enumeradas") != [True]
        or datos.get("normalizado_conductancias") != [[2, 3]]
        or datos.get("normalizado_cheegers_inferiores") != [[2, 9]]
        or datos.get("normalizado_cheegers_superiores") != [[4, 3]]
        or datos.get("normalizado_raices_cheeger_inferiores") != [0]
        or datos.get("normalizado_raices_cheeger") != [1]
        or datos.get("normalizado_sandwich_cierra") is not True
        or datos.get("normalizado_cheeger_cierra") is not True
        or datos.get("normalizado_igualdad_cierra") is not True
        or datos.get("platonicos_vertices") != [4]
        or datos.get("platonicos_aristas") != [6]
        or datos.get("platonicos_kemenys") != [[9, 4]]
        or datos.get("platonicos_trazas_inversas") != [[3, 4]]
        or datos.get("platonicos_regulares") != [True]
        or datos.get("platonicos_espectrales") != [[9, 4]]
        or datos.get("platonicos_distancias") != [[1]]
        or datos.get("platonicos_perfiles") != [[[3, 1]]]
        or datos.get("platonicos_minimos") != [[3, 1]]
        or datos.get("platonicos_maximos") != [[3, 1]]
        or datos.get("platonicos_medias") != [[3, 1]]
        or datos.get("platonicos_uniformidades") != [True]
        or datos.get("platonicos_simetrias") != [True]
        or datos.get("platonicos_conmutacion_cierra") is not True
        or datos.get("platonicos_espectral_cierra") is not True
        or datos.get("platonicos_kemeny_cierra") is not True
        or datos.get("platonicos_simetria_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 40 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 40 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("kemeny_hitting_commute", "flujo_thomson_platonicos"),
        ("sturm_normalizado_cheeger", "kemeny_hitting_commute"),
        ("kemeny_hitting_platonicos", "sturm_normalizado_cheeger"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 40 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo41(directorio: str) -> int:
    """Ejercita Rayleigh, Tetali y distancia regular (41).

    Sobre el mismo `K4` sintetico el anillo 41a publica `tau = 16`,
    `p_e = 1/2` en las seis aristas y `P_cut` con diagonal `1/2`, `1/4` en
    las parejas que comparten vertice y `0` en las disjuntas; la ley de
    Foster cierra en `3 = n - 1`. El 41b anula la asimetria de Tetali,
    certifica `1/2 sum ||L^+ (e_u - e_v)||^2 = 3/4 = n tr(L^{+2})` y verifica
    el sandwich `3/16 <= 3/16 < 9/16` con igualdad inferior. El 41c devuelve
    `{3; 3}` con `Delta_0 = 1/2` y verificacion vacua por `d = 1`. La cascada
    rechaza una bandera sin su dependencia y la red revalida por la puerta de
    atras.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
        arboles_generadores_kirchhoff=True,
        invariantes_vieta_espectrales=True,
        dualidad_resistiva_planar=True,
        impedancia_transferencia_kirchhoff=True,
        momentos_newton_girard=True,
        euler_resistivo_platonicos=True,
        tellegen_ortogonal_ciclo_corte=True,
        cota_kirchhoff_conectividad=True,
        wiener_kirchhoff_platonicos=True,
        shapley_resistivo_foster=True,
        sandwich_sturm_conectividad=True,
        flujo_thomson_platonicos=True,
        kemeny_hitting_commute=True,
        sturm_normalizado_cheeger=True,
        kemeny_hitting_platonicos=True,
        rayleigh_arboles_generadores=True,
        tetali_biarmonico=True,
        distancia_regular_platonicos=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("rayleigh_vertices") != [4]
        or datos.get("rayleigh_aristas") != [6]
        or datos.get("rayleigh_arboles") != [16]
        or datos.get("rayleigh_contribuciones") != [[8, 8, 8, 8, 8, 8]]
        or datos.get("rayleigh_resistencias")
        != [[[1, 2], [1, 2], [1, 2], [1, 2], [1, 2], [1, 2]]]
        or datos.get("rayleigh_trazas") != [[3, 1]]
        or datos.get("rayleigh_cortes")
        != [
            [
                [[1, 2], [1, 4], [1, 4], [-1, 4], [-1, 4], [0, 1]],
                [[1, 4], [1, 2], [1, 4], [1, 4], [0, 1], [-1, 4]],
                [[1, 4], [1, 4], [1, 2], [0, 1], [1, 4], [1, 4]],
                [[-1, 4], [1, 4], [0, 1], [1, 2], [1, 4], [-1, 4]],
                [[-1, 4], [0, 1], [1, 4], [1, 4], [1, 2], [1, 4]],
                [[0, 1], [-1, 4], [1, 4], [-1, 4], [1, 4], [1, 2]],
            ]
        ]
        or datos.get("rayleigh_determinantes")
        != [
            [
                [3, 16],
                [3, 16],
                [3, 16],
                [3, 16],
                [1, 4],
                [3, 16],
                [3, 16],
                [1, 4],
                [3, 16],
                [1, 4],
                [3, 16],
                [3, 16],
                [3, 16],
                [3, 16],
                [3, 16],
            ]
        ]
        or datos.get("rayleigh_foster_cierra") is not True
        or datos.get("rayleigh_corte_cierra") is not True
        or datos.get("rayleigh_menor_cierra") is not True
        or datos.get("rayleigh_arbol_cierra") is not True
        or datos.get("tetali_vertices") != [4]
        or datos.get("tetali_aristas") != [6]
        or datos.get("tetali_asimetrias") != [[[0, 1]] * 12]
        or datos.get("tetali_identidades") != [[[0, 1]] * 12]
        or datos.get("tetali_trazas") != [[3, 4]]
        or datos.get("tetali_trazas_cuadradas") != [[3, 16]]
        or datos.get("tetali_mitades") != [[3, 4]]
        or datos.get("tetali_inferiores") != [[3, 16]]
        or datos.get("tetali_superiores") != [[9, 16]]
        or datos.get("tetali_degenerados") != [False]
        or datos.get("tetali_igualdades") != [True]
        or datos.get("tetali_regulares") != [True]
        or datos.get("tetali_simetricas") != [True]
        or datos.get("tetali_diagonales_constantes") != [True]
        or datos.get("tetali_tetali_cierra") is not True
        or datos.get("tetali_biarmonico_cierra") is not True
        or datos.get("tetali_sandwich_cierra") is not True
        or datos.get("tetali_estricto_cierra") is not True
        or datos.get("tetali_igualdad_cierra") is not True
        or datos.get("tetali_simetria_cierra") is not True
        or datos.get("distancia_vertices") != [4]
        or datos.get("distancia_aristas") != [6]
        or datos.get("distancia_diametros") != [1]
        or datos.get("distancia_capas") != [[1, 3]]
        or datos.get("distancia_intersecciones_b") != [[3, 0]]
        or datos.get("distancia_intersecciones_c") != [[0, 1]]
        or datos.get("distancia_adyacencias_a") != [[0, 2]]
        or datos.get("distancia_resistencias_capa") != [[[0, 1], [1, 2]]]
        or datos.get("distancia_impactos_capa") != [[[0, 1], [3, 1]]]
        or datos.get("distancia_deltas") != [[[1, 2]]]
        or datos.get("distancia_recurrencias") != [[]]
        or datos.get("distancia_objetivos") != [[]]
        or datos.get("distancia_regulares") != [True]
        or datos.get("distancia_uniformidades_resistencia")
        != [[True, True]]
        or datos.get("distancia_uniformidades_impacto") != [[True, True]]
        or datos.get("distancia_regular_cierra") is not True
        or datos.get("distancia_recurrencia_cierra") is not True
        or datos.get("distancia_radial_cierra") is not True
        or datos.get("distancia_estructura_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 41 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 41 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("rayleigh_arboles_generadores", "kemeny_hitting_platonicos"),
        ("tetali_biarmonico", "rayleigh_arboles_generadores"),
        ("distancia_regular_platonicos", "tetali_biarmonico"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 41 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo42(directorio: str) -> int:
    """Ejercita Kirchhoff, Dirichlet y el perfil forestal (42).

    Sobre el mismo `K4` sintetico el anillo 42a publica `tau = 16`, los
    cuatro cofactores principales en `16`, los seis menores de orden dos en
    `48 = c_2`, la traza `3/4` y `sum R_eff = 3 = n tr(L^+)`. El 42b
    comprueba que la extension armonica existe, que `E(g) R_eff = 1` y que
    desplazar un vertice interior solo suma energia; la capa radial publica
    `6` pares con energia total `12` y resistencia total `3`. El 42c
    clasifica la red como tetraedro y cierra la autodualidad `2 sum R = m`.
    La cascada rechaza una bandera sin su dependencia.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
        arboles_generadores_kirchhoff=True,
        invariantes_vieta_espectrales=True,
        dualidad_resistiva_planar=True,
        impedancia_transferencia_kirchhoff=True,
        momentos_newton_girard=True,
        euler_resistivo_platonicos=True,
        tellegen_ortogonal_ciclo_corte=True,
        cota_kirchhoff_conectividad=True,
        wiener_kirchhoff_platonicos=True,
        shapley_resistivo_foster=True,
        sandwich_sturm_conectividad=True,
        flujo_thomson_platonicos=True,
        kemeny_hitting_commute=True,
        sturm_normalizado_cheeger=True,
        kemeny_hitting_platonicos=True,
        rayleigh_arboles_generadores=True,
        tetali_biarmonico=True,
        distancia_regular_platonicos=True,
        kirchhoff_menor_forests=True,
        energia_dirichlet_armonicas=True,
        arboles_generadores_platonicos=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("menor_vertices") != [4]
        or datos.get("menor_aristas") != [6]
        or datos.get("menor_arboles") != [16]
        or datos.get("menor_cofactores") != [64]
        or datos.get("menor_dos_forestales") != [48]
        or datos.get("menor_trazas") != [[3, 4]]
        or datos.get("menor_resistencias") != [[3, 1]]
        or datos.get("menor_caracteristicas") != [48]
        or datos.get("menor_cofactor_cierra") is not True
        or datos.get("menor_traza_cierra") is not True
        or datos.get("menor_dos_forestal_cierra") is not True
        or datos.get("menor_resistencia_cierra") is not True
        or datos.get("menor_caracteristica_cierra") is not True
        or datos.get("dirichlet_vertices") != [4]
        or datos.get("dirichlet_aristas") != [6]
        or datos.get("dirichlet_diametros") != [1]
        or datos.get("dirichlet_capas") != [[1, 3]]
        or datos.get("dirichlet_pares_capa") != [[0, 6]]
        or datos.get("dirichlet_energias_capa") != [[[0, 1], [12, 1]]]
        or datos.get("dirichlet_resistencias_capa") != [[[0, 1], [3, 1]]]
        or datos.get("dirichlet_uniformidades_energia") != [[True, True]]
        or datos.get("dirichlet_uniformidades_resistencia")
        != [[True, True]]
        or datos.get("dirichlet_armonicas") != [True]
        or datos.get("dirichlet_extensiones") != [True]
        or datos.get("dirichlet_dirichlet") != [True]
        or datos.get("dirichlet_conductancias") != [True]
        or datos.get("dirichlet_variacionales") != [True]
        or datos.get("dirichlet_armonica_cierra") is not True
        or datos.get("dirichlet_extension_cierra") is not True
        or datos.get("dirichlet_dirichlet_cierra") is not True
        or datos.get("dirichlet_conductancia_cierra") is not True
        or datos.get("dirichlet_variacional_cierra") is not True
        or datos.get("forestal_clases") != ["tetraedro"]
        or datos.get("forestal_vertices") != [4]
        or datos.get("forestal_aristas") != [6]
        or datos.get("forestal_arboles") != [16]
        or datos.get("forestal_diametros") != [1]
        or datos.get("forestal_capas") != [[1, 3]]
        or datos.get("forestal_pares_capa") != [[0, 6]]
        or datos.get("forestal_forestales_capa") != [[0, 48]]
        or datos.get("forestal_resistencias_capa") != [[[0, 1], [3, 1]]]
        or datos.get("forestal_borde_forestal") != [48]
        or datos.get("forestal_borde_resistencia") != [[3, 1]]
        or datos.get("forestal_dos_forestales") != [48]
        or datos.get("forestal_uniformidades_forestal") != [[True, True]]
        or datos.get("forestal_uniformidades_resistencia")
        != [[True, True]]
        or datos.get("forestal_pares") != [[6, 1]]
        or datos.get("forestal_forestal_cierra") is not True
        or datos.get("forestal_dos_forestal_cierra") is not True
        or datos.get("forestal_uniformidad_cierra") is not True
        or datos.get("forestal_tau_dual_cierra") is not True
        or datos.get("forestal_borde_dual_cierra") is not True
        or datos.get("forestal_arbol_dual_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 42 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 42 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("kirchhoff_menor_forests", "distancia_regular_platonicos"),
        ("energia_dirichlet_armonicas", "kirchhoff_menor_forests"),
        ("arboles_generadores_platonicos", "energia_dirichlet_armonicas"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 42 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo43(directorio: str) -> int:
    """Ejercita Kron-Schur, Foster ortogonal y antipodal (43).

    Sobre el mismo `K4` sintetico el anillo 43a reduce a dos terminales con
    `L_red = [[2, -2], [-2, 2]]`, `R_eff = 1/2`, `det L_II = 8` y
    `tau = 16`; la variante de tres terminales deja `tau_red = 16/3` y
    conserva `det L_II = 3`, de modo que `tau_red * det = 16` en ambas. El
    43b publica `beta_1 = 3`, `tr P_corte = 3`, las tres cuerdas y los
    tres ciclos fundamentales anulados por el corte. El 43c clasifica la
    red como tetraedro, factoriza `t (t - 4)^3`, deriva `64 = 4 tau`, suma
    Foster radial `3/2 = 2 tr L+` y resistencia antipodal `1/2`. La cascada
    rechaza una bandera sin su dependencia.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
        arboles_generadores_kirchhoff=True,
        invariantes_vieta_espectrales=True,
        dualidad_resistiva_planar=True,
        impedancia_transferencia_kirchhoff=True,
        momentos_newton_girard=True,
        euler_resistivo_platonicos=True,
        tellegen_ortogonal_ciclo_corte=True,
        cota_kirchhoff_conectividad=True,
        wiener_kirchhoff_platonicos=True,
        shapley_resistivo_foster=True,
        sandwich_sturm_conectividad=True,
        flujo_thomson_platonicos=True,
        kemeny_hitting_commute=True,
        sturm_normalizado_cheeger=True,
        kemeny_hitting_platonicos=True,
        rayleigh_arboles_generadores=True,
        tetali_biarmonico=True,
        distancia_regular_platonicos=True,
        kirchhoff_menor_forests=True,
        energia_dirichlet_armonicas=True,
        arboles_generadores_platonicos=True,
        reduccion_kron_schur=True,
        foster_ciclos_ortogonalidad=True,
        antipodal_espectral_platonicos=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("kron_componentes") != [[0, 1, 2, 3]]
        or datos.get("kron_vertices") != [4]
        or datos.get("kron_aristas") != [6]
        or datos.get("kron_terminales") != [[0, 1]]
        or datos.get("kron_terminales_tres") != [[0, 1, 2]]
        or datos.get("kron_reducidos")
        != [[[[2, 1], [-2, 1]], [[-2, 1], [2, 1]]]]
        or datos.get("kron_reducidos_tres")
        != [
            [
                [[8, 3], [-4, 3], [-4, 3]],
                [[-4, 3], [8, 3], [-4, 3]],
                [[-4, 3], [-4, 3], [8, 3]],
            ]
        ]
        or datos.get("kron_resistencias") != [[[1, 2]]]
        or datos.get("kron_resistencias_tres")
        != [[[1, 2], [1, 2], [1, 2]]]
        or datos.get("kron_determinantes") != [[8, 1]]
        or datos.get("kron_determinantes_tres") != [[3, 1]]
        or datos.get("kron_forestales") != [16]
        or datos.get("kron_tau_reducido") != [[2, 1]]
        or datos.get("kron_tau_reducido_tres") != [[16, 3]]
        or datos.get("kron_simetria_cierra") is not True
        or datos.get("kron_anulacion_cierra") is not True
        or datos.get("kron_negatividad_cierra") is not True
        or datos.get("kron_resistencia_cierra") is not True
        or datos.get("kron_forestal_cierra") is not True
        or datos.get("foster_componentes") != [[0, 1, 2, 3]]
        or datos.get("foster_vertices") != [4]
        or datos.get("foster_aristas") != [6]
        or datos.get("foster_betti_1") != [3]
        or datos.get("foster_bosques") != [0]
        or datos.get("foster_cuerdas") != [[3, 4, 5]]
        or datos.get("foster_soportes")
        != [
            [
                [[0, -1], [1, 1], [3, -1]],
                [[0, -1], [2, 1], [4, -1]],
                [[1, -1], [2, 1], [5, -1]],
            ]
        ]
        or datos.get("foster_trazas_corte") != [3]
        or datos.get("foster_conservaciones") != [True]
        or datos.get("foster_cierres") != [True, True, True]
        or datos.get("foster_anulaciones") != [True, True, True]
        or datos.get("foster_fijaciones") != [True, True, True]
        or datos.get("foster_conservacion_cierra") is not True
        or datos.get("foster_cierre_cierra") is not True
        or datos.get("foster_anulacion_cierra") is not True
        or datos.get("foster_fijacion_cierra") is not True
        or datos.get("foster_foster_cierra") is not True
        or datos.get("foster_ortogonalidad_cierra") is not True
        or datos.get("antipodal_componentes") != [[0, 1, 2, 3]]
        or datos.get("antipodal_vertices") != [4]
        or datos.get("antipodal_aristas") != [6]
        or datos.get("antipodal_clases") != ["tetraedro"]
        or datos.get("antipodal_polinomios") != [[0, -64, 48, -12, 1]]
        or datos.get("antipodal_grados") != [4]
        or datos.get("antipodal_derivadas") != [64]
        or datos.get("antipodal_forestales") != [16]
        or datos.get("antipodal_capas") != [[1, 3]]
        or datos.get("antipodal_pares_capa") != [[0, 3]]
        or datos.get("antipodal_resistencias_capa")
        != [[[0, 1], [3, 2]]]
        or datos.get("antipodal_uniformidades_capa") != [[True, True]]
        or datos.get("antipodal_foster_radial") != [[3, 2]]
        or datos.get("antipodal_trazas") != [[3, 4]]
        or datos.get("antipodal_antipodales")
        != [[[1, 2], [1, 2], [1, 2]]]
        or datos.get("antipodal_antipodal_uniforme") != [True]
        or datos.get("antipodal_espectro_cierra") is not True
        or datos.get("antipodal_derivada_cierra") is not True
        or datos.get("antipodal_foster_cierra") is not True
        or datos.get("antipodal_antipodal_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 43 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 43 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("reduccion_kron_schur", "arboles_generadores_platonicos"),
        ("foster_ciclos_ortogonalidad", "reduccion_kron_schur"),
        ("antipodal_espectral_platonicos", "foster_ciclos_ortogonalidad"),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 43 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_anillo44(directorio: str) -> int:
    """Ejercita la ley del triangulo, Rayleigh-Foster y los bosques (44).

    Sobre el mismo `K4` sintetico el anillo 44a publica `24` ternas, todas
    positivas y ninguna separada, con la terna canonica `(0, 1, 2)`, las tres
    conductancias `4/3` y el exceso `1/2`. El 44b elige los terminales
    `(0, 1, 2)`, obtiene la energia armonica `8/3` igual a la entrada
    `L_red[0][0]`, perturba la arista `(0, 1)` con `delta = 1` y verifica
    `R' = 1/3`, `tau' = 24 = 16 (1 + 1/2)`. El 44c clasifica `K4` como
    tetraedro con polinomio `F = 64 + 48x + 12x^2 + x^3`, `f_0 = 4 tau`,
    `F(1) = 125` y `f_1 = f_0 tr L+`. La cascada rechaza una bandera sin su
    dependencia.
    """

    p1 = PerturbacionDeclarada("v", 1)
    p2 = PerturbacionDeclarada("v", 2)
    p3 = PerturbacionDeclarada("v", 3)
    p4 = PerturbacionDeclarada("v", 4)
    completo = (
        PerturbacionBidireccional(p1, p2),
        PerturbacionBidireccional(p1, p3),
        PerturbacionBidireccional(p1, p4),
        PerturbacionBidireccional(p2, p3),
        PerturbacionBidireccional(p2, p4),
        PerturbacionBidireccional(p3, p4),
    )
    empaques = (
        EmpaqueDeArista("a->v", "SKU-1", "pieza", 2),
        EmpaqueDeArista("u->v", "SKU-1", "pieza", 3),
    )
    capacidades = (
        CapacidadDeArista("a->v", "SKU-1", "pieza", 3),
        CapacidadDeArista("u->v", "SKU-1", "pieza", 2),
    )
    base = dict(
        gram_ciclos=True,
        gram_orientado=True,
        hodge_ciclos=True,
        cotas_espectrales_gram=True,
        hodge_helmholtz=True,
        proyector_hodge_foster=True,
        cotas_potencia_gram=True,
        laplaciano_foster_global=True,
        cirugia_kirchhoff=True,
        dualidad_matrix_tree=True,
        zeta_espectral_laplaciano=True,
        zeta_ihara_bass=True,
        curvatura_ricci_forman=True,
        operador_hashimoto=True,
        formula_explicita_ihara=True,
        gauss_bonnet_2d=True,
        geodesicas_primas_ihara=True,
        ecuacion_funcional_ihara=True,
        hodge_simplicial_2d=True,
        energia_dirichlet_tellegen=True,
        capacidad_corte_energia=True,
        autonomia_cheeger_modular=True,
        sensibilidad_energetica_enlace=True,
        centralidad_informacion_red=True,
        particion_autonomia_dual=True,
        distribucion_contingencia_lodf=True,
        metrica_biarmonica_red=True,
        amortiguamiento_capacitivo_red=True,
        contingencia_doble_woodbury=True,
        curvatura_resistencia_devriendt=True,
        momentos_espectrales_superiores=True,
        metrica_resistencia_foster=True,
        tiempos_impacto_kemeny=True,
        sensibilidad_kirchhoff_braess=True,
        atribucion_energia_kirchhoff=True,
        impedancia_multiterminal=True,
        cheeger_resistivo_corte=True,
        participacion_biarmonica=True,
        divergencia_foster_kirchhoff=True,
        dualidad_platonicas=True,
        arboles_generadores_kirchhoff=True,
        invariantes_vieta_espectrales=True,
        dualidad_resistiva_planar=True,
        impedancia_transferencia_kirchhoff=True,
        momentos_newton_girard=True,
        euler_resistivo_platonicos=True,
        tellegen_ortogonal_ciclo_corte=True,
        cota_kirchhoff_conectividad=True,
        wiener_kirchhoff_platonicos=True,
        shapley_resistivo_foster=True,
        sandwich_sturm_conectividad=True,
        flujo_thomson_platonicos=True,
        kemeny_hitting_commute=True,
        sturm_normalizado_cheeger=True,
        kemeny_hitting_platonicos=True,
        rayleigh_arboles_generadores=True,
        tetali_biarmonico=True,
        distancia_regular_platonicos=True,
        kirchhoff_menor_forests=True,
        energia_dirichlet_armonicas=True,
        arboles_generadores_platonicos=True,
        reduccion_kron_schur=True,
        foster_ciclos_ortogonalidad=True,
        antipodal_espectral_platonicos=True,
        ley_triangulo_kron_arboles=True,
        dirichlet_neumann_rayleigh=True,
        polinomio_bosques_platonicos=True,
    )
    red = _red_de_prueba(
        6,
        empaques,
        capacidades,
        perturbaciones=(p1, p2, p3, p4),
        acopladas=completo,
        descomposicion_mobius=True,
        **base,
    )
    datos = a_dict_red(red)["descomposiciones_mobius"][0]
    if (
        datos.get("ley_componentes") != [[0, 1, 2, 3]]
        or datos.get("ley_vertices") != [4]
        or datos.get("ley_aristas") != [6]
        or datos.get("ley_ternas") != [24]
        or datos.get("ley_separaciones") != [0]
        or datos.get("ley_positivas") != [24]
        or datos.get("ley_anulaciones") != [0]
        or datos.get("ley_canonicas") != [[0, 1, 2]]
        or datos.get("ley_conductancias")
        != [[[4, 3], [4, 3], [4, 3]]]
        or datos.get("ley_deltas") != [[1, 2]]
        or datos.get("ley_separa_canonica") != [False]
        or datos.get("ley_reconstruccion_cierra") is not True
        or datos.get("ley_triangulo_cierra") is not True
        or datos.get("ley_separacion_cierra") is not True
        or datos.get("ley_puente_cierra") is not True
        or datos.get("ley_aditividad_cierra") is not True
        or datos.get("neumann_componentes") != [[0, 1, 2, 3]]
        or datos.get("neumann_vertices") != [4]
        or datos.get("neumann_aristas") != [6]
        or datos.get("neumann_terminales") != [[0, 1, 2]]
        or datos.get("neumann_energias") != [[8, 3]]
        or datos.get("neumann_fronteras") != [[8, 3]]
        or datos.get("neumann_aristas_perturbadas") != [[0, 1]]
        or datos.get("neumann_resistencias") != [[1, 2]]
        or datos.get("neumann_resistencias_perturbadas") != [[1, 3]]
        or datos.get("neumann_forestales") != [16]
        or datos.get("neumann_forestales_perturbados") != [24]
        or datos.get("neumann_energia_cierra") is not True
        or datos.get("neumann_rayleigh_cierra") is not True
        or datos.get("neumann_forestal_cierra") is not True
        or datos.get("neumann_monotonia_cierra") is not True
        or datos.get("polinomio_bosques_componentes") != [[0, 1, 2, 3]]
        or datos.get("polinomio_bosques_vertices") != [4]
        or datos.get("polinomio_bosques_aristas") != [6]
        or datos.get("polinomio_bosques_clases") != ["tetraedro"]
        or datos.get("polinomio_bosques_polinomios")
        != [[64, 48, 12, 1]]
        or datos.get("polinomio_bosques_grados") != [3]
        or datos.get("polinomio_bosques_forestales") != [16]
        or datos.get("polinomio_bosques_primeros") != [64]
        or datos.get("polinomio_bosques_totales") != [125]
        or datos.get("polinomio_bosques_derivadas") != [48]
        or datos.get("polinomio_bosques_trazas") != [[3, 4]]
        or datos.get("polinomio_bosques_cuadraticas") != [[]]
        or datos.get("polinomio_bosques_multiplicidades") != [0]
        or datos.get("polinomio_bosques_discriminantes") != [0]
        or datos.get("polinomio_bosques_cocientes") != [[]]
        or datos.get("polinomio_bosques_bosque_cierra") is not True
        or datos.get("polinomio_bosques_derivada_cierra") is not True
        or datos.get("polinomio_bosques_total_cierra") is not True
        or datos.get("polinomio_bosques_cuadratica_cierra") is not True
        or datos.get("polinomio_bosques_discriminante_cierra") is not True
    ):
        print("AUTOTEST | fallo | el anillo 44 no es exacto en K4")
        return 1
    if desde_dict_red(a_dict_red(red)).digest() != red.digest():
        print("AUTOTEST | fallo | la red del anillo 44 no revalida")
        return 1
    for rota_clave, rota_previa in (
        ("ley_triangulo_kron_arboles", "antipodal_espectral_platonicos"),
        ("dirichlet_neumann_rayleigh", "ley_triangulo_kron_arboles"),
        (
            "polinomio_bosques_platonicos",
            "dirichlet_neumann_rayleigh",
        ),
    ):
        rota = dict(base)
        rota[rota_previa] = False
        try:
            _red_de_prueba(
                6,
                empaques,
                capacidades,
                perturbaciones=(p1, p2, p3, p4),
                acopladas=completo,
                descomposicion_mobius=True,
                **rota,
            )
        except ContratoViolado:
            pass
        else:
            print(
                "AUTOTEST | fallo | la cascada del anillo 44 no refuta %s"
                % rota_clave
            )
            return 1
    return 0


def _auto_test_red(caso: Dict[str, object]) -> int:
    primero = tempfile.mkdtemp(prefix="dictamen-red-a-")
    segundo = tempfile.mkdtemp(prefix="dictamen-red-b-")
    try:
        nombres, _ = generar(caso, primero)
        generar(caso, segundo)
        # 1 · determinismo byte a byte de los cuatro artefactos.
        for nombre in nombres:
            if _bytes(primero, nombre) != _bytes(segundo, nombre):
                print("AUTOTEST | fallo | %s no es determinista" % nombre)
                return 1
        # 2 · la red revalida por la puerta de atras.
        datos = _leer(os.path.join(primero, "recibo.json"))
        vuelta = desde_dict_red(datos)
        if vuelta.digest() != datos.get("digest_red"):
            print("AUTOTEST | fallo | la red no revalida")
            return 1
        # 3 · el verificador autonomo acepta el documento con su RC.
        codigo, salida = _correr_verificador(primero)
        if codigo not in (0, 1) or "red |" not in salida:
            print("AUTOTEST | fallo | el verificador de red devolvio RC %d" % codigo)
            print(salida)
            return 1
        if (codigo == 0) != vuelta.conservado:
            print("AUTOTEST | fallo | el RC no coincide con la invariante de la red")
            return 1
        # 4 · el verificador emitido no importa `protocol`.
        with open(os.path.join(segundo, "verificar_recibo.py"), encoding="utf-8") as flujo:
            fuente = flujo.read()
        if "import protocol" in fuente or "from protocol" in fuente:
            print("AUTOTEST | fallo | el verificador emitido importa protocol")
            return 1
        # 5 y 6 · toda mutacion de un byte significativo se detecta, en el
        # recibo y en la procedencia.
        verificador = _cargar_verificador(segundo)
        procedencia = _leer(os.path.join(segundo, "procedencia.json"))
        escapadas = _mutaciones_que_escapan(verificador.verificar_red, datos, procedencia)
        escapadas += _mutaciones_que_escapan(
            lambda mutada, _referencia: verificador.verificar_red(datos, mutada),
            procedencia,
            procedencia,
        )
        if escapadas:
            print("AUTOTEST | fallo | %d mutaciones escaparon al verificador" % escapadas)
            return 1
        # 7 · los casos sinteticos del anillo 8 (pivotes, conversion, merma)
        # pasan por el mismo verificador emitido.
        if _auto_test_anillo8(segundo) != 0:
            return 1
        # 8 · los casos sinteticos del anillo 9 (corte con fuga, obstruccion,
        # deduccion) pasan por el mismo verificador emitido.
        if _auto_test_anillo9(segundo) != 0:
            return 1
        # 9 · los casos sinteticos del anillo 10 (intervalo, circulacion libre,
        # integridad) pasan por el mismo verificador emitido.
        if _auto_test_anillo10(segundo) != 0:
            return 1
        # 10 · los casos sinteticos del anillo 11 (empaques heterogeneos,
        # techos y testigos de Farkas) pasan por el mismo verificador emitido.
        if _auto_test_anillo11(segundo) != 0:
            return 1
        # 11 · los casos sinteticos del anillo 12 (mochila acotada, deduccion
        # diofantica y testigos de Gomory) pasan por el mismo verificador.
        if _auto_test_anillo12(segundo) != 0:
            return 1
        # 12 · los casos sinteticos del anillo 13 (reticulo acoplado, casco
        # entero y capacidades compartidas) pasan por el mismo verificador.
        if _auto_test_anillo13(segundo) != 0:
            return 1
        # 13 · los casos sinteticos del anillo 14 (densidad entera, brecha de
        # integralidad y reparacion L1) pasan por el mismo verificador.
        if _auto_test_anillo14(segundo) != 0:
            return 1
        # 14 · los casos sinteticos del anillo 15 (reparacion ponderada,
        # radio direccional y defecto de frontera) pasan por el verificador.
        if _auto_test_anillo15(segundo) != 0:
            return 1
        # 15 · los casos sinteticos del anillo 16 (dual entero, interferencia
        # acoplada y defecto ternario) pasan por el verificador emitido.
        if _auto_test_anillo16(segundo) != 0:
            return 1
        # 16 · los casos sinteticos del anillo 17 (semigrupo CG, malla
        # conjunta y descomposicion de Mobius) pasan por el verificador.
        if _auto_test_anillo17(segundo) != 0:
            return 1
        # 17 · los casos sinteticos del anillo 18 (pareja fuerte, costo por
        # celda y Mobius publicada) pasan por el verificador.
        if _auto_test_anillo18(segundo) != 0:
            return 1
        # 18 · los casos sinteticos del anillo 19 (rango 2, geometria de
        # malla y nervio de acoplamiento) pasan por el verificador.
        if _auto_test_anillo19(segundo) != 0:
            return 1
        # 19 · los casos sinteticos del anillo 20 (rango CG minimal, energia
        # de malla y ciclos fundamentales) pasan por el verificador.
        if _auto_test_anillo20(segundo) != 0:
            return 1
        # 20 · los casos sinteticos del anillo 21 (brecha CG, regimen de
        # malla y Gram de ciclos) pasan por el verificador.
        if _auto_test_anillo21(segundo) != 0:
            return 1
        # 21 · los casos sinteticos del anillo 22 (polinomio caracteristico,
        # congruencia y Smith del Gram) pasan por el verificador.
        if _auto_test_anillo22(segundo) != 0:
            return 1
        # 22 · los casos sinteticos del anillo 23 (Gram orientado, Hodge y
        # cotas exactas) pasan por el mismo verificador emitido.
        if _auto_test_anillo23(segundo) != 0:
            return 1
        # 23 · los casos sinteticos del anillo 24 (Hodge-Helmholtz, proyector
        # de Foster y gauge unimodular) pasan por el mismo verificador.
        if _auto_test_anillo24(segundo) != 0:
            return 1
        # 24 · los casos sinteticos del anillo 25 (laplaciano nodal, cirugia
        # de Kirchhoff y dualidad nodal-ciclica) pasan por el verificador.
        if _auto_test_anillo25(segundo) != 0:
            return 1
        # 25 · los casos sinteticos del anillo 26 (zeta espectral, zeta de
        # Ihara-Bass y curvatura de Ricci-Forman) pasan por el verificador.
        if _auto_test_anillo26(segundo) != 0:
            return 1
        # 26 · los casos sinteticos del anillo 27 (operador de Hashimoto,
        # formula explicita de Ihara y Gauss-Bonnet 2D) pasan por el
        # verificador.
        if _auto_test_anillo27(segundo) != 0:
            return 1
        # 27 · los casos sinteticos del anillo 28 (geodesicas primas,
        # ecuacion funcional de Ihara y Hodge simplicial 2D) pasan por el
        # verificador.
        if _auto_test_anillo28(segundo) != 0:
            return 1
        # 28 · los casos sinteticos del anillo 29 (energia de Tellegen,
        # flujo maximo y autonomia de Cheeger) pasan por el verificador.
        if _auto_test_anillo29(segundo) != 0:
            return 1
        # 29 · los casos sinteticos del anillo 30 (Rayleigh N-1, centralidad
        # de informacion y particion de Gauss) pasan por el verificador.
        if _auto_test_anillo30(segundo) != 0:
            return 1
        # 30 · los casos sinteticos del anillo 31 (LODF y reciprocidad de
        # Maxwell, metrica biarmonica y amortiguamiento capacitivo) pasan por
        # el verificador.
        if _auto_test_anillo31(segundo) != 0:
            return 1
        # 31 · los casos sinteticos del anillo 32 (contingencias dobles de
        # Woodbury-Schur, curvatura de Devriendt y momentos espectrales) pasan
        # por el verificador.
        if _auto_test_anillo32(segundo) != 0:
            return 1
        # 32 · los casos sinteticos del anillo 33 (identidad de Foster,
        # tiempos de impacto y Kemeny, sensibilidad de Kirchhoff y detector
        # de Braess) pasan por el verificador.
        if _auto_test_anillo33(segundo) != 0:
            return 1
        # 33 · los casos sinteticos del anillo 34 (atribucion de energia de
        # Kirchhoff, impedancia multiterminal y corte resistivo de Cheeger)
        # pasan por el verificador.
        if _auto_test_anillo34(segundo) != 0:
            return 1
        # 34 · los casos sinteticos del anillo 35 (participacion biarmonica,
        # divergencia de Foster-Kirchhoff y dualidad de platonicas) pasan por
        # el verificador.
        if _auto_test_anillo35(segundo) != 0:
            return 1
        # 35 · los casos sinteticos del anillo 36 (arboles de Kirchhoff,
        # identidades de Vieta y dualidad resistiva) pasan por el verificador.
        if _auto_test_anillo36(segundo) != 0:
            return 1
        # 36 · los casos sinteticos del anillo 37 (impedancia de transferencia,
        # Newton-Girard y Euler resistivo) pasan por el verificador.
        if _auto_test_anillo37(segundo) != 0:
            return 1
        # 37 · los casos sinteticos del anillo 38 (Tellegen, cota de Kirchhoff
        # y Wiener) pasan por el verificador.
        if _auto_test_anillo38(segundo) != 0:
            return 1
        # 38 · los casos sinteticos del anillo 39 (Shapley, sandwich de Sturm
        # y flujo de Thomson) pasan por el verificador.
        if _auto_test_anillo39(segundo) != 0:
            return 1
        # 39 · los casos sinteticos del anillo 40 (impacto, sandwich
        # normalizado y Kemeny platonico) pasan por el verificador.
        if _auto_test_anillo40(segundo) != 0:
            return 1
        # 40 · los casos sinteticos del anillo 41 (Rayleigh, Tetali y
        # distancia regular) pasan por el verificador.
        if _auto_test_anillo41(segundo) != 0:
            return 1
        # 41 · los casos sinteticos del anillo 42 (Kirchhoff, Dirichlet y
        # perfil forestal) pasan por el verificador.
        if _auto_test_anillo42(segundo) != 0:
            return 1
        # 42 · los casos sinteticos del anillo 43 (Kron-Schur, Foster
        # ortogonal y espectro antipodal) pasan por el verificador.
        if _auto_test_anillo43(segundo) != 0:
            return 1
        # 43 · los casos sinteticos del anillo 44 (ley del triangulo,
        # Rayleigh-Foster y polinomio de bosques) pasan por el verificador.
        if _auto_test_anillo44(segundo) != 0:
            return 1
        print("AUTOTEST | 43 comprobaciones | conforme")
        return 0
    finally:
        shutil.rmtree(primero, ignore_errors=True)
        shutil.rmtree(segundo, ignore_errors=True)


def comprobar(caso: Dict[str, object], directorio: str) -> int:
    temporal = tempfile.mkdtemp(prefix="dictamen-b2b-check-")
    try:
        nombres, _ = generar(caso, temporal)
        for nombre in nombres:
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
    analizador.add_argument("--entrada", default=CASO, help="caso JSON o inventario CSV")
    analizador.add_argument("--salida-dir", default=SALIDA, help="directorio del paquete")
    analizador.add_argument("--check", action="store_true", help="re-emite y coteja")
    analizador.add_argument("--self-test", action="store_true", help="autotest del generador")
    opciones = analizador.parse_args(argumentos)
    try:
        caso = _leer_caso(opciones.entrada)
    except (OSError, ValueError) as fallo:
        print("NO_MEDIDO | %s" % fallo)
        return 2
    if opciones.self_test:
        return auto_test(caso)
    if opciones.check:
        return comprobar(caso, opciones.salida_dir)
    try:
        nombres, tamanos = generar(caso, opciones.salida_dir)
    except (OSError, ValueError) as fallo:
        print("NO_MEDIDO | %s" % fallo)
        return 2
    for nombre, tamano in zip(nombres, tamanos):
        print("pagina | %s | %d bytes" % (nombre, tamano))
    print("EMITE | %s" % os.path.basename(opciones.salida_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(tuple(sys.argv[1:])))
