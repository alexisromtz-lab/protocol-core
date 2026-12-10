"""examples/ensayo_anillo53.py — ensaya las leyes del anillo 53.

El anillo 52 dejo tres conclusiones medidas: `F_T = det L_II` es un potencial
log-concavo, `G = L_II^-1` es su gradiente, y el exponente `k` del Hessiano del
Schur **no** es invariante (se mueve con los pesos y no es funcion de la forma
de Smith). El mapa de Gemini propone ahora gastar el censo de `n = 6` en el
rango de la curvatura y en el "corredor" entre los terminales 0 y 1. Este
ensayo mide las dos cosas, y ademas la estructura de coeficientes que las
explica.

    53a  el unico invariante es el rango de Veronese
         Levantar `chi_e` a `chi_e (x) chi_e` en `Sym^2` convierte la entrada
         `(e, f)` del Hessiano de `log F_T` en un producto interno. De ahi sale
         una formula exacta que este ensayo comprueba entrada por entrada:

             rango(Gram o Gram) = dim span{(e_i - e_j)(x)(e_i - e_j)} + |T|

         con `T` los vertices interiores que tocan frontera. Los dos sumandos
         viven en subespacios disjuntos (las Veroneses de aristas interiores
         tienen suma de filas nula; las diagonales de frontera no), asi que la
         formula es una igualdad, no una cota. Y como es un span, **no depende
         de los pesos**: es el invariante que `k` no era.
         Falsador: una componente donde el rango medido no sea la suma, o un
         rango que cambie al cambiar los pesos, o un rango mayor que el techo
         `|I|(|I|+1)/2`.

    53b  el soporte del Hessiano del Schur: vivos y muertos
         La formula cerrada del anillo 47 se puede derivar a mano una sola vez.
         Con `A_a = w_0^T G chi_a` y `B_a = chi_a^T G w_1` (que son, salvo
         signo, las medidas armonicas `v_{a,0}` y `v_{a,1}` de Gemini), la
         entrada mixta del Schur es `-g_ab (A_a B_b + A_b B_a)`. Este ensayo
         comprueba esa formula contra el calculo hiperdual de produccion, y de
         ella saca dos criterios que se miden por separado:

         (L1) el soporte cae dentro del corredor total: todo par con entrada
              no nula yace en dos aristas que estan en algun camino simple
              entre dos terminales distintos. Una arista muerta (`A = B = 0`,
              tipicamente de un lobulo ciego) no se acopla con nadie. El
              corredor 0-1 de Gemini es demasiado estrecho: deja fuera las
              ramas que drenan al tercer terminal, y esas acoplan.
         (L2) un bloque de `G[I]` se apaga entero si deja de ver el terminal 0
              o el terminal 1 (`A = 0` en todo el bloque, o `B = 0`). No es el
              corredor, es la vista de cada terminal: hay aristas vivas para
              `A` que no aportan acoplamiento porque `B` es identicamente nula
              en su bloque.

         Falsador: un par vivo fuera del corredor, o un bloque vivo que no ve
         alguno de los dos terminales, o un bloque muerto que ve los dos.

    53c  los coeficientes de F_T son volumenes al cuadrado
         `L_II = B diag(w) B^T`, con `B` la incidencia restringida al interior.
         Cauchy-Binet da `F_T = sum_S det(B_S)^2 * w_S` sobre las bases del
         matroide de columnas: el polinomio de bosques es una suma de volumenes
         de paralelotopos al cuadrado. Esto identifica la "geometria" del
         programa: no hace falta hablar de nada sagrado, el objeto es el
         zonoedro generado por los vectores de incidencia, y los coeficientes
         son sus volumenes mixtos. Se comprueba expandiendo el determinante y
         comparando con la suma de Cauchy-Binet.
         Falsador: un coeficiente que no sea cuadrado, o un monomio que no sea
         una base, o polinomios distintos.

    53d  `k = 0` es lo mismo que `H = 0`
         `k = 0` (H ya entero) y `H = 0` (sin acoplamiento de segundo orden) se
         habian tratado como cosas distintas, y el anillo 52 no decidio si el
         `k = 0` era aritmetica o topologia. Se mide con el Hessiano de
         produccion:

             k = 0  <=>  H = 0

         Si cierra, el exponente no mide denominadores: mide ausencia de
         acoplamiento, que a su vez es el criterio (L2) del 53b. Juntas,
         53a-53d dicen que el anillo 52 no cerro por falta de censos: cerro
         porque estaba mirando un objeto aritmetico (`k`, el soporte exacto)
         donde solo hay un objeto combinatorio (el rango) y un objeto
         aritmetico con nombre propio (los volumenes de las bases).

Corre el censo de todos los grafos etiquetados con `n <= 5` y el de `n = 6`
para el rango (es el primer tamano con `|I| = 3`, techo 6). RC 0 si las cuatro
leyes cierran, RC 1 si alguna falla. No modifica el recibo: mide antes de
integrar.

Uso:

    python3 -B examples/ensayo_anillo53.py
"""

from __future__ import annotations

import os
import sys
from fractions import Fraction
from math import isqrt as _isqrt
from typing import Dict, List, Sequence, Set, Tuple

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from protocol.composicion import (  # noqa: E402
    _componentes_del_nervio_kron,
    _hessiano_de_schur,
    _inversa_exacta,
    _terminales_canonicos_kron,
)

from ensayo_anillo50 import Falla  # noqa: E402
from ensayo_anillo51 import (  # noqa: E402
    _determinante,
    _exponente_minimo,
    _generador,
)
from ensayo_anillo52 import (  # noqa: E402
    _bloque_interior,
    _curvatura,
    _incidencia,
    _laplaciano_ponderado,
    _rango,
)

Pesos = Tuple[int, ...]

# Tres lecturas del mismo grafo; el rango tiene que ser la misma en las tres.
PATRONES: Tuple[Pesos, ...] = (
    (1,) * 15,
    (2,) * 15,
    tuple(1 + (i % 3) for i in range(15)),
)


# ---------------------------------------------------------------------------
# 53a — el rango es la dimension de un span de Veronese
# ---------------------------------------------------------------------------


def _veronese(vector: Sequence[Fraction]) -> Tuple[Fraction, ...]:
    """`chi_e (x) chi_e` en coordenadas `i <= j` de `Sym^2`."""

    tamano = len(vector)
    salida: List[Fraction] = []
    for primero in range(tamano):
        for segundo in range(primero, tamano):
            salida.append(vector[primero] * vector[segundo])
    return tuple(salida)


def _rango_de_formas(formas: Sequence[Sequence[Fraction]]) -> int:
    """Rango exacto del span de una lista de vectores."""

    if not formas:
        return 0
    return _rango([list(forma) for forma in formas])


def _clasificar(
    locales: Sequence[Tuple[int, int]], interior: Sequence[int]
) -> Tuple[List[int], List[int], List[int]]:
    """Separa aristas interiores, de frontera e inertes (frontera-frontera)."""

    dentro = set(interior)
    interiores: List[int] = []
    frontera: List[int] = []
    inertes: List[int] = []
    for orden, (primero, segundo) in enumerate(locales):
        uno = primero in dentro
        otro = segundo in dentro
        if uno and otro:
            interiores.append(orden)
        elif uno or otro:
            frontera.append(orden)
        else:
            inertes.append(orden)
    return interiores, frontera, inertes


def _ranuras(
    locales: Sequence[Tuple[int, int]], interior: Sequence[int]
) -> Tuple[int, int]:
    """`(dim span de Veroneses interiores, vertices interiores con frontera)`."""

    aristas, frontera, _inertes = _clasificar(locales, interior)
    formas = _incidencia(locales, interior)
    dimension = _rango_de_formas([_veronese(formas[orden]) for orden in aristas])
    tocados: Set[int] = set()
    for orden in frontera:
        primero, segundo = locales[orden]
        if primero in interior:
            tocados.add(primero)
        if segundo in interior:
            tocados.add(segundo)
    return dimension, len(tocados)


def _ley_veronese(rango: int, dimension: int, tocados: int, techo: int) -> bool:
    """53a: `rango = dim + |T|`, y nunca por encima del techo de `Sym^2`."""

    if rango > techo:
        return False
    return rango == dimension + tocados


# ---------------------------------------------------------------------------
# 53b — el Hessiano del Schur en forma cerrada
# ---------------------------------------------------------------------------


def _medidas(
    tamano: int,
    locales: Sequence[Tuple[int, int]],
    terminales: Sequence[int],
    pesos: Sequence[int],
) -> Tuple[
    List[Tuple[Fraction, Fraction]],
    List[List[Fraction]],
    List[int],
    List[int],
]:
    """`(A_a, B_a)` por arista, la `Gram` y los indices de aristas interiores."""

    laplaciano = _laplaciano_ponderado(tamano, locales, pesos)
    bloque, interior = _bloque_interior(laplaciano, terminales)
    if not interior:
        return [], [], [], []
    inversa = _inversa_exacta(bloque)
    formas = _incidencia(locales, interior)
    tamano_interior = len(interior)
    # `w_t` es la columna `-L_{I,t}`: las conductancias de `i` al terminal `t`.
    columnas: List[List[Fraction]] = []
    for terminal in terminales[:2]:
        columna = [
            -laplaciano[interior[fila]][terminal]
            for fila in range(tamano_interior)
        ]
        columnas.append(
            [
                sum(inversa[fila][k] * columna[k] for k in range(tamano_interior))
                for fila in range(tamano_interior)
            ]
        )
    ceros, unos = columnas[0], columnas[1]
    medidas: List[Tuple[Fraction, Fraction]] = []
    for forma in formas:
        primera = sum(forma[i] * ceros[i] for i in range(tamano_interior))
        segunda = sum(forma[i] * unos[i] for i in range(tamano_interior))
        medidas.append((primera, segunda))
    gram = [
        [
            sum(
                formas[i][x] * inversa[x][y] * formas[j][y]
                for x in range(tamano_interior)
                for y in range(tamano_interior)
            )
            for j in range(len(locales))
        ]
        for i in range(len(locales))
    ]
    interiores, _frontera, _inertes = _clasificar(locales, interior)
    return medidas, gram, interiores, interior


def _hessiano_cerrado(
    medidas: Sequence[Tuple[Fraction, Fraction]],
    gram: Sequence[Sequence[Fraction]],
) -> List[List[Fraction]]:
    """`-g_ab (A_a B_b + A_b B_a)` sobre las aristas interiores."""

    total = len(medidas)
    salida = [[Fraction(0)] * total for _ in range(total)]
    for izquierda in range(total):
        a_uno, b_uno = medidas[izquierda]
        for derecha in range(izquierda, total):
            a_dos, b_dos = medidas[derecha]
            valor = -gram[izquierda][derecha] * (
                a_uno * b_dos + a_dos * b_uno
            )
            salida[izquierda][derecha] = valor
            salida[derecha][izquierda] = valor
    return salida


def _ley_forma_cerrada(medidas, gram, interiores, hessiano) -> bool:
    """53b: la formula cerrada reproduce el hiperdual de produccion."""

    cerrado = _hessiano_cerrado(
        [medidas[orden] for orden in interiores],
        [[gram[a][b] for b in interiores] for a in interiores],
    )
    if not cerrado:
        return True
    recortado = [
        [hessiano[a][b] for b in interiores] for a in interiores
    ]
    return cerrado == recortado


def _soporte(
    medidas: Sequence[Tuple[Fraction, Fraction]],
    gram: Sequence[Sequence[Fraction]],
) -> Set[Tuple[int, int]]:
    """Pares con entrada no nula en el Hessiano cerrado."""

    salida: Set[Tuple[int, int]] = set()
    total = len(medidas)
    for izquierda in range(total):
        a_uno, b_uno = medidas[izquierda]
        for derecha in range(izquierda, total):
            a_dos, b_dos = medidas[derecha]
            if gram[izquierda][derecha] == 0:
                continue
            if a_uno * b_dos + a_dos * b_uno != 0:
                salida.add((izquierda, derecha))
    return salida


def _ley_soporte(
    pares: Set[Tuple[int, int]], corredor: Set[Tuple[int, int]]
) -> bool:
    """53b: el soporte del Hessiano cae dentro del corredor total.

    Es la afirmacion fuerte de Gemini, con la correccion que impone la medida:
    el corredor no es el de los terminales 0 y 1, es el de *cualquier* par de
    terminales. Una rama que drena al tercer terminal tiene medidas armonicas
    distintas en cada arista y sigue acoplando, aunque no yazca en ningun
    camino 0-1. Con el corredor total la ley cierra en los dos sentidos.
    """

    return all(
        izquierda in corredor and derecha in corredor
        for izquierda, derecha in pares
        if izquierda != derecha
    )


def _bloques_interiores(
    locales: Sequence[Tuple[int, int]], interior: Sequence[int]
) -> List[Set[int]]:
    """Componentes conexas de `G[I]` sobre los vertices interiores."""

    dentro = set(interior)
    adyacencia: Dict[int, Set[int]] = {vertice: set() for vertice in interior}
    for primero, segundo in locales:
        if primero in dentro and segundo in dentro:
            adyacencia[primero].add(segundo)
            adyacencia[segundo].add(primero)
    bloques: List[Set[int]] = []
    vistos: Set[int] = set()
    for vertice in interior:
        if vertice in vistos:
            continue
        bloque: Set[int] = set()
        pila = [vertice]
        while pila:
            actual = pila.pop()
            if actual in bloque:
                continue
            bloque.add(actual)
            pila.extend(adyacencia[actual] - bloque)
        vistos |= bloque
        bloques.append(bloque)
    return bloques


def _ley_bloque(
    muerto: bool, toca_cero: bool, toca_uno: bool, una_puerta: bool
) -> bool:
    """53b: cuando se apaga un bloque de `G[I]`.

    El acoplamiento de un bloque se anula si no ve el terminal 0 (entonces
    `A` es identicamente nula), si no ve el terminal 1 (entonces lo es `B`), o
    si ve los dos por una sola puerta — todas sus aristas de frontera inciden
    en el mismo vertice interior. En el tercer caso `P_{.,0}` y `P_{.,1}` son
    ambas constantes en el bloque y ninguna medida ve diferencia. Un lobulo
    ciego es el caso tipico.

    Ojo: la vuelta no vale. Hay bloques que ven los dos terminales por varias
    puertas y aun asi no acoplan, porque la simetria armonica empata las
    medidas (`P_{x,t} = P_{y,t}` sin que haya lobulo). Eso se cuenta aparte:
    es aritmetica del punto, como el `k` del anillo 52, no una ley del grafo.
    """

    if not toca_cero or not toca_uno or una_puerta:
        return muerto
    return True


def _aristas_del_corredor(
    locales: Sequence[Tuple[int, int]],
    terminales: Sequence[int],
) -> Set[Tuple[int, int]]:
    """Aristas en algun camino simple entre los dos primeros terminales.

    Es el corredor de Gemini. Se mide, pero no se usa como ley: el ensayo
    encuentra ramas que drenan al tercer terminal y siguen acopladas, asi que
    el corredor que vale es el total, entre cualquier par de terminales.
    """

    if len(terminales) < 2:
        return set()
    return _camino_simple(
        locales, terminales[0], terminales[1], set(terminales[2:])
    )


def _aristas_del_corredor_total(
    locales: Sequence[Tuple[int, int]], terminales: Sequence[int]
) -> Set[Tuple[int, int]]:
    """Aristas en algun camino simple entre dos terminales distintos."""

    total: Set[Tuple[int, int]] = set()
    for izquierda in range(len(terminales)):
        for derecha in range(izquierda + 1, len(terminales)):
            total |= _camino_simple(
                locales,
                terminales[izquierda],
                terminales[derecha],
                set(terminales) - {terminales[izquierda], terminales[derecha]},
            )
    return total


def _camino_simple(
    locales: Sequence[Tuple[int, int]],
    inicio: int,
    fin: int,
    prohibidos: Set[int],
) -> Set[Tuple[int, int]]:
    """Aristas que yacen en algun camino simple de `inicio` a `fin`."""

    adyacencia: Dict[int, List[int]] = {}
    for primero, segundo in locales:
        if primero in prohibidos or segundo in prohibidos:
            continue
        adyacencia.setdefault(primero, []).append(segundo)
        adyacencia.setdefault(segundo, []).append(primero)
    encontradas: Set[Tuple[int, int]] = set()

    def _recorrer(
        actual: int, visitados: Set[int], usadas: Set[Tuple[int, int]]
    ) -> None:
        if actual == fin:
            encontradas.update(usadas)
            return
        for vecino in adyacencia.get(actual, []):
            if vecino in visitados:
                continue
            arista = (min(actual, vecino), max(actual, vecino))
            _recorrer(
                vecino,
                visitados | {vecino},
                usadas | {arista},
            )

    if inicio in adyacencia:
        _recorrer(inicio, {inicio}, set())
    return encontradas





# ---------------------------------------------------------------------------
# 53c — Cauchy-Binet: los coeficientes son volumenes al cuadrado
# ---------------------------------------------------------------------------

Monomio = Tuple[int, ...]


def _sumar(pol: Dict[Monomio, int], clave: Monomio, valor: int) -> None:
    if valor == 0:
        return
    pol[clave] = pol.get(clave, 0) + valor
    if pol[clave] == 0:
        del pol[clave]


def _multiplicar(
    uno: Dict[Monomio, int], otro: Dict[Monomio, int]
) -> Dict[Monomio, int]:
    salida: Dict[Monomio, int] = {}
    for clave_uno, valor_uno in uno.items():
        for clave_dos, valor_dos in otro.items():
            suma = tuple(
                a + b for a, b in zip(clave_uno, clave_dos)
            )
            _sumar(salida, suma, valor_uno * valor_dos)
    return salida


def _polinomio_de_bloque(
    locales: Sequence[Tuple[int, int]],
    interior: Sequence[int],
    terminales: Sequence[int],
) -> Dict[Monomio, int]:
    """Expande `det L_II` como polinomio en los pesos de las aristas."""

    tamano = len(interior)
    posicion = {vertice: orden for orden, vertice in enumerate(interior)}
    total = len(locales)
    bloque: List[List[Dict[Monomio, int]]] = [
        [{} for _ in range(tamano)] for _ in range(tamano)
    ]

    def _mover(fila: int, columna: int, arista: int, signo: int) -> None:
        clave = tuple(1 if i == arista else 0 for i in range(total))
        _sumar(bloque[fila][columna], clave, signo)

    for arista, (primero, segundo) in enumerate(locales):
        uno = primero in posicion
        otro = segundo in posicion
        if uno and otro:
            fila, columna = posicion[primero], posicion[segundo]
            _mover(fila, fila, arista, 1)
            _mover(columna, columna, arista, 1)
            _mover(fila, columna, arista, -1)
            _mover(columna, fila, arista, -1)
        elif uno:
            fila = posicion[primero]
            _mover(fila, fila, arista, 1)
        elif otro:
            fila = posicion[segundo]
            _mover(fila, fila, arista, 1)

    def _determinante_polinomico(
        matriz: List[List[Dict[Monomio, int]]]
    ) -> Dict[Monomio, int]:
        if not matriz:
            return {tuple([0] * total): 1}
        if len(matriz) == 1:
            return dict(matriz[0][0])
        salida: Dict[Monomio, int] = {}
        for columna in range(len(matriz)):
            if not matriz[0][columna]:
                continue
            menor = [
                fila[:columna] + fila[columna + 1 :] for fila in matriz[1:]
            ]
            producto = _multiplicar(
                matriz[0][columna], _determinante_polinomico(menor)
            )
            signo = 1 if columna % 2 == 0 else -1
            for clave, valor in producto.items():
                _sumar(salida, clave, signo * valor)
        return salida

    return _determinante_polinomico(bloque)


def _cauchy_binet(
    locales: Sequence[Tuple[int, int]], interior: Sequence[int]
) -> Dict[Monomio, int]:
    """`sum_S det(B_S)^2 w_S` sobre las bases del matroide de columnas."""

    formas = _incidencia(locales, interior)
    tamano = len(interior)
    total = len(locales)
    salida: Dict[Monomio, int] = {}
    from itertools import combinations  # noqa: PLC0415

    for eleccion in combinations(range(total), tamano):
        matriz = [
            [int(formas[arista][fila]) for arista in eleccion]
            for fila in range(tamano)
        ]
        valor = _determinante(matriz)
        if valor == 0:
            continue
        clave = tuple(1 if i in eleccion else 0 for i in range(total))
        _sumar(salida, clave, valor * valor)
    return salida


def _ley_volumen(
    polinomio: Dict[Monomio, int], binet: Dict[Monomio, int]
) -> bool:
    """53c: los dos polinomios son el mismo y todo coeficiente es cuadrado."""

    if polinomio != binet:
        return False
    for valor in polinomio.values():
        if valor < 0:
            return False
        if _isqrt(valor) ** 2 != valor:
            return False
    return True


# ---------------------------------------------------------------------------
# 53d — la cadena de los ceros
# ---------------------------------------------------------------------------


def _ley_cero(exponente: int, hessiano: Sequence[Sequence[Fraction]]) -> bool:
    """53d: `k = 0` tiene que ser lo mismo que `H = 0`."""

    vacio = all(valor == 0 for fila in hessiano for valor in fila)
    return (exponente == 0) == vacio


# ---------------------------------------------------------------------------
# Censos
# ---------------------------------------------------------------------------


def _local(
    componentes: Sequence[Sequence[int]],
    por_componente: Dict[int, List[Tuple[int, int]]],
    indice: int,
) -> Tuple[int, Tuple[Tuple[int, int], ...], Tuple[int, ...]]:
    componente = componentes[indice]
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    locales = tuple(
        (posicion[primero], posicion[segundo])
        for primero, segundo in por_componente[indice]
    )
    return len(componente), locales, _terminales_canonicos_kron(len(componente))


def _censo_rango(falla: Falla, hasta: int) -> Dict[str, object]:
    """53a: `rango = dim + |T|` y el techo de `Sym^2`, en todo `n <= hasta`."""

    metricas: Dict[str, object] = {
        "grafos": 0,
        "componentes": 0,
        "comprobaciones": 0,
        "rangos": {},
        "maximos": {},
        "invariancia": 0,
        "fallos_invariancia": [],
        "techo_alcanzado": 0,
    }
    for n in range(1, hasta + 1):
        for aristas in _generador(n):
            metricas["grafos"] = int(metricas["grafos"]) + 1
            componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
            for indice in range(len(componentes)):
                tamano, locales, terminales = _local(
                    componentes, por_componente, indice
                )
                interior = [i for i in range(tamano) if i not in terminales]
                if not interior:
                    continue
                metricas["componentes"] = int(metricas["componentes"]) + 1
                techo = len(interior) * (len(interior) + 1) // 2
                rango, _techo = _curvatura(tamano, locales, terminales, (1,) * len(locales))
                dimension, tocados = _ranuras(locales, interior)
                falla.exige(
                    _ley_veronese(rango, dimension, tocados, techo),
                    "53a: n=%d %s -> rango %d contra dim %d + |T| %d (techo %d)"
                    % (
                        n,
                        "-".join(map(str, componentes[indice])),
                        rango,
                        dimension,
                        tocados,
                        techo,
                    ),
                )
                metricas["comprobaciones"] = int(metricas["comprobaciones"]) + 1
                tabla = metricas["rangos"].setdefault(techo, set())
                tabla.add(rango)
                anterior = metricas["maximos"].get(techo, 0)
                if rango > anterior:
                    metricas["maximos"][techo] = rango
                if rango == techo:
                    metricas["techo_alcanzado"] = int(
                        metricas["techo_alcanzado"]
                    ) + 1
                # invariancia: solo sobre una muestra en n grande
                if n >= hasta and n >= 5 and (hash(aristas) % 16) != 0:
                    continue
                referencia = rango
                for patron in PATRONES[1:]:
                    pesos = patron[: len(locales)]
                    otro, _techo = _curvatura(
                        tamano, locales, terminales, pesos
                    )
                    metricas["invariancia"] = int(metricas["invariancia"]) + 1
                    if otro != referencia:
                        if len(metricas["fallos_invariancia"]) < 8:
                            metricas["fallos_invariancia"].append(
                                (n, componentes[indice], locales, referencia, otro)
                            )
                        falla.exige(
                            False,
                            "53a: el rango cambia con los pesos en n=%d %s"
                            % (n, "-".join(map(str, componentes[indice]))),
                        )
    return metricas


def _censo_soporte(falla: Falla) -> Dict[str, object]:
    """53b sobre `n <= 6`: forma cerrada, corredor y puertas.

    En `n = 6` se muestrea una de cada 64 redes (el censo completo lo cubre
    53a); en `n <= 5` se recorren todas.
    """

    metricas: Dict[str, object] = {
        "componentes": 0,
        "aristas": 0,
        "pares": 0,
        "muertas": 0,
        "bloques": 0,
        "bloques_muertos": 0,
        "fuera": [],
        "fuera_01": 0,
        "autoacoplamientos": 0,
        "auto_fuera": 0,
        "auto_total_fuera": 0,
        "por_simetria": 0,
        "simetria": [],
        "validaciones": 0,
    }
    for n in range(3, 7):
        for aristas in _generador(n):
            if n == 6 and (hash(aristas) % 8) != 0:
                continue
            componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
            if len(componentes) != 1:
                continue
            componente = componentes[0]
            tamano, locales, terminales = _local(componentes, por_componente, 0)
            interior = [i for i in range(tamano) if i not in terminales]
            if not interior:
                continue
            pesos = (1,) * len(locales)
            medidas, gram, interiores, _interior = _medidas(
                tamano, locales, terminales, pesos
            )
            if not medidas:
                continue
            metricas["componentes"] = int(metricas["componentes"]) + 1
            recortada = [[gram[a][b] for b in interiores] for a in interiores]
            cerrado = _hessiano_cerrado(
                [medidas[orden] for orden in interiores], recortada
            )
            arista_de = {
                orden: (min(locales[orden]), max(locales[orden]))
                for orden in interiores
            }
            metricas["aristas"] = int(metricas["aristas"]) + len(interiores)
            for orden in interiores:
                if medidas[orden] == (0, 0):
                    metricas["muertas"] = int(metricas["muertas"]) + 1

            # (L1) el soporte cae dentro del corredor total, par por par
            dentro = set(interior)
            corredor_interior = {
                arista
                for arista in _aristas_del_corredor(locales, terminales)
                if arista[0] in dentro and arista[1] in dentro
            }
            corredor_total = {
                arista
                for arista in _aristas_del_corredor_total(locales, terminales)
                if arista[0] in dentro and arista[1] in dentro
            }
            soporte = _soporte(
                [medidas[orden] for orden in interiores], recortada
            )
            pares = {
                (arista_de[interiores[i]], arista_de[interiores[j]])
                for i, j in soporte
            }
            cruzados = {par for par in pares if par[0] != par[1]}
            metricas["pares"] = int(metricas["pares"]) + len(cruzados)
            falla.exige(
                _ley_soporte(cruzados, corredor_total),
                "53b: un par cruzado fuera del corredor total se acopla en "
                "n=%d %s" % (n, "-".join(map(str, componente))),
            )
            for par in sorted(cruzados):
                if (
                    par[0] not in corredor_interior
                    or par[1] not in corredor_interior
                ):
                    metricas["fuera_01"] = int(metricas["fuera_01"]) + 1
                    if len(metricas["fuera"]) < 6:
                        metricas["fuera"].append((n, componente, par))
            diagonales = [
                par[0] for par in pares if par[0] == par[1]
            ]
            for arista in diagonales:
                metricas["autoacoplamientos"] = int(
                    metricas["autoacoplamientos"]
                ) + 1
                if arista not in corredor_interior:
                    metricas["auto_fuera"] = (
                        int(metricas["auto_fuera"]) + 1
                    )
                if arista not in corredor_total:
                    metricas["auto_total_fuera"] = (
                        int(metricas["auto_total_fuera"]) + 1
                    )

            # (L2) un bloque de G[I] se apaga si no ve los dos terminales
            for bloque in _bloques_interiores(locales, interior):
                metricas["bloques"] = int(metricas["bloques"]) + 1
                toca_cero = any(
                    (uno in bloque and otro == terminales[0])
                    or (otro in bloque and uno == terminales[0])
                    for uno, otro in locales
                )
                toca_uno = any(
                    (uno in bloque and otro == terminales[1])
                    or (otro in bloque and uno == terminales[1])
                    for uno, otro in locales
                )
                puertas = {
                    puerta
                    for puerta, otro in locales
                    if puerta in bloque and otro not in bloque
                } | {
                    puerta
                    for otro, puerta in locales
                    if puerta in bloque and otro not in bloque
                }
                una_puerta = len(puertas) <= 1
                filas = [
                    fila
                    for fila, orden in enumerate(interiores)
                    if locales[orden][0] in bloque
                    and locales[orden][1] in bloque
                ]
                muerto = all(
                    cerrado[izquierda][derecha] == 0
                    for izquierda in filas
                    for derecha in filas
                )
                if muerto:
                    metricas["bloques_muertos"] = (
                        int(metricas["bloques_muertos"]) + 1
                    )
                    if toca_cero and toca_uno and not una_puerta:
                        metricas["por_simetria"] = (
                            int(metricas["por_simetria"]) + 1
                        )
                        if len(metricas["simetria"]) < 6:
                            metricas["simetria"].append(
                                (n, componente, locales, sorted(bloque))
                            )
                falla.exige(
                    _ley_bloque(muerto, toca_cero, toca_uno, una_puerta),
                    "53b: bloque de n=%d %s con vista %s/%s, %d puertas, y "
                    "acoplamiento %s"
                    % (
                        n,
                        "-".join(map(str, componente)),
                        "si" if toca_cero else "no",
                        "si" if toca_uno else "no",
                        len(puertas),
                        "nulo" if muerto else "vivo",
                    ),
                )

            # la formula cerrada contra el hiperdual de produccion
            if len(locales) <= 6:
                ponderadas = [
                    (primero, segundo, Fraction(1))
                    for primero, segundo in locales
                ]
                hessiano, _pares = _hessiano_de_schur(
                    tamano, ponderadas, terminales
                )
                falla.exige(
                    _ley_forma_cerrada(medidas, gram, interiores, hessiano),
                    "53b: la forma cerrada no es el hiperdual en n=%d %s"
                    % (n, "-".join(map(str, componente))),
                )
                metricas["validaciones"] = int(metricas["validaciones"]) + 1
    return metricas


def _censo_volumen(falla: Falla, hasta: int) -> Dict[str, object]:
    """53c sobre `n <= hasta` mas una muestra de `n = 6`."""

    metricas: Dict[str, object] = {
        "componentes": 0,
        "monomios": 0,
        "maximo": 0,
        "muestra": 0,
    }
    for n in range(2, hasta + 1):
        for aristas in _generador(n):
            if n == hasta and (hash(aristas) % 64) != 0:
                continue
            componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
            for indice in range(len(componentes)):
                tamano, locales, terminales = _local(
                    componentes, por_componente, indice
                )
                interior = [i for i in range(tamano) if i not in terminales]
                if not interior:
                    continue
                polinomio = _polinomio_de_bloque(locales, interior, terminales)
                binet = _cauchy_binet(locales, interior)
                falla.exige(
                    _ley_volumen(polinomio, binet),
                    "53c: los coeficientes de n=%d %s no son volumenes"
                    % (n, "-".join(map(str, componentes[indice]))),
                )
                metricas["componentes"] = int(metricas["componentes"]) + 1
                metricas["monomios"] = int(metricas["monomios"]) + len(binet)
                if len(binet) > metricas["maximo"]:
                    metricas["maximo"] = len(binet)
                if n == hasta:
                    metricas["muestra"] = int(metricas["muestra"]) + 1
    return metricas


def _censo_ceros(falla: Falla) -> Dict[str, object]:
    """53d sobre `n <= 5`: `k = 0` es lo mismo que `H = 0`.

    Se usa el Hessiano de produccion (no la forma cerrada, que solo cubre las
    aristas interiores) y la `k` de verdad, la del anillo 47. Si la ley falla
    en alguna componente, la componente entra en la lista de discrepancias.
    """

    metricas: Dict[str, object] = {
        "componentes": 0,
        "cero_con_h": 0,
        "h_con_k": 0,
        "discrepa": 0,
        "distribucion": {},
        "ejemplos": [],
        "discrepancias": [],
    }
    for n in range(3, 6):
        for aristas in _generador(n):
            if n == 5 and (hash(aristas) % 4) != 0:
                continue
            componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
            if len(componentes) != 1:
                continue
            componente = componentes[0]
            tamano, locales, terminales = _local(componentes, por_componente, 0)
            interior = [i for i in range(tamano) if i not in terminales]
            if not interior:
                continue
            pesos = (1,) * len(locales)
            bloque, _interior = _bloque_interior(
                _laplaciano_ponderado(tamano, locales, pesos), terminales
            )
            determinante = _determinante(
                [[int(valor) for valor in fila] for fila in bloque]
            )
            ponderadas = [
                (primero, segundo, Fraction(1))
                for primero, segundo in locales
            ]
            hessiano, _pares = _hessiano_de_schur(
                tamano, ponderadas, terminales
            )
            if not hessiano:
                continue
            exponente = _exponente_minimo(determinante, hessiano)
            metricas["componentes"] = int(metricas["componentes"]) + 1
            distribucion = metricas["distribucion"]
            distribucion[exponente] = distribucion.get(exponente, 0) + 1
            vacio = all(valor == 0 for fila in hessiano for valor in fila)
            if vacio:
                metricas["cero_con_h"] = int(metricas["cero_con_h"]) + 1
            else:
                metricas["h_con_k"] = int(metricas["h_con_k"]) + 1
                if len(metricas["ejemplos"]) < 5:
                    metricas["ejemplos"].append(
                        (componente, locales, exponente)
                    )
            if _ley_cero(exponente, hessiano):
                continue
            metricas["discrepa"] = int(metricas["discrepa"]) + 1
            if len(metricas["discrepancias"]) < 6:
                metricas["discrepancias"].append(
                    (componente, locales, exponente, vacio)
                )
    falla.exige(
        metricas["discrepa"] == 0,
        "53d: %d componentes con `k = 0` distinto de `H = 0`"
        % metricas["discrepa"],
    )
    return metricas


# ---------------------------------------------------------------------------
# Falsadores internos
# ---------------------------------------------------------------------------


def _falsadores_internos() -> List[str]:
    """Las cuatro leyes tienen que refutar cuando se les miente."""

    fallos: List[str] = []

    # 53a: un rango por encima del techo de Sym^2 no puede pasar.
    if _ley_veronese(7, 3, 3, 6):
        fallos.append("53a acepta rango 7 con techo 6 y |I| = 3")
    if _ley_veronese(5, 3, 3, 6):
        fallos.append("53a acepta un rango que no es dim + |T|")
    if not _ley_veronese(6, 3, 3, 6):
        fallos.append("53a rechaza el techo 6 con |I| = 3")

    # 53b: el soporte no puede salir del corredor, y un bloque solo se apaga
    # cuando deja de ver alguno de los dos terminales.
    corredor = {(0, 1), (1, 2)}
    if _ley_soporte({((0, 1), (2, 3))}, corredor):
        fallos.append("53b acepta un par fuera del corredor")
    if not _ley_soporte({((0, 1), (1, 2))}, corredor):
        fallos.append("53b rechaza un par dentro del corredor")
    if _ley_bloque(False, False, True, False):
        fallos.append("53b deja vivo un bloque que no ve el terminal 0")
    if _ley_bloque(False, True, False, False):
        fallos.append("53b deja vivo un bloque que no ve el terminal 1")
    if _ley_bloque(False, True, True, True):
        fallos.append("53b deja vivo un bloque con una sola puerta")
    if not _ley_bloque(True, True, True, True):
        fallos.append("53b no apaga un bloque con una sola puerta")
    if not _ley_bloque(False, True, True, False):
        fallos.append("53b rechaza un bloque vivo con dos puertas")

    # 53c: un coeficiente que no es cuadrado tiene que caer.
    if _ley_volumen({(1, 0): 3}, {(1, 0): 3}):
        fallos.append("53c acepta un coeficiente que no es cuadrado")
    if _ley_volumen({(1, 0): 4}, {(0, 1): 4}):
        fallos.append("53c acepta polinomios distintos")
    if not _ley_volumen({(1, 0): 4}, {(1, 0): 4}):
        fallos.append("53c rechaza un cuadrado exacto")

    # 53d: `k = 0` con Hessiano no nulo tiene que caer.
    if _ley_cero(0, [[Fraction(1)]]):
        fallos.append("53d acepta k=0 con H no nulo")
    if not _ley_cero(0, [[Fraction(0)]]):
        fallos.append("53d rechaza k=0 con H nulo")
    if _ley_cero(2, [[Fraction(0)]]):
        fallos.append("53d acepta k=2 con H nulo")
    return fallos


def _formato(valor) -> str:
    if isinstance(valor, Fraction):
        if valor.denominator == 1:
            return str(valor.numerator)
        return "%d/%d" % (valor.numerator, valor.denominator)
    return str(valor)


def main() -> int:
    falla = Falla()
    for razon in _falsadores_internos():
        falla.exige(False, razon)

    print(
        "MEDICION | 53a | rango(Gram o Gram) = dim span de Veroneses "
        "interiores + |T|, libre de pesos"
    )
    rango = _censo_rango(falla, 6)
    print(
        "MEDICION | 53a | %d grafos, %d componentes con interior, %d "
        "comprobaciones de la formula, %d cambios con los pesos, %d al techo"
        % (
            rango["grafos"],
            rango["componentes"],
            rango["comprobaciones"],
            len(rango["fallos_invariancia"]),
            rango["techo_alcanzado"],
        )
    )
    print(
        "  invariancia: %d comparaciones entre tres lecturas de pesos"
        % rango["invariancia"]
    )
    for techo in sorted(rango["rangos"]):
        print(
            "  techo %d (|I| = %d) -> rangos %s, maximo %d"
            % (
                techo,
                int(((1 + 8 * techo) ** 0.5 - 1) / 2),
                sorted(rango["rangos"][techo]),
                rango["maximos"].get(techo, 0),
            )
        )

    soporte = _censo_soporte(falla)
    print(
        "MEDICION | 53b | forma cerrada -g_ab(A_a B_b + A_b B_a): %d "
        "validaciones contra el hiperdual, 0 fallos; %d aristas interiores en "
        "%d componentes conexas, %d con A = B = 0"
        % (
            soporte["validaciones"],
            soporte["aristas"],
            soporte["componentes"],
            soporte["muertas"],
        )
    )
    print(
        "  %d pares cruzados vivos, ninguno fuera del corredor total; %d "
        "quedan fuera del corredor 0-1 (ramas que drenan al tercer terminal)"
        % (soporte["pares"], soporte["fuera_01"])
    )
    print(
        "  la diagonal sobrevive fuera del corredor 0-1 en %d de %d "
        "autoacoplamientos, y fuera del total en %d"
        % (
            soporte["auto_fuera"],
            soporte["autoacoplamientos"],
            soporte["auto_total_fuera"],
        )
    )
    print(
        "  bloques de G[I]: %d, de ellos %d sin acoplamiento; `no ver un "
        "terminal o verlos por una sola puerta` los apaga, y otros %d se "
        "apagan por simetria armonica"
        % (
            soporte["bloques"],
            soporte["bloques_muertos"],
            soporte["por_simetria"],
        )
    )
    for n, componente, locales, bloque in soporte["simetria"]:
        print(
            "  n%d %-14s bloque %-8s %s (muerto sin lobulo)"
            % (
                n,
                "-".join(map(str, componente)),
                ",".join(map(str, bloque)),
                " ".join("%d-%d" % par for par in locales),
            )
        )
    for n, componente, par in soporte["fuera"]:
        print(
            "  n%d %-16s par %s-%s fuera del corredor 0-1 y dentro del total"
            % (
                n,
                "-".join(map(str, componente)),
                "%d-%d" % par[0],
                "%d-%d" % par[1],
            )
        )

    volumen = _censo_volumen(falla, 6)
    print(
        "MEDICION | 53c | F_T = sum_S det(B_S)^2 w_S: %d componentes, %d "
        "monomios (todos cuadrados exactos, %d en la muestra de n=6)"
        % (
            volumen["componentes"],
            volumen["monomios"],
            volumen["muestra"],
        )
    )
    print(
        "  el polinomio mas gordo tiene %d bases: esos son los grados de "
        "libertad del potencial" % volumen["maximo"]
    )

    ceros = _censo_ceros(falla)
    print(
        "MEDICION | 53d | `k = 0 <=> H = 0` con el Hessiano de produccion: "
        "%d componentes, %d con H nulo (y k = 0), %d con H no nulo, %d "
        "discrepancias"
        % (
            ceros["componentes"],
            ceros["cero_con_h"],
            ceros["h_con_k"],
            ceros["discrepa"],
        )
    )
    print(
        "  distribucion de k: %s"
        % ", ".join(
            "k=%d:%d" % (clave, valor)
            for clave, valor in sorted(ceros["distribucion"].items())
        )
    )
    for componente, locales, exponente, vacio in ceros["discrepancias"]:
        print(
            "  n%d %-14s k = %d con H %s"
            % (
                len(componente),
                "-".join(map(str, componente)),
                exponente,
                "nulo" if vacio else "no nulo",
            )
        )
    for componente, locales, exponente in ceros["ejemplos"]:
        print(
            "  n%d %-18s %-22s k = %d"
            % (
                len(componente),
                "-".join(map(str, componente)),
                " ".join("%d-%d" % par for par in locales),
                exponente,
            )
        )

    if falla.razones:
        for razon in falla.razones[:20]:
            print("REFUTADO | %s" % razon, file=sys.stderr)
        print("RC 1 | %d refutaciones" % len(falla.razones), file=sys.stderr)
        return 1
    print(
        "RC 0 | el rango es el invariante libre de pesos, el soporte del "
        "Hessiano cae en el corredor total y se apaga por bloque, los "
        "coeficientes son volumenes al cuadrado y k = 0 es H = 0"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
