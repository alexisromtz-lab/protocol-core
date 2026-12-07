"""composicion.py — anillo 4: dos recibos verificados hacen un recibo transitivo.

LA PREGUNTA. Un lote sale de A, pasa por un nodo B —conciliacion, respaldo,
empaquetado— y llega a C. Hoy un auditor que quiere hablar de A -> C tiene que
volver a hashear contra A conservando todos los intermedios. La pregunta es si
dos recibos que **ya** se verificaron, `R_ab` y `R_bc`, bastan para emitir
`R_ac` sin volver a leer los bytes.

LA RESPUESTA CORTA. Si y solo si la frontera cierra: lo que `R_ab` dejo en B es
exactamente lo que `R_bc` leyo en B. Si no cierra, la composicion no es un
recibo peor: es un recibo sobre dos sujetos distintos, y el unico veredicto
honesto es `frontera_rota`.

TRES DECISIONES QUE EL ALGEBRA NO TRAE Y AQUI SE DECLARAN.

1. **El orden de degradacion no se inventa: se importa.** `UBICACION.md` §4 ya
   publica el orden de sus seis veredictos —divergente por encima de suplantada,
   suplantada por encima de intercambiada, intercambiada por encima de no_medida,
   y reubicada por encima de intacta—. Componer es tomar el maximo de ese orden,
   de modo que la cadena hereda el peor tramo y lo **nombra**. Un septimo valor,
   `frontera_rota`, entra arriba porque no degrada un tramo: invalida todos los
   siguientes.

2. **La identidad se absorbe, no se arrastra.** Componer con un tramo
   `B -> B` intacto y sin filas nuevas tiene que devolver el recibo de entrada
   **igual**, no un recibo con un tramo de mas. Un monoide cuyo elemento neutro
   deja basura no es un monoide: es una lista.

3. **El recibo lleva sus paginas.** Un tramo declara las filas que leyo y las que
   dejo; los digests son propiedades **recalculadas** de esas filas, nunca
   entradas. Asi un recibo que miente sobre su propia pagina no se puede ni
   construir, y un tercero puede rehacer la cuenta sin confiar en el productor.

LA CONVERGENCIA. No toda entrega es una cadena: `k` ramas pueden llegar al
mismo nodo y el nodo entregar una salida. `componer_dag` contesta la misma
pregunta —¿hablan del mismo objeto?— sin inventar un orden, mide cada rama
contra la pagina que el nodo declara y publica cual dejo de sostener la
convergencia. Un `ReciboDag` no es un `Recibo`: la cadena lineal exige que cada
tramo toque al siguiente y una convergencia no toca a nadie.

EL PUENTE. Un auditor externo —`custodia-toolkit`, un manifiesto de catalogo,
la salida de un SDK— no habla el dialecto de las paginas de `protocol`. El
adaptador `componer_desde_externos` traduce su recibo a una rama del DAG sin
inventar evidencia: un recibo con criticos se situa con la pagina de evidencia
que el propio recibo digiere —de modo que la frontera se rompe y se nombra—; un
recibo sin pagina y sin criticos se publica `sin_medir`, porque no miro el
objeto no es que lo viera igual. El digesto de origen viaja en los metadatos del
DAG y el verificador independiente lo vuelve a contar contra el recibo externo.

LA RED MULTI-ETAPA. Una convergencia puede alimentar a otra: `A -> B -> D` y
`A -> C -> D`. `componer_red_dag` encadena los `ReciboDag`, mide el borde entre
etapas —lo que `B` declaro contra lo que `D` leyo— y propaga el conjunto de
fuentes raiz por el cierre transitivo. La masa se cuenta por fuente, no por
rama: un origen que llega por dos caminos es **una** fuente. La diferencia entre
la suma ingenua y la cerrada se publica (`doble_conteo`) en vez de esconderse, y
una fuente que dejo dos paginas distintas se nombra como contradiccion. Un ciclo
no se publica: levanta, porque una red ciclica no tiene nodo final que medir.

LO QUE ESTE MODULO NO HACE (lista cerrada). No lee disco: compone lo que ya se
midio. No autentica quien produjo los recibos —eso es la contrafirma, otro
acto—. Transporta el `sha256_regla` que un tramo declare, pero no lo coteja:
leer el artefacto de la regla es el acto del tercero, y por eso vive en el
verificador externo y no aqui. No decide si B hizo bien su trabajo: comprueba
que las paginas encadenadas sean las mismas y, si el recibo es `/2`, a que regla
se ato cada salto; no que la transformacion fuera la correcta. No propaga una
ausencia probada en A como ausencia en C: la conserva con la pagina que la
prueba y la publica como `historica` si esa pagina ya no es la final.
"""

from __future__ import annotations

import hashlib
import itertools
import json as _json
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from functools import lru_cache
from math import gcd, isqrt
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from .ausencia import Testigo, VeredictoDeAusencia
from .types import ALGORITMO, ContratoViolado, Hash
from .ubicacion import EntradaDeclarada

#: La forma canonica de una pagina. Es la misma que `ausencia.FORMATO_CANONICO` y
#: por eso el digest compone: dos formulas distintas sobre el mismo contenido dan
#: dos digests y la frontera no cerraria nunca. `test_composicion` importa la
#: constante ajena en vez de copiarla, y el verificador externo la reescribe a
#: proposito para que una deriva se note.
FORMATO_CANONICO = "%s  %s\n"


class VeredictoDeComposicion(str, Enum):
    """Los seis del acto de ubicacion, mas el unico que solo existe al componer.

    Los seis conservan **el mismo valor de cadena** que `VeredictoDeUbicacion`
    para que el JSON de un recibo se lea sin traduccion. `frontera_rota` no
    traduce nada: no hay acto de ubicacion que pueda emitirlo, porque un acto de
    ubicacion mira un arbol y esto mira el empalme de dos recibos.
    """

    INTACTA = "intacta"
    REUBICADA = "reubicada"
    NO_MEDIDA = "no_medida"
    INTERCAMBIADA = "intercambiada"
    SUPLANTADA = "suplantada"
    DIVERGENTE = "divergente"
    FRONTERA_ROTA = "frontera_rota"


#: De menos a mas grave. Las seis primeras posiciones son el orden publicado en
#: `UBICACION.md` §4, leido de abajo arriba; la septima se anade arriba con su
#: razon: una frontera rota no degrada un tramo, invalida todos los que siguen, y
#: por eso tiene que ser el valor que se nombre cuando coincida con otro.
RANGO: Tuple[VeredictoDeComposicion, ...] = (
    VeredictoDeComposicion.INTACTA,
    VeredictoDeComposicion.REUBICADA,
    VeredictoDeComposicion.NO_MEDIDA,
    VeredictoDeComposicion.INTERCAMBIADA,
    VeredictoDeComposicion.SUPLANTADA,
    VeredictoDeComposicion.DIVERGENTE,
    VeredictoDeComposicion.FRONTERA_ROTA,
)

#: Los dos veredictos bajo los cuales un acto de ubicacion **certifica** (RC 0 en
#: `verificar_sello`). La composicion no reutiliza el RC del acto: publica el
#: veredicto y cada consumidor decide, pero deja escrito quien sostiene la
#: afirmacion, para que un tercero no tenga que recordarlo.
SOSTIENEN = (VeredictoDeComposicion.INTACTA, VeredictoDeComposicion.REUBICADA)


def rango(veredicto: VeredictoDeComposicion) -> int:
    """Posicion en el orden declarado. Fuera de el no hay orden que consultar."""

    try:
        return RANGO.index(veredicto)
    except ValueError:  # pragma: no cover - el enum cierra el conjunto
        raise ContratoViolado("veredicto fuera del orden declarado", valor=veredicto) from None


def digest_de_pagina(filas: Sequence[EntradaDeclarada]) -> str:
    """El digest de una secuencia **ya canonica**. No ordena: comprueba.

    Ordenar aqui escondería el defecto que el anillo 3 publica con
    `desordenada`: un exportador que entrega las filas en otro orden tiene que
    decirlo, y una funcion que reordena en silencio le quita la ocasion.
    """

    for previa, actual in zip(filas, filas[1:]):
        if not previa.ruta.encode("utf-8") < actual.ruta.encode("utf-8"):
            raise ContratoViolado(
                "la pagina no esta en orden canonico", previa=previa.ruta, actual=actual.ruta
            )
    texto = "".join(FORMATO_CANONICO % (f.h.digest, f.ruta) for f in filas)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _opacas(filas: Sequence[EntradaDeclarada]) -> Tuple[str, ...]:
    return tuple(f.ruta for f in filas if f.opaca)


@dataclass(frozen=True)
class Tramo:
    """Un salto ya medido: el veredicto de un acto de ubicacion sobre `A -> B`.

    `pagina_origen` y `pagina_destino` son las filas tal como el acto las leyo y
    las dejo. Los digests **no** son campos: se recalculan en cada acceso, de
    modo que no existe un estado en el que el digest declarado y las filas
    discrepen. Un recibo que se equivoca se equivoca en sus filas, que es lo
    unico que un tercero puede volver a contar.
    """

    origen: str
    destino: str
    veredicto: VeredictoDeComposicion
    pagina_origen: Tuple[EntradaDeclarada, ...] = ()
    pagina_destino: Tuple[EntradaDeclarada, ...] = ()
    testigos: Tuple[Testigo, ...] = ()
    #: El `sha256` del artefacto que declara **la regla** del salto —la
    #: transformacion acordada fuera del testigo de `B`—, o `""` si el tramo no
    #: ata su transformacion a nada. No es el digest de la pagina: ese se
    #: recalcula de las filas. Este es una **entrada**, la unica de este objeto,
    #: y por eso viaja declarada y el tercero la coteja contra el artefacto que
    #: le entreguen. Sin ella la cadena prueba continuidad, no autoria.
    sha256_regla: str = ""

    def __post_init__(self) -> None:
        if self.sha256_regla and (
            len(self.sha256_regla) != 64
            or any(c not in "0123456789abcdef" for c in self.sha256_regla)
        ):
            raise ContratoViolado("la regla declarada no es un sha256", valor=self.sha256_regla)
        for etiqueta in (self.origen, self.destino):
            if not isinstance(etiqueta, str) or etiqueta.strip() == "":
                raise ContratoViolado("el tramo no declara nodo", valor=etiqueta)
        if self.origen == self.destino and self.veredicto is VeredictoDeComposicion.INTACTA:
            if self.pagina_origen or self.pagina_destino:
                if self.digest_origen != self.digest_destino:
                    raise ContratoViolado(
                        "un tramo de identidad no puede cambiar la pagina",
                        origen=self.digest_origen,
                        destino=self.digest_destino,
                    )
        if self.veredicto is VeredictoDeComposicion.NO_MEDIDA:
            return
        if not self.pagina_destino:
            raise ContratoViolado(
                "un tramo que certifica no puede dejar una pagina vacia", nodo=self.destino
            )

    @property
    def digest_origen(self) -> str:
        return digest_de_pagina(self.pagina_origen) if self.pagina_origen else ""

    @property
    def digest_destino(self) -> str:
        return digest_de_pagina(self.pagina_destino) if self.pagina_destino else ""

    @property
    def opacas(self) -> Tuple[str, ...]:
        return tuple(dict.fromkeys(_opacas(self.pagina_origen) + _opacas(self.pagina_destino)))

    @property
    def es_identidad(self) -> bool:
        """El neutro del monoide, y la razon por la que `componer` lo absorbe.

        Exige las tres cosas: mismo nodo, pagina sin cambio y ningun testigo
        nuevo. Un `B -> B` con un tramo `no_medida` no es identidad, es un salto
        que no mira, y tragarselo seria un falso verde con forma de neutro.
        """

        return (
            self.origen == self.destino
            and self.veredicto is VeredictoDeComposicion.INTACTA
            and self.digest_origen == self.digest_destino
            and not self.opacas
            and not self.testigos
        )


@dataclass(frozen=True)
class Recibo:
    """Uno o mas tramos encadenados, con su frontera y sus ausencias.

    `frontera` es `None` cuando el empalme cerro, y el par `(esperado, leido)`
    cuando no: no hay tramo que nombrar porque el defecto esta entre dos, y
    sintetizar un salto que nadie midio seria inventar el sujeto.

    `frontera_vacua` es el tercer caso, el que un algebra de dos valores
    confunde con el primero: a uno de los lados le falta la pagina, de modo que
    el empalme **no se pudo comprobar**. No es «cerro» ni «se rompio»; es
    `no_medida`, y por eso un recibo con esta bandera no sostiene nada aunque
    todos sus tramos se sostengan por separado.
    """

    tramos: Tuple[Tramo, ...]
    frontera: Optional[Tuple[str, str]] = None
    frontera_vacua: bool = False

    def __post_init__(self) -> None:
        if not self.tramos:
            raise ContratoViolado("un recibo sin tramos no certifica nada")
        for previo, actual in zip(self.tramos, self.tramos[1:]):
            if previo.destino != actual.origen:
                raise ContratoViolado(
                    "los tramos del recibo no se tocan", previo=previo.destino, actual=actual.origen
                )

    @property
    def origen(self) -> str:
        return self.tramos[0].origen

    @property
    def destino(self) -> str:
        return self.tramos[-1].destino

    @property
    def digest_origen(self) -> str:
        return self.tramos[0].digest_origen

    @property
    def digest_destino(self) -> str:
        return self.tramos[-1].digest_destino

    @property
    def veredicto(self) -> VeredictoDeComposicion:
        if self.frontera is not None:
            return VeredictoDeComposicion.FRONTERA_ROTA
        peor = max((t.veredicto for t in self.tramos), key=rango)
        if self.frontera_vacua and rango(peor) < rango(VeredictoDeComposicion.NO_MEDIDA):
            return VeredictoDeComposicion.NO_MEDIDA
        return peor

    @property
    def sostiene(self) -> bool:
        return self.veredicto in SOSTIENEN

    @property
    def tramo_degradado(self) -> Optional[Tramo]:
        """El primer tramo que alcanza el peor rango. Nombra uno, no el conjunto.

        Cuando dos tramos empatan en el peor estado se nombra el primero: el
        recibo no elige cual importa mas, elige cual ocurrio antes, que es un
        hecho del camino y no una preferencia del lector.
        """

        if self.frontera is not None:
            return None
        tope = rango(self.veredicto)
        for tramo in self.tramos:
            if rango(tramo.veredicto) == tope:
                return tramo
        return None

    @property
    def testigos(self) -> Tuple[Testigo, ...]:
        return tuple(t for tramo in self.tramos for t in tramo.testigos)

    def ausencias_vigentes(self) -> Tuple[Testigo, ...]:
        """Las que se probaron contra la pagina **final**, y solo si la cadena sostiene.

        Dos condiciones y no una. Que la pagina final sea la que prueba el
        testigo dice que la ausencia sigue siendo cierta **del ultimo nodo**;
        que la cadena sostenga dice que ese ultimo nodo es el mismo objeto que
        salio del primero. Con la frontera rota las dos cosas pueden ser verdad
        por separado y la conclusion —«esta ausencia viajo de A a C»— seria
        falsa: alguien sustituyo el nodo intermedio.

        Una ausencia probada en A sigue siendo cierta de A para siempre, y por
        eso no se borra: se publica como historica. Lo que no se puede es
        heredarla a C —que es lo que haria un `grep` de cero sobre la cadena— sin
        que la pagina que la prueba sea la que llega.
        """

        if not self.sostiene:
            return ()
        final = self.digest_destino
        return tuple(t for t in self.testigos if t.digest_pagina == final)

    def ausencias_sin_transito(self) -> Tuple[Testigo, ...]:
        """Probadas contra la pagina final, pero la cadena no une los extremos.

        El tercer caso, que no es «vigente» ni «historica»: el testigo no
        envejecio, lo que no esta es el camino.
        """

        if self.sostiene:
            return ()
        final = self.digest_destino
        return tuple(t for t in self.testigos if t.digest_pagina == final)

    def ausencias_historicas(self) -> Tuple[Testigo, ...]:
        final = self.digest_destino
        return tuple(t for t in self.testigos if t.digest_pagina != final)

    def cadena(self) -> str:
        """`A -d1-> B -d2-> C`, con los digests recortados a 12."""

        partes = [self.tramos[0].origen]
        for tramo in self.tramos:
            partes.append("-%s->" % (tramo.digest_destino[:12] or "vacio"))
            partes.append(tramo.destino)
        return " ".join(partes)

    def lineas(self) -> List[str]:
        """El recibo como lineas de texto, en el dialecto de los otros actos."""

        salida = [
            "cadena | %s" % self.cadena(),
            "tramos | %d | peor | %s" % (len(self.tramos), self.veredicto.value),
        ]
        if self.frontera_vacua:
            salida.append("frontera | sin medir | falta la pagina de un lado del empalme")
        if self.frontera is not None:
            esperado, leido = self.frontera
            salida.append(
                "frontera | rota | el tramo anterior dejo %s y el siguiente leyo %s"
                % (esperado[:12] or "vacio", leido[:12] or "vacio")
            )
        degradado = self.tramo_degradado
        if degradado is not None and not self.sostiene:
            salida.append(
                "degradado | %s -> %s | %s" % (degradado.origen, degradado.destino, degradado.veredicto.value)
            )
            for ruta in degradado.opacas:
                salida.append("opaca | %s" % ruta)
        for testigo in self.ausencias_vigentes():
            salida.append("ausencia vigente | %s | %s" % (testigo.consulta, testigo.intervalo()))
        for testigo in self.ausencias_sin_transito():
            salida.append(
                "ausencia sin transito | %s | probada contra la pagina final y la cadena no sostiene"
                % testigo.consulta
            )
        for testigo in self.ausencias_historicas():
            salida.append(
                "ausencia historica | %s | probada contra %s" % (testigo.consulta, testigo.digest_pagina[:12])
            )
        salida.append("-> %s" % self.veredicto.value)
        return salida


def identidad(nodo: str, pagina: Sequence[EntradaDeclarada]) -> Recibo:
    """El neutro: un salto `nodo -> nodo` que no cambia la pagina ni prueba nada."""

    filas = tuple(pagina)
    tramo = Tramo(
        origen=nodo,
        destino=nodo,
        veredicto=VeredictoDeComposicion.INTACTA,
        pagina_origen=filas,
        pagina_destino=filas,
    )
    return Recibo(tramos=(tramo,))


def _cruce(izquierda: Recibo, derecha: Recibo) -> Optional[Tuple[str, str]]:
    """La frontera, o `None` si cierra.

    Tres casos, y el tercero es el que importa: si a cualquiera de los dos lados
    le falta pagina, la frontera no esta rota —esta **sin medir**—, y llamarla
    rota seria afirmar un cambio que nadie midio.
    """

    esperado = izquierda.digest_destino
    leido = derecha.digest_origen
    if not esperado or not leido:
        return None
    if esperado != leido:
        return (esperado, leido)
    return None


def componer(izquierda: Recibo, derecha: Recibo) -> Recibo:
    """`R_ab` seguido de `R_bc`, con la frontera comprobada y el peor estado arriba.

    Levanta si los recibos no se tocan —eso es una entrada invalida del que
    compone, no un hallazgo— y devuelve un recibo con `frontera_rota` si se tocan
    pero las paginas no coinciden, que si es un hallazgo: alguien sustituyo el
    nodo intermedio, o el recibo miente.
    """

    if not isinstance(izquierda, Recibo) or not isinstance(derecha, Recibo):
        raise ContratoViolado("solo se componen recibos", valor=type(izquierda))
    if izquierda.destino != derecha.origen:
        raise ContratoViolado(
            "los recibos no comparten nodo", izquierda=izquierda.destino, derecha=derecha.origen
        )
    tramos: List[Tramo] = list(izquierda.tramos) + list(derecha.tramos)
    absorbidos = tuple(t for t in tramos if not t.es_identidad)
    if absorbidos:
        tramos = list(absorbidos)
    # Una frontera rota o vacua no se cura al seguir componiendo: viaja, porque
    # el empalme roto sigue estando dentro de la cadena larga.
    heredada = izquierda.frontera if izquierda.frontera is not None else derecha.frontera
    vacua = (
        izquierda.frontera_vacua
        or derecha.frontera_vacua
        or not izquierda.digest_destino
        or not derecha.digest_origen
    )
    frontera = _cruce(izquierda, derecha) if heredada is None else None
    return Recibo(
        tramos=tuple(tramos),
        frontera=heredada if heredada is not None else frontera,
        frontera_vacua=vacua and heredada is None and frontera is None,
    )


def a_dict(recibo: Recibo) -> Dict[str, object]:
    """El recibo en JSON, con las filas dentro y los digests recalculados.

    Los digests se publican **ademas** de las filas, aunque se deriven, para que
    un tercero pueda comprobar la derivacion en vez de creersela.

    La version del formato dice que prueba la cadena. Si algun tramo declara su
    `sha256_regla`, el recibo es `recibo-de-composicion/2` y **cada** tramo
    publica la suya; si ninguno la declara, sigue siendo `/1` y el JSON es el de
    antes, byte a byte. La version no es cosmetica: un `/1` solo afirma
    continuidad de bytes; un `/2` afirma, ademas, a que regla se ato cada salto.
    """

    con_regla = any(tramo.sha256_regla for tramo in recibo.tramos)
    tramos = []
    for tramo in recibo.tramos:
        entrada: Dict[str, object] = {
            "origen": tramo.origen,
            "destino": tramo.destino,
            "veredicto": tramo.veredicto.value,
            "digest_origen": tramo.digest_origen,
            "digest_destino": tramo.digest_destino,
            "pagina_origen": [_fila_dict(f) for f in tramo.pagina_origen],
            "pagina_destino": [_fila_dict(f) for f in tramo.pagina_destino],
            "testigos": [_testigo_dict(t) for t in tramo.testigos],
        }
        if con_regla:
            entrada["sha256_regla"] = tramo.sha256_regla
        tramos.append(entrada)
    return {
        "formato": "recibo-de-composicion/2" if con_regla else "recibo-de-composicion/1",
        "origen": recibo.origen,
        "destino": recibo.destino,
        "veredicto": recibo.veredicto.value,
        "sostiene": recibo.sostiene,
        "frontera": list(recibo.frontera) if recibo.frontera is not None else None,
        "frontera_vacua": recibo.frontera_vacua,
        "tramos": tramos,
    }


def _fila_dict(fila: EntradaDeclarada) -> Dict[str, str]:
    return {"ruta": fila.ruta, "digest": fila.h.digest, "motivo": fila.motivo}


def _testigo_dict(testigo: Testigo) -> Dict[str, object]:
    return {
        "consulta": testigo.consulta,
        "estado": testigo.estado.value,
        "posicion": testigo.posicion,
        "anterior": testigo.anterior.ruta if testigo.anterior is not None else None,
        "siguiente": testigo.siguiente.ruta if testigo.siguiente is not None else None,
        "digest_pagina": testigo.digest_pagina,
    }


def desde_dict(datos: Dict[str, object]) -> Recibo:
    """Reconstruye un recibo leido de JSON, revalidando todo lo que se pueda.

    Se revalidan las filas y la forma; los digests publicados **no** se aceptan
    como entrada —se recalculan y se comparan, y si no cuadran se levanta—, de
    modo que un JSON manipulado no se convierte en un recibo valido por la puerta
    de atras.
    """

    from .types import Hash

    if not isinstance(datos, dict) or datos.get("formato") not in (
        "recibo-de-composicion/1",
        "recibo-de-composicion/2",
    ):
        raise ContratoViolado("el recibo no declara el formato", valor=datos.get("formato"))
    formato = datos["formato"]
    crudos = datos.get("tramos")
    if not isinstance(crudos, list) or not crudos:
        raise ContratoViolado("el recibo no trae tramos")
    tramos: List[Tramo] = []
    for crudo in crudos:
        try:
            veredicto = VeredictoDeComposicion(str(crudo["veredicto"]))
            origen = str(crudo["origen"])
            destino = str(crudo["destino"])
            pagina_origen = _filas(crudo.get("pagina_origen"))
            pagina_destino = _filas(crudo.get("pagina_destino"))
        except (KeyError, TypeError, ValueError) as fallo:
            raise ContratoViolado("el tramo no se puede leer", motivo=str(fallo)) from None
        tramo = Tramo(
            origen=origen,
            destino=destino,
            veredicto=veredicto,
            pagina_origen=pagina_origen,
            pagina_destino=pagina_destino,
            testigos=_testigos(crudo.get("testigos"), pagina_origen, pagina_destino),
            sha256_regla=str(crudo.get("sha256_regla", "") or ""),
        )
        for publicado, recalculado in (
            (crudo.get("digest_origen"), tramo.digest_origen),
            (crudo.get("digest_destino"), tramo.digest_destino),
        ):
            if publicado != recalculado:
                raise ContratoViolado(
                    "el digest publicado no corresponde a las filas",
                    publicado=publicado,
                    recalculado=recalculado,
                )
        tramos.append(tramo)
    frontera = datos.get("frontera")
    if frontera is not None:
        if not isinstance(frontera, list) or len(frontera) != 2:
            raise ContratoViolado("la frontera declarada no es un par", valor=frontera)
        frontera = (str(frontera[0]), str(frontera[1]))
    vacua = datos.get("frontera_vacua", False)
    if not isinstance(vacua, bool):
        raise ContratoViolado("la bandera de frontera vacua no es booleana", valor=vacua)
    if formato == "recibo-de-composicion/2":
        sin_regla = [t.destino for t in tramos if not t.sha256_regla]
        if sin_regla:
            raise ContratoViolado("un recibo /2 declara la regla de cada tramo", nodos=sin_regla)
    elif any(t.sha256_regla for t in tramos):
        raise ContratoViolado("un recibo /1 no puede declarar reglas sin cambiar de formato")
    recibo = Recibo(tramos=tuple(tramos), frontera=frontera, frontera_vacua=vacua)
    publicado = datos.get("veredicto")
    if publicado is not None and publicado != recibo.veredicto.value:
        raise ContratoViolado(
            "el veredicto publicado no se sigue de los tramos",
            publicado=publicado,
            recalculado=recibo.veredicto.value,
        )
    return recibo


def _filas(crudas: object) -> Tuple[EntradaDeclarada, ...]:
    if not crudas:
        return ()
    if not isinstance(crudas, list):
        raise ContratoViolado("la pagina declarada no es una lista", valor=type(crudas))
    filas = []
    for cruda in crudas:
        if not isinstance(cruda, dict) or "ruta" not in cruda or "digest" not in cruda:
            raise ContratoViolado("la fila declarada no trae ruta y digest", valor=cruda)
        filas.append(
            EntradaDeclarada(
                ruta=str(cruda["ruta"]),
                h=Hash(algoritmo=ALGORITMO, digest=str(cruda["digest"])),
                motivo=str(cruda.get("motivo", "")),
            )
        )
    return tuple(filas)


def _pagina_de(
    declarada: str,
    pagina_origen: Tuple[EntradaDeclarada, ...],
    pagina_destino: Tuple[EntradaDeclarada, ...],
) -> Tuple[EntradaDeclarada, ...]:
    """La pagina contra la que el testigo dice haber sido probado.

    Si el recibo no la trae, el testigo no se puede recomprobar y se levanta. Es
    la unica respuesta que no inventa: el testigo es la mitad comprobable del
    recibo, y aceptarlo contra otra pagina lo convierte en una afirmacion del
    productor sobre un sujeto que ya no esta.
    """

    for filas in (pagina_destino, pagina_origen):
        if filas and digest_de_pagina(filas) == declarada:
            return filas
    raise ContratoViolado(
        "el testigo declara una pagina que el recibo no trae", digest=declarada[:12] or "vacio"
    )


def _testigos(
    crudos: object,
    pagina_origen: Tuple[EntradaDeclarada, ...],
    pagina_destino: Tuple[EntradaDeclarada, ...],
) -> Tuple[Testigo, ...]:
    """Reconstruye los testigos **contra las filas del propio recibo**.

    Un testigo que viaja como texto libre es una afirmacion del productor; uno
    que se rehace contra las filas que el recibo trae es una afirmacion
    comprobable. Se rehace: el vecino publicado tiene que ser el vecino que las
    filas dan.
    """

    if not crudos:
        return ()
    if not isinstance(crudos, list):
        raise ContratoViolado("los testigos no son una lista", valor=type(crudos))
    if not pagina_origen and not pagina_destino:
        raise ContratoViolado("un testigo sin pagina no se puede recomprobar")
    testigos = []
    for crudo in crudos:
        if not isinstance(crudo, dict):
            raise ContratoViolado("el testigo no es un objeto", valor=crudo)
        consulta = str(crudo.get("consulta", ""))
        try:
            estado = VeredictoDeAusencia(str(crudo.get("estado")))
        except ValueError:
            raise ContratoViolado("el testigo declara un estado desconocido", valor=crudo.get("estado")) from None
        declarada = str(crudo.get("digest_pagina", ""))
        filas = _pagina_de(declarada, pagina_origen, pagina_destino)
        indice: Dict[str, EntradaDeclarada] = {f.ruta: f for f in filas}
        anterior = crudo.get("anterior")
        siguiente = crudo.get("siguiente")
        for vecino, nombre in ((anterior, "anterior"), (siguiente, "siguiente")):
            if vecino is None:
                continue
            if str(vecino) not in indice:
                raise ContratoViolado(
                    "el testigo nombra un vecino que su pagina no tiene", vecino=str(vecino), lado=nombre
                )
        testigos.append(
            Testigo(
                consulta=consulta,
                estado=estado,
                posicion=int(crudo.get("posicion", 0)),  # type: ignore[arg-type]
                anterior=indice[str(anterior)] if anterior is not None else None,
                siguiente=indice[str(siguiente)] if siguiente is not None else None,
                digest_pagina=declarada,
            )
        )
    return tuple(testigos)


# ---------------------------------------------------------------------------
# Convergencia en DAG: k ramas que llegan al mismo nodo, y la salida que lo lee.
# ---------------------------------------------------------------------------

#: La forma del compuesto con convergencia. No reemplaza a
#: `recibo-de-composicion/1|2`: es otro objeto, con otra pregunta.
FORMATO_DAG = "recibo-dag/1"

#: Lo que el DAG no prueba, y por eso viaja en cada publicacion.
LIMITE_DAG = (
    "limite | comprueba que las k ramas y la salida hablan de la misma pagina; "
    "no que cada proveedor hiciera bien su trabajo"
)


class EstadoDeFrontera(str, Enum):
    """Los tres estados del empalme, con el tercero escrito aparte.

    `sin_medir` no es `rota`: una rama que no dejo pagina no cambio el objeto,
    simplemente no lo miro. Fundirlos es el falso verde que el anillo 4 ya
    prohibe para la cadena lineal.
    """

    CIERRA = "cierra"
    ROTA = "rota"
    SIN_MEDIR = "sin_medir"


@dataclass(frozen=True)
class FronteraDeRama:
    """El empalme de una rama —o de la salida— contra la pagina del nodo.

    `esperado` es el digest de la pagina que el nodo de convergencia declara;
    `leido` es el digest que la rama dejo (o que la salida leyo). La etiqueta
    nombra la rama, no el hallazgo: el hallazgo se publica al lado.
    """

    etiqueta: str
    estado: EstadoDeFrontera
    esperado: str
    leido: str

    def __post_init__(self) -> None:
        if not isinstance(self.etiqueta, str) or not self.etiqueta.strip():
            raise ContratoViolado("la frontera no nombra su rama", valor=self.etiqueta)
        for digest, nombre in ((self.esperado, "esperado"), (self.leido, "leido")):
            if digest and (
                len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
            ):
                raise ContratoViolado(
                    "el digest de la frontera no es un sha256", lado=nombre, valor=digest
                )
        calculado = (
            EstadoDeFrontera.SIN_MEDIR
            if not self.leido
            else EstadoDeFrontera.CIERRA
            if self.leido == self.esperado
            else EstadoDeFrontera.ROTA
        )
        if self.estado is not calculado:
            raise ContratoViolado(
                "el estado de la frontera no se sigue de sus digests",
                estado=self.estado.value,
                calculado=calculado.value,
            )

    @property
    def cierra(self) -> bool:
        return self.estado is EstadoDeFrontera.CIERRA


def _canonico(objeto: object) -> str:
    """JSON canonico para digests: sin espacios, con claves ordenadas.

    No usa `float` en ninguna parte: todo lo que entra son cadenas, enteros,
    booleanos, listas y objetos. Un numero de coma flotante haria que dos
    plataformas pudieran escribir el mismo objeto de dos maneras.
    """

    return _json.dumps(objeto, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _clave_de_rama(rama: "Recibo") -> Tuple[str, str, str]:
    """Orden canonico de las ramas: nodos primero, contenido completo despues.

    El contenido entra **entero** —tramos, paginas, testigos, reglas— para que
    dos ramas con el mismo origen y destino pero distinto camino no se confundan
    al ordenar ni al calcular el digest.
    """

    return (rama.origen, rama.destino, _canonico(a_dict(rama)))


def _etiquetas(ramas: Sequence["Recibo"]) -> Tuple[str, ...]:
    """`A->B`, y `A->B#2` cuando dos ramas comparten extremos.

    La numeracion sigue el orden canonico, no el de entrada: permutar las ramas
    no puede cambiar el nombre del hallazgo.
    """

    bases = ["%s->%s" % (rama.origen, rama.destino) for rama in ramas]
    cuentas: Dict[str, int] = {}
    for base in bases:
        cuentas[base] = cuentas.get(base, 0) + 1
    vistas: Dict[str, int] = {}
    etiquetas: List[str] = []
    for base in bases:
        if cuentas[base] == 1:
            etiquetas.append(base)
        else:
            vistas[base] = vistas.get(base, 0) + 1
            etiquetas.append("%s#%d" % (base, vistas[base]))
    return tuple(etiquetas)


@dataclass(frozen=True)
class ReciboDag:
    """k ramas que convergen en un nodo, mas la salida que ese nodo entrega.

    No es un `Recibo`: un `Recibo` exige que cada tramo toque al siguiente, y
    una convergencia no es una cadena. Es el objeto que dice **que todos los
    caminos hablan del mismo objeto en el nodo** o **cual dejo de hablar de el**.
    """

    nodo: str
    pagina: Tuple[EntradaDeclarada, ...]
    ramas: Tuple[Recibo, ...]
    fronteras: Tuple[FronteraDeRama, ...]
    salida: Optional[Recibo] = None
    frontera_salida: Optional[FronteraDeRama] = None
    #: La procedencia que el DAG hereda de sus fuentes externas. No es una
    #: pagina ni un veredicto: es el par `etiqueta -> digesto del recibo de
    #: origen`, ordenado y dentro del digest canonico. Un DAG sin fuentes
    #: externas no lo publica y su JSON queda byte a byte igual que antes.
    metadatos: Tuple[Tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if tuple(sorted(self.metadatos)) != self.metadatos:
            raise ContratoViolado("los metadatos no estan en orden canonico")
        claves: List[str] = []
        for clave, valor in self.metadatos:
            if not isinstance(clave, str) or not clave.strip():
                raise ContratoViolado("el metadato no declara clave", valor=clave)
            if not isinstance(valor, str):
                raise ContratoViolado("el metadato no declara valor", clave=clave)
            claves.append(clave)
        if len(set(claves)) != len(claves):
            raise ContratoViolado("un metadato se declara dos veces")
        if not isinstance(self.nodo, str) or not self.nodo.strip():
            raise ContratoViolado("el dag no declara nodo de convergencia", valor=self.nodo)
        if len(self.ramas) < 2:
            raise ContratoViolado(
                "un dag necesita al menos dos ramas", ramas=len(self.ramas)
            )
        if not self.pagina:
            raise ContratoViolado("el nodo de convergencia no declara pagina", nodo=self.nodo)
        esperado = digest_de_pagina(self.pagina)
        if len(self.fronteras) != len(self.ramas):
            raise ContratoViolado(
                "cada rama tiene su frontera",
                ramas=len(self.ramas),
                fronteras=len(self.fronteras),
            )
        for rama in self.ramas:
            if rama.destino != self.nodo:
                raise ContratoViolado(
                    "la rama no termina en el nodo de convergencia",
                    rama=rama.destino,
                    nodo=self.nodo,
                )
            if rama.origen == self.nodo:
                raise ContratoViolado(
                    "una rama de identidad no aporta un camino", nodo=self.nodo
                )
        if tuple(sorted(self.ramas, key=_clave_de_rama)) != self.ramas:
            raise ContratoViolado("las ramas no estan en orden canonico")
        canonicas = [_canonico(a_dict(rama)) for rama in self.ramas]
        if len(set(canonicas)) != len(canonicas):
            raise ContratoViolado("la misma rama cuenta dos veces")
        etiquetas = _etiquetas(self.ramas)
        for frontera, rama, etiqueta in zip(self.fronteras, self.ramas, etiquetas):
            if frontera.esperado != esperado:
                raise ContratoViolado(
                    "la frontera no espera la pagina del nodo", rama=frontera.etiqueta
                )
            if frontera.leido != rama.digest_destino:
                raise ContratoViolado(
                    "la frontera no lee lo que la rama dejo", rama=frontera.etiqueta
                )
            if frontera.etiqueta != etiqueta:
                raise ContratoViolado(
                    "la frontera no nombra su rama canonica",
                    publicado=frontera.etiqueta,
                    canonico=etiqueta,
                )
        if self.salida is None:
            if self.frontera_salida is not None:
                raise ContratoViolado("un dag sin salida no tiene frontera de salida")
        else:
            if self.salida.origen != self.nodo:
                raise ContratoViolado(
                    "la salida no empieza en el nodo de convergencia",
                    salida=self.salida.origen,
                    nodo=self.nodo,
                )
            if self.frontera_salida is None:
                raise ContratoViolado("la salida no declara su frontera")
            if self.frontera_salida.esperado != esperado:
                raise ContratoViolado("la salida no espera la pagina del nodo")
            if self.frontera_salida.leido != self.salida.digest_origen:
                raise ContratoViolado("la salida no lee lo que la frontera declara")

    @property
    def digest_consumidor(self) -> str:
        return digest_de_pagina(self.pagina)

    @property
    def conservado(self) -> bool:
        """La invariante: toda rama y la salida hablan de la misma pagina.

        `sin_medir` no conserva: no haber mirado una rama no es que la rama
        coincida. La conservacion es una afirmacion, no la ausencia de un rojo.
        """

        if any(frontera.estado is not EstadoDeFrontera.CIERRA for frontera in self.fronteras):
            return False
        if self.salida is not None and self.frontera_salida is not None:
            return self.frontera_salida.estado is EstadoDeFrontera.CIERRA
        return True

    @property
    def ramas_no_soportadas(self) -> Tuple[str, ...]:
        """Las ramas que no sostienen la convergencia, por su etiqueta canonica."""

        return tuple(
            frontera.etiqueta
            for frontera, rama in zip(self.fronteras, self.ramas)
            if not rama.sostiene or not frontera.cierra
        )

    @property
    def tramos_no_soportados(self) -> Tuple[str, ...]:
        """El hallazgo exacto: rama, y dentro de ella el tramo que la degrada.

        Cuando el defecto esta en el empalme se nombra la frontera; cuando esta
        dentro de la rama se nombra el primer tramo que alcanza el peor rango.
        Son dos sitios distintos y el arbitraje necesita saber cual es.
        """

        hallazgos: List[str] = []
        for frontera, rama in zip(self.fronteras, self.ramas):
            motivos: List[str] = []
            if not frontera.cierra:
                motivos.append("frontera:%s" % frontera.estado.value)
            if not rama.sostiene:
                degradado = rama.tramo_degradado
                if degradado is not None:
                    motivos.append(
                        "tramo:%s->%s:%s"
                        % (degradado.origen, degradado.destino, degradado.veredicto.value)
                    )
                elif rama.frontera is not None:
                    motivos.append("frontera interna rota")
                else:
                    motivos.append("veredicto:%s" % rama.veredicto.value)
            if motivos:
                hallazgos.append("%s | %s" % (frontera.etiqueta, " + ".join(motivos)))
        if self.salida is not None and self.frontera_salida is not None:
            motivos = []
            if not self.frontera_salida.cierra:
                motivos.append("frontera:%s" % self.frontera_salida.estado.value)
            if not self.salida.sostiene:
                degradado = self.salida.tramo_degradado
                if degradado is not None:
                    motivos.append(
                        "tramo:%s->%s:%s"
                        % (degradado.origen, degradado.destino, degradado.veredicto.value)
                    )
                else:
                    motivos.append("veredicto:%s" % self.salida.veredicto.value)
            if motivos:
                hallazgos.append(
                    "%s | %s" % (self.frontera_salida.etiqueta, " + ".join(motivos))
                )
        return tuple(hallazgos)

    @property
    def veredicto(self) -> VeredictoDeComposicion:
        peor = VeredictoDeComposicion.INTACTA

        def considerar(candidato: VeredictoDeComposicion) -> None:
            nonlocal peor
            if rango(candidato) > rango(peor):
                peor = candidato

        for frontera, rama in zip(self.fronteras, self.ramas):
            considerar(rama.veredicto)
            if frontera.estado is EstadoDeFrontera.ROTA:
                considerar(VeredictoDeComposicion.FRONTERA_ROTA)
            elif frontera.estado is EstadoDeFrontera.SIN_MEDIR:
                considerar(VeredictoDeComposicion.NO_MEDIDA)
        if self.salida is not None and self.frontera_salida is not None:
            considerar(self.salida.veredicto)
            if self.frontera_salida.estado is EstadoDeFrontera.ROTA:
                considerar(VeredictoDeComposicion.FRONTERA_ROTA)
            elif self.frontera_salida.estado is EstadoDeFrontera.SIN_MEDIR:
                considerar(VeredictoDeComposicion.NO_MEDIDA)
        return peor

    @property
    def sostiene(self) -> bool:
        return self.veredicto in SOSTIENEN and self.conservado

    def cadena(self) -> str:
        partes = ["%s->%s" % (rama.origen, self.nodo) for rama in self.ramas]
        if self.salida is not None:
            partes.append("%s->%s" % (self.nodo, self.salida.destino))
        return " + ".join(partes)

    def _cuerpo(self) -> Dict[str, object]:
        ramas = []
        for frontera, rama in zip(self.fronteras, self.ramas):
            ramas.append(
                {
                    "etiqueta": frontera.etiqueta,
                    "frontera": {
                        "estado": frontera.estado.value,
                        "esperado": frontera.esperado,
                        "leido": frontera.leido,
                    },
                    "recibo": a_dict(rama),
                }
            )
        salida = None
        if self.salida is not None and self.frontera_salida is not None:
            salida = {
                "frontera": {
                    "estado": self.frontera_salida.estado.value,
                    "esperado": self.frontera_salida.esperado,
                    "leido": self.frontera_salida.leido,
                },
                "recibo": a_dict(self.salida),
            }
        cuerpo: Dict[str, object] = {
            "formato": FORMATO_DAG,
            "nodo": self.nodo,
            "pagina": [_fila_dict(fila) for fila in self.pagina],
            "digest_consumidor": self.digest_consumidor,
            "veredicto": self.veredicto.value,
            "sostiene": self.sostiene,
            "conservado": self.conservado,
            "ramas": ramas,
            "salida": salida,
            "no_soportadas": list(self.ramas_no_soportadas),
            "tramos_no_soportados": list(self.tramos_no_soportados),
        }
        if self.metadatos:
            cuerpo["metadatos"] = {clave: valor for clave, valor in self.metadatos}
        return cuerpo

    def digest(self) -> str:
        """El digest canonico del DAG, independiente del orden de las ramas.

        Se calcula sobre el cuerpo entero —paginas, tramos, testigos, reglas y
        fronteras—, no sobre una lista de digests de destino: dos compuestos que
        solo coinciden en los extremos no son el mismo objeto.
        """

        return hashlib.sha256(_canonico(self._cuerpo()).encode("utf-8")).hexdigest()

    def lineas(self) -> List[str]:
        cierran = sum(1 for frontera in self.fronteras if frontera.cierra)
        salida = [
            "dag | %s | %d ramas | %d cierran | %d no soportan | salida %s"
            % (
                self.nodo,
                len(self.ramas),
                cierran,
                len(self.ramas_no_soportadas),
                self.salida.destino if self.salida is not None else "ninguna",
            ),
            "invariante | %s | digest consumidor %s"
            % ("conservada" if self.conservado else "no conservada", self.digest_consumidor[:12]),
        ]
        for frontera, rama in zip(self.fronteras, self.ramas):
            if not frontera.cierra:
                salida.append(
                    "frontera | %s | %s | esperado %s | leido %s"
                    % (
                        frontera.etiqueta,
                        frontera.estado.value,
                        frontera.esperado[:12] or "vacio",
                        frontera.leido[:12] or "vacio",
                    )
                )
            if not rama.sostiene:
                degradado = rama.tramo_degradado
                if degradado is not None:
                    salida.append(
                        "tramo no soportado | %s | %s -> %s | %s"
                        % (
                            frontera.etiqueta,
                            degradado.origen,
                            degradado.destino,
                            degradado.veredicto.value,
                        )
                    )
        if self.salida is not None and self.frontera_salida is not None:
            if not self.frontera_salida.cierra:
                salida.append(
                    "frontera | %s | %s | esperado %s | leido %s"
                    % (
                        self.frontera_salida.etiqueta,
                        self.frontera_salida.estado.value,
                        self.frontera_salida.esperado[:12] or "vacio",
                        self.frontera_salida.leido[:12] or "vacio",
                    )
                )
            if not self.salida.sostiene:
                degradado = self.salida.tramo_degradado
                if degradado is not None:
                    salida.append(
                        "tramo no soportado | %s | %s -> %s | %s"
                        % (
                            self.frontera_salida.etiqueta,
                            degradado.origen,
                            degradado.destino,
                            degradado.veredicto.value,
                        )
                    )
        salida.append("-> %s" % self.veredicto.value)
        return salida


def _frontera(etiqueta: str, esperado: str, leido: str) -> FronteraDeRama:
    estado = (
        EstadoDeFrontera.SIN_MEDIR
        if not leido
        else EstadoDeFrontera.CIERRA
        if leido == esperado
        else EstadoDeFrontera.ROTA
    )
    return FronteraDeRama(etiqueta=etiqueta, estado=estado, esperado=esperado, leido=leido)


def componer_dag(
    ramas: Sequence[Recibo],
    nodo: str,
    pagina: Sequence[EntradaDeclarada],
    salida: Optional[Recibo] = None,
    metadatos: Sequence[Tuple[str, str]] = (),
) -> ReciboDag:
    """Convergencia de `k >= 2` ramas en `nodo`, con la salida que lo lee.

    Cada rama tiene que terminar en `nodo`, y lo que dejo tiene que ser
    exactamente la pagina que el nodo declara. Si falta la pagina de una rama,
    el empalme esta `sin_medir`; si la rama dejo otra pagina, esta `rota` y se
    nombra. `salida`, cuando existe, empieza en `nodo` y su pagina de origen se
    mide contra la misma referencia.

    Levanta `ContratoViolado` solo por entradas invalidas: menos de dos ramas,
    una rama que no termina en el nodo, una rama de identidad que no aporta
    camino, o la misma rama contada dos veces. Un hallazgo —una rama que dejo
    otra pagina o que se degrado— **no** levanta: se publica.
    """

    if isinstance(ramas, Recibo) or not isinstance(ramas, Sequence):
        raise ContratoViolado("las ramas son una secuencia de recibos", valor=type(ramas))
    if len(ramas) < 2:
        raise ContratoViolado("un dag necesita al menos dos ramas", ramas=len(ramas))
    if not isinstance(nodo, str) or not nodo.strip():
        raise ContratoViolado("el dag no declara nodo de convergencia", valor=nodo)
    filas = tuple(pagina)
    if not filas:
        raise ContratoViolado("el nodo de convergencia no declara pagina", nodo=nodo)
    esperado = digest_de_pagina(filas)
    for rama in ramas:
        if not isinstance(rama, Recibo):
            raise ContratoViolado("solo se componen recibos", valor=type(rama))
        if rama.destino != nodo:
            raise ContratoViolado(
                "la rama no termina en el nodo de convergencia",
                rama=rama.destino,
                nodo=nodo,
            )
        if rama.origen == nodo:
            raise ContratoViolado("una rama de identidad no aporta un camino", nodo=nodo)
    canonicas = [_canonico(a_dict(rama)) for rama in ramas]
    if len(set(canonicas)) != len(canonicas):
        raise ContratoViolado(
            "la misma rama cuenta dos veces: dos copias no son dos caminos"
        )
    ordenadas = tuple(sorted(ramas, key=_clave_de_rama))
    etiquetas = _etiquetas(ordenadas)
    fronteras = tuple(
        _frontera(etiqueta, esperado, rama.digest_destino)
        for etiqueta, rama in zip(etiquetas, ordenadas)
    )
    frontera_salida = None
    if salida is not None:
        if not isinstance(salida, Recibo):
            raise ContratoViolado("la salida no es un recibo", valor=type(salida))
        if salida.origen != nodo:
            raise ContratoViolado(
                "la salida no empieza en el nodo de convergencia",
                salida=salida.origen,
                nodo=nodo,
            )
        frontera_salida = _frontera(
            "salida:%s->%s" % (salida.origen, salida.destino),
            esperado,
            salida.digest_origen,
        )
    return ReciboDag(
        nodo=nodo,
        pagina=filas,
        ramas=ordenadas,
        fronteras=fronteras,
        salida=salida,
        frontera_salida=frontera_salida,
        metadatos=tuple(sorted(metadatos)),
    )


def a_dict_dag(dag: ReciboDag) -> Dict[str, object]:
    """El DAG en JSON, con el digest canonico y el limite que lo acota.

    Las ramas salen en orden canonico, de modo que dos composiciones con las
    mismas ramas producen el mismo archivo aunque las reciban en otro orden.
    """

    cuerpo = dag._cuerpo()
    cuerpo["digest_dag"] = dag.digest()
    cuerpo["limite"] = LIMITE_DAG
    return cuerpo


def desde_dict_dag(datos: Dict[str, object]) -> ReciboDag:
    """Reconstruye y revalida un DAG leido de JSON.

    No acepta el digest publicado como entrada: lo recalcula de las ramas y la
    pagina, y exige que el documento entero coincida con la reconstruccion. Un
    JSON manipulado no se convierte en un DAG valido por la puerta de atras.
    """

    if not isinstance(datos, dict) or datos.get("formato") != FORMATO_DAG:
        raise ContratoViolado("el dag no declara el formato", valor=datos.get("formato"))
    nodo = datos.get("nodo")
    if not isinstance(nodo, str) or not nodo.strip():
        raise ContratoViolado("el dag no declara nodo de convergencia", valor=nodo)
    pagina = _filas(datos.get("pagina"))
    crudos = datos.get("ramas")
    if not isinstance(crudos, list) or len(crudos) < 2:
        raise ContratoViolado("el dag no trae al menos dos ramas")
    ramas: List[Recibo] = []
    for indice, crudo in enumerate(crudos):
        if not isinstance(crudo, dict) or "recibo" not in crudo:
            raise ContratoViolado("la rama %d no trae su recibo" % indice)
        ramas.append(desde_dict(crudo["recibo"]))
    salida_cruda = datos.get("salida")
    salida = None
    if salida_cruda is not None:
        if not isinstance(salida_cruda, dict) or "recibo" not in salida_cruda:
            raise ContratoViolado("la salida no trae su recibo")
        salida = desde_dict(salida_cruda["recibo"])
    crudos_meta = datos.get("metadatos", {})
    if crudos_meta is None:
        crudos_meta = {}
    if not isinstance(crudos_meta, dict):
        raise ContratoViolado("los metadatos no son un objeto")
    metadatos: List[Tuple[str, str]] = []
    for clave, valor in crudos_meta.items():
        if not isinstance(clave, str) or not isinstance(valor, str):
            raise ContratoViolado("los metadatos no son pares de cadenas", clave=clave)
        metadatos.append((clave, valor))
    recalculado = componer_dag(
        tuple(ramas), nodo, pagina, salida, metadatos=tuple(sorted(metadatos))
    )
    if datos != a_dict_dag(recalculado):
        raise ContratoViolado(
            "el dag publicado no se sigue de sus ramas",
            publicado=datos.get("digest_dag"),
            recalculado=recalculado.digest(),
        )
    return recalculado


# ---------------------------------------------------------------------------
# La red multi-etapa: etapas que se alimentan y un linaje que no se cuenta dos veces.
# ---------------------------------------------------------------------------

#: La forma del compuesto cuando varias convergencias se encadenan. No
#: reemplaza a `recibo-dag/1`: una red es otro objeto, con otra pregunta.
FORMATO_RED = "recibo-red/1"

#: Lo que la red no prueba, y por eso viaja en cada publicacion.
LIMITE_RED = (
    "limite | comprueba que cada etapa conserva su pagina, que el borde entre "
    "etapas lee lo que la etapa anterior declaro y que cada fuente raiz se "
    "cuenta una vez; no prueba que ninguna transformacion fuera la correcta"
)


@dataclass(frozen=True)
class FronteraDeEtapa:
    """El borde interno: lo que la etapa de arriba declaro y la de abajo leyo.

    No es una frontera de rama. Ahi un nodo declara una pagina y cada rama la
    deja; aqui una etapa **entera** declara una pagina y la rama de la etapa
    siguiente la lee. El estado se sigue de los dos digests, nunca se declara.
    """

    etiqueta: str
    origen: str
    destino: str
    estado: EstadoDeFrontera
    esperado: str
    leido: str

    def __post_init__(self) -> None:
        if not isinstance(self.etiqueta, str) or not self.etiqueta.strip():
            raise ContratoViolado(
                "la frontera de etapa no nombra su rama", valor=self.etiqueta
            )
        for nodo, nombre in ((self.origen, "origen"), (self.destino, "destino")):
            if not isinstance(nodo, str) or not nodo.strip():
                raise ContratoViolado(
                    "la frontera de etapa no declara nodo", lado=nombre, valor=nodo
                )
        for digest, nombre in ((self.esperado, "esperado"), (self.leido, "leido")):
            if digest and (
                len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
            ):
                raise ContratoViolado(
                    "el digest de la frontera de etapa no es un sha256",
                    lado=nombre,
                    valor=digest,
                )
        calculado = (
            EstadoDeFrontera.SIN_MEDIR
            if not self.leido
            else EstadoDeFrontera.CIERRA
            if self.leido == self.esperado
            else EstadoDeFrontera.ROTA
        )
        if self.estado is not calculado:
            raise ContratoViolado(
                "el estado de la frontera de etapa no se sigue de sus digests",
                estado=self.estado.value,
                calculado=calculado.value,
            )

    @property
    def cierra(self) -> bool:
        return self.estado is EstadoDeFrontera.CIERRA


def _cantidad(valor: object, campo: str) -> int:
    """Un caudal es un entero no negativo: ni `float`, ni `bool`, ni signo."""

    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise ContratoViolado(
            "el caudal no declara un entero no negativo", campo=campo, valor=valor
        )
    return valor


@dataclass(frozen=True)
class CaudalDeRama:
    """Lo que una rama activa declaro entregar y lo que entrego, en enteros.

    `declarado` y `entregado` no se normalizan ni se redondean: si una rama
    declaro 60 y entrego 55, el objeto publica `delta = -5`. La aritmetica es
    exacta (`int`) porque una merma de media unidad no es una merma.
    """

    etiqueta: str
    cantidad_declarada: int
    cantidad_entregada: int

    def __post_init__(self) -> None:
        if not isinstance(self.etiqueta, str) or not self.etiqueta.strip():
            raise ContratoViolado("el caudal no nombra su rama", valor=self.etiqueta)
        _cantidad(self.cantidad_declarada, "cantidad_declarada")
        _cantidad(self.cantidad_entregada, "cantidad_entregada")

    @property
    def delta(self) -> int:
        return self.cantidad_entregada - self.cantidad_declarada

    @property
    def conserva(self) -> bool:
        return self.delta == 0


@dataclass(frozen=True)
class FlujoDeRed:
    """La particion cuantitativa del nodo final: una rama activa por borde.

    `declarado` y `entregado` se suman; no se esconden. Una particion que
    entrega de menos publica la merma exacta (`delta_flujo < 0`) y una que
    entrega de mas publica inflacion fantasma (`delta_flujo > 0`). `cierra`
    exige las dos cosas: que la suma cuadre y que ninguna rama haya sido
    sustituida por otra. Un total correcto con una rama de menos y otra de mas
    no es la particion declarada aunque su suma coincida.
    """

    ramas: Tuple[CaudalDeRama, ...]

    def __post_init__(self) -> None:
        if not self.ramas:
            raise ContratoViolado("el flujo no declara ramas activas")
        etiquetas = tuple(rama.etiqueta for rama in self.ramas)
        if len(set(etiquetas)) != len(etiquetas):
            raise ContratoViolado("el flujo repite una rama")
        # El orden de las ramas se importa, no se confia: el digest no puede
        # depender de como las escribio quien armo la particion.
        object.__setattr__(self, "ramas", tuple(sorted(self.ramas, key=lambda r: r.etiqueta)))

    @property
    def cantidad_declarada(self) -> int:
        return sum(rama.cantidad_declarada for rama in self.ramas)

    @property
    def cantidad_entregada(self) -> int:
        return sum(rama.cantidad_entregada for rama in self.ramas)

    @property
    def delta_flujo(self) -> int:
        return self.cantidad_entregada - self.cantidad_declarada

    @property
    def cierra(self) -> bool:
        return self.delta_flujo == 0 and all(rama.conserva for rama in self.ramas)


def _texto(valor: object, campo: str) -> str:
    """Una etiqueta de flujo es texto no vacio; los actores pueden faltar."""

    if not isinstance(valor, str):
        raise ContratoViolado("el flujo tipado no declara texto", campo=campo, valor=valor)
    if campo != "actor" and not valor.strip():
        raise ContratoViolado("el flujo tipado no nombra su %s" % campo, valor=valor)
    return valor.strip()


@dataclass(frozen=True)
class PartidaTipada:
    """La cantidad de un SKU en una unidad, sobre un borde concreto.

    La fibra `(sku, unidad)` no es decoracion: `5` piezas de `SKU-A` y `5`
    piezas de `SKU-B` no se compensan, porque pertenecen a sumandos distintos
    de `C_1`. `unidad` se normaliza a minusculas y sin espacios porque `Caja` y
    `caja` son la misma unidad; el SKU conserva su caja.

    `actor_declarante` y `actor_receptor` son procedencia de la medicion, no
    parte de la aritmetica. Faltar no es mentir: se publica la cadena vacia.
    """

    etiqueta: str
    sku: str
    unidad: str
    cantidad_declarada: int
    cantidad_entregada: int
    actor_declarante: str = ""
    actor_receptor: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "etiqueta", _texto(self.etiqueta, "etiqueta"))
        object.__setattr__(self, "sku", _texto(self.sku, "sku"))
        object.__setattr__(self, "unidad", _texto(self.unidad, "unidad").lower())
        object.__setattr__(
            self, "actor_declarante", _texto(self.actor_declarante, "actor")
        )
        object.__setattr__(self, "actor_receptor", _texto(self.actor_receptor, "actor"))
        _cantidad(self.cantidad_declarada, "cantidad_declarada")
        _cantidad(self.cantidad_entregada, "cantidad_entregada")

    @property
    def delta(self) -> int:
        return self.cantidad_entregada - self.cantidad_declarada

    @property
    def conserva(self) -> bool:
        return self.delta == 0

    @property
    def tipo(self) -> Tuple[str, str]:
        return (self.sku, self.unidad)


@dataclass(frozen=True)
class ConversionUnidad:
    """Una regla exacta entre dos unidades del mismo SKU.

    `1 unidad_origen = factor_entero unidad_destino`. El factor es un entero
    positivo, no un `float`: la conversion se multiplica y se comprueba, no se
    redondea. La unidad se canoniza a minusculas y sin espacios; el SKU
    conserva su caja. Una regla que une una unidad consigo misma es un ciclo
    trivial y se rechaza.
    """

    sku: str
    unidad_origen: str
    unidad_destino: str
    factor_entero: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "sku", _texto(self.sku, "sku"))
        object.__setattr__(
            self, "unidad_origen", _texto(self.unidad_origen, "unidad").lower()
        )
        object.__setattr__(
            self, "unidad_destino", _texto(self.unidad_destino, "unidad").lower()
        )
        if isinstance(self.factor_entero, bool) or not isinstance(
            self.factor_entero, int
        ):
            raise ContratoViolado(
                "el factor de conversion no es un entero", valor=self.factor_entero
            )
        if self.factor_entero <= 0:
            raise ContratoViolado(
                "el factor de conversion no es positivo", valor=self.factor_entero
            )
        if self.unidad_origen == self.unidad_destino:
            raise ContratoViolado(
                "la conversion une una unidad consigo misma", unidad=self.unidad_origen
            )


def _grafos_de_conversion(
    conversiones: Sequence[ConversionUnidad],
) -> Dict[str, Dict[str, Tuple[str, int]]]:
    """Valida las reglas y las agrupa por SKU como `origen -> (destino, factor)`.

    Cada unidad de origen tiene a lo sumo una salida: dos destinos para la
    misma unidad serian dos conversiones incompatibles. Un ciclo se rechaza
    antes de usarlo, aunque sus factores sean enteros positivos.
    """

    grafos: Dict[str, Dict[str, Tuple[str, int]]] = {}
    for conversion in conversiones:
        if not isinstance(conversion, ConversionUnidad):
            raise ContratoViolado(
                "la conversion no es una regla de unidad", valor=type(conversion)
            )
        grafo = grafos.setdefault(conversion.sku, {})
        if conversion.unidad_origen in grafo:
            raise ContratoViolado(
                "el SKU declara dos conversiones para la misma unidad",
                sku=conversion.sku,
                unidad=conversion.unidad_origen,
            )
        grafo[conversion.unidad_origen] = (
            conversion.unidad_destino,
            conversion.factor_entero,
        )
    for sku, grafo in grafos.items():
        for inicio in grafo:
            vistas = set()
            actual = inicio
            while actual in grafo:
                if actual in vistas:
                    raise ContratoViolado(
                        "las conversiones forman un ciclo", sku=sku, unidad=actual
                    )
                vistas.add(actual)
                actual = grafo[actual][0]
    return grafos


def _normalizar_partidas(
    partidas: Sequence[PartidaTipada],
    grafos: Dict[str, Dict[str, Tuple[str, int]]],
) -> Tuple[PartidaTipada, ...]:
    """Lleva cada partida a la unidad terminal que declaran sus conversiones.

    Sin reglas para un SKU, la unidad no se toca y dos unidades distintas del
    mismo SKU siguen siendo una obstruccion. Con reglas, todos los caminos del
    SKU tienen que terminar en la misma unidad canonica; si terminan en dos, la
    red no sabe cual manda y se rechaza. La multiplicacion es entera y exacta.
    """

    if not grafos:
        return tuple(partidas)
    normalizadas: List[PartidaTipada] = []
    canonicas: Dict[str, str] = {}
    for partida in partidas:
        grafo = grafos.get(partida.sku)
        if not grafo:
            previa = canonicas.setdefault(partida.sku, partida.unidad)
            if previa != partida.unidad:
                raise ContratoViolado(
                    "el mismo SKU declara dos unidades incompatibles",
                    sku=partida.sku,
                    unidades=sorted({previa, partida.unidad}),
                )
            normalizadas.append(partida)
            continue
        actual = partida.unidad
        factor = 1
        vistas = set()
        while actual in grafo:
            if actual in vistas:
                raise ContratoViolado(
                    "las conversiones forman un ciclo", sku=partida.sku, unidad=actual
                )
            vistas.add(actual)
            destino, multiplicador = grafo[actual]
            factor *= multiplicador
            actual = destino
        previa = canonicas.setdefault(partida.sku, actual)
        if previa != actual:
            raise ContratoViolado(
                "las conversiones no determinan una unidad canonica",
                sku=partida.sku,
                unidades=sorted({previa, actual}),
            )
        if factor == 1 and actual == partida.unidad:
            normalizadas.append(partida)
        else:
            normalizadas.append(
                PartidaTipada(
                    etiqueta=partida.etiqueta,
                    sku=partida.sku,
                    unidad=actual,
                    cantidad_declarada=partida.cantidad_declarada * factor,
                    cantidad_entregada=partida.cantidad_entregada * factor,
                    actor_declarante=partida.actor_declarante,
                    actor_receptor=partida.actor_receptor,
                )
            )
    return tuple(normalizadas)


@dataclass(frozen=True)
class EmpaqueDeArista:
    """El empaque heterogeneo de un borde ciego: `factor_entero` por bulto.

    Un mismo SKU puede viajar en bultos distintos por ramas distintas: 12
    piezas por caja en `A->V` y 10 por caja en `U->V`. La arista ciega entonces
    no transporta piezas sueltas sino bultos, y el balance del vertice es una
    combinacion no negativa de los factores, no un multiplo de un unico
    divisor. `factor_entero` es terminal-units por bulto y debe ser positivo.
    """

    etiqueta: str
    sku: str
    unidad: str
    factor_entero: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "etiqueta", _texto(self.etiqueta, "etiqueta"))
        object.__setattr__(self, "sku", _texto(self.sku, "sku"))
        object.__setattr__(self, "unidad", _texto(self.unidad, "unidad").lower())
        if isinstance(self.factor_entero, bool) or not isinstance(
            self.factor_entero, int
        ):
            raise ContratoViolado(
                "el factor del empaque no es un entero", valor=self.factor_entero
            )
        if self.factor_entero <= 0:
            raise ContratoViolado(
                "el factor del empaque no es positivo", valor=self.factor_entero
            )


@dataclass(frozen=True)
class CapacidadDeArista:
    """Una banda entera para el caudal de un borde ciego, en bultos.

    Sin techo el corte puede ser `[minimo, inf)`. Con `capacidad_maxima` el
    simplex acota la variable y publica una banda finita; si el techo hace
    imposible el balance, el corte se declara con `obstruccion_de_capacidad`
    en vez de fingir una banda. La capacidad es un entero positivo y se aplica
    a la variable del corte (bultos si hay empaque, unidades terminales si no).

    `capacidad_minima` es el piso declarado `l_e`; un borde puede tener solo
    piso (sin techo), solo techo, o ambos. El piso no puede superar al techo y
    al menos una de las dos cotas tiene que existir: una capacidad que no
    acota nada no es una capacidad.
    """

    etiqueta: str
    sku: str
    unidad: str
    capacidad_maxima: Optional[int] = None
    capacidad_minima: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "etiqueta", _texto(self.etiqueta, "etiqueta"))
        object.__setattr__(self, "sku", _texto(self.sku, "sku"))
        object.__setattr__(self, "unidad", _texto(self.unidad, "unidad").lower())
        if isinstance(self.capacidad_minima, bool) or not isinstance(
            self.capacidad_minima, int
        ):
            raise ContratoViolado(
                "el piso de capacidad no es un entero", valor=self.capacidad_minima
            )
        if self.capacidad_minima < 0:
            raise ContratoViolado(
                "el piso de capacidad es negativo", valor=self.capacidad_minima
            )
        if self.capacidad_maxima is not None:
            if isinstance(self.capacidad_maxima, bool) or not isinstance(
                self.capacidad_maxima, int
            ):
                raise ContratoViolado(
                    "la capacidad no es un entero", valor=self.capacidad_maxima
                )
            if self.capacidad_maxima <= 0:
                raise ContratoViolado(
                    "la capacidad no es positiva", valor=self.capacidad_maxima
                )
            if self.capacidad_minima > self.capacidad_maxima:
                raise ContratoViolado(
                    "el piso de capacidad supera el techo",
                    minimo=self.capacidad_minima,
                    maximo=self.capacidad_maxima,
                )
        elif self.capacidad_minima == 0:
            raise ContratoViolado(
                "la capacidad no declara ni piso ni techo", valor=self.etiqueta
            )


@dataclass(frozen=True)
class PesoDeArista:
    """El peso entero de un borde ciego en un objetivo declarado.

    Un objetivo no es una medicion: es una eleccion del auditor. El peso puede
    ser cualquier entero (positivo, cero o negativo) y se escribe por borde,
    igual que un empaque o una capacidad, para que el digest no dependa del
    orden en que se declaro.
    """

    etiqueta: str
    sku: str
    unidad: str
    peso: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "etiqueta", _texto(self.etiqueta, "etiqueta"))
        object.__setattr__(self, "sku", _texto(self.sku, "sku"))
        object.__setattr__(self, "unidad", _texto(self.unidad, "unidad").lower())
        if isinstance(self.peso, bool) or not isinstance(self.peso, int):
            raise ContratoViolado(
                "el peso de la arista no es un entero", valor=self.peso
            )


@dataclass(frozen=True)
class ObjetivoDeAristas:
    """Un objetivo lineal entero sobre los bordes ciegos de una red.

    `sentido` dice si el auditor minimiza o maximiza `sum w_e x_e`. Los pesos
    viven en un diccionario declarado (`pesos_arista`) porque un borde sin peso
    pesa cero: no se inventa una variable que la red no tiene. El objetivo no
    altera la conservacion por si mismo; solo permite medir la brecha entre el
    optimo racional y el entero (anillo 14b).
    """

    sentido: str
    pesos: Tuple[Tuple[str, int], ...]

    def __post_init__(self) -> None:
        sentido = _texto(self.sentido, "sentido")
        if sentido not in ("minimizar", "maximizar"):
            raise ContratoViolado(
                "el sentido del objetivo no es minimizar ni maximizar", valor=sentido
            )
        object.__setattr__(self, "sentido", sentido)
        pares: List[Tuple[str, int]] = []
        for par in self.pesos:
            if not isinstance(par, (tuple, list)) or len(par) != 2:
                raise ContratoViolado(
                    "el peso del objetivo no es un par etiqueta/peso", valor=par
                )
            etiqueta, peso = par
            if not isinstance(etiqueta, str) or not etiqueta.strip():
                raise ContratoViolado(
                    "el objetivo no nombra el borde de un peso", valor=etiqueta
                )
            if isinstance(peso, bool) or not isinstance(peso, int):
                raise ContratoViolado(
                    "el peso del objetivo no es un entero", valor=peso
                )
            pares.append((etiqueta.strip(), int(peso)))
        if not pares:
            raise ContratoViolado("el objetivo no declara ningun peso")
        etiquetas = [etiqueta for etiqueta, _peso in pares]
        if len(set(etiquetas)) != len(etiquetas):
            raise ContratoViolado("el objetivo repite un borde")
        pares.sort()
        object.__setattr__(self, "pesos", tuple(pares))

    @property
    def mapa(self) -> Dict[str, int]:
        return dict(self.pesos)


@dataclass(frozen=True)
class RestriccionCompartida:
    """Una capacidad que liga varios bordes ciegos de una misma fibra.

    Una capacidad de arista acota una variable; una restriccion compartida
    acota una **combinacion** `c . x <= capacidad` de varias aristas del mismo
    `(sku, unidad)`, por ejemplo el volumen total de un empaque que viaja en
    dos cajas. No es un techo por borde: dos caudales individualmente validos
    pueden violarla juntos. `coeficientes` es entero positivo y se ordena con
    `bordes` para que el digest no dependa de como se escribio.
    """

    etiqueta: str
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    coeficientes: Tuple[int, ...]
    capacidad: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "etiqueta", _texto(self.etiqueta, "etiqueta"))
        object.__setattr__(self, "sku", _texto(self.sku, "sku"))
        object.__setattr__(self, "unidad", _texto(self.unidad, "unidad").lower())
        bordes = tuple(self.bordes)
        coeficientes = tuple(self.coeficientes)
        if not bordes:
            raise ContratoViolado(
                "la restriccion compartida no liga ningun borde", valor=self.etiqueta
            )
        if len(coeficientes) != len(bordes):
            raise ContratoViolado(
                "la restriccion compartida no tiene un coeficiente por borde",
                bordes=len(bordes),
                coeficientes=len(coeficientes),
            )
        for borde in bordes:
            if not isinstance(borde, str) or not borde.strip():
                raise ContratoViolado(
                    "la restriccion compartida no nombra un borde", valor=borde
                )
        if len(set(bordes)) != len(bordes):
            raise ContratoViolado(
                "la restriccion compartida repite un borde", valor=self.etiqueta
            )
        for coeficiente in coeficientes:
            if isinstance(coeficiente, bool) or not isinstance(coeficiente, int):
                raise ContratoViolado(
                    "el coeficiente compartido no es un entero", valor=coeficiente
                )
            if coeficiente <= 0:
                raise ContratoViolado(
                    "el coeficiente compartido no es positivo", valor=coeficiente
                )
        if isinstance(self.capacidad, bool) or not isinstance(self.capacidad, int):
            raise ContratoViolado(
                "la capacidad compartida no es un entero", valor=self.capacidad
            )
        if self.capacidad < 0:
            raise ContratoViolado(
                "la capacidad compartida es negativa", valor=self.capacidad
            )
        pares = sorted(zip(bordes, coeficientes))
        object.__setattr__(self, "bordes", tuple(borde for borde, _ in pares))
        object.__setattr__(
            self, "coeficientes", tuple(coeficiente for _, coeficiente in pares)
        )


def _clave_de_restriccion(
    restriccion: RestriccionCompartida,
) -> Tuple[str, str, str, Tuple[str, ...], Tuple[int, ...], int]:
    return (
        restriccion.etiqueta,
        restriccion.sku,
        restriccion.unidad,
        restriccion.bordes,
        restriccion.coeficientes,
        restriccion.capacidad,
    )


def _clave_de_empaque(empaque: EmpaqueDeArista) -> Tuple[str, str, str, int]:
    return (empaque.etiqueta, empaque.sku, empaque.unidad, empaque.factor_entero)


def _clave_de_capacidad(
    capacidad: CapacidadDeArista,
) -> Tuple[str, str, str, int, int]:
    return (
        capacidad.etiqueta,
        capacidad.sku,
        capacidad.unidad,
        -1 if capacidad.capacidad_maxima is None else capacidad.capacidad_maxima,
        capacidad.capacidad_minima,
    )


@dataclass(frozen=True)
class PonderacionDeVertice:
    """Peso entero positivo de la fila de un vertice en la reparacion L1.

    La reparacion del anillo 14 mide `sum_i |(M x - b)_i|`: cada vertice pesa
    lo mismo. El anillo 15 permite declarar `w_i >= 1` por vertice para que un
    desbalance operativamente caro cueste mas en la enmienda. Un peso cero no
    tiene sentido (borraria la fila de la medida) y un peso negativo haria que
    empeorar una fila bajara el costo; ambos levantan `ContratoViolado`.
    """

    etiqueta: str
    peso: int

    def __post_init__(self) -> None:
        if not isinstance(self.etiqueta, str) or not self.etiqueta.strip():
            raise ContratoViolado(
                "la ponderacion no nombra su vertice", valor=self.etiqueta
            )
        if self.etiqueta != self.etiqueta.strip():
            raise ContratoViolado(
                "el vertice de la ponderacion no esta canonizado",
                valor=self.etiqueta,
            )
        if (
            isinstance(self.peso, bool)
            or not isinstance(self.peso, int)
            or self.peso < 1
        ):
            raise ContratoViolado(
                "el peso de la reparacion no es un entero positivo",
                valor=self.peso,
            )


@dataclass(frozen=True)
class PerturbacionDeclarada:
    """Una perturbacion direccional del balance de un vertice (anillo 15b).

    `direccion` multiplica el paso entero `t >= 0` que se suma al termino
    independiente de la fila `vertice`: `b_i(t) = b_i + t * direccion`. El
    radio de estabilidad es el mayor `t` que conserva algun plan entero. Una
    direccion cero no perturba nada y se rechaza; el signo si importa.
    """

    vertice: str
    direccion: int

    def __post_init__(self) -> None:
        if not isinstance(self.vertice, str) or not self.vertice.strip():
            raise ContratoViolado(
                "la perturbacion no nombra su vertice", valor=self.vertice
            )
        if self.vertice != self.vertice.strip():
            raise ContratoViolado(
                "el vertice de la perturbacion no esta canonizado",
                valor=self.vertice,
            )
        if (
            isinstance(self.direccion, bool)
            or not isinstance(self.direccion, int)
            or self.direccion == 0
        ):
            raise ContratoViolado(
                "la direccion de la perturbacion no es un entero no nulo",
                valor=self.direccion,
            )


@dataclass(frozen=True)
class PerturbacionBidireccional:
    """Dos perturbaciones direccionales que se aplican a la vez (anillo 16b).

    Cada componente es una `PerturbacionDeclarada`; el par se evalua en la
    misma caja con `b += t1 * primera + t2 * segunda`. No se exige que los
    vertices difieran: dos direcciones opuestas sobre la misma fila cancelan
    el desplazamiento y el par sigue siendo una pregunta legitima. Lo que no
    se admite es repetir el mismo par, porque duplicaria el mismo radio.
    """

    primera: PerturbacionDeclarada
    segunda: PerturbacionDeclarada

    def __post_init__(self) -> None:
        if not isinstance(self.primera, PerturbacionDeclarada) or not isinstance(
            self.segunda, PerturbacionDeclarada
        ):
            raise ContratoViolado(
                "la perturbacion bidireccional no declara dos perturbaciones",
                valor=(type(self.primera), type(self.segunda)),
            )
        if self.primera == self.segunda:
            raise ContratoViolado(
                "la perturbacion bidireccional repite el mismo desplazamiento"
            )


@dataclass(frozen=True)
class PerturbacionCapacidadBalance:
    """Una perturbacion conjunta de capacidad y balance (anillo 17b).

    El eje de balance desplaza el termino independiente de la fila `vertice`:
    `b_i(t) = b_i + t * delta_balance`. El eje de capacidad recorta la cota
    superior del borde `borde`: `u_j(s) = u_j - s * delta_capacidad`. Los dos
    pasos se evaluan sobre la malla `[0, limite_capacidad] x [0, limite_balance]`.

    `delta_balance` no puede ser cero (no perturbaria nada) y
    `delta_capacidad` es un entero positivo: recortar capacidad es restar, no
    sumar. Un borde que no pertenece al corte o un vertice que no esta en el
    se ignoran al publicar, igual que en los anillos 15 y 16.
    """

    vertice: str
    borde: str
    delta_balance: int
    delta_capacidad: int
    limite_balance: int
    limite_capacidad: int
    #: Anillo 18b: publica el costo exacto por celda. Apagado por defecto:
    #: sin el, la malla conserva el cuerpo del anillo 17 byte a byte.
    detalle_celdas: bool = False
    #: Anillo 19b: publica la curvatura mixta discreta de la malla y la
    #: frontera de Pareto entera. Exige el detalle de celdas; apagado por
    #: defecto, la malla conserva su cuerpo anterior.
    geometria_malla: bool = False
    #: Anillo 20b: publica la energia discreta de la malla (curvatura
    #: acumulada, identidad telescopica y excedentes). Exige la geometria y,
    #: por tanto, el detalle de celdas; apagado por defecto.
    energia_malla: bool = False
    #: Anillo 21b: publica el regimen global de curvatura y los saltos de la
    #: frontera de Pareto. Exige la energia de malla; apagado por defecto.
    regimen_malla: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.detalle_celdas, bool):
            raise ContratoViolado(
                "la activacion del detalle de celdas no es un booleano",
                valor=self.detalle_celdas,
            )
        if not isinstance(self.geometria_malla, bool):
            raise ContratoViolado(
                "la activacion de la geometria de malla no es un booleano",
                valor=self.geometria_malla,
            )
        if not isinstance(self.energia_malla, bool):
            raise ContratoViolado(
                "la activacion de la energia de malla no es un booleano",
                valor=self.energia_malla,
            )
        if not isinstance(self.regimen_malla, bool):
            raise ContratoViolado(
                "la activacion del regimen de malla no es un booleano",
                valor=self.regimen_malla,
            )
        if self.geometria_malla and not self.detalle_celdas:
            raise ContratoViolado(
                "la geometria de malla exige el detalle de celdas"
            )
        if self.energia_malla and not self.geometria_malla:
            raise ContratoViolado(
                "la energia de malla exige la geometria de malla"
            )
        if self.regimen_malla and not self.energia_malla:
            raise ContratoViolado(
                "el regimen de malla exige la energia de malla"
            )
        for nombre, valor in (("vertice", self.vertice), ("borde", self.borde)):
            if not isinstance(valor, str) or not valor.strip():
                raise ContratoViolado(
                    "la perturbacion capacidad-balance no nombra su %s" % nombre,
                    valor=valor,
                )
            if valor != valor.strip():
                raise ContratoViolado(
                    "el %s de la perturbacion capacidad-balance no esta canonizado"
                    % nombre,
                    valor=valor,
                )
        if (
            isinstance(self.delta_balance, bool)
            or not isinstance(self.delta_balance, int)
            or self.delta_balance == 0
        ):
            raise ContratoViolado(
                "el delta de balance no es un entero no nulo",
                valor=self.delta_balance,
            )
        if (
            isinstance(self.delta_capacidad, bool)
            or not isinstance(self.delta_capacidad, int)
            or self.delta_capacidad < 1
        ):
            raise ContratoViolado(
                "el delta de capacidad no es un entero positivo",
                valor=self.delta_capacidad,
            )
        for nombre, valor in (
            ("limite_balance", self.limite_balance),
            ("limite_capacidad", self.limite_capacidad),
        ):
            if (
                isinstance(valor, bool)
                or not isinstance(valor, int)
                or valor < 0
            ):
                raise ContratoViolado(
                    "el %s de la malla no es un entero no negativo" % nombre,
                    valor=valor,
                )


@dataclass(frozen=True)
class FlujoTipado:
    """El caudal descompuesto por `(sku, unidad)`: una fibra, no un promedio.

    `cierra` exige que **cada partida** cierre. Publicar un total escalar en
    cero mientras `SKU-A` pierde 5 y `SKU-B` gana 5 es exactamente el falso
    verde que este anillo impide: los dos deltas viajan por separado y el
    veredicto queda en `frontera_rota`.

    Sin `conversiones`, un SKU no puede aparecer con dos unidades: la mezcla se
    rechaza como obstruccion. Con `conversiones`, cada partida se lleva a la
    unidad terminal declarada por multiplicacion entera exacta; dos terminales
    para el mismo SKU siguen siendo una obstruccion.
    """

    partidas: Tuple[PartidaTipada, ...]
    conversiones: Tuple[ConversionUnidad, ...] = ()
    empaques: Tuple[EmpaqueDeArista, ...] = ()
    capacidades: Tuple[CapacidadDeArista, ...] = ()
    restricciones_compartidas: Tuple[RestriccionCompartida, ...] = ()
    objetivo: Optional[ObjetivoDeAristas] = None
    #: Anillo 15a: peso entero positivo de la fila de un vertice en la
    #: reparacion L1 ponderada. Vacio conserva la reparacion del anillo 14.
    ponderaciones: Tuple[PonderacionDeVertice, ...] = ()
    #: Anillo 15b: perturbaciones direccionales del balance de un vertice.
    #: Vacio conserva el cuerpo de los anillos 5 a 14 byte a byte.
    perturbaciones: Tuple[PerturbacionDeclarada, ...] = ()
    #: Anillo 16a: busca una cota dual entera multicelda para la reparacion
    #: ponderada. Apagado por defecto: sin el, el certificado conserva el
    #: metodo del anillo 15.
    dual_entero: bool = False
    #: Anillo 16b: pares de perturbaciones aplicadas juntas. Vacio conserva
    #: el radio direccional del anillo 15 sin publicar interferencia.
    perturbaciones_acopladas: Tuple[PerturbacionBidireccional, ...] = ()
    #: Anillo 17a: busca la cota exacta de la clausura de Chvatal-Gomory de una
    #: fila. Independiente de `dual_entero`: sin el, el certificado conserva el
    #: metodo del anillo 16.
    dual_cg: bool = False
    #: Anillo 17b: perturbaciones conjuntas de capacidad y balance. Vacio
    #: conserva el cuerpo del anillo 16 sin publicar malla.
    perturbaciones_capacidad_balance: Tuple[PerturbacionCapacidadBalance, ...] = ()
    #: Anillo 18a: busca la cota fuerte de una pareja de filas. Apagado por
    #: defecto: sin el, el certificado conserva el metodo del anillo 17.
    dualidad_fuerte: bool = False
    #: Anillo 18c: descompone el defecto de las perturbaciones declaradas con
    #: la transformada de Mobius. Apagado por defecto.
    descomposicion_mobius: bool = False
    #: Anillo 19a: busca la cota fuerte de rango 2 sobre una particion de las
    #: filas en dos grupos. Apagado por defecto: sin el, el certificado
    #: conserva el metodo del anillo 18.
    dualidad_fuerte_rango2: bool = False
    #: Anillo 20a: certifica el menor rango de Chvatal-Gomory que cierra la
    #: distancia. Apagado por defecto: sin el, el certificado conserva el
    #: metodo de los anillos 16 a 19.
    rango_cg_minimal: bool = False
    #: Anillo 21a: descompone exactamente la brecha `d_Z - d_Q` en la parte
    #: racional y los saltos de rango 1, rango 2 y residuo superior. Exige
    #: `rango_cg_minimal`; apagado por defecto.
    descomposicion_brecha_cg: bool = False
    #: Anillo 21c: publica la matriz de Gram de los ciclos fundamentales y su
    #: rango sobre `F_2`. Exige `descomposicion_mobius`; apagado por defecto.
    gram_ciclos: bool = False
    #: Anillo 22a: publica el polinomio caracteristico exacto del Gram y sus
    #: invariantes de traza, determinante, rango y norma. Exige `gram_ciclos`.
    espectro_gram: bool = False
    #: Anillo 22b: publica los menores principales, los pivotes de la
    #: congruencia y la inercia de Sylvester. Exige `gram_ciclos`.
    congruencia_gram: bool = False
    #: Anillo 22c: publica los invariantes de Smith del Gram, el rango modulo
    #: 2 y el deficit de torsion par. Exige `gram_ciclos`.
    smith_gram: bool = False
    #: Anillo 23a: publica el Gram orientado `G~ = B~_C B~_C^T`, el conteo de
    #: bosques generadores `tau = det(G~)` y su lectura de Smith. Exige
    #: `gram_ciclos`; apagado por defecto.
    gram_orientado: bool = False
    #: Anillo 23b: publica la adjunta entera, el flujo armonico minimo de la
    #: holonomia canonica y su energia exacta. Exige `gram_orientado`.
    hodge_ciclos: bool = False
    #: Anillo 23c: publica cotas racionales exactas del espectro de `G~`.
    #: Exige `hodge_ciclos`.
    cotas_espectrales_gram: bool = False
    #: Anillo 24a: publica la descomposicion discreta de Hodge-Helmholtz del
    #: flujo canonico en parte gradiente y parte ciclica. Exige
    #: `cotas_espectrales_gram`; apagado por defecto.
    hodge_helmholtz: bool = False
    #: Anillo 24b: publica el proyector ciclico entero escalado y la ley
    #: exacta de Foster. Exige `hodge_helmholtz`.
    proyector_hodge_foster: bool = False
    #: Anillo 24c: publica la invariancia de gauge y el refinamiento
    #: cuadratico del espectro. Exige `proyector_hodge_foster`.
    cotas_potencia_gram: bool = False
    #: Anillo 25a: publica el laplaciano nodal `L = D D^T`, su pseudoinversa
    #: exacta, el potencial armonico y la matriz de resistencia nodal con el
    #: indice de Kirchhoff. Exige `cotas_potencia_gram`; apagado por defecto.
    laplaciano_foster_global: bool = False
    #: Anillo 25b: publica la cirugia de borrado-contraccion de aristas y el
    #: conteo exacto de arboles. Exige `laplaciano_foster_global`.
    cirugia_kirchhoff: bool = False
    #: Anillo 25c: certifica la dualidad nodal-ciclica por cofactores
    #: uniformes frente a `det(G~)`. Exige `cirugia_kirchhoff`.
    dualidad_matrix_tree: bool = False
    #: Anillo 26a: publica la funcion zeta espectral del laplaciano: `zeta(0)`,
    #: los momentos enteros `tr(L^k)`, la parte polar `tr(L^+)` y el
    #: determinante regularizado `det*(L)`. Exige `dualidad_matrix_tree`;
    #: apagado por defecto.
    zeta_espectral_laplaciano: bool = False
    #: Anillo 26b: publica la zeta de Ihara-Bass como polinomio entero
    #: `Z_Gamma(u)^-1`. Exige `zeta_espectral_laplaciano`.
    zeta_ihara_bass: bool = False
    #: Anillo 26c: publica la curvatura de Ricci-Forman por arista y la
    #: curvatura escalar por vertice. Exige `zeta_ihara_bass`.
    curvatura_ricci_forman: bool = False
    #: Anillo 27a: publica el operador de Hashimoto como adyacencia de arcos
    #: no retrocedentes y su determinante `det(I - uB)`. Exige
    #: `curvatura_ricci_forman`; apagado por defecto.
    operador_hashimoto: bool = False
    #: Anillo 27b: publica la formula explicita de Ihara: los momentos
    #: `tr(B^k)` y la identidad entre `Z^-1` y su derivada. Exige
    #: `operador_hashimoto`.
    formula_explicita_ihara: bool = False
    #: Anillo 27c: publica la curvatura de Gauss-Bonnet 2D por vertice y la
    #: identidad `sum_v kappa_v = 6 chi_2 + (2|E| - 3T)`. Exige
    #: `formula_explicita_ihara`.
    gauss_bonnet_2d: bool = False
    #: Anillo 28a: publica las geodesicas primas por inversion de Mobius de
    #: `tr(B^k)` y el producto de Euler truncado. Exige `gauss_bonnet_2d`;
    #: apagado por defecto.
    geodesicas_primas_ihara: bool = False
    #: Anillo 28b: publica la ecuacion funcional de Ihara, el polinomio de
    #: Bass y el defecto de regularidad. Exige `geodesicas_primas_ihara`.
    ecuacion_funcional_ihara: bool = False
    #: Anillo 28c: publica el Hodge simplicial 2D del complejo de banderas.
    #: Exige `ecuacion_funcional_ihara`.
    hodge_simplicial_2d: bool = False
    #: Anillo 29a: publica la energia de Dirichlet-Thomson-Tellegen del flujo
    #: constante. Exige `hodge_simplicial_2d`; apagado por defecto.
    energia_dirichlet_tellegen: bool = False
    #: Anillo 29b: publica el flujo maximo entero, el corte minimo y la cota
    #: de Rayleigh-Foster por par. Exige `energia_dirichlet_tellegen`.
    capacidad_corte_energia: bool = False
    #: Anillo 29c: publica la autonomia modular y la constante de Cheeger.
    #: Exige `capacidad_corte_energia`.
    autonomia_cheeger_modular: bool = False
    #: Anillo 30a: publica la sensibilidad de la energia util al borrado de
    #: cada arista. Exige `autonomia_cheeger_modular`.
    sensibilidad_energetica_enlace: bool = False
    #: Anillo 30b: publica la centralidad de informacion de Stephenson-Zelen.
    #: Exige `sensibilidad_energetica_enlace`.
    centralidad_informacion_red: bool = False
    #: Anillo 30c: publica la particion de autonomia dual por componente y el
    #: flujo de Gauss-Kirchhoff de su frontera. Exige `centralidad_informacion_red`.
    particion_autonomia_dual: bool = False
    #: Anillo 31a: publica `X = D L^+ D^T`, la distribucion de contingencias
    #: LODF y la conservacion nodal. Exige `particion_autonomia_dual`.
    distribucion_contingencia_lodf: bool = False
    #: Anillo 31b: publica la metrica biarmonica `(L^+)^2` y su cota.
    #: Exige `distribucion_contingencia_lodf`.
    metrica_biarmonica_red: bool = False
    #: Anillo 31c: publica el amortiguamiento capacitivo `Kf / B_biharm`.
    #: Exige `metrica_biarmonica_red`.
    amortiguamiento_capacitivo_red: bool = False
    #: Anillo 32a: publica las contingencias dobles `N-2` de Woodbury-Schur
    #: y el criterio exacto de corte. Exige `amortiguamiento_capacitivo_red`.
    contingencia_doble_woodbury: bool = False
    #: Anillo 32b: publica la curvatura nodal de resistencia de Devriendt.
    #: Exige `contingencia_doble_woodbury`.
    curvatura_resistencia_devriendt: bool = False
    #: Anillo 32c: publica el tercer momento espectral y la dispersion
    #: racional `rho_spec`. Exige `curvatura_resistencia_devriendt`.
    momentos_espectrales_superiores: bool = False
    #: Anillo 33a: publica la identidad de Foster `Tr(X) = n - c` y el
    #: defecto nodal de corte. Exige `momentos_espectrales_superiores`.
    metrica_resistencia_foster: bool = False
    #: Anillo 33b: publica los tiempos de impacto, la conmutacion y la
    #: constante de Kemeny. Exige `metrica_resistencia_foster`.
    tiempos_impacto_kemeny: bool = False
    #: Anillo 33c: publica la sensibilidad cerrada de Kirchhoff y el detector
    #: de Braess. Exige `tiempos_impacto_kemeny`.
    sensibilidad_kirchhoff_braess: bool = False
    #: Anillo 34a: publica la atribucion de energia por arista y `eta_e`.
    #: Exige `sensibilidad_kirchhoff_braess`.
    atribucion_energia_kirchhoff: bool = False
    #: Anillo 34b: publica la impedancia multi-terminal `R_eff(A, B)`.
    #: Exige `atribucion_energia_kirchhoff`.
    impedancia_multiterminal: bool = False
    #: Anillo 34c: publica la constante de Cheeger y el sandwich de corte.
    #: Exige `impedancia_multiterminal`.
    cheeger_resistivo_corte: bool = False
    #: Anillo 35a: publica la participacion biarmonica y su contraste con
    #: Foster. Exige `cheeger_resistivo_corte`.
    participacion_biarmonica: bool = False
    #: Anillo 35b: publica la divergencia de Foster y la isotropia.
    #: Exige `participacion_biarmonica`.
    divergencia_foster_kirchhoff: bool = False
    #: Anillo 35c: publica la firma de dualidad planar y el sandwich de
    #: Cheeger-Buser. Exige `divergencia_foster_kirchhoff`.
    dualidad_platonicas: bool = False
    #: Anillo 36a: publica el conteo exacto de arboles de expansion y la
    #: descomposicion por arista. Exige `dualidad_platonicas`.
    arboles_generadores_kirchhoff: bool = False
    #: Anillo 36b: publica las identidades de Vieta espectrales. Exige
    #: `arboles_generadores_kirchhoff`.
    invariantes_vieta_espectrales: bool = False
    #: Anillo 36c: publica la dualidad resistiva de las platonicas. Exige
    #: `invariantes_vieta_espectrales`.
    dualidad_resistiva_planar: bool = False
    #: Anillo 37a: publica `Z_edge = B^T L^+ B`, el proyector de corte y la
    #: contraccion-delecion. Exige `dualidad_resistiva_planar`.
    impedancia_transferencia_kirchhoff: bool = False
    #: Anillo 37b: publica las potencias de Newton-Girard y la cota de
    #: isotropia. Exige `impedancia_transferencia_kirchhoff`.
    momentos_newton_girard: bool = False
    #: Anillo 37c: publica Euler resistivo y el espectro de las platonicas.
    #: Exige `momentos_newton_girard`.
    euler_resistivo_platonicos: bool = False

    def __post_init__(self) -> None:
        if not self.partidas:
            raise ContratoViolado("el flujo tipado no declara partidas")
        for partida in self.partidas:
            if not isinstance(partida, PartidaTipada):
                raise ContratoViolado(
                    "la partida del flujo no es una partida tipada", valor=type(partida)
                )
        conversiones = tuple(
            sorted(
                self.conversiones,
                key=lambda c: (c.sku, c.unidad_origen, c.unidad_destino, c.factor_entero),
            )
        )
        empaques = tuple(sorted(self.empaques, key=_clave_de_empaque))
        capacidades = tuple(sorted(self.capacidades, key=_clave_de_capacidad))
        restricciones = tuple(
            sorted(self.restricciones_compartidas, key=_clave_de_restriccion)
        )
        for empaque in empaques:
            if not isinstance(empaque, EmpaqueDeArista):
                raise ContratoViolado(
                    "el empaque del flujo no es un empaque de arista",
                    valor=type(empaque),
                )
        for capacidad in capacidades:
            if not isinstance(capacidad, CapacidadDeArista):
                raise ContratoViolado(
                    "la capacidad del flujo no es una capacidad de arista",
                    valor=type(capacidad),
                )
        for restriccion in restricciones:
            if not isinstance(restriccion, RestriccionCompartida):
                raise ContratoViolado(
                    "la restriccion compartida del flujo no es una restriccion",
                    valor=type(restriccion),
                )
        if self.objetivo is not None and not isinstance(
            self.objetivo, ObjetivoDeAristas
        ):
            raise ContratoViolado(
                "el objetivo del flujo no es un objetivo de aristas",
                valor=type(self.objetivo),
            )
        ponderaciones = tuple(
            sorted(self.ponderaciones, key=lambda ponderacion: ponderacion.etiqueta)
        )
        for ponderacion in ponderaciones:
            if not isinstance(ponderacion, PonderacionDeVertice):
                raise ContratoViolado(
                    "la ponderacion del flujo no es una ponderacion de vertice",
                    valor=type(ponderacion),
                )
        claves_ponderacion = [ponderacion.etiqueta for ponderacion in ponderaciones]
        if len(set(claves_ponderacion)) != len(claves_ponderacion):
            raise ContratoViolado(
                "el flujo tipado declara dos ponderaciones para un vertice"
            )
        perturbaciones = tuple(
            sorted(
                self.perturbaciones,
                key=lambda perturbacion: (perturbacion.vertice, perturbacion.direccion),
            )
        )
        for perturbacion in perturbaciones:
            if not isinstance(perturbacion, PerturbacionDeclarada):
                raise ContratoViolado(
                    "la perturbacion del flujo no es una perturbacion declarada",
                    valor=type(perturbacion),
                )
        claves_perturbacion = [
            (perturbacion.vertice, perturbacion.direccion)
            for perturbacion in perturbaciones
        ]
        if len(set(claves_perturbacion)) != len(claves_perturbacion):
            raise ContratoViolado(
                "el flujo tipado declara dos perturbaciones iguales"
            )
        if not isinstance(self.dual_entero, bool):
            raise ContratoViolado(
                "la activacion del dual entero no es un booleano",
                valor=self.dual_entero,
            )
        acopladas = tuple(
            sorted(
                self.perturbaciones_acopladas,
                key=lambda acoplada: (
                    acoplada.primera.vertice,
                    acoplada.primera.direccion,
                    acoplada.segunda.vertice,
                    acoplada.segunda.direccion,
                ),
            )
        )
        for acoplada in acopladas:
            if not isinstance(acoplada, PerturbacionBidireccional):
                raise ContratoViolado(
                    "la perturbacion acoplada del flujo no es bidireccional",
                    valor=type(acoplada),
                )
        claves_acopladas = [
            (
                acoplada.primera.vertice,
                acoplada.primera.direccion,
                acoplada.segunda.vertice,
                acoplada.segunda.direccion,
            )
            for acoplada in acopladas
        ]
        if len(set(claves_acopladas)) != len(claves_acopladas):
            raise ContratoViolado(
                "el flujo tipado declara dos perturbaciones acopladas iguales"
            )
        if not isinstance(self.dual_cg, bool):
            raise ContratoViolado(
                "la activacion del dual CG no es un booleano",
                valor=self.dual_cg,
            )
        capacidad_balance = tuple(
            sorted(
                self.perturbaciones_capacidad_balance,
                key=lambda perturbacion: (
                    perturbacion.vertice,
                    perturbacion.borde,
                    perturbacion.delta_balance,
                    perturbacion.delta_capacidad,
                    perturbacion.limite_balance,
                    perturbacion.limite_capacidad,
                ),
            )
        )
        for perturbacion in capacidad_balance:
            if not isinstance(perturbacion, PerturbacionCapacidadBalance):
                raise ContratoViolado(
                    "la perturbacion capacidad-balance del flujo no es de ese tipo",
                    valor=type(perturbacion),
                )
        claves_capacidad_balance = [
            (
                perturbacion.vertice,
                perturbacion.borde,
                perturbacion.delta_balance,
                perturbacion.delta_capacidad,
                perturbacion.limite_balance,
                perturbacion.limite_capacidad,
            )
            for perturbacion in capacidad_balance
        ]
        if len(set(claves_capacidad_balance)) != len(claves_capacidad_balance):
            raise ContratoViolado(
                "el flujo tipado declara dos perturbaciones capacidad-balance iguales"
            )
        if not isinstance(self.dualidad_fuerte, bool):
            raise ContratoViolado(
                "la activacion de la dualidad fuerte no es un booleano",
                valor=self.dualidad_fuerte,
            )
        if not isinstance(self.descomposicion_mobius, bool):
            raise ContratoViolado(
                "la activacion de la descomposicion de Mobius no es un booleano",
                valor=self.descomposicion_mobius,
            )
        if not isinstance(self.dualidad_fuerte_rango2, bool):
            raise ContratoViolado(
                "la activacion de la dualidad fuerte de rango 2 no es un booleano",
                valor=self.dualidad_fuerte_rango2,
            )
        if not isinstance(self.rango_cg_minimal, bool):
            raise ContratoViolado(
                "la activacion del rango CG minimal no es un booleano",
                valor=self.rango_cg_minimal,
            )
        if not isinstance(self.descomposicion_brecha_cg, bool):
            raise ContratoViolado(
                "la descomposicion de brecha CG no es un booleano",
                valor=self.descomposicion_brecha_cg,
            )
        if self.descomposicion_brecha_cg and not self.rango_cg_minimal:
            raise ContratoViolado(
                "la descomposicion de brecha CG exige el rango CG minimal"
            )
        if not isinstance(self.gram_ciclos, bool):
            raise ContratoViolado(
                "la activacion del gram de ciclos no es un booleano",
                valor=self.gram_ciclos,
            )
        if self.gram_ciclos and not self.descomposicion_mobius:
            raise ContratoViolado(
                "el gram de ciclos exige la descomposicion de Mobius"
            )
        for nombre, valor in (
            ("espectro_gram", self.espectro_gram),
            ("congruencia_gram", self.congruencia_gram),
            ("smith_gram", self.smith_gram),
        ):
            if not isinstance(valor, bool):
                raise ContratoViolado(
                    "la activacion del %s no es un booleano" % nombre,
                    valor=valor,
                )
            if valor and not self.gram_ciclos:
                raise ContratoViolado(
                    "el %s exige el gram de ciclos" % nombre
                )
        for nombre, valor, requisito in (
            ("gram_orientado", self.gram_orientado, self.gram_ciclos),
            ("hodge_ciclos", self.hodge_ciclos, self.gram_orientado),
            (
                "cotas_espectrales_gram",
                self.cotas_espectrales_gram,
                self.hodge_ciclos,
            ),
            (
                "hodge_helmholtz",
                self.hodge_helmholtz,
                self.cotas_espectrales_gram,
            ),
            (
                "proyector_hodge_foster",
                self.proyector_hodge_foster,
                self.hodge_helmholtz,
            ),
            (
                "cotas_potencia_gram",
                self.cotas_potencia_gram,
                self.proyector_hodge_foster,
            ),
            (
                "laplaciano_foster_global",
                self.laplaciano_foster_global,
                self.cotas_potencia_gram,
            ),
            (
                "cirugia_kirchhoff",
                self.cirugia_kirchhoff,
                self.laplaciano_foster_global,
            ),
            (
                "dualidad_matrix_tree",
                self.dualidad_matrix_tree,
                self.cirugia_kirchhoff,
            ),
            (
                "zeta_espectral_laplaciano",
                self.zeta_espectral_laplaciano,
                self.dualidad_matrix_tree,
            ),
            (
                "zeta_ihara_bass",
                self.zeta_ihara_bass,
                self.zeta_espectral_laplaciano,
            ),
            (
                "curvatura_ricci_forman",
                self.curvatura_ricci_forman,
                self.zeta_ihara_bass,
            ),
            (
                "operador_hashimoto",
                self.operador_hashimoto,
                self.curvatura_ricci_forman,
            ),
            (
                "formula_explicita_ihara",
                self.formula_explicita_ihara,
                self.operador_hashimoto,
            ),
            (
                "gauss_bonnet_2d",
                self.gauss_bonnet_2d,
                self.formula_explicita_ihara,
            ),
            (
                "geodesicas_primas_ihara",
                self.geodesicas_primas_ihara,
                self.gauss_bonnet_2d,
            ),
            (
                "ecuacion_funcional_ihara",
                self.ecuacion_funcional_ihara,
                self.geodesicas_primas_ihara,
            ),
            (
                "hodge_simplicial_2d",
                self.hodge_simplicial_2d,
                self.ecuacion_funcional_ihara,
            ),
            (
                "energia_dirichlet_tellegen",
                self.energia_dirichlet_tellegen,
                self.hodge_simplicial_2d,
            ),
            (
                "capacidad_corte_energia",
                self.capacidad_corte_energia,
                self.energia_dirichlet_tellegen,
            ),
            (
                "autonomia_cheeger_modular",
                self.autonomia_cheeger_modular,
                self.capacidad_corte_energia,
            ),
            (
                "sensibilidad_energetica_enlace",
                self.sensibilidad_energetica_enlace,
                self.autonomia_cheeger_modular,
            ),
            (
                "centralidad_informacion_red",
                self.centralidad_informacion_red,
                self.sensibilidad_energetica_enlace,
            ),
            (
                "particion_autonomia_dual",
                self.particion_autonomia_dual,
                self.centralidad_informacion_red,
            ),
            (
                "distribucion_contingencia_lodf",
                self.distribucion_contingencia_lodf,
                self.particion_autonomia_dual,
            ),
            (
                "metrica_biarmonica_red",
                self.metrica_biarmonica_red,
                self.distribucion_contingencia_lodf,
            ),
            (
                "amortiguamiento_capacitivo_red",
                self.amortiguamiento_capacitivo_red,
                self.metrica_biarmonica_red,
            ),
            (
                "contingencia_doble_woodbury",
                self.contingencia_doble_woodbury,
                self.amortiguamiento_capacitivo_red,
            ),
            (
                "curvatura_resistencia_devriendt",
                self.curvatura_resistencia_devriendt,
                self.contingencia_doble_woodbury,
            ),
            (
                "momentos_espectrales_superiores",
                self.momentos_espectrales_superiores,
                self.curvatura_resistencia_devriendt,
            ),
            (
                "metrica_resistencia_foster",
                self.metrica_resistencia_foster,
                self.momentos_espectrales_superiores,
            ),
            (
                "tiempos_impacto_kemeny",
                self.tiempos_impacto_kemeny,
                self.metrica_resistencia_foster,
            ),
            (
                "sensibilidad_kirchhoff_braess",
                self.sensibilidad_kirchhoff_braess,
                self.tiempos_impacto_kemeny,
            ),
            (
                "atribucion_energia_kirchhoff",
                self.atribucion_energia_kirchhoff,
                self.sensibilidad_kirchhoff_braess,
            ),
            (
                "impedancia_multiterminal",
                self.impedancia_multiterminal,
                self.atribucion_energia_kirchhoff,
            ),
            (
                "cheeger_resistivo_corte",
                self.cheeger_resistivo_corte,
                self.impedancia_multiterminal,
            ),
            (
                "participacion_biarmonica",
                self.participacion_biarmonica,
                self.cheeger_resistivo_corte,
            ),
            (
                "divergencia_foster_kirchhoff",
                self.divergencia_foster_kirchhoff,
                self.participacion_biarmonica,
            ),
            (
                "dualidad_platonicas",
                self.dualidad_platonicas,
                self.divergencia_foster_kirchhoff,
            ),
            (
                "arboles_generadores_kirchhoff",
                self.arboles_generadores_kirchhoff,
                self.dualidad_platonicas,
            ),
            (
                "invariantes_vieta_espectrales",
                self.invariantes_vieta_espectrales,
                self.arboles_generadores_kirchhoff,
            ),
            (
                "dualidad_resistiva_planar",
                self.dualidad_resistiva_planar,
                self.invariantes_vieta_espectrales,
            ),
            (
                "impedancia_transferencia_kirchhoff",
                self.impedancia_transferencia_kirchhoff,
                self.dualidad_resistiva_planar,
            ),
            (
                "momentos_newton_girard",
                self.momentos_newton_girard,
                self.impedancia_transferencia_kirchhoff,
            ),
            (
                "euler_resistivo_platonicos",
                self.euler_resistivo_platonicos,
                self.momentos_newton_girard,
            ),
        ):
            if not isinstance(valor, bool):
                raise ContratoViolado(
                    "la activacion del %s no es un booleano" % nombre,
                    valor=valor,
                )
            if valor and not requisito:
                raise ContratoViolado(
                    "el %s exige su lectura previa" % nombre
                )
        claves_empaque = [
            (empaque.etiqueta, empaque.sku, empaque.unidad) for empaque in empaques
        ]
        if len(set(claves_empaque)) != len(claves_empaque):
            raise ContratoViolado("el flujo tipado declara dos empaques para un borde")
        claves_capacidad = [
            (capacidad.etiqueta, capacidad.sku, capacidad.unidad)
            for capacidad in capacidades
        ]
        if len(set(claves_capacidad)) != len(claves_capacidad):
            raise ContratoViolado("el flujo tipado declara dos capacidades para un borde")
        claves_restriccion = [restriccion.etiqueta for restriccion in restricciones]
        if len(set(claves_restriccion)) != len(claves_restriccion):
            raise ContratoViolado(
                "el flujo tipado declara dos restricciones compartidas con la misma etiqueta"
            )
        grafos = _grafos_de_conversion(conversiones)
        partidas = _normalizar_partidas(self.partidas, grafos)
        claves = [(p.etiqueta, p.sku, p.unidad) for p in partidas]
        if len(set(claves)) != len(claves):
            raise ContratoViolado("el flujo tipado repite una partida")
        unidades: Dict[str, str] = {}
        for partida in partidas:
            previa = unidades.setdefault(partida.sku, partida.unidad)
            if previa != partida.unidad:
                raise ContratoViolado(
                    "el mismo SKU declara dos unidades incompatibles",
                    sku=partida.sku,
                    unidades=sorted({previa, partida.unidad}),
                )
        # El orden se importa: el digest no puede depender de como se escribio.
        object.__setattr__(self, "conversiones", conversiones)
        object.__setattr__(self, "empaques", empaques)
        object.__setattr__(self, "capacidades", capacidades)
        object.__setattr__(self, "restricciones_compartidas", restricciones)
        object.__setattr__(self, "ponderaciones", ponderaciones)
        object.__setattr__(self, "perturbaciones", perturbaciones)
        object.__setattr__(self, "perturbaciones_acopladas", acopladas)
        object.__setattr__(
            self, "perturbaciones_capacidad_balance", capacidad_balance
        )
        object.__setattr__(
            self,
            "partidas",
            tuple(sorted(partidas, key=lambda p: (p.etiqueta, p.sku, p.unidad))),
        )

    @property
    def etiquetas(self) -> Tuple[str, ...]:
        return tuple(sorted({partida.etiqueta for partida in self.partidas}))

    @property
    def tipos(self) -> Tuple[Tuple[str, str], ...]:
        return tuple(sorted({partida.tipo for partida in self.partidas}))

    @property
    def por_tipo(self) -> Tuple[Tuple[str, str, int, int, int], ...]:
        """`(sku, unidad, declarado, entregado, delta)` por fibra, ordenado."""

        acumulado: Dict[Tuple[str, str], List[int]] = {}
        for partida in self.partidas:
            montos = acumulado.setdefault(partida.tipo, [0, 0])
            montos[0] += partida.cantidad_declarada
            montos[1] += partida.cantidad_entregada
        return tuple(
            (sku, unidad, montos[0], montos[1], montos[1] - montos[0])
            for (sku, unidad), montos in sorted(acumulado.items())
        )

    @property
    def cantidad_declarada(self) -> int:
        return sum(partida.cantidad_declarada for partida in self.partidas)

    @property
    def cantidad_entregada(self) -> int:
        return sum(partida.cantidad_entregada for partida in self.partidas)

    @property
    def delta_flujo(self) -> int:
        return self.cantidad_entregada - self.cantidad_declarada

    @property
    def cierra(self) -> bool:
        return all(partida.conserva for partida in self.partidas)


def _bareiss(matriz: Sequence[Sequence[int]]) -> Tuple[int, Tuple[int, ...]]:
    """Rango exacto y columnas pivote por eliminacion fraccionaria (Bareiss).

    No hay `float` en ningun paso: cada division es exacta y se comprueba. Las
    columnas pivote son las que el algoritmo elige; las demas son variables
    libres de la matriz. Una matriz con una fila de longitud distinta no es una
    matriz y levanta; el rango de la matriz vacia es cero.
    """

    if not matriz:
        return 0, ()
    filas = [list(fila) for fila in matriz]
    columnas = len(filas[0])
    if any(len(fila) != columnas for fila in filas):
        raise ContratoViolado("la matriz de incidencia no es rectangular")
    for fila in filas:
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ContratoViolado(
                    "la matriz de incidencia no es entera", valor=valor
                )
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
                    raise ContratoViolado(
                        "la eliminacion entera de la incidencia no fue exacta"
                    )
                filas[i][j] = numerador // pivote_previo
            filas[i][columna] = 0
        pivotes.append(columna)
        pivote_previo = pivote
        fila_pivote += 1
        columna += 1
    return fila_pivote, tuple(pivotes)


def _rango_bareiss(matriz: Sequence[Sequence[int]]) -> int:
    """Rango exacto de una matriz entera por eliminacion fraccionaria."""

    return _bareiss(matriz)[0]


def _aristas_de_red(etapas: Sequence[ReciboDag]) -> Tuple[Tuple[str, str, str], ...]:
    """Todos los bordes de la red como `(etiqueta, origen, destino)`, ordenados.

    Una etiqueta es unica en la red porque el destino es el nodo de su etapa y
    el origen su rama; `_etiquetas` ya desambigua dos ramas con los mismos
    extremos dentro de una etapa.
    """

    aristas: List[Tuple[str, str, str]] = []
    for etapa in etapas:
        for etiqueta, rama in zip(_etiquetas(etapa.ramas), etapa.ramas):
            aristas.append((etiqueta, rama.origen, etapa.nodo))
    return tuple(sorted(aristas))


def _incidencia_de_red(
    etapas: Sequence[ReciboDag], medidos: Sequence[str]
) -> Dict[str, object]:
    """La matriz de borde `partial_1` y lo que no se puede determinar.

    `B[vertice][borde]` vale `-1` en el origen y `+1` en el destino. Su rango
    exacto da `nucleo = |E| - rango`, las circulaciones independientes del
    grafo. Restringida a los bordes `sin_medir`, la nulidad es el numero de
    sustituciones que el auditor todavia no puede descartar: cero cuando todos
    los bordes estan medidos, positivo cuando queda un ciclo sin observar.
    """

    aristas = _aristas_de_red(etapas)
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
    if len(pivotes_para_cerrar) != grados_libertad:  # pragma: no cover - invariante
        raise ContratoViolado(
            "los pivotes para cerrar no son la nulidad de la incidencia sin medir"
        )
    return {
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
        "pivotes_para_cerrar": pivotes_para_cerrar,
    }


def _fugas_nodales(
    etapas: Sequence[ReciboDag], flujo_tipado: FlujoTipado
) -> Tuple[Tuple[str, str, str, int], ...]:
    """El residual `(partial_1 f)_v` por fibra en cada vertice interior.

    Un vertice interior tiene al menos una arista entrante y una saliente. Para
    la fibra `(sku, unidad)`, el residual es `Σ entregado entrante - Σ declarado
    saliente`; positivo es materia que se acumula en el vertice, negativo es
    materia que se pierde. Solo se evalua una fibra cuando **todas** las aristas
    incidentes al vertice la miden: una arista sin medir deja el balance
    indeterminado y se publica aparte como grado de libertad, no como fuga.
    """

    aristas = _aristas_de_red(etapas)
    entrantes: Dict[str, List[str]] = {}
    salientes: Dict[str, List[str]] = {}
    for etiqueta, origen, destino in aristas:
        salientes.setdefault(origen, []).append(etiqueta)
        entrantes.setdefault(destino, []).append(etiqueta)
    interiores = sorted(set(entrantes) & set(salientes))
    medido = {(p.etiqueta, p.tipo): p for p in flujo_tipado.partidas}
    fugas: List[Tuple[str, str, str, int]] = []
    for nodo in interiores:
        entradas = entrantes.get(nodo, [])
        salidas = salientes.get(nodo, [])
        for tipo in flujo_tipado.tipos:
            if any((etiqueta, tipo) not in medido for etiqueta in entradas + salidas):
                continue
            entra = sum(
                medido[(etiqueta, tipo)].cantidad_entregada for etiqueta in entradas
            )
            sale = sum(
                medido[(etiqueta, tipo)].cantidad_declarada for etiqueta in salidas
            )
            delta = entra - sale
            if delta != 0:
                fugas.append((nodo, tipo[0], tipo[1], delta))
    return tuple(fugas)


# ---------------------------------------------------------------------------
# Anillo 9: cortes ciegos, positividad y flujos forzados
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CorteConFuga:
    """Un corte ciego cuyo borde medido ya no puede cuadrar.

    `vertices` es la componente de vertices interiores contraida; `residual` es
    `Σ entregado entrante − Σ declarado saliente` sobre el borde medido. Un
    residual distinto de cero es materia que el corte ciego tendria que crear o
    destruir: no se promedia, se publica y rompe la frontera.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    residual: int
    frontera: Tuple[str, ...]


@dataclass(frozen=True)
class ObstruccionDePositividad:
    """Un corte ciego que exigiria un flujo negativo.

    `bordes` son las aristas sin medir de la componente; `delta_agregado` es el
    desbalance medido que el corte deberia absorber. Si el sistema entero
    `M x = b`, `x >= 0` no tiene solucion, no hay caudal fisico que cierre: la
    red no se corrige con una sustitucion, se declara rota.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    delta_agregado: int


@dataclass(frozen=True)
class FlujoDeducido:
    """Una arista ciega cuyo caudal queda forzado por el resto de la red.

    La deduccion es informativa: no convierte una red en conservada por si
    misma, pero retira una etiqueta libre de `pivotes_para_cerrar` y reduce los
    grados de libertad efectivos.
    """

    etiqueta: str
    sku: str
    unidad: str
    cantidad: int
    #: `""` en la deduccion clasica del anillo 9; `"deduccion_diofantica"`
    #: cuando la contraccion entera del anillo 12 fuerza un valor que la banda
    #: racional no fijaba.
    motivo: str = ""


@dataclass(frozen=True)
class IntervaloFlujoCiego:
    """Una arista ciega cuyo caudal esta acotado pero no determinado.

    `minimo` y `maximo` son exactos: el simplex no redondea y se publican como
    `"p/q"`. Solo se publica un intervalo cuando `minimo > 0` y
    `0 < maximo - minimo < inf`: un intervalo `[0, b]` es solo el piso de
    no-negatividad —el corte puede no transportar nada— y no aporta una cota
    inferior que el auditor no tuviera ya. Un intervalo degenerado
    (`minimo == maximo`) es un `flujo_deducido` del anillo 9 y un maximo
    infinito es una `arista_no_acotada`.
    """

    vertices: Tuple[str, ...]
    etiqueta: str
    sku: str
    unidad: str
    minimo: Fraction
    maximo: Fraction


@dataclass(frozen=True)
class AristaNoAcotada:
    """Una arista ciega con `maximo = inf`: circulacion libre, no incertidumbre.

    El sistema `M x = b`, `x >= 0` tiene una direccion no negativa en su nucleo
    (`ker(M) ∩ Q>=0^k != {0}`): el corte puede transportar tanto como quiera sin
    mover ningun borde medido. No es una fuga —no sobra ni falta masa— sino una
    red que no fija el caudal; se publica separada de los intervalos acotados.
    """

    vertices: Tuple[str, ...]
    etiqueta: str
    sku: str
    unidad: str
    minimo: Fraction
    motivo: str = "circulacion_libre"


@dataclass(frozen=True)
class ObstruccionDeIntegridad:
    """Un corte racionalmente factible pero sin solucion entera.

    La unidad terminal del SKU no es la unica: una conversion declarada fija
    una granularidad `g` (por ejemplo, `1 caja = 12 pieza` da `g = 12`). Los
    bordes ciegos se denominan en esa granularidad; si el balance medido de un
    vertice no es multiplo de `g`, no hay numero entero de unidades mayores que
    lo cierre. `residuos` publica `(vertice, resto mod g)` solo donde el resto
    no es cero: una red entera no produce ninguno.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    granularidad: int
    residuos: Tuple[Tuple[str, int], ...]
    delta_agregado: int
    #: `""` en la obstruccion clasica de residuo; `"frobenius_no_representable"`
    #: cuando el gcd divide pero el objetivo no esta en el semigrupo numerico.
    motivo: str = ""
    objetivo: int = 0
    empaques: Tuple[Tuple[str, int], ...] = ()
    #: `(borde, piso, techo)` en bultos; solo aparece en la obstruccion de
    #: mochila acotada, donde las cotas son parte del certificado.
    cotas: Tuple[Tuple[str, int, Optional[int]], ...] = ()
    #: Anillo 13: combinacion `lambda` de filas (vertices y, si las hay,
    #: restricciones compartidas) que produce la congruencia acoplada.
    combinacion: Tuple[int, ...] = ()
    #: Anillo 13: etiqueta de la restriccion compartida que participa.
    restriccion: str = ""


@dataclass(frozen=True)
class ObstruccionDeCapacidad:
    """Un corte racionalmente factible sin caudal entero bajo sus techos.

    `capacidad_total` es la suma de los techos de los bordes ciegos de la
    fibra (en bultos) y `exceso` es la ampliacion entera minima de esa
    capacidad total que devuelve factibilidad. Un techo no es una fuga: es una
    restriccion que el auditor declaro y que la red no puede cumplir.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    capacidad_total: int
    exceso: int


@dataclass(frozen=True)
class TestigoFarkas:
    """Un certificado entero de que un corte no tiene caudal no negativo.

    `y` multiplica las filas de incidencia y `beta` (solo cuando hay techos)
    multiplica las cotas superiores. El certificado satisface
    `y^T M + beta^T >= 0` y `y^T b + beta^T u < 0`: cualquier `x >= 0` que
    cumpliera `M x = b` y `x <= u` daria una contradiccion. Los enteros se
    escalan por el mcm de los denominadores; no se redondea ningun coeficiente.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    y: Tuple[int, ...]
    beta: Tuple[int, ...] = ()
    alpha: Tuple[int, ...] = ()
    #: Anillo 13: multiplicadores no negativos de las restricciones
    #: compartidas. Solo aparece cuando el corte no es racionalmente factible
    #: con ellas; el testigo se comprueba con `y^T M + beta - alpha + gamma^T C`.
    gamma: Tuple[int, ...] = ()
    motivo: str = ""


@dataclass(frozen=True)
class TestigoGomory:
    """Un corte de Chvatal-Gomory entero que refuta una fila.

    La fila es `c . x = b`, con `c_j` ya multiplicado por el factor del
    empaque y `l_j <= x_j <= u_j` las cotas declaradas (o `None` arriba). Con
    `variable` vacia la congruencia es total: `modulo` divide a todos los
    coeficientes y `termino` no es multiplo de `modulo`. Con `variable` no
    vacia, esa variable queda aislada modulo `modulo`; el residuo no cabe
    entre su piso y su techo implicados. La comprobacion es aritmetica entera
    (gcd, inverso modular y division exacta), sin LP, reparto ni ramificacion.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    motivo: str
    coeficientes: Tuple[int, ...]
    termino: int
    modulo: int
    residuo: int
    inferiores: Tuple[int, ...]
    superiores: Tuple[Optional[int], ...]
    variable: str = ""


@dataclass(frozen=True)
class CascoEntero:
    """La dimension exacta del casco entero de un corte ciego.

    `dimension_racional` es la dimension del sistema de igualdades con sus
    cotas; `dimension_entera` es la del conjunto de puntos enteros. Cuando la
    segunda es estrictamente menor, la relajacion racional inventa direcciones
    que ningun caudal entero recorre. `relaciones` publica, por cada direccion
    del nucleo del casco entero, la ecuacion afin implicita
    `coeficientes . x = termino`; `fijas` nombra las variables que valen lo
    mismo en todos los puntos. Un casco vacio se publica con dimension `-1` y
    `motivo = "casco_entero_vacio"`.

    `volumen_caja` es el numero de celdas enteras de la banda `[l_e, u_e]` que
    la relajacion permite a cada variable (`prod (u_e - l_e + 1)`).
    `densidad_reticulo` es la fraccion exacta `|P_Z| / volumen_caja`: mide que
    parte de la caja racional esta realmente ocupada por caudales enteros.
    `acoplamientos` nombra los pares de aristas libres cuya proyeccion no es el
    producto de sus proyecciones: el casco no es rectangular, las aristas se
    mueven juntas (anillo 14a).
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    dimension_racional: int
    dimension_entera: int
    puntos: int
    relaciones: Tuple[Tuple[Tuple[int, ...], int], ...] = ()
    fijas: Tuple[Tuple[str, int], ...] = ()
    motivo: str = ""
    volumen_caja: int = 0
    densidad_reticulo: Fraction = Fraction(0)
    acoplamientos: Tuple[Tuple[str, str], ...] = ()


@dataclass(frozen=True)
class BrechaIntegralidad:
    """La distancia entre el optimo racional y el optimo entero de un corte.

    Para un objetivo lineal entero `w . x` sobre los bordes ciegos,
    `optimo_racional` es el optimo de la relajacion LP con las mismas cotas y
    `optimo_entero` el de `P_Z`. `brecha = |W_Z - W_Q|` en `Fraction`; cuando es
    positiva, redondear el plan racional no da el plan entero. `testigo_entero`
    es el punto que alcanza `W_Z`. `dual_y`, `dual_alpha` y `dual_beta` son los
    multiplicadores exactos del dual de la relajacion (anillo 14b): certifican
    el optimo racional sin volver a resolver la LP. `dual_valor` es el valor del
    objetivo **efectivo** del dual: coincide con `optimo_racional` cuando el
    sentido es `maximizar` y con `-optimo_racional` cuando es `minimizar`, porque
    el dual siempre se plantea como una maximizacion.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    sentido: str
    optimo_racional: Fraction
    optimo_entero: int
    brecha: Fraction
    testigo_entero: Tuple[int, ...]
    dual_y: Tuple[Fraction, ...] = ()
    dual_alpha: Tuple[Fraction, ...] = ()
    dual_beta: Tuple[Fraction, ...] = ()
    dual_valor: Fraction = Fraction(0)


@dataclass(frozen=True)
class CertificadoMinimalidad:
    """Por que una reparacion L1 ponderada no se puede mejorar (anillo 15a).

    Para una sola fila, todos los valores alcanzables `c . x` son multiplos de
    `modulo = gcd(c)`. Si la banda prohibida `[b - t, b + t]`, con
    `t = (distancia - 1) // peso`, no contiene ningun multiplo de `modulo`,
    entonces ningun punto de la caja puede bajar la distancia: el testigo y la
    congruencia juntos certifican el minimo. Cuando la caja deja fuera al
    multiplo mas cercano, la congruencia sola no alcanza y el certificado
    declara el barrido lexicografico completo (`puntos_explorados`).

    El certificado **no** es un dual pequeno cuando hay mas de una fila: ahi
    solo se publica la constancia del barrido exacto con su limite declarado.
    El anillo 16a anade el metodo `dual_entero`: multiplicadores enteros
    `lambda` con `|lambda_i| <= w_i`, una cota `cota_dual` sobre
    `|lambda . (M x - b)|` y el rango alcanzable `rango_dual`. Cuando la cota
    iguala la distancia, el testigo y el dual certifican el minimo sin
    barrer: `modulo` es el `gcd` de los coeficientes de `lambda^T M` y
    `puntos_explorados` cuenta los multiplicadores probados.
    """

    metodo: str
    filas: int
    columnas: int
    distancia: int
    modulo: int = 0
    residuo: int = 0
    banda_prohibida: Tuple[int, int] = ()
    puntos_explorados: int = 0
    limite_puntos: int = 0
    multiplicadores: Tuple[int, ...] = ()
    cota_dual: int = 0
    rango_dual: Tuple[int, int] = ()
    #: Anillo 17a: valor alcanzable que realiza la cota de Chvatal-Gomory
    #: (el mas cercano al objetivo dual; el menor si hay empate).
    base_cg: int = 0
    #: Anillo 17a: rango exacto de `lambda^T M x` sobre la caja entera.
    rango_cg: Tuple[int, int] = ()
    #: Anillo 17a: conjunto alcanzable exacto, solo si es pequeno.
    alcanzables_cg: Tuple[int, ...] = ()
    #: Anillo 18a: la cota fuerte de una pareja de filas iguala la distancia.
    igualdad_fuerte: bool = False
    #: Anillo 18a: subgradiente entero por fila en el testigo de la pareja.
    multiplicadores_filas: Tuple[int, ...] = ()
    #: Anillo 18a: `gcd(lambda^T M)` del subgradiente de la pareja.
    divisor_cg: int = 0
    #: Anillo 18a: minimo L1 exacto de la pareja de filas.
    cota_fuerte_cg: int = 0
    #: Anillo 18a: indices de las dos filas proyectadas.
    pareja_fuerte: Tuple[int, int] = ()
    #: Anillo 19a: pasos de Chvatal-Gomory de la cota de rango 2.
    pasos_cg: int = 0
    #: Anillo 19a: minimo L1 exacto de la particion de filas en dos grupos.
    cota_cg_rango2: int = 0
    #: Anillo 19a: indices de las filas de cada grupo agregado.
    grupos_rango2: Tuple[Tuple[int, ...], Tuple[int, ...]] = ()
    #: Anillo 19a: la cota de rango 2 iguala la distancia minima.
    igualdad_rango2: bool = False
    #: Anillo 20a: menor rango de Chvatal-Gomory que cierra el optimo (0, 1, 2);
    #: `None` si ninguna cota de rango <= 2 lo alcanza.
    rango_cg_minimal: Optional[int] = None
    #: Anillo 20a: cota de rango 0 (techo de la distancia L1 racional).
    cota_rango_0: int = 0
    #: Anillo 20a: mejor cota de rango 1 (maximo de 17a y 18a).
    mejor_cota_rango_1: int = 0
    #: Anillo 20a: cota de rango 2 (19a, con el rango 1 como suelo).
    cota_rango_2: int = 0
    #: Anillo 20a: el rango minimal supera estrictamente toda cota inferior.
    irreducible_a_rango_inferior: bool = False
    #: Anillo 21a: brecha racional exacta `ceil(d_Q) - d_Q`, en `[0, 1)`.
    delta_rango_0: Fraction = Fraction(0)
    #: Anillo 21a: salto entero que anade el rango 1 sobre el rango 0.
    delta_rango_1: int = 0
    #: Anillo 21a: salto entero que anade el rango 2 sobre el rango 1.
    delta_rango_2: int = 0
    #: Anillo 21a: residuo `d_Z - max(c_0, c_1, c_2)` que ningun rango <= 2
    #: explica; cero cuando el certificado cierra.
    delta_residual_superior: int = 0
    #: Anillo 21a: numero de filas que agrega la cota que firma el rango.
    filas_activas_cg: int = 0


@dataclass(frozen=True)
class ReparacionEntera:
    """La enmienda entera mas cercana a un corte que ningun entero satisface.

    El corte puede ser racionalmente factible pero no tener ningun punto
    entero (`12 x1 + 10 x2 = 24` con `x1 <= 1`, `x2 <= 2`). En vez de callar,
    se publica el punto entero de la caja que minimiza la distancia L1 a las
    filas: `distancia_l1_minima = min sum_i |(M x - b)_i|`, `testigo_x` el
    punto que la alcanza y `residuo_filas = M x - b` (anillo 14c). No es una
    solucion: es el plan entero mas barato de corregir y cuanto cuesta.

    Cuando el flujo declara `ponderaciones` sobre los vertices, la distancia
    pasa a ser `sum_i w_i |(M x - b)_i|` y `ponderaciones` publica los pares
    `(vertice, peso)` que la ordenaron (anillo 15a). `certificado` explica por
    que ningun otro punto de la caja la mejora; solo viaja en la variante
    ponderada, para que un recibo del anillo 14 conserve su cuerpo.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    distancia_l1_minima: int
    testigo_x: Tuple[int, ...]
    residuo_filas: Tuple[int, ...]
    ponderaciones: Tuple[Tuple[str, int], ...] = ()
    certificado: Optional[CertificadoMinimalidad] = None


@dataclass(frozen=True)
class MargenEntero:
    """Cuanto hay que recortar una capacidad compartida para vaciar `P_Z`.

    `margen_entero_minimo` es el menor decremento entero de `capacidad` que
    deja el corte sin ningun punto entero. Si `P_Z` ya es vacio vale `0`; si
    sobrevive, el testigo es el punto de menor `c . x` (el ultimo que cae).
    Solo se publica sobre una `RestriccionCompartida` alineada (anillo 14c).
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    etiqueta: str
    margen_entero_minimo: int
    testigo: Tuple[int, ...]


@dataclass(frozen=True)
class RadioEstabilidad:
    """Cuanto aguanta un corte ante una perturbacion direccional (anillo 15b).

    `direccion` desplaza el termino independiente de la fila `vertice` en
    `t * direccion` para `t >= 0`. `radio` es el mayor `t` con algun plan
    entero; `punto_estable` es el primer plan entero (lexicografico) que
    sobrevive en ese radio. `ruptura` es el primer `t` sin plan entero y
    `distancia_ruptura`, `testigo_ruptura` y `residuo_ruptura` publican la
    reparacion L1 mas barata en ese paso.

    Si el corte ya no tiene plan entero en `t = 0`, `estable` es falso,
    `radio` vale `0`, `ruptura` vale `0` y `motivo` es
    `"sin_plan_entero_inicial"`. Si el barrido llega al limite declarado sin
    romperse, `radio` es el limite y `motivo` es `"limite_de_radio"`.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    vertice: str
    direccion: int
    radio: int
    estable: bool
    punto_estable: Tuple[int, ...]
    ruptura: int
    motivo: str = ""
    distancia_ruptura: int = 0
    testigo_ruptura: Tuple[int, ...] = ()
    residuo_ruptura: Tuple[int, ...] = ()


@dataclass(frozen=True)
class EstabilidadBidireccional:
    """Interferencia de dos perturbaciones declaradas en la misma caja (16b).

    `radio_primera` y `radio_segunda` son los primeros cortes a lo largo de
    cada eje: el mayor `t` tal que todos los pasos `0..t` conservan un plan
    entero al aplicar solo esa perturbacion. `radio_diagonal` hace lo mismo
    con las dos a la vez, `b += t * (primera + segunda)`. La
    `interferencia = min(radio_primera, radio_segunda) - radio_diagonal` es
    **firmada**: positiva cuando las dos perturbaciones se estorban (merma),
    negativa cuando juntas aguantan mas que cualquiera por separado
    (sinergia). No se publica una desigualdad fija porque la region entera
    no es un rectangulo: cada eje informa su propio corte.

    `punto_diagonal` es el ultimo plan entero del eje diagonal y
    `ruptura_diagonal` el primer paso sin plan; ahi se publica la reparacion
    L1 mas barata. Si el corte ya nace roto, todos los radios valen `0` y
    `motivo = "sin_plan_entero_inicial"`. Si el eje diagonal alcanza
    `LIMITE_RADIO`, `motivo = "limite_de_radio"`.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    primera_vertice: str
    primera_direccion: int
    segunda_vertice: str
    segunda_direccion: int
    radio_primera: int
    radio_segunda: int
    radio_diagonal: int
    interferencia: int
    punto_diagonal: Tuple[int, ...]
    ruptura_diagonal: int
    motivo: str = ""
    distancia_diagonal: int = 0
    testigo_diagonal: Tuple[int, ...] = ()
    residuo_diagonal: Tuple[int, ...] = ()


@dataclass(frozen=True)
class DetalleCelda:
    """Costo exacto de una celda de la malla capacidad-balance (anillo 18b).

    `estado` es `"entera"` si la celda tiene plan entero, `"racional"` si solo
    tiene plan racional y `"vacia"` si ni siquiera la relajacion cierra.
    `costo_entero` es la distancia L1 entera minima de la celda (0 en una
    celda entera); `costo_racional` vale 0 cuando la relajacion cierra y no se
    publica cuando la celda es vacia. `brecha_celda = costo_entero -
    costo_racional` mide el precio exacto de exigir integralidad en esa celda.
    `testigo_x` y `residuo` son el plan entero mas barato y su residuo por
    fila; `obstruccion_local` son las filas con residuo no nulo, el testigo
    local de por que la celda no es entera.
    """

    capacidad: int
    balance: int
    estado: str
    costo_racional: Optional[Fraction]
    costo_entero: Optional[int]
    brecha_celda: Optional[Fraction]
    testigo_x: Tuple[int, ...] = ()
    residuo: Tuple[int, ...] = ()
    obstruccion_local: Tuple[int, ...] = ()


@dataclass(frozen=True)
class EstabilidadCapacidadBalance:
    """Malla exacta de una perturbacion conjunta capacidad-balance (17b).

    Para cada celda `(t, s)` de la malla se separan dos preguntas: si la
    relajacion racional `M x = b(t)`, `l <= x <= u(s)` tiene solucion y si la
    tiene **entera**. Las celdas racionales sin entero son la interferencia
    reticular: el recorte de capacidad y el desplazamiento de balance no
    rompen la igualdad, pero dejan fuera la congruencia.

    `radio_balance` y `radio_capacidad` son los primeros cortes por eje (mayor
    prefijo con plan entero). `radio_capacidad_seguro` y
    `radio_balance_seguro` son la caja `[0, r_c] x [0, r_b]` de mayor area
    ancorada en el origen con **todas** sus celdas enteras; el desempate
    prefiere el radio de capacidad y luego el de balance. `seguro` dice si esa
    caja existe (la celda `(0, 0)` ya entera). `motivo` vale
    `"sin_plan_entero_inicial"` si la celda inicial no es entera y
    `"limite_de_malla"` si la caja segura toca el borde declarado.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    vertice: str
    borde: str
    delta_balance: int
    delta_capacidad: int
    limite_balance: int
    limite_capacidad: int
    radio_balance: int
    radio_capacidad: int
    radio_balance_seguro: int
    radio_capacidad_seguro: int
    seguro: bool
    celdas_racionales: int
    celdas_enteras: int
    interferencias_reticulares: Tuple[Tuple[int, int], ...] = ()
    motivo: str = ""
    #: Anillo 18b: costo exacto de cada celda cuando se pide el detalle.
    detalle_celdas: Tuple[DetalleCelda, ...] = ()
    #: Anillo 19b: curvatura mixta discreta y frontera de Pareto entera.
    geometria: Optional["GeometriaMalla"] = None
    #: Anillo 20b: energia discreta de la malla (curvatura acumulada y
    #: identidad telescopica) cuando se pide.
    energia: Optional["EnergiaMalla"] = None
    #: Anillo 21b: regimen global de curvatura y saltos de la frontera de
    #: Pareto cuando se pide.
    regimen: Optional["RegimenMalla"] = None


@dataclass(frozen=True)
class GeometriaMalla:
    """Curvatura mixta discreta y frontera de Pareto de una malla (anillo 19b).

    Sobre el costo entero `C(t, s)` de cada celda, con `t` el paso de
    capacidad y `s` el de balance, la curvatura mixta es la diferencia cruzada

        kappa(t, s) = C(t, s) + C(t+1, s+1) - C(t+1, s) - C(t, s+1).

    Un `kappa > 0` es un **choque superaditivo**: apretar capacidad y mover el
    balance a la vez cuesta mas que la suma de los dos movimientos por
    separado. `monotonia_capacidad` es `"no_decreciente"` si ningun par de
    celdas comparables baja el costo al recortar capacidad,
    `"no_monotona"` si alguna vez baja y `"indefinida"` si no hay dos celdas
    comparables. `monotonia_balance` mide lo mismo a lo largo del eje de
    balance. `frontera_pareto_entera` es el conjunto de pares
    `(costo_entero, costo_racional)` no dominados: ningun otro par es menor o
    igual en ambas coordenadas con una desigualdad estricta. Todos los valores
    son enteros o `Fraction`; no hay `float` en la cuenta.
    """

    monotonia_capacidad: str
    monotonia_balance: str
    choques_superaditivos: Tuple[Tuple[int, int, int], ...] = ()
    frontera_pareto_entera: Tuple[Tuple[int, Fraction], ...] = ()


@dataclass(frozen=True)
class EnergiaMalla:
    """Energia discreta y teorema telescopico de una malla (anillo 20b).

    Sobre el costo entero `C(t, s)` de cada celda, la curvatura mixta

        kappa(t, s) = C(t, s) + C(t+1, s+1) - C(t+1, s) - C(t, s+1)

    es la derivada discreta `Delta_t Delta_s C`. La suma sobre todos los
    bloques completos es la **curvatura acumulada** y el teorema telescopico
    la ata a la frontera de la region:

        sum_{t,s} kappa(t, s) = sum_v w(v) C(v),

    con `w(v)` la incidencia orientada de cada vertice en los bloques
    completos (en un rectangulo lleno, `w` solo deja los cuatro vertices de
    las esquinas). `borde_telescopico` publica el lado derecho y
    `identidad_telescopica` comprueba la igualdad exacta.

    `excedente_marginal` suma las curvaturas positivas, `deficit_marginal`
    las negativas (con signo) y `excedente_neto` su suma. La identidad
    `excedente_neto = excedente_marginal + deficit_marginal` es exacta.

    `celdas_envolvente_pareto` son las celdas cuyo par
    `(costo_entero, costo_racional)` es no dominado, y
    `excedente_pareto_vs_caja` suma el costo entero de esas celdas cuando
    caen fuera de la caja segura (coste cero); mide lo que la envolvente
    paga por salir de la region entera.
    """

    curvatura_acumulada: int
    borde_telescopico: int
    identidad_telescopica: bool
    excedente_marginal: int
    deficit_marginal: int
    excedente_neto: int
    celdas_envolvente_pareto: Tuple[Tuple[int, int], ...] = ()
    excedente_pareto_vs_caja: int = 0


@dataclass(frozen=True)
class RegimenMalla:
    """Regimen global de curvatura de una malla exacta (anillo 21b).

    La energia del 20b separa la curvatura positiva de la negativa. El 21b
    lee esa separacion como un **regimen** de la superficie de costo entero
    `C(t, s)`:

    - `aditivo_separable` si `kappa(t, s) = 0` en todo bloque completo: el
      costo se escribe como suma de una funcion de capacidad y otra de
      balance;
    - `supermodular_global` si toda curvatura no nula es positiva: apretar
      capacidad y mover balance a la vez nunca abarata el corte;
    - `submodular_global` si toda curvatura no nula es negativa: los dos
      ejes se sustituyen entre si;
    - `mixto` cuando conviven choques positivos y negativos.

    `flujo_superaditivo = sum_{kappa > 0} kappa >= 0` y
    `flujo_subaditivo = sum_{kappa < 0} kappa <= 0`; su suma es la curvatura
    acumulada del 20b. `saltos_frontera_pareto` mide, para cada celda de la
    envolvente, el menor incremento entero de costo al pisar un vecino
    inmediato `(t+1, s)` o `(t, s+1)` que ya cae fuera de la envolvente: el
    precio minimo de romper la frontera hacia arriba. Un vecino fuera de la
    envolvente cuyo costo baja no es un salto y no se publica.
    """

    regimen_curvatura: str
    flujo_superaditivo: int
    flujo_subaditivo: int
    saltos_frontera_pareto: Tuple[Tuple[int, int, int], ...] = ()


@dataclass(frozen=True)
class EspectroGram:
    """Lectura espectral exacta del Gram de ciclos (anillo 22).

    `polinomio_caracteristico` son los coeficientes enteros de
    `det(xI - G)`, de mayor a menor grado y monicos. `menores_principales`
    son los determinantes de las submatrices principales `1..k`; sus cocientes
    son los pivotes de la congruencia `G = L D L^T` y su producto es el
    determinante. `invariantes_smith` son los divisores elementales de `G`
    sobre `Z` (`d_1 | d_2 | ...`), que miden la torsion aritmetica del reticulo
    de ciclos. `rango_f2` es el rango de `G` modulo 2: puede ser menor que el
    rango entero, y esa perdida (`deficit_f2`) es exactamente la torsion
    par. Ningun campo usa `float`: todo se calcula con enteros y `Fraction`.
    """

    polinomio_caracteristico: Tuple[int, ...] = ()
    traza: int = 0
    determinante: int = 0
    rango: int = 0
    norma_frobenius: int = 0
    menores_principales: Tuple[int, ...] = ()
    pivotes_congruencia: Tuple[Fraction, ...] = ()
    inercia_positiva: int = 0
    inercia_negativa: int = 0
    inercia_cero: int = 0
    invariantes_smith: Tuple[int, ...] = ()
    rango_f2: int = 0
    deficit_f2: int = 0
    valuacion_2: int = 0


@dataclass(frozen=True)
class GramOrientado:
    """Gram orientado de los ciclos y su lectura aritmetica (anillo 23a).

    `matriz_incidencia` es `B~_C`, la incidencia ciclo-arista con signos: cada
    ciclo fundamental recorre el camino del bosque y cierra por la cuerda, con
    `+1` cuando la arista se recorre en el sentido canonico `(min, max)` y `-1`
    en el contrario. `matriz_gram` es `G~ = B~_C B~_C^T`. A diferencia del Gram
    no orientado del anillo 21, `bosques_generadores = det(G~)` es **el numero
    de bosques generadores** (arboles de expansion por componente) por el
    teorema de Kirchhoff; se contrasta con el determinante de un menor del
    laplaciano. `diferencia_det_paridad` publica `det(G) - det(G~)`: la brecha
    que la orientacion cierra (K4: `20 - 16 = 4`).

    `invariantes_smith` son los divisores elementales de `G~` sobre `Z`.
    `rango_orientado_f2` es el rango de `B~_C` sobre `F_2` (siempre `b_1`: la
    base fundamental es triangular por cuerdas) y `deficit_f2_orientado` su
    perdida, cero. `rango_gram_orientado_f2` es el rango de `G~` sobre `F_2`,
    que si puede ser menor: K4 tiene `(1, 4, 4)` y pierde dos unidades pares.
    Ningun campo usa `float`: enteros y `Fraction` solamente.
    """

    matriz_incidencia: Tuple[Tuple[int, ...], ...] = ()
    matriz_gram: Tuple[Tuple[int, ...], ...] = ()
    bosques_generadores: int = 0
    determinante_no_orientado: int = 0
    diferencia_det_paridad: int = 0
    invariantes_smith: Tuple[int, ...] = ()
    rango_orientado_f2: int = 0
    deficit_f2_orientado: int = 0
    rango_gram_orientado_f2: int = 0
    deficit_gram_orientado_f2: int = 0
    valuacion_2_orientada: int = 0


@dataclass(frozen=True)
class HodgeCiclos:
    """Flujo armonico minimo de una holonomia entera (anillo 23b).

    Con `G~` invertible sobre `Q`, la unica corriente `f` con `B~_C f = w` que
    minimiza `sum_e f(e)^2` es la armonica

        f = B~_C^T G~^{-1} w = (1 / tau) B~_C^T adj(G~) w,

    con `tau = det(G~)`. La adjunta es entera (`G~ adj(G~) = tau I`), de modo
    que `f` es racional con denominador `tau` y su energia es

        E_Hodge(w) = w^T G~^{-1} w = (1 / tau) w^T adj(G~) w >= 0.

    La holonomia canonica publicada es `w = (1, ..., 1)`: una vuelta por cada
    ciclo fundamental. `flujo_armonico` tiene una entrada por arista del
    nervio, incluidas las que ningun ciclo usa (alli vale cero).
    """

    holonomia: Tuple[int, ...] = ()
    adjunta_gram: Tuple[Tuple[int, ...], ...] = ()
    flujo_armonico: Tuple[Fraction, ...] = ()
    energia_hodge: Fraction = Fraction(0)


@dataclass(frozen=True)
class CotasEspectralesGram:
    """Cotas racionales exactas del espectro de `G~` (anillo 23c).

    Para una matriz simetrica definida positiva `n x n` con determinante `tau`
    y adjunta `adj(G~)`:

        lambda_min >= tau / tr(adj(G~)),      lambda_max <= tr(G~).

    Las dos cotas son racionales, se calculan sin raices y sin `float`, y su
    cociente `kappa_cota = lambda_max_cota / lambda_min_cota` acota el numero de
    condicion. `polinomio_caracteristico` se verifica con
    `chi(0) = (-1)^n tau != 0` y Cayley-Hamilton; para K4 el espectro exacto es
    `{1, 4, 4}`, las cotas son `2/3 <= lambda <= 9` y `kappa_cota = 27/2`.
    """

    lambda_min_cota: Fraction = Fraction(0)
    lambda_max_cota: int = 0
    kappa_cota: Fraction = Fraction(0)
    polinomio_caracteristico: Tuple[int, ...] = ()


@dataclass(frozen=True)
class HodgeHelmholtz:
    """Descomposicion ortogonal discreta de un flujo de interfaz (anillo 24a).

    Sea `D` la incidencia nodo-arista orientada `(min, max)` del nervio y
    `f` el flujo canonico de prueba `(1, ..., 1) in Z^{|E|}`. El flujo se
    separa de forma exacta en

        f = f_grad + f_ciclo,
        f_ciclo = (1 / tau) B~_C^T adj(G~) B~_C f,
        f_grad = f - f_ciclo.

    `f_ciclo` es la proyeccion ortogonal de `f` sobre el espacio de ciclos:
    `D f_ciclo = 0` (solenoidal puro) y `B~_C f_grad = 0` (irrotacional puro).
    Las energias son racionales exactas y cumplen el **Teorema de Pitagoras
    discreto** `||f||^2 = ||f_grad||^2 + ||f_ciclo||^2`; la razon de
    frustracion ciclica `rho = ||f_ciclo||^2 / ||f||^2` vive en `[0, 1]`.
    Ningun campo usa `float`: enteros y `Fraction` solamente.
    """

    incidencia_nodos: Tuple[Tuple[int, ...], ...] = ()
    flujo_interfaz: Tuple[int, ...] = ()
    flujo_ciclico: Tuple[Fraction, ...] = ()
    flujo_gradiente: Tuple[Fraction, ...] = ()
    energia_total: int = 0
    energia_gradiente: Fraction = Fraction(0)
    energia_ciclica: Fraction = Fraction(0)
    razon_frustracion_ciclica: Fraction = Fraction(0)
    conservacion_nodal: bool = True
    holonomia_nula_gradiente: bool = True
    ortogonalidad_hodge: bool = True
    pitagoras_discreto: bool = True


@dataclass(frozen=True)
class ProyectorHodgeFoster:
    """Proyector ciclico entero escalado y ley exacta de Foster (anillo 24b).

    Con `Pi_C = B~_C^T adj(G~) B~_C in Z^{|E| x |E|}` y
    `Pi_grad = tau I - Pi_C`, se verifica `Pi_C^2 = tau Pi_C`,
    `Pi_grad^2 = tau Pi_grad` y `Pi_C Pi_grad = 0`. Las trazas cuentan los
    grados de libertad: `tr(Pi_C) = tau b_1` y
    `tr(Pi_grad) = tau (|V| - c)`. La resistencia efectiva por interfaz es

        R_eff(e) = (Pi_grad)_{ee} / tau in Q cap [0, 1],

    y la **ley exacta de Foster** cierra `sum_e R_eff(e) = |V| - c`: un puente
    aporta `1`, una arista en un triangulo `2/3`, cada arista de K4 `1/2`.
    """

    proyector_ciclico: Tuple[Tuple[int, ...], ...] = ()
    proyector_gradiente: Tuple[Tuple[int, ...], ...] = ()
    tau: int = 1
    idempotencia_ciclica: bool = True
    idempotencia_gradiente: bool = True
    ortogonalidad_proyectores: bool = True
    traza_ciclica: int = 0
    traza_gradiente: int = 0
    traza_ciclica_esperada: int = 0
    traza_gradiente_esperada: int = 0
    resistencias_efectivas: Tuple[Fraction, ...] = ()
    suma_resistencias: Fraction = Fraction(0)
    suma_resistencias_esperada: int = 0
    ley_foster: bool = True


@dataclass(frozen=True)
class CotasPotenciaGram:
    """Invariancia de gauge y refinamiento cuadratico del espectro (24c).

    Un cambio de base unimodular `U in GL_{b_1}(Z)` de los ciclos
    fundamentales transforma `B~_C -> U B~_C`, pero deja intactos el proyector
    `Pi_C` y las resistencias efectivas `R_eff`: son objetos del espacio de
    interfaces, no de la base elegida. El refinamiento cuadratico usa los
    rastros `tr(G~^2)` y `tr(adj(G~)^2)` para acotar sin raices ni `float`:

        lambda_max <= ceil(sqrt(tr(G~^2))),
        lambda_min >= tau / ceil(sqrt(tr(adj(G~)^2))).

    Las dos cotas racionales quedan dentro de las cotas lineales del anillo
    23c. El signo del polinomio caracteristico se comprueba fuera del intervalo
    refinado: `(-1)^{b_1} chi(x) > 0` por debajo y `chi(x) > 0` por encima.
    """

    matriz_gauge: Tuple[Tuple[int, ...], ...] = ()
    proyector_ciclico_invariante: bool = True
    resistencias_invariantes: bool = True
    traza_gram_cuadrado: int = 0
    traza_adjunta_cuadrado: int = 0
    raiz_techo_gram: int = 0
    raiz_techo_adjunta: int = 0
    lambda_min_cuad: Fraction = Fraction(0)
    lambda_max_cuad: int = 0
    kappa_cuad: Fraction = Fraction(0)
    signo_bajo_positivo: bool = True
    signo_alto_positivo: bool = True


@dataclass(frozen=True)
class LaplacianoFosterGlobal:
    """Laplaciano nodal, pseudoinversa exacta y metrica de resistencia (25a).

    Sea `D` la incidencia nodo-arista orientada `(min, max)` del nervio. El
    laplaciano nodal es `L = D D^T in Z^{|V| x |V|}`. Su pseudoinversa de
    Moore-Penrose `L^+ in Q^{|V| x |V|}` se calcula por componente conexa con

        L_C^+ = m (m L_C + J_m)^{-1} - (1/m) J_m,

    que cumple `L L^+ L = L`, `L^+ L L^+ = L^+`, es simetrica y anula las
    filas. El potencial armonico `phi = L^+ (D f)` reconstruye la parte
    gradiente del flujo canonico: `D^T phi = f_grad` (anillo 24a). La matriz
    de resistencia nodal `R_nodal(u, v) = (e_u - e_v)^T L^+ (e_u - e_v)` es una
    metrica sobre cada componente, coincide con `R_eff(e)` en cada arista y su
    indice de Kirchhoff cierra `Kf(C_r) = sum_{u<v} R_nodal(u, v) =
    |C_r| tr(L^+_{C_r})`. Ningun campo usa `float`: enteros y `Fraction`.
    """

    laplaciano_nodos: Tuple[Tuple[int, ...], ...] = ()
    pseudoinversa_laplaciana: Tuple[Tuple[Fraction, ...], ...] = ()
    divergencia_nodal: Tuple[int, ...] = ()
    potencial_armonico: Tuple[Fraction, ...] = ()
    flujo_gradiente_reconstruido: Tuple[Fraction, ...] = ()
    matriz_resistencia_nodal: Tuple[Tuple[Fraction, ...], ...] = ()
    kirchhoff_por_componente: Tuple[Fraction, ...] = ()
    kirchhoff_esperado_por_componente: Tuple[Fraction, ...] = ()
    indice_kirchhoff: Fraction = Fraction(0)
    pseudoinversa_valida: bool = True
    simetria_pseudoinversa: bool = True
    filas_nulas_pseudoinversa: bool = True
    potencial_reconstruye_gradiente: bool = True
    desigualdad_triangular: bool = True
    identidad_arista: bool = True
    indice_kirchhoff_cerrado: bool = True


@dataclass(frozen=True)
class CirugiaKirchhoff:
    """Borrado-contraccion de aristas y conteo exacto de arboles (25b).

    Para cada arista `e` de la componente `C_e`, con `F_e` el producto de los
    arboles de las demas componentes, se publican

        tau(borrada)  = F_e * tau(C_e \\ e)     (0 si `e` es puente),
        tau(contraida)= F_e * tau(C_e / e)     (>= 1 siempre),
        tau(total)    = F_e * tau(C_e),

    de modo que la identidad de borrado-contraccion cierra
    `tau(borrada) + tau(contraida) = tau(total)` y la ley de resistencia
    exacta da `tau(contraida) = tau(total) * R_eff(e)`. En K4 se obtiene
    `16 = 8 + 8` en las seis aristas; en un puente, `1 = 0 + 1`. `es_puente`
    marca las aristas cuya supresion desconecta su componente.
    """

    aristas: Tuple[Tuple[int, ...], ...] = ()
    bosques_totales: int = 1
    bosques_por_componente: Tuple[int, ...] = ()
    tau_borrada: Tuple[int, ...] = ()
    tau_contraida: Tuple[int, ...] = ()
    es_puente: Tuple[bool, ...] = ()
    resistencias_efectivas: Tuple[Fraction, ...] = ()
    cirugia_cierra: bool = True
    identidad_resistencia: bool = True


@dataclass(frozen=True)
class DualidadMatrixTree:
    """Dualidad nodal-ciclica: cofactores uniformes y `det(G~)` (25c).

    Para cada componente conexa `C_r`, todo cofactor del laplaciano nodal
    `L_{C_r} = D_{C_r} D_{C_r}^T` (borrando una fila y su misma columna) vale
    el numero de arboles `tau(C_r)`; y el Gram orientado de los ciclos de esa
    componente cumple `det(G~_{C_r}) = tau(C_r)`. La igualdad se comprueba en
    enteros puros, sin `float`: `cofactores_uniformes` afirma que todos los
    cofactores de una componente coinciden y `equivalencia_nodal_ciclica` que
    ese valor comun es `det(G~_{C_r})`.
    """

    componentes: Tuple[int, ...] = ()
    cofactores: Tuple[Tuple[int, ...], ...] = ()
    determinantes_gram: Tuple[int, ...] = ()
    cofactores_uniformes: bool = True
    equivalencia_nodal_ciclica: bool = True


@dataclass(frozen=True)
class ZetaEspectralLaplaciano:
    """Funcion zeta espectral exacta del laplaciano nodal (26a).

    Para un nervio con `c` componentes conexas y `n` vertices, el laplaciano
    `L = D D^T` tiene `zeta(0) = n - c` valores propios positivos (sin raices:
    es el rango). Sus momentos enteros son `zeta(-k) = tr(L^k)` para `k = 1,
    2, 3`. La parte polar en `s = 1` es `tr(L^+)` y el determinante
    regularizado es `det*(L) = prod_{lambda > 0} lambda`. La identidad de
    Kirchhoff da, componente a componente,

        det*(L_C) = |C| tau(C),     tr(L_C^+) = Kf(C) / |C|,

    de modo que ambos lados se comprueban en enteros y `Fraction`, sin
    `float`. `momento_uno_cierra` afirma `tr(L) = 2|E|` y
    `momento_dos_cierra` afirma `tr(L^2) = sum_v deg(v)^2 + 2|E|`.
    """

    componentes: Tuple[int, ...] = ()
    zeta_cero: int = 0
    momentos: Tuple[int, ...] = ()
    traza_pseudoinversa: Fraction = Fraction(0)
    determinante_regularizado: int = 1
    producto_arboles: int = 1
    indice_kirchhoff: Fraction = Fraction(0)
    momento_uno_cierra: bool = True
    momento_dos_cierra: bool = True
    determinante_cierra: bool = True
    polar_cierra: bool = True


@dataclass(frozen=True)
class ZetaIharaBass:
    """Zeta de Ihara-Bass como polinomio entero (26b).

    La identidad de Bass escribe la inversa de la zeta de Ihara como

        Z_Gamma(u)^-1 = (1 - u^2)^(|E| - |V|) det(I - uA + u^2(D - I)),

    un polinomio con coeficientes enteros, termino constante `1` y grado a lo
    sumo `2|E|` (igual a `2|E|` cuando el componente no tiene hojas). En un
    arbol la zeta es trivial y el polinomio vale `1`. El motor calcula
    `det(I - uA + u^2(D - I))` sobre
    `Z[u]` por Bareiss entero, multiplica por `(1 - u^2)` la potencia exacta
    y contrasta el resultado con el determinante entero evaluado en
    `u = 0, 1, ..., 2|E|`: como ambos lados tienen grado a lo sumo `2|E|`,
    coincidir en `2|E| + 1` puntos certifica la igualdad. `anula_en_uno`
    afirma que `Z^-1(1) = 0` si el nervio tiene algun ciclo y vale `1` si es
    un bosque; `orden_en_uno` y `coeficiente_orden` publican el orden de
    anulacion y el coeficiente de `(u - 1)^orden`.
    """

    coeficientes: Tuple[int, ...] = ()
    grado: int = 0
    cota_grado: int = 0
    constante: int = 1
    valor_en_uno: int = 1
    orden_en_uno: int = 0
    coeficiente_orden: int = 1
    identidad_bass: bool = True
    identidad_arboles: bool = True
    grado_cierra: bool = True
    constante_unidad: bool = True
    anula_en_uno: bool = True


@dataclass(frozen=True)
class CurvaturaRicciForman:
    """Curvatura de Ricci-Forman discreta por arista y escalar (26c).

    Para una arista `e = uv` con `t(e)` triangulos que la contienen,

        Ric_F(e) = 4 - deg(u) - deg(v) + 3 t(e),

    y la curvatura escalar de un vertice es `Scal_F(v) = sum_{e > v} Ric_F(e)`.
    La suma total cierra en enteros puros:

        sum_e Ric_F(e) = 4|E| - sum_v deg(v)^2 + 9 T,

    con `T` el numero de triangulos. En `K4` cada arista vale `+4` y el total
    `+24`; en `K3` cada arista vale `+3` y el total `+9`; en un unico enlace
    el total vale `+2`.
    """

    aristas: Tuple[Tuple[int, ...], ...] = ()
    curvaturas: Tuple[int, ...] = ()
    escalares: Tuple[int, ...] = ()
    total: int = 0
    formula_total: int = 0
    triangulos: int = 0
    aristas_cierran: bool = True
    escalares_cierran: bool = True
    total_cierra: bool = True


@dataclass(frozen=True)
class OperadorHashimoto:
    """Operador de Hashimoto: adyacencia de arcos no retrocedentes (27a).

    Para un nervio con `m = |E|` aristas, sea `A` el conjunto de sus `2m` arcos
    orientados `(u, v)` y `(v, u)`. La matriz de Hashimoto `B` es la adyacencia
    de `A` a `A`: `B[(u, v)][(v, w)] = 1` si `w != u` y `0` en otro caso; un
    arco no puede continuar retrocediendo sobre si mismo. `B` es una matriz
    `{0, 1}^{2m x 2m}` cuyo numero de unos es `sum_e (deg(u) + deg(v) - 2)`.
    El motor calcula `det(I - uB)` sobre `Z[u]` por Bareiss entero y lo
    contrasta, coeficiente a coeficiente, con la zeta de Ihara-Bass del anillo
    26b: la identidad `det(I - uB) = Z_Gamma(u)^-1` debe cerrar. Si el nervio no
    tiene aristas, `arcos` y `matriz` quedan vacios y `det(I - uB) = 1`.
    """

    arcos: Tuple[Tuple[int, ...], ...] = ()
    matriz: Tuple[Tuple[int, ...], ...] = ()
    coeficientes: Tuple[int, ...] = ()
    grado: int = 0
    cota_grado: int = 0
    numero_arcos: int = 0
    suma_salidas: int = 0
    coincide_con_bass: bool = True
    matriz_cierra: bool = True


@dataclass(frozen=True)
class FormulaExplicitaIhara:
    """Formula explicita de Ihara: momentos `tr(B^k)` y su identidad (27b).

    Con `N_k = tr(B^k)` para `k = 1, ..., 6`, la formula explicita afirma
    `N_1 = N_2 = 0` y `N_3 = 6T`, con `T` el numero de triangulos, y la
    identidad entre la inversa de la zeta y su derivada:

        Z^{-1}(u) * (sum_{k=1..6} N_k u^{k-1}) = -d/du Z^{-1}(u)  (mod u^6).

    El motor trunca a grado `6` y comprueba en enteros puros que los seis
    primeros coeficientes de la diferencia se anulan.
    """

    momentos: Tuple[int, ...] = ()
    orden_truncado: int = 6
    identidad_cierra: bool = True
    primeros_cierran: bool = True


@dataclass(frozen=True)
class GaussBonnet2D:
    """Curvatura de Gauss-Bonnet 2D por vertice (27c).

    Con `t(e)` triangulos que contienen la arista `e` y `t(v) = 1/2 sum_{e > v}
    t(e)` (entero, porque cada triangulo aporta dos aristas al vertice),

        kappa_v = 6 - 2 deg(v) + t(v).

    La identidad global cierra en enteros puros:

        sum_v kappa_v = 6 chi_2 + (2|E| - 3T),   chi_2 = |V| - |E| + T.

    `es_superficie_triangular_cerrada` exige `2|E| - 3T = 0`, `|E| > 0` y que
    cada arista pertenezca exactamente a dos triangulos (certificado por
    arista). En `K4` las cuatro curvaturas valen `+3` y la superficie es
    cerrada; en `K3`, `C4` o un unico enlace la identidad cierra pero la
    superficie no lo es.
    """

    curvaturas: Tuple[int, ...] = ()
    total: int = 0
    chi_2: int = 0
    delta_2d: int = 0
    formula_total: int = 0
    triangulos: int = 0
    aristas_en_dos_triangulos: bool = False
    curvaturas_cierran: bool = True
    total_cierra: bool = True
    es_superficie_triangular_cerrada: bool = False


@dataclass(frozen=True)
class GeodesicasPrimasIhara:
    """Geodesicas primas del grafo por traza del operador de Hashimoto (28a).

    Con `N_k = tr(B^k)` los momentos de la adyacencia de arcos no
    retrocedentes, la formula de Mobius entera

        pi_prim(k) = (1/k) sum_{d | k} mu(k/d) N_d

    da el numero de orbitas primarias de longitud `k`. En un grafo sin
    bucles todos los `pi_prim(k)` son pares (cada geodesica se recorre en dos
    orientaciones), de modo que `pi_sin_orientar(k) = pi_prim(k) / 2`. El
    producto de Euler truncado

        prod_{k >= 1} (1 - u^k)^{pi_prim(k)}  =  det(I - uB)  (mod u^7)

    certifica la lectura espectral de los primos. En `K4` la sucesion es
    `(0, 0, 8, 6, 0, 12)` y su mitad `(0, 0, 4, 3, 0, 6)`.
    """

    momentos: Tuple[int, ...] = ()
    primas: Tuple[int, ...] = ()
    primas_sin_orientar: Tuple[int, ...] = ()
    producto_euler: Tuple[int, ...] = ()
    determinante: Tuple[int, ...] = ()
    orden: int = 6
    transformada_cierra: bool = True
    primas_pares: bool = True
    euler_cierra: bool = True


@dataclass(frozen=True)
class EcuacionFuncionalIhara:
    """Ecuacion funcional de Ihara y defecto de regularidad (28b).

    Publica el polinomio de Bass `Q_0(u) = det(I - uA + u^2(D - I))` y
    certifica la identidad

        (1 - u^2)^(|E| - |V|) Q_0(u) = Z_Gamma(u)^-1 = det(I - uB),

    con el exponente movido al otro lado cuando `|E| < |V|`. En un grafo
    regular de grado `q` con `n` vertices, `Q_0` es palindromo de grado `2n` y
    cumple, para `0 <= k <= n`,

        c_{2n-k} = (q - 1)^{n-k} c_k.

    `defecto_funcional` suma `|c_{2n-k} - (q-1)^{n-k} c_k|` y
    `defecto_regularidad = max(deg) - min(deg)` mide cuanto se aparta el grafo
    de la simetria. `simetria_cierra` exige ambas cosas: grafo regular y
    ecuacion funcional exacta.
    """

    q0: Tuple[int, ...] = ()
    coeficientes: Tuple[int, ...] = ()
    exponente: int = 0
    grado: int = 0
    es_regular: bool = False
    grado_regular: int = 0
    defecto_regularidad: int = 0
    defecto_funcional: int = 0
    bass_cierra: bool = True
    funcional_cierra: bool = True
    simetria_cierra: bool = False


@dataclass(frozen=True)
class HodgeSimplicial2D:
    """Hodge simplicial exacto del complejo de banderas de un grafo (28c).

    Con `D` la incidencia vertice-arista y `B_2` el borde arista-triangulo del
    complejo de banderas (`D B_2 = 0`), los numeros de Betti son

        beta_0 = |V| - rango(D),
        beta_1 = |E| - rango(D) - rango(B_2),
        beta_2 = T - rango(B_2),

    y cumplen `beta_0 - beta_1 + beta_2 = |V| - |E| + T`. Sobre el flujo
    constante `f = 1` el motor descompone, con proyecciones exactas de Gram
    sobre columnas independientes,

        f = gradiente + rizo + armonico,   gradiente in im(D^T),
        rizo in im(B_2),                   armonico in ker(D) cap ker(B_2^T).

    Las tres partes son ortogonales dos a dos y la energia cierra por
    Pitagoras en `Fraction`: `|f|^2 = |g|^2 + |c|^2 + |h|^2`. En `K4` las
    energias valen `6 = 5 + 1 + 0`; en `C4` el armonico no nulo da
    `4 = 3 + 0 + 1`.
    """

    aristas: Tuple[Tuple[int, int], ...] = ()
    triangulos: Tuple[Tuple[int, int, int], ...] = ()
    incidencia: Tuple[Tuple[int, ...], ...] = ()
    borde_2: Tuple[Tuple[int, ...], ...] = ()
    laplaciano_1: Tuple[Tuple[int, ...], ...] = ()
    laplaciano_2: Tuple[Tuple[int, ...], ...] = ()
    betti: Tuple[int, int, int] = (0, 0, 0)
    chi: int = 0
    gradiente: Tuple[Fraction, ...] = ()
    rizo: Tuple[Fraction, ...] = ()
    armonico: Tuple[Fraction, ...] = ()
    energia_total: Fraction = Fraction(0)
    energia_gradiente: Fraction = Fraction(0)
    energia_rizo: Fraction = Fraction(0)
    energia_armonica: Fraction = Fraction(0)
    borde_anula: bool = True
    euler_poincare: bool = True
    gradiente_exacto: bool = True
    rizo_exacto: bool = True
    armonico_en_nucleo: bool = True
    ortogonalidades_cierran: bool = True
    pitagoras_cierra: bool = True
    descomposicion_cierra: bool = True


@dataclass(frozen=True)
class EnergiaDirichletTellegen:
    """Energia de Dirichlet-Thomson-Tellegen del flujo constante (29a).

    Con `D` la incidencia nodo-arista, `b = D f` la divergencia del flujo
    canonico `f = (1, ..., 1)`, `L = D D^T` y `phi = L^+ b`, la parte
    gradiente es `g = D^T phi`. La energia util (Dirichlet/Thomson) es

        E_util = |g|^2 = <phi, b>,

    la identidad de Tellegen entre la potencia inyectada y la disipada. El
    residuo `p = f - g` vive en `ker(D)` y se parte en rizo y armonico, de
    modo que

        |f|^2 = E_util + E_parasita = E_util + E_rizo + E_armonica.

    En `K4` vale `6 = 5 + 1 + 0`; en `K3`, `3 = 8/3 + 1/3 + 0`; en `C4`,
    `4 = 3 + 0 + 1`.
    """

    aristas: Tuple[Tuple[int, int], ...] = ()
    divergencia: Tuple[int, ...] = ()
    potencial: Tuple[Fraction, ...] = ()
    gradiente: Tuple[Fraction, ...] = ()
    parasita: Tuple[Fraction, ...] = ()
    energia_total: Fraction = Fraction(0)
    energia_util: Fraction = Fraction(0)
    energia_parasita: Fraction = Fraction(0)
    energia_rizo: Fraction = Fraction(0)
    energia_armonica: Fraction = Fraction(0)
    tellegen: Fraction = Fraction(0)
    gradiente_reconstruye: bool = True
    divergencia_nula: bool = True
    pitagoras_cierra: bool = True
    tellegen_cierra: bool = True
    rizo_cierra: bool = True
    descomposicion_cierra: bool = True


@dataclass(frozen=True)
class CapacidadCorteEnergia:
    """Capacidad de corte entera y resistencia de Foster por par (29b).

    Para cada par `(u, v)` de la misma componente, el flujo maximo entero
    `Phi(u, v)` sobre capacidades unitarias coincide con el corte minimo
    `|delta(S)|`. La resistencia efectiva `R(u, v) = (e_u - e_v)^T L^+ (e_u -
    e_v)` cumple la cota de Rayleigh-Foster

        R(u, v) * Phi(u, v) >= 1,

    y `Phi(u, v) <= min(deg u, deg v)`. La capacidad global es el minimo de
    `Phi` sobre los pares; vale `0` si el grafo desconecta.
    """

    aristas: Tuple[Tuple[int, int], ...] = ()
    grados: Tuple[int, ...] = ()
    pares: Tuple[Tuple[int, int], ...] = ()
    flujos: Tuple[int, ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    productos: Tuple[Fraction, ...] = ()
    lados: Tuple[Tuple[int, ...], ...] = ()
    tamanos: Tuple[int, ...] = ()
    flujo_global: int = 0
    par_critico: Tuple[int, int] = (-1, -1)
    corte_global: int = 0
    foster_cierra: bool = True
    cota_grado_cierra: bool = True
    corte_cierra: bool = True
    global_cierra: bool = True
    capacidad_cierra: bool = True


@dataclass(frozen=True)
class AutonomiaCheegerModular:
    """Autonomia modular y constante de Cheeger exacta (29c).

    Para cada subconjunto `S` con `0 < vol(S) <= vol(G)/2` se mide

        h(S) = |delta(S)| / vol(S),   alpha(S) = 1 - h(S) = 2|E(S)|/vol(S).

    La constante de Cheeger es `h = min_S h(S)` y la autonomia modular
    `alpha = 1 - h`. Sobre el conjunto critico `S*` el vector
    `z = 1_{S*} - (vol(S*)/vol(G)) 1` da el cociente de Rayleigh

        R(z) = z^T L z / z^T D z
             = |delta(S*)| vol(G) / (vol(S*) (vol(G) - vol(S*))).

    El recibo certifica la banda necesaria de Cheeger `h^2/2 <= R(z) <= 2h`:
    la cota superior es la desigualdad superior evaluada en el vector de
    prueba (`lambda_1 <= R(z) <= 2h`); la inferior es la condicion necesaria
    que una violacion refutaria. En `K4`, `h = 2/3` y `alpha = 1/3`; en
    `C4`, `h = 1/2` y `alpha = 1/2`.
    """

    grados: Tuple[int, ...] = ()
    volumen: int = 0
    conjuntos: Tuple[Tuple[int, ...], ...] = ()
    cortes: Tuple[int, ...] = ()
    ratios: Tuple[Fraction, ...] = ()
    h: Fraction = Fraction(0)
    autonomia: Fraction = Fraction(1)
    conjunto_critico: Tuple[int, ...] = ()
    volumen_critico: int = 0
    corte_critico: int = 0
    internas_criticas: int = 0
    vector_prueba: Tuple[Fraction, ...] = ()
    rayleigh: Fraction = Fraction(0)
    cota_inferior: Fraction = Fraction(0)
    cota_superior: Fraction = Fraction(0)
    rayleigh_en_banda: bool = True
    rayleigh_cierra: bool = True
    autonomia_cierra: bool = True
    cheeger_cierra: bool = True


@dataclass(frozen=True)
class SensibilidadEnergeticaEnlace:
    """Sensibilidad de la energia util al borrado de una arista (30a).

    Con el flujo constante `f = 1` del anillo 29, el potencial es
    `phi = L^+ b` y el gradiente `g = D^T phi`. La potencia de cada arista es
    `P_e = g_e^2` y suma la energia util `E_util = sum_e P_e = <phi, b>`.
    Por la identidad de rango uno de la resolvente, borrar una arista no
    puente sube la energia en

        Delta E(e) = P_e / (1 - R_eff(e)),

    donde `R_eff(e) = (e_u - e_v)^T L^+ (e_u - e_v)` es la resistencia
    efectiva entre sus extremos. La formula exige `R_eff < 1`; en un puente
    `R_eff = 1` y el borrado desconecta, por lo que no se publica `Delta E`.
    La arista critica maximiza `Delta E` entre las no puente. En `K4` vale
    `Delta E(0, 3) = 9/2` con `P = 9/4` y `R_eff = 1/2`.
    """

    aristas: Tuple[Tuple[int, int], ...] = ()
    potencias: Tuple[Fraction, ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    energias: Tuple[Fraction, ...] = ()
    es_puente: Tuple[bool, ...] = ()
    suma_potencias: Fraction = Fraction(0)
    energia_util: Fraction = Fraction(0)
    arista_critica: Tuple[int, int] = (-1, -1)
    potencia_critica: Fraction = Fraction(0)
    energia_critica: Fraction = Fraction(0)
    potencias_suman: bool = True
    n1_cierra: bool = True
    sensibilidad_cierra: bool = True


@dataclass(frozen=True)
class CentralidadInformacionRed:
    """Centralidad de informacion de Stephenson-Zelen (30b).

    Por componente conexa de `m >= 2` vertices se mide la resistencia total
    `R_tot(u) = sum_v R(u, v)` y el indice de Kirchhoff
    `Kf = sum_{u<v} R(u, v) = m Tr(L^+)`. La centralidad de informacion es

        I(u) = m / R_tot(u) = (L^+_uu + Kf / m^2)^{-1},

    de modo que `sum_u R_tot(u) = 2 Kf` y `R_tot(u) = m L^+_uu + Kf / m`.
    Un vertice aislado publica centralidad `0`. El nodo central maximiza
    `I`; en `K4` vale `I = 8/3`, en `K3` `9/4`, en `C4` `8/5` y en `P4`
    `1` en los nodos interiores y `2/3` en los extremos.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    resistencias_totales: Tuple[Fraction, ...] = ()
    centralidades: Tuple[Fraction, ...] = ()
    kirchhoff: Tuple[Fraction, ...] = ()
    nodo_central: int = -1
    centralidad_maxima: Fraction = Fraction(0)
    suma_resistencias: Fraction = Fraction(0)
    kirchhoff_total: Fraction = Fraction(0)
    kirchhoff_cierra: bool = True
    identidad_cierra: bool = True
    centralidad_cierra: bool = True


@dataclass(frozen=True)
class ParticionAutonomiaDual:
    """Particion de Cheeger por componente y flujo de Gauss-Kirchhoff (30c).

    Por componente conexa `C` se elige el subconjunto propio `S*` con
    `0 < vol_C(S*) <= vol_C(C)/2` que minimiza `|delta_C(S)| / vol_C(S)`.
    Con `T = C \\ S*` la autonomia modular es `alpha(S) = 2|E(S)|/vol(S)`.
    El flujo de Gauss de la frontera,

        Phi_Gauss(S*) = sum_{e in delta(S*)} s_e f_e,

    con `s_e = +1` si la arista entra en `S*` y `-1` si sale, coincide por el
    teorema de la divergencia con `sum_{v in S*} b_v` para `f = 1`. Como
    `vol(S*) <= vol(T)` comparten frontera, la autonomia correcta del
    complemento satisface `alpha(S*) <= alpha(T)`; la direccion contraria
    falla en `K3`, donde `alpha(S*) = 0 < 1/2 = alpha(T)`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    conjuntos: Tuple[Tuple[int, ...], ...] = ()
    complementos: Tuple[Tuple[int, ...], ...] = ()
    cortes: Tuple[int, ...] = ()
    volumenes: Tuple[int, ...] = ()
    volumenes_complemento: Tuple[int, ...] = ()
    autonomias: Tuple[Fraction, ...] = ()
    autonomias_complemento: Tuple[Fraction, ...] = ()
    flujos_gauss: Tuple[int, ...] = ()
    flujos_frontera: Tuple[int, ...] = ()
    gauss_cierra: bool = True
    dual_cierra: bool = True
    particion_cierra: bool = True


@dataclass(frozen=True)
class DistribucionContingenciaLodf:
    """Distribucion de contingencia por LODF y reciprocidad de Maxwell (31a).

    Con la incidencia `D` y la pseudoinversa `L^+` se publica

        X = D L^+ D^T en Q^{|E| x |E|}.

    La matriz `X` es simetrica (reciprocidad de Maxwell-Rayleigh),
    idempotente (`X^2 = X`) y su diagonal es la resistencia efectiva
    `X_{e,e} = R_eff(e)`. Para una arista no puente `e` el factor de
    distribucion de contingencias es

        LODF(e' <- e) = X_{e',e} / (1 - R_eff(e)),

    y el flujo de la red tras perder `e`, conservando la misma divergencia
    `b = D 1`, satisface `g^{G \\ e}_{e'} = g_{e'} + LODF(e' <- e) g_e`.
    La conservacion nodal se escribe con el signo de salida
    `s_u(e') = +1` si `e'` sale de `u` y `-1` si entra:

        sum_{e' en delta(u), e' != e} s_u(e') LODF(e' <- e) = s_u(e),

    con `s_u(e)` el signo de la arista retirada en `u`. En el origen de `e`
    la suma vale `1`; en el destino vale `-1`; fuera de `e`, `0`. Con la
    incidencia cruda `D` la suma en el origen da `-1`, por lo que el signo de
    salida no es cosmetico. En `K4` los LODF no nulos valen `+-1/2`
    y en `C4` `+-1`; una arista puente (`R_eff = 1`) no publica LODF. La
    arista critica maximiza la redistribucion absoluta
    `sum_{e' != e} |LODF(e' <- e) g_e|`.
    """

    aristas: Tuple[Tuple[int, int], ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    es_puente: Tuple[bool, ...] = ()
    matriz_x: Tuple[Tuple[Fraction, ...], ...] = ()
    lodf: Tuple[Tuple[int, int, Fraction], ...] = ()
    flujo_base: Tuple[Fraction, ...] = ()
    simetria_x_cierra: bool = True
    idempotencia_x_cierra: bool = True
    diagonal_x_cierra: bool = True
    conservacion_cierra: bool = True
    contingencia_cierra: bool = True
    arista_critica: Tuple[int, int] = (-1, -1)
    contingencia_critica: Tuple[Tuple[int, int, Fraction], ...] = ()
    contingencia_critica_cierra: bool = True
    lodf_cierra: bool = True


@dataclass(frozen=True)
class MetricaBiarmonicaRed:
    """Metrica biarmonica de la red y su cota de resistencia (31b).

    Con `M2 = (L^+)^2`, la distancia biarmonica al cuadrado entre `u` y `v`
    es

        d_biharm^2(u, v) = (M2)_{uu} + (M2)_{vv} - 2 (M2)_{uv}.

    Para todo par de una misma componente se certifica la cota
    `d_biharm^2(u, v) >= (1/2) R(u, v)^2`, con igualdad en `K4`
    (`1/8 = (1/2)(1/2)^2`) y en `K3` (`2/9 = (1/2)(2/3)^2`). La suma por
    componente obedece la identidad

        B_biharm(C) = sum_{u<v en C} d_biharm^2(u, v)
                    = |C| Tr((L^+_C)^2).

    Los valores exactos son `K4 = 3/4`, `K3 = 2/3`, `C4 = 9/4` y `P4 = 13`.
    El valor `31/9` no se sostiene: en `P4` las seis distancias al cuadrado
    son `3/4, 11/4, 5, 1, 11/4, 3/4`, que suman `13`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    pares: Tuple[Tuple[int, int], ...] = ()
    distancias_cuadradas: Tuple[Fraction, ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    cotas: Tuple[bool, ...] = ()
    trazas: Tuple[Fraction, ...] = ()
    sumas: Tuple[Fraction, ...] = ()
    suma_total: Fraction = Fraction(0)
    cota_cierra: bool = True
    identidad_cierra: bool = True
    metrica_cierra: bool = True


@dataclass(frozen=True)
class AmortiguamientoCapacitivoRed:
    """Amortiguamiento capacitivo por componente (31c).

    Sobre la metrica biarmonica se define, por componente `C` de `m`
    vertices,

        Lambda(C) = Kf(C) / B_biharm(C),

    con `Kf(C) = m Tr(L^+_C)` el indice de Kirchhoff. La desigualdad de
    Cauchy-Schwarz sobre los pares da `Kf^2 <= m (m - 1) B_biharm`; la
    igualdad caracteriza las componentes espectralmente isotropas. En `K4`
    `9 = 9` y `Lambda = 4`; en `K3` `4 = 4` y `Lambda = 3`; en `C4`
    `25 < 27` y `Lambda = 20/9`; en `P4` `100 < 156` y `Lambda = 10/13`.
    Un vertice aislado publica `Kf = B = Lambda = 0` y la igualdad trivial
    `0 = 0`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    kirchhoff: Tuple[Fraction, ...] = ()
    sumas: Tuple[Fraction, ...] = ()
    amortiguamientos: Tuple[Fraction, ...] = ()
    cotas: Tuple[bool, ...] = ()
    isotropias: Tuple[bool, ...] = ()
    cota_cierra: bool = True
    amortiguamiento_cierra: bool = True


@dataclass(frozen=True)
class ContingenciaDobleWoodbury:
    """Contingencias dobles `N-2` de Woodbury-Schur (32a).

    Para cada par no ordenado de aristas `{e1, e2}` se publica el determinante
    de Schur `2 x 2` de `I - X`,

        Delta_2(e1, e2) = (1 - X_{e1,e1})(1 - X_{e2,e2}) - X_{e1,e2}^2,

    que es no negativo porque `X = D L^+ D^T` es una proyeccion ortogonal. El
    criterio exacto de corte doble afirma

        Delta_2(e1, e2) == 0  <=>  quitar `{e1, e2}` desconecta su componente.

    La direccion `=>` se sigue de que el kernel de `I - X` es el espacio de
    cortes: una combinacion soportada en dos aristas que sea un corte solo
    existe si esas dos aristas contienen un corte. Para los pares que no
    desconectan, la identidad de Woodbury con la misma divergencia
    `b = D 1` da el sobrecosto energetico exacto

        Delta E(e1, e2) = [(1 - X_{e2,e2}) g_{e1}^2
                          + 2 X_{e1,e2} g_{e1} g_{e2}
                          + (1 - X_{e1,e1}) g_{e2}^2] / Delta_2(e1, e2),

    y se contrasta contra la resolucion directa de `Gamma \\ {e1, e2}`. En
    `K4` no hay pares criticos y `Delta_2` vale `3/16` o `1/4`; en `C4` los
    seis pares desconectan; en `K3` los tres. El par critico maximiza el
    sobrecosto entre los pares que sobreviven.
    """

    aristas: Tuple[Tuple[int, int], ...] = ()
    pares: Tuple[Tuple[int, int], ...] = ()
    determinantes: Tuple[Fraction, ...] = ()
    desconectan: Tuple[bool, ...] = ()
    sobrecostos: Tuple[Optional[Fraction], ...] = ()
    energia_base: Fraction = Fraction(0)
    par_critico: Tuple[int, int] = (-1, -1)
    sobrecosto_critico: Fraction = Fraction(0)
    criterio_cierra: bool = True
    sobrecosto_cierra: bool = True
    contingencia_doble_cierra: bool = True


@dataclass(frozen=True)
class CurvaturaResistenciaDevriendt:
    """Curvatura nodal de resistencia de Devriendt (32b).

    Sobre cada componente conexa `C` con `m >= 2` vertices se invierte la
    matriz simetrica de resistencias nodales `R_C` (diagonal `0` y
    `R_{uv} = R_eff(u, v)`) y se publica el vector exacto

        kappa = R_C^{-1} 1,   K_tot(C) = 1^T kappa > 0.

    El teorema de Bapat-Klein-Randic garantiza que `R_C` es no singular para
    una componente conexa. Los nodos con `kappa(u) > 0` son los nodos
    frontera expuestos; los de `kappa(u) = 0` son interiores planos. En `K4`
    `kappa = (2/3) 1` y `K_tot = 8/3`; en `K3` `(3/4) 1` y `9/4`; en `C4`
    `(2/5) 1` y `8/5`; en `P4` `(1/3, 0, 0, 1/3)` y `2/3`. Un vertice aislado
    publica `kappa = []` y `K_tot = 0`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    curvaturas: Tuple[Tuple[Fraction, ...], ...] = ()
    curvaturas_totales: Tuple[Fraction, ...] = ()
    nodos_expuestos: Tuple[Tuple[int, ...], ...] = ()
    nodos_planos: Tuple[Tuple[int, ...], ...] = ()
    identidades: Tuple[bool, ...] = ()
    positividades: Tuple[bool, ...] = ()
    identidad_cierra: bool = True
    curvatura_cierra: bool = True


@dataclass(frozen=True)
class MomentosEspectralesSuperiores:
    """Tercer momento espectral y dispersion racional (32c).

    Con `L^+` la pseudoinversa laplaciana, por componente conexa `C` se
    publican las trazas exactas

        T_1(C) = Tr(L^+_C),  T_2(C) = Tr((L^+_C)^2),
        T_3(C) = Tr((L^+_C)^3).

    La desigualdad de momentos de Schatten (Cauchy-Schwarz sobre los
    reciprocas de los autovalores positivos) da

        T_2(C)^2 <= T_1(C) T_3(C),

    y la razon de dispersion espectral

        rho_spec(C) = T_1(C) T_3(C) / T_2(C)^2 >= 1.

    La igualdad caracteriza las componentes con espectro uniforme. En `K4`
    `T_3 = 3/64` y `rho = 1`; en `K3` `2/27` y `1`; en `C4` `17/64` y
    `85/81`; en `P4` `T_3 = 41/8` y `rho = 205/169` (no `37/8` ni
    `185/169`). Un vertice aislado publica `T_1 = T_2 = T_3 = 0` y
    `rho = 0` con la desigualdad trivial.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    trazas_1: Tuple[Fraction, ...] = ()
    trazas_2: Tuple[Fraction, ...] = ()
    trazas_3: Tuple[Fraction, ...] = ()
    dispersiones: Tuple[Fraction, ...] = ()
    cotas: Tuple[bool, ...] = ()
    isotropias: Tuple[bool, ...] = ()
    cota_cierra: bool = True
    momentos_cierra: bool = True


@dataclass(frozen=True)
class MetricaResistenciaFoster:
    """Metrica de resistencia, identidad de Foster y defecto de corte (33a).

    Con `X = D L^+ D^T` y `R_eff(e) = X_{e,e}` la identidad de Foster
    escribe la traza de la proyeccion sobre las aristas como

        Tr(X) = sum_e w_e R_eff(e) = n - c,

    con pesos `w_e = 1`; la identidad vale por componente: en cada
    componente `C` de `m` vertices, `sum_{e en E(C)} R_eff(e) = m - 1`.
    Para cada vertice `v` y cada par `u, w` de su componente se publica el
    defecto no negativo

        delta_R(v; u, w) = R_eff(u, v) + R_eff(v, w) - R_eff(u, w) >= 0,

    y la identidad exacta de corte nodal

        delta_R(v; u, w) = 0  <=>  v separa u de w en su componente,

    es decir, todo camino de `u` a `w` pasa por `v`. En `K4` todo triple da
    `1/2` y ninguno se anula; en `K3` todo triple da `2/3`; en `P4` el
    vertice `1` anula el defecto de `(0, 2)` (`1 + 1 - 2 = 0`) mientras que
    el vertice `0` da `1 + 3 - 2 = 2` sobre `(1, 3)`. En `K_{1,3}` el centro
    anula el defecto de sus hojas (`1 + 1 - 2 = 0`).
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    aristas: Tuple[Tuple[int, int], ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    foster_componentes: Tuple[Fraction, ...] = ()
    foster_objetivos: Tuple[Fraction, ...] = ()
    traza_x: Fraction = Fraction(0)
    traza_objetivo: Fraction = Fraction(0)
    separaciones: Tuple[Tuple[int, int, int], ...] = ()
    defectos_corte: Tuple[Fraction, ...] = ()
    separaciones_estrictas: Tuple[bool, ...] = ()
    separa_cierra: bool = True
    foster_cierra: bool = True
    metrica_cierra: bool = True


@dataclass(frozen=True)
class TiemposImpactoKemeny:
    """Tiempos de impacto, conmutacion y constante de Kemeny (33b).

    Con `P = D^{-1} A` el caminante aleatorio y `W = |E|` el numero de
    aristas (pesos unidad), el tiempo medio de impacto de `u` a `v` es

        H(u, v) = 2W (L^+_{vv} - L^+_{uv})
                + sum_k deg_k (L^+_{uk} - L^+_{vk}),   u != v,

    y satisface la recurrencia `(P H)_{uv} = H_{uv} - 1`. El tiempo de
    conmutacion obedece la identidad de Chandra-Davis-Greenshtein

        H(u, v) + H(v, u) = 2W R_eff(u, v),

    y la constante de Kemeny

        K = sum_v (deg_v / 2W) H(u, v)

    no depende del origen `u`. El indice de Kirchhoff es `K_f = n T_1` por
    componente. En `K4` `H = 3`, `K = 9/4` y `K_f = 3`; en `K3` `H = 2`,
    `K = 4/3` y `K_f = 2`; en `C4` `K = 5/2` y `K_f = 5`; en `P4`
    `K = 19/6` y `K_f = 10`; en `K_{1,3}` `K = 5/2` y `K_f = 9`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    pares: Tuple[Tuple[int, int], ...] = ()
    tiempos_directos: Tuple[Fraction, ...] = ()
    tiempos_inversos: Tuple[Fraction, ...] = ()
    conmutaciones: Tuple[Fraction, ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    kirchhoff_componentes: Tuple[Fraction, ...] = ()
    kirchhoff: Fraction = Fraction(0)
    kemeny_componentes: Tuple[Fraction, ...] = ()
    recurrencia_cierra: bool = True
    conmutacion_cierra: bool = True
    kemeny_cierra: bool = True
    tiempos_cierran: bool = True


@dataclass(frozen=True)
class SensibilidadKirchhoffBraess:
    """Sensibilidad de Kirchhoff y detector de Braess (33c).

    Con `K_f = n T_1` la formula cerrada de sensibilidad al retirar una
    arista no puente `e = (u, v)` de una componente de `m` vertices es

        Delta K_f(-e) = K_f(G \\ e) - K_f(G)
                      = m w_e d_biharm^2(u, v) / (1 - X_{e,e}) > 0,

    y al anadir una arista nueva `f = (a, b)` dentro de una componente,

        Delta K_f(+f) = K_f(G + f) - K_f(G)
                      = -m d_biharm^2(a, b) / (1 + R_eff(a, b)) < 0.

    Toda arista anadida mejora el indice de Kirchhoff (`Delta K_f < 0`); la
    paradoja de Braess aparece cuando ademas empeora la mezcla, es decir
    cuando la constante de Kemeny crece. En `K_{1,3}` (centro `2`, hojas
    `0, 1, 3`) anadir la arista `(0, 1)` produce la pata con
    `K_f: 9 -> 19/3` (`Delta K_f = -8/3`) y `K: 5/2 -> 61/24`
    (`Delta K = +1/24`): el atajo mejora la conduccion y empeora la mezcla.
    Una arista puente (`R_eff = 1`) no publica sensibilidad de retiro.
    """

    retiros: Tuple[Tuple[int, int], ...] = ()
    retiro_sensibilidades: Tuple[Fraction, ...] = ()
    retiro_directos: Tuple[Fraction, ...] = ()
    anadidos: Tuple[Tuple[int, int], ...] = ()
    anadido_sensibilidades: Tuple[Fraction, ...] = ()
    anadido_directos: Tuple[Fraction, ...] = ()
    braess: Tuple[Tuple[int, int], ...] = ()
    testigo: Tuple[int, int] = (-1, -1)
    kf_antes: Fraction = Fraction(0)
    kf_despues: Fraction = Fraction(0)
    kemeny_antes: Fraction = Fraction(0)
    kemeny_despues: Fraction = Fraction(0)
    delta_kf: Fraction = Fraction(0)
    delta_kemeny: Fraction = Fraction(0)
    retiro_cierra: bool = True
    anadido_cierra: bool = True
    braess_cierra: bool = True
    sensibilidad_cierra: bool = True


@dataclass(frozen=True)
class AtribucionEnergiaKirchhoff:
    """Atribucion de energia de Kirchhoff por arista (34a).

    Con `w_e = 1` y `i_e^{s,t}` la corriente unitaria que atraviesa la arista
    `e = (u, v)` al inyectar `+1` en `s` y extraer `-1` en `t`, la energia
    total de cada arista se reparte exactamente como

        E_e = sum_{s < t} (i_e^{s,t})^2 = n_C w_e^2 d_biharm^2(e),

    y su suma sobre la componente `C` de `n_C` vertices vale el indice de
    Kirchhoff

        sum_{e en C} E_e = n_C sum_e d_biharm^2(e) = K_f(C) = n_C T_1(C).

    La atribucion relativa `eta_e = w_e d_biharm^2(e) / T_1(C)` es una
    particion exacta de la unidad sobre cada componente, `sum_e eta_e = 1`.
    En `K4` todas las aristas dan `eta = 1/6`; en `K3` `1/3`; en `C4` `1/4`;
    en `P4` `(3/10, 2/5, 3/10)`; en `K_{1,3}` `(1/3, 1/3, 1/3)` y en la pata
    (centro `2`, aristas `(2,0), (2,1), (2,3), (0,1)`)
    `(8/57, 11/57, 11/57, 9/19)`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    aristas: Tuple[Tuple[int, int], ...] = ()
    energias: Tuple[Fraction, ...] = ()
    corrientes: Tuple[Fraction, ...] = ()
    atribuciones: Tuple[Fraction, ...] = ()
    sumas: Tuple[Fraction, ...] = ()
    kirchhoff: Tuple[Fraction, ...] = ()
    objetivos: Tuple[Fraction, ...] = ()
    trazas: Tuple[Fraction, ...] = ()
    corriente_cierra: bool = True
    energia_cierra: bool = True
    atribucion_cierra: bool = True


@dataclass(frozen=True)
class ImpedanciaMultiterminal:
    """Impedancia multi-terminal `R_eff(A, B)` (34b).

    Para cada pareja ordenada de conjuntos de terminales disjuntos y no
    vacios `(A, B)` de una componente se resuelve el sistema KKT exacto

        [-1/2 R_S  -1_A  -1_B] [q]   [ 0]
        [ 1_A^T      0     0 ] [a] = [ 1]
        [ 1_B^T      0     0 ] [b]   [-1]

    sobre `S = A union B`, con `R_S` la matriz de resistencias nodales
    restringida a `S` (diagonal `0`). La solucion publica
    `R_eff(A, B) = a - b` y la conductancia `C_eff = 1 / R_eff`. Para
    terminales unitarios recupera la resistencia ordinaria,
    `R_eff({u}, {v}) = R_uv`. La monotonia de Rayleigh se verifica en todas
    las parejas comparables: si `A` contiene a `A'` y `B` contiene a `B'`,
    entonces `R_eff(A, B) <= R_eff(A', B')`. En `K4`
    `R_eff({0}, {1}) = 1/2` y `R_eff({0,1}, {2,3}) = 1/4`; en `C4`
    `R_eff({0}, {2}) = 1` y `R_eff({0,1}, {2,3}) = 1/2`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    terminales: Tuple[Tuple[Tuple[int, ...], Tuple[int, ...]], ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    conductancias: Tuple[Fraction, ...] = ()
    pares: Tuple[Tuple[int, int], ...] = ()
    directos: Tuple[Fraction, ...] = ()
    comparaciones: int = 0
    singleton_cierra: bool = True
    conductancia_cierra: bool = True
    rayleigh_cierra: bool = True
    impedancia_cierra: bool = True


@dataclass(frozen=True)
class CheegerResistivoCorte:
    """Constante de Cheeger y sandwich resistivo de corte (34c).

    Para cada componente conexa `C` y cada corte `S subset C` con
    `1 <= |S| <= |C|/2` se publica la frontera `|dS|`, la resistencia
    `R_eff(S, C \\ S)` resuelta por KKT (igual a `1/|dS|`, porque en el
    corte equipotencial todas las aristas de frontera caen con la misma
    caida `1/|dS|`), y el sandwich

        1/|dS| <= R_eff(S, C \\ S) <= (1/(|S||C\\S|)) sum_{u en S, v en C\\S} R_uv.

    La constante de Cheeger resistiva es

        h(C) = min_{S} |dS| / |S|,  1 <= |S| <= |C|/2.

    En `K4` `h = 2`; en `K3` `2`; en `C4` `1`; en `P4` `1/2`; en `K_{1,3}`
    `1`; en la pata `1`; en `P3` `1` y en `K2` `1`. La igualdad inferior
    `R_eff = 1/|dS|` se contrasta con la condicion de equipotencia: todas
    las aristas internas caen con diferencia nula y todas las de frontera
    con la misma caida.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    valores: Tuple[Fraction, ...] = ()
    conjuntos: Tuple[Tuple[int, ...], ...] = ()
    componentes_de_corte: Tuple[int, ...] = ()
    fronteras: Tuple[int, ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    inferiores: Tuple[Fraction, ...] = ()
    superiores: Tuple[Fraction, ...] = ()
    sandwich: Tuple[bool, ...] = ()
    equipotenciales: Tuple[bool, ...] = ()
    cheeger_cierra: bool = True
    sandwich_cierra: bool = True
    equipotencia_cierra: bool = True


@dataclass(frozen=True)
class ParticipacionBiarmonica:
    """Participacion biarmonica por arista y su contraste con Foster (35a).

    Con `w_e = 1` y `T_1(C) = sum_{v en C} L^+_{vv}`, la participacion
    biarmonica de cada arista es

        eta_e = d_biharm^2(e) / T_1(C),

    que es exactamente la atribucion relativa del anillo 34a y por tanto una
    particion de la unidad sobre cada componente, `sum_{e en C} eta_e = 1`.
    La participacion de Foster normaliza la resistencia efectiva,

        phi_e = R_eff(e) / (n_C - 1),

    con la ley exacta `sum_{e en C} R_eff(e) = n_C - 1`, luego tambien
    `sum_e phi_e = 1`. Se publican el numero efectivo de aristas
    `N = 1 / sum_e eta_e^2`, la concentracion `rho = max eta_e / min eta_e`
    y las divergencias contra Foster

        TV = (1/2) sum_e |eta_e - phi_e|,
        chi^2 = sum_e (eta_e - phi_e)^2 / phi_e.

    En `K4` todas las aristas dan `eta = phi = 1/6`, `N = 6`, `rho = 1`,
    `TV = chi^2 = 0`; en `P4` `TV = 1/15` y `chi^2 = 1/50`; en la pata
    `TV = 8/57` y `chi^2 = 35/361`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    aristas: Tuple[Tuple[int, int], ...] = ()
    participaciones: Tuple[Fraction, ...] = ()
    foster: Tuple[Fraction, ...] = ()
    sumas: Tuple[Fraction, ...] = ()
    sumas_foster: Tuple[Fraction, ...] = ()
    numeros_efectivos: Tuple[Fraction, ...] = ()
    concentraciones: Tuple[Fraction, ...] = ()
    variaciones: Tuple[Fraction, ...] = ()
    chi_cuadrados: Tuple[Fraction, ...] = ()
    participacion_cierra: bool = True
    foster_cierra: bool = True
    variacion_cierra: bool = True


@dataclass(frozen=True)
class DivergenciaFosterKirchhoff:
    """Divergencia de Foster y criterio de isotropia (35b).

    La distribucion de Foster `phi_e = R_eff(e)/(n_C - 1)` es uniforme,
    `phi_e = 1/m_C`, si y solo si todas las aristas de la componente tienen
    la misma resistencia efectiva (red regular en resistencia). Se publica
    la divergencia contra la uniforme

        TV = (1/2) sum_e |phi_e - 1/m_C|,
        chi^2 = m_C sum_e (phi_e - 1/m_C)^2,

    y la desviacion maxima `max_e |phi_e - 1/m_C|`. El criterio de
    isotropia es `isotropia(C) = (TV = 0) = (chi^2 = 0)`, equivalente a
    `phi_e = 1/m_C` para toda arista. En `K4`, `K3`, `C4`, `P4`, `P3`,
    `K_{1,3}` y `K2` la red es isotropa (`TV = chi^2 = 0`); en la pata
    `TV = 1/12` y `chi^2 = 1/27`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    aristas: Tuple[Tuple[int, int], ...] = ()
    foster: Tuple[Fraction, ...] = ()
    uniformes: Tuple[Fraction, ...] = ()
    sumas: Tuple[Fraction, ...] = ()
    variaciones: Tuple[Fraction, ...] = ()
    chi_cuadrados: Tuple[Fraction, ...] = ()
    desviaciones: Tuple[Fraction, ...] = ()
    isotropias: Tuple[bool, ...] = ()
    foster_cierra: bool = True
    divergencia_cierra: bool = True
    isotropia_cierra: bool = True


@dataclass(frozen=True)
class DualidadPlatonicas:
    """Dualidad planar y sandwich de Cheeger-Buser (35c).

    Para cada componente conexa `C` con `n` vertices, `m` aristas y primer
    numero de Betti `beta_1 = m - n + 1` se publica la firma planar
    `(n, m, beta_1, f)` con `f = beta_1 + 1` caras de Euler. Si `C` es el
    grafo de un solido de Plato, su dual `C*` cumple `m(C*) = m(C)` y
    `beta_1(C*) = n(C) - 1`, de modo que `n(C*) = beta_1(C) + 1`; el
    tetraedro es autodual, el cubo y el octaedro se intercambian y el
    icosaedro y el dodecaedro se intercambian (`beta_1 = 19` frente a
    `n - 1 = 11` y viceversa).

    El sandwich de Cheeger-Buser

        h^2 / (2 d_max) <= lambda_2 <= 2 h

    se certifica sin aproximar la raiz. La cota inferior `L0 = h^2/(2 d_max)`
    se prueba con el criterio entero de semidefinicion: con `L0 = p/q` y
    `L` el laplaciano combinatorio, la matriz simetrica entera
    `B = q n L - p (n I - J)` es semidefinida positiva (todos los
    coeficientes de `det(t I + B)` no negativos, por la regla de Descartes
    y el hecho de que `B` es simetrica real). La cota superior se prueba con
    el testigo de Rayleigh entero `x = 1_S - (|S|/|bar S|) 1_bar S`, cuyo
    cociente es `|dS| n / (|S| (n - |S|)) <= 2 h`. El polinomio
    caracteristico reducido `P~_L(t) = det(t I - L)/t` se publica en `Z[t]`
    (coeficientes en orden ascendente) para identificar `lambda_2`; en el
    icosaedro contiene el factor `t^2 - 10 t + 20` (`lambda_2 = 5 - sqrt 5`)
    y en el dodecaedro `t^2 - 6 t + 4` (`lambda_2 = 3 - sqrt 5`).
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    vertices: Tuple[int, ...] = ()
    aristas: Tuple[int, ...] = ()
    betti: Tuple[int, ...] = ()
    caras: Tuple[int, ...] = ()
    vertices_duales: Tuple[int, ...] = ()
    betti_dual: Tuple[int, ...] = ()
    reducidos: Tuple[Tuple[int, ...], ...] = ()
    grados_maximos: Tuple[int, ...] = ()
    cheegers: Tuple[Fraction, ...] = ()
    inferiores: Tuple[Fraction, ...] = ()
    superiores: Tuple[Fraction, ...] = ()
    testigos: Tuple[Fraction, ...] = ()
    psd: Tuple[bool, ...] = ()
    sandwich: Tuple[bool, ...] = ()
    euler_cierra: bool = True
    reducido_cierra: bool = True
    psd_cierra: bool = True
    sandwich_cierra: bool = True


@dataclass(frozen=True)
class ArbolesGeneradoresKirchhoff:
    """Conteo exacto de arboles de expansion y descomposicion por arista (36a).

    Para cada componente conexa `C` con `n` vertices y `m` aristas, el
    teorema de Matrix-Tree da el numero de arboles de expansion

        tau(C) = det(L_C^{(v)}),

    el menor principal de orden `n - 1` del laplaciano combinatorio, calculado
    con eliminacion de Gauss sobre `Fraction` (sin redondeo). Cada arista
    publica su contribucion exacta

        tau_e = tau(C) - tau(C \\ e) = tau(C) * R_eff(e),

    que es entera porque la resistencia efectiva de una arista unitaria es
    racional con denominador que divide a `tau(C)`. La arista `e` es puente si
    y solo si `tau(C \\ e) = 0`, es decir `tau_e = tau(C)`. Sobre cada
    componente la descomposicion cierra

        sum_{e en C} tau_e = (n_C - 1) * tau(C),

    la ley de Foster multiplicada por `tau(C)`. En el tetraedro `tau = 16` y
    `tau_e = 8` por arista; en el cubo y el octaedro `tau = 384` con
    `tau_e = 224` y `160`; en el icosaedro y el dodecaedro
    `tau = 5 184 000` con `tau_e = 1 900 800` y `3 283 200`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    vertices: Tuple[int, ...] = ()
    aristas: Tuple[int, ...] = ()
    totales: Tuple[int, ...] = ()
    aristas_ordenadas: Tuple[Tuple[int, int], ...] = ()
    aristas_componente: Tuple[int, ...] = ()
    decomposiciones: Tuple[int, ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    sumas: Tuple[int, ...] = ()
    esperadas: Tuple[int, ...] = ()
    puentes: Tuple[bool, ...] = ()
    arboles_cierra: bool = True
    descomposicion_cierra: bool = True
    ley_cierra: bool = True
    puente_cierra: bool = True


@dataclass(frozen=True)
class InvariantesVietaEspectrales:
    """Identidades de Vieta del polinomio reducido `P~_L(t)` (36b).

    El polinomio caracteristico reducido `P~_L(t) = det(t I - L)/t` se publica
    en `Z[t]` con coeficientes ascendentes y es monico de grado `n - 1`. Si
    `e_k` son las funciones simetricas elementales de los autovalores no
    nulos `lambda_i`, entonces

        P~_L(t) = t^{n-1} - e_1 t^{n-2} + ... + (-1)^{n-1} e_{n-1},

    y las identidades de Vieta en el extremo constante dan

        |P~_L(0)| = e_{n-1} = n * tau(C),

    porque el producto de los autovalores no nulos vale `n tau(C)`. La traza
    inversa y su multiplicacion por `n`,

        T1 = sum_i 1/lambda_i = -red[1] / red[0],
        K_f = n * T1 = sum_v n * L^+_{vv},

    coinciden con la constante de Kemeny del paseo simple. El segundo momento
    inverso se obtiene de los tres coeficientes constantes

        T2 = (red[1]^2 - 2 red[0] red[2]) / red[0]^2
           = sum_i 1/lambda_i^2 = sum_{i,j} (L^+_{ij})^2,

    y se contrasta con la traza de `(L^+)^2` recomputada desde la
    pseudoinversa. En `K4`, `T1 = 3/4` y `T2 = 3/16`; en el cubo
    `T1 = 29/12` y `T2 = 139/144`; en el octaedro `T1 = 13/12` y
    `T2 = 35/144`; en el icosaedro `T1 = 7/3` y `T2 = 53/90`; en el
    dodecaedro `T1 = 137/15` y `T2 = 3197/450`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    vertices: Tuple[int, ...] = ()
    reducidos: Tuple[Tuple[int, ...], ...] = ()
    totales: Tuple[int, ...] = ()
    productos: Tuple[int, ...] = ()
    productos_esperados: Tuple[int, ...] = ()
    trazas_inversas: Tuple[Fraction, ...] = ()
    kemenys: Tuple[Fraction, ...] = ()
    kemenys_directos: Tuple[Fraction, ...] = ()
    segundos_momentos: Tuple[Fraction, ...] = ()
    segundos_directos: Tuple[Fraction, ...] = ()
    producto_cierra: bool = True
    traza_cierra: bool = True
    kemeny_cierra: bool = True
    momento_cierra: bool = True


@dataclass(frozen=True)
class DualidadResistivaPlanar:
    """Dualidad resistiva de los solidos de Plato y arboles duales (36c).

    Los cinco grafos platonicos son arista-transitivos, de modo que su
    resistencia efectiva es uniforme por arista. Sobre cada par dual
    `(G, G*)` se certifican exactamente las tres leyes

        tau(G) = tau(G*),
        R_eff(e) + R_eff(e*) = 1,
        tau_e + tau_{e*} = tau(G),

    emparejando las aristas en orden canonico. El tetraedro es autodual
    (`2 R = 1`, `2 tau_e = tau`); el cubo y el octaedro se intercambian
    (`tau = 384`, `R = 7/12` y `5/12`); el icosaedro y el dodecaedro tambien
    (`tau = 5 184 000`, `R = 11/30` y `19/30`). La parte combinatoria de la
    dualidad la publica el anillo 35c con los conteos de Euler; este anillo
    agrega las leyes numericas de `tau`, `R_eff` y `tau_e`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    clases: Tuple[str, ...] = ()
    vertices: Tuple[int, ...] = ()
    aristas: Tuple[int, ...] = ()
    totales: Tuple[int, ...] = ()
    aristas_ordenadas: Tuple[Tuple[int, int], ...] = ()
    aristas_componente: Tuple[int, ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    decomposiciones: Tuple[int, ...] = ()
    uniformes: Tuple[bool, ...] = ()
    pares: Tuple[Tuple[int, int], ...] = ()
    uniformidad_cierra: bool = True
    descomposicion_cierra: bool = True
    tau_dual_cierra: bool = True
    resistencia_dual_cierra: bool = True
    arista_dual_cierra: bool = True


@dataclass(frozen=True)
class ImpedanciaTransferenciaKirchhoff:
    """Contraccion-delecion de Kirchhoff-Foster y matriz `Z_edge` (37a).

    Para cada componente conexa `C` de `n_C` vertices y `m_C` aristas
    unitarias se publica el pseudoinverso racional exacto `L^+` a traves de
    la matriz de impedancia arista-arista

        Z_edge = B^T L^+ B en Q^{m_C x m_C},

    con `B` la incidencia orientada. La diagonal es la resistencia efectiva,

        (Z_edge)_{e,e} = R_eff(e) = L^+_{uu} + L^+_{vv} - 2 L^+_{uv},

    y el proyector de corte `P_cut = W^{1/2} Z_edge W^{1/2}` (aqui `W = I`
    porque todas las aristas pesan uno) cumple exactamente

        P_cut^2 = P_cut,        tr(P_cut) = n_C - 1,

    el primer teorema de Foster en forma matricial. Sobre todo ciclo
    fundamental `gamma` (base del espacio de ciclos, `B gamma = 0`) la
    ortogonalidad de Kirchhoff cierra para cada arista `e`:

        sum_{f in gamma} sigma_gamma(f) (Z_edge)_{e,f} = 0.

    La ley de contraccion-delecion se certifica en enteros contando
    `tau(C \\ e)` y `tau(C / e)` por Matrix-Tree (el grafo contraido puede
    tener aristas multiples) y comprobando

        tau(C) = tau(C \\ e) + w_e tau(C / e).

    Con `w_e = 1` esto equivale a `tau_e = tau(C) - tau(C \\ e) = tau(C/e)`,
    la descomposicion del anillo 36, pero aqui se verifica la contraccion de
    forma independiente en vez de despejarla por resta.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    vertices: Tuple[int, ...] = ()
    aristas: Tuple[int, ...] = ()
    aristas_ordenadas: Tuple[Tuple[int, int], ...] = ()
    aristas_componente: Tuple[int, ...] = ()
    totales: Tuple[int, ...] = ()
    deleciones: Tuple[int, ...] = ()
    contracciones: Tuple[int, ...] = ()
    impedancias: Tuple[Fraction, ...] = ()
    trazas_corte: Tuple[int, ...] = ()
    ciclos_fundamentales: Tuple[int, ...] = ()
    ortogonalidades: Tuple[bool, ...] = ()
    residuos_ciclo: Tuple[int, ...] = ()
    contraccion_cierra: bool = True
    diagonal_cierra: bool = True
    idempotencia_cierra: bool = True
    traza_cierra: bool = True
    ortogonalidad_cierra: bool = True


@dataclass(frozen=True)
class MomentosNewtonGirard:
    """Newton-Girard espectral y cota exacta de isotropia (37b).

    Desde los coeficientes enteros del polinomio reducido
    `P~_L(t) = det(t I - L)/t = t^{n-1} - c_1 t^{n-2} + c_2 t^{n-3} - ...`
    las identidades de Newton-Girard dan las potencias espectrales exactas

        p_1 = c_1,
        p_2 = c_1^2 - 2 c_2,
        p_3 = c_1^3 - 3 c_1 c_2 + 3 c_3,
        p_4 = c_1^4 - 4 c_1^2 c_2 + 4 c_1 c_3 + 2 c_2^2 - 4 c_4,

    con `p_k = tr(L^k)`. Cada `p_k` se contrasta con la traza matricial
    directa de `L^k` (`0` discrepancias). La desigualdad de Cauchy-Schwarz
    sobre los autovalores no nulos

        tr(L) * T_1(C) >= (n_C - 1)^2,     T_1(C) = sum_i 1/lambda_i,

    es exacta en `Fraction`; la igualdad caracteriza a los grafos completos
    no ponderados, porque exige que todos los autovalores no nulos coincidan
    y el unico laplaciano conexo con esa degeneracion es el de `K_n`.
    `K_4` da `12 * 3/4 = 9 = 3^2`; el cubo da `24 * 29/12 = 58 > 49 = 7^2`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    vertices: Tuple[int, ...] = ()
    reducidos: Tuple[Tuple[int, ...], ...] = ()
    potencias: Tuple[Tuple[int, int, int, int], ...] = ()
    potencias_directas: Tuple[Tuple[int, int, int, int], ...] = ()
    trazas_inversas: Tuple[Fraction, ...] = ()
    productos_isotropia: Tuple[Fraction, ...] = ()
    cotas: Tuple[int, ...] = ()
    isotropias: Tuple[bool, ...] = ()
    igualdades: Tuple[bool, ...] = ()
    completos: Tuple[bool, ...] = ()
    newton_cierra: bool = True
    isotropia_cierra: bool = True
    igualdad_cierra: bool = True


@dataclass(frozen=True)
class EulerResistivoPlatonicos:
    """Derivacion resistiva de Euler y espectro de Kirchhoff (37c).

    Sobre cada par dual de solidos de Plato `(G, G*)` la complementariedad
    de Foster `R_e(G) + R_{e*}(G*) = 1` sumada sobre las `|E|` parejas de
    aristas produce

        sum_e (R_e + R_{e*}) = |E| = (n(G) - 1) + (n(G*) - 1),

    de modo que `V - E + F = |E| - (V - 1) - (F - 1) + 2 = 2`: la formula de
    Euler sale de contar resistencias, no de postularla. Se certifican los
    tres pares (tetraedro autodual, cubo-octaedro, icosaedro-dodecaedro) y
    los valores racionales exactos de la constante de Kirchhoff `T_1` y del
    indice `K_f = n T_1`: `3/4, 3`; `29/12, 58/3`; `13/12, 13/2`; `7/3, 28`;
    `137/15, 548/3`.
    """

    componentes: Tuple[Tuple[int, ...], ...] = ()
    clases: Tuple[str, ...] = ()
    pares: Tuple[Tuple[int, int], ...] = ()
    vertices: Tuple[int, ...] = ()
    aristas: Tuple[int, ...] = ()
    caras: Tuple[int, ...] = ()
    totales: Tuple[int, ...] = ()
    resistencias: Tuple[Fraction, ...] = ()
    sumas_resistencia: Tuple[Fraction, ...] = ()
    lados: Tuple[int, ...] = ()
    euler: Tuple[int, ...] = ()
    trazas_inversas: Tuple[Fraction, ...] = ()
    kemenys: Tuple[Fraction, ...] = ()
    euler_cierra: bool = True
    resistencia_dual_cierra: bool = True
    platonicas_cierra: bool = True
    kemeny_cierra: bool = True


@dataclass(frozen=True)
class DescomposicionMobius:
    """Descomposicion exacta de un defecto sobre `k = 3, 4` modulos (18c).

    Los modulos son las perturbaciones declaradas que caen en el corte, en
    orden canonico `(vertice, direccion)`. Para cada subconjunto no vacio `S`
    se evalua el corte con las perturbaciones de `S` aplicadas a la vez y se
    mide el defecto `mu(S)`: el aumento exacto de la distancia L1 entera
    respecto del corte sin perturbar (`mu(conjunto vacio) = 0`). La
    transformada de Mobius publica `Delta(S) = sum_{T subconjunto de S}
    (-1)^(|S|-|T|) mu(T)`, el dividendo puro de cada subconjunto.

    `clase_topologica` y `soporte_en_cliques` describen el grafo de
    acoplamientos declarados: la clase (`arbol`, `un_ciclo`, `ciclo_parcial`,
    `otro`) y las mascaras que un modelo puramente arista-a-arista puede
    generar. La descomposicion no pierde ni inventa defecto: la inversa
    `mu(S) = sum_{T subconjunto de S} Delta(T)` se recomputa desde el recibo.
    """

    vertices: Tuple[str, ...]
    sku: str
    unidad: str
    bordes: Tuple[str, ...]
    modulos: Tuple[Tuple[str, int], ...]
    defectos_subconjuntos: Tuple[Tuple[int, Fraction], ...]
    dividendos_mobius: Tuple[Tuple[int, Fraction], ...]
    clase_topologica: str
    soporte_en_cliques: Tuple[int, ...]
    acoplamientos: Tuple[Tuple[int, int], ...] = ()
    #: Anillo 19c: numero de componentes conexas del nervio de acoplamiento.
    componentes: int = 0
    #: Anillo 19c: primer numero de Betti del nervio (`|E| - |V| + c`).
    betti_1: int = 0
    #: Anillo 19c: el nervio es un bosque (`betti_1 == 0`).
    es_bosque: bool = True
    #: Anillo 19c: sobre un bosque, los dividendos de orden >= 3 se anulan.
    anulamiento_orden_superior: bool = True
    #: Anillo 20c: bosque generador determinista del nervio.
    bosque_generador: Tuple[Tuple[int, int], ...] = ()
    #: Anillo 20c: ciclo fundamental por cada arista no bosque, como
    #: secuencia de vertices (la arista de cierre es la ultima -> primera).
    ciclos_fundamentales: Tuple[Tuple[int, ...], ...] = ()
    #: Anillo 20c: mascaras con dividendo no nulo localizadas en algun ciclo.
    soporte_en_ciclos: Tuple[int, ...] = ()
    #: Anillo 21c: matriz de Gram de los ciclos fundamentales,
    #: `G = B_C B_C^T` con `B_C` la incidencia ciclo-arista en `{0,1}`.
    matriz_gram_ciclos: Tuple[Tuple[int, ...], ...] = ()
    #: Anillo 21c: rango de `B_C` sobre `F_2`; debe igualar `betti_1`.
    rango_ciclos_f2: int = 0
    #: Anillo 21c: ningun par de ciclos comparte una arista (`G` diagonal).
    ciclos_disjuntos_en_aristas: bool = False
    #: Anillo 21c: maximo solapamiento de aristas entre dos ciclos.
    solapamiento_maximo_aristas: int = 0
    #: Anillo 22: espectro exacto del Gram de ciclos; presente solo si alguna
    #: de las banderas `espectro_gram`, `congruencia_gram` o `smith_gram` se
    #: activa junto con `gram_ciclos`.
    espectro_gram: Optional[EspectroGram] = None
    #: Anillo 23a: Gram orientado `G~ = B~_C B~_C^T` y el conteo de bosques
    #: generadores `tau = det(G~)`. Exige `gram_orientado`.
    gram_orientado: Optional[GramOrientado] = None
    #: Anillo 23b: flujo armonico minimo y energia exacta de una holonomia
    #: entera. Exige `hodge_ciclos`.
    hodge_ciclos: Optional[HodgeCiclos] = None
    #: Anillo 23c: cotas racionales del espectro de `G~`. Exige
    #: `cotas_espectrales_gram`.
    cotas_espectrales_gram: Optional[CotasEspectralesGram] = None
    #: Anillo 24a: descomposicion discreta de Hodge-Helmholtz del flujo
    #: canonico en parte gradiente y parte ciclica. Exige `hodge_helmholtz`.
    hodge_helmholtz: Optional[HodgeHelmholtz] = None
    #: Anillo 24b: proyector ciclico entero escalado y ley exacta de Foster.
    #: Exige `proyector_hodge_foster`.
    proyector_hodge_foster: Optional[ProyectorHodgeFoster] = None
    #: Anillo 24c: invariancia de gauge y refinamiento cuadratico del
    #: espectro. Exige `cotas_potencia_gram`.
    cotas_potencia_gram: Optional[CotasPotenciaGram] = None
    #: Anillo 25a: laplaciano nodal, pseudoinversa exacta, potencial armonico
    #: y metrica de resistencia. Exige `laplaciano_foster_global`.
    laplaciano_foster_global: Optional[LaplacianoFosterGlobal] = None
    #: Anillo 25b: borrado-contraccion de aristas y conteo exacto de arboles.
    #: Exige `cirugia_kirchhoff`.
    cirugia_kirchhoff: Optional[CirugiaKirchhoff] = None
    #: Anillo 25c: cofactores nodales uniformes frente a `det(G~)`.
    #: Exige `dualidad_matrix_tree`.
    dualidad_matrix_tree: Optional[DualidadMatrixTree] = None
    #: Anillo 26a: zeta espectral del laplaciano (momentos, parte polar y
    #: determinante regularizado). Exige `zeta_espectral_laplaciano`.
    zeta_espectral_laplaciano: Optional[ZetaEspectralLaplaciano] = None
    #: Anillo 26b: zeta de Ihara-Bass como polinomio entero.
    #: Exige `zeta_ihara_bass`.
    zeta_ihara_bass: Optional[ZetaIharaBass] = None
    #: Anillo 26c: curvatura de Ricci-Forman por arista y escalar.
    #: Exige `curvatura_ricci_forman`.
    curvatura_ricci_forman: Optional[CurvaturaRicciForman] = None
    #: Anillo 27a: operador de Hashimoto y `det(I - uB)`.
    #: Exige `operador_hashimoto`.
    operador_hashimoto: Optional[OperadorHashimoto] = None
    #: Anillo 27b: formula explicita de Ihara (`tr(B^k)` y su identidad).
    #: Exige `formula_explicita_ihara`.
    formula_explicita_ihara: Optional[FormulaExplicitaIhara] = None
    #: Anillo 27c: curvatura de Gauss-Bonnet 2D por vertice.
    #: Exige `gauss_bonnet_2d`.
    gauss_bonnet_2d: Optional[GaussBonnet2D] = None
    #: Anillo 28a: geodesicas primas por inversion de Mobius de `tr(B^k)` y
    #: producto de Euler truncado. Exige `gauss_bonnet_2d`.
    geodesicas_primas_ihara: Optional[GeodesicasPrimasIhara] = None
    #: Anillo 28b: ecuacion funcional de Ihara y defecto de regularidad.
    #: Exige `geodesicas_primas_ihara`.
    ecuacion_funcional_ihara: Optional[EcuacionFuncionalIhara] = None
    #: Anillo 28c: Hodge simplicial 2D del complejo de banderas.
    #: Exige `ecuacion_funcional_ihara`.
    hodge_simplicial_2d: Optional[HodgeSimplicial2D] = None
    #: Anillo 29a: energia de Dirichlet-Thomson-Tellegen del flujo constante.
    #: Exige `hodge_simplicial_2d`.
    energia_dirichlet_tellegen: Optional[EnergiaDirichletTellegen] = None
    #: Anillo 29b: flujo maximo entero, corte minimo y Foster por par.
    #: Exige `energia_dirichlet_tellegen`.
    capacidad_corte_energia: Optional[CapacidadCorteEnergia] = None
    #: Anillo 29c: autonomia modular y constante de Cheeger exacta.
    #: Exige `capacidad_corte_energia`.
    autonomia_cheeger_modular: Optional[AutonomiaCheegerModular] = None
    #: Anillo 30a: sensibilidad de la energia util al borrado de cada arista.
    #: Exige `autonomia_cheeger_modular`.
    sensibilidad_energetica_enlace: Optional[SensibilidadEnergeticaEnlace] = None
    #: Anillo 30b: centralidad de informacion de Stephenson-Zelen.
    #: Exige `sensibilidad_energetica_enlace`.
    centralidad_informacion_red: Optional[CentralidadInformacionRed] = None
    #: Anillo 30c: particion de autonomia dual y flujo de Gauss-Kirchhoff.
    #: Exige `centralidad_informacion_red`.
    particion_autonomia_dual: Optional[ParticionAutonomiaDual] = None
    #: Anillo 31a: matriz `X = D L^+ D^T`, LODF y contingencia nodal.
    #: Exige `particion_autonomia_dual`.
    distribucion_contingencia_lodf: Optional[DistribucionContingenciaLodf] = None
    #: Anillo 31b: metrica biarmonica `(L^+)^2` y su cota de resistencia.
    #: Exige `distribucion_contingencia_lodf`.
    metrica_biarmonica_red: Optional[MetricaBiarmonicaRed] = None
    #: Anillo 31c: amortiguamiento capacitivo `Kf / B_biharm` por componente.
    #: Exige `metrica_biarmonica_red`.
    amortiguamiento_capacitivo_red: Optional[AmortiguamientoCapacitivoRed] = None
    #: Anillo 32a: contingencias dobles `N-2` de Woodbury-Schur y criterio de
    #: corte. Exige `amortiguamiento_capacitivo_red`.
    contingencia_doble_woodbury: Optional[ContingenciaDobleWoodbury] = None
    #: Anillo 32b: curvatura nodal de resistencia de Devriendt.
    #: Exige `contingencia_doble_woodbury`.
    curvatura_resistencia_devriendt: Optional[CurvaturaResistenciaDevriendt] = None
    #: Anillo 32c: tercer momento espectral y dispersion racional.
    #: Exige `curvatura_resistencia_devriendt`.
    momentos_espectrales_superiores: Optional[MomentosEspectralesSuperiores] = None
    #: Anillo 33a: identidad de Foster y defecto nodal de corte.
    #: Exige `momentos_espectrales_superiores`.
    metrica_resistencia_foster: Optional[MetricaResistenciaFoster] = None
    #: Anillo 33b: tiempos de impacto, conmutacion y constante de Kemeny.
    #: Exige `metrica_resistencia_foster`.
    tiempos_impacto_kemeny: Optional[TiemposImpactoKemeny] = None
    #: Anillo 33c: sensibilidad cerrada de Kirchhoff y detector de Braess.
    #: Exige `tiempos_impacto_kemeny`.
    sensibilidad_kirchhoff_braess: Optional[SensibilidadKirchhoffBraess] = None
    #: Anillo 34a: atribucion de energia de Kirchhoff por arista y `eta_e`.
    #: Exige `sensibilidad_kirchhoff_braess`.
    atribucion_energia_kirchhoff: Optional[AtribucionEnergiaKirchhoff] = None
    #: Anillo 34b: impedancia multi-terminal `R_eff(A, B)` y conductancia.
    #: Exige `atribucion_energia_kirchhoff`.
    impedancia_multiterminal: Optional[ImpedanciaMultiterminal] = None
    #: Anillo 34c: constante de Cheeger y sandwich resistivo de corte.
    #: Exige `impedancia_multiterminal`.
    cheeger_resistivo_corte: Optional[CheegerResistivoCorte] = None
    #: Anillo 35a: participacion biarmonica por arista y contraste con
    #: Foster. Exige `cheeger_resistivo_corte`.
    participacion_biarmonica: Optional[ParticipacionBiarmonica] = None
    #: Anillo 35b: divergencia de Foster y criterio de isotropia.
    #: Exige `participacion_biarmonica`.
    divergencia_foster_kirchhoff: Optional[DivergenciaFosterKirchhoff] = None
    #: Anillo 35c: firma de dualidad planar y sandwich de Cheeger-Buser.
    #: Exige `divergencia_foster_kirchhoff`.
    dualidad_platonicas: Optional[DualidadPlatonicas] = None
    #: Anillo 36a: conteo exacto de arboles de expansion y descomposicion
    #: por arista. Exige `dualidad_platonicas`.
    arboles_generadores_kirchhoff: Optional[ArbolesGeneradoresKirchhoff] = None
    #: Anillo 36b: identidades de Vieta del polinomio reducido. Exige
    #: `arboles_generadores_kirchhoff`.
    invariantes_vieta_espectrales: Optional[InvariantesVietaEspectrales] = None
    #: Anillo 36c: dualidad resistiva de las platonicas. Exige
    #: `invariantes_vieta_espectrales`.
    dualidad_resistiva_planar: Optional[DualidadResistivaPlanar] = None
    #: Anillo 37a: `Z_edge = B^T L^+ B`, proyector de corte y
    #: contraccion-delecion. Exige `dualidad_resistiva_planar`.
    impedancia_transferencia_kirchhoff: Optional[
        ImpedanciaTransferenciaKirchhoff
    ] = None
    #: Anillo 37b: potencias de Newton-Girard y cota de isotropia. Exige
    #: `impedancia_transferencia_kirchhoff`.
    momentos_newton_girard: Optional[MomentosNewtonGirard] = None
    #: Anillo 37c: Euler resistivo y espectro de Kirchhoff de las
    #: platonicas. Exige `momentos_newton_girard`.
    euler_resistivo_platonicos: Optional[EulerResistivoPlatonicos] = None


def _granularidad_de_conversiones(
    conversiones: Sequence[ConversionUnidad],
) -> Dict[str, int]:
    """La unidad mayor de cada SKU como divisor exacto de la unidad terminal.

    `1 caja = 12 pieza` fija `g = 12`: un borde ciego no puede entregar media
    caja. Con una cadena `caja -> docena -> pieza` el divisor es el mcd de los
    factores de todas las unidades no terminales (`gcd(144, 12) = 12`). Si un
    SKU declara dos terminales incompatibles, no se afirma granularidad: `1`
    evita una obstruccion falsa que la normalizacion ya habria rechazado.
    """

    if not conversiones:
        return {}
    grafos = _grafos_de_conversion(conversiones)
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
                if actual in vistas:  # pragma: no cover - ya validado
                    break
                vistas.add(actual)
                actual, multiplicador = grafo[actual]
                factor *= multiplicador
            if actual == terminal and factor > 1:
                granularidad = (
                    factor
                    if granularidad == 0
                    else gcd(granularidad, factor)
                )
        granularidades[sku] = granularidad or 1
    return granularidades


def _entero_exacto(valor: Fraction) -> int:
    """Convierte una solucion racional exacta en entero, o levanta."""

    if valor.denominator != 1:
        raise ContratoViolado(
            "la deduccion del corte no es entera", valor=str(valor)
        )
    return int(valor)


def _texto_fraccion(valor: Optional[Fraction]) -> str:
    """Serializa una cota exacta: `"p/q"` para racionales y `"inf"` sin techo."""

    return "inf" if valor is None else str(valor)


def _lp_equilibrio(
    matriz: Sequence[Sequence[object]],
    terminos: Sequence[object],
    objetivo: Sequence[object],
) -> Tuple[str, Optional[Fraction], Optional[Tuple[Fraction, ...]]]:
    """Nucleo del simplex exacto; acepta enteros y `Fraction` ya validados."""

    n = len(matriz)
    m = len(objetivo)
    if len(terminos) != n:
        raise ContratoViolado("el corte no tiene un termino por ecuacion")
    for fila in matriz:
        if len(fila) != m:
            raise ContratoViolado("la matriz del corte no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
                raise ContratoViolado("la matriz del corte no es exacta", valor=valor)
    for valor in terminos:
        if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
            raise ContratoViolado("el termino del corte no es exacto", valor=valor)
    for valor in objetivo:
        if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
            raise ContratoViolado("el objetivo del corte no es exacto", valor=valor)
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

    def itera(
        costes: Sequence[Fraction], columnas: int
    ) -> Tuple[str, Optional[Fraction]]:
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
            mejor: Optional[Fraction] = None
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
    if estado == "ilimitado":  # pragma: no cover - la fase uno esta acotada
        raise ContratoViolado("la fase uno del corte no se acoto")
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


def _lp_max(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    objetivo: Sequence[int],
) -> Tuple[str, Optional[Fraction], Optional[Tuple[Fraction, ...]]]:
    """Maximiza `c . x` con `A x = b`, `x >= 0`, sin un solo `float`.

    Simplex de dos fases con regla de Bland y `Fraction`: las divisiones son
    exactas y la aritmetica no depende de la plataforma. Devuelve
    `("optimo", valor, x)`, `("infactible", None, None)` o
    `("ilimitado", None, None)`. La incidencia de una red es totalmente
    unimodular; con terminos enteros, todo vertice factible es entero.
    """

    n = len(matriz)
    m = len(objetivo)
    if len(terminos) != n:
        raise ContratoViolado("el corte no tiene un termino por ecuacion")
    for fila in matriz:
        if len(fila) != m:
            raise ContratoViolado("la matriz del corte no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ContratoViolado("la matriz del corte no es entera", valor=valor)
    for valor in terminos:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ContratoViolado("el termino del corte no es entero", valor=valor)
    for valor in objetivo:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ContratoViolado("el objetivo del corte no es entero", valor=valor)
    return _lp_equilibrio(matriz, terminos, objetivo)


def _lp_con_cotas_equilibrio(
    matriz: Sequence[Sequence[object]],
    terminos: Sequence[object],
    objetivo: Sequence[object],
    cotas: Sequence[Optional[Fraction]],
) -> Tuple[str, Optional[Fraction], Optional[Tuple[Fraction, ...]]]:
    """Nucleo de `_lp_max_con_cotas`; acepta `int` y `Fraction` ya validados.

    Cada techo se introduce como una ecuacion `x_j + s_j = cota_j` con holgura
    no negativa. El simplex sigue siendo el mismo; no se redondea ninguna
    cota, de modo que una arista acotada puede publicar una banda fraccionaria
    exacta y una cota incompatible se detecta como `infactible`.
    """

    n = len(matriz)
    m = len(objetivo)
    if len(terminos) != n:
        raise ContratoViolado("el corte no tiene un termino por ecuacion")
    if len(cotas) != m:
        raise ContratoViolado("el corte no tiene una cota por variable")
    for fila in matriz:
        if len(fila) != m:
            raise ContratoViolado("la matriz del corte no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
                raise ContratoViolado("la matriz del corte no es exacta", valor=valor)
    for valor in terminos:
        if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
            raise ContratoViolado("el termino del corte no es exacto", valor=valor)
    for valor in objetivo:
        if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
            raise ContratoViolado("el objetivo del corte no es exacto", valor=valor)
    acotadas = [indice for indice, cota in enumerate(cotas) if cota is not None]
    if not acotadas:
        return _lp_equilibrio(matriz, terminos, objetivo)
    extra = len(acotadas)
    filas: List[List[object]] = [
        [Fraction(valor) for valor in fila] + [Fraction(0)] * extra
        for fila in matriz
    ]
    derechos: List[object] = [Fraction(valor) for valor in terminos]
    for posicion, columna in enumerate(acotadas):
        cota = cotas[columna]
        if isinstance(cota, bool) or not isinstance(cota, (int, Fraction)):
            raise ContratoViolado("la cota del corte no es exacta", valor=cota)
        if Fraction(cota) < 0:
            raise ContratoViolado("la cota del corte es negativa", valor=cota)
        fila = [Fraction(0)] * (m + extra)
        fila[columna] = Fraction(1)
        fila[m + posicion] = Fraction(1)
        filas.append(fila)
        derechos.append(Fraction(cota))
    resultado = _lp_equilibrio(
        filas,
        derechos,
        [Fraction(valor) for valor in objetivo] + [Fraction(0)] * extra,
    )
    estado, valor, solucion = resultado
    if estado != "optimo" or solucion is None:
        return estado, valor, None
    return "optimo", valor, solucion[:m]


def _lp_max_con_cotas(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    objetivo: Sequence[int],
    cotas: Sequence[Optional[Fraction]],
) -> Tuple[str, Optional[Fraction], Optional[Tuple[Fraction, ...]]]:
    """`_lp_max` con techos exactos `x_j <= cotas[j]`."""

    n = len(matriz)
    m = len(objetivo)
    if len(terminos) != n:
        raise ContratoViolado("el corte no tiene un termino por ecuacion")
    if len(cotas) != m:
        raise ContratoViolado("el corte no tiene una cota por variable")
    for fila in matriz:
        if len(fila) != m:
            raise ContratoViolado("la matriz del corte no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ContratoViolado("la matriz del corte no es entera", valor=valor)
    for valor in terminos:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ContratoViolado("el termino del corte no es entero", valor=valor)
    for valor in objetivo:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ContratoViolado("el objetivo del corte no es entero", valor=valor)
    return _lp_con_cotas_equilibrio(matriz, terminos, objetivo, cotas)


def _lp_max_con_rango(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    objetivo: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[Fraction]],
) -> Tuple[str, Optional[Fraction], Optional[Tuple[Fraction, ...]]]:
    """`_lp_max` con piso `x_j >= l_j` y techo `x_j <= u_j`.

    El cambio `x = l + z` deja `z >= 0`, `z <= u - l` y un derecho
    `b - M l`. El valor devuelto vuelve al espacio original sumando `c . l`;
    ni el piso ni el techo se redondean.
    """

    n = len(matriz)
    m = len(objetivo)
    if len(terminos) != n:
        raise ContratoViolado("el corte no tiene un termino por ecuacion")
    if len(inferiores) != m or len(superiores) != m:
        raise ContratoViolado("el corte no tiene una cota por variable")
    for fila in matriz:
        if len(fila) != m:
            raise ContratoViolado("la matriz del corte no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ContratoViolado("la matriz del corte no es entera", valor=valor)
    for valor in terminos:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ContratoViolado("el termino del corte no es entero", valor=valor)
    for valor in objetivo:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ContratoViolado("el objetivo del corte no es entero", valor=valor)
    pisos: List[Fraction] = []
    for valor in inferiores:
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ContratoViolado("el piso del corte no es entero", valor=valor)
        if valor < 0:
            raise ContratoViolado("el piso del corte es negativo", valor=valor)
        pisos.append(Fraction(valor))
    cotas: List[Optional[Fraction]] = []
    for columna, valor in enumerate(superiores):
        if valor is not None:
            if isinstance(valor, bool) or not isinstance(valor, (int, Fraction)):
                raise ContratoViolado("la cota del corte no es exacta", valor=valor)
            if Fraction(valor) < pisos[columna]:
                raise ContratoViolado(
                    "la cota del corte es menor que su piso", valor=valor
                )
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
) -> Tuple[str, Optional[Fraction], Optional[Fraction]]:
    """Rango exacto de una variable sobre `A x = b`, `x >= 0`.

    `minimo == maximo` significa que la red obliga ese caudal: no es una
    eleccion del auditor, es la unica sustitucion compatible con la
    no-negatividad. Un sistema infactible se publica como obstruccion; uno
    ilimitado no fuerza nada.
    """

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
    if maximo is None or negativo is None:  # pragma: no cover - invariante
        return "ilimitado", None, None
    return "optimo", -negativo, maximo


def _lp_rango_ext(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    columna: int,
    cotas: Optional[Sequence[Optional[Fraction]]] = None,
    inferiores: Optional[Sequence[int]] = None,
) -> Tuple[str, Optional[Fraction], Optional[Fraction]]:
    """Rango exacto `[minimo, maximo]` con `maximo = None` cuando es `inf`.

    A diferencia de `_lp_rango`, no pierde el minimo cuando la variable es
    ilimitada por arriba: una arista ciega `[10, inf)` sigue teniendo un piso
    exacto que el auditor puede afirmar. Con `cotas` (techo) e `inferiores`
    (piso) un corte declarado convierte el rayo en banda finita o vuelve el
    corte `infactible`.
    """

    m = len(matriz[0]) if matriz else 0
    if cotas is None:
        cotas = [None] * m
    if inferiores is None:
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


def _mcm(valores: Sequence[int]) -> int:
    """Minimo comun multiplo exacto de enteros positivos."""

    resultado = 1
    for valor in valores:
        resultado = resultado * valor // gcd(resultado, valor)
    return resultado


def _semigrupo_contiene(generadores: Sequence[int], objetivo: int) -> bool:
    """¿Es `objetivo` una combinacion no negativa entera de `generadores`?

    Semigrupo numerico por caminos minimos de residuos modulo el menor
    generador (Dijkstra con enteros). Un objetivo negativo no se representa;
    cero es la combinacion vacia. Los generadores deben ser positivos.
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
    # Cada relajacion reduce el residuo; con modulo pequeno basta Bellman-Ford
    # exacto sobre el grafo de residuos, sin colas ni relojes.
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
    superiores: Sequence[Optional[int]],
) -> Tuple[List[int], List[Optional[int]]]:
    """Aprieta `l_j <= x_j <= u_j` usando una fila y las cotas de las demas.

    Para cada variable se despeja `c_j x_j = b - S` con `S` en el intervalo
    que permiten las otras variables. Se itera hasta punto fijo porque apretar
    una cota puede apretar otra. Todo es `Fraction`/`int`; una cota superior
    `None` significa `+inf`.
    """

    lows = [int(valor) for valor in inferiores]
    highs: List[Optional[int]] = list(superiores)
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
                    else min(nuevo_alto, techo_entero)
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
    superiores: Sequence[Optional[int]],
) -> Optional[
    Tuple[str, Optional[List[Tuple[int, Optional[int]]]]]
]:
    """Valores enteros que cada variable puede tomar en una fila.

    Devuelve `("factible", rangos)` con el minimo y el maximo **enteros
    alcanzables** por cada variable (no el redondeo de la banda racional),
    `("infactible", None)` si la fila no tiene solucion entera, o `None` si el
    espacio de busqueda supera `_TOPE_PROYECCION` y no se puede afirmar nada.
    """

    lows, highs = _cotas_implicadas(
        coeficientes, objetivo, inferiores, superiores
    )
    for indice, alto in enumerate(highs):
        if alto is not None and lows[indice] > alto:
            return "infactible", None
    activos = [
        indice for indice, coeficiente in enumerate(coeficientes) if coeficiente != 0
    ]
    if not activos:
        if objetivo != 0:
            return "infactible", None
        return "factible", [(lows[indice], highs[indice]) for indice in range(len(coeficientes))]
    if any(highs[indice] is None for indice in activos):
        return None
    tope = 1
    for indice in activos:
        alto = highs[indice]
        assert alto is not None
        tope *= alto - lows[indice] + 1
        if tope > _TOPE_PROYECCION:
            return None
    sumas = {0}
    for indice in activos:
        coeficiente = coeficientes[indice]
        alto = highs[indice]
        assert alto is not None
        nuevas = set()
        for suma in sumas:
            for valor in range(lows[indice], alto + 1):
                nuevas.add(suma + coeficiente * valor)
        sumas = nuevas
        if len(sumas) > _TOPE_PROYECCION:
            return None
    if objetivo not in sumas:
        return "infactible", None
    rangos: List[Tuple[int, Optional[int]]] = []
    for indice, coeficiente in enumerate(coeficientes):
        if coeficiente == 0:
            rangos.append((lows[indice], highs[indice]))
            continue
        otros = {0}
        for otro in activos:
            if otro == indice:
                continue
            otro_coeficiente = coeficientes[otro]
            alto = highs[otro]
            assert alto is not None
            nuevas = set()
            for suma in otros:
                for valor in range(lows[otro], alto + 1):
                    nuevas.add(suma + otro_coeficiente * valor)
            otros = nuevas
            if len(otros) > _TOPE_PROYECCION:
                return None
        valores = [
            valor
            for valor in range(lows[indice], highs[indice] + 1)  # type: ignore[arg-type]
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
    superiores: Sequence[Optional[int]],
    indice: int,
) -> Optional[Tuple[Optional[int], int, int]]:
    """Congruencia que refuta la fila aislando una variable, si existe.

    Divide la fila por el gcd de las otras variables. La variable elegida queda
    fijada modulo `m`; si ningun entero de su banda implicada cae en ese
    residuo, la fila no tiene solucion entera. Devuelve `(indice, modulo,
    residuo)`; `indice=None` senala una contradiccion total.
    """

    coeficiente = coeficientes[indice]
    if coeficiente == 0:
        return None
    divisor_otros = 0
    for otro, otro_coeficiente in enumerate(coeficientes):
        if otro != indice and otro_coeficiente != 0:
            divisor_otros = gcd(divisor_otros, abs(otro_coeficiente))
    comun = gcd(abs(coeficiente), divisor_otros)
    if objetivo % comun != 0:
        return None, comun, objetivo % comun
    if divisor_otros == 0:
        return None
    modulo = divisor_otros // comun
    if modulo <= 1:
        return None
    factor = (coeficiente // comun) % modulo
    if gcd(factor, modulo) != 1:  # pragma: no cover - por construccion
        return None
    inverso = pow(factor, -1, modulo)
    residuo = (((objetivo // comun) % modulo) * inverso) % modulo
    lows, highs = _cotas_implicadas(
        coeficientes, objetivo, inferiores, superiores
    )
    piso = lows[indice]
    techo = highs[indice]
    primero = piso + ((residuo - piso) % modulo)
    if techo is None or primero <= techo:
        return None
    return indice, modulo, residuo


def _certificado_congruencia(
    coeficientes: Sequence[int],
    objetivo: int,
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
) -> Optional[Tuple[Optional[int], int, int]]:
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
    superiores: Sequence[Optional[int]],
    motivo: str,
) -> TestigoGomory:
    """Certificado entero para una fila sin solucion entera.

    Primero prueba la congruencia total: el gcd de los coeficientes no divide
    al termino. Despues aisla una variable (division por el gcd de las demas)
    y comprueba que su residuo no cabe entre las cotas implicadas. Si ninguna
    congruencia sola refuta la fila, publica un testigo de respaldo con
    `modulo = 0`: el verificador lo cierra por semigrupo (Frobenius) o por
    proyeccion entera exacta (mochila acotada), sin LP ni ramificacion.
    """

    coeficientes_enteros = tuple(int(valor) for valor in coeficientes)
    divisor = 0
    for coeficiente in coeficientes_enteros:
        divisor = gcd(divisor, abs(coeficiente))
    if divisor > 0:
        residuo_total = termino % divisor
        if residuo_total != 0:
            return TestigoGomory(
                vertices=tuple(vertices),
                sku=sku,
                unidad=unidad,
                bordes=tuple(bordes),
                motivo=motivo,
                coeficientes=coeficientes_enteros,
                termino=termino,
                modulo=divisor,
                residuo=residuo_total,
                inferiores=tuple(int(valor) for valor in inferiores),
                superiores=tuple(superiores),
                variable="",
            )
    certificado = _certificado_congruencia(
        coeficientes_enteros, termino, inferiores, superiores
    )
    if certificado is not None:
        indice, modulo, residuo = certificado
        return TestigoGomory(
            vertices=tuple(vertices),
            sku=sku,
            unidad=unidad,
            bordes=tuple(bordes),
            motivo=motivo,
            coeficientes=coeficientes_enteros,
            termino=termino,
            modulo=modulo,
            residuo=residuo,
            inferiores=tuple(int(valor) for valor in inferiores),
            superiores=tuple(superiores),
            variable="" if indice is None else bordes[indice],
        )
    return TestigoGomory(
        vertices=tuple(vertices),
        sku=sku,
        unidad=unidad,
        bordes=tuple(bordes),
        motivo=motivo,
        coeficientes=coeficientes_enteros,
        termino=termino,
        modulo=0,
        residuo=0,
        inferiores=tuple(int(valor) for valor in inferiores),
        superiores=tuple(superiores),
        variable="",
    )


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
            raise ContratoViolado("la matriz del reticulo no es rectangular")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ContratoViolado(
                    "la matriz del reticulo no es entera", valor=valor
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
            raise ContratoViolado("la forma de Smith no convergio")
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
            raise ContratoViolado("los vectores del reticulo no son rectangulares")
        for valor in fila:
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ContratoViolado(
                    "el vector del reticulo no es entero", valor=valor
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


def _primitivo(valores: Sequence[int]) -> Tuple[int, ...]:
    """Divide por el gcd y fija el signo del primer coeficiente no nulo."""

    divisor = 0
    for valor in valores:
        divisor = gcd(divisor, abs(int(valor)))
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
            divisor = gcd(divisor, abs(valor))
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
            divisor = gcd(divisor, abs(coeficiente))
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
            divisor = gcd(divisor, abs(coeficiente))
        termino = sum(lambda_[k] * terminos[k] for k in range(filas))
        if divisor > 0 and termino % divisor != 0:
            return lambda_, coeficientes, termino, divisor, termino % divisor
    return None


def _producto_entero(limite: int, largo: int) -> List[Tuple[int, ...]]:
    """`[-limite, limite]^largo` como lista de tuplas, sin `float`."""

    return list(itertools.product(range(-limite, limite + 1), repeat=largo))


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
    """Banda entera `[l_e, u_e]` que la LP permite a cada variable.

    Usa el rango racional exacto de cada columna y lo redondea hacia dentro:
    `l_e = ceil(minimo)` y `u_e = floor(maximo)`. Si una variable es ilimitada
    o el sistema no tiene relajacion, devuelve `None`. Una banda puede quedar
    vacia (`l_e > u_e`): el corte tiene relajacion pero ningun entero.
    """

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
        for punto in itertools.product(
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
    """Pares de coordenadas libres cuya proyeccion no es un producto.

    Un casco es rectangular si cada par de variables libres recorre todas las
    combinaciones de sus valores. Si la proyeccion real tiene menos puntos que
    el producto de las proyecciones individuales, las dos aristas se mueven
    juntas y se publica el par `(i, j)`.
    """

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

    Solo enumera cuando todas las variables tienen banda racional finita y el
    producto de los cardinales no supera `limite_puntos`; fuera de ese limite
    devuelve `None` y el corte no publica casco. Un casco vacio se devuelve con
    dimension entera `-1` y motivo `casco_entero_vacio`.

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
    """Multiplicadores exactos del dual de `max c . x`, `M x = b`, `l <= x <= u`.

    El dual es `min b . y + u . alpha - l . beta` con
    `M^T y + alpha - beta = c`, `alpha, beta >= 0`. Se resuelve con el mismo
    simplex exacto partiendo `y = y+ - y-`; devuelve `(y, alpha, beta, valor)`.
    Los techos infinitos no llevan multiplicador (`alpha = 0`).
    """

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
    """Optimo racional, optimo entero, brecha, testigo y dual (anillo 14b).

    `sentido` es `"maximizar"` o `"minimizar"`. Solo enumera si la caja entera
    es finita y pequena y `P_Z` no es vacio; si el corte no tiene ningun plan
    entero devuelve `None` (la reparacion L1 es otra pregunta).
    """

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
    minimiza `sum_i w_i |(M x - b)_i|` con `w_i >= 1` entero (anillo 15a).
    Devuelve `(distancia_minima, testigo_x, residuo_filas)`. Si el corte ya
    tiene un plan entero la distancia es `0` y no hay reparacion que publicar;
    el llamador decide. Una caja infinita o demasiado grande devuelve `None`.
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


#: Limite declarado de la busqueda de multiplicadores duales del anillo 16a.
#: No es un techo de exactitud: si el producto de pesos lo supera, la busqueda
#: se restringe a los multiplicadores de una fila y el certificado cae al
#: metodo del anillo 15.
LIMITE_DUALES = 20000


def _distancia_a_reticulo(
    objetivo: int, bajo: int, alto: int, modulo: int
) -> Optional[int]:
    """Distancia de `objetivo` a `{k * modulo} ∩ [bajo, alto]`.

    El conjunto es la clausura alcanzable de `lambda^T M x` cuando solo se
    retiene la congruencia y el rango; si la caja es no vacia nunca lo es.
    Con `modulo == 0` el unico valor alcanzable es `0`.
    """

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
    """Mejor cota dual entera de la reparacion L1 ponderada (anillo 16a).

    Para `lambda ∈ Z^m` con `|lambda_i| <= w_i`, todo `x` de la caja cumple

        sum_i w_i |(M x - b)_i| >= |lambda . (M x - b)|,

    y `lambda^T M x` vive en `[bajo, alto]` y en el reticulado
    `gcd(lambda^T M) Z`. La cota es la distancia de `lambda . b` a esa
    interseccion. Se devuelve el maximo sobre los multiplicadores probados:
    `(cota, lambda, bajo, alto, modulo, explorados)`. Una cota igual a la
    distancia certifica el minimo; ninguna cota puede superarla.
    """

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
        # Enumeracion completa, en orden lexicografico, de la caja de duales.
        candidatos = (
            lam
            for lam in itertools.product(
                *(range(-int(peso), int(peso) + 1) for peso in pesos)
            )
            if any(valor != 0 for valor in lam)
        )
    else:
        # Respaldo determinista: los multiplicadores de una sola fila. Ya
        # generalizan la congruencia de 15a; no se promete mas con el limite.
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
            modulo = gcd(modulo, abs(coeficiente))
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


#: Anillo 17a: ancho maximo de la caja de valores `lambda^T M x` que se recorre
#: con la mochila acotada exacta. No es un techo de exactitud: por encima de el
#: el multiplicador se descarta y el certificado cae al reticulado del anillo 16.
LIMITE_CG = 20000

#: Anillo 17a: cuantos valores alcanzables se publican. La cota y el rango se
#: calculan siempre que quepan en `LIMITE_CG`; la lista solo viaja si es corta.
LIMITE_ALCANZABLES_CG = 256

#: Anillo 18a: techo del producto de rangos de una pareja de filas. La cota
#: fuerte recorre la proyeccion exacta de dos residuales; si el producto de sus
#: anchos lo supera, la pareja se descarta y el certificado cede al anillo 17.
LIMITE_FUERTE = 20000

#: Anillo 19a: techo del producto de rangos de la proyeccion de dos agregados.
#: La cota de rango 2 recorre la proyeccion exacta de dos residuales agregados;
#: si el producto de sus anchos lo supera, la particion se descarta.
LIMITE_RANGO2 = 20000


def _alcanzables_cg(
    coeficientes: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[int],
    limite_cg: int = LIMITE_CG,
) -> Optional[Tuple[int, int, Tuple[int, ...]]]:
    """Conjunto exacto de `c . x` con `x` entero en la caja (anillo 17a).

    La relajacion de rango 0 del anillo 16 solo retiene la congruencia
    `c . x ≡ 0 (mod gcd(c))` y el rango `[bajo, alto]`. La clausura de
    Chvatal-Gomory de una sola fila es el semigrupo **acotado** que la caja
    permite: el conjunto finito de sumas alcanzables. Se calcula con una
    mochila 0/1 exacta sobre los bits de un entero de Python, descomponiendo
    cada cota en potencias de dos para no pagar `u_j - l_j` pasos.

    Devuelve `(bajo, alto, valores)` con `valores` ordenado y sin repeticion,
    o `None` si el ancho supera `limite_cg`. El sesgo `bajo` es el minimo
    teorico, no el minimo observado, de modo que la caja de bits siempre
    contiene todas las sumas parciales: ninguna se pierde por un recorte.
    """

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
) -> Optional[Tuple[int, Tuple[int, ...], int, int, int, int, int, Tuple[int, int], Tuple[int, ...]]]:
    """Cota dual exacta por la clausura de Chvatal-Gomory (anillo 17a).

    Para cada multiplicador `lambda` con `|lambda_i| <= w_i` se calcula el
    conjunto **exacto** de valores `lambda^T M x` sobre la caja. La cota es la
    distancia de `lambda . b` a ese conjunto; nunca supera la distancia minima
    y, a diferencia del reticulado de 16a, no se conforma con la congruencia.
    Se devuelve el primer multiplicador que alcanza `distancia`, en el mismo
    orden lexicografico del anillo 16, o `None` si ninguno la alcanza dentro de
    los limites declarados.

    Tupla devuelta:
    `(cota, lambda, bajo, alto, modulo, explorados, base, rango_cg, valores)`.
    """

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
            for lam in itertools.product(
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
            modulo = gcd(modulo, abs(coeficiente))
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
    """Conjunto exacto de pares `(p . x, q . x)` sobre la caja (18a/19a).

    Generaliza la proyeccion de una pareja de filas a dos vectores de
    coeficientes arbitrarios. La cota de rango 2 del anillo 19a agrega varias
    filas en dos grupos y proyecta los dos residuales agregados; el anillo 18a
    es el caso particular en que cada grupo aporta una sola fila.
    """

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
    """Cota fuerte de dos filas sobre la proyeccion exacta (anillo 18a).

    Para cada pareja de filas `p < q` calcula

        M_pq = min_x  w_p |(M x - b)_p| + w_q |(M x - b)_q|

    sobre los enteros de la caja. Como las filas restantes solo suman
    terminos no negativos, `M_pq <= d*_Z`; cuando `M_pq == d*_Z` el testigo de
    la reparacion completa realiza el minimo de la pareja y la igualdad
    certifica el optimo sin barrer. La cota fuerte domina a toda cota escalar
    `max_lambda min_x lambda . (M x - b)` porque el minimo de la suma L1 de
    dos residuales es mayor o igual que el maximo de sus combinaciones
    lineales con `|lambda_i| <= w_i`.

    Devuelve `(cota, multiplicadores_filas, divisor_cg, pareja, exploradas)`
    con `multiplicadores_filas` el subgradiente entero de la pareja en el
    testigo y `divisor_cg = gcd(lambda^T M)`, o `None` si ninguna pareja
    cierra la distancia dentro del limite declarado.
    """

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
                divisor = gcd(divisor, abs(coeficiente))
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
    """Cota fuerte de rango 2 sobre una particion de filas (anillo 19a).

    El 18a minimiza la suma L1 de **dos filas originales**. Con tres o mas
    filas, una cota de rango 2 puede repartir los pesos entre dos residuales
    agregados: para una particion no vacia de las filas con residuo no nulo en
    dos grupos `A` y `B`, y multiplicadores `a_i = w_i * signo(r_i)` en `A` y
    `b_i = w_i * signo(r_i)` en `B`, la desigualdad triangular da

        |sum_{i in A} a_i r_i| + |sum_{i in B} b_i r_i|
            <= sum_i w_i |r_i| = d(x).

    El minimo del lado izquierdo sobre la caja entera es una cota inferior de
    `d*_Z`. En el testigo la igualdad es exacta, de modo que si el minimo
    iguala la distancia completa, la particion certifica el optimo sin barrer.
    Con `A` y `B` de una sola fila se recupera el 18a; con tres o mas filas
    repartidas en los dos grupos la cota es estrictamente de rango 2.

    Devuelve `(cota, multiplicadores, divisor, (grupo_a, grupo_b), exploradas)`
    o `None` si ninguna particion cierra la distancia dentro de
    `limite_rango2`.
    """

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
    # El bit menos significativo de `activas` vive siempre en `A`: asi cada
    # particion no ordenada se recorre una sola vez.
    exploradas = 0
    total = 1 << len(activas)
    for mascara in range(1, total - 1, 2):
        if not (mascara & 1):
            continue
        exploradas += 1
        grupo_a = tuple(activas[pos] for pos in range(len(activas)) if mascara & (1 << pos))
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
            divisor = gcd(divisor, abs(coeficiente))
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
) -> Optional[Tuple[int, Tuple[int, ...], int, int, int, int, int, Tuple[int, int], Tuple[int, ...]]]:
    """Mejor cota escalar de Chvatal-Gomory, cierre o no la distancia (20a).

    Recorre los mismos multiplicadores que `_cota_dual_cg`, pero en vez de
    detenerse en la primera igualdad conserva el maximo de

        dist(lambda . b, {lambda^T M x : x entero en la caja}).

    Ese maximo nunca supera `distancia`; publicarlo permite comparar el rango
    1 con los rangos 0 y 2 sin confundir "no certifica" con "cota cero".
    """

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
            for lam in itertools.product(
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
        if cota > objetivo_buscado:
            raise ContratoViolado(
                "la cota CG excede la distancia minima",
                cota=cota,
                distancia=objetivo_buscado,
            )
        modulo = 0
        for coeficiente in coeficientes:
            modulo = gcd(modulo, abs(coeficiente))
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
    """Mejor cota fuerte de una pareja de filas, cierre o no (anillo 20a).

    Devuelve `(cota, pareja)` con la mayor cota de la proyeccion exacta de dos
    filas. Es el maximo de los minimos L1 de todas las parejas, no la primera
    que iguala la distancia.
    """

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
                raise ContratoViolado(
                    "la cota fuerte CG excede la distancia minima",
                    cota=coste,
                    distancia=objetivo,
                )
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
    """Mejor cota de rango 2 sobre una particion de filas (anillo 20a).

    Recorre las mismas particiones que `_cota_fuerte_rango2` y conserva la de
    mayor minimo L1 agregado. Devuelve `(cota, (grupo_a, grupo_b))` sin exigir
    que la cota iguale la distancia.
    """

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
            raise ContratoViolado(
                "la cota de rango 2 excede la distancia minima",
                cota=coste,
                distancia=objetivo,
            )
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
) -> Optional[CertificadoMinimalidad]:
    """Certifica el menor rango CG que alcanza la distancia (anillo 20a).

    Evalua tres cotas inferiores crecientes y certifica la primera que iguala
    la distancia entera:

    - rango 0: `ceil(d_Q)`, el techo de la distancia L1 racional;
    - rango 1: el maximo entre la clausura CG de una fila (17a) y la
      proyeccion exacta de una pareja (18a);
    - rango 2: la cota de dos grupos agregados (19a), con el rango 1 como
      suelo.

    Si ninguna cota de rango <= 2 alcanza la distancia devuelve `None`: el
    optimo necesita mas rango y el certificado cede a los metodos anteriores.
    La igualdad con el testigo es la prueba; una cota floja nunca certifica.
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
        raise ContratoViolado(
            "la cota de rango 0 excede la distancia minima",
            cota=cota_rango_0,
            distancia=objetivo,
        )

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
        raise ContratoViolado(
            "la cota de rango 1 excede la distancia minima",
            cota=mejor_rango_1,
            distancia=objetivo,
        )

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
        raise ContratoViolado(
            "la cota de rango 2 excede la distancia minima",
            cota=cota_rango_2,
            distancia=objetivo,
        )

    if cota_rango_0 == objetivo:
        rango = 0
    elif mejor_rango_1 == objetivo:
        rango = 1
    elif cota_rango_2 == objetivo:
        rango = 2
    else:
        return None

    campos: Dict[str, object] = {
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
        ):  # pragma: no cover - la identidad es algebraica
            raise ContratoViolado(
                "la descomposicion de brecha CG no cierra",
                distancia=objetivo,
                racional=str(racional),
            )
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
        else:  # pragma: no cover - rango 2 siempre mide su testigo
            filas_activas = 0
        campos.update(
            {
                "delta_rango_0": delta_0,
                "delta_rango_1": delta_1,
                "delta_rango_2": delta_2,
                "delta_residual_superior": delta_residual,
                "filas_activas_cg": filas_activas,
            }
        )
    if rango == 0:
        campos.update(
            {
                "puntos_explorados": 1,
                "limite_puntos": 0,
            }
        )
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
        campos.update(
            {
                "multiplicadores": multiplicadores,
                "multiplicadores_filas": multiplicadores,
                "divisor_cg": divisor,
                "cota_fuerte_cg": valor,
                "pareja_fuerte": pareja,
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
        publicados = (
            valores if len(valores) <= LIMITE_ALCANZABLES_CG else ()
        )
        campos.update(
            {
                "multiplicadores": multiplicadores,
                "modulo": modulo,
                "divisor_cg": modulo,
                "rango_dual": (bajo, alto),
                "base_cg": base,
                "rango_cg": rango_cg,
                "alcanzables_cg": publicados,
                "puntos_explorados": explorados,
                "limite_puntos": limite_duales,
            }
        )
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
        campos.update(
            {
                "multiplicadores": multiplicadores,
                "divisor_cg": divisor,
                "cota_cg_rango2": valor,
                "grupos_rango2": grupos,
                "igualdad_rango2": True,
                "puntos_explorados": exploradas,
                "limite_puntos": limite_rango2,
            }
        )
    return CertificadoMinimalidad(**campos)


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
) -> Optional[CertificadoMinimalidad]:
    """Certifica que ningun punto de la caja mejora la reparacion ponderada.

    Con una sola fila, si la banda prohibida no contiene un multiplo del
    `gcd` de sus coeficientes, la congruencia y el testigo certifican el
    minimo. Si la caja restringe los valores alcanzables tanto que la
    congruencia no alcanza, se publica el barrido lexicografico completo. Con
    mas de una fila solo existe la constancia del barrido exacto.

    El anillo 16a, cuando `dual` esta activo, intenta primero una cota dual
    entera multicelda. Si la cota iguala la distancia, el certificado es
    `dual_entero` y no hace falta barrer; si no alcanza, se conserva el
    metodo del anillo 15 como respaldo. El anillo 17a, cuando `dual_cg` esta
    activo, intenta antes la clausura de Chvatal-Gomory de una fila: la cota
    es la distancia al conjunto **exacto** de valores alcanzables, no al
    reticulado de la congruencia. La cota iguala la distancia si y solo si el
    semigrupo acotado certifica el minimo; entonces el metodo es `dual_cg` y
    publica el valor testigo `base_cg`, el rango exacto `rango_cg` y, si es
    corto, el conjunto `alcanzables_cg`. `dual` y `dual_cg` son interruptores
    independientes: activar solo el segundo no promete el primero.

    El anillo 18a, cuando `dualidad_fuerte` esta activo, intenta antes la
    proyeccion exacta de una pareja de filas: minimiza la suma L1 de dos
    residuales sobre la caja y, si iguala la distancia completa, certifica el
    optimo con `metodo = "dualidad_fuerte_cg"`. Es estrictamente mas fuerte
    que la cota escalar de 17a porque conserva la correlacion entre las dos
    filas. Si ninguna pareja cierra la distancia, el certificado cede a 17a,
    a 16a o al barrido, sin publicar una cota floja.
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
    volumen = _volumen_de_caja(lows, highs)  # type: ignore[arg-type]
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
                raise ContratoViolado(
                    "la cota fuerte de rango 2 excede la distancia minima",
                    cota=valor,
                    distancia=int(distancia),
                )
            if valor == int(distancia) and valor > 0:
                return CertificadoMinimalidad(
                    metodo="dualidad_fuerte_rango2",
                    filas=filas,
                    columnas=columnas,
                    distancia=int(distancia),
                    modulo=divisor,
                    puntos_explorados=exploradas,
                    limite_puntos=limite_rango2,
                    multiplicadores=multiplicadores,
                    cota_dual=valor,
                    pasos_cg=2,
                    cota_cg_rango2=valor,
                    grupos_rango2=grupos,
                    igualdad_rango2=True,
                    divisor_cg=divisor,
                )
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
                raise ContratoViolado(
                    "la cota fuerte CG excede la distancia minima",
                    cota=valor,
                    distancia=int(distancia),
                )
            if valor == int(distancia) and valor > 0:
                return CertificadoMinimalidad(
                    metodo="dualidad_fuerte_cg",
                    filas=filas,
                    columnas=columnas,
                    distancia=int(distancia),
                    modulo=divisor,
                    puntos_explorados=exploradas,
                    limite_puntos=limite_fuerte,
                    multiplicadores=multiplicadores,
                    cota_dual=valor,
                    igualdad_fuerte=True,
                    multiplicadores_filas=multiplicadores,
                    divisor_cg=divisor,
                    cota_fuerte_cg=valor,
                    pareja_fuerte=pareja,
                )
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
                modulo,
                explorados,
                base,
                rango_cg,
                valores,
            ) = cota_cg
            if valor > int(distancia):
                raise ContratoViolado(
                    "la cota CG excede la distancia minima",
                    cota=valor,
                    distancia=int(distancia),
                )
            if valor == int(distancia) and valor > 0:
                publicados = (
                    valores
                    if len(valores) <= LIMITE_ALCANZABLES_CG
                    else ()
                )
                return CertificadoMinimalidad(
                    metodo="dual_cg",
                    filas=filas,
                    columnas=columnas,
                    distancia=int(distancia),
                    modulo=modulo,
                    puntos_explorados=explorados,
                    limite_puntos=limite_duales,
                    multiplicadores=multiplicadores,
                    cota_dual=valor,
                    rango_dual=(bajo, alto),
                    base_cg=base,
                    rango_cg=rango_cg,
                    alcanzables_cg=publicados,
                )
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
            valor, multiplicadores, bajo, alto, modulo, explorados = cota
            if valor > int(distancia):
                raise ContratoViolado(
                    "la cota dual excede la distancia minima",
                    cota=valor,
                    distancia=int(distancia),
                )
            if valor == int(distancia) and valor > 0:
                return CertificadoMinimalidad(
                    metodo="dual_entero",
                    filas=filas,
                    columnas=columnas,
                    distancia=int(distancia),
                    modulo=modulo,
                    puntos_explorados=explorados,
                    limite_puntos=limite_duales,
                    multiplicadores=multiplicadores,
                    cota_dual=valor,
                    rango_dual=(bajo, alto),
                )
    if filas == 1:
        coeficientes = tuple(int(valor) for valor in matriz[0])
        divisor = 0
        for coeficiente in coeficientes:
            divisor = gcd(divisor, abs(coeficiente))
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
            return CertificadoMinimalidad(
                metodo="congruencia",
                filas=1,
                columnas=columnas,
                distancia=int(distancia),
                modulo=divisor,
                residuo=residuo,
                banda_prohibida=banda,
                limite_puntos=limite_puntos,
            )
    return CertificadoMinimalidad(
        metodo="barrido_lexicografico",
        filas=filas,
        columnas=columnas,
        distancia=int(distancia),
        puntos_explorados=min(volumen, limite_puntos),
        limite_puntos=limite_puntos,
    )


def _primer_punto_entero(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    lows: Sequence[int],
    highs: Sequence[int],
) -> Optional[Tuple[int, ...]]:
    """Primer punto de la caja, en orden lexicografico, que cierra `M x = b`."""

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    for punto in itertools.product(
        *(range(bajo, alto + 1) for bajo, alto in zip(lows, highs))
    ):
        if all(
            sum(matriz[i][j] * punto[j] for j in range(columnas)) == terminos[i]
            for i in range(filas)
        ):
            return tuple(punto)
    return None


#: Limite declarado del barrido direccional del anillo 15b. No es un techo de
#: exactitud: al alcanzarlo el radio se publica con `motivo = "limite_de_radio"`.
LIMITE_RADIO = 16

#: Anillo 17b: lado de la malla capacidad-balance. Al alcanzarlo la caja segura
#: se publica con `motivo = "limite_de_malla"`; no se extrapola fuera de el.
LIMITE_MALLA = 8

#: Anillo 17b: techo de combinaciones del test de factibilidad racional exacta.
#: Por encima, la perturbacion no publica malla (`None`).
LIMITE_RACIONAL = 200000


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
    """Mayor paso `t` que conserva un plan entero bajo `b_i += t * direccion`.

    Devuelve `(radio, estable, punto_estable, ruptura, motivo, reparacion)`.
    `reparacion` es la tupla de `_reparacion_entera` en el primer paso sin
    plan entero (o en `t = 0` si el corte ya nacia roto). `None` si la caja es
    infinita, vacia o demasiado grande para enumerarla.
    """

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
    """Radios de dos perturbaciones y su interferencia (anillo 16b).

    `primera` y `segunda` son `(indice_de_fila, direccion)`. Devuelve
    `(radio_primera, radio_segunda, radio_diagonal, interferencia,
    punto_diagonal, ruptura_diagonal, motivo, reparacion)`. Los radios de eje
    y el diagonal usan la semantica de primer corte del anillo 15: se publica
    el mayor `t` cuyo prefijo `0..t` conserva plan entero. La interferencia
    es `min(radio_primera, radio_segunda) - radio_diagonal`; su signo dice si
    el par se estorba (positivo) o se refuerza (negativo), y no se postula
    una desigualdad fija porque la region entera no es un rectangulo.
    """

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


def _resolver_exacto(
    filas: Sequence[Sequence[Fraction]],
    terminos: Sequence[Fraction],
) -> Optional[Tuple[Fraction, ...]]:
    """Solucion particular exacta de `A x = b` por eliminacion de Gauss.

    `A` es una matriz de `Fraction`; el sistema puede estar sobredeterminado.
    Se devuelve la solucion con las variables libres en cero, o `None` si el
    sistema es incompatible. No se usa `float` en ningun paso.
    """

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
    # El rango de columnas es el numero de columnas si y solo si no queda
    # ninguna variable libre en la eliminacion.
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
    """¿Tiene solucion racional `M x = b`, `l <= x <= u`? Exacto (anillo 17b).

    Si el poliedro acotado es no vacio, tiene un vertice: en el, a lo sumo
    `rango(M)` variables no estan en una cota. Se enumeran todas las elecciones
    de variables libres con columnas independientes y todas las asignaciones
    de las restantes a una cota; cada sistema se resuelve con `Fraction` y se
    comprueba dentro de la caja. Devuelve `None` si hay que explorar mas de
    `limite_racional` combinaciones: no se publica una respuesta sin pagarla.
    """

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
        for libres in itertools.combinations(range(columnas), tamano):
            if not _columnas_independientes(matriz, libres):
                continue
            fijas = [j for j in range(columnas) if j not in libres]
            for eleccion in itertools.product((0, 1), repeat=len(fijas)):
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
    """Distancia L1 racional minima a `M x = b` sobre la caja (anillo 18b).

    Resuelve el programa lineal exacto

        min  sum_i (p_i + q_i)
        s.a. M y - p + q = b - M l,  0 <= y <= u - l,  p,q >= 0

    con `x = l + y`, usando el simplex exacto de `_lp_max` sobre `Fraction`.
    En el optimo no hay `p_i` y `q_i` positivos a la vez (restar el minimo a
    ambos conserva `-p_i + q_i` y reduce la suma), de modo que el valor es
    exactamente `min_x sum_i |(M x - b)_i|` sobre los racionales de la caja.
    Devuelve `None` si la caja esta vacia o el simplex no alcanza un optimo.
    """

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
) -> Tuple[DetalleCelda, ...]:
    """Costo exacto por celda de la malla capacidad-balance (anillo 18b).

    Para cada celda `(capacidad, balance)` publica el estado, el costo
    racional, el costo entero y su brecha. El costo entero es la distancia L1
    minima sobre los enteros de la caja; el racional se calcula con el simplex
    exacto. En una celda entera ambos valen cero; en una racional pura el
    racional vale cero y el entero paga la congruencia; en una celda vacia el
    racional ya es positivo. `obstruccion_local` lista las filas con residuo no
    nulo en el testigo entero: el testigo local de por que la celda no es
    entera.
    """

    detalles: List[DetalleCelda] = []
    for balance in range(limite_balance + 1):
        terminos_celda = [int(valor) for valor in terminos]
        terminos_celda[indice_vertice] += balance * direccion_balance
        for capacidad in range(limite_capacidad + 1):
            techo = [int(valor) for valor in highs]
            techo[indice_borde] -= capacidad * paso_capacidad
            if techo[indice_borde] < lows[indice_borde]:
                detalles.append(
                    DetalleCelda(
                        capacidad=capacidad,
                        balance=balance,
                        estado="vacia",
                        costo_racional=None,
                        costo_entero=None,
                        brecha_celda=None,
                    )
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
                    DetalleCelda(
                        capacidad=capacidad,
                        balance=balance,
                        estado="vacia",
                        costo_racional=None,
                        costo_entero=None,
                        brecha_celda=None,
                    )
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
                DetalleCelda(
                    capacidad=capacidad,
                    balance=balance,
                    estado=estado,
                    costo_racional=costo_racional,
                    costo_entero=costo_entero,
                    brecha_celda=brecha,
                    testigo_x=tuple(testigo),
                    residuo=tuple(residuo),
                    obstruccion_local=obstruccion,
                )
            )
    return tuple(detalles)


def _geometria_de_malla(
    detalles: Sequence[DetalleCelda],
    limite_balance: int,
    limite_capacidad: int,
) -> GeometriaMalla:
    """Curvatura mixta discreta y frontera de Pareto de la malla (19b).

    Recibe el detalle exacto por celda del anillo 18b. Sobre el costo entero
    define la diferencia cruzada `kappa(t, s)`; publica solo los choques
    estrictamente positivos (superaditivos). La monotonia de cada eje compara
    celdas contiguas con costo definido. La frontera de Pareto conserva los
    pares `(costo_entero, costo_racional)` que ningun otro par domina.
    """

    costos: Dict[Tuple[int, int], int] = {}
    pares: set = set()
    for detalle in detalles:
        if detalle.costo_entero is None:
            continue
        costos[(detalle.capacidad, detalle.balance)] = int(detalle.costo_entero)
        if detalle.costo_racional is not None:
            pares.add((int(detalle.costo_entero), detalle.costo_racional))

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
    return GeometriaMalla(
        monotonia_capacidad=monotonia(True),
        monotonia_balance=monotonia(False),
        choques_superaditivos=tuple(choques),
        frontera_pareto_entera=frontera,
    )


def _energia_de_malla(
    detalles: Sequence[DetalleCelda],
    limite_balance: int,
    limite_capacidad: int,
    caja_capacidad: int,
    caja_balance: int,
) -> EnergiaMalla:
    """Curvatura acumulada y teorema telescopico de la malla (anillo 20b).

    Suma la curvatura mixta de todos los bloques `2 x 2` completos y la ata a
    la frontera de los mismos bloques, con la incidencia orientada de cada
    vertice. En un rectangulo lleno la incidencia solo deja las cuatro
    esquinas, de modo que la identidad se reduce a

        C(0,0) + C(T,S) - C(T,0) - C(0,S) = sum kappa.

    Con celdas ausentes, la incidencia describe la frontera de la union de
    bloques completos y la igualdad se comprueba igual. Los excedentes separan
    la parte positiva y la negativa de la curvatura; su suma es la curvatura
    acumulada. La caja segura entra solo en `excedente_pareto_vs_caja`: suma
    el costo entero de las celdas de Pareto que caen fuera de ella (`-1` en un
    eje significa que la caja segura no existe).
    """

    costos: Dict[Tuple[int, int], int] = {}
    pares: Dict[Tuple[int, int], Tuple[int, Fraction]] = {}
    for detalle in detalles:
        if detalle.costo_entero is None:
            continue
        celda = (detalle.capacidad, detalle.balance)
        costos[celda] = int(detalle.costo_entero)
        if detalle.costo_racional is not None:
            pares[celda] = (int(detalle.costo_entero), detalle.costo_racional)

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
        if not (
            celda[0] <= caja_capacidad and celda[1] <= caja_balance
        )
    )
    return EnergiaMalla(
        curvatura_acumulada=curvatura_acumulada,
        borde_telescopico=borde_telescopico,
        identidad_telescopica=curvatura_acumulada == borde_telescopico,
        excedente_marginal=excedente_marginal,
        deficit_marginal=deficit_marginal,
        excedente_neto=curvatura_acumulada,
        celdas_envolvente_pareto=celdas_envolvente,
        excedente_pareto_vs_caja=excedente_pareto,
    )


def _regimen_de_malla(
    detalles: Sequence[DetalleCelda],
    limite_balance: int,
    limite_capacidad: int,
    energia: EnergiaMalla,
) -> RegimenMalla:
    """Regimen global de curvatura y saltos de la frontera (anillo 21b).

    Reutiliza la particion de la curvatura del 20b —`excedente_marginal` y
    `deficit_marginal`— para clasificar la superficie entera como aditiva,
    supermodular, submodular o mixta. Recorre ademas la envolvente de Pareto
    y, en cada celda suya, mide el menor incremento entero no negativo al
    pisar un vecino inmediato `(t+1, s)` o `(t, s+1)` que ya cae fuera de la
    envolvente. Un vecino mas barato no es una ruptura y no se publica.
    """

    costos: Dict[Tuple[int, int], int] = {}
    pares: Dict[Tuple[int, int], Tuple[int, Fraction]] = {}
    for detalle in detalles:
        if detalle.costo_entero is None:
            continue
        celda = (detalle.capacidad, detalle.balance)
        costos[celda] = int(detalle.costo_entero)
        if detalle.costo_racional is not None:
            pares[celda] = (int(detalle.costo_entero), detalle.costo_racional)

    excedente = energia.excedente_marginal
    deficit = energia.deficit_marginal
    if excedente + deficit != energia.curvatura_acumulada:
        raise ContratoViolado(
            "el regimen de malla no separa la curvatura acumulada",
            excedente=excedente,
            deficit=deficit,
        )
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
    saltos: List[Tuple[int, int, int]] = []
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
            saltos.append((capacidad, balance, min(incrementos)))
    return RegimenMalla(
        regimen_curvatura=regimen,
        flujo_superaditivo=excedente,
        flujo_subaditivo=deficit,
        saltos_frontera_pareto=tuple(saltos),
    )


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
    """Malla exacta de una perturbacion capacidad-balance (anillo 17b).

    Devuelve `(radio_balance, radio_capacidad, radio_balance_seguro,
    radio_capacidad_seguro, seguro, celdas_racionales, celdas_enteras,
    interferencias, motivo)`. Los radios por eje son primeros cortes; la caja
    segura es la de mayor area ancorada en el origen con todas sus celdas
    enteras. `interferencias` lista las celdas racionales sin entero.

    Con `detalle_celdas` agrega un decimo elemento: la tupla de `DetalleCelda`
    con el costo racional, el entero y la brecha de cada celda (anillo 18b).
    Sin el, el resultado y el cuerpo serializado son identicos al anillo 17.
    """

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
    resultado: Tuple[object, ...] = (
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
        resultado = resultado + (detalle,)
    if geometria_malla:
        if not detalle_celdas:
            resultado = resultado + ((),)
        resultado = resultado + (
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
        resultado = resultado + (energia,)
        if regimen_malla:
            resultado = resultado + (
                _regimen_de_malla(
                    detalle, limite_balance, limite_capacidad, energia
                ),
            )
    return resultado


def _defecto_ternario(
    simple_a: BrechaIntegralidad,
    simple_b: BrechaIntegralidad,
    simple_c: BrechaIntegralidad,
    par_ab: BrechaIntegralidad,
    par_ac: BrechaIntegralidad,
    par_bc: BrechaIntegralidad,
    triple: BrechaIntegralidad,
    deficit_vacio: Fraction = Fraction(0),
) -> Tuple[Fraction, Fraction, Fraction, Fraction]:
    """Defecto puro de una composicion ternaria (anillo 16c).

    Con `deficit(G) = optimo_racional(G) - optimo_entero(G)` firmado y
    `mu(S)` el deficit de la composicion del subconjunto `S`, la transformada
    de Mobius sobre las tres partes da

        Delta_3 = mu(ABC) - mu(AB) - mu(AC) - mu(BC)
                  + mu(A) + mu(B) + mu(C) - mu(vacio).

    Devuelve `(Delta_3, Delta_ab, Delta_ac, Delta_bc)`, donde
    `Delta_ij = mu(ij) - mu(i) - mu(j)` es el defecto puro del par. La
    identidad exacta que los ata es

        mu(ABC) = mu(A) + mu(B) + mu(C)
                  + Delta_ab + Delta_ac + Delta_bc + Delta_3 + mu(vacio).

    `Delta_3 > 0` es sinergia, `< 0` merma o interferencia y `= 0` dice que
    toda la interaccion cabe en los pares. Los siete cortes deben compartir
    el sentido; comparar maximos con minimos no es una identidad.
    """

    cortes = (simple_a, simple_b, simple_c, par_ab, par_ac, par_bc, triple)
    for corte in cortes:
        if not isinstance(corte, BrechaIntegralidad):
            raise ContratoViolado(
                "el defecto ternario no recibe una brecha de integralidad",
                valor=type(corte),
            )
    sentidos = {corte.sentido for corte in cortes}
    if len(sentidos) != 1:
        raise ContratoViolado(
            "el defecto ternario mezcla sentidos de optimizacion",
            sentidos=sorted(sentidos),
        )
    if isinstance(deficit_vacio, float) or not isinstance(
        deficit_vacio, (int, Fraction)
    ):
        raise ContratoViolado(
            "la linea base del defecto ternario no es exacta",
            valor=deficit_vacio,
        )
    base = Fraction(deficit_vacio)

    def deficit(corte: BrechaIntegralidad) -> Fraction:
        return corte.optimo_racional - corte.optimo_entero

    mu_a = deficit(simple_a)
    mu_b = deficit(simple_b)
    mu_c = deficit(simple_c)
    delta_ab = deficit(par_ab) - mu_a - mu_b
    delta_ac = deficit(par_ac) - mu_a - mu_c
    delta_bc = deficit(par_bc) - mu_b - mu_c
    delta_3 = (
        deficit(triple)
        - deficit(par_ab)
        - deficit(par_ac)
        - deficit(par_bc)
        + mu_a
        + mu_b
        + mu_c
        - base
    )
    return delta_3, delta_ab, delta_ac, delta_bc


def _mobius_de_defectos(
    deficits: Mapping[int, Fraction],
    k: int,
    deficit_vacio: Fraction = Fraction(0),
) -> Dict[int, Fraction]:
    """Transformada de Mobius exacta sobre los subconjuntos de `k` modulos (17c).

    `deficits` asocia a cada mascara no vacia `S` (bits 0..k-1) el deficit
    firmado `mu(S)`. Devuelve `Delta(S) = sum_{T subconjunto de S}
    (-1)^(|S|-|T|) mu(T)` para toda `S` no vacia, con `mu(vacio) =
    deficit_vacio`. La identidad inversa es

        mu(S) = sum_{T subconjunto de S} Delta(T),

    de modo que la descomposicion no pierde ni inventa defecto. Solo se
    admiten `k` en `{3, 4}` y valores `int` o `Fraction`: un `float` no es una
    medida exacta y se rechaza.
    """

    if k not in (3, 4):
        raise ContratoViolado(
            "la transformada de Mobius solo cubre tres o cuatro modulos",
            valor=k,
        )
    if isinstance(deficit_vacio, float) or not isinstance(
        deficit_vacio, (int, Fraction)
    ):
        raise ContratoViolado(
            "la linea base de Mobius no es exacta", valor=deficit_vacio
        )
    completo = (1 << k) - 1
    valores: Dict[int, Fraction] = {0: Fraction(deficit_vacio)}
    for mascara in range(1, completo + 1):
        if mascara not in deficits:
            raise ContratoViolado(
                "la descomposicion de Mobius no declara un subconjunto",
                valor=mascara,
            )
        crudo = deficits[mascara]
        if isinstance(crudo, bool) or not isinstance(crudo, (int, Fraction)):
            raise ContratoViolado(
                "el deficit de Mobius no es exacto", valor=crudo
            )
        valores[mascara] = Fraction(crudo)
    sobrantes = set(deficits) - set(range(1, completo + 1))
    if sobrantes:
        raise ContratoViolado(
            "la descomposicion de Mobius declara una mascara fuera de rango",
            valor=sorted(sobrantes),
        )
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
    """Cliques maximales del grafo de acoplamiento de `k` modulos (17c).

    Un grafo no dirigido sobre `{0, ..., k-1}`. Si el defecto se descompone
    como suma de interacciones soportadas en las aristas (modelo grafico), el
    soporte de su transformada de Mobius queda contenido en los subconjuntos de
    los cliques maximales. En un arbol los cliques maximales son aristas, asi
    que solo sobreviven los pares. En un triangulo (el unico ciclo de tres
    nodos) el clique maximal es el conjunto completo. Un ciclo de cuatro no es
    un clique: sus cliques maximales siguen siendo aristas, y por eso el
    conjunto completo no aparece en el soporte de un modelo puramente
    arista-a-arista. Se enumeran los cliques por fuerza bruta porque `k` es 3 o
    4.
    """

    if k not in (3, 4):
        raise ContratoViolado(
            "el acoplamiento solo cubre tres o cuatro modulos", valor=k
        )
    adyacencia = [[False] * k for _ in range(k)]
    for arista in aristas:
        if (
            not isinstance(arista, (tuple, list))
            or len(arista) != 2
        ):
            raise ContratoViolado(
                "la arista de acoplamiento no es un par", valor=arista
            )
        primero, segundo = int(arista[0]), int(arista[1])
        if (
            primero == segundo
            or not (0 <= primero < k)
            or not (0 <= segundo < k)
        ):
            raise ContratoViolado(
                "la arista de acoplamiento sale del grafo", valor=arista
            )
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
        if not any(
            set(clique) < set(otro) for otro in cliques
        )
    )
    return maximales


def _soporte_de_mobius(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[int, ...]:
    """Mascaras que la estructura de acoplamiento permite no nulas (17c)."""

    soporte: set[int] = set()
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
    """Clasifica el acoplamiento y predice el soporte de Mobius (anillo 17c).

    Devuelve `(clase, soporte, violaciones)` donde `clase` es `"arbol"`,
    `"un_ciclo"`, `"ciclo_parcial"` o `"otro"`, y `soporte` son las mascaras
    que la estructura permite. La clase se decide por componentes y aristas:

    - arbol: conexo con `k - 1` aristas; ningun `Delta_S` con `|S| >= 3`.
    - un_ciclo: conexo con `k` aristas y todos los grados iguales a 2. Con
      `k = 3` es un triangulo y el soporte incluye el conjunto completo; con
      `k = 4` es un ciclo de cuatro, que no es clique, y el soporte sigue sin
      subconjuntos de tres o mas. La clase no promete el conjunto completo.
    - ciclo_parcial: conexo con `k` aristas pero algun grado distinto de 2; el
      triangulo que contenga, si lo hay, aporta su clique.
    - otro: cualquier otra forma; el soporte es el que el grafo permite y no se
      promete nada mas.

    `violaciones` queda vacia porque esta funcion solo predice; el contraste
    con los `Delta` medidos lo hace quien la llama. El soporte es una
    prediccion **condicionada al modelo grafico**: no afirma que un `Delta_S`
    fuera del soporte sea cero para un defecto arbitrario, sino que una
    descomposicion sobre las aristas no puede generarlo.
    """

    if k not in (3, 4):
        raise ContratoViolado(
            "el criterio de acoplamiento solo cubre tres o cuatro modulos",
            valor=k,
        )
    adyacencia = [set() for _ in range(k)]
    normalizadas: List[Tuple[int, int]] = []
    for arista in aristas:
        primero, segundo = int(arista[0]), int(arista[1])
        if primero == segundo or not (0 <= primero < k) or not (0 <= segundo < k):
            raise ContratoViolado(
                "la arista de acoplamiento sale del grafo", valor=arista
            )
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
        # La unica componente ciclica es el grafo entero si y solo si todos
        # los grados son 2 (un ciclo que cubre los k modulos).
        clase = (
            "un_ciclo"
            if all(len(adyacencia[nodo]) == 2 for nodo in range(k))
            else "ciclo_parcial"
        )
    else:
        clase = "otro"
    soporte = _soporte_de_mobius(tuple(sorted(aristas_unicas)), k)
    return clase, soporte, ()


def _bosque_y_ciclos_del_nervio(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[Tuple[Tuple[int, int], ...], Tuple[Tuple[int, ...], ...]]:
    """Bosque generador y ciclos fundamentales del nervio (anillo 20c).

    Recorre las aristas normalizadas en orden lexicografico y conserva las que
    unen componentes distintas (union-find con rango). Las aristas rechazadas
    son las cuerdas: cada una cierra un unico camino en el bosque y define un
    ciclo fundamental. El camino se toma con un BFS determinista sobre la
    adyacencia ordenada, de modo que dos corridas publican el mismo ciclo.
    """

    if k < 1:
        raise ContratoViolado("el nervio no tiene modulos", valor=k)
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
    """Matriz de Gram ciclo-arista y su rango sobre `F_2` (anillo 21c).

    Con la incidencia `B_C[i, e] = 1` si la arista `e` pertenece al ciclo
    fundamental `i` (camino del bosque mas arista de cierre), la matriz de
    Gram no orientada es `G = B_C B_C^T`. Su diagonal cuenta las aristas de
    cada ciclo y su entrada `i, j` cuenta las aristas compartidas. El rango
    de `B_C` sobre `F_2` se calcula por eliminacion gaussiana y **debe**
    igualar `betti_1`: los ciclos fundamentales son una base del espacio de
    ciclos. `ciclos_disjuntos_en_aristas` es cierto si toda entrada fuera de
    la diagonal es cero; `solapamiento_maximo_aristas` es el mayor solape con
    la convencion `0` cuando hay a lo sumo un ciclo.
    """

    aristas_orden = tuple(sorted(set(aristas)))
    posicion = {arista: indice for indice, arista in enumerate(aristas_orden)}
    filas: List[List[int]] = []
    for ciclo in ciclos:
        if len(ciclo) < 3:
            raise ContratoViolado(
                "el ciclo fundamental no tiene tres vertices", valor=ciclo
            )
        fila = [0] * len(aristas_orden)
        for izquierda, derecha in zip(ciclo, tuple(ciclo[1:]) + (ciclo[0],)):
            arista = (
                (izquierda, derecha)
                if izquierda < derecha
                else (derecha, izquierda)
            )
            if arista not in posicion:
                raise ContratoViolado(
                    "el ciclo fundamental usa una arista del nervio",
                    valor=arista,
                )
            fila[posicion[arista]] = 1
        filas.append(fila)
    if len(filas) != betti_1:
        raise ContratoViolado(
            "los ciclos fundamentales no son una base",
            ciclos=len(filas),
            betti_1=betti_1,
        )
    gram = tuple(
        tuple(
            sum(filas[i][columna] * filas[j][columna] for columna in range(len(aristas_orden)))
            for j in range(len(filas))
        )
        for i in range(len(filas))
    )
    for i, fila in enumerate(gram):
        if fila[i] < 1:
            raise ContratoViolado(
                "un ciclo fundamental no tiene aristas", valor=i
            )
        for j in range(i + 1, len(gram)):
            if fila[j] != gram[j][i]:
                raise ContratoViolado(
                    "la matriz de Gram de ciclos no es simetrica",
                    valor=(i, j),
                )
    solapamiento = 0
    if betti_1 > 1:
        solapamiento = max(
            gram[i][j] for i in range(betti_1) for j in range(betti_1) if i != j
        )
    disjuntos = all(
        gram[i][j] == 0
        for i in range(betti_1)
        for j in range(betti_1)
        if i != j
    )
    # Rango sobre F_2 por eliminacion gaussiana de las filas de B_C.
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
        raise ContratoViolado(
            "la incidencia de ciclos pierde rango sobre F_2",
            rango=rango,
            betti_1=betti_1,
        )
    return gram, rango, disjuntos, solapamiento


def _incidencia_orientada_de_ciclos(
    ciclos: Sequence[Tuple[int, ...]],
    aristas: Sequence[Tuple[int, int]],
    betti_1: int,
) -> Tuple[Tuple[int, ...], ...]:
    """Incidencia ciclo-arista con signos, `B~_C` (anillo 23a).

    Cada ciclo fundamental es el camino del bosque desde `primero` hasta
    `segundo` (la cuerda), mas la arista de cierre `segundo -> primero`. Se
    orienta cada arista del nervio de `min` a `max`: el coeficiente es `+1` si
    el recorrido del ciclo va en ese sentido y `-1` si va en el contrario. El
    resultado es una matriz entera de `b_1` filas y `|E|` columnas con entradas
    en `{-1, 0, +1}`; su rango sobre `Q` debe ser `b_1` (la base fundamental es
    triangular por cuerdas) y sobre `F_2` tambien.
    """

    aristas_orden = tuple(sorted(set(aristas)))
    posicion = {arista: indice for indice, arista in enumerate(aristas_orden)}
    filas: List[Tuple[int, ...]] = []
    for ciclo in ciclos:
        if len(ciclo) < 3:
            raise ContratoViolado(
                "el ciclo fundamental no tiene tres vertices", valor=ciclo
            )
        fila = [0] * len(aristas_orden)
        pares = tuple(zip(ciclo, tuple(ciclo[1:]) + (ciclo[0],)))
        for izquierda, derecha in pares:
            if izquierda == derecha:
                raise ContratoViolado(
                    "el ciclo fundamental repite un vertice", valor=ciclo
                )
            arista = (
                (izquierda, derecha)
                if izquierda < derecha
                else (derecha, izquierda)
            )
            if arista not in posicion:
                raise ContratoViolado(
                    "el ciclo fundamental usa una arista del nervio",
                    valor=arista,
                )
            signo = 1 if izquierda < derecha else -1
            fila[posicion[arista]] += signo
        if any(valor not in (-1, 0, 1) for valor in fila):
            raise ContratoViolado(
                "el ciclo fundamental repite una arista", valor=ciclo
            )
        if not any(fila):
            raise ContratoViolado(
                "el ciclo fundamental no tiene aristas", valor=ciclo
            )
        filas.append(tuple(fila))
    if len(filas) != betti_1:
        raise ContratoViolado(
            "los ciclos orientados no son una base",
            ciclos=len(filas),
            betti_1=betti_1,
        )
    if filas:
        rango, _pivotes = _bareiss(filas)
        if rango != betti_1:
            raise ContratoViolado(
                "la incidencia orientada no tiene rango completo",
                rango=rango,
                betti_1=betti_1,
            )
    return tuple(filas)


def _bosques_generadores_por_kirchhoff(
    aristas: Sequence[Tuple[int, int]], k: int
) -> int:
    """Numero de bosques generadores por el teorema de Kirchhoff.

    Para cada componente conexa con al menos dos vertices se toma un menor
    principal del laplaciano; su determinante es el numero de arboles de
    expansion de esa componente. El producto sobre componentes es el numero de
    bosques con un arbol por componente, que es exactamente `det(G~)`. Un
    vertice aislado aporta un factor `1` (su unico arbol es el vacio).
    """

    if k < 1:
        raise ContratoViolado("el nervio no tiene modulos", valor=k)
    adyacencia: List[List[int]] = [[] for _ in range(k)]
    unicas = set()
    for primero, segundo in aristas:
        if primero == segundo:
            raise ContratoViolado(
                "la arista del nervio es un lazo", valor=(primero, segundo)
            )
        if not (0 <= primero < k) or not (0 <= segundo < k):
            raise ContratoViolado(
                "la arista del nervio sale del grafo", valor=(primero, segundo)
            )
        arista = (
            (primero, segundo)
            if primero < segundo
            else (segundo, primero)
        )
        unicas.add(arista)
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
            raise ContratoViolado(
                "el menor del laplaciano no cuenta arboles",
                valor=tau_componente,
            )
        total *= tau_componente
    return total


def _gram_orientado(
    incidencia: Sequence[Sequence[int]],
    matriz_no_orientada: Sequence[Sequence[int]],
    aristas: Sequence[Tuple[int, int]],
    k: int,
    betti_1: int,
) -> Optional[GramOrientado]:
    """Gram orientado `G~ = B~_C B~_C^T` y conteo de bosques (anillo 23a).

    Verifica la simetria y el rango completo, calcula `tau = det(G~)`, lo
    contrasta con Kirchhoff y con los invariantes de Smith, y mide las dos
    lecturas de rango modular: `B~_C` sobre `F_2` (siempre `b_1`) y `G~` sobre
    `F_2` (puede perder torsion par). Sin ciclos no hay lectura: devuelve
    `None`.
    """

    n = len(incidencia)
    if n != betti_1:
        raise ContratoViolado(
            "la incidencia orientada no tiene el rango del nervio",
            filas=n,
            betti_1=betti_1,
        )
    if n == 0:
        tau_vacio = _bosques_generadores_por_kirchhoff(aristas, k)
        if tau_vacio != 1:
            raise ContratoViolado(
                "un bosque no tiene un unico bosque generador",
                valor=tau_vacio,
            )
        determinante_no_orientado = _determinante_entero(matriz_no_orientada)
        return GramOrientado(
            matriz_incidencia=(),
            matriz_gram=(),
            bosques_generadores=1,
            determinante_no_orientado=determinante_no_orientado,
            diferencia_det_paridad=determinante_no_orientado - 1,
            invariantes_smith=(),
            rango_orientado_f2=0,
            deficit_f2_orientado=0,
            rango_gram_orientado_f2=0,
            deficit_gram_orientado_f2=0,
            valuacion_2_orientada=0,
        )
    columnas = len(incidencia[0])
    if any(len(fila) != columnas for fila in incidencia):
        raise ContratoViolado("la incidencia orientada no es rectangular")
    for i in range(n):
        for j in range(n):
            valor = sum(
                incidencia[i][columna] * incidencia[j][columna]
                for columna in range(columnas)
            )
            if i == j and valor <= 0:
                raise ContratoViolado(
                    "un ciclo orientado no tiene aristas", valor=(i, valor)
                )
            if i != j and valor != sum(
                incidencia[j][columna] * incidencia[i][columna]
                for columna in range(columnas)
            ):
                raise ContratoViolado(
                    "el Gram orientado no es simetrico", valor=(i, j)
                )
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
    tau = _determinante_entero(gram)
    if tau <= 0:
        raise ContratoViolado(
            "el Gram orientado no es definido positivo", valor=tau
        )
    rango, pivotes = _bareiss(gram)
    if rango != n or len(pivotes) != n:
        raise ContratoViolado(
            "el Gram orientado no tiene rango completo",
            rango=rango,
            filas=n,
        )
    tau_kirchhoff = _bosques_generadores_por_kirchhoff(aristas, k)
    if tau != tau_kirchhoff:
        raise ContratoViolado(
            "el determinante del Gram orientado no cuenta bosques",
            determinante=tau,
            kirchhoff=tau_kirchhoff,
        )
    invariantes = _smith_normal_form(gram)
    if len(invariantes) != n or any(valor <= 0 for valor in invariantes):
        raise ContratoViolado(
            "los invariantes de Smith orientados no son de rango completo",
            invariantes=invariantes,
        )
    for anterior, actual in zip(invariantes, invariantes[1:]):
        if actual % anterior != 0:
            raise ContratoViolado(
                "los invariantes de Smith orientados no encadenan",
                invariantes=invariantes,
            )
    producto = 1
    for valor in invariantes:
        producto *= valor
    if producto != tau:
        raise ContratoViolado(
            "los invariantes orientados no multiplican el determinante",
            producto=producto,
            determinante=tau,
        )
    rango_orientado_f2 = _rango_modulo(incidencia, 2)
    if rango_orientado_f2 != n:
        raise ContratoViolado(
            "la incidencia orientada pierde rango sobre F_2",
            rango=rango_orientado_f2,
            betti_1=n,
        )
    rango_gram_f2 = _rango_modulo(gram, 2)
    esperado_gram_f2 = sum(1 for valor in invariantes if valor % 2 == 1)
    if rango_gram_f2 != esperado_gram_f2:
        raise ContratoViolado(
            "el rango F_2 del Gram orientado no coincide con Smith",
            rango=rango_gram_f2,
            esperado=esperado_gram_f2,
        )
    valuacion = sum(_valuacion_2(valor) for valor in invariantes)
    if valuacion != _valuacion_2(tau):
        raise ContratoViolado(
            "la valuacion 2 orientada no coincide con el determinante",
            valuacion=valuacion,
            determinante=tau,
        )
    determinante_no_orientado = _determinante_entero(matriz_no_orientada)
    return GramOrientado(
        matriz_incidencia=tuple(tuple(fila) for fila in incidencia),
        matriz_gram=gram,
        bosques_generadores=tau,
        determinante_no_orientado=determinante_no_orientado,
        diferencia_det_paridad=determinante_no_orientado - tau,
        invariantes_smith=invariantes,
        rango_orientado_f2=rango_orientado_f2,
        deficit_f2_orientado=n - rango_orientado_f2,
        rango_gram_orientado_f2=rango_gram_f2,
        deficit_gram_orientado_f2=n - rango_gram_f2,
        valuacion_2_orientada=valuacion,
    )


def _adjunta_entera(
    matriz: Sequence[Sequence[int]],
) -> Tuple[Tuple[int, ...], ...]:
    """Adjunta clasica entera, `adj(A)[i][j] = (-1)^(i+j) det(M_{j,i})`."""

    n = len(matriz)
    if n == 0:
        return ()
    if any(len(fila) != n for fila in matriz):
        raise ContratoViolado("la matriz de la adjunta no es cuadrada")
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
) -> HodgeCiclos:
    """Flujo armonico minimo de `w = (1, ..., 1)` y su energia (anillo 23b).

    Comprueba `G~ adj(G~) = tau I`, calcula `f = (1/tau) B~_C^T adj(G~) w` y
    verifica las dos identidades que lo definen: `B~_C f = w` y
    `sum_e f(e)^2 = (1/tau) w^T adj(G~) w >= 0`. Sin ciclos publica flujo cero
    de longitud `|E|` y energia cero.
    """

    n = len(gram)
    if n == 0:
        return HodgeCiclos(
            holonomia=(),
            adjunta_gram=(),
            flujo_armonico=tuple(Fraction(0) for _ in range(num_aristas)),
            energia_hodge=Fraction(0),
        )
    if tau <= 0:
        raise ContratoViolado(
            "la energia de Hodge exige determinante positivo", valor=tau
        )
    if len(adjunta) != n or any(len(fila) != n for fila in adjunta):
        raise ContratoViolado("la adjunta del Gram orientado no es cuadrada")
    for i in range(n):
        for j in range(n):
            valor = sum(gram[i][t] * adjunta[t][j] for t in range(n))
            esperado = tau if i == j else 0
            if valor != esperado:
                raise ContratoViolado(
                    "la adjunta no invierte el Gram orientado",
                    valor=(i, j, valor),
                )
    holonomia = tuple(1 for _ in range(n))
    if any(len(fila) != num_aristas for fila in incidencia):
        raise ContratoViolado(
            "la incidencia orientada no cubre las aristas",
            columnas=len(incidencia[0]) if incidencia else 0,
            aristas=num_aristas,
        )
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
            raise ContratoViolado(
                "el flujo armonico no reproduce la holonomia",
                ciclo=i,
                valor=str(circulacion),
            )
    energia = Fraction(
        sum(holonomia[i] * adj_w[i] for i in range(n)), tau
    )
    if energia != sum(valor * valor for valor in flujo):
        raise ContratoViolado(
            "la energia de Hodge no coincide con la norma del flujo"
        )
    if energia < 0:
        raise ContratoViolado(
            "la energia de Hodge es negativa", valor=str(energia)
        )
    return HodgeCiclos(
        holonomia=holonomia,
        adjunta_gram=tuple(tuple(fila) for fila in adjunta),
        flujo_armonico=tuple(flujo),
        energia_hodge=energia,
    )


def _cotas_espectrales_de_gram(
    gram: Sequence[Sequence[int]],
    adjunta: Sequence[Sequence[int]],
    tau: int,
) -> Optional[CotasEspectralesGram]:
    """Cotas racionales exactas del espectro de `G~` (anillo 23c).

    Usa `lambda_max <= tr(G~)` y `lambda_min >= tau / tr(adj(G~))`, ambas
    validas para una matriz simetrica definida positiva. Verifica el polinomio
    caracteristico con Cayley-Hamilton y `chi(0) = (-1)^n tau != 0`, y exige
    `0 < lambda_min_cota <= lambda_max_cota`. Sin ciclos devuelve `None`.
    """

    n = len(gram)
    if n == 0:
        return None
    if tau <= 0:
        raise ContratoViolado(
            "las cotas espectrales exigen determinante positivo", valor=tau
        )
    polinomio = _polinomio_caracteristico(gram)
    if len(polinomio) != n + 1 or polinomio[0] != 1:
        raise ContratoViolado(
            "el polinomio caracteristico orientado no es monico"
        )
    if polinomio[-1] != ((-1) ** n) * tau:
        raise ContratoViolado(
            "el termino constante no es (-1)^n tau",
            constante=polinomio[-1],
            determinante=tau,
        )
    if not _cayley_hamilton(gram, polinomio):
        raise ContratoViolado(
            "el polinomio caracteristico orientado no anula la matriz"
        )
    traza = sum(gram[i][i] for i in range(n))
    if polinomio[1] != -traza:
        raise ContratoViolado(
            "la traza no coincide con el segundo coeficiente",
            traza=traza,
            coeficiente=polinomio[1],
        )
    traza_adjunta = sum(adjunta[i][i] for i in range(n))
    if traza_adjunta <= 0:
        raise ContratoViolado(
            "la traza de la adjunta no es positiva", valor=traza_adjunta
        )
    lambda_min_cota = Fraction(tau, traza_adjunta)
    lambda_max_cota = traza
    if not (Fraction(0) < lambda_min_cota <= Fraction(lambda_max_cota)):
        raise ContratoViolado(
            "las cotas espectrales no se ordenan",
            minimo=str(lambda_min_cota),
            maximo=lambda_max_cota,
        )
    kappa_cota = Fraction(lambda_max_cota) / lambda_min_cota
    if kappa_cota < 1:
        raise ContratoViolado(
            "el numero de condicion acotado es menor que uno",
            kappa=str(kappa_cota),
        )
    return CotasEspectralesGram(
        lambda_min_cota=lambda_min_cota,
        lambda_max_cota=lambda_max_cota,
        kappa_cota=kappa_cota,
        polinomio_caracteristico=polinomio,
    )


def _techo_raiz_entera(valor: int) -> int:
    """Menor entero `q >= 0` con `q^2 >= valor` (sin `float`, sin `math.ceil`)."""

    if valor < 0:
        raise ContratoViolado("la raiz techo exige un valor no negativo", valor=valor)
    raiz = isqrt(valor)
    return raiz if raiz * raiz == valor else raiz + 1


def _incidencia_nodo_arista(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[Tuple[int, ...], ...]:
    """Incidencia nodo-arista orientada `D` (anillo 24a).

    Cada columna es una arista canonica `(min, max)` del nervio: `-1` en el
    vertice menor y `+1` en el mayor. Su propiedad central es `D B~_C^T = 0`:
    toda circulacion de ciclos tiene divergencia nodal nula.
    """

    if k < 1:
        raise ContratoViolado("el nervio no tiene modulos", valor=k)
    aristas_orden = tuple(sorted(set(aristas)))
    incidencia = [[0] * len(aristas_orden) for _ in range(k)]
    for columna, (primero, segundo) in enumerate(aristas_orden):
        if (
            primero == segundo
            or not (0 <= primero < k)
            or not (0 <= segundo < k)
        ):
            raise ContratoViolado(
                "la arista del nervio sale del grafo", valor=(primero, segundo)
            )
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
) -> HodgeHelmholtz:
    """Descompone `f = (1, ..., 1)` en gradiente exacto y ciclo `(24a)`.

    La parte ciclica es `f_ciclo = (1/tau) B~_C^T adj(G~) B~_C f`; la parte
    gradiente es `f_grad = f - f_ciclo`. Se comprueban las cuatro identidades
    del teorema: `D f_ciclo = 0`, `B~_C f_grad = 0`, ortogonalidad y el
    teorema de Pitagoras discreto. Sin ciclos publica `f_ciclo = 0` y
    `f_grad = f`.
    """

    n = len(incidencia_ciclos)
    if len(incidencia_nodos) != num_vertices:
        raise ContratoViolado(
            "la incidencia nodal no cubre los vertices",
            filas=len(incidencia_nodos),
            vertices=num_vertices,
        )
    for fila in incidencia_nodos:
        if len(fila) != num_aristas:
            raise ContratoViolado("la incidencia nodal no cubre las aristas")
    if n != len(gram):
        raise ContratoViolado(
            "la incidencia ciclica no concuerda con el Gram orientado",
            filas=n,
            gram=len(gram),
        )
    for fila in incidencia_ciclos:
        if len(fila) != num_aristas:
            raise ContratoViolado("la incidencia ciclica no cubre las aristas")
    if n:
        for vertice in range(num_vertices):
            for ciclo in range(n):
                valor = sum(
                    incidencia_nodos[vertice][columna]
                    * incidencia_ciclos[ciclo][columna]
                    for columna in range(num_aristas)
                )
                if valor != 0:
                    raise ContratoViolado(
                        "la incidencia nodal no anula los ciclos",
                        valor=(vertice, ciclo, valor),
                    )
    flujo = tuple(1 for _ in range(num_aristas))
    if n == 0:
        flujo_ciclico = tuple(Fraction(0) for _ in range(num_aristas))
    else:
        if tau <= 0:
            raise ContratoViolado(
                "la descomposicion de Hodge exige determinante positivo",
                valor=tau,
            )
        holonomia = [
            sum(
                incidencia_ciclos[i][columna]
                for columna in range(num_aristas)
            )
            for i in range(n)
        ]
        adj_w = [
            sum(adjunta[i][j] * holonomia[j] for j in range(n))
            for i in range(n)
        ]
        flujo_ciclico = tuple(
            Fraction(
                sum(
                    incidencia_ciclos[i][columna] * adj_w[i]
                    for i in range(n)
                ),
                tau,
            )
            for columna in range(num_aristas)
        )
    flujo_gradiente = tuple(
        Fraction(flujo[columna]) - flujo_ciclico[columna]
        for columna in range(num_aristas)
    )
    conservacion_nodal = all(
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
        raise ContratoViolado(
            "la razon de frustracion ciclica sale de la unidad",
            valor=str(razon),
        )
    if not (
        conservacion_nodal and holonomia_nula and ortogonalidad and pitagoras
    ):
        raise ContratoViolado(
            "la descomposicion de Hodge no cierra",
            conservacion=conservacion_nodal,
            holonomia_nula=holonomia_nula,
            ortogonalidad=ortogonalidad,
            pitagoras=pitagoras,
        )
    return HodgeHelmholtz(
        incidencia_nodos=tuple(tuple(fila) for fila in incidencia_nodos),
        flujo_interfaz=flujo,
        flujo_ciclico=flujo_ciclico,
        flujo_gradiente=flujo_gradiente,
        energia_total=energia_total,
        energia_gradiente=energia_gradiente,
        energia_ciclica=energia_ciclica,
        razon_frustracion_ciclica=razon,
        conservacion_nodal=conservacion_nodal,
        holonomia_nula_gradiente=holonomia_nula,
        ortogonalidad_hodge=ortogonalidad,
        pitagoras_discreto=pitagoras,
    )


def _proyector_hodge_foster(
    incidencia_ciclos: Sequence[Sequence[int]],
    gram: Sequence[Sequence[int]],
    adjunta: Sequence[Sequence[int]],
    tau: int,
    num_aristas: int,
    num_vertices: int,
    componentes: int,
) -> ProyectorHodgeFoster:
    """Proyector ciclico entero escalado y ley exacta de Foster `(24b)`.

    `Pi_C = B~_C^T adj(G~) B~_C` y `Pi_grad = tau I - Pi_C`. Se verifica la
    idempotencia escalada `Pi_C^2 = tau Pi_C`, `Pi_grad^2 = tau Pi_grad`, la
    ortogonalidad `Pi_C Pi_grad = 0` y las trazas `tau b_1` y `tau(|V|-c)`.
    La resistencia efectiva `R_eff(e) = (Pi_grad)_{ee}/tau` cierra
    `sum_e R_eff(e) = |V| - c` (ley de Foster).
    """

    n = len(incidencia_ciclos)
    if len(gram) != n:
        raise ContratoViolado(
            "la incidencia ciclica no concuerda con el Gram orientado"
        )
    if tau <= 0:
        raise ContratoViolado(
            "el proyector de Hodge exige determinante positivo", valor=tau
        )
    if num_vertices < 1 or componentes < 1:
        raise ContratoViolado("el nervio no tiene vertices o componentes")
    proyector = [[0] * num_aristas for _ in range(num_aristas)]
    for a in range(num_aristas):
        for b in range(num_aristas):
            total = 0
            for i in range(n):
                izquierda = incidencia_ciclos[i][a]
                if izquierda == 0:
                    continue
                for j in range(n):
                    total += (
                        izquierda
                        * adjunta[i][j]
                        * incidencia_ciclos[j][b]
                    )
            proyector[a][b] = total
    gradiente = [
        [
            (tau if a == b else 0) - proyector[a][b]
            for b in range(num_aristas)
        ]
        for a in range(num_aristas)
    ]

    def producto(izquierda, derecha):
        return [
            [
                sum(
                    izquierda[i][t] * derecha[t][j]
                    for t in range(num_aristas)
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
    if any(
        not (Fraction(0) <= resistencia <= Fraction(1))
        for resistencia in resistencias
    ):
        raise ContratoViolado(
            "una resistencia efectiva sale de [0, 1]",
            resistencias=[str(valor) for valor in resistencias],
        )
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
        raise ContratoViolado(
            "el proyector de Hodge no cierra",
            idempotencia_ciclica=idempotencia_ciclica,
            idempotencia_gradiente=idempotencia_gradiente,
            ortogonalidad=ortogonalidad,
            traza_ciclica=traza_ciclica,
            traza_ciclica_esperada=traza_ciclica_esperada,
            traza_gradiente=traza_gradiente,
            traza_gradiente_esperada=traza_gradiente_esperada,
            ley_foster=ley_foster,
        )
    return ProyectorHodgeFoster(
        proyector_ciclico=tuple(tuple(fila) for fila in proyector),
        proyector_gradiente=tuple(tuple(fila) for fila in gradiente),
        tau=tau,
        idempotencia_ciclica=idempotencia_ciclica,
        idempotencia_gradiente=idempotencia_gradiente,
        ortogonalidad_proyectores=ortogonalidad,
        traza_ciclica=traza_ciclica,
        traza_gradiente=traza_gradiente,
        traza_ciclica_esperada=traza_ciclica_esperada,
        traza_gradiente_esperada=traza_gradiente_esperada,
        resistencias_efectivas=resistencias,
        suma_resistencias=suma_resistencias,
        suma_resistencias_esperada=suma_esperada,
        ley_foster=ley_foster,
    )


def _matriz_unimodular_de_gauge(n: int) -> Tuple[Tuple[int, ...], ...]:
    """Cambio de base determinista `U in GL_n(Z)` para el gauge `(24c)`.

    Para `n = 1` el unico cambio distinto de la identidad es `-1`; para
    `n >= 2` se usa la transveccion `fila_0 -> fila_0 + fila_1`, de
    determinante `1`. Ambos son unimodulares y dejan intacto el espacio de
    ciclos, de modo que solo cambian la base, no el proyector.
    """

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
    proyector: ProyectorHodgeFoster,
    lambda_min_lin: Fraction,
    lambda_max_lin: int,
) -> Optional[CotasPotenciaGram]:
    """Invariancia de gauge y refinamiento cuadratico del espectro `(24c)`.

    Comprueba que un cambio unimodular de base `B~_C -> U B~_C` deja intactos
    `Pi_C` y las resistencias efectivas. Con `tr(G~^2)` y `tr(adj(G~)^2)`
    afina las cotas sin raices ni `float`:

        lambda_max <= ceil(sqrt(tr(G~^2))),
        lambda_min >= tau / ceil(sqrt(tr(adj(G~)^2))).

    Las cotas refinadas quedan dentro de las lineales del anillo 23c y el
    signo de `chi` se comprueba fuera del intervalo refinado. Sin ciclos no
    hay espectro que acotar y devuelve `None`.
    """

    n = len(gram)
    if n == 0:
        return None
    if tau <= 0:
        raise ContratoViolado(
            "las cotas de potencia exigen determinante positivo", valor=tau
        )
    if len(incidencia_ciclos) != n:
        raise ContratoViolado(
            "la incidencia ciclica no concuerda con el Gram orientado"
        )
    num_aristas = len(incidencia_ciclos[0]) if incidencia_ciclos else 0
    gauge = _matriz_unimodular_de_gauge(n)
    if _determinante_entero(gauge) not in (-1, 1):
        raise ContratoViolado("la matriz de gauge no es unimodular")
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
        raise ContratoViolado(
            "el cambio unimodular no conserva el determinante del Gram"
        )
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
                    total += (
                        izquierda
                        * adjunta_gauge[i][j]
                        * incidencia_gauge[j][b]
                    )
            proyector_gauge[a][b] = total
    proyector_ciclico_invariante = all(
        proyector_gauge[a][b] == proyector.proyector_ciclico[a][b]
        for a in range(num_aristas)
        for b in range(num_aristas)
    )
    proyector_gradiente_gauge = [
        [
            (tau if a == b else 0) - proyector_gauge[a][b]
            for b in range(num_aristas)
        ]
        for a in range(num_aristas)
    ]
    resistencias_gauge = tuple(
        Fraction(proyector_gradiente_gauge[i][i], tau)
        for i in range(num_aristas)
    )
    resistencias_invariantes = resistencias_gauge == (
        proyector.resistencias_efectivas
    )
    if not proyector_ciclico_invariante or not resistencias_invariantes:
        raise ContratoViolado(
            "el cambio de base de ciclos mueve el proyector",
            proyector=proyector_ciclico_invariante,
            resistencias=resistencias_invariantes,
        )
    gram_cuadrado = _producto_de_matrices(gram, gram)
    traza_gram_cuadrado = sum(gram_cuadrado[i][i] for i in range(n))
    adjunta_cuadrado = _producto_de_matrices(adjunta, adjunta)
    traza_adjunta_cuadrado = sum(adjunta_cuadrado[i][i] for i in range(n))
    raiz_techo_gram = _techo_raiz_entera(traza_gram_cuadrado)
    raiz_techo_adjunta = _techo_raiz_entera(traza_adjunta_cuadrado)
    if raiz_techo_adjunta <= 0:
        raise ContratoViolado("la traza cuadrada de la adjunta es nula")
    lambda_min_cuad = Fraction(tau, raiz_techo_adjunta)
    lambda_max_cuad = raiz_techo_gram
    kappa_cuad = Fraction(lambda_max_cuad) / lambda_min_cuad
    if not (
        lambda_min_lin
        <= lambda_min_cuad
        <= lambda_max_cuad
        <= lambda_max_lin
    ):
        raise ContratoViolado(
            "el refinamiento cuadratico no queda dentro de las cotas lineales",
            minimo_lineal=str(lambda_min_lin),
            minimo_cuadratico=str(lambda_min_cuad),
            maximo_cuadratico=lambda_max_cuad,
            maximo_lineal=lambda_max_lin,
        )
    polinomio = _polinomio_caracteristico(gram)

    def evaluar(coeficientes: Sequence[int], punto: int) -> int:
        total = 0
        for coeficiente in coeficientes:
            total = total * punto + coeficiente
        return total

    x_alto = lambda_max_cuad + 1
    x_bajo = (
        lambda_min_cuad.numerator // lambda_min_cuad.denominator - 1
    )
    signo_alto_positivo = evaluar(polinomio, x_alto) > 0
    signo_bajo_positivo = ((-1) ** n) * evaluar(polinomio, x_bajo) > 0
    if not (signo_alto_positivo and signo_bajo_positivo):
        raise ContratoViolado(
            "el signo del polinomio caracteristico no es constante fuera del intervalo"
        )
    return CotasPotenciaGram(
        matriz_gauge=gauge,
        proyector_ciclico_invariante=proyector_ciclico_invariante,
        resistencias_invariantes=resistencias_invariantes,
        traza_gram_cuadrado=traza_gram_cuadrado,
        traza_adjunta_cuadrado=traza_adjunta_cuadrado,
        raiz_techo_gram=raiz_techo_gram,
        raiz_techo_adjunta=raiz_techo_adjunta,
        lambda_min_cuad=lambda_min_cuad,
        lambda_max_cuad=lambda_max_cuad,
        kappa_cuad=kappa_cuad,
        signo_bajo_positivo=signo_bajo_positivo,
        signo_alto_positivo=signo_alto_positivo,
    )


def _componentes_del_nervio(
    aristas: Sequence[Tuple[int, int]], k: int
) -> Tuple[Tuple[int, ...], ...]:
    """Particion determinista del nervio en componentes conexas (25a)."""

    if k < 1:
        raise ContratoViolado("el nervio no tiene modulos", valor=k)
    adyacencia: List[set] = [set() for _ in range(k)]
    for primero, segundo in aristas:
        if primero == segundo:
            raise ContratoViolado(
                "la arista del nervio es un lazo", valor=(primero, segundo)
            )
        if not (0 <= primero < k) or not (0 <= segundo < k):
            raise ContratoViolado(
                "la arista del nervio sale del grafo", valor=(primero, segundo)
            )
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
        raise ContratoViolado("la matriz de la inversa no es cuadrada")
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
            raise ContratoViolado(
                "la matriz de la inversa es singular", valor=columna
            )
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
    """Pseudoinversa de Moore-Penrose exacta de `L = D D^T` (25a).

    Por componente conexa de `m >= 2` vertices usa la identidad

        L_C^+ = (L_C + J_m / m)^{-1} - J_m / m,

    donde `J_m` es la matriz de unos. Un vertice aislado aporta el bloque
    `0` de tamano `1`. La pseudoinversa global es la suma directa de bloques.
    """

    n = len(laplaciano)
    if any(len(fila) != n for fila in laplaciano):
        raise ContratoViolado("el laplaciano nodal no es cuadrado")
    cubiertos: List[int] = []
    pseudo = [[Fraction(0)] * n for _ in range(n)]
    for componente in componentes:
        miembros = tuple(componente)
        if any(not (0 <= vertice < n) for vertice in miembros):
            raise ContratoViolado(
                "la componente nodal sale del laplaciano", valor=miembros
            )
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
        raise ContratoViolado(
            "las componentes nodales no cubren el laplaciano",
            cubiertos=sorted(cubiertos),
        )
    return pseudo


def _laplaciano_foster_global(
    incidencia_nodos: Sequence[Sequence[int]],
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    componentes: Sequence[Sequence[int]],
    hodge: HodgeHelmholtz,
    proyector: ProyectorHodgeFoster,
) -> LaplacianoFosterGlobal:
    """Laplaciano nodal, pseudoinversa exacta y metrica de resistencia (25a).

    Construye `L = D D^T`, su pseudoinversa de Moore-Penrose `L^+`, el
    potencial armonico `phi = L^+ (D f)` con `f = (1, ..., 1)` y la matriz de
    resistencia nodal `R_nodal(u, v) = (e_u - e_v)^T L^+ (e_u - e_v)`. Exige
    las cuatro identidades de `L^+`, la reconstruccion `D^T phi = f_grad` del
    anillo 24a, la desigualdad triangular en cada componente, la identidad
    `R_nodal(u_e, v_e) = R_eff(e)` en cada arista y el cierre del indice de
    Kirchhoff `Kf(C_r) = |C_r| tr(L^+_{C_r})`.
    """

    aristas_orden = tuple(sorted(set(aristas)))
    num_aristas = len(aristas_orden)
    if len(incidencia_nodos) != num_vertices:
        raise ContratoViolado(
            "la incidencia nodal no cubre los vertices",
            filas=len(incidencia_nodos),
            vertices=num_vertices,
        )
    for fila in incidencia_nodos:
        if len(fila) != num_aristas:
            raise ContratoViolado("la incidencia nodal no cubre las aristas")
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

    def producto_entero(
        izquierda: Sequence[Sequence[object]],
        derecha: Sequence[Sequence[object]],
    ) -> List[List[object]]:
        filas = len(izquierda)
        columnas = len(derecha[0]) if derecha else 0
        comun = len(derecha)
        return [
            [
                sum(
                    izquierda[i][t] * derecha[t][j]  # type: ignore[operator]
                    for t in range(comun)
                )
                for j in range(columnas)
            ]
            for i in range(filas)
        ]

    doble = producto_entero(producto_entero(laplaciano, pseudo), laplaciano)
    pseudoinversa_valida = all(
        doble[i][j] == laplaciano[i][j]
        for i in range(num_vertices)
        for j in range(num_vertices)
    ) and all(
        producto_entero(producto_entero(pseudo, laplaciano), pseudo)[i][j]
        == pseudo[i][j]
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
        sum(
            pseudo[i][j] * divergencia[j] for j in range(num_vertices)
        )
        for i in range(num_vertices)
    )
    reconstruido = tuple(
        sum(
            incidencia_nodos[vertice][columna] * potencial[vertice]
            for vertice in range(num_vertices)
        )
        for columna in range(num_aristas)
    )
    reconstruye = reconstruido == tuple(hodge.flujo_gradiente)
    resistencia_nodal = [
        [
            pseudo[i][i] + pseudo[j][j] - 2 * pseudo[i][j]
            for j in range(num_vertices)
        ]
        for i in range(num_vertices)
    ]
    identidad_arista = all(
        resistencia_nodal[primero][segundo]
        == proyector.resistencias_efectivas[columna]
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
        raise ContratoViolado(
            "el laplaciano nodal no cierra",
            pseudoinversa=pseudoinversa_valida,
            simetria=simetria,
            filas_nulas=filas_nulas,
            reconstruye=reconstruye,
            identidad_arista=identidad_arista,
            triangular=triangular,
            kirchhoff=cierra,
        )
    return LaplacianoFosterGlobal(
        laplaciano_nodos=tuple(tuple(fila) for fila in laplaciano),
        pseudoinversa_laplaciana=tuple(tuple(fila) for fila in pseudo),
        divergencia_nodal=divergencia,
        potencial_armonico=potencial,
        flujo_gradiente_reconstruido=reconstruido,
        matriz_resistencia_nodal=tuple(
            tuple(fila) for fila in resistencia_nodal
        ),
        kirchhoff_por_componente=tuple(kirchhoff),
        kirchhoff_esperado_por_componente=tuple(esperado),
        indice_kirchhoff=indice,
        pseudoinversa_valida=pseudoinversa_valida,
        simetria_pseudoinversa=simetria,
        filas_nulas_pseudoinversa=filas_nulas,
        potencial_reconstruye_gradiente=reconstruye,
        desigualdad_triangular=triangular,
        identidad_arista=identidad_arista,
        indice_kirchhoff_cerrado=cierra,
    )


def _conteo_de_arboles_conexo(
    aristas: Sequence[Tuple[int, int]], k: int
) -> int:
    """Numero de arboles de expansion de un grafo, `0` si desconecta (25b).

    A diferencia del conteo de bosques generadores, que vale `1` por vertice
    aislado, aqui se cuenta un unico arbol que cubra **todos** los vertices:
    si el grafo tiene mas de una componente el resultado es `0`. Las aristas
    paralelas se conservan (cada una multiplica el laplaciano), los lazos se
    ignoran.
    """

    if k < 1:
        raise ContratoViolado("el grafo no tiene vertices", valor=k)
    aristas_validas: List[Tuple[int, int]] = []
    adyacencia: List[set] = [set() for _ in range(k)]
    for primero, segundo in aristas:
        if primero == segundo:
            continue
        if not (0 <= primero < k) or not (0 <= segundo < k):
            raise ContratoViolado(
                "la arista del grafo sale del grafo", valor=(primero, segundo)
            )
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
    indice = {vertice: posicion for posicion, vertice in enumerate(range(k))}
    laplaciano = [[0] * k for _ in range(k)]
    for primero, segundo in aristas_validas:
        fila = indice[primero]
        columna = indice[segundo]
        laplaciano[fila][fila] += 1
        laplaciano[columna][columna] += 1
        laplaciano[fila][columna] -= 1
        laplaciano[columna][fila] -= 1
    menor = [fila[:-1] for fila in laplaciano[:-1]]
    return _determinante_entero(menor)


def _contraer_arista(
    aristas: Sequence[Tuple[int, int]], arista: Tuple[int, int], k: int
) -> Tuple[Tuple[Tuple[int, int], ...], int]:
    """Contrae una arista y devuelve el multigrafo reetiquetado (25b)."""

    primero, segundo = arista
    if primero == segundo:
        raise ContratoViolado("no se contrae un lazo", valor=arista)
    if not (0 <= primero < k) or not (0 <= segundo < k):
        raise ContratoViolado("la arista a contraer sale del grafo", valor=arista)
    raiz = min(primero, segundo)
    absorbido = max(primero, segundo)

    def destino(vertice: int) -> int:
        return raiz if vertice == absorbido else vertice

    contraidas: List[Tuple[int, int]] = []
    for actual in aristas:
        if (
            (min(actual), max(actual))
            == (min(arista), max(arista))
        ):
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
    proyector: ProyectorHodgeFoster,
) -> CirugiaKirchhoff:
    """Borrado-contraccion de aristas con conteo exacto de arboles (25b).

    Para cada arista `e` de la componente `C_e`, con `F_e` el producto de los
    arboles de las demas componentes, publica `tau(borrada) = F_e
    tau(C_e \\ e)`, `tau(contraida) = F_e tau(C_e / e)` y `tau(total) = F_e
    tau(C_e)`. La identidad de borrado-contraccion y la ley de resistencia
    exacta `tau(contraida) = tau(total) R_eff(e)` se comprueban en enteros.
    Un puente tiene `tau(borrada) = 0`.
    """

    aristas_orden = tuple(sorted(set(aristas)))
    if num_vertices < 1:
        raise ContratoViolado("el nervio no tiene vertices", valor=num_vertices)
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
        raise ContratoViolado(
            "el conteo de arboles no coincide con el determinante del Gram",
            contado=producto_total,
            gram=tau,
        )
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
        local = (
            posicion[arista[0]],
            posicion[arista[1]],
        )
        resto = tuple(
            actual for actual in locales if actual != local
        )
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
    total_borrada_mas_contraida = all(
        tau_borrada[indice] + tau_contraida[indice] == producto_total
        for indice in range(len(aristas_orden))
    )
    ley_resistencia = True
    for indice in range(len(aristas_orden)):
        esperado = Fraction(producto_total) * proyector.resistencias_efectivas[
            indice
        ]
        if esperado.denominator != 1 or int(esperado) != tau_contraida[indice]:
            ley_resistencia = False
    if not (total_borrada_mas_contraida and ley_resistencia):
        raise ContratoViolado(
            "la cirugia de Kirchhoff no cierra",
            borrada_mas_contraida=total_borrada_mas_contraida,
            ley_resistencia=ley_resistencia,
        )
    return CirugiaKirchhoff(
        aristas=aristas_orden,
        bosques_totales=producto_total,
        bosques_por_componente=tuple(arboles_componente),
        tau_borrada=tuple(tau_borrada),
        tau_contraida=tuple(tau_contraida),
        es_puente=tuple(puentes),
        resistencias_efectivas=tuple(proyector.resistencias_efectivas),
        cirugia_cierra=total_borrada_mas_contraida,
        identidad_resistencia=ley_resistencia,
    )


def _dualidad_matrix_tree(
    incidencia_nodos: Sequence[Sequence[int]],
    incidencia_ciclos: Sequence[Sequence[int]],
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    componentes: Sequence[Sequence[int]],
) -> DualidadMatrixTree:
    """Cofactores uniformes del laplaciano nodal frente a `det(G~)` (25c).

    En cada componente conexa `C_r` se calculan **todos** los cofactores
    principales del laplaciano nodal `L_{C_r}` (borrando la fila y la columna
    del mismo vertice) y se comprueba en enteros que valen `tau(C_r)`. Se
    calcula ademas `det(G~_{C_r})` con la incidencia orientada de ciclos
    restringida a las aristas de la componente y se certifica la igualdad.
    """

    aristas_orden = tuple(sorted(set(aristas)))
    num_aristas = len(aristas_orden)
    cofactores: List[Tuple[int, ...]] = []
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
                sum(filas_ciclo[i][columna] * filas_ciclo[j][columna]
                    for columna in columnas)
                for j in range(len(filas_ciclo))
            ]
            for i in range(len(filas_ciclo))
        ]
        determinante = _determinante_entero(gram)
        if len(set(valores)) != 1:
            uniformes = False
        if valores and (valores[0] != determinante):
            equivalencia = False
        cofactores.append(tuple(valores))
        determinantes.append(determinante)
    if not (uniformes and equivalencia):
        raise ContratoViolado(
            "la dualidad nodal-ciclica no cierra",
            uniformes=uniformes,
            equivalencia=equivalencia,
        )
    return DualidadMatrixTree(
        componentes=tuple(len(componente) for componente in componentes),
        cofactores=tuple(cofactores),
        determinantes_gram=tuple(determinantes),
        cofactores_uniformes=uniformes,
        equivalencia_nodal_ciclica=equivalencia,
    )


def _determinante_entero(matriz: Sequence[Sequence[int]]) -> int:
    """Determinante exacto por eliminacion de Gauss sobre `Fraction`."""

    n = len(matriz)
    if n == 0:
        return 1
    if any(len(fila) != n for fila in matriz):
        raise ContratoViolado("la matriz del determinante no es cuadrada")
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
        raise ContratoViolado(
            "el determinante entero no cerro", valor=str(determinante)
        )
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
    """Coeficientes enteros de `det(xI - A)` por las identidades de Newton.

    `p(x) = x^n + c_1 x^{n-1} + ... + c_n`, con
    `c_k = -(1/k) sum_{i=1}^k c_{k-i} tr(A^i)`. Las divisiones son exactas y
    se comprueban: el resultado es un polinomio monico de coeficientes enteros.
    """

    n = len(matriz)
    if n == 0:
        return (1,)
    if any(len(fila) != n for fila in matriz):
        raise ContratoViolado("la matriz del polinomio no es cuadrada")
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
            raise ContratoViolado(
                "el polinomio caracteristico no tiene coeficientes enteros",
                grado=grado,
                valor=str(coeficientes[grado]),
            )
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
    """Menores, pivotes `D` de `G = L D L^T` e inercia de Sylvester.

    Los pivotes son los cocientes `m_k / m_{k-1}` de los menores principales.
    Sobre una matriz definida positiva todos son positivos; un pivote nulo o
    negativo refuta la lectura del Gram como forma definida positiva.
    """

    n = len(matriz)
    menores = _menores_principales(matriz)
    pivotes: List[Fraction] = []
    anterior = 1
    for menor in menores:
        if menor == 0:
            raise ContratoViolado(
                "el Gram de ciclos tiene un menor principal nulo",
                menores=menores,
            )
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
        raise ContratoViolado("la matriz del rango modular no es rectangular")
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
    """Invariantes de Smith `d_1 | ... | d_r` por divisores determinantes.

    `Delta_k` es el mcd de todos los menores de orden `k` y
    `d_k = Delta_k / Delta_{k-1}`. Sobre una matriz de Gram de ciclos
    independientes el rango es completo y el producto de los invariantes es
    `|det(G)|`; cada factor par es torsion 2 del reticulo.
    """

    n = len(matriz)
    if n == 0:
        return ()
    if any(len(fila) != n for fila in matriz):
        raise ContratoViolado("la matriz de Smith no es cuadrada")
    divisores: List[int] = [1]
    alcanzado = n
    for orden in range(1, n + 1):
        maximo = 0
        for filas in itertools.combinations(range(n), orden):
            for columnas in itertools.combinations(range(n), orden):
                submatriz = [
                    [matriz[i][j] for j in columnas] for i in filas
                ]
                maximo = gcd(maximo, abs(_determinante_entero(submatriz)))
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
            raise ContratoViolado(
                "los divisores determinantes no encadenan",
                orden=orden,
            )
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
        raise ContratoViolado("la valuacion 2 de cero no esta definida")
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
) -> Optional[EspectroGram]:
    """Espectro exacto del Gram de ciclos (anillo 22).

    La matriz es simetrica, entera y definida positiva porque sus filas son
    una base del espacio de ciclos. Se verifican las identidades que ligan las
    tres lecturas: `det = (-1)^n p_n = prod(pivotes) = prod(invariantes)`,
    `traza = -p_1`, Cayley-Hamilton, inercia `(n, 0, 0)` y
    `rango_F2 = #{d_i impar}`. Cualquier discrepancia levanta. Sin ciclos no
    hay espectro: devuelve `None`.
    """

    if not con_espectro and not con_congruencia and not con_smith:
        return None
    n = len(matriz)
    if n == 0:
        return None
    if any(len(fila) != n for fila in matriz):
        raise ContratoViolado("el Gram de ciclos no es cuadrado")
    if n != betti_1:
        raise ContratoViolado(
            "el Gram de ciclos no tiene el rango del nervio",
            filas=n,
            betti_1=betti_1,
        )
    for i in range(n):
        for j in range(n):
            valor = matriz[i][j]
            if isinstance(valor, bool) or not isinstance(valor, int):
                raise ContratoViolado(
                    "el Gram de ciclos no es entero", valor=valor
                )
            if i == j and valor <= 0:
                raise ContratoViolado(
                    "un ciclo no tiene aristas", valor=(i, valor)
                )
            if i != j and valor != matriz[j][i]:
                raise ContratoViolado(
                    "el Gram de ciclos no es simetrico", valor=(i, j)
                )
    determinante = _determinante_entero(matriz)
    if determinante <= 0:
        raise ContratoViolado(
            "el Gram de ciclos no es definido positivo",
            determinante=determinante,
        )
    rango, columnas_pivote = _bareiss(matriz)
    if rango != n or len(columnas_pivote) != n:
        raise ContratoViolado(
            "el Gram de ciclos no tiene rango completo",
            rango=rango,
            filas=n,
        )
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
            raise ContratoViolado(
                "el polinomio caracteristico no cierra",
                polinomio=polinomio,
            )
        if not _cayley_hamilton(matriz, polinomio):
            raise ContratoViolado(
                "el polinomio caracteristico no anula la matriz"
            )
    menores: Tuple[int, ...] = ()
    pivotes: Tuple[Fraction, ...] = ()
    positivos = negativos = ceros = 0
    if con_congruencia:
        menores, pivotes, positivos, negativos, ceros = (
            _congruencia_de_gram(matriz)
        )
        if menores[-1] != determinante:
            raise ContratoViolado(
                "el ultimo menor principal no es el determinante",
                menor=menores[-1],
                determinante=determinante,
            )
        producto = Fraction(1)
        for pivote in pivotes:
            producto *= pivote
        if producto != Fraction(determinante):
            raise ContratoViolado(
                "los pivotes de la congruencia no multiplican el determinante",
                producto=str(producto),
            )
        if (positivos, negativos, ceros) != (n, 0, 0):
            raise ContratoViolado(
                "la inercia del Gram no es definida positiva",
                inercia=(positivos, negativos, ceros),
            )
    invariantes: Tuple[int, ...] = ()
    rango_f2 = deficit = valuacion = 0
    if con_smith:
        invariantes = _smith_normal_form(matriz)
        if len(invariantes) != n or any(valor <= 0 for valor in invariantes):
            raise ContratoViolado(
                "los invariantes de Smith no son de rango completo",
                invariantes=invariantes,
            )
        for anterior, actual in zip(invariantes, invariantes[1:]):
            if actual % anterior != 0:
                raise ContratoViolado(
                    "los invariantes de Smith no se dividen en cadena",
                    invariantes=invariantes,
                )
        producto = 1
        for valor in invariantes:
            producto *= valor
        if producto != determinante:
            raise ContratoViolado(
                "los invariantes de Smith no multiplican el determinante",
                producto=producto,
                determinante=determinante,
            )
        rango_f2 = sum(1 for valor in invariantes if valor % 2 == 1)
        if rango_f2 != _rango_modulo(matriz, 2):
            raise ContratoViolado(
                "el rango F_2 no coincide con los invariantes impares",
                rango_f2=rango_f2,
                invariantes=invariantes,
            )
        deficit = n - rango_f2
        valuacion = sum(_valuacion_2(valor) for valor in invariantes)
        if valuacion != _valuacion_2(determinante):
            raise ContratoViolado(
                "la valuacion 2 no coincide con el determinante",
                valuacion=valuacion,
                determinante=determinante,
            )
    return EspectroGram(
        polinomio_caracteristico=polinomio,
        traza=traza if con_espectro else 0,
        determinante=determinante,
        rango=n,
        norma_frobenius=norma if con_espectro else 0,
        menores_principales=menores,
        pivotes_congruencia=pivotes,
        inercia_positiva=positivos,
        inercia_negativa=negativos,
        inercia_cero=ceros,
        invariantes_smith=invariantes,
        rango_f2=rango_f2,
        deficit_f2=deficit,
        valuacion_2=valuacion,
    )


def _homologia_del_nervio(
    aristas: Sequence[Tuple[int, int]], k: int, con_ciclos: bool = False,
    con_gram: bool = False,
) -> Tuple[object, ...]:
    """Primer numero de Betti del nervio de acoplamiento (anillo 19c).

    El nervio es el grafo no dirigido sobre `{0, ..., k-1}` con las aristas
    declaradas. Para un complejo de dimension uno,

        b_1 = |E| - |V| + c,

    con `c` el numero de componentes conexas (los vertices aislados cuentan).
    `b_1 = 0` caracteriza un **bosque**: no hay ciclos, la homologia de orden
    superior se anula y una descomposicion soportada en las aristas no puede
    generar un dividendo de Mobius de orden tres o mas (teorema de
    anulamiento del bosque). `es_bosque` publica esa igualdad y
    `anulamiento_orden_superior` la contrasta con los `Delta_S` medidos.

    Devuelve `(vertices, aristas, componentes, betti_1, es_bosque,
    anulamiento_orden_superior_esperado)`. Las aristas salen normalizadas y
    sin repeticion; una arista fuera de rango se rechaza como contrato roto.
    """

    if k < 1:
        raise ContratoViolado("el nervio no tiene modulos", valor=k)
    adyacencia = [set() for _ in range(k)]
    unicas: set = set()
    for arista in aristas:
        if not isinstance(arista, (tuple, list)) or len(arista) != 2:
            raise ContratoViolado(
                "la arista del nervio no es un par", valor=arista
            )
        primero, segundo = int(arista[0]), int(arista[1])
        if (
            primero == segundo
            or not (0 <= primero < k)
            or not (0 <= segundo < k)
        ):
            raise ContratoViolado(
                "la arista del nervio sale del grafo", valor=arista
            )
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
    """Teorema de anulamiento del bosque sobre los dividendos de Mobius (19c).

    Un dividendo de orden `r` se apoya en el subconjunto de `r` modulos que
    indexa su mascara. El teorema afirma que, si el nervio de acoplamiento es
    un bosque, **ningun dividendo de orden >= 3 se apoya en un clique**: un
    bosque no tiene triangulos, de modo que todo subconjunto de tres o mas
    modulos contiene una arista ausente. La bandera publicada es `True` solo
    cuando el nervio es un bosque y, ademas, todo dividendo de orden >= 3 cuyo
    soporte si es un clique vale cero. Un nervio con ciclo no certifica el
    teorema aunque sus dividendos de clique se anulen: la hipotesis fallo.
    """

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


def _poli_limpiar(coeficientes: Sequence[int]) -> Tuple[int, ...]:
    """Coeficientes `[a_0, a_1, ...]` sin ceros a la izquierda (26b)."""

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
    if exponente < 0:
        raise ContratoViolado(
            "la potencia polinomica es negativa", valor=exponente
        )
    resultado: Tuple[int, ...] = (1,)
    base = _poli_limpiar(poli)
    for _ in range(exponente):
        resultado = _poli_mul(resultado, base)
    return resultado


def _poli_derivada(poli: Sequence[int]) -> Tuple[int, ...]:
    """Derivada formal de un polinomio entero (27b)."""

    return _poli_limpiar(
        tuple(indice * poli[indice] for indice in range(1, len(poli)))
    )


def _poli_division_con_resto(
    dividendo: Sequence[int], divisor: Sequence[int]
) -> Tuple[Tuple[int, ...], Tuple[int, ...]]:
    """Division exacta de polinomios enteros; el resto debe ser entero (26b)."""

    resto = [Fraction(valor) for valor in dividendo]
    base = [Fraction(valor) for valor in divisor]
    while resto and resto[-1] == 0:
        resto.pop()
    while base and base[-1] == 0:
        base.pop()
    if not base:
        raise ContratoViolado("la division polinomica usa un divisor nulo")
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
        raise ContratoViolado("la division polinomica no es entera")
    return (
        _poli_limpiar(tuple(int(valor) for valor in cociente)),
        _poli_limpiar(tuple(int(valor) for valor in resto)),
    )


def _poli_division_exacta(
    dividendo: Sequence[int], divisor: Sequence[int]
) -> Tuple[int, ...]:
    cociente, resto = _poli_division_con_resto(dividendo, divisor)
    if not _poli_es_cero(resto):
        raise ContratoViolado(
            "la division polinomica dejo resto", resto=resto
        )
    return cociente


def _determinante_polinomio(
    matriz: Sequence[Sequence[Sequence[int]]],
) -> Tuple[int, ...]:
    """Determinante sobre `Z[u]` por Bareiss sin divisiones racionales (26b)."""

    n = len(matriz)
    if n == 0:
        return (1,)
    if any(len(fila) != n for fila in matriz):
        raise ContratoViolado("la matriz polinomica no es cuadrada")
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
    """`I - uA + u^2(D - I)` evaluada en un entero `u` (26b)."""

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
    """`I - uA + u^2(D - I)` con entradas en `Z[u]` (26b)."""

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
    """Aristas de una componente remapeadas a `0..m-1` (26a/26b/26c)."""

    miembros = tuple(componente)
    posicion = {vertice: indice for indice, vertice in enumerate(miembros)}
    conjunto = set(miembros)
    return tuple(
        sorted(
            (
                posicion[primero],
                posicion[segundo],
            )
            for primero, segundo in aristas
            if primero in conjunto
            and segundo in conjunto
            and primero != segundo
        )
    )


def _zeta_espectral_laplaciano(
    laplaciano: Sequence[Sequence[int]],
    pseudoinversa: Sequence[Sequence[Fraction]],
    aristas: Sequence[Tuple[int, int]],
    componentes: Sequence[Sequence[int]],
    determinantes_gram: Sequence[int],
) -> ZetaEspectralLaplaciano:
    """Zeta espectral exacta del laplaciano nodal (26a).

    Publica `zeta(0) = |V| - c`, los momentos `tr(L)`, `tr(L^2)`, `tr(L^3)`,
    la parte polar `tr(L^+)`, el determinante regularizado `det*(L)` y el
    indice de Kirchhoff. Comprueba `tr(L) = 2|E|`,
    `tr(L^2) = sum_v deg(v)^2 + 2|E|`, `det*(L) = prod_r |C_r| tau(C_r)` y
    `Kf(C_r) = |C_r| tr(L_C^+)` sin `float`.
    """

    n = len(laplaciano)
    if any(len(fila) != n for fila in laplaciano):
        raise ContratoViolado("el laplaciano espectral no es cuadrado")
    if len(pseudoinversa) != n or any(
        len(fila) != n for fila in pseudoinversa
    ):
        raise ContratoViolado("la pseudoinversa espectral no es cuadrada")
    aristas_orden = tuple(sorted(set(aristas)))
    num_aristas = len(aristas_orden)
    grados = [int(laplaciano[i][i]) for i in range(n)]
    zeta_cero = n - len(componentes)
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
        locales = _aristas_locales_de_componente(
            aristas_orden, miembros
        )
        local = [
            [laplaciano[miembros[i]][miembros[j]] for j in range(m)]
            for i in range(m)
        ]
        caracteristico = _polinomio_caracteristico(local)
        # `det(xI - L) = x^m + c_1 x^{m-1} + ... + c_m`; el coeficiente de
        # `x` es `c_{m-1}` y vale `(-1)^{m-1} prod_{lambda>0} lambda`.
        if m >= 2:
            coeficiente = caracteristico[m - 1]
        else:
            coeficiente = 1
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
        raise ContratoViolado(
            "la zeta espectral del laplaciano no cierra",
            momento_uno=momento_uno_cierra,
            momento_dos=momento_dos_cierra,
            determinante=determinante_cierra,
            polar=polar_cierra,
        )
    return ZetaEspectralLaplaciano(
        componentes=tuple(len(componente) for componente in componentes),
        zeta_cero=zeta_cero,
        momentos=(momento_uno, momento_dos, momento_tres),
        traza_pseudoinversa=traza_pseudo,
        determinante_regularizado=determinante,
        producto_arboles=producto_arboles,
        indice_kirchhoff=indice,
        momento_uno_cierra=momento_uno_cierra,
        momento_dos_cierra=momento_dos_cierra,
        determinante_cierra=determinante_cierra,
        polar_cierra=polar_cierra,
    )


def _zeta_ihara_bass(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    componentes: Sequence[Sequence[int]],
) -> ZetaIharaBass:
    """Zeta de Ihara-Bass como polinomio entero (26b).

    Por componente `C` calcula `det(I - uA + u^2(D - I))` sobre `Z[u]` por
    Bareiss y multiplica por `(1 - u^2)^(|E_C| - |V_C|)` cuando la componente
    tiene ciclos. En un arbol comprueba `det(...) = 1 - u^2` y aporta el
    polinomio `1`. La identidad de Bass se contrasta en `2|E_C| + 1` puntos
    enteros con `_determinante_entero`, de modo que la igualdad polinomica
    queda certificada sin `float`.
    """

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
        matriz = _matriz_bass_polinomio(locales, m)
        determinante = _determinante_polinomio(matriz)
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
        raise ContratoViolado(
            "la zeta de Ihara-Bass no cierra",
            identidad=identidad,
            identidad_arboles=identidad_arboles,
            grado=grado_cierra,
            constante=constante_unidad,
            anulacion=anula_en_uno,
        )
    return ZetaIharaBass(
        coeficientes=polinomio,
        grado=grado,
        cota_grado=cota_grado,
        constante=constante,
        valor_en_uno=valor_en_uno,
        orden_en_uno=orden,
        coeficiente_orden=coeficiente_orden,
        identidad_bass=identidad,
        identidad_arboles=identidad_arboles,
        grado_cierra=grado_cierra,
        constante_unidad=constante_unidad,
        anula_en_uno=anula_en_uno,
    )


def _curvatura_ricci_forman(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> CurvaturaRicciForman:
    """Curvatura de Ricci-Forman por arista y escalar por vertice (26c).

    `Ric_F(uv) = 4 - deg(u) - deg(v) + 3 t(uv)` con `t(uv)` el numero de
    triangulos que contienen la arista. La curvatura escalar es la suma de
    las curvaturas de las aristas incidentes. El total cierra en
    `4|E| - sum_v deg(v)^2 + 9T`, con `T` el numero de triangulos.
    """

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
    curvaturas = tuple(
        4
        - grados[primero]
        - grados[segundo]
        + 3 * triangulos_por_arista[indice]
        for indice, (primero, segundo) in enumerate(aristas_orden)
    )
    escalares = []
    for vertice in range(num_vertices):
        escalares.append(
            sum(
                curvaturas[indice]
                for indice, (primero, segundo) in enumerate(aristas_orden)
                if primero == vertice or segundo == vertice
            )
        )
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
        raise ContratoViolado(
            "la curvatura de Ricci-Forman no cierra",
            aristas=aristas_cierran,
            escalares=escalares_cierran,
            total=total_cierra,
        )
    return CurvaturaRicciForman(
        aristas=aristas_orden,
        curvaturas=curvaturas,
        escalares=tuple(escalares),
        total=total,
        formula_total=formula,
        triangulos=triangulos,
        aristas_cierran=aristas_cierran,
        escalares_cierran=escalares_cierran,
        total_cierra=total_cierra,
    )


def _adyacencia_de_arcos(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Tuple[
    Tuple[Tuple[int, int], ...],
    Tuple[Tuple[int, ...], ...],
    Tuple[Tuple[int, int], ...],
    Tuple[int, ...],
]:
    """Arcos, matriz de Hashimoto, aristas ordenadas y grados (27a)."""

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
            raise ContratoViolado(
                "la arista de Hashimoto sale del grafo",
                valor=(primero, segundo),
            )
        grados[primero] += 1
        grados[segundo] += 1
    arcos: List[Tuple[int, int]] = []
    for primero, segundo in aristas_orden:
        arcos.append((primero, segundo))
        arcos.append((segundo, primero))
    filas: List[Tuple[int, ...]] = []
    for origen, destino in arcos:
        fila = []
        for paso_origen, paso_destino in arcos:
            fila.append(
                1
                if paso_origen == destino and paso_destino != origen
                else 0
            )
        filas.append(tuple(fila))
    return (
        tuple(arcos),
        tuple(filas),
        aristas_orden,
        tuple(grados),
    )


def _operador_hashimoto(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    coeficientes_bass: Sequence[int],
) -> OperadorHashimoto:
    """Operador de Hashimoto y `det(I - uB)` sobre `Z[u]` (27a).

    Construye la adyacencia de arcos no retrocedentes y calcula el
    determinante `det(I - uB)` por Bareiss entero. Lo contrasta, coeficiente a
    coeficiente, con la zeta de Ihara-Bass del anillo 26b y comprueba que el
    numero de unos de `B` vale `sum_e (deg(u) + deg(v) - 2)`. Sin aristas la
    matriz queda vacia y `det(I - uB) = 1`.
    """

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
    bass = _poli_limpiar(
        tuple(int(valor) for valor in coeficientes_bass)
    )
    coincide_con_bass = determinante == bass
    if not (matriz_cierra and coincide_con_bass):
        raise ContratoViolado(
            "el operador de Hashimoto no coincide con la zeta de Ihara-Bass",
            matriz_cierra=matriz_cierra,
            coincide_con_bass=coincide_con_bass,
        )
    return OperadorHashimoto(
        arcos=arcos,
        matriz=matriz,
        coeficientes=determinante,
        grado=grado,
        cota_grado=cota_grado,
        numero_arcos=n,
        suma_salidas=suma_salidas,
        coincide_con_bass=coincide_con_bass,
        matriz_cierra=matriz_cierra,
    )


def _formula_explicita_ihara(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    coeficientes_bass: Sequence[int],
) -> FormulaExplicitaIhara:
    """Formula explicita de Ihara: `N_k = tr(B^k)` y su identidad (27b).

    Publica los momentos `N_1, ..., N_6`, comprueba `N_1 = N_2 = 0` y
    `N_3 = 6T`, y certifica en enteros que

        Z^{-1}(u) * (sum_{k=1..6} N_k u^{k-1}) = -d/du Z^{-1}(u)  (mod u^6).
    """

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
    bass = _poli_limpiar(
        tuple(int(valor) for valor in coeficientes_bass)
    )
    producto = _poli_mul(bass, serie)
    derivada = _poli_derivada(bass)
    diferencia = _poli_suma(producto, derivada)
    identidad_cierra = all(
        (diferencia[indice] if indice < len(diferencia) else 0) == 0
        for indice in range(6)
    )
    if not (primeros_cierran and identidad_cierra):
        raise ContratoViolado(
            "la formula explicita de Ihara no cierra",
            primeros=primeros_cierran,
            identidad=identidad_cierra,
        )
    return FormulaExplicitaIhara(
        momentos=tuple(momentos),
        orden_truncado=6,
        identidad_cierra=identidad_cierra,
        primeros_cierran=primeros_cierran,
    )


def _gauss_bonnet_2d(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> GaussBonnet2D:
    """Curvatura de Gauss-Bonnet 2D por vertice (27c).

    `kappa_v = 6 - 2 deg(v) + t(v)` con `t(v) = 1/2 sum_{e > v} t(e)`, y la
    identidad `sum_v kappa_v = 6 chi_2 + (2|E| - 3T)`. Certifica que `t(v)` es
    entero y, si `2|E| - 3T = 0` con cada arista en dos triangulos, marca el
    nervio como superficie triangular cerrada.
    """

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
    curvaturas = tuple(
        6 - 2 * grados[vertice] + suma_vertice[vertice] // 2
        for vertice in range(num_vertices)
    )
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
        and all(
            valor == 2 for valor in triangulos_por_arista
        )
    )
    es_superficie = (
        delta_2d == 0
        and aristas_en_dos_triangulos
        and len(aristas_orden) > 0
    )
    if not (curvaturas_cierran and total_cierra):
        raise ContratoViolado(
            "la curvatura de Gauss-Bonnet 2D no cierra",
            curvaturas=curvaturas_cierran,
            total=total_cierra,
        )
    return GaussBonnet2D(
        curvaturas=curvaturas,
        total=total,
        chi_2=chi_2,
        delta_2d=delta_2d,
        formula_total=formula_total,
        triangulos=triangulos,
        aristas_en_dos_triangulos=aristas_en_dos_triangulos,
        curvaturas_cierran=curvaturas_cierran,
        total_cierra=total_cierra,
        es_superficie_triangular_cerrada=es_superficie,
    )


def _mobius_entero(n: int) -> int:
    """Funcion de Mobius clasica sobre los enteros positivos (28a).

    Vale `0` si `n` tiene un factor cuadrado primo, `1` si tiene un numero par
    de primos distintos y `-1` si tiene un numero impar. Se usa en la
    inversion `pi_prim(k) = (1/k) sum_{d | k} mu(k/d) N_d`.
    """

    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ContratoViolado(
            "la funcion de Mobius exige un entero positivo", valor=n
        )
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
    """`det(I - uB)` sobre `Z[u]` para la adyacencia de arcos (28a/28b)."""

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


def _geodesicas_primas_ihara(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    coeficientes_bass: Sequence[int],
) -> GeodesicasPrimasIhara:
    """Geodesicas primas por inversion de Mobius y producto de Euler (28a).

    Calcula `N_k = tr(B^k)` para `k = 1..6`, invierte

        pi_prim(k) = (1/k) sum_{d | k} mu(k/d) N_d

    exigiendo division exacta, comprueba que todos los primos son pares y
    certifica el producto de Euler truncado contra `det(I - uB)`:

        prod_{k >= 1} (1 - u^k)^{pi_prim(k)} = det(I - uB)  (mod u^7).
    """

    _, matriz, _aristas_orden, _grados = _adyacencia_de_arcos(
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
    primas_sin_orientar = tuple(valor // 2 for valor in primas)
    producto: Tuple[int, ...] = (1,)
    for k in range(1, 7):
        exponente = primas[k - 1]
        if exponente < 0:
            raise ContratoViolado(
                "una geodesica prima negativa no tiene producto de Euler",
                valor=exponente,
            )
        factor = tuple(
            1 if indice == 0 else (-1 if indice == k else 0)
            for indice in range(k + 1)
        )
        producto = _poli_mul(producto, _poli_potencia(factor, exponente))
    producto = _poli_limpiar(producto)
    producto_euler = tuple(
        (producto[indice] if indice < len(producto) else 0)
        for indice in range(7)
    )
    determinante = _poli_limpiar(
        tuple(int(valor) for valor in coeficientes_bass)
    )
    truncado = tuple(
        (determinante[indice] if indice < len(determinante) else 0)
        for indice in range(7)
    )
    euler_cierra = producto_euler == truncado
    if not (transformada_cierra and primas_pares and euler_cierra):
        raise ContratoViolado(
            "las geodesicas primas de Ihara no cierran",
            transformada=transformada_cierra,
            pares=primas_pares,
            euler=euler_cierra,
        )
    return GeodesicasPrimasIhara(
        momentos=tuple(momentos),
        primas=tuple(primas),
        primas_sin_orientar=primas_sin_orientar,
        producto_euler=producto_euler,
        determinante=determinante,
        orden=6,
        transformada_cierra=transformada_cierra,
        primas_pares=primas_pares,
        euler_cierra=euler_cierra,
    )


def _ecuacion_funcional_ihara(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> EcuacionFuncionalIhara:
    """Ecuacion funcional de Ihara y defecto de regularidad (28b).

    Publica `Q_0(u) = det(I - uA + u^2(D - I))`, certifica la identidad de
    Bass `(1 - u^2)^(|E| - |V|) Q_0 = det(I - uB)` y, si el grafo es regular
    de grado `q`, comprueba `c_{2n-k} = (q - 1)^{n-k} c_k` para `0 <= k <= n`.
    """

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
    coeficientes = tuple(
        (q0[indice] if indice < len(q0) else 0)
        for indice in range(2 * num_vertices + 1)
    )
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
        defecto_regularidad = (
            max(grados) - min(grados) if grados else 0
        )
    simetria_cierra = funcional_cierra and es_regular
    if not (bass_cierra and funcional_cierra):
        raise ContratoViolado(
            "la ecuacion funcional de Ihara no cierra",
            bass=bass_cierra,
            funcional=funcional_cierra,
        )
    return EcuacionFuncionalIhara(
        q0=q0,
        coeficientes=coeficientes,
        exponente=exponente,
        grado=len(q0) - 1 if q0 else 0,
        es_regular=es_regular,
        grado_regular=grado_regular,
        defecto_regularidad=defecto_regularidad,
        defecto_funcional=defecto_funcional,
        bass_cierra=bass_cierra,
        funcional_cierra=funcional_cierra,
        simetria_cierra=simetria_cierra,
    )


def _triangulos_del_grafo(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Tuple[Tuple[int, int, int], ...]:
    """Triangulos `i < j < k` del complejo de banderas (28c)."""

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
    """`D[v][e] = -1` en el origen y `+1` en el destino (28c)."""

    incidencia = [[0] * len(aristas) for _ in range(num_vertices)]
    for indice, (primero, segundo) in enumerate(aristas):
        incidencia[primero][indice] = -1
        incidencia[segundo][indice] = 1
    return incidencia


def _matriz_borde_2(
    aristas: Sequence[Tuple[int, int]],
    triangulos: Sequence[Tuple[int, int, int]],
) -> List[List[int]]:
    """`B_2` arista-triangulo del complejo de banderas (28c).

    Con `a < b < c` y las aristas ordenadas, `B_2[(a,b)] = +1`,
    `B_2[(a,c)] = -1` y `B_2[(b,c)] = +1`, de modo que `D B_2 = 0`.
    """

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
    """Traspuesta entera de una matriz rectangular (28c)."""

    if not matriz:
        return []
    return [list(fila) for fila in zip(*matriz)]


def _columnas_independientes_hodge(
    matriz: Sequence[Sequence[int]],
) -> Tuple[int, ...]:
    """Columnas de `matriz` que forman una base de su imagen (28c)."""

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
    """Proyeccion ortogonal exacta sobre la imagen de `matriz` (28c).

    Resuelve las ecuaciones normales `G a = B^T f` sobre columnas
    independientes `B` de `matriz`, con `G = B^T B`. Devuelve la proyeccion
    `B a` y los coeficientes `a`, todo en `Fraction`.
    """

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
        raise ContratoViolado(
            "la proyeccion de Hodge no tiene solucion exacta"
        )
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
    """Producto escalar exacto de dos vectores de `Fraction` (28c)."""

    return sum(
        (Fraction(a) * Fraction(b) for a, b in zip(izquierda, derecha)),
        Fraction(0),
    )


def _matriz_por_vector(
    matriz: Sequence[Sequence[int]], vector: Sequence[Fraction]
) -> List[Fraction]:
    """Producto exacto matriz-vector sobre `Fraction` (28c)."""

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


def _hodge_simplicial_2d(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> HodgeSimplicial2D:
    """Hodge simplicial 2D exacto del complejo de banderas (28c).

    Construye `D` y `B_2` (con `D B_2 = 0`), calcula los numeros de Betti por
    rango exacto, proyecta el flujo constante sobre `im(D^T)` y `im(B_2)` y
    descompone `f = gradiente + rizo + armonico` con ortogonalidad y Pitagoras
    exactos en `Fraction`.
    """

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
        valor == 0
        for valor in _matriz_por_vector(incidencia, armonico)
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
        raise ContratoViolado(
            "la descomposicion de Hodge simplicial no cierra",
            borde=borde_anula,
            euler=euler_poincare,
            gradiente=gradiente_exacto,
            rizo=rizo_exacto,
            armonico=armonico_en_nucleo,
            ortogonalidad=ortogonalidades_cierran,
            pitagoras=pitagoras_cierra,
        )
    return HodgeSimplicial2D(
        aristas=aristas_orden,
        triangulos=triangulos,
        incidencia=tuple(tuple(fila) for fila in incidencia),
        borde_2=tuple(tuple(fila) for fila in borde_2),
        laplaciano_1=tuple(tuple(fila) for fila in laplaciano_1),
        laplaciano_2=tuple(tuple(fila) for fila in laplaciano_2),
        betti=betti,
        chi=chi,
        gradiente=gradiente,
        rizo=rizo,
        armonico=armonico,
        energia_total=energia_total,
        energia_gradiente=energia_gradiente,
        energia_rizo=energia_rizo,
        energia_armonica=energia_armonica,
        borde_anula=borde_anula,
        euler_poincare=euler_poincare,
        gradiente_exacto=gradiente_exacto,
        rizo_exacto=rizo_exacto,
        armonico_en_nucleo=armonico_en_nucleo,
        ortogonalidades_cierran=ortogonalidades_cierran,
        pitagoras_cierra=pitagoras_cierra,
        descomposicion_cierra=descomposicion_cierra,
    )


def _flujo_maximo_entero(
    aristas: Sequence[Tuple[int, int]],
    num_vertices: int,
    origen: int,
    destino: int,
) -> Tuple[int, Tuple[int, ...]]:
    """Flujo maximo entero en un grafo no dirigido de capacidad unitaria (29b).

    Cada arista se modela con dos arcos antiparalelos de capacidad `1` que son
    inversos entre si, de modo que el flujo neto en cada arista queda en
    `[-1, 1]`. El valor maximo coincide con el corte minimo por
    max-flow/min-cut y con la conectividad por aristas entre `origen` y
    `destino`. El segundo valor es la orilla de `origen` del corte minimo
    alcanzable en el grafo residual, en orden creciente. El algoritmo es
    Edmonds-Karp sobre enteros: cero `float`, cero heuristicas.
    """

    if not (0 <= origen < num_vertices) or not (0 <= destino < num_vertices):
        raise ContratoViolado(
            "el par de flujo sale del grafo", valor=(origen, destino)
        )
    if origen == destino:
        return 0, (origen,)
    aristas_orden = tuple(sorted(set(aristas)))
    grafo: List[List[List[int]]] = [[] for _ in range(num_vertices)]
    for primero, segundo in aristas_orden:
        if primero == segundo:
            continue
        if not (0 <= primero < num_vertices) or not (0 <= segundo < num_vertices):
            raise ContratoViolado(
                "la arista del flujo sale del grafo", valor=(primero, segundo)
            )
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
                capacidad
                if aumento is None
                else min(aumento, capacidad)
            )
            vertice = anterior
        if aumento is None or aumento <= 0:
            raise ContratoViolado(
                "el flujo maximo no encontro aumento positivo",
                valor=(origen, destino),
            )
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


def _laplaciano_nodal(
    incidencia: Sequence[Sequence[int]], num_vertices: int
) -> List[List[int]]:
    """`L = D D^T` con forma `num_vertices x num_vertices` (29a).

    Se construye columna a columna del producto para que un grafo sin aristas
    publique la matriz cero cuadrada en vez de una matriz vacia.
    """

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


def _energia_dirichlet_tellegen(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> EnergiaDirichletTellegen:
    """Energia de Dirichlet-Thomson-Tellegen del flujo constante (29a).

    Recomputa `L = D D^T`, su pseudoinversa exacta `L^+`, el potencial
    `phi = L^+ (D f)` y el gradiente `g = D^T phi` con `f = (1, ..., 1)`. La
    energia util `|g|^2` coincide con la potencia `<phi, D f>` (Tellegen) y el
    residuo `f - g` se contrasta contra la descomposicion de Hodge del anillo
    28 (`rizo + armonico`). No fuerza `laplaciano_foster_global`.
    """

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
        (
            potencial[i] * divergencia[i]
            for i in range(num_vertices)
        ),
        Fraction(0),
    )
    hodge = _hodge_simplicial_2d(aristas_orden, num_vertices)
    rizo = tuple(hodge.rizo)
    armonico = tuple(hodge.armonico)
    gradiente_reconstruye = gradiente == tuple(hodge.gradiente)
    divergencia_nula = sum(divergencia, 0) == 0
    pitagoras_cierra = energia_total == energia_util + energia_parasita
    tellegen_cierra = energia_util == tellegen
    rizo_cierra = (
        all(
            parasita[i] == rizo[i] + armonico[i]
            for i in range(num_aristas)
        )
        and energia_parasita == hodge.energia_rizo + hodge.energia_armonica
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
        raise ContratoViolado(
            "la energia de Tellegen no cierra",
            gradiente=gradiente_reconstruye,
            divergencia=divergencia_nula,
            pitagoras=pitagoras_cierra,
            tellegen=tellegen_cierra,
            rizo=rizo_cierra,
        )
    return EnergiaDirichletTellegen(
        aristas=aristas_orden,
        divergencia=divergencia,
        potencial=potencial,
        gradiente=gradiente,
        parasita=parasita,
        energia_total=energia_total,
        energia_util=energia_util,
        energia_parasita=energia_parasita,
        energia_rizo=hodge.energia_rizo,
        energia_armonica=hodge.energia_armonica,
        tellegen=tellegen,
        gradiente_reconstruye=gradiente_reconstruye,
        divergencia_nula=divergencia_nula,
        pitagoras_cierra=pitagoras_cierra,
        tellegen_cierra=tellegen_cierra,
        rizo_cierra=rizo_cierra,
        descomposicion_cierra=descomposicion_cierra,
    )


def _capacidad_corte_energia(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> CapacidadCorteEnergia:
    """Flujo maximo, corte minimo y Foster exactos por par (29b).

    Sobre capacidades unitarias calcula `Phi(u, v)` por Edmonds-Karp entero y
    el corte minimo `S` que lo testifica. Con `L^+` mide la resistencia
    efectiva `R(u, v)` y exige `R Phi >= 1`, `Phi <= min(deg u, deg v)` y
    `|delta(S)| = Phi`. Restringe la comparacion a pares de la misma
    componente; la capacidad global es `0` si no hay pares.
    """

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
        tamanos[indice] == flujos[indice]
        for indice in range(len(pares))
    )
    global_cierra = corte_global == flujo_global
    capacidad_cierra = all(
        (foster_cierra, cota_grado_cierra, corte_cierra, global_cierra)
    )
    if not capacidad_cierra:
        raise ContratoViolado(
            "la capacidad de corte no cierra",
            foster=foster_cierra,
            grado=cota_grado_cierra,
            corte=corte_cierra,
            global_=global_cierra,
        )
    return CapacidadCorteEnergia(
        aristas=aristas_orden,
        grados=grados,
        pares=tuple(pares),
        flujos=tuple(flujos),
        resistencias=tuple(resistencias),
        productos=tuple(productos),
        lados=tuple(lados),
        tamanos=tuple(tamanos),
        flujo_global=flujo_global,
        par_critico=par_critico,
        corte_global=corte_global,
        foster_cierra=foster_cierra,
        cota_grado_cierra=cota_grado_cierra,
        corte_cierra=corte_cierra,
        global_cierra=global_cierra,
        capacidad_cierra=capacidad_cierra,
    )


def _autonomia_cheeger_modular(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> AutonomiaCheegerModular:
    """Autonomia modular y constante de Cheeger exacta (29c).

    Enumera los subconjuntos propios `S` con `vol(S) <= vol(G)/2` y volumen
    positivo, mide `h(S) = |delta(S)|/vol(S)` y elige el minimo por
    `(h(S), S)` lexicografico. Sobre el conjunto critico construye el vector
    `z = 1_S - (vol(S)/vol(G)) 1`, calcula el cociente de Rayleigh exacto y
    certifica `h^2/2 <= R(z) <= 2h`, la identidad `alpha = 1 - h = 2|E(S)|/vol(S)`
    y la forma cerrada de `R(z)`. Un grafo sin volumen publica `h = 0` y
    `alpha = 1`.
    """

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
            (
                Fraction(1) - fraccion
                if vertice in critico
                else -fraccion
            )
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
        raise ContratoViolado(
            "la autonomia de Cheeger no cierra",
            banda=rayleigh_en_banda,
            rayleigh=rayleigh_cierra,
            autonomia=autonomia_cierra,
        )
    return AutonomiaCheegerModular(
        grados=grados,
        volumen=volumen,
        conjuntos=conjuntos,
        cortes=cortes,
        ratios=ratios,
        h=h,
        autonomia=autonomia,
        conjunto_critico=conjunto_critico,
        volumen_critico=volumen_critico,
        corte_critico=corte_critico,
        internas_criticas=internas_criticas,
        vector_prueba=vector_prueba,
        rayleigh=rayleigh,
        cota_inferior=cota_inferior,
        cota_superior=cota_superior,
        rayleigh_en_banda=rayleigh_en_banda,
        rayleigh_cierra=rayleigh_cierra,
        autonomia_cierra=autonomia_cierra,
        cheeger_cierra=cheeger_cierra,
    )


def _sensibilidad_energetica_enlace(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> SensibilidadEnergeticaEnlace:
    """Sensibilidad de la energia util al borrado de una arista (30a).

    Con `b = D f` para `f = 1`, el potencial `phi = L^+ b` y el gradiente
    `g = D^T phi` dan la potencia `P_e = g_e^2` y la energia util
    `E = |g|^2 = sum_e P_e`. La identidad de rango uno de la resolvente
    (Sherman-Morrison) asegura que, conservando el mismo suministro `b`, la
    energia minima sobre `G \\ e` es

        E_{G\\e}(b) = E_G(b) + P_e / (1 - R_eff(e)),

    con `R_eff(e) = d_e^T L^+ d_e`. Solo vale si `R_eff(e) < 1`; en un puente
    `R_eff = 1` y el borrado desconecta el suministro. La arista critica
    maximiza `Delta E = P_e/(1-R_eff)` entre las no puente, con desempate
    lexicografico. En `K4` vale `Delta E(0,3) = 9/2`. La identidad se
    certifica recomputando `E_{G\\e}(b)` con el mismo `b`, no con un flujo
    constante nuevo: al borrar una arista el vector `b` del flujo constante
    cambiaria y la formula de Sherman-Morrison ya no aplicaria.
    """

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
        raise ContratoViolado(
            "la sensibilidad energetica no cierra",
            potencias=potencias_suman,
            n1=n1_cierra,
        )
    return SensibilidadEnergeticaEnlace(
        aristas=aristas_orden,
        potencias=potencias,
        resistencias=tuple(resistencias),
        energias=tuple(energias),
        es_puente=tuple(es_puente),
        suma_potencias=suma_potencias,
        energia_util=energia_util,
        arista_critica=arista_critica,
        potencia_critica=potencia_critica,
        energia_critica=energia_critica,
        potencias_suman=potencias_suman,
        n1_cierra=n1_cierra,
        sensibilidad_cierra=sensibilidad_cierra,
    )


def _centralidad_informacion_red(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> CentralidadInformacionRed:
    """Centralidad de informacion de Stephenson-Zelen exacta (30b).

    Por componente conexa de `m >= 2` vertices mide la resistencia total
    `R_tot(u) = sum_{v in C} R(u, v)` y el indice de Kirchhoff
    `Kf = sum_{u<v} R(u, v) = m Tr(L^+)`. La centralidad es

        I(u) = m / R_tot(u) = (L^+_uu + Kf / m^2)^{-1},

    con `sum_{u in C} R_tot(u) = 2 Kf` y `R_tot(u) = m L^+_uu + Kf / m`. Un
    vertice aislado publica centralidad `0`. El nodo central maximiza `I` con
    desempate por indice menor. En `K4` vale `8/3`, en `K3` `9/4`, en `C4`
    `8/5` y en `P4` `1` en los interiores y `2/3` en los extremos.
    """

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
        raise ContratoViolado(
            "la centralidad de informacion no cierra",
            kirchhoff=kirchhoff_cierra,
            identidad=identidad_cierra,
            centralidad=centralidad_cierra,
        )
    return CentralidadInformacionRed(
        componentes=componentes,
        resistencias_totales=tuple(resistencias_totales),
        centralidades=tuple(centralidades),
        kirchhoff=tuple(kirchhoff),
        nodo_central=nodo_central,
        centralidad_maxima=centralidad_maxima,
        suma_resistencias=sum(resistencias_totales, Fraction(0)),
        kirchhoff_total=sum(kirchhoff, Fraction(0)),
        kirchhoff_cierra=kirchhoff_cierra,
        identidad_cierra=identidad_cierra,
        centralidad_cierra=centralidad_cierra,
    )


def _particion_autonomia_dual(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> ParticionAutonomiaDual:
    """Particion de Cheeger por componente y Gauss-Kirchhoff (30c).

    Por componente conexa `C` con al menos dos vertices elige el subconjunto
    propio `S*` con `0 < vol_C(S*) <= vol_C(C)/2` que minimiza
    `|delta_C(S)| / vol_C(S)`, con desempate lexicografico, y publica el
    complemento `T = C \\ S*`. Con `f = 1` el flujo de Gauss de la frontera,

        Phi_Gauss(S*) = sum_{e in delta(S*)} s_e f_e = sum_{v in S*} b_v,

    coincide por el teorema de la divergencia con el suministro del conjunto.
    Como `vol(S*) <= vol(T)` comparten frontera y
    `alpha(T) - alpha(S) = |delta(S)|(vol(T)-vol(S))/(vol(S) vol(T))`, se
    certifica `alpha(S*) <= alpha(T)`, con igualdad solo si los volumenes
    coinciden. La direccion contraria falla: en `K3`, `alpha(S*) = 0 < 1/2 =
    alpha(T)`.
    """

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
        raise ContratoViolado(
            "la particion de autonomia dual no cierra",
            gauss=gauss_cierra,
            dual=dual_cierra,
        )
    return ParticionAutonomiaDual(
        componentes=tuple(componentes_elegidas),
        conjuntos=tuple(conjuntos),
        complementos=tuple(complementos),
        cortes=tuple(cortes),
        volumenes=tuple(volumenes),
        volumenes_complemento=tuple(volumenes_complemento),
        autonomias=tuple(autonomias),
        autonomias_complemento=tuple(autonomias_complemento),
        flujos_gauss=tuple(flujos_gauss),
        flujos_frontera=tuple(flujos_frontera),
        gauss_cierra=gauss_cierra,
        dual_cierra=dual_cierra,
        particion_cierra=particion_cierra,
    )


def _distribucion_contingencia_lodf(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> DistribucionContingenciaLodf:
    """`X = D L^+ D^T`, LODF y conservacion nodal exacta (31a).

    La diagonal de `X` es `R_eff(e)`; fuera de la diagonal,
    `LODF(e' <- e) = X_{e',e} / (1 - R_eff(e))` para una arista no puente.
    La conservacion usa el signo de salida `s_u(e') = +1` cuando `e'` sale
    de `u` y `-1` cuando entra, de modo que
    `sum_{e' en delta(u), e' != e} s_u(e') LODF(e' <- e) = s_u(e)` (`1` en el
    origen de `e`, `-1` en el destino y `0` fuera de `e`). La identidad
    de contingencia conserva la misma divergencia `b = D 1`:
    `g^{G \\ e} = g + LODF(· <- e) g_e`.
    """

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
    cuadrado_x: List[List[Fraction]] = [
        [
            sum(
                (
                    matriz_x[fila][paso] * matriz_x[paso][columna]
                    for paso in range(num_aristas)
                ),
                Fraction(0),
            )
            for columna in range(num_aristas)
        ]
        for fila in range(num_aristas)
    ]
    idempotencia_x_cierra = all(
        cuadrado_x[fila][columna] == matriz_x[fila][columna]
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
    reducidos: Dict[int, Tuple[Tuple[Tuple[int, int], ...], Tuple[Fraction, ...]]] = {}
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
            predicho = gradiente[fila] + lodf(fila, columna) * gradiente[columna]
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
        raise ContratoViolado(
            "la distribucion de contingencias no cierra",
            simetria=simetria_x_cierra,
            idempotencia=idempotencia_x_cierra,
            diagonal=diagonal_x_cierra,
            conservacion=conservacion_cierra,
            contingencia=contingencia_cierra,
        )
    return DistribucionContingenciaLodf(
        aristas=aristas_orden,
        resistencias=resistencias,
        es_puente=es_puente,
        matriz_x=tuple(tuple(fila) for fila in matriz_x),
        lodf=tuple(entradas),
        flujo_base=gradiente,
        simetria_x_cierra=simetria_x_cierra,
        idempotencia_x_cierra=idempotencia_x_cierra,
        diagonal_x_cierra=diagonal_x_cierra,
        conservacion_cierra=conservacion_cierra,
        contingencia_cierra=contingencia_cierra,
        arista_critica=arista_critica,
        contingencia_critica=contingencia_critica,
        contingencia_critica_cierra=contingencia_critica_cierra,
        lodf_cierra=lodf_cierra,
    )


def _metrica_biarmonica_red(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> MetricaBiarmonicaRed:
    """Metrica biarmonica `(L^+)^2` y la cota `d^2 >= R^2 / 2` (31b).

    Para cada par de una misma componente `d_biharm^2 = M2_uu + M2_vv -
    2 M2_uv`. La suma `B_biharm(C)` satisface `B = |C| Tr((L^+_C)^2)`. En
    `P4` la suma exacta es `13`, no `31/9`.
    """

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
        raise ContratoViolado(
            "la metrica biarmonica no cierra",
            cota=cota_cierra,
            identidad=identidad_cierra,
        )
    return MetricaBiarmonicaRed(
        componentes=componentes,
        pares=tuple(pares),
        distancias_cuadradas=tuple(distancias),
        resistencias=tuple(resistencias),
        cotas=tuple(cotas),
        trazas=tuple(trazas),
        sumas=tuple(sumas),
        suma_total=sum(distancias, Fraction(0)),
        cota_cierra=cota_cierra,
        identidad_cierra=identidad_cierra,
        metrica_cierra=metrica_cierra,
    )


def _amortiguamiento_capacitivo_red(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> AmortiguamientoCapacitivoRed:
    """Amortiguamiento `Lambda = Kf / B_biharm` por componente (31c).

    La desigualdad de Cauchy-Schwarz da `Kf^2 <= m (m - 1) B_biharm`; la
    igualdad marca la isotropia espectral. Un vertice aislado publica
    `Kf = B = Lambda = 0`.
    """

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
        amortiguamiento = (
            Fraction(0) if suma == 0 else indice / suma
        )
        izquierda = indice * indice
        derecha = tamano * (tamano - 1) * suma
        kirchhoff.append(indice)
        sumas.append(suma)
        amortiguamientos.append(amortiguamiento)
        cotas.append(izquierda <= derecha)
        isotropias.append(izquierda == derecha)
    cota_cierra = all(cotas)
    if not cota_cierra:
        raise ContratoViolado("el amortiguamiento capacitivo no cierra")
    return AmortiguamientoCapacitivoRed(
        componentes=componentes,
        kirchhoff=tuple(kirchhoff),
        sumas=tuple(sumas),
        amortiguamientos=tuple(amortiguamientos),
        cotas=tuple(cotas),
        isotropias=tuple(isotropias),
        cota_cierra=cota_cierra,
        amortiguamiento_cierra=cota_cierra,
    )


def _contingencia_doble_woodbury(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> ContingenciaDobleWoodbury:
    """Contingencias dobles `N-2` y criterio exacto de corte (32a).

    Reutiliza `X = D L^+ D^T` y el flujo base `g = D^T L^+ D 1`. Para cada par
    `{e1, e2}` publica `Delta_2 = det((I - X)[{e1,e2}])`. Si `Delta_2 = 0`
    el par contiene un corte y su borrado desconecta la componente; en caso
    contrario la identidad de Woodbury da el sobrecosto exacto y se contrasta
    contra la resolucion directa de `Gamma \\ {e1, e2}`. El par critico
    maximiza el sobrecosto entre los pares que sobreviven.
    """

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
    criterio_cierra = True
    sobrecosto_cierra = True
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
                criterio_cierra = False
                raise ContratoViolado(
                    "el criterio de corte doble no cierra",
                    par=(primera, segunda),
                    determinante=determinante,
                    desconecta=desconecta,
                )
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
                    sobrecosto_cierra = False
                    raise ContratoViolado(
                        "el sobrecosto doble de Woodbury no cierra",
                        par=(primera, segunda),
                        directo=directo,
                        predicho=predicho,
                    )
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
    return ContingenciaDobleWoodbury(
        aristas=aristas_orden,
        pares=tuple(pares),
        determinantes=tuple(determinantes),
        desconectan=tuple(desconectan),
        sobrecostos=tuple(sobrecostos),
        energia_base=energia_base,
        par_critico=par_critico,
        sobrecosto_critico=sobrecosto_critico,
        criterio_cierra=criterio_cierra,
        sobrecosto_cierra=sobrecosto_cierra,
        contingencia_doble_cierra=criterio_cierra and sobrecosto_cierra,
    )


def _curvatura_resistencia_devriendt(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> CurvaturaResistenciaDevriendt:
    """Curvatura nodal `kappa = R_C^{-1} 1` por componente (32b).

    `R_C` es la matriz simetrica de resistencias efectivas con diagonal nula.
    El teorema de Bapat-Klein-Randic garantiza que es invertible en una
    componente conexa de al menos dos vertices. Los nodos con `kappa > 0`
    quedan expuestos y los de `kappa = 0` planos.
    """

    _, _, aristas_orden, _grados = _adyacencia_de_arcos(
        aristas, num_vertices
    )
    incidencia = _matriz_incidencia_1(aristas_orden, num_vertices)
    componentes = _componentes_del_nervio(aristas_orden, num_vertices)
    laplaciano = _laplaciano_nodal(incidencia, num_vertices)
    pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
    curvaturas: List[Tuple[Fraction, ...]] = []
    curvaturas_totales: List[Fraction] = []
    expuestos: List[Tuple[int, ...]] = []
    planos: List[Tuple[int, ...]] = []
    identidades: List[bool] = []
    positividades: List[bool] = []
    for componente in componentes:
        indices = tuple(componente)
        if len(indices) < 2:
            curvaturas.append(())
            curvaturas_totales.append(Fraction(0))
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
            sum((inversa[fila][columna] for columna in range(len(indices))), Fraction(0))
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
        identidades.append(identidad)
        positividades.append(total > 0)
        if not identidad:
            raise ContratoViolado(
                "la curvatura de resistencia no cierra",
                componente=indices,
                kappa=kappa,
            )
        curvaturas.append(kappa)
        curvaturas_totales.append(total)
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
    curvatura_cierra = all(identidades) and all(
        positiva or len(componente) < 2
        for positiva, componente in zip(positividades, componentes)
    )
    if not curvatura_cierra:
        raise ContratoViolado("la curvatura de resistencia no cierra")
    return CurvaturaResistenciaDevriendt(
        componentes=componentes,
        curvaturas=tuple(curvaturas),
        curvaturas_totales=tuple(curvaturas_totales),
        nodos_expuestos=tuple(expuestos),
        nodos_planos=tuple(planos),
        identidades=tuple(identidades),
        positividades=tuple(positividades),
        identidad_cierra=all(identidades),
        curvatura_cierra=curvatura_cierra,
    )


def _momentos_espectrales_superiores(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> MomentosEspectralesSuperiores:
    """Trazas `T_1, T_2, T_3` de `L^+` y dispersion racional (32c).

    Por componente conexa publica `T_k = Tr((L^+_C)^k)`. La desigualdad de
    Schatten `T_2^2 <= T_1 T_3` da `rho_spec = T_1 T_3 / T_2^2 >= 1`, con
    igualdad si y solo si el espectro positivo es uniforme. Un vertice
    aislado publica las tres trazas en cero y `rho = 0`.
    """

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
        cota = izquierda <= derecha
        if not cota:
            raise ContratoViolado(
                "la desigualdad de momentos espectrales no cierra",
                componente=componente,
                t1=t1,
                t2=t2,
                t3=t3,
            )
        dispersion = Fraction(0) if t2 == 0 else derecha / izquierda
        trazas_1.append(t1)
        trazas_2.append(t2)
        trazas_3.append(t3)
        dispersiones.append(dispersion)
        cotas.append(cota)
        isotropias.append(izquierda == derecha)
    momentos_cierra = all(cotas)
    return MomentosEspectralesSuperiores(
        componentes=componentes,
        trazas_1=tuple(trazas_1),
        trazas_2=tuple(trazas_2),
        trazas_3=tuple(trazas_3),
        dispersiones=tuple(dispersiones),
        cotas=tuple(cotas),
        isotropias=tuple(isotropias),
        cota_cierra=momentos_cierra,
        momentos_cierra=momentos_cierra,
    )


def _pseudo_de_la_red(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Tuple[
    Tuple[Tuple[int, int], ...],
    Tuple[Tuple[int, ...], ...],
    Tuple[int, ...],
    List[List[Fraction]],
]:
    """Aristas ordenadas, componentes, grados y `L^+` (33)."""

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
    """`R_eff(u, v) = L^+_{uu} + L^+_{vv} - 2 L^+_{uv}` (33a)."""

    return (
        pseudo[primero][primero]
        + pseudo[segundo][segundo]
        - 2 * pseudo[primero][segundo]
    )


def _cuadrado_de_la_pseudo(
    pseudo: Sequence[Sequence[Fraction]],
) -> List[List[Fraction]]:
    """`(L^+)^2`, la metrica biarmonica de la red (33c)."""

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
    """`d_biharm^2(u, v) = M2_{uu} + M2_{vv} - 2 M2_{uv}` (33c)."""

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
    """Tiempo medio de impacto `H(u, v)` dentro de una componente (33b)."""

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
    """Constante de Kemeny de una componente y su independencia del origen."""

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
    """Indice de Kirchhoff `K_f = m Tr(L^+_C)` de una componente (33b)."""

    return len(componente) * sum(
        (pseudo[vertice][vertice] for vertice in componente), Fraction(0)
    )


def _kirchhoff_total_de_aristas(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> Fraction:
    """Indice de Kirchhoff de toda la red, sumado por componente (33c)."""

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
    """Constante de Kemeny de la componente que contiene a `vertice` (33c)."""

    _, componentes, grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    for componente in componentes:
        if vertice in componente:
            return _kemeny_de_componente(pseudo, grados, componente)[0]
    return Fraction(0)


def _metrica_resistencia_foster(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> MetricaResistenciaFoster:
    """Identidad de Foster y defecto nodal de corte (33a).

    Publica `X_{e,e} = R_eff(e)`, la suma `Tr(X) = sum_e R_eff(e) = n - c`
    (por componente `m - 1`) y, para cada vertice `v` y par `u, w` de su
    componente, el defecto `delta_R = R_eff(u,v) + R_eff(v,w) - R_eff(u,w)`,
    que se anula exactamente cuando `v` separa `u` de `w`.
    """

    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    numero_aristas = len(aristas_orden)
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
    objetivos = tuple(Fraction(len(componente) - 1) for componente in componentes)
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
        raise ContratoViolado(
            "la metrica de resistencia de Foster no cierra",
            traza=traza_x,
            objetivo=traza_objetivo,
            foster=tuple(foster),
            separa=separa_cierra,
        )
    return MetricaResistenciaFoster(
        componentes=componentes,
        aristas=aristas_orden,
        resistencias=resistencias,
        foster_componentes=tuple(foster),
        foster_objetivos=objetivos,
        traza_x=traza_x,
        traza_objetivo=traza_objetivo,
        separaciones=tuple(separaciones),
        defectos_corte=tuple(defectos),
        separaciones_estrictas=tuple(estrictas),
        separa_cierra=separa_cierra,
        foster_cierra=foster_cierra,
        metrica_cierra=metrica_cierra,
    )


def _tiempos_impacto_kemeny(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> TiemposImpactoKemeny:
    """Tiempos de impacto, conmutacion y constante de Kemeny (33b).

    Publica `H(u, v)` por par, la recurrencia `(P H)_{uv} = H_{uv} - 1`, la
    identidad de conmutacion `H(u,v) + H(v,u) = 2W R_eff(u,v)` y la constante
    de Kemeny `K = sum_v (deg_v / 2W) H(u,v)`, independiente de `u`.
    """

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
                if derecha < 0:
                    tiempos_cierran = False
                if izquierda < 0:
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
        raise ContratoViolado(
            "los tiempos de impacto no cierran",
            recurrencia=recurrencia_cierra,
            conmutacion=conmutacion_cierra,
            kemeny=kemeny_cierra,
            tiempos=tiempos_cierran,
        )
    return TiemposImpactoKemeny(
        componentes=componentes,
        pares=tuple(pares),
        tiempos_directos=tuple(directos),
        tiempos_inversos=tuple(inversos),
        conmutaciones=tuple(conmutaciones),
        resistencias=tuple(resistencias),
        kirchhoff_componentes=tuple(kirchhoff),
        kirchhoff=total,
        kemeny_componentes=tuple(kemeny),
        recurrencia_cierra=recurrencia_cierra,
        conmutacion_cierra=conmutacion_cierra,
        kemeny_cierra=kemeny_cierra,
        tiempos_cierran=tiempos_cierran,
    )


def _sensibilidad_kirchhoff_braess(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> SensibilidadKirchhoffBraess:
    """Sensibilidad cerrada de Kirchhoff y detector de Braess (33c).

    Para cada arista no puente `e` publica
    `Delta K_f(-e) = m d_biharm^2(e) / (1 - R_eff(e)) > 0`, contrastado con
    la resolucion directa de `G \\ e`; para cada arista candidata `f` dentro
    de una componente publica
    `Delta K_f(+f) = -m d_biharm^2(f) / (1 + R_eff(f)) < 0`, contrastado con
    `G + f`, y senala los atajos que ademas aumentan la constante de Kemeny.
    """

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
        directo = (
            _kirchhoff_total_de_aristas(resto, num_vertices) - base
        )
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
                        aristas_orden + ((primero, segundo),), num_vertices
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
    for (primero, segundo) in anadidos:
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
        raise ContratoViolado(
            "la sensibilidad de Kirchhoff no cierra",
            retiro=retiro_cierra,
            anadido=anadido_cierra,
            braess=braess_cierra,
        )
    return SensibilidadKirchhoffBraess(
        retiros=tuple(retiros),
        retiro_sensibilidades=tuple(sensibilidad_retiro),
        retiro_directos=tuple(directo_retiro),
        anadidos=tuple(anadidos),
        anadido_sensibilidades=tuple(sensibilidad_anadido),
        anadido_directos=tuple(directo_anadido),
        braess=tuple(braess),
        testigo=testigo,
        kf_antes=kf_antes,
        kf_despues=kf_despues,
        kemeny_antes=kemeny_antes,
        kemeny_despues=kemeny_despues,
        delta_kf=delta_kf,
        delta_kemeny=delta_kemeny,
        retiro_cierra=retiro_cierra,
        anadido_cierra=anadido_cierra,
        braess_cierra=braess_cierra,
        sensibilidad_cierra=sensibilidad_cierra,
    )


def _corriente_unitaria(
    pseudo: Sequence[Sequence[Fraction]],
    primero: int,
    segundo: int,
    origen: int,
    destino: int,
) -> Fraction:
    """Corriente en la arista `(primero, segundo)` al inyectar en `origen` (34a)."""

    return (
        pseudo[primero][origen]
        - pseudo[primero][destino]
        - pseudo[segundo][origen]
        + pseudo[segundo][destino]
    )


def _atribucion_energia_kirchhoff(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> AtribucionEnergiaKirchhoff:
    """Atribucion de energia por arista y particion `eta_e` (34a).

    Publica `E_e = sum_{s<t} (i_e^{s,t})^2 = n_C d_biharm^2(e)`, la suma
    `sum_e E_e = K_f(C) = n_C T_1(C)` y la particion `eta_e = E_e / K_f(C)`,
    que vale `1` sobre cada componente.
    """

    aristas_orden, componentes, _grados, pseudo = _pseudo_de_la_red(
        aristas, num_vertices
    )
    cuadrado = _cuadrado_de_la_pseudo(pseudo)
    componente_de: Dict[int, int] = {}
    for indice, componente in enumerate(componentes):
        for vertice in componente:
            componente_de[vertice] = indice
    trazas = tuple(
        sum((pseudo[vertice][vertice] for vertice in componente), Fraction(0))
        for componente in componentes
    )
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
        for inicio, final in itertools.combinations(componente, 2):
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
        objetivo = sum(
            1
            for posicion, (primero, _segundo) in enumerate(aristas_orden)
            if componente_de[primero] == indice
        )
        if objetivo and sumas[indice] != 1:
            energia_cierra = False
        if not objetivo and sumas[indice] != 0:
            energia_cierra = False
    atribucion_cierra = corriente_cierra and energia_cierra
    if not atribucion_cierra:
        raise ContratoViolado(
            "la atribucion de energia de Kirchhoff no cierra",
            corriente=corriente_cierra,
            energia=energia_cierra,
        )
    return AtribucionEnergiaKirchhoff(
        componentes=componentes,
        aristas=aristas_orden,
        energias=tuple(energias),
        corrientes=tuple(corrientes),
        atribuciones=tuple(atribuciones),
        sumas=tuple(sumas),
        kirchhoff=tuple(kirchhoff),
        objetivos=tuple(objetivos),
        trazas=trazas,
        corriente_cierra=corriente_cierra,
        energia_cierra=energia_cierra,
        atribucion_cierra=atribucion_cierra,
    )


def _kkt_de_terminales(
    pseudo: Sequence[Sequence[Fraction]],
    primera: Sequence[int],
    segunda: Sequence[int],
) -> Tuple[Fraction, Tuple[int, ...], Tuple[Fraction, ...]]:
    """Resuelve el KKT multi-terminal `[-1/2 R_S; -1_A; -1_B]` (34b).

    Devuelve `(R_eff(A, B), S, q)` con `S = A union B` en orden canonico. El
    sistema es cuadrado y no singular para terminales disjuntos no vacios.
    """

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
        raise ContratoViolado(
            "el sistema KKT multi-terminal es singular",
            primero=tuple(primera),
            segundo=tuple(segunda),
        )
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
        raise ContratoViolado(
            "la solucion KKT multi-terminal no satisface las cargas",
            izquierda=izquierda_carga,
            derecha=derecha_carga,
        )
    return solucion[tamano] - solucion[tamano + 1], conjunto, tuple(cargas)


def _impedancia_multiterminal(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> ImpedanciaMultiterminal:
    """Impedancia multi-terminal y monotonia de Rayleigh (34b)."""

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
            for primera in itertools.combinations(elementos, tamano):
                grupo = set(primera)
                resto = [
                    vertice for vertice in elementos if vertice not in grupo
                ]
                for segundo_tamano in range(1, len(resto) + 1):
                    for segunda in itertools.combinations(
                        resto, segundo_tamano
                    ):
                        if min(primera) > min(segunda):
                            continue
                        valor, _conjunto, _cargas = _kkt_de_terminales(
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
        raise ContratoViolado(
            "la impedancia multi-terminal no cierra",
            singleton=singleton_cierra,
            conductancia=conductancia_cierra,
            rayleigh=rayleigh_cierra,
            impedancia=impedancia_cierra,
        )
    return ImpedanciaMultiterminal(
        componentes=componentes,
        terminales=tuple(terminales),
        resistencias=tuple(resistencias),
        conductancias=tuple(conductancias),
        pares=tuple(pares),
        directos=tuple(directos),
        comparaciones=comparaciones,
        singleton_cierra=singleton_cierra,
        conductancia_cierra=conductancia_cierra,
        rayleigh_cierra=rayleigh_cierra,
        impedancia_cierra=impedancia_cierra,
    )


def _cheeger_resistivo_corte(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> CheegerResistivoCorte:
    """Constante de Cheeger y sandwich resistivo de corte (34c)."""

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
            for primera in itertools.combinations(elementos, tamano):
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
                valor, conjunto, cargas = _kkt_de_terminales(
                    pseudo, primera, resto
                )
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
                posicion = {
                    vertice: indice_conjunto
                    for indice_conjunto, vertice in enumerate(conjunto)
                }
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
        raise ContratoViolado(
            "el corte resistivo de Cheeger no cierra",
            cheeger=cheeger_cierra,
            sandwich=sandwich_cierra,
            equipotencia=equipotencia_cierra,
        )
    return CheegerResistivoCorte(
        componentes=componentes,
        valores=tuple(valores),
        conjuntos=tuple(conjuntos),
        componentes_de_corte=tuple(componentes_de_corte),
        fronteras=tuple(fronteras),
        resistencias=tuple(resistencias),
        inferiores=tuple(inferiores),
        superiores=tuple(superiores),
        sandwich=tuple(sandwich),
        equipotenciales=tuple(equipotenciales),
        cheeger_cierra=cheeger_cierra,
        sandwich_cierra=sandwich_cierra,
        equipotencia_cierra=equipotencia_cierra,
    )


def _cheeger_exhaustivo(
    aristas: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> Tuple[Fraction, int]:
    """`h = min_{1 <= |S| <= |C|/2} |dS|/|S|` por fuerza bruta (35c).

    Enumera todos los subconjuntos de la componente en orden Gray y mantiene
    la frontera `|dS|` de forma incremental. La comparacion de cocientes usa
    productos enteros para no construir una `Fraction` por subconjunto. El
    segundo valor es la mascara local del testigo minimizador.
    """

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


def _reducido_del_laplaciano(
    laplaciano: Sequence[Sequence[int]],
) -> Tuple[int, ...]:
    """`P~_L(t) = det(t I - L)/t` en `Z[t]`, coeficientes ascendentes (35c).

    El laplaciano de una componente conexa tiene exactamente un autovalor
    nulo, de modo que `det(t I - L)` es divisible por `t`. El cociente es
    monico de grado `n - 1` y conserva los autovalores no nulos, en
    particular `lambda_2`.
    """

    descendente = _polinomio_caracteristico(laplaciano)
    if descendente[-1] != 0:
        raise ContratoViolado(
            "el laplaciano de la componente no es singular",
            constante=descendente[-1],
        )
    return tuple(int(valor) for valor in reversed(descendente[:-1]))


def _participacion_biarmonica(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> ParticipacionBiarmonica:
    """Participacion biarmonica y contraste con Foster (35a)."""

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
            resistencia = _resistencia_efectiva(
                pseudo, primero, segundo
            )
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
        raise ContratoViolado(
            "la participacion biarmonica no cierra",
            participacion=participacion_cierra,
            foster=foster_cierra,
            variacion=variacion_cierra,
        )
    return ParticipacionBiarmonica(
        componentes=componentes,
        aristas=tuple(aristas_publicadas),
        participaciones=tuple(participaciones),
        foster=tuple(foster),
        sumas=tuple(sumas),
        sumas_foster=tuple(sumas_foster),
        numeros_efectivos=tuple(numeros),
        concentraciones=tuple(concentraciones),
        variaciones=tuple(variaciones),
        chi_cuadrados=tuple(chi_cuadrados),
        participacion_cierra=participacion_cierra,
        foster_cierra=foster_cierra,
        variacion_cierra=variacion_cierra,
    )


def _divergencia_foster_kirchhoff(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> DivergenciaFosterKirchhoff:
    """Divergencia de Foster y criterio de isotropia (35b)."""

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
            resistencia = _resistencia_efectiva(
                pseudo, primero, segundo
            )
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
        raise ContratoViolado(
            "la divergencia de Foster no cierra",
            foster=foster_cierra,
            divergencia=divergencia_cierra,
            isotropia=isotropia_cierra,
        )
    return DivergenciaFosterKirchhoff(
        componentes=componentes,
        aristas=tuple(aristas_publicadas),
        foster=tuple(foster),
        uniformes=tuple(uniformes),
        sumas=tuple(sumas),
        variaciones=tuple(variaciones),
        chi_cuadrados=tuple(chi_cuadrados),
        desviaciones=tuple(desviaciones),
        isotropias=tuple(isotropias),
        foster_cierra=foster_cierra,
        divergencia_cierra=divergencia_cierra,
        isotropia_cierra=isotropia_cierra,
    )


def _dualidad_platonicas(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> DualidadPlatonicas:
    """Firma de dualidad planar y sandwich de Cheeger-Buser (35c)."""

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
        reducido = _reducido_del_laplaciano(laplaciano)
        if not reducido or reducido[-1] != 1 or reducido[0] == 0:
            reducido_cierra = False
        grado_maximo = max(grados, default=0)
        cheeger, mascara = _cheeger_exhaustivo(locales, componente)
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
        raise ContratoViolado(
            "el sandwich de Cheeger-Buser no cierra",
            euler=euler_cierra,
            reducido=reducido_cierra,
            psd=psd_cierra,
            sandwich=sandwich_cierra,
        )
    return DualidadPlatonicas(
        componentes=componentes,
        vertices=tuple(vertices),
        aristas=tuple(cardinalidades),
        betti=tuple(bettis),
        caras=tuple(caras),
        vertices_duales=tuple(vertices_duales),
        betti_dual=tuple(bettis_duales),
        reducidos=tuple(reducidos),
        grados_maximos=tuple(grados_maximos),
        cheegers=tuple(cheegers),
        inferiores=tuple(inferiores),
        superiores=tuple(superiores),
        testigos=tuple(testigos),
        psd=tuple(psd),
        sandwich=tuple(sandwich),
        euler_cierra=euler_cierra,
        reducido_cierra=reducido_cierra,
        psd_cierra=psd_cierra,
        sandwich_cierra=sandwich_cierra,
    )


def _laplaciano_de_componente(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> List[List[int]]:
    """Laplaciano combinatorio de una componente en coordenadas locales."""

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


def _arboles_de_componente(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> int:
    """`tau(C) = det(L_C^{(v)})` por Matrix-Tree; `1` en el vertice aislado."""

    tamano = len(componente)
    if tamano <= 1:
        return 1
    laplaciano = _laplaciano_de_componente(locales, componente)
    menor = [fila[:-1] for fila in laplaciano[:-1]]
    return _determinante_entero(menor)


def _arboles_generadores_kirchhoff(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> ArbolesGeneradoresKirchhoff:
    """Conteo exacto de arboles y descomposicion por arista (36a)."""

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
        total = _arboles_de_componente(locales, componente)
        if total <= 0:
            arboles_cierra = False
        suma = 0
        for primero, segundo in locales:
            restantes = [
                par
                for par in locales
                if par != (primero, segundo)
            ]
            sin_arista = _arboles_de_componente(restantes, componente)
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
        raise ContratoViolado(
            "el conteo de arboles no cierra",
            arboles=arboles_cierra,
            descomposicion=descomposicion_cierra,
            ley=ley_cierra,
            puente=puente_cierra,
        )
    return ArbolesGeneradoresKirchhoff(
        componentes=componentes,
        vertices=tuple(vertices),
        aristas=tuple(cardinalidades),
        totales=tuple(totales),
        aristas_ordenadas=tuple(aristas_publicadas),
        aristas_componente=tuple(aristas_componente),
        decomposiciones=tuple(decomposiciones),
        resistencias=tuple(resistencias),
        sumas=tuple(sumas),
        esperadas=tuple(esperadas),
        puentes=tuple(puentes),
        arboles_cierra=arboles_cierra,
        descomposicion_cierra=descomposicion_cierra,
        ley_cierra=ley_cierra,
        puente_cierra=puente_cierra,
    )


def _invariantes_vieta_espectrales(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> InvariantesVietaEspectrales:
    """Identidades de Vieta del polinomio reducido (36b)."""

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
        total = _arboles_de_componente(locales, componente)
        laplaciano = _laplaciano_de_componente(locales, componente)
        reducido = _reducido_del_laplaciano(laplaciano)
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
        raise ContratoViolado(
            "las identidades de Vieta no cierran",
            producto=producto_cierra,
            traza=traza_cierra,
            kemeny=kemeny_cierra,
            momento=momento_cierra,
        )
    return InvariantesVietaEspectrales(
        componentes=componentes,
        vertices=tuple(vertices),
        reducidos=tuple(reducidos),
        totales=tuple(totales),
        productos=tuple(productos),
        productos_esperados=tuple(productos_esperados),
        trazas_inversas=tuple(trazas),
        kemenys=tuple(kemenys),
        kemenys_directos=tuple(kemenys_directos),
        segundos_momentos=tuple(momentos),
        segundos_directos=tuple(momentos_directos),
        producto_cierra=producto_cierra,
        traza_cierra=traza_cierra,
        kemeny_cierra=kemeny_cierra,
        momento_cierra=momento_cierra,
    )


_CLASES_PLATONICAS = {
    (4, 6, 16): "tetraedro",
    (8, 12, 384): "cubo",
    (6, 12, 384): "octaedro",
    (12, 30, 5184000): "icosaedro",
    (20, 30, 5184000): "dodecaedro",
}

_DUAL_PLATONICO = {
    "tetraedro": "tetraedro",
    "cubo": "octaedro",
    "octaedro": "cubo",
    "icosaedro": "dodecaedro",
    "dodecaedro": "icosaedro",
}


def _dualidad_resistiva_planar(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> DualidadResistivaPlanar:
    """Dualidad resistiva de las platonicas y arboles duales (36c)."""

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
        total = _arboles_de_componente(locales, componente)
        clase = _CLASES_PLATONICAS.get((tamano, len(locales), total), "otro")
        locales_edges: List[Tuple[int, int]] = []
        locales_decomps: List[int] = []
        locales_resistencias: List[Fraction] = []
        for primero, segundo in locales:
            restantes = [
                par
                for par in locales
                if par != (primero, segundo)
            ]
            sin_arista = _arboles_de_componente(restantes, componente)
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
        dual = _DUAL_PLATONICO[clase]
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
            resistencias_izquierda = resistencias_por_componente[izquierda]
            if any(
                2 * valor != 1 for valor in resistencias_izquierda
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
        raise ContratoViolado(
            "la dualidad resistiva no cierra",
            uniformidad=uniformidad_cierra,
            descomposicion=descomposicion_cierra,
            tau=tau_dual_cierra,
            resistencia=resistencia_dual_cierra,
            arista=arista_dual_cierra,
        )
    return DualidadResistivaPlanar(
        componentes=componentes,
        clases=tuple(clases),
        vertices=tuple(vertices),
        aristas=tuple(cardinalidades),
        totales=tuple(totales),
        aristas_ordenadas=tuple(aristas_publicadas),
        aristas_componente=tuple(aristas_componente),
        resistencias=tuple(resistencias),
        decomposiciones=tuple(decomposiciones),
        uniformes=tuple(uniformes),
        pares=tuple(pares),
        uniformidad_cierra=uniformidad_cierra,
        descomposicion_cierra=descomposicion_cierra,
        tau_dual_cierra=tau_dual_cierra,
        resistencia_dual_cierra=resistencia_dual_cierra,
        arista_dual_cierra=arista_dual_cierra,
    )


def _producto_racional(
    izquierda: Sequence[Sequence[Fraction]],
    derecha: Sequence[Sequence[Fraction]],
) -> List[List[Fraction]]:
    """Producto exacto de matrices racionales rectangulares."""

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


def _ciclos_fundamentales_de_componente(
    locales: Sequence[Tuple[int, int]], componente: Sequence[int]
) -> Tuple[Tuple[Tuple[int, int], ...], ...]:
    """Ciclos fundamentales de una componente como `(posicion, signo)`.

    Un arbol de expansion por busqueda en anchura fija una base del espacio
    de ciclos. Cada arista que no pertenece al arbol produce el ciclo formado
    por ella y el camino del arbol que une sus extremos. El signo se elige
    para que la incidencia orientada anule el ciclo, `B gamma = 0`, que es la
    unica convencion bajo la cual la ortogonalidad de Kirchhoff es una
    identidad y no una coincidencia de signos.
    """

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
        raise ContratoViolado(
            "la componente no es conexa al construir sus ciclos",
            vistos=len(visto),
            vertices=tamano,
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


def _impedancia_transferencia_kirchhoff(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> ImpedanciaTransferenciaKirchhoff:
    """Matriz `Z_edge = B^T L^+ B` y contraccion-delecion (37a)."""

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
        total = _arboles_de_componente(locales, componente)
        posicion = {vertice: orden for orden, vertice in enumerate(componente)}
        incidencia = [[0] * cantidad for _ in range(tamano)]
        for paso, (primero, segundo) in enumerate(locales):
            incidencia[posicion[primero]][paso] = -1
            incidencia[posicion[segundo]][paso] = 1
        pseudo_local = [
            [pseudo[componente[i]][componente[j]] for j in range(tamano)]
            for i in range(tamano)
        ]
        intermedio = _producto_racional(pseudo_local, incidencia)
        transpuesta = [
            [incidencia[i][j] for i in range(tamano)]
            for j in range(cantidad)
        ]
        impedancia = _producto_racional(transpuesta, intermedio)
        for paso, (primero, segundo) in enumerate(locales):
            esperada = _resistencia_efectiva(pseudo, primero, segundo)
            if impedancia[paso][paso] != esperada:
                diagonal_cierra = False
            restantes = [
                locales[otro]
                for otro in range(cantidad)
                if otro != paso
            ]
            delecion = _arboles_de_componente(restantes, componente)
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
            contraccion = _arboles_de_componente(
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
        cuadrado = _producto_racional(impedancia, impedancia)
        if cuadrado != impedancia:
            idempotencia_cierra = False
        traza = sum(
            (impedancia[paso][paso] for paso in range(cantidad)),
            Fraction(0),
        )
        if traza != tamano - 1:
            traza_cierra = False
        ciclos = _ciclos_fundamentales_de_componente(locales, componente)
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
        raise ContratoViolado(
            "la impedancia de transferencia no cierra",
            contraccion=contraccion_cierra,
            diagonal=diagonal_cierra,
            idempotencia=idempotencia_cierra,
            traza=traza_cierra,
            ortogonalidad=ortogonalidad_cierra,
        )
    return ImpedanciaTransferenciaKirchhoff(
        componentes=componentes,
        vertices=tuple(vertices),
        aristas=tuple(cardinalidades),
        aristas_ordenadas=tuple(aristas_publicadas),
        aristas_componente=tuple(aristas_componente),
        totales=tuple(totales),
        deleciones=tuple(deleciones),
        contracciones=tuple(contracciones),
        impedancias=tuple(impedancias),
        trazas_corte=tuple(trazas_corte),
        ciclos_fundamentales=tuple(ciclos_publicados),
        ortogonalidades=tuple(ortogonalidades),
        residuos_ciclo=tuple(residuos_ciclo),
        contraccion_cierra=contraccion_cierra,
        diagonal_cierra=diagonal_cierra,
        idempotencia_cierra=idempotencia_cierra,
        traza_cierra=traza_cierra,
        ortogonalidad_cierra=ortogonalidad_cierra,
    )


def _potencias_directas_del_laplaciano(
    laplaciano: Sequence[Sequence[int]], grados: int
) -> Tuple[int, ...]:
    """`tr(L^k)` para `k = 1 ... grados` por multiplicacion entera."""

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


def _momentos_newton_girard(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> MomentosNewtonGirard:
    """Newton-Girard espectral y cota de isotropia exacta (37b)."""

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
        laplaciano = _laplaciano_de_componente(locales, componente)
        reducido = _reducido_del_laplaciano(laplaciano)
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
        directas_componente = _potencias_directas_del_laplaciano(
            laplaciano, 4
        )
        if calculadas != directas_componente:
            newton_cierra = False
        traza = sum(
            (pseudo[vertice][vertice] for vertice in componente), Fraction(0)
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
        directas.append(tuple(int(valor) for valor in directas_componente))
        trazas_inversas.append(traza)
        productos.append(producto)
        cotas.append(cota)
        isotropias.append(producto >= cota)
        igualdades.append(igualdad)
        completos.append(completo)
    if not (newton_cierra and isotropia_cierra and igualdad_cierra):
        raise ContratoViolado(
            "los momentos de Newton-Girard no cierran",
            newton=newton_cierra,
            isotropia=isotropia_cierra,
            igualdad=igualdad_cierra,
        )
    return MomentosNewtonGirard(
        componentes=componentes,
        vertices=tuple(vertices),
        reducidos=tuple(reducidos),
        potencias=tuple(potencias),
        potencias_directas=tuple(directas),
        trazas_inversas=tuple(trazas_inversas),
        productos_isotropia=tuple(productos),
        cotas=tuple(cotas),
        isotropias=tuple(isotropias),
        igualdades=tuple(igualdades),
        completos=tuple(completos),
        newton_cierra=newton_cierra,
        isotropia_cierra=isotropia_cierra,
        igualdad_cierra=igualdad_cierra,
    )


def _euler_resistivo_platonicos(
    aristas: Sequence[Tuple[int, int]], num_vertices: int
) -> EulerResistivoPlatonicos:
    """Euler resistivo y espectro de Kirchhoff de las platonicas (37c)."""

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
        total = _arboles_de_componente(locales, componente)
        clase = _CLASES_PLATONICAS.get((tamano, len(locales), total), "otro")
        locales_resistencias: List[Fraction] = []
        for primero, segundo in locales:
            valor = _resistencia_efectiva(pseudo, primero, segundo)
            locales_resistencias.append(valor)
            resistencias.append(valor)
        traza = sum(
            (pseudo[vertice][vertice] for vertice in componente), Fraction(0)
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
        dual = _DUAL_PLATONICO[clase]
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
        raise ContratoViolado(
            "el Euler resistivo no cierra",
            euler=euler_cierra,
            resistencia=resistencia_dual_cierra,
            platonicas=platonicas_cierra,
        )
    return EulerResistivoPlatonicos(
        componentes=componentes,
        clases=tuple(clases),
        pares=tuple(pares),
        vertices=tuple(vertices),
        aristas=tuple(cardinalidades),
        caras=tuple(caras),
        totales=tuple(totales),
        resistencias=tuple(resistencias),
        sumas_resistencia=tuple(sumas),
        lados=tuple(lados),
        euler=tuple(euler),
        trazas_inversas=tuple(trazas_inversas),
        kemenys=tuple(kemenys),
        euler_cierra=euler_cierra,
        resistencia_dual_cierra=resistencia_dual_cierra,
        platonicas_cierra=platonicas_cierra,
        kemeny_cierra=all(
            kemenys[indice] == vertices[indice] * trazas_inversas[indice]
            for indice in range(len(kemenys))
        ),
    )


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
) -> Optional[DescomposicionMobius]:
    """Descompone el defecto de una perturbacion multiple (anillo 18c).

    `modulos` son los pares `(vertice, direccion)` en orden canonico. Para
    cada mascara no vacia `S` se desplaza el termino independiente de cada
    vertice de `S` por su direccion y se mide `mu(S)` como el aumento exacto
    de la distancia L1 entera minima respecto del corte sin perturbar. La
    transformada de Mobius da los dividendos puros `Delta(S)`. El grafo de
    acoplamientos declarados fija la clase topologica y el soporte que un
    modelo arista-a-arista puede generar.

    Devuelve `None` si el corte no admite la cuenta (caja infinita o
    demasiado grande, o un subconjunto sin reparacion exacta): no se publica
    una descomposicion parcial.
    """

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
    gram_orientado = None
    hodge_ciclos = None
    cotas_espectrales = None
    hodge_helmholtz = None
    proyector_hodge_foster = None
    cotas_potencia_gram = None
    laplaciano_foster = None
    cirugia_kirchhoff = None
    dualidad_matrix_tree = None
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
    dualidad_platonicas = None
    arboles_generadores = None
    vieta = None
    dualidad_resistiva = None
    impedancia_transferencia = None
    momentos_newton = None
    euler_resistivo = None
    if con_gram and con_orientado:
        incidencia_orientada = _incidencia_orientada_de_ciclos(
            ciclos_fundamentales, aristas_nervio, betti_1
        )
        gram_orientado = _gram_orientado(
            incidencia_orientada,
            matriz_gram_ciclos,
            aristas_nervio,
            k,
            betti_1,
        )
        if gram_orientado is not None and con_hodge:
            adjunta = _adjunta_entera(gram_orientado.matriz_gram)
            hodge_ciclos = _hodge_de_ciclos(
                incidencia_orientada,
                gram_orientado.matriz_gram,
                adjunta,
                gram_orientado.bosques_generadores,
                len(aristas_nervio),
            )
            if con_cotas:
                cotas_espectrales = _cotas_espectrales_de_gram(
                    gram_orientado.matriz_gram,
                    adjunta,
                    gram_orientado.bosques_generadores,
                )
            if con_helmholtz and con_cotas:
                incidencia_nodos = _incidencia_nodo_arista(
                    aristas_nervio, k
                )
                hodge_helmholtz = _hodge_helmholtz(
                    incidencia_nodos,
                    incidencia_orientada,
                    gram_orientado.matriz_gram,
                    adjunta,
                    gram_orientado.bosques_generadores,
                    len(aristas_nervio),
                    k,
                )
                if con_proyector:
                    proyector_hodge_foster = _proyector_hodge_foster(
                        incidencia_orientada,
                        gram_orientado.matriz_gram,
                        adjunta,
                        gram_orientado.bosques_generadores,
                        len(aristas_nervio),
                        k,
                        componentes,
                    )
                    if (
                        con_potencias
                        and cotas_espectrales is not None
                    ):
                        cotas_potencia_gram = _cotas_potencia_gram(
                            incidencia_orientada,
                            gram_orientado.matriz_gram,
                            adjunta,
                            gram_orientado.bosques_generadores,
                            proyector_hodge_foster,
                            cotas_espectrales.lambda_min_cota,
                            cotas_espectrales.lambda_max_cota,
                        )
                if (
                    con_laplaciano
                    and con_potencias
                    and hodge_helmholtz is not None
                    and proyector_hodge_foster is not None
                ):
                    componentes_nervio = _componentes_del_nervio(
                        aristas_nervio, k
                    )
                    laplaciano_foster = _laplaciano_foster_global(
                        incidencia_nodos,
                        aristas_nervio,
                        k,
                        componentes_nervio,
                        hodge_helmholtz,
                        proyector_hodge_foster,
                    )
                    if con_cirugia:
                        cirugia_kirchhoff = _cirugia_kirchhoff(
                            aristas_nervio,
                            k,
                            componentes_nervio,
                            gram_orientado.bosques_generadores,
                            proyector_hodge_foster,
                        )
                        if con_dualidad:
                            dualidad_matrix_tree = _dualidad_matrix_tree(
                                incidencia_nodos,
                                incidencia_orientada,
                                aristas_nervio,
                                k,
                                componentes_nervio,
                            )
                            if (
                                con_zeta_espectral
                                and laplaciano_foster is not None
                            ):
                                zeta_espectral = _zeta_espectral_laplaciano(
                                    laplaciano_foster.laplaciano_nodos,
                                    laplaciano_foster.pseudoinversa_laplaciana,
                                    aristas_nervio,
                                    componentes_nervio,
                                    dualidad_matrix_tree.determinantes_gram,
                                )
                                if con_ihara:
                                    zeta_ihara = _zeta_ihara_bass(
                                        aristas_nervio,
                                        k,
                                        componentes_nervio,
                                    )
                                    if con_ricci:
                                        curvatura_ricci = (
                                            _curvatura_ricci_forman(
                                                aristas_nervio, k
                                            )
                                        )
                                        if con_hashimoto:
                                            operador_hashimoto = (
                                                _operador_hashimoto(
                                                    aristas_nervio,
                                                    k,
                                                    zeta_ihara.coeficientes,
                                                )
                                            )
                                            if con_formula:
                                                formula_explicita = (
                                                    _formula_explicita_ihara(
                                                        aristas_nervio,
                                                        k,
                                                        zeta_ihara.coeficientes,
                                                    )
                                                )
                                                if con_gauss:
                                                    gauss_bonnet = (
                                                        _gauss_bonnet_2d(
                                                            aristas_nervio, k
                                                        )
                                                    )
                                                    if con_geodesicas:
                                                        geodesicas_primas = (
                                                            _geodesicas_primas_ihara(
                                                                aristas_nervio,
                                                                k,
                                                                zeta_ihara.coeficientes,
                                                            )
                                                        )
                                                        if con_funcional:
                                                            ecuacion_funcional = (
                                                                _ecuacion_funcional_ihara(
                                                                    aristas_nervio,
                                                                    k,
                                                                )
                                                            )
                                                            if con_hodge_simplicial:
                                                                hodge_simplicial = (
                                                                    _hodge_simplicial_2d(
                                                                        aristas_nervio,
                                                                        k,
                                                                    )
                                                                )
                                                                if con_energia_tellegen:
                                                                    energia_tellegen = (
                                                                        _energia_dirichlet_tellegen(
                                                                            aristas_nervio,
                                                                            k,
                                                                        )
                                                                    )
                                                                    if con_capacidad_corte:
                                                                        capacidad_corte = (
                                                                            _capacidad_corte_energia(
                                                                                aristas_nervio,
                                                                                k,
                                                                            )
                                                                        )
                                                                        if con_autonomia_cheeger:
                                                                            autonomia_cheeger = (
                                                                                _autonomia_cheeger_modular(
                                                                                    aristas_nervio,
                                                                                    k,
                                                                                )
                                                                            )
                                                                            if con_sensibilidad_enlace:
                                                                                sensibilidad_enlace = (
                                                                                    _sensibilidad_energetica_enlace(
                                                                                        aristas_nervio,
                                                                                        k,
                                                                                    )
                                                                                )
                                                                                if con_centralidad_informacion:
                                                                                    centralidad_informacion = (
                                                                                        _centralidad_informacion_red(
                                                                                            aristas_nervio,
                                                                                            k,
                                                                                        )
                                                                                    )
                                                                                    if con_particion_autonoma:
                                                                                        particion_autonoma = (
                                                                                            _particion_autonomia_dual(
                                                                                                aristas_nervio,
                                                                                                k,
                                                                                            )
                                                                                        )
    if con_distribucion_lodf:
        distribucion_lodf = _distribucion_contingencia_lodf(
            aristas_nervio, k
        )
        if con_metrica_biarmonica:
            metrica_biarmonica = _metrica_biarmonica_red(
                aristas_nervio, k
            )
            if con_amortiguamiento:
                amortiguamiento = _amortiguamiento_capacitivo_red(
                    aristas_nervio, k
                )
                if con_contingencia_doble:
                    contingencia_doble = _contingencia_doble_woodbury(
                        aristas_nervio, k
                    )
                    if con_curvatura_resistencia:
                        curvatura_resistencia = (
                            _curvatura_resistencia_devriendt(
                                aristas_nervio, k
                            )
                        )
                        if con_momentos_espectrales:
                            momentos_espectrales = (
                                _momentos_espectrales_superiores(
                                    aristas_nervio, k
                                )
                            )
                            if con_metrica_resistencia:
                                metrica_resistencia = (
                                    _metrica_resistencia_foster(
                                        aristas_nervio, k
                                    )
                                )
                                if con_tiempos_impacto:
                                    tiempos_impacto = (
                                        _tiempos_impacto_kemeny(
                                            aristas_nervio, k
                                        )
                                    )
                                    if con_sensibilidad_braess:
                                        sensibilidad_braess = (
                                            _sensibilidad_kirchhoff_braess(
                                                aristas_nervio, k
                                            )
                                        )
                                        if con_atribucion_energia:
                                            atribucion_energia = (
                                                _atribucion_energia_kirchhoff(
                                                    aristas_nervio, k
                                                )
                                            )
                                            if con_impedancia_multiterminal:
                                                impedancia_multiterminal = (
                                                    _impedancia_multiterminal(
                                                        aristas_nervio, k
                                                    )
                                                )
                                                if con_cheeger_resistivo:
                                                    cheeger_resistivo = (
                                                        _cheeger_resistivo_corte(
                                                            aristas_nervio, k
                                                        )
                                                    )
                                                    if con_participacion_biarmonica:
                                                        participacion_biarmonica = (
                                                            _participacion_biarmonica(
                                                                aristas_nervio, k
                                                            )
                                                        )
                                                        if con_divergencia_foster:
                                                            divergencia_foster = (
                                                                _divergencia_foster_kirchhoff(
                                                                    aristas_nervio, k
                                                                )
                                                            )
                                                            if con_dualidad_platonicas:
                                                                dualidad_platonicas = (
                                                                    _dualidad_platonicas(
                                                                        aristas_nervio, k
                                                                    )
                                                                )
                                                                if con_arboles_generadores:
                                                                    arboles_generadores = (
                                                                        _arboles_generadores_kirchhoff(
                                                                            aristas_nervio, k
                                                                        )
                                                                    )
                                                                    if con_vieta:
                                                                        vieta = (
                                                                            _invariantes_vieta_espectrales(
                                                                                aristas_nervio, k
                                                                            )
                                                                        )
                                                                        if con_dualidad_resistiva:
                                                                            dualidad_resistiva = (
                                                                                _dualidad_resistiva_planar(
                                                                                    aristas_nervio, k
                                                                                )
                                                                            )
                                                                            if con_impedancia_transferencia:
                                                                                impedancia_transferencia = (
                                                                                    _impedancia_transferencia_kirchhoff(
                                                                                        aristas_nervio, k
                                                                                    )
                                                                                )
                                                                                if con_momentos_newton:
                                                                                    momentos_newton = (
                                                                                        _momentos_newton_girard(
                                                                                            aristas_nervio, k
                                                                                        )
                                                                                    )
                                                                                    if con_euler_resistivo:
                                                                                        euler_resistivo = (
                                                                                            _euler_resistivo_platonicos(
                                                                                                aristas_nervio, k
                                                                                            )
                                                                                        )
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
    return DescomposicionMobius(
        vertices=tuple(vertices),
        sku=sku,
        unidad=unidad,
        bordes=tuple(bordes),
        modulos=tuple(modulos),
        defectos_subconjuntos=tuple(sorted(defectos.items())),
        dividendos_mobius=tuple(sorted(dividendos.items())),
        clase_topologica=clase,
        soporte_en_cliques=tuple(soporte),
        acoplamientos=tuple(sorted(set(aristas))),
        componentes=componentes,
        betti_1=betti_1,
        es_bosque=es_bosque,
        anulamiento_orden_superior=anulamiento_orden_superior,
        bosque_generador=bosque_generador,
        ciclos_fundamentales=ciclos_fundamentales,
        soporte_en_ciclos=soporte_en_ciclos,
        matriz_gram_ciclos=matriz_gram_ciclos,
        rango_ciclos_f2=rango_ciclos_f2,
        ciclos_disjuntos_en_aristas=ciclos_disjuntos_en_aristas,
        solapamiento_maximo_aristas=solapamiento_maximo_aristas,
        espectro_gram=espectro_gram,
        gram_orientado=gram_orientado,
        hodge_ciclos=hodge_ciclos,
        cotas_espectrales_gram=cotas_espectrales,
        hodge_helmholtz=hodge_helmholtz,
        proyector_hodge_foster=proyector_hodge_foster,
        cotas_potencia_gram=cotas_potencia_gram,
        laplaciano_foster_global=laplaciano_foster,
        cirugia_kirchhoff=cirugia_kirchhoff,
        dualidad_matrix_tree=dualidad_matrix_tree,
        zeta_espectral_laplaciano=zeta_espectral,
        zeta_ihara_bass=zeta_ihara,
        curvatura_ricci_forman=curvatura_ricci,
        operador_hashimoto=operador_hashimoto,
        formula_explicita_ihara=formula_explicita,
        gauss_bonnet_2d=gauss_bonnet,
        geodesicas_primas_ihara=geodesicas_primas,
        ecuacion_funcional_ihara=ecuacion_funcional,
        hodge_simplicial_2d=hodge_simplicial,
        energia_dirichlet_tellegen=energia_tellegen,
        capacidad_corte_energia=capacidad_corte,
        autonomia_cheeger_modular=autonomia_cheeger,
        sensibilidad_energetica_enlace=sensibilidad_enlace,
        centralidad_informacion_red=centralidad_informacion,
        particion_autonomia_dual=particion_autonoma,
        distribucion_contingencia_lodf=distribucion_lodf,
        metrica_biarmonica_red=metrica_biarmonica,
        amortiguamiento_capacitivo_red=amortiguamiento,
        contingencia_doble_woodbury=contingencia_doble,
        curvatura_resistencia_devriendt=curvatura_resistencia,
        momentos_espectrales_superiores=momentos_espectrales,
        metrica_resistencia_foster=metrica_resistencia,
        tiempos_impacto_kemeny=tiempos_impacto,
        sensibilidad_kirchhoff_braess=sensibilidad_braess,
        atribucion_energia_kirchhoff=atribucion_energia,
        impedancia_multiterminal=impedancia_multiterminal,
        cheeger_resistivo_corte=cheeger_resistivo,
        participacion_biarmonica=participacion_biarmonica,
        divergencia_foster_kirchhoff=divergencia_foster,
        dualidad_platonicas=dualidad_platonicas,
        arboles_generadores_kirchhoff=arboles_generadores,
        invariantes_vieta_espectrales=vieta,
        dualidad_resistiva_planar=dualidad_resistiva,
        impedancia_transferencia_kirchhoff=impedancia_transferencia,
        momentos_newton_girard=momentos_newton,
        euler_resistivo_platonicos=euler_resistivo,
    )


def _defecto_de_frontera(
    izquierda: BrechaIntegralidad,
    derecha: BrechaIntegralidad,
    compuesta: BrechaIntegralidad,
) -> Tuple[Fraction, Fraction, Fraction]:
    """Defecto exacto de una frontera compuesta (anillo 15c).

    Con `deficit(G) = optimo_racional(G) - optimo_entero(G)` firmado, la
    identidad exacta es

        deficit(G1 + G2) = deficit(G1) + deficit(G2) + Delta_I

    con `Delta_I = L_Z - L_Q`, `L_Q = W_Q1 + W_Q2 - W_Qc` y
    `L_Z = W_Z1 + W_Z2 - W_Zc`. `Delta_I` mide el lazo que la composicion
    cierra o abre y **no** es superaditivo en general: basta que la frontera
    compartida elimine la relajacion que cada subnet usaba por separado.
    Devuelve `(Delta_I, L_Q, L_Z)`. Los tres cortes deben compartir el sentido:
    comparar un maximo con un minimo no es una identidad, es una confusion.
    """

    if izquierda.sentido != derecha.sentido or izquierda.sentido != compuesta.sentido:
        raise ContratoViolado(
            "el defecto de frontera mezcla sentidos de optimizacion",
            sentidos=(izquierda.sentido, derecha.sentido, compuesta.sentido),
        )
    lazo_racional = (
        izquierda.optimo_racional
        + derecha.optimo_racional
        - compuesta.optimo_racional
    )
    lazo_entero = Fraction(
        izquierda.optimo_entero
        + derecha.optimo_entero
        - compuesta.optimo_entero
    )
    return lazo_entero - lazo_racional, lazo_racional, lazo_entero


def _margen_entero_minimo(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
    coeficientes: Sequence[int],
    capacidad: int,
    limite_puntos: int = 200000,
) -> Optional[Tuple[int, Tuple[int, ...]]]:
    """Menor decremento entero de `capacidad` que vacia `P_Z` (anillo 14c).

    Con `P_Z` ya vacio devuelve `(0, testigo)`; si sobrevive, el decremento es
    `capacidad - min(c . x) + 1` sobre los puntos enteros que la cumplen y el
    testigo es el punto que alcanza el minimo. `None` si no hay caja finita.
    """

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
    estado, _valor, solucion = _lp_equilibrio(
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
    compartidas: Sequence[RestriccionCompartida],
    variables: Sequence[str],
    inferiores: Sequence[int],
    superiores: Sequence[Optional[int]],
) -> Optional[
    Tuple[
        Tuple[int, ...],
        str,
        int,
        Tuple[int, ...],
        int,
        int,
        int,
    ]
]:
    """Congruencia entera que usa una restriccion compartida para fijar una variable.

    Combina una fila de igualdad con una capacidad compartida para obtener
    `z . x >= 0` (o `<= 0`) con un unico coeficiente negativo (o positivo) y
    derecho cero: como `x >= 0`, esa variable queda en cero. Sustituida en las
    igualdades, si alguna fila residual tiene un gcd que no divide a su termino,
    el corte no tiene solucion entera. Devuelve
    `(combinacion, etiqueta, indice, coeficientes, termino, modulo, residuo)`.
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if filas == 0 or columnas == 0 or len(terminos) != filas:
        return None
    indice_de_borde = {borde: indice for indice, borde in enumerate(variables)}
    compartidas_alineadas: List[Tuple[Tuple[int, ...], int, str]] = []
    for restriccion in compartidas:
        if any(borde not in indice_de_borde for borde in restriccion.bordes):
            continue
        fila = [0] * columnas
        for borde, coeficiente in zip(restriccion.bordes, restriccion.coeficientes):
            fila[indice_de_borde[borde]] += int(coeficiente)
        compartidas_alineadas.append(
            (tuple(fila), int(restriccion.capacidad), restriccion.etiqueta)
        )
    if not compartidas_alineadas:
        return None

    def forzado(
        coeficientes: Sequence[int], derecho: int, signo: int
    ) -> Optional[int]:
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
    ) -> Optional[
        Tuple[Tuple[int, ...], str, int, Tuple[int, ...], int, int, int]
    ]:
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
                divisor = gcd(divisor, abs(valor))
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

    # Primero las combinaciones de una igualdad con una capacidad compartida;
    # son las que producen el certificado canonico `(1, -1)`.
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


def _farkas(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    cotas: Optional[Sequence[Optional[Fraction]]] = None,
    inferiores: Optional[Sequence[int]] = None,
) -> Optional[Tuple[Tuple[int, ...], Tuple[int, ...], Tuple[int, ...]]]:
    """Certificado entero de infactibilidad, escalado por el mcm.

    Busca `y` libre, `beta >= 0` (techos) y `alpha >= 0` (pisos) con
    `y^T M + beta^T - alpha^T >= 0` y `y^T b + beta^T u - alpha^T l = -1`;
    despues multiplica por el mcm de los denominadores. La comprobacion final
    es multiplicacion entera: el testigo no se publica si no cierra.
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
        if cota is None:  # pragma: no cover - por construccion
            return None
        normalizacion[base_beta + posicion] = int(cota)
    for columna, posicion in con_piso.items():
        normalizacion[base_alpha + posicion] = -int(inferiores[columna])
    matriz_lp.append(normalizacion)
    derechos.append(-1)
    estado, _valor, solucion = _lp_equilibrio(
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
    denominadores = [valor.denominator for valor in y + tuple(beta) + tuple(alpha) if valor]
    escala = _mcm(denominadores) if denominadores else 1
    y_entero = tuple(int(valor * escala) for valor in y)
    beta_entero = tuple(int(valor * escala) for valor in beta)
    alpha_entero = tuple(int(valor * escala) for valor in alpha)
    for columna in range(columnas):
        izquierda = (
            sum(
                y_entero[indice] * int(matriz[indice][columna])
                for indice in range(filas)
            )
            + beta_entero[columna]
            - alpha_entero[columna]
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
    if derecha >= 0:
        return None
    return y_entero, beta_entero, alpha_entero


def _exceso_de_capacidad(
    matriz: Sequence[Sequence[int]],
    terminos: Sequence[int],
    cotas: Sequence[Optional[Fraction]],
    inferiores: Optional[Sequence[int]] = None,
) -> Optional[Fraction]:
    """Ampliacion total minima de los techos que devuelve factibilidad.

    Añade una holgura `s_j` por variable acotada y minimiza `suma s_j` con
    `x_j - s_j <= cota_j`. Con pisos `x_j >= l_j` se resuelve en el espacio
    desplazado `x = l + z`, de modo que el techo efectivo es `u_j - l_j`.
    Devuelve `Fraction` exacta; el publicador la lleva al entero minimo que no
    redondea la fisica (techo entero, aumento entero).
    """

    filas = len(matriz)
    columnas = len(matriz[0]) if filas else 0
    if inferiores is None:
        inferiores = [0] * columnas
    if len(inferiores) != columnas:
        raise ContratoViolado("el exceso no tiene un piso por variable")
    acotadas = [indice for indice, cota in enumerate(cotas) if cota is not None]
    if not acotadas:
        return Fraction(0)
    total = columnas + 2 * len(acotadas)
    nuevas_filas: List[List[int]] = []
    derechos: List[int] = []
    desplazamiento: List[int] = [int(valor) for valor in inferiores]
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
        cota = cotas[columna]
        assert cota is not None
        derechos.append(int(cota) - desplazamiento[columna])
    objetivo = [0] * total
    for posicion in range(len(acotadas)):
        objetivo[columnas + posicion] = -1
    estado, valor, _solucion = _lp_equilibrio(nuevas_filas, derechos, objetivo)
    if estado != "optimo" or valor is None:
        return None
    return -valor


def _obstruccion_integridad_dict(
    obstruccion: ObstruccionDeIntegridad,
) -> Dict[str, object]:
    """Serializa una obstruccion de integridad sin romper el anillo 10b/10c.

    Las claves `motivo`, `objetivo` y `empaques` solo aparecen cuando la
    obstruccion es de tipo Frobenius; una obstruccion de residuo conserva
    exactamente el cuerpo que publicaba el anillo 10.
    """

    cuerpo: Dict[str, object] = {
        "vertices": list(obstruccion.vertices),
        "sku": obstruccion.sku,
        "unidad": obstruccion.unidad,
        "bordes": list(obstruccion.bordes),
        "granularidad": obstruccion.granularidad,
        "residuos": [[vertice, resto] for vertice, resto in obstruccion.residuos],
        "delta_agregado": obstruccion.delta_agregado,
    }
    if obstruccion.motivo:
        cuerpo["motivo"] = obstruccion.motivo
        # `objetivo` y `empaques` son parte del certificado de Frobenius y de
        # la mochila acotada; una congruencia acoplada o una restriccion
        # compartida no los usan y no deben publicarlos vacios.
        if obstruccion.empaques:
            cuerpo["objetivo"] = obstruccion.objetivo
            cuerpo["empaques"] = [
                [etiqueta, factor] for etiqueta, factor in obstruccion.empaques
            ]
    if obstruccion.cotas:
        cuerpo["cotas"] = [
            [etiqueta, piso, techo] for etiqueta, piso, techo in obstruccion.cotas
        ]
    if obstruccion.combinacion:
        cuerpo["combinacion"] = list(obstruccion.combinacion)
    if obstruccion.restriccion:
        cuerpo["restriccion"] = obstruccion.restriccion
    return cuerpo


def _testigo_farkas_dict(testigo: TestigoFarkas) -> Dict[str, object]:
    """Serializa un testigo entero; `beta` y `alpha` solo si hay cotas."""

    cuerpo: Dict[str, object] = {
        "vertices": list(testigo.vertices),
        "sku": testigo.sku,
        "unidad": testigo.unidad,
        "bordes": list(testigo.bordes),
        "y": list(testigo.y),
        "motivo": testigo.motivo,
    }
    if any(testigo.beta):
        cuerpo["beta"] = list(testigo.beta)
    if any(testigo.alpha):
        cuerpo["alpha"] = list(testigo.alpha)
    if any(testigo.gamma):
        cuerpo["gamma"] = list(testigo.gamma)
    return cuerpo


def _testigo_gomory_dict(testigo: TestigoGomory) -> Dict[str, object]:
    """Serializa un corte de Chvatal-Gomory con su fila y sus cotas."""

    return {
        "vertices": list(testigo.vertices),
        "sku": testigo.sku,
        "unidad": testigo.unidad,
        "bordes": list(testigo.bordes),
        "motivo": testigo.motivo,
        "variable": testigo.variable,
        "coeficientes": list(testigo.coeficientes),
        "termino": testigo.termino,
        "modulo": testigo.modulo,
        "residuo": testigo.residuo,
        "inferiores": list(testigo.inferiores),
        "superiores": list(testigo.superiores),
    }


def _casco_entero_dict(casco: CascoEntero) -> Dict[str, object]:
    """Serializa la dimension exacta del casco entero de un corte ciego."""

    cuerpo: Dict[str, object] = {
        "vertices": list(casco.vertices),
        "sku": casco.sku,
        "unidad": casco.unidad,
        "bordes": list(casco.bordes),
        "dimension_racional": casco.dimension_racional,
        "dimension_entera": casco.dimension_entera,
        "puntos": casco.puntos,
        "relaciones": [
            [list(coeficientes), termino]
            for coeficientes, termino in casco.relaciones
        ],
        "fijas": [[borde, valor] for borde, valor in casco.fijas],
        "volumen_caja": casco.volumen_caja,
        "densidad_reticulo": [
            casco.densidad_reticulo.numerator,
            casco.densidad_reticulo.denominator,
        ],
        "acoplamientos": [
            [primero, segundo] for primero, segundo in casco.acoplamientos
        ],
    }
    if casco.motivo:
        cuerpo["motivo"] = casco.motivo
    return cuerpo


def _brecha_integralidad_dict(
    brecha: BrechaIntegralidad,
) -> Dict[str, object]:
    """Serializa una brecha de integralidad con su testigo y su dual exacto."""

    return {
        "vertices": list(brecha.vertices),
        "sku": brecha.sku,
        "unidad": brecha.unidad,
        "bordes": list(brecha.bordes),
        "sentido": brecha.sentido,
        "optimo_racional": [
            brecha.optimo_racional.numerator,
            brecha.optimo_racional.denominator,
        ],
        "optimo_entero": brecha.optimo_entero,
        "brecha": [brecha.brecha.numerator, brecha.brecha.denominator],
        "testigo_entero": list(brecha.testigo_entero),
        "dual_y": [
            [valor.numerator, valor.denominator] for valor in brecha.dual_y
        ],
        "dual_alpha": [
            [valor.numerator, valor.denominator] for valor in brecha.dual_alpha
        ],
        "dual_beta": [
            [valor.numerator, valor.denominator] for valor in brecha.dual_beta
        ],
        "dual_valor": [
            brecha.dual_valor.numerator,
            brecha.dual_valor.denominator,
        ],
    }


def _reparacion_entera_dict(
    reparacion: ReparacionEntera,
    descomposicion_brecha_cg: bool = False,
) -> Dict[str, object]:
    """Serializa la reparacion L1 minima de un corte sin plan entero.

    La variante del anillo 15a agrega `ponderaciones` y `certificado`; la del
    anillo 14 conserva su cuerpo exacto porque ambos campos son opcionales.
    """

    cuerpo: Dict[str, object] = {
        "vertices": list(reparacion.vertices),
        "sku": reparacion.sku,
        "unidad": reparacion.unidad,
        "bordes": list(reparacion.bordes),
        "distancia_l1_minima": reparacion.distancia_l1_minima,
        "testigo_x": list(reparacion.testigo_x),
        "residuo_filas": list(reparacion.residuo_filas),
    }
    if reparacion.ponderaciones:
        cuerpo["ponderaciones"] = [
            [etiqueta, peso]
            for etiqueta, peso in reparacion.ponderaciones
        ]
    if reparacion.certificado is not None:
        certificado = reparacion.certificado
        cuerpo["certificado"] = {
            "metodo": certificado.metodo,
            "filas": certificado.filas,
            "columnas": certificado.columnas,
            "distancia": certificado.distancia,
            **(
                {
                    "modulo": certificado.modulo,
                    "residuo": certificado.residuo,
                    "banda_prohibida": list(certificado.banda_prohibida),
                }
                if certificado.metodo == "congruencia"
                else {}
            ),
            **(
                {
                    "puntos_explorados": certificado.puntos_explorados,
                }
                if certificado.metodo == "barrido_lexicografico"
                else {}
            ),
            **(
                {
                    "multiplicadores": list(certificado.multiplicadores),
                    "cota_dual": certificado.cota_dual,
                    "rango_dual": list(certificado.rango_dual),
                }
                if certificado.metodo == "dual_entero"
                else {}
            ),
            **(
                {
                    "multiplicadores": list(certificado.multiplicadores),
                    "cota_dual": certificado.cota_dual,
                    "rango_dual": list(certificado.rango_dual),
                    "base_cg": certificado.base_cg,
                    "rango_cg": list(certificado.rango_cg),
                    **(
                        {"alcanzables_cg": list(certificado.alcanzables_cg)}
                        if certificado.alcanzables_cg
                        else {}
                    ),
                }
                if certificado.metodo == "dual_cg"
                else {}
            ),
            **(
                {
                    "multiplicadores_filas": list(
                        certificado.multiplicadores_filas
                    ),
                    "divisor_cg": certificado.divisor_cg,
                    "cota_fuerte_cg": certificado.cota_fuerte_cg,
                    "pareja_fuerte": list(certificado.pareja_fuerte),
                    "igualdad_fuerte": certificado.igualdad_fuerte,
                }
                if certificado.metodo == "dualidad_fuerte_cg"
                else {}
            ),
            **(
                {
                    "multiplicadores": list(certificado.multiplicadores),
                    "cota_dual": certificado.cota_dual,
                    "pasos_cg": certificado.pasos_cg,
                    "cota_cg_rango2": certificado.cota_cg_rango2,
                    "grupos_rango2": [
                        list(grupo) for grupo in certificado.grupos_rango2
                    ],
                    "igualdad_rango2": certificado.igualdad_rango2,
                    "divisor_cg": certificado.divisor_cg,
                }
                if certificado.metodo == "dualidad_fuerte_rango2"
                else {}
            ),
            **(
                {
                    "rango_cg_minimal": certificado.rango_cg_minimal,
                    "pasos_cg": certificado.pasos_cg,
                    "cota_rango_0": certificado.cota_rango_0,
                    "mejor_cota_rango_1": certificado.mejor_cota_rango_1,
                    "cota_rango_2": certificado.cota_rango_2,
                    "irreducible_a_rango_inferior": (
                        certificado.irreducible_a_rango_inferior
                    ),
                    "cota_dual": certificado.cota_dual,
                    **(
                        {
                            "delta_rango_0": [
                                certificado.delta_rango_0.numerator,
                                certificado.delta_rango_0.denominator,
                            ],
                            "delta_rango_1": certificado.delta_rango_1,
                            "delta_rango_2": certificado.delta_rango_2,
                            "delta_residual_superior": (
                                certificado.delta_residual_superior
                            ),
                            "filas_activas_cg": certificado.filas_activas_cg,
                        }
                        if descomposicion_brecha_cg
                        else {}
                    ),
                    **(
                        {"multiplicadores": list(certificado.multiplicadores)}
                        if certificado.multiplicadores
                        else {}
                    ),
                    **(
                        {"divisor_cg": certificado.divisor_cg}
                        if certificado.divisor_cg
                        else {}
                    ),
                    **(
                        {
                            "modulo": certificado.modulo,
                            "rango_dual": list(certificado.rango_dual),
                        }
                        if certificado.rango_dual
                        else {}
                    ),
                    **(
                        {
                            "multiplicadores_filas": list(
                                certificado.multiplicadores_filas
                            ),
                            "cota_fuerte_cg": certificado.cota_fuerte_cg,
                            "pareja_fuerte": list(certificado.pareja_fuerte),
                            "igualdad_fuerte": certificado.igualdad_fuerte,
                        }
                        if certificado.pareja_fuerte
                        else {}
                    ),
                    **(
                        {
                            "base_cg": certificado.base_cg,
                            "rango_cg": list(certificado.rango_cg),
                            **(
                                {
                                    "alcanzables_cg": list(
                                        certificado.alcanzables_cg
                                    )
                                }
                                if certificado.alcanzables_cg
                                else {}
                            ),
                        }
                        if certificado.rango_cg
                        else {}
                    ),
                    **(
                        {
                            "cota_cg_rango2": certificado.cota_cg_rango2,
                            "grupos_rango2": [
                                list(grupo)
                                for grupo in certificado.grupos_rango2
                            ],
                            "igualdad_rango2": certificado.igualdad_rango2,
                        }
                        if certificado.grupos_rango2
                        else {}
                    ),
                    "puntos_explorados": certificado.puntos_explorados,
                }
                if certificado.metodo == "rango_cg_minimal"
                else {}
            ),
            "limite_puntos": certificado.limite_puntos,
        }
    return cuerpo


def _radio_estabilidad_dict(radio: RadioEstabilidad) -> Dict[str, object]:
    """Serializa el radio direccional de estabilidad de un corte (15b)."""

    return {
        "vertices": list(radio.vertices),
        "sku": radio.sku,
        "unidad": radio.unidad,
        "bordes": list(radio.bordes),
        "vertice": radio.vertice,
        "direccion": radio.direccion,
        "radio": radio.radio,
        "estable": radio.estable,
        "punto_estable": list(radio.punto_estable),
        "ruptura": radio.ruptura,
        "motivo": radio.motivo,
        "distancia_ruptura": radio.distancia_ruptura,
        "testigo_ruptura": list(radio.testigo_ruptura),
        "residuo_ruptura": list(radio.residuo_ruptura),
    }


def _estabilidad_bidireccional_dict(
    estabilidad: EstabilidadBidireccional,
) -> Dict[str, object]:
    """Serializa la interferencia de dos perturbaciones acopladas (16b)."""

    return {
        "vertices": list(estabilidad.vertices),
        "sku": estabilidad.sku,
        "unidad": estabilidad.unidad,
        "bordes": list(estabilidad.bordes),
        "primera_vertice": estabilidad.primera_vertice,
        "primera_direccion": estabilidad.primera_direccion,
        "segunda_vertice": estabilidad.segunda_vertice,
        "segunda_direccion": estabilidad.segunda_direccion,
        "radio_primera": estabilidad.radio_primera,
        "radio_segunda": estabilidad.radio_segunda,
        "radio_diagonal": estabilidad.radio_diagonal,
        "interferencia": estabilidad.interferencia,
        "punto_diagonal": list(estabilidad.punto_diagonal),
        "ruptura_diagonal": estabilidad.ruptura_diagonal,
        "motivo": estabilidad.motivo,
        "distancia_diagonal": estabilidad.distancia_diagonal,
        "testigo_diagonal": list(estabilidad.testigo_diagonal),
        "residuo_diagonal": list(estabilidad.residuo_diagonal),
    }


def _descomposicion_mobius_dict(
    descomposicion: DescomposicionMobius,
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
) -> Dict[str, object]:
    """Serializa una descomposicion de Mobius exacta (anillo 18c)."""

    cuerpo: Dict[str, object] = {
        "vertices": list(descomposicion.vertices),
        "sku": descomposicion.sku,
        "unidad": descomposicion.unidad,
        "bordes": list(descomposicion.bordes),
        "modulos": [
            {"vertice": vertice, "direccion": direccion}
            for vertice, direccion in descomposicion.modulos
        ],
        "defectos_subconjuntos": [
            {
                "mascara": mascara,
                "valor": [valor.numerator, valor.denominator],
            }
            for mascara, valor in descomposicion.defectos_subconjuntos
        ],
        "dividendos_mobius": [
            {
                "mascara": mascara,
                "valor": [valor.numerator, valor.denominator],
            }
            for mascara, valor in descomposicion.dividendos_mobius
        ],
        "clase_topologica": descomposicion.clase_topologica,
        "soporte_en_cliques": list(descomposicion.soporte_en_cliques),
        "acoplamientos": [
            list(par) for par in descomposicion.acoplamientos
        ],
        "componentes": descomposicion.componentes,
        "betti_1": descomposicion.betti_1,
        "es_bosque": descomposicion.es_bosque,
        "anulamiento_orden_superior": descomposicion.anulamiento_orden_superior,
        "bosque_generador": [
            list(par) for par in descomposicion.bosque_generador
        ],
        "ciclos_fundamentales": [
            list(ciclo) for ciclo in descomposicion.ciclos_fundamentales
        ],
        "soporte_en_ciclos": list(descomposicion.soporte_en_ciclos),
    }
    if not gram_ciclos:
        return cuerpo
    cuerpo["matriz_gram_ciclos"] = [
        list(fila) for fila in descomposicion.matriz_gram_ciclos
    ]
    cuerpo["rango_ciclos_f2"] = descomposicion.rango_ciclos_f2
    cuerpo["ciclos_disjuntos_en_aristas"] = (
        descomposicion.ciclos_disjuntos_en_aristas
    )
    cuerpo["solapamiento_maximo_aristas"] = (
        descomposicion.solapamiento_maximo_aristas
    )
    orientado = descomposicion.gram_orientado
    if gram_orientado and orientado is not None:
        cuerpo["incidencia_orientada_ciclos"] = [
            list(fila) for fila in orientado.matriz_incidencia
        ]
        cuerpo["matriz_gram_orientado"] = [
            list(fila) for fila in orientado.matriz_gram
        ]
        cuerpo["bosques_generadores"] = orientado.bosques_generadores
        cuerpo["determinante_no_orientado_gram"] = (
            orientado.determinante_no_orientado
        )
        cuerpo["diferencia_det_paridad"] = orientado.diferencia_det_paridad
        cuerpo["invariantes_smith_orientado"] = list(
            orientado.invariantes_smith
        )
        cuerpo["rango_orientado_f2"] = orientado.rango_orientado_f2
        cuerpo["deficit_f2_orientado"] = orientado.deficit_f2_orientado
        cuerpo["rango_gram_orientado_f2"] = (
            orientado.rango_gram_orientado_f2
        )
        cuerpo["deficit_gram_orientado_f2"] = (
            orientado.deficit_gram_orientado_f2
        )
        cuerpo["valuacion_2_orientada"] = orientado.valuacion_2_orientada
    hodge = descomposicion.hodge_ciclos
    if hodge_ciclos and hodge is not None:
        cuerpo["holonomia_hodge"] = list(hodge.holonomia)
        cuerpo["adjunta_gram_orientado"] = [
            list(fila) for fila in hodge.adjunta_gram
        ]
        cuerpo["flujo_armonico_hodge"] = [
            [valor.numerator, valor.denominator]
            for valor in hodge.flujo_armonico
        ]
        cuerpo["energia_hodge"] = [
            hodge.energia_hodge.numerator,
            hodge.energia_hodge.denominator,
        ]
    cotas = descomposicion.cotas_espectrales_gram
    if cotas_espectrales_gram and cotas is not None:
        cuerpo["lambda_min_cota_gram"] = [
            cotas.lambda_min_cota.numerator,
            cotas.lambda_min_cota.denominator,
        ]
        cuerpo["lambda_max_cota_gram"] = cotas.lambda_max_cota
        cuerpo["kappa_cota_gram"] = [
            cotas.kappa_cota.numerator,
            cotas.kappa_cota.denominator,
        ]
        cuerpo["polinomio_caracteristico_orientado"] = list(
            cotas.polinomio_caracteristico
        )
    helmholtz = descomposicion.hodge_helmholtz
    if hodge_helmholtz and helmholtz is not None:
        cuerpo["incidencia_nodos_helmholtz"] = [
            list(fila) for fila in helmholtz.incidencia_nodos
        ]
        cuerpo["flujo_interfaz_helmholtz"] = list(helmholtz.flujo_interfaz)
        cuerpo["flujo_ciclico_helmholtz"] = [
            [valor.numerator, valor.denominator]
            for valor in helmholtz.flujo_ciclico
        ]
        cuerpo["flujo_gradiente_helmholtz"] = [
            [valor.numerator, valor.denominator]
            for valor in helmholtz.flujo_gradiente
        ]
        cuerpo["energia_total_helmholtz"] = helmholtz.energia_total
        cuerpo["energia_gradiente_helmholtz"] = [
            helmholtz.energia_gradiente.numerator,
            helmholtz.energia_gradiente.denominator,
        ]
        cuerpo["energia_ciclica_helmholtz"] = [
            helmholtz.energia_ciclica.numerator,
            helmholtz.energia_ciclica.denominator,
        ]
        cuerpo["razon_frustracion_ciclica"] = [
            helmholtz.razon_frustracion_ciclica.numerator,
            helmholtz.razon_frustracion_ciclica.denominator,
        ]
        cuerpo["conservacion_nodal_helmholtz"] = (
            helmholtz.conservacion_nodal
        )
        cuerpo["holonomia_nula_gradiente"] = (
            helmholtz.holonomia_nula_gradiente
        )
        cuerpo["ortogonalidad_hodge"] = helmholtz.ortogonalidad_hodge
        cuerpo["pitagoras_discreto"] = helmholtz.pitagoras_discreto
    proyector = descomposicion.proyector_hodge_foster
    if proyector_hodge_foster and proyector is not None:
        cuerpo["proyector_ciclico"] = [
            list(fila) for fila in proyector.proyector_ciclico
        ]
        cuerpo["proyector_gradiente"] = [
            list(fila) for fila in proyector.proyector_gradiente
        ]
        cuerpo["tau_proyector"] = proyector.tau
        cuerpo["idempotencia_ciclica"] = proyector.idempotencia_ciclica
        cuerpo["idempotencia_gradiente"] = proyector.idempotencia_gradiente
        cuerpo["ortogonalidad_proyectores"] = (
            proyector.ortogonalidad_proyectores
        )
        cuerpo["traza_ciclica"] = proyector.traza_ciclica
        cuerpo["traza_gradiente"] = proyector.traza_gradiente
        cuerpo["traza_ciclica_esperada"] = proyector.traza_ciclica_esperada
        cuerpo["traza_gradiente_esperada"] = (
            proyector.traza_gradiente_esperada
        )
        cuerpo["resistencias_efectivas"] = [
            [valor.numerator, valor.denominator]
            for valor in proyector.resistencias_efectivas
        ]
        cuerpo["suma_resistencias"] = [
            proyector.suma_resistencias.numerator,
            proyector.suma_resistencias.denominator,
        ]
        cuerpo["suma_resistencias_esperada"] = (
            proyector.suma_resistencias_esperada
        )
        cuerpo["ley_foster"] = proyector.ley_foster
    potencias = descomposicion.cotas_potencia_gram
    if cotas_potencia_gram and potencias is not None:
        cuerpo["matriz_gauge"] = [
            list(fila) for fila in potencias.matriz_gauge
        ]
        cuerpo["proyector_ciclico_invariante"] = (
            potencias.proyector_ciclico_invariante
        )
        cuerpo["resistencias_invariantes"] = (
            potencias.resistencias_invariantes
        )
        cuerpo["traza_gram_cuadrado"] = potencias.traza_gram_cuadrado
        cuerpo["traza_adjunta_cuadrado"] = potencias.traza_adjunta_cuadrado
        cuerpo["raiz_techo_gram"] = potencias.raiz_techo_gram
        cuerpo["raiz_techo_adjunta"] = potencias.raiz_techo_adjunta
        cuerpo["lambda_min_cuad"] = [
            potencias.lambda_min_cuad.numerator,
            potencias.lambda_min_cuad.denominator,
        ]
        cuerpo["lambda_max_cuad"] = potencias.lambda_max_cuad
        cuerpo["kappa_cuad"] = [
            potencias.kappa_cuad.numerator,
            potencias.kappa_cuad.denominator,
        ]
        cuerpo["signo_bajo_positivo"] = potencias.signo_bajo_positivo
        cuerpo["signo_alto_positivo"] = potencias.signo_alto_positivo
    laplaciano = descomposicion.laplaciano_foster_global
    if laplaciano_foster_global and laplaciano is not None:
        cuerpo["laplaciano_nodos"] = [
            list(fila) for fila in laplaciano.laplaciano_nodos
        ]
        cuerpo["pseudoinversa_laplaciana"] = [
            [
                [valor.numerator, valor.denominator] for valor in fila
            ]
            for fila in laplaciano.pseudoinversa_laplaciana
        ]
        cuerpo["divergencia_nodal"] = list(laplaciano.divergencia_nodal)
        cuerpo["potencial_armonico"] = [
            [valor.numerator, valor.denominator]
            for valor in laplaciano.potencial_armonico
        ]
        cuerpo["flujo_gradiente_reconstruido"] = [
            [valor.numerator, valor.denominator]
            for valor in laplaciano.flujo_gradiente_reconstruido
        ]
        cuerpo["matriz_resistencia_nodal"] = [
            [
                [valor.numerator, valor.denominator] for valor in fila
            ]
            for fila in laplaciano.matriz_resistencia_nodal
        ]
        cuerpo["kirchhoff_por_componente"] = [
            [valor.numerator, valor.denominator]
            for valor in laplaciano.kirchhoff_por_componente
        ]
        cuerpo["kirchhoff_esperado_por_componente"] = [
            [valor.numerator, valor.denominator]
            for valor in laplaciano.kirchhoff_esperado_por_componente
        ]
        cuerpo["indice_kirchhoff"] = [
            laplaciano.indice_kirchhoff.numerator,
            laplaciano.indice_kirchhoff.denominator,
        ]
        cuerpo["pseudoinversa_valida"] = laplaciano.pseudoinversa_valida
        cuerpo["simetria_pseudoinversa"] = (
            laplaciano.simetria_pseudoinversa
        )
        cuerpo["filas_nulas_pseudoinversa"] = (
            laplaciano.filas_nulas_pseudoinversa
        )
        cuerpo["potencial_reconstruye_gradiente"] = (
            laplaciano.potencial_reconstruye_gradiente
        )
        cuerpo["desigualdad_triangular"] = (
            laplaciano.desigualdad_triangular
        )
        cuerpo["identidad_arista"] = laplaciano.identidad_arista
        cuerpo["indice_kirchhoff_cerrado"] = (
            laplaciano.indice_kirchhoff_cerrado
        )
    cirugia = descomposicion.cirugia_kirchhoff
    if cirugia_kirchhoff and cirugia is not None:
        cuerpo["aristas_cirugia"] = [
            list(arista) for arista in cirugia.aristas
        ]
        cuerpo["bosques_totales"] = cirugia.bosques_totales
        cuerpo["bosques_por_componente"] = list(
            cirugia.bosques_por_componente
        )
        cuerpo["tau_borrada"] = list(cirugia.tau_borrada)
        cuerpo["tau_contraida"] = list(cirugia.tau_contraida)
        cuerpo["es_puente"] = list(cirugia.es_puente)
        cuerpo["resistencias_efectivas_cirugia"] = [
            [valor.numerator, valor.denominator]
            for valor in cirugia.resistencias_efectivas
        ]
        cuerpo["cirugia_cierra"] = cirugia.cirugia_cierra
        cuerpo["identidad_resistencia"] = cirugia.identidad_resistencia
    dualidad = descomposicion.dualidad_matrix_tree
    if dualidad_matrix_tree and dualidad is not None:
        cuerpo["componentes_dualidad"] = list(dualidad.componentes)
        cuerpo["cofactores_nodales"] = [
            list(valores) for valores in dualidad.cofactores
        ]
        cuerpo["determinantes_gram_dualidad"] = list(
            dualidad.determinantes_gram
        )
        cuerpo["cofactores_uniformes"] = dualidad.cofactores_uniformes
        cuerpo["equivalencia_nodal_ciclica"] = (
            dualidad.equivalencia_nodal_ciclica
        )
    zeta_espectral = descomposicion.zeta_espectral_laplaciano
    if zeta_espectral_laplaciano and zeta_espectral is not None:
        cuerpo["zeta_componentes"] = list(zeta_espectral.componentes)
        cuerpo["zeta_cero"] = zeta_espectral.zeta_cero
        cuerpo["zeta_momentos"] = list(zeta_espectral.momentos)
        cuerpo["zeta_traza_pseudoinversa"] = [
            zeta_espectral.traza_pseudoinversa.numerator,
            zeta_espectral.traza_pseudoinversa.denominator,
        ]
        cuerpo["zeta_determinante_regularizado"] = (
            zeta_espectral.determinante_regularizado
        )
        cuerpo["zeta_producto_arboles"] = (
            zeta_espectral.producto_arboles
        )
        cuerpo["zeta_indice_kirchhoff"] = [
            zeta_espectral.indice_kirchhoff.numerator,
            zeta_espectral.indice_kirchhoff.denominator,
        ]
        cuerpo["zeta_momento_uno_cierra"] = (
            zeta_espectral.momento_uno_cierra
        )
        cuerpo["zeta_momento_dos_cierra"] = (
            zeta_espectral.momento_dos_cierra
        )
        cuerpo["zeta_determinante_cierra"] = (
            zeta_espectral.determinante_cierra
        )
        cuerpo["zeta_polar_cierra"] = zeta_espectral.polar_cierra
    zeta_ihara = descomposicion.zeta_ihara_bass
    if zeta_ihara_bass and zeta_ihara is not None:
        cuerpo["ihara_coeficientes"] = list(zeta_ihara.coeficientes)
        cuerpo["ihara_grado"] = zeta_ihara.grado
        cuerpo["ihara_cota_grado"] = zeta_ihara.cota_grado
        cuerpo["ihara_constante"] = zeta_ihara.constante
        cuerpo["ihara_valor_en_uno"] = zeta_ihara.valor_en_uno
        cuerpo["ihara_orden_en_uno"] = zeta_ihara.orden_en_uno
        cuerpo["ihara_coeficiente_orden"] = zeta_ihara.coeficiente_orden
        cuerpo["ihara_identidad_bass"] = zeta_ihara.identidad_bass
        cuerpo["ihara_identidad_arboles"] = zeta_ihara.identidad_arboles
        cuerpo["ihara_grado_cierra"] = zeta_ihara.grado_cierra
        cuerpo["ihara_constante_unidad"] = zeta_ihara.constante_unidad
        cuerpo["ihara_anula_en_uno"] = zeta_ihara.anula_en_uno
    curvatura = descomposicion.curvatura_ricci_forman
    if curvatura_ricci_forman and curvatura is not None:
        cuerpo["ricci_aristas"] = [
            list(arista) for arista in curvatura.aristas
        ]
        cuerpo["ricci_curvaturas"] = list(curvatura.curvaturas)
        cuerpo["ricci_escalares"] = list(curvatura.escalares)
        cuerpo["ricci_total"] = curvatura.total
        cuerpo["ricci_formula_total"] = curvatura.formula_total
        cuerpo["ricci_triangulos"] = curvatura.triangulos
        cuerpo["ricci_aristas_cierran"] = curvatura.aristas_cierran
        cuerpo["ricci_escalares_cierran"] = curvatura.escalares_cierran
        cuerpo["ricci_total_cierra"] = curvatura.total_cierra
    hashimoto = descomposicion.operador_hashimoto
    if operador_hashimoto and hashimoto is not None:
        cuerpo["hashimoto_arcos"] = [
            list(arco) for arco in hashimoto.arcos
        ]
        cuerpo["hashimoto_matriz"] = [
            list(fila) for fila in hashimoto.matriz
        ]
        cuerpo["hashimoto_coeficientes"] = list(hashimoto.coeficientes)
        cuerpo["hashimoto_grado"] = hashimoto.grado
        cuerpo["hashimoto_cota_grado"] = hashimoto.cota_grado
        cuerpo["hashimoto_numero_arcos"] = hashimoto.numero_arcos
        cuerpo["hashimoto_suma_salidas"] = hashimoto.suma_salidas
        cuerpo["hashimoto_coincide_con_bass"] = (
            hashimoto.coincide_con_bass
        )
        cuerpo["hashimoto_matriz_cierra"] = hashimoto.matriz_cierra
    formula = descomposicion.formula_explicita_ihara
    if formula_explicita_ihara and formula is not None:
        cuerpo["formula_momentos"] = list(formula.momentos)
        cuerpo["formula_orden_truncado"] = formula.orden_truncado
        cuerpo["formula_identidad_cierra"] = formula.identidad_cierra
        cuerpo["formula_primeros_cierran"] = formula.primeros_cierran
    gauss = descomposicion.gauss_bonnet_2d
    if gauss_bonnet_2d and gauss is not None:
        cuerpo["gauss_curvaturas"] = list(gauss.curvaturas)
        cuerpo["gauss_total"] = gauss.total
        cuerpo["gauss_chi_2"] = gauss.chi_2
        cuerpo["gauss_delta_2d"] = gauss.delta_2d
        cuerpo["gauss_formula_total"] = gauss.formula_total
        cuerpo["gauss_triangulos"] = gauss.triangulos
        cuerpo["gauss_aristas_en_dos_triangulos"] = (
            gauss.aristas_en_dos_triangulos
        )
        cuerpo["gauss_curvaturas_cierran"] = gauss.curvaturas_cierran
        cuerpo["gauss_total_cierra"] = gauss.total_cierra
        cuerpo["gauss_es_superficie_triangular_cerrada"] = (
            gauss.es_superficie_triangular_cerrada
        )
    geodesicas = descomposicion.geodesicas_primas_ihara
    if geodesicas_primas_ihara and geodesicas is not None:
        cuerpo["geodesicas_momentos"] = list(geodesicas.momentos)
        cuerpo["geodesicas_primas"] = list(geodesicas.primas)
        cuerpo["geodesicas_sin_orientar"] = list(
            geodesicas.primas_sin_orientar
        )
        cuerpo["geodesicas_producto_euler"] = list(
            geodesicas.producto_euler
        )
        cuerpo["geodesicas_determinante"] = list(geodesicas.determinante)
        cuerpo["geodesicas_orden"] = geodesicas.orden
        cuerpo["geodesicas_transformada_cierra"] = (
            geodesicas.transformada_cierra
        )
        cuerpo["geodesicas_primas_pares"] = geodesicas.primas_pares
        cuerpo["geodesicas_euler_cierra"] = geodesicas.euler_cierra
    funcional = descomposicion.ecuacion_funcional_ihara
    if ecuacion_funcional_ihara and funcional is not None:
        cuerpo["funcional_q0"] = list(funcional.q0)
        cuerpo["funcional_coeficientes"] = list(funcional.coeficientes)
        cuerpo["funcional_exponente"] = funcional.exponente
        cuerpo["funcional_grado"] = funcional.grado
        cuerpo["funcional_es_regular"] = funcional.es_regular
        cuerpo["funcional_grado_regular"] = funcional.grado_regular
        cuerpo["funcional_defecto_regularidad"] = (
            funcional.defecto_regularidad
        )
        cuerpo["funcional_defecto"] = funcional.defecto_funcional
        cuerpo["funcional_bass_cierra"] = funcional.bass_cierra
        cuerpo["funcional_cierra"] = funcional.funcional_cierra
        cuerpo["funcional_simetria_cierra"] = funcional.simetria_cierra
    hodge = descomposicion.hodge_simplicial_2d
    if hodge_simplicial_2d and hodge is not None:
        cuerpo["hodge_simplicial_aristas"] = [
            list(arista) for arista in hodge.aristas
        ]
        cuerpo["hodge_simplicial_triangulos"] = [
            list(triangulo) for triangulo in hodge.triangulos
        ]
        cuerpo["hodge_simplicial_incidencia"] = [
            list(fila) for fila in hodge.incidencia
        ]
        cuerpo["hodge_simplicial_borde_2"] = [
            list(fila) for fila in hodge.borde_2
        ]
        cuerpo["hodge_simplicial_laplaciano_1"] = [
            list(fila) for fila in hodge.laplaciano_1
        ]
        cuerpo["hodge_simplicial_laplaciano_2"] = [
            list(fila) for fila in hodge.laplaciano_2
        ]
        cuerpo["hodge_simplicial_betti"] = list(hodge.betti)
        cuerpo["hodge_simplicial_chi"] = hodge.chi
        cuerpo["hodge_simplicial_gradiente"] = [
            [valor.numerator, valor.denominator]
            for valor in hodge.gradiente
        ]
        cuerpo["hodge_simplicial_rizo"] = [
            [valor.numerator, valor.denominator]
            for valor in hodge.rizo
        ]
        cuerpo["hodge_simplicial_armonico"] = [
            [valor.numerator, valor.denominator]
            for valor in hodge.armonico
        ]
        cuerpo["hodge_simplicial_energia_total"] = [
            hodge.energia_total.numerator,
            hodge.energia_total.denominator,
        ]
        cuerpo["hodge_simplicial_energia_gradiente"] = [
            hodge.energia_gradiente.numerator,
            hodge.energia_gradiente.denominator,
        ]
        cuerpo["hodge_simplicial_energia_rizo"] = [
            hodge.energia_rizo.numerator,
            hodge.energia_rizo.denominator,
        ]
        cuerpo["hodge_simplicial_energia_armonica"] = [
            hodge.energia_armonica.numerator,
            hodge.energia_armonica.denominator,
        ]
        cuerpo["hodge_simplicial_borde_anula"] = hodge.borde_anula
        cuerpo["hodge_simplicial_euler_poincare"] = hodge.euler_poincare
        cuerpo["hodge_simplicial_gradiente_exacto"] = (
            hodge.gradiente_exacto
        )
        cuerpo["hodge_simplicial_rizo_exacto"] = hodge.rizo_exacto
        cuerpo["hodge_simplicial_armonico_en_nucleo"] = (
            hodge.armonico_en_nucleo
        )
        cuerpo["hodge_simplicial_ortogonalidades"] = (
            hodge.ortogonalidades_cierran
        )
        cuerpo["hodge_simplicial_pitagoras"] = hodge.pitagoras_cierra
        cuerpo["hodge_simplicial_cierra"] = hodge.descomposicion_cierra
    energia = descomposicion.energia_dirichlet_tellegen
    if energia_dirichlet_tellegen and energia is not None:
        cuerpo["energia_tellegen_aristas"] = [
            list(arista) for arista in energia.aristas
        ]
        cuerpo["energia_tellegen_divergencia"] = list(energia.divergencia)
        cuerpo["energia_tellegen_potencial"] = [
            [valor.numerator, valor.denominator]
            for valor in energia.potencial
        ]
        cuerpo["energia_tellegen_gradiente"] = [
            [valor.numerator, valor.denominator]
            for valor in energia.gradiente
        ]
        cuerpo["energia_tellegen_parasita"] = [
            [valor.numerator, valor.denominator]
            for valor in energia.parasita
        ]
        cuerpo["energia_tellegen_total"] = [
            energia.energia_total.numerator,
            energia.energia_total.denominator,
        ]
        cuerpo["energia_tellegen_util"] = [
            energia.energia_util.numerator,
            energia.energia_util.denominator,
        ]
        cuerpo["energia_tellegen_parasita_total"] = [
            energia.energia_parasita.numerator,
            energia.energia_parasita.denominator,
        ]
        cuerpo["energia_tellegen_rizo"] = [
            energia.energia_rizo.numerator,
            energia.energia_rizo.denominator,
        ]
        cuerpo["energia_tellegen_armonica"] = [
            energia.energia_armonica.numerator,
            energia.energia_armonica.denominator,
        ]
        cuerpo["energia_tellegen_tellegen"] = [
            energia.tellegen.numerator,
            energia.tellegen.denominator,
        ]
        cuerpo["energia_tellegen_gradiente_reconstruye"] = (
            energia.gradiente_reconstruye
        )
        cuerpo["energia_tellegen_divergencia_nula"] = energia.divergencia_nula
        cuerpo["energia_tellegen_pitagoras"] = energia.pitagoras_cierra
        cuerpo["energia_tellegen_identidad"] = energia.tellegen_cierra
        cuerpo["energia_tellegen_rizo_cierra"] = energia.rizo_cierra
        cuerpo["energia_tellegen_cierra"] = energia.descomposicion_cierra
    capacidad = descomposicion.capacidad_corte_energia
    if capacidad_corte_energia and capacidad is not None:
        cuerpo["capacidad_corte_aristas"] = [
            list(arista) for arista in capacidad.aristas
        ]
        cuerpo["capacidad_corte_grados"] = list(capacidad.grados)
        cuerpo["capacidad_corte_pares"] = [
            list(par) for par in capacidad.pares
        ]
        cuerpo["capacidad_corte_flujos"] = list(capacidad.flujos)
        cuerpo["capacidad_corte_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in capacidad.resistencias
        ]
        cuerpo["capacidad_corte_productos"] = [
            [valor.numerator, valor.denominator]
            for valor in capacidad.productos
        ]
        cuerpo["capacidad_corte_lados"] = [
            list(lado) for lado in capacidad.lados
        ]
        cuerpo["capacidad_corte_tamanos"] = list(capacidad.tamanos)
        cuerpo["capacidad_corte_flujo_global"] = capacidad.flujo_global
        cuerpo["capacidad_corte_par_critico"] = list(capacidad.par_critico)
        cuerpo["capacidad_corte_corte_global"] = capacidad.corte_global
        cuerpo["capacidad_corte_foster"] = capacidad.foster_cierra
        cuerpo["capacidad_corte_cota_grado"] = capacidad.cota_grado_cierra
        cuerpo["capacidad_corte_corte_cierra"] = capacidad.corte_cierra
        cuerpo["capacidad_corte_global_cierra"] = capacidad.global_cierra
        cuerpo["capacidad_corte_cierra"] = capacidad.capacidad_cierra
    cheeger = descomposicion.autonomia_cheeger_modular
    if autonomia_cheeger_modular and cheeger is not None:
        cuerpo["autonomia_cheeger_grados"] = list(cheeger.grados)
        cuerpo["autonomia_cheeger_volumen"] = cheeger.volumen
        cuerpo["autonomia_cheeger_conjuntos"] = [
            list(conjunto) for conjunto in cheeger.conjuntos
        ]
        cuerpo["autonomia_cheeger_cortes"] = list(cheeger.cortes)
        cuerpo["autonomia_cheeger_ratios"] = [
            [valor.numerator, valor.denominator]
            for valor in cheeger.ratios
        ]
        cuerpo["autonomia_cheeger_h"] = [
            cheeger.h.numerator,
            cheeger.h.denominator,
        ]
        cuerpo["autonomia_cheeger_autonomia"] = [
            cheeger.autonomia.numerator,
            cheeger.autonomia.denominator,
        ]
        cuerpo["autonomia_cheeger_conjunto_critico"] = list(
            cheeger.conjunto_critico
        )
        cuerpo["autonomia_cheeger_volumen_critico"] = (
            cheeger.volumen_critico
        )
        cuerpo["autonomia_cheeger_corte_critico"] = cheeger.corte_critico
        cuerpo["autonomia_cheeger_internas_criticas"] = (
            cheeger.internas_criticas
        )
        cuerpo["autonomia_cheeger_vector_prueba"] = [
            [valor.numerator, valor.denominator]
            for valor in cheeger.vector_prueba
        ]
        cuerpo["autonomia_cheeger_rayleigh"] = [
            cheeger.rayleigh.numerator,
            cheeger.rayleigh.denominator,
        ]
        cuerpo["autonomia_cheeger_cota_inferior"] = [
            cheeger.cota_inferior.numerator,
            cheeger.cota_inferior.denominator,
        ]
        cuerpo["autonomia_cheeger_cota_superior"] = [
            cheeger.cota_superior.numerator,
            cheeger.cota_superior.denominator,
        ]
        cuerpo["autonomia_cheeger_rayleigh_en_banda"] = (
            cheeger.rayleigh_en_banda
        )
        cuerpo["autonomia_cheeger_rayleigh_cierra"] = (
            cheeger.rayleigh_cierra
        )
        cuerpo["autonomia_cheeger_autonomia_cierra"] = (
            cheeger.autonomia_cierra
        )
        cuerpo["autonomia_cheeger_cierra"] = cheeger.cheeger_cierra
    sensibilidad = descomposicion.sensibilidad_energetica_enlace
    if sensibilidad_energetica_enlace and sensibilidad is not None:
        cuerpo["sensibilidad_enlace_aristas"] = [
            list(arista) for arista in sensibilidad.aristas
        ]
        cuerpo["sensibilidad_enlace_potencias"] = [
            [valor.numerator, valor.denominator]
            for valor in sensibilidad.potencias
        ]
        cuerpo["sensibilidad_enlace_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in sensibilidad.resistencias
        ]
        cuerpo["sensibilidad_enlace_energias"] = [
            [valor.numerator, valor.denominator]
            for valor in sensibilidad.energias
        ]
        cuerpo["sensibilidad_enlace_es_puente"] = list(
            sensibilidad.es_puente
        )
        cuerpo["sensibilidad_enlace_suma_potencias"] = [
            sensibilidad.suma_potencias.numerator,
            sensibilidad.suma_potencias.denominator,
        ]
        cuerpo["sensibilidad_enlace_energia_util"] = [
            sensibilidad.energia_util.numerator,
            sensibilidad.energia_util.denominator,
        ]
        cuerpo["sensibilidad_enlace_arista_critica"] = list(
            sensibilidad.arista_critica
        )
        cuerpo["sensibilidad_enlace_potencia_critica"] = [
            sensibilidad.potencia_critica.numerator,
            sensibilidad.potencia_critica.denominator,
        ]
        cuerpo["sensibilidad_enlace_energia_critica"] = [
            sensibilidad.energia_critica.numerator,
            sensibilidad.energia_critica.denominator,
        ]
        cuerpo["sensibilidad_enlace_potencias_suman"] = (
            sensibilidad.potencias_suman
        )
        cuerpo["sensibilidad_enlace_n1_cierra"] = sensibilidad.n1_cierra
        cuerpo["sensibilidad_enlace_cierra"] = (
            sensibilidad.sensibilidad_cierra
        )
    centralidad = descomposicion.centralidad_informacion_red
    if centralidad_informacion_red and centralidad is not None:
        cuerpo["centralidad_informacion_componentes"] = [
            list(componente) for componente in centralidad.componentes
        ]
        cuerpo["centralidad_informacion_resistencias_totales"] = [
            [valor.numerator, valor.denominator]
            for valor in centralidad.resistencias_totales
        ]
        cuerpo["centralidad_informacion_centralidades"] = [
            [valor.numerator, valor.denominator]
            for valor in centralidad.centralidades
        ]
        cuerpo["centralidad_informacion_kirchhoff"] = [
            [valor.numerator, valor.denominator]
            for valor in centralidad.kirchhoff
        ]
        cuerpo["centralidad_informacion_nodo_central"] = (
            centralidad.nodo_central
        )
        cuerpo["centralidad_informacion_maxima"] = [
            centralidad.centralidad_maxima.numerator,
            centralidad.centralidad_maxima.denominator,
        ]
        cuerpo["centralidad_informacion_suma_resistencias"] = [
            centralidad.suma_resistencias.numerator,
            centralidad.suma_resistencias.denominator,
        ]
        cuerpo["centralidad_informacion_kirchhoff_total"] = [
            centralidad.kirchhoff_total.numerator,
            centralidad.kirchhoff_total.denominator,
        ]
        cuerpo["centralidad_informacion_kirchhoff_cierra"] = (
            centralidad.kirchhoff_cierra
        )
        cuerpo["centralidad_informacion_identidad_cierra"] = (
            centralidad.identidad_cierra
        )
        cuerpo["centralidad_informacion_cierra"] = (
            centralidad.centralidad_cierra
        )
    particion = descomposicion.particion_autonomia_dual
    if particion_autonomia_dual and particion is not None:
        cuerpo["particion_autonoma_componentes"] = [
            list(componente) for componente in particion.componentes
        ]
        cuerpo["particion_autonoma_conjuntos"] = [
            list(conjunto) for conjunto in particion.conjuntos
        ]
        cuerpo["particion_autonoma_complementos"] = [
            list(complemento) for complemento in particion.complementos
        ]
        cuerpo["particion_autonoma_cortes"] = list(particion.cortes)
        cuerpo["particion_autonoma_volumenes"] = list(particion.volumenes)
        cuerpo["particion_autonoma_volumenes_complemento"] = list(
            particion.volumenes_complemento
        )
        cuerpo["particion_autonoma_autonomias"] = [
            [valor.numerator, valor.denominator]
            for valor in particion.autonomias
        ]
        cuerpo["particion_autonoma_autonomias_complemento"] = [
            [valor.numerator, valor.denominator]
            for valor in particion.autonomias_complemento
        ]
        cuerpo["particion_autonoma_flujos_gauss"] = list(
            particion.flujos_gauss
        )
        cuerpo["particion_autonoma_flujos_frontera"] = list(
            particion.flujos_frontera
        )
        cuerpo["particion_autonoma_gauss_cierra"] = particion.gauss_cierra
        cuerpo["particion_autonoma_dual_cierra"] = particion.dual_cierra
        cuerpo["particion_autonoma_cierra"] = particion.particion_cierra
    contingencia = descomposicion.distribucion_contingencia_lodf
    if distribucion_contingencia_lodf and contingencia is not None:
        cuerpo["contingencia_aristas"] = [
            list(arista) for arista in contingencia.aristas
        ]
        cuerpo["contingencia_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in contingencia.resistencias
        ]
        cuerpo["contingencia_es_puente"] = list(contingencia.es_puente)
        cuerpo["contingencia_matriz_x"] = [
            [[valor.numerator, valor.denominator] for valor in fila]
            for fila in contingencia.matriz_x
        ]
        cuerpo["contingencia_lodf"] = [
            [fila, columna, valor.numerator, valor.denominator]
            for fila, columna, valor in contingencia.lodf
        ]
        cuerpo["contingencia_flujo_base"] = [
            [valor.numerator, valor.denominator]
            for valor in contingencia.flujo_base
        ]
        cuerpo["contingencia_simetria_x_cierra"] = (
            contingencia.simetria_x_cierra
        )
        cuerpo["contingencia_idempotencia_x_cierra"] = (
            contingencia.idempotencia_x_cierra
        )
        cuerpo["contingencia_diagonal_x_cierra"] = (
            contingencia.diagonal_x_cierra
        )
        cuerpo["contingencia_conservacion_cierra"] = (
            contingencia.conservacion_cierra
        )
        cuerpo["contingencia_cierra"] = contingencia.contingencia_cierra
        cuerpo["contingencia_arista_critica"] = list(
            contingencia.arista_critica
        )
        cuerpo["contingencia_critica"] = [
            [primero, segundo, valor.numerator, valor.denominator]
            for primero, segundo, valor in contingencia.contingencia_critica
        ]
        cuerpo["contingencia_critica_cierra"] = (
            contingencia.contingencia_critica_cierra
        )
        cuerpo["contingencia_lodf_cierra"] = contingencia.lodf_cierra
    metrica = descomposicion.metrica_biarmonica_red
    if metrica_biarmonica_red and metrica is not None:
        cuerpo["metrica_biarmonica_componentes"] = [
            list(componente) for componente in metrica.componentes
        ]
        cuerpo["metrica_biarmonica_pares"] = [
            list(par) for par in metrica.pares
        ]
        cuerpo["metrica_biarmonica_distancias_cuadradas"] = [
            [valor.numerator, valor.denominator]
            for valor in metrica.distancias_cuadradas
        ]
        cuerpo["metrica_biarmonica_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in metrica.resistencias
        ]
        cuerpo["metrica_biarmonica_cotas"] = list(metrica.cotas)
        cuerpo["metrica_biarmonica_trazas"] = [
            [valor.numerator, valor.denominator] for valor in metrica.trazas
        ]
        cuerpo["metrica_biarmonica_sumas"] = [
            [valor.numerator, valor.denominator] for valor in metrica.sumas
        ]
        cuerpo["metrica_biarmonica_suma_total"] = [
            metrica.suma_total.numerator,
            metrica.suma_total.denominator,
        ]
        cuerpo["metrica_biarmonica_cota_cierra"] = metrica.cota_cierra
        cuerpo["metrica_biarmonica_identidad_cierra"] = (
            metrica.identidad_cierra
        )
        cuerpo["metrica_biarmonica_cierra"] = metrica.metrica_cierra
    amortiguamiento = descomposicion.amortiguamiento_capacitivo_red
    if amortiguamiento_capacitivo_red and amortiguamiento is not None:
        cuerpo["amortiguamiento_componentes"] = [
            list(componente) for componente in amortiguamiento.componentes
        ]
        cuerpo["amortiguamiento_kirchhoff"] = [
            [valor.numerator, valor.denominator]
            for valor in amortiguamiento.kirchhoff
        ]
        cuerpo["amortiguamiento_sumas"] = [
            [valor.numerator, valor.denominator]
            for valor in amortiguamiento.sumas
        ]
        cuerpo["amortiguamiento_amortiguamientos"] = [
            [valor.numerator, valor.denominator]
            for valor in amortiguamiento.amortiguamientos
        ]
        cuerpo["amortiguamiento_cotas"] = list(amortiguamiento.cotas)
        cuerpo["amortiguamiento_isotropias"] = list(
            amortiguamiento.isotropias
        )
        cuerpo["amortiguamiento_cota_cierra"] = (
            amortiguamiento.cota_cierra
        )
        cuerpo["amortiguamiento_cierra"] = (
            amortiguamiento.amortiguamiento_cierra
        )
    contingencia_doble = descomposicion.contingencia_doble_woodbury
    if contingencia_doble_woodbury and contingencia_doble is not None:
        cuerpo["contingencia_doble_aristas"] = [
            list(arista) for arista in contingencia_doble.aristas
        ]
        cuerpo["contingencia_doble_pares"] = [
            list(par) for par in contingencia_doble.pares
        ]
        cuerpo["contingencia_doble_determinantes"] = [
            [valor.numerator, valor.denominator]
            for valor in contingencia_doble.determinantes
        ]
        cuerpo["contingencia_doble_desconectan"] = list(
            contingencia_doble.desconectan
        )
        cuerpo["contingencia_doble_sobrecostos"] = [
            None
            if valor is None
            else [valor.numerator, valor.denominator]
            for valor in contingencia_doble.sobrecostos
        ]
        cuerpo["contingencia_doble_energia_base"] = [
            contingencia_doble.energia_base.numerator,
            contingencia_doble.energia_base.denominator,
        ]
        cuerpo["contingencia_doble_par_critico"] = list(
            contingencia_doble.par_critico
        )
        cuerpo["contingencia_doble_sobrecosto_critico"] = [
            contingencia_doble.sobrecosto_critico.numerator,
            contingencia_doble.sobrecosto_critico.denominator,
        ]
        cuerpo["contingencia_doble_criterio_cierra"] = (
            contingencia_doble.criterio_cierra
        )
        cuerpo["contingencia_doble_sobrecosto_cierra"] = (
            contingencia_doble.sobrecosto_cierra
        )
        cuerpo["contingencia_doble_cierra"] = (
            contingencia_doble.contingencia_doble_cierra
        )
    curvatura_resistencia = descomposicion.curvatura_resistencia_devriendt
    if (
        curvatura_resistencia_devriendt
        and curvatura_resistencia is not None
    ):
        cuerpo["curvatura_resistencia_componentes"] = [
            list(componente)
            for componente in curvatura_resistencia.componentes
        ]
        cuerpo["curvatura_resistencia_valores"] = [
            [[valor.numerator, valor.denominator] for valor in kappa]
            for kappa in curvatura_resistencia.curvaturas
        ]
        cuerpo["curvatura_resistencia_totales"] = [
            [valor.numerator, valor.denominator]
            for valor in curvatura_resistencia.curvaturas_totales
        ]
        cuerpo["curvatura_resistencia_expuestos"] = [
            list(nodos) for nodos in curvatura_resistencia.nodos_expuestos
        ]
        cuerpo["curvatura_resistencia_planos"] = [
            list(nodos) for nodos in curvatura_resistencia.nodos_planos
        ]
        cuerpo["curvatura_resistencia_identidades"] = list(
            curvatura_resistencia.identidades
        )
        cuerpo["curvatura_resistencia_positividades"] = list(
            curvatura_resistencia.positividades
        )
        cuerpo["curvatura_resistencia_identidad_cierra"] = (
            curvatura_resistencia.identidad_cierra
        )
        cuerpo["curvatura_resistencia_cierra"] = (
            curvatura_resistencia.curvatura_cierra
        )
    momentos = descomposicion.momentos_espectrales_superiores
    if momentos_espectrales_superiores and momentos is not None:
        cuerpo["momentos_espectrales_componentes"] = [
            list(componente) for componente in momentos.componentes
        ]
        cuerpo["momentos_espectrales_trazas_1"] = [
            [valor.numerator, valor.denominator]
            for valor in momentos.trazas_1
        ]
        cuerpo["momentos_espectrales_trazas_2"] = [
            [valor.numerator, valor.denominator]
            for valor in momentos.trazas_2
        ]
        cuerpo["momentos_espectrales_trazas_3"] = [
            [valor.numerator, valor.denominator]
            for valor in momentos.trazas_3
        ]
        cuerpo["momentos_espectrales_dispersiones"] = [
            [valor.numerator, valor.denominator]
            for valor in momentos.dispersiones
        ]
        cuerpo["momentos_espectrales_cotas"] = list(momentos.cotas)
        cuerpo["momentos_espectrales_isotropias"] = list(
            momentos.isotropias
        )
        cuerpo["momentos_espectrales_cota_cierra"] = momentos.cota_cierra
        cuerpo["momentos_espectrales_cierra"] = momentos.momentos_cierra
    metrica_resistencia = descomposicion.metrica_resistencia_foster
    if metrica_resistencia_foster and metrica_resistencia is not None:
        cuerpo["metrica_resistencia_componentes"] = [
            list(componente)
            for componente in metrica_resistencia.componentes
        ]
        cuerpo["metrica_resistencia_aristas"] = [
            list(arista) for arista in metrica_resistencia.aristas
        ]
        cuerpo["metrica_resistencia_valores"] = [
            [valor.numerator, valor.denominator]
            for valor in metrica_resistencia.resistencias
        ]
        cuerpo["foster_componentes"] = [
            [valor.numerator, valor.denominator]
            for valor in metrica_resistencia.foster_componentes
        ]
        cuerpo["foster_objetivos"] = [
            [valor.numerator, valor.denominator]
            for valor in metrica_resistencia.foster_objetivos
        ]
        cuerpo["foster_traza"] = [
            metrica_resistencia.traza_x.numerator,
            metrica_resistencia.traza_x.denominator,
        ]
        cuerpo["foster_objetivo"] = [
            metrica_resistencia.traza_objetivo.numerator,
            metrica_resistencia.traza_objetivo.denominator,
        ]
        cuerpo["foster_separaciones"] = [
            list(separacion)
            for separacion in metrica_resistencia.separaciones
        ]
        cuerpo["foster_defectos"] = [
            [valor.numerator, valor.denominator]
            for valor in metrica_resistencia.defectos_corte
        ]
        cuerpo["foster_separaciones_estrictas"] = list(
            metrica_resistencia.separaciones_estrictas
        )
        cuerpo["foster_separa_cierra"] = (
            metrica_resistencia.separa_cierra
        )
        cuerpo["foster_cierra"] = metrica_resistencia.foster_cierra
        cuerpo["metrica_resistencia_cierra"] = (
            metrica_resistencia.metrica_cierra
        )
    tiempos_impacto = descomposicion.tiempos_impacto_kemeny
    if tiempos_impacto_kemeny and tiempos_impacto is not None:
        cuerpo["kemeny_componentes"] = [
            list(componente)
            for componente in tiempos_impacto.componentes
        ]
        cuerpo["kemeny_pares"] = [
            list(par) for par in tiempos_impacto.pares
        ]
        cuerpo["kemeny_tiempos_directos"] = [
            [valor.numerator, valor.denominator]
            for valor in tiempos_impacto.tiempos_directos
        ]
        cuerpo["kemeny_tiempos_inversos"] = [
            [valor.numerator, valor.denominator]
            for valor in tiempos_impacto.tiempos_inversos
        ]
        cuerpo["kemeny_conmutaciones"] = [
            [valor.numerator, valor.denominator]
            for valor in tiempos_impacto.conmutaciones
        ]
        cuerpo["kemeny_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in tiempos_impacto.resistencias
        ]
        cuerpo["kemeny_kirchhoff_componentes"] = [
            [valor.numerator, valor.denominator]
            for valor in tiempos_impacto.kirchhoff_componentes
        ]
        cuerpo["kemeny_kirchhoff"] = [
            tiempos_impacto.kirchhoff.numerator,
            tiempos_impacto.kirchhoff.denominator,
        ]
        cuerpo["kemeny_valores"] = [
            [valor.numerator, valor.denominator]
            for valor in tiempos_impacto.kemeny_componentes
        ]
        cuerpo["kemeny_recurrencia_cierra"] = (
            tiempos_impacto.recurrencia_cierra
        )
        cuerpo["kemeny_conmutacion_cierra"] = (
            tiempos_impacto.conmutacion_cierra
        )
        cuerpo["kemeny_cierra"] = tiempos_impacto.kemeny_cierra
        cuerpo["tiempos_impacto_cierra"] = (
            tiempos_impacto.tiempos_cierran
        )
    sensibilidad = descomposicion.sensibilidad_kirchhoff_braess
    if sensibilidad_kirchhoff_braess and sensibilidad is not None:
        cuerpo["kirchhoff_retiros"] = [
            list(arista) for arista in sensibilidad.retiros
        ]
        cuerpo["kirchhoff_retiro_sensibilidades"] = [
            [valor.numerator, valor.denominator]
            for valor in sensibilidad.retiro_sensibilidades
        ]
        cuerpo["kirchhoff_retiro_directos"] = [
            [valor.numerator, valor.denominator]
            for valor in sensibilidad.retiro_directos
        ]
        cuerpo["kirchhoff_retiro_cierra"] = (
            sensibilidad.retiro_cierra
        )
        cuerpo["kirchhoff_anadidos"] = [
            list(arista) for arista in sensibilidad.anadidos
        ]
        cuerpo["kirchhoff_anadido_sensibilidades"] = [
            [valor.numerator, valor.denominator]
            for valor in sensibilidad.anadido_sensibilidades
        ]
        cuerpo["kirchhoff_anadido_directos"] = [
            [valor.numerator, valor.denominator]
            for valor in sensibilidad.anadido_directos
        ]
        cuerpo["kirchhoff_anadido_cierra"] = (
            sensibilidad.anadido_cierra
        )
        cuerpo["braess_pares"] = [
            list(par) for par in sensibilidad.braess
        ]
        cuerpo["braess_testigo"] = list(sensibilidad.testigo)
        cuerpo["braess_kf_antes"] = [
            sensibilidad.kf_antes.numerator,
            sensibilidad.kf_antes.denominator,
        ]
        cuerpo["braess_kf_despues"] = [
            sensibilidad.kf_despues.numerator,
            sensibilidad.kf_despues.denominator,
        ]
        cuerpo["braess_kemeny_antes"] = [
            sensibilidad.kemeny_antes.numerator,
            sensibilidad.kemeny_antes.denominator,
        ]
        cuerpo["braess_kemeny_despues"] = [
            sensibilidad.kemeny_despues.numerator,
            sensibilidad.kemeny_despues.denominator,
        ]
        cuerpo["braess_delta_kf"] = [
            sensibilidad.delta_kf.numerator,
            sensibilidad.delta_kf.denominator,
        ]
        cuerpo["braess_delta_kemeny"] = [
            sensibilidad.delta_kemeny.numerator,
            sensibilidad.delta_kemeny.denominator,
        ]
        cuerpo["braess_cierra"] = sensibilidad.braess_cierra
        cuerpo["sensibilidad_kirchhoff_cierra"] = (
            sensibilidad.sensibilidad_cierra
        )
    atribucion = descomposicion.atribucion_energia_kirchhoff
    if atribucion_energia_kirchhoff and atribucion is not None:
        cuerpo["atribucion_componentes"] = [
            list(componente) for componente in atribucion.componentes
        ]
        cuerpo["atribucion_aristas"] = [
            list(arista) for arista in atribucion.aristas
        ]
        cuerpo["atribucion_energias"] = [
            [valor.numerator, valor.denominator]
            for valor in atribucion.energias
        ]
        cuerpo["atribucion_corrientes"] = [
            [valor.numerator, valor.denominator]
            for valor in atribucion.corrientes
        ]
        cuerpo["atribucion_atribuciones"] = [
            [valor.numerator, valor.denominator]
            for valor in atribucion.atribuciones
        ]
        cuerpo["atribucion_sumas"] = [
            [valor.numerator, valor.denominator]
            for valor in atribucion.sumas
        ]
        cuerpo["atribucion_kirchhoff"] = [
            [valor.numerator, valor.denominator]
            for valor in atribucion.kirchhoff
        ]
        cuerpo["atribucion_objetivos"] = [
            [valor.numerator, valor.denominator]
            for valor in atribucion.objetivos
        ]
        cuerpo["atribucion_trazas"] = [
            [valor.numerator, valor.denominator]
            for valor in atribucion.trazas
        ]
        cuerpo["atribucion_corriente_cierra"] = (
            atribucion.corriente_cierra
        )
        cuerpo["atribucion_energia_cierra"] = atribucion.energia_cierra
        cuerpo["atribucion_cierra"] = atribucion.atribucion_cierra
    impedancia = descomposicion.impedancia_multiterminal
    if impedancia_multiterminal and impedancia is not None:
        cuerpo["impedancia_componentes"] = [
            list(componente) for componente in impedancia.componentes
        ]
        cuerpo["impedancia_terminales"] = [
            [list(primera), list(segunda)]
            for primera, segunda in impedancia.terminales
        ]
        cuerpo["impedancia_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in impedancia.resistencias
        ]
        cuerpo["impedancia_conductancias"] = [
            [valor.numerator, valor.denominator]
            for valor in impedancia.conductancias
        ]
        cuerpo["impedancia_pares"] = [
            list(par) for par in impedancia.pares
        ]
        cuerpo["impedancia_directos"] = [
            [valor.numerator, valor.denominator]
            for valor in impedancia.directos
        ]
        cuerpo["impedancia_comparaciones"] = impedancia.comparaciones
        cuerpo["impedancia_singleton_cierra"] = (
            impedancia.singleton_cierra
        )
        cuerpo["impedancia_conductancia_cierra"] = (
            impedancia.conductancia_cierra
        )
        cuerpo["impedancia_rayleigh_cierra"] = (
            impedancia.rayleigh_cierra
        )
        cuerpo["impedancia_cierra"] = impedancia.impedancia_cierra
    cheeger = descomposicion.cheeger_resistivo_corte
    if cheeger_resistivo_corte and cheeger is not None:
        cuerpo["cheeger_componentes"] = [
            list(componente) for componente in cheeger.componentes
        ]
        cuerpo["cheeger_valores"] = [
            [valor.numerator, valor.denominator]
            for valor in cheeger.valores
        ]
        cuerpo["cheeger_conjuntos"] = [
            list(conjunto) for conjunto in cheeger.conjuntos
        ]
        cuerpo["cheeger_componentes_de_corte"] = list(
            cheeger.componentes_de_corte
        )
        cuerpo["cheeger_fronteras"] = list(cheeger.fronteras)
        cuerpo["cheeger_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in cheeger.resistencias
        ]
        cuerpo["cheeger_inferiores"] = [
            [valor.numerator, valor.denominator]
            for valor in cheeger.inferiores
        ]
        cuerpo["cheeger_superiores"] = [
            [valor.numerator, valor.denominator]
            for valor in cheeger.superiores
        ]
        cuerpo["cheeger_sandwich"] = list(cheeger.sandwich)
        cuerpo["cheeger_equipotenciales"] = list(
            cheeger.equipotenciales
        )
        cuerpo["cheeger_cierra"] = cheeger.cheeger_cierra
        cuerpo["cheeger_sandwich_cierra"] = cheeger.sandwich_cierra
        cuerpo["cheeger_equipotencia_cierra"] = (
            cheeger.equipotencia_cierra
        )
    participacion = descomposicion.participacion_biarmonica
    if participacion_biarmonica and participacion is not None:
        cuerpo["participacion_componentes"] = [
            list(componente) for componente in participacion.componentes
        ]
        cuerpo["participacion_aristas"] = [
            list(par) for par in participacion.aristas
        ]
        cuerpo["participacion_valores"] = [
            [valor.numerator, valor.denominator]
            for valor in participacion.participaciones
        ]
        cuerpo["participacion_foster"] = [
            [valor.numerator, valor.denominator]
            for valor in participacion.foster
        ]
        cuerpo["participacion_sumas"] = [
            [valor.numerator, valor.denominator]
            for valor in participacion.sumas
        ]
        cuerpo["participacion_sumas_foster"] = [
            [valor.numerator, valor.denominator]
            for valor in participacion.sumas_foster
        ]
        cuerpo["participacion_numeros_efectivos"] = [
            [valor.numerator, valor.denominator]
            for valor in participacion.numeros_efectivos
        ]
        cuerpo["participacion_concentraciones"] = [
            [valor.numerator, valor.denominator]
            for valor in participacion.concentraciones
        ]
        cuerpo["participacion_variaciones"] = [
            [valor.numerator, valor.denominator]
            for valor in participacion.variaciones
        ]
        cuerpo["participacion_chi_cuadrados"] = [
            [valor.numerator, valor.denominator]
            for valor in participacion.chi_cuadrados
        ]
        cuerpo["participacion_cierra"] = participacion.participacion_cierra
        cuerpo["participacion_foster_cierra"] = (
            participacion.foster_cierra
        )
        cuerpo["participacion_variacion_cierra"] = (
            participacion.variacion_cierra
        )
    divergencia = descomposicion.divergencia_foster_kirchhoff
    if divergencia_foster_kirchhoff and divergencia is not None:
        cuerpo["divergencia_componentes"] = [
            list(componente) for componente in divergencia.componentes
        ]
        cuerpo["divergencia_aristas"] = [
            list(par) for par in divergencia.aristas
        ]
        cuerpo["divergencia_foster"] = [
            [valor.numerator, valor.denominator]
            for valor in divergencia.foster
        ]
        cuerpo["divergencia_uniformes"] = [
            [valor.numerator, valor.denominator]
            for valor in divergencia.uniformes
        ]
        cuerpo["divergencia_sumas"] = [
            [valor.numerator, valor.denominator]
            for valor in divergencia.sumas
        ]
        cuerpo["divergencia_variaciones"] = [
            [valor.numerator, valor.denominator]
            for valor in divergencia.variaciones
        ]
        cuerpo["divergencia_chi_cuadrados"] = [
            [valor.numerator, valor.denominator]
            for valor in divergencia.chi_cuadrados
        ]
        cuerpo["divergencia_desviaciones"] = [
            [valor.numerator, valor.denominator]
            for valor in divergencia.desviaciones
        ]
        cuerpo["divergencia_isotropias"] = list(divergencia.isotropias)
        cuerpo["divergencia_foster_cierra"] = divergencia.foster_cierra
        cuerpo["divergencia_cierra"] = divergencia.divergencia_cierra
        cuerpo["divergencia_isotropia_cierra"] = (
            divergencia.isotropia_cierra
        )
    dualidad = descomposicion.dualidad_platonicas
    if dualidad_platonicas and dualidad is not None:
        cuerpo["dualidad_componentes"] = [
            list(componente) for componente in dualidad.componentes
        ]
        cuerpo["dualidad_vertices"] = list(dualidad.vertices)
        cuerpo["dualidad_aristas"] = list(dualidad.aristas)
        cuerpo["dualidad_betti"] = list(dualidad.betti)
        cuerpo["dualidad_caras"] = list(dualidad.caras)
        cuerpo["dualidad_vertices_duales"] = list(dualidad.vertices_duales)
        cuerpo["dualidad_betti_dual"] = list(dualidad.betti_dual)
        cuerpo["dualidad_reducidos"] = [
            list(reducido) for reducido in dualidad.reducidos
        ]
        cuerpo["dualidad_grados_maximos"] = list(dualidad.grados_maximos)
        cuerpo["dualidad_cheegers"] = [
            [valor.numerator, valor.denominator]
            for valor in dualidad.cheegers
        ]
        cuerpo["dualidad_inferiores"] = [
            [valor.numerator, valor.denominator]
            for valor in dualidad.inferiores
        ]
        cuerpo["dualidad_superiores"] = [
            [valor.numerator, valor.denominator]
            for valor in dualidad.superiores
        ]
        cuerpo["dualidad_testigos"] = [
            [valor.numerator, valor.denominator]
            for valor in dualidad.testigos
        ]
        cuerpo["dualidad_psd"] = list(dualidad.psd)
        cuerpo["dualidad_sandwich"] = list(dualidad.sandwich)
        cuerpo["dualidad_euler_cierra"] = dualidad.euler_cierra
        cuerpo["dualidad_reducido_cierra"] = dualidad.reducido_cierra
        cuerpo["dualidad_psd_cierra"] = dualidad.psd_cierra
        cuerpo["dualidad_sandwich_cierra"] = dualidad.sandwich_cierra
    arboles = descomposicion.arboles_generadores_kirchhoff
    if arboles_generadores_kirchhoff and arboles is not None:
        cuerpo["arboles_componentes"] = [
            list(componente) for componente in arboles.componentes
        ]
        cuerpo["arboles_vertices"] = list(arboles.vertices)
        cuerpo["arboles_aristas"] = list(arboles.aristas)
        cuerpo["arboles_totales"] = list(arboles.totales)
        cuerpo["arboles_aristas_ordenadas"] = [
            list(par) for par in arboles.aristas_ordenadas
        ]
        cuerpo["arboles_aristas_componente"] = list(
            arboles.aristas_componente
        )
        cuerpo["arboles_decomposiciones"] = list(arboles.decomposiciones)
        cuerpo["arboles_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in arboles.resistencias
        ]
        cuerpo["arboles_sumas"] = list(arboles.sumas)
        cuerpo["arboles_esperadas"] = list(arboles.esperadas)
        cuerpo["arboles_puentes"] = list(arboles.puentes)
        cuerpo["arboles_cierra"] = arboles.arboles_cierra
        cuerpo["arboles_decomposicion_cierra"] = (
            arboles.descomposicion_cierra
        )
        cuerpo["arboles_ley_cierra"] = arboles.ley_cierra
        cuerpo["arboles_puente_cierra"] = arboles.puente_cierra
    vieta = descomposicion.invariantes_vieta_espectrales
    if invariantes_vieta_espectrales and vieta is not None:
        cuerpo["vieta_componentes"] = [
            list(componente) for componente in vieta.componentes
        ]
        cuerpo["vieta_vertices"] = list(vieta.vertices)
        cuerpo["vieta_reducidos"] = [
            list(reducido) for reducido in vieta.reducidos
        ]
        cuerpo["vieta_totales"] = list(vieta.totales)
        cuerpo["vieta_productos"] = list(vieta.productos)
        cuerpo["vieta_productos_esperados"] = list(
            vieta.productos_esperados
        )
        cuerpo["vieta_trazas_inversas"] = [
            [valor.numerator, valor.denominator]
            for valor in vieta.trazas_inversas
        ]
        cuerpo["vieta_kemenys"] = [
            [valor.numerator, valor.denominator] for valor in vieta.kemenys
        ]
        cuerpo["vieta_kemenys_directos"] = [
            [valor.numerator, valor.denominator]
            for valor in vieta.kemenys_directos
        ]
        cuerpo["vieta_segundos_momentos"] = [
            [valor.numerator, valor.denominator]
            for valor in vieta.segundos_momentos
        ]
        cuerpo["vieta_segundos_directos"] = [
            [valor.numerator, valor.denominator]
            for valor in vieta.segundos_directos
        ]
        cuerpo["vieta_producto_cierra"] = vieta.producto_cierra
        cuerpo["vieta_traza_cierra"] = vieta.traza_cierra
        cuerpo["vieta_kemeny_cierra"] = vieta.kemeny_cierra
        cuerpo["vieta_momento_cierra"] = vieta.momento_cierra
    resistiva = descomposicion.dualidad_resistiva_planar
    if dualidad_resistiva_planar and resistiva is not None:
        cuerpo["dualidad_resistiva_componentes"] = [
            list(componente) for componente in resistiva.componentes
        ]
        cuerpo["dualidad_resistiva_clases"] = list(resistiva.clases)
        cuerpo["dualidad_resistiva_vertices"] = list(resistiva.vertices)
        cuerpo["dualidad_resistiva_aristas"] = list(resistiva.aristas)
        cuerpo["dualidad_resistiva_totales"] = list(resistiva.totales)
        cuerpo["dualidad_resistiva_aristas_ordenadas"] = [
            list(par) for par in resistiva.aristas_ordenadas
        ]
        cuerpo["dualidad_resistiva_aristas_componente"] = list(
            resistiva.aristas_componente
        )
        cuerpo["dualidad_resistiva_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in resistiva.resistencias
        ]
        cuerpo["dualidad_resistiva_decomposiciones"] = list(
            resistiva.decomposiciones
        )
        cuerpo["dualidad_resistiva_uniformes"] = list(resistiva.uniformes)
        cuerpo["dualidad_resistiva_pares"] = [
            list(par) for par in resistiva.pares
        ]
        cuerpo["dualidad_resistiva_uniformidad_cierra"] = (
            resistiva.uniformidad_cierra
        )
        cuerpo["dualidad_resistiva_decomposicion_cierra"] = (
            resistiva.descomposicion_cierra
        )
        cuerpo["dualidad_resistiva_tau_dual_cierra"] = (
            resistiva.tau_dual_cierra
        )
        cuerpo["dualidad_resistiva_resistencia_dual_cierra"] = (
            resistiva.resistencia_dual_cierra
        )
        cuerpo["dualidad_resistiva_arista_dual_cierra"] = (
            resistiva.arista_dual_cierra
        )
    transferencia = descomposicion.impedancia_transferencia_kirchhoff
    if (
        impedancia_transferencia_kirchhoff
        and transferencia is not None
    ):
        cuerpo["impedancia_transferencia_componentes"] = [
            list(componente) for componente in transferencia.componentes
        ]
        cuerpo["impedancia_transferencia_vertices"] = list(
            transferencia.vertices
        )
        cuerpo["impedancia_transferencia_aristas"] = list(
            transferencia.aristas
        )
        cuerpo["impedancia_transferencia_aristas_ordenadas"] = [
            list(par) for par in transferencia.aristas_ordenadas
        ]
        cuerpo["impedancia_transferencia_aristas_componente"] = list(
            transferencia.aristas_componente
        )
        cuerpo["impedancia_transferencia_totales"] = list(
            transferencia.totales
        )
        cuerpo["impedancia_transferencia_deleciones"] = list(
            transferencia.deleciones
        )
        cuerpo["impedancia_transferencia_contracciones"] = list(
            transferencia.contracciones
        )
        cuerpo["impedancia_transferencia_matriz"] = [
            [valor.numerator, valor.denominator]
            for valor in transferencia.impedancias
        ]
        cuerpo["impedancia_transferencia_trazas_corte"] = list(
            transferencia.trazas_corte
        )
        cuerpo["impedancia_transferencia_ciclos_fundamentales"] = list(
            transferencia.ciclos_fundamentales
        )
        cuerpo["impedancia_transferencia_ortogonalidades"] = list(
            transferencia.ortogonalidades
        )
        cuerpo["impedancia_transferencia_residuos_ciclo"] = list(
            transferencia.residuos_ciclo
        )
        cuerpo["impedancia_transferencia_contraccion_cierra"] = (
            transferencia.contraccion_cierra
        )
        cuerpo["impedancia_transferencia_diagonal_cierra"] = (
            transferencia.diagonal_cierra
        )
        cuerpo["impedancia_transferencia_idempotencia_cierra"] = (
            transferencia.idempotencia_cierra
        )
        cuerpo["impedancia_transferencia_traza_cierra"] = (
            transferencia.traza_cierra
        )
        cuerpo["impedancia_transferencia_ortogonalidad_cierra"] = (
            transferencia.ortogonalidad_cierra
        )
    newton = descomposicion.momentos_newton_girard
    if momentos_newton_girard and newton is not None:
        cuerpo["newton_girard_componentes"] = [
            list(componente) for componente in newton.componentes
        ]
        cuerpo["newton_girard_vertices"] = list(newton.vertices)
        cuerpo["newton_girard_reducidos"] = [
            list(reducido) for reducido in newton.reducidos
        ]
        cuerpo["newton_girard_potencias"] = [
            list(potencias) for potencias in newton.potencias
        ]
        cuerpo["newton_girard_potencias_directas"] = [
            list(potencias) for potencias in newton.potencias_directas
        ]
        cuerpo["newton_girard_trazas_inversas"] = [
            [valor.numerator, valor.denominator]
            for valor in newton.trazas_inversas
        ]
        cuerpo["newton_girard_productos_isotropia"] = [
            [valor.numerator, valor.denominator]
            for valor in newton.productos_isotropia
        ]
        cuerpo["newton_girard_cotas"] = list(newton.cotas)
        cuerpo["newton_girard_isotropias"] = list(newton.isotropias)
        cuerpo["newton_girard_igualdades"] = list(newton.igualdades)
        cuerpo["newton_girard_completos"] = list(newton.completos)
        cuerpo["newton_girard_newton_cierra"] = newton.newton_cierra
        cuerpo["newton_girard_isotropia_cierra"] = newton.isotropia_cierra
        cuerpo["newton_girard_igualdad_cierra"] = newton.igualdad_cierra
    euler = descomposicion.euler_resistivo_platonicos
    if euler_resistivo_platonicos and euler is not None:
        cuerpo["euler_resistivo_componentes"] = [
            list(componente) for componente in euler.componentes
        ]
        cuerpo["euler_resistivo_clases"] = list(euler.clases)
        cuerpo["euler_resistivo_pares"] = [
            list(par) for par in euler.pares
        ]
        cuerpo["euler_resistivo_vertices"] = list(euler.vertices)
        cuerpo["euler_resistivo_aristas"] = list(euler.aristas)
        cuerpo["euler_resistivo_caras"] = list(euler.caras)
        cuerpo["euler_resistivo_totales"] = list(euler.totales)
        cuerpo["euler_resistivo_resistencias"] = [
            [valor.numerator, valor.denominator]
            for valor in euler.resistencias
        ]
        cuerpo["euler_resistivo_sumas_resistencia"] = [
            [valor.numerator, valor.denominator]
            for valor in euler.sumas_resistencia
        ]
        cuerpo["euler_resistivo_lados"] = list(euler.lados)
        cuerpo["euler_resistivo_euler"] = list(euler.euler)
        cuerpo["euler_resistivo_trazas_inversas"] = [
            [valor.numerator, valor.denominator]
            for valor in euler.trazas_inversas
        ]
        cuerpo["euler_resistivo_kemenys"] = [
            [valor.numerator, valor.denominator]
            for valor in euler.kemenys
        ]
        cuerpo["euler_resistivo_euler_cierra"] = euler.euler_cierra
        cuerpo["euler_resistivo_resistencia_dual_cierra"] = (
            euler.resistencia_dual_cierra
        )
        cuerpo["euler_resistivo_platonicas_cierra"] = (
            euler.platonicas_cierra
        )
        cuerpo["euler_resistivo_kemeny_cierra"] = euler.kemeny_cierra
    espectro = descomposicion.espectro_gram
    if espectro is None:
        return cuerpo
    if espectro_gram:
        cuerpo["polinomio_caracteristico_gram"] = list(
            espectro.polinomio_caracteristico
        )
        cuerpo["traza_gram"] = espectro.traza
        cuerpo["determinante_gram"] = espectro.determinante
        cuerpo["rango_gram"] = espectro.rango
        cuerpo["norma_frobenius_gram"] = espectro.norma_frobenius
    if congruencia_gram:
        cuerpo["menores_principales_gram"] = list(
            espectro.menores_principales
        )
        cuerpo["pivotes_congruencia_gram"] = [
            [pivote.numerator, pivote.denominator]
            for pivote in espectro.pivotes_congruencia
        ]
        cuerpo["inercia_positiva_gram"] = espectro.inercia_positiva
        cuerpo["inercia_negativa_gram"] = espectro.inercia_negativa
        cuerpo["inercia_cero_gram"] = espectro.inercia_cero
    if smith_gram:
        cuerpo["invariantes_smith_gram"] = list(
            espectro.invariantes_smith
        )
        cuerpo["rango_gram_f2"] = espectro.rango_f2
        cuerpo["deficit_f2_gram"] = espectro.deficit_f2
        cuerpo["valuacion_2_gram"] = espectro.valuacion_2
    return cuerpo


def _detalle_celda_dict(detalle: DetalleCelda) -> Dict[str, object]:
    """Serializa el costo exacto de una celda de la malla (anillo 18b)."""

    return {
        "capacidad": detalle.capacidad,
        "balance": detalle.balance,
        "estado": detalle.estado,
        "costo_racional": (
            None
            if detalle.costo_racional is None
            else [
                detalle.costo_racional.numerator,
                detalle.costo_racional.denominator,
            ]
        ),
        "costo_entero": detalle.costo_entero,
        "brecha_celda": (
            None
            if detalle.brecha_celda is None
            else [
                detalle.brecha_celda.numerator,
                detalle.brecha_celda.denominator,
            ]
        ),
        "testigo_x": list(detalle.testigo_x),
        "residuo": list(detalle.residuo),
        "obstruccion_local": list(detalle.obstruccion_local),
    }


def _estabilidad_capacidad_balance_dict(
    estabilidad: EstabilidadCapacidadBalance,
) -> Dict[str, object]:
    """Serializa la malla exacta de capacidad y balance (17b)."""

    cuerpo: Dict[str, object] = {
        "vertices": list(estabilidad.vertices),
        "sku": estabilidad.sku,
        "unidad": estabilidad.unidad,
        "bordes": list(estabilidad.bordes),
        "vertice": estabilidad.vertice,
        "borde": estabilidad.borde,
        "delta_balance": estabilidad.delta_balance,
        "delta_capacidad": estabilidad.delta_capacidad,
        "limite_balance": estabilidad.limite_balance,
        "limite_capacidad": estabilidad.limite_capacidad,
        "radio_balance": estabilidad.radio_balance,
        "radio_capacidad": estabilidad.radio_capacidad,
        "radio_balance_seguro": estabilidad.radio_balance_seguro,
        "radio_capacidad_seguro": estabilidad.radio_capacidad_seguro,
        "seguro": estabilidad.seguro,
        "celdas_racionales": estabilidad.celdas_racionales,
        "celdas_enteras": estabilidad.celdas_enteras,
        "interferencias_reticulares": [
            list(celda) for celda in estabilidad.interferencias_reticulares
        ],
        "motivo": estabilidad.motivo,
    }
    if estabilidad.detalle_celdas:
        cuerpo["detalle_celdas"] = [
            _detalle_celda_dict(detalle) for detalle in estabilidad.detalle_celdas
        ]
    if estabilidad.geometria is not None:
        geometria = estabilidad.geometria
        cuerpo["geometria_malla"] = {
            "monotonia_capacidad": geometria.monotonia_capacidad,
            "monotonia_balance": geometria.monotonia_balance,
            "choques_superaditivos": [
                list(choque) for choque in geometria.choques_superaditivos
            ],
            "frontera_pareto_entera": [
                [
                    costo_entero,
                    [costo_racional.numerator, costo_racional.denominator],
                ]
                for costo_entero, costo_racional in geometria.frontera_pareto_entera
            ],
        }
    if estabilidad.energia is not None:
        energia = estabilidad.energia
        cuerpo["energia_malla"] = {
            "curvatura_acumulada": energia.curvatura_acumulada,
            "borde_telescopico": energia.borde_telescopico,
            "identidad_telescopica": energia.identidad_telescopica,
            "excedente_marginal": energia.excedente_marginal,
            "deficit_marginal": energia.deficit_marginal,
            "excedente_neto": energia.excedente_neto,
            "celdas_envolvente_pareto": [
                list(celda) for celda in energia.celdas_envolvente_pareto
            ],
            "excedente_pareto_vs_caja": energia.excedente_pareto_vs_caja,
        }
    if estabilidad.regimen is not None:
        regimen = estabilidad.regimen
        cuerpo["regimen_malla"] = {
            "regimen_curvatura": regimen.regimen_curvatura,
            "flujo_superaditivo": regimen.flujo_superaditivo,
            "flujo_subaditivo": regimen.flujo_subaditivo,
            "saltos_frontera_pareto": [
                list(salto) for salto in regimen.saltos_frontera_pareto
            ],
        }
    return cuerpo


def _margen_entero_dict(margen: MargenEntero) -> Dict[str, object]:
    """Serializa el margen entero de una capacidad compartida."""

    return {
        "vertices": list(margen.vertices),
        "sku": margen.sku,
        "unidad": margen.unidad,
        "bordes": list(margen.bordes),
        "etiqueta": margen.etiqueta,
        "margen_entero_minimo": margen.margen_entero_minimo,
        "testigo": list(margen.testigo),
    }


def _analisis_cortes(
    etapas: Sequence[ReciboDag], flujo_tipado: Optional[FlujoTipado]
) -> Tuple[
    Tuple[CorteConFuga, ...],
    Tuple[ObstruccionDePositividad, ...],
    Tuple[FlujoDeducido, ...],
    Tuple[IntervaloFlujoCiego, ...],
    Tuple[AristaNoAcotada, ...],
    Tuple[ObstruccionDeIntegridad, ...],
    Tuple[ObstruccionDeCapacidad, ...],
    Tuple[TestigoFarkas, ...],
    Tuple[TestigoGomory, ...],
    Tuple[CascoEntero, ...],
    Tuple[BrechaIntegralidad, ...],
    Tuple[ReparacionEntera, ...],
    Tuple[MargenEntero, ...],
    Tuple[RadioEstabilidad, ...],
    Tuple[EstabilidadBidireccional, ...],
    Tuple[EstabilidadCapacidadBalance, ...],
    Tuple[DescomposicionMobius, ...],
]:
    """Contrae los cortes ciegos y decide que se puede deducir de ellos.

    Un corte ciego es una componente de vertices interiores unidos por aristas
    que ninguna partida mide. Para cada fibra `(sku, unidad)` que aparece en el
    borde medido de la componente:

    - si **todo** el borde esta medido, el residual agregado se publica como
      `corte_con_fuga` cuando no es cero (9a);
    - si queda borde sin medir, se resuelve `M x = b`, `x >= 0` por vertice. Un
      sistema infactible es una `obstruccion_de_positividad`; una variable con
      minimo igual a maximo es un `flujo_deducido` (9b); una variable acotada
      con piso positivo es un `intervalo_flujo_ciego` y una con techo infinito
      es una `arista_no_acotada` (10a);
    - si el SKU declara una conversion a una unidad mayor, los bordes ciegos se
      denominan en esa unidad y aportan `g` por unidad al balance terminal. Un
      termino que no es multiplo de `g` no puede cerrarse con unidades enteras:
      `obstruccion_de_integridad` (10b/10c), aunque el sistema sea racionalmente
      factible.

    Los vertices de una componente con solo aristas ciegas internas no se
    mezclan con las fugas nodales del anillo 8: esas ya las mide
    `_fugas_nodales` cuando todas las aristas incidentes tienen la fibra.
    """

    if flujo_tipado is None:
        return (), (), (), (), (), (), (), (), (), (), (), (), (), (), (), (), ()
    granularidades = _granularidad_de_conversiones(flujo_tipado.conversiones)
    empaques = {
        (empaque.etiqueta, empaque.sku, empaque.unidad): empaque.factor_entero
        for empaque in flujo_tipado.empaques
    }
    capacidades = {
        (capacidad.etiqueta, capacidad.sku, capacidad.unidad): (
            capacidad.capacidad_minima,
            capacidad.capacidad_maxima,
        )
        for capacidad in flujo_tipado.capacidades
    }
    aristas = _aristas_de_red(etapas)
    arista_por_etiqueta = {
        etiqueta: (origen, destino) for etiqueta, origen, destino in aristas
    }
    etiquetas_medidas = set(flujo_tipado.etiquetas)
    partidas = {(partida.etiqueta, partida.tipo): partida for partida in flujo_tipado.partidas}
    ponderaciones_por_vertice = {
        ponderacion.etiqueta: ponderacion.peso
        for ponderacion in flujo_tipado.ponderaciones
    }
    perturbaciones_declaradas = tuple(flujo_tipado.perturbaciones)
    por_etiqueta: Dict[str, List[PartidaTipada]] = {}
    for partida in flujo_tipado.partidas:
        por_etiqueta.setdefault(partida.etiqueta, []).append(partida)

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

    cortes: List[CorteConFuga] = []
    obstrucciones: List[ObstruccionDePositividad] = []
    deducidos: List[FlujoDeducido] = []
    intervalos: List[IntervaloFlujoCiego] = []
    no_acotadas: List[AristaNoAcotada] = []
    integridad: List[ObstruccionDeIntegridad] = []
    capacidad: List[ObstruccionDeCapacidad] = []
    testigos: List[TestigoFarkas] = []
    testigos_gomory: List[TestigoGomory] = []
    cascos: List[CascoEntero] = []
    brechas: List[BrechaIntegralidad] = []
    reparaciones: List[ReparacionEntera] = []
    margenes: List[MargenEntero] = []
    radios: List[RadioEstabilidad] = []
    estabilidades: List[EstabilidadBidireccional] = []
    estabilidades_capacidad: List[EstabilidadCapacidadBalance] = []
    descomposiciones: List[DescomposicionMobius] = []

    for miembros in grupos.values():
        vertices = tuple(sorted(miembros))
        dentro = set(vertices)
        incidentes = [
            etiqueta
            for etiqueta, origen, destino in aristas
            if origen in dentro or destino in dentro
        ]
        ciegas = [
            etiqueta for etiqueta in incidentes if etiqueta not in etiquetas_medidas
        ]
        if not ciegas:
            continue
        frontera = [
            etiqueta
            for etiqueta, origen, destino in aristas
            if (origen in dentro) != (destino in dentro)
        ]
        tipos = sorted(
            {
                partida.tipo
                for etiqueta in incidentes
                if etiqueta in etiquetas_medidas
                for partida in por_etiqueta.get(etiqueta, ())
            }
        )
        for tipo in tipos:
            bordes_medidos = [
                etiqueta
                for etiqueta in frontera
                if (etiqueta, tipo) in partidas
            ]
            if len(bordes_medidos) == len(frontera):
                residual = 0
                for etiqueta in frontera:
                    partida = partidas[(etiqueta, tipo)]
                    _origen, destino = arista_por_etiqueta[etiqueta]
                    if destino in dentro:
                        residual += partida.cantidad_entregada
                    else:
                        residual -= partida.cantidad_declarada
                if residual != 0:
                    cortes.append(
                        CorteConFuga(
                            vertices=vertices,
                            sku=tipo[0],
                            unidad=tipo[1],
                            residual=residual,
                            frontera=tuple(frontera),
                        )
                    )
                continue

            variables = [
                etiqueta
                for etiqueta in incidentes
                if (etiqueta, tipo) not in partidas
            ]
            factores = [
                empaques.get(
                    (etiqueta, tipo[0], tipo[1]),
                    granularidades.get(tipo[0], 1),
                )
                for etiqueta in variables
            ]
            # Anillo 13: capacidades que ligan varios bordes de la misma fibra.
            # Solo aplican cuando todos sus bordes son ciegos en este corte; una
            # restriccion que toca un borde medido no se puede evaluar aqui.
            indice_de_borde = {
                etiqueta: posicion for posicion, etiqueta in enumerate(variables)
            }
            compartidas_alineadas: List[Tuple[Tuple[int, ...], int, str]] = []
            for restriccion in flujo_tipado.restricciones_compartidas:
                if (restriccion.sku, restriccion.unidad) != tipo:
                    continue
                if any(
                    borde not in indice_de_borde for borde in restriccion.bordes
                ):
                    continue
                fila = [0] * len(variables)
                for borde, coeficiente in zip(
                    restriccion.bordes, restriccion.coeficientes
                ):
                    fila[indice_de_borde[borde]] += int(coeficiente)
                compartidas_alineadas.append(
                    (tuple(fila), int(restriccion.capacidad), restriccion.etiqueta)
                )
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
                    partida = partidas.get((etiqueta, tipo))
                    if partida is None:
                        continue
                    origen, destino = arista_por_etiqueta[etiqueta]
                    if destino == vertice:
                        derecho += partida.cantidad_entregada
                    if origen == vertice:
                        derecho -= partida.cantidad_declarada
                terminos.append(derecho)

            matriz_lp = [
                [
                    coeficiente * factor
                    for coeficiente, factor in zip(fila, factores)
                ]
                for fila in matriz
            ]
            declaradas = [
                capacidades.get((etiqueta, tipo[0], tipo[1]))
                for etiqueta in variables
            ]
            inferiores: List[int] = [
                int(declarada[0]) if declarada is not None else 0
                for declarada in declaradas
            ]
            superiores: List[Optional[int]] = [
                declarada[1] if declarada is not None else None
                for declarada in declaradas
            ]
            cotas: List[Optional[Fraction]] = [
                None if techo is None else Fraction(techo) for techo in superiores
            ]
            hay_cotas = any(
                piso > 0 or techo is not None
                for piso, techo in zip(inferiores, superiores)
            )
            estado_libre, _valor, _solucion = _lp_max(
                matriz_lp, terminos, [0] * len(variables)
            )
            if estado_libre == "infactible":
                obstrucciones.append(
                    ObstruccionDePositividad(
                        vertices=vertices,
                        sku=tipo[0],
                        unidad=tipo[1],
                        bordes=tuple(variables),
                        delta_agregado=sum(terminos),
                    )
                )
                testigo = _farkas(matriz_lp, terminos)
                if testigo is not None:
                    testigos.append(
                        TestigoFarkas(
                            vertices=vertices,
                            sku=tipo[0],
                            unidad=tipo[1],
                            bordes=tuple(variables),
                            y=testigo[0],
                            motivo="positividad",
                        )
                    )
                continue
            if estado_libre != "optimo":  # pragma: no cover - objetivo cero acotado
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
                    exceso_entero = -(
                        -exceso.numerator // exceso.denominator
                    )
                capacidad_total = sum(
                    int(cota) for cota in cotas if cota is not None
                )
                capacidad.append(
                    ObstruccionDeCapacidad(
                        vertices=vertices,
                        sku=tipo[0],
                        unidad=tipo[1],
                        bordes=tuple(variables),
                        capacidad_total=capacidad_total,
                        exceso=exceso_entero,
                    )
                )
                testigo = _farkas(matriz_lp, terminos, cotas, inferiores)
                if testigo is not None:
                    testigos.append(
                        TestigoFarkas(
                            vertices=vertices,
                            sku=tipo[0],
                            unidad=tipo[1],
                            bordes=tuple(variables),
                            y=testigo[0],
                            beta=testigo[1],
                            alpha=testigo[2],
                            motivo="capacidad",
                        )
                    )
                continue
            if estado != "optimo":  # pragma: no cover - objetivo cero acotado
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
                    divisor = gcd(divisor, factor)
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
                    ObstruccionDeIntegridad(
                        vertices=vertices,
                        sku=tipo[0],
                        unidad=tipo[1],
                        bordes=tuple(variables),
                        granularidad=granularidades.get(tipo[0], 1),
                        residuos=tuple(residuos),
                        delta_agregado=sum(terminos),
                    )
                )
                posicion = posicion_de_vertice[residuos[0][0]]
                testigos_gomory.append(
                    _testigo_gomory_de_fila(
                        vertices,
                        tipo[0],
                        tipo[1],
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
                    ObstruccionDeIntegridad(
                        vertices=(vertice,),
                        sku=tipo[0],
                        unidad=tipo[1],
                        bordes=tuple(variables),
                        granularidad=divisor or 1,
                        residuos=(),
                        delta_agregado=terminos[vertices.index(vertice)],
                        motivo="frobenius_no_representable",
                        objetivo=objetivo,
                        empaques=empaques_fila,
                    )
                )
                posicion = posicion_de_vertice[vertice]
                testigos_gomory.append(
                    _testigo_gomory_de_fila(
                        (vertice,),
                        tipo[0],
                        tipo[1],
                        variables,
                        matriz_lp[posicion],
                        terminos[posicion],
                        inferiores,
                        superiores,
                        "frobenius_no_representable",
                    )
                )

            # Anillo 12: proyeccion entera exacta por vertice. Cada fila se
            # resuelve por caminos de sumas acotadas; la interseccion de los
            # rangos de todas las filas sigue siendo una relajacion segura.
            proyecciones: List[
                Optional[Tuple[str, Optional[List[Tuple[int, Optional[int]]]]]]
            ] = [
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
                    ObstruccionDeIntegridad(
                        vertices=vertices,
                        sku=tipo[0],
                        unidad=tipo[1],
                        bordes=tuple(variables),
                        granularidad=granularidades.get(tipo[0], 1),
                        residuos=(),
                        delta_agregado=sum(terminos),
                        motivo="mochila_acotada_infactible",
                        objetivo=abs(terminos[fila_mochila]),
                        empaques=tuple(zip(variables, factores)),
                        cotas=tuple(
                            (variables[indice], inferiores[indice], superiores[indice])
                            for indice in range(len(variables))
                        ),
                    )
                )
                testigos_gomory.append(
                    _testigo_gomory_de_fila(
                        vertices,
                        tipo[0],
                        tipo[1],
                        variables,
                        matriz_lp[fila_mochila],
                        terminos[fila_mochila],
                        inferiores,
                        superiores,
                        "mochila_acotada_infactible",
                    )
                )
                # 14c: ningun entero satisface la fila. En vez de callar, se
                # publica el punto entero de la caja mas barato de corregir y
                # el residuo que deja en cada fila de la igualdad. 15a: si el
                # flujo pondera vertices, el barrido minimiza la distancia
                # ponderada y publica el certificado de minimalidad.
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
                    ponderaciones_publicadas: Tuple[Tuple[str, int], ...] = ()
                    certificado: Optional[CertificadoMinimalidad] = None
                    if pesos_de_filas is not None:
                        ponderaciones_publicadas = tuple(
                            zip(vertices, pesos_de_filas)
                        )
                        certificado = _certificado_minimalidad(
                            matriz_lp,
                            terminos,
                            inferiores,
                            superiores,
                            pesos_de_filas,
                            reparacion[0],
                            reparacion[1],
                            dual=flujo_tipado.dual_entero,
                            dual_cg=flujo_tipado.dual_cg,
                            dualidad_fuerte=flujo_tipado.dualidad_fuerte,
                            dualidad_fuerte_rango2=flujo_tipado.dualidad_fuerte_rango2,
                            rango_cg_minimal=flujo_tipado.rango_cg_minimal,
                            descomposicion_brecha_cg=(
                                flujo_tipado.descomposicion_brecha_cg
                            ),
                        )
                    reparaciones.append(
                        ReparacionEntera(
                            vertices=vertices,
                            sku=tipo[0],
                            unidad=tipo[1],
                            bordes=tuple(variables),
                            distancia_l1_minima=reparacion[0],
                            testigo_x=reparacion[1],
                            residuo_filas=reparacion[2],
                            ponderaciones=ponderaciones_publicadas,
                            certificado=certificado,
                        )
                    )

            # 15b: radio direccional de estabilidad. Solo se publica si el
            # flujo declara perturbaciones y el vertice pertenece al corte.
            # Es opt-in: sin perturbaciones el cuerpo no cambia. Se calcula
            # antes del corte por mochila: un corte que ya nace roto tiene
            # radio cero y su motivo importa.
            for perturbacion in perturbaciones_declaradas:
                if perturbacion.vertice not in vertices:
                    continue
                indice_vertice = vertices.index(perturbacion.vertice)
                radio = _radio_estabilidad(
                    matriz_lp,
                    terminos,
                    inferiores,
                    superiores,
                    indice_vertice,
                    perturbacion.direccion,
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
                    RadioEstabilidad(
                        vertices=vertices,
                        sku=tipo[0],
                        unidad=tipo[1],
                        bordes=tuple(variables),
                        vertice=perturbacion.vertice,
                        direccion=perturbacion.direccion,
                        radio=paso_estable,
                        estable=estable,
                        punto_estable=punto_estable,
                        ruptura=ruptura,
                        motivo=motivo,
                        distancia_ruptura=distancia_ruptura,
                        testigo_ruptura=testigo_ruptura,
                        residuo_ruptura=residuo_ruptura,
                    )
                )

            # 16b: dos perturbaciones evaluadas a la vez. La interferencia
            # firmada solo se publica si el flujo declara el par; sin el, el
            # cuerpo del anillo 15 conserva su forma byte a byte.
            for acoplada in flujo_tipado.perturbaciones_acopladas:
                primera = acoplada.primera
                segunda = acoplada.segunda
                if primera.vertice not in vertices or segunda.vertice not in vertices:
                    continue
                radio = _radio_bidireccional(
                    matriz_lp,
                    terminos,
                    inferiores,
                    superiores,
                    (
                        vertices.index(primera.vertice),
                        primera.direccion,
                    ),
                    (
                        vertices.index(segunda.vertice),
                        segunda.direccion,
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
                    EstabilidadBidireccional(
                        vertices=vertices,
                        sku=tipo[0],
                        unidad=tipo[1],
                        bordes=tuple(variables),
                        primera_vertice=primera.vertice,
                        primera_direccion=primera.direccion,
                        segunda_vertice=segunda.vertice,
                        segunda_direccion=segunda.direccion,
                        radio_primera=radio_primera,
                        radio_segunda=radio_segunda,
                        radio_diagonal=radio_diagonal,
                        interferencia=interferencia,
                        punto_diagonal=punto_diagonal,
                        ruptura_diagonal=ruptura_diagonal,
                        motivo=motivo_diagonal,
                        distancia_diagonal=distancia_diagonal,
                        testigo_diagonal=testigo_diagonal,
                        residuo_diagonal=residuo_diagonal,
                    )
                )

            # 17b: perturbacion conjunta de capacidad y balance. La malla
            # separa las celdas racionalmente factibles de las enteras y
            # publica la caja segura maximal. Opt-in: sin declaracion el
            # cuerpo del anillo 16 no cambia.
            for conjunta in flujo_tipado.perturbaciones_capacidad_balance:
                if (
                    conjunta.vertice not in vertices
                    or conjunta.borde not in variables
                ):
                    continue
                radio_conjunto = _radio_capacidad_balance(
                    matriz_lp,
                    terminos,
                    inferiores,
                    superiores,
                    vertices.index(conjunta.vertice),
                    conjunta.delta_balance,
                    variables.index(conjunta.borde),
                    conjunta.delta_capacidad,
                    limite_balance=conjunta.limite_balance,
                    limite_capacidad=conjunta.limite_capacidad,
                    detalle_celdas=conjunta.detalle_celdas,
                    geometria_malla=conjunta.geometria_malla,
                    energia_malla=conjunta.energia_malla,
                    regimen_malla=conjunta.regimen_malla,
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
                estabilidades_capacidad.append(
                    EstabilidadCapacidadBalance(
                        vertices=vertices,
                        sku=tipo[0],
                        unidad=tipo[1],
                        bordes=tuple(variables),
                        vertice=conjunta.vertice,
                        borde=conjunta.borde,
                        delta_balance=conjunta.delta_balance,
                        delta_capacidad=conjunta.delta_capacidad,
                        limite_balance=conjunta.limite_balance,
                        limite_capacidad=conjunta.limite_capacidad,
                        radio_balance=radio_balance,
                        radio_capacidad=radio_capacidad,
                        radio_balance_seguro=radio_balance_seguro,
                        radio_capacidad_seguro=radio_capacidad_seguro,
                        seguro=seguro,
                        celdas_racionales=celdas_racionales,
                        celdas_enteras=celdas_enteras,
                        interferencias_reticulares=interferencias,
                        motivo=motivo_malla,
                        detalle_celdas=detalle_malla,
                        geometria=geometria_malla,
                        energia=energia_malla,
                        regimen=regimen_malla,
                    )
                )

            # 18c: descomposicion de Mobius del defecto de las perturbaciones
            # declaradas. Solo se publica con tres o cuatro modulos en el
            # corte; con otra cardinalidad la transformada no aplica. Es
            # opt-in: sin la bandera el cuerpo del anillo 17 no cambia.
            if flujo_tipado.descomposicion_mobius:
                modulos = tuple(
                    sorted(
                        (
                            (perturbacion.vertice, perturbacion.direccion)
                            for perturbacion in perturbaciones_declaradas
                            if perturbacion.vertice in vertices
                        ),
                        key=lambda modulo: (modulo[0], modulo[1]),
                    )
                )
                if len(modulos) in (3, 4):
                    acopladas = tuple(
                        (
                            (acoplada.primera.vertice, acoplada.primera.direccion),
                            (acoplada.segunda.vertice, acoplada.segunda.direccion),
                        )
                        for acoplada in flujo_tipado.perturbaciones_acopladas
                    )
                    descomposicion = _descomposicion_mobius_de_corte(
                        matriz_lp,
                        terminos,
                        inferiores,
                        superiores,
                        vertices,
                        tipo[0],
                        tipo[1],
                        variables,
                        modulos,
                        acopladas,
                        con_gram=flujo_tipado.gram_ciclos,
                        con_espectro=flujo_tipado.espectro_gram,
                        con_congruencia=flujo_tipado.congruencia_gram,
                        con_smith=flujo_tipado.smith_gram,
                        con_orientado=flujo_tipado.gram_orientado,
                        con_hodge=flujo_tipado.hodge_ciclos,
                        con_cotas=flujo_tipado.cotas_espectrales_gram,
                        con_helmholtz=flujo_tipado.hodge_helmholtz,
                        con_proyector=flujo_tipado.proyector_hodge_foster,
                        con_potencias=flujo_tipado.cotas_potencia_gram,
                        con_laplaciano=flujo_tipado.laplaciano_foster_global,
                        con_cirugia=flujo_tipado.cirugia_kirchhoff,
                        con_dualidad=flujo_tipado.dualidad_matrix_tree,
                        con_zeta_espectral=(
                            flujo_tipado.zeta_espectral_laplaciano
                        ),
                        con_ihara=flujo_tipado.zeta_ihara_bass,
                        con_ricci=flujo_tipado.curvatura_ricci_forman,
                        con_hashimoto=flujo_tipado.operador_hashimoto,
                        con_formula=flujo_tipado.formula_explicita_ihara,
                        con_gauss=flujo_tipado.gauss_bonnet_2d,
                        con_geodesicas=(
                            flujo_tipado.geodesicas_primas_ihara
                        ),
                        con_funcional=(
                            flujo_tipado.ecuacion_funcional_ihara
                        ),
                        con_hodge_simplicial=(
                            flujo_tipado.hodge_simplicial_2d
                        ),
                        con_energia_tellegen=(
                            flujo_tipado.energia_dirichlet_tellegen
                        ),
                        con_capacidad_corte=(
                            flujo_tipado.capacidad_corte_energia
                        ),
                        con_autonomia_cheeger=(
                            flujo_tipado.autonomia_cheeger_modular
                        ),
                        con_sensibilidad_enlace=(
                            flujo_tipado.sensibilidad_energetica_enlace
                        ),
                        con_centralidad_informacion=(
                            flujo_tipado.centralidad_informacion_red
                        ),
                        con_particion_autonoma=(
                            flujo_tipado.particion_autonomia_dual
                        ),
                        con_distribucion_lodf=(
                            flujo_tipado.distribucion_contingencia_lodf
                        ),
                        con_metrica_biarmonica=(
                            flujo_tipado.metrica_biarmonica_red
                        ),
                        con_amortiguamiento=(
                            flujo_tipado.amortiguamiento_capacitivo_red
                        ),
                        con_contingencia_doble=(
                            flujo_tipado.contingencia_doble_woodbury
                        ),
                        con_curvatura_resistencia=(
                            flujo_tipado.curvatura_resistencia_devriendt
                        ),
                        con_momentos_espectrales=(
                            flujo_tipado.momentos_espectrales_superiores
                        ),
                        con_metrica_resistencia=(
                            flujo_tipado.metrica_resistencia_foster
                        ),
                        con_tiempos_impacto=(
                            flujo_tipado.tiempos_impacto_kemeny
                        ),
                        con_sensibilidad_braess=(
                            flujo_tipado.sensibilidad_kirchhoff_braess
                        ),
                        con_atribucion_energia=(
                            flujo_tipado.atribucion_energia_kirchhoff
                        ),
                        con_impedancia_multiterminal=(
                            flujo_tipado.impedancia_multiterminal
                        ),
                        con_cheeger_resistivo=(
                            flujo_tipado.cheeger_resistivo_corte
                        ),
                        con_participacion_biarmonica=(
                            flujo_tipado.participacion_biarmonica
                        ),
                        con_divergencia_foster=(
                            flujo_tipado.divergencia_foster_kirchhoff
                        ),
                        con_dualidad_platonicas=(
                            flujo_tipado.dualidad_platonicas
                        ),
                        con_arboles_generadores=(
                            flujo_tipado.arboles_generadores_kirchhoff
                        ),
                        con_vieta=(
                            flujo_tipado.invariantes_vieta_espectrales
                        ),
                        con_dualidad_resistiva=(
                            flujo_tipado.dualidad_resistiva_planar
                        ),
                        con_impedancia_transferencia=(
                            flujo_tipado.impedancia_transferencia_kirchhoff
                        ),
                        con_momentos_newton=(
                            flujo_tipado.momentos_newton_girard
                        ),
                        con_euler_resistivo=(
                            flujo_tipado.euler_resistivo_platonicos
                        ),
                    )
                    if descomposicion is not None:
                        descomposiciones.append(descomposicion)

            if fila_mochila is not None:
                continue

            # ------------------------------------------------------------------
            # Anillo 13: reticulo acoplado, casco entero y capacidades
            # compartidas. Solo se intenta cuando las comprobaciones de fila no
            # hallaron nada; asi un recibo de los anillos 5 a 12 conserva su
            # cuerpo byte a byte cuando ninguna condicion nueva se dispara.
            # ------------------------------------------------------------------
            if not residuos and not frobenius:
                # 13c: una capacidad compartida liga varios bordes. Puede hacer
                # el corte racionalmente infactible o, siendo factible, dejar
                # una congruencia entera que la relajacion no ve.
                if compartidas_alineadas:
                    restricciones_del_tipo = tuple(
                        restriccion
                        for restriccion in flujo_tipado.restricciones_compartidas
                        if (restriccion.sku, restriccion.unidad) == tipo
                        and all(
                            borde in indice_de_borde
                            for borde in restriccion.bordes
                        )
                    )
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
                            ObstruccionDeIntegridad(
                                vertices=vertices,
                                sku=tipo[0],
                                unidad=tipo[1],
                                bordes=tuple(variables),
                                granularidad=granularidades.get(tipo[0], 1),
                                residuos=(),
                                delta_agregado=sum(terminos),
                                motivo="restriccion_compartida_infactible",
                                restriccion=compartidas_alineadas[0][2],
                            )
                        )
                        if testigo is not None:
                            testigos.append(
                                TestigoFarkas(
                                    vertices=vertices,
                                    sku=tipo[0],
                                    unidad=tipo[1],
                                    bordes=tuple(variables),
                                    y=testigo[0],
                                    beta=testigo[1],
                                    alpha=testigo[2],
                                    gamma=testigo[3],
                                    motivo="restriccion_compartida",
                                )
                            )
                        continue
                    certificado = _certificado_compartido(
                        matriz_lp,
                        terminos,
                        restricciones_del_tipo,
                        variables,
                        inferiores,
                        superiores,
                    )
                    if certificado is not None:
                        (
                            combinacion,
                            etiqueta_compartida,
                            _indice,
                            residual,
                            termino,
                            modulo,
                            residuo,
                        ) = certificado
                        integridad.append(
                            ObstruccionDeIntegridad(
                                vertices=vertices,
                                sku=tipo[0],
                                unidad=tipo[1],
                                bordes=tuple(variables),
                                granularidad=granularidades.get(tipo[0], 1),
                                residuos=(),
                                delta_agregado=sum(terminos),
                                motivo="restriccion_compartida_infactible",
                                combinacion=combinacion,
                                restriccion=etiqueta_compartida,
                            )
                        )
                        testigos_gomory.append(
                            TestigoGomory(
                                vertices=vertices,
                                sku=tipo[0],
                                unidad=tipo[1],
                                bordes=tuple(variables),
                                motivo="restriccion_compartida_infactible",
                                variable="",
                                coeficientes=tuple(residual),
                                termino=termino,
                                modulo=modulo,
                                residuo=residuo,
                                inferiores=tuple(int(valor) for valor in inferiores),
                                superiores=tuple(superiores),
                            )
                        )
                        continue

                # 13a: congruencia que ninguna combinacion entera de filas
                # satisface. El testigo de Smith detecta que el termino medido
                # no cae en el reticulo que generan las columnas.
                acoplado = _testigo_reticulo_acoplado(matriz_lp, terminos)
                if acoplado is not None:
                    combinacion, coeficientes, termino, modulo, residuo = acoplado
                    integridad.append(
                        ObstruccionDeIntegridad(
                            vertices=vertices,
                            sku=tipo[0],
                            unidad=tipo[1],
                            bordes=tuple(variables),
                            granularidad=granularidades.get(tipo[0], 1),
                            residuos=(),
                            delta_agregado=sum(terminos),
                            motivo="obstruccion_reticulo_acoplado",
                            combinacion=combinacion,
                        )
                    )
                    testigos_gomory.append(
                        TestigoGomory(
                            vertices=vertices,
                            sku=tipo[0],
                            unidad=tipo[1],
                            bordes=tuple(variables),
                            motivo="obstruccion_reticulo_acoplado",
                            variable="",
                            coeficientes=tuple(coeficientes),
                            termino=termino,
                            modulo=modulo,
                            residuo=residuo,
                            inferiores=tuple(int(valor) for valor in inferiores),
                            superiores=tuple(superiores),
                        )
                    )
                    continue

                # 13b: la dimension exacta del casco entero. Cuando cae por
                # debajo de la racional sin colapsar a un punto, la relajacion
                # inventa una direccion que ningun caudal entero recorre. Se
                # publica como informacion: no rompe la conservacion por si
                # mismo. (Un casco de dimension 0 ya se publica como deduccion.)
                casco = _casco_entero(matriz_lp, terminos, inferiores, superiores)
                if (
                    casco is not None
                    and casco[1] >= 1
                    and casco[1] < casco[0]
                ):
                    cascos.append(
                        CascoEntero(
                            vertices=vertices,
                            sku=tipo[0],
                            unidad=tipo[1],
                            bordes=tuple(variables),
                            dimension_racional=casco[0],
                            dimension_entera=casco[1],
                            puntos=casco[2],
                            relaciones=casco[3],
                            fijas=tuple(
                                (variables[indice], valor)
                                for indice, valor in casco[4]
                            ),
                            motivo=casco[5],
                            volumen_caja=casco[6],
                            densidad_reticulo=casco[7],
                            acoplamientos=tuple(
                                (variables[primero], variables[segundo])
                                for primero, segundo in casco[8]
                            ),
                        )
                    )

                # 14b: brecha de integralidad de un objetivo declarado. Solo se
                # publica cuando la brecha es positiva; un objetivo que el
                # entero alcanza no es una brecha.
                if flujo_tipado.objetivo is not None:
                    pesos_objetivo = flujo_tipado.objetivo.mapa
                    pesos = [
                        int(pesos_objetivo.get(etiqueta, 0))
                        for etiqueta in variables
                    ]
                    if any(pesos):
                        brecha = _brecha_integralidad(
                            matriz_lp,
                            terminos,
                            inferiores,
                            superiores,
                            pesos,
                            flujo_tipado.objetivo.sentido,
                        )
                        if brecha is not None and brecha[2] > 0:
                            brechas.append(
                                BrechaIntegralidad(
                                    vertices=vertices,
                                    sku=tipo[0],
                                    unidad=tipo[1],
                                    bordes=tuple(variables),
                                    sentido=flujo_tipado.objetivo.sentido,
                                    optimo_racional=brecha[0],
                                    optimo_entero=brecha[1],
                                    brecha=brecha[2],
                                    testigo_entero=brecha[3],
                                    dual_y=brecha[4],
                                    dual_alpha=brecha[5],
                                    dual_beta=brecha[6],
                                    dual_valor=brecha[7],
                                )
                            )

                # 14c: margen entero de cada capacidad compartida alineada.
                # Cuanto hay que recortarla para que el corte se quede sin
                # ningun plan entero. Un margen cero no se publica: significa
                # que la capacidad ya no deja ningun entero.
                for fila_compartida, capacidad_compartida, etiqueta_compartida in (
                    compartidas_alineadas
                ):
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
                            MargenEntero(
                                vertices=vertices,
                                sku=tipo[0],
                                unidad=tipo[1],
                                bordes=tuple(variables),
                                etiqueta=etiqueta_compartida,
                                margen_entero_minimo=margen[0],
                                testigo=margen[1],
                            )
                        )

            rangos_enteros: List[Tuple[int, Optional[int]]] = [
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
                        techo = alto if techo is None else min(techo, alto)
                    rangos_enteros[indice] = (piso, techo)

            for posicion, etiqueta in enumerate(variables):
                estado_j, minimo, maximo = _lp_rango_ext(
                    matriz_lp, terminos, posicion, cotas, inferiores
                )
                if estado_j != "optimo" or minimo is None:
                    continue
                if etiqueta in etiquetas_medidas:  # pragma: no cover - por construccion
                    continue
                factor = factores[posicion]
                minimo_terminal = minimo * factor
                if minimo == maximo:
                    if minimo_terminal.denominator == 1:
                        deducidos.append(
                            FlujoDeducido(
                                etiqueta=etiqueta,
                                sku=tipo[0],
                                unidad=tipo[1],
                                cantidad=int(minimo_terminal),
                            )
                        )
                    continue
                bajo_entero, alto_entero = rangos_enteros[posicion]
                bajo_entero = max(bajo_entero, _techo_fraccion(minimo))
                if maximo is not None:
                    techo_racional = _piso_fraccion(maximo)
                    alto_entero = (
                        techo_racional
                        if alto_entero is None
                        else min(alto_entero, techo_racional)
                    )
                if alto_entero is not None and bajo_entero > alto_entero:
                    continue
                estrecho = bajo_entero > _techo_fraccion(minimo) or (
                    maximo is None
                ) or (
                    alto_entero is not None
                    and maximo is not None
                    and alto_entero < _piso_fraccion(maximo)
                )
                if alto_entero is not None and alto_entero == bajo_entero:
                    deducidos.append(
                        FlujoDeducido(
                            etiqueta=etiqueta,
                            sku=tipo[0],
                            unidad=tipo[1],
                            cantidad=bajo_entero * factor,
                            motivo="deduccion_diofantica",
                        )
                    )
                    continue
                minimo_terminal = Fraction(bajo_entero * factor)
                maximo_terminal = (
                    None if alto_entero is None else Fraction(alto_entero * factor)
                )
                if maximo is None and maximo_terminal is None:
                    no_acotadas.append(
                        AristaNoAcotada(
                            vertices=vertices,
                            etiqueta=etiqueta,
                            sku=tipo[0],
                            unidad=tipo[1],
                            minimo=minimo_terminal,
                        )
                    )
                    continue
                if maximo_terminal is None:  # pragma: no cover - racional acotado
                    continue
                if estrecho:
                    if maximo_terminal > minimo_terminal:
                        intervalos.append(
                            IntervaloFlujoCiego(
                                vertices=vertices,
                                etiqueta=etiqueta,
                                sku=tipo[0],
                                unidad=tipo[1],
                                minimo=minimo_terminal,
                                maximo=maximo_terminal,
                            )
                        )
                    continue
                if minimo_terminal > 0 and maximo_terminal > minimo_terminal:
                    intervalos.append(
                        IntervaloFlujoCiego(
                            vertices=vertices,
                            etiqueta=etiqueta,
                            sku=tipo[0],
                            unidad=tipo[1],
                            minimo=minimo_terminal,
                            maximo=maximo_terminal,
                        )
                    )

    cortes.sort(key=lambda corte: (corte.vertices, corte.sku, corte.unidad))
    obstrucciones.sort(
        key=lambda obstruccion: (
            obstruccion.vertices,
            obstruccion.sku,
            obstruccion.unidad,
        )
    )
    deducidos.sort(
        key=lambda deducido: (deducido.etiqueta, deducido.sku, deducido.unidad)
    )
    intervalos.sort(
        key=lambda intervalo: (intervalo.etiqueta, intervalo.sku, intervalo.unidad)
    )
    no_acotadas.sort(
        key=lambda arista: (arista.etiqueta, arista.sku, arista.unidad)
    )
    integridad.sort(
        key=lambda obstruccion: (
            obstruccion.vertices,
            obstruccion.sku,
            obstruccion.unidad,
            obstruccion.motivo,
            obstruccion.objetivo,
        )
    )
    capacidad.sort(
        key=lambda obstruccion: (
            obstruccion.vertices,
            obstruccion.sku,
            obstruccion.unidad,
        )
    )
    testigos.sort(
        key=lambda testigo: (
            testigo.vertices,
            testigo.sku,
            testigo.unidad,
            testigo.motivo,
        )
    )
    testigos_gomory.sort(
        key=lambda testigo: (
            testigo.vertices,
            testigo.sku,
            testigo.unidad,
            testigo.motivo,
            testigo.variable,
            testigo.modulo,
        )
    )
    cascos.sort(
        key=lambda casco: (
            casco.vertices,
            casco.sku,
            casco.unidad,
        )
    )
    brechas.sort(
        key=lambda brecha: (
            brecha.vertices,
            brecha.sku,
            brecha.unidad,
            brecha.sentido,
        )
    )
    reparaciones.sort(
        key=lambda reparacion: (
            reparacion.vertices,
            reparacion.sku,
            reparacion.unidad,
        )
    )
    margenes.sort(
        key=lambda margen: (
            margen.vertices,
            margen.sku,
            margen.unidad,
            margen.etiqueta,
        )
    )
    radios.sort(
        key=lambda radio: (
            radio.vertices,
            radio.sku,
            radio.unidad,
            radio.vertice,
            radio.direccion,
        )
    )
    estabilidades.sort(
        key=lambda estabilidad: (
            estabilidad.vertices,
            estabilidad.sku,
            estabilidad.unidad,
            estabilidad.primera_vertice,
            estabilidad.primera_direccion,
            estabilidad.segunda_vertice,
            estabilidad.segunda_direccion,
        )
    )
    descomposiciones.sort(
        key=lambda descomposicion: (
            descomposicion.vertices,
            descomposicion.sku,
            descomposicion.unidad,
            descomposicion.modulos,
        )
    )
    return (
        tuple(cortes),
        tuple(obstrucciones),
        tuple(deducidos),
        tuple(intervalos),
        tuple(no_acotadas),
        tuple(integridad),
        tuple(capacidad),
        tuple(testigos),
        tuple(testigos_gomory),
        tuple(cascos),
        tuple(brechas),
        tuple(reparaciones),
        tuple(margenes),
        tuple(radios),
        tuple(estabilidades),
        tuple(estabilidades_capacidad),
        tuple(descomposiciones),
    )


@lru_cache(maxsize=512)
def _analisis_cortes_cache(
    etapas: Tuple[ReciboDag, ...],
    flujo_tipado: Optional[FlujoTipado],
):
    """Memoiza el analisis por red: las propiedades lo consultan muchas veces.

    El analisis es puro sobre `etapas` y `flujo_tipado`, ambos valores
    inmutables y hasheables. Sin esta cache cada propiedad lo repite y un
    recibo con corte ciego paga el analisis decenas de veces.
    """

    return _analisis_cortes(etapas, flujo_tipado)


def _incidencia_con_deducciones(
    incidencia: Dict[str, object], deducidos: Sequence[FlujoDeducido]
) -> Dict[str, object]:
    """Retira de `pivotes_para_cerrar` las etiquetas que el corte ya forzo.

    Los grados de libertad publicados pasan a ser los efectivos: la nulidad
    estructural menos las columnas libres que la no-negatividad ya determino.
    Cuando no se retira ninguna etiqueta, el diccionario se devuelve intacto
    para que un recibo del anillo 8 conserve su cuerpo y su digest byte a byte.
    """

    if not deducidos:
        return incidencia
    etiquetas = {deducido.etiqueta for deducido in deducidos}
    pivotes = incidencia["pivotes_para_cerrar"]
    assert isinstance(pivotes, list)
    filtrados = [etiqueta for etiqueta in pivotes if etiqueta not in etiquetas]
    if len(filtrados) == len(pivotes):
        return incidencia
    resultado = dict(incidencia)
    estructural = incidencia["grados_libertad_no_medidos"]
    assert isinstance(estructural, int)
    resultado["grados_libertad_estructurales"] = estructural
    resultado["grados_libertad_no_medidos"] = len(filtrados)
    resultado["pivotes_para_cerrar"] = filtrados
    return resultado


def _clave_de_etapa(etapa: ReciboDag) -> Tuple[str, str]:
    """Orden canonico de las etapas: nodo primero, digest del DAG despues."""

    return (etapa.nodo, etapa.digest())


def _clave_de_frontera(frontera: FronteraDeEtapa) -> Tuple[str, str, str]:
    return (frontera.destino, frontera.origen, frontera.etiqueta)


@dataclass(frozen=True)
class ReciboRed:
    """Varias convergencias encadenadas, con el linaje de fuentes raiz.

    `etapas` son los `ReciboDag` que se alimentan entre si; `fronteras` mide el
    borde interno de cada una contra la pagina que la etapa de arriba declaro.
    `fuentes_raiz` es el conjunto ordenado de nodos que no son etapa: la
    clausura de origenes, contada **una vez** aunque llegue por varios caminos.
    `masa` es su cardinal; `masa_ingenua` es la suma por rama directa, y la
    diferencia se publica como `doble_conteo`. Una fuente que dejo dos paginas
    distintas no se elige: se publica en `contradicciones`.
    """

    nodo: str
    pagina: Tuple[EntradaDeclarada, ...]
    etapas: Tuple[ReciboDag, ...]
    fronteras: Tuple[FronteraDeEtapa, ...]
    fuentes_raiz: Tuple[str, ...]
    linaje: Tuple[Tuple[str, Tuple[str, ...]], ...]
    masa: int
    masa_ingenua: int
    contradicciones: Tuple[Tuple[str, Tuple[str, ...]], ...] = ()
    #: La particion cuantitativa del nodo final. `None` cuando la red solo
    #: declara bytes: no haber pesado el lote no es que el lote cuadre.
    flujo: Optional[FlujoDeRed] = None
    #: La misma particion, descompuesta por `(sku, unidad)` y con procedencia
    #: por borde. Excluyente con `flujo`: dos particiones del mismo lote no
    #: pueden publicarse sin decir cual manda.
    flujo_tipado: Optional[FlujoTipado] = None

    def __post_init__(self) -> None:
        if not isinstance(self.nodo, str) or not self.nodo.strip():
            raise ContratoViolado("la red no declara nodo final", valor=self.nodo)
        if not self.pagina:
            raise ContratoViolado("la red no declara pagina final", nodo=self.nodo)
        if len(self.etapas) < 2:
            raise ContratoViolado(
                "una red necesita al menos dos etapas", etapas=len(self.etapas)
            )
        nodos = [etapa.nodo for etapa in self.etapas]
        if len(set(nodos)) != len(nodos):
            raise ContratoViolado("dos etapas comparten el mismo nodo de convergencia")
        if self.nodo not in set(nodos):
            raise ContratoViolado(
                "el nodo final no es una etapa de la red", valor=self.nodo
            )
        if tuple(sorted(self.etapas, key=_clave_de_etapa)) != self.etapas:
            raise ContratoViolado("las etapas no estan en orden canonico")
        if tuple(sorted(self.fronteras, key=_clave_de_frontera)) != self.fronteras:
            raise ContratoViolado("las fronteras de etapa no estan en orden canonico")
        if tuple(sorted(set(self.fuentes_raiz))) != self.fuentes_raiz:
            raise ContratoViolado("las fuentes raiz no estan en orden canonico")
        if tuple(sorted(self.contradicciones)) != self.contradicciones:
            raise ContratoViolado("las contradicciones no estan en orden canonico")
        for fuente, digests in self.contradicciones:
            if not isinstance(fuente, str) or not fuente.strip():
                raise ContratoViolado(
                    "la contradiccion no nombra su fuente", valor=fuente
                )
            if len(digests) < 2 or tuple(sorted(set(digests))) != digests:
                raise ContratoViolado(
                    "la contradiccion no publica dos digests ordenados", fuente=fuente
                )
        claves = [nodo for nodo, _raices in self.linaje]
        if claves != sorted(claves) or len(set(claves)) != len(claves):
            raise ContratoViolado("el linaje no esta en orden canonico")
        if set(claves) != set(nodos):
            raise ContratoViolado("el linaje no cubre exactamente las etapas")
        for nodo, raices in self.linaje:
            if tuple(sorted(set(raices))) != raices:
                raise ContratoViolado(
                    "las raices del linaje no estan en orden canonico", nodo=nodo
                )
        if self.masa != len(self.fuentes_raiz):
            raise ContratoViolado("la masa no es el numero de fuentes raiz")
        if self.masa_ingenua < self.masa:
            raise ContratoViolado("la masa ingenua no puede ser menor que la cerrada")
        indices = {etapa.nodo: etapa for etapa in self.etapas}
        memo: Dict[str, Tuple[str, ...]] = {}

        def clausura(nombre: str, pila: Tuple[str, ...]) -> Tuple[str, ...]:
            if nombre in memo:
                return memo[nombre]
            if nombre not in indices:
                return (nombre,)
            if nombre in pila:
                raise ContratoViolado(
                    "la red tiene un ciclo entre etapas", etapa=nombre
                )
            raices = set()
            for rama in indices[nombre].ramas:
                raices.update(clausura(rama.origen, pila + (nombre,)))
            memo[nombre] = tuple(sorted(raices))
            return memo[nombre]

        esperado_linaje = tuple(
            (nombre, clausura(nombre, ())) for nombre in sorted(indices)
        )
        if esperado_linaje != self.linaje:
            raise ContratoViolado("el linaje no se sigue de las etapas")
        esperada_ingenua = sum(
            len(clausura(rama.origen, ())) for rama in indices[self.nodo].ramas
        )
        if esperada_ingenua != self.masa_ingenua:
            raise ContratoViolado("la masa ingenua no se sigue de las etapas")
        alcanzables = {self.nodo}
        pendientes = [self.nodo]
        while pendientes:
            actual = pendientes.pop()
            for rama in indices[actual].ramas:
                if rama.origen in indices and rama.origen not in alcanzables:
                    alcanzables.add(rama.origen)
                    pendientes.append(rama.origen)
        if alcanzables != set(indices):
            raise ContratoViolado(
                "la red tiene una etapa que no alimenta al nodo final",
                etapas=sorted(set(indices) - alcanzables),
            )
        bordes = []
        for etapa in self.etapas:
            for etiqueta, rama in zip(_etiquetas(etapa.ramas), etapa.ramas):
                if rama.origen in indices:
                    bordes.append((etapa.nodo, rama.origen, etiqueta))
        publicados = [
            (frontera.destino, frontera.origen, frontera.etiqueta)
            for frontera in self.fronteras
        ]
        if sorted(publicados) != sorted(bordes):
            raise ContratoViolado("las fronteras de etapa no cubren los bordes internos")
        for frontera in self.fronteras:
            if frontera.origen not in indices or frontera.destino not in indices:
                raise ContratoViolado(
                    "la frontera de etapa no une dos etapas", etiqueta=frontera.etiqueta
                )
            if frontera.esperado != digest_de_pagina(indices[frontera.origen].pagina):
                raise ContratoViolado(
                    "la frontera de etapa no espera la pagina de su origen",
                    etiqueta=frontera.etiqueta,
                )
        final = indices[self.nodo]
        if digest_de_pagina(self.pagina) != digest_de_pagina(final.pagina):
            raise ContratoViolado(
                "la pagina final no es la que declara su etapa", nodo=self.nodo
            )
        if set(dict(self.linaje)[self.nodo]) != set(self.fuentes_raiz):
            raise ContratoViolado("el linaje del nodo final no cubre las fuentes raiz")
        if self.flujo is not None:
            if not isinstance(self.flujo, FlujoDeRed):
                raise ContratoViolado("el flujo de la red no es un flujo valido")
            activas = tuple(sorted(_etiquetas(final.ramas)))
            declaradas = tuple(rama.etiqueta for rama in self.flujo.ramas)
            if declaradas != activas:
                raise ContratoViolado(
                    "el flujo no cubre exactamente los bordes activos del nodo final",
                    flujo=declaradas,
                    activas=activas,
                )
        if self.flujo is not None and self.flujo_tipado is not None:
            raise ContratoViolado(
                "la red declara caudal escalar y tipado a la vez; solo uno manda"
            )
        if self.flujo_tipado is not None:
            if not isinstance(self.flujo_tipado, FlujoTipado):
                raise ContratoViolado("el flujo tipado de la red no es valido")
            etiquetas_de_red = {etiqueta for etiqueta, _o, _d in _aristas_de_red(self.etapas)}
            ajenas = sorted(
                {partida.etiqueta for partida in self.flujo_tipado.partidas}
                - etiquetas_de_red
            )
            if ajenas:
                raise ContratoViolado(
                    "el flujo tipado nombra bordes que la red no tiene", bordes=ajenas
                )
            activas_final = tuple(sorted(_etiquetas(final.ramas)))
            faltan = sorted(set(activas_final) - set(self.flujo_tipado.etiquetas))
            if faltan:
                raise ContratoViolado(
                    "el flujo tipado no cubre los bordes activos del nodo final",
                    faltan=faltan,
                )

    @property
    def etapa_final(self) -> ReciboDag:
        for etapa in self.etapas:
            if etapa.nodo == self.nodo:
                return etapa
        raise ContratoViolado(  # pragma: no cover - __post_init__ ya lo exige
            "la red no tiene etapa final", nodo=self.nodo
        )

    @property
    def salida(self) -> Optional[Recibo]:
        return self.etapa_final.salida

    @property
    def digest_consumidor(self) -> str:
        return digest_de_pagina(self.pagina)

    @property
    def conservado(self) -> bool:
        """La invariante: cada etapa conserva, cada borde cierra y no hay contradiccion.

        Cuando la red declara caudal, la particion tambien tiene que cerrar. No
        medir el lote (`flujo is None`) no lo convierte en conservado: solo deja
        la red en la misma afirmacion de bytes que hacia en el anillo 5.
        """

        return (
            not self.contradicciones
            and all(etapa.conservado for etapa in self.etapas)
            and all(frontera.cierra for frontera in self.fronteras)
            and (self.flujo is None or self.flujo.cierra)
            and (self.flujo_tipado is None or self.flujo_tipado.cierra)
            and not self.nodos_con_fuga
            and not self.cortes_con_fuga
            and not self.obstrucciones_positividad
            and not self.obstrucciones_integridad
            and not self.obstrucciones_capacidad
        )

    @property
    def caudal_medido(self) -> bool:
        return self.flujo is not None or self.flujo_tipado is not None

    @property
    def caudal_tipado(self) -> bool:
        return self.flujo_tipado is not None

    @property
    def delta_por_tipo(self) -> Tuple[Tuple[str, str, int, int, int], ...]:
        return () if self.flujo_tipado is None else self.flujo_tipado.por_tipo

    @property
    def incidencia(self) -> Optional[Dict[str, object]]:
        """La matriz de borde, solo cuando hay caudal tipado que la vuelva legible.

        Los grados de libertad y los pivotes son los **efectivos**: las
        etiquetas que un corte ciego ya forzo dejan de ser libres. Si no hay
        deducciones, el diccionario es el mismo del anillo 8.
        """

        if self.flujo_tipado is None:
            return None
        bruta = _incidencia_de_red(self.etapas, self.flujo_tipado.etiquetas)
        deducidos = _analisis_cortes_cache(self.etapas, self.flujo_tipado)[2]
        return _incidencia_con_deducciones(bruta, deducidos)

    @property
    def grados_libertad_no_medidos(self) -> Optional[int]:
        incidencia = self.incidencia
        if incidencia is None:
            return None
        valor = incidencia["grados_libertad_no_medidos"]
        assert isinstance(valor, int)
        return valor

    @property
    def pivotes_para_cerrar(self) -> Tuple[str, ...]:
        """Las columnas libres de `B_sin_medir`: marcarlas cierra la nulidad.

        Es la base explicita del nucleo de la incidencia restringida a los
        bordes sin medir. Su cardinalidad es exactamente
        `grados_libertad_no_medidos`; medir esos bordes deja la submatriz con
        rango igual a sus columnas y el grado de libertad en cero.
        """

        incidencia = self.incidencia
        if incidencia is None:
            return ()
        valor = incidencia["pivotes_para_cerrar"]
        assert isinstance(valor, list)
        return tuple(valor)

    @property
    def nodos_con_fuga(self) -> Tuple[Tuple[str, str, str, int], ...]:
        """`(nodo, sku, unidad, delta)` en cada vertice interior que no cuadra.

        `delta = Σ entregado entrante - Σ declarado saliente`. Una fuga no se
        promedia con el resto de la red: fuerza `cierra = False` y el veredicto
        `frontera_rota` aunque el nodo final tenga un total cuadrado.
        """

        if self.flujo_tipado is None:
            return ()
        return _fugas_nodales(self.etapas, self.flujo_tipado)

    @property
    def cortes_con_fuga(self) -> Tuple[CorteConFuga, ...]:
        """Cortes ciegos cuyo borde medido no cierra (anillo 9a)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[0]

    @property
    def obstrucciones_positividad(self) -> Tuple[ObstruccionDePositividad, ...]:
        """Cortes ciegos que exigirian un caudal negativo (anillo 9b)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[1]

    @property
    def flujos_deducidos(self) -> Tuple[FlujoDeducido, ...]:
        """Aristas ciegas cuyo caudal queda forzado por el resto de la red."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[2]

    @property
    def intervalos_flujo_ciego(self) -> Tuple[IntervaloFlujoCiego, ...]:
        """Aristas ciegas con una banda exacta `[minimo, maximo]` (anillo 10a).

        Solo aparecen las bandas con piso positivo y techo finito: son la
        incertidumbre que el auditor no puede eliminar sin medir el borde. Un
        piso cero es el simple hecho de que el borde puede no transportar nada.
        """

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[3]

    @property
    def aristas_no_acotadas(self) -> Tuple[AristaNoAcotada, ...]:
        """Aristas ciegas con `maximo = inf`: circulacion libre (anillo 10a)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[4]

    @property
    def obstrucciones_integridad(self) -> Tuple[ObstruccionDeIntegridad, ...]:
        """Cortes racionales sin solucion entera en la unidad mayor (10b/10c)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[5]

    @property
    def obstrucciones_capacidad(self) -> Tuple[ObstruccionDeCapacidad, ...]:
        """Cortes sin caudal entero bajo los techos declarados (anillo 11b)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[6]

    @property
    def testigos_farkas(self) -> Tuple[TestigoFarkas, ...]:
        """Certificados enteros de infactibilidad de un corte (anillo 11c)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[7]

    @property
    def testigos_gomory(self) -> Tuple[TestigoGomory, ...]:
        """Certificados enteros de congruencia de un corte (anillo 12c)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[8]

    @property
    def cascos_enteros(self) -> Tuple[CascoEntero, ...]:
        """Cortes cuya dimension entera cae bajo la racional (anillo 13b)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[9]

    @property
    def brechas_integralidad(self) -> Tuple[BrechaIntegralidad, ...]:
        """Brechas positivas entre el optimo racional y el entero (14b)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[10]

    @property
    def reparaciones_enteras(self) -> Tuple[ReparacionEntera, ...]:
        """Puntos enteros mas baratos de corregir en un corte sin entero (14c)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[11]

    @property
    def margenes_enteros(self) -> Tuple[MargenEntero, ...]:
        """Margen entero de cada capacidad compartida (14c)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[12]

    @property
    def radios_estabilidad(self) -> Tuple[RadioEstabilidad, ...]:
        """Radio direccional de cada perturbacion declarada (15b)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[13]

    @property
    def estabilidades_bidireccionales(self) -> Tuple[EstabilidadBidireccional, ...]:
        """Interferencia de cada par de perturbaciones acopladas (16b)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[14]

    @property
    def estabilidades_capacidad_balance(
        self,
    ) -> Tuple[EstabilidadCapacidadBalance, ...]:
        """Malla exacta de cada perturbacion capacidad-balance (17b)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[15]

    @property
    def descomposiciones_mobius(self) -> Tuple[DescomposicionMobius, ...]:
        """Descomposicion de Mobius de las perturbaciones declaradas (18c)."""

        if self.flujo_tipado is None:
            return ()
        return _analisis_cortes_cache(self.etapas, self.flujo_tipado)[16]

    @property
    def declarado(self) -> Optional[int]:
        return self.cantidad_declarada

    @property
    def entregado(self) -> Optional[int]:
        return self.cantidad_entregada

    @property
    def cantidad_declarada(self) -> Optional[int]:
        if self.flujo_tipado is not None:
            return self.flujo_tipado.cantidad_declarada
        return None if self.flujo is None else self.flujo.cantidad_declarada

    @property
    def cantidad_entregada(self) -> Optional[int]:
        if self.flujo_tipado is not None:
            return self.flujo_tipado.cantidad_entregada
        return None if self.flujo is None else self.flujo.cantidad_entregada

    @property
    def delta_flujo(self) -> Optional[int]:
        if self.flujo_tipado is not None:
            return self.flujo_tipado.delta_flujo
        return None if self.flujo is None else self.flujo.delta_flujo

    @property
    def cierra_flujo(self) -> bool:
        """La frontera global del caudal. Sin caudal medido no cierra: no afirma.

        Con caudal tipado exige las dos cosas: que cada partida cierre en el
        nodo final y que ningun vertice interior tenga fuga nodal.
        """

        if self.flujo_tipado is not None:
            return (
                self.flujo_tipado.cierra
                and not self.nodos_con_fuga
                and not self.cortes_con_fuga
                and not self.obstrucciones_positividad
                and not self.obstrucciones_integridad
                and not self.obstrucciones_capacidad
            )
        return self.flujo is not None and self.flujo.cierra

    @property
    def veredicto(self) -> VeredictoDeComposicion:
        peor = VeredictoDeComposicion.INTACTA

        def considerar(candidato: VeredictoDeComposicion) -> None:
            nonlocal peor
            if rango(candidato) > rango(peor):
                peor = candidato

        for etapa in self.etapas:
            considerar(etapa.veredicto)
        for frontera in self.fronteras:
            if frontera.estado is EstadoDeFrontera.ROTA:
                considerar(VeredictoDeComposicion.FRONTERA_ROTA)
            elif frontera.estado is EstadoDeFrontera.SIN_MEDIR:
                considerar(VeredictoDeComposicion.NO_MEDIDA)
        if self.contradicciones:
            considerar(VeredictoDeComposicion.FRONTERA_ROTA)
        if self.flujo is not None and not self.flujo.cierra:
            considerar(VeredictoDeComposicion.FRONTERA_ROTA)
        if self.flujo_tipado is not None and not self.flujo_tipado.cierra:
            considerar(VeredictoDeComposicion.FRONTERA_ROTA)
        if self.nodos_con_fuga:
            considerar(VeredictoDeComposicion.FRONTERA_ROTA)
        if self.cortes_con_fuga or self.obstrucciones_positividad:
            considerar(VeredictoDeComposicion.FRONTERA_ROTA)
        if self.obstrucciones_integridad:
            considerar(VeredictoDeComposicion.FRONTERA_ROTA)
        if self.obstrucciones_capacidad:
            considerar(VeredictoDeComposicion.FRONTERA_ROTA)
        return peor

    @property
    def sostiene(self) -> bool:
        return self.veredicto in SOSTIENEN and self.conservado

    def lineas(self) -> List[str]:
        salida = [
            "red | %s | %d etapas | %d fuentes raiz | masa %d | ingenua %d | doble conteo %d"
            % (
                self.nodo,
                len(self.etapas),
                len(self.fuentes_raiz),
                self.masa,
                self.masa_ingenua,
                self.masa_ingenua - self.masa,
            ),
            "invariante | %s | digest consumidor %s"
            % (
                "conservada" if self.conservado else "no conservada",
                self.digest_consumidor[:12],
            ),
        ]
        for frontera in self.fronteras:
            if not frontera.cierra:
                salida.append(
                    "frontera | %s | %s | esperado %s | leido %s"
                    % (
                        frontera.etiqueta,
                        frontera.estado.value,
                        frontera.esperado[:12] or "vacio",
                        frontera.leido[:12] or "vacio",
                    )
                )
        for fuente, digests in self.contradicciones:
            salida.append(
                "fuente | %s | %d paginas distintas | %s"
                % (fuente, len(digests), " ".join(digest[:12] for digest in digests))
            )
        if self.flujo is not None:
            salida.append(
                "flujo | declarado %d | entregado %d | delta_flujo %d | %s"
                % (
                    self.flujo.cantidad_declarada,
                    self.flujo.cantidad_entregada,
                    self.flujo.delta_flujo,
                    "cierra" if self.flujo.cierra else "rota",
                )
            )
        if self.flujo_tipado is not None:
            salida.append(
                "flujo tipado | %d partidas | declarado %d | entregado %d | delta_flujo %d | %s"
                % (
                    len(self.flujo_tipado.partidas),
                    self.flujo_tipado.cantidad_declarada,
                    self.flujo_tipado.cantidad_entregada,
                    self.flujo_tipado.delta_flujo,
                    "cierra" if self.flujo_tipado.cierra else "rota",
                )
            )
            for sku, unidad, declarado, entregado, delta in self.flujo_tipado.por_tipo:
                salida.append(
                    "tipo | %s | %s | declarado %d | entregado %d | delta %+d | %s"
                    % (
                        sku,
                        unidad,
                        declarado,
                        entregado,
                        delta,
                        "cierra" if delta == 0 else "rota",
                    )
                )
            incidencia = self.incidencia
            assert incidencia is not None
            salida.append(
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
            for nodo, sku, unidad, delta in self.nodos_con_fuga:
                salida.append(
                    "fuga nodal | %s | %s | %s | delta %+d"
                    % (nodo, sku, unidad, delta)
                )
            if self.pivotes_para_cerrar:
                salida.append(
                    "pivotes para cerrar | %s"
                    % " ".join(self.pivotes_para_cerrar)
                )
            for corte in self.cortes_con_fuga:
                salida.append(
                    "corte con fuga | %s | %s | %s | residual %+d | frontera %s"
                    % (
                        " ".join(corte.vertices),
                        corte.sku,
                        corte.unidad,
                        corte.residual,
                        " ".join(corte.frontera),
                    )
                )
            for obstruccion in self.obstrucciones_positividad:
                salida.append(
                    "obstruccion de positividad | %s | %s | %s | delta_agregado %+d | bordes %s"
                    % (
                        " ".join(obstruccion.vertices),
                        obstruccion.sku,
                        obstruccion.unidad,
                        obstruccion.delta_agregado,
                        " ".join(obstruccion.bordes),
                    )
                )
            for deducido in self.flujos_deducidos:
                linea = "flujo deducido | %s | %s | %s | cantidad %d" % (
                    deducido.etiqueta,
                    deducido.sku,
                    deducido.unidad,
                    deducido.cantidad,
                )
                if deducido.motivo:
                    linea += " | %s" % deducido.motivo
                salida.append(linea)
            for intervalo in self.intervalos_flujo_ciego:
                salida.append(
                    "intervalo de flujo ciego | %s | %s | %s | [%s, %s]"
                    % (
                        intervalo.etiqueta,
                        intervalo.sku,
                        intervalo.unidad,
                        _texto_fraccion(intervalo.minimo),
                        _texto_fraccion(intervalo.maximo),
                    )
                )
            for arista in self.aristas_no_acotadas:
                salida.append(
                    "arista no acotada | %s | %s | %s | minimo %s | maximo inf | %s"
                    % (
                        arista.etiqueta,
                        arista.sku,
                        arista.unidad,
                        _texto_fraccion(arista.minimo),
                        arista.motivo,
                    )
                )
            for obstruccion in self.obstrucciones_integridad:
                if obstruccion.motivo:
                    linea = (
                        "obstruccion de integridad | %s | %s | %s | %s"
                        % (
                            obstruccion.motivo,
                            " ".join(obstruccion.vertices),
                            obstruccion.sku,
                            obstruccion.unidad,
                        )
                    )
                    if obstruccion.empaques:
                        linea += " | objetivo %d | empaques %s" % (
                            obstruccion.objetivo,
                            " ".join(
                                "%s:%d" % (etiqueta, factor)
                                for etiqueta, factor in obstruccion.empaques
                            ),
                        )
                    if obstruccion.combinacion:
                        linea += " | combinacion %s" % " ".join(
                            str(valor) for valor in obstruccion.combinacion
                        )
                    if obstruccion.restriccion:
                        linea += " | restriccion %s" % obstruccion.restriccion
                    linea += " | bordes %s" % " ".join(obstruccion.bordes)
                    salida.append(linea)
                    continue
                salida.append(
                    "obstruccion de integridad | %s | %s | %s | granularidad %d | residuos %s | bordes %s"
                    % (
                        " ".join(obstruccion.vertices),
                        obstruccion.sku,
                        obstruccion.unidad,
                        obstruccion.granularidad,
                        " ".join(
                            "%s:%d" % (vertice, resto)
                            for vertice, resto in obstruccion.residuos
                        ),
                        " ".join(obstruccion.bordes),
                    )
                )
            for obstruccion in self.obstrucciones_capacidad:
                salida.append(
                    "obstruccion de capacidad | %s | %s | %s | capacidad_total %d | exceso %d | bordes %s"
                    % (
                        " ".join(obstruccion.vertices),
                        obstruccion.sku,
                        obstruccion.unidad,
                        obstruccion.capacidad_total,
                        obstruccion.exceso,
                        " ".join(obstruccion.bordes),
                    )
                )
            for testigo in self.testigos_farkas:
                linea = (
                    "testigo de farkas | %s | %s | %s | %s | y %s | beta %s | alpha %s"
                    % (
                        testigo.motivo,
                        " ".join(testigo.vertices),
                        testigo.sku,
                        testigo.unidad,
                        " ".join(str(valor) for valor in testigo.y),
                        " ".join(str(valor) for valor in testigo.beta) or "-",
                        " ".join(str(valor) for valor in testigo.alpha) or "-",
                    )
                )
                if testigo.gamma:
                    linea += " | gamma %s" % " ".join(
                        str(valor) for valor in testigo.gamma
                    )
                salida.append(linea)
            for testigo in self.testigos_gomory:
                salida.append(
                    "testigo de gomory | %s | %s | %s | %s | variable %s | modulo %d | residuo %d"
                    % (
                        testigo.motivo,
                        " ".join(testigo.vertices),
                        testigo.sku,
                        testigo.unidad,
                        testigo.variable or "-",
                        testigo.modulo,
                        testigo.residuo,
                    )
                )
            for casco in self.cascos_enteros:
                linea = (
                    "casco entero | %s | %s | %s | dim_Q %d | dim_Z %d | puntos %d"
                    % (
                        " ".join(casco.vertices),
                        casco.sku,
                        casco.unidad,
                        casco.dimension_racional,
                        casco.dimension_entera,
                        casco.puntos,
                    )
                )
                if casco.relaciones:
                    linea += " | relaciones %s" % "; ".join(
                        "%s = %d"
                        % (" ".join(str(valor) for valor in coeficientes), termino)
                        for coeficientes, termino in casco.relaciones
                    )
                if casco.fijas:
                    linea += " | fijas %s" % " ".join(
                        "%s:%d" % (borde, valor) for borde, valor in casco.fijas
                    )
                if casco.motivo:
                    linea += " | %s" % casco.motivo
                salida.append(linea)
            for brecha in self.brechas_integralidad:
                salida.append(
                    "brecha de integralidad | %s | %s | %s | %s | racional %s | entero %d | brecha %s | testigo %s"
                    % (
                        " ".join(brecha.vertices),
                        brecha.sku,
                        brecha.unidad,
                        brecha.sentido,
                        _texto_fraccion(brecha.optimo_racional),
                        brecha.optimo_entero,
                        _texto_fraccion(brecha.brecha),
                        " ".join(str(valor) for valor in brecha.testigo_entero),
                    )
                )
            for reparacion in self.reparaciones_enteras:
                salida.append(
                    "reparacion entera | %s | %s | %s | l1 %d | testigo %s | residuo %s"
                    % (
                        " ".join(reparacion.vertices),
                        reparacion.sku,
                        reparacion.unidad,
                        reparacion.distancia_l1_minima,
                        " ".join(str(valor) for valor in reparacion.testigo_x),
                        " ".join(str(valor) for valor in reparacion.residuo_filas),
                    )
                )
            for margen in self.margenes_enteros:
                salida.append(
                    "margen entero | %s | %s | %s | %s | decremento %d | testigo %s"
                    % (
                        " ".join(margen.vertices),
                        margen.sku,
                        margen.unidad,
                        margen.etiqueta,
                        margen.margen_entero_minimo,
                        " ".join(str(valor) for valor in margen.testigo),
                    )
                )
            for radio in self.radios_estabilidad:
                salida.append(
                    "radio de estabilidad | %s | %s | %s | %s | direccion %d | radio %d | %s | punto %s"
                    % (
                        " ".join(radio.vertices),
                        radio.sku,
                        radio.unidad,
                        radio.vertice,
                        radio.direccion,
                        radio.radio,
                        radio.motivo or "ruptura_en_%d" % radio.ruptura,
                        " ".join(str(valor) for valor in radio.punto_estable),
                    )
                )
            for estabilidad in self.estabilidades_bidireccionales:
                salida.append(
                    "interferencia acoplada | %s | %s | %s | %s %+d | %s %+d | radios %d/%d/%d | interferencia %+d | %s | punto %s"
                    % (
                        " ".join(estabilidad.vertices),
                        estabilidad.sku,
                        estabilidad.unidad,
                        estabilidad.primera_vertice,
                        estabilidad.primera_direccion,
                        estabilidad.segunda_vertice,
                        estabilidad.segunda_direccion,
                        estabilidad.radio_primera,
                        estabilidad.radio_segunda,
                        estabilidad.radio_diagonal,
                        estabilidad.interferencia,
                        estabilidad.motivo
                        or "ruptura_en_%d" % estabilidad.ruptura_diagonal,
                        " ".join(
                            str(valor) for valor in estabilidad.punto_diagonal
                        ),
                    )
                )
        salida.append("-> %s" % self.veredicto.value)
        return salida

    def _cuerpo(self) -> Dict[str, object]:
        cuerpo: Dict[str, object] = {
            "formato": FORMATO_RED,
            "nodo": self.nodo,
            "pagina": [_fila_dict(fila) for fila in self.pagina],
            "digest_consumidor": self.digest_consumidor,
            "veredicto": self.veredicto.value,
            "sostiene": self.sostiene,
            "conservado": self.conservado,
            "etapas": [
                {
                    "nodo": etapa.nodo,
                    "digest_dag": etapa.digest(),
                    "dag": a_dict_dag(etapa),
                }
                for etapa in self.etapas
            ],
            "fronteras": [
                {
                    "etiqueta": frontera.etiqueta,
                    "origen": frontera.origen,
                    "destino": frontera.destino,
                    "estado": frontera.estado.value,
                    "esperado": frontera.esperado,
                    "leido": frontera.leido,
                }
                for frontera in self.fronteras
            ],
            "fuentes_raiz": list(self.fuentes_raiz),
            "linaje": {nodo: list(raices) for nodo, raices in self.linaje},
            "masa": self.masa,
            "masa_ingenua": self.masa_ingenua,
            "doble_conteo": self.masa_ingenua - self.masa,
            "contradicciones": [
                {"fuente": fuente, "digests": list(digests)}
                for fuente, digests in self.contradicciones
            ],
        }
        if self.flujo is not None:
            cuerpo["flujo"] = {
                "cantidad_declarada": self.flujo.cantidad_declarada,
                "cantidad_entregada": self.flujo.cantidad_entregada,
                "delta_flujo": self.flujo.delta_flujo,
                "cierra": self.flujo.cierra,
                "ramas": [
                    {
                        "etiqueta": rama.etiqueta,
                        "cantidad_declarada": rama.cantidad_declarada,
                        "cantidad_entregada": rama.cantidad_entregada,
                        "delta": rama.delta,
                    }
                    for rama in self.flujo.ramas
                ],
            }
        if self.flujo_tipado is not None:
            cuerpo["flujo_tipado"] = {
                "cantidad_declarada": self.flujo_tipado.cantidad_declarada,
                "cantidad_entregada": self.flujo_tipado.cantidad_entregada,
                "delta_flujo": self.flujo_tipado.delta_flujo,
                "cierra": self.flujo_tipado.cierra,
                "partidas": [
                    {
                        "etiqueta": partida.etiqueta,
                        "sku": partida.sku,
                        "unidad": partida.unidad,
                        "cantidad_declarada": partida.cantidad_declarada,
                        "cantidad_entregada": partida.cantidad_entregada,
                        "delta": partida.delta,
                        "actor_declarante": partida.actor_declarante,
                        "actor_receptor": partida.actor_receptor,
                    }
                    for partida in self.flujo_tipado.partidas
                ],
                "por_tipo": [
                    {
                        "sku": sku,
                        "unidad": unidad,
                        "cantidad_declarada": declarado,
                        "cantidad_entregada": entregado,
                        "delta_flujo": delta,
                        "cierra": delta == 0,
                    }
                    for sku, unidad, declarado, entregado, delta in self.flujo_tipado.por_tipo
                ],
            }
            if self.flujo_tipado.conversiones:
                cuerpo["flujo_tipado"]["conversiones"] = [
                    {
                        "sku": conversion.sku,
                        "unidad_origen": conversion.unidad_origen,
                        "unidad_destino": conversion.unidad_destino,
                        "factor_entero": conversion.factor_entero,
                    }
                    for conversion in self.flujo_tipado.conversiones
                ]
            if self.flujo_tipado.empaques:
                cuerpo["flujo_tipado"]["empaques"] = [
                    {
                        "etiqueta": empaque.etiqueta,
                        "sku": empaque.sku,
                        "unidad": empaque.unidad,
                        "factor_entero": empaque.factor_entero,
                    }
                    for empaque in self.flujo_tipado.empaques
                ]
            if self.flujo_tipado.capacidades:
                cuerpo["flujo_tipado"]["capacidades"] = [
                    {
                        "etiqueta": capacidad.etiqueta,
                        "sku": capacidad.sku,
                        "unidad": capacidad.unidad,
                        "capacidad_maxima": capacidad.capacidad_maxima,
                        **(
                            {"capacidad_minima": capacidad.capacidad_minima}
                            if capacidad.capacidad_minima
                            else {}
                        ),
                    }
                    for capacidad in self.flujo_tipado.capacidades
                ]
            if self.flujo_tipado.restricciones_compartidas:
                cuerpo["flujo_tipado"]["restricciones_compartidas"] = [
                    {
                        "etiqueta": restriccion.etiqueta,
                        "sku": restriccion.sku,
                        "unidad": restriccion.unidad,
                        "bordes": list(restriccion.bordes),
                        "coeficientes": list(restriccion.coeficientes),
                        "capacidad": restriccion.capacidad,
                    }
                    for restriccion in self.flujo_tipado.restricciones_compartidas
                ]
            if self.flujo_tipado.objetivo is not None:
                cuerpo["flujo_tipado"]["objetivo"] = {
                    "sentido": self.flujo_tipado.objetivo.sentido,
                    "pesos": [
                        [etiqueta, peso]
                        for etiqueta, peso in self.flujo_tipado.objetivo.pesos
                    ],
                }
            if self.flujo_tipado.ponderaciones:
                cuerpo["flujo_tipado"]["ponderaciones"] = [
                    {"etiqueta": ponderacion.etiqueta, "peso": ponderacion.peso}
                    for ponderacion in self.flujo_tipado.ponderaciones
                ]
            if self.flujo_tipado.perturbaciones:
                cuerpo["flujo_tipado"]["perturbaciones"] = [
                    {
                        "vertice": perturbacion.vertice,
                        "direccion": perturbacion.direccion,
                    }
                    for perturbacion in self.flujo_tipado.perturbaciones
                ]
            if self.flujo_tipado.dual_entero:
                cuerpo["flujo_tipado"]["dual_entero"] = True
            if self.flujo_tipado.dual_cg:
                cuerpo["flujo_tipado"]["dual_cg"] = True
            if self.flujo_tipado.dualidad_fuerte:
                cuerpo["flujo_tipado"]["dualidad_fuerte"] = True
            if self.flujo_tipado.descomposicion_mobius:
                cuerpo["flujo_tipado"]["descomposicion_mobius"] = True
            if self.flujo_tipado.dualidad_fuerte_rango2:
                cuerpo["flujo_tipado"]["dualidad_fuerte_rango2"] = True
            if self.flujo_tipado.rango_cg_minimal:
                cuerpo["flujo_tipado"]["rango_cg_minimal"] = True
            if self.flujo_tipado.descomposicion_brecha_cg:
                cuerpo["flujo_tipado"]["descomposicion_brecha_cg"] = True
            if self.flujo_tipado.gram_ciclos:
                cuerpo["flujo_tipado"]["gram_ciclos"] = True
            if self.flujo_tipado.espectro_gram:
                cuerpo["flujo_tipado"]["espectro_gram"] = True
            if self.flujo_tipado.congruencia_gram:
                cuerpo["flujo_tipado"]["congruencia_gram"] = True
            if self.flujo_tipado.smith_gram:
                cuerpo["flujo_tipado"]["smith_gram"] = True
            if self.flujo_tipado.gram_orientado:
                cuerpo["flujo_tipado"]["gram_orientado"] = True
            if self.flujo_tipado.hodge_ciclos:
                cuerpo["flujo_tipado"]["hodge_ciclos"] = True
            if self.flujo_tipado.cotas_espectrales_gram:
                cuerpo["flujo_tipado"]["cotas_espectrales_gram"] = True
            if self.flujo_tipado.hodge_helmholtz:
                cuerpo["flujo_tipado"]["hodge_helmholtz"] = True
            if self.flujo_tipado.proyector_hodge_foster:
                cuerpo["flujo_tipado"]["proyector_hodge_foster"] = True
            if self.flujo_tipado.cotas_potencia_gram:
                cuerpo["flujo_tipado"]["cotas_potencia_gram"] = True
            if self.flujo_tipado.laplaciano_foster_global:
                cuerpo["flujo_tipado"]["laplaciano_foster_global"] = True
            if self.flujo_tipado.cirugia_kirchhoff:
                cuerpo["flujo_tipado"]["cirugia_kirchhoff"] = True
            if self.flujo_tipado.dualidad_matrix_tree:
                cuerpo["flujo_tipado"]["dualidad_matrix_tree"] = True
            if self.flujo_tipado.zeta_espectral_laplaciano:
                cuerpo["flujo_tipado"]["zeta_espectral_laplaciano"] = True
            if self.flujo_tipado.zeta_ihara_bass:
                cuerpo["flujo_tipado"]["zeta_ihara_bass"] = True
            if self.flujo_tipado.curvatura_ricci_forman:
                cuerpo["flujo_tipado"]["curvatura_ricci_forman"] = True
            if self.flujo_tipado.operador_hashimoto:
                cuerpo["flujo_tipado"]["operador_hashimoto"] = True
            if self.flujo_tipado.formula_explicita_ihara:
                cuerpo["flujo_tipado"]["formula_explicita_ihara"] = True
            if self.flujo_tipado.gauss_bonnet_2d:
                cuerpo["flujo_tipado"]["gauss_bonnet_2d"] = True
            if self.flujo_tipado.geodesicas_primas_ihara:
                cuerpo["flujo_tipado"]["geodesicas_primas_ihara"] = True
            if self.flujo_tipado.ecuacion_funcional_ihara:
                cuerpo["flujo_tipado"]["ecuacion_funcional_ihara"] = True
            if self.flujo_tipado.hodge_simplicial_2d:
                cuerpo["flujo_tipado"]["hodge_simplicial_2d"] = True
            if self.flujo_tipado.energia_dirichlet_tellegen:
                cuerpo["flujo_tipado"]["energia_dirichlet_tellegen"] = True
            if self.flujo_tipado.capacidad_corte_energia:
                cuerpo["flujo_tipado"]["capacidad_corte_energia"] = True
            if self.flujo_tipado.autonomia_cheeger_modular:
                cuerpo["flujo_tipado"]["autonomia_cheeger_modular"] = True
            if self.flujo_tipado.sensibilidad_energetica_enlace:
                cuerpo["flujo_tipado"]["sensibilidad_energetica_enlace"] = True
            if self.flujo_tipado.centralidad_informacion_red:
                cuerpo["flujo_tipado"]["centralidad_informacion_red"] = True
            if self.flujo_tipado.particion_autonomia_dual:
                cuerpo["flujo_tipado"]["particion_autonomia_dual"] = True
            if self.flujo_tipado.distribucion_contingencia_lodf:
                cuerpo["flujo_tipado"]["distribucion_contingencia_lodf"] = (
                    True
                )
            if self.flujo_tipado.metrica_biarmonica_red:
                cuerpo["flujo_tipado"]["metrica_biarmonica_red"] = True
            if self.flujo_tipado.amortiguamiento_capacitivo_red:
                cuerpo["flujo_tipado"]["amortiguamiento_capacitivo_red"] = (
                    True
                )
            if self.flujo_tipado.contingencia_doble_woodbury:
                cuerpo["flujo_tipado"]["contingencia_doble_woodbury"] = True
            if self.flujo_tipado.curvatura_resistencia_devriendt:
                cuerpo["flujo_tipado"]["curvatura_resistencia_devriendt"] = (
                    True
                )
            if self.flujo_tipado.momentos_espectrales_superiores:
                cuerpo["flujo_tipado"]["momentos_espectrales_superiores"] = (
                    True
                )
            if self.flujo_tipado.metrica_resistencia_foster:
                cuerpo["flujo_tipado"]["metrica_resistencia_foster"] = True
            if self.flujo_tipado.tiempos_impacto_kemeny:
                cuerpo["flujo_tipado"]["tiempos_impacto_kemeny"] = True
            if self.flujo_tipado.sensibilidad_kirchhoff_braess:
                cuerpo["flujo_tipado"]["sensibilidad_kirchhoff_braess"] = True
            if self.flujo_tipado.atribucion_energia_kirchhoff:
                cuerpo["flujo_tipado"]["atribucion_energia_kirchhoff"] = True
            if self.flujo_tipado.impedancia_multiterminal:
                cuerpo["flujo_tipado"]["impedancia_multiterminal"] = True
            if self.flujo_tipado.cheeger_resistivo_corte:
                cuerpo["flujo_tipado"]["cheeger_resistivo_corte"] = True
            if self.flujo_tipado.participacion_biarmonica:
                cuerpo["flujo_tipado"]["participacion_biarmonica"] = True
            if self.flujo_tipado.divergencia_foster_kirchhoff:
                cuerpo["flujo_tipado"]["divergencia_foster_kirchhoff"] = True
            if self.flujo_tipado.dualidad_platonicas:
                cuerpo["flujo_tipado"]["dualidad_platonicas"] = True
            if self.flujo_tipado.arboles_generadores_kirchhoff:
                cuerpo["flujo_tipado"]["arboles_generadores_kirchhoff"] = True
            if self.flujo_tipado.invariantes_vieta_espectrales:
                cuerpo["flujo_tipado"]["invariantes_vieta_espectrales"] = True
            if self.flujo_tipado.dualidad_resistiva_planar:
                cuerpo["flujo_tipado"]["dualidad_resistiva_planar"] = True
            if self.flujo_tipado.impedancia_transferencia_kirchhoff:
                cuerpo["flujo_tipado"][
                    "impedancia_transferencia_kirchhoff"
                ] = True
            if self.flujo_tipado.momentos_newton_girard:
                cuerpo["flujo_tipado"]["momentos_newton_girard"] = True
            if self.flujo_tipado.euler_resistivo_platonicos:
                cuerpo["flujo_tipado"]["euler_resistivo_platonicos"] = True
            if self.flujo_tipado.perturbaciones_acopladas:
                cuerpo["flujo_tipado"]["perturbaciones_acopladas"] = [
                    {
                        "primera": {
                            "vertice": acoplada.primera.vertice,
                            "direccion": acoplada.primera.direccion,
                        },
                        "segunda": {
                            "vertice": acoplada.segunda.vertice,
                            "direccion": acoplada.segunda.direccion,
                        },
                    }
                    for acoplada in self.flujo_tipado.perturbaciones_acopladas
                ]
            if self.flujo_tipado.perturbaciones_capacidad_balance:
                cuerpo["flujo_tipado"]["perturbaciones_capacidad_balance"] = [
                    {
                        "vertice": perturbacion.vertice,
                        "borde": perturbacion.borde,
                        "delta_balance": perturbacion.delta_balance,
                        "delta_capacidad": perturbacion.delta_capacidad,
                        "limite_balance": perturbacion.limite_balance,
                        "limite_capacidad": perturbacion.limite_capacidad,
                        **(
                            {"detalle_celdas": True}
                            if perturbacion.detalle_celdas
                            else {}
                        ),
                        **(
                            {"geometria_malla": True}
                            if perturbacion.geometria_malla
                            else {}
                        ),
                        **(
                            {"energia_malla": True}
                            if perturbacion.energia_malla
                            else {}
                        ),
                        **(
                            {"regimen_malla": True}
                            if perturbacion.regimen_malla
                            else {}
                        ),
                    }
                    for perturbacion in self.flujo_tipado.perturbaciones_capacidad_balance
                ]
            incidencia = self.incidencia
            assert incidencia is not None
            if incidencia["grados_libertad_no_medidos"] == 0:
                incidencia = dict(incidencia)
                incidencia.pop("pivotes_para_cerrar", None)
            cuerpo["incidencia"] = incidencia
            fugas = self.nodos_con_fuga
            if fugas:
                cuerpo["nodos_con_fuga"] = [
                    {
                        "nodo": nodo,
                        "sku": sku,
                        "unidad": unidad,
                        "delta": delta,
                    }
                    for nodo, sku, unidad, delta in fugas
                ]
            cortes = self.cortes_con_fuga
            if cortes:
                cuerpo["cortes_con_fuga"] = [
                    {
                        "vertices": list(corte.vertices),
                        "sku": corte.sku,
                        "unidad": corte.unidad,
                        "residual": corte.residual,
                        "frontera": list(corte.frontera),
                    }
                    for corte in cortes
                ]
            obstrucciones = self.obstrucciones_positividad
            if obstrucciones:
                cuerpo["obstrucciones_positividad"] = [
                    {
                        "vertices": list(obstruccion.vertices),
                        "sku": obstruccion.sku,
                        "unidad": obstruccion.unidad,
                        "bordes": list(obstruccion.bordes),
                        "delta_agregado": obstruccion.delta_agregado,
                    }
                    for obstruccion in obstrucciones
                ]
            deducidos = self.flujos_deducidos
            if deducidos:
                cuerpo["flujos_deducidos"] = [
                    {
                        "etiqueta": deducido.etiqueta,
                        "sku": deducido.sku,
                        "unidad": deducido.unidad,
                        "cantidad": deducido.cantidad,
                        **(
                            {"motivo": deducido.motivo}
                            if deducido.motivo
                            else {}
                        ),
                    }
                    for deducido in deducidos
                ]
            intervalos = self.intervalos_flujo_ciego
            if intervalos:
                cuerpo["intervalos_flujo_ciego"] = [
                    {
                        "vertices": list(intervalo.vertices),
                        "etiqueta": intervalo.etiqueta,
                        "sku": intervalo.sku,
                        "unidad": intervalo.unidad,
                        "minimo": _texto_fraccion(intervalo.minimo),
                        "maximo": _texto_fraccion(intervalo.maximo),
                    }
                    for intervalo in intervalos
                ]
            no_acotadas = self.aristas_no_acotadas
            if no_acotadas:
                cuerpo["aristas_no_acotadas"] = [
                    {
                        "vertices": list(arista.vertices),
                        "etiqueta": arista.etiqueta,
                        "sku": arista.sku,
                        "unidad": arista.unidad,
                        "minimo": _texto_fraccion(arista.minimo),
                        "maximo": "inf",
                        "motivo": arista.motivo,
                    }
                    for arista in no_acotadas
                ]
            integridad = self.obstrucciones_integridad
            if integridad:
                cuerpo["obstrucciones_integridad"] = [
                    _obstruccion_integridad_dict(obstruccion)
                    for obstruccion in integridad
                ]
            capacidad = self.obstrucciones_capacidad
            if capacidad:
                cuerpo["obstrucciones_capacidad"] = [
                    {
                        "vertices": list(obstruccion.vertices),
                        "sku": obstruccion.sku,
                        "unidad": obstruccion.unidad,
                        "bordes": list(obstruccion.bordes),
                        "capacidad_total": obstruccion.capacidad_total,
                        "exceso": obstruccion.exceso,
                    }
                    for obstruccion in capacidad
                ]
            testigos = self.testigos_farkas
            if testigos:
                cuerpo["testigos_farkas"] = [
                    _testigo_farkas_dict(testigo) for testigo in testigos
                ]
            testigos_gomory = self.testigos_gomory
            if testigos_gomory:
                cuerpo["testigos_gomory"] = [
                    _testigo_gomory_dict(testigo) for testigo in testigos_gomory
                ]
            cascos = self.cascos_enteros
            if cascos:
                cuerpo["cascos_enteros"] = [
                    _casco_entero_dict(casco) for casco in cascos
                ]
            brechas = self.brechas_integralidad
            if brechas:
                cuerpo["brechas_integralidad"] = [
                    _brecha_integralidad_dict(brecha) for brecha in brechas
                ]
            reparaciones = self.reparaciones_enteras
            if reparaciones:
                cuerpo["reparaciones_enteras"] = [
                    _reparacion_entera_dict(
                        reparacion,
                        descomposicion_brecha_cg=(
                            self.flujo_tipado.descomposicion_brecha_cg
                        ),
                    )
                    for reparacion in reparaciones
                ]
            margenes = self.margenes_enteros
            if margenes:
                cuerpo["margenes_enteros"] = [
                    _margen_entero_dict(margen) for margen in margenes
                ]
            radios = self.radios_estabilidad
            if radios:
                cuerpo["radios_estabilidad"] = [
                    _radio_estabilidad_dict(radio) for radio in radios
                ]
            estabilidades = self.estabilidades_bidireccionales
            if estabilidades:
                cuerpo["estabilidades_bidireccionales"] = [
                    _estabilidad_bidireccional_dict(estabilidad)
                    for estabilidad in estabilidades
                ]
            estabilidades_capacidad = self.estabilidades_capacidad_balance
            if estabilidades_capacidad:
                cuerpo["estabilidades_capacidad_balance"] = [
                    _estabilidad_capacidad_balance_dict(estabilidad)
                    for estabilidad in estabilidades_capacidad
                ]
            descomposiciones = self.descomposiciones_mobius
            if descomposiciones:
                cuerpo["descomposiciones_mobius"] = [
                    _descomposicion_mobius_dict(
                        descomposicion,
                        gram_ciclos=self.flujo_tipado.gram_ciclos,
                        espectro_gram=self.flujo_tipado.espectro_gram,
                        congruencia_gram=self.flujo_tipado.congruencia_gram,
                        smith_gram=self.flujo_tipado.smith_gram,
                        gram_orientado=self.flujo_tipado.gram_orientado,
                        hodge_ciclos=self.flujo_tipado.hodge_ciclos,
                        cotas_espectrales_gram=(
                            self.flujo_tipado.cotas_espectrales_gram
                        ),
                        hodge_helmholtz=self.flujo_tipado.hodge_helmholtz,
                        proyector_hodge_foster=(
                            self.flujo_tipado.proyector_hodge_foster
                        ),
                        cotas_potencia_gram=(
                            self.flujo_tipado.cotas_potencia_gram
                        ),
                        laplaciano_foster_global=(
                            self.flujo_tipado.laplaciano_foster_global
                        ),
                        cirugia_kirchhoff=(
                            self.flujo_tipado.cirugia_kirchhoff
                        ),
                        dualidad_matrix_tree=(
                            self.flujo_tipado.dualidad_matrix_tree
                        ),
                        zeta_espectral_laplaciano=(
                            self.flujo_tipado.zeta_espectral_laplaciano
                        ),
                        zeta_ihara_bass=(
                            self.flujo_tipado.zeta_ihara_bass
                        ),
                        curvatura_ricci_forman=(
                            self.flujo_tipado.curvatura_ricci_forman
                        ),
                        operador_hashimoto=(
                            self.flujo_tipado.operador_hashimoto
                        ),
                        formula_explicita_ihara=(
                            self.flujo_tipado.formula_explicita_ihara
                        ),
                        gauss_bonnet_2d=(
                            self.flujo_tipado.gauss_bonnet_2d
                        ),
                        geodesicas_primas_ihara=(
                            self.flujo_tipado.geodesicas_primas_ihara
                        ),
                        ecuacion_funcional_ihara=(
                            self.flujo_tipado.ecuacion_funcional_ihara
                        ),
                        hodge_simplicial_2d=(
                            self.flujo_tipado.hodge_simplicial_2d
                        ),
                        energia_dirichlet_tellegen=(
                            self.flujo_tipado.energia_dirichlet_tellegen
                        ),
                        capacidad_corte_energia=(
                            self.flujo_tipado.capacidad_corte_energia
                        ),
                        autonomia_cheeger_modular=(
                            self.flujo_tipado.autonomia_cheeger_modular
                        ),
                        sensibilidad_energetica_enlace=(
                            self.flujo_tipado.sensibilidad_energetica_enlace
                        ),
                        centralidad_informacion_red=(
                            self.flujo_tipado.centralidad_informacion_red
                        ),
                        particion_autonomia_dual=(
                            self.flujo_tipado.particion_autonomia_dual
                        ),
                        distribucion_contingencia_lodf=(
                            self.flujo_tipado.distribucion_contingencia_lodf
                        ),
                        metrica_biarmonica_red=(
                            self.flujo_tipado.metrica_biarmonica_red
                        ),
                        amortiguamiento_capacitivo_red=(
                            self.flujo_tipado.amortiguamiento_capacitivo_red
                        ),
                        contingencia_doble_woodbury=(
                            self.flujo_tipado.contingencia_doble_woodbury
                        ),
                        curvatura_resistencia_devriendt=(
                            self.flujo_tipado.curvatura_resistencia_devriendt
                        ),
                        momentos_espectrales_superiores=(
                            self.flujo_tipado.momentos_espectrales_superiores
                        ),
                        metrica_resistencia_foster=(
                            self.flujo_tipado.metrica_resistencia_foster
                        ),
                        tiempos_impacto_kemeny=(
                            self.flujo_tipado.tiempos_impacto_kemeny
                        ),
                        sensibilidad_kirchhoff_braess=(
                            self.flujo_tipado.sensibilidad_kirchhoff_braess
                        ),
                        atribucion_energia_kirchhoff=(
                            self.flujo_tipado.atribucion_energia_kirchhoff
                        ),
                        impedancia_multiterminal=(
                            self.flujo_tipado.impedancia_multiterminal
                        ),
                        cheeger_resistivo_corte=(
                            self.flujo_tipado.cheeger_resistivo_corte
                        ),
                        participacion_biarmonica=(
                            self.flujo_tipado.participacion_biarmonica
                        ),
                        divergencia_foster_kirchhoff=(
                            self.flujo_tipado.divergencia_foster_kirchhoff
                        ),
                        dualidad_platonicas=(
                            self.flujo_tipado.dualidad_platonicas
                        ),
                        arboles_generadores_kirchhoff=(
                            self.flujo_tipado.arboles_generadores_kirchhoff
                        ),
                        invariantes_vieta_espectrales=(
                            self.flujo_tipado.invariantes_vieta_espectrales
                        ),
                        dualidad_resistiva_planar=(
                            self.flujo_tipado.dualidad_resistiva_planar
                        ),
                        impedancia_transferencia_kirchhoff=(
                            self.flujo_tipado.impedancia_transferencia_kirchhoff
                        ),
                        momentos_newton_girard=(
                            self.flujo_tipado.momentos_newton_girard
                        ),
                        euler_resistivo_platonicos=(
                            self.flujo_tipado.euler_resistivo_platonicos
                        ),
                    )
                    for descomposicion in descomposiciones
                ]
        return cuerpo

    def digest(self) -> str:
        """El digest canonico de la red, independiente del orden de las etapas."""

        return hashlib.sha256(_canonico(self._cuerpo()).encode("utf-8")).hexdigest()


def componer_red_dag(
    etapas: Sequence[ReciboDag],
    nodo: Optional[str] = None,
    flujo: Optional[FlujoDeRed] = None,
    flujo_tipado: Optional[FlujoTipado] = None,
) -> ReciboRed:
    """Encadena `ReciboDag` en varias etapas y cuenta cada fuente raiz una vez.

    Un nodo puede ser el origen de una rama de otra etapa: ahi hay un borde
    interno y se mide contra la pagina que la etapa de arriba declaro. Un origen
    que no es etapa es una fuente raiz. El linaje del nodo final es la union de
    las fuentes de sus ramas directas, y la masa es su cardinal: un diamante
    `A -> B -> D`, `A -> C -> D` cuenta `A` una vez, aunque la suma ingenua por
    rama la cuente dos.

    `flujo`, cuando se declara, es la particion cuantitativa de los bordes del
    nodo final: una rama activa por borde, con enteros exactos. La red publica
    `delta_flujo = Σ entregado - Σ declarado`; no lo normaliza. Una particion
    que no cuadra deja el veredicto en `frontera_rota` y se nombra en `lineas`.

    Levanta `ContratoViolado` por entradas invalidas: menos de dos etapas, dos
    etapas con el mismo nodo, un nodo final que no es etapa, una etapa que no
    alimenta al final, una salida en una etapa intermedia, un ciclo, dos
    etapas que declaran paginas distintas para la misma fuente, o un caudal
    que no cubre exactamente los bordes del nodo final. Un hallazgo —una
    etapa degradada, un borde que no cierra o un caudal que no cuadra— **no**
    levanta: se publica.
    """

    if isinstance(etapas, ReciboDag) or not isinstance(etapas, Sequence):
        raise ContratoViolado("las etapas son una secuencia de DAG", valor=type(etapas))
    if flujo is not None and not isinstance(flujo, FlujoDeRed):
        raise ContratoViolado("el caudal de la red no es un flujo valido", valor=type(flujo))
    if flujo_tipado is not None and not isinstance(flujo_tipado, FlujoTipado):
        raise ContratoViolado(
            "el caudal tipado de la red no es un flujo valido", valor=type(flujo_tipado)
        )
    lista = tuple(etapas)
    if len(lista) < 2:
        raise ContratoViolado("una red necesita al menos dos etapas", etapas=len(lista))
    for etapa in lista:
        if not isinstance(etapa, ReciboDag):
            raise ContratoViolado("solo se encadenan DAG", valor=type(etapa))
    indices: Dict[str, ReciboDag] = {}
    for etapa in lista:
        if etapa.nodo in indices:
            raise ContratoViolado(
                "dos etapas comparten el mismo nodo de convergencia", nodo=etapa.nodo
            )
        indices[etapa.nodo] = etapa
    nodos = tuple(sorted(indices))
    origenes_internos = {
        rama.origen
        for etapa in lista
        for rama in etapa.ramas
        if rama.origen in indices
    }
    if nodo is None:
        sumideros = [nombre for nombre in nodos if nombre not in origenes_internos]
        if len(sumideros) != 1:
            raise ContratoViolado(
                "la red no tiene un unico nodo final", sumideros=sumideros
            )
        nodo = sumideros[0]
    elif not isinstance(nodo, str) or nodo not in indices:
        raise ContratoViolado("el nodo final no es una etapa de la red", valor=nodo)
    for etapa in lista:
        if etapa.nodo != nodo and etapa.salida is not None:
            raise ContratoViolado(
                "solo la etapa final puede declarar salida", etapa=etapa.nodo
            )
        if etapa.nodo != nodo:
            for rama in etapa.ramas:
                if rama.origen == nodo:
                    raise ContratoViolado(
                        "el nodo final alimenta otra etapa", etapa=etapa.nodo
                    )

    dependencias: Dict[str, set] = {nombre: set() for nombre in nodos}
    for etapa in lista:
        for rama in etapa.ramas:
            if rama.origen in indices:
                dependencias[etapa.nodo].add(rama.origen)

    grado = {nombre: len(dependencias[nombre]) for nombre in nodos}
    cola = sorted(nombre for nombre in nodos if grado[nombre] == 0)
    visitados: List[str] = []
    while cola:
        actual = cola.pop(0)
        visitados.append(actual)
        for candidato in nodos:
            if actual in dependencias[candidato]:
                grado[candidato] -= 1
                if grado[candidato] == 0:
                    cola.append(candidato)
    if len(visitados) != len(nodos):
        raise ContratoViolado("la red tiene un ciclo entre etapas", etapas=nodos)

    alcanzables = {nodo}
    pendientes = [nodo]
    while pendientes:
        actual = pendientes.pop()
        for origen in dependencias[actual]:
            if origen not in alcanzables:
                alcanzables.add(origen)
                pendientes.append(origen)
    if alcanzables != set(nodos):
        raise ContratoViolado(
            "la red tiene una etapa que no alimenta al nodo final",
            etapas=sorted(set(nodos) - alcanzables),
        )

    memo: Dict[str, Tuple[str, ...]] = {}

    def linaje_de(nombre: str) -> Tuple[str, ...]:
        if nombre in memo:
            return memo[nombre]
        if nombre not in indices:
            return (nombre,)
        raices = set()
        for rama in indices[nombre].ramas:
            raices.update(linaje_de(rama.origen))
        memo[nombre] = tuple(sorted(raices))
        return memo[nombre]

    linaje = tuple((nombre, linaje_de(nombre)) for nombre in nodos)
    fuentes = {
        rama.origen
        for etapa in lista
        for rama in etapa.ramas
        if rama.origen not in indices
    }
    fuentes_raiz = tuple(sorted(fuentes))
    final = indices[nodo]
    if set(fuentes_raiz) != set(dict(linaje)[nodo]):
        raise ContratoViolado("el linaje del nodo final no cubre las fuentes raiz")
    masa = len(fuentes_raiz)
    masa_ingenua = sum(len(linaje_de(rama.origen)) for rama in final.ramas)
    if masa_ingenua < masa:
        raise ContratoViolado(
            "la suma por rama no puede ser menor que la clausura de fuentes"
        )

    digests_por_fuente: Dict[str, set] = {}
    for etapa in lista:
        for rama in etapa.ramas:
            if rama.origen in indices:
                continue
            digesto = rama.digest_origen
            if digesto:
                digests_por_fuente.setdefault(rama.origen, set()).add(digesto)
    contradicciones = tuple(
        (fuente, tuple(sorted(digests)))
        for fuente, digests in sorted(digests_por_fuente.items())
        if len(digests) > 1
    )

    fronteras: List[FronteraDeEtapa] = []
    for etapa in sorted(lista, key=_clave_de_etapa):
        etiquetas = _etiquetas(etapa.ramas)
        for etiqueta, rama in zip(etiquetas, etapa.ramas):
            if rama.origen not in indices:
                continue
            esperado = digest_de_pagina(indices[rama.origen].pagina)
            leido = rama.digest_origen
            estado = (
                EstadoDeFrontera.SIN_MEDIR
                if not leido
                else EstadoDeFrontera.CIERRA
                if leido == esperado
                else EstadoDeFrontera.ROTA
            )
            fronteras.append(
                FronteraDeEtapa(
                    etiqueta=etiqueta,
                    origen=rama.origen,
                    destino=etapa.nodo,
                    estado=estado,
                    esperado=esperado,
                    leido=leido,
                )
            )
    fronteras.sort(key=_clave_de_frontera)

    return ReciboRed(
        nodo=nodo,
        pagina=final.pagina,
        etapas=tuple(sorted(lista, key=_clave_de_etapa)),
        fronteras=tuple(fronteras),
        fuentes_raiz=fuentes_raiz,
        linaje=linaje,
        masa=masa,
        masa_ingenua=masa_ingenua,
        contradicciones=contradicciones,
        flujo=flujo,
        flujo_tipado=flujo_tipado,
    )


def a_dict_red(red: ReciboRed) -> Dict[str, object]:
    """La red en JSON, con su digest canonico y el limite que la acota."""

    cuerpo = red._cuerpo()
    cuerpo["digest_red"] = red.digest()
    cuerpo["limite"] = LIMITE_RED
    return cuerpo


def desde_dict_red(datos: Dict[str, object]) -> ReciboRed:
    """Reconstruye y revalida una red leida de JSON.

    No acepta el linaje publicado como entrada: lo recalcula de las etapas y
    exige que el documento entero coincida. Mover `fuentes_raiz`, `masa` o
    `doble_conteo` a mano no se convierte en red valida por la puerta de atras.
    """

    if not isinstance(datos, dict) or datos.get("formato") != FORMATO_RED:
        raise ContratoViolado("la red no declara el formato", valor=datos.get("formato"))
    nodo = datos.get("nodo")
    if not isinstance(nodo, str) or not nodo.strip():
        raise ContratoViolado("la red no declara nodo final", valor=nodo)
    crudas = datos.get("etapas")
    if not isinstance(crudas, list) or len(crudas) < 2:
        raise ContratoViolado("la red no trae al menos dos etapas")
    etapas: List[ReciboDag] = []
    for indice, crudo in enumerate(crudas):
        if not isinstance(crudo, dict) or "dag" not in crudo:
            raise ContratoViolado("la etapa %d no trae su dag" % indice)
        etapas.append(desde_dict_dag(crudo["dag"]))
    flujo = None
    crudo_flujo = datos.get("flujo")
    if crudo_flujo is not None:
        if not isinstance(crudo_flujo, dict):
            raise ContratoViolado("el caudal de la red no es un objeto")
        ramas_crudas = crudo_flujo.get("ramas")
        if not isinstance(ramas_crudas, list) or not ramas_crudas:
            raise ContratoViolado("el caudal de la red no declara ramas activas")
        ramas_caudal: List[CaudalDeRama] = []
        for crudo_rama in ramas_crudas:
            if not isinstance(crudo_rama, dict):
                raise ContratoViolado("la rama del caudal no es un objeto")
            ramas_caudal.append(
                CaudalDeRama(
                    etiqueta=crudo_rama.get("etiqueta"),
                    cantidad_declarada=crudo_rama.get("cantidad_declarada"),
                    cantidad_entregada=crudo_rama.get("cantidad_entregada"),
                )
            )
        flujo = FlujoDeRed(tuple(ramas_caudal))
    flujo_tipado = None
    crudo_tipado = datos.get("flujo_tipado")
    if crudo_tipado is not None:
        if not isinstance(crudo_tipado, dict):
            raise ContratoViolado("el caudal tipado de la red no es un objeto")
        partidas_crudas = crudo_tipado.get("partidas")
        if not isinstance(partidas_crudas, list) or not partidas_crudas:
            raise ContratoViolado("el caudal tipado no declara partidas")
        partidas: List[PartidaTipada] = []
        for crudo_partida in partidas_crudas:
            if not isinstance(crudo_partida, dict):
                raise ContratoViolado("la partida del caudal no es un objeto")
            partidas.append(
                PartidaTipada(
                    etiqueta=crudo_partida.get("etiqueta"),
                    sku=crudo_partida.get("sku"),
                    unidad=crudo_partida.get("unidad"),
                    cantidad_declarada=crudo_partida.get("cantidad_declarada"),
                    cantidad_entregada=crudo_partida.get("cantidad_entregada"),
                    actor_declarante=crudo_partida.get("actor_declarante", ""),
                    actor_receptor=crudo_partida.get("actor_receptor", ""),
                )
            )
    conversiones: List[ConversionUnidad] = []
    if crudo_tipado is not None and isinstance(crudo_tipado, dict):
        crudas_conversiones = crudo_tipado.get("conversiones", [])
        if not isinstance(crudas_conversiones, list):
            raise ContratoViolado("las conversiones del caudal no son una lista")
        for cruda in crudas_conversiones:
            if not isinstance(cruda, dict):
                raise ContratoViolado("la conversion del caudal no es un objeto")
            conversiones.append(
                ConversionUnidad(
                    sku=cruda.get("sku"),
                    unidad_origen=cruda.get("unidad_origen"),
                    unidad_destino=cruda.get("unidad_destino"),
                    factor_entero=cruda.get("factor_entero"),
                )
            )
        crudos_empaques = crudo_tipado.get("empaques", [])
        if not isinstance(crudos_empaques, list):
            raise ContratoViolado("los empaques del caudal no son una lista")
        empaques: List[EmpaqueDeArista] = []
        for crudo in crudos_empaques:
            if not isinstance(crudo, dict):
                raise ContratoViolado("el empaque del caudal no es un objeto")
            empaques.append(
                EmpaqueDeArista(
                    etiqueta=crudo.get("etiqueta"),
                    sku=crudo.get("sku"),
                    unidad=crudo.get("unidad"),
                    factor_entero=crudo.get("factor_entero"),
                )
            )
        crudas_capacidades = crudo_tipado.get("capacidades", [])
        if not isinstance(crudas_capacidades, list):
            raise ContratoViolado("las capacidades del caudal no son una lista")
        capacidades: List[CapacidadDeArista] = []
        for crudo in crudas_capacidades:
            if not isinstance(crudo, dict):
                raise ContratoViolado("la capacidad del caudal no es un objeto")
            capacidades.append(
                CapacidadDeArista(
                    etiqueta=crudo.get("etiqueta"),
                    sku=crudo.get("sku"),
                    unidad=crudo.get("unidad"),
                    capacidad_maxima=crudo.get("capacidad_maxima"),
                    capacidad_minima=crudo.get("capacidad_minima", 0),
                )
            )
        crudas_compartidas = crudo_tipado.get("restricciones_compartidas", [])
        if not isinstance(crudas_compartidas, list):
            raise ContratoViolado(
                "las restricciones compartidas del caudal no son una lista"
            )
        compartidas: List[RestriccionCompartida] = []
        for crudo in crudas_compartidas:
            if not isinstance(crudo, dict):
                raise ContratoViolado("la restriccion compartida no es un objeto")
            bordes = crudo.get("bordes")
            coeficientes = crudo.get("coeficientes")
            if not isinstance(bordes, list) or not isinstance(coeficientes, list):
                raise ContratoViolado(
                    "la restriccion compartida no declara bordes y coeficientes"
                )
            compartidas.append(
                RestriccionCompartida(
                    etiqueta=crudo.get("etiqueta"),
                    sku=crudo.get("sku"),
                    unidad=crudo.get("unidad"),
                    bordes=tuple(bordes),
                    coeficientes=tuple(coeficientes),
                    capacidad=crudo.get("capacidad"),
                )
            )
        crudo_objetivo = crudo_tipado.get("objetivo")
        objetivo: Optional[ObjetivoDeAristas] = None
        if crudo_objetivo is not None:
            if not isinstance(crudo_objetivo, dict):
                raise ContratoViolado("el objetivo del caudal no es un objeto")
            crudos_pesos = crudo_objetivo.get("pesos")
            if not isinstance(crudos_pesos, list):
                raise ContratoViolado("el objetivo no declara pesos")
            pares: List[Tuple[str, int]] = []
            for crudo_peso in crudos_pesos:
                if (
                    not isinstance(crudo_peso, (list, tuple))
                    or len(crudo_peso) != 2
                ):
                    raise ContratoViolado("el peso del objetivo no es un par")
                etiqueta_peso, peso = crudo_peso
                if not isinstance(etiqueta_peso, str):
                    raise ContratoViolado("el peso no nombra su borde")
                pares.append((etiqueta_peso, peso))
            objetivo = ObjetivoDeAristas(
                sentido=crudo_objetivo.get("sentido"),
                pesos=tuple(pares),
            )
        crudas_ponderaciones = crudo_tipado.get("ponderaciones", [])
        if not isinstance(crudas_ponderaciones, list):
            raise ContratoViolado("las ponderaciones del caudal no son una lista")
        ponderaciones: List[PonderacionDeVertice] = []
        for crudo in crudas_ponderaciones:
            if not isinstance(crudo, dict):
                raise ContratoViolado("la ponderacion del caudal no es un objeto")
            ponderaciones.append(
                PonderacionDeVertice(
                    etiqueta=crudo.get("etiqueta"),
                    peso=crudo.get("peso"),
                )
            )
        crudas_perturbaciones = crudo_tipado.get("perturbaciones", [])
        if not isinstance(crudas_perturbaciones, list):
            raise ContratoViolado("las perturbaciones del caudal no son una lista")
        perturbaciones: List[PerturbacionDeclarada] = []
        for crudo in crudas_perturbaciones:
            if not isinstance(crudo, dict):
                raise ContratoViolado("la perturbacion del caudal no es un objeto")
            perturbaciones.append(
                PerturbacionDeclarada(
                    vertice=crudo.get("vertice"),
                    direccion=crudo.get("direccion"),
                )
            )
        crudo_dual = crudo_tipado.get("dual_entero", False)
        if not isinstance(crudo_dual, bool):
            raise ContratoViolado("el dual entero del caudal no es un booleano")
        crudo_dual_cg = crudo_tipado.get("dual_cg", False)
        if not isinstance(crudo_dual_cg, bool):
            raise ContratoViolado("el dual CG del caudal no es un booleano")
        crudo_dualidad_fuerte = crudo_tipado.get("dualidad_fuerte", False)
        if not isinstance(crudo_dualidad_fuerte, bool):
            raise ContratoViolado(
                "la dualidad fuerte del caudal no es un booleano"
            )
        crudo_descomposicion_mobius = crudo_tipado.get(
            "descomposicion_mobius", False
        )
        if not isinstance(crudo_descomposicion_mobius, bool):
            raise ContratoViolado(
                "la descomposicion de Mobius del caudal no es un booleano"
            )
        crudo_dualidad_fuerte_rango2 = crudo_tipado.get(
            "dualidad_fuerte_rango2", False
        )
        if not isinstance(crudo_dualidad_fuerte_rango2, bool):
            raise ContratoViolado(
                "la dualidad fuerte de rango 2 del caudal no es un booleano"
            )
        crudo_rango_cg_minimal = crudo_tipado.get("rango_cg_minimal", False)
        if not isinstance(crudo_rango_cg_minimal, bool):
            raise ContratoViolado(
                "el rango CG minimal del caudal no es un booleano"
            )
        crudo_descomposicion_brecha_cg = crudo_tipado.get(
            "descomposicion_brecha_cg", False
        )
        if not isinstance(crudo_descomposicion_brecha_cg, bool):
            raise ContratoViolado(
                "la descomposicion de brecha CG del caudal no es un booleano"
            )
        crudo_gram_ciclos = crudo_tipado.get("gram_ciclos", False)
        if not isinstance(crudo_gram_ciclos, bool):
            raise ContratoViolado(
                "el gram de ciclos del caudal no es un booleano"
            )
        crudo_espectro_gram = crudo_tipado.get("espectro_gram", False)
        if not isinstance(crudo_espectro_gram, bool):
            raise ContratoViolado(
                "el espectro del gram del caudal no es un booleano"
            )
        crudo_congruencia_gram = crudo_tipado.get("congruencia_gram", False)
        if not isinstance(crudo_congruencia_gram, bool):
            raise ContratoViolado(
                "la congruencia del gram del caudal no es un booleano"
            )
        crudo_smith_gram = crudo_tipado.get("smith_gram", False)
        if not isinstance(crudo_smith_gram, bool):
            raise ContratoViolado(
                "los invariantes de Smith del caudal no son un booleano"
            )
        crudo_gram_orientado = crudo_tipado.get("gram_orientado", False)
        if not isinstance(crudo_gram_orientado, bool):
            raise ContratoViolado(
                "el gram orientado del caudal no es un booleano"
            )
        crudo_hodge_ciclos = crudo_tipado.get("hodge_ciclos", False)
        if not isinstance(crudo_hodge_ciclos, bool):
            raise ContratoViolado(
                "la energia de Hodge del caudal no es un booleano"
            )
        crudo_cotas_espectrales_gram = crudo_tipado.get(
            "cotas_espectrales_gram", False
        )
        if not isinstance(crudo_cotas_espectrales_gram, bool):
            raise ContratoViolado(
                "las cotas espectrales del caudal no son un booleano"
            )
        crudo_hodge_helmholtz = crudo_tipado.get("hodge_helmholtz", False)
        if not isinstance(crudo_hodge_helmholtz, bool):
            raise ContratoViolado(
                "la descomposicion de Hodge-Helmholtz del caudal no es un booleano"
            )
        crudo_proyector_hodge_foster = crudo_tipado.get(
            "proyector_hodge_foster", False
        )
        if not isinstance(crudo_proyector_hodge_foster, bool):
            raise ContratoViolado(
                "el proyector de Hodge-Foster del caudal no es un booleano"
            )
        crudo_cotas_potencia_gram = crudo_tipado.get(
            "cotas_potencia_gram", False
        )
        if not isinstance(crudo_cotas_potencia_gram, bool):
            raise ContratoViolado(
                "las cotas de potencia del caudal no son un booleano"
            )
        crudo_laplaciano_foster_global = crudo_tipado.get(
            "laplaciano_foster_global", False
        )
        if not isinstance(crudo_laplaciano_foster_global, bool):
            raise ContratoViolado(
                "el laplaciano global del caudal no es un booleano"
            )
        crudo_cirugia_kirchhoff = crudo_tipado.get(
            "cirugia_kirchhoff", False
        )
        if not isinstance(crudo_cirugia_kirchhoff, bool):
            raise ContratoViolado(
                "la cirugia de Kirchhoff del caudal no es un booleano"
            )
        crudo_dualidad_matrix_tree = crudo_tipado.get(
            "dualidad_matrix_tree", False
        )
        if not isinstance(crudo_dualidad_matrix_tree, bool):
            raise ContratoViolado(
                "la dualidad nodal-ciclica del caudal no es un booleano"
            )
        crudo_zeta_espectral_laplaciano = crudo_tipado.get(
            "zeta_espectral_laplaciano", False
        )
        if not isinstance(crudo_zeta_espectral_laplaciano, bool):
            raise ContratoViolado(
                "la zeta espectral del caudal no es un booleano"
            )
        crudo_zeta_ihara_bass = crudo_tipado.get(
            "zeta_ihara_bass", False
        )
        if not isinstance(crudo_zeta_ihara_bass, bool):
            raise ContratoViolado(
                "la zeta de Ihara-Bass del caudal no es un booleano"
            )
        crudo_curvatura_ricci_forman = crudo_tipado.get(
            "curvatura_ricci_forman", False
        )
        if not isinstance(crudo_curvatura_ricci_forman, bool):
            raise ContratoViolado(
                "la curvatura de Ricci-Forman del caudal no es un booleano"
            )
        crudo_operador_hashimoto = crudo_tipado.get(
            "operador_hashimoto", False
        )
        if not isinstance(crudo_operador_hashimoto, bool):
            raise ContratoViolado(
                "el operador de Hashimoto del caudal no es un booleano"
            )
        crudo_formula_explicita_ihara = crudo_tipado.get(
            "formula_explicita_ihara", False
        )
        if not isinstance(crudo_formula_explicita_ihara, bool):
            raise ContratoViolado(
                "la formula explicita de Ihara del caudal no es un booleano"
            )
        crudo_gauss_bonnet_2d = crudo_tipado.get(
            "gauss_bonnet_2d", False
        )
        if not isinstance(crudo_gauss_bonnet_2d, bool):
            raise ContratoViolado(
                "la curvatura de Gauss-Bonnet del caudal no es un booleano"
            )
        crudo_geodesicas_primas_ihara = crudo_tipado.get(
            "geodesicas_primas_ihara", False
        )
        if not isinstance(crudo_geodesicas_primas_ihara, bool):
            raise ContratoViolado(
                "las geodesicas primas de Ihara del caudal no son un booleano"
            )
        crudo_ecuacion_funcional_ihara = crudo_tipado.get(
            "ecuacion_funcional_ihara", False
        )
        if not isinstance(crudo_ecuacion_funcional_ihara, bool):
            raise ContratoViolado(
                "la ecuacion funcional de Ihara del caudal no es un booleano"
            )
        crudo_hodge_simplicial_2d = crudo_tipado.get(
            "hodge_simplicial_2d", False
        )
        if not isinstance(crudo_hodge_simplicial_2d, bool):
            raise ContratoViolado(
                "el Hodge simplicial 2D del caudal no es un booleano"
            )
        crudo_energia_dirichlet_tellegen = crudo_tipado.get(
            "energia_dirichlet_tellegen", False
        )
        if not isinstance(crudo_energia_dirichlet_tellegen, bool):
            raise ContratoViolado(
                "la energia de Dirichlet-Tellegen del caudal no es un booleano"
            )
        crudo_capacidad_corte_energia = crudo_tipado.get(
            "capacidad_corte_energia", False
        )
        if not isinstance(crudo_capacidad_corte_energia, bool):
            raise ContratoViolado(
                "la capacidad de corte del caudal no es un booleano"
            )
        crudo_autonomia_cheeger_modular = crudo_tipado.get(
            "autonomia_cheeger_modular", False
        )
        if not isinstance(crudo_autonomia_cheeger_modular, bool):
            raise ContratoViolado(
                "la autonomia de Cheeger del caudal no es un booleano"
            )
        crudo_sensibilidad_energetica_enlace = crudo_tipado.get(
            "sensibilidad_energetica_enlace", False
        )
        if not isinstance(crudo_sensibilidad_energetica_enlace, bool):
            raise ContratoViolado(
                "la sensibilidad energetica del caudal no es un booleano"
            )
        crudo_centralidad_informacion_red = crudo_tipado.get(
            "centralidad_informacion_red", False
        )
        if not isinstance(crudo_centralidad_informacion_red, bool):
            raise ContratoViolado(
                "la centralidad de informacion del caudal no es un booleano"
            )
        crudo_particion_autonomia_dual = crudo_tipado.get(
            "particion_autonomia_dual", False
        )
        if not isinstance(crudo_particion_autonomia_dual, bool):
            raise ContratoViolado(
                "la particion de autonomia dual del caudal no es un booleano"
            )
        crudo_distribucion_contingencia_lodf = crudo_tipado.get(
            "distribucion_contingencia_lodf", False
        )
        if not isinstance(crudo_distribucion_contingencia_lodf, bool):
            raise ContratoViolado(
                "la distribucion de contingencia del caudal no es un booleano"
            )
        crudo_metrica_biarmonica_red = crudo_tipado.get(
            "metrica_biarmonica_red", False
        )
        if not isinstance(crudo_metrica_biarmonica_red, bool):
            raise ContratoViolado(
                "la metrica biarmonica del caudal no es un booleano"
            )
        crudo_amortiguamiento_capacitivo_red = crudo_tipado.get(
            "amortiguamiento_capacitivo_red", False
        )
        if not isinstance(crudo_amortiguamiento_capacitivo_red, bool):
            raise ContratoViolado(
                "el amortiguamiento capacitivo del caudal no es un booleano"
            )
        crudo_contingencia_doble_woodbury = crudo_tipado.get(
            "contingencia_doble_woodbury", False
        )
        if not isinstance(crudo_contingencia_doble_woodbury, bool):
            raise ContratoViolado(
                "la contingencia doble del caudal no es un booleano"
            )
        crudo_curvatura_resistencia_devriendt = crudo_tipado.get(
            "curvatura_resistencia_devriendt", False
        )
        if not isinstance(crudo_curvatura_resistencia_devriendt, bool):
            raise ContratoViolado(
                "la curvatura de resistencia del caudal no es un booleano"
            )
        crudo_momentos_espectrales_superiores = crudo_tipado.get(
            "momentos_espectrales_superiores", False
        )
        if not isinstance(crudo_momentos_espectrales_superiores, bool):
            raise ContratoViolado(
                "los momentos espectrales del caudal no son un booleano"
            )
        crudo_metrica_resistencia_foster = crudo_tipado.get(
            "metrica_resistencia_foster", False
        )
        if not isinstance(crudo_metrica_resistencia_foster, bool):
            raise ContratoViolado(
                "la metrica de Foster del caudal no es un booleano"
            )
        crudo_tiempos_impacto_kemeny = crudo_tipado.get(
            "tiempos_impacto_kemeny", False
        )
        if not isinstance(crudo_tiempos_impacto_kemeny, bool):
            raise ContratoViolado(
                "los tiempos de impacto del caudal no son un booleano"
            )
        crudo_sensibilidad_kirchhoff_braess = crudo_tipado.get(
            "sensibilidad_kirchhoff_braess", False
        )
        if not isinstance(crudo_sensibilidad_kirchhoff_braess, bool):
            raise ContratoViolado(
                "la sensibilidad de Kirchhoff del caudal no es un booleano"
            )
        crudo_atribucion_energia_kirchhoff = crudo_tipado.get(
            "atribucion_energia_kirchhoff", False
        )
        if not isinstance(crudo_atribucion_energia_kirchhoff, bool):
            raise ContratoViolado(
                "la atribucion de energia del caudal no es un booleano"
            )
        crudo_impedancia_multiterminal = crudo_tipado.get(
            "impedancia_multiterminal", False
        )
        if not isinstance(crudo_impedancia_multiterminal, bool):
            raise ContratoViolado(
                "la impedancia multiterminal del caudal no es un booleano"
            )
        crudo_cheeger_resistivo_corte = crudo_tipado.get(
            "cheeger_resistivo_corte", False
        )
        if not isinstance(crudo_cheeger_resistivo_corte, bool):
            raise ContratoViolado(
                "el corte resistivo de Cheeger del caudal no es un booleano"
            )
        crudo_participacion_biarmonica = crudo_tipado.get(
            "participacion_biarmonica", False
        )
        if not isinstance(crudo_participacion_biarmonica, bool):
            raise ContratoViolado(
                "la participacion biarmonica del caudal no es un booleano"
            )
        crudo_divergencia_foster_kirchhoff = crudo_tipado.get(
            "divergencia_foster_kirchhoff", False
        )
        if not isinstance(crudo_divergencia_foster_kirchhoff, bool):
            raise ContratoViolado(
                "la divergencia de Foster del caudal no es un booleano"
            )
        crudo_dualidad_platonicas = crudo_tipado.get(
            "dualidad_platonicas", False
        )
        if not isinstance(crudo_dualidad_platonicas, bool):
            raise ContratoViolado(
                "la dualidad de platonicas del caudal no es un booleano"
            )
        crudo_arboles_generadores_kirchhoff = crudo_tipado.get(
            "arboles_generadores_kirchhoff", False
        )
        if not isinstance(crudo_arboles_generadores_kirchhoff, bool):
            raise ContratoViolado(
                "los arboles de Kirchhoff del caudal no son un booleano"
            )
        crudo_invariantes_vieta_espectrales = crudo_tipado.get(
            "invariantes_vieta_espectrales", False
        )
        if not isinstance(crudo_invariantes_vieta_espectrales, bool):
            raise ContratoViolado(
                "las identidades de Vieta del caudal no son un booleano"
            )
        crudo_dualidad_resistiva_planar = crudo_tipado.get(
            "dualidad_resistiva_planar", False
        )
        if not isinstance(crudo_dualidad_resistiva_planar, bool):
            raise ContratoViolado(
                "la dualidad resistiva del caudal no es un booleano"
            )
        crudo_impedancia_transferencia_kirchhoff = crudo_tipado.get(
            "impedancia_transferencia_kirchhoff", False
        )
        if not isinstance(crudo_impedancia_transferencia_kirchhoff, bool):
            raise ContratoViolado(
                "la impedancia de transferencia del caudal no es un booleano"
            )
        crudo_momentos_newton_girard = crudo_tipado.get(
            "momentos_newton_girard", False
        )
        if not isinstance(crudo_momentos_newton_girard, bool):
            raise ContratoViolado(
                "los momentos de Newton-Girard del caudal no son un booleano"
            )
        crudo_euler_resistivo_platonicos = crudo_tipado.get(
            "euler_resistivo_platonicos", False
        )
        if not isinstance(crudo_euler_resistivo_platonicos, bool):
            raise ContratoViolado(
                "el Euler resistivo del caudal no es un booleano"
            )
        crudas_acopladas = crudo_tipado.get("perturbaciones_acopladas", [])
        if not isinstance(crudas_acopladas, list):
            raise ContratoViolado(
                "las perturbaciones acopladas del caudal no son una lista"
            )
        acopladas: List[PerturbacionBidireccional] = []
        for crudo in crudas_acopladas:
            if not isinstance(crudo, dict):
                raise ContratoViolado(
                    "la perturbacion acoplada del caudal no es un objeto"
                )
            cruda_primera = crudo.get("primera")
            cruda_segunda = crudo.get("segunda")
            if not isinstance(cruda_primera, dict) or not isinstance(
                cruda_segunda, dict
            ):
                raise ContratoViolado(
                    "la perturbacion acoplada no declara sus dos componentes"
                )
            acopladas.append(
                PerturbacionBidireccional(
                    primera=PerturbacionDeclarada(
                        vertice=cruda_primera.get("vertice"),
                        direccion=cruda_primera.get("direccion"),
                    ),
                    segunda=PerturbacionDeclarada(
                        vertice=cruda_segunda.get("vertice"),
                        direccion=cruda_segunda.get("direccion"),
                    ),
                )
            )
        crudas_capacidad_balance = crudo_tipado.get(
            "perturbaciones_capacidad_balance", []
        )
        if not isinstance(crudas_capacidad_balance, list):
            raise ContratoViolado(
                "las perturbaciones capacidad-balance del caudal no son una lista"
            )
        capacidad_balance: List[PerturbacionCapacidadBalance] = []
        for crudo in crudas_capacidad_balance:
            if not isinstance(crudo, dict):
                raise ContratoViolado(
                    "la perturbacion capacidad-balance del caudal no es un objeto"
                )
            capacidad_balance.append(
                PerturbacionCapacidadBalance(
                    vertice=crudo.get("vertice"),
                    borde=crudo.get("borde"),
                    delta_balance=crudo.get("delta_balance"),
                    delta_capacidad=crudo.get("delta_capacidad"),
                    limite_balance=crudo.get("limite_balance"),
                    limite_capacidad=crudo.get("limite_capacidad"),
                    detalle_celdas=crudo.get("detalle_celdas", False),
                    geometria_malla=crudo.get("geometria_malla", False),
                    energia_malla=crudo.get("energia_malla", False),
                    regimen_malla=crudo.get("regimen_malla", False),
                )
            )
        flujo_tipado = FlujoTipado(
            tuple(partidas),
            tuple(conversiones),
            tuple(empaques),
            tuple(capacidades),
            tuple(compartidas),
            objetivo,
            tuple(ponderaciones),
            tuple(perturbaciones),
            crudo_dual,
            tuple(acopladas),
            crudo_dual_cg,
            tuple(capacidad_balance),
            crudo_dualidad_fuerte,
            crudo_descomposicion_mobius,
            crudo_dualidad_fuerte_rango2,
            crudo_rango_cg_minimal,
            crudo_descomposicion_brecha_cg,
            crudo_gram_ciclos,
            crudo_espectro_gram,
            crudo_congruencia_gram,
            crudo_smith_gram,
            crudo_gram_orientado,
            crudo_hodge_ciclos,
            crudo_cotas_espectrales_gram,
            crudo_hodge_helmholtz,
            crudo_proyector_hodge_foster,
            crudo_cotas_potencia_gram,
            crudo_laplaciano_foster_global,
            crudo_cirugia_kirchhoff,
            crudo_dualidad_matrix_tree,
            crudo_zeta_espectral_laplaciano,
            crudo_zeta_ihara_bass,
            crudo_curvatura_ricci_forman,
            crudo_operador_hashimoto,
            crudo_formula_explicita_ihara,
            crudo_gauss_bonnet_2d,
            crudo_geodesicas_primas_ihara,
            crudo_ecuacion_funcional_ihara,
            crudo_hodge_simplicial_2d,
            crudo_energia_dirichlet_tellegen,
            crudo_capacidad_corte_energia,
            crudo_autonomia_cheeger_modular,
            crudo_sensibilidad_energetica_enlace,
            crudo_centralidad_informacion_red,
            crudo_particion_autonomia_dual,
            crudo_distribucion_contingencia_lodf,
            crudo_metrica_biarmonica_red,
            crudo_amortiguamiento_capacitivo_red,
            crudo_contingencia_doble_woodbury,
            crudo_curvatura_resistencia_devriendt,
            crudo_momentos_espectrales_superiores,
            crudo_metrica_resistencia_foster,
            crudo_tiempos_impacto_kemeny,
            crudo_sensibilidad_kirchhoff_braess,
            crudo_atribucion_energia_kirchhoff,
            crudo_impedancia_multiterminal,
            crudo_cheeger_resistivo_corte,
            crudo_participacion_biarmonica,
            crudo_divergencia_foster_kirchhoff,
            crudo_dualidad_platonicas,
            crudo_arboles_generadores_kirchhoff,
            crudo_invariantes_vieta_espectrales,
            crudo_dualidad_resistiva_planar,
            crudo_impedancia_transferencia_kirchhoff,
            crudo_momentos_newton_girard,
            crudo_euler_resistivo_platonicos,
        )
    recalculado = componer_red_dag(
        tuple(etapas), nodo, flujo=flujo, flujo_tipado=flujo_tipado
    )
    if datos != a_dict_red(recalculado):
        raise ContratoViolado(
            "la red publicada no se sigue de sus etapas",
            publicado=datos.get("digest_red"),
            recalculado=recalculado.digest(),
        )
    return recalculado


# ---------------------------------------------------------------------------
# El puente: de un recibo externo a una rama del DAG, sin inventar evidencia.
# ---------------------------------------------------------------------------

#: El dialecto que un auditor externo puede entregar sin conocer `protocol`.
#: `recibo-deriva-declarativa-v1` es el que emite `custodia-toolkit`; el
#: adaptador lo acepta envuelto con `origen`/`destino` o plano si ya los trae.
FORMATO_EXTERNO = "recibo-externo/1"
ESQUEMAS_EXTERNOS: Tuple[str, ...] = (FORMATO_EXTERNO, "recibo-deriva-declarativa-v1")

#: La ruta de la fila sintetica que representa la evidencia de un recibo con
#: criticos y sin pagina propia. Su digesto es el del recibo entero, de modo que
#: un tercero puede recomputarla y compararla sin confiar en el adaptador.
RUTA_EVIDENCIA = "auditoria/%s"
MOTIVO_EVIDENCIA = "evidencia del recibo externo"


def _entero_no_negativo(valor: object, nombre: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise ContratoViolado(
            "el recibo externo no declara un entero no negativo", campo=nombre, valor=valor
        )
    return valor


def _digesto_declarado(datos: Mapping[str, object]) -> Optional[str]:
    crudo = datos.get("digesto")
    if isinstance(crudo, dict):
        valor = crudo.get("sha256")
        return valor if isinstance(valor, str) else None
    if isinstance(crudo, str):
        return crudo
    return None


def _digesto_de_recibo_externo(datos: Mapping[str, object]) -> str:
    """El digesto canonico del recibo, sin su propio campo `digesto`.

    Es la misma regla que publica `custodia-toolkit`: sha256 del JSON canonico
    sin espacios y con claves ordenadas. Un tercero puede recomputarlo sin el
    adaptador y compararlo con los metadatos del DAG.
    """

    carga = {clave: valor for clave, valor in datos.items() if clave != "digesto"}
    return hashlib.sha256(_canonico(carga).encode("utf-8")).hexdigest()


def _normalizar_externo(
    datos: object,
) -> Tuple[Dict[str, object], Dict[str, object]]:
    """Separa el recibo fuente de la envoltura que le pone el caso.

    La fuente es lo que se digiere: en un recibo envuelto (`{"externo": ...,
    "origen": ...}`) el digesto cubre el recibo interno, no la envoltura. La
    envoltura solo aporta los extremos que el recibo del auditor no conoce.
    """

    if not isinstance(datos, Mapping):
        raise ContratoViolado("el recibo externo no es un objeto", valor=type(datos))
    crudo = dict(datos)
    if "externo" in crudo:
        interno = crudo.get("externo")
        if not isinstance(interno, Mapping):
            raise ContratoViolado("el recibo externo envuelto no es un objeto")
        fuente = dict(interno)
        normal = dict(interno)
        normal.update({clave: valor for clave, valor in crudo.items() if clave != "externo"})
        return normal, fuente
    return crudo, crudo


def _digesto_verificado(fuente: Mapping[str, object]) -> str:
    calculado = _digesto_de_recibo_externo(fuente)
    declarado = _digesto_declarado(fuente)
    if declarado is not None and declarado != calculado:
        raise ContratoViolado(
            "el digesto del recibo externo no se sigue de su cuerpo",
            declarado=declarado[:12],
            calculado=calculado[:12],
        )
    return calculado


def _pagina_evidencia(origen: str, digesto: str) -> Tuple[EntradaDeclarada, ...]:
    """La unica fila que un recibo con criticos puede dejar sin mentir.

    No es el catalogo que el proveedor entrego —eso no lo trae el recibo—: es
    la evidencia de que el recibo existe y de que su objeto no es el que el
    nodo declaro. El digesto de la fila es el del recibo, y el verificador
    externo lo vuelve a contar contra el recibo de procedencia.
    """

    return (
        EntradaDeclarada(
            ruta=RUTA_EVIDENCIA % origen,
            h=Hash(algoritmo=ALGORITMO, digest=digesto),
            motivo=MOTIVO_EVIDENCIA,
        ),
    )


def _rama_externa(
    datos: object, nodo: str, pagina_nodo: Sequence[EntradaDeclarada]
) -> Tuple[Recibo, str, Dict[str, object]]:
    normal, fuente = _normalizar_externo(datos)
    esquema = normal.get("esquema")
    if esquema not in ESQUEMAS_EXTERNOS:
        raise ContratoViolado(
            "el recibo externo no declara un esquema conocido", valor=esquema
        )
    origen = normal.get("origen")
    if not isinstance(origen, str) or not origen.strip():
        raise ContratoViolado("el recibo externo no declara origen", valor=origen)
    if origen == nodo:
        raise ContratoViolado("una rama de identidad no aporta un camino", nodo=nodo)
    destino = normal.get("destino", nodo)
    if destino != nodo:
        raise ContratoViolado(
            "el recibo externo no termina en el nodo de convergencia",
            destino=destino,
            nodo=nodo,
        )
    criticos = _entero_no_negativo(normal.get("criticos", 0), "criticos")
    no_medidos = _entero_no_negativo(normal.get("no_medidos", 0), "no_medidos")
    digesto = _digesto_verificado(fuente)
    pagina = _filas(normal.get("pagina_destino"))
    if criticos > 0 and not pagina:
        pagina = _pagina_evidencia(origen, digesto)
    esperado = digest_de_pagina(tuple(pagina_nodo))
    if criticos > 0:
        leido = digest_de_pagina(pagina)
        if leido == esperado:
            raise ContratoViolado(
                "un recibo con criticos no puede dejar la pagina del nodo", rama=origen
            )
        tramo = Tramo(
            origen=origen,
            destino=destino,
            veredicto=VeredictoDeComposicion.DIVERGENTE,
            pagina_destino=pagina,
        )
    elif no_medidos > 0 or not pagina:
        tramo = Tramo(
            origen=origen, destino=destino, veredicto=VeredictoDeComposicion.NO_MEDIDA
        )
    else:
        leido = digest_de_pagina(pagina)
        veredicto = (
            VeredictoDeComposicion.INTACTA
            if leido == esperado
            else VeredictoDeComposicion.DIVERGENTE
        )
        tramo = Tramo(
            origen=origen,
            destino=destino,
            veredicto=veredicto,
            pagina_origen=pagina,
            pagina_destino=pagina,
        )
    return Recibo(tramos=(tramo,)), digesto, fuente


def _salida_externa(
    datos: object, nodo: str, pagina_nodo: Sequence[EntradaDeclarada]
) -> Tuple[Recibo, str, Dict[str, object]]:
    normal, fuente = _normalizar_externo(datos)
    esquema = normal.get("esquema")
    if esquema not in ESQUEMAS_EXTERNOS:
        raise ContratoViolado(
            "el recibo externo no declara un esquema conocido", valor=esquema
        )
    origen = normal.get("origen", nodo)
    if origen != nodo:
        raise ContratoViolado(
            "la salida externa no empieza en el nodo de convergencia",
            origen=origen,
            nodo=nodo,
        )
    destino = normal.get("destino")
    if not isinstance(destino, str) or not destino.strip() or destino == nodo:
        raise ContratoViolado("la salida externa no declara destino", valor=destino)
    criticos = _entero_no_negativo(normal.get("criticos", 0), "criticos")
    no_medidos = _entero_no_negativo(normal.get("no_medidos", 0), "no_medidos")
    digesto = _digesto_verificado(fuente)
    pagina = _filas(normal.get("pagina_origen"))
    if criticos > 0 and not pagina:
        pagina = _pagina_evidencia(origen, digesto)
    esperado = digest_de_pagina(tuple(pagina_nodo))
    if criticos > 0:
        leido = digest_de_pagina(pagina)
        if leido == esperado:
            raise ContratoViolado(
                "una salida con criticos no puede leer la pagina del nodo", destino=destino
            )
        tramo = Tramo(
            origen=nodo,
            destino=destino,
            veredicto=VeredictoDeComposicion.DIVERGENTE,
            pagina_origen=pagina,
            pagina_destino=pagina,
        )
    elif no_medidos > 0 or not pagina:
        tramo = Tramo(
            origen=nodo, destino=destino, veredicto=VeredictoDeComposicion.NO_MEDIDA
        )
    else:
        leido = digest_de_pagina(pagina)
        veredicto = (
            VeredictoDeComposicion.INTACTA
            if leido == esperado
            else VeredictoDeComposicion.DIVERGENTE
        )
        tramo = Tramo(
            origen=nodo,
            destino=destino,
            veredicto=veredicto,
            pagina_origen=pagina,
            pagina_destino=pagina,
        )
    return Recibo(tramos=(tramo,)), digesto, fuente


def _preparar_caso(
    caso: Mapping[str, object],
) -> Tuple[
    str,
    Tuple[EntradaDeclarada, ...],
    List[Tuple[Recibo, str, Dict[str, object]]],
    Optional[Tuple[Recibo, str, Dict[str, object]]],
]:
    if not isinstance(caso, Mapping):
        raise ContratoViolado("el caso no es un objeto", valor=type(caso))
    nodo = caso.get("nodo")
    if not isinstance(nodo, str) or not nodo.strip():
        raise ContratoViolado("el caso no declara nodo de convergencia", valor=nodo)
    filas = _filas(caso.get("pagina"))
    if not filas:
        raise ContratoViolado("el caso no declara la pagina del nodo", nodo=nodo)
    crudas = caso.get("ramas")
    if not isinstance(crudas, list) or len(crudas) < 2:
        raise ContratoViolado("el caso no trae al menos dos ramas externas")
    pares = [_rama_externa(crudo, nodo, filas) for crudo in crudas]
    salida_cruda = caso.get("salida")
    salida = None
    if salida_cruda is not None:
        salida = _salida_externa(salida_cruda, nodo, filas)
    return nodo, filas, pares, salida


def componer_desde_externos(caso: Mapping[str, object]) -> ReciboDag:
    """Compone un DAG leyendo recibos externos, sin pedirles el dialecto interno.

    `criticos > 0` situa la rama con la pagina de evidencia del recibo, de modo
    que la frontera se rompe y la rama se nombra; `no_medidos > 0` o la ausencia
    de pagina publican `sin_medir`, que no conserva. Un recibo sin criticos cuya
    pagina no es la del nodo se publica `divergente`: la pagina manda sobre el
    contador, porque es lo unico que un tercero puede volver a contar.
    """

    nodo, filas, pares, salida = _preparar_caso(caso)
    ordenadas = sorted(pares, key=lambda par: _clave_de_rama(par[0]))
    etiquetas = _etiquetas(tuple(par[0] for par in ordenadas))
    metadatos = [(etiqueta, par[1]) for etiqueta, par in zip(etiquetas, ordenadas)]
    if salida is not None:
        metadatos.append(
            ("salida:%s->%s" % (salida[0].origen, salida[0].destino), salida[1])
        )
    return componer_dag(
        tuple(par[0] for par in pares),
        nodo,
        filas,
        salida[0] if salida is not None else None,
        metadatos=tuple(sorted(metadatos)),
    )


def procedencia_de_externos(
    caso: Mapping[str, object],
) -> Tuple[Tuple[str, Mapping[str, object], str], ...]:
    """`(etiqueta canonica, recibo fuente, digesto)` para el verificador externo.

    Es la misma cuenta que `componer_desde_externos` hace para los metadatos,
    pero devuelve el recibo entero: el paquete B2B lo publica en
    `procedencia.json` y el verificador independiente lo vuelve a digerir.
    """

    nodo, _filas_nodo, pares, salida = _preparar_caso(caso)
    ordenadas = sorted(pares, key=lambda par: _clave_de_rama(par[0]))
    etiquetas = _etiquetas(tuple(par[0] for par in ordenadas))
    salida_etiquetas: List[Tuple[str, Mapping[str, object], str]] = [
        (etiqueta, par[2], par[1]) for etiqueta, par in zip(etiquetas, ordenadas)
    ]
    if salida is not None:
        salida_etiquetas.append(
            (
                "salida:%s->%s" % (salida[0].origen, salida[0].destino),
                salida[2],
                salida[1],
            )
        )
    return tuple(sorted(salida_etiquetas, key=lambda entrada: entrada[0]))
