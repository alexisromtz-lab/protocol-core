#!/usr/bin/env python3
"""examples/nota-hessiano/integralidad_hessiana.py — nota del hessiano.

Tres lecturas exactas sobre el hessiano hiperdual del anillo 46, sin tocar el
recibo publicado y sin importar `protocol`. Complementan `examples/ensayo_anillo50.py`
(otra pestaña), que mide la integralidad sin probarla:

    H1   (det L_II)^3 * H_ab  es entero, y el exponente 3 es el menor posible.
    H2   H == 0  <=>  todo componente de G[I] toca a lo sumo un terminal.
    H3   soporte(H) = pares de aristas activas en el mismo componente interior.
    H4   (e(L_II))^3 * H_ab es entero, con e = mayor factor invariante de Smith
         de L_II = exponente del grupo critico del grafo con T contraida.
         Como e | det L_II, H1 es corolario; y con e el exponente 1 no aparece.
    H5   H es diagonal por bloques de componentes activas: los pesos de borde y
         de componentes con <= 1 terminal son invisibles a segundo orden.
    H6   identidad maestra: H_ab = -g_ab (v_a v_b^T + v_b v_a^T), con
         v_a = b_{a,T} - L_TI L_II^{-1} b_{a,I} y g_ab = b_{a,I}^T G b_{b,I}.
         De ella salen el rango <= 2 de cada bloque, el soporte exacto, la
         prueba general de H2/H3 y la cota den(H) | e * d_P^2 (d_P = lcm den P).
         La igualdad NO es general: el cubo la alcanza, n = 5 no.
    H6b  la cota de denominador que sale de H6: d_P | e y
         lcm(den H) | e * d_P^2 | e^3 | det^3. El cociente q = e d_P^2 / lcm
         vale 1 o 2 en n <= 4 y llega hasta 28 en la muestra de n = 5: la
         constante fina del denominador sigue abierta.

La H3 refuta la dicotomía ingenua «puente => H = 0, ciclo => H != 0»: el camino
oculto tiene dos puentes con curvatura y el Delta tiene tres aristas de ciclo
sin curvatura.

La H4 corrige la metrica del ensayo: normalizar por det L_II puede *rebajar* el
exponente (cuando el grupo critico es no ciclico, det = e*m con m > 1) y hacer
pasar por «afin» una red que si curva. El cubo muestra que ademas e^3 no es la
constante fina: sus denominadores son 19^3, no 114^3.

Uso:

    python3 -B examples/nota-hessiano/integralidad_hessiana.py --check
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --n5 40
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --smith
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --maestra
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --h6

RC: 0 todas las identidades se sostienen · 1 alguna se refuta.

Sin float, sin red, sin marcas de tiempo: sólo `Fraction`, `int` y grafos finitos.
"""
from fractions import Fraction
from itertools import combinations
import random
import sys

# ---------------------------------------------------------------- hiperduales
class HD:
    """a + b e1 + c e2 + d e1 e2  con  e1^2 = e2^2 = 0."""
    __slots__ = ("a", "b", "c", "d")

    def __init__(self, a=0, b=0, c=0, d=0):
        self.a = Fraction(a); self.b = Fraction(b)
        self.c = Fraction(c); self.d = Fraction(d)

    def __add__(self, o):
        o = o if isinstance(o, HD) else HD(o)
        return HD(self.a+o.a, self.b+o.b, self.c+o.c, self.d+o.d)
    __radd__ = __add__

    def __neg__(self):
        return HD(-self.a, -self.b, -self.c, -self.d)

    def __sub__(self, o):
        o = o if isinstance(o, HD) else HD(o)
        return HD(self.a-o.a, self.b-o.b, self.c-o.c, self.d-o.d)

    def __rsub__(self, o):
        return HD(o) - self

    def __mul__(self, o):
        o = o if isinstance(o, HD) else HD(o)
        a, b, c, d = self.a, self.b, self.c, self.d
        e, f, g, h = o.a, o.b, o.c, o.d
        return HD(a*e, a*f+b*e, a*g+c*e, a*h+b*g+c*f+d*e)
    __rmul__ = __mul__

    def inv(self):
        if self.a == 0:
            raise ZeroDivisionError("pivote hiperdual nulo")
        u, v, w = self.b/self.a, self.c/self.a, self.d/self.a
        return HD(1/self.a, -u/self.a, -v/self.a, (2*u*v - w)/self.a)

    def __truediv__(self, o):
        o = o if isinstance(o, HD) else HD(o)
        return self * o.inv()

    def is_zero(self):
        return self.a == 0 and self.b == 0 and self.c == 0 and self.d == 0


def _sum(xs):
    s = HD(0)
    for x in xs:
        s = s + x
    return s


def _matmul(A, B):
    k, m = len(B), len(B[0])
    return [[_sum([A[i][t]*B[t][j] for t in range(k)]) for j in range(m)]
            for i in range(len(A))]


def _inv_matrix(M):
    n = len(M)
    A = [[M[i][j] for j in range(n)] + [HD(1 if i == j else 0) for j in range(n)]
         for i in range(n)]
    for col in range(n):
        piv = next((r for r in range(col, n) if A[r][col].a != 0), None)
        if piv is None:
            raise ZeroDivisionError("L_II singular")
        A[col], A[piv] = A[piv], A[col]
        p = A[col][col]
        A[col] = [x / p for x in A[col]]
        for r in range(n):
            if r != col and not A[r][col].is_zero():
                f = A[r][col]
                A[r] = [A[r][j] - f*A[col][j] for j in range(2*n)]
    return [row[n:] for row in A]


def _submatrix(M, rows, cols):
    return [[M[i][j] for j in cols] for i in rows]


def _kron_hd(L, T):
    n = len(L)
    I = [i for i in range(n) if i not in T]
    if not I:
        return _submatrix(L, T, T)
    LTT = _submatrix(L, T, T)
    LTI = _submatrix(L, T, I)
    LIT = _submatrix(L, I, T)
    LII = _submatrix(L, I, I)
    mid = _matmul(LTI, _inv_matrix(LII))
    red = _matmul(mid, LIT)
    return [[LTT[i][j] - red[i][j] for j in range(len(T))]
            for i in range(len(T))]


def _build_L(n, edges, weights, a=None, b=None):
    """Laplaciano hiperdual: arista `a` lleva e1 y arista `b` lleva e2."""
    L = [[HD(0) for _ in range(n)] for _ in range(n)]
    for k, (u, v) in enumerate(edges):
        w = HD(weights[k])
        if k == a:
            w = w + HD(0, 1)
        if k == b:
            w = w + HD(0, 0, 1)
        L[u][u] = L[u][u] + w
        L[v][v] = L[v][v] + w
        L[u][v] = L[u][v] - w
        L[v][u] = L[v][u] - w
    return L


def hessian(n, edges, weights, T, a, b):
    """H_ab[i][j] = d^2 (L_red)_{T_i,T_j} / d w_a d w_b, exacto."""
    red = _kron_hd(_build_L(n, edges, weights, a, b), T)
    return [[red[i][j].d for j in range(len(T))] for i in range(len(T))]


def jacobian_column_nonzero(n, edges, weights, T, e):
    red = _kron_hd(_build_L(n, edges, weights, e, None), T)
    return any(red[i][j].b != 0 for i in range(len(T)) for j in range(len(T)))


# ------------------------------------------------------------- álgebra exacta
def det(M):
    n = len(M)
    A = [[Fraction(x) for x in row] for row in M]
    out = Fraction(1)
    for col in range(n):
        piv = next((r for r in range(col, n) if A[r][col] != 0), None)
        if piv is None:
            return Fraction(0)
        if piv != col:
            A[col], A[piv] = A[piv], A[col]
            out = -out
        out *= A[col][col]
        p = A[col][col]
        for r in range(col+1, n):
            f = A[r][col]/p
            if f:
                for j in range(col, n):
                    A[r][j] -= f*A[col][j]
    return out


def laplacian(n, edges, weights):
    L = [[Fraction(0) for _ in range(n)] for _ in range(n)]
    for w, (u, v) in zip(weights, edges):
        L[u][u] += w; L[v][v] += w
        L[u][v] -= w; L[v][u] -= w
    return L


def smith_invariants(M):
    """Factores invariantes d1 | d2 | ... de una matriz entera, sin float.

    Algoritmo de pivoteo con divisiones enteras: sólo `int`, ningún modulo
    inverso y ninguna factorizacion. Para las matrices de este corpus
    (tamano <= 5) es suficiente y exacto.
    """
    from math import gcd

    A = [[int(x) for x in row] for row in M]
    filas = len(A)
    cols = len(A[0]) if A else 0
    t = 0
    while t < min(filas, cols):
        piv = None
        for i in range(t, filas):
            for j in range(t, cols):
                if A[i][j] and (piv is None or abs(A[i][j]) < abs(A[piv[0]][piv[1]])):
                    piv = (i, j)
        if piv is None:
            break
        pi, pj = piv
        A[t], A[pi] = A[pi], A[t]
        for r in range(filas):
            A[r][t], A[r][pj] = A[r][pj], A[r][t]
        while True:
            limpio = True
            for i in range(t + 1, filas):
                if A[i][t]:
                    q = A[i][t] // A[t][t]
                    A[i] = [A[i][j] - q * A[t][j] for j in range(cols)]
                    if A[i][t]:
                        A[t], A[i] = A[i], A[t]
                        limpio = False
            for j in range(t + 1, cols):
                if A[t][j]:
                    q = A[t][j] // A[t][t]
                    for i in range(filas):
                        A[i][j] -= q * A[i][t]
                    if A[t][j]:
                        for i in range(filas):
                            A[i][t], A[i][j] = A[i][j], A[i][t]
                        limpio = False
            if limpio:
                break
        t += 1
    diag = [abs(A[i][i]) for i in range(min(filas, cols))]
    cambio = True
    while cambio:
        cambio = False
        for i in range(len(diag) - 1):
            if diag[i] and diag[i + 1] and diag[i + 1] % diag[i]:
                a, b = diag[i], diag[i + 1]
                g = gcd(a, b)
                diag[i], diag[i + 1] = g, a // g * b
                cambio = True
    return tuple(d for d in diag if d)


def cokernel_exponent(M):
    """e(L_II) = mayor factor invariante = exponente de Z^s / L_II Z^s.

    Es el menor entero `e` con `e * L_II^{-1}` entera, y divide a `det L_II`.
    Geometricamente: el exponente del grupo critico (sandpile) del grafo con
    la frontera `T` contraida en un solo sumidero.
    """
    inv = smith_invariants(M)
    return inv[-1] if inv else 0


def connected(n, edges, skip=None):
    adj = [[] for _ in range(n)]
    for k, (u, v) in enumerate(edges):
        if k == skip:
            continue
        adj[u].append(v); adj[v].append(u)
    seen = {0}; stack = [0]
    while stack:
        x = stack.pop()
        for y in adj[x]:
            if y not in seen:
                seen.add(y); stack.append(y)
    return len(seen) == n


def is_bridge(n, edges, k):
    return not connected(n, edges, skip=k)


def _components(nodes, adj):
    seen = set(); out = []
    for s in nodes:
        if s in seen:
            continue
        comp = []; stack = [s]; seen.add(s)
        while stack:
            x = stack.pop(); comp.append(x)
            for y in adj.get(x, ()):
                if y not in seen:
                    seen.add(y); stack.append(y)
        out.append(comp)
    return out


def interior_components(n, edges, T):
    Tset = set(T)
    I = [i for i in range(n) if i not in Tset]
    adj = {i: set() for i in I}
    touch = {i: set() for i in I}
    for u, v in edges:
        if u in adj and v in adj:
            adj[u].add(v); adj[v].add(u)
        elif u in adj and v in Tset:
            touch[u].add(v)
        elif v in adj and u in Tset:
            touch[v].add(u)
    comps = _components(I, adj)
    ids = {}
    for k, comp in enumerate(comps):
        for i in comp:
            ids[i] = k
    attachments = [len(set().union(*(touch[i] for i in comp))) for comp in comps]
    return ids, attachments


def all_edges(n):
    return list(combinations(range(n), 2))


def connected_graphs(n):
    E = all_edges(n)
    out = []
    for mask in range(1 << len(E)):
        es = [E[k] for k in range(len(E)) if mask >> k & 1]
        if len(es) >= n-1 and connected(n, es):
            out.append(es)
    return out


def min_integrality_exponent(D, entries):
    """Menor k con D^k * h entero para toda h; None si un primo de h no está en D."""
    D = abs(D)
    if D == 0:
        return None
    kmax = 0
    for h in entries:
        q = Fraction(h).denominator
        d = D
        while q > 1:
            p = next(p for p in range(2, q+1) if q % p == 0)
            eq = 0
            while q % p == 0:
                q //= p; eq += 1
            ed = 0
            while d % p == 0:
                d //= p; ed += 1
            if ed == 0:
                return None
            kmax = max(kmax, (eq + ed - 1)//ed)
    return kmax


# ------------------------------------------------------------------- casos
WITNESSES = {
    "estrella3": (4, [(0, 1), (0, 2), (0, 3)], (1, 2, 3), (1, 1, 1)),
    "delta3": (3, [(0, 1), (0, 2), (1, 2)], (0, 1, 2), (1, 1, 1)),
    "camino_oculto": (3, [(0, 1), (1, 2)], (0, 2), (1, 1)),
    "mezcla_b": (4, [(0, 1), (1, 2), (0, 3), (2, 3)], (0, 1, 2), (1, 1, 1, 1)),
    "apendice": (4, [(0, 1), (1, 2), (2, 3)], (0, 1, 2), (1, 1, 1)),
}


def measure(n, edges, weights, T):
    T = tuple(T)
    I = [i for i in range(n) if i not in T]
    L = laplacian(n, edges, weights)
    LII = _submatrix(L, I, I) if I else [[Fraction(1)]]
    D = det(LII) if I else Fraction(1)
    inv = smith_invariants(LII) if I else ()
    e = inv[-1] if inv else 0
    m = len(edges)
    blocks = {}
    entries = []
    for a in range(m):
        for b in range(a, m):
            blk = hessian(n, edges, weights, T, a, b)
            blocks[(a, b)] = blk
            entries.extend(x for row in blk for x in row)
    ids, attachments = interior_components(n, edges, T)
    active = [jacobian_column_nonzero(n, edges, weights, T, a) for a in range(m)]
    touches_interior = [(edges[a][0] in ids) or (edges[a][1] in ids)
                        for a in range(m)]
    comp_of = []
    for u, v in edges:
        comp_of.append(ids[u] if u in ids else (ids[v] if v in ids else None))
    H = [[any(x != 0 for row in blocks[(min(a, b), max(a, b))] for x in row)
          for b in range(m)] for a in range(m)]
    visibles = [a for a in range(m)
                if active[a] and touches_interior[a]
                and comp_of[a] is not None]
    return {
        "T": T, "D": D, "e": e, "smith": inv, "blocks": blocks,
        "flat": not any(entries),
        "k": min_integrality_exponent(D, entries),
        "k_cok": min_integrality_exponent(e, entries),
        "attachments": attachments, "active": active,
        "touches_interior": touches_interior, "comp_of": comp_of,
        "support": H, "bridges": [is_bridge(n, edges, a) for a in range(m)],
        "invisibles": [a for a in range(m) if a not in visibles],
    }


def check():
    fallos = []
    casos = 0
    pares = 0
    max_k = 0
    max_ke = 0
    e_menor_D = 0
    subestima = 0
    dof_total = 0
    for n in (2, 3, 4):
        for edges in connected_graphs(n):
            m = len(edges)
            for r in range(2, n):
                for T in combinations(range(n), r):
                    cas = measure(n, edges, [Fraction(1)]*m, T)
                    if cas["D"] == 0:
                        continue
                    casos += 1
                    # H1
                    if cas["k"] is None:
                        fallos.append(("H1", n, edges, T))
                    else:
                        max_k = max(max_k, cas["k"])
                        if cas["k"] > 3:
                            fallos.append(("H1>3", n, edges, T, cas["k"]))
                    # H4
                    if cas["k_cok"] is None or cas["k_cok"] > 3:
                        fallos.append(("H4", n, edges, T, cas["k_cok"]))
                    else:
                        max_ke = max(max_ke, cas["k_cok"])
                    if cas["e"] and cas["D"] % cas["e"]:
                        fallos.append(("H4-e|det", n, edges, T, cas["e"], cas["D"]))
                    if cas["k"] is not None and cas["k_cok"] is not None:
                        if cas["k"] > cas["k_cok"]:
                            fallos.append(("H4-kdet>ke", n, edges, T,
                                           cas["k"], cas["k_cok"]))
                        if cas["e"] < cas["D"]:
                            e_menor_D += 1
                            if cas["k"] < cas["k_cok"]:
                                subestima += 1
                    # H2
                    pred_flat = all(x <= 1 for x in cas["attachments"])
                    if cas["flat"] != pred_flat:
                        fallos.append(("H2", n, edges, T, cas["attachments"]))
                    # H5: ninguna arista invisible tiene columna
                    for a in cas["invisibles"]:
                        if any(cas["support"][a]):
                            fallos.append(("H5", n, edges, T, a))
                    dof_total += len(cas["invisibles"])
                    # H3
                    for a in range(m):
                        for b in range(a, m):
                            pares += 1
                            pred = (cas["active"][a] and cas["active"][b]
                                    and cas["touches_interior"][a]
                                    and cas["touches_interior"][b]
                                    and cas["comp_of"][a] == cas["comp_of"][b])
                            if cas["support"][a][b] != pred:
                                fallos.append(("H3", n, edges, T, a, b))

    # nitidez de H1: estrella unitaria, D = 3, H_ee = -2/27
    n, edges, T = 4, [(0, 1), (0, 2), (0, 3)], (1, 2, 3)
    cas = measure(n, edges, [Fraction(1)]*3, T)
    h = cas["blocks"][(1, 1)][0][0]
    sharp = (cas["D"] == 3 and h == Fraction(-2, 27)
             and cas["D"]**2*h == Fraction(-2, 3)
             and cas["D"]**3*h == -2)
    if not sharp:
        fallos.append(("H1-nitidez", h, cas["D"]))

    # nitidez de H4: grupo critico no ciclico, det = e * 2
    # I = {3,4}, L_II = 2 * Id  ->  det = 4, e = 2, y 4 H entero pero 2 H no.
    n, edges, T = 5, [(0, 4), (1, 3), (2, 3), (2, 4)], (0, 1, 2)
    cas = measure(n, edges, [Fraction(1)]*4, T)
    d4 = (cas["D"] == 4 and cas["e"] == 2 and cas["smith"] == (2, 2)
          and cas["k"] == 1 and cas["k_cok"] == 2 and not cas["flat"])
    if not d4:
        fallos.append(("H4-nitidez", cas["D"], cas["e"], cas["smith"],
                       cas["k"], cas["k_cok"], cas["flat"]))

    print(f"casos | n <= 4 unitarios | {casos} | {'ok' if not fallos else 'falla'}")
    print(f"H1 | (det L_II)^3 H entero | k maximos = {max_k} | "
          f"{'ok' if max_k == 3 else 'falla'}")
    print(f"H1 | nitidez | estrella D=3: D^2 H=-2/3, D^3 H=-2 | "
          f"{'ok' if sharp else 'falla'}")
    print(f"H4 | (e(L_II))^3 H entero, e = exp cokernel | k maximos = {max_ke} | "
          f"{'ok' if max_ke == 3 else 'falla'}")
    print(f"H4 | e | det en {casos} casos | {'ok' if not any(str(f[0]).startswith('H4-e') for f in fallos) else 'falla'}")
    print(f"H4 | nitidez | D=4 e=2: det H entero pero e H no | "
          f"{'ok' if d4 else 'falla'}")
    print(f"H4 | det subestima en {subestima} de {e_menor_D} casos con e < det | "
          f"{'ok' if subestima == e_menor_D else 'falla'}")
    print(f"H2 | H = 0 <=> componente interior toca <= 1 terminal | "
          f"{casos} casos | {'ok' if not any(f[0]=='H2' for f in fallos) else 'falla'}")
    print(f"H3 | soporte = aristas activas del mismo componente | "
          f"{pares} pares | {'ok' if not any(f[0]=='H3' for f in fallos) else 'falla'}")
    print(f"H5 | aristas invisibles con columna nula | "
          f"{dof_total} aristas | {'ok' if not any(f[0]=='H5' for f in fallos) else 'falla'}")
    if fallos:
        for f in fallos[:10]:
            print("  fallo |", f)
        print("-> RC 1")
        return 1
    print("-> RC 0")
    return 0


def barrido_n5(muestra):
    rnd = random.Random(20261209)
    grafos = connected_graphs(5)
    rnd.shuffle(grafos)
    casos = 0; pares = 0; fallos = 0; max_k = 0
    for edges in grafos[:muestra]:
        m = len(edges)
        for _ in range(2):
            w = [Fraction(rnd.randint(1, 7)) for _ in range(m)]
            T = tuple(sorted(rnd.sample(range(5), rnd.choice((2, 3)))))
            cas = measure(5, edges, w, T)
            if cas["D"] == 0:
                continue
            casos += 1
            if cas["k"] is None or cas["k"] > 3:
                fallos += 1
            else:
                max_k = max(max_k, cas["k"])
            if cas["flat"] != all(x <= 1 for x in cas["attachments"]):
                fallos += 1
            for a in range(m):
                for b in range(a, m):
                    pares += 1
                    pred = (cas["active"][a] and cas["active"][b]
                            and cas["touches_interior"][a]
                            and cas["touches_interior"][b]
                            and cas["comp_of"][a] == cas["comp_of"][b])
                    if cas["support"][a][b] != pred:
                        fallos += 1
    print(f"n5 | {casos} casos, {pares} pares | k maximo = {max_k} | "
          f"fallos = {fallos} | {'ok' if fallos == 0 else 'falla'}")
    print("-> RC 0" if fallos == 0 else "-> RC 1")
    return 0 if fallos == 0 else 1


def inverse_frac(M):
    k = len(M)
    A = [[Fraction(M[i][j]) for j in range(k)]
         + [Fraction(1 if i == j else 0) for j in range(k)] for i in range(k)]
    for c in range(k):
        piv = next(r for r in range(c, k) if A[r][c] != 0)
        A[c], A[piv] = A[piv], A[c]
        p = A[c][c]
        A[c] = [x / p for x in A[c]]
        for r in range(k):
            if r != c and A[r][c]:
                f = A[r][c]
                A[r] = [A[r][j] - f*A[c][j] for j in range(2*k)]
    return [row[k:] for row in A]


def cubo_smith():
    """El cubo: det 114 = 6·19, e 114, Poisson con denominador 19.

    Muestra las dos reducciones que `det` no ve: la de Smith (aqui no ayuda,
    e = det) y la cancelacion por `L_IT` (114/6 = 19) en Poisson. El hessiano
    conserva el 19^3 pero cancela parte del 6: su lcm es 2·3^3·19^3, no 114^3
    ni 19^3. Por eso la constante fina sigue abierta.
    Ademas, con T=(0,1,7) el mismo cubo da 144: el «19» no es del solido, es
    del par (grafo, eleccion de terminales).
    """
    Q3 = [(i, j) for i in range(8) for j in range(i+1, 8)
          if bin(i ^ j).count("1") == 1]
    n, T = 8, (0, 1, 2)
    I = [i for i in range(n) if i not in T]
    ws = [Fraction(1)]*len(Q3)
    L = laplacian(n, Q3, ws)
    LII = _submatrix(L, I, I)
    LIT = _submatrix(L, I, T)
    D = det(LII)
    inv = smith_invariants(LII)
    e = cokernel_exponent(LII)
    LIIinv = inverse_frac(LII)
    P = [[-sum(LIIinv[i][k]*LIT[k][t] for k in range(len(I)))
          for t in range(len(T))] for i in range(len(I))]
    cas = measure(n, Q3, ws, T)
    entradas = [x for (a, b), blk in cas["blocks"].items()
                for row in blk for x in row]
    lcm = 1
    for x in entradas:
        q = Fraction(x).denominator
        lcm = lcm * q // __import__("math").gcd(lcm, q)
    print("cubo Q3 | aristas=%d | det L_II=%s | Smith=%s | e=%s"
          % (len(Q3), D, list(inv), e))
    print("  fila de Poisson del interior 3:", [str(x) for x in P[0]])
    print("  lcm de denominadores de H = %s | det^3 = %s | cociente = %s"
          % (lcm, D**3, Fraction(D**3, lcm)))
    print("  k respecto det = %s | k respecto e = %s" % (cas["k"], cas["k_cok"]))
    print("  mismo cubo con T=(0,1,7): det L_II =",
          det(_submatrix(laplacian(n, Q3, ws),
                         [i for i in range(n) if i not in (0, 1, 7)],
                         [i for i in range(n) if i not in (0, 1, 7)])))
    return 0


def censo_smith(muestra):
    """n = 5 muestreado: distribucion de exponentes con det y con e."""
    rnd = random.Random(20261209)
    grafos = connected_graphs(5)
    rnd.shuffle(grafos)
    kd = {}
    ke = {}
    planos = 0
    casos = 0
    subestima = 0
    coincide = 0
    sobreestima = 0
    no_ciclicos = 0
    for edges in grafos[:muestra]:
        m = len(edges)
        for _ in range(2):
            w = [Fraction(rnd.randint(1, 7)) for _ in range(m)]
            T = tuple(sorted(rnd.sample(range(5), rnd.choice((2, 3)))))
            cas = measure(5, edges, w, T)
            if cas["D"] == 0:
                continue
            casos += 1
            kd[cas["k"]] = kd.get(cas["k"], 0) + 1
            ke[cas["k_cok"]] = ke.get(cas["k_cok"], 0) + 1
            if cas["flat"]:
                planos += 1
            if cas["e"] < cas["D"]:
                no_ciclicos += 1
            if cas["k"] < cas["k_cok"]:
                subestima += 1
            elif cas["k"] == cas["k_cok"]:
                coincide += 1
            else:
                sobreestima += 1
    print("n5 | %d casos | planos = %d" % (casos, planos))
    print("  k respecto det:", dict(sorted(kd.items())))
    print("  k respecto e  :", dict(sorted(ke.items())))
    print("  grupo critico no ciclico (e < det): %d" % no_ciclicos)
    print("  det subestima (kdet < ke): %d | coincide: %d | sobreestima: %d"
          % (subestima, coincide, sobreestima))
    ok = (ke.get(1, 0) == 0 and sobreestima == 0)
    print("  sin exponente 1 con e, y det nunca sobreestima |",
          "ok" if ok else "falla")
    print("-> RC 0" if ok else "-> RC 1")
    return 0 if ok else 1


def testigos():
    for name, (n, edges, T, w) in WITNESSES.items():
        cas = measure(n, edges, [Fraction(x) for x in w], T)
        print(f"\n{name} | T={cas['T']} | det L_II={cas['D']} | "
              f"k={cas['k']} | plano={cas['flat']}")
        print("  puentes   :", [int(x) for x in cas["bridges"]])
        print("  activas   :", [int(x) for x in cas["active"]])
        print("  toca_int  :", [int(x) for x in cas["touches_interior"]])
        print("  componentes:", cas["comp_of"], "| terminales por componente:",
              cas["attachments"])
        print("  soporte H :")
        for row in cas["support"]:
            print("   ", "".join("1" if x else "." for x in row))
        print("  H_ab(0,0):")
        m = len(edges)
        for a in range(m):
            print("   ", [str(cas["blocks"][(min(a, b), max(a, b))][0][0])
                          for b in range(m)])


# ------------------------------------------------- identidad maestra (H6)
def _incidencia(n, edges):
    """B[v][a] = +1 en el primer extremo, -1 en el segundo; L = B W B^T."""
    B = [[Fraction(0)] * len(edges) for _ in range(n)]
    for k, (u, v) in enumerate(edges):
        B[u][k] = Fraction(1)
        B[v][k] = Fraction(-1)
    return B


def _matmul_f(A, B):
    return [[sum((A[i][k] * B[k][j] for k in range(len(B))), Fraction(0))
             for j in range(len(B[0]))] for i in range(len(A))]


def _rank(A):
    """Rango exacto de una matriz racional, sin float."""
    A = [[Fraction(x) for x in row] for row in A]
    filas = len(A)
    r = 0
    for c in range(len(A[0]) if A else 0):
        piv = next((i for i in range(r, filas) if A[i][c] != 0), None)
        if piv is None:
            continue
        A[r], A[piv] = A[piv], A[r]
        p = A[r][c]
        A[r] = [x / p for x in A[r]]
        for i in range(filas):
            if i != r and A[i][c]:
                f = A[i][c]
                A[i] = [A[i][j] - f * A[r][j] for j in range(len(A[0]))]
        r += 1
    return r


def _lcm(a, b):
    from math import gcd
    return a * b // gcd(a, b) if a and b else 0


def _lcm_den(xs):
    out = 1
    for x in xs:
        out = _lcm(out, Fraction(x).denominator)
    return out


def maestro_caso(n, edges, weights, T):
    """Recalcula la identidad maestra y sus corolarios en un caso."""
    T = tuple(T)
    I = [i for i in range(n) if i not in T]
    if not I:
        return None
    L = laplacian(n, edges, weights)
    LTT = _submatrix(L, T, T)
    LTI = _submatrix(L, T, I)
    LIT = _submatrix(L, I, T)
    LII = _submatrix(L, I, I)
    D = det(LII)
    if D == 0:
        return None
    G = inverse_frac(LII)
    Q = _matmul_f(LTI, G)                                   # = -P^T
    P = [[-x for x in row] for row in _matmul_f(G, LIT)]    # Poisson |I| x |T|
    B = _incidencia(n, edges)
    m = len(edges)
    BI = [[B[i][a] for i in I] for a in range(m)]           # b_{a,I}
    V = []
    for a in range(m):
        eaT = [B[t][a] for t in T]
        eaI = BI[a]
        V.append([eaT[s] - sum(Q[s][k] * eaI[k] for k in range(len(I)))
                  for s in range(len(T))])
    g = {}
    for a in range(m):
        for b in range(a, m):
            g[(a, b)] = sum(BI[a][k] * G[k][l] * BI[b][l]
                            for k in range(len(I)) for l in range(len(I)))

    cas = measure(n, edges, weights, T)
    resid = 0
    rankmax = 0
    rank_aa = 0
    entradas = []
    for (a, b), real in cas["blocks"].items():
        pred = [[-g[(a, b)] * (V[a][s] * V[b][t] + V[b][s] * V[a][t])
                 for t in range(len(T))] for s in range(len(T))]
        for s in range(len(T)):
            for t in range(len(T)):
                if real[s][t] != pred[s][t]:
                    resid += 1
        r = _rank(real)
        rankmax = max(rankmax, r)
        if a == b:
            rank_aa = max(rank_aa, r)
        entradas.extend(x for row in real for x in row)

    # Euler: sum_a w_a v_a v_a^T = L_red (homogeneidad de grado 1 del reducido)
    euler = 0
    for s in range(len(T)):
        for t in range(len(T)):
            lhs = sum(weights[a] * V[a][s] * V[a][t] for a in range(m))
            if lhs != _kron_red_entrada(n, edges, weights, T, s, t):
                euler += 1

    # fila nula de H <=> arista de borde o v_a = 0
    Tset = set(T)
    invis = 0
    invis_viol = 0
    for a in range(m):
        u, v = edges[a]
        tt = (u in Tset) and (v in Tset)
        nula = all(not any(cas["blocks"][(min(a, b), max(a, b))][s][t]
                           for s in range(len(T)) for t in range(len(T)))
                   for b in range(m))
        if nula != (tt or not any(V[a])):
            invis_viol += 1
        invis += 1 if nula else 0

    # cotas de denominador
    dP = _lcm_den([x for row in P for x in row])
    e = cas["e"]
    lH = _lcm_den(entradas)
    cota = e * dP * dP
    cota_viol = 0 if lH == 0 or cota % lH == 0 else 1
    dP_viol = 0 if dP == 0 or e % dP == 0 else 1
    return {"resid": resid, "rankmax": rankmax, "rank_aa": rank_aa,
            "euler": euler, "invis_viol": invis_viol, "invis": invis,
            "cota_viol": cota_viol, "dP_viol": dP_viol, "dP": dP, "e": e,
            "lH": lH, "cota": cota, "flat": cas["flat"], "D": D}


def _kron_red_entrada(n, edges, weights, T, s, t):
    T = tuple(T)
    I = [i for i in range(n) if i not in T]
    L = laplacian(n, edges, weights)
    LTT = _submatrix(L, T, T)
    LTI = _submatrix(L, T, I)
    LIT = _submatrix(L, I, T)
    LII = _submatrix(L, I, I)
    G = inverse_frac(LII)
    mid = _matmul_f(_matmul_f(LTI, G), LIT)
    return LTT[s][t] - mid[s][t]


def _casos_maestro():
    for n in (2, 3, 4):
        for edges in connected_graphs(n):
            mE = len(edges)
            for r in range(2, n):
                for T in combinations(range(n), r):
                    yield n, edges, [Fraction(1)] * mE, T, "n<=4"
    rnd = random.Random(20261209)
    grafos = connected_graphs(5)
    rnd.shuffle(grafos)
    for edges in grafos[:12]:
        mE = len(edges)
        for _ in range(2):
            w = [Fraction(rnd.randint(1, 9)) for _ in range(mE)]
            T = tuple(sorted(rnd.sample(range(5), rnd.choice((2, 3)))))
            yield 5, edges, w, T, "n=5"


def _censo(grupos):
    """Corre los casos pedidos y acumula contadores por grupo."""
    accs = {g: {"resid": 0, "euler": 0, "rank_viol": 0, "rank1_viol": 0,
                "invis_viol": 0, "invis": 0, "cota_viol": 0, "dP_viol": 0,
                "casos": 0, "planos": 0} for g in grupos}
    rats = {g: {} for g in grupos}
    for n, edges, w, T, grupo in _casos_maestro():
        if grupo not in accs:
            continue
        r = maestro_caso(n, edges, w, T)
        if r is None:
            continue
        a = accs[grupo]
        a["casos"] += 1
        for k in ("resid", "euler", "invis_viol", "invis", "cota_viol",
                  "dP_viol"):
            a[k] += r[k]
        if r["rankmax"] > 2:
            a["rank_viol"] += 1
        if r["rank_aa"] > 1:
            a["rank1_viol"] += 1
        if r["flat"]:
            a["planos"] += 1
        elif r["lH"]:
            q = Fraction(r["cota"], r["lH"])
            rats[grupo][q] = rats[grupo].get(q, 0) + 1
    return accs, rats


def _total(accs, clave):
    return sum(a[clave] for a in accs.values())


def maestra():
    """H6: identidad maestra, rango <= 2, soporte exacto y cota de denominador."""
    accs, rats = _censo(("n<=4", "n=5"))

    def ok(x):
        return "ok" if x == 0 else "falla"

    n4 = accs["n<=4"]["casos"]
    n5 = accs["n=5"]["casos"]
    resid = _total(accs, "resid")
    euler = _total(accs, "euler")
    rv = _total(accs, "rank_viol")
    r1 = _total(accs, "rank1_viol")
    inv = _total(accs, "invis")
    invv = _total(accs, "invis_viol")
    cv = _total(accs, "cota_viol")
    dpv = _total(accs, "dP_viol")
    print(f"casos | n <= 4 unitarios {n4} | n = 5 aleatorios {n5}")
    print(f"H6 | H_ab = -g_ab (v_a v_b^T + v_b v_a^T) | "
          f"residuo exacto = {resid} | {ok(resid)}")
    print(f"H6 | Euler sum_a w_a v_a v_a^T = L_red | discrepancias = "
          f"{euler} | {ok(euler)}")
    print(f"H6 | rango(H_ab) <= 2 y rango(H_aa) <= 1 | violaciones = "
          f"{rv} / {r1} | {ok(rv + r1)}")
    print(f"H6 | fila nula <=> arista de borde o v_a = 0 | "
          f"{inv} aristas, {invv} violaciones | {ok(invv)}")
    print(f"H6 | lcm den H | e d_P^2 y d_P | e | violaciones = "
          f"{cv} / {dpv} | {ok(cv + dpv)}")
    print("H6 | cociente (e d_P^2) / lcm den H (la igualdad no es ley):")
    print("     n <= 4:", dict(sorted(rats["n<=4"].items())))
    print("     n = 5 :", dict(sorted(rats["n=5"].items())),
          "| maximo =", max(rats["n=5"].items(), default=(0, 0))[0])
    fallos = resid + euler + rv + r1 + invv + cv + dpv
    print("-> RC 0" if fallos == 0 else "-> RC 1")
    return 0 if fallos == 0 else 1


def h6():
    """Censo exacto del denominador de H en n <= 4 y certificado del cubo."""
    accs, rats = _censo(("n<=4", "n=5"))
    rat4 = rats["n<=4"]
    esperado = {Fraction(1): 104, Fraction(2): 174}
    ok_censo = rat4 == esperado
    print(f"H6 | n <= 4 unitarios | casos {accs['n<=4']['casos']} | "
          f"planos {accs['n<=4']['planos']} | cocientes {dict(sorted(rat4.items()))} | "
          f"{'ok' if ok_censo else 'falla'}")

    Q3 = [(i, j) for i in range(8) for j in range(i+1, 8)
          if bin(i ^ j).count("1") == 1]
    r = maestro_caso(8, Q3, [Fraction(1)]*len(Q3), (0, 1, 2))
    ok_cubo = (r is not None and r["resid"] == 0 and r["e"] == 114
               and r["dP"] == 57 and r["lH"] == 370386
               and r["cota"] == r["lH"])
    print(f"H6 | cubo Q3, T=(0,1,2) | e={r['e']} d_P={r['dP']} "
          f"lcm den H={r['lH']} e d_P^2={r['cota']} | "
          f"{'ok' if ok_cubo else 'falla'}")

    L8 = laplacian(8, Q3, [Fraction(1)]*len(Q3))
    I7 = [i for i in range(8) if i not in (0, 1, 7)]
    otra = det(_submatrix(L8, I7, I7))
    ok_par = otra == 144
    print(f"H6 | mismo cubo con T=(0,1,7) | det L_II = {otra} "
          f"(el 19 no es del solido) | {'ok' if ok_par else 'falla'}")

    print(f"H6 | n = 5 aleatorios | casos {accs['n=5']['casos']} | "
          f"cocientes {dict(sorted(rats['n=5'].items()))}")
    fallos = (0 if ok_censo else 1) + (0 if ok_cubo else 1) + (0 if ok_par else 1)
    print("-> RC 0" if fallos == 0 else "-> RC 1")
    return 0 if fallos == 0 else 1


def main(argv):
    if "--maestra" in argv:
        return maestra()
    if "--h6" in argv:
        return h6()
    if "--smith" in argv:
        cubo_smith()
        return censo_smith(60)
    if "--testigos" in argv:
        testigos()
        return 0
    if "--n5" in argv:
        i = argv.index("--n5")
        return barrido_n5(int(argv[i+1]) if i+1 < len(argv) else 40)
    return check()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
