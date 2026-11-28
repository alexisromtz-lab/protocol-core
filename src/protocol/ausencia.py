"""src/protocol/ausencia.py — Anillo 3: probar que una ruta **no** esta declarada.

Los anillos anteriores adjudican presencias. `predicado` pregunta si un recibo
emitido conserva su identidad; `ubicacion` pregunta si un arbol conserva los
bytes que un manifiesto declara. Falta la pregunta que todo auditor hace y que
ningun verificador de hashes contesta: **¿puedes probar que esto NO esta?**

No es la negacion de `ubicacion`. La presencia se decide contra el arbol; la
ausencia se decide contra la **pagina**, y son dos sujetos distintos. De ahi
salen las tres tesis de este modulo.

1. **La ausencia es un predicado del orden, no del arbol.** Un «no existe
   ningun elemento con la propiedad P» solo se decide agotando el conjunto. Pero
   «la ruta q no es una fila de M» se decide sobre M, que es finito y explicito.
   El testigo es un intervalo: la fila mayor que q y la menor que q, **adyacentes
   en el orden canonico**. Sin adyacencia el testigo no prueba nada: dos filas
   cualesquiera no acotan, porque cualquier q cae entre alguna pareja.

2. **La adyacencia no se verifica con dos filas.** Se verifica teniendo la
   pagina entera (`Pagina`) o teniendo un compromiso que ate la posicion
   (Merkle, `testigo_merkle`). De ahi los dos dialectos de testigo y el coste
   declarado de cada uno: autenticar la pagina cuesta O(n) una vez, y entonces
   cada consulta cuesta O(1); con raiz Merkle el testigo cuesta O(log n) y se
   verifica **sin** la pagina. El `O(1)` sin mas es falso: ignora la
   autenticacion.

3. **Una pagina con huecos no prueba ausencia.** Una fila redactada (`<...>`) no
   es un nombre: el orden tiene un agujero y q podria caer dentro del agujero.
   El modulo responde `NO_MEDIDA`, no `AUSENTE`.

Y una cuarta, que no es de este modulo pero lo condiciona: el orden de la pagina
es sobre **cadenas**; el orden del sistema de archivos puede ser sobre cadenas
**plegadas a minusculas**. Donde el volumen colapsa el caso, `a.txt` y `A.txt`
designan un archivo. La pagina prueba `a.txt ∉ M` y el arbol tiene esos bytes. El
acto `examples/verificar_ausencia.py` publica ese regimen en vez de elegir uno.

Falsadores: P-48 a P-57 en `tests/test_ausencia.py`.
"""

from __future__ import annotations

import bisect
import hashlib
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .types import ContratoViolado, RutaRelativa
from .ubicacion import EntradaDeclarada, Manifiesto

#: El orden que este modulo usa, con nombre y no por omision. Es el del
#: protocolo (§2.1: alfabeto ASCII, forma canonica NFC), no el del volumen: un
#: orden sin declarar hace que dos verificadores honestos coloquen q en dos
#: intervalos distintos sobre la misma pagina.
ORDEN_DECLARADO = "colacion C sobre bytes UTF-8 (alfabeto §2.1: NFC es la identidad)"

#: La forma canonica de la pagina, y por tanto lo que su digest autentica. Es una
#: entrada declarada: dos serializaciones distintas del mismo contenido dan dos
#: digests y el testigo deja de viajar.
FORMATO_CANONICO = "%s  %s\n"

#: Prefijos de dominio de RFC 6962. Sin ellos, una hoja puede reenviarse como
#: nodo interno y el arbol deja de comprometer una secuencia.
HOJA = b"\x00"
NODO = b"\x01"

VECINO_AUSENTE = "\u22a5"


class VeredictoDeAusencia(str, Enum):
    """Veredicto de la pregunta negativa. Otra pregunta, otro veredicto.

    No se reutiliza `VeredictoDeUbicacion`: alli `no_medida` significa «el
    universo no indexa esta ruta» y aqui «el orden tiene un hueco» o «nadie
    miro». Mismo nombre, dos sujetos.

    Una entrada invalida **no es un veredicto** (ley 22): se levanta
    `ContratoViolado` y el acto sale con RC 2.
    """

    AUSENTE = "ausente"
    PRESENTE = "presente"
    NO_MEDIDA = "no_medida"


def canonizar(ruta: str) -> Tuple[str, bool]:
    """La ruta en la forma que el orden usa, y si traia prefijo `./`.

    Fuera del alfabeto de §2.1 no hay orden declarado que consultar, asi que no
    hay prueba: se levanta. Devolver `AUSENTE` para `ñ.txt` seria demostrar una
    ausencia en un orden que nadie definio.
    """

    if not isinstance(ruta, str) or ruta == "":
        raise ContratoViolado("la consulta no declara ruta", valor=ruta)
    limpia = ruta
    prefijada = False
    while limpia.startswith("./"):
        limpia = limpia[2:]
        prefijada = True
    if limpia == "":
        raise ContratoViolado("la consulta se reduce a vacio", valor=ruta)
    RutaRelativa(limpia)
    return limpia, prefijada


def _clave(ruta: str) -> bytes:
    """Clave de orden byte a byte, la misma que `RutaRelativa.clave_bytes`."""

    return ruta.encode("utf-8")


def _digest_pagina(filas: Sequence[EntradaDeclarada]) -> str:
    texto = "".join(FORMATO_CANONICO % (f.h.digest, f.ruta) for f in filas)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Pagina:
    """El manifiesto como **secuencia ordenada**, que es lo que la ausencia usa.

    `filas` esta siempre en orden canonico, venga ordenado o no el archivo. Si no
    venia, `desordenada` lo publica: el testigo lleva indices de **esta**
    secuencia, no de las lineas del archivo, y sin declararlo un tercero
    comprobaria los indices contra su copia y no contra el orden.

    `redactadas` cuenta las filas cuya ruta es un marcador (`<...>`). Cualquier
    valor mayor que 0 degrada toda consulta a `NO_MEDIDA`: un hueco en el orden
    no se puede acotar.

    Una pagina vacia **se levanta**. `∀ p ∈ ∅` es cierto, de modo que una
    implementacion ingenua responderia «ausente» a cualquier consulta sobre un
    manifiesto de cero filas: el falso verde mas barato que existe.
    """

    filas: Tuple[EntradaDeclarada, ...]
    digest: str
    declarado: Tuple[EntradaDeclarada, ...] = ()
    desordenada: bool = False
    redactadas: int = 0

    def __post_init__(self) -> None:
        if not self.filas:
            raise ContratoViolado("una pagina sin filas no prueba ninguna ausencia")
        for previa, actual in zip(self.filas, self.filas[1:]):
            if not _clave(previa.ruta) < _clave(actual.ruta):
                raise ContratoViolado(
                    "la pagina no esta en orden canonico", previa=previa.ruta, actual=actual.ruta
                )
        if not isinstance(self.digest, str) or len(self.digest) != 64:
            raise ContratoViolado("la pagina no declara digest", valor=self.digest)


def pagina_desde_manifiesto(manifiesto: Manifiesto) -> Pagina:
    """Construye la secuencia canonica a partir del manifiesto leido."""

    declarado = tuple(manifiesto.filas)
    filas = tuple(sorted(declarado, key=lambda f: _clave(f.ruta)))
    return Pagina(
        filas=filas,
        digest=_digest_pagina(filas),
        declarado=declarado,
        desordenada=filas != declarado,
        redactadas=sum(1 for f in filas if f.opaca),
    )


@dataclass(frozen=True)
class Testigo:
    """Lo que un verificador necesita para creer `AUSENTE` sin buscar.

    `posicion` es el indice que q ocupa (`PRESENTE`) u ocuparia (`AUSENTE`) en
    `Pagina.filas`. `anterior` y `siguiente` son las dos filas adyacentes; en los
    extremos, una de las dos es `None` y la prueba sigue siendo valida —una sola
    cola basta cuando q cae fuera del rango declarado—.
    """

    consulta: str
    estado: VeredictoDeAusencia
    posicion: int
    anterior: Optional[EntradaDeclarada]
    siguiente: Optional[EntradaDeclarada]
    digest_pagina: str
    motivo: str = ""

    def intervalo(self) -> str:
        izq = '"%s"' % self.anterior.ruta if self.anterior is not None else VECINO_AUSENTE
        der = '"%s"' % self.siguiente.ruta if self.siguiente is not None else VECINO_AUSENTE
        return "%s < %s < %s" % (izq, self.consulta, der)


def consultar(pagina: Pagina, consulta: str) -> Testigo:
    """El testigo de `consulta` contra la pagina. Funcion pura, sin disco."""

    if not isinstance(pagina, Pagina):
        raise ContratoViolado("la consulta no se hace contra una Pagina", valor=type(pagina))
    q, _ = canonizar(consulta)
    if pagina.redactadas:
        return Testigo(
            consulta=q,
            estado=VeredictoDeAusencia.NO_MEDIDA,
            posicion=-1,
            anterior=None,
            siguiente=None,
            digest_pagina=pagina.digest,
            motivo="la pagina tiene %d filas redactadas: el orden tiene un hueco" % pagina.redactadas,
        )
    claves = [_clave(f.ruta) for f in pagina.filas]
    clave = _clave(q)
    i = bisect.bisect_left(claves, clave)
    if i < len(claves) and claves[i] == clave:
        return Testigo(
            consulta=q,
            estado=VeredictoDeAusencia.PRESENTE,
            posicion=i,
            anterior=pagina.filas[i],
            siguiente=None,
            digest_pagina=pagina.digest,
            motivo="la fila %d declara la ruta" % i,
        )
    anterior = pagina.filas[i - 1] if i > 0 else None
    siguiente = pagina.filas[i] if i < len(pagina.filas) else None
    motivo = (
        "entre las filas %d y %d" % (i - 1, i)
        if anterior is not None and siguiente is not None
        else ("antes de la primera fila" if siguiente is not None else "despues de la ultima fila")
    )
    return Testigo(
        consulta=q,
        estado=VeredictoDeAusencia.AUSENTE,
        posicion=i,
        anterior=anterior,
        siguiente=siguiente,
        digest_pagina=pagina.digest,
        motivo=motivo,
    )


def verificar(pagina: Pagina, testigo: Testigo) -> bool:
    """Comprueba el testigo **sin buscar**: lee solo las filas que el testigo nombra.

    Compara la pagina autenticada contra `digest_pagina` —que es lo que ata el
    testigo a una pagina concreta— y luego comprueba adyacencia por indice. No
    recorre la pagina: por eso vale O(1) por consulta una vez que la pagina esta
    autenticada, y por eso `autenticar` es una operacion aparte y se declara.
    """

    if testigo.digest_pagina != pagina.digest:
        return False
    if pagina.redactadas:
        return False
    n = len(pagina.filas)
    i = testigo.posicion
    if testigo.estado is VeredictoDeAusencia.PRESENTE:
        return 0 <= i < n and pagina.filas[i] == testigo.anterior
    if testigo.estado is not VeredictoDeAusencia.AUSENTE:
        return False
    if not 0 <= i <= n:
        return False
    anterior = pagina.filas[i - 1] if i > 0 else None
    siguiente = pagina.filas[i] if i < n else None
    if anterior != testigo.anterior or siguiente != testigo.siguiente:
        return False
    clave = _clave(testigo.consulta)
    if anterior is not None and not _clave(anterior.ruta) < clave:
        return False
    if siguiente is not None and not clave < _clave(siguiente.ruta):
        return False
    return True


@dataclass(frozen=True)
class TestigoDePrefijo:
    """Lo que un verificador necesita para creer que **ninguna** fila cuelga de un prefijo.

    Un prefijo no es una ruta: «`node_modules/` no viaja» es un enunciado sobre
    un conjunto y no sobre una fila, y por eso no comparte testigo con `Testigo`.
    Reutilizarlo haria que un mismo objeto respondiera por dos sujetos: `verificar`
    mide un hueco entre dos filas y esto mide el **vecino de una cota inferior**.

    `posicion` es el indice de la cota en `Pagina.filas` —donde esta o donde
    entraria— y `siguiente` es la unica fila que hay que leer para decidir. En
    `PRESENTE`, `siguiente` **es** la fila que cuelga: el testigo de lo contrario.
    """

    prefijo: str
    estado: VeredictoDeAusencia
    posicion: int
    anterior: Optional[EntradaDeclarada]
    siguiente: Optional[EntradaDeclarada]
    digest_pagina: str
    motivo: str = ""

    def cota(self) -> str:
        izq = '"%s"' % self.anterior.ruta if self.anterior is not None else VECINO_AUSENTE
        der = '"%s"' % self.siguiente.ruta if self.siguiente is not None else VECINO_AUSENTE
        return '%s < "%s" < %s' % (izq, self.prefijo, der)


def canonizar_prefijo(prefijo: str) -> str:
    """Un prefijo es un fragmento de ruta, no una ruta: admite la barra final.

    `RutaRelativa` rechaza `node_modules/` porque una ruta con componente vacio no
    denota archivo. Un prefijo si: la barra no es cosmetica, **excluye la entrada
    `node_modules` del conjunto**. Sin barra el prefijo es de bytes, y entonces
    `node_modules` tambien cubre `node_modules.bak`, que es lo que una politica de
    exclusion suele querer decir. Las dos preguntas son distintas y las elige quien
    las hace; el acto publica en cual decidio.
    """

    if not isinstance(prefijo, str) or prefijo == "":
        raise ContratoViolado("el prefijo no declara ruta", valor=prefijo)
    limpia = prefijo
    while limpia.startswith("./"):
        limpia = limpia[2:]
    barra = limpia.endswith("/")
    cuerpo = limpia[:-1] if barra else limpia
    if cuerpo == "":
        raise ContratoViolado(
            "el prefijo se reduce a la raiz: el arbol entero no es una exclusion", valor=prefijo
        )
    RutaRelativa(cuerpo)
    return cuerpo + "/" if barra else cuerpo


#: Las llaves del bloque de alcance. Se declaran aqui porque el bloque es un
#: objeto del protocolo, no una convencion del acto que lo escribe. `motivos` es
#: opcional: sin el, el bloque es el de siempre y los recibos ya firmados siguen
#: cerrando.
LLAVES_DEL_ALCANCE = ("rutas_excluidas", "prefijos_excluidos", "motivos")


def _canonizar_exclusion(valor: str) -> str:
    """La forma canonica de un elemento del alcance sin saber de que lista es.

    Ruta y prefijo se distinguen por la barra final —`canonizar_prefijo` la admite
    y `canonizar` no—, asi que se intenta primero como ruta y despues como
    prefijo. Dos formas de escribir lo mismo tienen que dar la misma llave, o el
    motivo de `./node_modules/` no justificaria a `node_modules/`.
    """

    try:
        return canonizar(valor)[0]
    except ContratoViolado:
        return canonizar_prefijo(valor)


def canonizar_alcance(
    rutas: Sequence[str] = (),
    prefijos: Sequence[str] = (),
    motivos: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """El alcance como **conjunto**: sin repetidos y en el orden declarado del protocolo.

    «Nada bajo `node_modules/`» no es una fila, es un enunciado sobre un conjunto,
    y por tanto lo que viaja firmado tiene que ser el conjunto y no la lista con
    la que alguien lo tecleo. Se deduce y se ordena por bytes UTF-8 —el mismo
    orden que `ORDEN_DECLARADO`— de modo que dos emisores que excluyen lo mismo
    producen los mismos bytes y, con la misma llave, la misma firma. Sin esto el
    orden de los argumentos entraria en el canon y la firma mediria la linea de
    comandos, no el alcance.

    No se publica un digest del bloque: sus listas **son** la fuente, y un digest
    derivado de ellas no puede discrepar de ellas —seria el numero que se cree a
    si mismo que `sha256_entrada` fue descartado por ser—. Lo que ata el alcance
    es la firma del recibo entero, que ya cubre hasta las llaves que el nucleo no
    conoce.

    `motivos` —opcional— es una **funcion total** del conjunto de exclusiones a un
    texto no vacio: ni una exclusion anonima ni un motivo huerfano. Lo que eso
    mide es la forma, no el fondo. La firma no afirma que el motivo sea cierto;
    afirma que quien firma no puede negar haberlo escrito. La diferencia importa:
    una auditoria sin motivos deja agujeros que nadie reclama, y un motivo firmado
    convierte cada agujero en una atribucion.
    """

    def ordenadas(valores: Sequence[str], canonizar_uno) -> List[str]:
        limpios = {canonizar_uno(valor) for valor in valores}
        return sorted(limpios, key=lambda valor: valor.encode("utf-8"))

    excluidas = ordenadas(rutas, lambda ruta: canonizar(ruta)[0])
    prefijadas = ordenadas(prefijos, canonizar_prefijo)
    bloque: Dict[str, Any] = {"rutas_excluidas": excluidas, "prefijos_excluidos": prefijadas}
    if not motivos:
        return bloque

    universo = set(excluidas) | set(prefijadas)
    justificadas: Dict[str, str] = {}
    for declarada, texto in motivos.items():
        clave = _canonizar_exclusion(declarada)
        if clave not in universo:
            raise ContratoViolado(
                "el motivo justifica lo que no se excluyo: %s" % declarada, valor=declarada
            )
        if clave in justificadas:
            raise ContratoViolado("dos motivos para la misma exclusion: %s" % clave, valor=declarada)
        if not isinstance(texto, str) or texto.strip() == "":
            raise ContratoViolado("el motivo de %s esta vacio" % clave, valor=texto)
        justificadas[clave] = texto.strip()
    anonimas = sorted(universo - set(justificadas), key=lambda valor: valor.encode("utf-8"))
    if anonimas:
        raise ContratoViolado(
            "el alcance excluye sin motivo: %s | o se justifica el conjunto o no se declara"
            % ", ".join(anonimas),
            valor=anonimas[0],
        )
    bloque["motivos"] = {
        clave: justificadas[clave]
        for clave in sorted(justificadas, key=lambda valor: valor.encode("utf-8"))
    }
    return bloque


def consultar_prefijo(pagina: Pagina, prefijo: str) -> TestigoDePrefijo:
    """El testigo de un prefijo. Funcion pura: decide leyendo **una** fila, la de la cota.

    Teorema, y es el mismo intervalo de `consultar` con el vecino probado por
    prefijo en vez de por hueco. En una secuencia ordenada por bytes, ninguna fila
    empieza por `p` si y solo si `p` no es fila y su sucesor inmediato `v` no
    empieza por `p`.

    - Toda `r` con prefijo `p` cumple `p < r`, luego vive en `[i, n)`: **nada por
      debajo de la cota puede colgar de `p`**. Por eso basta mirar hacia arriba, y
      por eso el testigo no necesita la pagina entera.
    - Si `v` no empieza por `p`, difiere de `p` en la primera posicion `k` con
      `v[k] > p[k]`; entonces toda `r` con prefijo `p` tiene `r[k] = p[k] < v[k]`,
      o sea `r < v`. Y entre `p` y su sucesor no hay fila. No hay ninguna.
    - Si `v` empieza por `p`, `v` es el testigo de lo contrario: una fila.

    El caso de una ruta suelta es este con `p = q`: la busqueda de vecinos no
    distingue los dos enunciados, y confundirlos hacia el lado comodo es lo que
    convierte «no viaja el archivo» en «no viaja nada de lo que hay debajo».
    """

    if not isinstance(pagina, Pagina):
        raise ContratoViolado("la consulta no se hace contra una Pagina", valor=type(pagina))
    p = canonizar_prefijo(prefijo)
    if pagina.redactadas:
        return TestigoDePrefijo(
            prefijo=p,
            estado=VeredictoDeAusencia.NO_MEDIDA,
            posicion=-1,
            anterior=None,
            siguiente=None,
            digest_pagina=pagina.digest,
            motivo="la pagina tiene %d filas redactadas: una exclusion no se prueba sobre un hueco"
            % pagina.redactadas,
        )
    claves = [_clave(f.ruta) for f in pagina.filas]
    cota = _clave(p)
    i = bisect.bisect_left(claves, cota)
    anterior = pagina.filas[i - 1] if i > 0 else None
    siguiente = pagina.filas[i] if i < len(pagina.filas) else None
    if siguiente is not None and _clave(siguiente.ruta).startswith(cota):
        return TestigoDePrefijo(
            prefijo=p,
            estado=VeredictoDeAusencia.PRESENTE,
            posicion=i,
            anterior=anterior,
            siguiente=siguiente,
            digest_pagina=pagina.digest,
            motivo="la fila %d cuelga del prefijo" % i,
        )
    if anterior is None:
        motivo = "antes de la primera fila que sube de la cota"
    elif siguiente is None:
        motivo = "despues de la ultima fila"
    else:
        motivo = "entre las filas %d y %d" % (i - 1, i)
    return TestigoDePrefijo(
        prefijo=p,
        estado=VeredictoDeAusencia.AUSENTE,
        posicion=i,
        anterior=anterior,
        siguiente=siguiente,
        digest_pagina=pagina.digest,
        motivo=motivo,
    )


def verificar_prefijo(pagina: Pagina, testigo: TestigoDePrefijo) -> bool:
    """Comprueba el testigo **sin buscar**: lee la cota y su vecino, nada mas.

    Vuelve a medir las dos premisas del teorema en vez de creerse el estado
    declarado. Que `siguiente` empiece o no por el prefijo **es** el veredicto: un
    testigo que lo declare al reves se refuta aqui, y no hace falta recorrer la
    pagina para saberlo.
    """

    if not isinstance(testigo, TestigoDePrefijo):
        return False
    if testigo.digest_pagina != pagina.digest:
        return False
    if pagina.redactadas:
        return False
    n = len(pagina.filas)
    i = testigo.posicion
    if not 0 <= i <= n:
        return False
    anterior = pagina.filas[i - 1] if i > 0 else None
    siguiente = pagina.filas[i] if i < n else None
    if anterior != testigo.anterior or siguiente != testigo.siguiente:
        return False
    cota = _clave(testigo.prefijo)
    if anterior is not None and not _clave(anterior.ruta) < cota:
        return False
    cuelga = siguiente is not None and _clave(siguiente.ruta).startswith(cota)
    if testigo.estado is VeredictoDeAusencia.PRESENTE:
        return cuelga
    if testigo.estado is not VeredictoDeAusencia.AUSENTE:
        return False
    return not cuelga


def autenticar(pagina: Pagina) -> str:
    """El digest de la pagina, recalculado. Cuesta O(n) y se hace una vez.

    Declararlo aparte es el punto: `verificar` compara contra el digest que el
    testigo trae, y ese digest solo vale lo que valga la fuente de la que el
    verificador lo obtuvo. Si el testigo trae su propio digest, no se verifica
    nada; hay que contrastarlo con el ancla.
    """

    return _digest_pagina(pagina.filas)


# ---------------------------------------------------------------------------
# Dialecto transferible: raiz Merkle sobre la secuencia (RFC 6962)
# ---------------------------------------------------------------------------


def _mayor_potencia_de_dos_menor(n: int) -> int:
    k = 1
    while k * 2 < n:
        k *= 2
    return k


def _hoja(fila: EntradaDeclarada) -> bytes:
    datos = _clave(fila.ruta) + b"\x00" + fila.h.digest.encode("ascii")
    return hashlib.sha256(HOJA + datos).digest()


def raiz_merkle(pagina: Pagina) -> str:
    """El compromiso de la secuencia. `tamano` viaja con la raiz, no dentro."""

    return _raiz([_hoja(f) for f in pagina.filas]).hex()


def _raiz(hojas: Sequence[bytes]) -> bytes:
    if len(hojas) == 1:
        return hojas[0]
    k = _mayor_potencia_de_dos_menor(len(hojas))
    return hashlib.sha256(NODO + _raiz(hojas[:k]) + _raiz(hojas[k:])).digest()


def _prueba(hojas: Sequence[bytes], i: int) -> Tuple[bytes, ...]:
    if len(hojas) == 1:
        return ()
    k = _mayor_potencia_de_dos_menor(len(hojas))
    if i < k:
        return _prueba(hojas[:k], i) + (_raiz(hojas[k:]),)
    return _prueba(hojas[k:], i - k) + (_raiz(hojas[:k]),)


def _reconstruir(hoja: bytes, camino: Tuple[bytes, ...], i: int, n: int) -> Optional[bytes]:
    """La raiz que explicaria `hoja` en la posicion `i` de una secuencia de `n`."""

    if n == 1:
        return hoja if not camino else None
    if not camino:
        return None
    k = _mayor_potencia_de_dos_menor(n)
    if i < k:
        sub = _reconstruir(hoja, camino[:-1], i, k)
        return None if sub is None else hashlib.sha256(NODO + sub + camino[-1]).digest()
    sub = _reconstruir(hoja, camino[:-1], i - k, n - k)
    return None if sub is None else hashlib.sha256(NODO + camino[-1] + sub).digest()


@dataclass(frozen=True)
class TestigoMerkle:
    """Ausencia transferible: se verifica **sin** la pagina, con la raiz.

    Aqui esta lo que la pagina no puede dar: probar «q no esta» a quien no debe
    recibir el inventario. El coste es O(log n) digests, no O(1), y la
    adyacencia la garantiza la posicion: el arbol compromete una secuencia, de
    modo que dos hojas en `i` y `i+1` no admiten nada en medio.
    """

    consulta: str
    estado: VeredictoDeAusencia
    posicion: int
    raiz: str
    tamano: int
    hoja_anterior: Optional[Tuple[str, str]] = None
    camino_anterior: Tuple[str, ...] = ()
    hoja_siguiente: Optional[Tuple[str, str]] = None
    camino_siguiente: Tuple[str, ...] = ()


def testigo_merkle(pagina: Pagina, consulta: str) -> TestigoMerkle:
    t = consultar(pagina, consulta)
    if t.estado is not VeredictoDeAusencia.AUSENTE:
        if t.estado is VeredictoDeAusencia.PRESENTE:
            return TestigoMerkle(
                consulta=t.consulta,
                estado=t.estado,
                posicion=t.posicion,
                raiz=raiz_merkle(pagina),
                tamano=len(pagina.filas),
            )
        return TestigoMerkle(
            consulta=t.consulta, estado=t.estado, posicion=-1, raiz=raiz_merkle(pagina), tamano=len(pagina.filas)
        )
    hojas = [_hoja(f) for f in pagina.filas]
    i = t.posicion
    anterior = None
    camino_anterior: Tuple[str, ...] = ()
    if i > 0:
        anterior = (pagina.filas[i - 1].ruta, pagina.filas[i - 1].h.digest)
        camino_anterior = tuple(h.hex() for h in _prueba(hojas, i - 1))
    siguiente = None
    camino_siguiente: Tuple[str, ...] = ()
    if i < len(hojas):
        siguiente = (pagina.filas[i].ruta, pagina.filas[i].h.digest)
        camino_siguiente = tuple(h.hex() for h in _prueba(hojas, i))
    return TestigoMerkle(
        consulta=t.consulta,
        estado=t.estado,
        posicion=i,
        raiz=raiz_merkle(pagina),
        tamano=len(hojas),
        hoja_anterior=anterior,
        camino_anterior=camino_anterior,
        hoja_siguiente=siguiente,
        camino_siguiente=camino_siguiente,
    )


def verificar_merkle(testigo: TestigoMerkle) -> bool:
    """Verifica el testigo contra su raiz. No necesita la pagina.

    Comprueba cuatro cosas y ninguna sobra: que las dos inclusiones llegan a la
    raiz, que las dos posiciones son consecutivas, que la consulta cae
    estrictamente entre las dos rutas, y que el estado es `AUSENTE`. Sin la
    ultima, un testigo de presencia verificado como ausencia seria un falso
    verde con firma.
    """

    if testigo.estado is not VeredictoDeAusencia.AUSENTE:
        return False
    if testigo.tamano < 1 or not 0 <= testigo.posicion <= testigo.tamano:
        return False
    i = testigo.posicion
    if i > 0:
        if testigo.hoja_anterior is None:
            return False
        ruta, digest = testigo.hoja_anterior
        hoja = hashlib.sha256(HOJA + _clave(ruta) + b"\x00" + digest.encode("ascii")).digest()
        camino = tuple(bytes.fromhex(h) for h in testigo.camino_anterior)
        if _reconstruir(hoja, camino, i - 1, testigo.tamano) != _raiz_de(testigo.raiz):
            return False
        if not _clave(ruta) < _clave(testigo.consulta):
            return False
    elif testigo.hoja_anterior is not None:
        return False
    if i < testigo.tamano:
        if testigo.hoja_siguiente is None:
            return False
        ruta, digest = testigo.hoja_siguiente
        hoja = hashlib.sha256(HOJA + _clave(ruta) + b"\x00" + digest.encode("ascii")).digest()
        camino = tuple(bytes.fromhex(h) for h in testigo.camino_siguiente)
        if _reconstruir(hoja, camino, i, testigo.tamano) != _raiz_de(testigo.raiz):
            return False
        if not _clave(testigo.consulta) < _clave(ruta):
            return False
    elif testigo.hoja_siguiente is not None:
        return False
    return True


def _raiz_de(hexadecimal: str) -> Optional[bytes]:
    try:
        return bytes.fromhex(hexadecimal)
    except ValueError:
        return None
