#!/usr/bin/env python3
"""examples/nota-hessiano/integralidad_hessiana.py — nota del hessiano.

Tres lecturas exactas sobre el hessiano hiperdual del anillo 46, sin tocar el
recibo publicado y sin importar `protocol`. Complementan `examples/ensayo_anillo50.py`
(otra pestaña), que mide la integralidad sin probarla:

    H1   (det L_II)^3 * H_ab  es entero, y el exponente 3 es el menor posible.
    H2   H == 0  <=>  todo componente de G[I] toca a lo sumo un terminal.
    H3   soporte(H) CONTENIDO en los pares de aristas activas del mismo
         componente interior; la igualdad es generica y FALLA en n = 5 (480
         pares con g_ab = 0 y H_ab = 0 pese al predicado), asi que el soporte
         exacto se calcula, no se predice. Ver --h3n5.
    H4   (e(L_II))^3 * H_ab es entero, con e = mayor factor invariante de Smith
         de L_II = exponente del grupo critico del grafo con T contraida.
         Como e | det L_II, H1 es corolario; y con e el exponente 1 no aparece.
    H5   H es diagonal por bloques de componentes activas. La dimension exacta
         del cono isotropo es |E| - ran M, con M_(t,i),a = v_a[t] b_{a,I}[i];
         las dos cotas de V1 (filas nulas y nucleo de delta -> sum delta_a v_a)
         son sombras de esa formula.

    H6   identidad maestra: H_ab = -g_ab (v_a v_b^T + v_b v_a^T), con
         v_a = b_{a,T} - L_TI L_II^{-1} b_{a,I} y g_ab = b_{a,I}^T G b_{b,I}.
         De ella salen el rango <= 2 de cada bloque, la direccion probada del
         soporte, la prueba general de H2 y la cota den(H) | e * d_P^2
         (d_P = lcm den P). La igualdad NO es general: el cubo la alcanza,
         n = 5 no. El cociente q = e d_P^2 / lcm(den H) es el content de la
         matriz entera N = e d_P^2 H, y sus primos impares viven en e g_ab.
    H6b  la cota de denominador que sale de H6: d_P | e y
         lcm(den H) | e * d_P^2 | e^3 | det^3. El cociente q = e d_P^2 / lcm
         vale 1 o 2 en n <= 4 y llega hasta 28 en la muestra de n = 5: la
         constante fina del denominador sigue abierta.
    H6d  el lema modular impar es TEOREMA (V3): si p impar divide a q,
         entonces p | c_ab = e g_ab para todo par fuera de Z = {a : u_a = 0
         mod p}. La prueba es la simetrizacion sobre F_p. El analogo p = 2
         falla y tiene criterio exacto: 2 | q <=> 2 | e d_P^2 y todo par con
         c_ab impar tiene u_a y u_b proporcionales modulo 2.
    H5b  la proyeccion H^(eta) factoriza (V3): H^(eta) = -2 D_eta G D_eta y
         ran H^(eta) = ran B_(I,P) = |V(P)| - c0(P) <= |C|, con igualdad
         salvo que P sea solo interior-interior (ahi <= |C| - 1). La forma
         bilineal en delta tiene rango ran M <= (|T|-1)|I|: nunca es pleno en
         el sentido |E_C|, y el testigo 3-conexo da 3 contra 6.

La H3 refuta la dicotomía ingenua «puente => H = 0, ciclo => H != 0»: el camino
oculto tiene dos puentes con curvatura y el Delta tiene tres aristas de ciclo
sin curvatura.

La V2 corrige la V1 en tres puntos: (1) el lema `g_ab != 0` es falso en general
(480 pares de `n = 5` lo refutan, todos con `|T| = 2`); lo que se prueba es la
direccion `H != 0 => predicado`, y el soporte exacto se calcula; (2) la
dimension invisible es exacta, `|E| - ran M`, no una cota; (3) el cociente `q`
es el content de la matriz entera `e d_P^2 H`.

La H4 corrige la metrica del ensayo: normalizar por det L_II puede *rebajar* el
exponente (cuando el grupo critico es no ciclico, det = e*m con m > 1) y hacer
pasar por «afin» una red que si curva. El cubo muestra que ademas e^3 no es la
constante fina: sus denominadores son 19^3, no 114^3.

La V3 cierra las tres piezas que la V2 dejaba abiertas. (1) Los primos de `q`
tienen criterio exacto: sobre `F_p` la simetrizacion `u v^T + v u^T` se anula
solo si `u = 0`, `v = 0`, o (para `p = 2`) `u = v`; de ahi el teorema modular
impar y el criterio par. (2) La proyeccion `H^(eta)` factoriza y su rango es el
de una matriz de incidencia: `ran H^(eta) = |V(P)| - c_sin(P) <= |C|`, nunca el
rango pleno `|E_C|`; en la forma en `delta`, `ran M <= (|T|-1)|I|` y el testigo
3-conexo da 3 contra 6. (3) El umbral `n = 5` de los 480 ceros es estructural:
con `|I| <= 2` todo cero del predicado tiene una arista muerta (`v_a = 0`) o
vive en componentes interiores distintos, asi que el primer cero con ambas
aristas vivas exige `|I| >= 3`, i.e. `n >= |T| + 3 >= 5`.

Uso:

    python3 -B examples/nota-hessiano/integralidad_hessiana.py --check
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --n5 40
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --smith
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --maestra
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --h6
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --h3n5
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --h6d
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --rango

RC: 0 todas las identidades se sostienen · 1 alguna se refuta.

Sin float, sin red, sin marcas de tiempo: sólo `Fraction`, `int` y grafos finitos.
"""
from fractions import Fraction
from itertools import combinations
from math import gcd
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
    h3_pred = 0
    h3_dir = 0
    h3_conv = 0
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
                    # H3 (V2): la direccion H != 0 => predicado es teorema; la
                    # vuelta es generica y se censa aparte (--h3n5).
                    for a in range(m):
                        for b in range(a, m):
                            pares += 1
                            pred = (cas["active"][a] and cas["active"][b]
                                    and cas["touches_interior"][a]
                                    and cas["touches_interior"][b]
                                    and cas["comp_of"][a] == cas["comp_of"][b])
                            if pred:
                                h3_pred += 1
                            if cas["support"][a][b] and not pred:
                                h3_dir += 1
                                fallos.append(("H3-dir", n, edges, T, a, b))
                            elif pred and not cas["support"][a][b]:
                                h3_conv += 1
                                fallos.append(("H3-conversa", n, edges, T, a, b))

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
    print(f"H3 | soporte contenido en los pares activos del mismo componente | "
          f"{h3_dir} violaciones de {pares} pares | "
          f"{'ok' if h3_dir == 0 else 'falla'}")
    print(f"H3 | conversa en n <= 4 (generica, ver --h3n5) | "
          f"{h3_conv} bloques nulos de {h3_pred} pares del predicado | "
          f"{'ok' if h3_conv == 0 else 'falla'}")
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
                    if cas["support"][a][b] and not pred:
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


def motor_caso(n, edges, weights, T):
    """G, v_a, g_ab y componentes interiores: el motor de H6, sin el hessiano.

    Es la parte barata de `maestro_caso`: sirve para censar el soporte (ceros de
    `g_ab`) sin construir las `m^2` matrices hiperduales.
    """
    T = tuple(T)
    I = [i for i in range(n) if i not in T]
    if not I:
        return None
    L = laplacian(n, edges, weights)
    LII = _submatrix(L, I, I)
    if det(LII) == 0:
        return None
    G = inverse_frac(LII)
    Q = _matmul_f(_submatrix(L, T, I), G)                   # = -P^T
    B = _incidencia(n, edges)
    m = len(edges)
    BI = [[B[i][a] for i in I] for a in range(m)]           # b_{a,I}
    V = []
    for a in range(m):
        eaT = [B[t][a] for t in T]
        V.append([eaT[s] - sum(Q[s][k] * BI[a][k] for k in range(len(I)))
                  for s in range(len(T))])
    g = {}
    for a in range(m):
        for b in range(a, m):
            g[(a, b)] = sum(BI[a][k] * G[k][l] * BI[b][l]
                            for k in range(len(I)) for l in range(len(I)))
    ids, attach = interior_components(n, edges, T)
    comp = []
    for u, v in edges:
        comp.append(ids[u] if u in ids else (ids[v] if v in ids else None))
    touch = [(u in ids) or (v in ids) for u, v in edges]
    return {"I": I, "G": G, "V": V, "g": g, "comp": comp, "touch": touch,
            "attach": attach, "BI": BI}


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

    # H5 exacta: dim{delta : delta^T H delta = 0} = |E| - ran M, con
    # M_(t,i),a = v_a[t] b_{a,I}[i].  Se contrasta con el rango del mapa
    # delta -> (sum_b delta_b H_ab), calculado desde el hessiano real.
    M = [[V[a][s] * BI[a][k] for a in range(m)]
         for s in range(len(T)) for k in range(len(I))]
    ranM = _rank(M) if M else 0
    filas_nulas = sum(1 for a in range(m)
                      if not any(V[a]) or not any(BI[a]))
    Psi = [[cas["blocks"][(min(a, b), max(a, b))][s][t] for b in range(m)]
           for a in range(m) for s in range(len(T)) for t in range(len(T))]
    ranpsi = _rank(Psi)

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
            "lH": lH, "cota": cota, "flat": cas["flat"], "D": D,
            "m": m, "ranM": ranM, "ranpsi": ranpsi,
            "filas_nulas": filas_nulas, "invisibles": len(cas["invisibles"]),
            "nT": len(T), "nI": len(I)}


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
                "casos": 0, "planos": 0, "dim_viol": 0, "extra_filas": 0,
                "cota_filas_viol": 0, "extra_nucleo": 0,
                "cota_nucleo_viol": 0} for g in grupos}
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
        dim0 = r["m"] - r["ranM"]
        if r["m"] - r["ranpsi"] != dim0:
            a["dim_viol"] += 1
        # cota de filas nulas: cada arista invisible es una direccion del nucleo
        if dim0 < r["filas_nulas"]:
            a["cota_filas_viol"] += 1
        if dim0 > r["filas_nulas"]:
            a["extra_filas"] += 1
        # cota corregida: |E| - (|T|-1)|I| (v_a . 1 = 0 y M se apila en |I| bloques)
        cota2 = r["m"] - (r["nT"] - 1) * r["nI"]
        if dim0 < cota2:
            a["cota_nucleo_viol"] += 1
        if dim0 > cota2:
            a["extra_nucleo"] += 1
        if r["flat"]:
            a["planos"] += 1
        elif r["lH"]:
            q = Fraction(r["cota"], r["lH"])
            rats[grupo][q] = rats[grupo].get(q, 0) + 1
    return accs, rats


def _total(accs, clave):
    return sum(a[clave] for a in accs.values())


def maestra():
    """H6: identidad maestra, rango <= 2, fila nula, dim isotropa y cotas."""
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
    dv = _total(accs, "dim_viol")
    ef = _total(accs, "extra_filas")
    cfe = _total(accs, "cota_filas_viol")
    en = _total(accs, "extra_nucleo")
    cnu = _total(accs, "cota_nucleo_viol")
    print(f"casos | n <= 4 unitarios {n4} | n = 5 aleatorios {n5}")
    print(f"H6 | H_ab = -g_ab (v_a v_b^T + v_b v_a^T) | "
          f"residuo exacto = {resid} | {ok(resid)}")
    print(f"H6 | Euler sum_a w_a v_a v_a^T = L_red | discrepancias = "
          f"{euler} | {ok(euler)}")
    print(f"H6 | rango(H_ab) <= 2 y rango(H_aa) <= 1 | violaciones = "
          f"{rv} / {r1} | {ok(rv + r1)}")
    print(f"H6 | fila nula <=> arista de borde o v_a = 0 | "
          f"{inv} aristas, {invv} violaciones | {ok(invv)}")
    print(f"H5 | dim cono isotropo = |E| - ran M (contraste con ran Psi) | "
          f"violaciones = {dv} | {ok(dv)}")
    print(f"H5 | cota de filas nulas |E| - suma |E_C| | {ef} casos estrictos, "
          f"{cfe} violaciones | {ok(cfe)}")
    print(f"H5 | cota |E| - (|T|-1)|I| | {en} casos estrictos, "
          f"{cnu} violaciones | {ok(cnu)}")
    print(f"H6 | lcm den H | e d_P^2 y d_P | e | violaciones = "
          f"{cv} / {dpv} | {ok(cv + dpv)}")
    print("H6 | cociente (e d_P^2) / lcm den H (la igualdad no es ley):")
    print("     n <= 4:", dict(sorted(rats["n<=4"].items())))
    print("     n = 5 :", dict(sorted(rats["n=5"].items())),
          "| maximo =", max(rats["n=5"].items(), default=(0, 0))[0])
    fallos = resid + euler + rv + r1 + invv + cv + dpv + dv + cfe + cnu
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


def h3n5():
    """H3 (V2): el soporte es generico, no exacto. Censo de ceros de g_ab.

    La direccion `H_ab != 0 => predicado` es teorema (identidad maestra). La
    vuelta se refuta aqui: en `n = 5` con pesos 1 hay 480 pares que cumplen el
    predicado y tienen `g_ab = 0` (luego `H_ab = 0`), todos con `|T| = 2` y de
    tipo (interior-interior, interior-terminal). En `n <= 4` no hay ninguno: por
    eso la V1, que solo barria `n <= 4`, no lo veia.

    El testigo se confirma por dos vias: el bloque hiperdual `H_ab` es el cero
    exacto, y con pesos no uniformes `g_ab != 0` (ocho vectores deterministas):
    el cero es coincidencia aritmetica, no identidad en los pesos.
    """
    W = [(1, 2, 3, 4, 5, 6), (2, 3, 5, 7, 11, 13), (1, 1, 2, 3, 5, 8),
         (3, 1, 4, 1, 5, 9), (6, 5, 4, 3, 2, 1), (2, 7, 1, 8, 3, 9),
         (7, 8, 9, 10, 11, 12), (4, 2, 7, 1, 3, 6)]

    def censo(ns):
        pred = 0
        ceros = 0
        por_T = {}
        tipos = {}
        casos = set()
        primero = None
        umbral = {}
        for n in ns:
            for edges in connected_graphs(n):
                m = len(edges)
                w = [Fraction(1)] * m
                for r in range(2, n):
                    for T in combinations(range(n), r):
                        d = motor_caso(n, edges, w, T)
                        if d is None:
                            continue
                        nI = n - len(T)
                        Ts = set(T)
                        tk = [("T" if x in Ts else "I") + ("T" if y in Ts else "I")
                              for x, y in edges]
                        u = umbral.setdefault(nI, {"misma": 0, "misma_ceros": 0,
                                                   "ii_it": 0, "ii_it_ceros": 0,
                                                   "ii_it_vivos": 0})
                        for a in range(m):
                            for b in range(a, m):
                                p = (any(d["V"][a]) and any(d["V"][b])
                                     and d["touch"][a] and d["touch"][b]
                                     and d["comp"][a] is not None
                                     and d["comp"][a] == d["comp"][b])
                                if p:
                                    pred += 1
                                    if b > a:
                                        u["misma"] += 1
                                if p and d["g"][(a, b)] == 0:
                                    ceros += 1
                                    u["misma_ceros"] += 1
                                    por_T[len(T)] = por_T.get(len(T), 0) + 1
                                    t = tuple(sorted((tk[a], tk[b])))
                                    tipos[t] = tipos.get(t, 0) + 1
                                    casos.add((tuple(edges), tuple(T)))
                                    if primero is None:
                                        primero = (tuple(edges), tuple(T), a, b)
                                if ({tk[a], tk[b]} == {"II", "IT"}
                                        or {tk[a], tk[b]} == {"II", "TI"}):
                                    u["ii_it"] += 1
                                    if d["g"][(a, b)] == 0:
                                        u["ii_it_ceros"] += 1
                                        v_ii = d["V"][a] if tk[a] == "II" else d["V"][b]
                                        if any(v_ii):
                                            u["ii_it_vivos"] += 1
        return {"pred": pred, "ceros": ceros, "por_T": por_T,
                "tipos": tipos, "casos": len(casos), "primero": primero,
                "umbral": umbral}

    c4 = censo((2, 3, 4))
    c5 = censo((5,))

    # testigo: bloque nulo confirmado con el hessian hiperdual
    E = [(0, 1), (0, 2), (0, 4), (1, 2), (1, 3), (2, 3)]
    T = (3, 4)
    u = [Fraction(1)] * len(E)
    d = motor_caso(5, E, u, T)
    blk = hessian(5, E, u, T, 0, 5)
    cerrado = (d["g"][(0, 5)] == 0 and d["g"][(0, 0)] == Fraction(1, 2)
               and d["g"][(5, 5)] == Fraction(1, 2)
               and any(d["V"][0]) and d["V"][0] == d["V"][5]
               and d["comp"][0] == d["comp"][5]
               and all(x == 0 for row in blk for x in row)
               and any(hessian(5, E, u, T, 0, 0)[i][j] != 0
                       for i in range(len(T)) for j in range(len(T))))

    # con pesos no uniformes g_ab != 0: el cero no es identidad
    vals = []
    for w in W:
        dw = motor_caso(5, E, [Fraction(x) for x in w], T)
        vals.append(dw["g"][(0, 5)])
    generico = all(x != 0 for x in vals)

    ok4 = (c4["ceros"] == 0 and c4["pred"] == 1458)
    ok5 = (c5["ceros"] == 480 and c5["pred"] == 154640
           and c5["por_T"] == {2: 480} and c5["casos"] == 240
           and c5["tipos"] == {("II", "IT"): 240, ("II", "TI"): 240})
    okw = cerrado and generico

    u4, u5 = c4["umbral"], c5["umbral"]
    ok_um = (u4[2]["ii_it_ceros"] == 72 and u4[2]["ii_it_vivos"] == 0
             and u4[2]["misma"] == 528 and u4[2]["misma_ceros"] == 0
             and u5[2]["misma_ceros"] == 0 and u5[2]["ii_it_vivos"] == 0
             and u5[3]["misma_ceros"] == 480)

    print(f"H3 | n <= 4 unitarios | pares del predicado {c4['pred']} | "
          f"ceros de g_ab {c4['ceros']} | {'ok' if ok4 else 'falla'}")
    print(f"H3 | n = 5 unitarios | pares del predicado {c5['pred']} | "
          f"ceros de g_ab {c5['ceros']} | por |T| {c5['por_T']} | "
          f"tipos {c5['tipos']} | {'ok' if ok5 else 'falla'}")
    print(f"H3 | testigo {E}, T={T}, a=0, b=5 | g_ab=0, v_a=v_b!=0, "
          f"H_ab=0 | {'ok' if cerrado else 'falla'}")
    print(f"H3 | mismo testigo con 8 pesos no uniformes | g_ab = {vals} | "
          f"{'ok si ninguno es 0' if generico else 'falla'}")
    print(f"H3 | umbral n <= 4, |I| = 2 | pares mismo componente "
          f"{u4[2]['misma']} | ceros {u4[2]['misma_ceros']} | pares II-IT "
          f"{u4[2]['ii_it']} | ceros {u4[2]['ii_it_ceros']} | con la arista II "
          f"viva {u4[2]['ii_it_vivos']} | {'ok' if ok_um else 'falla'}")
    print(f"H3 | umbral n = 5, |I| = 2 | pares mismo componente "
          f"{u5[2]['misma']} | ceros {u5[2]['misma_ceros']} | pares II-IT "
          f"{u5[2]['ii_it']} | ceros {u5[2]['ii_it_ceros']} | con la arista II "
          f"viva {u5[2]['ii_it_vivos']} | {'ok' if ok_um else 'falla'}")
    print(f"H3 | umbral n = 5, |I| = 3 | pares mismo componente "
          f"{u5[3]['misma']} | ceros {u5[3]['misma_ceros']} (los 480) | "
          f"{'ok' if ok_um else 'falla'}")
    fallos = ((0 if ok4 else 1) + (0 if ok5 else 1) + (0 if okw else 1)
              + (0 if ok_um else 1))
    print("-> RC 0" if fallos == 0 else "-> RC 1")
    return 0 if fallos == 0 else 1


def _primos(n):
    """Factores primos distintos de |n| (n entero pequeno: V <= e^3)."""
    n = abs(int(n))
    out = []
    p = 2
    while p * p <= n:
        if n % p == 0:
            out.append(p)
            while n % p == 0:
                n //= p
        p += 1
    if n > 1:
        out.append(n)
    return out


def _contenido(xs):
    from math import gcd
    c = 0
    for x in xs:
        c = gcd(c, abs(int(x)))
    return c


def _vp(x, p):
    """Valoracion p-adica de un entero; 99 para el cero (cota de sobra)."""
    x = abs(int(x))
    if x == 0:
        return 99
    k = 0
    while x % p == 0:
        x //= p
        k += 1
    return k


def _rango_mod(A, p):
    """Rango de una matriz entera sobre F_p, por eliminacion exacta."""
    M = [[int(x) % p for x in row] for row in A]
    filas = len(M)
    cols = len(M[0]) if filas else 0
    r = 0
    for c in range(cols):
        piv = None
        for f in range(r, filas):
            if M[f][c]:
                piv = f
                break
        if piv is None:
            continue
        M[r], M[piv] = M[piv], M[r]
        inv = pow(M[r][c], p - 2, p)
        M[r] = [(x * inv) % p for x in M[r]]
        for f in range(filas):
            if f != r and M[f][c]:
                k = M[f][c]
                M[f] = [(x - k * y) % p for x, y in zip(M[f], M[r])]
        r += 1
    return r


def _cont_S(Ua, Ub, nT):
    """content(u_a u_b^T + u_b u_a^T): el mcd de las entradas de S_ab."""
    from math import gcd
    c = 0
    for s in range(nT):
        for t in range(nT):
            c = gcd(c, abs(Ua[s] * Ub[t] + Ub[s] * Ua[t]))
    return c


def _formas_eta(nT):
    """Base de Q^|T|: las unitarias y las diferencias (|T| + C(|T|,2) formas)."""
    out = [[Fraction(1 if s == t else 0) for t in range(nT)]
           for s in range(nT)]
    for s, t in combinations(range(nT), 2):
        out.append([Fraction((1 if k == s else 0) - (1 if k == t else 0))
                    for k in range(nT)])
    return out


def _rango_incidencia(BI, P, nI):
    """ran B_(I,P) = |V(P)| - (componentes II que no tocan frontera).

    Las columnas `b_{a,I}` de una arista II son `e_u - e_v`; las de una arista
    IT son `+-e_i`.  En cada componente de las aristas II, las diferencias dan
    `|D|-1` dimensiones; una arista IT dentro de `D` anade la unitaria que falta
    y completa `|D|`.  Una componente sin arista IT se queda en `|D|-1`.
    """
    vertices = [k for k in range(nI) if any(BI[a][k] != 0 for a in P)]
    if not vertices:
        return 0
    padre = {k: k for k in vertices}

    def raiz(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    con_frontera = set()
    for a in P:
        sop = [k for k in range(nI) if BI[a][k] != 0]
        if len(sop) == 1:
            con_frontera.add(sop[0])
        elif len(sop) == 2:
            r0, r1 = raiz(sop[0]), raiz(sop[1])
            if r0 != r1:
                padre[r0] = r1
    comps = {}
    for k in vertices:
        comps.setdefault(raiz(k), []).append(k)
    mudas = sum(1 for comp in comps.values()
                if not any(k in con_frontera for k in comp))
    return len(vertices) - mudas


def h6d():
    """H6d (V3): los primos de q, exactos.

    `N = e d_P^2 H` es entera y `N_ab = -c_ab (u_a u_b^T + u_b u_a^T)` con
    `c_ab = e g_ab`.  Sobre `F_p`, `u v^T + v u^T` es una matriz antisimetrica
    de rango 1: si `p` es impar su rango es par, luego solo se anula con
    `u = 0` o `v = 0`.  Para `p = 2` se anula tambien con `u = v`.  De ahi:

        p | content(N)  <=>  p | c_ab en todo par con S_ab != 0 (mod p) ,

    y como `q = gcd(content(N), e d_P^2)`, el criterio de `p | q` es exacto.
    Se contrasta contra los 416 casos y se mide que sin la hipotesis `p | q`
    el lema es falso.

    H6e (valoracion).  `q = gcd(content(N), V)` da, para todo primo `p`,

        v_p(q) = min( v_p(V), min_{a<=b} [v_p(c_ab) + v_p(S_ab)] ) ,

    y para `p` impar: si `a` y `b` estan ambas fuera de `Z_p`, `S_ab` no se
    anula mod `p` (lema) y aporta `v_p(c_ab)`; si alguna esta en `Z_p`, todas
    las entradas de `S_ab` son divisibles por `p` y el par aporta al menos 1.
    De ahi `v_p(q) = min(v_p(V), A_p)` siempre que el minimo sea <= 1, que es
    lo que se comprueba; para `p = 2` no hay colapso (la simetrizacion de las
    aristas muertas regala un 2) y se publica la identidad exacta.

    H6f (grupo critico).  `eG = e L_II^{-1}` tiene invariantes de Smith
    `e/d_i` (por la identidad del adjugado), luego `ran(eG mod p)` cuenta los
    `d_i` con `v_p(d_i) = v_p(e)` y el radical de `eG mod p` son los sumandos
    `p`-ciclicos de `coker(eG)`, no los de `coker L_II`.
    """
    casos = planos = 0
    viol_q = viol_crit = viol_odd = viol_2 = 0
    casos_par = casos_imp = 0
    pares_odd = 0
    impares = {}
    sin_hip = 0
    qdist = {}
    t3 = viol_e3 = e1 = viol_e1 = e2 = e2_ok = viol_e2 = 0
    z_parcial = 0
    f6 = f6_ok = viol_f6 = 0
    for n, edges, w, T, grupo in _casos_maestro():
        T = tuple(T)
        I = [i for i in range(n) if i not in T]
        d = motor_caso(n, edges, w, T)
        if d is None:
            continue
        L = laplacian(n, edges, w)
        inv = smith_invariants(_submatrix(L, I, I))
        e = inv[-1]
        LIT = _submatrix(L, I, T)
        P = [[-sum(d["G"][i][k] * LIT[k][t] for k in range(len(I)))
              for t in range(len(T))] for i in range(len(I))]
        dP = _lcm_den([x for row in P for x in row])
        V = e * dP * dP
        m, nT = len(edges), len(T)
        U = [[int(dP * x) for x in d["V"][a]] for a in range(m)]
        c = {}
        for a in range(m):
            for b in range(a, m):
                cab = e * d["g"][(a, b)]
                assert cab.denominator == 1
                c[(a, b)] = int(cab)
        entradas = []
        hen = []
        for a in range(m):
            for b in range(a, m):
                for s in range(nT):
                    for t in range(nT):
                        entradas.append(-c[(a, b)] * (U[a][s] * U[b][t]
                                                      + U[b][s] * U[a][t]))
                        hen.append(-d["g"][(a, b)] * (d["V"][a][s] * d["V"][b][t]
                                                      + d["V"][b][s] * d["V"][a][t]))
        if all(x == 0 for x in entradas):
            planos += 1
            continue
        casos += 1
        lH = _lcm_den(hen)
        assert V % lH == 0
        q = V // lH
        cont = _contenido(entradas)
        if gcd(cont, V) != q:
            viol_q += 1
        qdist[q] = qdist.get(q, 0) + 1
        if q % 2 == 0:
            casos_par += 1
        if any(p != 2 for p in _primos(q)):
            casos_imp += 1

        # criterio exacto por primo de V (todo primo de q divide a V)
        for p in _primos(V):
            real = (q % p == 0)
            pred = True
            for a in range(m):
                for b in range(a, m):
                    if c[(a, b)] % p == 0:
                        continue
                    if p == 2:
                        par = all((U[a][i] * U[b][j] - U[a][j] * U[b][i]) % 2 == 0
                                  for i in range(nT) for j in range(nT))
                        if not par:
                            pred = False
                    elif any(x % p for x in U[a]) and any(x % p for x in U[b]):
                        pred = False
            if pred != real:
                viol_crit += 1
            if p != 2 and real:
                for a in range(m):
                    for b in range(a, m):
                        if (any(x % p for x in U[a])
                                and any(x % p for x in U[b])):
                            pares_odd += 1
                            impares[p] = impares.get(p, 0) + 1
                            if c[(a, b)] % p:
                                viol_odd += 1

        # sin la hipotesis p | q el lema es falso: se mide el dano
        for p in (3, 5, 7):
            if q % p == 0:
                continue
            for a in range(m):
                for b in range(a, m):
                    if (any(x % p for x in U[a])
                            and any(x % p for x in U[b])
                            and c[(a, b)] % p):
                        sin_hip += 1

        # p = 2: 2 | q  <=>  2 | V y (c_ab par o u_a || u_b mod 2)
        cond = True
        for a in range(m):
            for b in range(a, m):
                if c[(a, b)] % 2 == 0:
                    continue
                par = all((U[a][i] * U[b][j] - U[a][j] * U[b][i]) % 2 == 0
                          for i in range(nT) for j in range(nT))
                if not par:
                    cond = False
        pred2 = (V % 2 == 0) and cond
        if pred2 != (q % 2 == 0):
            viol_2 += 1

        # H6e · valoraciones.  Identidad exacta de tres terminos:
        #   v_p(q) = min(v_p(V), min_{a<=b} [v_p(c_ab) + v_p(S_ab)])
        # y para p impar, con Z_p = {a : p | u_a} y A_p el minimo de v_p(c_ab)
        # sobre los pares fuera de Z_p, la ley v_p(q) = min(v_p(V), A_p)
        # siempre que ese minimo sea <= 1 (las aristas muertas aportan >= 1).
        pares = [(a, b) for a in range(m) for b in range(a, m)]
        for p in _primos(q):
            t3 += 1
            exacto = min(_vp(V, p),
                         min(_vp(c[ab], p) + _vp(_cont_S(U[ab[0]], U[ab[1]], nT), p)
                             for ab in pares))
            if exacto != _vp(q, p):
                viol_e3 += 1
            if p == 2:
                continue
            Z = [a for a in range(m) if all(x % p == 0 for x in U[a])]
            vivos = [ab for ab in pares if ab[0] not in Z and ab[1] not in Z]
            if not vivos:
                continue
            A = min(_vp(c[ab], p) for ab in vivos)
            pred = min(_vp(V, p), A)
            if pred <= 1:
                e1 += 1
                if pred != _vp(q, p):
                    viol_e1 += 1
            muertos = [ab for ab in pares if ab[0] in Z or ab[1] in Z]
            if A >= 1 and muertos:
                e2 += 1
                if min(_vp(c[ab], p) + _vp(_cont_S(U[ab[0]], U[ab[1]], nT), p)
                       for ab in muertos) >= A:
                    e2_ok += 1
                else:
                    viol_e2 += 1
            if Z and len(Z) < m:
                z_parcial += 1

        # H6f · lectura en el grupo critico: eG = e L_II^{-1} tiene invariantes
        # de Smith e/d_i, luego su rango mod p cuenta los d_i de valoracion
        # maxima.  El radical es la torsion p del cokernel.
        EG = [[int(e * d["G"][i][k]) for k in range(len(I))]
              for i in range(len(I))]
        for p in _primos(e):
            f6 += 1
            if _rango_mod(EG, p) == sum(1 for dd in inv if _vp(dd, p) == _vp(e, p)):
                f6_ok += 1
            else:
                viol_f6 += 1

    ok = "ok" if viol_q + viol_crit + viol_odd + viol_2 == 0 else "falla"
    print(f"H6d | casos no planos {casos} (planos {planos}) | "
          f"q = gcd(content(N), e d_P^2) | violaciones = {viol_q} | {ok}")
    print(f"H6d | cocientes q | {dict(sorted(qdist.items()))} | "
          f"pares {casos_par} | impares {casos - casos_par}")
    print(f"H6d | p impar con p | q | casos {casos_imp} | pares fuera de Z "
          f"{pares_odd} {dict(sorted(impares.items()))} | violaciones = "
          f"{viol_odd} | {'ok' if viol_odd == 0 else 'falla'}")
    print(f"H6d | criterio exacto por primo de e d_P^2 | violaciones = "
          f"{viol_crit} | {'ok' if viol_crit == 0 else 'falla'}")
    print(f"H6d | p = 2: 2 | q <=> 2 | e d_P^2 y (c_ab par o u_a || u_b mod 2) "
          f"| casos con 2 | q: {casos_par} | violaciones = {viol_2} | "
          f"{'ok' if viol_2 == 0 else 'falla'}")
    print(f"H6d | sin la hipotesis p | q: {sin_hip} pares con p en {{3,5,7}} "
          f"y p -|- c_ab fuera de Z | {'ok: la hipotesis es esencial' if sin_hip else 'sospechoso'}")
    print(f"H6e | v_p(q) = min(v_p(V), min [v_p(c_ab) + v_p(S_ab)]) | "
          f"{t3} (caso,p) con p | q | violaciones = {viol_e3} | "
          f"{'ok' if viol_e3 == 0 else 'falla'}")
    print(f"H6e | p impar: v_p(q) = min(v_p(V), A_p) si el minimo es <= 1 | "
          f"{e1} (caso,p) | violaciones = {viol_e1} | "
          f"{'ok' if viol_e1 == 0 else 'falla'}")
    print(f"H6e | aristas muertas no bajan el minimo: min [v(c)+v(S)] >= A_p | "
          f"{e2_ok}/{e2} | violaciones = {viol_e2} | "
          f"{'ok' if viol_e2 == 0 else 'falla'}")
    print(f"H6e | Z_p parcial (0 < |Z_p| < |E|) en {z_parcial} (caso,p): "
          f"la hipotesis trabaja en casi todos")
    print(f"H6f | ran(eG mod p) = #{{i : v_p(d_i) = v_p(e)}} | "
          f"{f6_ok}/{f6} (caso,p) | violaciones = {viol_f6} | "
          f"{'ok' if viol_f6 == 0 else 'falla'}")
    fallos = viol_q + viol_crit + viol_odd + viol_2
    fallos += viol_e3 + viol_e1 + viol_e2 + viol_f6
    if not sin_hip:
        fallos += 1
    print("-> RC 0" if fallos == 0 else "-> RC 1")
    return 0 if fallos == 0 else 1


def rango():
    """H5b (V3): la proyeccion H^(eta) y su rango exacto.

    `H^(eta) = -2 D_w (B_I^T G B_I) D_w`, `w_a = eta . v_a`; luego
    `ran H^(eta) = ran(D_w B_I) = dim span{b_{a,I} : a en P}`, que es el rango
    de una matriz de incidencia: `|V(P)| - c_sin(P)`.  Se comprueba contra el
    hessiano real en los 416 casos y contra el testigo 3-conexo.

    Ademas, el techo generico: con `nu` = aristas vivas (`v_a != 0`),
    `r_nu = |V(nu)| - c_sin(nu)`, y para `eta` generica `ran H^(eta) = r_nu`,
    con `r_nu <= ran M <= (|T|-1)|I|` y `dim = |E| - ran M <= |E| - r_nu`.
    Con `|T| = 2` y `r_nu = |I|` el piso de H5 y el techo coinciden.
    """
    fallos_fac = fallos_r = fallos_g = 0
    total = 0
    cota_viol = full_viol = 0
    plenos = menos1 = otros = 0
    solo_ii_plenos = 0
    solo_ii_viol = 0
    casos = 0
    gen_total = gen_ok = gen_fallos = 0
    gen_menor = gen_techo = gen_dim = 0
    apretado = 0
    for n, edges, w, T, grupo in _casos_maestro():
        T = tuple(T)
        d = motor_caso(n, edges, w, T)
        if d is None:
            continue
        cas = measure(n, edges, w, T)
        if cas["D"] == 0:
            continue
        casos += 1
        m = len(edges)
        BI, V, g = d["BI"], d["V"], d["g"]
        nI, nT = len(d["I"]), len(T)
        ids, _ = interior_components(n, edges, T)

        # techo generico, independiente de eta: las aristas vivas
        M = [[V[a][s] * BI[a][k] for a in range(m)]
             for s in range(nT) for k in range(nI)]
        ranM = _rank(M)
        vivo = [a for a in range(m) if any(V[a])]
        rnu = _rango_incidencia(BI, vivo, nI) if vivo else 0
        if ranM < rnu:
            gen_menor += 1
        if ranM > (nT - 1) * nI:
            gen_techo += 1
        if m - ranM > m - rnu:
            gen_dim += 1
        if nT == 2 and rnu == nI and ranM == nI:
            apretado += 1
        eta_g = None
        for base in (2, 3, 5, 7):
            cand = [Fraction(base ** (4 * s)) for s in range(nT)]
            if all(sum(cand[s] * V[a][s] for s in range(nT)) != 0
                   for a in vivo):
                eta_g = cand
                break
        if eta_g is not None:
            nvg = [sum(eta_g[s] * V[a][s] for s in range(nT))
                   for a in range(m)]
            Hg = [[-2 * nvg[a] * nvg[b] * g[(min(a, b), max(a, b))]
                   for b in range(m)] for a in range(m)]
            gen_total += 1
            if _rank(Hg) == rnu:
                gen_ok += 1
            else:
                gen_fallos += 1
        for eta in _formas_eta(nT):
            nv = [sum(eta[s] * V[a][s] for s in range(nT)) for a in range(m)]
            P = [a for a in range(m) if nv[a] != 0]
            if not P:
                continue
            total += 1
            Heta = [[sum(eta[s] * cas["blocks"][(min(a, b), max(a, b))][s][t]
                         * eta[t] for s in range(nT) for t in range(nT))
                     for b in range(m)] for a in range(m)]
            for a in range(m):
                for b in range(m):
                    if Heta[a][b] != -2 * nv[a] * nv[b] * g[(min(a, b), max(a, b))]:
                        fallos_fac += 1
            BP = [[BI[a][k] for a in P] for k in range(nI)]
            r = _rank(Heta)
            r_bi = _rank(BP) if BP and BP[0] else 0
            if r != r_bi:
                fallos_r += 1
            if r_bi != _rango_incidencia(BI, P, nI):
                fallos_g += 1

            comps = set(d["comp"][a] for a in P if d["comp"][a] is not None)
            if len(comps) != 1:
                continue
            comp = list(comps)[0]
            C = [k for k in range(nI) if ids[d["I"][k]] == comp]
            EC = [a for a in range(m) if d["comp"][a] == comp]
            if r > len(C):
                cota_viol += 1
            if r == len(EC) and len(EC) > len(C):
                full_viol += 1
            if r == len(C):
                plenos += 1
            elif r == len(C) - 1:
                menos1 += 1
            else:
                otros += 1
            if all(sum(1 for k in range(nI) if BI[a][k] != 0) == 2 for a in P):
                if r > len(C) - 1:
                    solo_ii_viol += 1
                if r == len(C):
                    solo_ii_plenos += 1
    ok = "ok" if fallos_fac + fallos_r + fallos_g + cota_viol + full_viol + solo_ii_viol == 0 else "falla"
    print(f"H5b | H^(eta) = -2 (eta v_a)(eta v_b) g_ab | {total} (caso,eta) "
          f"de {casos} casos | violaciones = {fallos_fac} | "
          f"{'ok' if fallos_fac == 0 else 'falla'}")
    print(f"H5b | ran H^(eta) = ran B_(I,P) | violaciones = {fallos_r} | "
          f"{'ok' if fallos_r == 0 else 'falla'}")
    print(f"H5b | ran B_(I,P) = |V(P)| - comps II sin arista IT | violaciones = "
          f"{fallos_g} | {'ok' if fallos_g == 0 else 'falla'}")
    print(f"H5b | ran H^(eta) <= |C| | = |C| {plenos} | = |C|-1 {menos1} | "
          f"otros {otros} | violaciones = {cota_viol} | "
          f"rango pleno |E_C| con |E_C| > |C| = {full_viol} | "
          f"{'ok' if cota_viol + full_viol == 0 else 'falla'}")
    print(f"H5b | P solo II => ran H^(eta) <= |C|-1 | plenos = {solo_ii_plenos} | "
          f"violaciones = {solo_ii_viol} | "
          f"{'ok' if solo_ii_viol == 0 and solo_ii_plenos == 0 else 'falla'}")
    print(f"H5b | techo generico: ran H^(eta) = r_nu = |V(nu)| - c_sin(nu) | "
          f"{gen_ok}/{gen_total} | violaciones = {gen_fallos} | "
          f"{'ok' if gen_fallos == 0 else 'falla'}")
    print(f"H5b | r_nu <= ran M ({gen_menor} fallos) | ran M <= (|T|-1)|I| "
          f"({gen_techo} fallos) | dim = |E|-ran M <= |E|-r_nu ({gen_dim} "
          f"fallos) | {'ok' if gen_menor + gen_techo + gen_dim == 0 else 'falla'}")
    print(f"H5b | |T| = 2 con r_nu = |I|: dim = |E|-|I| exacto en {apretado} "
          f"casos (piso y techo coinciden)")

    # testigo 3-conexo: la forma en delta no es plena
    E = [(0, 1), (0, 2), (0, 4), (1, 2), (1, 3), (2, 3)]
    T = (3, 4)
    u = [Fraction(1)] * len(E)
    d = motor_caso(5, E, u, T)
    m = len(E)
    BI, V = d["BI"], d["V"]
    rM = _rank([[V[a][s] * BI[a][k] for a in range(m)]
                for s in range(2) for k in range(3)])
    cota = (2 - 1) * 3
    rs = []
    for eta in _formas_eta(2):
        nv = [sum(eta[s] * V[a][s] for s in range(2)) for a in range(m)]
        Heta = [[-2 * nv[a] * nv[b] * d["g"][(min(a, b), max(a, b))]
                 for b in range(m)] for a in range(m)]
        rs.append(_rank(Heta))
    ok_w = (rM == 3 and rM <= cota and m == 6 and all(x == 3 for x in rs)
            and m != rM)
    print(f"H5b | testigo 3-conexo | |E| = {m} | ran M = {rM} <= "
          f"(|T|-1)|I| = {cota} | ran H^(eta) por eta = {rs} | "
          f"pleno |E| = {m == rM} | {'ok' if ok_w else 'falla'}")
    fallos = (fallos_fac + fallos_r + fallos_g + cota_viol + full_viol
              + solo_ii_viol + gen_fallos + gen_menor + gen_techo + gen_dim
              + (0 if ok_w else 1))
    print("-> RC 0" if fallos == 0 else "-> RC 1")
    return 0 if fallos == 0 else 1


def main(argv):
    if "--maestra" in argv:
        return maestra()
    if "--h3n5" in argv:
        return h3n5()
    if "--h6" in argv:
        return h6()
    if "--h6d" in argv:
        return h6d()
    if "--rango" in argv:
        return rango()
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
