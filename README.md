# protocol-core

**Protocolo de Custodia Determinista y Reserva de Ranuras — Versión 0.3.2**

Almacenamiento atómico y auditoría determinista: sustitución atómica de archivos, aislamiento de
manifiestos por namespace, reserva determinista de ranuras y auditoría criptográfica **en frío** (sin
red, sin credenciales, sin re-sellar nada).

- **Versión**: `0.3.2` (congelada `2026-11-30T15:40:00Z`)
- **Python**: `>= 3.11` · **dependencias de ejecución**: ninguna
- **Licencia dual**: el **código** bajo **AGPL-3.0** (`LICENSE`); el **SPEC** bajo
  **CC BY 4.0** (`LICENSE_SPEC_CC-BY-4.0.txt`). Resumen y terceros: `NOTICE`, en este repositorio.
  El acta de la declaración dual vive **fuera** del repositorio, en el expediente de la bóveda:
  `<expediente-de-custodia>/DECLARACION_DE_LICENCIA_DUAL_20261009.md`
  (85 líneas · 3 704 B · sha256 `48252c8b92e17d421a13e8a5a06ab2649250a4ad0c417623ad38ab77f9c17594`).

## El escaparate: seis archivos, un comando

`examples/paquete-de-auditoria/` es una cápsula de auditoría completa: un sujeto en tres
versiones, un recibo `/2` firmado con Ed25519 que ata las tres, y dos superficies retiradas cuya
exclusión y **motivo** viajan dentro de la carga firmada. El comprador no instala este repositorio,
ni `pip`, ni ninguna dependencia: se lleva seis archivos —el verificador y las cinco piezas del
paquete— y ejecuta una línea.

```
cp examples/verificar_recibo_externo.py examples/paquete-de-auditoria/recibo.* \
   examples/paquete-de-auditoria/regla-*.txt /tmp/auditor/
cd /tmp/auditor
env -i PATH="$PATH" python3 -B verificar_recibo_externo.py \
    --recibo recibo.json --firma recibo.firma --clave recibo.pub \
    --regla regla-A-B.txt --regla regla-B-C.txt
```

```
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
-> cierra                                                    # RC 0
```

**Un byte de más y no cierra.** Cambiar un carácter del motivo de una exclusión en el `recibo.json`
ya firmado da `firma | REFUTA` y RC 1; cambiar un dígito de un digest de tramo da además
`tramo | divergente` y `veredicto | alterado`. Las dos lecturas son distintas a propósito: **el
veredicto mide continuidad de bytes; la firma mide autoría.** Un motivo editado deja la continuidad
intacta y la autoría rota, así que `veredicto | intacta` no se lee nunca solo.

**La cápsula no envejece.** `python3 -B examples/paquete-de-auditoria/reemitir.py` reconstruye las
cinco piezas derivadas con los mismos bytes —el recibo no lleva reloj, las filas van en orden
canónico y Ed25519 es determinista (RFC 8032 §5.1.6)— y `tests/test_paquete.py` compara byte a byte
contra lo commiteado. Un ejemplo que solo se mira envejece; este se ejecuta.

**Y hay un hallazgo real, no de entrenamiento.** `examples/hallazgo-real/` sella una medición del ODB
de este mismo repositorio en `cd98c92` con `git-complement-audit 1.6.0` y las tres capas leídas:
`594 = 107 + 487 + 0` (cierre exacto, cero blobs sin cubrir), **461 blobs fuera de `HEAD` leídos uno
por uno y cero con forma de secreto**, y **26** objetos que ningún `ref` alcanza, particionados
`24 + 0 + 2`. Es un recibo de **un solo tramo** a propósito: el caso donde el veredicto podía
imprimirse `intacta` junto a `firma | REFUTA`.

## La cadena: dos actos separados que componen

Una auditoría recurrente no es un recibo más largo: son dos actos **separados** que tienen que
encajar. `examples/cadena-asociativa/` trae dos recibos ya emitidos y firmados por separado —`R1`
cubre `A -> B`, `R2` cubre `B -> C`— y un comando que además **mide el nodo donde se tocan**:

```
env -i PATH="$PATH" python3 -B verificar_recibo_externo.py \
    --cadena R1.json,R2.json --clave R1.pub,R2.pub --firma R1.firma,R2.firma \
    --regla regla-A-B.txt --regla regla-B-C.txt
```

```
eslabon | 1 de 2 | A -> B | 1 tramo(s) | cierra
  firma | valida | clave d75a980182b1 | 1205 bytes firmados
  tramo | A->B | intacta | 2 filas | 1cf813700b96
eslabon | 2 de 2 | B -> C | 1 tramo(s) | cierra
  firma | valida | clave d75a980182b1 | 1076 bytes firmados
  tramo | B->C | intacta | 3 filas | 5434c3b13584
frontera de cadena | continua | B | 1cf813700b96
cadena | 2 eslabones | 1 enlace(s) | 0 sin medir | veredicto intacta | sostiene si
```

(salida abreviada: aquí se omiten las líneas `regla` y `limite` de cada eslabón)

**Por qué no es el mismo recibo con un tramo más.** Un eslabón de un tramo declara `frontera: None`
porque no tiene empalmes interiores, así que el nodo donde dos recibos se tocan **no existe como
campo de ningún recibo**: sólo puede recalcularse juntándolos. Y la asociatividad está medida, no
afirmada: el tramo `A->B` de `R1` es el mismo objeto que el primer tramo del recibo único de al lado
(mismo digest `1cf813700b96`), y `tests/test_cadena_asociativa.py` falla si dejan de coincidir.
Saltarse un acto da `NO ENLAZA | el eslabon 1 acaba en B y el 2 empieza en A` y `veredicto
frontera_rota` con RC 1; un byte en la firma del segundo eslabón da `divergente` y RC 1 **mientras el
primero sigue cerrando**.

Los límites de cada paquete —qué no prueba la firma, qué no sobrevive a un `git clone`, qué caduca
con el tiempo— están escritos al pie de
[`examples/paquete-de-auditoria/LEEME.md`](examples/paquete-de-auditoria/LEEME.md),
[`examples/cadena-asociativa/LEEME.md`](examples/cadena-asociativa/LEEME.md),
[`examples/cadena-real/LEEME.md`](examples/cadena-real/LEEME.md) y
[`examples/hallazgo-real/LEEME.md`](examples/hallazgo-real/LEEME.md).

## La cadena real: la misma forma, sobre un sujeto ajeno

La cadena de arriba se compone sobre nodos que fabricamos nosotros. `examples/cadena-real/` hace lo
mismo sobre **tres etiquetas consecutivas de `psf/requests`** —`v2.32.0 -> v2.32.1 -> v2.32.2`—, y el
nodo compartido no se cree de ningún campo: su digest es el `sha256` del archivo `v2.32.1.txt` que
viaja en el paquete, de modo que el empalme se **recalcula**.

```
env -i PATH="$PATH" python3 -B verificar_recibo_externo.py \
    --cadena R1.json,R2.json --clave R1.pub,R2.pub --firma R1.firma,R2.firma \
    --regla regla-v2.32.0-v2.32.1.txt --regla regla-v2.32.1-v2.32.2.txt
```

```
eslabon | 1 de 2 | v2.32.0 -> v2.32.1 | 1 tramo(s) | cierra
  firma | valida | clave d75a980182b1 | 4997 bytes firmados
  regla | v2.32.0->v2.32.1 | ata la transformacion a e27dcc3d9ba9
  tramo | v2.32.0->v2.32.1 | intacta | 18 filas | 73588f1c1f46
  veredicto | intacta | recalculado sobre 1 tramos | sostiene si
  limite | el verificador comprueba que las paginas encadenadas son las mismas; no que B hiciera su trabajo
  limite | la regla ata 1 tramo(s) a un artefacto declarado fuera; no prueba que B aplicara esa regla
  limite | la firma dice quien emitio estos bytes; no que el emisor dijera la verdad ni que la cadena mida lo que afirma medir
eslabon | 2 de 2 | v2.32.1 -> v2.32.2 | 1 tramo(s) | cierra
  firma | valida | clave 3d4017c3e843 | 4997 bytes firmados
  regla | v2.32.1->v2.32.2 | ata la transformacion a b8282445cec3
  tramo | v2.32.1->v2.32.2 | intacta | 18 filas | 372de2cb4608
  veredicto | intacta | recalculado sobre 1 tramos | sostiene si
  limite | el verificador comprueba que las paginas encadenadas son las mismas; no que B hiciera su trabajo
  limite | la regla ata 1 tramo(s) a un artefacto declarado fuera; no prueba que B aplicara esa regla
  limite | la firma dice quien emitio estos bytes; no que el emisor dijera la verdad ni que la cadena mida lo que afirma medir
frontera de cadena | continua | v2.32.1 | 73588f1c1f46
cadena | 2 eslabones | 1 enlace(s) | 0 sin medir | veredicto intacta | sostiene si
limite | la cadena mide el nodo compartido —nombre y bytes—: refuta el salto omitido que cambiara un byte y el que renombrado no encaja; es ciega solo cuando la pagina y el nombre coinciden, y no cuenta los tramos que un eslabon no declara
-> cierra
```

**Dos emisores, no uno.** Aquí los dos eslabones firman con claves públicas distintas
(`d75a980182b1…` / `3d4017c3e843…`): un recibo firmado dos veces por la misma clave prueba
continuidad de bytes, dos claves distintas prueban lo que una auditoría recurrente necesita —que el
segundo acto no lo firmó quien firmó el primero—.

**La página viaja, el árbol no.** Un clon de `psf/requests` no cabe en un paquete que se manda por
correo, así que viajan los digests y `examples/cadena-real/comprobar.py` los ata al árbol que el
comprador se baje —`--arbol` es la ruta de su clon en la etiqueta nombrada—:

```
env -i PATH="$PATH" python3 -B comprobar.py --arbol requests-v2.32.0 --pagina v2.32.0.txt
```

```
pagina | 18 filas | sha256 d9aacc2e47d7482c
arbol | 18 archivos | src/requests/**/*.py
comprobar | coincide | 18/18 digests | 0 faltan | 0 sobran | 0 fuera
-> cierra
```

Es el único archivo del paquete que mira bytes de tercero, y nombra cuatro clases de fallo: `falta`,
`sobra` —la exclusión silenciosa, recortar el denominador sin decirlo—, `fuera` y `diverge`. Los dos
instrumentos son ortogonales a propósito: el verificador contesta «esta página es la que se firmó», el
atador «esta página es la que el árbol tiene».

**Los falsificadores muerden.** Un `R2` emitido sobre `v2.32.0=v2.32.2` —el salto omitido que se
saltó la versión auditada— da `frontera de cadena | NO ENLAZA` y RC 1 **mientras el eslabón 1 sigue
cerrando**; los números del salto («1 de 18 archivos», «2 de 18») se comprueban restando las páginas,
no se creen de la prosa. El punto ciego que la última línea `limite |` declara también tiene prueba:
un falsificador que controla los dos archivos y forja la página compartida igual en las dos puntas
consigue que la frontera imprima `continua` —es ciega, exactamente donde dice— pero no consigue un
veredicto verde: las dos firmas dan `REFUTA` y el agregado `divergente | sostiene no`, RC 1. Y lo que
**no** sella esta cápsula es la estructura: `platino-scan==1.5.8`
sobre el mismo universo devuelve RC 1 con cinco avisos `ACOPLAMIENTO ALTO SIN CICLOS` y 0 ciclos;
eso mide el grafo de imports, no los bytes, y se mide aparte.

## Las 17 piezas

```
SPEC.md                  PREDICADO.md             pyproject.toml
src/protocol/__init__.py src/protocol/atomic.py   src/protocol/audit.py
src/protocol/metrics.py  src/protocol/types.py    src/protocol/predicado.py
src/protocol/ubicacion.py
tests/test_atomic.py     tests/test_audit.py      tests/test_metrics.py
tests/test_predicado.py  tests/test_ubicacion.py
examples/emitir_predicado.py + los dos artefactos que emite
examples/emitir_censo.py + censo-declarado.txt y los dos que emite
examples/contrafirmar_censo.py + ancla-declarada.txt y contrafirma-censo.json
examples/verificar_sello.py + sello-de-muestra/ y los dos que emite
```

`PREDICADO.md` es la especificación del Anillo 0 y existe para que un tercero
reimplemente la verificación **sin leer el código**. `UBICACION.md` hace lo mismo
con los estados y veredictos de ubicación. Si el documento y el módulo discrepan, manda
el documento. `SPEC.md` no se toca: está sellado con fecha cierta y una sección
nueva invalidaría el sello.

## Invariantes (SPEC §3)

`INV_EXCL` (exclusividad en la apertura) · `INV_SPLIT` (partición determinista) · `INV_SELF` (resta
endógena de auto-conteo) · `INV_ISOL` (aislamiento de manifiestos) · `INV_TIME` (validez temporal
acoplada) · y las extensiones declaradas `INV-6` (ficha fuera de banda), `INV-7` (portabilidad de
`T₀`), `INV-8` (lectura no rasgada). El enunciado completo vive en `SPEC.md`.

## Uso

Los comandos se corren **desde la raíz de este repositorio**:

```
python3 -B -m unittest discover -s tests -v                      # 817 pruebas (corrida local: stdlib unittest)
python3 -B examples/emitir_predicado.py                          # emite el recibo del acto: veredicto + página
python3 -B examples/emitir_censo.py                               # el censo: declarado vs observado
python3 -B examples/verificar_sello.py --manifiesto RUTA --raiz DIR --universo disco   # los seis veredictos
python3 -B examples/emitir_predicado.py --check                   # REPRODUCE (RC 0) · REFUTA (RC 1) · RANCIO (RC 2) · NO_MEDIDO (RC 3)
python3 -B examples/emitir_censo.py --check                       # REPRODUCE (RC 0) · REFUTA (RC 1) · RANCIO (RC 2) · NO_MEDIDO (RC 3)
python3 -B examples/verificar_sello.py --check                    # REPRODUCE (RC 0) · REFUTA (RC 1) · RANCIO (RC 2) · NO_MEDIDO (RC 3)
python3 -B examples/contrafirmar_censo.py --check                 # REPRODUCE (RC 0) · REFUTA (RC 1) · RANCIO (RC 2) · NO_MEDIDO (RC 3)
PYTHONPATH=src python3 -B -c "import protocol; print(protocol.__version__)"   # 0.3.2
python3 -B examples/emitir_recibo.py --tramo A=B --paginas A.txt,B.txt --regla REGLA.md --semilla S.hex --salida RUTA --excluir-prefijo node_modules/   # el emisor: pliega, declara el alcance y firma en un acto
python3 -B examples/firmar_recibo.py --recibo RUTA --semilla ARCHIVO          # anillo 8: firma el /2 en RUTA.firma y RUTA.pub
python3 -B examples/verificar_recibo_externo.py RUTA --clave RUTA.pub --firma RUTA.firma   # el auditor coteja firma y alcance declarado
python3 -B examples/verificar_recibo_externo.py --cadena R1.json,R2.json --clave R1.pub,R2.pub --firma R1.firma,R2.firma --regla AB.md --regla BC.md   # la cadena: cada eslabon entero, su autoria y el nodo compartido medido
python3 -B examples/cadena-real/comprobar.py --arbol DIR --pagina v2.32.0.txt   # el atador: una pagina contra el arbol real (0 coincide, 1 diverge, 2 uso)
python3 -B examples/arbitraje-frontera-b2b.py                    # el caso B2B: 3 proveedores convergen y uno deja otro catalogo
python3 -B examples/arbitraje-frontera-b2b.py --check            # REPRODUCE (RC 0) · REFUTA (RC 1)
python3 -B examples/arbitraje-frontera-b2b.py --verificar RUTA.json   # un tercero lo mide sin importar protocol
python3 -B examples/generar_dictamen_b2b.py                      # el paquete B2B: recibo, procedencia, verificador y dictamen
python3 -B examples/generar_dictamen_b2b.py --entrada examples/caso-red-b2b.json --salida-dir examples/dictamen-red-b2b   # la red multi-etapa con caudal exacto
python3 -B examples/generar_dictamen_b2b.py --entrada examples/inventario-b2b.csv --salida-dir /tmp/dictamen-csv       # el mismo paquete desde un inventario CSV
python3 -B examples/generar_dictamen_b2b.py --check              # REPRODUCE (RC 0) · REFUTA (RC 1)
python3 -B examples/generar_dictamen_b2b.py --self-test          # 5 comprobaciones del generador; 41 si la entrada es una red

```

**Motor único: `unittest` de la biblioteca estándar.** Los 20 archivos de `tests/` hacen
`import unittest`; 0 de los 12 `.py` rastreados hacen `import pytest`. Lo que el aparato de CI corre es
esa misma suite con `python -m pytest -q --junitxml=/tmp/junit.xml`, donde `pytest` es el **colector**
y el productor del junitxml, no un segundo motor de aserciones. `pytest` lo instala el runner y este
repositorio lo declara como **extra de desarrollo** (`pip install -e .[dev]`), nunca como dependencia
de ejecución.
El veredicto (`Ran 100 tests` · `OK`) sale por **stderr**; las líneas `MEDICION |` de cada prueba salen
por **stdout**.

**Plataformas certificadas de la suite:** linux (CI) y darwin. Medido el 2026-11-24: `os.mkfifo` no
admite `dir_fd` en darwin —`os.supports_dir_fd` no lo lista—, así que el caso T-10(d) crea el FIFO por
la ruta de la raíz efímera y sigue midiendo la barrera del instrumento (`MEDICION | T-10 barrera fifo |
ELOOP`). Sin esa corrección la corrida en darwin terminaba en `FAILED (errors=1)` por una limitación
del fixture, no del motor. Tercera plataforma: `NO_MEDIDO`.

<!-- HUELLA-PROTOCOL-CORE-PYTEST-DEPENDENCIA-DECLARADA-20261020 -->

## La puerta: componer una cadena desde fuera

`componer` era un álgebra sin puerta: el anillo 4 estaba medido y probado, pero para ejercitarlo
había que escribir Python. El paquete declara un guion (`[project.scripts]`), así que `uvx` instala
el árbol desde un tag y corre el acto contra los recibos que le des — sin clonar, sin `PYTHONPATH` y
sin escribir un import:

```
uvx --from git+https://github.com/alexisromtz-lab/protocol-core@v0.3.2 protocol-componer \
    --recibo R1.json --recibo R2.json
```

Salida real sobre `examples/cadena-asociativa/{R1,R2}.json`, medida en darwin el 2026-11-28 con
`uv 0.11.21`: primero con `uvx --from` la copia local del árbol, y luego contra la etiqueta publicada
desde un directorio limpio — idéntica, y también a `PYTHONPATH=src python3 -B -m protocol.cadena`:

```
alcance | 2 recibo(s) -> 1 | 2 tramo(s)
cadena | A -1cf813700b96-> B -5434c3b13584-> C
tramos | 2 | peor | intacta
atribucion | ausente · sin --firma este compuesto acredita continuidad, no autor
limite | compone continuidad de bytes entre tramos; no que el nodo intermedio hiciera su trabajo
limite | sin --firma y --clave no autentica quien emitio los eslabones; con ellas coteja la firma, no la verdad del emisor
-> intacta
```

El último renglón es el veredicto, y el código de salida lo repite para un CI: **0** compuesto y cada
frontera conservada · **1** recibo inválido, frontera rota, cadena rasgada o atribución que no coteja
· **2** uso (archivo ilegible, que no es JSON, media pareja de firma/clave) · **3** `NO_MEDIDA`,
cuando algún eslabón declara que no midió. El 3 no es el 0: un eslabón que no midió no se lee como
intacto. `--json RUTA` escribe además el compuesto en la forma canónica que un tercero vuelve a leer
con `composicion.desde_dict`.

Las dos líneas `limite` viajan en **cada** corrida, también en la verde: la primera dice que componer
no decide si el nodo intermedio hizo su trabajo; la segunda, que cotejar una firma no la convierte en
verdad —dice **quién** emitió estos bytes, no si dijo la verdad—. Para lo primero,
`examples/verificar_recibo_externo.py`, que a propósito no importa este paquete.

### La convergencia: cuando no hay una cadena

No toda entrega es lineal. En un arbitraje B2B `k` proveedores entregan al mismo
conciliador —y el conciliador entrega al cliente—, de modo que imponer un orden
inventa un camino que no existe. `componer_dag` toma `k >= 2` recibos que
terminan en un nodo, la página que ese nodo declara y, opcionalmente, la salida,
y publica qué rama dejó de hablar del mismo objeto. Una rama sin página es
`sin_medir` y **no** conserva; una que dejó otra página es `rota` y viaja con
los dos digests; la misma rama repetida levanta en vez de sumar confianza. El
JSON es canónico: permutar las ramas no cambia el `digest_dag`.
`examples/arbitraje-frontera-b2b.py` emite el caso de tres proveedores donde uno
entrega el catálogo incompleto y `--verificar` lo mide **sin importar
`protocol`**, nombrando `proveedor-sur->conciliador | frontera:rota`.

### El puente: el auditor del cliente no habla este dialecto

Un recibo externo —el de `custodia-toolkit` o el de un manifiesto de catálogo—
no trae las páginas que el DAG necesita. `componer_desde_externos` lo traduce
sin inventar evidencia: un recibo con críticos se sitúa con una fila cuyo
digesto **es el del recibo** y la frontera se rompe; uno sin página se publica
`sin_medir` y no conserva; la página manda sobre el contador, porque es lo único
que un tercero puede volver a contar. El digesto de cada fuente viaja en
`metadatos` dentro del cuerpo canónico, y un DAG sin fuentes externas no publica
la clave —los recibos anteriores quedan byte a byte iguales—.
`examples/generar_dictamen_b2b.py` emite el paquete completo
(`recibo_dag.json`, `procedencia.json`, `verificar_recibo.py`,
`DICTAMEN_EJECUTIVO.md`); el verificador autónomo no importa `protocol` y
distingue `RC 0` (válido y conserva), `RC 1` (válido y no conserva) y `RC 2`
(digesto o fila que no se sigue de su fuente).

### La red: una convergencia que alimenta a otra

Una convergencia puede no ser el final: el nodo que concilia tres proveedores
alimenta a otro que consolida dos conciliadores. `componer_red_dag` encadena
varios `ReciboDag`, mide cada borde interno contra la página que la etapa de
arriba declaró y propaga el linaje de fuentes raíz. La masa se cuenta por
fuente, no por camino: en un diamante `A1,A2 -> B`, `A1,A2 -> C`, `B,C -> D` la
clausura da dos y la suma ingenua por rama da cuatro; la diferencia se publica
como `doble_conteo`. Una fuente que aparece con dos páginas distintas se
publica como contradicción; un ciclo, una etapa intermedia con `salida` o una
etapa que no alimenta al final levantan `ContratoViolado`. El JSON `recibo-red/1`
se ordena por nodo y digest y `desde_dict_red` recalcula linaje, masa y doble
conteo: un número movido a mano no se vuelve red válida por la puerta de atrás.

### El caudal: la cantidad también se conserva

La red cierra la continuidad de bytes, pero un catálogo puede viajar intacto y
aun así perder unidades. El anillo 6 añade al borde final una partición
`cantidad_declarada` / `cantidad_entregada` por rama activa, en enteros
exactos. La red no normaliza ni redondea: publica `delta_flujo = Σ entregado −
declarado`. Cero es `cierra`; negativo es merma; positivo es inflación de
fantasma. Los dos últimos fuerzan `frontera_rota` y la red **no** conserva.
`float`, `bool`, negativos y etiquetas vacías levantan `ContratoViolado`; el
caudal se ordena por etiqueta y debe cubrir exactamente los bordes activos de
la etapa final. Un recibo sin caudal sigue siendo byte a byte el del anillo 5:
no se inventa una medición que nadie hizo.

`examples/generar_dictamen_b2b.py` acepta ahora un caso de red
(`caso-red-b2b/1`), un `recibo-red/1` ya compuesto —si sus etapas no traen
metadatos, porque entonces la procedencia no se puede reconstruir— y un
inventario CSV (`origen,destino,sku,cantidad[,cantidad_entregada]`, con
`Proveedores -> Bodegas -> Canal`). Emite `recibo.json` con la red, la
procedencia por etapa, el verificador autónomo y el dictamen. El verificador
rehace cada etapa sin importar `protocol`, recalcula fronteras, linaje, masa,
caudal y `digest_red`, y distingue `RC 0` (conserva), `RC 1` (válido y no
conserva) y `RC 2` (un byte no se sigue de sus fuentes). `--self-test` barre
cada byte significativo del recibo y de la procedencia: una sola mutación que
escape es un fallo.

### El tipo: la cantidad no se compensa entre fibras

La red ya pesa el borde final, pero un escalar `100 = 100` puede esconder una
sustitución: cinco piezas de `SKU-A` que salen y cinco de `SKU-B` que entran
suman cero y no son el mismo lote. El anillo 7 cambia la unidad de cuenta: el
caudal se publica por partida `(sku, unidad)` y cada fibra lleva su propio
`delta_flujo`. `FlujoTipado` exige que **cada partida** cierre para declarar
`cierra`; el total agregado se publica, pero no decide. Dos unidades distintas
para el mismo SKU —`caja` y `pieza`— son una obstrucción `ContratoViolado`, no
una conversión implícita; `Caja` y `caja` se canonizan a la misma fibra.

**La incidencia ∂₁ también se publica.** De los bordes de la red se arma la
matriz entera `B ∈ {-1,0,1}^{|V|×|E|}` (`-1` origen, `+1` destino) y su rango
se calcula por eliminación de Bareiss, sin un solo `float`. `nucleo = |E| −
rango` cuenta las circulaciones del grafo; restringida a los bordes sin medir,
su nulidad es `grados_libertad_no_medidos`, el número de sustituciones que el
auditor todavía no puede descartar. Un diamante con todos los bordes medidos
publica `0`; el mismo diamante con las cuatro raíces sin pesar publica `1`.

**La procedencia viaja por borde.** Cada partida puede declarar
`actor_declarante` y `actor_receptor`; no son aritmética, pero entran en el
digest y una mutación de un carácter refuta. El CSV acepta las columnas
opcionales `unidad` y los dos actores: con `unidad` emite `flujo_tipado`; sin
ella conserva byte a byte el `flujo` escalar del anillo 6. El verificador
autónomo rehace la matriz, el rango y la nulidad sin importar `protocol`, y
distingue `RC 0` (conserva), `RC 1` (válido y una fibra no cierra) y `RC 2`
(documento manipulado).

```
python3 -B examples/generar_dictamen_b2b.py --entrada examples/caso-red-tipado-b2b.json --salida-dir examples/dictamen-red-tipado-b2b   # el caudal por (sku, unidad), ∂₁ y procedencia
python3 -B examples/generar_dictamen_b2b.py --entrada examples/caso-red-tipado-b2b.json --self-test   # 41 comprobaciones también sobre el caudal tipado
```

**La conservación también es nodal.** El anillo 8 evalúa `(∂₁f)_v` en cada
vértice interior: suma lo entregado que entra y lo declarado que sale, por
`(sku, unidad)`. Un residual distinto de cero se publica ordenado en
`nodos_con_fuga` y fuerza `conservado = false` y `frontera_rota`, aunque el
borde final sume exactamente lo mismo. Una fibra solo se evalúa cuando todas
sus aristas incidentes la miden: lo que falta es un grado de libertad, no una
fuga.

**Los pivotes son explícitos y las unidades se convierten solo con regla.** Las
columnas no pivote de Bareiss sobre `B_sin_medir` se publican en
`pivotes_para_cerrar`; su cardinalidad es `grados_libertad_no_medidos`, y medir
esos bordes deja el grado en `0`. Una `ConversionUnidad(sku, origen, destino,
factor_entero)` opcional multiplica de forma entera exacta —`1 caja = 12
pieza`— y exige factor positivo, sin `float`, sin ciclos y una sola unidad
terminal por SKU; sin regla declarada, dos unidades siguen siendo
`ContratoViolado`. Los recibos del anillo 5/6/7 sin fugas ni conversiones
conservan sus claves y su digest.

**Un corte ciego no se promedia: se contrae.** El anillo 9 toma los vértices
interiores unidos por aristas que ninguna partida mide y los contrae en un
super-vértice `U`; su borde `δU` es lo que sí se midió. Si ese borde suma
distinto de cero, la masa se perdió dentro del corte: se publica
`cortes_con_fuga` con su residual y la red cae a `frontera_rota`, aunque el nodo
final cuadre.

**Si al corte le quedan ramas ciegas, se resuelve exacto.** Con variables
`x ≥ 0` sobre las aristas no medidas, `M x = b` se resuelve con simplex de
fracciones (`Fraction`, sin un solo `float`). Si no hay solución no negativa es
una `obstruccion_positividad`; si una variable queda con mínimo igual a máximo,
su valor se publica en `flujos_deducidos` y deja de contarse como grado de
libertad. Deducir no conserva: una obstrucción o un corte con fuga sigue
rompiendo la frontera; la deducción solo retira incertidumbre.
`grados_libertad_estructurales` guarda la nulidad original cuando la
no-negatividad ya forzó columnas, y `grados_libertad_no_medidos` publica los
grados efectivos que quedan.

**El corte ciego también tiene rango.** El anillo 10 resuelve el mínimo y el
máximo de cada arista ciega sobre el mismo simplex exacto. Una banda
`[10, 15]` se publica en `intervalos_flujo_ciego`; un techo infinito
—`ker(M) ∩ Q≥0^k ≠ {0}`— se publica en `aristas_no_acotadas` como
`circulacion_libre`, porque no es una fuga sino un caudal que la red no fija.
Un piso cero no se publica: es la no-negatividad, no una cota.

**Entero no es solo racional.** Si el SKU declara `1 caja = 12 pieza`, los
bordes ciegos se denominan en cajas y cada unidad aporta `12` al balance
terminal. Un sistema racionalmente factible cuyo término no es múltiplo de la
granularidad —`2x₁ + 2x₂ = 5`— se publica en `obstrucciones_integridad` y
rompe la frontera; un múltiplo exacto no produce ningún falso positivo. La
conversión también se aplica al borde medido de un corte: `10 cajas = 120
piezas` contra `100` es una fuga de `20`.

**Cada arista puede empacar distinto.** El anillo 11 deja que `a → v` lleve
`12` piezas por paquete y `u → v` lleve `10`. Entonces el gcd ya no decide:
`12x₁ + 10x₂ = 14` es divisible por `2` y tiene solución racional, pero `14`
no está en el semigrupo de `12` y `10` (el primero es `22`). El recibo publica
`frobenius_no_representable` con `objetivo` y `empaques`, y `= 22` se cierra
con `x₁ = x₂ = 1` sin falso positivo. Un `capacidad_maxima` por arista añade
`0 ≤ x_e ≤ u_e`: convierte el rayo `[10, inf)` en banda `[10, 12]` y, si el
corte no cabe, publica `obstrucciones_capacidad` con `capacidad_total` y un
`exceso` entero. Cada infactibilidad viaja con un testigo de Farkas entero
(`yᵀM + βᵀ ≥ 0`, `yᵀb + βᵀu < 0`) que el verificador autónomo comprueba por
multiplicación de enteros, sin LP y sin importar `protocol`.

**La caja también puede estar vacía.** El anillo 12 añade un
`capacidad_minima` por arista (`l_e ≤ x_e ≤ u_e`) y contrae cada banda racional
a sus extremos enteros. `12x₁ + 10x₂ = 24` con `u = (1, 2)` pasa la LP y el
semigrupo sin cotas —`24 = 2 · 12`— pero no tiene solución entera dentro de la
caja: se publica `mochila_acotada_infactible` con sus `cotas` y la frontera
rompe; `= 32` sí se cierra con `(1, 2)`. `3x₁ + 2x₂ = 7` tiene banda racional
`x₁ ∈ [0, 7/3]`, pero la paridad fuerza `(1, 2)` y ambos se deducen con
`motivo = "deduccion_diofantica"`. Cada obstrucción lleva un testigo de
Chvátal-Gomory (coeficientes, término, módulo, residuo y variable aislada) que
el verificador cierra por gcd, inverso modular y banda implicada, con
aritmética entera y sin LP.

### El tercer vértice: quién emitió estos bytes

Un compuesto prueba continuidad; no prueba autoría: quien reescriba los dos tramos recalcula el
compuesto entero y cuadra. La firma del emisor va **al lado** del recibo —nunca dentro, porque un
recibo que se firma a sí mismo es un recibo que se autoriza solo— y la puerta la coteja sin red, sin
llave privada y sin instalar nada más:

```
python3 -B examples/firmar_recibo.py --recibo compuesto.json --semilla emisor.hex   # el acto del emisor
PYTHONPATH=src python3 -B -m protocol.cadena --recibo R1.json --recibo R2.json \
    --firma compuesto.firma --clave compuesto.pub
```

```
atribucion | coteja · ed25519 d04ab232742b
-> intacta
```

**La puerta mide y nunca firma.** Firmar exige la semilla privada, y una puerta que puede firmar
invita a la semilla a entrar al CI del comprador; por eso `--firma`/`--clave` sólo leen, y el acto de
firmar vive en `examples/firmar_recibo.py`. Las dos afirmaciones se miden por separado y la peor
manda: un carácter de la firma o una fila movida después de firmar dejan la cadena `intacta` y la
atribución en `no_coteja` —**RC 1**, porque se midió y no sostiene—; media pareja o una clave que no
mide lo que una clave gastan el **2**; y `--exigir-firma` sobre un compuesto sin firma gasta el
**1** en vez de dejar pasar el silencio. Sin `--firma` ni exigencia, el compuesto sigue sosteniendo
como antes: ningún consumidor anterior se rompe.

### En el workflow de un tercero, tres renglones

```yaml
- uses: alexisromtz-lab/protocol-core@v0.3.2
  with:
    recibos: R1.json,R2.json
    firma: compuesto.firma      # opcional: sin esto, la corrida acredita continuidad
    clave: compuesto.pub        # opcional, y viaja con la firma o no viaja
    exigir-firma: "true"        # opcional: convierte la ausencia de firma en RC 1
```

La acción es **compuesta**: corre el árbol que el consumidor ya trajo (`github.action_path`), no
descarga un artefacto, no pide secretos y no sale a la red. Sus salidas son `rc`, `veredicto`,
`recibo` y `firmado` (`true`/`false`, medido y nunca supuesto); publica el plan en la pestaña Summary
y con `fallar: true` (el default) pone el paso en rojo cuando el código no es 0. La acción no fija
versión: **el pin es el `uses:`** que escribas, así
que un tag compone con la copia de ese tag y `@main` compone con `main` — sin trampa de tag circular.

Que la acción **se pueda** usar y que un tercero **la use** son dos afirmaciones distintas: la
primera la prueban los falsadores P-127 de `tests/test_puerta.py`; la segunda sólo la prueba un
repositorio que no sea éste. [`protocol-core-consumidor`](https://github.com/alexisromtz-lab/protocol-core-consumidor)
es ese repositorio, y mide siete caminos sobre la acción publicada: `rc=0` con veredicto `intacta`,
`rc=1` con `frontera_rota` bajo `fallar: false`, el paso en rojo por el default `fallar: true`,
`salida:` — el recibo de extremo a extremo que el trabajo archiva como artefacto descargable, con
`origen`/`destino` y dos tramos verificados sin volver a correr la cadena— y los tres desenlaces de
la atribución sobre un compuesto firmado de 2 904 B: la firma que coteja (`rc=0`, `firmado=true`),
un carácter cambiado en la firma (`rc=1` con la cadena todavía `intacta`) y media pareja de firma y
clave (`rc=2`). Corrido el 2026-11-30 en `ubuntu-latest`: 10 s de pared el conjunto, 5–8 s por
trabajo, sin secretos y con `permissions: contents: read`.

### La cápsula: ocho piezas que se verifican sin nosotros

Componer y firmar todavía deja al comprador armando una carpeta a mano: el verificador por un lado,
el compuesto por otro, la clave, una regla por tramo. `--capsula DIR` emite esa carpeta entera en un
solo acto, y lo que queda dentro se verifica **sin red, sin secretos y sin instalar este paquete**:

```
uvx --from git+https://github.com/alexisromtz-lab/protocol-core@v0.3.2 protocol-componer \
    --compuesto compuesto.json --firma compuesto.firma --clave compuesto.pub \
    --regla regla-A-B.txt --regla regla-B-C.txt --capsula capsula/
cd capsula/ && env -i /usr/bin/python3 -B verificar.py --recibo compuesto.json \
    --firma compuesto.firma --clave compuesto.pub \
    --regla regla-1-A-B.txt --regla regla-2-B-C.txt
```

La cápsula lleva ocho piezas: `verificar.py` (el verificador, autocontenido y sin importar este
paquete), `compuesto.json`, `compuesto.firma`, `compuesto.pub`, una `regla-<i>-<origen>-<destino>.txt`
por tramo, `LEEME.txt` con el comando exacto de verificación tal como se emitió, y `MANIFIESTO.txt`
con el `sha256` de cada pieza. El `LEEME.txt` no parafrasea el veredicto: copia las líneas `-> …` y
`limite | …` del acto que emitió el sobre, porque un resumen del veredicto es un segundo sujeto. El
primer renglón de la corrida (`firma | valida`) y el último (`-> cierra`, **RC 0**) son la respuesta;
un byte cambiado en el compuesto o en una regla da `-> no cierra`, **RC 1**.

**Transportar no es recomponer.** `--compuesto` copia los bytes que viajaron, y por eso su veredicto
de atribución puede cotejar: `--recibo` en cambio vuelve a plegar la cadena, y plegar escribe otro
artículo —uno que ya no es el que se firmó—. Las dos puertas son honestas y dicen cosas distintas;
por eso `--capsula` **exige** `--compuesto`: emitir una cápsula con un compuesto recién plegado
entregaría una firma que no cubre lo entregado. La prueba está en `tests/test_capsula.py`: el mismo
archivo por las dos puertas da `coteja`/RC 0 y `no_coteja`/RC 1, y la segunda deja en stderr
`aviso | alcance |` nombrando lo que el plegado no puede devolver.

Tres negativas que la puerta gasta antes de escribir nada: **2** si `DIR` existe y no está vacío
(sin `--forzar`, y nombra `entradas=N` en vez de borrar evidencia ajena), **1** con
`REGLA_NO_APORTADA` si falta la regla de algún tramo —emitir media cápsula es peor que no emitirla—,
y **2** si se declara un `--verificador` que no existe: una ruta declarada que no se encuentra no cae
al default, porque caer al default convierte un error de dedo en una cápsula verde.

Que el verificador **viaje** es parte del producto: vive en `src/protocol/_datos/verificar.py` y sale
en el wheel por `package-data`, así que quien instala el paquete tiene la cápsula; `examples/`
es un enlace al mismo archivo, no una copia (P-129i, `tests/test_capsula.py`). Un verificador que
sólo existe en el árbol del generador no sirve al tercero que lo necesita.

## El recibo de un acto (Anillo 0)

`src/protocol/predicado.py` compone el enunciado que hace verificable un acto:
**afirmación · entradas · código · entorno · salida · veredicto · eslabón
anterior**, en una página de 61 líneas y 1 881 bytes. El contrato, escrito para
que un tercero lo reimplemente sin leer el código, vive en `PREDICADO.md`; la
proyección a in-toto Statement v1 hace que cualquier pipeline que ya entienda
SLSA/Sigstore lea el `subject` y el `predicateType` sin conversión.

`veredicto` es lo que el productor **reclama**. La adjudicación es otro objeto
—la contrafirma— y es la única que vale ante un tercero. Y una cadena de
digests **sin ancla** prueba coherencia, no autoría: quien reescribe todos los
eslabones recalcula la cadena entera y cuadra. Ese límite está en el contrato y
en una prueba que lo afirma como resultado negativo, no escondido en un README.

El ejemplo es el acto real de este repositorio, no una simulación:

```
python3 -B examples/emitir_predicado.py          # corre la suite, reduce, emite la página
python3 -B examples/emitir_predicado.py --check   # REPRODUCE (RC 0) · REFUTA (RC 1) · RANCIO (RC 2) · NO_MEDIDO (RC 3)
```

El falsador se ve en un byte: se toca cualquier fuente, la suite **sigue verde**
—`salida reproducida | True`— y el acto contesta `RANCIO` (RC 2), porque el
árbol ya no es el que produjo ese veredicto. Un verde sin recibo es exactamente el falso
verde que el recibo existe para nombrar.

**El contrato se midió contra un tercero.** Una implementación independiente
—escrita sin acceso al código, sólo con `PREDICADO.md` y la página emitida en
`8bcb6b4` (`f7000a8c…`)— reprodujo ese digest **bit a bit** por tres caminos
distintos (serializador propio en Node, `json.dumps` con los mismos argumentos,
y `openssl dgst -sha256`) y aprobó la página con 0 hallazgos. Encontró además
**cuatro** puntos donde un tercero razonable obtiene otro digest sin violar el
texto —salto final, orden de listas, orden de llaves anidadas y `h_prev` ausente
frente a `null`— más un error de alcance en la regla de rutas. Los cinco están
cerrados en §2 del documento y vigilados por las pruebas P-19 y P-20. El riesgo
residual se declara: el revisor no fue una persona distinta sino un modelo de la
misma familia, así que la prueba mide *legibilidad del contrato*, no
independencia de criterio.

**Lo que este módulo no hace:** no firma, no mide el sistema de archivos y no
adjudica. No se simula una firma que no se verifica.

## El segundo acto: el censo (Anillo 2)

La cifra honesta de un corpus no es «cuántos hay»: es el par `declarado −
observado`. Este acto publica los **tres** números —declarado, observado y
discrepancia— porque publicar dos es publicar una cifra que nadie puede
refutar.

```
python3 -B examples/emitir_censo.py           # observa, resta y sella la página
python3 -B examples/emitir_censo.py --check   # REPRODUCE (RC 0) · REFUTA (RC 1) · RANCIO (RC 2) · NO_MEDIDO (RC 3)
```

El lado declarado vive en `examples/censo-declarado.txt` y **lo escribe una
persona**: el programa no puede declarar contra sí mismo. Cambiar `declarado=6`
por `declarado=7` y volver a pasar `--check` da `REFUTA` (RC 1); emitir de nuevo
publica `discrepancia=-1` y `veredicto=no_conforme`. Una declaración falsa no se
discute: se resta, y el signo dice de qué lado se equivocó quien declaró.

Tres límites que el acto declara en vez de esconder:

1. El instrumento **vive dentro del universo contado** (`audit.py` está en
   `src/protocol`), así que el censo no descuenta su propio pie. Restarlo sin
   enumerarlo sería el doble descuento de `SPEC` §3.c; se declara en
   `entorno.no_medido`.
2. El acto **no lleva reloj**. El predicado prueba *qué*; la fecha cierta la
   aporta el ancla. Un `t_utc` de pared haría irreproducible la página y un
   `--check` que lo saltara sería un falso verde.
3. Si el universo contiene bytecode del intérprete (`__pycache__`, `*.pyc`), el
   acto **se para y no borra nada**: contarlos ataría el número a quién ejecutó
   Python antes en esa máquina.

## El tercer acto: la contrafirma (la frontera)

El censo prueba **qué** se contó. La contrafirma prueba **que ese recibo existía
en un punto que su autor no controla**. Sin ella el predicado es un sistema
cerrado: quien reescribe los siete campos y recalcula el digest obtiene un acto
internamente consistente y sin autoría.

```
python3 -B examples/contrafirmar_censo.py           # adjudica y emite contrafirma-censo.json
python3 -B examples/contrafirmar_censo.py --check   # REPRODUCE (RC 0) · REFUTA (RC 1) · RANCIO (RC 2) · NO_MEDIDO (RC 3)
```

La frontera es un solo archivo que **edita una persona**:
`examples/ancla-declarada.txt` nombra `repositorio`, `ancla` (el commit) y
`ruta` (la página). La fecha **no se declara ahí**: se mide con `git show` sobre
la propia ancla, porque una fecha escrita a mano es una afirmación más.

Cuatro reglas que el acto cumple, y el falsador de cada una:

1. **Se contrafirma la página tal como existe en el ancla, no en el árbol de
   trabajo.** Si se leyera el árbol local, una página manipulada emitiría su
   propia contrafirma y el acto se absolvería a sí mismo.
2. **El verificador no figura en `codigo`.** Si figurara, mejorarlo cambiaría la
   página que verifica y el ancla quedaría inservible para siempre: un guardián
   no puede guardarse a sí mismo. Su digest vive en la contrafirma, que es un
   objeto distinto del acto.
3. **El ancla nombra un commit anterior.** Levantar el acto produce dos commits:
   el primero crea las páginas, el segundo nombra su SHA y trae la contrafirma.
4. **Dos divergencias no se confunden.** `RANCIO` = el ancla describe otro árbol
   (hay que re-anclar). `REFUTA` = la contrafirma no cubre este acto (hay que
   investigar). Falsador medido el 2026-11-24: un byte movido en
   `predicado-censo.json` (`conforme` → `no_conforme`) y `--check` devuelve
   `VEREDICTO DE ANCLA | rancio` con RC 1 mientras el digest anclado sigue siendo
   el anterior.

**El veredicto de ancla, tipado.** El acto imprime una línea propia
—`VEREDICTO DE ANCLA | <v> | <detalle>`— con uno de cuatro valores:

| veredicto | condición | qué hacer |
|---|---|---|
| `VIGENTE` | la contrafirma cubre la página de enfrente y el ancla nombra el commit que la introdujo | nada |
| `RANCIO` | el ancla nombra otro árbol, o la página de enfrente cambió de digest | re-anclar |
| `REFUTA` | el ancla existe y la contrafirma no cubre este acto | investigar |
| `NO_MEDIDA` | falta la página, el ancla o el commit al que apunta | reunir el objeto |

RC 0 sólo para `VIGENTE`. El código de salida dice *si* el acto se sostiene; la
línea dice *por qué*, y sin ella «no está vigente» junta tres arreglos distintos
bajo el mismo 1. Es un eje propio —**¿el ancla sigue atando este acto?**— y no un
grado del veredicto de ubicación (**¿siguen juntos los bytes?**): un acto puede
estar `VIGENTE` sobre un sujeto `REUBICADO`, y ese es justamente el caso que el
ancla fue a buscar.

**El clon tiene que traer historia.** La contrafirma se adjudica contra el
commit que nombra el ancla, así que un clon superficial (`--depth 1`) no puede
cerrarla: `git clone` normal, o `git fetch --unshallow`, o falla con
`CONTRATO | git no respondió: sin ancla no hay contrafirma`. Falla cerrado a
propósito — un ancla ausente no se lee como un ancla confirmada. Medido el
2026-11-24 en `/tmp`, mismo commit, dos clones: superficial ⇒ RC 1, completo ⇒
`CONFIRMA`.

**La inversa es parte del contrato.** `desde_cuerpo` levanta el acto desde la
página publicada —diccionario, texto o bytes UTF-8—, exige las **siete** llaves
y ninguna otra y no consulta al emisor. Sin esa inversa un tercero sólo puede
comparar un digest que no sabe calcular, que es confiar, no verificar.

**La ruta declarada es una entrada, y se confina antes de abrirse.**
`ancla-declarada.txt` la escribe un humano, así que no se abre: se pasa por
`RutaRelativa`, se resuelve y se exige que caiga dentro de `RAIZ` y que sea
archivo. `../fuera.json`, una ruta absoluta o un enlace que salga del árbol
salen `OPACO | <ruta> | <motivo>` y el acto va a `NO_MEDIDA`; **no se lee**. Un
verificador que abre lo que le piden es un lector arbitrario del host que lo
ejecuta. Falsador: P-40, cinco vectores.

## El cuarto acto: la ubicación (los bytes, no las rutas)

Un manifiesto de sellado declara pares `(ruta, digest)`. La pregunta que contesta
este acto no es *¿existe ese archivo?* sino ***¿siguen juntos esos bytes?***. La
diferencia decide si una reorganización destruye la evidencia: `git mv` no
cambia un solo byte y, bajo una verificación indexada por ruta, invalida catorce
sellos con fecha cierta.

```
python3 -B examples/verificar_sello.py                    # la fixture; escribe su página
python3 -B examples/verificar_sello.py --manifiesto M --raiz D --universo disco
python3 -B examples/verificar_sello.py --check            # REPRODUCE (RC 0) · REFUTA (RC 1) · RANCIO (RC 2) · NO_MEDIDO (RC 3)
```

Cuatro estados por fila —`CONFORME`, `REUBICADO`, `DIVERGE`, `OPACO`— y seis
veredictos del acto, en orden de gravedad:

| veredicto | lo que prueba |
|---|---|
| `DIVERGENTE` | el digest declarado no aparece en el universo: pérdida real |
| `SUPLANTADA` | los bytes viven en otra ruta y la sellada la ocupan bytes no declarados |
| `INTERCAMBIADA` | el digest está donde se declaró el de **otra** entrada: canje |
| `NO_MEDIDA` | el universo no puede mirar en algún sitio declarado |
| `REUBICADA` | los bytes viven, la ruta cambió |
| `INTACTA` | cada ruta declarada tiene su digest declarado |

`INTERCAMBIADA` existe porque un esquema que sólo mire contenido **no puede ver un
intercambio**: cada digest sigue apareciendo exactamente una vez y el acto
devolvería `reubicada`. Es la laguna que el orden de los veredictos tapa, y la
publica `UBICACION.md` §4.1. `SUPLANTADA` existe porque el caso inverso también
miente: mutar un byte de un archivo que tiene un gemelo byte-idéntico deja el
digest vivo en el gemelo, y llamar «canje» a eso afirma un intercambio que no
ocurrió. Siempre se publica la multiplicidad `k` —cuántos caminos del universo
llevan ese digest, y cuáles—, porque el recibo no puede decidir cuál copia es la
buena, sólo cuántas hay.

Dos reglas que costaron una medición cada una:

1. **Un universo ciego produce lagunas, no reubicaciones.** Si la ruta declarada
   existe en disco y el universo declarado no la indexa, el estado es `OPACO`,
   nunca `REUBICADA`. Decir «se movió» cuando sólo significa «no lo busqué» es
   un falso hallazgo en la dirección peligrosa. Falsador: el sello A sobre
   `--universo git` da `0 conforme / 4 reubicado / 10 opaco`, y las diez son
   `platino-labs/protocol-core/*`, **no rastreado** aunque presente en disco.
2. **El veredicto de la página se deriva, no se escribe.** Una página que declare
   `conforme` mientras su propia salida dice `divergente` es exactamente el falso
   verde que el acto existe para impedir. El caso real, medido el 2026-11-24
   sobre `SHA256SUMS_SELLO_A` con `--universo disco` (83 654 rutas, 36 omitidas;
   más tarde ese mismo día 87 813 — el universo creció con tres `.worktrees/`
   nuevos, y por eso la cifra viaja con su hora): `10 conforme / 4 reubicado /
   0 divergente / 0 opaco -> reubicada`.

3. **El dialecto del manifiesto es una entrada, no un detalle de lectura.** Un
   manifiesto sellado es una gramática: si el recibo no declara cuál se leyó, dos
   verificadores honestos firman veredictos incomparables sobre el mismo árbol.
   Medidos cinco manifiestos públicos el 2026-11-24: jq 1.7.1 se lee tal cual (26
   filas); el instalador de Debian trae `./` explícito en sus 640 filas — se
   normaliza y se **cuenta** (`prefijadas`); OpenBSD (BSD tradicional), el registro
   de npm (SRI base64) y un `sha256sum` con un solo espacio se **rechazan nombrando
   el dialecto**. Publica `UBICACION.md` §2.1. Falsador: P-33.

4. **Una fibra declarada que pierde un miembro no se reubicó: divergió.** Si el
   manifiesto declara `k ≥ 2` rutas con el mismo digest (`jq` trae binarios
   gemelos), supervivencia del digest en cualquier ruta **no** basta: el estado es
   `DIVERGE` si alguna de las `k` rutas declaradas perdió sus bytes, porque
   entonces nadie recibió esa copia. Y una lectura que cambia bajo el hasher
   —`st_size`/`st_mtime_ns` distintos antes y después— es `OPACO`, nunca
   `DIVERGE`: un digest híbrido no es una mutación del sujeto, es un defecto de
   medición. Publica `UBICACION.md` §3. Falsadores: P-36, P-38.

**El código de salida del acto lo dice el veredicto, no el número de filas.**
Medir (`--manifiesto … --raiz …`) devuelve **RC 0 sólo si el veredicto es
`INTACTA` o `REUBICADA`** —la claim del acto es sobre bytes, no sobre rutas— y
**RC 1** para `DIVERGENTE`, `SUPLANTADA`, `INTERCAMBIADA` **y también** para
`NO_MEDIDA`: un acto que no pudo mirar no certifica, y salir en verde «porque no
encontró nada» es el falso verde en la dirección peligrosa. RC 2 queda para
entrada inválida. Un verificador que sale 0 con el sello roto no es un
instrumento: es el defecto que el instrumento existe para nombrar. Falsador:
P-41, dos casos por `subprocess` sobre un sujeto temporal.

**El universo es una continuación, no un peaje.** Si las rutas declaradas se
sostienen, el acto no barre: `INTACTA` vive en la σ-álgebra que generan esas
rutas y el barrido sólo añadiría coste. Medido el 2026-11-24 sobre el Sello A de
`platino-labs` —14 filas, 87 817 caminos— tres veces sobre los mismos bytes:
`343,61 s` en paralelo con la suite, `164,11 s` con caché fría y `67,11 s` con
caché caliente. **×5 sin que un byte cambie**: el coste es estado de la máquina,
no propiedad del acto, y por eso no entra al recibo. Con las 14 intactas el mismo
acto se decide en milisegundos. El recibo declara en cuál de los dos regímenes
decidió y lo que costó en contadores, no en segundos:

```
universo | 14 rutas | rutas declaradas (sin barrido) | 0 fuera del universo
coste | 14 declaradas | 0 barridas | 14 hasheadas
```

Un cronómetro no reproduce y la página tiene que reproducir bit a bit: la
duración viaja en el stream de medición (`MEDICION | reloj de duracion ms`).
La vía rápida **no adjudica nada más**: devuelve `None` —no un veredicto— en
cuanto una fila deja de sostenerse, porque sin universo no hay dónde mirar un
`REUBICADO` ni contra qué probar un `DIVERGE`. Un manifiesto vacío tampoco es
`INTACTA`: `∀ p ∈ ∅` es verdadero y no certifica nada. Publica `UBICACION.md`
§3.0.1. Falsadores: P-43, seis casos.

**El régimen no puede cambiar el veredicto.** La vía rápida sólo certifica si el
universo que *sería* barrido indexa las rutas declaradas; la pertenencia se
pregunta al régimen (segmento excluido, `git ls-files`), no se supone. Sin esa
pregunta, una ruta que el barrido llamaría `OPACO` pasaba `INTACTA` por la puerta
de atrás: medido, `2 conforme -> INTACTA` frente a `1 opaco -> NO_MEDIDA` sobre la
misma materia. Falsadores: P-44, P-45.

**La redundancia se publica y no adjudica.** Un digest puede vivir en más rutas
de las que el manifiesto declara. La línea `redundancia | <digest> | N
declaradas | M observadas | <caminos>` dice cuántas copias hay que nadie firmó, y
**no toca el veredicto**: la claim es sobre los bytes declarados. Dos copias
idénticas hoy son la divergencia de mañana, y con cinco agentes escribiendo en
paralelo ése es el dato que se quiere ver. Sólo aparece con el índice observado
delante —bajo la vía rápida no es un cero, es que nadie contó— y sólo para filas
`CONFORME`, porque una reubicación ya publica sus `k` caminos en el testigo.
Publica `UBICACION.md` §3.0.2. Falsadores: P-46, tres casos.

**`--completo` pide la segunda pregunta.** Contar copias exige barrer: la vía
rápida construye su índice con las rutas declaradas y no puede ver lo que el
manifiesto no nombra. La bandera fuerza el barrido sobre un sujeto sano y deja el
veredicto donde estaba (`intacta`), porque una copia no declarada ni rescata ni
condena. El recibo declara el régimen en su primera línea, así que el modo no
viaja implícito. Falsador: P-47.

**La ley bipartita `k_decl × k_obs`** cierra el cuadro sin casos especiales: `2×2`
en las mismas rutas ⇒ `INTACTA` (jq 1.7.1); `1×14` en otras ⇒ `REUBICADA` con las
14 publicadas (Sello A, 13 `.worktrees/` + la raíz); `1×1` cruzada ⇒
`INTERCAMBIADA`; `1×0` ⇒ `DIVERGENTE`. Publica `UBICACION.md` §3.0.

## Sellos de fe pública

Los dos sellos son **externos a este repositorio** y se verifican **en frío**:

| sello | objeto | sha256 | autoridades |
|---|---|---|---|
| A | 14 rutas del núcleo | `ad67ece0099f6a030cbcaedd3a2dc9bc7bcfcf2d448d830c78e608ace24d75ce` | RFC 3161 + OpenTimestamps |
| B | 12 rutas del expediente | `866fda13c41e771ced5f2d2f775398c4ce7c168da17eb6d8e3a6c44e4f508b60` | FreeTSA · Apple · DigiCert · Sectigo + OpenTimestamps |

Llaves de verificación (bóveda canónica de custodia):

```
<expediente-de-sellos>/VERIFICAR_SELLO_A.sh
<expediente-de-sellos>/VERIFICAR_SELLO_B.sh
```

Ninguna de las dos usa internet (salvo la mitad Bitcoin del `.ots`), credenciales ni este archivo:
**el sello prueba CUÁNDO existía el hash**; reproduce el árbol, no la confianza de quien lo firma.

## Regla de custodia

**Ninguna cifra empírica viaja sin su comando, su universo declarado y su hora.** Toda cifra de conteo
caduca al escribirse: su hora es parte de la cifra.

## Field notes

This repository belongs to an audit corpus whose measurements are published as
field notes. Two of them come from the same work:

- [El contador que sobrevive a su ventana](https://dev.to/alexisromtz7/el-contador-que-sobrevive-a-su-ventana-3p2)
- [El instrumento que se acusó a sí mismo: 28 hallazgos, 1 CRÍTICO y un mecanismo que no lo sostiene](https://dev.to/alexisromtz7/el-instrumento-que-se-acuso-a-si-mismo-28-hallazgos-1-critico-y-un-mecanismo-que-no-lo-sostiene-5fcf)
