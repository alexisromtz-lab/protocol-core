"""examples/arbitraje-frontera-b2b.py — k proveedores, un conciliador, una salida.

Uso:

    python3 -B examples/arbitraje-frontera-b2b.py
    python3 -B examples/arbitraje-frontera-b2b.py --salida /tmp/dag.json
    python3 -B examples/arbitraje-frontera-b2b.py --check
    python3 -B examples/arbitraje-frontera-b2b.py --verificar /tmp/dag.json

QUE MIDE. Una entrega B2B no siempre es una cadena: tres proveedores entregan
al mismo conciliador y el conciliador entrega al cliente. Cada proveedor trae su
propio recibo, y **cada uno puede estar intacto por dentro** mientras entrega un
objeto distinto al que el conciliador declaro. La cadena lineal no puede decir
cual de las tres ramas dejo de hablar del mismo objeto; este acto si, y publica
la rama exacta.

EL CASO. `proveedor-norte` y `proveedor-centro` entregan el catalogo completo.
`proveedor-sur` entrega el mismo catalogo **sin `sku-004.tsv`**: su recibo es
`intacta`, porque sus propias paginas coinciden entre si. El empalme contra el
conciliador es el que no cierra. El veredicto compuesto es `frontera_rota`, la
rama no soportada es `proveedor-sur->conciliador`, y el JSON lleva los dos
digests —el que el conciliador declaro y el que la rama dejo— para que un
tercero no tenga que creerle a la prosa.

QUE NO MIDE. Que `proveedor-sur` se haya equivocado: el recibo prueba
continuidad de bytes, no correccion de la transformacion. Tampoco prueba que
las tres ramas sean independientes; dos caminos que comparten un tramo siguen
siendo dos recibos y este acto no reconstruye quien copio a quien.

DOS LECTORES. `--check` re-emite el caso y coteja el archivo contra lo que el
arbol produce: es la compuerta de publicacion. `--verificar` lee un JSON ajeno y
lo mide **sin importar `protocol`**: recalcula los digests de pagina, el
veredicto de cada rama, el estado de cada frontera, el veredicto agregado, la
lista de ramas no soportadas y el digest canonico del documento. Un byte movido
en cualquier campo derivado no cierra.

RC:   0 emite, reproduce o verifica · 1 no reproduce o el documento no cierra ·
      2 no hay archivo que leer o la bandera no se entiende.
"""

from __future__ import annotations

import hashlib as _hashlib
import json as _json
import os as _os
import sys as _sys
from typing import Dict, List, Sequence, Tuple

RAIZ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
SALIDA = _os.path.join(RAIZ, "examples", "arbitraje-frontera-b2b.json")

FORMATO_DAG = "recibo-dag/1"
FORMATO_CANONICO = "%s  %s\n"
RANGO: Tuple[str, ...] = (
    "intacta",
    "reubicada",
    "no_medida",
    "intercambiada",
    "suplantada",
    "divergente",
    "frontera_rota",
)
SOSTIENEN = ("intacta", "reubicada")
LIMITE = (
    "limite | comprueba que las k ramas y la salida hablan de la misma pagina; "
    "no que cada proveedor hiciera bien su trabajo"
)

CATALOGO: Tuple[str, ...] = (
    "sku-001.tsv",
    "sku-002.tsv",
    "sku-003.tsv",
    "sku-004.tsv",
)
CATALOGO_PARCIAL: Tuple[str, ...] = ("sku-001.tsv", "sku-002.tsv", "sku-003.tsv")


def _canonico(objeto: object) -> str:
    return _json.dumps(objeto, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest_de_filas(filas: object) -> str:
    """El digest de una pagina, recalculado de sus filas y no de su etiqueta."""

    if not filas:
        return ""
    if not isinstance(filas, list):
        raise ValueError("la pagina no es una lista")
    texto: List[str] = []
    previa = None
    for fila in filas:
        if not isinstance(fila, dict) or "ruta" not in fila or "digest" not in fila:
            raise ValueError("la fila no trae ruta y digest")
        ruta = str(fila["ruta"])
        digest = str(fila["digest"])
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("el digest de la fila no es un sha256")
        clave = ruta.encode("utf-8")
        if previa is not None and not previa < clave:
            raise ValueError("la pagina no esta en orden canonico")
        previa = clave
        texto.append(FORMATO_CANONICO % (digest, ruta))
    return _hashlib.sha256("".join(texto).encode("utf-8")).hexdigest()


def _posicion(veredicto: str) -> int:
    try:
        return RANGO.index(veredicto)
    except ValueError:
        raise ValueError("veredicto fuera del orden declarado: %r" % veredicto) from None


def _estado(esperado: str, leido: str) -> str:
    if not leido:
        return "sin_medir"
    return "cierra" if leido == esperado else "rota"


def _veredicto_del_recibo(recibo: Dict[str, object]) -> str:
    """El veredicto **concluido** de un recibo lineal, sin creer su etiqueta."""

    if recibo.get("frontera") is not None:
        return "frontera_rota"
    tramos = recibo.get("tramos")
    if not isinstance(tramos, list) or not tramos:
        raise ValueError("el recibo no trae tramos")
    peor = "intacta"
    for tramo in tramos:
        if not isinstance(tramo, dict):
            raise ValueError("el tramo no es un objeto")
        veredicto = str(tramo.get("veredicto", ""))
        if _posicion(veredicto) > _posicion(peor):
            peor = veredicto
    if recibo.get("frontera_vacua") and _posicion(peor) < _posicion("no_medida"):
        peor = "no_medida"
    return peor


def _tramo_degradado(recibo: Dict[str, object]) -> Dict[str, object]:
    if recibo.get("frontera") is not None:
        return {}
    tramos = recibo.get("tramos") or []
    tope = _posicion(_veredicto_del_recibo(recibo))
    for tramo in tramos:
        if _posicion(str(tramo.get("veredicto", ""))) == tope:
            return tramo
    return {}


def _etiquetas(ramas: Sequence[Dict[str, object]]) -> Tuple[str, ...]:
    bases = [
        "%s->%s" % (rama["recibo"]["origen"], rama["recibo"]["destino"])
        for rama in ramas  # type: ignore[index]
    ]
    cuentas: Dict[str, int] = {}
    for base in bases:
        cuentas[base] = cuentas.get(base, 0) + 1
    vistas: Dict[str, int] = {}
    salida: List[str] = []
    for base in bases:
        if cuentas[base] == 1:
            salida.append(base)
        else:
            vistas[base] = vistas.get(base, 0) + 1
            salida.append("%s#%d" % (base, vistas[base]))
    return tuple(salida)


def _hallazgos(
    ramas: Sequence[Dict[str, object]],
    etiquetas: Sequence[str],
    esperado: str,
    salida: object,
) -> Tuple[List[str], List[str]]:
    no_soportadas: List[str] = []
    tramos: List[str] = []
    for rama, etiqueta in zip(ramas, etiquetas):
        recibo = rama["recibo"]  # type: ignore[index]
        leido = str((recibo.get("tramos") or [{}])[-1].get("digest_destino", ""))
        estado = _estado(esperado, leido)
        veredicto = _veredicto_del_recibo(recibo)
        motivos: List[str] = []
        if estado != "cierra":
            motivos.append("frontera:%s" % estado)
        if veredicto not in SOSTIENEN:
            degradado = _tramo_degradado(recibo)
            if degradado:
                motivos.append(
                    "tramo:%s->%s:%s"
                    % (
                        degradado.get("origen"),
                        degradado.get("destino"),
                        degradado.get("veredicto"),
                    )
                )
            elif recibo.get("frontera") is not None:
                motivos.append("frontera interna rota")
            else:
                motivos.append("veredicto:%s" % veredicto)
        if motivos:
            no_soportadas.append(etiqueta)
            tramos.append("%s | %s" % (etiqueta, " + ".join(motivos)))
    if isinstance(salida, dict):
        recibo = salida["recibo"]  # type: ignore[index]
        leido = str((recibo.get("tramos") or [{}])[0].get("digest_origen", ""))
        estado = _estado(esperado, leido)
        veredicto = _veredicto_del_recibo(recibo)
        motivos = []
        etiqueta = "salida:%s->%s" % (recibo.get("origen"), recibo.get("destino"))
        if estado != "cierra":
            motivos.append("frontera:%s" % estado)
        if veredicto not in SOSTIENEN:
            degradado = _tramo_degradado(recibo)
            if degradado:
                motivos.append(
                    "tramo:%s->%s:%s"
                    % (
                        degradado.get("origen"),
                        degradado.get("destino"),
                        degradado.get("veredicto"),
                    )
                )
            else:
                motivos.append("veredicto:%s" % veredicto)
        if motivos:
            tramos.append("%s | %s" % (etiqueta, " + ".join(motivos)))
    return no_soportadas, tramos


def verificar_documento(datos: Dict[str, object]) -> List[str]:
    """Las lineas del documento, o una excepcion con el primer defecto.

    No importa `protocol`: reescribe el formato canonico, el orden de
    degradacion y las derivaciones. Si el generador y este lector divergen, el
    desacuerdo es el hallazgo.
    """

    if not isinstance(datos, dict) or datos.get("formato") != FORMATO_DAG:
        raise ValueError("el documento no declara %s" % FORMATO_DAG)
    nodo = datos.get("nodo")
    if not isinstance(nodo, str) or not nodo:
        raise ValueError("el documento no declara nodo")
    pagina = datos.get("pagina")
    if not isinstance(pagina, list) or not pagina:
        raise ValueError("el documento no declara pagina de convergencia")
    esperado = _digest_de_filas(pagina)
    if datos.get("digest_consumidor") != esperado:
        raise ValueError("el digest del consumidor no se sigue de la pagina")
    ramas = datos.get("ramas")
    if not isinstance(ramas, list) or len(ramas) < 2:
        raise ValueError("el documento no trae al menos dos ramas")
    ordenadas = sorted(
        ramas,
        key=lambda rama: (
            str(rama["recibo"]["origen"]),
            str(rama["recibo"]["destino"]),
            _canonico(rama["recibo"]),
        ),
    )
    if ramas != ordenadas:
        raise ValueError("las ramas no estan en orden canonico")
    etiquetas = _etiquetas(ramas)
    for rama, etiqueta in zip(ramas, etiquetas):
        if not isinstance(rama, dict) or "recibo" not in rama:
            raise ValueError("la rama no trae su recibo")
        recibo = rama["recibo"]
        if recibo.get("destino") != nodo:
            raise ValueError("la rama no termina en el nodo")
        if recibo.get("origen") == nodo:
            raise ValueError("una rama de identidad no aporta un camino")
        tramos = recibo.get("tramos")
        if not isinstance(tramos, list) or not tramos:
            raise ValueError("el recibo de la rama no trae tramos")
        for tramo in tramos:
            if _digest_de_filas(tramo.get("pagina_origen")) != tramo.get("digest_origen"):
                raise ValueError("el digest de origen no se sigue de sus filas")
            if _digest_de_filas(tramo.get("pagina_destino")) != tramo.get("digest_destino"):
                raise ValueError("el digest de destino no se sigue de sus filas")
        veredicto = _veredicto_del_recibo(recibo)
        if recibo.get("veredicto") != veredicto:
            raise ValueError("el veredicto de la rama no se sigue de sus tramos")
        if recibo.get("sostiene") is not (veredicto in SOSTIENEN):
            raise ValueError("la bandera sostiene de la rama no se sigue de su veredicto")
        leido = str(tramos[-1].get("digest_destino", ""))
        estado = _estado(esperado, leido)
        frontera = rama.get("frontera")
        if not isinstance(frontera, dict) or frontera.get("estado") != estado:
            raise ValueError("el estado de la frontera no se sigue de los digests")
        if frontera.get("esperado") != esperado or frontera.get("leido") != leido:
            raise ValueError("la frontera publicada no nombra sus digests")
        if rama.get("etiqueta") != etiqueta:
            raise ValueError("la etiqueta de la rama no es la canonica")
    salida = datos.get("salida")
    if salida is not None:
        if not isinstance(salida, dict) or "recibo" not in salida:
            raise ValueError("la salida no trae su recibo")
        recibo = salida["recibo"]
        if recibo.get("origen") != nodo:
            raise ValueError("la salida no empieza en el nodo")
        tramos = recibo.get("tramos")
        if not isinstance(tramos, list) or not tramos:
            raise ValueError("la salida no trae tramos")
        for tramo in tramos:
            if _digest_de_filas(tramo.get("pagina_origen")) != tramo.get("digest_origen"):
                raise ValueError("el digest de origen de la salida no se sigue de sus filas")
            if _digest_de_filas(tramo.get("pagina_destino")) != tramo.get("digest_destino"):
                raise ValueError("el digest de destino de la salida no se sigue de sus filas")
        veredicto = _veredicto_del_recibo(recibo)
        if recibo.get("veredicto") != veredicto:
            raise ValueError("el veredicto de la salida no se sigue de sus tramos")
        if recibo.get("sostiene") is not (veredicto in SOSTIENEN):
            raise ValueError("la bandera sostiene de la salida no se sigue de su veredicto")
        leido = str(tramos[0].get("digest_origen", ""))
        estado = _estado(esperado, leido)
        frontera = salida.get("frontera")
        if not isinstance(frontera, dict) or frontera.get("estado") != estado:
            raise ValueError("el estado de la frontera de salida no se sigue de los digests")
        if frontera.get("esperado") != esperado or frontera.get("leido") != leido:
            raise ValueError("la frontera de salida no nombra sus digests")
    no_soportadas, tramos_no_soportados = _hallazgos(ramas, etiquetas, esperado, salida)
    if datos.get("no_soportadas") != no_soportadas:
        raise ValueError("la lista de ramas no soportadas no se sigue de las fronteras")
    if datos.get("tramos_no_soportados") != tramos_no_soportados:
        raise ValueError("la lista de tramos no soportados no se sigue de las ramas")
    conservado = all(
        _estado(
            esperado,
            str((rama["recibo"].get("tramos") or [{}])[-1].get("digest_destino", "")),
        )
        == "cierra"
        for rama in ramas
    )
    if isinstance(salida, dict):
        conservado = conservado and _estado(
            esperado,
            str((salida["recibo"].get("tramos") or [{}])[0].get("digest_origen", "")),
        ) == "cierra"
    if datos.get("conservado") is not conservado:
        raise ValueError("la invariante declarada no se sigue de las fronteras")
    peor = "intacta"
    for rama in ramas:
        candidato = _veredicto_del_recibo(rama["recibo"])
        if _posicion(candidato) > _posicion(peor):
            peor = candidato
        estado = _estado(
            esperado,
            str((rama["recibo"].get("tramos") or [{}])[-1].get("digest_destino", "")),
        )
        if estado == "rota":
            peor = "frontera_rota" if _posicion("frontera_rota") > _posicion(peor) else peor
        elif estado == "sin_medir" and _posicion(peor) < _posicion("no_medida"):
            peor = "no_medida"
    if isinstance(salida, dict):
        candidato = _veredicto_del_recibo(salida["recibo"])
        if _posicion(candidato) > _posicion(peor):
            peor = candidato
        estado = _estado(
            esperado,
            str((salida["recibo"].get("tramos") or [{}])[0].get("digest_origen", "")),
        )
        if estado == "rota":
            peor = "frontera_rota" if _posicion("frontera_rota") > _posicion(peor) else peor
        elif estado == "sin_medir" and _posicion(peor) < _posicion("no_medida"):
            peor = "no_medida"
    if datos.get("veredicto") != peor:
        raise ValueError("el veredicto agregado no se sigue de las ramas y las fronteras")
    if datos.get("sostiene") is not (peor in SOSTIENEN and conservado):
        raise ValueError("la bandera sostiene del dag no se sigue de su veredicto")
    cuerpo = {clave: valor for clave, valor in datos.items() if clave not in ("digest_dag", "limite")}
    recalculado = _hashlib.sha256(_canonico(cuerpo).encode("utf-8")).hexdigest()
    if datos.get("digest_dag") != recalculado:
        raise ValueError("el digest del dag no se sigue de su cuerpo")
    lineas = [
        "dag | %s | %d ramas | %d cierran | %d no soportan | salida %s"
        % (
            nodo,
            len(ramas),
            sum(
                1
                for rama in ramas
                if _estado(
                    esperado,
                    str((rama["recibo"].get("tramos") or [{}])[-1].get("digest_destino", "")),
                )
                == "cierra"
            ),
            len(no_soportadas),
            salida["recibo"].get("destino") if isinstance(salida, dict) else "ninguna",
        ),
        "invariante | %s | digest consumidor %s"
        % ("conservada" if conservado else "no conservada", esperado[:12]),
    ]
    for rama, etiqueta in zip(ramas, etiquetas):
        recibo = rama["recibo"]
        leido = str((recibo.get("tramos") or [{}])[-1].get("digest_destino", ""))
        estado = _estado(esperado, leido)
        if estado != "cierra":
            lineas.append(
                "frontera | %s | %s | esperado %s | leido %s"
                % (etiqueta, estado, esperado[:12] or "vacio", leido[:12] or "vacio")
            )
    for hallazgo in tramos_no_soportados:
        lineas.append("no soportado | %s" % hallazgo)
    lineas.append("digest | %s" % datos["digest_dag"])
    lineas.append("-> %s" % peor)
    return lineas


def _insertar_src() -> None:
    src = _os.path.join(RAIZ, "src")
    if src not in _sys.path:
        _sys.path.insert(0, src)


def _pagina(rutas: Sequence[str]):
    _insertar_src()
    from protocol.types import ALGORITMO, Hash
    from protocol.ubicacion import EntradaDeclarada

    return tuple(
        EntradaDeclarada(
            ruta=ruta,
            h=Hash(ALGORITMO, _hashlib.sha256(ruta.encode("utf-8")).hexdigest()),
        )
        for ruta in rutas
    )


def _recibo(origen: str, destino: str, pagina, pagina_destino=None):
    _insertar_src()
    from protocol.composicion import Recibo, Tramo, VeredictoDeComposicion

    llegada = pagina if pagina_destino is None else pagina_destino
    return Recibo(
        tramos=(
            Tramo(
                origen=origen,
                destino=destino,
                veredicto=VeredictoDeComposicion.INTACTA,
                pagina_origen=tuple(pagina),
                pagina_destino=tuple(llegada),
            ),
        )
    )


def emitir() -> Dict[str, object]:
    """Construye el caso declarado y devuelve el documento del DAG."""

    _insertar_src()
    from protocol.composicion import a_dict_dag, componer_dag

    catalogo = _pagina(CATALOGO)
    parcial = _pagina(CATALOGO_PARCIAL)
    ramas = [
        _recibo("proveedor-centro", "conciliador", catalogo),
        _recibo("proveedor-norte", "conciliador", catalogo),
        # Su recibo es `intacta` por dentro: sus paginas coinciden entre si.
        # Lo que no coincide es lo que dejo con lo que el conciliador declaro.
        _recibo("proveedor-sur", "conciliador", parcial),
    ]
    salida = _recibo("conciliador", "cliente", catalogo)
    dag = componer_dag(ramas, "conciliador", catalogo, salida)
    return a_dict_dag(dag)


def _escribir(ruta: str, datos: Dict[str, object]) -> bytes:
    texto = _json.dumps(datos, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    with open(ruta, "wb") as flujo:
        flujo.write(texto.encode("utf-8"))
    return texto.encode("utf-8")


def _leer(ruta: str) -> Dict[str, object]:
    with open(ruta, "rb") as flujo:
        crudo = flujo.read()
    datos = _json.loads(crudo.decode("utf-8"))
    if not isinstance(datos, dict):
        raise ValueError("el documento no es un objeto")
    return datos


def main(argumentos: Sequence[str]) -> int:
    salida = SALIDA
    verificar = False
    comprobar = False
    i = 0
    while i < len(argumentos):
        token = argumentos[i]
        if token == "--salida":
            i += 1
            if i >= len(argumentos):
                _sys.stderr.write("falta el valor de --salida\n")
                return 2
            salida = argumentos[i]
        elif token == "--verificar":
            verificar = True
            if i + 1 < len(argumentos) and not argumentos[i + 1].startswith("-"):
                i += 1
                salida = argumentos[i]
        elif token == "--check":
            comprobar = True
        else:
            _sys.stderr.write("bandera desconocida: %s\n" % token)
            return 2
        i += 1
    if verificar:
        try:
            datos = _leer(salida)
            lineas = verificar_documento(datos)
        except (OSError, ValueError, KeyError, TypeError) as fallo:
            print("REFUTA | %s" % fallo)
            return 1
        for linea in lineas:
            print(linea)
        print("verifica | el documento se sigue de sus filas")
        return 0
    if comprobar:
        try:
            previo = _leer(salida)
        except (OSError, ValueError) as fallo:
            print("NO_MEDIDO | %s" % fallo)
            return 2
        actual = emitir()
        if previo != actual:
            print("REFUTA | el archivo no es el que el arbol produce")
            return 1
        for linea in verificar_documento(actual):
            print(linea)
        print("REPRODUCE | %s" % _os.path.basename(salida))
        return 0
    datos = emitir()
    texto = _escribir(salida, datos)
    for linea in verificar_documento(datos):
        print(linea)
    print("pagina | %s | %d bytes" % (salida, len(texto)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(tuple(_sys.argv[1:])))
