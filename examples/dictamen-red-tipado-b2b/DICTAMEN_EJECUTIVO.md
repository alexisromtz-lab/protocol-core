# Dos proveedores, una bodega, un canal: caudal tipado por (sku, unidad)

**Cliente:** cliente-de-ejemplo  
**Nodo final:** `canal`  
**Etapas:** 2 · **fuentes raiz:** 3 · **masa:** 3 (ingenua 3)  
**Veredicto:** `intacta` — **CONSERVA**  
**Digest de la red:** `d194c70f89d4461d410d7da3eaf75ec373b9d3ae9da3c73a65a0eace5df510ab`

## Tabla de etapas y caudal

| etapa | borde | frontera | veredicto | ¿sostiene? |
|---|---|---|---|---|
| `canal` | `bodega->canal` | cierra | intacta | si |

| borde | sku | unidad | declarado | entregado | delta | declarante | receptor |
|---|---|---|---|---|---|---|---|
| `bodega->canal` | `sku-001` | pieza | 35 | 35 | +0 | bodega | canal |
| `bodega->canal` | `sku-002` | pieza | 25 | 25 | +0 | bodega | canal |
| `proveedor-este->canal` | `sku-003` | pieza | 40 | 40 | +0 | proveedor-este | canal |

| fibra (sku, unidad) | declarado | entregado | delta_flujo | cierra |
|---|---|---|---|---|
| `sku-001` | pieza | 35 | 35 | +0 | si |
| `sku-002` | pieza | 25 | 25 | +0 | si |
| `sku-003` | pieza | 40 | 40 | +0 | si |

**Incidencia ∂₁:** 5 vertices · 4 bordes · rango 4 · nucleo 0 · sin medir 2 · `grados_libertad_no_medidos = 0`

## Caudal del nodo final

El caudal tipado declara **100** y entrega **100**; `delta_flujo = +0` sobre 3 partidas y la frontera global **cierra**. Cada fibra `(sku, unidad)` se publica por separado: una ganancia en una fibra no compensa una perdida en otra.
En cada vertice interior con incidencia completa se cumple `∂₁f = 0`; no hay fuga nodal que el total final pueda esconder.
`grados_libertad_no_medidos = 0`: la incidencia medida determina todos los bordes sin medir de la red.

## Impacto operativo

La red conserva: cada etapa habla de la misma pagina que la anterior y, cuando hay caudal, cada borde final entrega lo que declaro. El gate de CI puede cargar el catalogo y cerrar la orden.

## Verificacion independiente

```
python3 verificar_recibo.py
```

`RC 0` si la red es valida y conserva; `RC 1` si es valida y no conserva; `RC 2` si un digesto, una etapa o el caudal no se siguen de sus fuentes.

## Limite

La red certifica continuidad de bytes entre etapas y aritmetica exacta del caudal declarado; no prueba que cada etapa pesara el lote. El caudal tipado exige una sola unidad terminal por SKU en las partidas medidas; solo convierte cuando el caso declara una tabla de conversion entera y aciclica, y no certifica los bordes que quedaron sin medir: `grados_libertad_no_medidos` publica cuantos, `pivotes_para_cerrar` nombra cuales medir para cerrarlos y un corte ciego se contrae en `U`: si su borde medido no cierra o exige un flujo negativo, se publica como corte con fuga u obstruccion de positividad y la red no conserva.
