"""examples/ensayo_anillo51.py — ensaya las tres leyes del anillo 51.

El anillo 50 abrio el interior: Poisson `P`, Green `G`, reparto de energia.
Todas sus medidas son racionales y ninguna decia **de donde vienen esos
denominadores** (`19` en el cubo, `33` en el icosaedro, `1323` en el
dodecaedro). Este ensayo mide tres leyes enteras que responden esa pregunta:

    51a  los denominadores son bosques
         Por el teorema de todos-los-menores, `det L_II = F_T`: el numero de
         bosques generadores de la componente con exactamente `|T|` arboles y
         un terminal en cada uno. Entrada por entrada, `det L_II * P_it` es el
         numero de esos bosques donde el arbol de `i` tiene raiz `t`. Aqui no
         se cita el teorema: se **enumeran** los bosques y se comparan con
         `det L_II` y con `det L_II * P`. Corolario: `det L_II * L_red` es
         entera, y `det L_II * P` es entera no negativa con filas que suman
         `F_T`. Ojo con una cuenta del mapa: el denominador que se ve en `P`
         **no** es `F_T`, es `F_T / mcd(reparto)`. En el cubo `F_T = 114` y el
         reparto es `(6, 54, 54)`, que se reduce a `(1, 9, 9)/19`; en el
         dodecaedro `F_T = 1.905.120` y el `1323` de `P` es `F_T / 1440`.
         Falsador: la enumeracion no coincide con `det L_II` o con `det L_II*P`,
         o `det L_II * L_red` tiene una entrada fraccionaria.

    51b  el exponente 3 de Gemini es casi siempre el exponente 1
         El minimo `k` con `(det L_II)^k H` entero (medido en el ensayo 50)
         se cruza aqui con `det L_II`, con el primer divisor determinante de
         `L_II` y con `|I|`. La lectura del mapa —que `k` mide la torsion del
         cokernel— exige torsion real: si `F_T = 1` no hay denominador que
         cancelar y `k = 1` es trivial. Se cuenta cuanto de `462` es trivial.
         Falsador: `k > 3`, o `k = 1` con una entrada de `H` no entera.

    51c  reloj de absorcion y lugar de salida
         `t_i = E_i[tau_T]`, los pasos esperados hasta tocar `T` desde `i`.
         Se mide con la recursion local `t_i = 1 + promedio de los vecinos
         interiores`, que solo usa la adyacencia, y se coteja con
         `t = L_II^-1 deg`. Junto con `P` (donde sale) da el par
         (cuando, donde); y como `G >= 0` entrada por entrada, `t_i >= G_ii`.
         Falsador: la recursion no reproduce `t`, o `t` baja de la diagonal
         de `G`.

El ensayo cierra ademas dos cuentas del mapa de Gemini, una a favor y una
en contra:

    * "`P_it = 0` es blindaje topologico": se comprueba por conectividad en
      `G[I + {t}]` en cada entrada del censo (es cierta, y es un certificado
      lineal exacto).
    * "`P` son las coordenadas afines de Gale / baricentricas": se refuta con
      un contraejemplo exacto. En `C4` con `T = (0, 1)`, la medida armonica
      del nodo `3` es `(2/3, 1/3)`; al subir a `2` la conductancia de `3-0`
      pasa a `(4/5, 1/5)`. Una coordenada afin no se mueve con las
      conductancias.

Corre los doce testigos fijos y el censo de **todos** los grafos etiquetados
con `n <= 5` (1.099 grafos, 1.513 componentes). RC 0 si las tres leyes cierran
en todos, RC 1 si alguna falla. No modifica el recibo: mide antes de integrar.

Uso:

    python3 -B examples/ensayo_anillo51.py
"""

from __future__ import annotations

import os
import sys
from fractions import Fraction
from math import gcd
from typing import Dict, List, Sequence, Tuple

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from protocol.composicion import (  # noqa: E402
    _componentes_del_nervio_kron,
    _hessiano_de_schur,
    _inversa_exacta,
    _laplaciano_de_componente,
    _schur_de_componente,
    _terminales_canonicos_kron,
)

from ensayo_anillo50 import (  # noqa: E402
    _TESTIGOS,
    Falla,
    _green_de_componente,
    _poisson_de_componente,
)

Reparto = Dict[Tuple[int, int], int]


# ---------------------------------------------------------------------------
# 51a — bosques generadores enraizados en la frontera
# ---------------------------------------------------------------------------


def _bosques_enraizados(
    tamano: int,
    aristas: Sequence[Tuple[int, int]],
    terminales: Sequence[int],
) -> Tuple[int, Reparto]:
    """Enumera los bosques generadores con un arbol por terminal (51a).

    Devuelve `(total, reparto)` con `reparto[(v, t)]` = bosques en los que el
    vertice `v` cae en el arbol enraizado en `terminales[t]`. La enumeracion
    es a mano (subconjuntos de aristas + union-find) para no citar el teorema
    que se esta midiendo.
    """

    conjunto = set(terminales)
    reparto: Reparto = {
        (vertice, columna): 0
        for vertice in range(tamano)
        for columna in range(len(terminales))
    }
    total = 0
    for mascara in range(1 << len(aristas)):
        padre = list(range(tamano))

        def _raiz(vertice: int) -> int:
            while padre[vertice] != vertice:
                padre[vertice] = padre[padre[vertice]]
                vertice = padre[vertice]
            return vertice

        ciclo = False
        for orden, (primero, segundo) in enumerate(aristas):
            if not mascara >> orden & 1:
                continue
            raiz_a, raiz_b = _raiz(primero), _raiz(segundo)
            if raiz_a == raiz_b:
                ciclo = True
                break
            padre[raiz_a] = raiz_b
        if ciclo:
            continue
        grupos: Dict[int, List[int]] = {}
        for vertice in range(tamano):
            grupos.setdefault(_raiz(vertice), []).append(vertice)
        if len(grupos) != len(terminales):
            continue
        valido = True
        for miembros in grupos.values():
            if sum(1 for vertice in miembros if vertice in conjunto) != 1:
                valido = False
                break
        if not valido:
            continue
        total += 1
        for miembros in grupos.values():
            raiz_terminal = next(
                vertice for vertice in miembros if vertice in conjunto
            )
            columna = list(terminales).index(raiz_terminal)
            for vertice in miembros:
                reparto[(vertice, columna)] += 1
    return total, reparto


def _ley_bosques(
    tamano: int,
    aristas: Sequence[Tuple[int, int]],
    terminales: Sequence[int],
    filas: Sequence[Sequence[Fraction]],
    interior: Sequence[int],
    determinante: int,
    reducido: Sequence[Sequence[Fraction]],
) -> bool:
    """51a: la enumeracion de bosques explica `det L_II`, `P` y `L_red`."""

    if not interior:
        return True
    total, reparto = _bosques_enraizados(tamano, aristas, terminales)
    if total != determinante:
        return False
    for posicion, vertice in enumerate(interior):
        for columna in range(len(terminales)):
            if determinante * filas[posicion][columna] != reparto[
                (vertice, columna)
            ]:
                return False
    for fila in reducido:
        for valor in fila:
            if (determinante * valor).denominator != 1:
                return False
    return True


def _ley_blindaje(
    tamano: int,
    aristas: Sequence[Tuple[int, int]],
    terminales: Sequence[int],
    filas: Sequence[Sequence[Fraction]],
    interior: Sequence[int],
) -> bool:
    """51a': `P_it = 0` si y solo si `i` no alcanza `t` sin tocar otro terminal."""

    vecinos: Dict[int, set] = {vertice: set() for vertice in range(tamano)}
    for primero, segundo in aristas:
        vecinos[primero].add(segundo)
        vecinos[segundo].add(primero)
    for posicion, vertice in enumerate(interior):
        for columna, terminal in enumerate(terminales):
            permitidos = set(interior) | {terminal}
            visto = {vertice}
            pila = [vertice]
            while pila:
                actual = pila.pop()
                for vecino in vecinos[actual]:
                    if vecino in permitidos and vecino not in visto:
                        visto.add(vecino)
                        pila.append(vecino)
            if (terminal in visto) != (filas[posicion][columna] > 0):
                return False
    return True


# ---------------------------------------------------------------------------
# 51b — torsion del interior: divisores determinantes de L_II
# ---------------------------------------------------------------------------


def _divisores_determinantes(
    laplaciano: Sequence[Sequence[int]], interior: Sequence[int]
) -> Tuple[int, ...]:
    """`D_k` = mcd de los menores `k x k` de `L_II` (forma de Smith).

    Con `D_0 = 1`, los factores invariantes son `s_k = D_k / D_{k-1}`. Se leen
    los divisores y no los factores porque `D_1 = mcd de las entradas` basta
    para decidir si el cokernel tiene torsion propia.
    """

    tamano = len(interior)
    if not tamano:
        return (1,)
    matriz = [[int(laplaciano[i][j]) for j in interior] for i in interior]
    divisores = [1]
    for orden in range(1, tamano + 1):
        acumulado = 0
        for filas in _combinaciones(tamano, orden):
            for columnas in _combinaciones(tamano, orden):
                menor = _determinante(
                    [[matriz[fila][columna] for columna in columnas] for fila in filas]
                )
                acumulado = gcd(acumulado, abs(menor))
        divisores.append(acumulado)
    return tuple(divisores)


def _combinaciones(total: int, orden: int) -> List[Tuple[int, ...]]:
    resultado: List[Tuple[int, ...]] = []

    def _recorrer(desde: int, actual: Tuple[int, ...]) -> None:
        if len(actual) == orden:
            resultado.append(actual)
            return
        for indice in range(desde, total):
            _recorrer(indice + 1, actual + (indice,))

    _recorrer(0, tuple())
    return resultado


def _determinante(matriz: Sequence[Sequence[int]]) -> int:
    """Determinante exacto por eliminacion entera (matrices minusculas)."""

    tamano = len(matriz)
    if not tamano:
        return 1
    copia = [[Fraction(valor) for valor in fila] for fila in matriz]
    signo = 1
    for columna in range(tamano):
        pivote = None
        for fila in range(columna, tamano):
            if copia[fila][columna] != 0:
                pivote = fila
                break
        if pivote is None:
            return 0
        if pivote != columna:
            copia[columna], copia[pivote] = copia[pivote], copia[columna]
            signo = -signo
        for fila in range(columna + 1, tamano):
            factor = copia[fila][columna] / copia[columna][columna]
            for indice in range(columna, tamano):
                copia[fila][indice] -= factor * copia[columna][indice]
    producto = Fraction(signo)
    for indice in range(tamano):
        producto *= copia[indice][indice]
    return int(producto)


def _hessiano_de_componente(
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    terminales: Sequence[int],
) -> Tuple[int, Tuple[Tuple[Fraction, ...], ...]]:
    """`(det L_II, H)` con el mismo `H` que mide el anillo 47."""

    tamano = len(componente)
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    aristas_locales = [
        (posicion[primero], posicion[segundo]) for primero, segundo in locales
    ]
    laplaciano = _laplaciano_de_componente(locales, componente)
    _reducido, determinante = _schur_de_componente(laplaciano, terminales)
    if len(terminales) < 2 or len(terminales) >= tamano:
        return int(determinante), tuple()
    hessiano, _pares = _hessiano_de_schur(
        tamano,
        [(a, b, Fraction(1)) for a, b in aristas_locales],
        terminales,
    )
    return int(determinante), hessiano


def _exponente_minimo(
    determinante: int, hessiano: Sequence[Sequence[Fraction]]
) -> int:
    """Menor `k` en `0..3` con `(det L_II)^k H` entero (51b).

    Se afina el exponente del ensayo 50, que empezaba a contar en `1`: con
    `k = 0` se separan las componentes donde `H` ya es entero (no hay
    denominador que cancelar) de las que gastan una o dos potencias.
    """

    if not hessiano:
        return 0
    for exponente in range(4):
        if all(
            (determinante**exponente * valor).denominator == 1
            for fila in hessiano
            for valor in fila
        ):
            return exponente
    return 4


def _ley_exponente(exponente: int, integral_en_cero: bool) -> bool:
    """51b: `k > 3` refuta, y `k = 0` tiene que coincidir con `H` entero."""

    if exponente > 3:
        return False
    return (exponente == 0) == integral_en_cero


# ---------------------------------------------------------------------------
# 51c — reloj de absorcion
# ---------------------------------------------------------------------------


def _reloj_de_absorcion(
    laplaciano: Sequence[Sequence[int]], terminales: Sequence[int]
) -> Tuple[Tuple[Fraction, ...], Tuple[int, ...], Tuple[int, ...]]:
    """`t = L_II^-1 deg`, los pasos esperados hasta tocar `T` (51c)."""

    tamano = len(laplaciano)
    interior = [indice for indice in range(tamano) if indice not in terminales]
    if not interior:
        return tuple(), tuple(interior), tuple()
    matriz = [
        [Fraction(laplaciano[i][j]) for j in interior] for i in interior
    ]
    grados = [int(laplaciano[i][i]) for i in interior]
    inversa = _inversa_exacta(matriz)
    valores = tuple(
        sum(inversa[fila][k] * grados[k] for k in range(len(interior)))
        for fila in range(len(interior))
    )
    return valores, tuple(interior), tuple(grados)


def _ley_reloj(
    laplaciano: Sequence[Sequence[int]],
    valores: Sequence[Fraction],
    interior: Sequence[int],
    grados: Sequence[int],
    green: Sequence[Sequence[Fraction]],
) -> bool:
    """51c: la recursion local y la diagonal de Green."""

    if not interior:
        return True
    for posicion, vertice in enumerate(interior):
        promedio = sum(
            -laplaciano[vertice][otro] * valores[indice]
            for indice, otro in enumerate(interior)
            if otro != vertice
        )
        if grados[posicion] * valores[posicion] != grados[posicion] + promedio:
            return False
        if valores[posicion] < green[posicion][posicion]:
            return False
    return True


# ---------------------------------------------------------------------------
# Censo de todos los grafos etiquetados con n <= 5
# ---------------------------------------------------------------------------


def _generador(n: int):
    pares = [(i, j) for i in range(n) for j in range(i + 1, n)]
    for mascara in range(1 << len(pares)):
        yield tuple(
            par for orden, par in enumerate(pares) if mascara >> orden & 1
        )


def _censo(falla: Falla) -> Dict[str, object]:
    metricas: Dict[str, object] = {
        "grafos": 0,
        "componentes": 0,
        "con_interior": 0,
        "bosques": 0,
        "blindaje": 0,
        "con_cero": 0,
        "tabla": {},
        "exponente_0": 0,
        "exponente_0_trivial": 0,
        "exponente_1": 0,
        "con_denominador": 0,
        "max_bosques": 0,
        "max_bosques_etiqueta": "",
        "max_reloj": Fraction(0),
        "max_reloj_etiqueta": "",
    }
    for n in range(1, 6):
        for aristas in _generador(n):
            metricas["grafos"] = int(metricas["grafos"]) + 1
            componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
            for indice, componente in enumerate(componentes):
                metricas["componentes"] = int(metricas["componentes"]) + 1
                etiqueta = "n%d_%s|%s" % (
                    n,
                    "-".join(map(str, componente)),
                    ",".join("%d-%d" % par for par in aristas),
                )
                locales = por_componente[indice]
                tamano = len(componente)
                posicion_de = {
                    vertice: orden for orden, vertice in enumerate(componente)
                }
                aristas_locales = tuple(
                    (posicion_de[primero], posicion_de[segundo])
                    for primero, segundo in locales
                )
                laplaciano = _laplaciano_de_componente(locales, componente)
                terminales = _terminales_canonicos_kron(tamano)
                filas, interior = _poisson_de_componente(laplaciano, terminales)
                green, interior_g, _pares = _green_de_componente(
                    laplaciano, terminales
                )
                if not interior:
                    falla.exige(
                        _ley_reloj(laplaciano, tuple(), interior, tuple(), green),
                        "%s: el reloj falla sin interior" % etiqueta,
                    )
                    continue
                metricas["con_interior"] = int(metricas["con_interior"]) + 1
                reducido, determinante = _schur_de_componente(
                    laplaciano, terminales
                )
                factor = int(determinante)

                # 51a: bosques, integralidad y blindaje.
                falla.exige(
                    _ley_bosques(
                        tamano,
                        aristas_locales,
                        terminales,
                        filas,
                        interior,
                        factor,
                        reducido,
                    ),
                    "%s: los bosques no explican det L_II, P o L_red"
                    % etiqueta,
                )
                metricas["bosques"] = int(metricas["bosques"]) + 1
                falla.exige(
                    _ley_blindaje(
                        tamano, aristas_locales, terminales, filas, interior
                    ),
                    "%s: el soporte nulo de P no es blindaje topologico"
                    % etiqueta,
                )
                metricas["blindaje"] = int(metricas["blindaje"]) + 1
                if any(valor == 0 for fila in filas for valor in fila):
                    metricas["con_cero"] = int(metricas["con_cero"]) + 1
                if factor > metricas["max_bosques"]:
                    metricas["max_bosques"] = factor
                    metricas["max_bosques_etiqueta"] = etiqueta

                # 51b: exponente minimo cruzado con F_T y con D_1.
                factor_hessiano, hessiano = _hessiano_de_componente(
                    locales, componente, terminales
                )
                exponente = _exponente_minimo(factor_hessiano, hessiano)
                integral_en_cero = all(
                    valor.denominator == 1
                    for fila in hessiano
                    for valor in fila
                )
                falla.exige(
                    factor_hessiano == factor,
                    "%s: los dos caminos discrepan en det L_II" % etiqueta,
                )
                falla.exige(
                    _ley_exponente(exponente, integral_en_cero),
                    "%s: el exponente minimo no cierra" % etiqueta,
                )
                divisores = _divisores_determinantes(laplaciano, interior)
                clave = (
                    len(interior),
                    "F_T=1" if factor == 1 else "F_T>1",
                    "D1=1" if divisores[1] == 1 else "D1>1",
                )
                tabla = metricas["tabla"]
                cuenta = tabla.setdefault(clave, {})
                cuenta[exponente] = cuenta.get(exponente, 0) + 1
                if exponente == 0:
                    metricas["exponente_0"] = (
                        int(metricas["exponente_0"]) + 1
                    )
                    if factor == 1:
                        metricas["exponente_0_trivial"] = (
                            int(metricas["exponente_0_trivial"]) + 1
                        )
                else:
                    metricas["con_denominador"] = (
                        int(metricas["con_denominador"]) + 1
                    )
                    if exponente == 1:
                        metricas["exponente_1"] = (
                            int(metricas["exponente_1"]) + 1
                        )

                # 51c: reloj de absorcion.
                valores, interior_r, grados = _reloj_de_absorcion(
                    laplaciano, terminales
                )
                falla.exige(
                    interior_r == tuple(interior),
                    "%s: el reloj no cubre el interior de P" % etiqueta,
                )
                falla.exige(
                    _ley_reloj(laplaciano, valores, interior_r, grados, green),
                    "%s: el reloj no cumple la recursion local o baja de G_ii"
                    % etiqueta,
                )
                for valor in valores:
                    if valor > metricas["max_reloj"]:
                        metricas["max_reloj"] = valor
                        metricas["max_reloj_etiqueta"] = etiqueta
    return metricas


# ---------------------------------------------------------------------------
# Salida
# ---------------------------------------------------------------------------


def _formato(valor: Fraction) -> str:
    if valor.denominator == 1:
        return str(valor.numerator)
    return "%d/%d" % (valor.numerator, valor.denominator)


def _falsadores_internos() -> List[str]:
    """Las tres leyes tienen que **refutar** cuando se les miente."""

    fallos: List[str] = []

    # 51a: en C4 con T = (0, 1, 2) el bosque es unico y el nodo 3 se reparte
    # 1-0-1 entre los terminales 0 y 2.
    laplaciano = _laplaciano_de_componente(
        ((0, 1), (1, 2), (2, 3), (3, 0)), (0, 1, 2, 3)
    )
    total, reparto = _bosques_enraizados(
        4, ((0, 1), (1, 2), (2, 3), (3, 0)), (0, 1, 2)
    )
    if total != 2 or reparto[(3, 0)] != 1 or reparto[(3, 1)] != 0:
        fallos.append("51a cuenta mal los bosques de C4 con T=(0,1,2)")
    if reparto[(3, 2)] != 1:
        fallos.append("51a pierde el bosque enraizado en el segundo terminal")
    filas, interior = _poisson_de_componente(laplaciano, (0, 1, 2))
    if not _ley_bosques(
        4,
        ((0, 1), (1, 2), (2, 3), (3, 0)),
        (0, 1, 2),
        filas,
        interior,
        total,
        _schur_de_componente(laplaciano, (0, 1, 2))[0],
    ):
        fallos.append("51a no cierra en C4, donde si cierra")

    # 51a': el blindaje se refuta con una fila que miente.
    if _ley_blindaje(
        4,
        ((0, 1), (1, 2), (2, 3), (3, 0)),
        (0, 1, 2),
        ((Fraction(1), Fraction(0), Fraction(0)),),
        (3,),
    ):
        fallos.append("51a' acepta un cero que no es blindaje")

    # 51b: k > 3 refuta y k = 0 tiene que coincidir con H entero.
    if _ley_exponente(4, True):
        fallos.append("51b acepta un exponente 4")
    if _ley_exponente(0, False):
        fallos.append("51b acepta k=0 con H fraccionario")
    if _ley_exponente(1, True):
        fallos.append("51b acepta k=1 con H ya entero")

    # 51c: la recursion local refuta un reloj falso.
    _, interior_r, grados = _reloj_de_absorcion(laplaciano, (0, 1, 2))
    green, _interior_g, _ = _green_de_componente(laplaciano, (0, 1, 2))
    if _ley_reloj(
        laplaciano, (Fraction(9),), interior_r, grados, green
    ):
        fallos.append("51c acepta un reloj falso en C4")
    return fallos


def _duda_afin() -> List[str]:
    """El contraejemplo exacto contra la lectura afín de `P` (Gemini)."""

    lineas: List[str] = []
    sin_peso = _laplaciano_de_componente(
        ((0, 1), (1, 2), (2, 3), (3, 0)), (0, 1, 2, 3)
    )
    con_peso = [list(fila) for fila in sin_peso]
    con_peso[0][0] += 1
    con_peso[3][3] += 1
    con_peso[0][3] -= 1
    con_peso[3][0] -= 1
    for nombre, laplaciano in (("unitario", sin_peso), ("w(3-0)=2", con_peso)):
        filas, interior = _poisson_de_componente(laplaciano, (0, 1))
        if not interior:
            continue
        lineas.append(
            "  C4 T=(0,1) %-9s P(3) = (%s)"
            % (
                nombre,
                ", ".join(_formato(valor) for valor in filas[-1]),
            )
        )
    return lineas


def main() -> int:
    falla = Falla()
    for razon in _falsadores_internos():
        falla.exige(False, razon)

    # Testigos: F_T y el reparto entero de bosques.
    print("MEDICION | 51a | F_T = det L_II y d*P del primer interior")
    for nombre, aristas, n in _TESTIGOS:
        componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
        componente = componentes[0]
        laplaciano = _laplaciano_de_componente(
            por_componente[0], componente
        )
        terminales = _terminales_canonicos_kron(len(componente))
        filas, interior = _poisson_de_componente(laplaciano, terminales)
        if not interior:
            print("  %-14s n=%-2d sin interior" % (nombre, len(componente)))
            continue
        _reducido, determinante = _schur_de_componente(laplaciano, terminales)
        factor = int(determinante)
        entero = all(
            (factor * valor).denominator == 1 for fila in filas for valor in fila
        )
        falla.exige(
            entero and all(factor * valor >= 0 for fila in filas for valor in fila),
            "%s: d*P no es entera no negativa" % nombre,
        )
        falla.exige(
            all(sum(fila) == 1 for fila in filas),
            "%s: la fila de P no suma 1" % nombre,
        )
        print(
            "  %-14s n=%-2d F_T=%-6d d*P[0]=(%s)"
            % (
                nombre,
                len(componente),
                factor,
                ", ".join(
                    _formato(Fraction(factor) * valor) for valor in filas[0]
                ),
            )
        )

    print("MEDICION | 51c | reloj de absorcion: pasos esperados hasta tocar T")
    for nombre, aristas, n in _TESTIGOS:
        componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
        componente = componentes[0]
        laplaciano = _laplaciano_de_componente(por_componente[0], componente)
        terminales = _terminales_canonicos_kron(len(componente))
        valores, interior, grados = _reloj_de_absorcion(laplaciano, terminales)
        green, _interior_g, _pares = _green_de_componente(laplaciano, terminales)
        if not interior:
            continue
        falla.exige(
            _ley_reloj(laplaciano, valores, interior, grados, green),
            "%s: el reloj no cumple la recursion local" % nombre,
        )
        print(
            "  %-14s |I|=%-2d max t=%-8s t[0]=%-8s G[0,0]=%s"
            % (
                nombre,
                len(interior),
                _formato(max(valores)),
                _formato(valores[0]),
                _formato(green[0][0]),
            )
        )

    print("MEDICION | 51b | la medida armonica no es una coordenada afín")
    for linea in _duda_afin():
        print(linea)
    print(
        "  la afin no cambia con las conductancias; la armonica si: "
        "esa es la diferencia que el mapa no separa"
    )

    metricas = _censo(falla)
    print(
        "MEDICION | 51a-c | %d grafos, %d componentes, %d con interior"
        % (
            metricas["grafos"],
            metricas["componentes"],
            metricas["con_interior"],
        )
    )
    print(
        "MEDICION | 51a | bosques enumerados: det L_II = F_T, d*P entera y "
        "d*L_red entera en %d componentes; F_T maximo %d (%s)"
        % (
            metricas["bosques"],
            metricas["max_bosques"],
            metricas["max_bosques_etiqueta"],
        )
    )
    print(
        "MEDICION | 51a' | blindaje topologico: P_it = 0 <=> i no alcanza t "
        "dentro de I en %d componentes (%d con algun cero)"
        % (metricas["blindaje"], metricas["con_cero"])
    )
    print(
        "MEDICION | 51b | H ya entero (k=0) en %d componentes; de ellos %d "
        "tienen F_T=1 y %d tienen F_T>1 sin que el denominador llegue a H"
        % (
            metricas["exponente_0"],
            metricas["exponente_0_trivial"],
            int(metricas["exponente_0"]) - int(metricas["exponente_0_trivial"]),
        )
    )
    print(
        "MEDICION | 51b | con denominador en H: %d componentes, de los "
        "cuales %d se apagan con una sola potencia (k=1) y el resto con dos o tres"
        % (metricas["con_denominador"], metricas["exponente_1"])
    )
    print("MEDICION | 51b | tabla (|I|, F_T, D_1) -> exponente minimo")
    for clave in sorted(metricas["tabla"], key=lambda c: (c[0], c[1], c[2])):
        cuenta = metricas["tabla"][clave]
        detalle = ", ".join(
            "k=%d:%d" % (exponente, cuenta[exponente])
            for exponente in sorted(cuenta)
        )
        print("  |I|=%d %-6s %-5s -> %s" % (clave + (detalle,)))
    print(
        "MEDICION | 51c | reloj de absorcion maximo %s en %s"
        % (
            _formato(metricas["max_reloj"]),
            metricas["max_reloj_etiqueta"],
        )
    )

    if falla.razones:
        for razon in falla.razones[:20]:
            print("REFUTADO | %s" % razon, file=sys.stderr)
        print("RC 1 | %d refutaciones" % len(falla.razones), file=sys.stderr)
        return 1
    print("RC 0 | las tres leyes cierran en los doce testigos y en el censo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
