# El paquete de auditoria — la capsula que se verifica sin instalar nada

Un sujeto en tres versiones, un recibo `/2` firmado que ata las tres, y dos
superficies que quedaron fuera de la entrega con su motivo declarado **dentro de
la carga firmada**. El comprador no instala este repositorio, ni `pip`, ni
dependencias: se lleva seis archivos y ejecuta una linea.

## Que hay aqui

| pieza | que es | bytes | sha256 |
|---|---|---|---|
| `v1/ v2/ v3/` | el sujeto: tres versiones de la misma entrega (nueve archivos) | — | — |
| `entrega-A.txt` | los digests de `v1/` | 326 | `6848bfab295f…` |
| `entrega-B.txt` | los digests de `v2/` | 154 | `1cf813700b96…` |
| `entrega-C.txt` | los digests de `v3/` | 230 | `5434c3b13584…` |
| `regla-A-B.txt` | la transformacion declarada de `v1` a `v2` | 108 | `118d6e090c3d…` |
| `regla-B-C.txt` | la transformacion declarada de `v2` a `v3` | 89 | `ed3bc3aaed41…` |
| `recibo.json` | el recibo `/2`: dos tramos, alcance, motivos | 3172 | `f78fa4c11e3b…` |
| `recibo.firma` | Ed25519 sobre los bytes del recibo | 129 | `921e75603cd4…` |
| `recibo.pub` | la clave **publica** del emisor | 65 | `40d359139cfd…` |
| `reemitir.py` | la receta: reconstruye las seis piezas derivadas | — | — |

Los digests completos los imprime `reemitir.py` al correr. La historia que el
sujeto cuenta es la de toda entrega real: en `v1 -> v2` se retira `borradores/` y
un `informe-interno.txt`, y se corrige un precio; en `v2 -> v3` entra un anexo.
Retirar y no declararlo es el fraude mas barato que existe, y es el que el
alcance firmado cierra.

## Los dos comandos

Uno por parte, ninguno de mas.

**El emisor** (dentro de este repositorio, con la semilla que no viaja):

    python3 -B examples/paquete-de-auditoria/reemitir.py --destino /tmp/paquete

**El comprador** (seis archivos en un directorio, `env -i`, Python 3.9 o
posterior, sin red):

    cp examples/verificar_recibo_externo.py examples/paquete-de-auditoria/recibo.* \
       examples/paquete-de-auditoria/regla-*.txt /tmp/auditor/
    cd /tmp/auditor
    python3 -B verificar_recibo_externo.py \
        --recibo recibo.json --firma recibo.firma --clave recibo.pub \
        --regla regla-A-B.txt --regla regla-B-C.txt

Y eso imprime, RC 0:

    firma | valida | clave d75a980182b1 | 2303 bytes firmados
    regla | A->B | ata la transformacion a 118d6e090c3d
    tramo | A->B | intacta | 2 filas | 1cf813700b96
    regla | B->C | ata la transformacion a ed3bc3aaed41
    tramo | B->C | intacta | 3 filas | 5434c3b13584
    veredicto | intacta | recalculado sobre 2 tramos | sostiene si
    alcance | el recibo declara 1 ruta(s) y 1 prefijo(s) excluidos
    alcance | motivos | 2 de 2 exclusiones justificadas | se atribuye, no se mide
    alcance | ruta | informe-interno.txt | ausente | motivo: informe interno, no se entrega
    alcance | prefijo | borradores/ | ausente | motivo: borradores sin publicar
    limite | el verificador comprueba que las paginas encadenadas son las mismas; no que B hiciera su trabajo
    limite | la regla ata 2 tramo(s) a un artefacto declarado fuera; no prueba que B aplicara esa regla
    limite | la firma dice quien emitio estos bytes; no que el emisor dijera la verdad ni que la cadena mida lo que afirma medir
    -> cierra

Las paginas **no viajan**: viajan dentro del recibo, fila por fila, con su digest.
El comprador no tiene que fiarse de un archivo aparte ni de una ruta relativa.

## Que se rompe si alguien miente

Medido sobre el paquete recibido, cambiando un byte del archivo ya firmado
(`tests/test_paquete.py`):

| mutacion | linea que aparece | RC |
|---|---|---|
| un punto al final de un motivo | `firma \| REFUTA` · `-> no cierra` | 1 |
| un caracter del digest de una fila | `tramo \| A->B \| divergente` · `veredicto \| alterado \| declarado intacta \| recalculado divergente` | 1 |
| retirar `--regla` | `-> no cierra` (el recibo ata una regla que nadie aporto) | 1 |

Y el silencio, que es el fraude que no deja rastro: si un intermediario cambia
una ruta excluida o su motivo, la **autoria** se cae aunque la cadena de bytes
siga intacta. Esa separacion es deliberada —el veredicto habla de la cadena, la
firma habla de quien la emitio— y es lo que permite decir cual de las dos cosas
fallo.

## Por que se reproduce

`reemitir.py` no guarda el paquete: lo **deriva**. Las tres paginas salen de
hashear `v1/`, `v2/`, `v3/`; el recibo sale de las paginas y de las dos reglas.
El recibo no lleva reloj, las filas van en orden canonico y Ed25519 es
determinista (RFC 8032 §5.1.6), asi que reemitir produce **los mismos bytes**, no
«otro recibo equivalente». `tests/test_paquete.py::test_p122c` lo comprueba: si
un cambio en el serializador o en la firma mueve el paquete, el fallo nombra la
pieza que se movio en vez de dejar el ejemplo envejecer en verde.

## Limites — lo que este paquete **no** prueba

1. La firma autentica **quien emitio estos bytes**, no que el emisor dijera la
   verdad ni que la cadena mida lo que afirma medir.
2. El verificador comprueba que las paginas encadenadas son las mismas; **no**
   que el nodo intermedio hiciera bien su trabajo. Un `v2` fabricado por quien
   firmo es un `v2` firmado.
3. La regla ata cada tramo a un artefacto declarado fuera, con su digest; **no**
   prueba que la transformacion se aplicara. Prueba que lo que se declaro no
   cambio despues de firmarse.
4. La semilla de `reemitir.py` es el vector publico de RFC 8032 §7.1: sirve para
   demostrar la forma del acto, no para custodiar nada. En un acto real la
   semilla no viaja, y el comprador solo recibe la clave publica.
5. Los motivos de exclusion se **atribuyen**, no se miden: el instrumento
   comprueba que la superficie no esta y que el motivo viaja; no juzga si el
   motivo es bueno.
