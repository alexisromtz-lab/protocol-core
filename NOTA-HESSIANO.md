# Nota del hessiano — integralidad, planitud y soporte

> **Nota, no anillo.** Vive en una rama aparte y no toca `COMPOSICION.md`,
> `src/protocol/composicion.py` ni los digests de los anillos 5–49. Complementa
> [`examples/ensayo_anillo50.py`](examples/ensayo_anillo50.py) —el ensayo de la
> otra pestaña, que ocupa 50a/50b/50c con Poisson, Green y el principio del
> máximo— y **no propone numeración nueva**. Aquí sólo se cierran tres cosas que
> ese ensayo mide pero no demuestra.

El anillo 46 midió la curvatura hiperdual `H` de la reducción de Kron; el 49 la
usó para separar la estrella del `Δ`, que comparten `L_red`, `P` y `K_f`. Quedaron
tres preguntas abiertas, y una de ellas —«una arista puente no curva, una de
ciclo sí»— resulta **falsa**:

| lectura | pregunta | respuesta |
|---|---|---|
| **H1** | ¿qué denominadores puede tener `H`? | `(det L_II)³ · H_ab ∈ ℤ`, y el exponente 3 es el menor |
| **H2** | ¿cuándo es `H ≡ 0`? | exactamente cuando ningún componente interior toca dos terminales |
| **H3** | ¿qué pares de aristas acoplan curvatura? | los pares activos del **mismo componente interior**; ni puente ni ciclo deciden |

El ensayo de la otra pestaña ya cuenta, en su bloque «47a», cuántas componentes
alcanzan exponente 1, 2 o 3 y observa que «el 3 se alcanza, pero no es el único
exponente posible». Esta nota demuestra que **3 siempre basta y a veces es
necesario**, y añade las dos leyes estructurales que el conteo no ve.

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

El barrido exhaustivo `n ≤ 4` (392 pares grafo/terminales, pesos unitarios)
encuentra `k ≤ 3` en todos los casos y `k = 3` en 104; con pesos enteros
aleatorios de semilla fija sobre `n ≤ 5` no aparece ningún primo del denominador
que falte en `D` ni un exponente mayor que 3. La distribución de exponentes
mínimos en `n ≤ 4` es `{0: 126, 2: 162, 3: 104}` — `k = 1` no ocurre porque si
`D` divide al denominador, ya divide al cuadrado. Eso explica por qué el ensayo
de la otra pestaña, que busca 1, 2 o 3, encuentra el 3 y aun así necesita un
fallback: el techo es 3, no 4.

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

## 4 · Cómo se integraría al anillo 50

El ensayo de la otra pestaña ya ocupa 50a (Poisson), 50b (Green) y 50c (máximo y
energía). Estas tres lecturas podrían entrar como **50d, 50e y 50f** —o como nota
«47a» si se prefiere no tocar la numeración del 50—, en cascada estricta como
47–49:

1. `integralidad_hessiana` (H1): exige `curvatura_hiperdual`; publica
   `det_L_II`, `exponente_denominador`, `hessiano_entero` (los numeradores
   `D³ H_ab`) y `testigos_nitidez`.
2. `planitud_estructural` (H2): exige H1; publica `componentes_interiores`
   (con su número de terminales), `planitud` y `aristas_invisibles`.
3. `soporte_hessiano` (H3): exige H2; publica la matriz de soporte, la partición
   por componente y `dicotomia_puente_ciclo = false` con los dos contraejemplos
   citados.

Falsadores propuestos, con el estilo del corpus (numeración provisional):

| regla | falsador |
|---|---|
| `D³ H_ab` entero en los seis testigos y en `n ≤ 5` | P-H1a |
| `D² H` no entero en la estrella unitaria (nitidez) | P-H1b |
| `H ≡ 0` ⇔ todo componente interior toca `≤ 1` terminal | P-H2a |
| el apéndice es plano y el camino oculto no | P-H2b |
| el soporte es por componente interior, no por puente/ciclo | P-H3a |
| `Δ` (tres ciclos) es plano y `mezcla_b` sólo curva en dos aristas | P-H3b |
| la cascada H1 → H2 → H3 es estricta | P-H3c |
| sin banderas el anillo 49 conserva su digest byte a byte | P-H3d |
| cada campo mutado refuta aun rehasheado | P-H3e |
| el verificador autónomo recalcula las tres lecturas sin `protocol` | P-H3f |

El requisito de no regresión es el mismo de siempre: sin las tres banderas no se
emite ningún campo nuevo y `f5b87ee5…` (el 49 con las dieciocho encendidas) sigue
siendo el digest del flujo previo. La red de cuatro módulos tendría que volver a
firmar con las banderas añadidas.

## 5 · Por qué le importa a un tercero

El resultado no es sólo estético. En una conciliación B2B el cliente suele ver
sólo el borde: capacidades efectivas entre terminales, no el inventario interior.
Las tres lecturas dicen exactamente qué puede y qué no puede auditar con esos
datos:

* **H1** convierte el hessiano en un certificado comprobable sin coma flotante:
  el tercero recalcula `D = det L_II` con enteros y verifica que `D³ H` es
  entero. Un proveedor que publica un hessiano con denominadores «raros» puede
  ser refutado con aritmética exacta, no con tolerancias.
* **H2** nombra el punto ciego más barato de explotar: un subcomponente interior
  que cuelga de **un solo** terminal es invisible en `L_red`, y lo es **a todo
  orden**, no sólo al primero. El recibo debe publicar esa ambigüedad en vez de
  leer un `L_red` que cierra como si el interior estuviera medido.
* **H3** dice qué pesos son observables a segundo orden y cuáles no: los de
  borde nunca, los de un componente interior que toca dos terminales sí, y los
  de componentes distintos nunca acoplan. El auditor no necesita el grafo
  completo para saber qué mitades de la red son independientes.

La lección operativa es la del corpus: **una frontera que cierra no prueba que el
interior exista**. La H2 es la versión espectral de esa frase, y la H1 la vuelve
barata de comprobar.

## 6 · Lo que esta nota no hace

1. **No prueba la dirección difícil de H2 ni de H3**: las verifica
   exhaustivamente en `n ≤ 4` y en una muestra de `n = 5`. Una prueba general del
   acoplamiento dentro de un componente interior queda abierta.
2. **No publica `H` completo en el recibo**: publica el determinante, el
   exponente y el soporte; el hessiano entrada a entrada sigue siendo `O(m² s²)`
   y no se serializa.
3. **No decide si el interior existió**: el soporte dice qué pesos acoplan
   curvatura en el punto declarado, no qué grafo produjo el borde. La fibra del
   45–49 sigue sin reconstruirse.
4. **No usa `float` en ninguna parte**, pero tampoco pretende que el barrido sea
   la prueba: es un falsador, y un solo caso con `k > 3` o con un par de soporte
   mal clasificado lo refutaría.
5. **No reemplaza el ensayo 50**: Poisson, Green y el principio del máximo miden
   objetos distintos (potencial interior, resistencias contraídas, reparto de
   energía). Esta nota sólo cierra la parte del hessiano.

## 7 · Reproducir

```
python3 -B examples/nota-hessiano/integralidad_hessiana.py --check
python3 -B examples/nota-hessiano/integralidad_hessiana.py --testigos
python3 -B examples/nota-hessiano/integralidad_hessiana.py --n5 40
```

`--check` corre el barrido exhaustivo `n ≤ 4`: 392 casos, 3.615 pares, RC 0.
`--testigos` imprime las matrices `H_ab(0,0)` de los seis grafos del 46–49.
`--n5` muestrea grafos de cinco vértices con pesos enteros aleatorios y semilla
fija.
