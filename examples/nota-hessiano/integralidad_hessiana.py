#!/usr/bin/env python3
"""examples/nota-hessiano/integralidad_hessiana.py — nota del hessiano.

Tres lecturas exactas sobre el hessiano hiperdual del anillo 46, sin tocar el
recibo publicado y sin importar `protocol`. Complementan `examples/ensayo_anillo50.py`
(otra pestaña), que mide la integralidad sin probarla:

    H1   (det L_II)^3 * H_ab  es entero, y el exponente 3 es el menor posible.
    H2   H == 0  <=>  todo componente de G[I] toca a lo sumo un terminal.
    H3   soporte(H) = pares de aristas activas en el mismo componente interior.

La H3 refuta la dicotomía ingenua «puente => H = 0, ciclo => H != 0»: el camino
oculto tiene dos puentes con curvatura y el Delta tiene tres aristas de ciclo
sin curvatura.

Uso:

    python3 -B examples/nota-hessiano/integralidad_hessiana.py --check
    python3 -B examples/nota-hessiano/integralidad_hessiana.py --n5 40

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
    D = det(_submatrix(laplacian(n, edges, weights), I, I)) if I else Fraction(1)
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
    return {
        "T": T, "D": D, "blocks": blocks, "flat": not any(entries),
        "k": min_integrality_exponent(D, entries),
        "attachments": attachments, "active": active,
        "touches_interior": touches_interior, "comp_of": comp_of,
        "support": H, "bridges": [is_bridge(n, edges, a) for a in range(m)],
    }


def check():
    fallos = []
    casos = 0
    pares = 0
    max_k = 0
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
                    # H2
                    pred_flat = all(x <= 1 for x in cas["attachments"])
                    if cas["flat"] != pred_flat:
                        fallos.append(("H2", n, edges, T, cas["attachments"]))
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

    print(f"casos | n <= 4 unitarios | {casos} | {'ok' if not fallos else 'falla'}")
    print(f"H1 | (det L_II)^3 H entero | k maximos = {max_k} | "
          f"{'ok' if max_k == 3 else 'falla'}")
    print(f"H1 | nitidez | estrella D=3: D^2 H=-2/3, D^3 H=-2 | "
          f"{'ok' if sharp else 'falla'}")
    print(f"H2 | H = 0 <=> componente interior toca <= 1 terminal | "
          f"{casos} casos | {'ok' if not any(f[0]=='H2' for f in fallos) else 'falla'}")
    print(f"H3 | soporte = aristas activas del mismo componente | "
          f"{pares} pares | {'ok' if not any(f[0]=='H3' for f in fallos) else 'falla'}")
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


def main(argv):
    if "--testigos" in argv:
        testigos()
        return 0
    if "--n5" in argv:
        i = argv.index("--n5")
        return barrido_n5(int(argv[i+1]) if i+1 < len(argv) else 40)
    return check()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
