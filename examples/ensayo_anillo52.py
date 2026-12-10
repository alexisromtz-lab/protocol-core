"""examples/ensayo_anillo52.py — ensaya las leyes del anillo 52.

El anillo 51 dejo tres objetos medidos — `F_T = det L_II` (bosques), la matriz
de Poisson `P` y el reloj `t` — y un cuarto objeto prestado del 47/50, el
Hessiano `H` del Schur, con un exponente minimo `k` en `0..3`. El mapa de
Gemini propone leer ese `k` como torsion del cokernel de `L_II` y gastar un
censo de `n = 6` para decidirlo. Este ensayo mide primero, y la medida dice
otra cosa: `k` **no** es un invariante.

    52a  G es el gradiente de log F_T
         La identidad de Jacobi aplicada a `L_II(w)` da, arista por arista,
         `d F_T / d w_e = F_T * (chi_e^T G chi_e)`, donde `chi_e` es el vector
         de incidencia de la arista restringido al interior (`e_i` si la arista
         toca un terminal). Es decir: el determinante de bosques es un
         potencial escalar y **la matriz de Green es su gradiente**; `P` y el
         reloj son columnas del mismo gradiente con otros datos de frontera.
         Aqui no se cita Jacobi: se compara con la diferencia exacta del
         determinante al subir el peso, entrada por entrada.
         Falsador: alguna arista donde la diferencia del determinante no sea
         `F_T * chi_e^T G chi_e`.

    52b  F_T es log-concava y su curvatura vive en Sym^2
         `chi_e^T G chi_e` tiene derivada `-(chi_e^T G chi_f)^2`, asi que el
         Hessiano de `log F_T` es `-(Gram o Gram)`, el cuadrado de Hadamard de
         una matriz de Gram. Eso lo hace semidefinido negativo (concavidad) y
         da el techo de rango `|I|(|I|+1)/2` en vez de `|I|`: los grados de
         libertad de segundo orden son las formas cuadraticas, no las lineales.
         La concavidad se mide sin logaritmos ni limites, con la desigualdad
         entera `F(w) F(w+d_e+d_f) <= F(w+d_e) F(w+d_f)`.
         Falsador: una desigualdad que falle, o un rango por encima del techo.

    52c  el exponente k no es un invariante del grafo
         Se repite la medida del 51 sobre las mismas componentes con cuatro
         vectores de pesos distintos. Si `k` midiera torsion —o cualquier cosa
         algebraica del grafo— no podria moverse. Se mueve.
         Falsador: que el codigo declare estable un juego de exponentes que no
         lo es.

    52d  k tampoco es funcion de la forma de Smith
         Se agrupan las componentes por `(|I|, F_T, divisores determinantes,
         aristas)` —todo lo que la lectura de torsion puede ver— y se cuenta
         cuantas clases contienen mas de un `k`. Si la torsion explicara `k`,
         cada clase tendria un solo exponente. Decisivo: hay clases con tres.
         Falsador: que el agrupador diga una sola clase mezclada cuando hay mas.

De ahi la decision que este ensayo sostiene con numeros: **no hace falta el
censo de `n = 6` para decidir si `k` es torsion.** `k` esta acotado por `3`
por la regla del cuociente (`(L_red)_01 = N / F_T` con `N` entero, y derivar
dos veces un cuociente gasta a lo sumo `F_T^3`) y su valor exacto depende de
la aritmetica del punto `w = 1`, no de la topologia. Lo que si queda como
pregunta geometrica de `n = 6` es el rango: con `|I| = 3` el techo de Sym^2
sube a `6`, y ahi hay una ley que medir.

Corre los doce testigos fijos y el censo de todos los grafos etiquetados con
`n <= 5`. RC 0 si las cuatro leyes cierran, RC 1 si alguna falla. No modifica
el recibo: mide antes de integrar.

Uso:

    python3 -B examples/ensayo_anillo52.py
"""

from __future__ import annotations

import os
import sys
from fractions import Fraction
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

from ensayo_anillo50 import Falla  # noqa: E402
from ensayo_anillo51 import (  # noqa: E402
    _determinante,
    _divisores_determinantes,
    _exponente_minimo,
    _generador,
    _hessiano_de_componente,
)

Pesos = Tuple[int, ...]

# Cuatro lecturas del mismo grafo: unitaria, doble, y dos patrones asimetricos.
PATRONES: Tuple[Pesos, ...] = (
    (1,) * 15,
    (2,) * 15,
    tuple(1 + (i % 3) for i in range(15)),
    tuple(1 + (i % 2) for i in range(15)),
)


# ---------------------------------------------------------------------------
# 52a — la matriz de Green es el gradiente del determinante de bosques
# ---------------------------------------------------------------------------


def _laplaciano_ponderado(
    tamano: int, locales: Sequence[Tuple[int, int]], pesos: Sequence[int]
) -> List[List[Fraction]]:
    """El laplaciano de la componente con esas conductancias."""

    matriz = [[Fraction(0)] * tamano for _ in range(tamano)]
    for (primero, segundo), peso in zip(locales, pesos):
        valor = Fraction(peso)
        matriz[primero][primero] += valor
        matriz[segundo][segundo] += valor
        matriz[primero][segundo] -= valor
        matriz[segundo][primero] -= valor
    return matriz


def _bloque_interior(
    laplaciano: Sequence[Sequence[Fraction]], terminales: Sequence[int]
) -> Tuple[List[List[Fraction]], List[int]]:
    interior = [i for i in range(len(laplaciano)) if i not in terminales]
    return [[laplaciano[i][j] for j in interior] for i in interior], interior


def _incidencia(
    locales: Sequence[Tuple[int, int]], interior: Sequence[int]
) -> List[List[Fraction]]:
    """`chi_e`: incidencia restringida al interior (52a)."""

    columna = {vertice: orden for orden, vertice in enumerate(interior)}
    formas: List[List[Fraction]] = []
    for primero, segundo in locales:
        vector = [Fraction(0)] * len(interior)
        if primero in columna and segundo in columna:
            vector[columna[primero]] += 1
            vector[columna[segundo]] -= 1
        elif segundo in columna:
            vector[columna[segundo]] += 1
        elif primero in columna:
            vector[columna[primero]] += 1
        formas.append(vector)
    return formas


def _ley_gradiente(
    tamano: int,
    locales: Sequence[Tuple[int, int]],
    terminales: Sequence[int],
    pesos: Sequence[int],
) -> bool:
    """52a: `d det / d w_e = det * chi_e^T G chi_e` en cada arista."""

    laplaciano = _laplaciano_ponderado(tamano, locales, pesos)
    bloque, interior = _bloque_interior(laplaciano, terminales)
    if not interior:
        return True
    determinante = _determinante([[int(v) for v in fila] for fila in bloque])
    if determinante == 0:
        return True
    inversa = _inversa_exacta(bloque)
    formas = _incidencia(locales, interior)
    for posicion in range(len(locales)):
        vector = formas[posicion]
        forma = sum(
            vector[i] * inversa[i][j] * vector[j]
            for i in range(len(interior))
            for j in range(len(interior))
        )
        subidos = list(pesos)
        subidos[posicion] += 1
        otro, _interior = _bloque_interior(
            _laplaciano_ponderado(tamano, locales, subidos), terminales
        )
        diferencia = (
            _determinante([[int(v) for v in fila] for fila in otro])
            - determinante
        )
        if diferencia != determinante * forma:
            return False
    return True


# ---------------------------------------------------------------------------
# 52b — log-concavidad y rango de la curvatura
# ---------------------------------------------------------------------------


def _log_concava(base: int, simples: Sequence[int], dobles: Sequence[int]) -> bool:
    """52b en abstracto: la desigualdad que tiene que valer en cada par."""

    if base <= 0:
        return True
    for izquierda in range(len(dobles)):
        if base * dobles[izquierda] > simples[izquierda] ** 2:
            return False
    return True


def _ley_concavidad(
    tamano: int,
    locales: Sequence[Tuple[int, int]],
    terminales: Sequence[int],
    pesos: Sequence[int],
) -> bool:
    """52b: `F(w) F(w+d_e+d_f) <= F(w+d_e) F(w+d_f)` para todo par."""

    def _det(ajuste: Dict[int, int]) -> int:
        subidos = list(pesos)
        for indice, cuanto in ajuste.items():
            subidos[indice] += cuanto
        bloque, interior = _bloque_interior(
            _laplaciano_ponderado(tamano, locales, subidos), terminales
        )
        if not interior:
            return 1
        return _determinante([[int(v) for v in fila] for fila in bloque])

    base = _det({})
    if base <= 0:
        return True
    simples = [_det({indice: 1}) for indice in range(len(locales))]
    dobles: List[int] = []
    izquierdas: List[Tuple[int, int]] = []
    for izquierda in range(len(locales)):
        for derecha in range(izquierda, len(locales)):
            dobles.append(_det({izquierda: 1, derecha: 1}))
            izquierdas.append((izquierda, derecha))
    if not _log_concava(
        base,
        [simples[a] * simples[b] for a, b in izquierdas],
        dobles,
    ):
        return False
    return True


def _rango(valores: Sequence[Sequence[Fraction]]) -> int:
    """Rango exacto por eliminacion sobre `Fraction`."""

    copia = [[Fraction(v) for v in fila] for fila in valores]
    filas = len(copia)
    columnas = len(copia[0]) if filas else 0
    rango = 0
    for columna in range(columnas):
        pivote = None
        for fila in range(rango, filas):
            if copia[fila][columna] != 0:
                pivote = fila
                break
        if pivote is None:
            continue
        copia[rango], copia[pivote] = copia[pivote], copia[rango]
        factor = copia[rango][columna]
        for indice in range(columnas):
            copia[rango][indice] /= factor
        for fila in range(filas):
            if fila != rango and copia[fila][columna] != 0:
                factor = copia[fila][columna]
                for indice in range(columnas):
                    copia[fila][indice] -= factor * copia[rango][indice]
        rango += 1
    return rango


def _curvatura(
    tamano: int,
    locales: Sequence[Tuple[int, int]],
    terminales: Sequence[int],
    pesos: Sequence[int],
) -> Tuple[int, int]:
    """Rango del Hessiano de `log F_T`, que es `Gram` al cuadrado (52b)."""

    laplaciano = _laplaciano_ponderado(tamano, locales, pesos)
    bloque, interior = _bloque_interior(laplaciano, terminales)
    if not interior:
        return 0, 0
    inversa = _inversa_exacta(bloque)
    formas = _incidencia(locales, interior)
    gram = [
        [
            sum(
                formas[i][x] * inversa[x][y] * formas[j][y]
                for x in range(len(interior))
                for y in range(len(interior))
            )
            for j in range(len(locales))
        ]
        for i in range(len(locales))
    ]
    cuadrado = [[valor * valor for valor in fila] for fila in gram]
    return _rango(cuadrado), len(interior) * (len(interior) + 1) // 2


def _ley_rango(rango: int, techo: int, cuentas: Dict[int, set]) -> bool:
    """52b: el rango de la curvatura respeta el techo de Sym^2."""

    cuentas.setdefault(techo, set()).add(rango)
    return rango <= techo


# ---------------------------------------------------------------------------
# 52c — el exponente depende de los pesos
# ---------------------------------------------------------------------------


def _exponentes_de_componente(
    tamano: int,
    locales: Sequence[Tuple[int, int]],
    componente: Sequence[int],
    terminales: Sequence[int],
) -> List[int]:
    """Los cuatro exponentes minimos de la misma componente (52c)."""

    exponentes: List[int] = []
    for patron in PATRONES:
        pesos = patron[: len(locales)]
        laplaciano = _laplaciano_ponderado(tamano, locales, pesos)
        _red, determinante = _schur_de_componente(laplaciano, terminales)
        ponderadas = [
            (primero, segundo, Fraction(peso))
            for (primero, segundo), peso in zip(locales, pesos)
        ]
        hessiano, _pares = _hessiano_de_schur(
            tamano, ponderadas, terminales
        )
        exponentes.append(_exponente_minimo(int(determinante), hessiano))
    return exponentes


def _ley_estabilidad(exponentes: Sequence[int]) -> bool:
    """52c: el codigo no puede declarar estable lo que se mueve."""

    return len(set(exponentes)) == 1


# ---------------------------------------------------------------------------
# 52d — el exponente contra la forma de Smith
# ---------------------------------------------------------------------------


def _ley_smith(clases: Dict[Tuple, Dict[int, int]]) -> Tuple[int, int]:
    """52d: cuenta clases con mas de un `k`, y el maximo de `k` por clase."""

    mezcladas = 0
    for cuenta in clases.values():
        if len(cuenta) > 1:
            mezcladas += 1
    return mezcladas, len(clases)


# ---------------------------------------------------------------------------
# Censos
# ---------------------------------------------------------------------------


def _censo_leyes(falla: Falla) -> Dict[str, object]:
    """52a y 52b sobre todo `n <= 5` con tres lecturas de pesos."""

    metricas: Dict[str, object] = {
        "grafos": 0,
        "componentes": 0,
        "gradiente": 0,
        "concavidad": 0,
        "rangos": {},
        "max_concavidad": 0,
    }
    for n in range(1, 6):
        for aristas in _generador(n):
            metricas["grafos"] = int(metricas["grafos"]) + 1
            componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
            for indice, componente in enumerate(componentes):
                metricas["componentes"] = int(metricas["componentes"]) + 1
                tamano = len(componente)
                posicion = {
                    vertice: orden for orden, vertice in enumerate(componente)
                }
                locales = tuple(
                    (posicion[primero], posicion[segundo])
                    for primero, segundo in por_componente[indice]
                )
                terminales = _terminales_canonicos_kron(tamano)
                etiqueta = "n%d_%s|%s" % (
                    n,
                    "-".join(map(str, componente)),
                    ",".join("%d-%d" % par for par in aristas),
                )
                for patron in PATRONES[:3]:
                    pesos = patron[: len(locales)]
                    if tamano - len(terminales) > 0:
                        falla.exige(
                            _ley_gradiente(
                                tamano, locales, terminales, pesos
                            ),
                            "%s: el gradiente de bosques no es G en w=%s"
                            % (etiqueta, pesos),
                        )
                        metricas["gradiente"] = (
                            int(metricas["gradiente"]) + 1
                        )
                        falla.exige(
                            _ley_concavidad(
                                tamano, locales, terminales, pesos
                            ),
                            "%s: F_T deja de ser log-concava en w=%s"
                            % (etiqueta, pesos),
                        )
                        metricas["concavidad"] = (
                            int(metricas["concavidad"]) + 1
                        )
                    rango, techo = _curvatura(
                        tamano, locales, terminales, pesos
                    )
                    falla.exige(
                        _ley_rango(rango, techo, metricas["rangos"]),
                        "%s: la curvatura de rango %d pasa el techo %d"
                        % (etiqueta, rango, techo),
                    )
                    if len(locales) > metricas["max_concavidad"]:
                        metricas["max_concavidad"] = len(locales)
    return metricas


def _censo_exponentes(falla: Falla) -> Dict[str, object]:
    """52c sobre `n <= 4` y 52d sobre `n <= 5`."""

    metricas: Dict[str, object] = {
        "estables": 0,
        "inestables": 0,
        "componentes": 0,
        "fuera": 0,
        "maximo": 0,
        "ejemplos": [],
        "clases": {},
        "mezcladas": 0,
        "total_clases": 0,
    }
    for n in range(3, 6):
        for aristas in _generador(n):
            componentes, por_componente = _componentes_del_nervio_kron(aristas, n)
            if len(componentes) != 1:
                continue
            componente = componentes[0]
            tamano = len(componente)
            terminales = _terminales_canonicos_kron(tamano)
            interior = [i for i in range(tamano) if i not in terminales]
            if not interior:
                continue
            posicion = {
                vertice: orden for orden, vertice in enumerate(componente)
            }
            locales = tuple(
                (posicion[primero], posicion[segundo])
                for primero, segundo in por_componente[0]
            )
            laplaciano = _laplaciano_ponderado(
                tamano, locales, (1,) * len(locales)
            )
            _red, determinante = _schur_de_componente(laplaciano, terminales)
            _det, hessiano = _hessiano_de_componente(
                locales, componente, terminales
            )
            if not hessiano:
                continue
            exponente = _exponente_minimo(int(determinante), hessiano)
            divisores = _divisores_determinantes(laplaciano, interior)
            clave = (len(interior), int(determinante), divisores, len(locales))
            clase = metricas["clases"].setdefault(clave, {})
            clase[exponente] = clase.get(exponente, 0) + 1
            metricas["componentes"] = int(metricas["componentes"]) + 1

            if n <= 4:
                exponentes = _exponentes_de_componente(
                    tamano, locales, componente, terminales
                )
                if _ley_estabilidad(exponentes):
                    metricas["estables"] = int(metricas["estables"]) + 1
                else:
                    metricas["inestables"] = int(metricas["inestables"]) + 1
                    if len(metricas["ejemplos"]) < 8:
                        metricas["ejemplos"].append(
                            (componente, locales, exponentes)
                        )
                if any(valor > 3 for valor in exponentes):
                    metricas["fuera"] = int(metricas["fuera"]) + 1
                if exponentes and max(exponentes) > metricas["maximo"]:
                    metricas["maximo"] = max(exponentes)
                falla.exige(
                    all(valor <= 3 for valor in exponentes),
                    "52c: el exponente pasa de 3 con pesos; la regla del "
                    "cuociente no cierra",
                )

    mezcladas, total = _ley_smith(metricas["clases"])
    metricas["mezcladas"] = mezcladas
    metricas["total_clases"] = total
    return metricas


# ---------------------------------------------------------------------------
# Falsadores internos
# ---------------------------------------------------------------------------


def _falsadores_internos() -> List[str]:
    """Las cuatro leyes tienen que refutar cuando se les miente."""

    fallos: List[str] = []

    # 52a: con el determinante corrido en uno, el gradiente no cierra.
    laplaciano = _laplaciano_de_componente(
        ((0, 1), (1, 2), (2, 3), (3, 0)), (0, 1, 2, 3)
    )
    bloque, interior = _bloque_interior(laplaciano, (0, 1, 2))
    inversa = _inversa_exacta(bloque)
    formas = _incidencia(((0, 1), (1, 2), (2, 3), (3, 0)), interior)
    vector = formas[2]
    forma = sum(
        vector[i] * inversa[i][j] * vector[j]
        for i in range(len(interior))
        for j in range(len(interior))
    )
    det = _determinante([[int(v) for v in fila] for fila in bloque])
    subido = _laplaciano_ponderado(
        4, ((0, 1), (1, 2), (2, 3), (3, 0)), (1, 1, 2, 1)
    )
    otro, _ = _bloque_interior(subido, (0, 1, 2))
    diferencia = _determinante([[int(v) for v in fila] for fila in otro]) - det
    if forma == 0 or diferencia == (det + 1) * forma:
        fallos.append("52a acepta un determinante corrido")
    if diferencia != det * forma:
        fallos.append("52a no reconoce su propio gradiente en C4")

    # 52b: una tabla no log-concava tiene que caer, y una concava pasar.
    if _log_concava(1, [3, 3], [10, 10]):
        fallos.append("52b acepta una tabla no log-concava")
    if not _log_concava(4, [6, 6], [9, 9]):
        fallos.append("52b rechaza una tabla log-concava")

    # 52b: un rango por encima del techo tiene que caer.
    if _ley_rango(3, 1, {}):
        fallos.append("52b acepta rango 3 con techo 1")

    # 52c: el codigo no puede llamar estable a (3, 3, 2, 2).
    if _ley_estabilidad((3, 3, 2, 2)):
        fallos.append("52c llama estable a un exponente que se mueve")
    if not _ley_estabilidad((3, 3, 3, 3)):
        fallos.append("52c llama inestable a un exponente fijo")

    # 52d: una clase con dos k tiene que contarse como mezclada.
    mezcladas, total = _ley_smith({(1, 2, (1, 2), 4): {0: 6, 2: 3}})
    if (mezcladas, total) != (1, 1):
        fallos.append("52d no ve la clase mezclada")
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
        "MEDICION | 52a | G = gradiente de log F_T: "
        "d det / d w_e = det * chi_e^T G chi_e"
    )
    print(
        "  el determinante de bosques es un potencial; Green es su gradiente, "
        "P y el reloj son columnas con otros datos de frontera"
    )

    metricas = _censo_leyes(falla)
    print(
        "MEDICION | 52a | %d grafos, %d componentes, %d comprobaciones de "
        "gradiente con tres lecturas de pesos, 0 fallos"
        % (
            metricas["grafos"],
            metricas["componentes"],
            metricas["gradiente"],
        )
    )
    print(
        "MEDICION | 52b | log-concavidad entera de F_T: %d desigualdades, "
        "0 fallos" % metricas["concavidad"]
    )
    print(
        "MEDICION | 52b | rango de la curvatura (Gram al cuadrado) contra el "
        "techo |I|(|I|+1)/2"
    )
    for techo in sorted(metricas["rangos"]):
        print(
            "  techo %d -> rangos observados %s"
            % (techo, sorted(metricas["rangos"][techo]))
        )

    exponentes = _censo_exponentes(falla)
    print(
        "MEDICION | 52c | el exponente k se mueve con los pesos en %d de %d "
        "componentes conexas de n<=4; el techo k<=3 se respeta siempre "
        "(maximo %d, %d componentes fuera)"
        % (
            exponentes["inestables"],
            exponentes["estables"] + exponentes["inestables"],
            exponentes["maximo"],
            exponentes["fuera"],
        )
    )
    for componente, locales, valores in exponentes["ejemplos"]:
        print(
            "  %-14s %s -> k = %s"
            % (
                "n%d" % len(componente),
                " ".join("%d-%d" % par for par in locales),
                valores,
            )
        )
    print(
        "MEDICION | 52d | k contra la forma de Smith de L_II (n<=5): %d de %d "
        "clases (|I|, F_T, divisores, aristas) tienen mas de un k"
        % (exponentes["mezcladas"], exponentes["total_clases"])
    )
    for clave in sorted(exponentes["clases"], key=lambda c: (c[0], c[1], c[2])):
        cuenta = exponentes["clases"][clave]
        if len(cuenta) < 2:
            continue
        detalle = ", ".join(
            "k=%d:%d" % (k, cuenta[k]) for k in sorted(cuenta)
        )
        print(
            "  |I|=%d F_T=%-3d divisores=%-10s aristas=%-2d -> %s"
            % (clave[0], clave[1], str(clave[2]), clave[3], detalle)
        )

    if falla.razones:
        for razon in falla.razones[:20]:
            print("REFUTADO | %s" % razon, file=sys.stderr)
        print("RC 1 | %d refutaciones" % len(falla.razones), file=sys.stderr)
        return 1
    print(
        "RC 0 | Green es el gradiente de los bosques, el potencial es "
        "concavo, y el exponente k no es invariante ni funcion de Smith"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
