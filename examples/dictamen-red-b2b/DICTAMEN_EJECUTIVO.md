# Dos proveedores, una bodega, un canal

**Cliente:** cliente-de-ejemplo  
**Nodo final:** `canal`  
**Etapas:** 2 · **fuentes raiz:** 3 · **masa:** 3 (ingenua 3)  
**Veredicto:** `intacta` — **CONSERVA**  
**Digest de la red:** `fa3992cbf4e2e6a9a11b500dd8a185733286aec196285d0cfb8232d6bd105279`

## Tabla de etapas y caudal

| etapa | borde | frontera | veredicto | ¿sostiene? |
|---|---|---|---|---|
| `canal` | `bodega->canal` | cierra | intacta | si |

| borde final | declarado | entregado | delta |
|---|---|---|---|
| `bodega->canal` | 60 | 60 | +0 |
| `proveedor-este->canal` | 40 | 40 | +0 |

## Caudal del nodo final

La particion declara **100** y entrega **100**; `delta_flujo = +0` y la frontera global **cierra**.

## Impacto operativo

La red conserva: cada etapa habla de la misma pagina que la anterior y, cuando hay caudal, cada borde final entrega lo que declaro. El gate de CI puede cargar el catalogo y cerrar la orden.

## Verificacion independiente

```
python3 verificar_recibo.py
```

`RC 0` si la red es valida y conserva; `RC 1` si es valida y no conserva; `RC 2` si un digesto, una etapa o el caudal no se siguen de sus fuentes.

## Limite

La red certifica continuidad de bytes entre etapas y aritmetica exacta del caudal declarado; no prueba que cada etapa pesara el lote ni que la unidad sea la misma en todos los bordes.
