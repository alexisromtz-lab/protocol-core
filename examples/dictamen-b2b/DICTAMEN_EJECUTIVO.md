# Tres proveedores, un conciliador, una salida

**Cliente:** cliente-de-ejemplo  
**Nodo de convergencia:** `conciliador`  
**Veredicto:** `frontera_rota` — **NO CONSERVA**  
**Digest del dictamen:** `b834d93fb9418c3dbfaacda73856097f083eb41d6899d589eefbb91e0d9ec45b`

## Tabla de ramas

| rama | frontera | veredicto | ¿sostiene? |
|---|---|---|---|
| `proveedor-centro->conciliador` | cierra | intacta | si |
| `proveedor-este->conciliador` | sin_medir | no_medida | no |
| `proveedor-norte->conciliador` | cierra | intacta | si |
| `proveedor-sur->conciliador` | rota | divergente | no |
| `salida:conciliador->cliente` | cierra | intacta | si |

## Aristas que no sostienen

- `proveedor-este->conciliador | frontera:sin_medir + tramo:proveedor-este->conciliador:no_medida`
- `proveedor-sur->conciliador | frontera:rota + tramo:proveedor-sur->conciliador:divergente`

## Impacto operativo

La convergencia **no** conserva. Cargar el catalogo o desplegar con este dictamen deja pasar un objeto que no es el que el nodo declaro; el gate de CI debe detenerse en RC 1. La lista de arriba nombra la rama y, cuando existe, el tramo exacto que rompe la conservacion.

## Verificacion independiente

```
python3 verificar_recibo.py
```

`RC 0` si el documento es valido y conserva; `RC 1` si es valido y no conserva; `RC 2` si un digesto, una fila o los metadatos no se siguen de sus fuentes. El verificador no importa `protocol`: reescribe el formato canonico y la tabla de degradacion desde cero.

## Limite

El dictamen prueba **continuidad de bytes en la convergencia**; no prueba que cada proveedor hiciera bien su transformacion ni que su catalogo sea correcto. Un `intacta` aqui no es un certificado de calidad del dato.
