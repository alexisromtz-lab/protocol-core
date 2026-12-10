# Composición de recibos — `R_AB ∘ R_BC`

Un recibo prueba que lo que salió de A es lo que se leyó en B. Una cadena de
nodos —exportación → worker de conciliación → auditor— no se documenta con dos
recibos sueltos: se documenta con **uno compuesto**, y ese objeto tiene reglas
propias. Este documento las fija. El código vive en
[`src/protocol/composicion.py`](src/protocol/composicion.py); los falsadores, en
[`tests/test_composicion.py`](tests/test_composicion.py).

## 0. Qué certifica el recibo compuesto

> El nodo que entregó a C es **el mismo objeto** que salió de A, salvo lo que el
> recibo declara opaco.

Eso es todo. Un recibo compuesto **no** certifica que B hiciera bien su trabajo,
ni que la transformación fuera la acordada, ni que el resultado sea correcto:
certifica **continuidad de bytes a través de saltos**, tramo a tramo, con la
cuenta de lo que no se pudo ver. Un auditor que lea un `-> intacta` como «los
datos son buenos» está leyendo un recibo de integridad como si fuera un recibo
de corrección; son objetos distintos y este sólo es el primero.

## 1. El orden no se inventa: se importa

Componer es tomar el **peor** de los tramos, y «peor» exige un orden total. Ese
orden ya estaba publicado en [`UBICACION.md`](UBICACION.md) §4 para el veredicto
de un acto, y el recibo compuesto lo **importa** en vez de inventar el suyo:

| rango | veredicto | ¿la afirmación se sostiene? |
|---|---|---|
| 0 | `INTACTA` | sí |
| 1 | `REUBICADA` | sí |
| 2 | `NO_MEDIDA` | no se sabe |
| 3 | `INTERCAMBIADA` | no |
| 4 | `SUPLANTADA` | no |
| 5 | `DIVERGENTE` | no |
| 6 | `FRONTERA_ROTA` | no — y además invalida la cadena |

`SOSTIENEN = (INTACTA, REUBICADA)` es la misma pareja que da RC 0 en el acto
simple, y por la misma razón: son los dos únicos casos en que la afirmación
—«estos bytes en estas rutas»— se sostiene.

**Dos fuentes de verdad para un orden total divergen en la primera edición.** El
falsador P-79a no comprueba que el orden sea razonable: comprueba que sea **el
mismo** que el de `UBICACION.md`. Si alguien inserta un veredicto allí y no aquí
—o al revés—, P-79a falla, y no hay forma de que el compuesto y el simple
discrepen en silencio sobre qué es peor.

`FRONTERA_ROTA` no existe en un recibo simple porque un acto simple no tiene
empalmes. Va **por encima** de `DIVERGENTE`: `DIVERGENTE` dice que un tramo
cambió; `FRONTERA_ROTA` dice que los dos tramos no hablan del mismo objeto, y con
eso no hay cadena que componer. Un `divergente` dentro de una cadena rota es un
detalle de un tramo que ya no pertenece al camino.

## 2. El tramo

Un `Tramo` es un salto `origen -> destino` con el veredicto de ese salto y las
dos páginas que lo sostienen. Sus digests **se recalculan del contenido**, nunca
se aceptan de quien lo construye: un tramo que declara un digest que sus filas
no producen no es un tramo con un dato raro, es un tramo falso.

La excepción es `sha256_regla`, y va declarada como excepción: no es un digest
del contenido del tramo, sino el de un artefacto que vive **fuera** del testigo
—la especificación de la transformación—. Por eso es una *entrada* y se acepta
de quien declara, con una obligación que la vuelve falsable: el verificador
exige el artefacto y lo hashea él mismo (§6). Un `sha256_regla` que nadie
coteja sería otro número que se cree medida.

`es_identidad` es un tramo sin filas ni testigos cuyo origen y destino
coinciden: el neutro.

## 3. La frontera: tres estados, no dos

El empalme entre `R_AB` y `R_BC` es el nodo B. Comparar lo que A dejó con lo que
B leyó da tres resultados, y **los tres son distintos**:

| estado | condición | qué se publica |
|---|---|---|
| cerrada | ambos digests presentes e iguales | nada; la cadena sigue |
| `frontera_rota` | ambos presentes y distintos | los dos digests, con nombre de tramo |
| `frontera_vacua` | falta la página de un lado | `frontera \| sin medir` |

Fundir la tercera con la primera es un **falso verde**: no haber leído la página
de B no es que B coincida con A. Fundirla con la segunda es afirmar un cambio
que nadie midió. La página ausente es `no_medida`, y `no_medida` no se lee como
cero — la misma regla que en `UBICACION.md` §4 para el acto que no pudo mirar.

## 4. `componer` es un monoide, y el neutro no deja basura

`componer(izq, der)` devuelve el recibo compuesto:

- **veredicto** = el mayor rango de `{izq, der, frontera}`, con `FRONTERA_ROTA`
  si el empalme no cierra;
- **cadena** = la traza de digests de extremo a extremo
  (`A -d1-> B -d2-> C`), que es la huella de *qué objeto* viajó, no de *quién* lo
  tocó;
- **testigos** = los de ambos recibos, sin deduplicar por consulta: dos testigos
  de la misma clave en páginas distintas son dos hechos, no uno repetido.

**Identidad** (P-80): `R_AB ∘ Id_B = R_AB` y `Id_A ∘ R_AB = R_AB`, comparando
veredicto, cadena y testigos. El neutro **se absorbe**, no se acumula: un tramo
de identidad que sobreviviera en el compuesto haría crecer la cadena con saltos
que no existieron y la traza de digests dejaría de leerse.

Un tramo de identidad **enfermo** —`B -> B` con `no_medida`, es decir, ni
siquiera se pudo mirar el nodo contra sí mismo— no se absorbe (P-80c): el neutro
es el que certifica que no hubo cambio, y uno que no certifica nada no es
neutro, es un hueco con forma de neutro.

**Asociatividad** (P-81): `(R_AB ∘ R_BC) ∘ R_CD = R_AB ∘ (R_BC ∘ R_CD)` en
veredicto y en cadena. Es la propiedad que permite **no guardar los
intermedios**: quien tenga la cadena y los testigos puede recomponer el extremo
a extremo sin pedirle a nadie los recibos parciales. Sin asociatividad, el mismo
camino daría dos certificados según cómo se agrupara, y un certificado que
depende del orden de las operaciones no es un certificado: es un cálculo.

## 5. La ausencia en tránsito: tres estados

Una ausencia probada con testigo de vecinos (ver [`AUSENCIA.md`](AUSENCIA.md))
sobre la página de A es cierta **de A** para siempre. Que siga siendo cierta del
extremo de la cadena es otra pregunta, y tiene tres respuestas:

| línea | condición | qué afirma |
|---|---|---|
| `ausencia vigente` | la página final es la que prueba el testigo **y** la cadena sostiene | la ausencia viajó |
| `ausencia sin transito` | la página final es la que prueba el testigo, pero la cadena no sostiene | nada: falta el camino |
| `ausencia historica` | el testigo se probó contra otra página | fue cierta en su nodo |

La tercera fila es la que casi nadie publica y la que hace auditable el conjunto:
el testigo **no envejeció** —los bytes que lo probaron son los mismos— pero la
página contra la que se probó ya no es la que llega. Se conserva y se nombra.

La segunda es la que impide el atajo más tentador: con la frontera rota, C puede
perfectamente leer una página cuyo digest coincide con el de A —porque C releyó el
origen— y entonces el testigo encaja por digest y la cadena no une los extremos.
Dos hechos verdaderos por separado y una conclusión falsa («esta cita nunca
estuvo en el registro de A→C»). P-82f lo fija: mismo digest, `FRONTERA_ROTA`,
cero vigentes.

## 6. El verificador externo

[`examples/verificar_recibo_externo.py`](examples/verificar_recibo_externo.py)
recomputa un recibo —simple o compuesto— **sin importar `protocol`**: vuelve a
hashear el manifiesto, revalida el orden canónico, recalcula los vecinos, revisa
la cadena de fronteras y compara el veredicto publicado con el que sale de los
datos. Cero dependencias fuera de la biblioteca estándar.

Un verificador que importa el generador no verifica: **reproduce**. La
diferencia es la que separa «confío en ti» de «puedo comprobarlo», y es la única
razón por la que el recibo sirve frente a un tercero. P-84e lo comprueba
estructuralmente: el verificador no menciona `protocol` ni en un import ni en un
comentario.

Su límite va impreso en cada corrida, no en la letra pequeña:
`limite | el verificador comprueba que las paginas encadenadas son las mismas; no que B hiciera su trabajo`.

### La regla: de continuidad a autoría

Un recibo `/1` certifica que los bytes viajaron. No certifica **con qué regla**
los transformaron: una cadena de páginas inventadas, internamente consistente,
cierra `intacta` con RC 0 — y con razón, porque cada digest es función de bytes
que escribió el mismo que construyó la cadena. `intacta` significa entonces
«los bytes que digo son los bytes que digo», que es una tautología con firma.

`recibo-de-composicion/2` añade `sha256_regla` por tramo, y el tercero aporta el
artefacto:

```bash
python3 examples/verificar_recibo_externo.py recibo.json --regla ab.md --regla bc.md
```

Una regla por salto, en orden. El verificador **hashea el archivo que recibe** y
lo compara con lo declarado (`REGLA_NO_COINCIDE`). Regla declarada sin artefacto
⇒ `REGLA_NO_APORTADA`; exigencia pedida sobre un `/1` (`--exigir-regla`) ⇒
`REGLA_NO_DECLARADA`. Un `/2` exige la regla **por construcción**: el formato es
el contrato, no una bandera que alguien pueda olvidar pasar.

**No se añade `sha256_entrada`,** aunque el nombre lo pida. La entrada de B ya
está medida: `verificar()` rehashea las filas de B y `_cruce()` compara ese
digest recalculado con la salida de A (§3). Un `sha256_entrada` declarado sería
la copia débil de una cantidad ya medida —dos fuentes para una arista—, y la
misma disciplina que derivó `--saltos` de `--paginas` en el verificador de
conservación es la que se aplica aquí.

El límite nuevo se imprime junto al viejo: la regla **ata** el tramo a un
artefacto declarado fuera; no prueba que B aplicara esa regla.

### La firma: de la continuidad de bytes a la autoría del documento

El anillo 8 añade Ed25519 en biblioteca estándar, sin dependencias nuevas:

```bash
python3 examples/firmar_recibo.py --recibo recibo.json --semilla <archivo>   # emisor
python3 examples/verificar_recibo_externo.py recibo.json --regla ab.md --regla bc.md \
    --clave recibo.json.pub --firma recibo.json.firma                          # auditor
```

**Se firma al lado, nunca dentro.** Una firma incluida en el JSON que firma no
puede cubrirse a sí misma; excluirla exigiría una segunda regla —«todo menos
esta llave»— con su propio agujero. Separada, los bytes firmados son el recibo
entero.

**Los bytes firmados son `recibo-de-composicion/2\n` + canon.** El dominio lleva
la versión, así que un `/3` no puede reutilizar los bytes de un `/2`. El canon
—NFC, llaves ordenadas, sin espacios, sin `float`— es el que se firma, no una
proyección del recibo: por eso la firma cubre **también las llaves que ningún
verificador conoce**, que es exactamente el hueco que dejan los chequeos de
campo (P-110d).

**Sólo se firma `/2`.** Un `/1` no tiene regla externa que atar, así que
firmarlo sería autenticar una cadena que el propio emisor pudo fabricar: se
rechaza con RC ≠ 0 antes de producir firma (`FIRMA_NO_FIRMABLE`).

El cotejo se **reescribe** dentro del verificador externo en vez de importarlo:
P-84e prohíbe la mención de `protocol` en ese archivo. Dos copias divergen
solas, así que P-110a las ata a los cinco vectores oficiales de RFC 8032 §7.1
guardados en [`tests/fixtures/rfc8032.json`](tests/fixtures/rfc8032.json).

La firma **no** entra en el canon ni en ningún digest del recibo: no cambia el
veredicto de composición, sólo añade una línea que dice quién emitió esos
bytes. Un recibo firmado y uno sin firmar componen igual.

### El acto del emisor: dos páginas por tramo

La cadena quedaba abierta del lado del cliente: `componer()` no tenía CLI y el
único recibo que se podía emitir era el de juguete de `--demo`. Lo cierra
[`examples/emitir_recibo.py`](examples/emitir_recibo.py), que pliega los tramos
declarados y escribe el JSON que el verificador externo ya sabe leer:

```bash
python3 -B examples/emitir_recibo.py \
    --tramo A=B --paginas agenda-A.txt,agenda-B.txt \
    --tramo B=C --paginas agenda-B.txt,agenda-C.txt \
    --regla regla-AB.md --regla regla-BC.md \
    --salida recibo.json
```

**Dos páginas por tramo, no una por nodo.** Con una sola página por nodo la
frontera cierra por construcción: `B` no puede cambiar entre `A -> B` y `B -> C`
porque sólo hay un `B`. Un acto así siempre diría `cierra` y no mediría nada.
Con dos, la frontera que no cierra es expresable —el emisor sale con RC 1, el
recibo lo declara en `frontera` y el tercero lo rechaza.

El emisor **no** se auto-verifica: usa `componer`, que es el que mide las
fronteras, y su `a_dict()` es el del núcleo, sin campos inventados. Si emitiera
una forma que su propio auditor no entiende, el defecto no sería del cliente.
Sin `--regla` el recibo es `/1`, y lo dice antes de que el cliente descubra que
[`examples/firmar_recibo.py`](examples/firmar_recibo.py) se niega a firmarlo.

**Dos comandos, y ninguno más.** Vender esto tiene dos partes —el emisor produce
el recibo firmado, el auditor lo abre— así que `--semilla` vive en el emisor: sin
ella el cliente aprendería dos sintaxis y ejecutaría tres pasos para un acto.

```bash
# emisor: pliega, escribe y firma
python3 -B examples/emitir_recibo.py --tramo MASTER=ENTREGA \
    --paginas p-master.txt,p-entrega.txt --regla masterizacion.md \
    --salida R.json --semilla semilla.hex
# auditor: otro directorio, sin entorno, sin este repositorio
env -i python3 -B verificar_recibo_externo.py --recibo R.json \
    --regla masterizacion.md --clave R.pub --firma R.firma
```

La firma **no** se reimplementa en el emisor: se delega en `firmar_recibo.py`,
dueño único de esa regla —incluida la de no reescribir en silencio una clave ya
publicada—, porque dos copias divergen y la que envejece es la que firma. Se
firma el archivo **ya escrito**, releído del disco: la firma cubre los bytes que
el tercero va a leer. Y se firma también el recibo que no sostiene: un acto
fallido necesita autor, y su veredicto viaja dentro del archivo.

**Una fila basta**, y ése es el ancho del catálogo: un `.mp4`, un `.pdf` o un
build son entregables de una fila. Medido el 28-Nov-2026 sobre
`reel-euclides-720x1280.mp4`: el `sha256` que publica el recibo de entrega de la
fábrica de video (`335c0b2c8e12…`) coincide con el del archivo en disco
(29 148 529 bytes), y ese digest entra como una fila de la página que la cadena
firmada cubre. Del lado del auditor no se instala nada: dos scripts, cero
paquetes, cero árbol.

### La pregunta de conjunto: `--ausente-prefijo`

**Una ruta y un prefijo son dos enunciados, no dos sintaxis de lo mismo.** La
página declara rutas; «`.env` no viaja» es una pregunta sobre una fila, y «de
`node_modules/` no cuelga nada» es una pregunta sobre un **conjunto**. Quien
compra una auditoría pregunta primero la segunda. Contestarla con la búsqueda de
vecinos de una ruta contesta otra cosa: `node_modules.bak` cuelga del prefijo y
no es la fila `node_modules`.

El álgebra se importa de donde ya estaba —`consultar_prefijo`,
`verificar_prefijo` y su testigo propio en
[`src/protocol/ausencia.py`](src/protocol/ausencia.py)— y no se copia: un
`TestigoDePrefijo` no es un `Testigo`, porque uno mide el hueco entre dos filas y
el otro el **vecino de una cota inferior**. Darles un solo objeto sería hacer que
el mismo testigo respondiera por dos sujetos.

```bash
python3 -B examples/verificar_recibo_externo.py --recibo R.json \
    --ausente-prefijo node_modules/     # 0 ninguna fila cuelga · 1 cuelga · 3 no se pudo medir
```

**La barra final no es cosmética.** `node_modules/` excluye la entrada
`node_modules`; `node_modules` es un prefijo de bytes y también cubre
`node_modules.bak`. Las dos respuestas son ciertas y el acto publica en cuál
decidió, porque elegir por el cliente es el falso verde de siempre.

**Y la respuesta negativa decide el código.** `presente` —la respuesta contraria
a la que se pidió— sale con RC 1: la compuerta de exclusión no puede cerrar
justo cuando la ruta viaja. Medido el 2026-11-25 sobre el verificador anterior:
`--ausente src/app.py` imprimía `presente` y el acto cerraba con **RC 0**, de
modo que una compuerta de CI construida sobre esa línea fallaba abierta en el
único caso que importa. `no_medida` tiene su propio `3`, que es el `NO_MEDIDO` de
la escalera de `UBICACION.md` §6.2: no poder medir no es haber refutado, y
gastar el mismo número en dos estados distintos obliga al cliente a adivinar.

### El alcance viaja dentro: la exclusión deja de ser una pregunta que se olvida

**Una pregunta pasada por CLI vive en la línea de órdenes de quien la escribe.**
Si el cliente no la pasa, el verde no dice «no hay nada excluido»: dice «nadie
preguntó», y las dos frases se leen igual en el registro. El emisor escribe, con
`--excluir-ruta` y `--excluir-prefijo`, un bloque `alcance` **dentro** de la carga
firmada; el auditor lo contesta **entero** —todas las preguntas declaradas, sobre
la página final— sin que nadie las repita.

```bash
python3 -B examples/emitir_recibo.py --tramo A=B --paginas A.txt,B.txt \
    --regla R-AB.txt --excluir-ruta cita-99.tsv --excluir-prefijo node_modules/ \
    --semilla semilla.hex --salida R.json
python3 -B examples/verificar_recibo_externo.py --recibo R.json --regla R-AB.txt \
    --clave R.pub --firma R.firma      # autoria + alcance + hallazgos, en un acto
```

**Lo que autentica el bloque no es un digest del bloque.** `sha256_alcance` sería
un número derivado de la lista que nunca puede contradecirla —la misma
autorreferencia que se rechazó para `sha256_entrada`—; lo que lo autentica es la
firma Ed25519 sobre el canon entero, que ya cubre **hasta las llaves que el
verificador no conoce**. Medido el 2026-11-27: inyectar o alterar el bloque en un
recibo firmado devuelve `firma | REFUTA` (RC 1) sin que ninguna otra comprobación
lo note.

**La lista se lee como conjunto.** El bloque se deduplica y se ordena por bytes
antes de firmarse, de modo que los mismos elementos producen los mismos bytes y
la misma firma con independencia del orden en que se teclearon (P-115c). Al
auditar se lee igual: una lista desordenada o repetida no se rechaza, se
resuelve; el veredicto no depende de la representación.

**El pasado no se rompe.** Un recibo `/2` anterior al bloque no lo declara y
cierra igual (P-115e): no se le exige lo que no prometió. Una llave ajena dentro
de `alcance` **no se ignora** —una marca declarada que nadie mide es una
afirmación sin lector— y sale con RC 2. Una página final con huecos devuelve
`3`, el mismo `NO_MEDIDO` de la pregunta suelta, y el emisor lo devuelve también
en vez de salir en cero sobre algo que no midió (P-115f).

### El motivo: se atribuye, no se mide

**Una exclusión sin razón escrita sigue siendo una exclusión anónima.** El bloque
`alcance` admite una tercera llave `motivos`, un mapa `ruta → texto` que el
emisor teclea con `--motivo TEXTO` **inmediatamente después** de la exclusión
que justifica:

```bash
python3 -B examples/emitir_recibo.py --tramo A=B --paginas A.txt,B.txt \
    --regla R-AB.txt \
    --excluir-ruta cita-99.tsv --motivo "fuera del contrato" \
    --excluir-prefijo node_modules/ --motivo "no es entregable" \
    --semilla semilla.hex --salida R.json
```

**Cuando `motivos` está, es total o no es.** El bloque tiene que ser una
**biyección** entre lo excluido y lo justificado: ni una exclusión sin motivo
—media lista de razones no es un `/2` antiguo, es un recibo que finge haberse
justificado, y sale con RC 2— ni un motivo sin sujeto, que sería una segunda
lista de la verdad creada por la puerta de atrás. Sin `motivos`, el bloque queda
**byte a byte** como lo emitía `main`, de modo que los recibos ya entregados
siguen cerrando y el auditor publica `motivos no declarados` en vez de un `0`
que nadie midió (P-116g).

**No hay digest del motivo, y no hace falta.** Lo cubre la misma firma que cubre
el resto del canon: medido el 2026-11-27, cambiar un punto final en el texto de
una justificación devuelve `firma | REFUTA` (RC 1) con todas las demás
comprobaciones intactas (P-116b). Lo que la firma compra aquí es
**imputación**: ata el texto a la clave que lo emitió. **No compra verdad** —un
motivo firmado puede ser falso—, y por eso el motivo **se imprime junto al
veredicto y no lo sustituye**: una ruta excluida que aparece en la página final
sale con RC 1 y con su motivo al lado, sin absolución (P-116c).

### El veredicto es monótono: `intacta` no sobrevive a un digest que no recalculó

**Un recibo se declaraba `intacta` mientras el verificador no había podido
recalcular una de sus puntas.** El agregado se tomaba como el máximo de los
veredictos **escritos** en cada tramo, y un byte cambiado en el digest subía el
contador de fallos —de ahí el `firma | REFUTA` y el RC 1— sin degradar la
etiqueta. La contradicción se leía en la misma pantalla: `veredicto | intacta`
al lado de `-> no cierra`. En un recibo de **un solo tramo** el agujero era
total: no hay frontera interior que se rompa, así que no había nada más que
pudiera bajar la etiqueta.

La regla que lo cierra es un invariante, no un parche: **el veredicto no puede
imprimir `intacta` si algún recálculo de extremo falló, con uno o con `k`
tramos.** Cada tramo produce ahora un veredicto **efectivo** —el declarado,
degradado a `divergente` si su digest de origen o de destino no recalculó, a
`frontera_rota` si la frontera previa no cierra, a `no_medida` si le falta la
página— y el agregado se toma sobre los efectivos, nunca sobre los escritos.
Lo que ya estaba medido no se degrada: un recibo sano sale **byte a byte** como
salía (§8, P-117a). Y `verificar()` devuelve el veredicto **concluido**, de modo
que quien encadene recibos no tenga a mano la etiqueta del firmante para
heredarla (P-118f).

### La cadena de entregas: `--cadena R1.json,R2.json[,R3.json …]`

Componer es asociativo a `n` saltos; **auditar una cadena de entregas, también.**
Una entrega real no es un salto: es una sucesión —`v1 → v2`, después
`v2 → v3`— y cada eslabón es un recibo completo, emitido y firmado por
separado. El verificador los recibe juntos y contesta las dos preguntas en una
sola corrida:

```bash
# el emisor: un recibo por salto, compartiendo el archivo del nodo comun
python3 -B examples/emitir_recibo.py --tramo A=B --paginas A.txt,B.txt \
    --regla R-AB.txt --semilla semilla.hex --salida R1.json
python3 -B examples/emitir_recibo.py --tramo B=C --paginas B.txt,C.txt \
    --regla R-BC.txt --semilla semilla.hex --salida R2.json

# el auditor: los dos eslabones y el enlace, en un comando, sin este repositorio
env -i python3 -B verificar_recibo_externo.py --cadena R1.json,R2.json \
    --regla R-AB.txt --regla R-BC.txt \
    --clave R1.pub,R2.pub --firma R1.firma,R2.firma
```

**Cada eslabón se audita entero** —regla, firma, testigos, alcance, motivos— con
la misma función que audita un recibo suelto: la cadena **no re-mide tramos ni
hereda veredictos**, porque un eslabón intacto no absuelve al anterior. Lo que
la cadena añade es el **enlace**: el último nodo de un eslabón contra el primero
del siguiente, con los digests **recalculados** de las páginas, nunca los
declarados —comparar dos afirmaciones que el mismo firmante escribe en los dos
archivos es la versión débil de lo que ya se puede recalcular.

Un enlace tiene cuatro salidas y no dos, porque *no poder medir* no es *haber
refutado* (§5):

| salida | qué pasó | RC |
|---|---|---|
| `frontera de cadena \| continua` | los dos extremos existen y son el mismo digest | 0 |
| `frontera de cadena \| ROTA` | los dos extremos existen y discrepan | 1 |
| `frontera de cadena \| NO ENLAZA` | el eslabón acaba en `B` y el siguiente empieza en `Z` | 1 |
| `frontera de cadena \| sin medir` | a un extremo le falta la página | 3 |

`NO ENLAZA` es donde el auditor y el emisor se separan a propósito:
[`componer()`](#4-componer-es-un-monoide-y-el-neutro-no-deja-basura) **se niega**
a construir una cadena con etiquetas distintas (`ContratoViolado`); el auditor
**la juzga** y la refuta. El emisor no puede emitirla; el comprador sí puede
comprarla mal, y para eso está el verificador. El RC de la cadena es el peor de
sus partes con el orden `1 > 3 > 0`: un enlace roto no se compensa con dos
eslabones sanos.

**No cuesta criptografía nueva ni esquema `/3`.** Cada eslabón conserva su firma
Ed25519 y su bloque `alcance` intactos; el enlace no se firma porque no hace
falta: los dos lados ya están firmados, y el enlace es una igualdad entre dos
digests que el auditor recalcula. **El emisor no cambia**: una cadena es el
mismo pliegue emitido salto a salto, y el nodo compartido es el mismo archivo,
así que su digest coincide por construcción.

**El punto ciego de la frontera, acotado en vez de confesado.** El enlace se
decide sobre **nombre y bytes**, y las dos condiciones acotan lo que se le
escapa. Renombrar no lava: un eslabón que se declara `B → C` pero arranca en la
página de `C` sigue saliendo `ROTA`, porque los digests recalculados discrepan
aunque la etiqueta encaje (P-119a). Y los nombres que discrepan se publican
`NO ENLAZA` aunque la página sea la misma (P-119b, primera mitad). Queda sin
medir un solo caso: **la misma página y el mismo nombre**. Ahí los dos nodos
son el mismo objeto, y el único testigo del nombre es el emisor; ninguna
medición sobre bytes puede sostener una distinción que no existe en los bytes.
La línea `limite` de cada corrida lo imprime, y el par P-119a/b es lo que impide
que el límite se lea como una excusa: el instrumento refuta todo lo que cambió
y publica, con nombre y caso, lo único que no puede refutar.

**Cuántas manos firman, aunque la frontera ya cierre.** El enlace dice que los
bytes continúan; no dice cuántas identidades hay detrás. El resumen agrega una
línea `autoria | k claves en m eslabones`, que cuenta las claves públicas
canonizadas —el mismo `.pub` reformateado no simula dos manos— y las nombra con
la misma etiqueta de diez caracteres que imprime cada eslabón, para que el
comprador una las líneas sin recalcular digests a mano. `k = 1` sobre `m > 1` es
válido y se dice en voz alta: es la bitácora de un solo auditor. Lo que la línea
**no** compra es independencia; que dos claves estén en dos manos no se ve en
los bytes, y por eso dice `claves` y no `partes`.

### El relevo entre claves: `--rotacion rot1.json[,-]`

Una cadena con dos claves dice que hubo dos identidades. No dice que la segunda
**relevara** a la primera: una clave nueva cualquiera puede añadir un eslabón y la
cadena lo lee como continuación, porque el enlace de frontera sólo compara bytes.
El certificado de relevo es esa frase que faltaba, y **la firma la clave que se
va** —la que empezó el eslabón— sobre tres cosas juntas: qué clave llega, qué
nodo, y qué página (el digest recalculado de la frontera). Las tres son
necesarias y ninguna sobra:

| si falta | qué compra el falsificador |
|---|---|
| la firma de la clave saliente | que una clave se corone a sí misma: escribe su propio relevo con el nombre del que se va en `desde` |
| la atadura a la frontera | que el certificado se mude a otra cadena del mismo par de claves |
| el nombre del relevo | nada: se lee del certificado, y el verificador lo coteja contra la clave del eslabón siguiente |

Es **opcional, con una entrada por enlace**: `--rotacion rot1.json` en una cadena
de dos recibos —un solo enlace—, y `--rotacion rot1.json,-` cuando hay dos y sólo
el primero declara relevo. Sin la bandera el informe es byte a byte el de antes
—la sucesión se añade, no se supone— y `-` es lo mismo que el silencio (P-126e).
El certificado no cambia ninguna etiqueta de veredicto: añade una línea propia,
`rotacion | declarada`, y su `limite`.

**El agregado manda por rango, no por orden de escritura.** Una corrida puede
tener dos rojos a la vez —las dos firmas refutadas por una forja consistente
*del* frontera y el relevo roto porque ata una frontera que ya no es la del
enlace—, y el veredicto que se imprime es el peor de los dos en el orden
declarado de `UBICACION.md` §4: `divergente`, no `suplantada`. Que el relevo
rompa la frontera no absuelve al eslabón refutado; un veredicto leve que tape uno
peor es el falso verde en la dirección peligrosa (P-126g).

**La fecha es un dato declarado.** Los recibos no traen reloj, así que el
certificado se fecha a sí mismo y el verificador lo imprime como declarado. Un
relevo fechado antes de la entrega que dice relevar no se puede detectar aquí, y
tampoco que las dos claves estén en manos distintas: la rotación acredita **quién
releva a quién**, no cuándo ni con qué independencia. Las dos cosas van en la
línea `limite |` que acompaña al certificado.

Las guardas de entrada gastan RC 2, que es «no me pediste una cadena»: menos de
dos eslabones; reglas cuyo número no es el total de saltos de todos los
eslabones; `--clave`/`--firma` sin pareja o con longitud distinta al número de
eslabones; y `--recibo`, `--manifiesto`, `--ausente` o `--ausente-prefijo`, que
son preguntas de un recibo suelto y en cadena se contestan eslabón a eslabón
—cada uno las trae dentro de su propio bloque firmado—; y `--rotacion` con un
número de certificados distinto al de enlaces, o con un archivo cuya firma no
mide 64 bytes.

### La convergencia: `k` ramas en un nodo

La cadena lineal es un caso del problema, no el problema. En una entrega B2B
tres proveedores entregan al mismo conciliador y el conciliador entrega al
cliente; componer eso como una cadena obliga a inventar un orden que no existe
y, peor, permite que una rama que dejó **otro** objeto pase por el hueco de una
que sí lo dejó. `componer_dag` modela el nodo de convergencia con su propia
página: `k >= 2` ramas que terminan en `nodo`, cada una medida contra la página
que `nodo` declara, más la salida que ese nodo entrega.

**La invariante es una afirmación, no la ausencia de un rojo.** Una rama que no
dejó página se publica `sin_medir` y **no** conserva; fundirla con `cierra` es
el falso verde que el anillo 4 ya prohíbe para la cadena. Una rama que dejó otra
página se publica `rota`, con los dos digests —el que el nodo declaró y el que
la rama leyó— para que un tercero no tenga que creerle a la prosa. La rama que
cierra por fuera pero se degradó por dentro también se nombra: el empalme y el
tramo son dos sitios distintos y el arbitraje necesita saber cuál falló.

**Dos copias no son dos caminos.** La misma rama contada dos veces, o una rama
de identidad disfrazada de segunda, levanta `ContratoViolado`: sumar confianza
repitiendo el mismo recibo es exactamente el doble conteo que un DAG de
proveedores invita a hacer.

**El orden no lo pone quien llama.** Las ramas se ordenan por nodos y, a igual
extremos, por el contenido entero del recibo —tramos, páginas, testigos, reglas—
; las etiquetas (`A->B`, `A->B#2`) se derivan de ese orden. Permutar la entrada
produce el mismo JSON y el mismo `digest_dag`; cambiar una página produce otro.
El digest se calcula sobre el cuerpo completo, no sobre una lista de digests de
destino: dos compuestos que sólo coinciden en los extremos no son el mismo
objeto. `a_dict_dag`/`desde_dict_dag` cierran la ida y vuelta y **recalculan**
todo: un `digest_dag` publicado a mano, una frontera movida o una fila alterada
no se convierten en DAG válido por la puerta de atrás.

**Un caso externo, no una promesa.** `examples/arbitraje-frontera-b2b.py` emite
el caso de tres proveedores donde uno entrega el catálogo incompleto. Su recibo
es `intacta` por dentro —sus páginas coinciden entre sí—; lo que no coincide es
lo que dejó con lo que el conciliador declaró. El JSON publica
`proveedor-sur->conciliador | frontera:rota`, los dos digests y el `digest_dag`.
`--verificar` lo mide **sin importar `protocol`**: recalcula páginas, veredictos,
fronteras, agregado y digest. `--check` re-emite y coteja el archivo contra el
árbol, que es la compuerta de publicación.

**Las guardas gastan antes de medir.** Menos de dos ramas; una rama que no
termina en el nodo; una rama de identidad que no aporta camino; un nodo sin
página; o la misma rama dos veces: `ContratoViolado`, no un veredicto. Un
hallazgo —una rama que dejó otra página o que se degradó— **no** levanta: se
publica, porque el objeto existe para nombrarlo.

### El puente: de un recibo externo a un dictamen verificable

El auditor de un cliente no habla el dialecto de las páginas de `protocol`.
`componer_desde_externos` traduce un `recibo-externo/1` —o un
`recibo-deriva-declarativa-v1` envuelto con `origen`/`destino`— a ramas del DAG
sin inventar evidencia:

- un recibo con `criticos > 0` se sitúa con **una** fila de evidencia cuyo
  digesto es el del recibo externo; la frontera se rompe y la rama se nombra.
  No es el catálogo que el proveedor entregó —eso no lo trae el recibo—: es la
  prueba de que el recibo existe y de que su objeto no es el que el nodo
  declaró.
- un recibo sin página, o con `no_medidos > 0`, se publica `sin_medir` y no
  conserva. No miró el objeto no es que lo viera igual.
- un recibo sin críticos cuya página no es la del nodo se publica `divergente`:
  la página manda sobre el contador, porque es lo único que un tercero puede
  volver a contar.

El digesto de cada fuente viaja en `metadatos` (`etiqueta -> sha256`) dentro
del cuerpo canónico del DAG. Un DAG sin fuentes externas **no** publica la
clave, de modo que los `recibo-dag/1` anteriores quedan byte a byte iguales.
`examples/generar_dictamen_b2b.py` emite el paquete completo —`recibo_dag.json`,
`procedencia.json`, `verificar_recibo.py`, `DICTAMEN_EJECUTIVO.md`— y su
`--self-test` comprueba determinismo, ida y vuelta, veredicto, digesto
manipulado y que el verificador emitido no importe `protocol`. El verificador
autónomo distingue `RC 0` (válido y conserva), `RC 1` (válido y no conserva) y
`RC 2` (un digesto, una fila o los metadatos no se siguen de sus fuentes).
Para una red emite `recibo.json`; para un CSV acepta un inventario
`origen,destino,sku,cantidad[,cantidad_entregada]` y lo pliega en etapas. En
esos dos caminos `--self-test` sube a trece comprobaciones y barre cada byte
significativo del recibo y de la procedencia.

### La red multi-etapa: una convergencia que alimenta a otra

Una convergencia no siempre es el final del trabajo: el nodo que concilia tres
proveedores puede alimentar a un segundo nodo que consolida dos conciliadores.
`componer_red_dag` encadena varios `ReciboDag` y publica `recibo-red/1`. La
diferencia con el DAG suelto no es cosmética: aquí un origen de rama puede ser
**una etapa entera**, y la pregunta deja de ser «¿llegaron todos al mismo
nodo?» para volverse «¿cuántas fuentes distintas sostienen el resultado, y
cuántas veces se contó cada una?».

**El borde entre etapas se mide, no se supone.** Si el origen de una rama es el
nodo de otra etapa, lo que la etapa de arriba declaró como su página se compara
con lo que la rama de abajo leyó (`digest_origen`). El estado vuelve a ser
ternario: `cierra`, `rota` o `sin_medir`. Un borde roto **no levanta**: se
publica con sus dos digests, igual que una rama rota en el DAG suelto.

**La masa se cuenta por fuente, no por camino.** Un origen que no es etapa es
una fuente raíz. El `linaje` de cada etapa es la clausura de sus fuentes;
`fuentes_raiz` es el conjunto ordenado y sin repetir del nodo final; `masa` es
su cardinal. En un diamante —`A1,A2 -> B`, `A1,A2 -> C`, `B,C -> D`— la suma
ingenua por rama directa da cuatro y la clausura da dos. La diferencia se
publica como `doble_conteo`, no se resta en silencio: la red no elige si dos
caminos que comparten raíz son dos pruebas o una repetida; enseña el número y
el linaje para que el tercero decida. Una fuente que aparece con **dos páginas
distintas** no se resuelve eligiendo una: se publica en `contradicciones` y el
veredicto no puede ser mejor que `frontera_rota`.

**Lo mal formado levanta; lo hallado se publica.** Menos de dos etapas, dos
etapas con el mismo nodo, un nodo final que no es único, una etapa que no
alimenta al final, una `salida` en una etapa intermedia o un ciclo entre etapas
son `ContratoViolado`: no existe un nodo final que medir. En cambio, una etapa
degradada, un borde que no cierra o una fuente contradictoria se publican con
su veredicto y su línea, porque el objeto existe para nombrarlos.

**El orden tampoco lo pone quien llama.** Las etapas se ordenan por nodo y
digest; las fuentes, por nombre; las contradicciones, por fuente y digest. El
digest de la red se calcula sobre el cuerpo completo. `a_dict_red` añade
`digest_red` y la línea `limite`; `desde_dict_red` **recalcula** el linaje, la
masa y el doble conteo de las etapas y exige que el documento entero coincida.
Mover `fuentes_raiz`, `masa`, `doble_conteo` o un borde a mano no se convierte
en red válida por la puerta de atrás.

### El caudal: la cantidad que el borde final declara

La continuidad de bytes no dice cuántas unidades llegaron. El anillo 6 añade
un caudal opcional al borde final: por cada rama activa de la etapa final, dos
enteros no negativos, `cantidad_declarada` y `cantidad_entregada`. No hay
`float`, no hay redondeo y no hay normalización: la red publica
`delta_flujo = Σ entregado − declarado` tal como sale. Cero es `cierra`;
negativo es merma; positivo es inflación. Los dos últimos fuerzan el veredicto
global `frontera_rota` y la red no conserva, aunque cada etapa cierre.

**El caudal es una partición, no un promedio.** La suma se toma sobre las
ramas activas, y una sustitución entre ramas con el mismo total **no** es
conservación: `65 + 35 = 100` no vale si se declararon `60 + 40`. El octavo
falsador del anillo (P-133h) cambia el reparto y deja el total intacto; la red
lo distingue porque publica cada delta por borde, no solo el agregado.

**La forma también se mide.** `FlujoDeRed` ordena las ramas por etiqueta, exige
etiquetas únicas y rechaza `float`, `bool`, negativos y cadenas vacías con
`ContratoViolado`. `ReciboRed.__post_init__` exige que las etiquetas del caudal
sean exactamente las ramas activas de la etapa final. Un recibo sin caudal no
publica la clave `flujo` y sigue siendo byte a byte el del anillo 5: la red no
inventa una medición que nadie hizo. `a_dict_red` publica el bloque;
`desde_dict_red` lo reconstruye, recalcula los deltas y exige que el documento
entero coincida, de modo que mover una cantidad a mano no pasa la puerta de
atrás.

### La fibra: el tipo de la cantidad y la procedencia del borde

El caudal escalar responde «cuánto», no «qué». Un total de `100` puede
esconder cinco piezas de `SKU-A` que salieron y cinco de `SKU-B` que entraron:
la aritmética cuadra y el lote no. El anillo 7 cambia la unidad de cuenta y
publica el caudal como una lista de partidas
`PartidaTipada(etiqueta, sku, unidad, cantidad_declarada, cantidad_entregada,
actor_declarante, actor_receptor)`. La fibra `(sku, unidad)` es el sumando; el
agregado se publica, pero **no decide**. `FlujoTipado.cierra` exige que cada
partida cierre, de modo que `SKU-A: -5` y `SKU-B: +5` dejan el veredicto en
`frontera_rota` aunque `delta_flujo` valga cero (P-134a).

**La unidad no se convierte por decreto.** `FlujoTipado` normaliza la unidad a
minúsculas y sin espacios —`Caja` y `caja` son la misma fibra— y rechaza con
`ContratoViolado` que un mismo SKU aparezca con dos unidades distintas.
Convertir `caja` en `pieza` exigiría una tasa declarada y una operación que
este anillo no finge; la mezcla es una obstrucción, no un promedio (P-134b).
Las partidas se ordenan por `(etiqueta, sku, unidad)` y no pueden repetir la
misma terna; el digest no depende del orden en que se escribieron (P-134f).

**La incidencia ∂₁ vuelve visible el hueco.** De los bordes de la red se arma
la matriz entera `B ∈ {-1,0,1}^{|V|×|E|}`: `-1` en el origen y `+1` en el
destino de cada borde. Su rango se calcula por eliminación de Bareiss con
divisiones exactas y sin un solo `float`; `nucleo = |E| − rango` cuenta las
circulaciones independientes del grafo. Restringida a los bordes que ninguna
partida mide, la nulidad de esa submatriz es
`grados_libertad_no_medidos`: el número de sustituciones que el auditor todavía
no puede descartar. Un diamante con todos los bordes medidos publica `0`
(P-134c); el mismo diamante con las cuatro raíces sin pesar publica `1`
(P-134d). La matriz publicada se recalcula y se compara entera: `desde_dict_red`
y el verificador autónomo no aceptan una incidencia movida a mano (P-134e,
P-134i).

**La procedencia viaja, pero no se autentica.** `actor_declarante` y
`actor_receptor` son cadenas opcionales de la partida; no entran en la
aritmética, entran en el digest. Una mutación de un carácter en cualquiera de
las dos no revalida (P-134e). Que el nombre esté en el documento no prueba que
ese actor exista ni que haya medido: la procedencia es una declaración
atribuible al emisor, no una firma del receptor.

**La forma vieja no se rompe.** `ReciboRed` rechaza declarar a la vez `flujo`
escalar y `flujo_tipado`; un recibo sin caudal sigue sin publicar la clave, y
un recibo con caudal escalar sigue publicando exactamente la forma del anillo
6 (P-134h). El CSV acepta las columnas opcionales `unidad`,
`actor_declarante` y `actor_receptor`: con `unidad` emite `flujo_tipado`; sin
ella, el `flujo` escalar del anillo 6 byte a byte. El verificador emitido
rehace la matriz, el rango y la nulidad sin importar `protocol`, y conserva los
tres códigos: `RC 0` conserva, `RC 1` es válido y una fibra o una unidad no
cierra, `RC 2` es un documento que no se sigue de sus filas.

### La conservación nodal: el vértice que retiene o pierde materia

El anillo 7 compara el borde final por fibra; un nodo interior todavía podía
recibir 20 y entregar 15 sin que el total final lo delatara, porque el borde
final solo ve lo que sale. El anillo 8 evalúa `(∂₁f)_v` en cada vértice
interior —in-degree ≥ 1 y out-degree ≥ 1—: por cada `(sku, unidad)`,
`delta = Σ entregado entrante − Σ declarado saliente`. Un residual distinto de
cero se publica ordenado como `(nodo, sku, unidad, delta)` en `nodos_con_fuga`
y fuerza `conservado = false`, `sostiene = false` y el veredicto
`frontera_rota`, aunque `flujo_tipado.cierra` siga siendo verdadero partida a
partida y el borde final sume exactamente lo mismo (P-135a). Positivo es
materia retenida; negativo, materia perdida.

**Lo que no se midió no se acusa.** Una fibra de un vértice solo se evalúa
cuando **todas** sus aristas incidentes tienen partida. Si falta una, el
balance es indeterminado y se publica como grado de libertad, no como fuga.
La distinción importa: `nodos_con_fuga` nombra una contradicción medida;
`grados_libertad_no_medidos` cuenta lo que el auditor todavía no puede
descartar.

**La base del núcleo se publica.** `_bareiss` devuelve el rango y las columnas
pivote; las columnas no pivote de la submatriz restringida a `B_sin_medir` son
`pivotes_para_cerrar`. Su cardinalidad es exactamente
`grados_libertad_no_medidos`, y medir esos bordes deja la nulidad en `0`
(P-135b). No es una lista de deseos: es la base explícita del núcleo de la
incidencia sin medir. Cuando el grado es cero la clave no se publica, de modo
que una red completamente medida conserva la forma del anillo 7.

**Convertir exige una regla, no una intuición.** El anillo 8 acepta
`ConversionUnidad(sku, unidad_origen, unidad_destino, factor_entero)` dentro
del recibo: `1 origen = factor destino`, con factor entero positivo, unidades
canonizadas a minúsculas y multiplicación exacta a lo largo de la cadena
(`1 caja = 12 docena` y `1 docena = 12 pieza` dan `1 caja = 144 pieza`,
P-135h). Se rechazan `factor_entero <= 0`, `float`, `bool`, ciclos, dos
orígenes para la misma unidad y dos unidades terminales para el mismo SKU
(P-135f, P-135g). Las partidas se normalizan a la unidad terminal antes de
comparar; `1 caja = 12 pieza` conserva `48 = 48` y la misma red con una pieza
menos publica `delta -1` (P-135c, P-135d). Sin regla declarada, dos unidades
del mismo SKU siguen siendo `ContratoViolado`; la conversión no se infiere
(P-135e).

**La forma vieja no se rompe.** `nodos_con_fuga` y `conversiones` solo se
publican cuando existen; `pivotes_para_cerrar` desaparece con grado cero. Una
red sin fugas, sin conversiones y completamente medida publica exactamente las
claves del anillo 7 y el mismo digest (P-135i). `desde_dict_red` recalcula la
red entera y exige que el documento coincida: una fuga, un pivote o un factor
movido a mano no pasa la puerta de atrás (P-135j). El verificador autónomo
rehace las fugas, la incidencia, los pivotes y la tabla de conversiones sin
importar `protocol`, y conserva `RC 0`/`RC 1`/`RC 2`.

### El corte ciego: contraer, resolver o romper

El anillo 8 solo evalúa un vértice cuando **todas** sus aristas incidentes
tienen partida. Eso deja un hueco: varios vértices interiores unidos por
aristas que nadie mide no tienen balance individual, pero sí un balance
agregado. El anillo 9 no los ignora ni los promedia: los contrae.

**9a — la componente se vuelve un vértice.** Los vértices interiores unidos
por aristas `sin_medir` forman componentes conexas; cada una se contrae en un
super-vértice `U` y las filas de `∂₁` se suman por `(sku, unidad)`. El borde
`δU` son las aristas que cruzan la frontera de la componente y sí se midieron.
Si su residual —entregado entrante menos declarado saliente— es distinto de
cero, la masa se perdió dentro del corte: se publica `cortes_con_fuga` con
`vertices`, `residual`, `frontera` ordenada, y la red cae a `frontera_rota` y
`conservado = false` aunque el borde final cuadre (P-136a). El signo del
residual distingue retención de pérdida y el cero no se publica (P-136b).

**9b — lo que queda ciego se resuelve exacto.** Cuando `δU` no está
completamente medido, las aristas incidentes sin partida son variables
`x ≥ 0` y la componente impone `M x = b`, con `b` el saldo medido. El sistema
se resuelve con un simplex de dos fases sobre `Fraction`, con regla de Bland y
sin un solo `float`; la matriz de incidencia es totalmente unimodular, así que
un término entero da una solución básica entera. Si no hay solución no
negativa, se publica `obstrucciones_positividad` con sus `bordes` y su
`delta_agregado`, y la frontera se rompe (P-136c). Si una variable queda con
mínimo igual a máximo, su valor se publica en `flujos_deducidos`; la deducción
es informativa y **no** mejora el veredicto (P-136d, P-136f).

**La geometría del corte no admite atajos.** Cualquier arista `sin_medir`
entre dos vértices interiores es interna a su componente; por tanto, toda
arista de frontera no medida toca exactamente un vértice de la componente y su
columna en la matriz del corte tiene un solo `±1`. Además, todo vértice no
final tiene grado de salida ≥ 1 y las aristas que entran al nodo final están
medidas, de modo que una componente válida no tiene salida de frontera sin
medir. La consecuencia práctica: el ejemplo «`100` entran, `120` salen y queda
una rama ciega saliente» no existe en una red bien formada. La obstrucción
honesta es la contraria: con solo ramas ciegas entrantes y saldo medido
positivo, la ecuación obliga a `x = -20` (P-136c).

**La deducción retira incertidumbre, no materia.** Las etiquetas forzadas se
quitan de `pivotes_para_cerrar`; `grados_libertad_no_medidos` pasa a ser el
grado efectivo y, cuando la nulidad estructural era mayor, se conserva en
`grados_libertad_estructurales`. Dos ramas ciegas paralelas con columnas
idénticas dejan un grado estructural pero la no-negatividad las fija a cero
(P-136e). Una deducción junto a una obstrucción no la tapa: gana el peor
veredicto (P-136f).

**La forma vieja no se rompe.** `cortes_con_fuga`, `obstrucciones_positividad`
y `flujos_deducidos` solo se publican cuando existen; `grados_libertad_estructurales`
solo aparece si hubo deducción que retirara un pivote. El recibo tipado del
anillo 8 conserva exactamente su cuerpo y su digest `d194c70f…` (P-136g). El
orden de las etapas no cambia el corte ni el digest (P-136i), una red sin
cortes ciegos no publica ninguna de las tres claves (P-136j), y una fuga, una
obstrucción o una deducción movida a mano no pasan la puerta de atrás
(P-136h). El verificador autónomo rehace el análisis de cortes, la
factibilidad, los flujos forzados y los grados efectivos desde las partidas,
sin importar `protocol`.

### El rango del corte ciego: banda, rayo o entero imposible

El anillo 9 publica solo lo forzado. El anillo 10 publica el **rango** de cada
arista ciega, para no confundir «no lo sé» con «no lo miro».

**10a — la banda es exacta.** Para cada fibra y cada variable `x_e ≥ 0` del
corte se resuelve el máximo y el mínimo con el mismo simplex de `Fraction`.
Si `0 < min < max < ∞`, la arista se publica en `intervalos_flujo_ciego` con
`minimo` y `maximo` como `"p/q"`; el auditor puede afirmar una banda sin
inventar un promedio (P-137a). Un piso cero es solo la no-negatividad —el
corte puede no transportar nada— y no se publica (P-137j). Si `max = ∞`, el
sistema tiene una dirección no negativa en su núcleo
(`ker(M) ∩ Q≥0^k ≠ {0}`): la arista se publica en `aristas_no_acotadas` con
`maximo = "inf"` y `motivo = "circulacion_libre"`. No es una fuga: la red
conserva, pero no fija el caudal (P-137b). Distinguir el rayo de la banda es
la diferencia entre «puede ser 10 o 15» y «puede ser cualquier cosa».

**10b — factible en Q no es factible en Z.** Las partidas ya están
normalizadas a la unidad terminal antes del análisis, y la incidencia es
totalmente unimodular: en unidades terminales la factibilidad racional ya
implica la entera. El hueco aparece al **denominar los bordes ciegos en la
unidad mayor**: si `1 caja = 12 pieza`, cada unidad de la variable aporta `12`
al balance terminal. Se calcula la granularidad `g` por SKU —el `gcd` de los
factores no terminales de su cadena de conversiones— y se resuelve el sistema
escalado. Si el sistema es racionalmente factible pero algún término `b_v` no
es múltiplo de `g`, no hay un número entero de cajas que lo cierre: se publica
`obstrucciones_integridad` con `granularidad`, `residuos` y
`delta_agregado`, y la frontera cae a `frontera_rota` (P-137c). El mismo
sistema con un múltiplo de `g` no produce ninguna obstrucción: cero falsos
positivos (P-137d). `2x₁ + 2x₂ = 5` es el caso mínimo, con `g = 2`.

**10c — la conversión también delata la fuga.** Cuando el borde de `U` está
completamente medido pero mezcla unidades del mismo SKU, el balance se
proyecta a la terminal antes de restar: `10 cajas = 120 piezas` contra `100`
piezas es un residual de `20`, no de `-90` (P-137e). Un borde ciego que
tendría que llevar `100/12` cajas es una obstrucción de integridad
(`residuos = (("V", 8),)`), no una fracción aceptable (P-137e). Sin regla
declarada, dos unidades siguen siendo `ContratoViolado` (anillo 8).

**La forma vieja no se rompe.** `intervalos_flujo_ciego`,
`aristas_no_acotadas` y `obstrucciones_integridad` solo se publican cuando
existen; una red sin cortes ciegos no añade ninguna clave. El recibo tipado
del anillo 8 conserva su digest `d194c70f…` y una deducción del anillo 9
sigue siendo la misma (P-137f). Una cota, un rayo o una obstrucción movidos a
mano no pasan la puerta de atrás (P-137g). El orden de las etapas no cambia
ni el digest ni las bandas (P-137i). El verificador autónomo rehace el rango,
la granularidad y los residuos desde las partidas, sin importar `protocol`.

### Empaque heterogéneo, techo y testigo entero

El anillo 10 medía el rango en la unidad mayor del SKU. El anillo 11 deja que
**cada arista** declare su propio empaque y su propio techo, y acompaña cada
infactibilidad con un certificado que se comprueba por multiplicación entera.

**11a — el gcd no basta.** `a → v` puede llevar `12` piezas por paquete y
`u → v` llevar `10`; el corte ciego pide `12 x₁ + 10 x₂ = 14`. El gcd `2`
divide a `14`, así que el residuo clásico del anillo 10 no lo ve, y en
racionales hay solución; pero `14` no está en el semigrupo `{12a + 10b}`,
cuyo primer elemento es `22`. Se publica `obstrucciones_integridad` con
`motivo = "frobenius_no_representable"`, `objetivo = 14`, `empaques` y
`delta_agregado = -14`, y la frontera cae a `frontera_rota` (P-138a). El
mismo corte con `= 22` se cierra con `x₁ = 1, x₂ = 1` y no produce ninguna
obstrucción: cero falsos positivos (P-138b). La prueba solo mira filas del
mismo signo —una fila mixta no es un problema de semigrupo— y comprueba
primero la divisibilidad por el gcd; solo si divide y aun así no hay
combinación se publica Frobenius, sin duplicar el residuo.

**11b — el techo por arista.** `capacidad_maxima: int > 0` añade
`0 ≤ x_e ≤ u_e` en unidades de paquete. El simplex exacto gana una holgura
por cota y el rango `[10, inf)` se vuelve banda finita `[10, 12]` cuando el
techo es `12` (P-138h). Un corte que no cabe —`12 x₁ + 10 x₂ = 30` con una
caja por arista— publica `obstrucciones_capacidad` con `bordes`,
`capacidad_total` (suma de techos, en paquetes) y `exceso` (el techo entero
de la ampliación mínima de techos que devuelve factibilidad), y fuerza
`cierra = False` (P-138c). El `exceso` es un techo exacto, no un piso: un
óptimo racional de `1/2` se publica como `1`, nunca como `0` (P-138j). El
techo se aplica también al rango, así que un techo demasiado corto convierte
la banda en obstrucción en vez de en un intervalo vacío (P-138h).

**11c — el testigo de Farkas es entero.** Cada infactibilidad viaja con
`testigos_farkas`: un vector `y` libre y `β ≥ 0` solo para las columnas
acotadas, con `yᵀM + βᵀ ≥ 0` y `yᵀb + βᵀu < 0`. Se obtiene resolviendo la
factibilidad con el mismo simplex, se escala por el `lcm` de los
denominadores y se publica en enteros (`y`, `beta`, `motivo`). El verificador
autónomo lo comprueba **multiplicando enteros**, sin LP y sin importar
`protocol`: `y = (1,)`, `β = (12, 10)` demuestra que `12 x₁ + 10 x₂ = 30`
no cabe con techos `1, 1` (P-138d); `y = (-1,)` demuestra la positividad
imposible de un corte que tendría que aportar `-5` (P-138e). Un testigo, una
obstrucción o una tabla de empaques/capacidades movida a mano levanta
`ContratoViolado` (P-138g).

**La forma vieja no se rompe.** `empaques` y `capacidades` viven dentro de
`flujo_tipado` y solo se emiten si no están vacíos;
`obstrucciones_capacidad` y `testigos_farkas` solo aparecen cuando existen.
El recibo tipado del anillo 8 conserva su cuerpo y su digest `d194c70f…`, y
un recibo del anillo 10 no gana ninguna clave nueva (P-138f). El orden de las
etapas y de las tablas no cambia el digest (P-138i). El verificador autónomo
rehace los empaques por arista, el semigrupo, los techos, el exceso y el
testigo desde las partidas, sin importar `protocol`.

### Mochila acotada, contracción entera y testigo de Gomory

El anillo 11 acotaba por arriba y certificaba la infactibilidad racional. El
anillo 12 añade el **piso por arista**, contrae la banda racional a sus
extremos enteros y da a cada obstrucción un testigo de Chvátal-Gomory que se
comprueba con aritmética entera, sin LP, sin reempaquetar y sin ramificar.

**12a — la caja puede no contener un entero.** `capacidad_minima: int ≥ 0`
declara `l_e ≤ x_e ≤ u_e`; cualquiera de las dos cotas puede faltar. El caso
`12 x₁ + 10 x₂ = 24` con `u = (1, 2)` pasa la LP con cotas y pasa el
semigrupo sin cotas (`24 = 2 · 12`), pero la caja no contiene ningún entero.
El recibo publica `obstrucciones_integridad` con
`motivo = "mochila_acotada_infactible"`, `objetivo = 24`, `empaques` y
`cotas`, y la frontera cae a `frontera_rota` (P-139a). El mismo corte con
`= 32` se cierra con `x₁ = 1, x₂ = 2` y no se marca (P-139b). La comprobación
de mochila solo se ejecuta cuando hay cotas y ninguna otra prueba —residuo o
Frobenius— ya declaró la fila, para no duplicar el mismo defecto. El piso
entra también en el testigo de Farkas generalizado:
`yᵀM + βᵀ − αᵀ ≥ 0` y `yᵀb + βᵀu − αᵀl < 0`, con `α, β ≥ 0`; `3 x₁ + 2 x₂
= 4` con `l = (1, 1)` se refuta con `y = -1`, `α = (3, 2)` (P-139e).

**12b — el extremo entero no es el extremo racional.** La banda LP de cada
arista se contrae a `[x_e^{min,ℤ}, x_e^{max,ℤ}]` y solo se publica cuando es
más estrecha que la banda racional. `3 x₁ + 2 x₂ = 7` deja `x₁ ∈ [0, 7/3]`
en racionales, pero `7 − 3 x₁` debe ser par: la proyección entera fuerza
`x₁ = 1, x₂ = 2` y ambos se promueven a `flujos_deducidos` con
`motivo = "deduccion_diofantica"`, dejando `grados_libertad_no_medidos = 0`
(P-139c). Con `= 22` y `x₁ ≥ 1` la banda se contrae a `x₁ ∈ [2, 6]` y
`x₂ ∈ [2, 8]` (en paquetes `[6, 18]` y `[4, 16]`) sin cerrar el corte
(P-139d). Un mínimo igual al máximo deduce; un mínimo menor solo estrecha.

**12c — el testigo de Gomory cierra por congruencia.** Cada obstrucción de
integridad viaja con `testigos_gomory`: los coeficientes de la fila, su
término, un `módulo`, un `residuo`, la `variable` aislada y las cotas
implicadas. Cuando una congruencia sola refuta la fila se publica con su
módulo; cuando no, se publica `módulo = 0` y el verificador cierra por
proyección entera o por semigrupo. El testigo de `12 x₁ + 10 x₂ = 24` con
`u = (1, 2)` es `(-12, -10)`, término `-24`, `módulo = 5`, `residuo = 2` y
`variable = "A->V"`: `x₁ ≡ 2 (mod 5)` no cabe en la banda implicada `[0, 1]`
(P-139f). El verificador autónomo comprueba el gcd, el inverso modular, el
residuo y la banda implicada **multiplicando enteros**, sin LP y sin importar
`protocol`. Un testigo, una cota o una `capacidad_minima` movidos a mano
levantan `ContratoViolado` (P-139i).

**La forma vieja no se rompe.** `capacidad_minima` solo se emite cuando es
positiva; `testigos_gomory`, `cotas` y el `motivo` de una deducción solo
aparecen cuando existen. El recibo tipado del anillo 8 conserva su digest
`d194c70f…`, el del anillo 10 conserva `fa3992cb…` y un recibo del anillo 11
conserva `f34f53f…` sin ganar claves nuevas (P-139g, P-139h). El orden de las
etapas, de las tablas y de las cotas no cambia el digest (P-139j). El
verificador autónomo rehace la mochila acotada, la contracción entera y el
testigo desde las partidas: RC 1 para un recibo válido no conservador, RC 0
para uno conservador y RC 2 ante una mutación de un byte (P-139j).

### Reticulo acoplado, casco entero y restriccion compartida

El anillo 12 certificaba una fila por vez. El anillo 13 sube al sistema
completo: mira la **combinacion de filas**, la **dimension exacta del hull
entero** y las **capacidades que ligan varios bordes**, sin LP dentro del
verificador y sin perder el cuerpo viejo.

**13a — dos filas factibles pueden no tener un entero comun.** `2 x₁ + x₂ = 2`
y `x₁ + 2 x₂ = 2` pasan la relajacion por separado, pero la combinacion
`λ = (1, 1)` da `3 (x₁ + x₂) = 4`, imposible: `4` no es divisible por
`gcd(3, 3) = 3`. El recibo publica `motivo =
"obstruccion_reticulo_acoplado"` con `combinacion = (1, 1)` y la frontera cae
a `frontera_rota` (P-140a). El multiplicador se busca con la transformacion
`U` de Smith —cuando `b` no cae en `M ℤⁿ` siempre hay una fila que lo
certifica— y se prefiere el `λ` primitivo y pequeno; `2 x₁ + x₂ = 4`,
`x₁ + 2 x₂ = 5` tiene el entero `(1, 2)` y no se marca. La prueba solo corre
cuando ninguna prueba por fila ya declaro el corte, para no duplicar el
mismo defecto.

**13b — la dimension racional no es la dimension entera.**
`2 x₁ + 2 x₂ + 3 x₃ = 2` con `0 ≤ xᵢ ≤ 1` tiene relajacion de dimension 2,
pero solo `(1, 0, 0)` y `(0, 1, 0)` son enteros: el hull entero tiene
dimension 1, con la relacion implicita `x₁ + x₂ = 1` y `x₃ = 0`. El recibo
publica `cascos_enteros` con `dimension_racional`, `dimension_entera`,
`puntos`, `relaciones` y `fijas` (P-140b). Cuando la dimension entera no cae
—o cae a cero, que ya se publica como deduccion— no se emite. En sistemas no
acotados se acota cada variable por su maximo LP racional y se enumeran los
enteros solo si el numero de puntos es pequeno; fuera de ese limite no se
emite, y el limite queda declarado.

**13c — una capacidad compartida puede volver infactible un corte
racionalmente factible.** `RestriccionCompartida(etiqueta, sku, unidad,
bordes, coeficientes, capacidad)` declara `C x ≤ capacidad` sobre varios
bordes. `3 x₁ + 2 x₂ = 5` con `3 x₁ + 3 x₂ ≤ 5` es factible en racionales
—`(5/3, 0)`—, pero restar la capacidad de la igualdad fuerza `x₂ = 0` y deja
`3 x₁ = 5`, sin entero. El recibo publica `motivo =
"restriccion_compartida_infactible"`, `combinacion = (1, 1)`,
`restriccion = "vol"` y un testigo de Gomory con `módulo = 3`, `residuo = 1`;
la frontera cae a `frontera_rota` (P-140c). Con capacidad `9` el entero
`(1, 1)` existe y no se marca. Cuando la LP **con** la capacidad ya no tiene
solucion (`x₁ + x₂ ≤ 1`), el testigo es el **Farkas extendido**
`(y, β, α, γ)` con `α, β, γ ≥ 0`, `yᵀM + βᵀ − αᵀ + γᵀC ≥ 0` y
`yᵀb + βᵀu − αᵀl + γᵀC < 0`; para `3 x₁ + 2 x₂ = 5` y `3 x₁ + 3 x₂ ≤ 1`
resulta `y = 1`, `γ = (1,)` y la fila `3 > 0` con termino `5 + 1 = 6`
(P-140d).

**La forma vieja no se rompe.** `restricciones_compartidas`, `cascos_enteros`,
`combinacion`, `restriccion` y `gamma` solo se emiten cuando existen. El
recibo tipado del anillo 8 conserva su digest `d194c70f…`, el del anillo 10
conserva `fa3992cb…` y uno del anillo 11 conserva `f34f53f…` sin ganar claves
nuevas (P-140i). Toda restriccion, combinacion, `gamma` o casco movido a mano
levanta `ContratoViolado` (P-140h). El verificador autonomo rehace el reticulo
acoplado, el hull entero y la capacidad compartida desde las partidas: RC 1
para un recibo no conservador, RC 0 para uno conservador y RC 2 ante una
mutacion de un byte (P-140j).

### Densidad entera, brecha de integralidad y reparacion L1

El anillo 13 ya nombraba el hull entero. El anillo 14 lo mide: cuánto de la
caja racional ocupa `P_Z`, cuánto separa el óptimo racional del entero y qué
plan entero corrige el más barato un corte sin solución.

**14a — la caja racional acota el cardinal entero.** Con los bordes ciegos
`x` y sus cotas `l ≤ x ≤ u`, la relajación vive en una caja de
`∏(u_e − l_e + 1)` celdas enteras y `P_Z ⊆ {l, …, u}`. El casco publica
`volumen_caja`, `densidad_reticulo = |P_Z| / volumen_caja` como `Fraction` y
`acoplamientos`, los pares de coordenadas libres cuya proyección de `P_Z`
**no** es su producto. Para `2 x₁ + 2 x₂ + 3 x₃ = 2` con `0 ≤ xᵢ ≤ 1` la caja
tiene `2·2·1 = 4` celdas y `P_Z = {(1, 0, 0), (0, 1, 0)}`, así que
`ρ = 1/2`; la diagonal `(0, 0), (1, 1)` en dos variables no es un producto y
se publica como acoplamiento `(0, 1)` (P-141a/P-141b). El casco de dimensión
0 o el que excede el límite de enumeración no se emite.

**14b — un objetivo entero puede separar el óptimo racional del entero.**
`ObjetivoDeAristas(sentido, pesos)` declara `w ∈ ℤⁿ` sobre los bordes ciegos
—pesos sobre la variable LP del paquete, no sobre unidades terminales— y
`w · x` con `sentido ∈ {minimizar, maximizar}`. El recibo publica
`brechas_integralidad` con `optimo_racional = W_Q` (LP), `optimo_entero = W_Z`
(`P_Z`), `brecha = |W_Z − W_Q|` en `Fraction` y `testigo_entero` (el punto que
alcanza `W_Z`, desempate lexicográfico). El dual exacto `(dual_y, dual_alpha,
dual_beta, dual_valor)` certifica `W_Q` sin volver a resolver la LP;
`dual_valor` es el valor del objetivo **efectivo** (`W_Q` para maximizar,
`−W_Q` para minimizar, porque el dual se plantea como maximización). Para
`2 x₁ + 2 x₂ + x₃ = 3`, `0 ≤ xᵢ ≤ 1`, `min x₁ + x₂ + 10 x₃` la relajación
alcanza `3/2` en `(1, 1/2, 0)`, el entero mínimo vale `11` en `(0, 1, 1)` y
la brecha es `19/2` (P-141c). Solo se emite cuando `brecha > 0` y el objetivo
tiene peso no nulo sobre el corte.

**14c — un corte sin plan entero publica su reparación L1 mínima, y una
capacidad compartida su margen entero.** Si `P_Z` es vacío y la caja es
finita, `reparaciones_enteras` da `distancia_l1_minima = min_{x ∈ caja}
‖M x − b‖₁`, el `testigo_x` que la alcanza y `residuo_filas = M x − b`. Para
`12 x₁ + 10 x₂ = 24` con `x₁ ≤ 1`, `x₂ ≤ 2` ningún entero la satisface; el
plan más barato es `(1, 1)` con residuo `−2` y distancia `2` (P-141d). Sobre
un corte factible, `margenes_enteros` publica `margen_entero_minimo`, el menor
decremento entero de la capacidad compartida que vacía `P_Z`, con su testigo;
`3 x₁ + 2 x₂ = 5` y `3 x₁ + 3 x₂ ≤ 9` deja `(1, 1)`, y bajar la capacidad a
`5` exige un decremento de `4` (P-141e). Solo se emiten márgenes positivos.

**La forma vieja no se rompe.** `objetivo`, `volumen_caja`,
`densidad_reticulo`, `acoplamientos`, `brechas_integralidad`,
`reparaciones_enteras` y `margenes_enteros` solo se emiten cuando existen. Los
recibos de los anillos 8, 10 y 11 conservan sus digestos `d194c70f…`,
`fa3992cb…` y `f34f53f…`. Toda densidad, brecha, dual, reparación o margen
movido a mano levanta `ContratoViolado` (P-141i), y el verificador autónomo
rehace los tres bloques desde las partidas: RC 0 para un recibo conservador,
RC 1 para uno no conservador y RC 2 ante una mutación de un byte (P-141j).

### Reparación ponderada, radio direccional y defecto de frontera

El anillo 15 separa tres preguntas que el 14 dejaba juntas: cuánto cuesta
corregir un corte cuando cada vértice pesa distinto, cuánto aguanta el plan
entero si el balance se mueve en una dirección declarada, y qué pierde —o
gana— la composición frente a la suma de sus partes.

**15a — la reparación L1 admite pesos por vértice y certificado de
minimalidad.** `PonderacionDeVertice(etiqueta, peso)` declara `w_i ∈ ℤ_{>0}`
sobre la fila del vértice `i`; si el flujo pondera, `reparaciones_enteras`
minimiza `Σ_i w_i |(M x − b)_i|` sobre la misma caja entera y publica las
`ponderaciones` usadas junto con un `certificado`. Para
`M = [[1, 1], [1, 2]]`, `b = (0, 2)`, `0 ≤ x ≤ 2`, sin pesos gana `(0, 1)` a
distancia `1`; con pesos `(3, 1)` gana `(0, 0)` a distancia ponderada `2`
(P-151a). Con una sola fila, el certificado es por congruencia cuando la
banda `[b − t, b + t]`, `t = (d* − 1) // w`, no contiene ningún múltiplo de
`g = gcd(fila)`; si lo contiene, la caja puede impedir el punto y se publica
el barrido lexicográfico completo con `puntos_explorados` (P-151b). Con más
de una fila no se finge un dual pequeño: solo existe la constancia del
barrido. El certificado y las ponderaciones viajan en el recibo y se
recomputan desde las partidas (P-151c).

**15b — el radio de estabilidad es direccional, no omnidireccional.**
`PerturbacionDeclarada(vertice, direccion)` declara un entero no nulo
`direccion`; el análisis reemplaza la fila del vértice por
`b_i + t · direccion` y busca el mayor `t ≥ 0` con algún punto entero de la
caja. Publica `radio`, `estable`, `punto_estable`, `ruptura` y la reparación
L1 mínima del primer paso roto (`distancia_ruptura`, `testigo_ruptura`,
`residuo_ruptura`). La dirección se aplica al término **tal como se guarda**
en la matriz, de modo que su signo depende de la orientación de la fila. Para
`2 x₁ + 3 x₂ = 6` con `x₁ ≤ 3`, `x₂ ≤ 2` y la fila negativa, la dirección
`+1` baja el término un paso: `5, 4, 3, 2` siguen alcanzables y `1` rompe en
`t = 5`, así que `radio = 4`, `ruptura = 5` (P-151d). Si el corte ya nace sin
plan entero, `radio = 0`, `estable = False` y
`motivo = "sin_plan_entero_inicial"` (P-151e). El barrido se detiene en
`LIMITE_RADIO = 16` y entonces `motivo = "limite_de_radio"`: el radio
publicado es una cota, no una promesa de infinitud. Un radio omnidireccional
no se publica porque, cuando `M` no es sobreyectiva sobre `ℤ^m`, casi siempre
vale `0` y no informa.

**15c — el defecto de frontera reemplaza la superaditividad, que es falsa.**
Con `deficit(G) = optimo_racional(G) − optimo_entero(G)` **firmado**,
`deficit(G1 ⊕ G2) = deficit(G1) + deficit(G2) + Δ_I`, donde
`Δ_I = L_Z − L_Q`, `L_Q = W_Q1 + W_Q2 − W_Q(G1 ⊕ G2)` y
`L_Z = W_Z1 + W_Z2 − W_Z(G1 ⊕ G2)`. `Δ_I` mide el lazo que la frontera
compartida cierra o abre. Los tres cortes deben compartir sentido; mezclar
maximización con minimización levanta `ContratoViolado`. El contraejemplo
canónico usa `G1: max a`, `2a ≤ 1`, `a ≤ x`; `G2: max b`, `2b ≤ 1`, `x = 0`;
compuestas por `x = 0`. Cada una tiene déficit `1/2`, pero la compuesta
también: `1/2 < 1/2 + 1/2`, con `Δ_I = −1/2` (P-151f). No se publica una
desigualdad superaditiva porque es falsa; se publica la identidad exacta.

**La forma vieja no se rompe.** `ponderaciones`, `perturbaciones`,
`radios_estabilidad`, `certificado` y las ponderaciones por reparación solo
se emiten cuando el flujo las declara. Sin anillo 15 el cuerpo del anillo 14
conserva su digest byte a byte (P-151i). Toda ponderación, certificado,
perturbación o radio movido a mano levanta `ContratoViolado` (P-151g), y el
verificador autónomo rehace los tres bloques desde las partidas: RC 1 para un
recibo no conservador, RC 0 para uno conservador y RC 2 ante una mutación de
un byte (P-151h).

### Cota dual entera, interferencia acoplada y defecto ternario

El anillo 16 responde tres preguntas que el 15 dejaba abiertas: si la
reparación ponderada se puede certificar sin barrer la caja, qué pasa cuando
dos perturbaciones direccionales se aplican a la vez, y qué pierde —o gana—
la composición de tres partes frente a sus siete cortes.

**16a — la cota dual entera es multicelda y opt-in.** El barrido del anillo
15 es exacto pero ciego: no distingue una distancia pequeña de una caja
enorme. `FlujoTipado.dual_entero` activa un certificado por relajación dual
entera: para cada celda de peso `w` se recorre el dual `λ ∈ ∏ [−w_i, w_i]`
(con `∏ (2 w_i + 1) ≤ LIMITE_DUALES = 20000`), se calcula el mínimo
`λ · b + Σ_j min_{0 ≤ x_j ≤ c_j} (λ M)_j x_j` y se compara con la distancia
publicada. La cota del reticulado se obtiene con `_distancia_a_reticulo`, que
mide cuánto le falta a `λ · b` para caer en el semigrupo generado por las
columnas de `λ M` ponderadas por la caja. Si la cota iguala la distancia, el
certificado publica `metodo = "dual_entero"` y los `multiplicadores`,
`cota_dual`, `rango_dual` y `puntos_explorados`; si no la iguala, cede al
método del anillo 15, porque una cota floja no certifica un mínimo. Para
`M = [[1, 1], [1, 2]]`, `b = (0, 2)`, caja `[0, 2]²` y pesos `(3, 1)`, el
dual `λ = (-3, 1)` lleva `b` a `-6`, el reticulado a `[-6, 0]` y certifica la
distancia `2` en `20` duales (P-161a, P-161b). El interruptor y el
certificado viajan en el recibo y se recomputan desde las partidas; con una
sola fila se conserva la congruencia y con `∏ (2 w_i + 1) > LIMITE_DUALES`
se usa el respaldo determinista de una fila (P-161c).

**16b — dos perturbaciones direccionales publican su interferencia
firmada.** `PerturbacionBidireccional(primera, segunda)` aplica
`b + t₁ · primera + t₂ · segunda` en la misma caja. El análisis mide el
radio de cada dirección por separado, el de la diagonal
`(primera, segunda)`, y publica
`interferencia = min(radio_primera, radio_segunda) − radio_diagonal` con
signo: positiva es **merma** (el par se estorba), negativa es **sinergia**
(la diagonal sobrevive más que la dirección más corta). `EstabilidadBidireccional`
lleva los radios, la interferencia, el `punto_diagonal`, la `ruptura_diagonal`
y, si hay un paso roto, su reparación L1 (`distancia_diagonal`,
`testigo_diagonal`, `residuo_diagonal`). Para `2 x₁ + 3 x₂ = 6`, con
`x₁ ≤ 3`, `x₂ ≤ 2` y las direcciones `+1` y `+2`, los radios son `4/3/2` e
`interferencia = +1` (P-161d). Con `+1` y `−1` la diagonal cancela el
desplazamiento: radio `16`, `motivo = "limite_de_radio"` e
`interferencia = −12` (P-161f). Si el corte ya nace roto, los radios son `0`,
la interferencia `0` y el motivo `"sin_plan_entero_inicial"` (P-161e). El
verificador autónomo rehace el bloque y levanta RC 2 ante una mutación
(P-161i).

**16c — el defecto ternario cierra la identidad de Möbius.** Sobre las
siete brechas de integralidad de tres partes —tres simples, tres pares y la
triple— `_defecto_ternario` calcula
`Δ₃ = déficit(ABC) − Σ déficit(simples) − Σ Δ₂(pares)`, donde cada `Δ₂` es
el defecto de frontera del anillo 15. `Δ₃ > 0` es **sinergia** (la triple
pierde menos de lo que sus partes anuncian), `Δ₃ < 0` es **merma** y
`Δ₃ = 0` es **aditivo**. Los siete cortes deben compartir sentido y
`deficit_vacio` debe ser entero o `Fraction`; mezclar maximización con
minimización o colar un `float` levanta `ContratoViolado`. Es una función
pura sobre `BrechaIntegralidad`: no se cablea a `_analisis_cortes`, solo se
ejercita con falsadores (P-161g).

**La forma vieja no se rompe.** `dual_entero` y
`perturbaciones_acopladas` son opt-in y se emiten solo cuando el flujo los
declara; `EstabilidadBidireccional` no aparece sin pares. Sin anillo 16 el
cuerpo del anillo 15 conserva su digest byte a byte (P-161j). Toda bandera,
certificado, par o interferencia movida a mano levanta `ContratoViolado`
(P-161h).

### Semigrupo acotado, malla conjunta y Möbius de `k` módulos

El anillo 17 sube un peldaño más: el 16 certifica con una relajación que
puede quedarse corta, mide una sola dirección de capacidad o de balance por
vez y descompone el defecto solo hasta el triplete. El 17a cierra el
certificado sobre el conjunto **exacto** de valores alcanzables, el 17b
perturba capacidad y balance **a la vez** sobre una malla fina, y el 17c
extiende la identidad de Möbius a `k = 3, 4` módulos con un criterio de
acoplamiento.

**17a — el semigrupo acotado certifica donde el reticulado no ve.** El
reticulado del 16a mide la distancia de `λ · b` al conjunto
`{k · gcd(λ M)} ∩ [bajo, alto]`, que es una relajación: puede declarar
alcanzable un valor que ninguna combinación entera de la caja produce. El
17a reemplaza esa relajación por la **mochila acotada exacta**:
`_alcanzables_cg` recorre el conjunto
`{ Σ_j (λ M)_j x_j : l ≤ x ≤ u }` con una DP determinista de bitsets, usando
descomposición binaria de los conteos y un ancho máximo declarado
`LIMITE_CG = 20000`. Para `(2, 3)` con caja `[0,3] × [0,2]` el conjunto es
`{0, 2, 3, …, 10, 12}`: omite el `1` y el `11`, huecos que la congruencia no
distingue (P-171a). Si `λ · b` cae en el conjunto, la distancia es `0`; si
no, la cota es la distancia al valor alcanzable más cercano y solo iguala a
la distancia publicada cuando el mínimo queda certificado. El certificado
`metodo = "dual_cg"` publica `multiplicadores`, `cota_dual`, `rango_dual`,
`base_cg` (el valor alcanzable que minimiza `|objetivo − valor|`) y
`rango_cg` (mínimo y máximo exactos); `alcanzables_cg` viaja solo si la lista
tiene `≤ LIMITE_ALCANZABLES_CG = 256` valores (P-171c). Con
`M = [[2, 3]]`, `b = 4` y caja `[0,1]²`, el reticulado del 16a dice `0`
porque `4 ∈ [-5, 0]`, mientras que el conjunto exacto `{-5, -3, -2, 0}`
omite el `4` y certifica distancia `1` (P-171b). Si ningún multiplicador
iguala la distancia, el certificado cede al método del anillo 16 o al barrido
del 15: una cota floja no certifica un mínimo. `dual_cg` es independiente de
`dual_entero`; activarlo no cambia el cuerpo sin `pesos` ni el digest del
anillo 16 (P-171j).

**17b — capacidad y balance se perturban juntos sobre una malla.** Una
`PerturbacionCapacidadBalance(vertice, borde, delta_balance,
delta_capacidad, limite_balance, limite_capacidad)` desplaza el término
independiente de la fila `vertice` (`b_i(t) = b_i + t · delta_balance`) y
recorta la cota superior del borde (`u_j(s) = u_j − s · delta_capacidad`)
sobre la malla `[0, limite_capacidad] × [0, limite_balance]`. Cada celda se
clasifica en **entera** (hay punto de `ℤ` en la caja), **racional** (hay
punto de `ℚ` pero no de `ℤ`) o **vacía**. La separación racional/entera es
exacta: `_resolver_exacto` hace Gauss con `Fraction` y `_factible_racional`
enumera los vértices de la caja (fijando variables en sus cotas y resolviendo
los sistemas con columnas independientes), sin `float` ni redondeo
(P-171d). `EstabilidadCapacidadBalance` publica el primer corte de cada eje
(`radio_balance`, `radio_capacidad`), la **caja segura maximal**
`[0, r_c^seg] × [0, r_b^seg]` por área (desempate: capacidad y luego
balance), las `interferencias_reticulares` —celdas racionales pero no
enteras, ordenadas `(capacidad, balance)`—, los conteos y el `motivo`
(`sin_plan_entero_inicial` si la celda `(0,0)` ya es vacía,
`limite_de_malla` si la caja segura toca los dos bordes). Para `2 x₁ + 3 x₂
= 6` con `x₁ ≤ 3`, `x₂ ≤ 2`, `delta_balance = delta_capacidad = 1` y malla
`4 × 4`, los radios son `4/3`, la caja segura `[0,1] × [0,4]` y hay cuatro
interferencias `(2,2), (3,1), (3,2), (3,4)` (P-171e). La malla declara su
techo `LIMITE_MALLA = 8` y su tope de combinaciones
`LIMITE_RACIONAL = 200000`; al tocarlos publica `motivo = "limite_de_malla"`
en vez de fingir una caja infinita (P-171f). El bloque es opt-in: sin
`perturbaciones_capacidad_balance` el cuerpo del anillo 16 conserva su digest
(P-171j).

**17c — Möbius sobre `k = 3, 4` y el soporte de un acoplamiento.** El 16c
descompone el defecto de tres partes; el 17c generaliza la identidad a `k`
módulos con `_mobius_de_defectos`: dado `μ(S)` para toda máscara no vacía,
`Δ(S) = Σ_{T ⊆ S} (−1)^{|S|−|T|} μ(T)` y la inversa
`μ(S) = Σ_{T ⊆ S} Δ(T)` se reconstruyen sin pérdida (P-171g). La
transformada solo admite `k ∈ {3, 4}` y valores `int`/`Fraction`: un `float`
no es una medida exacta y se rechaza con `ContratoViolado`. Sobre esa base,
`_criterio_de_acoplamiento` clasifica un grafo de aristas entre módulos como
`arbol`, `un_ciclo`, `ciclo_parcial` u `otro` y publica el soporte de Möbius
**contenido en los subconjuntos de los cliques maximales**: en un árbol los
cliques son aristas y no sobreviven los triples; en un triángulo el clique es
el conjunto completo y sí. Un ciclo de cuatro **no** es un clique, así que el
conjunto completo no aparece en un modelo puramente arista-a-arista. La
predicción es condicional al modelo gráfico: no afirma que un `Δ_S` fuera del
soporte sea cero para un defecto arbitrario, sino que una descomposición
sobre las aristas no puede generarlo. Para el árbol `(0,1), (1,2)` con
`μ(3) = 2`, `μ(6) = 5`, `μ(7) = 7`, el triple mide `0`; para el triángulo con
`μ(7) = 13` y pares `2 + 3 + 5`, mide `3` (P-171h). Como el 16c, es una
función pura: no se cablea a `_analisis_cortes`.

**La forma vieja no se rompe.** `dual_cg` y
`perturbaciones_capacidad_balance` son opt-in y solo se emiten cuando el
flujo los declara; `estabilidades_capacidad_balance` no aparece sin malla.
Sin anillo 17 el cuerpo del anillo 16 conserva su digest byte a byte
(P-171j). Toda bandera, certificado, malla o interferencia movida a mano
levanta `ContratoViolado` (P-171i).

### Pareja fuerte, costo por celda y Möbius cableada

El anillo 18 lleva las tres piezas del 17 a su forma publicada. El 18a
certifica con una **pareja** de filas en vez de una sola, el 18b publica el
costo exacto de cada celda de la malla y el 18c cablea la transformada de
Möbius al análisis, a la serialización y al verificador autónomo.

**18a — dualidad fuerte de dos filas.** La cota escalar del 17a contrae la
relajación a un multiplicador `λ` sobre una fila. El 18a explora parejas
`(p, q)` y mide el mínimo exacto de
`w_p |(M_p x − b_p)| + w_q |(M_q x − b_q)|` sobre la **proyección exacta**
`{(M_p x, M_q x) : l ≤ x ≤ u}`, que `_proyeccion_pareja` enumera con una DP
de pares y el techo `LIMITE_FUERTE = 20000` en el producto de rangos. Si el
mínimo de una pareja iguala la distancia publicada, `_cota_fuerte_cg` devuelve
`(cota, multiplicadores_filas, divisor_cg, pareja, exploradas)` y el
certificado `metodo = "dualidad_fuerte_cg"` publica
`igualdad_fuerte = True`, `multiplicadores_filas`, `divisor_cg`,
`cota_fuerte_cg` y `pareja_fuerte`. Para `M = [[-4,-4],[-4,-4]]`,
`b = [-1,1]`, caja `[0,1]²` y pesos `[2,1]`, la distancia ponderada es `3`
en `(0,0)`; la pareja `(0,1)` con multiplicadores `(2,-1)` certifica `3`,
mientras que la mejor cota escalar solo ve `2` y el 17a devuelve `None`
(P-181a). Si ninguna pareja cierra la distancia, el 18a **no publica una
cota floja**: cede al 17a, al 16a o al barrido del 15 (P-181b). El
certificado fuerte se serializa sin duplicar `multiplicadores` ni
`cota_dual`, viaja solo con su bandera y se revalida en el verificador con
la misma enumeración (P-181c). La búsqueda es `O(m² · rango_p · rango_q)` y
cada pareja se descarta en `O(m · k)` cuando el rango excede el techo.

**18b — el costo exacto de cada celda.** La malla del 17b clasifica cada
celda como entera, racional o vacía, pero no dice **cuánto cuesta** volver a
la igualdad. El 18b añade `PerturbacionCapacidadBalance(..., detalle_celdas:
bool = False)` y, cuando está activo, publica por celda `estado`,
`costo_racional` (mínimo L1 racional exacto vía `_costo_racional_l1`),
`costo_entero` (mínimo L1 entero de `_reparacion_entera`), `brecha_celda =
costo_entero − costo_racional ≥ 0`, el testigo `testigo_x`, el `residuo` y
la `obstruccion_local` —las filas con residuo no nulo—. `estado` es `entera`
si `costo_entero = 0`, `racional` si solo el racional se anula, y `vacia` si
ninguno; una caja imposible no inventa costos y publica `None`. Para
`2 x₁ + 3 x₂ = 5`, caja `[0,2]²` y malla `4 × 4`, la celda `(capacidad 2,
balance 0)` es racional con costos `0` y `1` y brecha `1`, la celda `(2,2)`
es vacía con costos `1` y `1`, y la celda `(4,0)` es inalcanzable con costos
`None` (P-181d). Los costos no decrecen al crecer la capacidad (la caja se
encoge) y `costo_racional ≤ costo_entero` siempre (P-181f). Sin
`detalle_celdas` la función devuelve los mismos nueve elementos y el cuerpo
serializado del 17 byte a byte (P-181e). La bandera viaja en el flujo y en
la estabilidad; un costo movido a mano levanta `ContratoViolado` (P-181g).
La clave de unicidad de la malla ignora el detalle a propósito: dos
perturbaciones idénticas con distinta bandera no se pueden declarar dos
veces (P-181h).

**18c — Möbius publicada, no solo calculada.** El 17c dejó la transformada
como función pura. El 18c la cablea: cuando
`FlujoTipado.descomposicion_mobius = True`, `_analisis_cortes` toma los
módulos declarados sobre los vértices del corte en orden canónico
`(vertice, direccion)`, exige `k ∈ {3,4}` y publica `DescomposicionMobius`
con `defectos_subconjuntos` (`μ(S)`, el aumento de la distancia entera exacta
al desplazar `S`), `dividendos_mobius` (`Δ(S)`), `clase_topologica` y
`soporte_en_cliques` del grafo de acoplamiento declarado, más los
`acoplamientos` normalizados. La verificación no confía en la lista: recalcula
la distancia de cada subconjunto con `_reparacion_entera`, la transformada
con `_mobius_de_defectos`, la clase con `_criterio_de_acoplamiento` y el
soporte con los cliques maximales. Para tres perturbaciones
`("V",1),("V",2),("V",3)` y el árbol `(0,1),(1,2)`, `μ({2,3}) = 1`,
`Δ({2,3}) = 1`, `Δ({1,2,3}) = −1`, la clase es `arbol` y el soporte
`(1,2,3,4,6)`; la inversa `μ(S) = Σ_{T⊆S} Δ(T)` reconstruye cada máscara
(P-181i). Si `k ∉ {3,4}`, la caja es infinita o un subconjunto no tiene
reparación exacta, no se publica una transformada parcial: el resultado es
`None`. Sin la bandera no aparece `descomposiciones_mobius` ni la clave en el
flujo; un dividendo o una clase movidos a mano levantan `ContratoViolado`
(P-181j). El verificador autónomo recompone las tres piezas sin importar
`protocol`.

**La forma vieja no se rompe.** `dualidad_fuerte`, `detalle_celdas` y
`descomposicion_mobius` son opt-in. Sin ellos, el cuerpo serializado y el
digest de los anillos 5 a 17 son idénticos byte a byte (P-181b, P-181e,
P-181j). Toda bandera, certificado, celda o dividendo movido a mano levanta
`ContratoViolado` (P-181c, P-181g, P-181j).

### Rango 2, curvatura de malla y nervio de acoplamiento

El anillo 19 lleva las tres piezas del 18 un paso más allá: el 19a certifica
con dos residuales **agregados** en vez de dos filas, el 19b lee la geometría
discreta de la malla y el 19c publica el primer número de Betti del nervio de
acoplamiento con su teorema de anulamiento.

**19a — dualidad fuerte de rango 2.** El 18a minimiza la suma L1 de dos filas
originales. Con tres o más filas, una cota de rango 2 puede repartir los pesos
entre dos residuales agregados: para una partición de las filas activas en dos
grupos no vacíos `A` y `B`, y multiplicadores `a_i = w_i · signo(r_i)` en `A`
y `b_i = w_i · signo(r_i)` en `B`, la desigualdad triangular da
`|Σ_{A} a_i r_i| + |Σ_{B} b_i r_i| ≤ Σ_i w_i |r_i| = d(x)`. El mínimo del lado
izquierdo sobre la caja entera es una cota inferior de `d*_Z`; si en el testigo
iguala la distancia completa, la partición certifica el óptimo sin barrer. La
proyección exacta de los dos vectores agregados se enumera con
`_proyeccion_dos_vectores`, el mismo DP del 18a generalizado, bajo el techo
`LIMITE_RANGO2 = 20000` en el número de particiones y en el producto de rangos.
Para `M = [[-3],[-3],[-3]]`, `b = [-2,-2,-2]`, caja `[0,2]` y pesos unitarios,
la distancia es `3`; la mejor pareja del 18a solo cierra `2` y devuelve `None`,
mientras que la partición `((0),(1,2))` con multiplicadores `(-1,-1,-1)`
certifica `3` (P-191a). El certificado `metodo = "dualidad_fuerte_rango2"`
publica `pasos_cg = 2`, `cota_cg_rango2`, `grupos_rango2`, `igualdad_rango2`,
`divisor_cg` y los multiplicadores por fila. Si hay menos de tres residuos no
nulos —o una fila activa no existe— el 19a **cede al 18a** sin publicar una
cota floja (P-191b). La bandera viaja en el flujo, se revalida en el
verificador y un valor no booleano levanta `ContratoViolado` (P-191c).

**19b — curvatura mixta y frente de Pareto.** La malla del 18b publica el
costo de cada celda pero no su forma. El 19b añade
`PerturbacionCapacidadBalance(..., geometria_malla: bool = False)`, que exige
`detalle_celdas = True` —sin celdas no hay geometría que leer— y publica
`GeometriaMalla` con `monotonia_capacidad`, `monotonia_balance`
(`no_decreciente`, `no_monotona` o `indefinida` si no hay celdas contiguas
comparables), `choques_superaditivos` y `frontera_pareto_entera`. La curvatura
mixta discreta es la diferencia cruzada
`κ(t,s) = C(t,s) + C(t+1,s+1) − C(t+1,s) − C(t,s+1)` sobre el costo entero;
solo se publican los choques estrictamente positivos (superaditivos), porque
son los que impiden que dos pasos separados se paguen como uno. La frontera de
Pareto conserva los pares `(costo_entero, costo_racional)` que ningún otro par
domina en ambas coordenadas. Para `2x₁ + 3x₂ = 5`, caja `[0,2]²` y malla
`4 × 4`, la capacidad es no decreciente, el balance no monótono, los choques
son `((0,1,1),(1,2,2))` y la frontera publica `(0, 0)` (P-191d). Sin
`geometria_malla` la función devuelve los mismos nueve elementos del 17 y el
cuerpo serializado byte a byte; con la bandera y sin detalle, el contrato se
rompe (P-191e). Los choques se recalculan celda a celda y ningún par de la
frontera está dominado (P-191f). La geometría viaja en el flujo y en la
estabilidad, el verificador la recompone y una lista de choques movida a mano
levanta `ContratoViolado` (P-191g).

**19c — nervio de acoplamiento y `b₁`.** El 18c publicó la transformada de
Möbius sobre los módulos del corte; el 19c mira el grafo que la sostiene. Con
`FlujoTipado.descomposicion_mobius = True`, `_homologia_del_nervio` construye
el grafo no dirigido sobre `{0, …, k−1}` con las aristas declaradas, cuenta sus
componentes conexas `c` y publica `b₁ = |E| − |V| + c`, más `es_bosque`
(`b₁ = 0`) y `anulamiento_orden_superior`. El teorema de anulamiento del bosque
afirma que un nervio sin ciclos no puede sostener un dividendo de Möbius de
orden tres o más sobre un clique: todo subconjunto de tres módulos contiene una
arista ausente. La bandera es `True` solo si el nervio es un bosque **y** todo
dividendo de orden `≥ 3` con soporte de clique vale cero; un nervio con ciclo
no certifica el teorema aunque sus dividendos de clique se anulen, porque la
hipótesis falló. Para tres módulos `("V",1),("V",2),("V",3)` y el árbol
`(0,1),(1,2)`, `c = 1`, `b₁ = 0` y `anulamiento_orden_superior = True` aunque
`Δ({1,2,3}) = −1` se apoya en una máscara de tres bits que no es clique
(P-191i). Para el triángulo, `b₁ = 1`, `es_bosque = False` y la bandera cae
(P-191j). Una arista repetida se normaliza, una arista fuera de rango o un
lazo levantan `ContratoViolado` (P-191h). El verificador autónomo recompone el
nervio, los componentes y el anulamiento sin importar `protocol`.

**La forma vieja no se rompe.** `dualidad_fuerte_rango2` y `geometria_malla`
son opt-in y solo se emiten cuando el flujo los declara. Sin anillo 19 el
cuerpo serializado y el digest de los anillos 5 a 18 son idénticos byte a byte
(P-191c, P-191e, P-191g). El verificador autónomo recompone las tres piezas y
refuta cualquier bandera, geometría o Betti movido a mano (P-191c, P-191g,
P-191j).

### Rango CG minimal, energía telescópica y ciclos fundamentales

El anillo 20 cierra el arco de Chvátal–Gomory: el 20a pregunta **cuánto rango
hace falta** en vez de usar todo el disponible, el 20b convierte la malla en
un objeto con energía y teorema telescópico, y el 20c publica una base explícita
de ciclos del nervio en lugar de solo su primer número de Betti.

**20a — rango CG minimal.** Los anillos 17 a 19 miden cotas de rango 0, 1 y 2
por separado; el 20a las ordena. Con
`FlujoTipado.rango_cg_minimal = True`, `_rango_cg_minimal` evalúa tres cotas
inferiores crecientes y certifica la primera que **iguala** la distancia
entera:
`cota_rango_0 = ceil(d_Q)` (el techo de la distancia L1 racional),
`mejor_cota_rango_1 = max(clausura CG de una fila 17a, proyección de una pareja
18a)` y `cota_rango_2 = max(rango 1, dos grupos agregados 19a)`. El certificado
`metodo = "rango_cg_minimal"` publica `rango_cg_minimal`, `pasos_cg = rango`,
las tres cotas, `cota_dual = distancia` y
`irreducible_a_rango_inferior = rango > 0`. El testigo se toma del ayudante que
cierra: la pareja fuerte prefiere sobre la clausura dual en rango 1 y la
partición de dos grupos en rango 2. Si ninguna cota de rango `≤ 2` alcanza la
distancia —o se agota `LIMITE_RANGO2 = 20000`— devuelve `None` y el certificado
**cede** al barrido lexicográfico sin publicar una cota floja.
Para `M = [[-3],[-3]]`, `b = [-2,-2]`, caja `[0,1]` y pesos unitarios, la
relajación racional da `0`, la pareja `(0,1)` cierra `2` con
`multiplicadores_filas = (-1,-1)` y `divisor_cg = 6` (P-201b). Para
`[[-3,-3]]` repetida tres veces con `b = [-2,-2,-2]`, la pareja solo ve `2`,
pero la clausura dual alcanza `3` con `modulo = 9`,
`rango_cg = (0,18)`, `base_cg = 9` y `alcanzables_cg = (0,9,18)` (P-201c).
Con `b = [-2,-2,1]` las cotas de rango 0 y 1 se quedan en `3`; solo la
partición `((0,1),(2,))` con multiplicadores `(1,1,-1)` y `divisor_cg = 3` sube
a `5` y certifica (P-201d). Una caja `[[-4,-4],[-4,-4],[-4,-4],[-4,1]]` con
`b = [-2,-2,0,1]` exige `5` que ningún rango `≤ 2` alcanza, y el método cede
(P-201e). Una cota que no iguala la distancia nunca firma (P-201f). La bandera
viaja en el flujo, se revalida y un valor no booleano o una cota movida a mano
levantan `ContratoViolado` (P-201g).

**20b — energía de malla y teorema telescópico.** La geometría del 19b publica
la curvatura mixta por bloque; el 20b la **suma** y la ata a la frontera. Con
`PerturbacionCapacidadBalance(..., energia_malla = True)` —que exige
`geometria_malla = True` y, por tanto, `detalle_celdas = True`— la malla añade
`EnergiaMalla` con `curvatura_acumulada = Σκ(t,s)`, `borde_telescopico` (la
misma suma reescrita como incidencia orientada `+ − − +` de los vértices),
`identidad_telescopica = (curvatura_acumulada == borde_telescopico)`,
`excedente_marginal` (suma de curvaturas positivas), `deficit_marginal` (suma de
las negativas), `excedente_neto = curvatura_acumulada`, la
`celdas_envolvente_pareto` y el `excedente_pareto_vs_caja` (costo entero de las
celdas de Pareto fuera de la caja segura; `-1` en un eje significa que la caja
no existe). En un rectángulo lleno la incidencia solo deja las cuatro esquinas,
así que la identidad se reduce a
`C(0,0) + C(T,S) − C(T,0) − C(0,S) = Σκ`; con celdas ausentes describe la
frontera de la unión de bloques completos. Para `2x₁ + 3x₂ = 5`, caja `[0,2]²`
y malla `4 × 4`, la curvatura acumulada es `1`, el borde telescópico también
`1`, `excedente_marginal = 3`, `deficit_marginal = −2` y
`excedente_neto = 1` (P-201h). Sin `detalle_celdas` el detalle serializado sigue
siendo `()` pero la energía se calcula igual; con la bandera y sin geometría el
contrato se rompe (P-201i). La energía viaja, se recomputa y una curvatura
movida a mano levanta `ContratoViolado` (P-201i).

**20c — bosque generador y ciclos fundamentales.** El 19c publicó `b₁`; el 20c
publica **qué** ciclos lo generan. `_bosque_y_ciclos_del_nervio` construye un
bosque generador determinista (aristas en orden canónico, unión–búsqueda) y, por
cada arista que no entra al bosque, el ciclo fundamental único que cierra con el
camino del bosque. `DescomposicionMobius` añade `bosque_generador`,
`ciclos_fundamentales` (cada ciclo como secuencia de vértices orientada) y
`soporte_en_ciclos` (las máscaras de módulos que algún ciclo toca), de modo que
`|ciclos_fundamentales| = b₁` y su unión con el bosque reconstruye el nervio.
Para el triángulo `(0,1),(0,2),(1,2)` el bosque es `((0,1),(0,2))` y el único
ciclo fundamental `((1,0,2),)` con `soporte_en_ciclos = (6,7)` (P-201j); para el
árbol `(0,1),(1,2)` el bosque es todo el nervio y no hay ciclos. Una arista
fuera de rango o un lazo levantan `ContratoViolado`, y una lista de ciclos
movida a mano rompe el digest (P-201j).

**La forma vieja no se rompe.** `rango_cg_minimal` y `energia_malla` son
opt-in y solo se emiten cuando el flujo los declara. Sin anillo 20 el cuerpo
serializado y el digest de los anillos 5 a 19 son idénticos byte a byte
(P-201g, P-201i). `_homologia_del_nervio` conserva su tupla de seis elementos
por defecto; solo la descomposición de Möbius pide `con_ciclos = True`. El
verificador autónomo recompone el rango, la energía y los ciclos y refuta
cualquier bandera, curvatura o ciclo movido a mano (P-201g, P-201i, P-201j).

### Brecha CG exacta, régimen de curvatura y Gram de ciclos

El anillo 21 lee los objetos del 20 como invariantes **globales**: el 21a
descompone la brecha entera en partes exactas, el 21b clasifica la superficie de
costo como régimen y mide el precio de romper su frontera, y el 21c ata los
ciclos a su incidencia arista a arista con la matriz de Gram y el rango sobre
`F₂`.

**21a — descomposición de la brecha CG.** Los anillos 17 a 20 certifican el
rango que cierra la distancia; el 21a publica **de dónde viene cada unidad** de
esa brecha. Con `FlujoTipado.descomposicion_brecha_cg = True` —que exige
`rango_cg_minimal = True`— `_rango_cg_minimal` añade al certificado
`delta_rango_0 = ceil(d_Q) − d_Q ∈ [0,1)` (la parte puramente racional),
`delta_rango_1 = c_1 − c_0` (el salto entero del rango 1 sobre el 0),
`delta_rango_2 = c_2 − c_1` (el salto del rango 2 sobre el 1),
`delta_residual_superior = d_Z − c_2` (lo que ningún rango `≤ 2` explica) y
`filas_activas_cg` (las filas que agrega la cota que firma). La identidad exacta
`delta_0 + delta_1 + delta_2 + delta_residual = d_Z − d_Q` cierra por
construcción. Para `M = [[2]]`, `b = [-1]` el rango 0 ya es entero y todos los
saltos valen `0`; para `M = [[-2],[-1]]`, `b = (-1,-1)` la relajación cae en
`1/2` y `delta_rango_0 = 1/2`. La pareja fuerte `[[-3],[-3]]` con
`b = (-2,-2)` aporta `delta_rango_1 = 2` y `filas_activas_cg = 2` (P-211b); la
clausura dual de tres filas idénticas aporta `delta_rango_1 = 3` y
`filas_activas_cg = 3` (P-211d); la partición con `b = (-2,-2,1)` aporta
`delta_rango_2 = 2` y `filas_activas_cg = 3` (P-211c). La bandera viaja, se
revalida, un no booleano o una descomposición sin rango CG levantan
`ContratoViolado`, y un salto movido rompe el digest (P-211e).

**21b — régimen de curvatura y saltos de frontera.** La energía del 20b separa
la curvatura positiva de la negativa; el 21b la lee como un **régimen** de la
superficie entera. Con `PerturbacionCapacidadBalance(..., regimen_malla = True)`
—que exige `energia_malla = True` y, por tanto, `geometria_malla = True` y
`detalle_celdas = True`— la malla añade `RegimenMalla`:
`regimen_curvatura ∈ {aditivo_separable, supermodular_global, submodular_global,
mixto}` es aditivo si `excedente_marginal = deficit_marginal = 0`, supermodular
si solo hay excedente, submodular si solo déficit y mixto si conviven;
`flujo_superaditivo = excedente_marginal ≥ 0` y
`flujo_subaditivo = deficit_marginal ≤ 0` suman la curvatura acumulada.
`saltos_frontera_pareto` recorre la envolvente de Pareto de pares
`(costo_entero, costo_racional)` y, por cada celda suya, publica
`(t, s, min Δ)` con el menor incremento entero no negativo al pisar un vecino
inmediato `(t+1,s)` o `(t,s+1)` que ya cae fuera de la envolvente; un vecino más
barato no es una ruptura y no se publica. Un plano da `aditivo_separable`;
`C = [[0,1],[1,5]]` da `supermodular_global` con salto `(0,0,1)`; y
`C = [[0,2],[2,1]]` da `submodular_global` con salto `(0,0,2)` (P-211f). La
malla real `2x₁ + 3x₂ = 5` con caja `[0,2]²` y malla `4 × 4` da `mixto`,
`flujo_superaditivo = 3`, `flujo_subaditivo = −2` y cinco saltos
`(1,2,1), (2,1,1), (2,4,1), (3,0,1), (3,3,1)` (P-211g). El régimen viaja, se
recomputa, exige la energía y un flujo movido levanta `ContratoViolado`
(P-211h).

**21c — Gram de ciclos y rango sobre `F₂`.** El 20c publica qué ciclos generan
`b₁`; el 21c mide cómo se solapan. Con `FlujoTipado.gram_ciclos = True` —que
exige `descomposicion_mobius = True`— y `B_C` la incidencia ciclo-arista en
`{0,1}` de los ciclos fundamentales, `DescomposicionMobius` publica
`matriz_gram_ciclos = B_C B_C^T` (simétrica, con diagonal positiva),
`rango_ciclos_f2 = rango_{F₂}(B_C)`, que debe igualar `betti_1`,
`ciclos_disjuntos_en_aristas` (`G` diagonal) y `solapamiento_maximo_aristas`
(el mayor `G_ij` fuera de la diagonal). Para el triángulo `(0,1),(0,2),(1,2)` el
Gram es `((3,),)`, rango `1`, disjunto y solapamiento `0`; dos triángulos que
comparten solo el vértice `2` dan `((3,0),(0,3))`, rango `2`, disjuntos; y dos
triángulos que comparten la arista `(0,1)` dan `((3,1),(1,3))`, rango `2` y
solapamiento `1` (P-211i). La matriz viaja, se recomputa, exige Möbius y una
matriz movida a mano rompe el digest (P-211j).

**La forma vieja no se rompe.** `descomposicion_brecha_cg`, `regimen_malla` y
`gram_ciclos` son opt-in y solo se emiten cuando el flujo los declara. Sin
anillo 21 el cuerpo serializado y el digest de los anillos 5 a 20 son idénticos
byte a byte (P-211e, P-211h, P-211j). `_homologia_del_nervio` conserva sus
tuplas de 6 y 8 elementos; solo `con_gram = True` devuelve los 12. El
verificador autónomo recompone las tres piezas y refuta cualquier bandera,
salto, régimen o matriz movida a mano (P-211e, P-211h, P-211j).

### Espectro exacto del Gram de ciclos

El anillo 22 lee la matriz de Gram del 21c como un objeto **aritmético**
completo. La matriz `G = B_C B_C^T` es simétrica, entera y definida positiva
porque sus filas son una base de ciclos; el anillo 22 publica sus invariantes
sin calcular una sola raíz y sin tocar `float`. Tres banderas opt-in lo
activan, todas exigen `gram_ciclos = True`: `espectro_gram`, `congruencia_gram`
y `smith_gram`.

**22a — polinomio característico exacto.** Con `espectro_gram = True`,
`DescomposicionMobius.espectro_gram` publica `polinomio_caracteristico`, los
coeficientes enteros de `det(xI − G)` de mayor a menor grado y mónicos, junto
con `traza`, `determinante`, `rango` y `norma_frobenius`. El polinomio se
obtiene por las identidades de Newton sobre `tr(G^k)`, con divisiones exactas
comprobadas; después se verifica Cayley–Hamilton `p(G) = 0` con aritmética
entera. La identidad `det = (−1)^n p_n` y `traza = −p_1` cierran la lectura.
Para el triángulo `G = ((3,),)` el polinomio es `x − 3`; para K4,
`G = ((3,1,1),(1,3,1),(1,1,3))`, es `x³ − 9x² + 24x − 20`, con traza `9`,
determinante `20` y norma de Frobenius `33` (P-221a).

**22b — congruencia e inercia.** Con `congruencia_gram = True` se publican
`menores_principales` (los determinantes de las submatrices principales
`1..n`), `pivotes_congruencia` (los cocientes `m_k / m_{k−1}`, que son la
diagonal `D` de `G = L D L^T`) e `inercia_positiva/negativa/cero` de Sylvester.
Los pivotes multiplican exactamente el determinante y la inercia debe ser
`(n, 0, 0)`: un pivote nulo o negativo refuta la lectura del Gram como forma
definida positiva. K4 da menores `(3, 8, 20)` y pivotes `(3, 8/3, 5/2)`, cuyo
producto es `20` (P-221b).

**22c — invariantes de Smith y torsión par.** Con `smith_gram = True` se
publican `invariantes_smith` `d_1 | d_2 | ... | d_n` calculados como cocientes
de los divisores determinantes `Δ_k` (el mcd de los menores de orden `k`),
`rango_gram_f2 = #{d_i impar}`, `deficit_f2_gram = n − rango_gram_f2` y
`valuacion_2_gram = Σ v₂(d_i)`. Aquí está el contenido que el 21c no podía
ver: `rank_{F₂}(B B^T)` puede ser **menor** que el rango entero. Para K4 los
invariantes son `(1, 2, 10)`, el rango sobre `F₂` es `1` y el déficit es `2`:
dos unidades del retículo de ciclos son torsión par, y `v₂(20) = 2` lo
confirma. El triángulo da `(3,)` con déficit `0`; dos triángulos que comparten
arista dan `(1, 8)` con déficit `1`; y dos triángulos disjuntos dan `(3, 3)` con
rango `F₂` `2` y déficit `0` (P-221c).

**La forma vieja no se rompe.** Las tres banderas son opt-in y solo se emiten
cuando el caudal las declara junto con `gram_ciclos`; sin ellas
`DescomposicionMobius.espectro_gram` es `None` y el cuerpo serializado y el
digest de los anillos 5 a 21 son idénticos byte a byte (P-221j). El verificador
autónomo recompone el polinomio, la congruencia y los invariantes de Smith, y
refuta cualquier bandera, polinomio, pivote, invariante o déficit movido a mano
(P-221f, P-221h, P-221i).

### Gram orientado, Hodge mínimo y cotas espectrales

El anillo 23 corrige una carencia del 21c y del 22: el Gram `G = B_C B_C^T` con
incidencia `{0,1}` no distingue una arista recorrida en un sentido de la misma
arista recorrida en el otro, y por eso `det(G)` **no** es el número de bosques
generadores (para K4 vale `20`, no `16`). La orientación canónica `(min, max)`
de cada arista convierte `B_C` en una incidencia con signos
`B̃_C ∈ {−1,0,+1}`; el Gram orientado `G̃ = B̃_C B̃_C^T` es entero, simétrico y
definido positivo, y su determinante sí cuenta bosques. Tres banderas opt-in lo
activan en cascada: `gram_orientado` (exige `gram_ciclos`), `hodge_ciclos`
(exige `gram_orientado`) y `cotas_espectrales_gram` (exige `hodge_ciclos`).

**23a — Gram orientado y bosques generadores.** Con `gram_orientado = True`,
`DescomposicionMobius.gram_orientado` publica `matriz_incidencia` `B̃_C`,
`matriz_gram` `G̃`, `bosques_generadores = τ(Γ) = det(G̃)`,
`determinante_no_orientado` `det(G)`, la brecha
`diferencia_det_paridad = det(G) − τ(Γ)`, los `invariantes_smith_orientado`, y
las dos lecturas sobre `F₂`: `rango_orientado_f2`/`deficit_f2_orientado` de
`B̃_C mod 2` y `rango_gram_orientado_f2`/`deficit_gram_orientado_f2` de
`G̃ mod 2`, más `valuacion_2_orientada`. El determinante se contrasta por
separado con el teorema de Kirchhoff (menor del laplaciano por componente
conexa). Para K4, `B̃_C` es `((−1,1,0,−1,0,0),(−1,0,1,0,−1,0),(0,−1,1,0,0,−1))`,
`G̃ = ((3,1,−1),(1,3,1),(−1,1,3))`, `τ = 16` frente a `det(G) = 20`, brecha `4`,
Smith `(1,4,4)`, `B̃_C` con rango `F₂` `3` y déficit `0`, y `G̃ mod 2` —la
matriz de unos— con rango `F₂` `1` y déficit `2` (P-231a, P-231b, P-231c).
Las dos lecturas `F₂` se publican separadas porque miden objetos distintos: la
incidencia conserva el rango, el Gram lo pierde; confundirlas sería publicar
como defecto de los ciclos lo que es torsión par del retículo.

**23b — flujo armónico mínimo de Hodge.** Con `hodge_ciclos = True` se publica
la adjunta entera `adj(G̃)` (con `G̃ · adj(G̃) = τ I`), la holonomía
`w = (1,…,1)`, el flujo armónico
`f_arm = (1/τ) B̃_C^T adj(G̃) w ∈ Q^{|E|}` y la energía
`E_Hodge(w) = (1/τ) w^T adj(G̃) w ∈ Q_{≥0}`. El flujo se verifica contra la
holonomía, `B̃_C f_arm = w`, y su norma cuadrada se compara exactamente con la
energía. Para K4, `adj(G̃) = ((8,−4,4),(−4,8,−4),(4,−4,8))`,
`f_arm = (−1/2, 0, 1/2, −1/2, 0, −1/2)` y `E_Hodge = 1` (P-231f).

**23c — cotas espectrales racionales exactas.** Con
`cotas_espectrales_gram = True` se publican `λ_min_cota = τ / tr(adj(G̃))`,
`λ_max_cota = tr(G̃)` y `κ_cota = λ_max_cota / λ_min_cota`, junto al
`polinomio_caracteristico_orientado`. La lectura se cierra con
`0 < λ_min_cota ≤ λ_max_cota`, `χ_G̃(0) = (−1)^{b₁} τ ≠ 0`, Cayley–Hamilton y
la traza como segundo coeficiente. Estas cotas son racionales exactas, no
aproximaciones: no se calcula ninguna raíz. Para K4, `tr(adj(G̃)) = 24`,
`λ_min_cota = 2/3`, `λ_max_cota = 9`, `κ_cota = 27/2` y el polinomio es
`x³ − 9x² + 24x − 16` (P-231f, P-231h).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas los campos del 23 no se emiten y el cuerpo serializado y
el digest de los anillos 5 a 22 son idénticos byte a byte (P-231j). El
verificador autónomo recompone la orientación, la adjunta, el flujo, la energía
y las cotas, y refuta cada campo movido a mano, una bandera sin su dependencia
o un booleano falso (P-231e, P-231g, P-231h, P-231i).

### Descomposición de Hodge–Helmholtz, proyector de Foster y gauge

El anillo 24 descompone el flujo de la interfaz en su parte **cíclica**
(solenoidal, de divergencia nodal nula) y su parte **gradiente** (armónica
nula, sin holonomía). Tres banderas opt-in siguen la cascada del 23:
`hodge_helmholtz` (exige `cotas_espectrales_gram`), `proyector_hodge_foster`
(exige `hodge_helmholtz`) y `cotas_potencia_gram` (exige
`proyector_hodge_foster`).

**24a — Hodge–Helmholtz discreto.** La incidencia nodo–arista orientada
`D ∈ Z^{|V|×|E|}` pone `−1` en el vértice menor y `+1` en el mayor de cada
arista; como `D B̃_C^T = 0`, toda circulación de ciclos es solenoidal. Sobre el
flujo canónico `f = (1,…,1)` se define
`f_ciclo = (1/τ) B̃_C^T adj(G̃)(B̃_C f)` y `f_grad = f − f_ciclo`, y se verifica
`D f_ciclo = 0`, `B̃_C f_grad = 0`, la ortogonalidad `f_ciclo · f_grad = 0` y el
Pitágoras discreto `‖f‖² = ‖f_ciclo‖² + ‖f_grad‖²`. Se publican
`energia_total`, `energia_gradiente`, `energia_ciclica` y
`razon_frustracion_ciclica = E_ciclo / E_total ∈ [0,1]`. Para K4,
`f_ciclo = (1/2, 0, −1/2, 1/2, 0, 1/2)`,
`f_grad = (1/2, 1, 3/2, 1/2, 1, 1/2)`, energías `6/5/1` y razón `1/6`
(P-241a, P-241b).

**24b — proyector escalado y ley de Foster.** Con
`proyector_hodge_foster = True` se publica
`Π_C = B̃_C^T adj(G̃) B̃_C ∈ Z^{|E|×|E|}` y `Π_grad = τI − Π_C`, con
`Π_C² = τΠ_C`, `Π_grad² = τΠ_grad`, `Π_C Π_grad = 0`, las trazas
`tr(Π_C) = τ b₁` y `tr(Π_grad) = τ(|V|−c)`, y las resistencias efectivas de
Foster `R_eff(e) = (Π_grad)_{ee}/τ ∈ Q ∩ [0,1]`, cuya suma es exactamente
`Σ_e R_eff(e) = |V| − c`. Para K4, `τ = 16`, ambas trazas valen `48`, las seis
resistencias valen `1/2` y la suma `3 = 4 − 1` (P-241c).

**24c — invariancia de gauge y refinamiento cuadrático.** Con
`cotas_potencia_gram = True` se aplica un cambio determinista de base de ciclos
`U ∈ GL_{b₁}(Z)` (`det U = ±1`): `B̃_C ↦ U B̃_C`, `G̃ ↦ U G̃ U^T`, y se verifica
que `Π_C` y `R_eff` quedan **invariantes**. Sin calcular raíces, la traza
cuadrada refina las cotas lineales:
`λ_min_cuad = τ / ⌈√tr(adj(G̃)²)⌉` y
`λ_max_cuad = ⌈√tr(G̃²)⌉`, certificando
`λ_min_lin ≤ λ_min_cuad ≤ λ_max_cuad ≤ λ_max_lin` y el signo constante de
`χ_G̃(x)` fuera del intervalo (`χ(x_alto) > 0`,
`(−1)^{b₁} χ(x_bajo) > 0` con `x_alto = λ_max_cuad + 1`,
`x_bajo = ⌊λ_min_cuad⌋ − 1`). Para K4, `tr(G̃²) = 33`, `tr(adj²) = 288`,
`λ_min_cuad = 16/17`, `λ_max_cuad = 6` y `κ_cuad = 51/8` (P-241f).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 24 y el cuerpo serializado
y el digest de los anillos 5 a 23 son idénticos byte a byte (P-241j). El
verificador autónomo recompone la incidencia, el flujo, el proyector, las
resistencias, el gauge y las cotas cuadráticas, y refuta cada campo movido a
mano, una bandera sin su dependencia o un booleano falso (P-241d, P-241e,
P-241g, P-241h, P-241i).

### Laplaciano nodal, cirugía de Kirchhoff y dualidad nodal–cíclica

El anillo 25 cierra la dualidad entre el laplaciano nodal `L = D D^T` y el
Gram orientado de ciclos `G̃ = B̃_C B̃_C^T`. Tres banderas opt-in siguen la
cascada del 24: `laplaciano_foster_global` (exige `cotas_potencia_gram`),
`cirugia_kirchhoff` (exige `laplaciano_foster_global`) y
`dualidad_matrix_tree` (exige `cirugia_kirchhoff`).

**25a — laplaciano nodal y pseudoinversa exacta.** Con
`laplaciano_foster_global = True` se publica `L = D D^T ∈ Z^{|V|×|V|}` y su
pseudoinversa de Moore–Penrose `L^+ ∈ Q^{|V|×|V|}`, calculada por componente
con `L_C^+ = (L_C + J_m/m)^{-1} − J_m/m` (el vértice aislado aporta el bloque
`0`). Se certifican `L L^+ L = L`, `L^+ L L^+ = L^+`, la simetría y las filas
nulas. El potencial armónico `φ = L^+(D f)` reconstruye exactamente la parte
gradiente del anillo 24: `D^T φ = f_grad`. La matriz de resistencia nodal
`R_nodal(u,v) = (e_u − e_v)^T L^+ (e_u − e_v)` cumple la desigualdad triangular
sobre cada componente, coincide con `R_eff(e)` en cada arista y su índice de
Kirchhoff cierra `Kf(C_r) = Σ_{u<v} R_nodal(u,v) = |C_r| tr(L^+_{C_r})`. Para
K4, `L^+` tiene `3/16` en la diagonal y `−1/16` fuera, `φ = (−3/4,−1/4,1/4,3/4)`
y `Kf = 3`; para el triángulo, `Kf = 2`; para una sola arista, `Kf = 1`
(P-251a, P-251b, P-251c).

**25b — cirugía de borrado–contracción.** Con `cirugia_kirchhoff = True` se
publican, por arista `e` de la componente `C_e`, los conteos exactos
`τ(Γ\e)` (borrar la arista conservando vértices; `0` si es puente) y
`τ(Γ/e)` (contraer sus extremos, preservando aristas paralelas y descartando
lazos), con el factor `F_e` de las demás componentes. Se certifica
`τ(Γ\e) + τ(Γ/e) = τ(Γ)`, la ley de resistencia `τ(Γ/e) = τ(Γ)·R_eff(e)` y la
marca `es_puente`. En K4 las seis aristas dan `16 = 8 + 8`; en K3, `3 = 1 + 2`;
en un puente, `1 = 0 + 1` (P-251d).

**25c — dualidad nodal–cíclica.** Con `dualidad_matrix_tree = True` se
comprueba en enteros puros que **todo** cofactor del laplaciano nodal
`L_{C_r} = D_{C_r}D_{C_r}^T` vale `τ(C_r)` y que ese valor coincide con
`det(G̃_{C_r})`, el determinante del Gram orientado restringido a las aristas de
la componente. Se publican `cofactores_uniformes = True` y
`equivalencia_nodal_ciclica = True`. En K4 los cuatro cofactores valen
`16 = det(G̃)`; en K3, `3 = det(G̃)` (P-251e).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 25 y el cuerpo serializado
y el digest de los anillos 5 a 24 son idénticos byte a byte (P-251j). El
verificador autónomo recompone la pseudoinversa, el potencial, las
resistencias, la cirugía y los cofactores, y refuta cada campo movido a mano,
una bandera sin su dependencia o un booleano falso (P-251f, P-251g, P-251h,
P-251i).

### Zeta espectral, zeta de Ihara–Bass y curvatura de Ricci–Forman

El anillo 26 lee el laplaciano nodal del 25 como un operador espectral y
publica tres piezas que solo existen en aritmética exacta. Tres banderas
opt-in continúan la cascada: `zeta_espectral_laplaciano` (exige
`dualidad_matrix_tree`), `zeta_ihara_bass` (exige `zeta_espectral_laplaciano`)
y `curvatura_ricci_forman` (exige `zeta_ihara_bass`).

**26a — la zeta espectral del laplaciano.** El laplaciano nodal `L = D D^T`
es semidefinido positivo y su zeta espectral no necesita raíces: el número de
valores propios positivos es el rango, `ζ(0) = |V| − c`. Se publican los
momentos enteros `ζ(−k) = tr(L^k)` para `k = 1, 2, 3`, la parte polar
`ζ(1) = tr(L^+) = Σ_r Kf(C_r)/|C_r|` como `Fraction` y el determinante
regularizado `det*(L) = Π_{λ>0} λ`. La identidad de Kirchhoff, componente a
componente, da `det*(L_{C_r}) = |C_r| τ(C_r)` y `Kf(C_r) = |C_r| tr(L^+_{C_r})`,
de modo que ambos lados se certifican en enteros y `Fraction`. Para K4,
`ζ(0) = 3`, los momentos son `12, 48, 192`, la parte polar `3/4` y
`det* = 64 = 4 · 16`; para el camino `P₃` valen `4, 10, 28`, `4/3` y `3`; para
una sola arista, `2, 4, 8`, `1/2` y `2` (P-261a, P-261b).

**26b — la zeta de Ihara–Bass como polinomio entero.** La identidad de Bass
escribe

    Z_Γ(u)^{−1} = (1 − u²)^{|E|−|V|} det(I − uA + u²(D − I)) ∈ Z[u].

El motor calcula el determinante sobre `Z[u]` por Bareiss entero, multiplica
por `(1 − u²)` la potencia exacta y trata las componentes sin ciclo como
`1` (la zeta trivial), evitando exponentes negativos. Certifica el término
constante `1`, el grado a lo sumo `2|E|` y, si el nervio tiene algún ciclo,
`Z^{−1}(1) = 0`; en un bosque, `Z^{−1}(1) = 1`. La igualdad polinómica se
contrasta en `2|E| + 1` puntos enteros con el determinante entero, cota que la
vuelve rigurosa. Para K4,
`Z^{−1} = 1 − 8u³ − 6u⁴ + 16u⁶ + 24u⁷ − 3u⁸ − 16u⁹ − 24u¹⁰ + 16u¹²`, con orden
de anulación `3` en `u = 1` y coeficiente `256`; para K3, `1 − 2u³ + u⁶`, orden
`2` y coeficiente `9`; para C4, `1 − 2u⁴ + u⁸`, orden `2` y coeficiente `16`;
para un árbol, `1` (P-261c, P-261d).

**26c — la curvatura de Ricci–Forman.** Para una arista `e = uv` con `t(e)`
triángulos que la contienen,

    Ric_F(e) = 4 − deg(u) − deg(v) + 3 t(e),

y la curvatura escalar de un vértice es `Scal_F(v) = Σ_{e ∋ v} Ric_F(e)`. La
suma total cierra en enteros puros:

    Σ_e Ric_F(e) = 4|E| − Σ_v deg(v)² + 9T,

con `T` el número de triángulos. En K4 cada arista vale `+4`, la escalar `+12`
por vértice y el total `+24`; en K3 cada arista vale `+3` y el total `+9`; en
un único enlace el total vale `+2`; en C4 todo vale `0` (P-261e).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 26 y el cuerpo serializado
y el digest de los anillos 5 a 25 son idénticos byte a byte (P-261j). El
verificador autónomo recompone la zeta espectral, el polinomio de Ihara–Bass y
la curvatura de Ricci–Forman, y refuta cada campo movido a mano, una bandera
sin su dependencia o un booleano falso (P-261f, P-261g, P-261h, P-261i).

### Operador de Hashimoto, fórmula explícita y Gauss–Bonnet 2D

El anillo 27 continúa la cascada espectral con tres piezas nuevas, también
opt-in y estrictamente enteras. Las banderas exigen su lectura previa:
`operador_hashimoto` (exige `curvatura_ricci_forman`), `formula_explicita_ihara`
(exige `operador_hashimoto`) y `gauss_bonnet_2d` (exige
`formula_explicita_ihara`).

**27a — el operador de Hashimoto.** Para el nervio con `m = |E|` aristas, sea
`A` el conjunto de sus `2m` arcos orientados `(u, v)` y `(v, u)`. La matriz de
Hashimoto `B` es la adyacencia de `A` a `A`: `B[(u, v)][(v, w)] = 1` si
`w ≠ u` y `0` en otro caso; un arco no puede continuar retrocediendo sobre sí
mismo. `B ∈ {0, 1}^{2m × 2m}` y su número de unos es
`Σ_e (deg(u) + deg(v) − 2)`. El motor calcula `det(I − uB)` sobre `Z[u]` por
Bareiss entero y lo contrasta, coeficiente a coeficiente, con la zeta de
Ihara–Bass del 26b: la identidad `det(I − uB) = Z_Γ(u)^{−1}` debe cerrar. Para
K4 hay `12` arcos, `24` unos y el polinomio de grado `12`
`1 − 8u³ − 6u⁴ + 16u⁶ + 24u⁷ − 3u⁸ − 16u⁹ − 24u¹⁰ + 16u¹²`; para K3, `6`
arcos, `6` unos y `1 − 2u³ + u⁶`; para C4, `8` arcos y `1 − 2u⁴ + u⁸`; para un
árbol, `B` no tiene ciclos y `det(I − uB) = 1` (P-271a, P-271b).

**27b — la fórmula explícita de Ihara.** Con `N_k = tr(B^k)` para
`k = 1, …, 6`, la fórmula explícita afirma `N_1 = N_2 = 0`, `N_3 = 6T` (con `T`
el número de triángulos) y la identidad entre la inversa de la zeta y su
derivada:

    Z^{−1}(u) · (Σ_{k=1..6} N_k u^{k−1}) ≡ −d/du Z^{−1}(u)  (mod u⁶).

El motor trunca a grado `6` y comprueba en enteros puros que los seis primeros
coeficientes de la diferencia se anulan. Para K4 los momentos valen
`(0, 0, 24, 24, 0, 96)`; para K3, `(0, 0, 6, 0, 0, 6)`; para C4,
`(0, 0, 0, 8, 0, 0)`; para un árbol, todos cero (P-271c, P-271d).

**27c — la curvatura de Gauss–Bonnet 2D.** Con `t(e)` triángulos que contienen
la arista `e` y `t(v) = ½ Σ_{e ∋ v} t(e)` (entero, porque cada triángulo
aporta dos aristas al vértice),

    κ_v = 6 − 2 deg(v) + t(v),

y la identidad global cierra en enteros puros:

    Σ_v κ_v = 6 χ₂ + (2|E| − 3T),   χ₂ = |V| − |E| + T.

`es_superficie_triangular_cerrada` exige `2|E| − 3T = 0`, `|E| > 0` y que cada
arista pertenezca exactamente a dos triángulos (certificado por arista). En K4
las cuatro curvaturas valen `+3`, la identidad da `12 = 6 · 2 + 0` y el nervio
es una superficie triangular cerrada; en K3, `(3, 3, 3)` con `Δ₂ = 3`; en C4,
`(2, 2, 2, 2)` con `Δ₂ = 8`; en un enlace, `(4, 4)` con `Δ₂ = 2`, ninguno
cerrado (P-271e, P-271f).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 27 y el cuerpo serializado
y el digest de los anillos 5 a 26 son idénticos byte a byte (P-271j). El
verificador autónomo recompone el operador de Hashimoto, la fórmula explícita y
la curvatura de Gauss–Bonnet, y refuta cada campo movido a mano, una bandera
sin su dependencia o un booleano falso (P-271f, P-271g, P-271h, P-271i).

### Geodesicas primas, ecuacion funcional y Hodge simplicial

El anillo 28 lleva la cascada espectral hasta la lectura aritmética del
espectro y la topología del complejo de banderas. Las banderas siguen siendo
opt-in y exigen su lectura previa: `geodesicas_primas_ihara` (exige
`gauss_bonnet_2d`), `ecuacion_funcional_ihara` (exige
`geodesicas_primas_ihara`) y `hodge_simplicial_2d` (exige
`ecuacion_funcional_ihara`).

**28a — las geodesicas primas.** Con `N_k = tr(B^k)` los momentos del operador
de Hashimoto, la inversión de Möbius entera

    π_prim(k) = (1/k) Σ_{d | k} μ(k/d) N_d

da el número de órbitas primarias de longitud `k`. El motor calcula
`μ` sin factores cuadrados, exige división exacta y comprueba que todo
`π_prim(k)` sea par en un grafo sin bucles; entonces
`π_sin_orientar(k) = π_prim(k) / 2`. El producto de Euler truncado

    Π_{k ≥ 1} (1 − u^k)^{π_prim(k)}  =  det(I − uB)  (mod u⁷)

certifica la lectura espectral de los primos. En K4,
`π_prim = (0, 0, 8, 6, 0, 12)` y su mitad `(0, 0, 4, 3, 0, 6)`; en K3,
`(0, 0, 2, 0, 0, 0)`; en C4, `π_prim(4) = 2`; en un árbol, todos cero
(P-281a, P-281b).

**28b — la ecuacion funcional de Ihara.** El polinomio de Bass

    Q_0(u) = det(I − uA + u²(D − I))

certifica la identidad

    (1 − u²)^{|E| − |V|} Q_0(u) = Z_Γ(u)^{−1} = det(I − uB),

con el exponente trasladado al otro lado cuando `|E| < |V|`. En un grafo
regular de grado `q` con `n` vértices, `Q_0` es palíndromo de grado `2n` y
cumple, para `0 ≤ k ≤ n`,

    c_{2n−k} = (q − 1)^{n−k} c_k.

El motor publica `defecto_funcional = Σ |c_{2n−k} − (q−1)^{n−k} c_k|` y
`defecto_regularidad = max(deg) − min(deg)`; `simetria_cierra` exige grafo
regular y ecuación funcional exacta. En K4,
`Q_0 = 1 + 2u² − 8u³ − 3u⁴ − 16u⁵ + 8u⁶ + 16u⁸`, exponente `2`, grado `8`,
`q = 3` y defecto `0`; en K3, `1 − 2u³ + u⁶`; en C4,
`1 − 2u⁴ + u⁸`; en P3, `1 − u²` con exponente `−1` y defecto de regularidad
`1` (P-281c, P-281d).

**28c — el Hodge simplicial 2D.** Con `D` la incidencia vértice-arista y `B_2`
el borde arista-triángulo del complejo de banderas (`D B_2 = 0`), los números
de Betti son

    β₀ = |V| − rango(D),
    β₁ = |E| − rango(D) − rango(B_2),
    β₂ = T − rango(B_2),

y cumplen `β₀ − β₁ + β₂ = |V| − |E| + T`. Sobre el flujo constante `f = 1` el
motor descompone, con proyecciones exactas de Gram sobre columnas
independientes,

    f = gradiente + rizo + armónico,
    gradiente ∈ im(Dᵀ),  rizo ∈ im(B_2),
    armónico ∈ ker(D) ∩ ker(B_2ᵀ).

Las tres partes son ortogonales dos a dos y la energía cierra por Pitágoras en
`Fraction`: `|f|² = |g|² + |c|² + |h|²`. En K4, `β = (1, 0, 1)`, `χ = 2` y
`6 = 5 + 1 + 0`; en C4, `β = (1, 1, 0)` y el armónico no nulo da
`4 = 3 + 0 + 1`; en P3, `2 = 2 + 0 + 0` (P-281e, P-281f).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 28 y el cuerpo serializado
y el digest de los anillos 5 a 27 son idénticos byte a byte (P-281j). El
verificador autónomo recompone las geodésicas primas, la ecuación funcional y
el Hodge simplicial, y refuta cada campo movido a mano, una bandera sin su
dependencia o un booleano falso (P-281g, P-281h, P-281i).

### Energia de Dirichlet–Tellegen, corte minimo y autonomia de Cheeger

El anillo 29 convierte el Hodge simplicial en una lectura energética y de
conectividad. Las banderas siguen siendo opt-in y exigen su lectura previa:
`energia_dirichlet_tellegen` (exige `hodge_simplicial_2d`),
`capacidad_corte_energia` (exige `energia_dirichlet_tellegen`) y
`autonomia_cheeger_modular` (exige `capacidad_corte_energia`).

**29a — la energia de Tellegen.** Sobre el flujo constante `f = 1`, la
divergencia entera `b = D f` y el potencial `φ = L⁺ b` separan

    gradiente = Dᵀ φ,
    E_útil = ‖gradiente‖² = ⟨φ, b⟩,
    E_parásita = ‖f‖² − E_útil = ‖rizo‖² + ‖armónica‖².

El motor recomputa `L⁺` con la pseudoinversa nodal y publica la identidad de
Tellegen `E_útil = ⟨φ, b⟩`, la reconstrucción del gradiente y la suma de
Pitágoras. En K4, `6 = 5 + 1 + 0`; en K3, `3 = 8/3 + 1/3 + 0`; en C4,
`4 = 3 + 0 + 1`; en P4, `3 = 3 + 0 + 0` (P-291a, P-291b).

**29b — el flujo maximo y el corte minimo.** Sobre capacidades unitarias y
cada par de vértices de una misma componente, un Edmonds–Karp entero calcula
`Φ(u, v)` sin salir de `int`. La resistencia efectiva `R(u, v)` sale de `L⁺`
y el motor certifica la cota de Foster `R · Φ ≥ 1`, la cota de grado
`Φ ≤ min(deg u, deg v)` y un testigo de corte `|δ(S)| = Φ`. El valor global
es el mínimo sobre los pares y el par crítico se elige lexicográficamente. En
K4, `Φ = 3`; en K3 y C4, `Φ = 2`; en P4 y en la estrella, `Φ = 1`; sin pares,
`Φ = 0` (P-291c, P-291d).

**29c — la autonomia modular y Cheeger.** Para `S` no vacío con
`vol(S) ≤ vol(G)/2` el motor publica

    α_aut(S) = 1 − |δ(S)| / vol(S) = 2 |E(S)| / vol(S),
    h(Γ) = min_S |δ(S)| / vol(S),
    R(S) = |δ(S)| vol(G) / [vol(S)(vol(G) − vol(S))],

y certifica la banda `h²/2 ≤ R(S) ≤ 2h`. En K4, `h = 2/3`, `α = 1/3`,
`R = 4/3`; en K3, `h = 1`, `α = 0`, `R = 3/2`; en C4, `h = 1/2`; en P4,
`h = 1/3`; en la estrella, `h = 1` con `α = 0`; en un grafo partido,
`h = 0` con `α = 1` (P-291e, P-291f).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 29 y el cuerpo serializado
y el digest de los anillos 5 a 28 son idénticos byte a byte (P-291j). El
verificador autónomo recompone la energía, el flujo máximo y la autonomía de
Cheeger, y refuta cada campo movido a mano, una bandera sin su dependencia o
un booleano falso (P-291g, P-291h, P-291i).

### Sensibilidad Rayleigh N-1, centralidad de informacion y particion de Gauss

El anillo 30 mide qué arista paga la energía y cómo se reparte la información
en la red. Las tres banderas siguen la cascada opt-in del anillo 29:
`sensibilidad_energetica_enlace` (exige `autonomia_cheeger_modular`),
`centralidad_informacion_red` (exige `sensibilidad_energetica_enlace`) y
`particion_autonomia_dual` (exige `centralidad_informacion_red`).

**30a — la sensibilidad Rayleigh N-1.** Sobre el mismo flujo constante `f = 1`
del anillo 29, cada arista `e` publica su potencia `P_e = g_e²` y su costo

    ΔE_útil(e) = P_e / (1 − R_eff(e)),

con `Σ_e P_e = E_útil`; un puente (`R_eff = 1`) publica `0` y la arista
crítica maximiza `ΔE` con desempate lexicográfico. La identidad de
Sherman–Morrison se certifica con **la misma** divergencia `b`, no
recalculando el flujo tras borrar la arista:

    E_{G\e}(b) = E_G(b) + P_e / (1 − R_eff(e)).

En K4, `Σ P_e = 5` y la arista `(0, 3)` cuesta `9/2`; en K3 cuesta `16/3`; en
un árbol toda arista es puente y el costo es `0` (P-301a, P-301b).

**30b — la centralidad de información de Stephenson–Zelen.** Por componente
conexa de `m ≥ 2` vértices, la resistencia total, el índice de Kirchhoff y la
centralidad valen

    R_tot(u) = Σ_{v∈C} R(u, v) = m L⁺_uu + Kf/m,
    Kf = Σ_{u<v} R(u, v) = m Tr(L⁺),
    I(u) = m / R_tot(u) = (L⁺_uu + Kf/m²)⁻¹,

con `Σ_{u∈C} R_tot(u) = 2 Kf`; un vértice aislado publica `0`. En K4,
`I = 8/3`; en K3, `9/4`; en C4, `8/5`; en P4, `1` en los interiores y `2/3`
en los extremos (P-301c, P-301d).

**30c — la partición de autonomía dual y Gauss.** Sobre el corte óptimo de
Cheeger `(S*, C\S*)` con `vol(S*) ≤ vol(C\S*)`, el motor certifica que el
flujo de Gauss que atraviesa la frontera coincide con la divergencia encerrada,

    Φ_Gauss(S*) = Σ_{v∈S*} b_v,

y la desigualdad dual `α(S*) ≤ α(C\S*)`, que es igualdad solo si los volúmenes
coinciden, con la identidad de divergencia

    α(C\S*) − α(S*) = |δ(S*)| (vol(C\S*) − vol(S*)) / (vol(S*) vol(C\S*)).

En K4 ambas autonomías valen `1/3` con flujo `−4`; en K3, `α(S*) = 0` y
`α(C\S*) = 1/2`, de modo que la desigualdad es estricta (P-301e, P-301f).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 30 y el cuerpo serializado
y el digest de los anillos 5 a 29 son idénticos byte a byte (P-301j). El
verificador autónomo recompone la sensibilidad, la centralidad y la partición,
y refuta cada campo movido a mano, una bandera sin su dependencia o un booleano
falso (P-301g, P-301h, P-301i).

### Distribucion de contingencia LODF, metrica biarmonica y amortiguamiento capacitivo

El anillo 31 mide cómo pierde flujo una red al retirar una arista, la
distancia biarmónica entre sus vértices y el amortiguamiento capacitivo por
componente. Las tres banderas siguen la cascada opt-in del anillo 30:
`distribucion_contingencia_lodf` (exige `particion_autonomia_dual`),
`metrica_biarmonica_red` (exige `distribucion_contingencia_lodf`) y
`amortiguamiento_capacitivo_red` (exige `metrica_biarmonica_red`).

**31a — distribución de contingencia y reciprocidad de Maxwell.** Con la
incidencia `D` y la pseudoinversa `L⁺` se publica

    X = D L⁺ Dᵀ,

matriz simétrica e idempotente (`X² = X`) cuya diagonal es la resistencia
efectiva `X_{e,e} = R_eff(e)`. Para una arista no puente `e`, el factor de
distribución de contingencias es

    LODF(e′ ← e) = X_{e′,e} / (1 − R_eff(e)),

y el flujo tras perder `e`, conservando **la misma** divergencia `b = D 1`,
satisface `g_{e′}^{G\e} = g_{e′} + LODF(e′ ← e) g_e`. La conservación nodal
usa el signo de salida `s_u(e′) = +1` si `e′` sale de `u` y `−1` si entra:

    Σ_{e′∈δ(u), e′≠e} s_u(e′) LODF(e′ ← e) = s_u(e),

con valor `1` en el origen de `e`, `−1` en el destino y `0` fuera de `e`. Con
la incidencia cruda la suma en el origen daría `−1`, así que el signo no es
cosmético. En K4 los LODF no nulos valen `±1/2`; en K3 y C4 valen `±1`; una
arista puente (`R_eff = 1`) no publica LODF. En K4 la arista crítica es
`(0, 3)` y los flujos reducidos son `5/4, 7/4, 1/2, 7/4, 5/4` (P-311a,
P-311b, P-311c).

**31b — métrica biarmónica y su cota.** Con `M2 = (L⁺)²`, la distancia
biarmónica al cuadrado entre `u` y `v` es

    d_biharm²(u, v) = (M2)_{uu} + (M2)_{vv} − 2 (M2)_{uv},

y para todo par de una misma componente se certifica
`d_biharm²(u, v) ≥ ½ R(u, v)²`, con igualdad en K4 (`1/8 = ½(1/2)²`) y en K3
(`2/9 = ½(2/3)²`). La suma por componente obedece
`B_biharm(C) = |C| Tr((L⁺_C)²)`; los valores exactos son K4 `3/4`, K3 `2/3`,
C4 `9/4`, P4 `13` y K2 `1/2`. El valor `31/9` no se sostiene: en P4 las seis
distancias al cuadrado son `3/4, 11/4, 5, 1, 11/4, 3/4`, que suman `13`
(P-311d, P-311e).

**31c — amortiguamiento capacitivo e isotropía.** Sobre la métrica biarmónica
se define, por componente `C` de `m` vértices,

    Λ(C) = Kf(C) / B_biharm(C),   Kf(C) = m Tr(L⁺_C),

y la desigualdad de Cauchy–Schwarz `Kf² ≤ m (m − 1) B_biharm`; la igualdad
caracteriza las componentes espectralmente isótropas. En K4 `9 = 9` y
`Λ = 4`; en K3 `4 = 4` y `Λ = 3`; en C4 `25 < 27` y `Λ = 20/9`; en P4
`100 < 156` y `Λ = 10/13`; en K2 `Λ = 2`. Un vértice aislado publica
`Kf = B = Λ = 0` con la igualdad trivial (P-311f).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 31 y el cuerpo serializado
y el digest de los anillos 5 a 30 son idénticos byte a byte (P-311j). El
verificador autónomo recompone la contingencia, la métrica biarmónica y el
amortiguamiento, y refuta cada campo movido a mano, una bandera sin su
dependencia o un booleano falso (P-311g, P-311h, P-311i).

### Contingencias dobles de Woodbury–Schur, curvatura de resistencia y momentos espectrales

El anillo 32 mide qué pasa cuando se retiran **dos** aristas de una red, la
curvatura de resistencia que expone sus nodos y el tercer momento del espectro
laplaciano. Las tres banderas siguen la cascada opt-in del anillo 31:
`contingencia_doble_woodbury` (exige `amortiguamiento_capacitivo_red`),
`curvatura_resistencia_devriendt` (exige `contingencia_doble_woodbury`) y
`momentos_espectrales_superiores` (exige `curvatura_resistencia_devriendt`).

**32a — contingencias dobles `N−2` y la identidad de Woodbury.** Con
`X = D L⁺ Dᵀ` y un par de aristas `{e1, e2}`, el determinante de Schur `2×2`
de `I − X` es

    Δ₂(e1, e2) = (1 − X_{e1,e1})(1 − X_{e2,e2}) − X_{e1,e2}² ≥ 0,

porque `X` es una proyección ortogonal. El criterio exacto es

    Δ₂(e1, e2) = 0  ⟺  quitar `{e1, e2}` desconecta su componente:

el núcleo de `I − X` es el espacio de cortes, y una combinación soportada en
dos aristas solo es un corte si esas dos aristas lo contienen. Para los pares
que no desconectan, Woodbury con la misma divergencia `b = D 1` da el
sobrecosto exacto

    ΔE(e1, e2) = [(1 − X_{e2,e2}) g_{e1}² + 2 X_{e1,e2} g_{e1} g_{e2}
                  + (1 − X_{e1,e1}) g_{e2}²] / Δ₂(e1, e2),

contrastado contra la resolución directa de `Γ \ {e1, e2}`. En K4 ninguno de
los quince pares desconecta y `Δ₂` vale `3/16` o `1/4`; el par crítico `(1, 2)`
sobrecuesta `38/3` sobre una energía base `5`. En K3, C4, P4, el barbell de dos
caminos y el grafo partido todos los pares desconectan; en K2 y en el vacío no
hay pares ni sobrecosto (P-321a, P-321b, P-321c).

**32b — curvatura de resistencia de Devriendt.** Sobre cada componente conexa
`C` de `m ≥ 2` vértices se invierte la matriz simétrica de resistencias
nodales `R_C`, con diagonal nula y `R_{uv} = R_eff(u, v)`, y se publica

    κ = R_C⁻¹ 1,   K_tot(C) = 1ᵀ κ > 0,

garantizada no singular por el teorema de Bapat–Klein–Ranđić. Los nodos con
`κ(u) > 0` quedan expuestos y los de `κ(u) = 0` planos. En K4 `κ = (2/3) 1` y
`K_tot = 8/3`; en K3 `(3/4) 1` y `9/4`; en C4 `(2/5) 1` y `8/5`; en P4
`(1/3, 0, 0, 1/3)` con expuestos `(0, 3)` y planos `(1, 2)`; en K2 `(1, 1)` y
`2`; un vértice aislado publica `κ = []` y `K_tot = 0` (P-321d, P-321e).

**32c — tercer momento espectral y dispersión racional.** Por componente se
publican las trazas exactas `T_k(C) = Tr((L⁺_C)^k)` para `k = 1, 2, 3`. La
desigualdad de momentos de Schatten (Cauchy–Schwarz sobre los recíprocos de los
autovalores positivos) da

    T₂² ≤ T₁ T₃,   ρ_spec(C) = T₁ T₃ / T₂² ≥ 1,

con igualdad si y solo si el espectro positivo es uniforme. En K4
`T = (3/4, 3/16, 3/64)` y `ρ = 1`; en K3 `(2/3, 2/9, 2/27)` y `1`; en C4
`(5/4, 9/16, 17/64)` y `85/81`; en P4 `(5/2, 13/4, 41/8)` y `205/169` —no
`37/8` ni `185/169`: el tercer momento es `41/8` y `T₂² = 169/16 ≤ 205/16 =
T₁ T₃`—; en K2 `(1/2, 1/4, 1/8)` y `1` (P-321f, P-321g).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 32 y el cuerpo serializado
y el digest de los anillos 5 a 31 son idénticos byte a byte (P-321j). El
verificador autónomo recompone las contingencias dobles, la curvatura y los
momentos, y refuta cada campo movido a mano, una bandera sin su dependencia o
un booleano falso (P-321h, P-321i).

### Resistencia de Foster, tiempos de impacto y la paradoja de Braess

El anillo 33 mide la resistencia efectiva de una red con la identidad de
Foster, los tiempos medios de impacto del paseo aleatorio con la constante de
Kemeny, y la sensibilidad del índice de Kirchhoff al retirar o añadir una
arista, incluido el detector de la paradoja de Braess. Las tres banderas
siguen la cascada opt-in: `metrica_resistencia_foster` (exige
`momentos_espectrales_superiores`), `tiempos_impacto_kemeny` (exige
`metrica_resistencia_foster`) y `sensibilidad_kirchhoff_braess` (exige
`tiempos_impacto_kemeny`).

**33a — la identidad de Foster y el defecto de corte.** Con
`X = D L⁺ Dᵀ` indexada por aristas y `R_e = X_{e,e}` la resistencia efectiva
del borde,

    Tr(X) = Σ_e R_e = n − c,      por componente  Σ_{e∈C} R_e = |C| − 1.

En K4 la traza vale `3` (seis aristas de `1/2`); en K3, C4, P4 y la estrella
`K_{1,3}` vale `2`, `3`, `3` y `3`. Para cada vértice `v` y cada par `u, w` de
su componente se publica el defecto

    δ_R(u, v, w) = R_eff(u,v) + R_eff(v,w) − R_eff(u,w) ≥ 0,

que se anula **si y solo si** `v` separa `u` de `w` —esto es, `u` y `w` caen
en componentes distintas de `G − v`—. En K4 ningún defecto se anula (todos
`1/2`); en P4 se anulan en `(1; 0, 2)`, `(1; 0, 3)`, `(2; 0, 3)` y
`(2; 1, 3)`; en `K_{1,3}` el centro `2` anula los tres pares de hojas
(P-331a, P-331b).

**33b — tiempos de impacto, conmutación y Kemeny.** `H(u,v)` es el tiempo
medio de impacto de `u` a `v` en el paseo aleatorio simple. Se publican tres
identidades exactas:

    (P H)_{uv} = H_{uv} − 1,      H_{uv} + H_{vu} = 2W R_eff(u,v),
    K = Σ_v (deg_v / 2W) H(u,v),   K_f = n T₁,

con `W = |E|` (de modo que `2W = Σ_v deg_v`), `K` independiente del origen
`u`, y `T₁` la primera traza espectral del anillo 32. Los valores exactos son

| grafo | `K` (Kemeny) | `K_f` |
|---|---|---|
| K4 | `9/4` | `3` |
| K3 | `4/3` | `2` |
| C4 | `5/2` | `5` |
| P4 | `19/6` | `10` |
| `K_{1,3}` | `5/2` | `9` |
| pata (`K_{1,3}` + `(0,1)`) | `61/24` | `19/3` |

(P-331c, P-331d, P-331e, P-331f).

**33c — sensibilidad de Kirchhoff y Braess.** Para cada arista no puente `e`
de una componente `C` de `m` vértices,

    ΔK_f(−e) = m · d_biharm²(e) / (1 − R_eff(e)) > 0,

y para cada arista candidata `f` dentro de la componente,

    ΔK_f(+f) = − m · d_biharm²(f) / (1 + R_eff(f)) < 0,

donde `d_biharm` es la distancia biarmónica del anillo 31. Ambas formas
cerradas se contrastan contra la resolución directa de `G ∖ e` y `G + f`. En
K4 retirar cualquier arista cuesta `1`; en K3 cuesta `2`; en C4 cuesta `5`;
en `K_{1,3}` no hay arista no puente que retirar. Añadir `(0,2)` o `(1,3)` a
C4 baja el índice en `1`; añadir `(0,2)`, `(0,3)` o `(1,3)` a P4 lo baja en
`−11/3`, `−5` y `−11/3` (P-331g, P-331h).

El **detector de Braess** señala los atajos que bajan `K_f` y a la vez
**suben** la constante de Kemeny, y publica como testigo el de mayor
`ΔKemeny` (desempate lexicográfico). El caso canónico es la estrella con
centro en el vértice `2` y hojas `0, 1, 3`: añadir `(0,1)` produce la pata,
con `K_f: 9 → 19/3` (`ΔK_f = −8/3`) y `K: 5/2 → 61/24`
(`ΔK = +1/24`). La etiqueta importa: con el centro en `0`, la arista `(0,1)`
sería paralela y no el testigo buscado (P-331i).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 33 y el cuerpo serializado
y el digest de los anillos 5 a 32 son idénticos byte a byte (P-331j). El
verificador autónomo recompone Foster, los tiempos de impacto y la sensibilidad
de Kirchhoff, y refuta cada campo movido a mano, una bandera sin su
dependencia o un booleano falso.

### Atribución de energía de Kirchhoff, impedancia multiterminal y corte resistivo

El anillo 34 reparte la energía de Kirchhoff entre las aristas de una red,
mide la impedancia efectiva entre **conjuntos** de terminales y contrasta la
constante de Cheeger con el sándwich resistivo de cada corte. Las tres banderas
siguen la cascada opt-in del anillo 33: `atribucion_energia_kirchhoff` (exige
`sensibilidad_kirchhoff_braess`), `impedancia_multiterminal` (exige
`atribucion_energia_kirchhoff`) y `cheeger_resistivo_corte` (exige
`impedancia_multiterminal`).

**34a — atribución de energía por arista y partición `η_e`.** Con la corriente
unitaria `i_e^{s,t}` que la pseudo-inversa hace circular entre `s` y `t` por la
arista `e`, se publica

    E_e = Σ_{s<t} (i_e^{s,t})² = n_C · d_biharm²(e),
    Σ_e E_e = K_f(C) = n_C T₁(C),      η_e = E_e / K_f(C)
                                                  = d_biharm²(e) / T₁(C),

donde `n_C` es el número de vértices de la componente y `T₁` su primera traza
espectral. Por componente `Σ_e η_e = 1`; la energía y la corriente coinciden
arista por arista. Los valores exactos son

| grafo | `η_e` | `K_f` | `T₁` |
|---|---|---|---|
| K4 | `1/6` en las seis | `3` | `3/4` |
| K3 | `1/3` en las tres | `2` | `2/3` |
| C4 | `1/4` en las cuatro | `5` | `5/4` |
| P4 | `(3/10, 2/5, 3/10)` | `10` | `5/2` |
| `K_{1,3}` | `1/3` en las tres | `9` | `9/4` |
| pata | `(8/57, 11/57, 11/57, 9/19)` | `19/3` | `19/12` |
| P3 | `1/2` en las dos | `4` | `4/3` |
| K2 | `1` | `1` | `1/2` |

(P-341a, P-341b).

**34b — impedancia multiterminal `R_eff(A, B)`.** Para dos conjuntos disjuntos
no vacíos `A, B` de una misma componente se resuelve el sistema KKT exacto

    [ −½ R_S   −1_A   −1_B ] [q]   [ 0 ]
    [  1_Aᵀ     0      0   ] [α] = [ 1 ]
    [  1_Bᵀ     0      0   ] [β]   [−1]

sobre `S = A ∪ B`, con `R_S` la matriz de resistencias nodales, y se publica

    R_eff(A, B) = α − β,      C_eff(A, B) = 1 / R_eff(A, B).

El sistema es cuadrado y no singular para terminales disjuntos; la carga de
`A` suma `1` y la de `B` suma `−1`. Para singletons se recupera la resistencia
ordinaria: `R_eff({u}, {v}) = R_uv`. La **monotonía de Rayleigh** exige que
ampliar los terminales no aumente la resistencia: si `A ⊆ A'` y `B ⊆ B'`,
entonces `R_eff(A', B') ≤ R_eff(A, B)`. En K4 todo par de hojas vale `1/2` y
los cortes bipartitos `1/4`; en C4 son `1` y `1/2` (P-341c, P-341d, P-341e).
Sobre `n ≤ 5` la comprobación exhaustiva cubre 66 495 comparaciones sin una
sola violación.

**34c — constante de Cheeger y sándwich resistivo.** Por componente conexa de
al menos dos vértices se publica

    h(C) = min { |∂S| / |S| : ∅ ≠ S ⊂ C, |S| ≤ |C|/2 },

y para **cada** mitad `S` se contrasta

    1/|∂S| ≤ R_eff(S, S̄) ≤ (1/(|S||S̄|)) Σ_{u∈S, v∈S̄} R_uv.

Los valores exactos de la constante son `2` en K4 y K3, `1` en C4, `1/2` en
P4, y `1` en `K_{1,3}`, la pata, P3 y K2 (P-341f).

La cota inferior se alcanza **siempre** en un corte de complemento: al
cortocircuitar cada terminal, las `|∂S|` aristas del corte quedan en paralelo
entre las dos placas y `R_eff(S, S̄) = 1/|∂S|`. El verificador comprueba
además que todas las caídas de tensión del corte valen `1/|∂S|` y que las
aristas interiores no caen; el criterio de equipotencia es, por tanto,
`R_eff(S, S̄) = 1/|∂S|` (P-341g). La cota superior es estricta en general.

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 34 y los digests de los
anillos 5 a 33 son idénticos byte a byte (P-341j). El verificador autónomo
recompone la atribución, la impedancia y el corte, y refuta cada uno de los 33
campos movidos a mano, incluido el rehash del digest (P-341i); la cascada
rechaza una bandera sin su lectura previa (P-341h).

### Participación biarmónica, divergencia de Foster–Kirchhoff y dualidad de las platónicas

El anillo 35 vuelve sobre la energía del anillo 34 para repartirla, medir su
anisotropía y certificar el sándwich espectral de los sólidos platónicos. Las
tres banderas siguen la cascada opt-in: `participacion_biarmonica` (exige
`cheeger_resistivo_corte`), `divergencia_foster_kirchhoff` (exige
`participacion_biarmonica`) y `dualidad_platonicas` (exige
`divergencia_foster_kirchhoff`).

**35a — participación biarmónica y partición de la unidad.** Con `w_e = 1` y
`T₁(C) = Σ_{v∈C} L⁺_{vv}`,

    η_e = d_biharm²(e) / T₁(C),   Σ_{e∈C} η_e = 1,
    N = 1 / Σ_{e∈C} η_e²,         ρ = max_e η_e / min_e η_e,

donde `d_biharm²(e)` es la distancia biarmónica de la arista. `η_e` coincide
exactamente con la atribución del 34a (`η_e = E_e / K_f`): el anillo no vuelve
a medir la energía, la **reordena** como participación y publica su
concentración. La participación de Foster normaliza la resistencia efectiva,

    φ_e = R_eff(e) / (n_C − 1),   Σ_{e∈C} R_eff(e) = n_C − 1,

ley que se comprueba componente por componente. Sobre `K4`, `C4`, `P3`,
`K_{1,3}` y `K2` el reparto es uniforme con `N = m` y `ρ = 1`; en `P4` vale
`η = (3/10, 2/5, 3/10)`, `N = 50/17`, `ρ = 4/3`; en la pata
`η = (8/57, 11/57, 11/57, 9/19)`, `N = 361/115`, `ρ = 27/8` (P-351a, P-351b).

**35b — divergencia de Foster–Kirchhoff e isotropía.** El anillo publica dos
contrastes: `η` contra `φ` y `φ` contra la uniforme `1/m`,

    TV(η,φ) = ½ Σ_e |η_e − φ_e|,      χ²(η,φ) = Σ_e (η_e − φ_e)² / φ_e,
    TV(φ) = ½ Σ_e |φ_e − 1/m|,        χ²(φ) = m Σ_e (φ_e − 1/m)²,
    desviación = max_e |φ_e − 1/m|.

El criterio de isotropía es exacto: `φ_e = 1/m` para toda arista `e` si y solo
si `TV(φ) = 0` si y solo si `χ²(φ) = 0` si y solo si la desviación máxima es
cero. En `K4` las dos divergencias de `η` contra `φ` se anulan; en `P4` valen
`TV = 1/15` y `χ² = 1/50`; en la pata `TV = 8/57` y `χ² = 35/361`. Para la
anisotropía de Foster la pata da `TV(φ) = 1/12`, `χ²(φ) = 1/27` y desviación
`1/12`, mientras que los grafos de resistencia uniforme medidos —`K4`, `C4`,
`P3`, `K_{1,3}`, `K2`, icosaedro y dodecaedro— la anulan (P-351c). En el
icosaedro y el dodecaedro `φ_e = 1/30` en las 30 aristas de cada uno.

**35c — dualidad planar y sándwich de Cheeger–Buser.** Por componente planar
conexa se publica la firma de Euler

    n − m + f = 2,      β₁ = m − n + 1 = f − 1 = n(G*) − 1,

con `G*` el dual planar. El tetraedro es autodual; el cubo y el octaedro
intercambian `(n, β₁)`; el icosaedro `(n = 12, β₁ = 19)` y el dodecaedro
`(n = 20, β₁ = 11)` también. La constante de Cheeger `h` se enumera por fuerza
bruta sobre las máscaras Gray con `|S| ≤ n/2`, y se contrasta

    h² / (2 d_max) ≤ λ₂ ≤ 2h.

La cota inferior se certifica **sin aritmética irracional**: con
`L₀ = p/q = h²/(2 d_max)` se construye la matriz entera
`B = q n L − p (n I − J)` y se exige que todos los coeficientes de
`det(tI + B)` sean no negativos; como `B` es simétrica real, eso prueba
`B ⪰ 0`, es decir `λ₂ ≥ L₀`. La cota superior usa el testigo de Rayleigh
`x = +1_S − (|S|/|S̄|) 1_S̄`, que es entero y da `λ₂ ≤ 2h`. El polinomio
reducido `P̃_L(t) = det(tI − L)/t ∈ ℤ[t]` se publica en orden ascendente: sus
coeficientes son enteros y su factor cuadrático exacto identifica `λ₂` sin
aproximar ninguna raíz.

| sólido | `n` | `m` | `h` | `d_max` | `L₀` | `U₀` | `λ₂` |
|---|---|---|---|---|---|---|---|
| tetraedro | 4 | 6 | `2` | 3 | `2/3` | `4` | `4` |
| cubo | 8 | 12 | `1` | 3 | `1/6` | `2` | `2` |
| octaedro | 6 | 12 | `2` | 4 | `1/2` | `4` | `4` |
| icosaedro | 12 | 30 | `5/3` | 5 | `5/18` | `10/3` | `5 − √5` |
| dodecaedro | 20 | 30 | `3/5` | 3 | `3/50` | `6/5` | `3 − √5` |

En el icosaedro y el dodecaedro `λ₂` es irracional. El certificado no la
aproxima: `P̃` factoriza exactamente con `t² − 10t + 20` y `t² − 6t + 4`, y las
comparaciones del sándwich se hacen con enteros,

    (b − 2L₀)² ≥ b² − 4c,      (b − 2U₀)² ≤ b² − 4c,

que para `(b, c) = (10, 20)` y `(6, 4)` cierran sin construir `√5` (P-351e,
P-351f). El verificador autónomo recalcula `h`, el polinomio reducido, el
certificado PSD y el testigo, y refuta cualquier campo movido a mano (P-351h).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 35 y los digests de los
anillos 5 a 34 son idénticos byte a byte (P-351i). La cascada rechaza una
bandera sin su lectura previa (P-351g) y el verificador refuta la mutación de
un byte incluso después de rehashear el digest (P-351j).

### Árboles de Kirchhoff, identidades de Vieta y dualidad resistiva

El anillo 36 cierra el arco espectral del 35 con tres piezas que solo usan
enteros y `Fraction`: el conteo exacto de árboles de expansión por el
teorema de Matrix-Tree, las identidades de Vieta leídas del polinomio
reducido del laplaciano y la dualidad resistiva de los cinco sólidos
platónicos. La cascada opt-in es
`dualidad_platonicas` → `arboles_generadores_kirchhoff` (36a) →
`invariantes_vieta_espectrales` (36b) → `dualidad_resistiva_planar` (36c).

**36a — Matrix-Tree y descomposición por arista.** Para cada componente
conexa `C` con `n_C` vértices y laplaciano `L_C`, el conteo de árboles de
expansión es el cofactor

    τ(C) = det(L_C^{(v)}),

donde `L_C^{(v)}` es `L_C` sin la fila y la columna `v`; el determinante se
evalúa con eliminación de Gauss sobre `Fraction` y se exige entero. Por la
fórmula de Kirchhoff, la contribución de la arista `e` es

    τ_e = τ(C) − τ(C ∖ e) = τ(C) · R_eff(e),

que se certifica exacto y entero **y** coincide con `τ·R_eff(e)` del 25a.
`τ(C ∖ e) = 0` si y solo si `e` es puente, y la ley global

    Σ_{e∈C} τ_e = (n_C − 1) · τ(C)

se comprueba por componente. En `K3` da `τ = 3` y `τ_e = 2` en cada arista;
en `C4` da `4` y `3`; en `P4`, `P3`, `K_{1,3}` y `K2` da `τ = 1` con todas
las aristas puente; en la pata `K4 ∖ e` da `τ = 3` y `τ_e = (2,2,2,3)`
(P-361a, P-361b).

**36b — identidades de Vieta espectrales.** Con el polinomio reducido
`P̃_L(t) = det(tI − L)/t ∈ ℤ[t]` publicado en orden ascendente, de longitud
`n` y con coeficiente principal `1`, Vieta sobre las raíces `λ_i = 0` y los
`n` autovalores no nulos `λ_1 … λ_n` da

    |P̃_L(0)| = |red[0]| = n · τ,
    T₁ = −red[1]/red[0] = Σ_i 1/λ_i,
    K_f = n · T₁ = e_{n−2}/τ,
    T₂ = (red[1]² − 2·red[0]·red[2]) / red[0]² = Σ_i 1/λ_i².

`T₁` y `K_f` se contrastan con la pseudoinversa (`K_f = n Σ_v L⁺_{vv}`) y `T₂`
con `Σ_{u,v} (L⁺)_{uv}(L⁺)_{vu}`, ambos recalculados en aritmética racional.

| sólido | `n` | `m` | `τ` | `τ_e` | `R_eff` | `T₁` | `K_f` | `T₂` |
|---|---|---|---|---|---|---|---|---|
| tetraedro | 4 | 6 | `16` | `8` | `1/2` | `3/4` | `3` | `3/16` |
| cubo | 8 | 12 | `384` | `224` | `7/12` | `29/12` | `58/3` | `139/144` |
| octaedro | 6 | 12 | `384` | `160` | `5/12` | `13/12` | `13/2` | `35/144` |
| icosaedro | 12 | 30 | `5184000` | `1900800` | `11/30` | `7/3` | `28` | `53/90` |
| dodecaedro | 20 | 30 | `5184000` | `3283200` | `19/30` | `137/15` | `548/3` | `3197/450` |

El valor `3197/450` del dodecaedro sustituye a un `1823/300` que circulaba
sin verificar; la recomputación exacta del segundo momento lo falsa
(P-361d, P-361e, P-361f).

**36c — dualidad resistiva planar.** Emparejadas las clases platónicas por
su firma `(n, m, τ)`, la autodualidad del tetraedro y los pares cubo ↔
octaedro e icosaedro ↔ dodecaedro satisfacen las tres leyes duales

    τ(G) = τ(G*),   R_e + R_{e*} = 1,   τ_e + τ_{e*} = τ(G).

Todas las comparaciones son enteras o racionales: `R_e + R_{e*} = 1` en
`Fraction` y `τ_e + τ_{e*} = τ` en `int`, sin construir ninguna raíz
irracional. La resistencia efectiva es uniforme por sólido (`1/2`, `7/12`,
`5/12`, `11/30`, `19/30`), de modo que `R_e + R_{e*} = 1` se cumple arista a
arista y `τ_e + τ_{e*} = τ` se cumple en cada par de aristas duales
(P-361g, P-361h).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 36 y los digests de los
anillos 5 a 35 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34 y `4082107…` del 35 intactas (P-361i). El
verificador autónomo recalcula `τ`, `τ_e`, `R_eff`, el polinomio reducido y
las tres leyes duales, y refuta la mutación de un byte incluso después de
rehashear el digest (P-361j).

### Impedancia de transferencia, Newton-Girard y Euler resistivo

El anillo 37 es la otra mitad del 36: donde el 36 lee el laplaciano por sus
cofactores, el 37 lo lee por su proyector de cortes, por sus trazas y por la
suma de Foster. Las tres piezas siguen sin salir de `int` y `Fraction`. La
cascada opt-in es
`dualidad_resistiva_planar` → `impedancia_transferencia_kirchhoff` (37a) →
`momentos_newton_girard` (37b) → `euler_resistivo_platonicos` (37c).

**37a — la matriz de transferencia `Z_edge = Bᵀ L⁺ B`.** Para una componente
conexa `C` con `n_C` vértices y `m_C` aristas, sea `B` su matriz de incidencia
`n_C × m_C` y `L⁺` la pseudoinversa de Moore-Penrose del laplaciano. La matriz

    Z = Bᵀ L⁺ B  ∈ ℚ^{m_C × m_C}

se publica entera como pares `[numerador, denominador]`, fila a fila por
componente, y certifica cuatro leyes exactas:

- **diagonal:** `Z_ee = R_eff(e)` para toda arista `e`, la misma resistencia
  efectiva del 25a;
- **idempotencia:** `Z² = Z`, porque `Z` es la matriz de un proyector;
- **traza:** `tr Z = n_C − 1` — el rango del espacio de cortes, no un número
  aproximado: `tr Z` es entero y su complemento `m_C − tr Z = m_C − n_C + 1`
  es exactamente el número de ciclos fundamentales de la componente;
- **ortogonalidad de Kirchhoff:** si `Bγ = 0`, entonces `Zγ = 0`; por tanto
  para toda base de ciclos `γ` y toda arista `e`,
  `Σ_{f∈γ} σ_γ(f) · Z_{e,f} = 0`, con `σ_γ(f) = ±1` los signos de la base.

La base de ciclos no se postula: se construye con un árbol de expansión BFS de
la componente y se publica su **cardinalidad** `m_C − n_C + 1` junto al residuo
`Σ |Zγ|`; el certificado exige residuo nulo en todas las aristas. La
contracción-deleción se certifica por separado con el mismo Matrix-Tree del 36:

    τ(C) = τ(C ∖ e) + w_e · τ(C / e),   w_e = 1,

donde `C / e` identifica los dos extremos de `e` y conserva el resto de la
estructura. En `TET` las seis entradas diagonales valen `1/2` y `tr Z = 3`; en
`K3`, `2/3` y `2`; en la concatenación `TET + CUBE + OCT + ICO + DOD` las
trazas son `(3, 7, 5, 11, 19)` y los ciclos `(3, 5, 7, 19, 11)`, que suman las
`(6, 12, 12, 30, 30)` aristas (P-371a, P-371b).

**37b — Newton-Girard sobre el polinomio reducido.** Con
`P̃_L(t) = c₀ + c₁t + … + t^{d}` el polinomio reducido del 36, los coeficientes
son las funciones simétricas elementales `c_k = (−1)^k e_k` de los `d`
autovalores no nulos. Las identidades de Newton-Girard escriben las potencias

    p₁ = e₁
    p₂ = e₁p₁ − 2e₂
    p₃ = e₁p₂ − e₂p₁ + 3e₃
    p₄ = e₁p₃ − e₂p₂ + e₃p₁ − 4e₄

y el certificado exige `p_k = tr(L^k)` calculado **directamente** por
multiplicación entera de la matriz, para `k = 1 … 4`, sin diagonalizar nada:

| sólido | `p₁` | `p₂` | `p₃` | `p₄` |
|---|---|---|---|---|
| tetraedro | `12` | `48` | `192` | `768` |
| cubo | `24` | `96` | `432` | `2112` |
| octaedro | `24` | `120` | `624` | `3360` |
| icosaedro | `60` | `360` | `2280` | `14880` |
| dodecaedro | `60` | `240` | `1080` | `5160` |

Encima de las potencias, el 37b certifica una **cota de isotropía exacta**. Por
Cauchy-Schwarz sobre los `n − 1` autovalores no nulos `λ_i`,

    tr(L) · T₁ = (Σ_i λ_i)(Σ_i 1/λ_i) ≥ (n − 1)²,

con igualdad si y solo si todos los `λ_i` son iguales. Si `L` tiene todos sus
autovalores no nulos iguales a `μ`, entonces `L = μ(I − J/n)`, la gráfica es
regular de grado `d = 2m/n` y `L_ij = −d/n` para `i ≠ j`, de donde `d = n − 1`
y la gráfica es `K_n`. El certificado publica `tr(L)·T₁`, la cota `(n−1)²`, el
booleano de igualdad y el booleano de «es completo», y exige que ambos
coincidan: `K₂`, `K₃`, `K₄` y el tetraedro empatan (`9 = 9` en `K₄`), mientras
el cubo da `58 > 49`, el octaedro `26 > 25`, el icosaedro `140 > 121` y el
dodecaedro `548 > 361` (P-371c, P-371d).

**37c — el Euler resistivo de los platónicos.** Para cada par dual
`G / G*` (`TET/TET`, `CUBE/OCT`, `ICO/DOD`) y cada par de aristas duales, la
complementariedad de Foster

    R_e(G) + R_{e*}(G*) = 1

se comprueba en `Fraction` arista a arista. Sumando sobre las `|E|` parejas y
usando la identidad de Foster `Σ_e R_e = n − 1` en cada sólido,

    |E| = (n − 1) + (n* − 1) = V + F − 2,

es decir `V − E + F = 2`: la fórmula de Euler sale de una suma de resistencias,
sin contar caras a mano. El certificado publica los pares, el número de caras
`n*`, el número de lados `V + V* − 2`, el valor de Euler y la suma
`Σ (R_e + R_{e*}) = (6, 12, 30)`, y exige el cierre de las tres igualdades, más
`K_f = n · T₁` con `T₁` y `K_f` exactos:

| sólido | `n` | `m` | `n*` | `T₁` | `K_f` |
|---|---|---|---|---|---|
| tetraedro | 4 | 6 | 4 | `3/4` | `3` |
| cubo | 8 | 12 | 6 | `29/12` | `58/3` |
| octaedro | 6 | 12 | 8 | `13/12` | `13/2` |
| icosaedro | 12 | 30 | 20 | `7/3` | `28` |
| dodecaedro | 20 | 30 | 12 | `137/15` | `548/3` |

Un sólido platónico sin su dual es un contrato roto, no un campo vacío: el acto
falla cerrado con `ContratoViolado` si aparece un `CUBE` o un `ICO` suelto, y
solo el tetraedro, autodual, se certifica consigo mismo (P-371e, P-371f).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 37 y los digests de los
anillos 5 a 36 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35 y `05e2c231…` del 36 intactas
(P-371h). La cascada rechaza una bandera sin su lectura previa (P-371g) y el
verificador autónomo recalcula `Z`, las trazas directas y las tres leyes
duales, refutando la mutación de un byte en `Z_edge`, en `p₃(L)` o en `K_f`
incluso después de rehashear el digest (P-371i, P-371j). Con las tres banderas
encendidas la red de cuatro módulos firma `65f46cc7…`.


### Tellegen, cota de Kirchhoff y Wiener sobre los platónicos

El anillo 38 descompone el espacio de aristas en su parte de ciclo y su parte
de corte, acota `λ₂` sin construir raíces y mide distancias por BFS. Las tres
piezas siguen en `int` y `Fraction`. La cascada opt-in es
`euler_resistivo_platonicos` → `tellegen_ortogonal_ciclo_corte` (38a) →
`cota_kirchhoff_conectividad` (38b) → `wiener_kirchhoff_platonicos` (38c).

**38a — la descomposición de Tellegen `P_cyc = I − P_cut`.** Con
`P_cut = W^{1/2} Z_edge W^{1/2}` del 37a, el proyector de ciclos es su
complemento. El certificado publica la diagonal y exige cuatro leyes exactas:

- **idempotencia:** `P_cyc² = P_cyc`, porque `I − P` es proyector si `P` lo es;
- **anulación:** `P_cut · P_cyc = P_cyc · P_cut = 0`, la ortogonalidad de los
  dos subespacios;
- **traza:** `tr P_cyc = m_C − n_C + 1 = β₁`, el número de ciclos
  fundamentales, entero y no aproximado;
- **diagonal:** `(P_cyc)_ee = 1 − R_eff(e) = τ(C ∖ e)/τ(C)`, la fracción de
  árboles que sobreviven a la deleción de la arista.

Para todo vector canónico `v` de la base de aristas, el certificado comprueba
además la partición de Tellegen `v = P_cut v + P_cyc v` y el producto interno
`⟨P_cut v, P_cyc v⟩ = 0`, con residuo nulo en todas las aristas. En `TET` la
diagonal vale `1/2` en las seis aristas y `tr P_cyc = 3`; en la concatenación
`TET + CUBE + OCT + ICO + DOD` las trazas son `(3, 5, 7, 19, 11)`, que son
exactamente los `β₁` de cada sólido (P-381a, P-381b).

**38b — la cota de Kirchhoff y la dispersión espectral.** Con
`T₁ = tr(L⁺) = Σ_i 1/λ_i` del 37, la desigualdad de Kirchhoff acota el primer
autovalor no nulo:

    λ₂ ≤ (n − 1)/T₁ = n(n − 1)/K_f.

La cota es racional, pero `λ₂` puede ser irracional (el dodecaedro tiene
`λ₂ = 3 − √5`). Por eso el certificado no compara raíces: cuenta las raíces
estrictas del polinomio reducido `P̃_L` por debajo de la cota con la
**secuencia de Sturm** sobre aritmética exacta. El helper evalúa, deriva y
divide polinomios en `Fraction`, construye `(p₀, p₁, −r₂, …)` y cuenta los
cambios de signo; el número de raíces en `(0, cota)` es la diferencia de
variaciones. Si hay al menos una raíz estricta por debajo, la cota es estricta;
si no, se comprueba `P̃_L(cota) = 0`, que da la igualdad. Encima, la isotropía
del 37b se reescribe como dispersión

    κ_spec = tr(L)·T₁ / (n − 1)² ≥ 1,

con `κ_spec = 1` si y solo si `K_n`. En el tetraedro la cota `4` se alcanza con
igualdad (es `K₄`); el cubo da `84/29`, el octaedro `60/13`, el icosaedro
`33/7` y el dodecaedro `285/137`, todos estrictos. La dispersión vale `1` en
`TET`, `58/49` en `CUBE`, `26/25` en `OCT`, `140/121` en `ICO` y `548/361` en
`DOD` (P-381c, P-381d).

**38c — el índice de Wiener y la cota de resistencia.** Para cada componente
el certificado calcula la matriz de distancias por **BFS entero** y publica el
índice de Wiener `W(G) = ½ Σ_{u,v} d(u,v)`, el diámetro y el índice de Kemeny
`K_f = n·T₁`. La cota de Klein-Randić `K_f ≤ W` se comprueba par a par en
`Fraction`: para cada par `(u,v)` se exige `R_eff(u,v) ≤ d(u,v)`, con igualdad
si y solo si el camino es único (los dos extremos están en la misma componente
de puentes). Los puentes se hallan con el algoritmo de Tarjan (DFS con bajo),
y la igualdad global `K_f = W` se exige si y solo si la componente es un
árbol. En los cinco sólidos `K_f < W` es estricto:

| sólido | `W(G)` | `K_f` | `W − K_f` |
|---|---|---|---|
| tetraedro | `6` | `3` | `3` |
| cubo | `48` | `58/3` | `86/3` |
| octaedro | `18` | `13/2` | `23/2` |
| icosaedro | `108` | `28` | `80` |
| dodecaedro | `500` | `548/3` | `952/3` |

En `K₂`, `P₃`, `P₄` y `K₁,₃` (árboles) la igualdad `K_f = W` se cumple y la
holgura es cero; en los platónicos hay `0` pares con camino único y `0` pares
con `R_eff = d` (P-381e, P-381f, P-381g).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 38 y los digests de los
anillos 5 a 37 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36 y
`65f46cc7…` del 37 intactas (P-381j). La cascada rechaza una bandera sin su
lectura previa (P-381h) y el verificador autónomo recalcula `P_cyc`, la cota
por Sturm y `W(G)`, refutando la mutación de un byte en la diagonal, en la
cota o en el índice de Wiener incluso después de rehashear el digest
(P-381i). Con las tres banderas encendidas la red de cuatro módulos firma un
digest propio del 38.


### Shapley, sandwich de Sturm y flujo de Thomson sobre los platónicos

El anillo 39 apila tres lecturas nuevas sobre el 38: el valor de Shapley del
juego de rango del matroide gráfico, el sandwich racional que cierra `λ₂` por
abajo y el flujo de Kirchhoff de mínima disipación. Las tres siguen en `int` y
`Fraction`. La cascada opt-in es `wiener_kirchhoff_platonicos` →
`shapley_resistivo_foster` (39a) → `sandwich_sturm_conectividad` (39b) →
`flujo_thomson_platonicos` (39c).

**39a — el valor de Shapley del rango gráfico.** En una componente conexa
`C = (V, E)` el matroide gráfico define el juego cooperativo

    v(S) = r(S) = n − c(S),

el rango del subgrafo `(V, S)`, con `c(S)` sus componentes conexas. La
contribución marginal de una arista ausente `e = (a, b)` vale `1` exactamente
cuando `a` y `b` caen en componentes distintas de `(V, S)`, y `0` en otro caso,
de modo que el valor de Shapley

    φ_e = Σ_{S ⊆ E∖{e}} (|S|! (m − |S| − 1)! / m!) (r(S∪e) − r(S))

se enumera sobre los `2^m` subconjuntos con un union-find exacto. La eficiencia
del juego da `Σ_e φ_e = n − 1`, el mismo total que la identidad de Foster
`Σ_e R_eff(e) = n − 1`; el certificado exige ambos y falla cerrado si no
cierran. La enumeración se hace sobre las componentes con `m ≤ 12` —`K₄`, el
cubo `Q₃` y el octaedro `K₂,₂,₂`— y en las dos restantes se publica solo el
lado de Foster, marcadas como no enumeradas. Cuando todas las resistencias
coinciden, el certificado contrasta `φ_e` con `R_eff(e)` y publica la
separación:

| grafo | `m` | `φ_e` | `R_eff(e)` | `Σ φ = Σ R_eff` |
|---|---|---|---|---|
| `K₄` (TET) | 6 | `1/2` | `1/2` | `3` |
| `Q₃` (CUBE) | 12 | `7/12` | `7/12` | `7` |
| `K₂,₂,₂` (OCT) | 12 | `5/12` | `5/12` | `5` |
| `K₄ ∖ e` diagonal | 5 | `8/15` | `1/2` | `3` |
| `K₄ ∖ e` periférica | 5 | `37/60` | `5/8` | `3` |

En los grafos transitivos de aristas ambos valores coinciden con `(n−1)/m`; en
el Wheatstone `W = K₄ ∖ e` se separan: la diagonal tiene `φ = 8/15` pero
`R_eff = 1/2`, y cada periférica `φ = 37/60` pero `R_eff = 5/8`. Todo puente
tiene `φ_e = 1 = R_eff(e)`, que el certificado comprueba como testigo extra
(P-391a, P-391b, P-391c).

**39b — el sandwich racional de conectividad.** Con `T₁ = Σ_i 1/λ_i` y
`K_f = n·T₁`, el 38 certifica la cota superior `λ₂ ≤ (n−1)/T₁`. La cota
inferior de Kirchhoff-Foster

    n/K_f = 1/T₁ < λ₂ ≤ n(n−1)/K_f

cierra el sandwich sin raíces cuadradas ni autovalores flotantes. El
certificado cuenta raíces distintas del polinomio reducido con la secuencia de
Sturm y extremos `Fraction`: exige cero raíces en `(0, 1/T₁]` y al menos una en
`(1/T₁, (n−1)/T₁]`. La igualdad superior caracteriza a los grafos completos:

| grafo | `K_f` | `n/K_f` | `n(n−1)/K_f` |
|---|---|---|---|
| `K₄` | `3` | `4/3` | `4` (igualdad) |
| `Q₃` | `58/3` | `12/29` | `84/29` |
| `K₂,₂,₂` | `13/2` | `12/13` | `60/13` |
| ICO | `28` | `3/7` | `33/7` |
| DOD | `548/3` | `15/137` | `285/137` |

En el dodecaedro el intervalo `(15/137, 285/137]` contiene dos raíces distintas,
que es más de lo que el contrato exige. El caso `n = 2` es degenerado:
`λ₂ = 2 = 1/T₁ = (n−1)/T₁`, y se marca como tal relajando la desigualdad
estricta inferior (P-391d, P-391e).

**39c — el flujo de Thomson.** Para un par `(u, v)` el flujo de Kirchhoff de
mínima disipación es

    p = L⁺ (e_u − e_v),   i_e = p_b − p_a   para cada arista e = (a, b).

El certificado exige la ley de corrientes de Kirchhoff `B i = e_u − e_v`, la
caída en el espacio de corte `P_cyc i = 0`, la disipación

    P_Kirch = Σ_e i_e² = R_eff(u, v) ≤ d(u, v),

y la eficiencia paralela `η_par = R_eff / d ≤ 1`. La cota es exacta porque el
flujo unitario por un camino mínimo es un testigo con energía `d(u, v)`. Cada
componente se prueba con dos pares deterministas: el de su primera arista
local (par adyacente) y el vértice más lejano en distancia de BFS desde el
primer vértice, con desempate por la etiqueta menor (par antipodal):

| sólido | par antipodal | `R_eff` | `d` | `η_par` |
|---|---|---|---|---|
| tetraedro | `0–1` | `1/2` | `1` | `1/2` |
| cubo | `0–7` | `5/6` | `3` | `5/18` |
| octaedro | `0–1` | `1/2` | `2` | `1/4` |
| icosaedro | `0–11` | `1/2` | `3` | `1/6` |
| dodecaedro | `0–17` | `7/6` | `5` | `7/30` |

En un árbol `η_par = 1` en los dos pares, porque el camino mínimo es único
(P-391f, P-391g).

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 39 y los digests de los
anillos 5 a 38 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36,
`65f46cc7…` del 37 y `a8a71e74…` del 38 intactas (P-391j). La cascada rechaza
una bandera sin su lectura previa (P-391h) y el verificador autónomo recalcula
los `φ_e`, los dos extremos del sandwich y `P_Kirch`, refutando la mutación de
un byte en cualquiera de ellos incluso después de rehashear el digest
(P-391i). Con las tres banderas encendidas la red de cuatro módulos firma
`59cadba4…`.


### Tiempos de impacto, sandwich normalizado y Kemeny de las platónicas

El anillo 40 apila tres lecturas nuevas sobre el 39: el tiempo medio de
impacto con su identidad de conmutación, el sandwich de Sturm sobre el
laplaciano **normalizado** con la cota isoperimétrica de Cheeger–Mohar, y la
constante de Kemeny exacta de los cinco sólidos de Platón. Las tres siguen en
`int` y `Fraction`, sin `float`, sin raíces y sin red. La cascada opt-in es
`flujo_thomson_platonicos` → `kemeny_hitting_commute` (40a) →
`sturm_normalizado_cheeger` (40b) → `kemeny_hitting_platonicos` (40c).

**40a — el tiempo medio de impacto.** En una componente conexa `C` con `m`
aristas y grados `d`, el tiempo medio de impacto `H(u, v)` se obtiene
resolviendo el sistema reducido de las ecuaciones de primer paso

    d_u h_u − Σ_{w ~ u} h_w = d_u,   h_v = 0,

sobre `C ∖ {v}`, con eliminación de Gauss exacta. Esa vía es independiente de
la fórmula de la pseudo-inversa que ya publicó el 33b; el certificado exige que
ambas coincidan en cada par ordenado. Sobre la matriz resultante comprueba la
recurrencia `(P H)_{uv} = H_{uv} − 1`, la conmutación de
Chandra–Davis–Greenshtein

    H(u, v) + H(v, u) = 2 m R_eff(u, v),

y la constante de Kemeny

    K = Σ_v (d_v / 2m) H(u, v),

independiente del origen `u`. El impacto no es simétrico aunque la resistencia
sí lo sea: en `P₄`, `H(0, 1) = 1` pero `H(1, 0) = 5`, mientras
`R_eff(0, 1) = R_eff(1, 0)`.

| grafo | `K` | impacto extremo |
|---|---|---|
| `K₄` | `9/4` | todos `3` |
| `C₄` | `5/2` | `H(0, 2) = 4` |
| `P₄` | `19/6` | `H(0, 3) = H(3, 0) = 9` |
| pata `K₁,₃` más arista | `61/24` | `H(2, 3) = 9` |

**40b — el sandwich normalizado y Cheeger–Mohar.** Con
`L_norm = D^{−1/2} L D^{−1/2}` el laplaciano normalizado, sus autovalores
`μ_i` son las raíces del polinomio generalizado entero `Q(t) = det(tD − L)`.
El certificado lo evalúa por determinantes enteros en `t = 0, …, n`, interpola
sobre `Fraction` y divide por `t` para obtener `Q̃(t) = Q(t)/t`, mónico y de
coeficientes enteros, que conserva `μ₂, …, μ_n`. Como

    K = Σ_{i=2}^n 1/μ_i

y `μ₂` es el menor autovalor no nulo, se sigue el sandwich racional

    1/K < μ₂ ≤ (n−1)/K,

con igualdad superior solo en el grafo completo. La secuencia de Sturm de
`Q̃` certifica cero raíces en `(0, 1/K]` y al menos una en `(1/K, (n−1)/K]`.
La conductancia `φ = min_S corte(S)/vol(S)` cierra además

    φ²/2 ≤ μ₂ ≤ 2φ,

la desigualdad de Cheeger–Mohar; se enumera solo en componentes con `n ≤ 12`.
El caso `n = 2` es degenerado y se relaja con `μ₂ = 1/K = (n−1)/K`.

| grafo | `K` | `1/K` | `(n−1)/K` | `φ` |
|---|---|---|---|---|
| `K₄` | `9/4` | `4/9` | `4/3` (igualdad) | `2/3` |
| `Q₃` | `29/4` | `4/29` | `28/29` | `1/3` |
| `K₂,₂,₂` | `13/3` | `3/13` | `15/13` | `1/2` |
| ICO | `35/3` | `3/35` | `33/35` | `1/3` |
| DOD | `137/5` | `5/137` | `95/137` | no enumerada |

En el dodecaedro el intervalo `(5/137, 95/137]` contiene dos raíces distintas,
más de lo que el contrato exige, y la conductancia no se enumera porque
`n = 20 > 12`.

**40c — la simetría impacto–resistencia y el Kemeny de las platónicas.** En los
cinco sólidos de Platón, que son distancia-regulares, el perfil de impacto
depende solo de la distancia: todas las parejas ordenadas a una misma distancia
comparten `H(u, v)`. Con `T₁ = Σ_i 1/λ_i` y grado constante `d`, la identidad
espectral `μ_i = λ_i/d` da

    K = Σ_{i=2}^n 1/μ_i = d T₁,

de modo que la constante de Kemeny se cruza con la traza inversa del
laplaciano combinatorio ya publicada por el 38b. La simetría
impacto–resistencia es la conmutación `H(u, v) + H(v, u) = 2m R_eff`; la
uniformidad por distancia y la simetría del perfil se publican como
observaciones, sin imponerse a redes regulares arbitrarias.

| sólido | `K` | `T₁` | perfil `H` por distancia |
|---|---|---|---|
| tetraedro | `9/4` | `3/4` | `(3)` |
| cubo | `29/4` | `29/12` | `(7, 9, 10)` |
| octaedro | `13/3` | `13/12` | `(5, 6)` |
| icosaedro | `35/3` | `7/3` | `(11, 14, 15)` |
| dodecaedro | `137/5` | `137/15` | `(19, 27, 32, 34, 35)` |

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 40 y los digests de los
anillos 5 a 39 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36,
`65f46cc7…` del 37, `a8a71e74…` del 38 y `59cadba4…` del 39 intactas
(P-401j). La cascada rechaza una bandera sin su lectura previa (P-401h) y el
verificador autónomo recalcula la matriz de impactos, los dos extremos del
sandwich normalizado y la traza inversa de las platónicas, refutando la
mutación de un byte en cualquiera de ellos incluso después de rehashear el
digest (P-401i). Con las tres banderas encendidas la red de cuatro módulos
firma `c8ec77bf…`.


### Correlación de Rayleigh, asimetría de Tetali y distancia regular

El anillo 41 apila tres lecturas nuevas sobre el 40, todas en `int` y
`Fraction`, sin `float`, sin determinantes aproximados y sin red: la
correlación negativa de Rayleigh sobre árboles de expansión, la asimetría de
Tetali con su sandwich biarmónico y los números de intersección de las cinco
platónicas con su recurrencia radial. La cascada opt-in es
`kemeny_hitting_platonicos` → `rayleigh_arboles_generadores` (41a) →
`tetali_biarmonico` (41b) → `distancia_regular_platonicos` (41c).

**41a — la correlación de Rayleigh sobre árboles.** Sea `B` la matriz de
incidencia `n × m` de una componente conexa `C` con `m` aristas unitarias y
`L⁺` la pseudo-inversa de su laplaciano. La matriz de corte

    P_cut = Bᵀ L⁺ B

tiene diagonal `p_e = R_eff(e)`, la probabilidad de que la arista `e` esté en
un árbol de expansión uniforme, porque `p_e = τ_e / τ(C)` con
`τ_e = τ(C) − τ(C ∖ e)`. Sobre el reticulado de árboles la covarianza de los
indicadores de arista es `p_e p_f − (P_cut)_{ef}²`, y la correlación de
Rayleigh afirma que es no negativa para todo par de aristas,

    0 ≤ p_e p_f − (P_cut)_{ef}² ≤ p_e p_f,

con igualdad superior si y solo si `(P_cut)_{ef} = 0`. La diagonal suma la ley
de Foster `Σ_e p_e = n_C − 1`. Los menores se contrastan contra el conteo
determinantal por doble deleción
`τ_{ef} = τ − τ_e − τ_f + τ(C ∖ {e, f})`. En la red de aristas paralelas las
columnas se cuentan con multiplicidad.

| sólido | `τ` | `p_e = R_eff` |
|---|---|---|
| tetraedro | `16` | `1/2` |
| cubo | `384` | `7/12` |
| octaedro | `384` | `5/12` |
| icosaedro | `5184000` | `11/30` |
| dodecaedro | `5184000` | `19/30` |

**41b — la asimetría de Tetali y el sandwich biarmónico.** Para cada par
ordenado `(u, v)` la identidad de Tetali expresa la asimetría del tiempo de
impacto como una suma de resistencias ponderada por los grados,

    H(u, v) − H(v, u) = Σ_w d_w (R_eff(v, w) − R_eff(u, w)).

El término derecho es antisimétrico y se anula en todo grafo regular, de modo
que allí `H` es simétrica; en general la simetría se publica como observación y
solo se certifica la equivalencia, **en grafos regulares**, entre simetría de
`H` y diagonal constante de `L⁺`. La métrica biarmónica `M2 = (L⁺)²` cierra

    ½ Σ_{u,v} ‖L⁺(e_u − e_v)‖² = n_C · tr(L^{+2}),

y la traza verifica el sandwich racional

    (tr L⁺)² / (n_C − 1) ≤ tr(L^{+2}) < (tr L⁺)²

para `n_C ≥ 3`. La cota inferior se alcanza si y solo si el grafo es completo
con pesos uniformes; la superior es estricta en cuanto `L⁺` tiene rango mayor
que uno. El caso `n_C < 3` es degenerado y no impone sandwich (en `K₂`, `L⁺`
tiene rango uno y `tr(L^{+2}) = (tr L⁺)²`).

| grafo | `tr L⁺` | `tr(L^{+2})` | igualdad inferior |
|---|---|---|---|
| `K₄` | `3/4` | `3/16` | sí |
| `C₄` | `5/4` | `9/16` | no |
| `Q₃` | `29/12` | `139/144` | no |
| `K₂,₂,₂` | `13/12` | `35/144` | no |
| ICO | `7/3` | `53/90` | no |
| DOD | `137/15` | `3197/450` | no |

**41c — números de intersección y recurrencia radial.** En un grafo conexo
distancia-regular el número de vecinos de un vértice en las capas
`L_{k−1}, L_k, L_{k+1}` de otro vértice a distancia `k` depende solo de `k`:
son los números `c_k, a_k, b_k` con `c_k + a_k + b_k = d`, `b_0 = d`,
`c_1 = 1` y `b_d = 0`. Con `R_k` la resistencia efectiva común entre vértices a
distancia `k` y `Δ_k = R_{k+1} − R_k`, la recurrencia radial exacta es

    c_k · Δ_{k−1} − b_k · Δ_k = 2 / n

para `k = 1, …, d − 1`, junto con `Δ_0 = (n − 1)/m`. Las seis gráficas de
intersección verdaderas son `K₄: {3; 3}`, `C₄: {2, 1; 1, 2}`,
`Q₃: {3, 2, 1; 1, 2, 3}`, octaedro: `{4, 1; 1, 4}`,
icosaedro: `{5, 2, 1; 1, 2, 5}` y dodecaedro: `{3, 2, 1, 1, 1; 1, 1, 1, 2, 3}`.
El perfil de impacto `H_k` coincide con el publicado por el 40c.

| sólido | `d` | `(b_k)` | `(c_k)` | `(a_k)` | `(Δ_k)` |
|---|---|---|---|---|---|
| tetraedro | 1 | `(3, 0)` | `(0, 1)` | `(0, 2)` | `(1/2)` |
| cubo | 3 | `(3, 2, 1, 0)` | `(0, 1, 2, 3)` | `(0, 0, 0, 0)` | `(7/12, 1/6, 1/12)` |
| octaedro | 2 | `(4, 1, 0)` | `(0, 1, 4)` | `(0, 2, 0)` | `(5/12, 1/12)` |
| icosaedro | 3 | `(5, 2, 1, 0)` | `(0, 1, 2, 5)` | `(0, 2, 2, 0)` | `(11/30, 1/10, 1/30)` |
| dodecaedro | 5 | `(3, 2, 1, 1, 1, 0)` | `(0, 1, 1, 1, 2, 3)` | `(0, 0, 1, 1, 0, 0)` | `(19/30, 4/15, 1/6, 1/15, 1/30)` |

Fuera de la distancia regularidad —`P₄`, `P₃`, la pata— el anillo **no
refuta**: publica `regular_cierra = False`, calcula igualmente recurrencias y
objetivos y deja ver que `c_k Δ_{k−1} − b_k Δ_k ≠ 2/n`. Solo levanta
`ContratoViolado` ante una falla estructural genuina (capas que no suman `n`,
`b_0 ≠ d`, `c_1 ≠ 1`, `b_d ≠ 0`, `c_k + a_k + b_k ≠ d`) o, cuando todas las
componentes son regulares, ante una recurrencia o una semilla radial que no
cierran.

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 41 y los digests de los
anillos 5 a 40 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36,
`65f46cc7…` del 37, `a8a71e74…` del 38, `59cadba4…` del 39 y `c8ec77bf…` del
40 intactas (P-411j). La cascada rechaza una bandera sin su lectura previa
(P-411i) y el verificador autónomo recalcula la matriz de corte, la asimetría
de Tetali y los números de intersección, refutando la mutación de un byte en
cualquiera de ellos incluso después de rehashear el digest (P-411j). Con las
tres banderas encendidas la red de cuatro módulos firma `27b7de23…`.


### Cofactores de Matrix-Tree, principio de Dirichlet y perfil forestal

El anillo 42 apila tres lecturas nuevas sobre el 41, todas en `int` y
`Fraction`, sin `float`, sin resolver sistemas lineales y sin red: los
cofactores de Matrix-Tree con los menores de orden `n−2`, la extensión
armónica con el principio de Dirichlet y el perfil forestal radial con la
dualidad planar de las cinco platónicas. La cascada opt-in es
`distancia_regular_platonicos` → `kirchhoff_menor_forests` (42a) →
`energia_dirichlet_armonicas` (42b) → `arboles_generadores_platonicos` (42c).

**42a — cofactores y bosques de dos componentes.** En una componente conexa
`C` de `n` vértices y `m` aristas, el teorema de Matrix-Tree dice que todo
cofactor principal de `L` vale `τ(C)`, de modo que

    Σ_{v} det L^{(v)} = n · τ(C).

El menor que borra el par `{u, v}` cuenta los bosques de dos componentes que
separan `u` de `v`, y su suma sobre las `n(n−1)/2` parejas es el coeficiente
`c_{n−2}` del polinomio característico `det(xI − L)`:

    Σ_{u<v} det L^{(u,v)} = c_{n−2} = n · τ(C) · tr(L⁺).

La segunda igualdad es la identidad de Kirchhoff–Foster ya publicada por el
41b, de modo que el 42a la vuelve a certificar por una vía determinantal
independiente. La traza de `L⁺` se calcula además de forma directa como
`Σ_v L⁺_{vv}` y se exige que coincida con `c_{n−2}/(nτ)`; la suma de las
resistencias efectivas de todas las parejas se contrasta con `n · tr(L⁺)`.

| sólido | `τ` | `Σ det L^{(v)}` | `c_{n−2}` | `tr L⁺` |
|---|---|---|---|---|
| tetraedro | `16` | `64` | `48` | `3/4` |
| cubo | `384` | `3072` | `7424` | `29/12` |
| octaedro | `384` | `2304` | `2496` | `13/12` |
| icosaedro | `5184000` | `62208000` | `145152000` | `7/3` |
| dodecaedro | `5184000` | `103680000` | `946944000` | `137/15` |

**42b — extensión armónica y principio de Dirichlet.** Para un par `(u, v)`
con `R = R_eff(u, v)` el potencial unitario es

    g(x) = (L⁺_{xu} − L⁺_{xv}) / R + 1 − (L⁺_{uu} − L⁺_{uv}) / R,

que cumple `g(u) = 1`, `g(v) = 0` y `(L g)(x) = 0` en todo vértice interior;
la energía de Dirichlet es `E(g) = gᵀ L g = 1/R`. La cara de corriente unidad
`f(x) = L⁺_{xu} − L⁺_{xv}` satisface `f(u) − f(v) = R` y `E(f) = R`. El
certificado comprueba además el principio variacional `E(g + h) = E(g) + E(h)`
al desplazar un vértice interior, con `E(h) = d(x) > 0`. Las parejas se
agrupan por distancia de BFS y se publican las sumas por capa; la energía total
de una capa de `c` parejas es `c/R_k` y su resistencia total `c·R_k`.

| sólido | energía por capa | resistencia por capa |
|---|---|---|
| tetraedro | `(12)` | `(3)` |
| cubo | `(144/7, 16, 24/5)` | `(7, 9, 10/3)` |
| octaedro | `(144/5, 6)` | `(5, 3/2)` |
| icosaedro | `(900/11, 450/7, 12)` | `(11, 14, 3)` |
| dodecaedro | `(900/19, 200/3, 225/4, 450/17, 60/7)` | `(19, 54, 64, 34, 35/3)` |

**42c — perfil forestal radial y dualidad planar.** El mismo menor
`det L^{(u,v)}` se reagrupa por distancia y se contrasta, pareja a pareja, con
`τ · R_eff(u, v)`, la forma forestal de la identidad de Kirchhoff. En las
platónicas ambas magnitudes son constantes por capa; en redes arbitrarias la
uniformidad se publica como observación y solo se refuta una identidad
estructural. El borde (capa a distancia uno) suma `τ · (n−1)` bosques y `n−1`
resistencias, la ley de Foster. Para un par de sólidos duales, la planaridad
empareja cada arista `e` con su arista dual `e*` y exige

    τ = τ*,   Σ_{e ∈ borde} τ_e + Σ_{e* ∈ borde*} τ_{e*} = m · τ,
    Σ_{e ∈ borde} R_e + Σ_{e* ∈ borde*} R_{e*} = m,

que en el tetraedro, autodual, se reduce a `2·Σ R = m` y `2·Σ τ = m·τ`.

| sólido | `τ` | borde forestal | borde resistivo | pares (nº, diámetro) |
|---|---|---|---|---|
| tetraedro | `16` | `48` | `3` | `(6, 1)` |
| cubo | `384` | `2688` | `7` | `(28, 3)` |
| octaedro | `384` | `1920` | `5` | `(15, 2)` |
| icosaedro | `5184000` | `57024000` | `11` | `(66, 3)` |
| dodecaedro | `5184000` | `98496000` | `19` | `(190, 5)` |

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 42 y los digests de los
anillos 5 a 41 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36,
`65f46cc7…` del 37, `a8a71e74…` del 38, `59cadba4…` del 39, `c8ec77bf…` del
40 y `27b7de23…` del 41 intactas (P-421i). La cascada rechaza una bandera sin
su lectura previa (P-421h) y el verificador autónomo recalcula los cofactores,
la extensión armónica y el perfil forestal, refutando la mutación de un byte
en cualquiera de ellos incluso después de rehashear el digest (P-421i). Con
las tres banderas encendidas la red de cuatro módulos firma `b309f445…`.


### Reducción de Kron–Schur, ciclos de Foster y espectro antipodal

El anillo 43 apila tres lecturas nuevas sobre el 42, todas en `int` y
`Fraction`, sin `float`, sin red y sin resolver sistemas lineales nuevos: la
reducción de Kron en forma de complemento de Schur sobre los terminales, la
conservación nodal de Foster con los ciclos fundamentales ortogonales al
corte, y el espectro antipodal con el polinomio característico factorizado
sobre los enteros. La cascada opt-in es `arboles_generadores_platonicos` →
`reduccion_kron_schur` (43a) → `foster_ciclos_ortogonalidad` (43b) →
`antipodal_espectral_platonicos` (43c).

**43a — reducción de Kron y complemento de Schur.** En una componente conexa
`C` con matriz laplaciana `L`, se parte el índice en terminales `T` e
interiores `I`. El complemento de Schur

    L_red = L_TT − L_TI · L_II⁻¹ · L_IT

es otra vez un laplaciano, de filas que suman cero y con la diagonal
estrictamente positiva y fuera de ella no positiva. Su virtud es que preserva
la resistencia efectiva entre terminales,

    (L_red⁺)_{uu} + (L_red⁺)_{vv} − 2 (L_red⁺)_{uv} = R_eff(u, v),

y, por la fórmula de det-∎ de Schur, multiplica el árbol generador por el
determinante del bloque interior:

    τ(C) = τ(L_red) · det(L_II).

El certificado toma dos familias de terminales en cada componente: `T₂`, un
par cualquiera `{0, 1}`, y `T₃ = {0, 1, 2}` cuando la componente tiene al menos
tres vértices. La reducción se publica como matriz racional, se recalcula
`R_eff` sobre ella y se contrasta con el valor original, y se exige
`det(L_red) · τ_red = τ(C)` en ambas familias. Para componentes de uno o dos
vértices `T₃` queda vacío con los centinelas `det = τ_red = 1`.

| sólido | `τ` | `T₂`: `det` | `T₂`: `τ_red` | `T₂`: `R` | `T₃`: `det` | `T₃`: `τ_red` | `T₃`: `R` |
|---|---|---|---|---|---|---|---|
| tetraedro | `16` | `8` | `2` | `1/2` | `3` | `16/3` | `(1/2, 1/2, 1/2)` |
| cubo | `384` | `224` | `12/7` | `7/12` | `114` | `64/19` | `(7/12, 7/12, 3/4)` |
| octaedro | `384` | `192` | `2` | `1/2` | `56` | `48/7` | `(1/2, 5/12, 5/12)` |
| icosaedro | `5184000` | `1900800` | `30/11` | `11/30` | `522720` | `1200/121` | `(11/30, 11/30, 11/30)` |
| dodecaedro | `5184000` | `3283200` | `30/19` | `19/30` | `1905120` | `400/147` | `(19/30, 9/10, 19/30)` |

**43b — conservación nodal de Foster y ciclos ortogonales.** Con la matriz de
incidencia orientada `B` (`m × n`) y la pseudoinversa `L⁺` se construye el
proyector de corte

    P_cut = Bᵀ L⁺ B,   P_cyc = I − P_cut,

que separa el espacio de aristas en el subespacio de cortes y el de ciclos. El
certificado comprueba cuatro hechos exactos: la diagonal nodal recupera los
grados, `(B P_cut Bᵀ)_{vv} = d_v`; la traza cuenta los vértices menos uno,
`tr P_cut = n − 1`; y, para cada ciclo fundamental `c_f` de un árbol de
expansión, `B c_f = 0`, `P_cut c_f = 0` y `P_cyc c_f = c_f`. El número de
ciclos es el primer número de Betti `β₁ = m − n + 1`, cada soporte se publica
como lista de pares `(arista, ±1)` sobre las cuerdas del árbol, y el indicador
`bosques` vale `1` solo cuando la componente no tiene cuerdas, es decir, cuando
es un árbol.

| sólido | `n` | `m` | `β₁` | `bosques` | `tr P_cut` | `B c_f = 0` |
|---|---|---|---|---|---|---|
| tetraedro | `4` | `6` | `3` | `0` | `3` | sí |
| cubo | `8` | `12` | `5` | `0` | `7` | sí |
| octaedro | `6` | `12` | `7` | `0` | `5` | sí |
| icosaedro | `12` | `30` | `19` | `0` | `11` | sí |
| dodecaedro | `20` | `30` | `11` | `0` | `19` | sí |

**43c — polinomio característico factorizado y espectro antipodal.** El
polinomio `P_L(t) = det(t I − L)` se calcula sobre los enteros y se factoriza
en sus raíces enteras y en los factores cuadráticos irreducibles, de modo que
la verificación no depende de ninguna raíz flotante:

| sólido | `P_L(t)` |
|---|---|
| tetraedro | `t (t − 4)³` |
| cubo | `t (t − 2)³ (t − 4)³ (t − 6)` |
| octaedro | `t (t − 4)³ (t − 6)²` |
| icosaedro | `t (t² − 10 t + 20)³ (t − 6)⁵` |
| dodecaedro | `t (t² − 6 t + 4)³ (t − 2)⁵ (t − 3)⁴ (t − 5)⁴` |

El coeficiente lineal recupera el árbol generador, `|P'_L(0)| = n · τ`, de modo
que la factorización vuelve a certificar `τ` por una vía espectral
independiente: `64`, `3072`, `2304`, `62208000` y `103680000`. La suma de
Foster radial, `n · L⁺_{v₀v₀} + tr(L⁺)`, se contrasta con `2 · tr(L⁺)`, que solo
coincide cuando el sólido es vértice-transitivo; la uniformidad se publica como
observación y solo se refuta en las clases platónicas. Las capas se ordenan por
distancia de BFS desde `v₀`: se publica el número de vértices por capa, la
resistencia efectiva de la capa y los pares antipodales (los que alcanzan el
diámetro).

| sólido | capas | pares por capa | `R` por capa | Foster radial | `tr L⁺` | antipodal |
|---|---|---|---|---|---|---|
| tetraedro | `(1, 3)` | `(0, 3)` | `(0, 3/2)` | `3/2` | `3/4` | `(1/2, 1/2, 1/2)` |
| cubo | `(1, 3, 3, 1)` | `(0, 3, 3, 1)` | `(0, 7/4, 9/4, 5/6)` | `29/6` | `29/12` | `(5/6)` |
| octaedro | `(1, 4, 1)` | `(0, 4, 1)` | `(0, 5/3, 1/2)` | `13/6` | `13/12` | `(1/2)` |
| icosaedro | `(1, 5, 5, 1)` | `(0, 5, 5, 1)` | `(0, 11/6, 7/3, 1/2)` | `14/3` | `7/3` | `(1/2)` |
| dodecaedro | `(1, 3, 6, 6, 3, 1)` | `(0, 3, 6, 6, 3, 1)` | `(0, 19/10, 27/5, 32/5, 17/5, 7/6)` | `274/15` | `137/15` | `(7/6)` |

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 43 y los digests de los
anillos 5 a 42 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36,
`65f46cc7…` del 37, `a8a71e74…` del 38, `59cadba4…` del 39, `c8ec77bf…` del
40, `27b7de23…` del 41 y `b309f445…` del 42 intactas (P-431j). La cascada
rechaza una bandera sin su lectura previa (P-431i) y el verificador autónomo
recalcula la reducción de Kron, la conservación de Foster y el espectro
antipodal, refutando la mutación de un byte en cualquiera de ellos incluso
después de rehashear el digest (P-431j). Con las tres banderas encendidas la
red de cuatro módulos firma `7ca32027…`.


### Desigualdad triangular, Dirichlet–Neumann y polinomio de bosques

El anillo 44 apila tres lecturas nuevas sobre el 43, todas en `int` y
`Fraction`, sin `float`, sin red y sin resolver sistemas lineales nuevos: la
desigualdad triangular de la resistencia efectiva leída en la reducción de
Kron, la energía Dirichlet-a-Neumann con la sensibilidad exacta de
Rayleigh–Foster, y el polinomio de bosques enraizados con el discriminante
dorado de las platónicas. La cascada opt-in es
`antipodal_espectral_platonicos` → `ley_triangulo_kron_arboles` (44a) →
`dirichlet_neumann_rayleigh` (44b) → `polinomio_bosques_platonicos` (44c).

**44a — desigualdad triangular y separación por puentes.** Para toda terna
ordenada de vértices distintos `(u, v, w)` de una misma componente la
resistencia efectiva cumple

    R(u, w) <= R(u, v) + R(v, w),

con igualdad si y solo si `v` separa `u` de `w`, es decir, todo camino de
`u` a `w` pasa por `v`. El exceso
`Δ(u, v, w) = R(u, v) + R(v, w) − R(u, w)` se lee en el triángulo que deja la
reducción de Kron sobre los tres terminales: con conductancias `c_uv, c_vw,
c_uw` y `S = c_uv c_vw + c_vw c_uw + c_uw c_uv` vale

    Δ = 2 c_uw / S.

Por eso `Δ = 0` si y solo si `c_uw = 0`, esto es, si `v` es el único puente
entre `u` y `w`. En un árbol toda arista es puente (`R_eff(e) = 1`) y la
resistencia es aditiva a lo largo del único camino. El certificado publica los
conteos exactos de ternas, positivas, anulaciones y separaciones, la terna
canónica `(v0, v1, v2)` con sus conductancias y su exceso, y contrasta esas
conductancias contra el complemento de Schur directo.

| sólido | `n` | `m` | ternas | separaciones | `Δ` canónico | `c` canónicas |
|---|---|---|---|---|---|---|
| tetraedro | `4` | `6` | `24` | `0` | `1/2` | `(4/3, 4/3, 4/3)` |
| cubo | `8` | `12` | `336` | `0` | `3/4` | `(24/19, 40/57, 24/19)` |
| octaedro | `6` | `12` | `120` | `0` | `1/2` | `(8/7, 12/7, 12/7)` |
| icosaedro | `12` | `30` | `1320` | `0` | `11/30` | `(20/11, 20/11, 20/11)` |
| dodecaedro | `20` | `30` | `6840` | `0` | `11/30` | `(60/49, 60/49, 220/441)` |

**44b — energía Dirichlet-a-Neumann y Rayleigh–Foster exactos.** Sobre cada
componente se eligen hasta tres terminales (los primeros del orden canónico) y
se resuelve el problema armónico con dato `φ = e_0` en el borde: uno en el
primer terminal y cero en los demás. La extensión armónica minimiza la energía
de Dirichlet y su valor nodal coincide con la forma de borde

    E(φ) = φᵀ L_red φ = (L_red)_{00},

que es la entrada de Dirichlet-a-Neumann del operador reducido. En la misma
componente se perturba la primera arista con `δ = 1`. La identidad de
Rayleigh–Foster exacta para el peso de una arista es

    R' = R / (1 + R),        τ' = τ (1 + R),

con `R` la resistencia efectiva entre los extremos de la arista perturbada.
Además toda resistencia efectiva no aumenta: `R' <= R` en cada par.

| sólido | `T` | `E(φ)` | `R` | `R'` | `τ` | `τ'` |
|---|---|---|---|---|---|---|
| tetraedro | `(0, 1, 2)` | `8/3` | `1/2` | `1/3` | `16` | `24` |
| cubo | `(0, 1, 2)` | `48/19` | `7/12` | `7/19` | `384` | `608` |
| octaedro | `(0, 1, 2)` | `20/7` | `5/12` | `5/17` | `384` | `544` |
| icosaedro | `(0, 1, 2)` | `40/11` | `11/30` | `11/41` | `5184000` | `7084800` |
| dodecaedro | `(0, 1, 2)` | `760/441` | `19/30` | `19/49` | `5184000` | `8467200` |

**44c — polinomio de bosques enraizados y discriminante dorado.** Con `L` el
laplaciano de la componente, el polinomio de bosques enraizados es

    F(x) = det(x I + L) / x = Σ f_k x^k,   0 <= k <= n − 1,

con coeficientes enteros ascendentes. Sus identidades son

    f_0 = F(0) = n τ,   F(1) = det(I + L),   f_1 = f_0 tr(L⁺).

En las cinco platónicas `F` se factoriza en enteros. El icosaedro aporta el
factor cuadrático mónico `x² + 10x + 20` con multiplicidad tres y el
dodecaedro `x² + 6x + 4`, también con multiplicidad tres; ambos tienen
discriminante `20`. El recibo publica el polinomio completo, el cociente exacto
por `q³` y el discriminante, y deja vacíos los factores que no aplican.

| sólido | `F` | grado | `f_0` | `F(1)` | factor |
|---|---|---|---|---|---|
| tetraedro | `64 + 48x + 12x² + x³` | `3` | `64` | `125` | — |
| cubo | `3072 + 7424x + … + x⁷` | `7` | `3072` | `23625` | — |
| octaedro | `2304 + 2496x + … + x⁵` | `5` | `2304` | `6125` | — |
| icosaedro | grado `11` | `11` | `62208000` | `500697337` | `(x² + 10x + 20)³` |
| dodecaedro | grado `19` | `19` | `103680000` | `107307307008` | `(x² + 6x + 4)³` |

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 44 y los digests de los
anillos 5 a 43 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36,
`65f46cc7…` del 37, `a8a71e74…` del 38, `59cadba4…` del 39, `c8ec77bf…` del
40, `27b7de23…` del 41, `b309f445…` del 42 y `7ca32027…` del 43 intactas
(P-441j). La cascada rechaza una bandera sin su lectura previa (P-441j) y el
verificador autónomo recalcula la ley del triángulo, la energía de
Dirichlet–Neumann y el polinomio de bosques, refutando la mutación de un byte
en cualquiera de ellos incluso después de rehashear el digest (P-441j). Con
las tres banderas encendidas la red de cuatro módulos firma `1e87e9ec…`.

### La sección canónica de Kron, la fibra Y–Δ y el rango jacobiano

El anillo 45 no vuelve a medir la reducción: mide **lo que la reducción no
puede devolver**. Apila tres lecturas sobre el 43–44, todas en `Fraction` y en
números duales exactos `Q[ε]/(ε²)`:

`polinomio_bosques_platonicos` → `seccion_canonica_kron` (45a) →
`testigos_fibra_kron` (45b) → `rango_jacobiano_kron` (45c).

**45a — sección canónica sin interiores.** En una componente conexa con
terminales canónicas `T` (las tres primeras del orden de la componente, o
menos si la componente tiene menos vértices), la reducción de Kron da

    L_red = L_TT − L_TI L_II⁻¹ L_IT.

La **sección canónica** es la gráfica sobre `T` cuyas aristas son todos los
pares y cuyas conductancias son `c_ij = −(L_red)_ij`. No tiene vértices
interiores y, por construcción, su laplaciano ponderado es exactamente
`L_red`: toda la información del interior que sobrevive al borde cabe en esas
conductancias. La sección **no es la inversa** de la reducción. Los `n − |T|`
vértices interiores desaparecen con sus pesos; por eso `n > |T|` implica que la
reducción no es inyectiva (P-451c). El recibo publica la sección, el
laplaciano reducido aplanado, las resistencias efectivas entre terminales y
cuatro cierres: la sección reproduce `L_red`, las resistencias coinciden, las
conductancias son positivas y cada fila del laplaciano anula.

| grafo | `n` | `\|T\|` | interiores | pares | aristas | conductancias | rango | `dof` | no inyectiva |
|---|---|---|---|---|---|---|---|---|---|
| tetraedro | 4 | 3 | 1 | 3 | 3 | `(4/3, 4/3, 4/3)` | 3 | 3 | sí |
| cubo | 8 | 3 | 5 | 3 | 3 | `(24/19, 24/19, 40/57)` | 3 | 9 | sí |
| octaedro | 6 | 3 | 3 | 3 | 3 | `(8/7, 12/7, 12/7)` | 3 | 9 | sí |
| icosaedro | 12 | 3 | 9 | 3 | 3 | `(20/11, 20/11, 20/11)` | 3 | 27 | sí |
| dodecaedro | 20 | 3 | 17 | 3 | 3 | `(60/49, 220/441, 60/49)` | 3 | 27 | sí |
| K2 | 2 | 2 | 0 | 1 | 1 | `(1)` | 1 | 0 | no |
| P4 | 4 | 3 | 1 | 3 | 2 | `(1, 0, 1)` | 2 | 1 | sí |
| estrella K1,3 | 4 | 3 | 1 | 3 | 2 | `(1, 1, 0)` | 2 | 1 | sí |
| C4 | 4 | 3 | 1 | 3 | 3 | `(1, 1/2, 1)` | 3 | 1 | sí |
| pata | 4 | 3 | 1 | 3 | 3 | `(1, 1, 1)` | 3 | 1 | sí |
| rueda de 5 | 5 | 3 | 2 | 3 | 3 | `(15/11, 9/11, 15/11)` | 3 | 5 | sí |

La columna `dof` es la del 45c; las demás se leen en el 45a. El caso `K2`
enseña el único cierre trivial: sin interiores la reducción sí es inyectiva.

**45b — testigos Y–Δ y camino oculto.** La reducción no es inyectiva, y el
recibo lo demuestra con dos pares de redes distintas que comparten borde. La
estrella `Y` de conductancias `(1, 2, 3)` sobre un centro oculto y el triángulo
`Δ` de conductancias `(1/3, 1/2, 1)` sobre las mismas tres terminales tienen el
mismo laplaciano reducido; sus resistencias entre pares son `(3/2, 4/3, 5/6)`,
y la resistencia en serie de dos pesos es `1/w_1 + 1/w_2`, no su producto. Los
caminos ocultos `(1, 2)` y `(3/4, 6)` entre dos terminales tienen la misma
conductancia en serie `2/3` y, por tanto, la misma resistencia efectiva `3/2`.
El testigo no prueba que *toda* fibra sea trivial o no trivial: demuestra que
hay fibras de más de un punto y que la sección canónica es **una elección**,
no una inversa. Por componente se publica además el diagnóstico `n > |T|`,
que es exactamente la condición de que la sección olvide interiores.

**45c — rango jacobiano exacto y grados de libertad.** Para cada componente,
con `m` aristas y `P` pares de terminales, se deriva cada entrada
`(L_red)_ij` respecto de cada peso `w_e` con duales exactos:

    J[(i, j), e] = −∂(L_red)_ij / ∂w_e.

El rango exacto de `J` —eliminación racional, sin aproximar— fija la dimensión
de la imagen local de la reducción; el núcleo es la fibra infinitesimal y su
dimensión es `dof = m − rango(J)`. Tres testigos fijos fijan la escala:

| testigo | `n` | `m` | `P` | rango | `dof` |
|---|---|---|---|---|---|
| estrella de tres puntas | 4 | 3 | 3 | 3 | 0 |
| camino oculto | 3 | 2 | 1 | 1 | 1 |
| rueda de 5 con 4 terminales | 5 | 8 | 6 | 6 | 2 |

La rueda sólo pierde dos grados de libertad: los cuatro radios del centro
oculto quedan sujetos por las seis entradas del borde. El jacobiano de la
estrella `(1, 2, 3)` es la matriz `3 × 3` con filas `(2/9, 2/9, −1/9)` y sus
permutaciones; el del camino es la matriz `1 × 2` `(1/4, 1/4)`. El recibo
publica `P × m`, el rango, los grados de libertad y las matrices completas.

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 45 y los digests de los
anillos 5 a 44 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36,
`65f46cc7…` del 37, `a8a71e74…` del 38, `59cadba4…` del 39, `c8ec77bf…` del
40, `27b7de23…` del 41, `b309f445…` del 42, `7ca32027…` del 43 y `1e87e9ec…`
del 44 intactas (P-451j). La cascada rechaza una bandera sin su lectura previa
(P-451j) y el verificador autónomo recalcula la sección, los testigos de la
fibra y el rango jacobiano, refutando la mutación de un byte en cualquiera de
ellos incluso después de rehashear el digest (P-451j). Con las seis banderas
encendidas —las tres del 44 y las tres del 45— la red de cuatro módulos firma
`32615d3e…`.

### La energía armónica de Schur, la curvatura hiperdual y el balance de grados de libertad

El anillo 46 no vuelve a medir la sección ni el rango: mide **qué energía se
guarda en el interior que la sección olvida** y **cómo se reparte el borde**.
Apila tres lecturas sobre el 45, en `Fraction` y en números hiperduales
bivariados exactos `Q[ε1, ε2]/(ε1², ε2²)`:

`rango_jacobiano_kron` → `energia_armonica_schur` (46a) →
`curvatura_hiperdual_kron` (46b) → `balance_grados_libertad_kron` (46c).

**46a — extensión armónica interior.** Con terminales canónicas `T`, el
potencial `u_T = (0, 1, …, |T| − 1)` se extiende al interior resolviendo el
sistema de Dirichlet:

    u_I* = −L_II⁻¹ L_IT u_T.

La extensión satisface el equilibrio nodal `(L u*)_I = 0`, conserva **toda** la
energía en el borde (`u*ᵀ L u* = u_Tᵀ L_red u_T`) y admite la descomposición
ortogonal de Dirichlet: para una perturbación `d` soportada en el interior,

    E(u* + d) = E(u*) + dᵀ L_II d,

con brecha `dᵀ L_II d > 0` siempre que `I ≠ ∅`. El recibo publica `u_T`, la
extensión `u*`, el residuo `(L u*)_I`, las dos energías y la brecha
`L_II[0][0]` de la primera perturbación `d = (1, 0, …)`.

| grafo | extensión `u*` | `E(u*)` | `E(u_T)` | brecha |
|---|---|---|---|---|
| tetraedro | `(0, 1, 2, 1)` | `8` | `8` | `3` |
| cuadrado | `(0, 1, 2, 1)` | `4` | `4` | `2` |
| estrella K1,3 | `(0, 1, 2, 0)` | `5` | `5` | `1` |
| P4 | `(0, 1, 2, 2)` | `2` | `2` | `1` |
| rueda de 5 | `(0, 1, 2, 1, 1)` | `6` | `6` | `3` |

Sin interiores la extensión es la propia frontera y la brecha es cero: la
descomposición de Dirichlet se vuelve trivial.

**46b — curvatura hiperdual de Kron.** La entrada `(L_red)_01` del primer par
de terminales se deriva dos veces con hiperduales bivariados. Cada arista
aporta `w_e + s_e ε1 + t_e ε2`; la parte `ε1 ε2` de la reducción es la
derivada mixta exacta

    H[e, f] = ∂² (L_red)_01 / ∂w_e ∂w_f.

Sembrar la misma arista dos veces (`ε1 = ε2 = 1`) da la segunda derivada pura,
porque `(ε1 + ε2)² = 2 ε1 ε2`. El Hessiano distingue el borde plano del
interior oculto: `Δ` de tres terminales tiene `H ≡ 0`, mientras la estrella y
el camino oculto tienen entradas no nulas. La rueda de 5 —con `(0, 1, 2, 3)`
como terminales— da `H[0][0] = 48/1331`, `H[1][1] = 126/1331`,
`H[2][2] = 192/1331` y `H[0][1] = 25/1331`; las aristas entre terminales no
contribuyen a `(L_red)_01` y dejan su fila nula.

| testigo | `n` | `m` | terminales | pares | lineal |
|---|---|---|---|---|---|
| `Δ` de tres | 3 | 3 | `(0, 1, 2)` | 3 | sí |
| estrella de tres | 4 | 3 | `(0, 1, 2)` | 3 | no |
| camino oculto | 3 | 2 | `(0, 2)` | 1 | no |

**46c — balance `m = rango + dof` y ley de Foster reducida.** El rango
jacobiano del 45 fija la dimensión de la imagen y los grados de libertad
`dof = m − rango(J)`. Sobre la sección canónica, la ley de Foster se reduce a

    Σ_e w_e R_eff^{K_|T|}(e) = |T| − 1,

una identidad que se cumple para toda componente conexa. El recibo publica
`m`, el rango, `dof`, el primer número de Betti `β₁ = m − n + 1`, las
conductancias y resistencias de la sección y el valor de Foster con su
esperado. Cuatro testigos fijan la escala:

| testigo | `n` | `m` | terminales | rango | `dof` | `β₁` | Foster |
|---|---|---|---|---|---|---|---|
| estrella de tres | 4 | 3 | 3 | 3 | 0 | 0 | 2 |
| `Δ` de tres | 3 | 3 | 3 | 3 | 0 | 1 | 2 |
| camino oculto | 3 | 2 | 2 | 1 | 1 | 0 | 1 |
| rueda de 5 | 5 | 8 | 4 | 6 | 2 | 4 | 3 |

La rueda sólo pierde dos grados de libertad porque los cuatro radios del centro
oculto quedan sujetos por las seis entradas del borde; su Foster reducido vale
`3 = |T| − 1`. Ninguna de las tres lecturas reconstruye los pesos interiores:
miden la energía, la curvatura y el reparto de grados de libertad que el borde
conserva, no el interior que la sección olvidó.

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 46 y los digests de los
anillos 5 a 45 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36,
`65f46cc7…` del 37, `a8a71e74…` del 38, `59cadba4…` del 39, `c8ec77bf…` del
40, `27b7de23…` del 41, `b309f445…` del 42, `7ca32027…` del 43,
`1e87e9ec…` del 44 y `32615d3e…` del 45 intactas (P-461j). La cascada rechaza
una bandera sin su lectura previa (P-461j) y el verificador autónomo recalcula
la extensión armónica, el Hessiano hiperdual y el balance de Foster, refutando
la mutación de un byte en cualquiera de ellos incluso después de rehashear el
digest (P-461j). Con las nueve banderas encendidas —las seis del 44–45 y las
tres del 46— la red de cuatro módulos firma `7bda4ecf…`.

### La partición de aristas, la monotonía de Rayleigh–Schur y el operador de Steklov

El anillo 47 no vuelve a medir la energía ni la curvatura: mide **qué aristas
distinguen el borde y cuáles se pierden en la fibra interior**, cómo cae el
índice de Kirchhoff al reforzar una conductancia y qué espectro de borde queda
certificado. Tres lecturas opt-in sobre el 45–46, en `Fraction`:

`balance_grados_libertad_kron` → `identificabilidad_aristas_kron` (47a) →
`monotonicidad_rayleigh_schur` (47b) → `espectro_steklov_frontera` (47c).

**47a — partición exacta de aristas y núcleo de calibre.** Con el jacobiano
`J` del 45c (`P × m`, derivada de cada entrada de `L_red` respecto de cada
peso), una arista `e` es **identificable** cuando el rango de `J` sin su
columna baja en uno:

    rango(J[:, ≠ e]) = rango(J) − 1
    ⇔ todo v ∈ ker(J) cumple v_e = 0
    ⇔ el peso w_e se lee en L_red (infinitesimalmente).

En caso contrario la arista queda **acoplada a la fibra interior**: hay una
dirección del núcleo que la mueve sin mover el borde. La identificación es
local en los pesos declarados, no una inversión global. El recibo publica la
partición, el rango, `dof = m − rango(J)`, la base exacta del núcleo y las
columnas nulas. Seis testigos fijan la escala:

| testigo | `n` | `m` | `\|T\|` | `P` | rango | `dof` | identificables | acopladas |
|---|---|---|---|---|---|---|---|---|
| estrella de tres | 4 | 3 | 3 | 3 | 3 | 0 | 3 | 0 |
| `Δ` de tres | 3 | 3 | 3 | 3 | 3 | 0 | 3 | 0 |
| camino oculto | 3 | 2 | 2 | 1 | 1 | 1 | 0 | 2 |
| rueda de 5 | 5 | 8 | 4 | 6 | 6 | 2 | 0 | 8 |
| `mezcla_b` | 4 | 4 | 3 | 3 | 3 | 1 | 2 | 2 |
| apéndice | 4 | 3 | 3 | 3 | 2 | 1 | 2 | 1 |

Sin interiores (`n = |T|`) no hay fibra y todas las aristas son
identificables: la estrella y el `Δ` dan `3/3`. El camino oculto `(0,1),(1,2)`
con terminales `(0,2)` tiene el núcleo generado por `(1, −1)` —mover los dos
pesos en sentidos opuestos deja el borde intacto— y sus dos aristas quedan
acopladas. En `mezcla_b`, con aristas `(0,1),(1,2),(0,3),(2,3)` y terminales
`(0,1,2)`, el núcleo es `(0, −1, 0, 1)`: las dos primeras aristas son
identificables y las dos que tocan el interior `3` quedan acopladas. En el
apéndice `(0,1),(1,2),(2,3)` con terminales `(0,1,2)`, la arista colgante
`(2,3)` es la única acoplada. **Acoplada no significa invisible**: significa
que el núcleo la mueve; su columna puede seguir siendo no nula, como en
`mezcla_b`, y entonces el borde sí la detecta (47b).

**47b — monotonía exacta de Rayleigh–Schur.** Duplicar el peso de una arista
(`w_e → 2 w_e`) no puede aumentar ninguna resistencia efectiva entre
terminales: por monotonia de Rayleigh, `R_eff(i, j)` no crece, y por tanto el
índice de Kirchhoff de frontera

    K_f(L_red) = Σ_{i < j} R_eff(i, j)

tampoco crece. El recibo publica `K_f`, los `m` valores perturbados, los
deltas exactos `Δ_e = K_f(L_red(2 w_e)) − K_f(L_red) ≤ 0` y las resistencias
perturbadas. El delta es **estrictamente negativo exactamente cuando la
columna `e` del jacobiano no es nula**:

| testigo | `K_f` | deltas `Δ_e` |
|---|---|---|
| estrella de tres | `6` | `(−1, −1, −1)` |
| `Δ` de tres | `2` | `(−2/5, −2/5, −2/5)` |
| camino oculto | `2` | `(−1/2, −1/2)` |
| rueda de 5 | `52/15` | `(−136/345)⁴, (−59/330)⁴` |
| `mezcla_b` | `5/2` | `(−1/2, −1/2, −3/14, −3/14)` |
| apéndice | `4` | `(−1, −1, 0)` |

El apéndice es el testigo del borde ciego: la arista colgante `(2,3)` no toca
ninguna entrada de `L_red`, su columna es nula y `Δ = 0`. En `mezcla_b` las
aristas `(0,3)` y `(2,3)` están acopladas al calibre y sin embargo mueven el
borde (`Δ = −3/14`): la monotonía estricta **no** es la identificabilidad. La
rueda reparte sus ocho caídas en dos grupos: `−136/345` en las cuatro aristas
del ciclo y `−59/330` en los cuatro radios del centro oculto.

**47c — operador de Steklov discreto y cota de Rayleigh.** Para una componente
con terminales `T` e interiores `I`, el operador de Dirichlet–Neumann discreto
(Steklov) es exactamente el laplaciano reducido de Kron:

    Λ_T = L_TT − L_TI L_II⁻¹ L_IT = L_red.

El recibo publica su polinomio característico monico exacto
`P_{Λ_T}(t) = det(t I − L_red) = c_0 + c_1 t + … + c_s t^s` en coeficientes
ascendentes, y certifica las identidades de Vieta `c_0 = 0`, `c_s = 1`,
`c_{s−1} = −tr(L_red)` y `c_1 = (−1)^{s−1} s τ`, con `τ` el cofactor
`(s−1) × (s−1)`. El índice de Kirchhoff de frontera se lee en los dos primeros
coeficientes no nulos:

    K_f(L_red) = −s c_2 / c_1,     s = |T| ≥ 2.

| testigo | `P_{Λ_T}(t)` | `τ` | `K_f` | `λ₂ ≥` | `λ₂ ≤` |
|---|---|---|---|---|---|
| estrella de tres | `t − 2t² + t³` | `1/3` | `6` | `1/2` | `1` |
| `Δ` de tres | `9t − 6t² + t³` | `3` | `2` | `3/2` | `3` |
| camino oculto | `−t + t²` | `1/2` | `2` | `1` | `1` |
| rueda de 5 | `−45t + 39t² − 11t³ + t⁴` | `45/4` | `52/15` | `15/13` | `45/13` |
| `mezcla_b` | `6t − 5t² + t³` | `2` | `5/2` | `6/5` | `12/5` |
| apéndice | `3t − 4t² + t³` | `1` | `4` | `3/4` | `3/2` |

Como los valores propios no nulos de `L_red` son `0 < λ₂ ≤ … ≤ λ_s`, la suma
`Σ_{k≥2} 1/λ_k = K_f/s` da el sándwich racional

    s / K_f  ≤  λ₂(L_red)  ≤  s (s − 1) / K_f.

La cota superior se sigue de `1/λ_k ≤ 1/λ₂`; la inferior se certifica **sin
resolver el espectro**: con `q(t) = P(t)/t` se comprueba el signo
`(−1)^{s−1} q(s/K_f) ≥ 0`, que fuerza `λ₂ ≥ s/K_f`. Para `s = 2` el sándwich
colapsa (`1 ≤ λ₂ ≤ 1` en el camino oculto): solo hay un valor propio no nulo.
El operador es el borde, no el grafo: `P` mide el espectro de `L_red`, no los
pesos interiores que la sección olvidó.

**La forma vieja no se rompe.** Las tres banderas son opt-in y exigen su
dependencia; sin ellas no se emite ningún campo del 47 y los digests de los
anillos 5 a 46 son idénticos byte a byte, con las firmas `7e0efde1…` del
baseline, `44e8ca6c…` del 34, `4082107…` del 35, `05e2c231…` del 36,
`65f46cc7…` del 37, `a8a71e74…` del 38, `59cadba4…` del 39, `c8ec77bf…` del
40, `27b7de23…` del 41, `b309f445…` del 42, `7ca32027…` del 43,
`1e87e9ec…` del 44, `32615d3e…` del 45 y `7bda4ecf…` del 46 intactas
(P-471h). La cascada rechaza una bandera sin su lectura previa (P-471g) y el
verificador autónomo recalcula la partición, la monotonía y el espectro,
refutando la mutación de un byte en cualquiera de ellos incluso después de
rehashear el digest (P-471i, P-471j). Con las doce banderas encendidas —las
nueve del 44–46 y las tres del 47— la red de cuatro módulos firma
`59cc3c81…`.


### El certificado de Sturm, el matroide de circuitos y los pesos primos

El anillo 48 no vuelve a medir el espectro de borde: **certifica con Sturm lo
que el 47c sólo acotaba por signo**, parte las columnas del jacobiano en
coloops y circuitos, y comprueba qué parte de esa estructura sobrevive cuando
los pesos dejan de ser unitarios. Tres lecturas opt-in sobre el 47, todas en
`Fraction` y polinomios exactos de `Q[t]`:

`espectro_steklov_frontera` → `certificado_sturm_steklov` (48a) →
`matroide_circuitos_kron` (48b) → `invariancia_pesos_primos` (48c).

**48a — certificado exacto de Sturm.** Sobre `Λ_T = L_red` del 47c, con
`P(t) = t·q(t)`, la cota inferior de Rayleigh vale `t0 = |T| / K_f`. El 47c
comprueba el signo `(−1)^{s−1} q(t0) ≥ 0`, que **no es un certificado de
raíces**: en la rueda de 5 con `T = (0,1,2,3)` el signo en `t = 4` también
pasa, y sin embargo `q` tiene una raíz en `(0,4)` (P-471k). El 48a cuenta
raíces **distintas** con la secuencia de Sturm de la parte libre de cuadrados
`q_sf = q / gcd(q, q')`:

    #raíces distintas de q_sf en (0, t0) = 0  ⇔  λ₂ > t0.

No se reproduce la lectura de la especificación que pedía «cero raíces
dobles»: `q_sf` no tiene raíces dobles por construcción, y la afirmación
correcta es sobre el número de raíces distintas bajo `t0`. Además se **aísla**
`λ₂`: se parte de la cota superior `s(s−1)/K_f`, se duplica hasta encerrar una
raíz y se biseca hasta un ancho `≤ 1/64`; si la raíz es racional el intervalo
se cierra en un punto `[r, r]`. Se publica también la multiplicidad de `λ₂` en
`q`. Seis testigos fijan la escala:

| testigo | `P(t)` | `K_f` | `t0` | `λ₂` aislado | mult. |
|---|---|---|---|---|---|
| estrella de tres | `t³ − 2t² + t` | 6 | `1/2` | `[1, 1]` | 2 |
| `Δ` de tres | `t³ − 6t² + 9t` | 2 | `3/2` | `[3, 3]` | 2 |
| camino oculto | `t² − t` | 2 | `1` | `[1, 1]` | 1 |
| rueda de 5 | `t⁴ − 11t³ + 39t² − 45t` | `52/15` | `15/13` | `[765/256, 4995/1664]` | 2 |
| `mezcla_b` | `t³ − 5t² + 6t` | `5/2` | `6/5` | `[639/320, 321/160]` | 1 |
| apéndice | `t³ − 4t² + 3t` | 4 | `3/4` | `[255/256, 129/128]` | 1 |

Las raíces de `q` son `λ₂ ≤ … ≤ λ_s`; el certificado no diagonaliza el
operador ni publica las demás raíces, sólo que ninguna cae bajo `t0` y qué
intervalo contiene a la menor. En la red de cuatro módulos (`K₄`, `T =
(0,1,2)`) el polinomio es `t³ − 8t² + 16t`, `λ₂ = 4` exacto y el intervalo se
cierra en `[4, 4]` con multiplicidad 2 (P-481c).

**48b — matroide columnar: coloops y circuitos.** Las `m` columnas del
jacobiano del 45c/47a definen un matroide lineal sobre `Q`. Una columna es
**coloop** cuando quitarla baja el rango, `rango(J_{≠e}) = rango(J) − 1`, que
es exactamente la arista identificable del 47a: se verifica por las dos
lecturas, arista a arista, en los seis testigos (P-481d). Las columnas
restantes se agrupan por **circuitos fundamentales** respecto de una base de
pivotes: para cada columna libre `f`, su circuito es `{f} ∪ supp(f)` en la
base, y dos aristas caen en la misma clase acoplada si comparten algún
circuito. La partición cubre las `m` columnas sin huecos ni solapes y el
recibo publica rango, `dof = m − rango` y las clases.

El testigo Y–Δ válido no es el de la especificación: la estrella **unitaria**
`(1,1,1)` no tiene coloops (su núcleo es no nulo). La equivalencia exacta es
la estrella con pesos `(3,3,3)` frente al triángulo con `(1,1,1)`: ambas dan
`P = t³ − 6t² + 9t`, `K_f = 2`, coloops `(0,1,2)` y las mismas tres clases
singleton (P-481e). Seis testigos fijan la escala:

| testigo | `m` | rango | coloops | clases |
|---|---|---|---|---|
| estrella de tres | 3 | 3 | `(0,1,2)` | `(0)(1)(2)` |
| `Δ` de tres | 3 | 3 | `(0,1,2)` | `(0)(1)(2)` |
| camino oculto | 2 | 1 | `∅` | `(0 1)` |
| rueda de 5 | 8 | 3 | `∅` | `(0 1 2 3 4 5 6 7)` |
| `mezcla_b` | 4 | 3 | `(0,1)` | `(0)(1)(2 3)` |
| apéndice | 3 | 2 | `(0,1)` | `(0)(1)(2)` |

**48c — invariancia bajo pesos primos.** Se repite el matroide con la matriz
jacobiana ponderada: la arista `e` lleva el primo `p_e` (los diez primeros
primos ciclados, `primos[e mod 10]`) y la derivada sigue siendo la de `e`. La
medición separa dos afirmaciones y **no las confunde**:

* el **rango y los coloops no cambian** con los pesos: se certifican en cada
  componente y en los seis testigos (P-481f);
* la **partición en clases acopladas sí puede cambiar**: el recibo publica
  `clases_divergen` con los índices de componente donde la partición unitaria
  y la prima difieren, sin presentarlo como fallo (P-481g).

Un ejemplo medido: `n = 5` con aristas
`(0,3),(0,4),(1,3),(1,4),(2,3),(2,4)` tiene rango 3, ningún coloop y clases
unitarias `(0 1)(2 3)(4 5)`, pero con pesos primos colapsa a la clase única
`(0 1 2 3 4 5)`. Sobre el barrido exhaustivo `n ≤ 5` (1.099 grafos, 1.513
componentes) el rango y los coloops son invariantes en todos y la partición
diverge en 27 componentes; por eso la invariancia se afirma sólo para rango y
coloops.

**La forma vieja no se rompe.** Las tres banderas son opt-in y forman una
cadena estricta: sin `espectro_steklov_frontera` no hay 48a, sin 48a no hay
48b y sin 48b no hay 48c (P-481h). Las quince banderas de cascada son
lineales, de modo que el flujo alcanza exactamente **16 estados** (ninguno,
cada prefijo de la cadena); no hay 2¹⁵ combinaciones válidas. Sin las tres
banderas nuevas no se emite ningún campo del 48 y el anillo 47 conserva su
digest byte a byte (P-481i). Con las quince encendidas —las doce del 44–47 y
las tres del 48— la red de cuatro módulos firma `9842d1a5…`. El verificador
autónomo recalcula el certificado de Sturm, el matroide y la barrida de primos,
refutando la mutación de un byte en cualquiera de ellos incluso después de
rehashear el digest (P-481j).


### La degeneración intrínseca, la ley Y–Δ y el sándwich de Cheeger–Steklov

El anillo 49 profundiza el 48 sin volver a medir el borde: enumera **todos**
los circuitos para quitar el sesgo de la base de pivotes, escribe la
transformada estrella–Delta como una ley exacta e invertible, y certifica un
sándwich de Cheeger–Steklov para `λ₂` con las cuentas de Sturm del 48a. Tres
lecturas opt-in sobre el 48, todas en `Fraction`:

`invariancia_pesos_primos` → `anatomia_degeneracion_rref` (49a) →
`ley_exacta_ydelta_parametrica` (49b) → `cota_cheeger_steklov` (49c).

**49a — anatomía de la degeneración.** El 48b parte las columnas del jacobiano
con los **circuitos fundamentales** de una base de pivotes. El 49a enumera en
su lugar **todos** los subconjuntos minimales dependientes —los circuitos del
matroide— y repite la unión-find sobre ellos. La partición **intrínseca**
resultante coincide con la fundamental en cada componente y en los seis
testigos (P-491a): la base elegida no sesga la anatomía. Se comparan tres
especializaciones de los pesos:

* unitarios (`w_e = 1`), la matriz del 48b;
* lote primo A, los diez primos `{2, 3, 5, …, 29}` ciclados;
* lote primo B, los diez primos `{31, 37, …, 71}` ciclados.

El **rango** y los **coloops** son idénticos en las tres, y la partición en
clases es idéntica entre A y B (P-491b). Los pesos unitarios, en cambio,
pueden **refinarla**: en la cruz `n = 5` con aristas
`(0,3),(0,4),(1,3),(1,4),(2,3),(2,4)` la partición unitaria es
`(0 1)(2 3)(4 5)` y la genérica colapsa a `(0 1 2 3 4 5)` (P-491c). Ese
refinamiento se publica como `unidad_refina` y `degeneran`, no como fallo: los
pesos unitarios son una especialización degenerada del matroide genérico. El
barrido exhaustivo `n ≤ 5` (1.099 grafos, 1.513 componentes) encuentra el
refinamiento en 27 componentes con `n = 5`, siempre estricto; rango, coloops y
partición A/B no cambian en ninguno.

**49b — ley exacta estrella–Delta.** Con terminales `T` y pesos de estrella
`y_a > 0`, la reducción de Kron de `K_{1,|T|}` sobre `T` es

    (L_red)_{aa} = y_a − y_a² / S,   (L_red)_{ab} = − y_a y_b / S,
    S = Σ_a y_a,

que es **exactamente** el laplaciano de la Delta completa con aristas
`w_ab = y_a y_b / S`. La inversa sobre la imagen se escribe terminal a
terminal: con `b, c` otros dos terminales,

    y_a = Σ_{j≠a} w_aj + (w_ab w_ac) / w_bc.

Para `|T| = 2` la imagen tiene un solo grado de libertad y se fija
`y_0 = y_1 = 2 w_01`. La ida y vuelta es exacta para `y = (1,2,3)` y
`y = (1,2,3,5)`: `Δ = (1/3,1/2,1)` y `(2/11,3/11,5/11,6/11,10/11,15/11)`
(P-491d). Estrella y Delta comparten `L_red`, el polinomio característico, el
Kirchhoff de frontera y la cuenta de Sturm; con `y = (1,2,3)` ambos dan
`P = (0, 3, −11/3, 1)`, `K_f = 11/3` y cero raíces bajo `t0` (P-491e).

La separación no está en el primer orden sino en la segunda derivada: en
hiperduales `Q[ε₁,ε₂]/(ε₁²,ε₂²)` el hessiano de la sección respecto de los
pesos de arista es **no nulo** para la estrella —su entrada `(0,0)` vale
`5/54`— e **idénticamente cero** para la Delta, cuyas conductancias de sección
son afines en `w` (P-491f). Igualar sólo `L_red`, `P` y `K_f` confunde dos
objetos con curvaturas distintas.

**49c — sándwich de Cheeger–Steklov.** Sobre `L_red`, con conductancias de
frontera `w_ab = −(L_red)_{ab}` y grado ponderado `d_a = Σ_b w_ab`, se define
la constante de Cheeger restringida a cortes con `|S| ≤ |T|/2` y el grado
máximo:

    h_T = min_{|S| ≤ |T|/2} cap(S, T\S) / |S|,   d_max = max_a d_a,
    L = h_T² / (2 d_max) ≤ λ₂(L_red).

Para la cota superior se usa que, para todo corte no trivial,

    λ₂ ≤ |T| cap(S, T\S) / (|S| (|T| − |S|)),

de modo que el mínimo sobre los mismos cortes da

    U = min_S |T| cap(S, T\S) / (|S| (|T| − |S|)).

El sándwich `L ≤ λ₂ ≤ U` se certifica **sin diagonalizar** con las cuentas de
Sturm del 48a: `cuenta(0, L) = 0` y `cuenta(0, U] ≥ 1`; el intervalo racional
`[lo, hi]` del 48a se publica como información, pero en el caso frontera
`U = λ₂` puede sobresalir por arriba de `U` y por eso **no** se usa como
certificado. El testigo de cuatro terminales de `rueda_5`
(`T = (0,1,2,3)`) da `h_T = 3/2`, `d_max = 11/4`, `L = 9/22`, `U = 3` y
`λ₂ = 3` (P-491g): la cota superior del borrador de la especificación (`1/2`)
es falsa y no se reproduce. Para `|T| < 2` no existe `λ₂` y las tres
cantidades son `0`.

**La forma vieja no se rompe.** Las tres banderas son opt-in y forman una
cadena estricta: sin `invariancia_pesos_primos` no hay 49a, sin 49a no hay 49b
y sin 49b no hay 49c (P-491h). Las dieciocho banderas de cascada son lineales,
de modo que el flujo alcanza exactamente **19 estados** (ninguno, cada prefijo
de la cadena); no hay 2¹⁸ combinaciones válidas. Sin las tres banderas nuevas
no se emite ningún campo del 49 y el anillo 48 conserva su digest byte a byte,
`9842d1a5…` (P-491i). Con las dieciocho encendidas la red de cuatro módulos
firma `f5b87ee5…`. El verificador autónomo recalcula la anatomía, la ley Y–Δ y
el sándwich, y refuta la mutación de un byte en cualquiera de los tres bloques
incluso después de rehashear el digest (P-491j). El barrido `n ≤ 5` compara
las tres implementaciones del núcleo con las del verificador autónomo en las
1.513 componentes (1.152 con `λ₂`): cero discrepancias.


### El rango de Veronese, Cauchy–Binet y el corredor total

El anillo 53 no vuelve a medir el borde: mide **cuánto del interior sobrevive
al segundo orden**. Fija las terminales canónicas `T`, escribe el interior
`I = V \ T` y lee la incidencia de cada arista restringida a `I`. Una arista
interior aporta `e_i − e_j`; una de frontera, `e_i`; una terminal–terminal, el
vector nulo. La lectura es opt-in sobre el 49:

`cota_cheeger_steklov` → `veronese_schur_kron` (53).

**53a — el rango es la dimensión de un span de Veroneses.** Cada arista aporta
`χ_e ⊗ χ_e` en las coordenadas `i ≤ j` de `Sym²`. Las interiores tienen punto
fuera de diagonal único por par de vértices y suma de filas nula; las de
frontera aportan diagonales `e_i e_iᵀ`; y `diag ∩ {filas nulas} = {0}`. De ahí
la identidad, **demostrada** y no sólo medida:

    rango = |E(G[I])| + |I_∂|,   I_∂ = vértices interiores tocados por frontera,

con techo `|I|(|I|+1)/2`. El rango se mide con tres lotes de pesos —unitario,
doble y `(1,2,3)`— y ninguno lo mueve: es el único invariante de este anillo
**libre de pesos**. `k`, `supp(H)` y la forma de Smith son diagnósticos del
punto `w`, no del grafo.

**53b — forma cerrada del Hessiano y corredor honesto.** Con `G = L_II⁻¹`,
`w_0 = −L_{I,0}`, `w_1 = −L_{I,1}`, la segunda derivada mixta de la sección
respecto de dos aristas es

    H_ab = −g_ab (A_a B_b + A_b B_a),   A_a = w_0ᵀ G χ_a,   B_a = χ_aᵀ G w_1,

que reproduce el hiperdual de producción. El soporte vivo se mide **sólo sobre
aristas interiores** y contra el **corredor total**: las aristas de algún camino
simple entre dos terminales distintos. El corredor 0–1 de la lectura ajena es
demasiado estrecho: el ensayo deja **197 de 1.716** pares cruzados vivos fuera
del corredor 0–1 y dentro del total, y **ninguno** fuera del total; la diagonal
se comporta igual, con 384 de 3.511 autoacoplamientos fuera del 0–1 y dentro del
total. Un bloque de `G[I]` se
apaga por una de tres causas necesarias —no toca un terminal (vista), una sola
puerta, o simetría— y ninguna se publica como gratis.

**53c — Cauchy–Binet, bosques y bases.** La matriz de incidencia local es
totalmente unimodular, de modo que `det(B_S)² ∈ {0,1}` para todo subconjunto
`S` de `|I|` aristas. Sumar los cuadrados de todos los menores da

    Σ_S det(B_S)² = det L_II = número de bosques generadores con raíz en T,

el teorema de Kirchhoff: los menores no nulos son exactamente las bases, y cada
base pesa uno. El objeto geométrico honesto no es un politopo de pesos: es el
zonoedro de las columnas `χ_e`, y su volumen entero es `det L_II`. La
log-concavidad que la lectura ajena atribuía a `H` es Hodge–Riemann sobre el
matroide, no una propiedad del punto.

**53d — `k = 0` si y solo si `H = 0`.** El ensayo mide los denominadores de
`H` con la base `det L_II` y confirma la dicotomía de planitud: si `k = 0` el
hessiano es idénticamente nulo y recíprocamente. `k` **no** es un invariante:
en el ensayo completo se reparte `0: 102`, `1: 9`, `2: 36` y `3: 89` sobre 236
componentes, y tres testigos fijos dan `3`, `2` y `0` (P-531c). El 53 lo
publica como diagnóstico del punto, con el exponente `4` reservado para «la
base no alcanza», nunca como clase del grafo.

**Los presupuestos se publican.** Enumerar bases y caminos es exponencial; en
vez de devolver un número a medias, el 53 corta por `presupuesto_aristas = 24`,
`presupuesto_bases = 4096` y `presupuesto_corredor = 12` y marca
`cubierto`/`cero_cubierto`/`completo`/`ceros_completo`. Una ley no medida no se
publica como ley: el agregado dice qué quedó fuera.

**La forma vieja no se rompe.** La bandera exige `cota_cheeger_steklov`, que a
su vez exige 49a y 49b: la cascada sigue siendo lineal y pasa de 19 a 20
estados. Sin la bandera el anillo 49 conserva su digest byte a byte,
`f5b87ee5…` (P-531g). Con la bandera la red de cuatro módulos firma
`9318b1fa…`. El verificador autónomo recalcula rango, base, `k`, volumen,
soporte y testigos, y refuta la mutación de cualquiera de ellos incluso después
de rehashear el digest (P-531i). El ensayo completo barre 33.867 grafos y
33.168 componentes con cero discrepancias entre las cuatro leyes y el
verificador.

**Lectura de conjunto.** El 53 separa tres objetos que la intuición mezclaba:
el **rango** —dimensión de un span de Veroneses, independiente de `w`—; la
**base** —`det L_II`, número de bosques, independiente de `w`—; y el **punto**
—`k`, `supp(H)` y la forma de Smith—. Los «grados de libertad» del potencial no
son el rango del Hessiano: son el número de bases. El rango de `H` llega a 4 y
no distingue árboles de ciclos; la base sí cuenta los bosques. Confundirlos
publicaría un invariante falso.


## 7. Lo que este objeto no hace — lista cerrada

1. **No certifica la transformación.** Que B leyera lo que A dejó no dice nada
   sobre si B aplicó la regla acordada. Un recibo de continuidad leído como
   recibo de corrección es un falso verde con firma. El anillo 7
   ([`CONSERVACION.md`](CONSERVACION.md)) **acota** este hueco con una magnitud
   que el cliente declara y se recalcula de las páginas; no lo cierra: una
   medida puede sobrevivir a un valor mal calculado y la línea `limite` lo
   publica en cada corrida (P-103). `sha256_regla` (§6) añade la pieza que
   faltaba para que la firma del anillo 8 cubra algo más que bytes arbitrarios:
   ata cada tramo a un artefacto declarado fuera del testigo. Sigue sin probar
   que B aplicara esa regla.
2. **No abarata la cadena larga.** Componer es barato; **verificar** un salto es
   O(página). La cadena de `n` nodos no se vuelve O(1) por componerla: el coste
   sigue en los extremos que alguien tenga que rehashear, y quien afirme lo
   contrario está midiendo su caché, no el acto.
3. **No elige entre dos páginas del mismo nodo.** Si B tiene dos páginas
   vigentes —dos escritores—, la frontera puede cerrar con la equivocada. El
   recibo lo delata sólo si el digest final no coincide con el esperado; la
   elección de cuál es la buena no es un problema de álgebra.
4. **No sustituye al sello.** Un recibo compuesto sin sello que lo ancle al
   manifiesto publicado es una afirmación sobre afirmaciones.
5. **No prueba que el emisor dijera la verdad.** La firma (§6) autentica
   **quién emitió estos bytes** y que nadie los cambió después —incluidas las
   llaves que ningún verificador conoce—; no autentica el trabajo que esos
   bytes describen, ni que el nodo intermedio aplicara la regla que declaró. Y
   no resuelve la custodia de la semilla: quien la tenga firma como el emisor,
   y ningún algoritmo arregla eso.
6. **La pregunta de conjunto no tiene variante Merkle.** `raiz_merkle` compromete
   la secuencia, y el testigo de prefijo se responde hoy sobre la **página final**
   del recibo, no contra una raíz y `n` hojas. Es construible —la
   consecutividad de dos índices ya codifica la adyacencia— y no está hecho: se
   publica como techo medido, no como cero. El bloque `alcance` (§6) traslada la
   pregunta **dentro** de la carga firmada, de modo que ya no se puede olvidar;
   no la abarata: sigue costando O(página) y sigue sin ser una prueba Merkle.
7. **El alcance declarado no se rellena solo.** El bloque cubre lo que el emisor
   declaró excluido; no prueba que esas sean **todas** las exclusiones del
   trabajo, ni que la lista la acordara el cliente. Una exclusión que nadie
   declara no viaja firmada, y omitirla no rompe nada. El auditor contesta lo
   declarado y publica cuántas preguntas declaró el recibo: leer ese número como
   el universo es el falso verde que queda. El motivo (§6) hereda la misma
   frontera y añade la suya: se autentica **quién** lo escribió, no que sea
   cierto, suficiente ni aceptado por el cliente.
8. **La convergencia no prueba independencia.** `componer_dag` mide que las `k`
   ramas y la salida hablen de la misma página en el nodo; no reconstruye quién
   copió a quién. Dos ramas que compartan un tramo siguen siendo dos recibos y
   el DAG no las descarta: rechaza la **misma** rama repetida, no dos caminos
   que se solapan. Tampoco elige qué proveedor tiene razón cuando dos dejan
   páginas distintas: publica las dos y el veredicto, y la elección queda fuera
   del álgebra —igual que en la lista lineal (§7.3).
9. **La red no prueba independencia entre etapas.** `componer_red_dag` cierra
   la clausura de fuentes y mide el borde entre etapas, pero dos etapas que
   comparten una raíz pueden haber leído el mismo objeto por caminos que se
   copian entre sí. La red cuenta una fuente una vez; no reconstruye quién copió
   a quién ni decide si dos caminos que comparten raíz son evidencia
   independiente. Publica `masa`, `masa_ingenua` y `doble_conteo` para que esa
   decisión no se confunda con una medición.
10. **El caudal no prueba que la cantidad sea la correcta.** El anillo 6 suma
   lo que el borde final **declara** y **entrega**, y lo hace con enteros
   exactos; no pesa el lote, no comprueba que todos los bordes usen la misma
   unidad y no audita el inventario interno de cada etapa. Una partición que
   cierra puede ser una mentira coherente. La red publica el delta por borde
   para que el tercero vea de dónde sale el cero, no para convertirlo en una
   medición física.
11. **La fibra no inventa la tasa de conversión ni autentica la procedencia.** El
   anillo 7 separa la cantidad por `(sku, unidad)` y rechaza dos unidades del
   mismo SKU; el anillo 8 solo convierte cuando el recibo declara la regla, y no
   comprueba que la unidad declarada sea la que se pesó. `actor_declarante` y
   `actor_receptor` son texto dentro del digest, no identidades firmadas: un
   tercero puede releer que el documento dice «bodega», no que bodega midiera.
   La incidencia publica `grados_libertad_no_medidos`, y ese número es exacto,
   pero cuenta las sustituciones que el auditor **no puede descartar**; no
   reconstruye los valores de los bordes que nadie midió. Una red tipada puede
   ser internamente coherente y falsa.
12. **La conservación nodal solo ve los bordes que se midieron, y la conversión
   solo obedece la regla que se declaró.** Un vértice con una arista sin pesar
   no se acusa: se publica como grado de libertad. Una tasa
   `1 caja = 12 pieza` es exacta dentro del recibo, pero el anillo no comprueba
   que el factor sea el del contrato físico ni que la caja pesada haya sido la
   misma; convierte lo declarado, no lo medido. `pivotes_para_cerrar` nombra
   los bordes que cerrarían la nulidad, no sus valores.
13. **La sección canónica no devuelve el interior.** La reducción de Kron
   conserva la respuesta del borde y olvida los vértices interiores: la sección
   del anillo 45 elige una gráfica sobre las terminales con las mismas
   conductancias, y esa elección no es única. Y–Δ y el camino oculto lo
   demuestran con el mismo `L_red` y distinto interior. El jacobiano mide la
   dimensión **infinitesimal** de la fibra en un punto, no sus valores: `dof =
   m − rango(J)` cuenta las direcciones que el borde no distingue, no los pesos
   que nadie midió. Una sección que cierra puede describir una red que nunca
   existió; el recibo publica la ambigüedad para que no se lea como
   reconstrucción.
14. **La energía, la curvatura y el balance no reconstruyen los pesos del
   interior.** El anillo 46 extiende el potencial del borde, mide la segunda
   derivada mixta de `L_red` y reparte `m` entre rango y grados de libertad;
   ninguna de las tres lecturas devuelve los pesos que la sección canónica
   olvidó. La brecha `dᵀ L_II d` acota la energía del interior, no sus
   conductancias; el Hessiano `∂²(L_red)_01` mide una sola entrada del borde;
   y `dof = m − rango(J)` cuenta direcciones, no valores. Un interior
   indistinguible del borde —`Δ` frente a la estrella— sigue siendo
   indistinguible después del 46: el recibo publica la energía y la curvatura
   que el borde conserva, no los pesos que nadie midió.
15. **La partición, la monotonía y el espectro no reconstruyen el grafo.**
   El anillo 47 clasifica cada arista como identificable o acoplada solo
   **infinitesimalmente** y en los pesos declarados: una arista identificable
   se lee en `L_red` cerca de ese punto, no en todo el dominio. Que una arista
   esté acoplada no la vuelve invisible; `mezcla_b` lo demuestra con dos
   aristas acopladas que aun así bajan `K_f`. La monotonía se mide duplicando
   un peso cada vez, no en cualquier trayectoria, y el sándwich de Rayleigh
   acota `λ₂(L_red)`, no el espectro entero ni los pesos interiores. El
   polinomio característico es exacto, pero sus raíces no se publican como
   racionales: el recibo certifica el polinomio y una cota inferior por signo,
   no una diagonalización. Una red con el mismo `L_red`, el mismo `K_f` y el
   mismo `P` puede tener interiores distintos; el 47 mide lo que el borde
   distingue, no lo que el grafo era.
16. **El certificado de Sturm, el matroide y los pesos primos no devuelven el
   espectro ni el grafo.** El 48a certifica que **ninguna** raíz de `q_sf` cae
   bajo `t0 = |T|/K_f` y aísla `λ₂` en un intervalo de ancho `≤ 1/64`, pero no
   publica las demás raíces ni las convierte en racionales: un intervalo que
   contiene una sola raíz no es una diagonalización. La multiplicidad se lee en
   `q`, no en `L_red` con sus vectores propios. El 48b clasifica columnas del
   jacobiano en un punto: un coloop es identificable **infinitesimalmente** en
   los pesos declarados, y la partición en clases acopladas depende de la base
   de pivotes elegida, no de una descomposición canónica del matroide. El 48c
   sólo afirma invariancia de rango y coloops bajo pesos primos; la partición
   de clases cambia en 27 de 1.513 componentes del barrido, y el recibo lo
   publica en `clases_divergen` en vez de esconderlo. Ninguna de las tres
   lecturas reconstruye los pesos interiores ni el grafo que los produjo.
17. **La anatomía intrínseca, la ley Y–Δ y Cheeger–Steklov siguen sin devolver
   el grafo ni el espectro.** El 49a enumera todos los circuitos, pero sigue
   siendo el matroide del jacobiano **en un punto** y con pesos declarados: la
   partición intrínseca coincide con la fundamental porque ambas leen el mismo
   rango, no porque el grafo sea único. Que los pesos unitarios refinen la
   partición en 27 componentes se publica como degeneración, no como error ni
   como reconstrucción. El 49b es una igualdad **en la frontera**: estrella y
   Delta comparten `L_red`, `P` y `K_f`, y sólo el hessiano hiperdual las
   separa; la ley no recupera los pesos interiores que la sección olvidó. El
   49c acota `λ₂` por arriba y por abajo con cortes, pero `U` puede tocar
   `λ₂` y la cota no se convierte en el resto del espectro; `h_T` y `d_max`
   dependen de la sección canónica elegida. Ninguna de las tres lecturas
   convierte la ambigüedad del interior en una medición del grafo.
18. **El rango de Veronese, la base y el punto no reconstruyen el interior.**
   El 53a mide la dimensión del span de `χ_e ⊗ χ_e`, y esa dimensión no ve los
   pesos: un árbol y una red cíclica con el mismo interior y la misma frontera
   pueden compartir rango. El 53c cuenta bosques con raíz en `T`, que es
   `det L_II`, no los pesos del interior que la sección olvidó. El 53b y el
   53d describen el Hessiano **en el punto `w`**: `k` vale `0`, `1`, `2` o `3`
   en componentes distintas —`1` aparece en 9 de 236 del ensayo—, de modo que
   publicarlo como invariante sería el falso verde que la nota del hessiano ya
   había señalado. Los presupuestos `24/4096/12` dejan lecturas sin cubrir, y
   el recibo las publica como no medidas en vez de completarlas por analogía.
   Que el corredor total contenga todo soporte vivo no dice qué pesos lo
   produjeron: dice dónde puede estar, no qué es.

## 8. Falsadores

| regla | falsador |
|---|---|
| el orden es el de `UBICACION.md` §4 | P-79a |
| `FRONTERA_ROTA` ordena por encima de `DIVERGENTE` | P-79b |
| un tramo opaco no produce `intacta` | P-79c |
| el peor tramo manda y se nombra | P-79d, P-79e |
| páginas ausentes ⇒ `no_medida`, no `intacta` | P-79f |
| identidad absorbida a ambos lados | P-80a |
| identidad sobre otra página no es neutra | P-80b |
| identidad enferma no se absorbe | P-80c |
| asociatividad de veredicto y cadena | P-81 |
| vigente / histórica | P-82a, P-82b |
| testigo de página ajena y digest mentido | P-82c, P-82d |
| ida y vuelta por JSON | P-82e |
| cadena rota ⇒ cero vigentes con el mismo digest | P-82f |
| el verificador externo cierra y detecta manipulación | P-84a…P-84d |
| el verificador no importa el generador | P-84e |
| verificador y generador degradan igual | P-84f |
| la forja sin regla cierra, y cae cuando se le exige | P-84g |
| la regla declarada se coteja contra el artefacto aportado | P-84h |
| un `/1` no se reconstruye como `/2` | P-84i |
| `sha256_regla` sobrevive la ida y vuelta por JSON | P-84j |
| las dos implementaciones de Ed25519 cotejan los vectores RFC 8032 §7.1 | P-110a |
| dominio y canon del emisor y del auditor son el mismo | P-110b |
| un recibo firmado cierra bajo `env -i` fuera del árbol | P-110c |
| el canon firmado cubre la llave que ningún chequeo de campo mira | P-110d |
| un byte en la firma o en la regla aportada no cierra | P-110d |
| un `/1` no se firma ni se coteja como firmado | P-110e |
| el emisor pliega y el tercero cierra bajo `env -i`, sin árbol | P-112a |
| una frontera que no cierra se emite, se declara y no pasa | P-112b |
| un byte en la regla aportada rompe el atajo | P-112c |
| un nibble en la firma refuta | P-112d |
| sin regla el recibo es `/1` y el firmador lo rechaza | P-112e |
| el emisor firma en un solo acto y el tercero cierra con dos comandos | P-113a |
| el emisor firma el archivo que escribe, no un objeto en memoria | P-113b |
| una salida de firma pedida sin semilla no se emite | P-113c |
| el emisor no firma un `/1` ni teniendo semilla | P-113d |
| el sucesor de la cota decide el conjunto, y su intervalo lo publica | P-114a |
| la barra final del prefijo no es cosmética | P-114b |
| `presente` nombra la fila que cuelga | P-114c |
| una página con huecos no mide un conjunto | P-114d |
| el testigo que declara lo contrario se refuta | P-114e |
| una ruta presente no cierra el acto | P-114f |
| el prefijo que cuelga no cierra y el que no, sí | P-114g |
| el acto y el núcleo contestan lo mismo sobre seis prefijos | P-114h |
| no se pudo medir es `3`, y no `1` ni `0` | P-114i |
| el alcance declarado se firma y el tercero lo contesta entero | P-115a |
| una exclusión que no se sostiene no sale en cero | P-115b |
| el alcance es un conjunto: mismos bytes y misma firma | P-115c |
| un byte en el alcance rompe la firma | P-115d |
| el pasado sin bloque de alcance sigue cerrando | P-115e |
| una página con huecos declara `no_medida`, no verde | P-115f |
| una llave de alcance que nadie mide se acusa | P-115g |
| el motivo se firma y el tercero lo atribuye | P-116a |
| un byte en el motivo rompe la firma | P-116b |
| el motivo no salva la exclusión que se desmiente | P-116c |
| un motivo huérfano se acusa (RC 2) | P-116d |
| una exclusión anónima se acusa (RC 2) | P-116e |
| el motivo es un mapa: mismos bytes, misma firma | P-116f |
| el pasado sin motivos cierra y lo declara | P-116g |
| un motivo suelto, vacío o repetido no se escribe | P-116h |
| un tramo intacto conserva su etiqueta | P-117a |
| un digest de destino alterado no deja el veredicto en `intacta` | P-117b |
| un digest de origen alterado degrada igual que un destino | P-117c |
| el agregado se toma sobre los veredictos efectivos, no los declarados | P-117d |
| dos entregas que comparten nodo cierran bajo `env -i` en un comando | P-118a |
| dos eslabones coherentes que no enlazan no cierran (`ROTA`) | P-118b |
| una entrega omitida no enlaza (`NO ENLAZA`) | P-118c |
| un enlace sin página se declara `sin medir` y gasta RC 3 | P-118d |
| una cadena exige dos eslabones y una regla por salto (RC 2) | P-118e |
| la cadena pliega lo concluido y no lo declarado | P-118f |
| renombrar un eslabón no lava el salto que cambió bytes (`ROTA`) | P-119a |
| el punto ciego es página y nombre a la vez: lo demás se refuta | P-119b |
| la cadena cuenta las claves que la firman, no los eslabones | P-125l |
| la clave que se va declara su relevo, y el tercero lo lee | P-126a |
| una clave no se corona a sí misma | P-126b |
| un carácter de la firma del relevo no coteja | P-126c |
| el relevo no se muda a otra frontera | P-126d |
| sin certificado el informe es el de antes | P-126e |
| un certificado por enlace y bien formado, o RC 2 | P-126f |
| dos rojos a la vez: el agregado imprime el peor del orden | P-126g |
| tres ramas que cierran convergen en `intacta` y conservan | P-130a |
| la rama sin página es `no_medida` y no conserva | P-130b |
| la rama que dejó otra página rompe su frontera y se nombra | P-130c |
| la misma rama dos veces no suma confianza | P-130d |
| el digest del DAG no depende del orden de las ramas | P-130e |
| el JSON ida y vuelta conserva el DAG, o levanta | P-130f |
| la salida que lee otra página rompe su frontera | P-130g |
| una rama degradada se nombra sin romper la frontera | P-130h |
| el JSON publicado del caso B2B nombra la rama y verifica en RC 0 | P-130i |
| un campo o una fila movida en el JSON publicado refutan | P-130j |
| el caso sano converge en `intacta` y el paquete verifica en RC 0 | P-131a |
| un recibo con críticos rompe la frontera y se nombra | P-131b |
| un recibo sin página se publica `sin_medir` y no conserva | P-131c |
| un digesto externo manipulado levanta antes de componer | P-131d |
| el orden de las ramas no cambia el dictamen ni la procedencia | P-131e |
| el verificador emitido no importa `protocol` y distingue RC 0/1/2 | P-131f |
| el diamante cuenta cada fuente una vez y publica el doble conteo | P-132a |
| la cadena propaga el linaje y no dobla la raíz | P-132b |
| un ciclo o una red mal formada levantan | P-132c |
| el digest no depende del orden de etapas ni de ramas | P-132d |
| un linaje publicado a mano no se vuelve red válida | P-132e |
| una fuente con dos páginas se publica como contradicción | P-132f |
| el borde roto se publica y lo mal formado levanta | P-132g |
| el JSON ida y vuelta conserva la red o levanta | P-132h |
| el diamante reparte 60+40 y el caudal global cierra en cero | P-133a |
| una entrega corta publica la merma exacta y rompe la frontera | P-133b |
| una entrega larga publica la inflación exacta y rompe la frontera | P-133c |
| `float`, `bool`, negativo o no entero en el caudal levantan | P-133d |
| el orden de las ramas del caudal no cambia el digest | P-133e |
| un caudal manipulado no vuelve a entrar por la puerta de atrás | P-133f |
| un caudal que no cubre los bordes activos levanta | P-133g |
| sustituir el reparto con el mismo total no es conservación | P-133h |
| la sustitución entre SKUs no se compensa: `−5` y `+5` por fibra | P-134a |
| dos unidades del mismo SKU son una obstrucción, no una conversión | P-134b |
| el diamante medido publica `grados_libertad_no_medidos = 0` | P-134c |
| el borde sin medir deja un grado de libertad | P-134d |
| la procedencia manipulada no revalida | P-134e |
| el orden y la canonización no cambian el digest | P-134f |
| el caudal tipado cubre el final y no nombra bordes ajenos | P-134g |
| los anillos 5 y 6 conservan su forma | P-134h |
| la matriz de incidencia es un borde exacto | P-134i |
| el dictamen tipado revalida y nombra la fibra rota | P-134j |
| la fuga interior no se esconde en una frontera cuadrada | P-135a |
| los pivotes son la nulidad sin medir y medirlos la cierra | P-135b |
| `1 caja = 12 pieza` conserva en la unidad terminal | P-135c |
| la merma tras convertir sigue siendo delta negativo | P-135d |
| dos unidades sin regla siguen siendo obstrucción | P-135e |
| factor no entero, no positivo o unidad vacía levantan | P-135f |
| ciclos, orígenes repetidos y dos terminales levantan | P-135g |
| la cadena multiplica entero y no depende del orden | P-135h |
| sin fugas ni conversiones la forma del anillo 7 es la misma | P-135i |
| fuga, pivote o factor manipulados no revalidan | P-135j |
| el corte ciego se contrae y su borde medido delata la fuga | P-136a |
| el residual lleva signo y el cero no se publica | P-136b |
| una rama ciega entrante no puede absorber un delta positivo | P-136c |
| la única rama ciega queda forzada a 30 | P-136d |
| dos ramas ciegas paralelas bajan los grados de libertad a cero | P-136e |
| una deducción no tapa una obstrucción | P-136f |
| el recibo tipado del anillo 8 conserva su digest | P-136g |
| toda fuga, obstrucción o deducción manipulada levanta | P-136h |
| el orden de las etapas no cambia el corte | P-136i |
| sin cortes ciegos las claves del anillo 9 no aparecen | P-136j |
| la arista ciega acotada publica su banda exacta | P-137a |
| dos ramas ciegas paralelas tienen techo infinito | P-137b |
| `2x1 + 2x2 = 5` no tiene entero y rompe la frontera | P-137c |
| `2x1 + 2x2 = 6` no produce falso positivo | P-137d |
| `1 caja = 12 pieza` delata la fuga y el residuo | P-137e |
| los recibos de los anillos 8 y 9 conservan su cuerpo | P-137f |
| toda cota u obstrucción manipulada levanta | P-137g |
| una caja de doce piezas se deduce en piezas | P-137h |
| el orden de las etapas no cambia intervalos ni obstrucciones | P-137i |
| un piso cero no se publica como intervalo | P-137j |
| `12x1 + 10x2 = 14` no está en el semigrupo y rompe la frontera | P-138a |
| `12 + 10 = 22` sí se representa y no produce falso positivo | P-138b |
| un techo por arista publica capacidad, exceso y frontera rota | P-138c |
| el testigo de capacidad cierra por multiplicación entera | P-138d |
| la positividad imposible también trae su testigo entero | P-138e |
| los recibos anteriores conservan cuerpo y digest | P-138f |
| toda obstrucción, testigo o tabla manipulada levanta | P-138g |
| el techo convierte el rayo en banda o delata el corte | P-138h |
| el orden de etapas y empaques no cambia el digest | P-138i |
| el exceso de capacidad es un techo exacto, no un piso | P-138j |
| `12x1 + 10x2 = 24` no cabe en la caja y rompe la frontera | P-139a |
| `12x1 + 10x2 = 32` sí cabe y deduce `(1, 2)` | P-139b |
| `3x1 + 2x2 = 7` fuerza `(1, 2)` y cierra los grados de libertad | P-139c |
| la banda entera contrae la banda racional sin cerrar el corte | P-139d |
| el piso declarado entra en el testigo de Farkas con `alpha` | P-139e |
| el testigo de Gomory cierra por aritmética entera | P-139f |
| los recibos de los anillos 8 y 10 conservan su digest | P-139g |
| un recibo del anillo 11 conserva cuerpo y digest | P-139h |
| toda cota, testigo o piso manipulado levanta | P-139i |
| el verificador autónomo da RC 1, 0 y 2 sin importar `protocol` | P-139j |
| `2x1 + x2 = 2` y `x1 + 2x2 = 2` no tienen entero comun | P-140a |
| `2x1 + 2x2 + 3x3 = 2` baja de dimension 2 a 1 y publica `x1 + x2 = 1` | P-140b |
| `3x1 + 2x2 = 5` con `3x1 + 3x2 <= 5` fuerza `x2 = 0` y rompe | P-140c |
| la LP con la capacidad infactible publica un Farkas con `gamma` | P-140d |
| la capacidad compartida infactible publica combinación y Gomory | P-140e |
| el Farkas extendido se publica sin combinación entera | P-140f |
| el casco entero viaja en el recibo y no rompe la conservación | P-140g |
| toda restricción, combinación, `gamma` o casco manipulado levanta | P-140h |
| los anillos 8, 10 y 11 conservan cuerpo y digest | P-140i |
| el verificador autónomo da RC 1, 1, 0 y 2 sin importar `protocol` | P-140j |
| `2x1 + 2x2 + 3x3 = 2` ocupa 2 de 4 celdas: `rho = 1/2` y caja 4 | P-141a |
| la diagonal `(0,0),(1,1)` no es producto y se publica como acoplamiento | P-141b |
| `min x1+x2+10x3` con `2x1+2x2+x3=3` separa `3/2` de `11`: brecha `19/2` | P-141c |
| `12x1 + 10x2 = 24` sin entero repara `(1, 1)` a distancia L1 `2` | P-141d |
| `3x1+2x2=5` con `3x1+3x2<=9` deja margen entero `4` | P-141e |
| volumen, densidad y acoplamiento viajan en el casco sin romper conservación | P-141f |
| el objetivo viaja y la brecha no rompe la conservación | P-141g |
| reparación y margen viajan en el recibo | P-141h |
| toda densidad, brecha, dual, reparación o margen manipulado levanta | P-141i |
| el verificador autónomo da RC 0, 0, 1 y 0 sin importar `protocol` | P-141j |
| pesos `(3,1)` mueven el testigo de `(0,1)` a `(0,0)` a distancia `2` | P-151a |
| la congruencia módulo `gcd` certifica el mínimo y el barrido su constancia | P-151b |
| la reparación ponderada viaja con su certificado y se recomputa | P-151c |
| `2x1+3x2=6` aguanta `4` pasos y rompe en `t = 5` | P-151d |
| un corte roto en `t = 0` publica radio `0` y su motivo | P-151e |
| el defecto de frontera `−1/2` refuta la superaditividad | P-151f |
| toda ponderación, certificado, perturbación o radio manipulado levanta | P-151g |
| el verificador autónomo rehace el anillo 15 sin importar `protocol` | P-151h |
| sin anillo 15 el cuerpo del anillo 14 conserva su digest | P-151i |
| el dual entero `(-1,-1)` certifica la distancia sobre el reticulado | P-161a |
| el certificado dual publica `(-3,1)` con cota `2` y cede al barrido | P-161b |
| el certificado dual viaja con sus multiplicadores y se recomputa | P-161c |
| dos direcciones `+1/+2` publican radios `4/3/2` e interferencia `+1` | P-161d |
| un corte roto en `t = 0` acoplado publica radios `0` y motivo | P-161e |
| la diagonal que cancela el desplazamiento topa con el límite de radio | P-161f |
| el defecto ternario distingue sinergia `+1`, aditivo `0` y merma `−1` | P-161g |
| toda bandera, certificado, par o interferencia manipulado levanta | P-161h |
| el verificador autónomo rehace el anillo 16 sin importar `protocol` | P-161i |
| sin anillo 16 el cuerpo del anillo 15 conserva su digest | P-161j |
| el semigrupo `(2,3)` omite `1` y `11` y es exacto en la caja | P-171a |
| el semigrupo ve el hueco que el reticulado del 16a declara alcanzable | P-171b |
| el certificado CG viaja con `base_cg`, `rango_cg` y su lista corta | P-171c |
| la factibilidad racional separa `1/2` de cualquier entero | P-171d |
| la malla conjunta separa `11` racionales de `8` enteros | P-171e |
| la malla declara `sin_plan_entero_inicial` y `limite_de_malla` | P-171f |
| la transformada de Möbius es inversible en `k = 3` y `k = 4` | P-171g |
| el árbol no genera triples y el triángulo mide `3` | P-171h |
| la red publica el certificado CG y la caja segura de la malla | P-171i |
| sin anillo 17 el cuerpo del anillo 16 conserva su digest; la malla manipulada levanta | P-171j |
| la pareja fuerte certifica la distancia `3` que ninguna cota escalar ve | P-181a |
| sin pareja que cierre, el 18a cede al barrido sin publicar una cota floja | P-181b |
| la dualidad fuerte viaja, revalida y la bandera no booleana se rechaza | P-181c |
| la malla publica costo racional, entero y brecha exacta por celda | P-181d |
| sin `detalle_celdas` la malla conserva el cuerpo de 9 elementos del 17 | P-181e |
| los costos son monótonos y la brecha nunca es negativa | P-181f |
| el detalle viaja, se recomputa y un costo movido levanta | P-181g |
| la clave de unicidad de la malla distingue el detalle y rechaza `detalle_celdas=1` | P-181h |
| la Möbius del corte distingue el par del triple y la inversa reconstruye | P-181i |
| sin bandera no se publica Möbius; `k ∉ {3,4}` y el dividendo movido se rechazan | P-181j |
| la partición de rango 2 certifica la distancia `3` que la pareja del 18a no cierra | P-191a |
| sin tres residuos activos el rango 2 cede al 18a sin cota floja | P-191b |
| la bandera de rango 2 viaja, revalida y el valor no booleano se rechaza | P-191c |
| la malla publica monotonía, choques superaditivos y frente de Pareto exactos | P-191d |
| sin geometría la malla conserva el cuerpo de 9 elementos y el detalle es obligatorio | P-191e |
| los choques son curvatura positiva y ningún par de la frontera está dominado | P-191f |
| la geometría viaja, se recomputa y un choque movido levanta | P-191g |
| el nervio de un árbol mide `b₁ = 0`, el del ciclo `b₁ = 1`, y las aristas ajenas se rechazan | P-191h |
| un bosque anula los dividendos de clique de orden tres | P-191i |
| el ciclo rompe el bosque y dos módulos no publican Möbius | P-191j |
| la relajación entera certifica rango 0 sin cortes | P-201a |
| la pareja fuerte firma el rango 1 con `divisor_cg = 6` | P-201b |
| la clausura dual firma el rango 1 con `módulo 9` | P-201c |
| solo la partición de rango 2 sube de `3` a `5` y firma | P-201d |
| sin cota hasta rango 2 el certificado cede al barrido | P-201e |
| una cota floja no firma y los malos tipos ceden | P-201f |
| la bandera de rango viaja, se recomputa y la cota movida levanta | P-201g |
| la curvatura `1` telescopa contra el borde y la malla vacía se anula | P-201h |
| la energía exige geometría, viaja y se recomputa | P-201i |
| el bosque y el ciclo fundamental se publican y el ciclo movido rompe | P-201j |
| la brecha CG separa la parte racional `1/2` del salto entero | P-211a |
| la pareja fuerte firma su salto de rango 1 con dos filas activas | P-211b |
| la partición de rango 2 firma su salto sin pareja que cierre | P-211c |
| la clausura dual aporta el salto del rango 1 con tres filas | P-211d |
| la brecha viaja, se revalida y un salto movido rompe el digest | P-211e |
| el régimen clasifica la curvatura como aditiva, super o submodular | P-211f |
| el régimen mixto publica los saltos de frontera de Pareto | P-211g |
| el régimen exige energía, viaja y se recomputa | P-211h |
| el Gram de ciclos mide solapamiento y rango sobre `F₂` | P-211i |
| el Gram viaja, exige Möbius y una matriz movida rompe | P-211j |
| el polinomio característico exacto cierra por Newton y Cayley–Hamilton | P-221a |
| la congruencia da pivotes e inercia definida positiva | P-221b |
| Smith mide la torsión par: K4 tiene déficit `F₂` dos | P-221c |
| cada bandera del anillo 22 publica solo su lectura | P-221d |
| el espectro refuta un Gram no simétrico, nulo o sin rango | P-221e |
| el espectro viaja en la red y revalida su digest | P-221f |
| las banderas exigen Gram y un booleano | P-221g |
| cada campo del espectro refuta su mutación | P-221h |
| el verificador autónomo recomputa el espectro | P-221i |
| sin banderas el anillo 21 no cambia | P-221j |
| el Gram orientado cuenta `16` bosques en K4, no `20` | P-231a |
| Kirchhoff contrasta el determinante sin pasar por los ciclos | P-231b |
| Smith orientado mide la torsión par: `(1,4,4)` frente a `(1,2,10)` | P-231c |
| las banderas del anillo 23 publican solo su lectura en cascada | P-231d |
| el Gram orientado refuta ciclos, matrices y adjuntas inválidas | P-231e |
| el flujo de Hodge de K4 tiene energía `1` y viaja en la red | P-231f |
| las banderas exigen su lectura previa y un booleano | P-231g |
| cada campo del anillo 23 refuta su mutación | P-231h |
| el verificador autónomo recomputa orientación, Hodge y cotas | P-231i |
| sin banderas el anillo 22 no cambia | P-231j |
| la incidencia nodal anula los ciclos: `D B̃_C^T = 0` | P-241a |
| K4 parte `f` en ciclo y gradiente: `6 = 5 + 1`, razón `1/6` | P-241b |
| el proyector cumple `Π_C² = τΠ_C` y la ley de Foster | P-241c |
| las banderas del anillo 24 publican solo su lectura en cascada | P-241d |
| las ayudas del anillo 24 refutan entradas inválidas | P-241e |
| gauge y cotas cuadráticas viajan en la red: `16/17 ≤ λ ≤ 6` | P-241f |
| las banderas del anillo 24 exigen su lectura previa | P-241g |
| cada campo del anillo 24 refuta su mutación | P-241h |
| el verificador autónomo recomputa Helmholtz, Foster y gauge | P-241i |
| sin banderas el anillo 23 no cambia | P-241j |
| la pseudoinversa de K4 vale `3/16` y `−1/16` y cumple Penrose | P-251a |
| el potencial armónico reconstruye el gradiente del anillo 24 | P-251b |
| la resistencia nodal coincide con `R_eff` y `Kf = 3` | P-251c |
| la cirugía cierra `16 = 8 + 8`, `3 = 1 + 2` y `1 = 0 + 1` | P-251d |
| todo cofactor nodal es uniforme e igual a `det(G̃)` | P-251e |
| las banderas del anillo 25 publican solo su lectura en cascada | P-251f |
| las banderas del anillo 25 exigen su lectura previa | P-251g |
| cada campo del anillo 25 refuta su mutación | P-251h |
| el verificador autónomo recomputa laplaciano, cirugía y dualidad | P-251i |
| sin banderas el anillo 24 no cambia | P-251j |
| la zeta espectral de K4 vale `12, 48, 192`, `3/4` y `64` | P-261a |
| la zeta del camino `P₃` y del enlace vale `3` y `2` | P-261b |
| Ihara–Bass de K4 anula con orden `3` y coeficiente `256` | P-261c |
| Ihara–Bass de K3, C4 y árbol da `9`, `16` y `1` | P-261d |
| Ricci–Forman de K4, K3 y enlace suma `24`, `9` y `2` | P-261e |
| las banderas del anillo 26 publican solo su lectura en cascada | P-261f |
| las banderas del anillo 26 exigen su lectura previa | P-261g |
| cada campo del anillo 26 refuta su mutación | P-261h |
| el verificador autónomo recomputa zeta espectral, Ihara–Bass y Ricci–Forman | P-261i |
| sin banderas el anillo 25 no cambia | P-261j |
| el operador de Hashimoto de K4 tiene `12` arcos y `24` unos | P-271a |
| Hashimoto de K3, C4 y árbol cierra con `6`, `8` y `0` ciclos | P-271b |
| la fórmula explícita de K4 da `0, 0, 24, 24, 0, 96` | P-271c |
| la fórmula explícita de K3, C4 y árbol cierra con `6`, `8` y `0` | P-271d |
| Gauss–Bonnet de K4 da `12 = 12 + 0` y superficie cerrada | P-271e |
| Gauss–Bonnet de K3, C4 y enlace da `9`, `8` y `8` con `Δ₂ ≠ 0` | P-271f |
| las banderas del anillo 27 exigen su lectura previa | P-271g |
| cada campo del anillo 27 refuta su mutación | P-271h |
| el verificador autónomo recomputa Hashimoto, fórmula explícita y Gauss–Bonnet | P-271i |
| sin banderas el anillo 26 no cambia | P-271j |
| las geodésicas primas de K4 valen `0, 0, 8, 6, 0, 12` | P-281a |
| las primas de K3, C4 y árbol cierran con `2`, `2` y `0` | P-281b |
| la ecuación funcional de K4 es palíndroma con `q = 3` | P-281c |
| la ecuación funcional de K3, C4 y P3 cierra con exponentes `0`, `0` y `−1` | P-281d |
| el Hodge simplicial de K4 da `6 = 5 + 1 + 0` | P-281e |
| el Hodge de C4 y P3 da `4 = 3 + 1` y `2 = 2` | P-281f |
| las banderas del anillo 28 exigen su lectura previa | P-281g |
| cada campo del anillo 28 refuta su mutación | P-281h |
| el verificador autónomo recomputa primas, ecuación funcional y Hodge | P-281i |
| sin banderas el anillo 27 no cambia | P-281j |
| la energía de Tellegen de K4, K3, C4 y P4 da `6 = 5 + 1 + 0`, `3 = 8/3 + 1/3`, `4 = 3 + 0 + 1` y `3 = 3` | P-291a |
| el grafo vacío no emite energía y la divergencia de K4 vale `(-3, -1, 1, 3)` | P-291b |
| el flujo máximo de K4, K3, C4, P4 y la estrella vale `3`, `2`, `2`, `1` y `1` | P-291c |
| el flujo en dos aristas, vacío y aislado vale `1`, `0` y `1` | P-291d |
| Cheeger de K4, C4, P4 y la estrella da `h = 2/3`, `1/2`, `1/3` y `1` | P-291e |
| Cheeger de un grafo partido y vacío da `h = 0` con autonomía `1` | P-291f |
| las banderas del anillo 29 exigen su lectura previa | P-291g |
| cada campo del anillo 29 refuta su mutación | P-291h |
| el verificador autónomo recomputa energía, flujo máximo y Cheeger | P-291i |
| sin banderas el anillo 28 no cambia | P-291j |
| la sensibilidad Rayleigh N-1 de K4 y K3 cuesta `9/2` y `16/3` | P-301a |
| en árboles y en el vacío la sensibilidad vale `0` | P-301b |
| la centralidad de información de K4, K3, C4 y P4 da `8/3`, `9/4`, `8/5` y `1` | P-301c |
| en grafos partidos los pares publican `2` y los aislados `0` | P-301d |
| el flujo de Gauss y la partición dual de K4 dan `−4` y `1/3` | P-301e |
| en grafos partidos y vacíos la partición cierra sin corte | P-301f |
| las banderas del anillo 30 exigen su lectura previa | P-301g |
| cada campo del anillo 30 refuta su mutación | P-301h |
| el verificador autónomo recomputa sensibilidad, centralidad y partición | P-301i |
| sin banderas el anillo 29 no cambia | P-301j |
| la matriz `X = D L⁺ Dᵀ` de K4 es simétrica, idempotente y con LODF `±1/2` | P-311a |
| la conservación nodal con signo de salida da `1`, `−1` y `0` | P-311b |
| la contingencia reproduce el flujo reducido en K4, K3 y C4 | P-311c |
| la métrica biarmónica de K4, K3, C4 y P4 suma `3/4`, `2/3`, `9/4` y `13` | P-311d |
| en K2, grafos partidos y vacío la métrica suma `1/2`, `1` y `0` | P-311e |
| el amortiguamiento de K4, K3, C4, P4 y K2 vale `4`, `3`, `20/9`, `10/13` y `2` | P-311f |
| las banderas del anillo 31 exigen su lectura previa | P-311g |
| cada campo del anillo 31 refuta su mutación | P-311h |
| el verificador autónomo recomputa LODF, métrica y amortiguamiento | P-311i |
| sin banderas el anillo 30 no cambia | P-311j |
| `X = D L⁺ Dᵀ` de K4 es proyección ortogonal y `Δ₂` vale `3/16` y `1/4` | P-321a |
| `Δ₂ = 0` si y solo si el par desconecta su componente | P-321b |
| el sobrecosto de Woodbury coincide con la resolución directa | P-321c |
| la curvatura de Devriendt de K4, K3, C4 y K2 vale `(2/3)1`, `(3/4)1`, `(2/5)1` y `(1)1` | P-321d |
| los nodos expuestos de P4 son `(0, 3)` y los planos `(1, 2)` | P-321e |
| los momentos de K4, K3, C4, P4 y K2 dan `T₃ = 3/64`, `2/27`, `17/64`, `41/8` y `1/8` | P-321f |
| `T₂² ≤ T₁ T₃` con `ρ = 1` solo si el espectro es uniforme | P-321g |
| las banderas del anillo 32 exigen su lectura previa | P-321h |
| cada campo del anillo 32 refuta su mutación | P-321i |
| sin banderas el anillo 31 no cambia | P-321j |
| `Tr(X) = Σ R_e = n − c` por componente con `K4=3`, `K3=2` y `C4=3` | P-331a |
| `δ_R = 0` si y solo si `v` separa `u` de `w` | P-331b |
| la recurrencia `(P H)_{uv} = H_{uv} − 1` cierra en K4 y K3 | P-331c |
| `H_{uv} + H_{vu} = 2W R_eff` y `K` no depende del origen | P-331d |
| la constante de Kemeny exacta: `9/4`, `4/3`, `5/2`, `19/6`, `5/2`, `61/24` | P-331e |
| `K_f = n T₁`: `3`, `2`, `5`, `10`, `9`, `19/3` | P-331f |
| `ΔK_f(−e) = m d_biharm²/(1 − R_e)` da `1`, `2`, `5` | P-331g |
| `ΔK_f(+f) = −m d_biharm²/(1 + R)` da `−1`, `−11/3`, `−5`, `−11/3` | P-331h |
| Braess en `K_{1,3} + (0,1)`: `K_f −8/3`, Kemeny `+1/24` | P-331i |
| las banderas del anillo 33 y la no regresión 5–32 se conservan | P-331j |
| `Σ_{s<t} (i_e^{s,t})² = n_C d_biharm²(e)`: K4 `1/2`, C4 `5/4`, P4 `(3,4,3)` | P-341a |
| `Σ_e η_e = 1` y `Σ_e E_e = K_f = n_C T₁` con K4 `1/6` y pata `(8/57,11/57,11/57,9/19)` | P-341b |
| `R_eff({u},{v}) = R_uv` para singletons | P-341c |
| el KKT multiterminal da K4 `1/2 ≥ 1/4` y C4 `1 ≥ 1/2` | P-341d |
| la monotonía de Rayleigh y `C_eff = 1/R_eff` cierran | P-341e |
| la constante de Cheeger es `2`, `2`, `1`, `1/2`, `1`, `1`, `1`, `1` | P-341f |
| `1/|∂S| ≤ R_eff(S,S̄) ≤ promedio` con igualdad equipotencial | P-341g |
| las banderas del anillo 34 exigen su lectura previa y serializan sus campos | P-341h |
| cada campo del anillo 34 refuta su mutación, incluso rehasheada | P-341i |
| sin banderas los anillos 5–33 no cambian byte a byte | P-341j |
| `η_e = d_biharm²(e)/T₁` reordena la atribución 34a y `Σ η_e = 1` | P-351a |
| `Σ_e R_eff(e) = n_C − 1` y `φ_e = R_eff(e)/(n_C − 1)` por componente | P-351b |
| la isotropía es `φ_e = 1/m` ⟺ `TV(φ) = χ²(φ) = 0`; pata `1/12` y `1/27` | P-351c |
| la dualidad planar intercambia icosaedro ↔ dodecaedro y deja autodual al tetraedro | P-351d |
| la constante de Cheeger por fuerza bruta: `5/3` en el icosaedro y `3/5` en el dodecaedro | P-351e |
| `P̃` factoriza `t²−10t+20` y `t²−6t+4`: `λ₂ = 5−√5` y `3−√5` sin aproximar | P-351f |
| las banderas del anillo 35 exigen su lectura previa y serializan sus campos | P-351g |
| cada campo del anillo 35 refuta su mutación, incluso rehasheada | P-351h |
| sin banderas los anillos 5–34 no cambian byte a byte | P-351i |
| el verificador refuta un byte movido y rehasheado con `ContratoViolado` | P-351j |
| Matrix-Tree exacto `τ ∈ {1,3,4,16,384,5184000}` y puentes por `τ(C∖e) = 0` | P-361a |
| `τ_e = τ·R_eff(e)` entero y `Σ_e τ_e = (n_C−1)τ` por componente | P-361b |
| `τ` de las platónicas: `16, 384, 384, 5184000, 5184000` | P-361c |
| `|P̃_L(0)| = n·τ` y `red` de longitud `n` con `red[-1] = 1` | P-361d |
| `T₁ = −red[1]/red[0]` y `K_f = n·T₁` coinciden con la pseudoinversa | P-361e |
| `T₂ = (red[1]² − 2·red[0]·red[2])/red[0]²` coincide con `Σ L⁺_{uv}L⁺_{vu}` | P-361f |
| dualidad resistiva: `τ = τ*`, `R_e + R_{e*} = 1`, `τ_e + τ_{e*} = τ` | P-361g |
| `R_eff` uniforme por sólido: `1/2, 7/12, 5/12, 11/30, 19/30` | P-361h |
| sin banderas los anillos 5–35 no cambian byte a byte | P-361i |
| el verificador refuta un byte movido y rehasheado con `ContratoViolado` | P-361j |
| `L_red = L_TT − L_TI L_II⁻¹ L_IT` y la sección canónica lo reproduce en 11 grafos | P-451a |
| la gráfica de terminales no tiene interiores y reproduce `L_red` y `R_eff` | P-451b |
| `n > \|T\|` si y solo si la sección olvida vértices | P-451c |
| `Y(1,2,3)` y `Δ(1/3,1/2,1)` dan el mismo `L_red` | P-451d |
| `(1,2)` y `(3/4,6)` comparten `R = 3/2` | P-451e |
| `dof = m − rango(J)` en 11 grafos | P-451f |
| la rueda de 5 vértices y 4 terminales pierde `8 − 6 = 2` | P-451g |
| el jacobiano de la estrella es `(2/9, 2/9, −1/9)` y el del camino `(1/4, 1/4)` | P-451h |
| el jacobiano es de `P × m` y las terminales son las primeras | P-451i |
| la cascada 45a → 45b → 45c y las mutaciones rehasheadas refutan | P-451j |
| `(L u*)_I = 0` y `u*ᵀ L u* = u_Tᵀ L_red u_T` en 5 grafos | P-461a |
| `E(u* + d) = E(u*) + dᵀ L_II d` con brecha `> 0` solo con interior | P-461b |
| `u*|_T = u_T` y la brecha es `L_II[0][0]` en 5 grafos | P-461c |
| el plano lineal y el interior oculto curvan en `Q[ε1, ε2]/(ε1², ε2²)` | P-461d |
| `H` de la rueda: `48, 126` y `192` sobre `1331`; filas terminal-terminal nulas | P-461e |
| `(ε1 + ε2)² = 2 ε1 ε2` y `a · a⁻¹ = 1` | P-461f |
| `m = rango + dof` y `β₁ = m − n + 1` en 5 grafos | P-461g |
| `Σ w_e R_eff(e) = \|T\| − 1`, y la rueda de 4 terminales da `3` | P-461h |
| testigos `(rango, dof, β₁, Foster)` = `(3,0,0,2)`, `(3,0,1,2)`, `(1,1,0,1)`, `(6,2,4,3)` | P-461i |
| la cascada 46a → 46b → 46c y las mutaciones rehasheadas refutan | P-461j |
| sin fibra interior la estrella y el `Δ` identifican sus tres aristas | P-471a |
| el camino oculto acopla sus dos aristas; `mezcla_b` separa `(0,1),(1,2)` de las interiores | P-471b |
| duplicar una conductancia no aumenta `K_f` ni ninguna `R_eff` | P-471c |
| `ΔK_f < 0` si y solo si la columna del jacobiano no es nula (apéndice: `0`) | P-471d |
| `c₀ = 0`, `c_s = 1`, `c_{s−1} = −tr` y `(−1)^{s−1} c₁ = s τ` en seis testigos | P-471e |
| `K_f = −s c₂ / c₁` y `s/K_f ≤ λ₂ ≤ s(s−1)/K_f` certificado por signo | P-471f |
| la cascada 47a → 47b → 47c y el digest `59cc3c81…` | P-471g |
| sin banderas el anillo 46 conserva su digest byte a byte | P-471h |
| la partición de aristas mutada refuta aun rehasheada | P-471i |
| `K_f` y `P_{Λ_T}` mutados refutan aun rehasheados | P-471j |
| el signo en `t=4` de `rueda_5` pasa y aun así hay una raíz en `(0,4)` | P-471k |
| `q_sf` no tiene raíces distintas en `(0, t0)` en los seis testigos | P-481a |
| cada intervalo racional aísla `λ₂` con ancho `≤ 1/64` | P-481b |
| `K₄` da `λ₂ = 4` exacto, intervalo `[4,4]` y multiplicidad 2 | P-481c |
| coloop = columna que baja el rango = arista identificable de 47a | P-481d |
| estrella `(3,3,3)` y `Δ` `(1,1,1)` comparten `P`, `K_f` y matroide | P-481e |
| rango y coloops no cambian con los diez primos en los seis testigos | P-481f |
| la cruz `n=5` pasa de `(0 1)(2 3)(4 5)` a una sola clase con primos | P-481g |
| la cascada 48a → 48b → 48c es estricta | P-481h |
| sin banderas el anillo 47 conserva su digest byte a byte | P-481i |
| Sturm, matroide y primos mutados refutan aun rehasheados | P-481j |
| todos los circuitos dan la misma partición que los fundamentales | P-491a |
| rango, coloops y clases idénticos para los lotes primos A y B | P-491b |
| la cruz `n=5` pasa de 3 clases unitarias a 1 genérica: sólo refina | P-491c |
| `y=(1,2,3)` y `(1,2,3,5)` vuelven exactas por `Δ` y su inversa | P-491d |
| estrella `(1,2,3)` y `Δ` `(1/3,1/2,1)` dan el mismo `P`, `K_f` y cuenta | P-491e |
| en hiperduales la `Δ` tiene hessiano nulo y la estrella no | P-491f |
| `rueda_5` da `h=3/2`, `L=9/22 ≤ λ₂=3 ≤ U=3` | P-491g |
| la cascada 49a → 49b → 49c es estricta | P-491h |
| sin banderas el anillo 48 conserva su digest byte a byte | P-491i |
| anatomía, Y–Δ y Cheeger mutados refutan aun rehasheados | P-491j |
| en los seis testigos `rango = \|E(G[I])\| + \|I_∂\|` bajo tres lotes de pesos | P-531a |
| `rueda_5` con `T=(0,1,2)`: `rango 3 = 1` arista interior `+ 2` de frontera y alcanza el techo | P-531b |
| `k` vale `3`, `2` y `0` en tres testigos: no es un invariante del grafo | P-531c |
| `Σ_S det(B_S)² = det L_II`; `rueda_5` da `11` bases y `11` bosques | P-531d |
| todo par vivo del soporte cae en el corredor total | P-531e |
| el 53 exige Cheeger–Steklov y éste exige la ley Y–Δ | P-531f |
| sin la bandera el anillo 49 conserva su digest `f5b87ee5…` | P-531g |
| con la bandera el recibo publica rango, soporte, volumen y `k` con sus presupuestos | P-531h |
| rango, base, `k`, volumen, soporte y testigos mutados refutan aun rehasheados | P-531i |
