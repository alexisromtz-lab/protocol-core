"""examples/ensayo_anillo50.py — ensaya las tres leyes del anillo 50.

El anillo 49 cerro el borde por fuera: particion, ley Y-Delta y sandwich de
Cheeger-Steklov. Las tres leen `L_red` o su espectro. Ninguna dice **donde se
sienta el vertice interior** ni **cuanta energia lleva cada arista**. Este
ensayo mide las tres leyes que quedarian en un anillo 50, todas en `Fraction`,
sin punto flotante y sin tocar el recibo todavia:

    50a  medida armonica de Poisson
         P = -L_II^-1 L_IT. Cada fila de P suma exactamente 1 y no tiene
         entradas negativas: el potencial interior es una combinacion convexa
         de los potenciales de frontera, con coeficientes que son la
         probabilidad de que el paseo aleatorio choque con cada terminal.
         Falsador: una fila que no sume 1 o una entrada negativa.

    50b  funcion de Green de Dirichlet
         G = L_II^-1 y, para dos interiores i, j,
         R^T(i, j) = (e_i - e_j)^T G (e_i - e_j). Es la resistencia efectiva
         de la red **con la frontera cortocircuitada en un solo nodo**. Se
         coteja contra la ruta independiente: se contrae T a un vertice, se
         arma el laplaciano contraido y se lee su pseudoinversa. Como
         cortocircuitar solo agrega caminos, R^T(i, j) <= R(i, j) en la red
         original (monotonia de Rayleigh).
         Falsador: G L_II != I, R^T != la ruta contraida, o R^T > R.

    47a  la ley entera que propuso Gemini para el anillo 47
         (det L_II)^3 H_ab es entero en toda red. El ensayo la mide en vez de
         aceptarla: cuenta en cuantas componentes el exponente minimo es 1, 2
         o 3. El 3 se alcanza, pero no es el unico exponente posible.

    50c  principio del maximo y reparto de energia
         Con u_T = (0, 1, ..., |T|-1) y u* su extension armonica,
         min(u_T) <= u*_i <= max(u_T) para todo interior i, y
         sum_{e} w_e (u_i - u_j)^2 = u*^T L u* = u_T^T L_red u_T.
         El reparto por arista es exacto y suma la energia total sin residuo.
         Falsador: un interior fuera del rango, o una suma que no cierre.

El ensayo corre los testigos fijos y despues el censo de **todos** los grafos
etiquetados con n <= 5 (1.099 grafos, 1.513 componentes). RC 0 si las tres
leyes cierran en todos, RC 1 si alguna falla. No modifica el recibo: mide antes
de integrar, como pide la casa.

Uso:

    python3 -B examples/ensayo_anillo50.py
"""

from __future__ import annotations

import itertools
import os
import sys
from fractions import Fraction
from typing import Dict, List, Sequence, Tuple

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

from protocol.composicion import (  # noqa: E402
    _armonica_de_componente,
    _componentes_del_nervio_kron,
    _hessiano_de_schur,
    _inversa_exacta,
    _laplaciano_de_componente,
    _pseudoinversa_laplaciana,
    _resistencia_efectiva,
    _schur_de_componente,
    _terminales_canonicos_kron,
)

Arbol = Tuple[Tuple[int, int], ...]


# ---------------------------------------------------------------------------
# Testigos fijos
# ---------------------------------------------------------------------------

_K4: Arbol = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
_CUBE: Arbol = (
    (0, 1),
    (0, 2),
    (0, 4),
    (1, 3),
    (1, 5),
    (2, 3),
    (2, 6),
    (3, 7),
    (4, 5),
    (4, 6),
    (5, 7),
    (6, 7),
)
_OCT: Arbol = tuple(
    (primero, segundo)
    for primero in range(6)
    for segundo in range(primero + 1, 6)
    if primero // 2 != segundo // 2
)
_ICO: Arbol = tuple(
    [(0, 1 + indice) for indice in range(5)]
    + [(1 + indice, 1 + (indice + 1) % 5) for indice in range(5)]
    + [(6 + indice, 6 + (indice + 1) % 5) for indice in range(5)]
    + [(11, 6 + indice) for indice in range(5)]
    + [(1 + indice, 6 + indice) for indice in range(5)]
    + [(1 + indice, 6 + (indice - 1) % 5) for indice in range(5)]
)
_DOD: Arbol = tuple(
    [(indice, (indice + 1) % 5) for indice in range(5)]
    + [(15 + indice, 15 + (indice + 1) % 5) for indice in range(5)]
    + [(5 + indice, 5 + (indice + 1) % 10) for indice in range(10)]
    + [(indice, 5 + 2 * indice) for indice in range(5)]
    + [(15 + indice, 5 + (2 * indice + 1) % 10) for indice in range(5)]
)

_P4: Arbol = ((0, 1), (1, 2), (2, 3))
_C4: Arbol = ((0, 1), (1, 2), (2, 3), (3, 0))
_ESTRELLA4: Arbol = ((0, 1), (0, 2), (0, 3))
_DELTA3: Arbol = ((0, 1), (1, 2), (2, 0))
_CAMINO_OCULTO: Arbol = ((0, 1), (1, 2))
_RUEDA5: Arbol = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 0),
    (4, 0),
    (4, 1),
    (4, 2),
    (4, 3),
)
_K2: Arbol = ((0, 1),)

_TESTIGOS: Tuple[Tuple[str, Arbol, int], ...] = (
    ("K2", _K2, 2),
    ("P4", _P4, 4),
    ("C4", _C4, 4),
    ("estrella_K1,3", _ESTRELLA4, 4),
    ("delta_3", _DELTA3, 3),
    ("camino_oculto", _CAMINO_OCULTO, 3),
    ("rueda_5", _RUEDA5, 5),
    ("tetraedro", _K4, 4),
    ("cubo", _CUBE, 8),
    ("octaedro", _OCT, 6),
    ("icosaedro", _ICO, 12),
    ("dodecaedro", _DOD, 20),
)


# ---------------------------------------------------------------------------
# 50a — medida armonica de Poisson
# ---------------------------------------------------------------------------


def _poisson_de_componente(
    laplaciano: Sequence[Sequence[int]], terminales: Sequence[int]
) -> Tuple[Tuple[Tuple[Fraction, ...], ...], Tuple[int, ...]]:
    """`P = -L_II^-1 L_IT`, filas interiores y columnas terminales (50a)."""

    tamano = len(laplaciano)
    interior = [indice for indice in range(tamano) if indice not in terminales]
    if not interior:
        return tuple(), tuple(interior)
    matriz_ii = [
        [Fraction(laplaciano[i][j]) for j in interior] for i in interior
    ]
    matriz_it = [
        [Fraction(laplaciano[i][j]) for j in terminales] for i in interior
    ]
    inversa = _inversa_exacta(matriz_ii)
    filas: List[Tuple[Fraction, ...]] = []
    for posicion in range(len(interior)):
        filas.append(
            tuple(
                -sum(
                    inversa[posicion][k] * matriz_it[k][terminal]
                    for k in range(len(interior))
                )
                for terminal in range(len(terminales))
            )
        )
    return tuple(filas), tuple(interior)


# ---------------------------------------------------------------------------
# 50b — Green de Dirichlet y resistencia contraida
# ---------------------------------------------------------------------------


def _green_de_componente(
    laplaciano: Sequence[Sequence[int]], terminales: Sequence[int]
) -> Tuple[
    Tuple[Tuple[Fraction, ...], ...], Tuple[int, ...], Tuple[Tuple[int, int], ...]
]:
    """`G = L_II^-1` y la lista de aristas interiores (50b)."""

    tamano = len(laplaciano)
    interior = [indice for indice in range(tamano) if indice not in terminales]
    if not interior:
        return tuple(), tuple(interior), tuple()
    matriz_ii = [
        [Fraction(laplaciano[i][j]) for j in interior] for i in interior
    ]
    inversa = _inversa_exacta(matriz_ii)
    return (
        tuple(tuple(fila) for fila in inversa),
        tuple(interior),
        tuple(
            (primero, segundo)
            for primero in range(len(interior))
            for segundo in range(primero + 1, len(interior))
        ),
    )


def _laplaciano_contraido(
    laplaciano: Sequence[Sequence[int]],
    terminales: Sequence[int],
    interior: Sequence[int],
) -> List[List[int]]:
    """Laplaciano con la frontera T contraida en el nodo `0` (50b).

    Los nodos `1..|I|` son los interiores en su orden. Una arista terminal-
    terminal se vuelve un lazo y no aporta; las aristas paralelas se suman.
    """

    posicion = {vertice: orden + 1 for orden, vertice in enumerate(interior)}
    tamano = len(interior) + 1
    contraido = [[0] * tamano for _ in range(tamano)]
    for primera in range(len(laplaciano)):
        for segunda in range(primera + 1, len(laplaciano)):
            peso = -laplaciano[primera][segunda]
            if peso == 0:
                continue
            en_terminal = primera in terminales
            dos_terminales = segunda in terminales
            if en_terminal and dos_terminales:
                continue
            if en_terminal or dos_terminales:
                a, b = 0, (posicion[segunda] if en_terminal else posicion[primera])
            else:
                a, b = posicion[primera], posicion[segunda]
            contraido[a][a] += peso
            contraido[b][b] += peso
            contraido[a][b] -= peso
            contraido[b][a] -= peso
    return contraido


def _resistencias_contraidas(
    laplaciano: Sequence[Sequence[int]],
    terminales: Sequence[int],
    interior: Sequence[int],
) -> Tuple[Tuple[Tuple[Fraction, ...], ...], Tuple[Tuple[int, int], ...]]:
    """Resistencias entre interiores con T cortocircuitado, por `L^+` (50b)."""

    if len(interior) < 2:
        return tuple(), tuple()
    contraido = _laplaciano_contraido(laplaciano, terminales, interior)
    tamano = len(contraido)
    pseudo = _pseudoinversa_laplaciana(contraido, (tuple(range(tamano)),))
    pares = tuple(
        (primero, segundo)
        for primero in range(len(interior))
        for segundo in range(primero + 1, len(interior))
    )
    valores = tuple(
        _resistencia_efectiva(pseudo, primero + 1, segundo + 1)
        for primero, segundo in pares
    )
    return valores, pares


def _resistencias_originales(
    laplaciano: Sequence[Sequence[int]],
) -> List[List[Fraction]]:
    """`L^+` de la componente original, para la cota de Rayleigh (50b)."""

    tamano = len(laplaciano)
    if tamano < 2:
        return [[Fraction(0)] * tamano for _ in range(tamano)]
    return _pseudoinversa_laplaciana(laplaciano, (tuple(range(tamano)),))


# ---------------------------------------------------------------------------
# 50c — principio del maximo y reparto de energia
# ---------------------------------------------------------------------------


def _ley_poisson(filas: Sequence[Sequence[Fraction]]) -> bool:
    """50a: cada fila suma 1 y ninguna entrada es negativa."""

    return all(
        sum(fila) == 1 and all(valor >= 0 for valor in fila)
        for fila in filas
    )


def _ley_maximo(
    potencial: Sequence[Fraction],
    frontera: Sequence[Fraction],
    interior: Sequence[int],
) -> bool:
    """50c: el interior no sale del rango de la frontera."""

    if not interior:
        return True
    return (
        min(frontera)
        <= min(potencial[vertice] for vertice in interior)
        <= max(potencial[vertice] for vertice in interior)
        <= max(frontera)
    )


def _ley_energia(
    reparto: Sequence[Fraction], energia: Fraction
) -> bool:
    """50c: el reparto por arista suma exactamente la energia total."""

    return sum(reparto) == energia


def _exponente_de_denominadores(
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    terminales: Sequence[int],
) -> Tuple[Fraction, int]:
    """Menor `k` con `(det L_II)^k H` entero, para la 47a que propuso Gemini.

    El enunciado de tercer orden afirma que `k = 3` basta en toda red. El
    ensayo mide el exponente **mínimo** por componente en vez de aceptar la
    cota: `1` es plano o afín, `2` cancela un factor y `3` la alcanza.
    """

    tamano = len(componente)
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    aristas_locales = [
        (posicion[primero], posicion[segundo]) for primero, segundo in locales
    ]
    laplaciano = _laplaciano_de_componente(locales, componente)
    _reducido, determinante = _schur_de_componente(laplaciano, terminales)
    if len(terminales) < 2 or len(terminales) >= tamano:
        return determinante, 0
    hessiano, _pares = _hessiano_de_schur(
        tamano,
        [(a, b, Fraction(1)) for a, b in aristas_locales],
        terminales,
    )
    for exponente in (1, 2, 3):
        if all(
            (determinante**exponente * valor).denominator == 1
            for fila in hessiano
            for valor in fila
        ):
            return determinante, exponente
    return determinante, 4


def _energia_por_arista(
    aristas: Sequence[Tuple[int, int]],
    potencial: Sequence[Fraction],
) -> Tuple[Fraction, ...]:
    """`w_e (u_i - u_j)^2` por arista, con `w_e = 1` (50c)."""

    return tuple(
        (potencial[primero] - potencial[segundo]) ** 2
        for primero, segundo in aristas
    )


# ---------------------------------------------------------------------------
# Medición de una componente
# ---------------------------------------------------------------------------


class Falla:
    def __init__(self) -> None:
        self.razones: List[str] = []

    def exige(self, condicion: bool, razon: str) -> None:
        if not condicion:
            self.razones.append(razon)


def _medir_componente(
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    falla: Falla,
    etiqueta: str,
) -> Dict[str, object]:
    tamano = len(componente)
    laplaciano = _laplaciano_de_componente(locales, componente)
    posicion = {vertice: orden for orden, vertice in enumerate(componente)}
    aristas_locales = tuple(
        (posicion[primero], posicion[segundo]) for primero, segundo in locales
    )
    terminales = _terminales_canonicos_kron(tamano)
    terminales_locales = set(terminales)
    filas, interior = _poisson_de_componente(laplaciano, terminales)
    resultado: Dict[str, object] = {
        "vertices": tamano,
        "terminales": len(terminales),
        "interiores": len(interior),
    }

    # 50a: filas estocasticas y no negativas.
    falla.exige(
        _ley_poisson(filas), "%s: la medida de Poisson no cierra" % etiqueta
    )
    resultado["poisson"] = filas

    # 50a: la medida armonica reproduce la extension de 46a.
    if interior:
        (
            u_frontera,
            u,
            _equilibrio,
            energia,
            energia_seccion,
            _brecha,
            _perturbada,
        ) = _armonica_de_componente(laplaciano, terminales)
        for posicion, vertice in enumerate(interior):
            extendido = sum(
                filas[posicion][columna] * u_frontera[columna]
                for columna in range(len(terminales))
            )
            falla.exige(
                extendido == u[vertice],
                "%s: P no reproduce la extension armonica" % etiqueta,
            )
        falla.exige(
            _ley_maximo(u, u_frontera, interior),
            "%s: el interior rompe el principio del maximo" % etiqueta,
        )
        # 50c: reparto exacto de la energia por arista.
        reparto = _energia_por_arista(aristas_locales, u)
        falla.exige(
            _ley_energia(reparto, energia),
            "%s: el reparto de energia no suma la energia total" % etiqueta,
        )
        falla.exige(
            energia == energia_seccion,
            "%s: la energia no coincide con la seccion" % etiqueta,
        )
        total = energia
        interior_energia = sum(
            (u[primero] - u[segundo]) ** 2
            for primero, segundo in aristas_locales
            if primero not in terminales_locales
            and segundo not in terminales_locales
        )
        resultado["energia"] = total
        resultado["energia_interior"] = interior_energia
        resultado["fraccion_interior"] = (
            Fraction(interior_energia, 1) / total if total != 0 else Fraction(0)
        )
        resultado["min_interior"] = min(
            u[vertice] for vertice in interior
        )
        resultado["max_interior"] = max(
            u[vertice] for vertice in interior
        )

    # 50b: Green, ruta contraida y cota de Rayleigh.
    green, interior_g, pares = _green_de_componente(laplaciano, terminales)
    resultado["green"] = green
    if interior_g:
        matriz_ii = [
            [Fraction(laplaciano[i][j]) for j in interior_g] for i in interior_g
        ]
        producto = [
            [
                sum(
                    green[fila][k] * matriz_ii[k][columna]
                    for k in range(len(interior_g))
                )
                for columna in range(len(interior_g))
            ]
            for fila in range(len(interior_g))
        ]
        identidad = [
            [
                Fraction(1) if fila == columna else Fraction(0)
                for columna in range(len(interior_g))
            ]
            for fila in range(len(interior_g))
        ]
        falla.exige(
            producto == identidad, "%s: G no invierte L_II" % etiqueta
        )
        falla.exige(
            all(
                green[fila][columna] == green[columna][fila]
                for fila in range(len(interior_g))
                for columna in range(len(interior_g))
            ),
            "%s: G no es simetrica" % etiqueta,
        )
        falla.exige(
            all(green[k][k] > 0 for k in range(len(interior_g))),
            "%s: G no es definida positiva en la diagonal" % etiqueta,
        )
        contraidas, _ = _resistencias_contraidas(
            laplaciano, terminales, interior_g
        )
        # La diagonal de Green es la resistencia del interior a la frontera
        # cortocircuitada: R^T(i, T) = G_ii.
        contraido = _laplaciano_contraido(
            laplaciano, terminales, interior_g
        )
        pseudo_contraida = _pseudoinversa_laplaciana(
            contraido, (tuple(range(len(contraido))),)
        )
        for posicion in range(len(interior_g)):
            falla.exige(
                _resistencia_efectiva(pseudo_contraida, posicion + 1, 0)
                == green[posicion][posicion],
                "%s: G_ii no es la resistencia a la frontera" % etiqueta,
            )
        originales = _resistencias_originales(laplaciano)
        originales_valores: List[Fraction] = []
        for (primero, segundo), contraida in zip(pares, contraidas):
            directa = (
                green[primero][primero]
                + green[segundo][segundo]
                - 2 * green[primero][segundo]
            )
            falla.exige(
                directa == contraida,
                "%s: G y la ruta contraida discrepan" % etiqueta,
            )
            original = _resistencia_efectiva(
                originales, interior_g[primero], interior_g[segundo]
            )
            originales_valores.append(original)
            falla.exige(
                contraida <= original,
                "%s: cortocircuitar la frontera sube la resistencia"
                % etiqueta,
            )
        resultado["rt"] = contraidas
        resultado["rt_original"] = tuple(originales_valores)
        resultado["rt_pares"] = pares
        resultado["green_traza"] = sum(green[k][k] for k in range(len(interior_g)))
    return resultado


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
        "uniforme": 0,
        "fila_uniforme": 0,
        "con_cero": 0,
        "max_fraccion": Fraction(0),
        "max_etiqueta": "",
        "max_ratio": Fraction(0),
        "max_ratio_etiqueta": "",
        "exponentes": {},
        "exponente_4": 0,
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
                medicion = _medir_componente(
                    por_componente[indice], componente, falla, etiqueta
                )
                filas = medicion["poisson"]
                if medicion["interiores"]:
                    metricas["con_interior"] = int(metricas["con_interior"]) + 1
                    _det, exponente = _exponente_de_denominadores(
                        por_componente[indice],
                        componente,
                        _terminales_canonicos_kron(len(componente)),
                    )
                    cuenta = metricas["exponentes"]
                    if exponente:
                        cuenta[exponente] = cuenta.get(exponente, 0) + 1
                    if exponente >= 4:
                        metricas["exponente_4"] = (
                            int(metricas["exponente_4"]) + 1
                        )
                    falla.exige(
                        exponente <= 3,
                        "%s: (det L_II)^3 H deja de ser entero" % etiqueta,
                    )
                    if all(max(fila) - min(fila) == 0 for fila in filas):
                        metricas["uniforme"] = int(metricas["uniforme"]) + 1
                    if any(
                        max(fila) - min(fila) == 0 for fila in filas
                    ):
                        metricas["fila_uniforme"] = (
                            int(metricas["fila_uniforme"]) + 1
                        )
                    if any(
                        valor == 0 for fila in filas for valor in fila
                    ):
                        metricas["con_cero"] = int(metricas["con_cero"]) + 1
                    fraccion = medicion.get(
                        "fraccion_interior", Fraction(0)
                    )
                    if fraccion > metricas["max_fraccion"]:
                        metricas["max_fraccion"] = fraccion
                        metricas["max_etiqueta"] = etiqueta
                    for contraida, original in zip(
                        medicion.get("rt", ()),
                        medicion.get("rt_original", ()),
                    ):
                        if original > 0 and contraida < original:
                            ratio = contraida / original
                            if ratio > metricas["max_ratio"]:
                                metricas["max_ratio"] = ratio
                                metricas["max_ratio_etiqueta"] = etiqueta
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
    if _ley_poisson(((Fraction(1, 2), Fraction(1, 3)),)):
        fallos.append("50a acepta una fila que no suma 1")
    if _ley_poisson(((Fraction(3, 2), Fraction(-1, 2)),)):
        fallos.append("50a acepta una entrada negativa")
    if _ley_maximo(
        (Fraction(0), Fraction(1), Fraction(3)),
        (Fraction(0), Fraction(1), Fraction(2)),
        (2,),
    ):
        fallos.append("50c acepta un interior fuera del rango")
    if _energia_por_arista(((0, 1),), (Fraction(0), Fraction(1))) != (
        Fraction(1),
    ):
        fallos.append("50c mide mal la energia de una arista")
    if _ley_energia((Fraction(1),), Fraction(2)):
        fallos.append("50c acepta un reparto que no suma")
    return fallos


def main() -> int:
    falla = Falla()
    for razon in _falsadores_internos():
        falla.exige(False, razon)
    for nombre, aristas, n in _TESTIGOS:
        componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
        for indice, componente in enumerate(componentes):
            _medir_componente(
                por_componente[indice],
                componente,
                falla,
                "%s_%d" % (nombre, indice),
            )

    # Tabla de testigos: la primera fila de Poisson del primer interior.
    lineas: List[str] = []
    for nombre, aristas, n in _TESTIGOS:
        componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
        laplaciano = _laplaciano_de_componente(
            por_componente[0], componentes[0]
        )
        terminales = _terminales_canonicos_kron(len(componentes[0]))
        filas, interior = _poisson_de_componente(laplaciano, terminales)
        if not interior:
            lineas.append(
                "  %-14s n=%-2d T=%-2d sin interior"
                % (nombre, len(componentes[0]), len(terminales))
            )
            continue
        primera = ", ".join(_formato(valor) for valor in filas[0])
        lineas.append(
            "  %-14s n=%-2d T=%-2d P[0]=(%s)"
            % (nombre, len(componentes[0]), len(terminales), primera)
        )
    print("MEDICION | 50a | medida armonica P[0] del primer interior")
    for linea in lineas:
        print(linea)

    metricas = _censo(falla)
    print(
        "MEDICION | 50a-c | %d grafos, %d componentes, %d con interior"
        % (
            metricas["grafos"],
            metricas["componentes"],
            metricas["con_interior"],
        )
    )
    print(
        "MEDICION | 50a | %d componentes con toda fila de Poisson uniforme y "
        "%d con alguna" % (metricas["uniforme"], metricas["fila_uniforme"])
    )
    print(
        "MEDICION | 50a | %d componentes con alguna entrada nula: hay "
        "interiores que no ven a todos los terminales" % metricas["con_cero"]
    )
    print(
        "MEDICION | 50c | fraccion interior de energia maxima %s en %s"
        % (
            _formato(metricas["max_fraccion"]),
            metricas["max_etiqueta"],
        )
    )
    print(
        "MEDICION | 50b | la frontera cortocircuitada conserva como maximo "
        "%s de la resistencia original (%s)"
        % (
            _formato(metricas["max_ratio"]),
            metricas["max_ratio_etiqueta"],
        )
    )
    exponentes = metricas["exponentes"]
    print(
        "MEDICION | 47a (Gemini) | (det L_II)^3 H entero en todas; exponente "
        "minimo por componente: k=1 en %d, k=2 en %d, k=3 en %d, k>=4 en %d"
        % (
            exponentes.get(1, 0),
            exponentes.get(2, 0),
            exponentes.get(3, 0),
            metricas["exponente_4"],
        )
    )

    if falla.razones:
        for razon in falla.razones[:20]:
            print("REFUTADO | %s" % razon, file=sys.stderr)
        print(
            "RC 1 | %d refutaciones" % len(falla.razones), file=sys.stderr
        )
        return 1
    print(
        "RC 0 | las tres leyes cierran en los doce testigos y en el censo"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
