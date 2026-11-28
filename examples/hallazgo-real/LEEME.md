# El hallazgo real — una medicion del ODB de este mismo repositorio, sellada

`examples/paquete-de-auditoria/` demuestra la **forma** del acto sobre un sujeto
de entrenamiento (`v1/ v2/ v3/`). Esta capsula demuestra lo mismo sobre un
**sujeto real**: el complemento de `HEAD` en el ODB de `protocol-core`, medido
con `git-complement-audit 1.6.0`, con las tres capas leidas —rutas, blobs fuera
de `HEAD` y objetos que ningun `ref` alcanza— y sellado en un recibo `/2`.

Y es el caso vivo de un defecto que ya esta cerrado: **un recibo de un solo
tramo**. Con dos o mas tramos, el lazo interior degradaba el veredicto en cuanto
dos tramos discrepaban; con un solo tramo no hay frontera interior, asi que un
digest de extremo roto dejaba `veredicto | intacta` junto a `firma | REFUTA`.
P-117 cerro esa contradiccion y esta capsula recorre ese lazo de verdad.

## El hallazgo, con su ventana declarada

Medido el `2026-11-28` sobre `cd98c92b6b37351864cd3929f9e31e5b2846b576`
(`refs=13`, `worktrees=1`, `object-format=sha1`):

| identidad | valor | que dice |
|---|---|---|
| `CLOSURE` | `594 = 107 + 487 + 0` | el ODB se cierra exacto: 107 blobs en `HEAD`, 487 en el complemento, **0 sin cubrir** |
| `HISTORY` | `461 fuera de HEAD · 0 nombrados por fila · 461 leidos` | los 461 se leyeron uno por uno: **`HISTORY_SECRET_RISK=0`** |
| `PARTICION` | `SUELTO=24 · ARBOL_SIN_COMMIT=0 · ARBOL_CON_COMMIT=2 · total=26` | 26 blobs que ningun `ref` alcanza; el proximo `git gc --prune` los borra sin avisar |
| `CLASSES` | `RESIDUE=26 · ORPHAN_SECRET_RISK=0 · HISTORY_SECRET_RISK=0` | nada que rescatar ni rotar |
| `VERDICT` | `RC 0 — no path outside HEAD needs a rescue` | el instrumento no pide accion |

La particion es lo que hace legible el numero: `26` no es una cifra suelta, es
`24 + 0 + 2` con una clase por sumando y un camino medido por clase.

## Que hay aqui

| pieza | que es | bytes | sha256 |
|---|---|---|---|
| `medicion/odb-bruto.txt` | la salida humana del instrumento, verbatim (35 lineas) | 3462 | `a8e2f62fe4fbc877…` |
| `medicion/odb-recibo.json` | el recibo estructurado del mismo acto (schema 1) | 10973 | `1561db31beb69206…` |
| `extraido/closure.txt` | la linea `CLOSURE`, verbatim | 66 | `da69123fe6735f27…` |
| `extraido/history.txt` | la linea `HISTORY`, verbatim | 61 | `a3b4b91d820f46dd…` |
| `extraido/partition.txt` | la linea `PARTICION`, verbatim | 160 | `c13288d33a2fdc90…` |
| `regla-medicion-extraccion.txt` | la transformacion declarada de `medicion/` a `extraido/` | 220 | `898eea233e7a5e34…` |
| `entrega-A.txt` | los digests de `medicion/` | 162 | `fa77ecd6aa1f3509…` |
| `entrega-B.txt` | los digests de `extraido/` | 236 | `32d04b8e20ec07d5…` |
| `recibo.json` | el recibo `/2`: un tramo `A=B` | 1469 | `7f843422d387fb21…` |
| `recibo.firma` | Ed25519 sobre los bytes del recibo | 129 | `4ae2dd894e4ddbfa…` |
| `recibo.pub` | la clave **publica** del emisor | 65 | `40d359139cfd8af4…` |
| `reemitir.py` | la receta: reconstruye las cinco piezas derivadas | — | — |

Los digests completos los imprime `reemitir.py` al correr.

## Los dos comandos

**El emisor** (dentro de este repositorio, con la semilla que no viaja):

    python3 -B examples/hallazgo-real/reemitir.py --destino /tmp/hallazgo

**El comprador** (cinco archivos en un directorio, `env -i`, sin red, sin este
repositorio y sin importar nada de `src/protocol`):

    cp examples/verificar_recibo_externo.py examples/hallazgo-real/recibo.* \
       examples/hallazgo-real/regla-medicion-extraccion.txt /tmp/auditor/
    cd /tmp/auditor
    env -i PATH="$PATH" python3 -B verificar_recibo_externo.py \
        --recibo recibo.json --firma recibo.firma --clave recibo.pub \
        --regla regla-medicion-extraccion.txt

Y eso imprime, RC 0:

    firma | valida | clave d75a980182b1 | 1090 bytes firmados
    regla | A->B | ata la transformacion a 898eea233e7a
    tramo | A->B | intacta | 3 filas | 32d04b8e20ec
    veredicto | intacta | recalculado sobre 1 tramos | sostiene si
    limite | el verificador comprueba que las paginas encadenadas son las mismas; no que B hiciera su trabajo
    limite | la regla ata 1 tramo(s) a un artefacto declarado fuera; no prueba que B aplicara esa regla
    limite | la firma dice quien emitio estos bytes; no que el emisor dijera la verdad ni que la cadena mida lo que afirma medir
    -> cierra

## Que se rompe si alguien miente

Medido sobre el paquete recibido (y reproducido por `tests/test_paquete.py`):

| mutacion | que aparece | RC |
|---|---|---|
| un digito hex de `digest_origen` dentro del `recibo.json` ya firmado | `firma | REFUTA` · `tramo | A->B | digest de origen alterado` · `veredicto | alterado` | 1 |
| un digito hex del digest de una fila de destino | `firma | REFUTA` · `tramo | A->B | digest de destino alterado` · `veredicto | alterado` | 1 |
| un byte de `medicion/` y **reemitir** | otro `recibo.json`, valido y firmado: **no es una mutacion, es otra medicion** | 0 |

Las dos primeras filas son el defecto que P-117 cerro, medido: en un recibo de
**un solo tramo** no hay frontera interior que degrade nada, asi que la etiqueta
salia `intacta` junto a `firma | REFUTA`. Hoy el veredicto se degrada **porque
`fallos > 0`**, no porque dos tramos discrepen. La tercera fila declara el limite
del acto: la firma distingue «editado despues de firmar» de «firmado ahora»; no
distingue «firmado con una mentira».

## Los limites, declarados y no escondidos

1. **Los 26 objetos no viajan.** Un `git clone` no trae objetos que ningun `ref`
   alcanza: el recuento `26 · 388782 B` solo lo reproduce quien mida **el mismo
   ODB local**. Una tercera parte puede reproducir `CLOSURE` sobre los blobs
   alcanzables, y `HISTORY` mientras los 13 `ref` no se muevan. La fila `26` es
   `NO_MEDIDO` para un tercero, no un cero.
2. **La medicion caduca.** El sujeto es `cd98c92`, con 13 `ref` de ese dia. El
   archivo de medicion queda congelado y fechado; volver a medir hoy dara otra
   fila. Lo que la capsula prueba no es «esto es cierto hoy»: es «esto se midio
   asi, en esta ventana, y nadie lo cambio despues».
3. **`HISTORY_SECRET_RISK=0` es del instrumento, no del mundo.** Dice que 461
   blobs leidos no casan con los patrones que `git-complement-audit 1.6.0`
   conoce. Un secreto con otra forma no aparece: el cero es del detector, y el
   detector se declara (`version 1.6.0`, schema 1).
4. **La firma autentica autoria, no verdad.** Dice quien emitio estos bytes. No
   dice que el emisor midiera lo que afirma medir, ni que la medicion sea la
   correcta. Es el mismo limite que imprime el verificador en su tercera linea
   `limite |`.
