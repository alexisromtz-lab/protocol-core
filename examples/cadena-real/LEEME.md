# La cadena real: dos actos sobre un sujeto que no es nuestro

`../cadena-asociativa/` demuestra la **forma** del acto recurrente —dos recibos
firmados por separado que componen— sobre nodos que fabricamos nosotros. Esta
carpeta demuestra lo mismo sobre un sujeto ajeno: tres etiquetas consecutivas de
[`psf/requests`](https://github.com/psf/requests), medidas en frío.

- `R1` cubre `v2.32.0 -> v2.32.1`
- `R2` cubre `v2.32.1 -> v2.32.2`
- el nodo compartido es `v2.32.1`, y su digest es el `sha256` del archivo
  `v2.32.1.txt` que viaja en esta carpeta: el empalme se **recalcula**, no se
  cree.

## Lo que viaja

Catorce archivos, ninguno más. El árbol de `psf/requests` **no** viaja: pesa y
caduca. Lo que viaja son los digests, y atarlos al árbol es el acto de
`comprobar.py`.

```
verificar_recibo_externo.py       # verifica recibos y la frontera entre ellos
comprobar.py                      # ata una página a un árbol real (lo único que mira bytes de tercero)
R1.json  R1.firma  R1.pub        # el acto 1: v2.32.0 -> v2.32.1, firmado solo
R2.json  R2.firma  R2.pub        # el acto 2: v2.32.1 -> v2.32.2, firmado solo
rotacion-v2.32.1.json             # el relevo: la clave del acto 1 declara a la del acto 2
regla-v2.32.0-v2.32.1.txt  regla-v2.32.1-v2.32.2.txt
v2.32.0.txt  v2.32.1.txt  v2.32.2.txt     # 18 filas / 1 629 B cada una
```

## El comando, y su salida real

Primero se juntan los dos actos:

```
env -i PATH="$PATH" python3 -B verificar_recibo_externo.py \
    --cadena R1.json,R2.json \
    --clave R1.pub,R2.pub --firma R1.firma,R2.firma \
    --regla regla-v2.32.0-v2.32.1.txt --regla regla-v2.32.1-v2.32.2.txt \
    --rotacion rotacion-v2.32.1.json
```

```
eslabon | 1 de 2 | v2.32.0 -> v2.32.1 | 1 tramo(s) | cierra
  firma | valida | clave d75a980182b1 | 4997 bytes firmados
  regla | v2.32.0->v2.32.1 | ata la transformacion a e27dcc3d9ba9
  tramo | v2.32.0->v2.32.1 | intacta | 18 filas | 73588f1c1f46
  veredicto | intacta | recalculado sobre 1 tramos | sostiene si
eslabon | 2 de 2 | v2.32.1 -> v2.32.2 | 1 tramo(s) | cierra
  firma | valida | clave 3d4017c3e843 | 4997 bytes firmados
  regla | v2.32.1->v2.32.2 | ata la transformacion a b8282445cec3
  tramo | v2.32.1->v2.32.2 | intacta | 18 filas | 372de2cb4608
  veredicto | intacta | recalculado sobre 1 tramos | sostiene si
frontera de cadena | continua | v2.32.1 | 73588f1c1f46
rotacion | declarada | d75a980182b1 -> 3d4017c3e843 | nodo v2.32.1 | frontera 73588f1c1f46 | fecha 2026-11-28
cadena | 2 eslabones | 1 enlace(s) | 0 sin medir | veredicto intacta | sostiene si
autoria | 2 claves en 2 eslabones | d75a980182b1, 3d4017c3e843
limite | la rotacion la firma la clave que se va y ata la frontera de su enlace: acredita quien releva a quien, no que la fecha declarada sea cierta —el recibo no trae reloj— ni que las dos claves esten en manos distintas
-> cierra                                                    # RC 0
```

Recortado: cada eslabón imprime además sus tres `limite |` y el informe acaba con
uno más sobre lo que la frontera no ve. Los que se citan son los que cambian.

La bandera `--rotacion` es **opcional** y va con una entrada por enlace: sin ella
la salida es la misma menos la línea `rotacion |` y su `limite |` —la `autoria |`
sigue, porque cuenta claves y no relevos—. Una cadena que sólo quiere saber si los
bytes encadenan no tiene por qué cargar con la pregunta del relevo.

Después se ata cada página al árbol del que dice ser. Con un clon del sujeto
delante —`git clone --depth 1 --branch v2.32.0 https://github.com/psf/requests`
en un directorio por etiqueta— y la página de esa etiqueta:

```
env -i PATH="$PATH" python3 -B comprobar.py --arbol requests-v2.32.0 --pagina v2.32.0.txt
```

```
pagina | 18 filas | sha256 d9aacc2e47d7482c
arbol | 18 archivos | src/requests/**/*.py
comprobar | coincide | 18/18 digests | 0 faltan | 0 sobran | 0 fuera
-> cierra                                                    # RC 0
```

Los dos instrumentos son **ortogonales a propósito**: el verificador contesta
«esta página es la que se firmó», el atador «esta página es la que el árbol
tiene». La cadena de custodia sólo cierra cuando corren los dos.

## El sujeto, y por qué estas tres etiquetas

`psf/requests` se mudó a `src/requests/` en `2.32.0`. En `v2.31.0` no hay **ni
un** `.py` bajo `src/requests`, así que emparejarla con las otras dos habría
comparado dos universos distintos y el `sobra`/`falta` habría hablado de la
mudanza, no del salto. Las tres etiquetas de esta cadena sí son el mismo
conjunto de caminos:

| nodo | commit | página | archivos que cambian en el salto |
|---|---|---|---|
| `v2.32.0` | `d6ebc4a2f1f68b7e355fb7e4dd5ffc0845547f9f` | `d9aacc2e47d7482c` | — |
| `v2.32.1` | `970e8cec988421bd43da57350723b05c8ce8dc7e` | `73588f1c1f464270` | 1 de 18 (`__version__.py`) |
| `v2.32.2` | `88dce9d854797c05d0ff296b70e0430535ef8aaf` | `372de2cb4608696f` | 2 de 18 (`__version__.py`, `adapters.py`) |

Los dos números de la última columna **no son prosa**: se obtienen restando las
páginas entre sí, y `tests/test_cadena_real.py` (P-125c) exige exactamente esos
nombres. Si el sujeto cambia, la prueba falla con el nombre del archivo.

El commit de cada etiqueta está escrito en la regla porque una etiqueta es un
nombre móvil: si alguien la moviera, el nodo seguiría llamándose `v2.32.1` y ya
no sería el mismo árbol. El `sha256` documenta **qué** se midió; el commit
documenta **dónde**.

## Dos emisores, no uno

`../cadena-asociativa/` firma los dos eslabones con la misma semilla porque su
objeto es la forma del acto. Aquí son dos, y las dos son vectores de prueba de
RFC 8032 §7.1: `R1` firma con el vector 1 y `R2` con el vector 2, así que
`R1.pub` (`d75a980182b1…`) y `R2.pub` (`3d4017c3e843…`) **no coinciden**. Un
recibo firmado dos veces por la misma clave prueba continuidad de bytes; dos
claves distintas prueban lo que una auditoría recurrente necesita: que el
segundo acto no lo firmó quien firmó el primero.

## El relevo, que es la frase que faltaba

Dos claves distintas dicen que hubo dos identidades. No dicen que la segunda
**relevara** a la primera: cualquiera con una clave nueva puede añadir un eslabón
y la cadena lo lee como continuación, porque el enlace de frontera sólo compara
bytes. `rotacion-v2.32.1.json` es esa frase, y la firma **la clave que se va**
sobre el nodo y la página que las dos comparten:

```
{"desde": "d75a980182b1…", "hacia": "3d4017c3e843…",
 "nodo": "v2.32.1", "frontera": "73588f1c1f46…", "fecha": "2026-11-28"}
```

Sin la atadura a la frontera, el certificado se mudaría a otra cadena del mismo
par de claves; sin exigir la firma de la clave saliente, una clave se coronaría a
sí misma. Las dos forjas se recorren en `tests/test_cadena_real.py` (P-126b y
P-126d) y las dos devuelven RC 1, igual que un carácter hexadecimal cambiado
(P-126c).

## Falsificadores, y los tres muerden

**El salto omitido.** Un `R2` emitido sobre `v2.32.0=v2.32.2` —saltarse la
versión auditada— da
`frontera de cadena | NO ENLAZA | el eslabon 1 acaba en v2.32.1 y el 2 empieza en v2.32.0`,
`veredicto frontera_rota`, RC 1, **mientras el eslabón 1 sigue cerrando**: la
historia certificada no se invalida, y el fallo nombra el nodo que falta.

**La autoría por eslabón.** Un byte de `R2.firma` da `veredicto divergente` y
RC 1, con el eslabón 1 intacto (P-125f).

**La exclusión silenciosa.** Un archivo `.py` que el árbol tiene y la página no
declara da `sobra` y RC 1: recortar el denominador sin decirlo es el fallo que
no se puede cometer con la página sola, y es el que más importa hacia afuera
(P-125g).

## Lo que esta cápsula no sella

La **estructura** del código auditado. `platino-scan==1.5.8` sobre el mismo
universo (`src/requests/**/*.py`, 18 módulos de `v2.32.0`) devuelve RC 1 con
cinco avisos `ACOPLAMIENTO ALTO SIN CICLOS` —patrón *barrel*, conectividad
transitiva 61–78 %, 0 ciclos—. Eso es otro objeto: mide la forma del grafo de
imports, no los bytes, y por eso se mide aparte y no entra en la cadena. Un
recibo sella bytes; una opinión sobre la estructura no se firma como si fuera
un hecho del mismo tipo.

## Los límites, al pie

- **La página no se ata a nada sin el árbol.** La cadena prueba que los dos
  actos encajan entre sí; que las páginas sean las de `psf/requests` sólo lo
  contesta `comprobar.py`, y para eso hace falta bajar el árbol. Sin ese acto la
  cadena es coherente y no está atada a nada.
- **El recibo no lleva reloj.** Prueba que los dos actos componen, no en qué
  orden ocurrieron ni cuánto tiempo pasó entre ellos.
- **No cuenta los tramos que un eslabón no declara**, ni que el nodo intermedio
  hiciera su trabajo.
- **El universo es el de la regla, no el de la página.** `comprobar.py` enumera
  por su cuenta los `.py` bajo `src/requests/` en vez de creerle la lista a la
  página; si la regla y el árbol no coinciden en qué es el universo, el
  instrumento dice `fuera` o `sobra`, no «coincide».
- **La firma dice quién emitió los bytes**, no que el emisor dijera la verdad ni
  que la cadena mida lo que afirma medir.
- **El relevo acredita quién releva a quién**, no cuándo ni que las dos claves
  estén en manos distintas. La fecha del certificado la declara el firmante: el
  recibo no trae reloj, así que no hay orden temporal que cotejar.
- **Las semillas son públicas** (vectores de RFC 8032 §7.1), y viajan en
  `reemitir.py` porque el paquete demuestra la forma del acto. En un acto real
  cada eslabón lo firma quien lo emite y el comprador sólo recibe las claves
  públicas.

## La cápsula no envejece

`python3 -B examples/cadena-real/reemitir.py` reconstruye las siete piezas
derivadas con los mismos bytes —sin reloj, filas en orden canónico y Ed25519
determinista (RFC 8032 §5.1.6)— y P-125d compara byte a byte contra lo
commiteado. Las páginas se re-derivan del árbol, sin esta cápsula de por medio:

```
python3 - <<'PY'
import hashlib, pathlib, subprocess
nombres = subprocess.run(["git", "-C", "requests", "ls-tree", "-r", "--name-only",
                          "v2.32.0", "--", "src/requests"],
                         capture_output=True, text=True, check=True).stdout.split()
for ruta in sorted(n for n in nombres if n.endswith(".py")):
    print("%s  %s" % (hashlib.sha256(pathlib.Path("requests", ruta).read_bytes()).hexdigest(), ruta))
PY
```

Ese texto, comparado con `v2.32.0.txt`, es la pregunta entera de esta carpeta.
Medido el 2026-11-28 contra un clon de `v2.32.0`: idéntico, 1 629 B.
