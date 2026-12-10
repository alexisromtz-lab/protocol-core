# Nota del hessiano — integralidad, planitud, soporte y grados de libertad

> **Nota, no anillo.** Aterriza en `main` como documento y verificador
> autónomo: no toca `COMPOSICION.md`, `src/protocol/composicion.py` ni los
> digests de los anillos 5–49, y **no propone numeración nueva**. Complementa
> el ensayo de la otra pestaña (`examples/ensayo_anillo50.py`, que ocupa
> 50a/50b/50c con Poisson, Green y el principio del máximo) y aquí se cierran
> siete cosas que ese ensayo mide pero no demuestra.

El anillo 46 midió la curvatura hiperdual `H` de la reducción de Kron; el 49 la
usó para separar la estrella del `Δ`, que comparten `L_red`, `P` y `K_f`. Quedaron
tres preguntas abiertas —y cuatro más que aparecieron al responderlas—, y una de
ellas —«una arista puente no curva, una de ciclo sí»— resulta **falsa**:

| lectura | pregunta | respuesta |
|---|---|---|
| **H1** | ¿qué denominadores puede tener `H`? | `(det L_II)³ · H_ab ∈ ℤ`, y el exponente 3 es el menor |
| **H4** | ¿cuál es la base natural del denominador? | `e(L_II)³ · H_ab ∈ ℤ`, con `e` = exponente del cokernel (grupo crítico); `e \| det`, así que H1 es corolario |
| **H6** | ¿qué forma tiene `H` entrada a entrada? | `H_ab = −g_ab(v_a v_bᵀ + v_b v_aᵀ)` (identidad maestra); de ella salen `ran H_ab ≤ 2`, la dirección probada del soporte y las pruebas generales de H2 y H3 |
| **H6b** | ¿cuál es la constante fina del denominador? | `lcm(den H)` **divide** a `e·d_P²`, con `d_P = lcm(den P)` y `d_P \| e`; la igualdad no es ley y el cociente queda abierto |
| **H2** | ¿cuándo es `H ≡ 0`? | exactamente cuando ningún componente interior toca dos terminales |
| **H3** | ¿qué pares de aristas acoplan curvatura? | el soporte está **contenido** en los pares activos del mismo componente interior; la igualdad es genérica y falla en `n = 5` (480 ceros), así que el soporte se calcula, no se predice |
| **H5** | ¿cuántos grados de libertad sobreviven? | `dim{δᵀHδ = 0} = \|E\| − ran M`, exacto; las aristas de borde y las de `v_a = 0` son invisibles, pero no agotan el cono isótropo |

El ensayo de la otra pestaña ya cuenta, en su bloque «47a», cuántas componentes
alcanzan exponente 1, 2 o 3 y observa que «el 3 se alcanza, pero no es el único
exponente posible». Esta nota demuestra que **3 siempre basta y a veces es
necesario**, y añade las tres leyes estructurales que el conteo no ve. Pero
además corrige la métrica: normalizar por `det L_II` **no mide acoplamiento**,
porque cuando el grupo crítico es no cíclico `det = e·m` con `m > 1` y el
exponente medido cae por debajo del real. Lo que el ensayo llama `k = 1` mezcla
dos cosas incompatibles: redes planas (`H ≡ 0`) y redes curvas con grupo crítico
no cíclico.

La H3 no es una variante de la intuición: la refuta con dos testigos del propio
corpus. El camino oculto son **dos puentes con curvatura** (`H_ee = −1/4`); el
`Δ` son **tres aristas de ciclo sin curvatura** (`H ≡ 0`). La V2 añade el matiz
que la V1 perdía: el predicado «activas del mismo componente» **contiene** al
soporte, pero no lo agota. En `n = 5` hay 480 pares que lo cumplen y aun así
tienen `g_ab = 0`; el grafo decide sólo la inclusión, y el soporte exacto se
calcula.

## 0 · Qué mide y qué no

Mide el hessiano de una entrada de `L_red` respecto de dos pesos de arista, en
`Q[ε₁,ε₂]/(ε₁²,ε₂²)`, con `Fraction`. No mide el grafo interior, no reconstruye
pesos, y no convierte el hessiano en una diagonalización. Todo lo que los anillos
45–49 publicaron sobre la fibra sigue en pie: esto sólo acota **cuánto** vale la
segunda derivada y **dónde** puede ser no nula.

## 1 · H1 — el denominador está acotado por `(det L_II)³`

**Enunciado.** Sea `A = L_II` entera e invertible, `D = det A ≠ 0`, y
`L_red = L_TT − L_TI A⁻¹ L_IT`. Para pesos enteros y cualesquiera dos aristas
`a, b`,

```
D³ · ∂²(L_red)_{ij} / ∂w_a ∂w_b  ∈  ℤ          para toda entrada (i, j).
```

**Prueba.** `A⁻¹ = adj(A)/D` con `adj(A)` entera. Cada entrada de `L_red` es
`P/D` con `P` un polinomio entero en los pesos. Para `f = P/D`,

```
∂f   = (P'D − P D') / D²
∂²f  = (N'D − 2 N D') / D³,      N = P'D − P D',
```

y el numerador de `∂²f` es entero porque `P`, `D`, `N` lo son y los pesos son
enteros. Luego `D³ ∂²f ∈ ℤ`. Nada de esto usa que `T` sea canónico ni que el
grafo sea conexo: es la regla del cociente sobre el adjugado.

**Nitidez.** El exponente no se puede bajar. En la estrella unitaria
(`n = 4`, `T = (1,2,3)`, `w = (1,1,1)`, `D = 3`), la entrada `(0,0)` respecto de
la arista `(0,2)` vale `−2/27`:

| potencia | valor | ¿entero? |
|---|---|---|
| `D² · H` | `−2/3` | no |
| `D³ · H` | `−2` | sí |

El barrido exhaustivo `n ≤ 4` (392 casos grafo/terminales, pesos unitarios)
encuentra `k ≤ 3` en todos y `k = 3` en 104; con pesos enteros aleatorios de
semilla fija sobre `n ≤ 5` no aparece ningún primo del denominador que falte en
`D` ni un exponente mayor que 3. La distribución de exponentes mínimos con base
`det` es `{0: 114, 1: 12, 2: 162, 3: 104}`. Esos doce `k = 1` **no son redes
planas**: son exactamente los casos con `e < det` (grupo crítico no cíclico), y
los doce suben a `k = 2` cuando se normaliza por `e`, como demuestra H4. Con la
base honesta la distribución es `{0: 114, 2: 174, 3: 104}`: **el exponente 1 no
aparece nunca**. El techo es 3, no 4 — y por eso el ensayo de la otra pestaña,
que busca 1, 2 o 3, encuentra el 3 y aun así necesita un fallback.

## 1bis · H4 — la base natural no es `det L_II` sino el exponente del cokernel

`det L_II` es el **número de bosques generadores de `G` con raíces en `T`**
(teorema del bosque-matriz), y `coker(L_II) = ℤ^s / L_II ℤ^s` es el **grupo
crítico** (sandpile) del grafo con la frontera `T` contraída en un solo
sumidero. Su orden es `det L_II`; su **exponente** es el mayor factor invariante
de Smith, `e(L_II)`, el menor entero con `e·L_II⁻¹` entera.

**Enunciado.** Para pesos enteros y cualesquiera dos aristas,

```
e(L_II)³ · ∂²(L_red)_{ij} / ∂w_a ∂w_b  ∈  ℤ.
```

**Prueba.** `e·L_II⁻¹ = B` entera. Entonces `L_red = L_TT − L_TI B L_IT / e`, y
cada entrada es `P/e` con `P` un polinomio **entero** en los pesos. La regla del
cociente da `∂²(P/e) = (N'e − 2Ne')/e³` con `N = P'e − Pe'` entero, luego
`e³ ∂²f ∈ ℤ`. Como `e | det`, `det³` también funciona: **H1 es corolario**.

**Por qué importa.** `e²` no basta: en la red de cinco vértices con aristas
`(0,4),(1,3),(2,3),(2,4)` y `T = (0,1,2)` se tiene `L_II = 2·Id`, luego
`det = 4`, Smith `= (2,2)` y `e = 2`. Ahí `4·H` ya es entero, pero `2·H` no.
Con la base `det` ese caso aparece con **exponente 1**, es decir, se lee como
«afín», cuando en realidad curva con denominador `e²`.

**Consecuencia sobre el censo.** El `k` del ensayo no mide «grado de
acoplamiento no lineal»:

| lo que se ve con `det` | qué es en realidad |
|---|---|
| `k = 1`, `H ≡ 0` | red plana (H2): no hay curvatura que medir |
| `k = 1`, `H ≠ 0` | grupo crítico no cíclico: `det` sobre-divide y esconde el exponente real |
| `k = 2, 3` | la curvatura existe y el exponente es genuino |

Con la base `e` el exponente **1 no aparece nunca** en los barridos: la
distribución es `{0: plano, 2, 3}`. En la muestra `n = 5` (120 casos, pesos
aleatorios), `k_det < k_e` en 17 de los 40 casos con `e < det`, y
`k_det > k_e` en ninguno — como debe ser, porque `e | det`.

## 1ter · H6b — el denominador divide a `e · d_P²`, y la constante fina sigue abierta

Ninguna de las dos bases anteriores es la constante fina. La identidad maestra
(H6, §2) da la forma exacta de cada bloque y con ella una cota con **tres**
factores en vez de uno.

**Enunciado.** Sea `d_P` el lcm de los denominadores de la medida de Poisson
`P = −G L_IT`. Entonces

```
d_P | e        y        lcm(den H) | e · d_P²        (luego también | e³ | det³).
```

**Prueba.** `e·G` es entera, luego `e·P = −(e·G)·L_IT` es entera y `d_P | e`. Por
la identidad maestra, `H_ab = −g_ab(v_a v_bᵀ + v_b v_aᵀ)`; las entradas de `v_a`
son `δ_{tt'} − P_{i,t'}` (o diferencias de dos filas de `P`), así que `den v_a`
divide a `d_P`; y `e·g_ab = b_{a,I}ᵀ (e G) b_{b,I} ∈ ℤ`, así que `den g_ab | e`.
El denominador de un producto divide al producto de los denominadores y el de una
suma al producto, luego `den H_ab | e·d_P²` para cada par y el lcm también. ∎

Como `d_P | e`, la cota es estrictamente más fina que H4 (`e³`) siempre que
`d_P < e`; y como `e | det`, la cadena de implicaciones es **`H6b ⇒ H4 ⇒ H1`**.
Las pruebas por regla del cociente de §1 y §1bis siguen valiendo, pero H6b las
subsume y explica *por qué* aparecen justo esos tres factores.

**La igualdad no es ley.** En el cubo `Q₃` con `T = (0,1,2)` se alcanza exacta:

| cantidad | valor |
|---|---|
| `det L_II` | `114 = 6 · 19` |
| Smith de `L_II` | `(1,1,1,1,114)`, luego `e = 114` |
| fila de Poisson del interior `3` | `(1/19, 9/19, 9/19)`, luego `d_P = 57 = 3·19` |
| `e·d_P²` | `370386 = 2 · 3³ · 19³` |
| `lcm(den H)` | `370386`, cociente `q = 1` |
| `e³` | `1481544 = 4 · 370386` |

Poisson cancela el `6` completo (`114/6 = 19`), y `H` conserva el `19` al cubo
pero sólo `2·3³` del `6³`: el cociente contra `e³` es exactamente `4`, y ese `4`
es el que H6b elimina. El cociente `q = e·d_P² / lcm(den H)` es un entero positivo
que **no** siempre vale 1: en `n ≤ 4` (278 casos no planos) toma `{1: 104, 2: 174}`;
en la muestra de `n = 5` aparecen `q = 3, 4, 8, 10` y `28 = 4·7`. Luego el déficit
no es ni 2-ádico ni acotado, y caracterizarlo —qué pares de aristas cancelan qué
primos— sigue abierto.

**El cociente es un contenido.** `N = e·d_P²·H` es entera por H6b, y con ella

```
q = gcd( content(N), e·d_P² )        ⇔        lcm(den H) = e·d_P² / q ,
```

donde `content(N)` es el mcd de las entradas de `N`. Es la regla del lcm: con
`V = e·d_P²`, el denominador de `n_ij/V` es `V/gcd(n_ij, V)`, y el lcm de esos
denominadores es `V/gcd(content(N), V)`. Se comprueba en los 298 casos no planos
sin excepciones. Ojo: `q` **no** es `content(N)`; vale
`content(N) = q·content(lH·H)` con `lH = lcm(den H)`, y `lH·H` no siempre es
primitiva —su contenido es 2 en 78 casos, 3 en dos, 4 y 8 en uno cada uno—, así
que leer `q` como «el mcd de los numeradores» sobreestima en 82 de los 298.

**De dónde salen los primos de `q`.** En los 298 casos no planos (278 de `n ≤ 4`
más 20 de `n = 5`), `q` es par 187 veces (183 con `q = 2`) e impar 111 (110 con
`q = 1` y un `q = 3`). El 2 tiene una fuente estructural en la propia identidad
maestra: el bloque diagonal es
`H_aa = −2 g_aa v_a v_aᵀ = −2 c_aa u_a u_aᵀ / (e·d_P²)`, y ese 2 de la
simetrización `u_a u_aᵀ + u_a u_aᵀ` es un factor que `H` gana sin que lo gane
`e·g_ab`. Un primo impar no tiene esa fuente: tendría que venir de una
cancelación p-ádica común de los `c_ab = e·g_ab`. La regularidad que se mide es

> **Modular (medida, no probada).** Sea `p` impar con `p | q`, `u_a = d_P v_a ∈ ℤ^T`
> y `Z = {a : u_a ≡ 0 (mod p)}`. Entonces `c_ab ≡ 0 (mod p)` para todo par
> `a, b ∉ Z`.

En 48 pruebas `(caso, primo)` —45 en la muestra aleatoria de `n = 5` con pesos
`1..9` y 3 en el censo determinista— los primos vistos son `{3, 5, 7, 101}` y no
hay un solo par fuera de `Z` con `c_ab ≢ 0` (19 de 19 en el censo). La lectura: un
primo impar sólo se cancela donde los `v_a` son p-divisibles, y `q` no puede
ganarlo fuera de ahí. Son pocos casos para llamarlo lema; queda como conjetura
con falsador.

Y el `19` **no es platónico**: con `T = (0,1,7)` el mismo cubo da `det = 144`.
El número es del par `(grafo, elección de terminales)`, no del sólido.

## 2 · H2 — la identidad maestra; la planitud es estructural

**Enunciado.** `H ≡ 0` (para todo par de aristas y toda entrada) **si y sólo si**
todo componente conexo de `G[I]` toca a lo sumo un terminal.

Antes de probarlo conviene tener el motor. Escribamos `L = B W Bᵀ` con `B` la
matriz de incidencia orientada (`B[v][a] = ±1` en los extremos de la arista `a`)
y `b_{a,S}` la restricción de la columna `a` a los índices `S`. Con
`G = L_II⁻¹`, `P = −G L_IT` (medida de Poisson) y `Q = L_TI G = −Pᵀ`, definimos

```
v_a = b_{a,T} − Q b_{a,I} ∈ Q^T ,        g_ab = b_{a,I}ᵀ G b_{b,I} .
```

**H6 · Identidad maestra.** Para pesos cualesquiera, entrada a entrada,

```
∂L_red/∂w_a      =  v_a v_aᵀ                                (identidad de Schur)
∂²L_red/∂w_a∂w_b = −g_ab (v_a v_bᵀ + v_b v_aᵀ)               (identidad maestra)
```

**Prueba.** `∂L_II/∂w_a = b_{a,I}b_{a,I}ᵀ` y `∂G/∂w_a = −G b_{a,I}b_{a,I}ᵀ G`,
luego

```
∂Q/∂w_a = b_{a,T}b_{a,I}ᵀG − Q b_{a,I}b_{a,I}ᵀG = v_a b_{a,I}ᵀ G .
```

Con `L_red = L_TT − Q L_IT` y `G L_IT = −P`, escribiendo `ξ = Pᵀ b_{a,I}` (de
modo que `Q b_{a,I} = −ξ`),

```
∂L_red/∂w_a = b_{a,T}b_{a,T}ᵀ + b_{a,T}ξᵀ + ξξᵀ + ξ b_{a,T}ᵀ
            = (b_{a,T}+ξ)(b_{a,T}+ξ)ᵀ = v_a v_aᵀ .
```

Derivando otra vez, `∂v_a/∂w_b = −(∂Q/∂w_b) b_{a,I} = −g_ab v_b`, y de ahí la
identidad maestra. ∎

**Qué es `v_a`.** Es la **imagen de la arista `a` en la red reducida**: la columna
de incidencia que necesita `L_red = Σ_a w_a v_a v_aᵀ`, con entradas que son
potenciales de Poisson (`a = (t,i) ⇒ v_a[t'] = δ_{tt'} − P_{i,t'}`). Una arista
con `v_a = 0` desaparece en la reducción: se volvió un lazo o quedó dentro de un
trozo pendiente. Las aristas de borde (`a ⊆ T`) tienen `b_{a,I} = 0`, luego
`g_ab = 0` para toda `b`: no curvan aunque `v_a ≠ 0`.

**Corolario 1 — rango, signo, concavidad.** `H_ab` es suma de dos matrices de
rango 1, luego `ran H_ab ≤ 2`. El bloque diagonal es `H_aa = −2g_aa v_a v_aᵀ`, de
rango `≤ 1`, semidefinido negativo, con diagonales `−2g_aa v_a[t]² ≤ 0`. Y como
forma matricial en las direcciones de peso, para todo `δ ∈ Q^E`,

```
Σ_{a,b} δ_aδ_b H_ab = −2 (Σ_a δ_a v_a b_{a,I}ᵀ) G (Σ_a δ_a b_{a,I} v_aᵀ) ⪯ 0,
```

o sea `H ⪯ 0`: es **la concavidad en el orden de Loewner del complemento de
Schur respecto de los pesos**, no un accidente numérico. Y como `G ≻ 0`, el cono
isótropo es exactamente el núcleo de esa forma: `dim{δ : δᵀHδ = 0} = |E| − ran M`
(§3bis). La V1 escribía aquí `≥ |E| − |T| + 1`; esa cota es **falsa** —se apoya en
`ker(δ ↦ Σ_a δ_a v_a) ⊆ ker Mᵀ`, y la inclusión no se sostiene: cada arista lleva
su propio `b_{a,I}`— y falla en 109 de los 416 casos medidos. La cota correcta es
`|E| − (|T|−1)|I|`.

**Corolario 2 — soporte, y la mitad probada de H3.** Para dos aristas cualesquiera,

```
H_ab ≠ 0  ⇔  g_ab ≠ 0, v_a ≠ 0 y v_b ≠ 0 .
```

En efecto, `v_a v_bᵀ + v_b v_aᵀ` se anula sólo si `v_a` o `v_b` es cero: si son
linealmente independientes tiene rango 2, y si `v_b = λ v_a` vale `2λ v_a v_aᵀ`.
Como `G` es definida positiva por bloques y `g_ab = b_{a,I}ᵀ G b_{b,I}`, `g_ab ≠ 0`
obliga a `b_{a,I}, b_{b,I} ≠ 0` y a que ambas aristas caigan en el mismo componente
interior. Luego la dirección difícil de H3 es teorema:

```
H_ab ≠ 0  ⇒  a y b activas, con v_a, v_b ≠ 0, tocando el interior,
             en el mismo componente de G[I] .
```

Con ella los dos contraejemplos de §3 se leen en la fórmula sin hablar de puentes
ni ciclos.

Lo que **no** es teorema es la vuelta. La V1 daba por probado el lema «`g_ab ≠ 0`
para aristas activas del mismo componente» y lo verificaba en 702 pares de `n ≤ 4`
y 198 de `n = 5`; la V2 encuentra 480 **contraejemplos** en `n = 5` (§3). El lema
es falso, y por eso el soporte exacto se **calcula** (`g_ab ≠ 0`) y no se predice
del grafo.

Ojo con el signo: `g_ab > 0` está probado para aristas `IT` (es una entrada de
`G|_C`, inversa de una `M`-matriz irreducible), pero para aristas interiores
arbitrarias puede ser negativo —en el camino `0–1–2–3` con `T = (0,3)` se tiene
`g_{(0,1),(2,3)} = −1/3`— y eso no afecta a la dirección probada, sólo al signo.

**Dirección fácil de H2.** Si `det L_II ≠ 0` —el único régimen en que `H` está
definido— cada componente de `G[I]` toca al menos un terminal (teorema del
bosque-matriz). Si `C` toca exactamente uno, `t`, el paseo desde cualquier
`i ∈ C` se absorbe en `t` con probabilidad 1 (para llegar a otro terminal tendría
que salir de `C` por `t`), luego `P_{i,t} = 1` y `P_{i,t'} = 0` si `t' ≠ t`; de
ahí `v_a = 0` para toda arista que toque `C`, y `g_ab = 0` para las de borde.
Todos los bloques son nulos y `L_red = L_TT` es afín en esos pesos.

**Dirección difícil de H2.** Si `C` toca `t₁ ≠ t₂`, tomemos `i, j ∈ C` con
aristas `a = (t₁,i)`, `b = (t₂,j)`. Por el corolario 1 basta una entrada: como
`v_a[t] = δ_{tt₁} − P_{i,t}` y `v_b[t] = δ_{tt₂} − P_{j,t}`,

```
H_ab[t₁][t₂] = −g_ab · [ (1 − P_{i,t₁})(1 − P_{j,t₂}) + P_{j,t₁} P_{i,t₂} ] .
```

Los cuatro factores son estrictos y del signo correcto: `g_ab = G_ij > 0` porque
`G|_C` es la inversa de una `M`-matriz irreducible (`L_II` restringida a `C`), que
es estrictamente positiva entrada a entrada; y `P_{i,t₁} < 1` porque desde `i`
hay un camino dentro de `C` hasta `j` y de ahí a `t₂` sin pasar por `t₁`
(análogamente `P_{j,t₂} < 1`, y `P ≥ 0`). La entrada es **estrictamente negativa**
y `H ≠ 0`. ∎

**Consecuencia.** La planitud no se decide mirando si el grafo es un árbol ni si
tiene ciclos: se decide mirando **cuántos terminales cuelgan de cada componente
interior**. `Δ` es plano porque no tiene interiores; el apéndice es plano porque
su único interior `3` es una hoja que cuelga de un solo terminal; la estrella y
el camino oculto no lo son porque su interior toca tres y dos terminales.

El testigo que muestra el mecanismo es el camino oculto `0–1–2` con `T = (0,2)`:
`v = (1/2, −1/2)` para sus dos aristas y `g_aa = 1/2`, así que
`H_aa = −v vᵀ`, que es la entrada `−1/4` que midió el 46; y el bloque mixto tiene
`g_ab = −1/2`, o sea el mismo `v vᵀ` con el signo cambiado. El hessiano no
«detecta un puente»: detecta que la reducción deja dos aristas con la misma
imagen y distinto peso efectivo.

## 3 · H3 — la dicotomía puente/ciclo es falsa; el soporte se calcula

La intuición «el peso de un puente entra lineal, el de un ciclo no» no se
sostiene. La clasificación correcta de una arista `e` respecto de `T` es:

| tipo | definición | `J` columna | `H_{e,·}` |
|---|---|---|---|
| **borde** | ambos extremos en `T` | no nula y **constante** | `0` |
| **interior degradada** | toca `I`, pero `v_e = 0` (incluye a todo componente con `≤ 1` terminal y a las hojas interiores de componentes activos) | **nula** | `0` |
| **interior activa** | toca `I`, `v_e ≠ 0`, y su componente interior toca `≥ 2` terminales | no nula | no nula |

**Enunciado (contención).** Para dos aristas `a, b` (posiblemente iguales),

```
H_ab ≠ 0  ⇒  a y b son activas con v_a, v_b ≠ 0, tocan el interior,
             y sus extremos interiores caen en el mismo componente de G[I].
```

**Prueba.** `L_red = L_TT + Σ_C R_C`, donde `R_C` depende sólo de los pesos de
`C`: derivar dos veces respecto de pesos de componentes distintos da cero, y una
arista de borde sólo aparece en `L_TT`, que es afín. Dentro de un componente, la
identidad maestra da `H_ab = −g_ab(v_a v_bᵀ + v_b v_aᵀ)`; el simétrico
`v_a v_bᵀ + v_b v_aᵀ` se anula sólo si `v_a = 0` o `v_b = 0`, así que `H_ab ≠ 0`
fuerza `v_a, v_b ≠ 0` y `g_ab ≠ 0`; y `g_ab = b_{a,I}ᵀ G b_{b,I}` con `G` diagonal
por componentes de `G[I]` fuerza `b_{a,I}, b_{b,I} ≠ 0` y el mismo componente.
(Que `v_a ≠ 0` obligue a «toca `≥ 2` terminales» es la dirección fácil de H2, §2.)
∎

**La vuelta es falsa.** El contraejemplo más corto vive en `n = 5`:

```
E = {(0,1),(0,2),(0,4),(1,2),(1,3),(2,3)} ,   T = (3,4) ,   pesos unitarios
a = (0,1) ∈ II ,   b = (2,3) ∈ IT
```

Ahí `g_aa = g_bb = 1/2`, `v_a = v_b = (−1/4, 1/4) ≠ 0`, `g_ab = 0`, y por tanto
`H_ab = 0` en las cuatro entradas, mientras `H_aa ≠ 0`. Los dos extremos
interiores caen en el mismo componente —`G/T` es el `K₄` contraído en `T`, que es
3-conexo—, así que el cero **no** es estructural por bloques. El predicado se
cumple en 154.640 pares de `n = 5` con pesos unitarios y falla en **480**
(0,31 %): todos con `|T| = 2`, todos `II–IT` (240) o `II–TI` (240), repartidos en
240 pares `(grafo, T)` con dos ceros cada uno. En `n ≤ 4` no hay ninguno —1.458
pares del predicado, cero ceros—, y por eso la V1, que sólo barría `n ≤ 4`, lo
daba por ley.

**Por qué se anula `g_ab`.** `g_ab` es la **resistencia de transferencia con
signo** entre los dipolos de las dos aristas. Para una arista `IT`,
`b_{a,I} = ±e_i` y `g_ab = ±G_ij`, que nunca se anula porque `G` restringida a un
componente es estrictamente positiva entrada a entrada. Para una arista interior,
`b_{a,I} = e_u − e_v` y `g_ab` es la **diferencia de potencial** entre `u` y `v`
con inyección unitaria en el extremo interior de `b`: se anula exactamente cuando
los dos extremos de `a` son equipotenciales. Eso es una hipersuperficie algebraica
propia en los pesos, no una propiedad del grafo. En los 480 ceros la fuerza una
simetría de `L_II` que fija el punto de inyección y permuta `u` con `v` —un
automorfismo así existe en 480 de 480—. En el testigo es `0 ↔ 1` con
`w_{02} = w_{12}` y `w_{04} = w_{13}`, que da `G_{02} = G_{12}` para toda la
familia de 36 vectores de pesos probada; romper la simetría devuelve el valor
genérico (`g_ab = −1/278, −1/1877, −1/369` con tres vectores no simétricos).

Moraleja: el grafo decide el soporte **potencial** (la contención) y la aritmética
exacta calcula el real. Publicar `H` con ceros «explicados por el grafo» es
publicar una predicción; publicar la matriz `g_ab` es publicar el hecho, y se
calcula con `G` sin construir el hessiano.

**Los dos contraejemplos.**

| testigo | aristas | ¿puente? | `H_ee` | qué lo explica |
|---|---|---|---|---|
| camino oculto | `(0,1),(1,2)` | sí, sí | `−1/4, −1/4` | interior `1` toca dos terminales |
| `Δ` de tres | `(0,1),(0,2),(1,2)` | no, no, no | `0, 0, 0` | no hay interior |
| `mezcla_b` | `(0,1),(1,2),(0,3),(2,3)` | no, no, no, no | `0, 0, −1/4, −1/4` | sólo las que tocan el interior `3` |
| apéndice | `(0,1),(1,2),(2,3)` | sí, sí, sí | `0, 0, 0` | `3` es hoja de un solo terminal |

`mezcla_b` es el testigo más fino: sus cuatro aristas están en ciclos, sus cuatro
columnas de `J` son no nulas, y sin embargo sólo las dos que tocan el interior
curvan. Que una arista sea puente **no** la vuelve plana; que esté en un ciclo
**no** la vuelve curva.

## 3bis · H5 — los grados de libertad de segundo orden

H3 dice más de lo que parece: `H` **se descompone en bloques**. Como
`g_ab = b_{a,I}ᵀ G b_{b,I}` y `G = L_II⁻¹` es diagonal por componentes de `G[I]`,
dos aristas de componentes distintos tienen `g_ab = 0`; una arista de borde tiene
`b_{a,I} = 0`. Si `E_C` es el conjunto de aristas que tocan el componente
interior `C`,

```
H  ≅  ⊕_C  H_C ,        ran(H_ab) ≤ 2 ,        ran(H_aa) ≤ 1 .
```

**Criterio exacto de fila nula.**

```
la fila (y la columna) de la arista a es nula  ⇔  a ⊆ T  o  v_a = 0 .
```

La dirección `⇐` es inmediata (`b_{a,I} = 0` en el primer caso, y todo `H_ab` es
múltiplo de `v_a` en el segundo). La `⇒` **no necesita el lema falso** `g_ab ≠ 0`:
si la fila de `a` es nula, también lo es el bloque diagonal
`H_aa = −2 g_aa v_a v_aᵀ`; con `v_a ≠ 0` eso obliga a `g_aa = 0`, y como
`g_aa = b_{a,I}ᵀ G b_{a,I}` con `G ≻ 0`, obliga a `b_{a,I} = 0`, esto es, a
`a ⊆ T`. Basta la diagonal. Se verifica en los 392 casos de `n ≤ 4` (711 aristas
invisibles) y en la muestra de `n = 5`, sin discrepancias.

**La dimensión es exacta.** Con `δ ∈ Q^E` y `M` la matriz `(|T|·|I|) × |E|`,

```
M_{(t,i),a} = v_a[t] · b_{a,I}[i] ,
dim{δ : δᵀ H δ = 0} = |E| − ran M .
```

**Prueba.** Por H6 y `G ≻ 0`,

```
δᵀ H δ = −2 X G Xᵀ = 0   ⇔   X := Σ_a δ_a v_a b_{a,I}ᵀ = 0 ,
```

y las filas de `X` son `Σ_a δ_a v_a[t] b_{a,I}ᵀ`, que se anulan todas si y sólo
si `Mᵀ δ = 0`. Luego el cono isótropo es `ker Mᵀ`, de dimensión `|E| − ran M`. ∎

No es una cota: el verificador lo contrasta contra el rango de la forma
bilineal `δ ↦ (δᵀ H_{·b})_b` calculada desde el hessiano real, y coinciden en los
416 casos (392 de `n ≤ 4` y 24 de `n = 5`).

**Tres consecuencias, y la cota de la V1.**

1. *Filas nulas.* Cada columna nula de `M` es una dirección del núcleo, luego
   `dim ≥ #{a : a ⊆ T o v_a = 0}`. La desigualdad es **estricta en los 298 casos
   no planos y exacta en los 118 planos** (donde `dim = |E|` y todas las columnas
   de `M` son nulas). La versión gruesa `|E| − Σ_C |E_C|` cuenta sólo las aristas
   de borde y es corolario: hay aristas interiores con `v_a = 0` —hojas de un
   componente activo— que también son filas nulas, y por eso subestima siempre
   que `H ≠ 0`.

2. *`v_a ⊥ 1` y el bloque de `|T|` filas.* `L_red` es un complemento de Schur de
   `L`, y `L 1 = 0` da `L_red 1_T = 0` para **todo** peso. Con la identidad de
   Euler `L_red = Σ_a w_a v_a v_aᵀ`,

   ```
   Σ_a w_a (Σ_t v_a[t])² = 1_Tᵀ L_red 1_T = 0    ⇒    Σ_t v_a[t] = 0   (w_a > 0).
   ```

   Fijado `i ∈ I`, las `|T|` filas `(t,i)`, `t ∈ T`, de `M` suman
   `b_{a,I}[i] Σ_t v_a[t] = 0`: cada bloque de `|T|` filas tiene rango `≤ |T|−1` y

   ```
   ran M ≤ (|T|−1)|I|      ⇒      dim ≥ |E| − (|T|−1)|I| .
   ```

   Se cumple en los 416 casos (0 violaciones), con igualdad en 142 y desigualdad
   estricta en 274.

3. *Por qué la cota de la V1 es falsa.* La V1 escribía `dim ≥ |E| − |T| + 1`,
   como si el núcleo de `δ ↦ Σ_a δ_a v_a` estuviera dentro de `ker Mᵀ`. No lo
   está: `X = Σ_a δ_a v_a b_{a,I}ᵀ` se anula sólo si `b_{a,I}` es constante en
   `a`, y cada arista trae el suyo. La cota falla —la dimensión real es **menor**—
   en 109 de los 416 casos. La correcta resta `(|T|−1)|I|`, un bloque por cada
   vértice interior, no un `|T|−1` global.

Es la versión cuadrática de la pregunta de los anillos 45–49 (dimensión de la
fibra): la fibra decía cuántos pesos son compatibles a primer orden; H5 dice
cuáles de ellos son **invisibles incluso en curvatura**, y ahora con el número
exacto en vez de dos cotas. Queda abierto si `H_C` tiene rango pleno como forma
bilineal en cada componente activo.

## 4 · Cómo se integraría al anillo 50

El ensayo de la otra pestaña ya ocupa 50a (Poisson), 50b (Green) y 50c (máximo y
energía). Estas siete lecturas podrían entrar como **50d–50j** —o como nota
«47a» si se prefiere no tocar la numeración del 50—, en cascada estricta como
47–49:

1. `base_cokernel` (H4): exige `curvatura_hiperdual`; publica `smith_L_II`,
   `exponente_cokernel` y `hessiano_entero_e` (los numeradores `e³ H_ab`).
2. `integralidad_hessiana` (H1): exige H4; publica `det_L_II`,
   `exponente_denominador`, `hessiano_entero` (los numeradores `det³ H_ab`) y
   `testigos_nitidez`. El exponente se reporta **con las dos bases**, para que
   nadie lea «1» como «afín».
3. `identidad_maestra` (H6): exige H4; publica `v_a`, `g_ab`, el residuo exacto
   de la identidad (que debe ser 0) y `ran_cota = 2`. Es la lectura que vuelve
   baratas las tres siguientes.
4. `planitud_estructural` (H2): exige H6; publica `componentes_interiores`
   (con su número de terminales), `planitud` y `aristas_invisibles`.
5. `soporte_hessiano` (H3): exige H6 y H2; publica la matriz de soporte
   calculada desde `g_ab`, la partición por componente, `contencion_ok` y
   `soporte_igual_predicado = false` con los 480 ceros de `n = 5` y los dos
   contraejemplos citados.
6. `grados_libertad` (H5): exige H3; publica `bloques_activos`, `filas_nulas`
   (`a ⊆ T` o `v_a = 0`), `ran_M` y la **igualdad**
   `dim_invisible = |E| − ran M` con `M_{(t,i),a} = v_a[t]·b_{a,I}[i]`; publica
   además las dos cotas `≥ |E| − Σ_C |E_C|` y `≥ |E| − (|T|−1)|I|`, declaradas
   como cotas baratas y no como igualdades.
7. `denominador_fino` (H6b): exige H6; publica `d_P`, `lcm_den_H`, la cota
   `e·d_P²` y el **cociente** `q`, con la advertencia de que `q ≠ 1` es normal.

Falsadores propuestos, con el estilo del corpus (numeración provisional):

| regla | falsador |
|---|---|
| `e³ H_ab` entero y `e \| det` en todos los casos | P-H4a |
| `det` subestima cuando el grupo crítico es no cíclico | P-H4b |
| `D³ H_ab` entero en los seis testigos y en `n ≤ 5` | P-H1a |
| `D² H` no entero en la estrella unitaria (nitidez) | P-H1b |
| residuo de la identidad maestra exactamente 0 y `ran H_ab ≤ 2` | P-H6a |
| `lcm(den H) \| e·d_P²` y `d_P \| e` en todos los casos | P-H6b |
| el cubo alcanza `q = 1` y la muestra de `n = 5` no (hasta `q = 28`) | P-H6c |
| `H ≡ 0` ⇔ todo componente interior toca `≤ 1` terminal | P-H2a |
| el apéndice es plano y el camino oculto no | P-H2b |
| `H_ab ≠ 0` ⇒ activas con `v ≠ 0` del mismo componente (contención, no igualdad) | P-H3a |
| la vuelta es falsa: 480 pares activos con `g_ab = 0` en `n = 5` y 0 en `n ≤ 4` | P-H3g |
| el soporte exacto se calcula con `g_ab` (y el testigo de 8 pesos no uniformes) | P-H3h |
| `Δ` (tres ciclos) es plano y `mezcla_b` sólo curva en dos aristas | P-H3b |
| la cascada H4 → H1 → H2 → H3 → H5 es estricta | P-H3c |
| la fila de una arista es nula ⇔ es de borde o `v_a = 0` | P-H5a |
| `\|E\| − Σ_C \|E_C\|` es cota estricta en los 298 casos no planos | P-H5b |
| `dim{δᵀHδ = 0} = \|E\| − ran M` exacto en los 416 casos | P-H5c |
| la cota `\|E\| − \|T\| + 1` de la V1 falla en 109 de 416 casos | P-H5d |
| el lema modular impar (`p \| q` ⇒ `c_ab ≡ 0` fuera de `Z`) no tiene par violador | P-H6d |
| sin banderas el anillo 49 conserva su digest byte a byte | P-H3d |
| cada campo mutado refuta aun rehasheado | P-H3e |
| el verificador autónomo recalcula las siete lecturas sin `protocol` | P-H3f |

El requisito de no regresión es el mismo de siempre: sin las banderas no se
emite ningún campo nuevo y `f5b87ee5…` (el 49 con las dieciocho encendidas) sigue
siendo el digest del flujo previo. La red de cinco módulos tendría que volver a
firmar con las banderas añadidas.

## 5 · Por qué le importa a un tercero

El resultado no es sólo estético. En una conciliación B2B el cliente suele ver
sólo el borde: capacidades efectivas entre terminales, no el inventario interior.
Las siete lecturas dicen exactamente qué puede y qué no puede auditar con esos
datos:

* **H6** convierte la curvatura en una fórmula comprobable: el auditor recalcula
  `v_a` y `g_ab` con `G` y `P` y verifica `H_ab = −g_ab(v_a v_bᵀ + v_b v_aᵀ)` con
  `Fraction`. Un hessiano publicado que no cumpla la identidad es falso, sin
  necesidad de reconstruir el grafo.
* **H1/H4** convierten el hessiano en un certificado comprobable sin coma
  flotante: el tercero recalcula `det L_II` y su Smith con enteros y verifica
  que `e³ H` (o `det³ H`) es entero. Un proveedor que publica un hessiano con
  denominadores «raros» puede ser refutado con aritmética exacta, no con
  tolerancias. Y si publica sólo `det`, el auditor puede comprobar si el grupo
  crítico es cíclico: cuando no lo es, `det` no es la base honesta.
* **H6b** acota el denominador con tres factores y publica el cociente: el
  auditor sabe de antemano qué primos puede ver (`e` y los de `P`, que divide a
  `e`) y que un cociente mayor que 1 no es un error de cálculo.
* **H2** nombra el punto ciego más barato de explotar: un subcomponente interior
  que cuelga de **un solo** terminal es invisible en `L_red`, y lo es **a todo
  orden**, no sólo al primero. El recibo debe publicar esa ambigüedad en vez de
  leer un `L_red` que cierra como si el interior estuviera medido.
* **H3** dice qué pesos son observables a segundo orden y cuáles no: los de
  borde nunca, los de componentes distintos nunca acoplan, y los de un
  componente interior activo acoplan **sólo si** `g_ab ≠ 0` —la contención la da
  el grafo, la igualdad la da la aritmética—. El auditor no necesita el grafo
  completo para saber qué mitades de la red son independientes, pero necesita la
  matriz `g_ab` para saber cuáles de las otras están acopladas.
* **H5** traduce eso a un número que cabe en el dictamen: `dim invisible =
  |E| − ran M`, exacto y calculable con `v_a` y `b_{a,I}` sin construir el
  hessiano, o acotado hacia abajo por `|E| − Σ_C |E_C|` y por
  `|E| − (|T|−1)|I|` si el auditor sólo quiere un certificado barato; más el
  criterio exacto de fila nula (`a ⊆ T` o `v_a = 0`). Es el "cuánto de la red no
  puedo auditar ni con curvatura", y es lo que hay que declarar en vez de
  presentar un `L_red` que cierra como si todo estuviera medido.

La lección operativa es la del corpus: **una frontera que cierra no prueba que el
interior exista**. La H2 es la versión espectral de esa frase, y H6/H1 la vuelven
barata de comprobar.

## 5bis · Revisión de la lectura de Gemini

La propuesta tiene dos instintos correctos y tres afirmaciones que la aritmética
exacta no sostiene. Conviene separarlas porque una de ellas, si se cree, hace
que el recibo publique un invariante falso.

**Correcto — los ceros de Poisson son un certificado de aislamiento.** `P_it`
es la probabilidad de que el paseo aleatorio desde `i` choque con `t` antes que
con el resto de `T`; `P_it = 0` equivale a que todo camino de `i` a `t` pasa por
`T \ {t}`. Es una prueba lineal, exacta y barata. Pero es de **primer orden**:
dice qué terminales no ven a `i`, no qué pesos son invisibles. La versión de
segundo orden es H2/H5, y es distinta: una red puede tener `P` de soporte pleno
y `H ≡ 0` (el `Δ`), o `P` con ceros y curvatura (el camino oculto).

**Correcto — `G_ii` como índice de anclaje.** `G = L_II⁻¹` y `G_ii` mide la
impedancia del interior hacia la frontera cortocircuitada. Es una lectura
legítima y complementaria a `H`, no la misma.

**Falso — «`k = 1` mide el grado de acoplamiento no lineal real».** El `k` que
cuenta el ensayo usa `det L_II` como base, y esa base **sobre-divide** cuando el
grupo crítico es no cíclico. En la red con `L_II = 2·Id` (`det = 4`, Smith
`(2,2)`) el censo asigna `k = 1`, es decir «afín», a una red que curva con
denominador `e² = 4`. Con la base correcta (`e`) el exponente 1 **no aparece en
ningún caso medido**: la clase es `{0 = plano, 2, 3}`. El `462 / 130 / 364` no
parte el universo por acoplamiento; lo parte por planitud, por no ciclicidad del
grupo crítico y por exponente real, tres cosas distintas.

**Falso — «denominadores platónicos».** `19` en el cubo no es del sólido: es
`det L_II / 6 = 114/6`, un factor del conteo de bosques generadores con raíces
en `T`. Con `T = (0,1,7)` el mismo cubo da `144`, sin ningún `19`. Además
`1323 = 27·49` es el determinante de una elección concreta de tres vértices del
dodecaedro, no un invariante del dodecaedro. Lo que **sí** sobrevive de la
intuición geométrica es teoría de grupos, no numerología: si `Aut(G)` fija `T` y
actúa transitivamente sobre `I`, la fila de Poisson es constante — por eso el
tetraedro da `(1/3, 1/3, 1/3)`. La simetría fuerza la medida; no la explica el
sólido.

**Falso — «los `462` componentes con interior del censo» como magnitud.** El
censo cuenta componentes **etiquetadas** con multiplicidad sobre sus
supergrafos: las 956 componentes con interior son 38 de tamaño 4, 728 de tamaño
5 y 190 copias de las de tamaño 4 dentro de grafos de 5 vértices. Cambiar la
etiqueta cambia el número. Ningún porcentaje de ese censo es un invariante del
grafo.

Lo que queda en pie de la propuesta es lo útil: `P` como mapa de atribución,
`G` como índice de anclaje, y la conexión Smith/cokernel —que resultó ser la
base correcta del teorema, aunque no con `det`.

## 6 · Lo que esta nota no hace

1. **Prueba H2 y las dos mitades de H3 —una probada, una refutada.** La
   dirección difícil de H2 sale de la identidad maestra (una entrada
   estrictamente negativa,
   `−g_ab[(1−P_{i,t₁})(1−P_{j,t₂}) + P_{j,t₁}P_{i,t₂}] < 0`). De H3 prueba la
   **contención** (`H_ab ≠ 0 ⇒` activas, con `v ≠ 0`, del mismo componente:
   corolario 2 de §2) y **refuta la vuelta**: en `n = 5` hay 480 pares que
   cumplen el predicado y tienen `g_ab = 0` (§3). No queda ningún lema medido
   sosteniendo el soporte; lo que no está probado —y no hace falta probar— es el
   soporte exacto, que se calcula con `G` sin construir `H`.
2. **No encuentra la constante fina del denominador.** Publica la cota probada
   `lcm(den H) | e·d_P²`, con `d_P | e`, y con ella la identidad
   `q = gcd(content(e·d_P²·H), e·d_P²)`: el cociente `q = 1` en 110 de los 298
   casos no planos, `q = 2` en 183, y hasta `28` en la muestra de `n = 5`. Como
   el déficit incluye factores `3` y `7`, no es 2-ádico ni acotado:
   caracterizarlo —qué pares de aristas cancelan qué primos— queda abierto, con
   el lema modular de §1ter como conjetura y falsador.
3. **No prueba que `e·d_P²` sea óptima como base**: prueba que divide y muestra
   el cubo donde la igualdad se alcanza. Podría existir una base aún menor en
   casos donde el cociente es grande.
4. **No publica `H` completo en el recibo**: publica el determinante, los dos
   exponentes y el soporte; el hessiano entrada a entrada sigue siendo `O(m² s²)`
   y no se serializa.
5. **No decide si el interior existió**: el soporte dice qué pesos acoplan
   curvatura en el punto declarado, no qué grafo produjo el borde. La fibra del
   45–49 sigue sin reconstruirse.
6. **No usa `float` en ninguna parte**, pero tampoco pretende que el barrido sea
   la prueba: es un falsador, y un solo caso con `k > 3`, con `e ∤ det` o con un
   par de soporte mal clasificado lo refutaría.
7. **No reemplaza el ensayo 50**: Poisson, Green y el principio del máximo miden
   objetos distintos (potencial interior, resistencias contraídas, reparto de
   energía). Esta nota sólo cierra la parte del hessiano y corrige su métrica.

## 7 · Reproducir

```
python3 -B examples/nota-hessiano/integralidad_hessiana.py --check
python3 -B examples/nota-hessiano/integralidad_hessiana.py --testigos
python3 -B examples/nota-hessiano/integralidad_hessiana.py --smith
python3 -B examples/nota-hessiano/integralidad_hessiana.py --n5 40
python3 -B examples/nota-hessiano/integralidad_hessiana.py --maestra
python3 -B examples/nota-hessiano/integralidad_hessiana.py --h6
python3 -B examples/nota-hessiano/integralidad_hessiana.py --h3n5
```

`--check` corre el barrido exhaustivo `n ≤ 4`: 392 casos, 3.615 pares, RC 0, con
H1, H2, H3, H4 y H5 más las dos nitideces (estrella `D = 3` y red no cíclica
`D = 4, e = 2`). En H3 ya no comprueba una igualdad: verifica la **contención**
(0 violaciones en 3.615 pares) y la conversa sólo como censo —0 bloques nulos de
1.458 pares del predicado—, remitiendo a `--h3n5` para los 480 ceros de `n = 5`.
`--testigos` imprime las matrices `H_ab(0,0)` de los seis grafos del 46–49.
`--smith` imprime el cubo completo (Smith, Poisson, lcm de `H`) y el censo
muestreado de `n = 5` con las dos bases.
`--n5` muestrea grafos de cinco vértices con pesos enteros aleatorios y semilla
fija.
`--maestra` recalcula la identidad maestra en 416 casos (392 de `n ≤ 4` y 24 de
`n = 5`): residuo exacto, lema de Euler, `ran H ≤ 2`, criterio de fila nula (754
aristas, 0 violaciones), la **igualdad** `dim = |E| − ran M` contrastada contra
el rango de la forma bilineal real (0 violaciones), la cota de filas nulas
—estricta en 298 casos— y la de `(|T|−1)|I|` —estricta en 274— más las de H6b
(RC 0, ~41 s).
`--h6` certifica el censo del cociente en `n ≤ 4` (`{1: 104, 2: 174}`), el cubo
con igualdad exacta (`e = 114`, `d_P = 57`, `lcm den H = 370386 = e·d_P²`) y la
elección alternativa `T = (0,1,7)` con `det = 144` (RC 0, ~47 s).
`--h3n5` enumera la vuelta fallida de H3: 1.458 pares del predicado en `n ≤ 4`
con 0 ceros y 154.640 en `n = 5` con 480 —todos con `|T| = 2`, `II–IT` (240) o
`II–TI` (240)—, imprime el testigo con `g_ab = 0` y `H_ab = 0` y comprueba que
ocho pesos no uniformes devuelven valores no nulos (RC 0).
