# Nota del hessiano — integralidad, planitud, soporte y grados de libertad

> **Nota, no anillo.** Aterriza en `main` como documento y verificador
> autónomo: no toca `COMPOSICION.md`, `src/protocol/composicion.py` ni los
> digests de los anillos 5–49, y **no propone numeración nueva**. Complementa
> el ensayo de la otra pestaña (`examples/ensayo_anillo50.py`, que ocupa
> 50a/50b/50c con Poisson, Green y el principio del máximo) y aquí se cierran
> cinco cosas que ese ensayo mide pero no demuestra.

El anillo 46 midió la curvatura hiperdual `H` de la reducción de Kron; el 49 la
usó para separar la estrella del `Δ`, que comparten `L_red`, `P` y `K_f`. Quedaron
tres preguntas abiertas —y dos más que aparecieron al responderlas—, y una de
ellas —«una arista puente no curva, una de ciclo sí»— resulta **falsa**:

| lectura | pregunta | respuesta |
|---|---|---|
| **H1** | ¿qué denominadores puede tener `H`? | `(det L_II)³ · H_ab ∈ ℤ`, y el exponente 3 es el menor |
| **H4** | ¿cuál es la base natural del denominador? | `e(L_II)³ · H_ab ∈ ℤ`, con `e` = exponente del cokernel (grupo crítico); `e | det`, así que H1 es corolario |
| **H2** | ¿cuándo es `H ≡ 0`? | exactamente cuando ningún componente interior toca dos terminales |
| **H3** | ¿qué pares de aristas acoplan curvatura? | los pares activos del **mismo componente interior**; ni puente ni ciclo deciden |
| **H5** | ¿cuántos grados de libertad sobreviven? | `H` es diagonal por bloques de componentes activas; los pesos de borde y de componentes con `≤ 1` terminal son invisibles a segundo orden |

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
`Δ` son **tres aristas de ciclo sin curvatura** (`H ≡ 0`).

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

## 1ter · Lo que ni `det` ni `e` explican: el cubo

Ninguna de las dos bases es la constante fina. En el cubo `Q₃` con `T = (0,1,2)`:

| cantidad | valor |
|---|---|
| `det L_II` | `114 = 6 · 19` |
| Smith de `L_II` | `(1,1,1,1,114)`, luego `e = 114` |
| fila de Poisson del interior `3` | `(1/19, 9/19, 9/19)` |
| lcm de denominadores de `H` | `370386 = 2 · 3³ · 19³` |
| `det³` | `1481544 = 2³ · 3³ · 19³` |

Poisson cancela el `6` completo (`114/6 = 19`), pero `H` conserva el `19` al
cubo y sólo cancela un factor `4` del `6³ = 2³·3³` (queda `2·3³`). Así que
`det³` no es fina (sobra un `4`) y `19³` tampoco (falta el factor `2·3³`). **La
constante fina es un invariante abierto**: `lcm(den H) ≤ e³`, y el cociente
depende de cómo `L_IT` cancela, no sólo de `L_II`.

Y el `19` **no es platónico**: con `T = (0,1,7)` el mismo cubo da `det = 144`.
El número es del par `(grafo, elección de terminales)`, no del sólido.

## 2 · H2 — la planitud es estructural, no numérica

**Enunciado.** `H ≡ 0` (para todo par de aristas y toda entrada) **si y sólo si**
todo componente conexo de `G[I]` toca a lo sumo un terminal.

**Prueba, dirección fácil.** Si un componente interior `C` toca a lo sumo un
terminal, la reducción de Kron lo borra: si no toca ninguno está desconectado de
`T` y no contribuye; si toca sólo a `t`, eliminar sus vértices es eliminar hojas
sucesivas y no crea ninguna arista de relleno. `L_red` no depende de los pesos de
`C`, luego `H = 0` sobre ellos. Si todos los componentes son así, `L_red = L_TT`,
que es afín en los pesos.

**Dirección difícil (esbozo).** Si `C` toca dos terminales, el árbol mínimo que
los une dentro de `C` tiene un vértice interior con dos direcciones que
sobreviven a la eliminación; al eliminarlo aparece una conductancia de relleno
del tipo `w_a w_b / S`, que es estrictamente no afín, y su segunda derivada mixta
no se anula. El barrido `n ≤ 4` confirma la equivalencia en los 392 casos, sin
una sola discrepancia.

**Consecuencia.** La planitud no se decide mirando si el grafo es un árbol ni si
tiene ciclos: se decide mirando **cuántos terminales cuelgan de cada componente
interior**. `Δ` es plano porque no tiene interiores; el apéndice es plano porque
su único interior `3` es una hoja que cuelga de un solo terminal; la estrella y
el camino oculto no lo son porque su interior toca tres y dos terminales.

## 3 · H3 — la dicotomía puente/ciclo es falsa; el soporte es por componente

La intuición «el peso de un puente entra lineal, el de un ciclo no» no se
sostiene. La clasificación correcta de una arista `e` respecto de `T` es:

| tipo | definición | `J` columna | `H_{e,·}` |
|---|---|---|---|
| **borde** | ambos extremos en `T` | no nula y **constante** | `0` |
| **interior inactiva** | toca `I`, pero su lado interior no llega a un segundo terminal | **nula** | `0` |
| **interior activa** | toca `I` y su componente interior toca `≥ 2` terminales | no nula | no nula |

**Enunciado del soporte.** Para dos aristas `a, b` (posiblemente iguales),

```
H_ab ≠ 0 en alguna entrada
  ⇔  a y b son activas, tocan el interior,
     y sus extremos interiores caen en el mismo componente de G[I].
```

**Prueba, dirección fácil.** `L_red = L_TT + Σ_C R_C`, donde `R_C` es la
contribución del componente interior `C` y depende sólo de los pesos de `C`.
Derivar dos veces respecto de pesos de componentes distintos da cero; una arista
de borde sólo aparece en `L_TT`, que es afín. La dirección difícil —que dentro
de un mismo componente activo todo par acopla— queda verificada, no probada:
3.615 pares en `n ≤ 4`, cero discrepancias.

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

H3 dice más de lo que parece: `H` **se descompone en bloques**. Toda arista que
sea de borde, o que toque un componente interior con `≤ 1` terminal, tiene
columna y fila nulas. Luego, si `E_C` es el conjunto de aristas del componente
interior activo `C`,

```
H  ≅  ⊕_C  H_C ,        ran(H) ≤ Σ_C |E_C| ,
dim{ δ : δᵀ H δ = 0 en toda entrada } ≥ |E| − Σ_C |E_C| .
```

Ese segundo número **se calcula sin construir `H`**: es el conteo de pesos que
la frontera no puede ver a segundo orden. Es la versión cuadrática de la
pregunta de los anillos 45–49 (dimensión de la fibra): la fibra decía cuántos
pesos son compatibles a primer orden; H5 dice cuáles de ellos son **invisibles
incluso en curvatura**.

Verificado en 392 casos (`n ≤ 4`, 711 aristas invisibles, cero columnas no
nulas). Queda abierto si `H_C` es de rango pleno como forma bilineal en cada
componente activo; el conteo sólo da la cota.

## 4 · Cómo se integraría al anillo 50

El ensayo de la otra pestaña ya ocupa 50a (Poisson), 50b (Green) y 50c (máximo y
energía). Estas cinco lecturas podrían entrar como **50d–50h** —o como nota
«47a» si se prefiere no tocar la numeración del 50—, en cascada estricta como
47–49:

1. `base_cokernel` (H4): exige `curvatura_hiperdual`; publica `smith_L_II`,
   `exponente_cokernel` y `hessiano_entero_e` (los numeradores `e³ H_ab`).
2. `integralidad_hessiana` (H1): exige H4; publica `det_L_II`,
   `exponente_denominador`, `hessiano_entero` (los numeradores `det³ H_ab`) y
   `testigos_nitidez`. El exponente se reporta **con las dos bases**, para que
   nadie lea «1» como «afín».
3. `planitud_estructural` (H2): exige H1; publica `componentes_interiores`
   (con su número de terminales), `planitud` y `aristas_invisibles`.
4. `soporte_hessiano` (H3): exige H2; publica la matriz de soporte, la partición
   por componente y `dicotomia_puente_ciclo = false` con los dos contraejemplos
   citados.
5. `grados_libertad` (H5): exige H3; publica `bloques_activos`, `ran_cota` y
   `dim_invisible` — los pesos que la frontera no ve a segundo orden.

Falsadores propuestos, con el estilo del corpus (numeración provisional):

| regla | falsador |
|---|---|
| `e³ H_ab` entero y `e | det` en todos los casos | P-H4a |
| `det` subestima cuando el grupo crítico es no cíclico | P-H4b |
| `D³ H_ab` entero en los seis testigos y en `n ≤ 5` | P-H1a |
| `D² H` no entero en la estrella unitaria (nitidez) | P-H1b |
| `H ≡ 0` ⇔ todo componente interior toca `≤ 1` terminal | P-H2a |
| el apéndice es plano y el camino oculto no | P-H2b |
| el soporte es por componente interior, no por puente/ciclo | P-H3a |
| `Δ` (tres ciclos) es plano y `mezcla_b` sólo curva en dos aristas | P-H3b |
| la cascada H4 → H1 → H2 → H3 → H5 es estricta | P-H3c |
| toda arista de borde o de componente con `≤ 1` terminal tiene columna nula | P-H5a |
| sin banderas el anillo 49 conserva su digest byte a byte | P-H3d |
| cada campo mutado refuta aun rehasheado | P-H3e |
| el verificador autónomo recalcula las cinco lecturas sin `protocol` | P-H3f |

El requisito de no regresión es el mismo de siempre: sin las banderas no se
emite ningún campo nuevo y `f5b87ee5…` (el 49 con las dieciocho encendidas) sigue
siendo el digest del flujo previo. La red de cinco módulos tendría que volver a
firmar con las banderas añadidas.

## 5 · Por qué le importa a un tercero

El resultado no es sólo estético. En una conciliación B2B el cliente suele ver
sólo el borde: capacidades efectivas entre terminales, no el inventario interior.
Las cinco lecturas dicen exactamente qué puede y qué no puede auditar con esos
datos:

* **H1/H4** convierten el hessiano en un certificado comprobable sin coma
  flotante: el tercero recalcula `det L_II` y su Smith con enteros y verifica
  que `e³ H` (o `det³ H`) es entero. Un proveedor que publica un hessiano con
  denominadores «raros» puede ser refutado con aritmética exacta, no con
  tolerancias. Y si publica sólo `det`, el auditor puede comprobar si el grupo
  crítico es cíclico: cuando no lo es, `det` no es la base honesta.
* **H2** nombra el punto ciego más barato de explotar: un subcomponente interior
  que cuelga de **un solo** terminal es invisible en `L_red`, y lo es **a todo
  orden**, no sólo al primero. El recibo debe publicar esa ambigüedad en vez de
  leer un `L_red` que cierra como si el interior estuviera medido.
* **H3** dice qué pesos son observables a segundo orden y cuáles no: los de
  borde nunca, los de un componente interior que toca dos terminales sí, y los
  de componentes distintos nunca acoplan. El auditor no necesita el grafo
  completo para saber qué mitades de la red son independientes.
* **H5** traduce eso a un número que cabe en el dictamen: `dim invisible =
  |E| − Σ_C |E_C|`, sin construir el hessiano. Es el "cuánto de la red no
  puedo auditar ni con curvatura", y es lo que hay que declarar en vez de
  presentar un `L_red` que cierra como si todo estuviera medido.

La lección operativa es la del corpus: **una frontera que cierra no prueba que el
interior exista**. La H2 es la versión espectral de esa frase, y la H1 la vuelve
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

1. **No prueba la dirección difícil de H2 ni de H3**: las verifica
   exhaustivamente en `n ≤ 4` y en una muestra de `n = 5`. Una prueba general del
   acoplamiento dentro de un componente interior queda abierta.
2. **No encuentra la constante fina del denominador.** `lcm(den H) ≤ e³ ≤ det³`
   y el cubo muestra que ninguna de las dos cotas es exacta (`4` veces de holgura
   con `e³`). El cociente depende de cómo `L_IT` cancela; caracterizarlo es el
   problema abierto más interesante de esta nota.
3. **No prueba que `e` sea la base óptima en general**: prueba la cota y muestra
   casos donde `det` es estrictamente peor. Podría existir una base aún menor
   que `e` en casos con `e = det`.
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
```

`--check` corre el barrido exhaustivo `n ≤ 4`: 392 casos, 3.615 pares, RC 0, con
H1, H2, H3, H4 y H5 más las dos nitideces (estrella `D = 3` y red no cíclica
`D = 4, e = 2`).
`--testigos` imprime las matrices `H_ab(0,0)` de los seis grafos del 46–49.
`--smith` imprime el cubo completo (Smith, Poisson, lcm de `H`) y el censo
muestreado de `n = 5` con las dos bases.
`--n5` muestrea grafos de cinco vértices con pesos enteros aleatorios y semilla
fija.
