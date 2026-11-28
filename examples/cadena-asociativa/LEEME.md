# La cadena: dos actos separados que componen

Esta carpeta es la forma que toma una auditoría **recurrente**. La de al lado
(`../paquete-de-auditoria/`) es un acto solo: un sujeto en tres versiones, dos
tramos y **una** firma. Aquí hay dos actos: `R1` cubre `A -> B`, `R2` cubre
`B -> C`, cada uno emitido y firmado por separado, y el comprador los verifica
en una corrida que además **mide el nodo donde se tocan**.

## Lo que viaja

Nueve archivos, ninguno más: el verificador, los dos tríos firmados y las dos
reglas declaradas.

```
verificar_recibo_externo.py
R1.json  R1.firma  R1.pub          # el acto 1: A -> B, firmado solo
R2.json  R2.firma  R2.pub          # el acto 2: B -> C, firmado solo
regla-A-B.txt  regla-B-C.txt
```

## El comando, y su salida real

```
env -i PATH="$PATH" python3 -B verificar_recibo_externo.py \
    --cadena R1.json,R2.json \
    --clave R1.pub,R2.pub --firma R1.firma,R2.firma \
    --regla regla-A-B.txt --regla regla-B-C.txt
```

```
eslabon | 1 de 2 | A -> B | 1 tramo(s) | cierra
  firma | valida | clave d75a980182b1 | 1205 bytes firmados
  regla | A->B | ata la transformacion a 118d6e090c3d
  tramo | A->B | intacta | 2 filas | 1cf813700b96
  veredicto | intacta | recalculado sobre 1 tramos | sostiene si
eslabon | 2 de 2 | B -> C | 1 tramo(s) | cierra
  firma | valida | clave d75a980182b1 | 1076 bytes firmados
  regla | B->C | ata la transformacion a ed3bc3aaed41
  tramo | B->C | intacta | 3 filas | 5434c3b13584
  veredicto | intacta | recalculado sobre 1 tramos | sostiene si
frontera de cadena | continua | B | 1cf813700b96
cadena | 2 eslabones | 1 enlace(s) | 0 sin medir | veredicto intacta | sostiene si
-> cierra                                                    # RC 0
```

## Por qué son dos eslabones y no un recibo de dos tramos

No es una preferencia de estilo: son dos afirmaciones distintas.

| | un recibo de dos tramos | una cadena de dos recibos |
|---|---|---|
| qué prueba | el sujeto conservó sus bytes entre A, B y C **en un solo acto** | dos actos **separados** componen |
| firmas | una, sobre los dos tramos juntos | una por eslabón, cotejable por separado |
| la frontera | **interior**: el recibo la declara en su campo `frontera` | **entre recibos**: el eslabón no tiene dónde declararla, la mide el verificador |
| qué refuta | un tramo alterado | además, el acto que se saltó |

La fila que importa es la tercera. Un eslabón de un tramo declara
`frontera: None` porque no tiene empalmes interiores, así que el nodo donde dos
recibos se tocan **no existe como campo de ningún recibo**: sólo puede
recalcularse juntándolos. Ese es el trabajo que hace `--cadena`.

## Lo que la composición no cambia

El tramo `A->B` de `R1` es **el mismo objeto** que el primer tramo del recibo
único de al lado, y el `B->C` de `R2` el segundo — mismos digests
(`1cf813700b96`, `5434c3b13584`), mismas filas, mismo veredicto. Componer no
recalcula nada que dependa de cuántos tramos lleve el recibo: por eso
`tests/test_cadena_asociativa.py` compara los dos objetos y falla si dejan de
coincidir. La asociatividad aquí está **medida**, no afirmada.

## Dos falsificadores, y los dos muerden

**El salto omitido.** Dos eslabones que no comparten nodo —`--cadena R1.json,R1.json`—
dan `frontera de cadena | NO ENLAZA | el eslabon 1 acaba en B y el 2 empieza en A`,
`veredicto frontera_rota`, RC 1.

**La autoría por eslabón.** Un byte de `R2.firma` da `veredicto divergente` y
RC 1 **mientras el eslabón 1 sigue cerrando**: cada firma se coteja contra su
propio eslabón, y el fallo nombra cuál cayó.

## Los límites, al pie

- **El recibo no lleva reloj.** La cadena prueba que los dos actos encajan, no
  en qué orden ocurrieron ni cuánto tiempo pasó entre ellos.
- **No cuenta los tramos que un eslabón no declara.** Un eslabón puede declarar
  un tramo y haber corrido dos; la cadena mide el nodo compartido, no el
  trabajo omitido.
- **Es ciega cuando el nombre y los bytes coinciden** pero el nodo se reemplazó
  por otro idéntico: por construcción, es lo mismo.
- **La firma dice quién emitió los bytes**, no que el emisor dijera la verdad ni
  que la cadena mida lo que afirma medir.
- **La semilla de estos eslabones es pública**: `_SEMILLA` de `reemitir.py` es
  el vector de prueba de RFC 8032 §7.1, y viaja en el script porque el paquete
  demuestra la **forma** del acto. En un acto real cada eslabón lo firma quien
  lo emite, la semilla no viaja, y el comprador sólo recibe las claves públicas.

## La cápsula no envejece

`python3 -B examples/cadena-asociativa/reemitir.py` reconstruye los seis
archivos derivados con los mismos bytes —sin reloj, filas en orden canónico y
Ed25519 determinista (RFC 8032 §5.1.6)— y `tests/test_cadena_asociativa.py`
compara byte a byte contra lo commiteado.
