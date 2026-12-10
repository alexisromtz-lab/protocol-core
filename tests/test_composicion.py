"""test_composicion.py — el anillo 4: la cadena, y lo que la cadena no prueba.

Motor declarado de la corrida:

    python3 -B -m unittest discover -s tests

QUE MIDE. Que dos recibos verificados se puedan encadenar sin volver a hashear
el origen, y que la composicion **no invente un veredicto mejor que el peor de
sus tramos**. Un salto opaco en `B -> C` deja el recibo `A -> C` en `no_medida`
aunque `A -> B` haya cerrado perfecto: la comodidad de decir «intacta de punta a
punta» es justo el falso verde que este anillo existe para no producir.

EL ORDEN NO SE INVENTA. La tabla de degradacion es la de `UBICACION.md` §4, de
mejor a peor y sin reordenar: `intacta < reubicada < no_medida < intercambiada <
suplantada < divergente`. P-81 mide que el orden publicado y el que usa la
composicion son el mismo, para que la cadena no pueda degradar por una escala
que solo existe en este archivo.

LO QUE ESTE ARCHIVO ANADE A LA TESIS. El neutro no es «un salto que no hace
nada»: es un salto que no cambia la pagina **y que el empalme puede comprobar**
(P-80). Un `B -> B` sobre otra pagina no es identidad, es basura con forma de
neutro, y componerla rompe la frontera en vez de absorberla. Y la ausencia viaja
solo cuando la pagina que la prueba es la que llega (P-82): probada en `A` y
entregada en `C` sin que la pagina final sea la misma no es una prueba, es una
cita.

P-84 CIERRA LA AUTORREFERENCIA. El recibo lo escribe el generador y hasta aqui lo
leia el mismo repositorio. `examples/verificar_recibo_externo.py` reescribe el
formato, el digest y la tabla de degradacion **sin importar `protocol`**, y este
archivo comprueba que los dos coinciden sobre el mismo recibo. Si el formato
cambia en un solo lado, el desacuerdo es el hallazgo.

NO CUBIERTO (lista cerrada): que el nodo intermedio hiciera **bien** su trabajo
—el recibo certifica continuidad de bytes, no correccion de la transformacion—;
y el coste de recomponer cadenas largas, que no se mide aqui.
"""

from __future__ import annotations

import hashlib as _hashlib
import importlib.util as _importlib_util
import io as _io
import itertools as _itertools
import json as _json
import math as _math
import os as _os
import subprocess as _subprocess
import sys as _sys
import tempfile as _tempfile
import unittest as _unittest
from fractions import Fraction as _Fraction
from typing import Dict, List, Sequence, Tuple

_RAIZ = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_SRC = _os.path.join(_RAIZ, "src")
if _SRC not in _sys.path:
    _sys.path.insert(0, _SRC)

from protocol.ausencia import (  # noqa: E402
    VeredictoDeAusencia,
    consultar,
    consultar_prefijo,
    pagina_desde_manifiesto,
)
from protocol.composicion import (  # noqa: E402
    FORMATO_DAG,
    FORMATO_EXTERNO,
    FORMATO_RED,
    LIMITE_CG,
    LIMITE_DUALES,
    LIMITE_FUERTE,
    LIMITE_MALLA,
    LIMITE_RACIONAL,
    LIMITE_RADIO,
    LIMITE_RANGO2,
    RANGO,
    BrechaIntegralidad,
    CapacidadDeArista,
    CaudalDeRama,
    CertificadoMinimalidad,
    ConversionUnidad,
    CirugiaKirchhoff,
    CotasEspectralesGram,
    CotasPotenciaGram,
    CurvaturaRicciForman,
    DescomposicionMobius,
    DetalleCelda,
    DualidadMatrixTree,
    FormulaExplicitaIhara,
    GaussBonnet2D,
    LaplacianoFosterGlobal,
    EspectroGram,
    EmpaqueDeArista,
    EnergiaMalla,
    EstadoDeFrontera,
    EstabilidadBidireccional,
    EstabilidadCapacidadBalance,
    FlujoDeRed,
    FlujoTipado,
    GeometriaMalla,
    GramOrientado,
    HodgeCiclos,
    HodgeHelmholtz,
    ObjetivoDeAristas,
    OperadorHashimoto,
    PartidaTipada,
    PerturbacionBidireccional,
    PerturbacionCapacidadBalance,
    PerturbacionDeclarada,
    PonderacionDeVertice,
    ProyectorHodgeFoster,
    Recibo,
    RegimenMalla,
    ReparacionEntera,
    RestriccionCompartida,
    Tramo,
    VeredictoDeComposicion,
    ZetaEspectralLaplaciano,
    ZetaIharaBass,
    _acoplamientos_no_rectangulares,
    _adjunta_entera,
    _alcanzables_cg,
    _bosques_generadores_por_kirchhoff,
    _brecha_integralidad,
    _casco_entero,
    _certificado_compartido,
    _certificado_minimalidad,
    _cliques_de_acoplamiento,
    _costo_racional_l1,
    _cota_dual_cg,
    _cota_dual_entera,
    _cota_fuerte_cg,
    _cota_fuerte_rango2,
    _cotas_espectrales_de_gram,
    _cotas_potencia_gram,
    _curvatura_ricci_forman,
    _conteo_de_arboles_conexo,
    _congruencia_de_gram,
    _formula_explicita_ihara,
    _gauss_bonnet_2d,
    _geodesicas_primas_ihara,
    _ecuacion_funcional_ihara,
    _hodge_simplicial_2d,
    _energia_dirichlet_tellegen,
    _capacidad_corte_energia,
    _autonomia_cheeger_modular,
    _sensibilidad_energetica_enlace,
    _centralidad_informacion_red,
    _particion_autonomia_dual,
    _distribucion_contingencia_lodf,
    _metrica_biarmonica_red,
    _amortiguamiento_capacitivo_red,
    _contingencia_doble_woodbury,
    _curvatura_resistencia_devriendt,
    _momentos_espectrales_superiores,
    _metrica_resistencia_foster,
    _tiempos_impacto_kemeny,
    _sensibilidad_kirchhoff_braess,
    _atribucion_energia_kirchhoff,
    _impedancia_multiterminal,
    _cheeger_resistivo_corte,
    _participacion_biarmonica,
    _divergencia_foster_kirchhoff,
    _dualidad_platonicas,
    _arboles_generadores_kirchhoff,
    _invariantes_vieta_espectrales,
    _dualidad_resistiva_planar,
    _impedancia_transferencia_kirchhoff,
    _momentos_newton_girard,
    _euler_resistivo_platonicos,
    _tellegen_ortogonal_ciclo_corte,
    _cota_kirchhoff_conectividad,
    _wiener_kirchhoff_platonicos,
    _shapley_resistivo_foster,
    _sandwich_sturm_conectividad,
    _flujo_thomson_platonicos,
    _kemeny_hitting_commute,
    _sturm_normalizado_cheeger,
    _kemeny_hitting_platonicos,
    _rayleigh_arboles_generadores,
    _tetali_biarmonico,
    _distancia_regular_platonicos,
    _kirchhoff_menor_forests,
    _energia_dirichlet_armonicas,
    _arboles_generadores_platonicos,
    _reduccion_kron_schur,
    _foster_ciclos_ortogonalidad,
    _antipodal_espectral_platonicos,
    _ley_triangulo_kron_arboles,
    _dirichlet_neumann_rayleigh,
    _polinomio_bosques_platonicos,
    _seccion_canonica_kron,
    _testigos_fibra_kron,
    _rango_jacobiano_kron,
    _energia_armonica_schur,
    _curvatura_hiperdual_kron,
    _balance_grados_libertad_kron,
    _identificabilidad_aristas_kron,
    _monotonicidad_rayleigh_schur,
    _espectro_steklov_frontera,
    _certificado_sturm_steklov,
    _matroide_circuitos_kron,
    _invariancia_pesos_primos,
    _anatomia_degeneracion_rref,
    _ley_exacta_ydelta_parametrica,
    _cota_cheeger_steklov,
    _ley_veronese_schur,
    _medir_veronese_schur,
    _corredor_total,
    _cadena_sturm,
    _contar_raices_abiertas,
    _podar_polinomio,
    _HiperDualKron,
    _pseudo_de_la_red,
    _cuadrado_de_la_pseudo,
    _distancia_biarmonica_cuadrada,
    _operador_hashimoto,
    _contraer_arista,
    _cirugia_kirchhoff,
    _componentes_del_nervio,
    _determinante_entero,
    _dualidad_matrix_tree,
    _inversa_racional,
    _laplaciano_foster_global,
    _pseudoinversa_laplaciana,
    _zeta_espectral_laplaciano,
    _zeta_ihara_bass,
    _criterio_de_acoplamiento,
    _defecto_de_frontera,
    _defecto_ternario,
    _descomposicion_mobius_de_corte,
    _dimension_racional,
    _distancia_a_reticulo,
    _energia_de_malla,
    _espectro_de_gram,
    _factible_racional,
    _farkas_extendido,
    _geometria_de_malla,
    _gram_orientado,
    _hodge_de_ciclos,
    _hodge_helmholtz,
    _homologia_del_nervio,
    _incidencia_nodo_arista,
    _incidencia_orientada_de_ciclos,
    _margen_entero_minimo,
    _matriz_unimodular_de_gauge,
    _matriz_incidencia_1,
    _matriz_por_vector,
    _laplaciano_nodal,
    _mejor_cota_dual_cg,
    _mejor_cota_fuerte_cg,
    _mejor_cota_fuerte_rango2,
    _mobius_de_defectos,
    _polinomio_caracteristico,
    _primer_punto_entero,
    _proyector_hodge_foster,
    _radio_bidireccional,
    _radio_capacidad_balance,
    _radio_estabilidad,
    _rango_cg_minimal,
    _rango_modulo,
    _regimen_de_malla,
    _reparacion_entera,
    _reparacion_entera_dict,
    _resolver_exacto,
    _smith_normal_form,
    _soporte_de_mobius,
    _techo_raiz_entera,
    _testigo_reticulo_acoplado,
    _valuacion_2,
    a_dict,
    a_dict_dag,
    a_dict_red,
    componer,
    componer_dag,
    componer_desde_externos,
    componer_red_dag,
    desde_dict,
    desde_dict_dag,
    desde_dict_red,
    identidad,
    procedencia_de_externos,
)
from protocol.types import ContratoViolado  # noqa: E402
from protocol.ubicacion import leer_manifiesto  # noqa: E402

_V = VeredictoDeComposicion
_EXTERNO = _os.path.join(_RAIZ, "examples", "verificar_recibo_externo.py")


def _pagina(*rutas: str):
    texto = "".join("%s  %s\n" % (("%x" % (i + 1)) * 64, ruta) for i, ruta in enumerate(rutas))
    return pagina_desde_manifiesto(leer_manifiesto(texto))


def _otra_pagina(*rutas: str):
    texto = "".join("%s  %s\n" % (("%x" % (i + 9)) * 64, ruta) for i, ruta in enumerate(rutas))
    return pagina_desde_manifiesto(leer_manifiesto(texto))


def _salto(
    origen: str,
    destino: str,
    pagina_origen,
    pagina_destino=None,
    veredicto: VeredictoDeComposicion = _V.INTACTA,
    testigos: Sequence[object] = (),
) -> Recibo:
    destino_filas = pagina_destino if pagina_destino is not None else pagina_origen
    return Recibo(
        tramos=(
            Tramo(
                origen=origen,
                destino=destino,
                veredicto=veredicto,
                pagina_origen=pagina_origen.filas if pagina_origen is not None else (),
                pagina_destino=destino_filas.filas if destino_filas is not None else (),
                testigos=tuple(testigos),
            ),
        )
    )


class TestOrdenDeLaComposicion(_unittest.TestCase):
    def test_p79a_el_orden_de_la_composicion_es_el_de_ubicacion(self) -> None:
        """Una sola escala. Dos escalas divergen en cuanto alguien toque una."""

        self.assertEqual(
            [v.value for v in RANGO[:6]],
            ["intacta", "reubicada", "no_medida", "intercambiada", "suplantada", "divergente"],
        )
        self.assertEqual(RANGO[-1].value, "frontera_rota")

    def test_p79b_frontera_rota_es_peor_que_cualquier_tramo(self) -> None:
        """Un empalme roto invalida la cadena, no un tramo: va por encima."""

        self.assertGreater(RANGO.index(_V.FRONTERA_ROTA), RANGO.index(_V.DIVERGENTE))


class TestPropagacionSinFalsoVerde(_unittest.TestCase):
    def test_p79c_un_tramo_opaco_deja_la_cadena_en_no_medida(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        izquierda = _salto("A", "B", pagina)
        derecha = _salto("B", "C", pagina, veredicto=_V.NO_MEDIDA)
        compuesto = componer(izquierda, derecha)
        self.assertIs(compuesto.veredicto, _V.NO_MEDIDA)
        self.assertFalse(compuesto.sostiene)
        self.assertIsNotNone(compuesto.tramo_degradado)
        self.assertEqual(
            (compuesto.tramo_degradado.origen, compuesto.tramo_degradado.destino), ("B", "C")
        )

    def test_p79d_el_peor_estado_gana_y_se_nombra_el_tramo_que_lo_produjo(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        compuesto = componer(
            componer(
                _salto("A", "B", pagina),
                _salto("B", "C", pagina, veredicto=_V.REUBICADA),
            ),
            _salto("C", "D", pagina, veredicto=_V.DIVERGENTE),
        )
        self.assertIs(compuesto.veredicto, _V.DIVERGENTE)
        self.assertEqual(
            (compuesto.tramo_degradado.origen, compuesto.tramo_degradado.destino), ("C", "D")
        )
        self.assertFalse(compuesto.sostiene)

    def test_p79e_el_empalme_que_no_cierra_rompe_la_cadena_y_viaja(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        otra = _otra_pagina("a.tsv", "b.tsv")
        izquierda = _salto("A", "B", pagina)
        derecha = _salto("B", "C", otra)
        compuesto = componer(izquierda, derecha)
        self.assertIs(compuesto.veredicto, _V.FRONTERA_ROTA)
        self.assertIsNotNone(compuesto.frontera)
        esperado, leido = compuesto.frontera
        self.assertEqual(esperado, pagina.digest)
        self.assertEqual(leido, otra.digest)
        # La cadena larga no cura el empalme: lo conserva.
        tercera = componer(compuesto, _salto("C", "D", otra))
        self.assertIs(tercera.veredicto, _V.FRONTERA_ROTA)
        self.assertEqual(tercera.frontera, compuesto.frontera)

    def test_p79f_una_frontera_sin_paginas_es_no_medida_y_no_intacta(self) -> None:
        """El tercer caso: no cerro ni se rompio. Nadie miro."""

        pagina = _pagina("a.tsv", "b.tsv")
        opaco = Recibo(tramos=(Tramo(origen="B", destino="C", veredicto=_V.NO_MEDIDA),))
        compuesto = componer(_salto("A", "B", pagina), opaco)
        self.assertIs(compuesto.veredicto, _V.NO_MEDIDA)
        self.assertTrue(compuesto.frontera_vacua)
        self.assertIsNone(compuesto.frontera)
        self.assertFalse(compuesto.sostiene)


class TestNeutro(_unittest.TestCase):
    def test_p80a_la_identidad_se_absorbe_por_los_dos_lados(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        salto = _salto("A", "B", pagina)
        neutro_derecha = identidad("B", pagina.filas)
        neutro_izquierda = identidad("A", pagina.filas)
        por_derecha = componer(salto, neutro_derecha)
        por_izquierda = componer(neutro_izquierda, salto)
        for compuesto in (por_derecha, por_izquierda):
            self.assertEqual(compuesto.tramos, salto.tramos)
            self.assertEqual(compuesto.cadena(), salto.cadena())
            self.assertIs(compuesto.veredicto, _V.INTACTA)
        # El neutro repetido tampoco deja residuo.
        self.assertEqual(componer(componer(salto, neutro_derecha), neutro_derecha).tramos, salto.tramos)

    def test_p80b_un_neutro_sobre_otra_pagina_no_es_neutro(self) -> None:
        """La basura con forma de neutro: se rechaza al construirla, no al usarla."""

        pagina = _pagina("a.tsv", "b.tsv")
        otra = _otra_pagina("a.tsv", "b.tsv")
        with self.assertRaises(ContratoViolado):
            Tramo(
                origen="B",
                destino="B",
                veredicto=_V.INTACTA,
                pagina_origen=pagina.filas,
                pagina_destino=otra.filas,
            )

    def test_p80c_un_salto_B_a_B_que_no_mira_no_se_absorbe(self) -> None:
        """`no_medida` no es el neutro: es un salto que no miro, y se conserva."""

        pagina = _pagina("a.tsv", "b.tsv")
        opaco = Recibo(tramos=(Tramo(origen="B", destino="B", veredicto=_V.NO_MEDIDA),))
        salto = _salto("A", "B", pagina)
        compuesto = componer(salto, opaco)
        self.assertEqual(len(compuesto.tramos), 2)
        self.assertIs(compuesto.veredicto, _V.NO_MEDIDA)


class TestAsociatividad(_unittest.TestCase):
    def test_p81_agrupar_da_igual_veredicto_cadena_y_tramo_degradado(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        r_ab = _salto("A", "B", pagina)
        r_bc = _salto("B", "C", pagina, veredicto=_V.REUBICADA)
        r_cd = _salto("C", "D", pagina, veredicto=_V.NO_MEDIDA)
        izquierda = componer(componer(r_ab, r_bc), r_cd)
        derecha = componer(r_ab, componer(r_bc, r_cd))
        self.assertIs(izquierda.veredicto, derecha.veredicto)
        self.assertEqual(izquierda.cadena(), derecha.cadena())
        self.assertEqual(
            (izquierda.tramo_degradado.origen, izquierda.tramo_degradado.destino),
            (derecha.tramo_degradado.origen, derecha.tramo_degradado.destino),
        )
        self.assertEqual(len(izquierda.tramos), 3)


class TestAusenciaEnTransito(_unittest.TestCase):
    def test_p82a_el_testigo_viaja_cuando_la_pagina_que_llega_es_la_que_lo_prueba(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv", "c.tsv")
        testigo = consultar(pagina, "bb.tsv")
        self.assertIs(testigo.estado, VeredictoDeAusencia.AUSENTE)
        compuesto = componer(
            _salto("A", "B", pagina, testigos=(testigo,)),
            _salto("B", "C", pagina, veredicto=_V.REUBICADA),
        )
        vigentes = compuesto.ausencias_vigentes()
        self.assertEqual([t.consulta for t in vigentes], ["bb.tsv"])
        # No se rehizo: es el mismo testigo, con el mismo digest de pagina.
        self.assertEqual(vigentes[0].digest_pagina, testigo.digest_pagina)
        self.assertEqual(compuesto.ausencias_historicas(), ())

    def test_p82b_si_la_pagina_cambia_la_ausencia_es_historica_no_vigente(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv", "c.tsv")
        otra = _otra_pagina("a.tsv", "b.tsv", "c.tsv")
        testigo = consultar(pagina, "bb.tsv")
        compuesto = componer(_salto("A", "B", pagina, testigos=(testigo,)), _salto("B", "C", otra))
        self.assertIs(compuesto.veredicto, _V.FRONTERA_ROTA)
        self.assertEqual(compuesto.ausencias_vigentes(), ())
        self.assertEqual([t.consulta for t in compuesto.ausencias_historicas()], ["bb.tsv"])

    def test_p82f_una_cadena_rota_no_hereda_la_ausencia_ni_con_la_misma_pagina(self) -> None:
        """La pagina final puede ser la que prueba el testigo y el camino no existir.

        A entrega `d`, B firma `d`, y C lee **otra** pagina que resulta tener el
        mismo digest que la de A porque C releyo el origen: el testigo encaja y la
        cadena no une los extremos. Publicarlo como vigente seria concluir
        «la ausencia viajo de A a C» de dos hechos que no lo dicen.
        """

        pagina = _pagina("a.tsv", "b.tsv", "c.tsv")
        otra = _otra_pagina("a.tsv", "b.tsv", "c.tsv")
        testigo = consultar(pagina, "bb.tsv")
        compuesto = componer(
            _salto("A", "B", pagina, testigos=(testigo,)),
            _salto("B", "C", otra, pagina),
        )
        self.assertIs(compuesto.veredicto, _V.FRONTERA_ROTA)
        self.assertEqual(compuesto.digest_destino, testigo.digest_pagina)
        self.assertEqual(compuesto.ausencias_vigentes(), ())
        self.assertEqual([t.consulta for t in compuesto.ausencias_sin_transito()], ["bb.tsv"])
        self.assertTrue(any("ausencia sin transito" in l for l in compuesto.lineas()))

    def test_p82c_el_json_no_puede_meter_un_testigo_de_una_pagina_ajena(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv", "c.tsv")
        testigo = consultar(pagina, "bb.tsv")
        datos = a_dict(_salto("A", "B", pagina, testigos=(testigo,)))
        datos["tramos"][0]["testigos"][0]["digest_pagina"] = _otra_pagina("a.tsv").digest
        with self.assertRaises(ContratoViolado):
            desde_dict(datos)

    def test_p82d_el_json_que_miente_sobre_su_digest_no_se_lee(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        datos = a_dict(_salto("A", "B", pagina))
        datos["tramos"][0]["digest_destino"] = "0" * 64
        with self.assertRaises(ContratoViolado):
            desde_dict(datos)

    def test_p82e_el_json_ida_y_vuelta_conserva_vigencia_y_veredicto(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv", "c.tsv")
        testigo = consultar(pagina, "bb.tsv")
        compuesto = componer(
            _salto("A", "B", pagina, testigos=(testigo,)),
            _salto("B", "C", pagina, veredicto=_V.REUBICADA),
        )
        ida = a_dict(compuesto)
        vuelta = desde_dict(_json.loads(_json.dumps(ida)))
        self.assertIs(vuelta.veredicto, compuesto.veredicto)
        self.assertEqual(vuelta.cadena(), compuesto.cadena())
        self.assertEqual([t.consulta for t in vuelta.ausencias_vigentes()], ["bb.tsv"])


def _verificador(*argumentos: str) -> Tuple[int, str]:
    corrida = _subprocess.run(
        [_sys.executable, "-B", _EXTERNO, *argumentos],
        cwd=_RAIZ,
        stdout=_subprocess.PIPE,
        stderr=_subprocess.STDOUT,
        text=True,
    )
    return corrida.returncode, corrida.stdout


class TestVerificadorExterno(_unittest.TestCase):
    def _recibo(self, directorio: str) -> Tuple[str, str]:
        pagina = _pagina("cita-09.tsv", "cita-10.tsv", "cita-11.tsv")
        testigo = consultar(pagina, "cita-09x.tsv")
        compuesto = componer(
            _salto("A", "B", pagina, testigos=(testigo,)),
            _salto("B", "C", pagina, veredicto=_V.REUBICADA),
        )
        ruta = _os.path.join(directorio, "recibo.json")
        with _io.open(ruta, "w", encoding="utf-8") as flujo:
            _json.dump(a_dict(compuesto), flujo)
        manifiesto = _os.path.join(directorio, "SHA256SUMS")
        with _io.open(manifiesto, "w", encoding="utf-8") as flujo:
            flujo.write("".join("%s  %s\n" % (f.h.digest, f.ruta) for f in pagina.filas))
        return ruta, manifiesto

    def test_p84a_el_tercero_cierra_sin_llamar_al_generador(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            ruta, manifiesto = self._recibo(directorio)
            codigo, salida = _verificador(
                "--recibo", ruta, "--manifiesto", manifiesto, "--ausente", "cita-09x.tsv"
            )
            self.assertEqual(codigo, 0, salida)
            self.assertIn("intervalo | cita-09.tsv < cita-09x.tsv < cita-10.tsv", salida)
            self.assertIn("manifiesto | 3 filas", salida)

    def test_p84b_un_digest_alterado_no_cierra(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            ruta, _ = self._recibo(directorio)
            with _io.open(ruta, encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            datos["tramos"][1]["digest_destino"] = "0" * 64
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                _json.dump(datos, flujo)
            codigo, salida = _verificador("--recibo", ruta)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("alterado", salida)

    def test_p84c_unos_vecinos_alterados_no_cierran(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            ruta, _ = self._recibo(directorio)
            with _io.open(ruta, encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            datos["tramos"][0]["testigos"][0]["siguiente"] = "cita-11.tsv"
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                _json.dump(datos, flujo)
            codigo, salida = _verificador("--recibo", ruta)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("vecinos alterados", salida)

    def test_p84d_el_verificador_no_importa_el_generador(self) -> None:
        """Si importara `protocol`, coincidir no probaria nada."""

        with _io.open(_EXTERNO, encoding="utf-8") as flujo:
            fuente = flujo.read()
        for prohibido in ("import protocol", "from protocol"):
            self.assertNotIn(prohibido, fuente)

    def test_p84e_las_dos_tablas_declaradas_coinciden(self) -> None:
        especificacion = _importlib_util.spec_from_file_location("_externo", _EXTERNO)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)  # type: ignore[union-attr]
        self.assertEqual(tuple(modulo.RANGO), tuple(v.value for v in RANGO))
        self.assertEqual(modulo.FORMATO_CANONICO, "%s  %s\n")

    def test_p84f_el_verificador_degrada_igual_que_el_modulo(self) -> None:
        pagina = _pagina("cita-09.tsv", "cita-10.tsv")
        compuesto = componer(
            _salto("A", "B", pagina),
            componer(
                Recibo(tramos=(Tramo(origen="B", destino="C", veredicto=_V.NO_MEDIDA),)),
                _salto("C", "D", pagina),
            ),
        )
        with _tempfile.TemporaryDirectory() as directorio:
            ruta = _os.path.join(directorio, "recibo.json")
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                _json.dump(a_dict(compuesto), flujo)
            codigo, salida = _verificador("--recibo", ruta)
        self.assertEqual(codigo, 0, salida)
        self.assertIn("veredicto | %s |" % compuesto.veredicto.value, salida)
        self.assertIn("sostiene no", salida)

    # --- P-84g..P-84j · la autoria del tramo antes de firmar -----------------

    def _forja(self, directorio: str) -> str:
        """Tres paginas inventadas en dos tramos: la forja que la firma no arregla.

        Los digests de fila son numeros que el falsificador elige; el digest de
        pagina se **recalcula** de ellos, de modo que la cadena es coherente
        consigo misma y no toca ningun objeto real. Es el sujeto de P-84g: cierra
        sin prueba y la unica pregunta honesta es que la ata a algo de fuera.
        """

        def pagina(prefijo: str) -> List[Tuple[str, str]]:
            return [("%s-a.tsv" % prefijo, "1" * 64), ("%s-b.tsv" % prefijo, "2" * 64)]

        def digest_de(filas: Sequence[Tuple[str, str]]) -> str:
            texto = "".join("%s  %s\n" % (d, r) for r, d in filas)
            return _hashlib.sha256(texto.encode()).hexdigest()

        def filas_json(filas: Sequence[Tuple[str, str]]) -> List[Dict[str, str]]:
            return [{"ruta": r, "digest": d, "motivo": ""} for r, d in filas]

        enero, febrero, marzo = (
            pagina("acta-enero"),
            pagina("acta-febrero"),
            pagina("acta-marzo"),
        )
        d = {k: digest_de(v) for k, v in (("e", enero), ("f", febrero), ("m", marzo))}
        datos = {
            "formato": "recibo-de-composicion/1",
            "origen": "A",
            "destino": "C",
            "veredicto": "intacta",
            "sostiene": True,
            "frontera": None,
            "frontera_vacua": False,
            "tramos": [
                {
                    "origen": "A",
                    "destino": "B",
                    "veredicto": "intacta",
                    "digest_origen": d["e"],
                    "digest_destino": d["f"],
                    "pagina_origen": filas_json(enero),
                    "pagina_destino": filas_json(febrero),
                    "testigos": [],
                },
                {
                    "origen": "B",
                    "destino": "C",
                    "veredicto": "intacta",
                    "digest_origen": d["f"],
                    "digest_destino": d["m"],
                    "pagina_origen": filas_json(febrero),
                    "pagina_destino": filas_json(marzo),
                    "testigos": [],
                },
            ],
        }
        ruta = _os.path.join(directorio, "forja.json")
        with _io.open(ruta, "w", encoding="utf-8") as flujo:
            _json.dump(datos, flujo)
        return ruta

    def test_p84g_la_forja_cierra_sin_regla_y_cae_cuando_se_le_exige(self) -> None:
        """P-84g · una cadena de paginas inventadas cierra sola; con `--exigir-regla` no.

        El eje es el mismo recibo medido dos veces: sin la exigencia prueba
        continuidad consigo misma (RC 0), y con ella ningun salto se ata a una
        regla declarada fuera (RC 1). Esa diferencia es toda la autoria, y es la
        que Ed25519 no aportaria: firmar una cadena que no ata sus tramos solo
        autentica quien la fabrico.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            ruta = self._forja(directorio)
            holgado, salida = _verificador("--recibo", ruta)
            self.assertEqual(holgado, 0, salida)
            exigido, salida = _verificador("--recibo", ruta, "--exigir-regla")
            self.assertEqual(exigido, 1, salida)
            self.assertIn("REGLA_NO_DECLARADA", salida)

    def test_p84h_la_regla_declarada_se_coteja_contra_el_artefacto(self) -> None:
        """P-84h · un `/2` ata cada tramo a la regla que el tercero tiene delante.

        Un `sha256_regla` que no se puede cotejar es otro numero que se cree a si
        mismo. La regla buena cierra; la que no coincide con el archivo se acusa.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            ruta = self._forja(directorio)
            with _io.open(ruta, encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            buena = _os.path.join(directorio, "regla-ab.txt")
            otra = _os.path.join(directorio, "regla-otra.txt")
            with _io.open(buena, "w", encoding="utf-8") as flujo:
                flujo.write("de enero a febrero sin perder una fila\n")
            with _io.open(otra, "w", encoding="utf-8") as flujo:
                flujo.write("otra cosa\n")
            with _io.open(buena, "rb") as flujo:
                digest_buena = _hashlib.sha256(flujo.read()).hexdigest()
            datos["formato"] = "recibo-de-composicion/2"
            for tramo in datos["tramos"]:
                tramo["sha256_regla"] = digest_buena
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                _json.dump(datos, flujo)
            codigo, salida = _verificador("--recibo", ruta, "--regla", buena, "--regla", buena)
            self.assertEqual(codigo, 0, salida)
            self.assertIn("ata la transformacion", salida)
            codigo, salida = _verificador("--recibo", ruta, "--regla", buena, "--regla", otra)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("REGLA_NO_COINCIDE", salida)

    def test_p84i_un_formato_dos_sin_regla_no_se_reconstruye(self) -> None:
        """P-84i · el formato `/2` exige la regla en **cada** tramo, o no es `/2`."""

        pagina = _pagina("a.tsv", "b.tsv")
        datos = a_dict(_salto("A", "B", pagina))
        datos["formato"] = "recibo-de-composicion/2"
        with self.assertRaises(ContratoViolado):
            desde_dict(datos)

    def test_p84j_una_regla_ida_y_vuelta_sobrevive(self) -> None:
        """P-84j · declarar la regla sube el recibo a `/2`, y el viaje la conserva."""

        pagina = _pagina("a.tsv", "b.tsv")
        regla = "9" * 64
        tramo = Tramo(
            origen="A",
            destino="B",
            veredicto=_V.INTACTA,
            pagina_origen=pagina.filas,
            pagina_destino=pagina.filas,
            sha256_regla=regla,
        )
        datos = a_dict(Recibo(tramos=(tramo,)))
        self.assertEqual(datos["formato"], "recibo-de-composicion/2")
        vuelta = desde_dict(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.tramos[0].sha256_regla, regla)


class TestPreguntaNegativaDelTercero(_unittest.TestCase):
    """P-114f/g · la pregunta negativa decide el codigo, no solo la linea.

    El bloque de `--ausente` imprimia el veredicto y no tocaba los fallos, de modo
    que un `presente` —la respuesta contraria a la que se pidio— salia con RC 0.
    Medido el 2026-11-25: la compuerta de exclusion cerraba justo cuando la ruta
    viaja. Un verde en la direccion peligrosa no es un defecto de formato.
    """

    def _recibo(self, directorio: str) -> str:
        pagina = _pagina("cita-09.tsv", "cita-10.tsv", "cita-11.tsv")
        compuesto = componer(_salto("A", "B", pagina), _salto("B", "C", pagina))
        ruta = _os.path.join(directorio, "recibo.json")
        with _io.open(ruta, "w", encoding="utf-8") as flujo:
            _json.dump(a_dict(compuesto), flujo)
        return ruta

    def test_p114f_una_ruta_presente_no_cierra(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            ruta = self._recibo(directorio)
            codigo, salida = _verificador("--recibo", ruta, "--ausente", "cita-10.tsv")
            self.assertEqual(codigo, 1, salida)
            self.assertIn("ausencia | cita-10.tsv | presente", salida)

    def test_p114g_el_prefijo_decide_el_conjunto(self) -> None:
        with _tempfile.TemporaryDirectory() as directorio:
            ruta = self._recibo(directorio)
            cuelga, salida = _verificador("--recibo", ruta, "--ausente-prefijo", "cita-")
            self.assertEqual(cuelga, 1, salida)
            self.assertIn("prefijo | cita- | presente | cita-09.tsv cuelga del prefijo", salida)
            libre, salida = _verificador("--recibo", ruta, "--ausente-prefijo", "otra/")
            self.assertEqual(libre, 0, salida)
            self.assertIn("prefijo | otra/ | ausente", salida)
            self.assertIn("cota | cita-11.tsv < otra/ < None", salida)

    def test_p114h_el_acto_y_el_nucleo_contestan_lo_mismo(self) -> None:
        # El acto reescribe la busqueda; si diverge, el desacuerdo es el hallazgo.
        especificacion = _importlib_util.spec_from_file_location("_externo", _EXTERNO)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)  # type: ignore[union-attr]
        pagina = _pagina("node_modules", "node_modules.bak", "src/app.py", "src/lib.py")
        filas = [(f.ruta, f.h.digest, "") for f in pagina.filas]
        for prefijo in ("node_modules/", "node_modules", "src/", "src/lib.py", "a", "zzz/"):
            with self.subTest(prefijo=prefijo):
                self.assertEqual(
                    consultar_prefijo(pagina, prefijo).estado.value,
                    modulo._prefijo(filas, prefijo)["estado"],
                )

    def test_p114i_sin_medir_no_es_refutar(self) -> None:
        # No poder medir gasta un numero propio: 3, no 1 y no 0.
        especificacion = _importlib_util.spec_from_file_location("_externo", _EXTERNO)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)  # type: ignore[union-attr]
        recibo = modulo._demo()
        recibo["tramos"][0]["testigos"] = []
        recibo["tramos"][0]["pagina_destino"][0]["motivo"] = "redactada"
        codigo, lineas, _ = modulo.verificar(recibo, None, None, prefijo="node_modules/")
        self.assertEqual(codigo, 3)
        self.assertIn("prefijo | node_modules/ | no_medida", "\n".join(lineas))


def _acto(ruta: str, *argumentos: str, cwd: str, limpio: bool = False) -> Tuple[int, str]:
    """Corre un script como lo correria un tercero: fuera del arbol y, si se pide, sin entorno."""

    corrida = _subprocess.run(
        [_sys.executable, "-B", ruta, *argumentos],
        cwd=cwd,
        env={} if limpio else None,
        stdout=_subprocess.PIPE,
        stderr=_subprocess.STDOUT,
        text=True,
    )
    return corrida.returncode, corrida.stdout


_EMISOR = _os.path.join(_RAIZ, "examples", "emitir_recibo.py")
_FIRMADOR = _os.path.join(_RAIZ, "examples", "firmar_recibo.py")
_SEMILLA = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"


class TestEmisorDeRecibo(_unittest.TestCase):
    """P-112 · el acto del emisor: el pliegue de `componer` expuesto como CLI.

    QUE MIDE. Que un cliente pueda emitir **su** recibo `/2` sin escribir codigo:
    dos paginas por tramo, una regla por salto, y `componer` midiendo cada
    frontera. Con una pagina por nodo la frontera cerraba por construccion y el
    acto solo sabria decir «cierra»; con dos, la frontera que no cierra es
    expresable, y por eso P-112b es el falsador que sostiene a P-112a.
    """

    def _agendas(self, directorio: str) -> None:
        """Tres paginas y dos reglas: `A -> B -> C` conservando `B` entre ambos saltos."""

        def fila(ruta: str) -> str:
            return "%s  %s\n" % (_hashlib.sha256(ruta.encode()).hexdigest(), ruta)

        for nombre, rutas in (
            ("A", ("cita-09.tsv", "cita-10.tsv")),
            ("B", ("cita-10.tsv", "cita-11.tsv")),
            ("C", ("cita-11.tsv", "cita-12.tsv")),
        ):
            with _io.open(_os.path.join(directorio, "agenda-%s.txt" % nombre), "w", encoding="utf-8") as flujo:
                flujo.write("".join(fila(r) for r in rutas))
        for nombre, texto in (
            ("regla-AB.txt", "de A a B sin perder una fila\n"),
            ("regla-BC.txt", "de B a C sin ganar una fila\n"),
        ):
            with _io.open(_os.path.join(directorio, nombre), "w", encoding="utf-8") as flujo:
                flujo.write(texto)

    def _emitir(self, directorio: str, *extra: str, salida: str = "recibo.json") -> Tuple[int, str]:
        return _acto(
            _EMISOR,
            "--tramo",
            "A=B",
            "--paginas",
            "agenda-A.txt,agenda-B.txt",
            "--tramo",
            "B=C",
            "--paginas",
            "agenda-B.txt,agenda-C.txt",
            "--regla",
            "regla-AB.txt",
            "--regla",
            "regla-BC.txt",
            *extra,
            "--salida",
            salida,
            cwd=directorio,
            limpio=True,
        )

    def test_p112a_el_emisor_pliega_y_el_tercero_cierra_sin_arbol(self) -> None:
        """El emisor y el auditor corren desde un directorio ajeno, sin entorno."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(directorio)
            self.assertEqual(codigo, 0, salida)
            self.assertIn("recibo | recibo-de-composicion/2 | A -> C | 2 tramos", salida)
            self.assertIn("frontera | cierra", salida)
            with _io.open(_os.path.join(directorio, "recibo.json"), encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            self.assertIsNone(datos["frontera"])
            self.assertTrue(datos["sostiene"])
            veredicto, salida = _acto(
                _EXTERNO,
                "--recibo",
                "recibo.json",
                "--regla",
                "regla-AB.txt",
                "--regla",
                "regla-BC.txt",
                cwd=directorio,
                limpio=True,
            )
            self.assertEqual(veredicto, 0, salida)
            self.assertIn("-> cierra", salida)

    def test_p112b_una_frontera_que_no_cierra_se_declara_y_no_pasa(self) -> None:
        """`B` cambia entre los dos saltos: el acto lo emite, lo declara y el tercero lo rechaza.

        Emitir con RC 1 y no escribir nada dejaria al cliente sin el hallazgo; el
        defecto viaja **en el archivo**, que es lo que el tercero puede leer.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            with _io.open(_os.path.join(directorio, "agenda-B2.txt"), "w", encoding="utf-8") as flujo:
                for ruta in ("cita-10.tsv", "cita-11.tsv", "cita-99.tsv"):
                    flujo.write("%s  %s\n" % (_hashlib.sha256(ruta.encode()).hexdigest(), ruta))
            codigo, salida = _acto(
                _EMISOR,
                "--tramo", "A=B", "--paginas", "agenda-A.txt,agenda-B.txt",
                "--tramo", "B=C", "--paginas", "agenda-B2.txt,agenda-C.txt",
                "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
                "--salida", "roto.json",
                cwd=directorio,
                limpio=True,
            )
            self.assertEqual(codigo, 1, salida)
            self.assertIn("frontera | ROTA", salida)
            with _io.open(_os.path.join(directorio, "roto.json"), encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            self.assertIsNotNone(datos["frontera"])
            self.assertFalse(datos["sostiene"])
            veredicto, salida = _acto(
                _EXTERNO, "--recibo", "roto.json", "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
                cwd=directorio, limpio=True,
            )
            self.assertEqual(veredicto, 1, salida)
            self.assertIn("frontera | rota", salida)

    def test_p112c_un_byte_en_la_regla_rompe_el_atajo(self) -> None:
        """La regla es lo unico que el emisor declara: si cambia, el tercero lo ve."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(directorio)
            self.assertEqual(codigo, 0, salida)
            with _io.open(_os.path.join(directorio, "regla-BC.txt"), "a", encoding="utf-8") as flujo:
                flujo.write("x")
            veredicto, salida = _acto(
                _EXTERNO, "--recibo", "recibo.json",
                "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
                cwd=directorio, limpio=True,
            )
            self.assertEqual(veredicto, 1, salida)
            self.assertIn("REGLA_NO_COINCIDE", salida)

    def test_p112d_un_nibble_en_la_firma_refuta(self) -> None:
        """Firmar anade autoria; un bit cambiado en la firma no la conserva."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            with _io.open(_os.path.join(directorio, "semilla.txt"), "w", encoding="utf-8") as flujo:
                flujo.write(_SEMILLA + "\n")
            codigo, salida = self._emitir(directorio)
            self.assertEqual(codigo, 0, salida)
            codigo, salida = _acto(
                _FIRMADOR, "--recibo", "recibo.json", "--semilla", "semilla.txt",
                "--firma-salida", "R.firma", "--clave-salida", "R.pub",
                cwd=directorio, limpio=True,
            )
            self.assertEqual(codigo, 0, salida)
            argumentos = (
                "--recibo", "recibo.json", "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
                "--clave", "R.pub",
            )
            bueno, salida = _acto(
                _EXTERNO, *argumentos, "--firma", "R.firma", cwd=directorio, limpio=True
            )
            self.assertEqual(bueno, 0, salida)
            self.assertIn("firma | valida", salida)
            firma = _os.path.join(directorio, "R.firma")
            with _io.open(firma, encoding="utf-8") as flujo:
                hexa = flujo.read().strip()
            medio = len(hexa) // 2
            cambiado = "0" if hexa[medio] != "0" else "1"
            with _io.open(firma, "w", encoding="utf-8") as flujo:
                flujo.write(hexa[:medio] + cambiado + hexa[medio + 1 :] + "\n")
            malo, salida = _acto(
                _EXTERNO, *argumentos, "--firma", "R.firma", cwd=directorio, limpio=True
            )
            self.assertEqual(malo, 1, salida)
            self.assertIn("REFUTA", salida)

    def test_p112e_sin_regla_el_recibo_es_uno_y_no_se_firma(self) -> None:
        """El emisor no inventa la regla que no le dan, y el firmador es la puerta."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            with _io.open(_os.path.join(directorio, "semilla.txt"), "w", encoding="utf-8") as flujo:
                flujo.write(_SEMILLA + "\n")
            codigo, salida = _acto(
                _EMISOR,
                "--tramo", "A=B", "--paginas", "agenda-A.txt,agenda-B.txt",
                "--salida", "uno.json",
                cwd=directorio, limpio=True,
            )
            self.assertEqual(codigo, 0, salida)
            self.assertIn("recibo-de-composicion/1", salida)
            self.assertIn("firmar_recibo.py se niega a firmarlo", salida)
            rechazo, salida = _acto(
                _FIRMADOR, "--recibo", "uno.json", "--semilla", "semilla.txt",
                "--firma-salida", "uno.firma",
                cwd=directorio, limpio=True,
            )
            self.assertEqual(rechazo, 2, salida)
            self.assertIn("solo se firma un recibo recibo-de-composicion/2", salida)

    def test_p113a_un_comando_emite_y_firma_y_el_tercero_cierra(self) -> None:
        """El acto de vender esto son dos comandos: el emisor firma, el auditor coteja."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            with _io.open(_os.path.join(directorio, "semilla.txt"), "w", encoding="utf-8") as flujo:
                flujo.write(_SEMILLA + "\n")
            codigo, salida = self._emitir(
                directorio,
                "--semilla", "semilla.txt",
                "--firma-salida", "R.firma",
                "--clave-salida", "R.pub",
            )
            self.assertEqual(codigo, 0, salida)
            self.assertIn("-> firmado", salida)
            self.assertIn("clave | d75a980182b1", salida)
            for pieza in ("R.firma", "R.pub"):
                self.assertTrue(_os.path.exists(_os.path.join(directorio, pieza)), pieza)
            veredicto, salida = _acto(
                _EXTERNO,
                "--recibo", "recibo.json",
                "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
                "--clave", "R.pub", "--firma", "R.firma",
                cwd=directorio,
                limpio=True,
            )
            self.assertEqual(veredicto, 0, salida)
            self.assertIn("firma | valida", salida)
            self.assertIn("veredicto | intacta", salida)

    def test_p113b_la_firma_cubre_el_archivo_y_hasta_lo_que_nadie_coteja(self) -> None:
        """Se firma el archivo releido del disco: una llave que ninguna otra puerta mira la rompe."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            with _io.open(_os.path.join(directorio, "semilla.txt"), "w", encoding="utf-8") as flujo:
                flujo.write(_SEMILLA + "\n")
            codigo, salida = self._emitir(directorio, "--semilla", "semilla.txt")
            self.assertEqual(codigo, 0, salida)
            ruta = _os.path.join(directorio, "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            datos["nota"] = "un campo que el verificador no conoce ni comprueba"
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(_json.dumps(datos, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
            veredicto, salida = _acto(
                _EXTERNO,
                "--recibo", "recibo.json",
                "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
                "--clave", "recibo.pub", "--firma", "recibo.firma",
                cwd=directorio,
                limpio=True,
            )
            self.assertEqual(veredicto, 1, salida)
            self.assertIn("REFUTA", salida)
            self.assertIn("-> no cierra", salida)

    def test_p113c_una_salida_de_firma_sin_semilla_no_se_emite(self) -> None:
        """Una firma pedida y no emitida se lee como firmado: se acusa antes de escribir."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(directorio, "--firma-salida", "R.firma")
            self.assertEqual(codigo, 2, salida)
            self.assertIn("no hacen nada sin --semilla", salida)
            self.assertFalse(_os.path.exists(_os.path.join(directorio, "R.firma")))

    def test_p113d_el_emisor_no_firma_un_uno_ni_con_semilla(self) -> None:
        """Sin regla no hay `/2`, y el acto se niega en vez de publicar una firma inutil."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            with _io.open(_os.path.join(directorio, "semilla.txt"), "w", encoding="utf-8") as flujo:
                flujo.write(_SEMILLA + "\n")
            codigo, salida = _acto(
                _EMISOR,
                "--tramo", "A=B", "--paginas", "agenda-A.txt,agenda-B.txt",
                "--salida", "uno.json",
                "--semilla", "semilla.txt",
                cwd=directorio,
                limpio=True,
            )
            self.assertEqual(codigo, 2, salida)
            self.assertIn("solo se firma un recibo recibo-de-composicion/2", salida)
            self.assertIn("firma | no se firmo", salida)
            self.assertFalse(_os.path.exists(_os.path.join(directorio, "uno.pub")))


class TestAlcanceFirmado(_unittest.TestCase):
    """P-115 · el alcance viaja dentro: el tercero contesta lo que el emisor declaro.

    QUE MIDE. Que las exclusiones dejen de ser una pregunta que el cliente puede
    olvidar y pasen a ser un bloque `alcance` dentro de la carga firmada, que el
    auditor contesta **entero** en el mismo acto. Lo que autentica el bloque no
    es un digest del bloque —un numero derivado de la lista no puede
    contradecirla— sino la firma sobre el canon, que ya cubre hasta las llaves
    que el verificador no conoce: medido, quitar o tocar el bloque rompe la
    firma. P-115e mide lo contrario, que el pasado no se rompa.
    """

    _agendas = TestEmisorDeRecibo._agendas

    def _emitir(self, directorio: str, *extra: str, salida: str = "recibo.json") -> Tuple[int, str]:
        return _acto(
            _EMISOR,
            "--tramo", "A=B", "--paginas", "agenda-A.txt,agenda-B.txt",
            "--tramo", "B=C", "--paginas", "agenda-B.txt,agenda-C.txt",
            "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
            *extra,
            "--salida", salida,
            cwd=directorio,
            limpio=True,
        )

    _AUDITA = (
        "--recibo", "recibo.json",
        "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
        "--clave", "recibo.pub", "--firma", "recibo.firma",
    )

    def test_p115a_el_alcance_declarado_se_firma_y_el_tercero_lo_contesta(self) -> None:
        """Un bloque firmado, tres preguntas y un solo comando para el tercero."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(
                directorio,
                "--excluir-ruta", "cita-99.tsv",
                "--excluir-prefijo", "node_modules/",
                "--semilla", self._semilla(directorio),
            )
            self.assertEqual(codigo, 0, salida)
            self.assertIn(
                "alcance | el recibo declara 1 ruta(s) y 1 prefijo(s) excluidos | medidos contra la pagina final",
                salida,
            )
            self.assertIn("alcance | ruta | cita-99.tsv | ausente", salida)
            self.assertIn("alcance | prefijo | node_modules/ | ausente", salida)
            with _io.open(_os.path.join(directorio, "recibo.json"), encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            self.assertEqual(
                datos["alcance"],
                {"rutas_excluidas": ["cita-99.tsv"], "prefijos_excluidos": ["node_modules/"]},
            )
            veredicto, salida = _acto(_EXTERNO, *self._AUDITA, cwd=directorio, limpio=True)
            self.assertEqual(veredicto, 0, salida)
            self.assertIn("alcance | el recibo declara 1 ruta(s) y 1 prefijo(s) excluidos", salida)
            self.assertIn("alcance | ruta | cita-99.tsv | ausente", salida)
            self.assertIn("alcance | prefijo | node_modules/ | ausente", salida)

    def _semilla(self, directorio: str) -> str:
        with _io.open(_os.path.join(directorio, "semilla.txt"), "w", encoding="utf-8") as flujo:
            flujo.write(_SEMILLA + "\n")
        return "semilla.txt"

    def test_p115b_una_exclusion_que_no_se_sostiene_no_sale_en_cero(self) -> None:
        """`cita-12.tsv` viaja en la pagina final: declararla excluida es un fallo, no un informe.

        El emisor emite igual —el hallazgo viaja dentro del archivo, como una
        frontera rota— y el tercero lo refuta sin que haya que avisarle.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(
                directorio, "--excluir-ruta", "cita-12.tsv", "--excluir-prefijo", "cita-1"
            )
            self.assertEqual(codigo, 1, salida)
            self.assertIn(
                "alcance | ruta | cita-12.tsv | presente | la pagina final declara la ruta: la exclusion no se sostiene",
                salida,
            )
            self.assertIn(
                "alcance | prefijo | cita-1 | presente | cita-11.tsv cuelga del prefijo: la exclusion no se sostiene",
                salida,
            )
            veredicto, salida = _acto(
                _EXTERNO, "--recibo", "recibo.json",
                "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
                cwd=directorio, limpio=True,
            )
            self.assertEqual(veredicto, 1, salida)
            self.assertIn("alcance | ruta | cita-12.tsv | presente", salida)
            self.assertIn("alcance | prefijo | cita-1 | presente | cita-11.tsv cuelga del prefijo", salida)
            self.assertIn("-> no cierra", salida)

    def test_p115c_el_alcance_es_un_conjunto_no_una_lista(self) -> None:
        """Mismo conjunto, mismo orden de tecleo distinto: los mismos bytes y la misma firma."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            semilla = self._semilla(directorio)
            primero, salida = self._emitir(
                directorio,
                "--excluir-ruta", "cita-99.tsv", "--excluir-ruta", "cita-98.tsv",
                "--excluir-prefijo", "node_modules/",
                "--semilla", semilla, salida="uno.json",
            )
            self.assertEqual(primero, 0, salida)
            segundo, salida = self._emitir(
                directorio,
                "--excluir-prefijo", "node_modules/",
                "--excluir-ruta", "cita-98.tsv", "--excluir-ruta", "cita-98.tsv",
                "--excluir-ruta", "cita-99.tsv",
                "--semilla", semilla, salida="dos.json",
            )
            self.assertEqual(segundo, 0, salida)
            for sufijo in ("json", "firma"):
                with self.subTest(sufijo=sufijo):
                    with _io.open(_os.path.join(directorio, "uno." + sufijo), "rb") as flujo:
                        uno = flujo.read()
                    with _io.open(_os.path.join(directorio, "dos." + sufijo), "rb") as flujo:
                        dos = flujo.read()
                    self.assertEqual(uno, dos)

    def test_p115d_un_byte_en_el_alcance_rompe_la_firma(self) -> None:
        """El bloque esta dentro de la carga firmada: tocarlo no es un matiz, es una refutacion."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(
                directorio,
                "--excluir-ruta", "cita-99.tsv", "--excluir-prefijo", "node_modules/",
                "--semilla", self._semilla(directorio),
            )
            self.assertEqual(codigo, 0, salida)
            ruta = _os.path.join(directorio, "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            datos["alcance"]["prefijos_excluidos"] = ["node_modulez/"]
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                _json.dump(datos, flujo, ensure_ascii=False, indent=2, sort_keys=True)
                flujo.write("\n")
            veredicto, salida = _acto(_EXTERNO, *self._AUDITA, cwd=directorio, limpio=True)
            self.assertEqual(veredicto, 1, salida)
            self.assertIn("firma | REFUTA", salida)

    def test_p115e_el_pasado_no_se_rompe_ni_se_le_exige_lo_que_no_prometio(self) -> None:
        """Un `/2` sin bloque de alcance sigue cerrando, y no imprime una linea que no midio."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(directorio, "--semilla", self._semilla(directorio))
            self.assertEqual(codigo, 0, salida)
            self.assertNotIn("alcance |", salida)
            with _io.open(_os.path.join(directorio, "recibo.json"), encoding="utf-8") as flujo:
                self.assertNotIn("alcance", _json.load(flujo))
            veredicto, salida = _acto(_EXTERNO, *self._AUDITA, cwd=directorio, limpio=True)
            self.assertEqual(veredicto, 0, salida)
            self.assertNotIn("alcance |", salida)

    def test_p115f_una_pagina_con_huecos_declara_no_medida(self) -> None:
        """Ni cero ni uno: una exclusion que no se pudo medir gasta el 3, igual que la pregunta suelta."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            with _io.open(_os.path.join(directorio, "agenda-R.txt"), "w", encoding="utf-8") as flujo:
                for ruta in ("<redactada>", "cita-11.tsv", "cita-12.tsv"):
                    flujo.write("%s  %s\n" % (_hashlib.sha256(ruta.encode()).hexdigest(), ruta))
            codigo, salida = _acto(
                _EMISOR,
                "--tramo", "A=B", "--paginas", "agenda-A.txt,agenda-B.txt",
                "--tramo", "B=C", "--paginas", "agenda-B.txt,agenda-R.txt",
                "--excluir-ruta", "cita-99.tsv",
                "--salida", "hueco.json",
                cwd=directorio, limpio=True,
            )
            self.assertEqual(codigo, 3, salida)
            self.assertIn("alcance | ruta | cita-99.tsv | no_medida", salida)
            veredicto, salida = _acto(
                _EXTERNO, "--recibo", "hueco.json", cwd=directorio, limpio=True
            )
            self.assertEqual(veredicto, 3, salida)
            self.assertIn("alcance | ruta | cita-99.tsv | no_medida | huecos:", salida)

    def test_p115g_una_llave_que_nadie_mide_se_acusa(self) -> None:
        """`alcance` con una llave desconocida no se ignora: se acusa con RC 2."""

        especificacion = _importlib_util.spec_from_file_location("_externo", _EXTERNO)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)  # type: ignore[union-attr]
        recibo = modulo._demo()
        recibo["alcance"] = {"rutas_excluidas": [], "vencimientos": []}
        with self.assertRaises(modulo.EntradaInvalida) as caso:
            modulo.verificar(recibo, None, None)
        self.assertIn("llaves que nadie mide: vencimientos", str(caso.exception))


class TestMotivoAtribuido(_unittest.TestCase):
    """P-116 · el motivo de la exclusion: se firma, se atribuye, no se mide.

    QUE MIDE. Que una exclusion deje de ser anonima. El bloque `alcance` admite
    una tercera llave `motivos`, y cuando la admite tiene que ser **total** sobre
    lo excluido —ni una exclusion sin motivo, ni un motivo sin sujeto—, porque
    una lista de justificaciones a medias no es un `/2` antiguo: es un recibo
    que finge haberse justificado. Lo que la firma compra aqui es
    **imputacion**, no verdad: ata el texto a la clave que lo emitio, y por eso
    P-116c mide lo contrario de una absolucion, que el motivo mas firme no
    salva una exclusion que la pagina final desmiente.
    """

    _agendas = TestEmisorDeRecibo._agendas
    _semilla = TestAlcanceFirmado._semilla
    _AUDITA = TestAlcanceFirmado._AUDITA
    _emitir = TestAlcanceFirmado._emitir

    def test_p116a_el_motivo_se_firma_y_el_tercero_lo_atribuye(self) -> None:
        """Dos exclusiones justificadas: el emisor las declara y el auditor las imputa."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(
                directorio,
                "--excluir-ruta", "cita-99.tsv", "--motivo", "fuera del contrato",
                "--excluir-prefijo", "node_modules/", "--motivo", "no es entregable",
                "--semilla", self._semilla(directorio),
            )
            self.assertEqual(codigo, 0, salida)
            self.assertIn(
                "alcance | motivos | 2 de 2 exclusiones justificadas | el motivo se atribuye, no se mide",
                salida,
            )
            with _io.open(_os.path.join(directorio, "recibo.json"), encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            self.assertEqual(
                datos["alcance"]["motivos"],
                {"cita-99.tsv": "fuera del contrato", "node_modules/": "no es entregable"},
            )
            veredicto, salida = _acto(_EXTERNO, *self._AUDITA, cwd=directorio, limpio=True)
            self.assertEqual(veredicto, 0, salida)
            self.assertIn("alcance | motivos | 2 de 2 exclusiones justificadas", salida)
            self.assertIn("alcance | ruta | cita-99.tsv | ausente | motivo: fuera del contrato", salida)
            self.assertIn("alcance | prefijo | node_modules/ | ausente | motivo: no es entregable", salida)

    def test_p116b_un_byte_en_el_motivo_rompe_la_firma(self) -> None:
        """El motivo no gasta digest propio: lo cubre la misma firma que el resto del canon."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(
                directorio,
                "--excluir-ruta", "cita-99.tsv", "--motivo", "fuera del contrato",
                "--semilla", self._semilla(directorio),
            )
            self.assertEqual(codigo, 0, salida)
            ruta = _os.path.join(directorio, "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            datos["alcance"]["motivos"]["cita-99.tsv"] = "fuera del contrato."
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                _json.dump(datos, flujo, ensure_ascii=False, indent=2, sort_keys=True)
                flujo.write("\n")
            veredicto, salida = _acto(_EXTERNO, *self._AUDITA, cwd=directorio, limpio=True)
            self.assertEqual(veredicto, 1, salida)
            self.assertIn("firma | REFUTA", salida)

    def test_p116c_el_motivo_no_salva_la_exclusion(self) -> None:
        """`cita-12.tsv` viaja en la pagina final: el motivo se imprime y no absuelve."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(
                directorio, "--excluir-ruta", "cita-12.tsv", "--motivo", "no la revisamos"
            )
            self.assertEqual(codigo, 1, salida)
            self.assertIn(
                "alcance | ruta | cita-12.tsv | presente | la pagina final declara la ruta: "
                "la exclusion no se sostiene | motivo: no la revisamos",
                salida,
            )

    def _con_alcance(self, directorio: str, alcance: Dict[str, object]) -> str:
        """Un recibo valido con un alcance injertado: la forma se mide antes que la firma."""

        especificacion = _importlib_util.spec_from_file_location("_externo", _EXTERNO)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)  # type: ignore[union-attr]
        recibo = modulo._demo()
        recibo["alcance"] = alcance
        ruta = _os.path.join(directorio, "injerto.json")
        with _io.open(ruta, "w", encoding="utf-8") as flujo:
            _json.dump(recibo, flujo, ensure_ascii=False)
        return ruta

    def test_p116d_un_motivo_huerfano_se_acusa(self) -> None:
        """Justificar lo que no se excluyo es una segunda lista de la verdad, y se acusa."""

        with _tempfile.TemporaryDirectory() as directorio:
            ruta = self._con_alcance(
                directorio,
                {"rutas_excluidas": ["cita-99.tsv"], "motivos": {"cita-77.tsv": "inventado"}},
            )
            codigo, salida = _verificador("--recibo", ruta)
            self.assertEqual(codigo, 2, salida)
            self.assertIn("el alcance justifica lo que no excluye: cita-77.tsv", salida)

    def test_p116e_una_exclusion_anonima_se_acusa(self) -> None:
        """Con `motivos` declarado, media justificacion no es un `/2` antiguo: es un fraude formal."""

        with _tempfile.TemporaryDirectory() as directorio:
            ruta = self._con_alcance(
                directorio,
                {
                    "rutas_excluidas": ["cita-98.tsv", "cita-99.tsv"],
                    "motivos": {"cita-99.tsv": "fuera del contrato"},
                },
            )
            codigo, salida = _verificador("--recibo", ruta)
            self.assertEqual(codigo, 2, salida)
            self.assertIn("el alcance excluye sin motivo: cita-98.tsv", salida)

    def test_p116f_el_motivo_es_un_mapa_y_no_una_lista(self) -> None:
        """Mismo conjunto justificado, otro orden de tecleo: los mismos bytes y la misma firma."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            semilla = self._semilla(directorio)
            primero, salida = self._emitir(
                directorio,
                "--excluir-ruta", "cita-99.tsv", "--motivo", "fuera del contrato",
                "--excluir-prefijo", "node_modules/", "--motivo", "no es entregable",
                "--semilla", semilla, salida="uno.json",
            )
            self.assertEqual(primero, 0, salida)
            segundo, salida = self._emitir(
                directorio,
                "--excluir-prefijo", "node_modules/", "--motivo", "no es entregable",
                "--excluir-ruta", "cita-99.tsv", "--motivo", "fuera del contrato",
                "--semilla", semilla, salida="dos.json",
            )
            self.assertEqual(segundo, 0, salida)
            for sufijo in ("json", "firma"):
                with self.subTest(sufijo=sufijo):
                    with _io.open(_os.path.join(directorio, "uno." + sufijo), "rb") as flujo:
                        uno = flujo.read()
                    with _io.open(_os.path.join(directorio, "dos." + sufijo), "rb") as flujo:
                        dos = flujo.read()
                    self.assertEqual(uno, dos)

    def test_p116g_el_pasado_no_se_justifica_solo(self) -> None:
        """Un `/2` sin `motivos` cierra, y declara que no mide lo que no prometio."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            codigo, salida = self._emitir(
                directorio,
                "--excluir-ruta", "cita-99.tsv",
                "--semilla", self._semilla(directorio),
            )
            self.assertEqual(codigo, 0, salida)
            self.assertIn(
                "alcance | motivos no declarados | la firma dice quien excluyo, no por que", salida
            )
            veredicto, salida = _acto(_EXTERNO, *self._AUDITA, cwd=directorio, limpio=True)
            self.assertEqual(veredicto, 0, salida)
            self.assertIn("alcance | motivos no declarados", salida)
            self.assertNotIn("0 de 1", salida)

    def test_p116h_un_motivo_mal_atado_se_rechaza_antes_de_escribir(self) -> None:
        """Suelto, vacio o repetido: tres formas de escribir una justificacion que no lo es."""

        casos = (
            (("--motivo", "suelto"), "un motivo suelto es un adorno"),
            (("--excluir-ruta", "cita-99.tsv", "--motivo", "   "), "el motivo de cita-99.tsv esta vacio"),
            (
                ("--excluir-ruta", "cita-99.tsv", "--motivo", "uno", "--motivo", "dos"),
                "--motivo repetido para cita-99.tsv",
            ),
        )
        for extra, esperado in casos:
            with self.subTest(esperado=esperado):
                with _tempfile.TemporaryDirectory() as directorio:
                    self._agendas(directorio)
                    codigo, salida = self._emitir(directorio, *extra)
                    self.assertEqual(codigo, 2, salida)
                    self.assertIn(esperado, salida)
                    self.assertFalse(_os.path.exists(_os.path.join(directorio, "recibo.json")))


class TestVeredictoMonotono(_unittest.TestCase):
    """P-117 · la etiqueta la dicta la medicion, no la declaracion del recibo.

    QUE MIDE. Que un recibo que discrepa de si mismo no pueda imprimir
    `veredicto | intacta` y `sostiene si` tres lineas despues de haber dicho que
    un digest no cuadra. Con un solo tramo no hay frontera interior que arrastre
    el estado, de modo que el falso verde no era un caso raro: era el caso
    normal del recibo de un tramo, que es la entrega minima de una cadena. El
    invariante es monotono —si el recibo se degrada, la etiqueta se degrada con
    el— y vale para 1 tramo y para k sin dos reglas distintas.
    """

    def _recibo(self, directorio: str, *mutaciones: object) -> str:
        especificacion = _importlib_util.spec_from_file_location("_externo", _EXTERNO)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)  # type: ignore[union-attr]
        recibo = modulo._demo()
        for mutacion in mutaciones:
            mutacion(recibo)  # type: ignore[operator]
        ruta = _os.path.join(directorio, "un-tramo.json")
        with _io.open(ruta, "w", encoding="utf-8") as flujo:
            _json.dump(recibo, flujo)
        return ruta

    def test_p117a_un_tramo_intacto_conserva_su_etiqueta(self) -> None:
        """El invariante no puede pagarse degradando lo que si se midio."""

        with _tempfile.TemporaryDirectory() as directorio:
            codigo, salida = _verificador("--recibo", self._recibo(directorio))
            self.assertEqual(codigo, 0, salida)
            self.assertIn("tramo | A->B | intacta |", salida)
            self.assertIn("veredicto | intacta | recalculado sobre 1 tramos | sostiene si", salida)

    def test_p117b_un_destino_alterado_no_deja_la_etiqueta_en_intacta(self) -> None:
        """El falso verde medido: un byte del destino y el acto decia `sostiene si`."""

        with _tempfile.TemporaryDirectory() as directorio:
            ruta = self._recibo(
                directorio,
                lambda recibo: recibo["tramos"][0].__setitem__("digest_destino", "0" * 64),
            )
            codigo, salida = _verificador("--recibo", ruta)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("digest de destino alterado", salida)
            self.assertIn("tramo | A->B | divergente |", salida)
            self.assertIn("veredicto | alterado | declarado intacta | recalculado divergente", salida)
            self.assertNotIn("veredicto | intacta", salida)
            self.assertIn("-> no cierra", salida)

    def test_p117c_un_origen_alterado_degrada_igual_que_un_destino(self) -> None:
        """Las dos puntas del tramo son la misma pregunta y no pueden tener dos suertes."""

        with _tempfile.TemporaryDirectory() as directorio:
            ruta = self._recibo(
                directorio,
                lambda recibo: recibo["tramos"][0].__setitem__("digest_origen", "1" * 64),
            )
            codigo, salida = _verificador("--recibo", ruta)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("digest de origen alterado", salida)
            self.assertIn("tramo | A->B | divergente |", salida)
            self.assertNotIn("veredicto | intacta", salida)

    def test_p117d_el_agregado_se_toma_sobre_los_degradados(self) -> None:
        """Dos tramos: el maximo de los declarados tapaba al que la medicion degradaba."""

        with _tempfile.TemporaryDirectory() as directorio:
            pagina = _pagina("cita-09.tsv", "cita-10.tsv", "cita-11.tsv")
            compuesto = componer(
                _salto("A", "B", pagina),
                _salto("B", "C", pagina, veredicto=_V.REUBICADA),
            )
            datos = a_dict(compuesto)
            datos["tramos"][1]["digest_destino"] = "0" * 64
            ruta = _os.path.join(directorio, "dos-tramos.json")
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                _json.dump(datos, flujo)
            codigo, salida = _verificador("--recibo", ruta)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("tramo | A->B | intacta |", salida)
            self.assertIn("tramo | B->C | divergente |", salida)
            self.assertIn("veredicto | alterado |", salida)
            self.assertNotIn("veredicto | reubicada", salida)


class TestCadenaDeRecibos(_unittest.TestCase):
    """P-118 · componer es asociativo a n saltos; auditar una cadena, tambien.

    QUE MIDE. Que `R1.destino == R2.origen` se pueda preguntar con un comando y
    que la respuesta se mida sobre los digests **recalculados** de las dos
    paginas. Comparar los declarados seria comparar dos afirmaciones que el
    firmante escribe en los dos archivos que el mismo entrega: la version debil
    de lo que ya se puede recalcular. Cada eslabon se audita entero por
    separado —regla, firma, testigos, alcance— y la cadena no hereda veredictos:
    un eslabon intacto no absuelve al anterior.

    QUE NO MIDE. Que las entregas ocurrieran, ni cuenta los tramos que un eslabon
    no declara. El enlace se decide sobre **nombre y bytes** del nodo compartido, y
    esa conjuncion acota el punto ciego: renombrar no lava un salto que cambio
    bytes, y los nombres que discrepan se publican aunque la pagina sea la misma.
    Se publica, no se calla.
    """

    _agendas = TestEmisorDeRecibo._agendas

    def _eslabon(
        self, directorio: str, tramo: str, paginas: str, regla: str, salida: str, *extra: str
    ) -> Tuple[int, str]:
        return _acto(
            _EMISOR,
            "--tramo", tramo,
            "--paginas", paginas,
            "--regla", regla,
            *extra,
            "--salida", salida,
            cwd=directorio,
            limpio=True,
        )

    def _dos_eslabones(self, directorio: str, *extra: str) -> None:
        """`A -> B` y `B -> C` emitidos por separado, compartiendo la pagina de `B`."""

        codigo, salida = self._eslabon(
            directorio, "A=B", "agenda-A.txt,agenda-B.txt", "regla-AB.txt", "r1.json", *extra
        )
        self.assertEqual(codigo, 0, salida)
        codigo, salida = self._eslabon(
            directorio, "B=C", "agenda-B.txt,agenda-C.txt", "regla-BC.txt", "r2.json", *extra
        )
        self.assertEqual(codigo, 0, salida)

    def _cadena(self, directorio: str, *extra: str) -> Tuple[int, str]:
        return _acto(
            _EXTERNO, "--cadena", "r1.json,r2.json", *extra, cwd=directorio, limpio=True
        )

    def _semilla(self, directorio: str) -> str:
        with _io.open(_os.path.join(directorio, "semilla.txt"), "w", encoding="utf-8") as flujo:
            flujo.write(_SEMILLA + "\n")
        return "semilla.txt"

    def _mutar(self, directorio: str, nombre: str, mutacion: object) -> None:
        ruta = _os.path.join(directorio, nombre)
        with _io.open(ruta, encoding="utf-8") as flujo:
            datos = _json.load(flujo)
        mutacion(datos)  # type: ignore[operator]
        with _io.open(ruta, "w", encoding="utf-8") as flujo:
            _json.dump(datos, flujo)

    def test_p118a_dos_entregas_que_comparten_nodo_cierran_bajo_env_i(self) -> None:
        """Un comando, dos eslabones auditados enteros y un enlace medido."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            self._dos_eslabones(directorio, "--semilla", self._semilla(directorio))
            codigo, salida = self._cadena(
                directorio,
                "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
                "--clave", "r1.pub,r2.pub", "--firma", "r1.firma,r2.firma",
            )
            self.assertEqual(codigo, 0, salida)
            self.assertIn("eslabon | 1 de 2 | A -> B | 1 tramo(s) | cierra", salida)
            self.assertIn("eslabon | 2 de 2 | B -> C | 1 tramo(s) | cierra", salida)
            self.assertEqual(salida.count("firma | valida"), 2, salida)
            self.assertIn("frontera de cadena | continua | B |", salida)
            self.assertIn(
                "cadena | 2 eslabones | 1 enlace(s) | 0 sin medir | veredicto intacta | sostiene si",
                salida,
            )
            self.assertIn(
                "limite | la cadena mide el nodo compartido", salida
            )
            self.assertIn("-> cierra", salida)
            # Una sola semilla firmo los dos eslabones: dos firmas validas no
            # prueban dos partes. El verificador no inventa un rojo por eso; la
            # falta de independencia viaja como limite impreso, no como veredicto.
            with _io.open(_os.path.join(directorio, "r1.pub"), encoding="utf-8") as uno, \
                    _io.open(_os.path.join(directorio, "r2.pub"), encoding="utf-8") as dos:
                self.assertEqual(uno.read(), dos.read(), "la premisa es una sola clave")
            # Y el informe lo cuenta en lugar de suponerlo: una clave, dos
            # eslabones. El veredicto no cambia —un auditor firmando dos veces
            # es una bitacora valida—, pero deja de leerse como dos manos.
            self.assertIn("autoria | 1 clave en 2 eslabones | ", salida)
            self.assertNotIn("2 claves", salida)

    def test_p118b_dos_eslabones_coherentes_que_no_enlazan_no_cierran(self) -> None:
        """Cada recibo se sostiene solo; lo que miente es el enlace entre los dos."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            self._dos_eslabones(directorio)

            def ajena(datos: Dict[str, object]) -> None:
                ruta = "cita-99.tsv"
                filas = [{"ruta": ruta, "digest": _hashlib.sha256(ruta.encode()).hexdigest(), "motivo": ""}]
                tramo = datos["tramos"][0]  # type: ignore[index]
                tramo["pagina_origen"] = filas
                tramo["digest_origen"] = _hashlib.sha256(
                    ("%s  %s\n" % (filas[0]["digest"], ruta)).encode("utf-8")
                ).hexdigest()

            self._mutar(directorio, "r2.json", ajena)
            codigo, salida = self._cadena(
                directorio, "--regla", "regla-AB.txt", "--regla", "regla-BC.txt"
            )
            self.assertEqual(codigo, 1, salida)
            self.assertIn("eslabon | 1 de 2 | A -> B | 1 tramo(s) | cierra", salida)
            self.assertIn("eslabon | 2 de 2 | B -> C | 1 tramo(s) | cierra", salida)
            self.assertIn("frontera de cadena | ROTA | B |", salida)
            self.assertIn("veredicto frontera_rota | sostiene no", salida)

    def test_p118f_la_cadena_pliega_lo_concluido_y_no_lo_declarado(self) -> None:
        """La etiqueta escrita a mano no puede ablandar el agregado de la cadena.

        El eslabon 2 se declara `intercambiada` y la medicion lo concluye
        `intacta`: plegar los declarados devolveria la etiqueta del firmante —la
        que el propio recibo acaba de desmentir— y la cadena publicaria un
        veredicto que nadie midio.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            self._dos_eslabones(directorio)
            self._mutar(
                directorio,
                "r2.json",
                lambda datos: datos.__setitem__("veredicto", "intercambiada"),
            )
            codigo, salida = self._cadena(
                directorio, "--regla", "regla-AB.txt", "--regla", "regla-BC.txt"
            )
            self.assertEqual(codigo, 1, salida)
            self.assertIn(
                "veredicto | alterado | declarado intercambiada | recalculado intacta", salida
            )
            self.assertIn(
                "cadena | 2 eslabones | 1 enlace(s) | 0 sin medir | veredicto divergente | sostiene no",
                salida,
            )
            self.assertNotIn("veredicto intercambiada", salida)

    def test_p118c_una_entrega_omitida_no_enlaza(self) -> None:
        """`A->B` seguido de `C->D`: los dos cierran y no son la misma cadena."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            self._dos_eslabones(directorio)
            self._mutar(
                directorio,
                "r2.json",
                lambda datos: datos["tramos"][0].__setitem__("origen", "Z"),
            )
            codigo, salida = self._cadena(
                directorio, "--regla", "regla-AB.txt", "--regla", "regla-BC.txt"
            )
            self.assertEqual(codigo, 1, salida)
            self.assertIn("frontera de cadena | NO ENLAZA | el eslabon 1 acaba en B y el 2 empieza en Z", salida)
            self.assertIn("veredicto frontera_rota | sostiene no", salida)

    def test_p118d_un_enlace_al_que_le_falta_una_pagina_no_se_mide(self) -> None:
        """No poder medir el enlace no es haberlo refutado: gasta su propio numero."""

        especificacion = _importlib_util.spec_from_file_location("_externo", _EXTERNO)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)  # type: ignore[union-attr]
        uno = modulo._demo()
        dos = modulo._demo()
        dos["tramos"][0]["origen"] = "B"
        del dos["tramos"][0]["pagina_origen"]
        del dos["tramos"][0]["digest_origen"]
        codigo, lineas = modulo.verificar_cadena([uno, dos], (), [None, None], [None, None])
        self.assertEqual(codigo, 3, "\n".join(lineas))
        self.assertIn("frontera de cadena | sin medir | B", "\n".join(lineas))
        self.assertIn("cadena | 2 eslabones | 1 enlace(s) | 1 sin medir | veredicto no_medida", "\n".join(lineas))
        self.assertIn("limite | cadena sin firmas | la continuidad se midio; la autoria no", "\n".join(lineas))

    def test_p118e_una_cadena_se_audita_con_una_regla_por_salto(self) -> None:
        """Dos guardas de entrada: menos de dos eslabones no es una cadena, y las reglas cuadran."""

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            self._dos_eslabones(directorio)
            codigo, salida = _acto(
                _EXTERNO, "--cadena", "r1.json", cwd=directorio, limpio=True
            )
            self.assertEqual(codigo, 2, salida)
            self.assertIn("una cadena son al menos dos recibos y se traen 1", salida)
            codigo, salida = self._cadena(directorio, "--regla", "regla-AB.txt")
            self.assertEqual(codigo, 2, salida)
            self.assertIn("se aportaron 1 reglas para 2 tramos en 2 eslabones", salida)

    def test_p118g_el_formato_de_la_clave_no_compra_una_segunda_mano(self) -> None:
        """La misma clave publica, tecleada de otra forma, sigue siendo una sola identidad.

        QUE MIDE. Que el conteo de autoria se haga sobre los bytes que el
        verificador canonicaliza —sin `#` ni espacios— y no sobre el archivo. Si
        contara el archivo, cambiar el formato simularia una mano nueva sin
        cambiar la llave, y `autoria | 1 clave` se volveria `2 claves` con un
        `sed`. La cadena sigue cerrando en RC 0 porque la firma se coteja contra
        los mismos 32 bytes de siempre.

        QUE NO MIDE. Que dos claves de verdad distintas esten en dos manos
        distintas: eso no lo puede medir un verificador que solo ve bytes.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            self._dos_eslabones(directorio, "--semilla", self._semilla(directorio))
            with _io.open(_os.path.join(directorio, "r2.pub"), encoding="utf-8") as flujo:
                hexa = "".join(flujo.read().split())
            with _io.open(
                _os.path.join(directorio, "r2-espaciado.pub"), "w", encoding="utf-8"
            ) as flujo:
                # Comentario, sangria y salto de linea a mitad de la clave: el
                # mismo material, otro archivo.
                flujo.write("# la misma llave, tecleada de otra forma\n  %s\n%s  \n" % (hexa[:32], hexa[32:]))
            codigo, salida = self._cadena(
                directorio,
                "--regla", "regla-AB.txt", "--regla", "regla-BC.txt",
                "--clave", "r1.pub,r2-espaciado.pub", "--firma", "r1.firma,r2.firma",
            )
            self.assertEqual(codigo, 0, salida)
            self.assertIn("autoria | 1 clave en 2 eslabones | ", salida)
            self.assertNotIn("2 claves", salida)
            _sys.stderr.write(
                "MEDICION | P-118g | el formato no crea una clave | 1 clave en 2 eslabones | 0\n"
            )

    def _renombrar_origen(self, directorio: str, nombre: str, pagina: str, etiqueta: str) -> None:
        """Reescribe el origen del tramo con otra etiqueta y otra pagina, coherente.

        El digest declarado se recalcula para que el eslabon **cierre solo**: lo
        unico que queda mal es el enlace, que es lo que se quiere medir.
        """

        with _io.open(_os.path.join(directorio, pagina), encoding="utf-8") as flujo:
            filas = []
            for renglon in flujo.read().splitlines():
                digest, ruta = renglon.split("  ", 1)
                filas.append({"ruta": ruta, "digest": digest, "motivo": ""})
        canonico = _hashlib.sha256(
            "".join("%s  %s\n" % (fila["digest"], fila["ruta"]) for fila in filas).encode("utf-8")
        ).hexdigest()

        def mutacion(datos: Dict[str, object]) -> None:
            tramo = datos["tramos"][0]  # type: ignore[index]
            tramo["origen"] = etiqueta
            tramo["pagina_origen"] = filas
            tramo["digest_origen"] = canonico

        self._mutar(directorio, nombre, mutacion)

    def _dos_eslabones_etiquetados(self, directorio: str) -> None:
        """`A -> B` y `Z -> C`, el segundo leyendo la pagina de `B`."""

        codigo, salida = self._eslabon(
            directorio, "A=B", "agenda-A.txt,agenda-B.txt", "regla-AB.txt", "r1.json"
        )
        self.assertEqual(codigo, 0, salida)
        codigo, salida = self._eslabon(
            directorio, "Z=C", "agenda-B.txt,agenda-C.txt", "regla-BC.txt", "r2.json"
        )
        self.assertEqual(codigo, 0, salida)

    def test_p119a_renombrar_no_lava_un_salto_que_cambio_bytes(self) -> None:
        """El nombre encaja, la pagina no: la frontera sigue midiendo los bytes.

        El segundo eslabon se declara `B -> C` —la etiqueta del primero— pero
        arranca en la pagina de `C`, y su digest declarado se recalcula para que
        el eslabon cierre solo. Si la frontera se decidiera por el nombre, la
        cadena imprimiria `continua`; la medicion dice que el nodo compartido no
        es el mismo objeto.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            self._dos_eslabones_etiquetados(directorio)
            self._renombrar_origen(directorio, "r2.json", "agenda-C.txt", "B")
            codigo, salida = self._cadena(
                directorio, "--regla", "regla-AB.txt", "--regla", "regla-BC.txt"
            )
            self.assertEqual(codigo, 1, salida)
            self.assertIn("eslabon | 2 de 2 | B -> C | 1 tramo(s) | cierra", salida)
            self.assertIn("frontera de cadena | ROTA | B |", salida)
            self.assertIn("veredicto frontera_rota | sostiene no", salida)

    def test_p119b_el_punto_cego_de_la_frontera_es_pagina_y_nombre_a_la_vez(self) -> None:
        """Renombrar `Z` a `B` cuando la pagina ya era la de `B`: ahi no hay que medir.

        No es un exito del instrumento, es su limite publicado: si el emisor
        escribe el mismo nombre sobre la misma pagina, los dos nodos son el mismo
        objeto y el unico testigo del nombre es el emisor. El par con P-119a es lo
        que acota la frontera: la etiqueta sola lava cuando los bytes no cambiaron,
        y no lava cuando cambiaron.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            self._agendas(directorio)
            self._dos_eslabones_etiquetados(directorio)
            codigo, salida = self._cadena(
                directorio, "--regla", "regla-AB.txt", "--regla", "regla-BC.txt"
            )
            self.assertEqual(codigo, 1, salida)
            self.assertIn(
                "frontera de cadena | NO ENLAZA | el eslabon 1 acaba en B y el 2 empieza en Z",
                salida,
            )
            self._renombrar_origen(directorio, "r2.json", "agenda-B.txt", "B")
            codigo, salida = self._cadena(
                directorio, "--regla", "regla-AB.txt", "--regla", "regla-BC.txt"
            )
            self.assertEqual(codigo, 0, salida)
            self.assertIn("frontera de cadena | continua | B |", salida)
            self.assertIn(
                "cadena | 2 eslabones | 1 enlace(s) | 0 sin medir | veredicto intacta | sostiene si",
                salida,
            )
            self.assertIn("es ciega solo cuando la pagina y el nombre coinciden", salida)


class TestPortabilidadDeLaPuerta(_unittest.TestCase):
    """P-121 — el verificador corre **fuera** del arbol, con su archivo y nada mas.

    QUE MIDE. La afirmacion comercial de `UBICACION.md` §7 es que el tercero no
    instala nada: se lleva `verificar_recibo_externo.py` a su directorio y lo
    corre. Todas las pruebas de arriba corren el verificador **desde** la ruta
    del arbol con un `cwd` ajeno: eso mide que no importa el entorno, no que no
    necesite el arbol. La diferencia se ve con una sola sonda —un verificador que
    hiciera `sys.path.insert(0, <su dir>/src)` seguiria pasando arriba y fallaria
    aqui—, y es la unica forma de que el censo publicado no envejezca en verde.
    """

    def _paginas(self, directorio: str) -> None:
        for nombre, rutas in (
            ("agenda-A.txt", ("cita-10.tsv", "cita-11.tsv")),
            ("agenda-B.txt", ("cita-10.tsv", "cita-11.tsv", "cita-12.tsv")),
        ):
            with _io.open(_os.path.join(directorio, nombre), "w", encoding="utf-8") as flujo:
                for i, ruta in enumerate(rutas):
                    flujo.write("%s  %s\n" % (("%x" % (i + 1)) * 64, ruta))
        with _io.open(_os.path.join(directorio, "regla-AB.txt"), "w", encoding="utf-8") as flujo:
            flujo.write("de A a B sin perder una fila\n")

    def _fuera(self, directorio: str) -> str:
        """Copia el verificador a un directorio propio y devuelve su ruta."""

        propio = _os.path.join(directorio, "auditor")
        _os.makedirs(propio)
        with open(_EXTERNO, "rb") as origen:
            contenido = origen.read()
        destino = _os.path.join(propio, "verificar_recibo_externo.py")
        with open(destino, "wb") as salida:
            salida.write(contenido)
        return destino

    def _paquete(self, directorio: str) -> str:
        """Emite el recibo firmado y deja en `auditor/` solo lo que viaja."""

        self._fuera(directorio)
        self._paginas(directorio)
        with _io.open(_os.path.join(directorio, "semilla.txt"), "w", encoding="utf-8") as flujo:
            flujo.write(_SEMILLA + "\n")
        codigo, salida = _acto(
            _EMISOR,
            "--tramo", "A=B", "--paginas", "agenda-A.txt,agenda-B.txt",
            "--regla", "regla-AB.txt",
            "--excluir-prefijo", "borradores/", "--motivo", "borradores sin publicar",
            "--salida", "recibo.json",
            "--semilla", "semilla.txt", "--firma-salida", "R.firma", "--clave-salida", "R.pub",
            cwd=directorio,
            limpio=True,
        )
        self.assertEqual(codigo, 0, salida)
        for nombre in ("recibo.json", "R.firma", "R.pub", "regla-AB.txt"):
            with open(_os.path.join(directorio, nombre), "rb") as origen:
                contenido = origen.read()
            with open(_os.path.join(directorio, "auditor", nombre), "wb") as salida:
                salida.write(contenido)
        return _os.path.join(directorio, "auditor")

    def test_p121a_el_verificador_corre_sin_el_arbol(self) -> None:
        """Copiado solo, en su directorio, contesta `cierra` sobre un paquete firmado."""

        with _tempfile.TemporaryDirectory() as directorio:
            auditor = self._paquete(directorio)
            veredicto, salida = _acto(
                _os.path.join(auditor, "verificar_recibo_externo.py"),
                "--recibo", "recibo.json", "--firma", "R.firma", "--clave", "R.pub",
                "--regla", "regla-AB.txt",
                cwd=auditor,
                limpio=True,
            )
            self.assertEqual(veredicto, 0, salida)
            self.assertIn("firma | valida", salida)
            self.assertIn("-> cierra", salida)
            self.assertIn("ausente | motivo: borradores sin publicar", salida)
            self.assertFalse(
                _os.path.exists(_os.path.join(auditor, "src")),
                "el auditor no puede tener el arbol al lado: ahi no se mediria nada",
            )
            _medicion = "P-121a RC | verificador fuera del arbol"
            _sys.stderr.write("MEDICION | %s | %d\n" % (_medicion, veredicto))

    def test_p121b_un_byte_del_motivo_refuta_fuera_del_arbol(self) -> None:
        """El motivo vive dentro de la carga firmada: cambiarlo invalida la autoria.

        Sin esto, el alcance seria un informe que el emisor adjunta y el
        intermediario corrige: el comprador veria una lista de exclusiones que
        nadie firmo, con la firma de los hallazgos intacta al lado.
        """

        with _tempfile.TemporaryDirectory() as directorio:
            auditor = self._paquete(directorio)
            ruta = _os.path.join(auditor, "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                texto = flujo.read()
            mutado = texto.replace("borradores sin publicar", "borradores sin publicar.", 1)
            self.assertNotEqual(texto, mutado)
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(mutado)
            veredicto, salida = _acto(
                _os.path.join(auditor, "verificar_recibo_externo.py"),
                "--recibo", "recibo.json", "--firma", "R.firma", "--clave", "R.pub",
                "--regla", "regla-AB.txt",
                cwd=auditor,
                limpio=True,
            )
            self.assertEqual(veredicto, 1, salida)
            self.assertIn("firma | REFUTA", salida)
            _sys.stderr.write("MEDICION | P-121b RC | motivo mutado fuera del arbol | %d\n" % veredicto)


class TestBanderaQueNoMide(_unittest.TestCase):
    """P-126 — la bandera que el verificador no conoce se nombra; no se ignora.

    QUE MIDE. Que un tercero que teclee la bandera equivocada reciba RC 2 con el
    nombre de la bandera, y no un `-> cierra`. Medido el 2026-11-28: `--paginas`
    —que es del emisor, no del verificador— se ignoraba en silencio, de modo que
    un recibo con un byte mutado cerraba con RC 0 si la bandera correcta venia
    mal escrita. El falso verde estaba en el instrumento que se le vende al
    comprador, y el docstring del RC 2 ya prometia nombrar la entrada invalida.

    LO QUE NO MIDE. Que un valor que empiece por `-` se acepte: la tabla nombra
    banderas y un valor con guion se lee como bandera ajena. Ni que la tabla
    siga completa por si sola: eso lo mide P-126c contra el fuente.
    """

    def _correr_demo(self, *argumentos: str) -> Tuple[int, str]:
        with _tempfile.TemporaryDirectory() as directorio:
            return _acto(_EXTERNO, "--demo", *argumentos, cwd=directorio, limpio=True)

    def test_p126a_una_bandera_inventada_no_cierra(self) -> None:
        """`--xyz` no es una bandera: el verificador lo dice y no mide nada."""

        codigo, salida = self._correr_demo("--xyz", "basura")
        self.assertEqual(codigo, 2, salida)
        self.assertIn("entrada-invalida | bandera que este verificador no mide: --xyz", salida)
        self.assertNotIn("-> cierra", salida)
        _sys.stderr.write("MEDICION | P-126a RC | bandera inventada | %d\n" % codigo)

    def test_p126b_la_bandera_del_emisor_no_es_la_del_verificador(self) -> None:
        """`--paginas` es del emisor: pasarla al verificador ya no da verde falso."""

        codigo, salida = self._correr_demo("--paginas", "a,b")
        self.assertEqual(codigo, 2, salida)
        self.assertIn("bandera que este verificador no mide: --paginas", salida)
        self.assertNotIn("-> cierra", salida)
        _sys.stderr.write("MEDICION | P-126b RC | bandera del emisor en el verificador | %d\n" % codigo)

    def test_p126c_la_tabla_nombra_todas_las_banderas_del_fuente(self) -> None:
        """La guarda no es una lista aparte: cubre cada bandera que el fuente lee.

        Si alguien agrega una bandera al verificador y no a la tabla, el
        instrumento se rechazaria a si mismo; si la quita de la tabla, vuelve el
        silencio. Esta prueba cierra las dos direcciones sin ejecutar nada.
        """

        with _io.open(_EXTERNO, encoding="utf-8") as flujo:
            fuente = flujo.read()
        antes, resto = fuente.split("BANDERAS", 1)
        bloque = resto.split("}", 1)[0]
        tabla = {trozo for trozo in bloque.split('"') if trozo.startswith("--")}
        leidas = {trozo for trozo in fuente.split('"') if trozo.startswith("--")
                  and trozo[2:3].isalpha()}
        self.assertIn("--manifiesto", leidas)
        self.assertIn("--cadena", leidas)
        self.assertGreater(len(antes), 0)
        self.assertEqual(sorted(leidas - tabla), [],
                         "banderas que el fuente lee y la tabla no nombra")
        self.assertEqual(sorted(tabla - leidas), [],
                         "banderas que la tabla nombra y el fuente no lee")
        _sys.stderr.write("MEDICION | P-126c | tabla cubre %d banderas | 0 faltan | 0 sobran\n"
                          % len(leidas))

    def test_p126d_la_guarda_no_cambio_lo_que_cerraba(self) -> None:
        """El mismo acto sin la bandera ajena sigue cerrando: la guarda es lo unico nuevo."""

        codigo, salida = self._correr_demo()
        self.assertEqual(codigo, 0, salida)
        self.assertIn("-> cierra", salida)
        _sys.stderr.write("MEDICION | P-126d RC | demo sin bandera ajena | %d\n" % codigo)


class TestConvergenciaEnDag(_unittest.TestCase):
    """P-130 — la composicion que no es una cadena: k ramas en un nodo.

    QUE MIDE. Que `componer_dag` no invente una cadena donde hay una
    convergencia: exige que cada rama termine en el nodo, que lo que dejo sea
    exactamente la pagina que el nodo declara, y que la salida lea esa misma
    pagina. Una rama que no dejo pagina se publica `sin_medir`; una que dejo
    otra se publica `rota` y se nombra. La misma rama contada dos veces no suma
    confianza: levanta.

    LO QUE NO MIDE. Que cada proveedor hiciera su trabajo —el DAG certifica
    convergencia de bytes, no correccion—; ni que las ramas sean
    independientes: dos caminos que comparten un tramo siguen siendo dos
    recibos y el DAG no reconstruye quien copio a quien.
    """

    def _ramas(self, pagina, *nodos: str) -> List[Recibo]:
        return [_salto(nodo, "N", pagina) for nodo in nodos]

    def test_p130a_tres_ramas_que_cierran_convergen_en_intacta(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        dag = componer_dag(
            self._ramas(pagina, "A", "B", "C"),
            "N",
            pagina.filas,
            _salto("N", "F", pagina),
        )
        self.assertIs(dag.veredicto, _V.INTACTA)
        self.assertTrue(dag.sostiene)
        self.assertTrue(dag.conservado)
        self.assertEqual(dag.digest_consumidor, pagina.digest)
        self.assertEqual(dag.ramas_no_soportadas, ())
        self.assertEqual(dag.tramos_no_soportados, ())
        self.assertEqual(
            [frontera.estado for frontera in dag.fronteras],
            [EstadoDeFrontera.CIERRA] * 3,
        )
        self.assertEqual(dag.salida.destino, "F")
        self.assertIn("invariante | conservada", "\n".join(dag.lineas()))
        _sys.stderr.write("MEDICION | P-130a | ramas que convergen | 3 | 0 no soportan\n")

    def test_p130b_la_rama_sin_pagina_es_no_medida_y_no_intacta(self) -> None:
        """No haber medido una rama no es que la rama coincida con el nodo."""

        pagina = _pagina("a.tsv", "b.tsv")
        vacua = Recibo(tramos=(Tramo(origen="B", destino="N", veredicto=_V.NO_MEDIDA),))
        dag = componer_dag([_salto("A", "N", pagina), vacua], "N", pagina.filas)
        self.assertIs(dag.veredicto, _V.NO_MEDIDA)
        self.assertFalse(dag.conservado)
        self.assertFalse(dag.sostiene)
        self.assertEqual(dag.ramas_no_soportadas, ("B->N",))
        self.assertIn("frontera | B->N | sin_medir", "\n".join(dag.lineas()))
        _sys.stderr.write("MEDICION | P-130b | rama sin pagina | no_medida | 0 verdes\n")

    def test_p130c_la_rama_que_dejo_otra_pagina_rompe_la_frontera(self) -> None:
        """El hallazgo nombra la rama y los dos digests; no elige culpable."""

        pagina = _pagina("a.tsv", "b.tsv")
        otra = _otra_pagina("a.tsv", "b.tsv")
        dag = componer_dag(
            [_salto("A", "N", pagina), _salto("B", "N", otra)],
            "N",
            pagina.filas,
        )
        self.assertIs(dag.veredicto, _V.FRONTERA_ROTA)
        self.assertFalse(dag.conservado)
        self.assertFalse(dag.sostiene)
        self.assertEqual(dag.ramas_no_soportadas, ("B->N",))
        self.assertEqual(dag.tramos_no_soportados, ("B->N | frontera:rota",))
        frontera = {f.etiqueta: f for f in dag.fronteras}["B->N"]
        self.assertEqual(frontera.esperado, pagina.digest)
        self.assertEqual(frontera.leido, otra.digest)
        self.assertIn("esperado %s" % pagina.digest[:12], "\n".join(dag.lineas()))
        self.assertIn("leido %s" % otra.digest[:12], "\n".join(dag.lineas()))
        _sys.stderr.write("MEDICION | P-130c | frontera rota | nombra B->N | 0 verdes\n")

    def test_p130d_la_misma_rama_dos_veces_no_suma_confianza(self) -> None:
        """Dos copias del mismo recibo son un camino contado dos veces."""

        pagina = _pagina("a.tsv", "b.tsv")
        rama = _salto("A", "N", pagina)
        with self.assertRaises(ContratoViolado):
            componer_dag([rama, rama], "N", pagina.filas)
        # Una identidad tampoco es una segunda rama: no aporta camino.
        neutro = identidad("N", pagina.filas)
        with self.assertRaises(ContratoViolado):
            componer_dag([rama, neutro], "N", pagina.filas)
        _sys.stderr.write("MEDICION | P-130d | doble conteo | levanta | 0 verdes\n")

    def test_p130e_el_digest_no_depende_del_orden_de_las_ramas(self) -> None:
        """Permutar las ramas no puede cambiar el objeto compuesto."""

        pagina = _pagina("a.tsv", "b.tsv")
        ramas = self._ramas(pagina, "A", "B", "C")
        salida = _salto("N", "F", pagina)
        directo = componer_dag(ramas, "N", pagina.filas, salida)
        permutado = componer_dag([ramas[2], ramas[0], ramas[1]], "N", pagina.filas, salida)
        self.assertEqual(directo.digest(), permutado.digest())
        self.assertEqual(a_dict_dag(directo), a_dict_dag(permutado))
        otra = _otra_pagina("a.tsv", "b.tsv")
        cambiado = componer_dag(ramas, "N", otra.filas, salida)
        self.assertNotEqual(directo.digest(), cambiado.digest())
        _sys.stderr.write("MEDICION | P-130e | digest canonico | 3! ordenes | 1 digest\n")

    def test_p130f_el_json_ida_y_vuelta_conserva_el_dag_o_levanta(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        dag = componer_dag(self._ramas(pagina, "A", "B", "C"), "N", pagina.filas)
        datos = _json.loads(_json.dumps(a_dict_dag(dag)))
        self.assertEqual(datos["formato"], FORMATO_DAG)
        vuelta = desde_dict_dag(datos)
        self.assertEqual(vuelta.digest(), dag.digest())
        self.assertIs(vuelta.veredicto, dag.veredicto)
        datos["digest_dag"] = "0" * 64
        with self.assertRaises(ContratoViolado):
            desde_dict_dag(datos)
        datos = _json.loads(_json.dumps(a_dict_dag(dag)))
        datos["ramas"][0]["frontera"]["estado"] = "rota"
        with self.assertRaises(ContratoViolado):
            desde_dict_dag(datos)
        _sys.stderr.write("MEDICION | P-130f | ida y vuelta | 2 mutaciones | 2 levantadas\n")

    def test_p130g_la_salida_que_lee_otra_pagina_rompe_su_frontera(self) -> None:
        """Las ramas pueden cerrar y la salida leer otro objeto: sigue siendo rota."""

        pagina = _pagina("a.tsv", "b.tsv")
        otra = _otra_pagina("a.tsv", "b.tsv")
        dag = componer_dag(
            self._ramas(pagina, "A", "B"),
            "N",
            pagina.filas,
            _salto("N", "F", otra),
        )
        self.assertIs(dag.veredicto, _V.FRONTERA_ROTA)
        self.assertFalse(dag.conservado)
        self.assertEqual(dag.ramas_no_soportadas, ())
        self.assertEqual(dag.frontera_salida.estado, EstadoDeFrontera.ROTA)
        self.assertIn("salida:N->F | frontera:rota", dag.tramos_no_soportados)
        _sys.stderr.write("MEDICION | P-130g | salida con otra pagina | frontera_rota | 0 verdes\n")

    def test_p130h_una_rama_degradada_se_nombra_sin_romper_la_frontera(self) -> None:
        """El empalme cierra y la rama igual no sostiene: se publica cual y por que."""

        pagina = _pagina("a.tsv", "b.tsv")
        dag = componer_dag(
            [
                _salto("A", "N", pagina),
                _salto("B", "N", pagina, veredicto=_V.DIVERGENTE),
            ],
            "N",
            pagina.filas,
        )
        self.assertIs(dag.veredicto, _V.DIVERGENTE)
        self.assertTrue(dag.conservado)
        self.assertFalse(dag.sostiene)
        self.assertEqual(dag.ramas_no_soportadas, ("B->N",))
        self.assertEqual(dag.tramos_no_soportados, ("B->N | tramo:B->N:divergente",))
        _sys.stderr.write("MEDICION | P-130h | rama degradada | divergente | 0 verdes\n")


class TestArbitrajeExterno(_unittest.TestCase):
    """P-130i · P-130j — el caso B2B se mide sin importar `protocol`.

    QUE MIDE. Que `examples/arbitraje-frontera-b2b.py` no solo emita: que un
    tercero con el JSON en la mano —y sin el arbol, sin `protocol`, sin el
    generador— pueda recalcular el veredicto y la rama exacta que no soporta.
    El verificador reescribe el formato canonico, la tabla de degradacion y la
    derivacion del digest; si coincide con el emisor es porque el formato esta
    escrito, no porque los dos llamen a la misma funcion.

    LO QUE NO MIDE. Que el proveedor se haya equivocado. El DAG certifica que
    la rama dejo otro objeto, no quien tiene razon ni por que.
    """

    _EJEMPLO = _os.path.join(_RAIZ, "examples", "arbitraje-frontera-b2b.py")
    _PAGINA = _os.path.join(_RAIZ, "examples", "arbitraje-frontera-b2b.json")

    def _verificar(self, ruta: str) -> Tuple[int, str]:
        corrida = _subprocess.run(
            [_sys.executable, "-B", self._EJEMPLO, "--verificar", ruta],
            cwd=_RAIZ,
            stdout=_subprocess.PIPE,
            stderr=_subprocess.STDOUT,
            text=True,
        )
        return corrida.returncode, corrida.stdout

    def test_p130i_el_json_publicado_nombra_la_rama_y_verifica_en_cero(self) -> None:
        codigo, salida = self._verificar(self._PAGINA)
        self.assertEqual(codigo, 0, salida)
        self.assertIn("proveedor-sur->conciliador | frontera:rota", salida)
        self.assertIn("-> frontera_rota", salida)
        self.assertIn("verifica | el documento se sigue de sus filas", salida)
        _sys.stderr.write("MEDICION | P-130i | verificador externo | RC 0 | rama nombrada\n")

    def test_p130j_un_campo_o_una_fila_movida_refutan(self) -> None:
        with _io.open(self._PAGINA, "r", encoding="utf-8") as flujo:
            original = _json.load(flujo)
        mutaciones = []
        campos = _json.loads(_json.dumps(original))
        campos["no_soportadas"] = []
        mutaciones.append(campos)
        fila = _json.loads(_json.dumps(original))
        fila["ramas"][0]["recibo"]["tramos"][0]["pagina_origen"][0]["digest"] = "0" * 64
        mutaciones.append(fila)
        for mutado in mutaciones:
            with _tempfile.TemporaryDirectory() as directorio:
                ruta = _os.path.join(directorio, "mutado.json")
                with _io.open(ruta, "w", encoding="utf-8") as flujo:
                    _json.dump(mutado, flujo, ensure_ascii=False, sort_keys=True)
                codigo, salida = self._verificar(ruta)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("REFUTA |", salida)
        _sys.stderr.write("MEDICION | P-130j | verificador externo | 2 mutaciones | 2 RC 1\n")


class TestDictamenB2B(_unittest.TestCase):
    """P-131 — el puente de un recibo externo a un dictamen que un tercero rehace.

    QUE MIDE. Que el adaptador no invente evidencia al traducir el dialecto de un
    auditor externo al DAG: un recibo con criticos se situa con la pagina de su
    propia evidencia —de modo que la frontera se rompe y la rama se nombra—, un
    recibo sin pagina se publica `sin_medir` y no conserva, y el digesto de
    origen viaja en los metadatos para que el verificador independiente lo vuelva
    a contar. Tambien mide que el paquete emitido se sostiene sin `protocol`:
    `verificar_recibo.py` reescribe el formato y distingue `RC 0`, `1` y `2`.

    LO QUE NO MIDE. Que el auditor externo tenga razon. El puente transporta su
    veredicto y su digesto; la discusion sobre el objeto medido es del tercero.
    """

    _GENERADOR = _os.path.join(_RAIZ, "examples", "generar_dictamen_b2b.py")

    def _filas(self, pagina) -> List[Dict[str, str]]:
        if not pagina:
            return []
        return [
            {"ruta": fila.ruta, "digest": fila.h.digest, "motivo": ""}
            for fila in pagina.filas
        ]

    def _externo(self, origen: str, pagina, campo: str = "pagina_destino", **extra):
        carga: Dict[str, object] = {
            "esquema": FORMATO_EXTERNO,
            "origen": origen,
            "destino": "N",
            campo: self._filas(pagina),
            "criticos": 0,
            "no_medidos": 0,
        }
        carga.update(extra)
        digesto = _hashlib.sha256(
            _json.dumps(carga, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        carga["digesto"] = {"algoritmo": "sha256", "sha256": digesto}
        return carga

    def _caso(self, *ramas, salida=None):
        pagina = _pagina("a.tsv", "b.tsv")
        caso = {
            "esquema": "caso-b2b/1",
            "titulo": "caso de prueba",
            "nodo": "N",
            "pagina": [
                {"ruta": fila.ruta, "digest": fila.h.digest, "motivo": ""} for fila in pagina.filas
            ],
            "ramas": list(ramas),
        }
        if salida is not None:
            caso["salida"] = salida
        return pagina, caso

    def _emitir(self, caso, directorio: str) -> Tuple[int, str]:
        ruta = _os.path.join(directorio, "caso.json")
        with _io.open(ruta, "w", encoding="utf-8") as flujo:
            _json.dump(caso, flujo, ensure_ascii=False, sort_keys=True)
        corrida = _subprocess.run(
            [_sys.executable, "-B", self._GENERADOR, "--entrada", ruta, "--salida-dir", directorio],
            cwd=_RAIZ,
            stdout=_subprocess.PIPE,
            stderr=_subprocess.STDOUT,
            text=True,
        )
        return corrida.returncode, corrida.stdout

    def _verificar(self, directorio: str) -> Tuple[int, str]:
        corrida = _subprocess.run(
            [_sys.executable, "-B", _os.path.join(directorio, "verificar_recibo.py")],
            cwd=directorio,
            stdout=_subprocess.PIPE,
            stderr=_subprocess.STDOUT,
            text=True,
        )
        return corrida.returncode, corrida.stdout

    def test_p131a_el_caso_sano_converga_en_intacta_y_verifica_en_cero(self) -> None:
        pagina, caso = self._caso(
            self._externo("A", pagina=_pagina("a.tsv", "b.tsv")),
            self._externo("B", pagina=_pagina("a.tsv", "b.tsv")),
            self._externo("C", pagina=_pagina("a.tsv", "b.tsv")),
            salida=self._externo("N", pagina=_pagina("a.tsv", "b.tsv"), campo="pagina_origen", destino="F"),
        )
        dag = componer_desde_externos(caso)
        self.assertIs(dag.veredicto, _V.INTACTA, dag.tramos_no_soportados)
        self.assertTrue(dag.conservado)
        self.assertTrue(dag.sostiene)
        self.assertEqual(dag.ramas_no_soportadas, ())
        with _tempfile.TemporaryDirectory() as directorio:
            codigo, salida = self._emitir(caso, directorio)
            self.assertEqual(codigo, 0, salida)
            codigo, salida = self._verificar(directorio)
        self.assertEqual(codigo, 0, salida)
        self.assertIn("invariante | conservada", salida)
        self.assertIn("-> intacta", salida)
        _sys.stderr.write("MEDICION | P-131a | caso sano | veredicto intacta | RC 0\n")

    def test_p131b_un_recibo_con_criticos_rompe_la_frontera_y_se_nombra(self) -> None:
        completo = _pagina("a.tsv", "b.tsv")
        parcial = _pagina("a.tsv")
        _, caso = self._caso(
            self._externo("A", pagina=completo),
            self._externo("B", pagina=completo),
            self._externo("sur", pagina=parcial, criticos=2),
        )
        dag = componer_desde_externos(caso)
        self.assertIs(dag.veredicto, _V.FRONTERA_ROTA)
        self.assertFalse(dag.conservado)
        self.assertIn("sur->N", dag.ramas_no_soportadas)
        self.assertIn("sur->N | frontera:rota", " ".join(dag.tramos_no_soportados))
        digests = {etiqueta: digesto for etiqueta, _fuente, digesto in procedencia_de_externos(caso)}
        self.assertEqual(dict(dag.metadatos)["sur->N"], digests["sur->N"])
        _sys.stderr.write("MEDICION | P-131b | criticos > 0 | frontera_rota | rama nombrada\n")

    def test_p131c_un_recibo_sin_pagina_se_publica_sin_medir_y_no_conserva(self) -> None:
        completo = _pagina("a.tsv", "b.tsv")
        _, caso = self._caso(
            self._externo("A", pagina=completo),
            self._externo("este", pagina=(), no_medidos=3),
        )
        dag = componer_desde_externos(caso)
        self.assertIs(dag.veredicto, _V.NO_MEDIDA)
        self.assertFalse(dag.conservado)
        self.assertFalse(dag.sostiene)
        self.assertIn("este->N", dag.ramas_no_soportadas)
        estados = {frontera.etiqueta: frontera.estado for frontera in dag.fronteras}
        self.assertEqual(estados["este->N"], EstadoDeFrontera.SIN_MEDIR)
        self.assertNotEqual(dag.veredicto, _V.INTACTA)
        _sys.stderr.write("MEDICION | P-131c | recibo sin pagina | sin_medir | 0 verdes\n")

    def test_p131d_un_digesto_externo_manipulado_levanta_antes_de_componer(self) -> None:
        completo = _pagina("a.tsv", "b.tsv")
        _, caso = self._caso(
            self._externo("A", pagina=completo),
            self._externo("B", pagina=completo),
        )
        caso["ramas"][0]["criticos"] = 5
        with self.assertRaises(ContratoViolado):
            componer_desde_externos(caso)
        caso["ramas"][0]["esquema"] = "otro/9"
        caso["ramas"][0]["criticos"] = 0
        with self.assertRaises(ContratoViolado):
            componer_desde_externos(caso)
        _sys.stderr.write("MEDICION | P-131d | digesto manipulado | 2 levantadas\n")

    def test_p131e_el_orden_de_las_ramas_no_cambia_el_dictamen(self) -> None:
        completo = _pagina("a.tsv", "b.tsv")
        parcial = _pagina("a.tsv")
        ramas = [
            self._externo("A", pagina=completo),
            self._externo("B", pagina=completo),
            self._externo("sur", pagina=parcial, criticos=2),
        ]
        _, directo = self._caso(*ramas)
        _, inverso = self._caso(*reversed(ramas))
        uno = componer_desde_externos(directo)
        otro = componer_desde_externos(inverso)
        self.assertEqual(uno.digest(), otro.digest())
        self.assertEqual(uno.metadatos, otro.metadatos)
        sin_fuentes = componer_dag(
            [Recibo(tramos=(Tramo(origen="A", destino="N", veredicto=_V.INTACTA,
                                  pagina_origen=completo.filas,
                                  pagina_destino=completo.filas),)),
             Recibo(tramos=(Tramo(origen="B", destino="N", veredicto=_V.INTACTA,
                                  pagina_origen=completo.filas,
                                  pagina_destino=completo.filas),))],
            "N",
            completo.filas,
        )
        self.assertNotIn("metadatos", a_dict_dag(sin_fuentes))
        _sys.stderr.write("MEDICION | P-131e | orden de ramas | 2 ordenes | 1 digest\n")

    def test_p131f_el_verificador_emitido_no_importa_protocol_y_distingue_rc(self) -> None:
        completo = _pagina("a.tsv", "b.tsv")
        parcial = _pagina("a.tsv")
        sano = self._caso(
            self._externo("A", pagina=completo),
            self._externo("B", pagina=completo),
        )[1]
        roto = self._caso(
            self._externo("A", pagina=completo),
            self._externo("B", pagina=parcial, criticos=1),
        )[1]
        with _tempfile.TemporaryDirectory() as directorio:
            codigo, salida = self._emitir(sano, directorio)
            self.assertEqual(codigo, 0, salida)
            with _io.open(_os.path.join(directorio, "verificar_recibo.py"), encoding="utf-8") as flujo:
                fuente = flujo.read()
            self.assertNotIn("import protocol", fuente)
            self.assertNotIn("from protocol", fuente)
            codigo, salida = self._verificar(directorio)
            self.assertEqual(codigo, 0, salida)
            ruta = _os.path.join(directorio, "recibo_dag.json")
            with _io.open(ruta, "r", encoding="utf-8") as flujo:
                original = _json.load(flujo)
            original["digest_dag"] = "0" * 64
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                _json.dump(original, flujo, ensure_ascii=False, sort_keys=True)
            codigo, salida = self._verificar(directorio)
            self.assertEqual(codigo, 2, salida)
            self.assertIn("REFUTA |", salida)
        with _tempfile.TemporaryDirectory() as directorio:
            codigo, salida = self._emitir(roto, directorio)
            self.assertEqual(codigo, 0, salida)
            codigo, salida = self._verificar(directorio)
            self.assertEqual(codigo, 1, salida)
            self.assertIn("-> frontera_rota", salida)
        _sys.stderr.write("MEDICION | P-131f | verificador emitido | RC 0/1/2 | sin protocol\n")


class TestRedMultietapa(_unittest.TestCase):
    """P-132 — la red: varias convergencias encadenadas y un linaje que no se dobla.

    QUE MIDE. Que `componer_red_dag` no confunda «dos caminos» con «dos
    fuentes»: en un diamante `A1,A2 -> B`, `A1,A2 -> C`, `B,C -> D` la masa es
    dos y la suma ingenua por rama directa es cuatro; la diferencia se publica
    como `doble_conteo` en vez de esconderse. Mide tambien que el borde entre
    etapas se compara contra la pagina que la etapa de arriba declaro, que una
    fuente con dos paginas distintas se publica como contradiccion, y que un
    ciclo o un linaje manipulado levantan en vez de convertirse en red valida.

    LO QUE NO MIDE. Que cada etapa hiciera bien su transformacion —la red
    certifica continuidad de bytes y clausura de fuentes, no correccion—; ni
    que dos raices distintas sean objetos independientes: comparten nombre en
    el grafo y la red no reconstruye quien copio a quien.
    """

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str], **extra):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes],
            nodo,
            pagina.filas,
            **extra,
        )

    def _diamante(self):
        pagina = _pagina("a.tsv", "b.tsv")
        return (
            pagina,
            self._etapa("B", pagina, ("A1", "A2")),
            self._etapa("C", pagina, ("A1", "A2")),
            self._etapa("D", pagina, ("B", "C")),
        )

    def test_p132a_el_diamante_cuenta_cada_fuente_una_vez(self) -> None:
        pagina, b, c, d = self._diamante()
        red = componer_red_dag((b, c, d))
        self.assertIs(red.veredicto, _V.INTACTA)
        self.assertTrue(red.conservado)
        self.assertTrue(red.sostiene)
        self.assertEqual(red.nodo, "D")
        self.assertEqual(red.fuentes_raiz, ("A1", "A2"))
        self.assertEqual(red.masa, 2)
        self.assertEqual(red.masa_ingenua, 4)
        self.assertEqual(red.masa_ingenua - red.masa, 2)
        self.assertEqual(dict(red.linaje)["D"], ("A1", "A2"))
        self.assertEqual(len(red.fronteras), 2)
        self.assertTrue(all(frontera.cierra for frontera in red.fronteras))
        self.assertIn("doble conteo 2", "\n".join(red.lineas()))
        self.assertEqual(red.digest_consumidor, pagina.digest)
        _sys.stderr.write("MEDICION | P-132a | diamante | masa 2 | ingenua 4 | doble 2\n")

    def test_p132b_la_cadena_propaga_el_linaje_y_no_dobla_la_raiz(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        b = self._etapa("B", pagina, ("A1", "A2"))
        d = self._etapa("D", pagina, ("B", "A3"))
        red = componer_red_dag((d, b))
        self.assertIs(red.veredicto, _V.INTACTA)
        self.assertEqual(dict(red.linaje)["B"], ("A1", "A2"))
        self.assertEqual(dict(red.linaje)["D"], ("A1", "A2", "A3"))
        self.assertEqual(red.fuentes_raiz, ("A1", "A2", "A3"))
        self.assertEqual(red.masa, 3)
        self.assertEqual(red.masa_ingenua, 3)
        self.assertEqual(red.masa_ingenua - red.masa, 0)
        self.assertEqual(len(red.fronteras), 1)
        self.assertTrue(red.fronteras[0].cierra)
        _sys.stderr.write("MEDICION | P-132b | cadena | linaje 3 | doble 0\n")

    def test_p132c_un_ciclo_o_una_red_mal_formada_levanta(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        b = componer_dag(
            [_salto("C", "B", pagina), _salto("A1", "B", pagina)], "B", pagina.filas
        )
        c = componer_dag(
            [_salto("B", "C", pagina), _salto("A2", "C", pagina)], "C", pagina.filas
        )
        d = componer_dag(
            [_salto("B", "D", pagina), _salto("A3", "D", pagina)], "D", pagina.filas
        )
        with self.assertRaises(ContratoViolado) as ciclo:
            componer_red_dag((b, c, d), nodo="D")
        self.assertIn("ciclo", str(ciclo.exception))
        sano = self._etapa("B", pagina, ("A1", "A2"))
        with self.assertRaises(ContratoViolado):
            componer_red_dag((sano,))
        with self.assertRaises(ContratoViolado):
            componer_red_dag((sano, self._etapa("B", pagina, ("A3", "A4"))))
        _sys.stderr.write("MEDICION | P-132c | ciclo y red mal formada | 3 levantadas\n")

    def test_p132d_el_digest_no_depende_del_orden_de_etapas_ni_de_ramas(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        b = self._etapa("B", pagina, ("A1", "A2"))
        c = self._etapa("C", pagina, ("A1", "A2"))
        d = self._etapa("D", pagina, ("B", "C"))
        directo = componer_red_dag((b, c, d))
        permutado = componer_red_dag(
            (
                self._etapa("D", pagina, ("C", "B")),
                self._etapa("C", pagina, ("A2", "A1")),
                self._etapa("B", pagina, ("A2", "A1")),
            )
        )
        self.assertEqual(directo.digest(), permutado.digest())
        self.assertEqual(a_dict_red(directo), a_dict_red(permutado))
        self.assertEqual(directo.lineas(), permutado.lineas())
        _sys.stderr.write("MEDICION | P-132d | orden de etapas | 2 ordenes | 1 digest\n")

    def test_p132e_un_linaje_publicado_a_mano_no_se_vuelve_red_valida(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag((b, c, d))
        datos = _json.loads(_json.dumps(a_dict_red(red)))
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        mutaciones = (
            {"fuentes_raiz": ["Z"]},
            {"masa": 99},
            {"masa_ingenua": 99},
            {"doble_conteo": 0},
            {"linaje": {"B": ["A1", "A2"], "C": ["A1", "A2"], "D": ["Z"]}},
            {"digest_red": "0" * 64},
        )
        for mutacion in mutaciones:
            mutado = _json.loads(_json.dumps(datos))
            mutado.update(mutacion)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(mutado)
        mutado = _json.loads(_json.dumps(datos))
        mutado["etapas"][0]["dag"]["ramas"][0]["frontera"]["estado"] = "rota"
        with self.assertRaises(ContratoViolado):
            desde_dict_red(mutado)
        _sys.stderr.write("MEDICION | P-132e | linaje manipulado | 7 mutaciones | 7 levantadas\n")

    def test_p132f_una_fuente_con_dos_paginas_se_publica_como_contradiccion(self) -> None:
        una = _pagina("a.tsv", "b.tsv")
        otra = _otra_pagina("a.tsv", "b.tsv")
        b = self._etapa("B", una, ("A", "A2"))
        c = self._etapa("C", otra, ("A", "A3"))
        d = componer_dag(
            [_salto("B", "D", una), _salto("C", "D", otra, una)], "D", una.filas
        )
        red = componer_red_dag((b, c, d))
        esperado = ("A", tuple(sorted((una.digest, otra.digest))))
        self.assertEqual(red.contradicciones, (esperado,))
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        self.assertFalse(red.conservado)
        self.assertFalse(red.sostiene)
        self.assertEqual(red.fuentes_raiz, ("A", "A2", "A3"))
        self.assertEqual(red.masa, 3)
        self.assertEqual(red.masa_ingenua, 4)
        self.assertIn("fuente | A | 2 paginas distintas", "\n".join(red.lineas()))
        _sys.stderr.write("MEDICION | P-132f | fuente contradictoria | A | 2 digests\n")

    def test_p132g_el_borde_roto_se_publica_y_lo_mal_formado_levanta(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        otra = _otra_pagina("a.tsv", "b.tsv")
        b = self._etapa("B", pagina, ("A1", "A2"))
        c = self._etapa("C", pagina, ("A1", "A2"))
        d = componer_dag(
            [_salto("B", "D", pagina), _salto("C", "D", otra, pagina)], "D", pagina.filas
        )
        red = componer_red_dag((b, c, d))
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        self.assertFalse(red.conservado)
        self.assertFalse(red.sostiene)
        rotas = {frontera.etiqueta: frontera for frontera in red.fronteras if not frontera.cierra}
        self.assertEqual(set(rotas), {"C->D"})
        self.assertEqual(rotas["C->D"].esperado, pagina.digest)
        self.assertEqual(rotas["C->D"].leido, otra.digest)
        con_salida = self._etapa(
            "B", pagina, ("A1", "A2"), salida=_salto("B", "F", pagina)
        )
        with self.assertRaises(ContratoViolado):
            componer_red_dag((con_salida, c, d))
        suelta = self._etapa("E", pagina, ("A4", "A5"))
        with self.assertRaises(ContratoViolado):
            componer_red_dag((b, c, d, suelta), nodo="D")
        _sys.stderr.write("MEDICION | P-132g | borde roto | C->D | 2 levantadas\n")

    def test_p132h_el_json_ida_y_vuelta_conserva_la_red_o_levanta(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag((b, c, d))
        datos = a_dict_red(red)
        self.assertEqual(datos["formato"], FORMATO_RED)
        texto = _json.dumps(datos, ensure_ascii=False, sort_keys=True, indent=2)
        self.assertEqual(
            texto, _json.dumps(a_dict_red(red), ensure_ascii=False, sort_keys=True, indent=2)
        )
        vuelta = desde_dict_red(_json.loads(texto))
        self.assertEqual(vuelta.digest(), red.digest())
        self.assertEqual(a_dict_red(vuelta), datos)
        self.assertIs(vuelta.veredicto, red.veredicto)
        self.assertEqual(vuelta.masa, 2)
        mutado = _json.loads(texto)
        mutado["etapas"][2]["dag"]["digest_dag"] = "0" * 64
        with self.assertRaises(ContratoViolado):
            desde_dict_red(mutado)
        _sys.stderr.write("MEDICION | P-132h | ida y vuelta | 2 corridas | 1 digest\n")


class TestFlujoDeRed(_unittest.TestCase):
    """P-133 — el caudal: la red deja de hablar solo de bytes y cuenta el lote.

    QUE MIDE. Que `componer_red_dag` acepte una particion cuantitativa por borde
    activo del nodo final, con enteros exactos, y que la publique sin
    normalizarla: un diamante `60 + 40 = 100` cierra con `delta_flujo = 0`; una
    merma `60 + 35 = 95` publica `delta_flujo = -5` y una inflacion fantasma
    `60 + 45 = 105` publica `+5`, las dos con `frontera_rota`. Mide tambien que
    un total correcto con una rama sustituida (`65 + 35 = 100`) **no** es la
    particion declarada —la suma cuadra y la red sigue rota—, que `float`,
    `bool` y cantidades negativas levantan, que el orden de las ramas no cambia
    el digest y que el JSON manipulado no se vuelve red valida por la puerta de
    atras.

    LO QUE NO MIDE. Que el lote exista fisicamente ni que alguien lo haya
    pesado: la red compara lo declarado con lo entregado, y si ambos numeros los
    escribio el mismo proceso, el caudal no gana testigo. Tampoco mide que la
    unidad sea la misma entre ramas: `60` y `40` no llevan unidad en el recibo.
    """

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str], **extra):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes],
            nodo,
            pagina.filas,
            **extra,
        )

    def _diamante(self):
        pagina = _pagina("a.tsv", "b.tsv")
        return (
            pagina,
            self._etapa("B", pagina, ("A1", "A2")),
            self._etapa("C", pagina, ("A1", "A2")),
            self._etapa("D", pagina, ("B", "C")),
        )

    def _flujo(self, b: int, c: int, b_entregado: int = None, c_entregado: int = None):
        return FlujoDeRed(
            (
                CaudalDeRama("B->D", b, b if b_entregado is None else b_entregado),
                CaudalDeRama("C->D", c, c if c_entregado is None else c_entregado),
            )
        )

    def test_p133a_la_particion_que_cuadra_cierra_con_delta_cero(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag((b, c, d), flujo=self._flujo(60, 40))
        self.assertIs(red.veredicto, _V.INTACTA)
        self.assertTrue(red.conservado)
        self.assertTrue(red.sostiene)
        self.assertTrue(red.caudal_medido)
        self.assertTrue(red.cierra_flujo)
        self.assertEqual(red.cantidad_declarada, 100)
        self.assertEqual(red.cantidad_entregada, 100)
        self.assertEqual(red.delta_flujo, 0)
        self.assertEqual(
            [rama.delta for rama in red.flujo.ramas], [0, 0]
        )
        lineas = "\n".join(red.lineas())
        self.assertIn("flujo | declarado 100 | entregado 100 | delta_flujo 0 | cierra", lineas)
        # La red sin caudal conserva la forma del anillo 5: no inventa la clave.
        sin_caudal = componer_red_dag((b, c, d))
        self.assertNotIn("flujo", a_dict_red(sin_caudal))
        self.assertFalse(sin_caudal.caudal_medido)
        self.assertIsNone(sin_caudal.delta_flujo)
        _sys.stderr.write("MEDICION | P-133a | particion | 60+40 | delta 0 | cierra\n")

    def test_p133b_la_merma_se_publica_como_delta_negativo_exacto(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag((b, c, d), flujo=self._flujo(60, 40, 60, 35))
        self.assertEqual(red.delta_flujo, -5)
        self.assertFalse(red.cierra_flujo)
        self.assertFalse(red.conservado)
        self.assertFalse(red.sostiene)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        self.assertIn(
            "flujo | declarado 100 | entregado 95 | delta_flujo -5 | rota",
            "\n".join(red.lineas()),
        )
        _sys.stderr.write("MEDICION | P-133b | merma | 60+35 | delta -5\n")

    def test_p133c_la_inflacion_fantasma_se_publica_como_delta_positivo(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag((b, c, d), flujo=self._flujo(60, 40, 60, 45))
        self.assertEqual(red.delta_flujo, 5)
        self.assertFalse(red.cierra_flujo)
        self.assertFalse(red.conservado)
        self.assertFalse(red.sostiene)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        self.assertIn(
            "flujo | declarado 100 | entregado 105 | delta_flujo 5 | rota",
            "\n".join(red.lineas()),
        )
        _sys.stderr.write("MEDICION | P-133c | inflacion | 60+45 | delta 5\n")

    def test_p133d_float_bool_negativo_o_no_entero_levantan(self) -> None:
        for crudo in (60.0, True, False, -1, "60", None):
            with self.assertRaises(ContratoViolado):
                CaudalDeRama("B->D", crudo, 60)
            with self.assertRaises(ContratoViolado):
                CaudalDeRama("B->D", 60, crudo)
        with self.assertRaises(ContratoViolado):
            CaudalDeRama("  ", 60, 60)
        _, b, c, d = self._diamante()
        with self.assertRaises(ContratoViolado):
            componer_red_dag((b, c, d), flujo=object())  # type: ignore[arg-type]
        _sys.stderr.write("MEDICION | P-133d | caudal mal tipado | 13 levantadas\n")

    def test_p133e_el_orden_de_las_ramas_no_cambia_el_digest(self) -> None:
        _, b, c, d = self._diamante()
        directo = componer_red_dag((b, c, d), flujo=self._flujo(60, 40))
        permutado = componer_red_dag(
            (b, c, d),
            flujo=FlujoDeRed(
                (
                    CaudalDeRama("C->D", 40, 40),
                    CaudalDeRama("B->D", 60, 60),
                )
            ),
        )
        self.assertEqual(directo.digest(), permutado.digest())
        self.assertEqual(a_dict_red(directo), a_dict_red(permutado))
        self.assertEqual(directo.lineas(), permutado.lineas())
        with self.assertRaises(ContratoViolado):
            FlujoDeRed(
                (
                    CaudalDeRama("B->D", 60, 60),
                    CaudalDeRama("B->D", 40, 40),
                )
            )
        _sys.stderr.write("MEDICION | P-133e | orden de ramas | 2 ordenes | 1 digest\n")

    def test_p133f_el_caudal_manipulado_en_json_levanta(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag((b, c, d), flujo=self._flujo(60, 40))
        datos = _json.loads(_json.dumps(a_dict_red(red)))
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        mutaciones = (
            {"flujo": None},
            {"flujo": {"cantidad_declarada": 100}},
            {"flujo": {"ramas": []}},
            {"flujo": {"ramas": [{"etiqueta": "B->D", "cantidad_declarada": 100, "cantidad_entregada": 100}]}},
        )
        for mutacion in mutaciones:
            mutado = _json.loads(_json.dumps(datos))
            mutado.update(mutacion)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(mutado)
        for etiqueta, campo, valor in (
            ("B->D", "cantidad_declarada", 59),
            ("B->D", "cantidad_entregada", 61),
            ("C->D", "delta", 1),
        ):
            mutado = _json.loads(_json.dumps(datos))
            rama = next(
                rama for rama in mutado["flujo"]["ramas"] if rama["etiqueta"] == etiqueta
            )
            rama[campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(mutado)
        mutado = _json.loads(_json.dumps(datos))
        mutado["flujo"]["delta_flujo"] = 0
        mutado["flujo"]["cierra"] = True
        mutado["flujo"]["ramas"][0]["cantidad_entregada"] = 61
        with self.assertRaises(ContratoViolado):
            desde_dict_red(mutado)
        _sys.stderr.write("MEDICION | P-133f | caudal manipulado | 7 mutaciones | 7 levantadas\n")

    def test_p133g_el_caudal_cubre_exactamente_los_bordes_del_nodo_final(self) -> None:
        _, b, c, d = self._diamante()
        completo = self._flujo(60, 40)
        with self.assertRaises(ContratoViolado):
            componer_red_dag(
                (b, c, d),
                flujo=FlujoDeRed((CaudalDeRama("B->D", 100, 100),)),
            )
        with self.assertRaises(ContratoViolado):
            componer_red_dag(
                (b, c, d),
                flujo=FlujoDeRed(
                    (
                        CaudalDeRama("B->D", 60, 60),
                        CaudalDeRama("C->D", 40, 40),
                        CaudalDeRama("E->D", 1, 1),
                    )
                ),
            )
        # La red con caudal rechaza el caudal ajeno aunque su diga cubrirlo.
        sin_caudal = componer_red_dag((b, c, d))
        self.assertNotIn("flujo", a_dict_red(sin_caudal))
        # Una rama declarada con el nombre de otra etapa no es un borde del final.
        with self.assertRaises(ContratoViolado):
            componer_red_dag(
                (b, c, d),
                flujo=FlujoDeRed(
                    (
                        CaudalDeRama("A1->D", 60, 60),
                        CaudalDeRama("A2->D", 40, 40),
                    )
                ),
            )
        self.assertTrue(completo.cierra)
        _sys.stderr.write("MEDICION | P-133g | cobertura del caudal | 3 levantadas\n")

    def test_p133h_una_sustitucion_con_total_igual_no_es_conservacion(self) -> None:
        _, b, c, d = self._diamante()
        # 65 + 35 = 100: la suma cuadra y la particion declarada no. La red no
        # puede llamar conservado a un lote que cambio de rama.
        red = componer_red_dag((b, c, d), flujo=self._flujo(60, 40, 65, 35))
        self.assertEqual(red.cantidad_declarada, 100)
        self.assertEqual(red.cantidad_entregada, 100)
        self.assertEqual(red.delta_flujo, 0)
        self.assertFalse(red.flujo.cierra)
        self.assertFalse(red.cierra_flujo)
        self.assertFalse(red.conservado)
        self.assertFalse(red.sostiene)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        lineas = "\n".join(red.lineas())
        self.assertIn("delta_flujo 0 | rota", lineas)
        self.assertEqual([rama.delta for rama in red.flujo.ramas], [5, -5])
        _sys.stderr.write(
            "MEDICION | P-133h | sustitucion | 65+35=100 | delta 0 | rota\n"
        )


class TestRedTipada(_unittest.TestCase):
    """P-134 — el caudal por `(sku, unidad)`, la incidencia y la procedencia.

    QUE MIDE. Que el anillo 6 no pueda cerrar un lote cambiando un SKU por otro:
    `SKU-A: -5` y `SKU-B: +5` suman cero en el escalar y no se compensan en la
    fibra. Mide tambien que dos unidades del mismo SKU sean una obstruccion y no
    una conversion implicita, que `partial_1` tenga rango exacto sin `float`, que
    `grados_libertad_no_medidos` cuente las sustituciones que el auditor todavia
    no puede descartar, y que la procedencia por borde viaje dentro del digesto.
    """

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _diamante(self):
        pagina = _pagina("a.tsv", "b.tsv")
        return (
            pagina,
            self._etapa("B", pagina, ("A1", "A2")),
            self._etapa("C", pagina, ("A1", "A2")),
            self._etapa("D", pagina, ("B", "C")),
        )

    def _partida(
        self,
        etiqueta: str,
        sku: str,
        unidad: str,
        declarado: int,
        entregado: int,
        actor_declarante: str = "",
        actor_receptor: str = "",
    ) -> PartidaTipada:
        return PartidaTipada(
            etiqueta,
            sku,
            unidad,
            declarado,
            entregado,
            actor_declarante,
            actor_receptor,
        )

    def _tipado(self, partidas: Sequence[Tuple[str, str, str, int, int]]) -> FlujoTipado:
        return FlujoTipado(
            tuple(self._partida(*partida) for partida in partidas)
        )

    def _sustitucion(self, b, c, d) -> "ReciboRed":
        return componer_red_dag(
            (b, c, d),
            flujo_tipado=self._tipado(
                (
                    ("B->D", "SKU-A", "pieza", 10, 5),
                    ("B->D", "SKU-B", "pieza", 5, 10),
                    ("C->D", "SKU-A", "pieza", 10, 10),
                    ("C->D", "SKU-B", "pieza", 5, 5),
                )
            ),
        )

    def test_p134a_la_sustitucion_entre_skus_no_se_compensa(self) -> None:
        _, b, c, d = self._diamante()
        red = self._sustitucion(b, c, d)
        self.assertEqual(red.cantidad_declarada, 30)
        self.assertEqual(red.cantidad_entregada, 30)
        self.assertEqual(red.delta_flujo, 0)
        self.assertEqual(
            red.delta_por_tipo,
            (
                ("SKU-A", "pieza", 20, 15, -5),
                ("SKU-B", "pieza", 10, 15, 5),
            ),
        )
        self.assertFalse(red.flujo_tipado.cierra)
        self.assertFalse(red.cierra_flujo)
        self.assertFalse(red.conservado)
        self.assertFalse(red.sostiene)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        lineas = "\n".join(red.lineas())
        self.assertIn("tipo | SKU-A | pieza | declarado 20 | entregado 15 | delta -5", lineas)
        self.assertIn("tipo | SKU-B | pieza | declarado 10 | entregado 15 | delta +5", lineas)
        _sys.stderr.write(
            "MEDICION | P-134a | sustitucion entre skus | total 0 | A -5 | B +5 | rota\n"
        )

    def test_p134b_dos_unidades_del_mismo_sku_son_una_obstruccion(self) -> None:
        with self.assertRaises(ContratoViolado) as unidad:
            FlujoTipado(
                (
                    self._partida("B->D", "SKU-A", "pieza", 10, 10),
                    self._partida("C->D", "SKU-A", "CAJA", 10, 10),
                )
            )
        self.assertIn("unidades incompatibles", str(unidad.exception))
        # La unidad se canoniza, pero no se convierte: `Caja` y `caja` son la
        # misma unidad; `caja` y `pieza` no lo son.
        una = FlujoTipado(
            (
                self._partida("B->D", "SKU-A", " Caja ", 10, 10),
                self._partida("C->D", "SKU-A", "caja", 10, 10),
            )
        )
        self.assertEqual(una.tipos, (("SKU-A", "caja"),))
        _sys.stderr.write(
            "MEDICION | P-134b | unidades | 1 obstruccion | 1 canonizacion\n"
        )

    def test_p134c_el_diamante_con_todos_los_bordes_medidos_no_tiene_grados_libres(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag(
            (b, c, d),
            flujo_tipado=self._tipado(
                (
                    ("A1->B", "SKU-A", "pieza", 10, 10),
                    ("A2->B", "SKU-A", "pieza", 10, 10),
                    ("A1->C", "SKU-A", "pieza", 10, 10),
                    ("A2->C", "SKU-A", "pieza", 10, 10),
                    ("B->D", "SKU-A", "pieza", 20, 20),
                    ("C->D", "SKU-A", "pieza", 20, 20),
                )
            ),
        )
        self.assertEqual(red.grados_libertad_no_medidos, 0)
        incidencia = red.incidencia
        assert incidencia is not None
        self.assertEqual(incidencia["sin_medir"], [])
        self.assertEqual(incidencia["rango_sin_medir"], 0)
        self.assertEqual(incidencia["nucleo"], 2)
        self.assertEqual(incidencia["columnas"] - incidencia["rango"], 2)
        self.assertIs(red.veredicto, _V.INTACTA)
        _sys.stderr.write(
            "MEDICION | P-134c | diamante medido | bordes 6 | grados 0\n"
        )

    def test_p134d_el_borde_sin_medir_deja_un_grado_de_libertad(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag(
            (b, c, d),
            flujo_tipado=self._tipado(
                (
                    ("B->D", "SKU-A", "pieza", 20, 20),
                    ("C->D", "SKU-A", "pieza", 20, 20),
                )
            ),
        )
        incidencia = red.incidencia
        assert incidencia is not None
        self.assertEqual(
            incidencia["sin_medir"],
            ["A1->B", "A1->C", "A2->B", "A2->C"],
        )
        self.assertEqual(incidencia["rango_sin_medir"], 3)
        self.assertEqual(incidencia["grados_libertad_no_medidos"], 1)
        self.assertEqual(red.grados_libertad_no_medidos, 1)
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        _sys.stderr.write(
            "MEDICION | P-134d | borde sin medir | 4 sin medir | grados 1\n"
        )

    def test_p134e_la_procedencia_manipulada_no_revalida(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag(
            (b, c, d),
            flujo_tipado=FlujoTipado(
                tuple(
                    self._partida(
                        etiqueta,
                        sku,
                        "pieza",
                        declarado,
                        entregado,
                        "bodega",
                        "canal",
                    )
                    for etiqueta, sku, declarado, entregado in (
                        ("B->D", "SKU-A", 20, 20),
                        ("C->D", "SKU-B", 20, 20),
                    )
                )
            ),
        )
        datos = _json.loads(_json.dumps(a_dict_red(red)))
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        mutaciones: List[Dict[str, object]] = []
        mutado = _json.loads(_json.dumps(datos))
        mutado["flujo_tipado"]["partidas"][0]["actor_declarante"] = "otro"
        mutaciones.append(mutado)
        mutado = _json.loads(_json.dumps(datos))
        mutado["flujo_tipado"]["partidas"][0]["actor_receptor"] = ""
        mutaciones.append(mutado)
        mutado = _json.loads(_json.dumps(datos))
        mutado["flujo_tipado"]["por_tipo"][0]["delta_flujo"] = 1
        mutaciones.append(mutado)
        mutado = _json.loads(_json.dumps(datos))
        mutado["incidencia"]["matriz"][0][0] = 1
        mutaciones.append(mutado)
        for mutado in mutaciones:
            with self.assertRaises(ContratoViolado):
                desde_dict_red(mutado)
        _sys.stderr.write(
            "MEDICION | P-134e | procedencia manipulada | 4 mutaciones | 4 levantadas\n"
        )

    def test_p134f_el_orden_y_la_canonizacion_no_cambian_el_digest(self) -> None:
        _, b, c, d = self._diamante()
        directo = componer_red_dag(
            (b, c, d),
            flujo_tipado=self._tipado(
                (
                    ("B->D", "SKU-A", "Pieza", 20, 20),
                    ("C->D", "SKU-B", " PIEZA ", 20, 20),
                )
            ),
        )
        inverso = componer_red_dag(
            (b, c, d),
            flujo_tipado=self._tipado(
                (
                    ("C->D", "SKU-B", "pieza", 20, 20),
                    ("B->D", "SKU-A", "pieza", 20, 20),
                )
            ),
        )
        self.assertEqual(directo.digest(), inverso.digest())
        self.assertEqual(a_dict_red(directo), a_dict_red(inverso))
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                (
                    self._partida("B->D", "SKU-A", "pieza", 20, 20),
                    self._partida("B->D", "SKU-A", "pieza", 20, 20),
                )
            )
        _sys.stderr.write(
            "MEDICION | P-134f | orden y canonizacion | 2 ordenes | 1 digest\n"
        )

    def test_p134g_el_caudal_tipado_cubre_el_final_y_no_nombra_bordes_ajenos(self) -> None:
        _, b, c, d = self._diamante()
        with self.assertRaises(ContratoViolado):
            componer_red_dag(
                (b, c, d),
                flujo_tipado=self._tipado((("B->D", "SKU-A", "pieza", 20, 20),)),
            )
        for etiqueta in ("E->D", "A1->D"):
            with self.assertRaises(ContratoViolado):
                componer_red_dag(
                    (b, c, d),
                    flujo_tipado=self._tipado(
                        (
                            ("B->D", "SKU-A", "pieza", 20, 20),
                            ("C->D", "SKU-A", "pieza", 20, 20),
                            (etiqueta, "SKU-A", "pieza", 1, 1),
                        )
                    ),
                )
        with self.assertRaises(ContratoViolado):
            componer_red_dag(
                (b, c, d),
                flujo=FlujoDeRed(
                    (
                        CaudalDeRama("B->D", 20, 20),
                        CaudalDeRama("C->D", 20, 20),
                    )
                ),
                flujo_tipado=self._tipado(
                    (
                        ("B->D", "SKU-A", "pieza", 20, 20),
                        ("C->D", "SKU-A", "pieza", 20, 20),
                    )
                ),
            )
        _sys.stderr.write(
            "MEDICION | P-134g | cobertura tipada | 4 levantadas\n"
        )

    def test_p134h_los_anillos_5_y_6_conservan_su_forma(self) -> None:
        _, b, c, d = self._diamante()
        sin_caudal = a_dict_red(componer_red_dag((b, c, d)))
        self.assertNotIn("flujo", sin_caudal)
        self.assertNotIn("flujo_tipado", sin_caudal)
        self.assertNotIn("incidencia", sin_caudal)
        self.assertIsNone(componer_red_dag((b, c, d)).grados_libertad_no_medidos)
        escalar = a_dict_red(
            componer_red_dag(
                (b, c, d),
                flujo=FlujoDeRed(
                    (
                        CaudalDeRama("B->D", 20, 20),
                        CaudalDeRama("C->D", 20, 20),
                    )
                ),
            )
        )
        self.assertIn("flujo", escalar)
        self.assertNotIn("flujo_tipado", escalar)
        self.assertNotIn("incidencia", escalar)
        tipado = a_dict_red(
            componer_red_dag(
                (b, c, d),
                flujo_tipado=self._tipado(
                    (
                        ("B->D", "SKU-A", "pieza", 20, 20),
                        ("C->D", "SKU-A", "pieza", 20, 20),
                    )
                ),
            )
        )
        self.assertNotIn("flujo", tipado)
        self.assertIn("flujo_tipado", tipado)
        self.assertIn("incidencia", tipado)
        _sys.stderr.write(
            "MEDICION | P-134h | compatibilidad | anillo 5/6/7 | 3 formas\n"
        )

    def test_p134i_la_matriz_de_incidencia_es_un_borde_exacto(self) -> None:
        _, b, c, d = self._diamante()
        red = componer_red_dag(
            (b, c, d),
            flujo_tipado=self._tipado(
                (
                    ("B->D", "SKU-A", "pieza", 20, 20),
                    ("C->D", "SKU-A", "pieza", 20, 20),
                )
            ),
        )
        incidencia = red.incidencia
        assert incidencia is not None
        matriz = incidencia["matriz"]
        assert isinstance(matriz, list)
        self.assertEqual(len(matriz), incidencia["filas"])
        self.assertEqual(incidencia["filas"], len(incidencia["vertices"]))
        self.assertEqual(incidencia["columnas"], len(incidencia["bordes"]))
        self.assertEqual(incidencia["vertices"], sorted(incidencia["vertices"]))
        self.assertEqual(
            [borde["etiqueta"] for borde in incidencia["bordes"]],
            sorted(borde["etiqueta"] for borde in incidencia["bordes"]),
        )
        for columna in range(incidencia["columnas"]):
            valores = [fila[columna] for fila in matriz]  # type: ignore[index]
            self.assertEqual(sum(valores), 0)
            self.assertEqual(valores.count(-1), 1)
            self.assertEqual(valores.count(1), 1)
            self.assertTrue(set(valores) <= {-1, 0, 1})
        self.assertEqual(
            incidencia["rango"] + incidencia["nucleo"], incidencia["columnas"]
        )
        self.assertEqual(
            incidencia["rango_sin_medir"] + incidencia["grados_libertad_no_medidos"],
            len(incidencia["sin_medir"]),
        )
        _sys.stderr.write(
            "MEDICION | P-134i | incidencia | columnas 6 | rango 4 | nucleo 2\n"
        )

    def test_p134j_el_dictamen_tipado_revalida_y_nombra_la_fibra_rota(self) -> None:
        _, b, c, d = self._diamante()
        red = self._sustitucion(b, c, d)
        datos = a_dict_red(red)
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.digest(), red.digest())
        self.assertIs(datos["veredicto"], "frontera_rota")
        self.assertFalse(datos["conservado"])
        self.assertFalse(datos["flujo_tipado"]["cierra"])
        self.assertEqual(
            [
                (tipo["sku"], tipo["delta_flujo"])
                for tipo in datos["flujo_tipado"]["por_tipo"]
            ],
            [("SKU-A", -5), ("SKU-B", 5)],
        )
        lineas = "\n".join(vuelta.lineas())
        self.assertIn("flujo tipado |", lineas)
        self.assertIn("incidencia |", lineas)
        _sys.stderr.write(
            "MEDICION | P-134j | dictamen tipado | A -5 | B +5 | frontera_rota\n"
        )


class TestRedAnillo8(_unittest.TestCase):
    """P-135 — conservacion nodal, pivotes explicitos y conversion de unidades.

    QUE MIDE. Que un vertice interior con `partial_1 f != 0` no se esconda
    detras de una frontera final cuadrada; que las columnas libres de Bareiss
    sean una base explicita del nucleo sin medir y que medirlas lo cierre; y que
    una conversion declarada multiplique de forma entera y exacta, mientras que
    dos unidades sin regla sigan siendo una obstruccion.
    """

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _diamante(self):
        pagina = _pagina("a.tsv", "b.tsv")
        return (
            pagina,
            self._etapa("B", pagina, ("A1", "A2")),
            self._etapa("C", pagina, ("A1", "A2")),
            self._etapa("D", pagina, ("B", "C")),
        )

    def _partida(
        self,
        etiqueta: str,
        sku: str,
        unidad: str,
        declarado: int,
        entregado: int,
    ) -> PartidaTipada:
        return PartidaTipada(etiqueta, sku, unidad, declarado, entregado)

    def _red(
        self,
        etapas,
        partidas: Sequence[Tuple[str, str, str, int, int]],
        conversiones: Sequence[ConversionUnidad] = (),
    ) -> "ReciboRed":
        return componer_red_dag(
            etapas,
            flujo_tipado=FlujoTipado(
                tuple(self._partida(*partida) for partida in partidas),
                tuple(conversiones),
            ),
        )

    def _cuadrada(self, etapas):
        return self._red(
            etapas,
            (
                ("A1->B", "SKU-1", "pieza", 10, 10),
                ("A2->B", "SKU-1", "pieza", 10, 10),
                ("A1->C", "SKU-1", "pieza", 10, 10),
                ("A2->C", "SKU-1", "pieza", 10, 10),
                ("B->D", "SKU-1", "pieza", 20, 20),
                ("C->D", "SKU-1", "pieza", 20, 20),
            ),
        )

    def test_p135a_la_fuga_interior_no_se_esconde_en_una_frontera_cuadrada(
        self,
    ) -> None:
        _, b, c, d = self._diamante()
        # B recibe 20 y entrega 15: el nodo final sigue sumando 35 = 15 + 20.
        red = self._red(
            (b, c, d),
            (
                ("A1->B", "SKU-1", "pieza", 10, 10),
                ("A2->B", "SKU-1", "pieza", 10, 10),
                ("A1->C", "SKU-1", "pieza", 10, 10),
                ("A2->C", "SKU-1", "pieza", 10, 10),
                ("B->D", "SKU-1", "pieza", 15, 15),
                ("C->D", "SKU-1", "pieza", 20, 20),
            ),
        )
        self.assertEqual(red.nodos_con_fuga, (("B", "SKU-1", "pieza", 5),))
        # Cada partida cierra y el total tambien: la fuga es nodal, no escalar.
        self.assertTrue(red.flujo_tipado.cierra)
        self.assertEqual(red.delta_flujo, 0)
        self.assertFalse(red.conservado)
        self.assertFalse(red.sostiene)
        self.assertFalse(red.cierra_flujo)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["nodos_con_fuga"],
            [{"nodo": "B", "sku": "SKU-1", "unidad": "pieza", "delta": 5}],
        )
        lineas = "\n".join(red.lineas())
        self.assertIn("fuga nodal | B | SKU-1 | pieza | delta +5", lineas)
        self.assertIn("-> frontera_rota", lineas)
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.digest(), red.digest())
        self.assertEqual(vuelta.nodos_con_fuga, red.nodos_con_fuga)
        _sys.stderr.write(
            "MEDICION | P-135a | fuga nodal B +5 | frontera final 35 | rota\n"
        )

    def test_p135b_los_pivotes_son_la_nulidad_sin_medir_y_cerrarla(self) -> None:
        _, b, c, d = self._diamante()
        internos = ("A1->B", "A1->C", "A2->B", "A2->C")
        finales = (
            ("B->D", "SKU-1", "pieza", 24, 24),
            ("C->D", "SKU-1", "pieza", 24, 24),
        )
        for medida in range(1 << len(internos)):
            medidas = [
                etiqueta
                for posicion, etiqueta in enumerate(internos)
                if medida & (1 << posicion)
            ]
            partidas = list(finales) + [
                (etiqueta, "SKU-1", "pieza", 0, 0) for etiqueta in medidas
            ]
            red = self._red((b, c, d), partidas)
            grados = red.grados_libertad_no_medidos
            assert grados is not None
            self.assertEqual(len(red.pivotes_para_cerrar), grados)
            self.assertEqual(len(set(red.pivotes_para_cerrar)), grados)
            self.assertTrue(
                set(red.pivotes_para_cerrar) <= set(red.incidencia["sin_medir"])
            )
            cerrada = self._red(
                (b, c, d),
                partidas
                + [(etiqueta, "SKU-1", "pieza", 0, 0) for etiqueta in red.pivotes_para_cerrar],
            )
            self.assertEqual(cerrada.grados_libertad_no_medidos, 0)
            self.assertEqual(cerrada.pivotes_para_cerrar, ())
            self.assertNotIn(
                "pivotes_para_cerrar", a_dict_red(cerrada)["incidencia"]
            )
        # El diamante sin medir deja exactamente un grado de libertad.
        _, b, c, d = self._diamante()
        abierto = self._red((b, c, d), finales)
        self.assertEqual(abierto.grados_libertad_no_medidos, 1)
        self.assertEqual(len(abierto.pivotes_para_cerrar), 1)
        _sys.stderr.write(
            "MEDICION | P-135b | 16 subconjuntos del diamante | pivotes = nulidad | cierre 0\n"
        )

    def test_p135c_una_caja_de_doce_piezas_se_suma_en_la_unidad_terminal(
        self,
    ) -> None:
        _, b, c, d = self._diamante()
        red = self._red(
            (b, c, d),
            (
                ("A1->B", "SKU-1", "caja", 1, 1),
                ("A1->C", "SKU-1", "pieza", 12, 12),
                ("B->D", "SKU-1", "caja", 1, 1),
                ("C->D", "SKU-1", "pieza", 12, 12),
            ),
            (ConversionUnidad("SKU-1", "CAJA", "Pieza", 12),),
        )
        self.assertTrue(red.conservado)
        self.assertTrue(red.cierra_flujo)
        self.assertIs(red.veredicto, _V.INTACTA)
        self.assertEqual(
            red.flujo_tipado.por_tipo, (("SKU-1", "pieza", 48, 48, 0),)
        )
        self.assertEqual(
            {
                (partida.etiqueta, partida.unidad, partida.cantidad_declarada)
                for partida in red.flujo_tipado.partidas
            },
            {
                ("A1->B", "pieza", 12),
                ("A1->C", "pieza", 12),
                ("B->D", "pieza", 12),
                ("C->D", "pieza", 12),
            },
        )
        datos = a_dict_red(red)
        self.assertEqual(
            datos["flujo_tipado"]["conversiones"],
            [
                {
                    "sku": "SKU-1",
                    "unidad_origen": "caja",
                    "unidad_destino": "pieza",
                    "factor_entero": 12,
                }
            ],
        )
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-135c | 1 caja = 12 pieza | 48 declarado | 48 entregado\n"
        )

    def test_p135d_la_merma_tras_convertir_sigue_siendo_delta_negativo(
        self,
    ) -> None:
        _, b, c, d = self._diamante()
        red = self._red(
            (b, c, d),
            (
                ("A1->B", "SKU-1", "caja", 1, 1),
                ("A1->C", "SKU-1", "pieza", 12, 12),
                ("B->D", "SKU-1", "caja", 1, 1),
                ("C->D", "SKU-1", "pieza", 12, 11),
            ),
            (ConversionUnidad("SKU-1", "caja", "pieza", 12),),
        )
        self.assertEqual(
            red.flujo_tipado.por_tipo, (("SKU-1", "pieza", 48, 47, -1),)
        )
        self.assertFalse(red.flujo_tipado.cierra)
        self.assertFalse(red.conservado)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        self.assertIn(
            "tipo | SKU-1 | pieza | declarado 48 | entregado 47 | delta -1 | rota",
            "\n".join(red.lineas()),
        )
        _sys.stderr.write("MEDICION | P-135d | conversion con merma | delta -1\n")

    def test_p135e_dos_unidades_sin_regla_siguen_siendo_una_obstruccion(
        self,
    ) -> None:
        _, b, c, d = self._diamante()
        with self.assertRaises(ContratoViolado) as obstruccion:
            self._red(
                (b, c, d),
                (
                    ("A1->B", "SKU-1", "caja", 1, 1),
                    ("A1->C", "SKU-1", "pieza", 12, 12),
                    ("B->D", "SKU-1", "caja", 1, 1),
                    ("C->D", "SKU-1", "pieza", 12, 12),
                ),
            )
        self.assertIn("unidades incompatibles", str(obstruccion.exception))
        _sys.stderr.write(
            "MEDICION | P-135e | caja y pieza sin regla | 1 levantada\n"
        )

    def test_p135f_factor_no_entero_o_no_positivo_levanta(self) -> None:
        rechazados = (0, -1, 1.0, 12.0, True, False, "12", None)
        for factor in rechazados:
            with self.assertRaises(ContratoViolado):
                ConversionUnidad("SKU-1", "caja", "pieza", factor)  # type: ignore[arg-type]
        with self.assertRaises(ContratoViolado):
            ConversionUnidad("  ", "caja", "pieza", 12)
        with self.assertRaises(ContratoViolado):
            ConversionUnidad("SKU-1", "", "pieza", 12)
        with self.assertRaises(ContratoViolado):
            ConversionUnidad("SKU-1", "caja", "caja", 12)
        _sys.stderr.write(
            "MEDICION | P-135f | factor <= 0 y float | 11 levantadas\n"
        )

    def test_p135g_ciclos_origenes_repetidos_y_dos_terminales_levantan(
        self,
    ) -> None:
        partida = self._partida("A1->B", "SKU-1", "caja", 1, 1)
        with self.assertRaises(ContratoViolado) as ciclo:
            FlujoTipado(
                (partida,),
                (
                    ConversionUnidad("SKU-1", "caja", "pieza", 12),
                    ConversionUnidad("SKU-1", "pieza", "caja", 12),
                ),
            )
        self.assertIn("ciclo", str(ciclo.exception))
        with self.assertRaises(ContratoViolado) as repetido:
            FlujoTipado(
                (partida,),
                (
                    ConversionUnidad("SKU-1", "caja", "pieza", 12),
                    ConversionUnidad("SKU-1", "caja", "docena", 12),
                ),
            )
        self.assertIn("dos conversiones", str(repetido.exception))
        with self.assertRaises(ContratoViolado) as ambiguo:
            FlujoTipado(
                (
                    self._partida("A1->B", "SKU-1", "caja", 1, 1),
                    self._partida("A1->C", "SKU-1", "docena", 1, 1),
                ),
                (
                    ConversionUnidad("SKU-1", "caja", "pieza", 12),
                    ConversionUnidad("SKU-1", "docena", "unidad", 12),
                ),
            )
        self.assertIn("unidad canonica", str(ambiguo.exception))
        _sys.stderr.write(
            "MEDICION | P-135g | ciclo, origen repetido y dos terminales | 3 levantadas\n"
        )

    def test_p135h_la_cadena_de_conversiones_multiplica_entero_y_no_orden_depende(
        self,
    ) -> None:
        _, b, c, d = self._diamante()
        partidas = (
            ("A1->B", "SKU-1", "caja", 1, 1),
            ("A1->C", "SKU-1", "pieza", 144, 144),
            ("B->D", "SKU-1", "caja", 1, 1),
            ("C->D", "SKU-1", "pieza", 144, 144),
        )
        reglas = (
            ConversionUnidad("SKU-1", "docena", "pieza", 12),
            ConversionUnidad("SKU-1", "caja", "docena", 12),
        )
        directo = self._red((b, c, d), partidas, reglas)
        permutado = self._red((b, c, d), partidas, tuple(reversed(reglas)))
        self.assertEqual(directo.digest(), permutado.digest())
        self.assertEqual(a_dict_red(directo), a_dict_red(permutado))
        self.assertEqual(
            directo.flujo_tipado.por_tipo, (("SKU-1", "pieza", 576, 576, 0),)
        )
        self.assertEqual(
            [
                (r.unidad_origen, r.unidad_destino, r.factor_entero)
                for r in directo.flujo_tipado.conversiones
            ],
            [("caja", "docena", 12), ("docena", "pieza", 12)],
        )
        _sys.stderr.write(
            "MEDICION | P-135h | 1 caja = 144 pieza | 2 ordenes | 1 digest\n"
        )

    def test_p135i_una_red_sin_fugas_ni_conversiones_conserva_la_forma_del_anillo7(
        self,
    ) -> None:
        _, b, c, d = self._diamante()
        red = self._cuadrada((b, c, d))
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        self.assertEqual(red.nodos_con_fuga, ())
        self.assertEqual(red.grados_libertad_no_medidos, 0)
        datos = a_dict_red(red)
        self.assertNotIn("nodos_con_fuga", datos)
        self.assertNotIn("conversiones", datos["flujo_tipado"])
        self.assertNotIn("pivotes_para_cerrar", datos["incidencia"])
        self.assertEqual(
            set(datos["flujo_tipado"]),
            {
                "cantidad_declarada",
                "cantidad_entregada",
                "delta_flujo",
                "cierra",
                "partidas",
                "por_tipo",
            },
        )
        self.assertEqual(
            set(datos["incidencia"]),
            {
                "vertices",
                "bordes",
                "matriz",
                "filas",
                "columnas",
                "rango",
                "nucleo",
                "sin_medir",
                "rango_sin_medir",
                "grados_libertad_no_medidos",
            },
        )
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.digest(), red.digest())
        self.assertEqual(a_dict_red(vuelta), datos)
        _sys.stderr.write(
            "MEDICION | P-135i | red medida sin reglas | claves anillo7 intactas\n"
        )

    def test_p135j_toda_fuga_pivote_o_factor_manipulado_en_json_levanta(
        self,
    ) -> None:
        _, b, c, d = self._diamante()
        fuga = a_dict_red(
            self._red(
                (b, c, d),
                (
                    ("A1->B", "SKU-1", "pieza", 10, 10),
                    ("A2->B", "SKU-1", "pieza", 10, 10),
                    ("A1->C", "SKU-1", "pieza", 10, 10),
                    ("A2->C", "SKU-1", "pieza", 10, 10),
                    ("B->D", "SKU-1", "pieza", 15, 15),
                    ("C->D", "SKU-1", "pieza", 20, 20),
                ),
            )
        )
        for mutacion in ("delta", "nodo"):
            alterado = _json.loads(_json.dumps(fuga))
            if mutacion == "delta":
                alterado["nodos_con_fuga"][0]["delta"] = 4
            else:
                alterado["nodos_con_fuga"][0]["nodo"] = "C"
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        pivotes = a_dict_red(
            self._red(
                (b, c, d),
                (
                    ("B->D", "SKU-1", "pieza", 24, 24),
                    ("C->D", "SKU-1", "pieza", 24, 24),
                ),
            )
        )
        self.assertIn("pivotes_para_cerrar", pivotes["incidencia"])
        alterado = _json.loads(_json.dumps(pivotes))
        alterado["incidencia"]["pivotes_para_cerrar"] = []
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        conversion = a_dict_red(
            self._red(
                (b, c, d),
                (
                    ("A1->B", "SKU-1", "caja", 1, 1),
                    ("A1->C", "SKU-1", "pieza", 12, 12),
                    ("B->D", "SKU-1", "caja", 1, 1),
                    ("C->D", "SKU-1", "pieza", 12, 12),
                ),
                (ConversionUnidad("SKU-1", "caja", "pieza", 12),),
            )
        )
        alterado = _json.loads(_json.dumps(conversion))
        alterado["flujo_tipado"]["conversiones"][0]["factor_entero"] = 13
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-135j | fuga, pivote y factor manipulados | 4 levantadas\n"
        )


class TestRedAnillo9(_unittest.TestCase):
    """P-136 — un corte ciego no se promedia: se contrae, se resuelve o se rompe.

    QUE MIDE. Que una componente de vertices interiores unida por aristas que
    ninguna partida mide se trate como un solo vertice `U`. Si su borde medido
    no cierra, el residual se publica como `corte_con_fuga` (9a). Si queda borde
    sin medir, el sistema `M x = b`, `x >= 0` se resuelve de forma exacta: sin
    solucion es `obstruccion_positividad`, y una variable con minimo igual a
    maximo es un `flujo_deducido` (9b). La deduccion es informativa; la
    obstruccion y la fuga rompen la frontera.
    """

    _DIGESTO_ANILLO8 = (
        "d194c70f89d4461d410d7da3eaf75ec373b9d3ae9da3c73a65a0eace5df510ab"
    )

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(self, etapas, partidas: Sequence[Tuple[str, str, str, int, int]]) -> "ReciboRed":
        return componer_red_dag(
            etapas,
            flujo_tipado=FlujoTipado(
                tuple(PartidaTipada(*partida) for partida in partidas), ()
            ),
        )

    def _diamante(self):
        pagina = _pagina("a.tsv", "b.tsv")
        return (
            pagina,
            self._etapa("B", pagina, ("A1", "A2")),
            self._etapa("C", pagina, ("A1", "A2")),
            self._etapa("D", pagina, ("B", "C")),
        )

    def _fuga_de_corte(self):
        pagina = _pagina("a.tsv", "b.tsv")
        return (
            pagina,
            self._etapa("B", pagina, ("A1", "A2")),
            self._etapa("C", pagina, ("B", "E")),
            self._etapa("D", pagina, ("C", "F")),
        )

    def test_p136a_el_corte_ciego_se_contrae_y_su_borde_medido_delata_la_fuga(
        self,
    ) -> None:
        pagina, b, c, d = self._fuga_de_corte()
        # B y C son interiores y B->C no la mide nadie: {B,C} es un solo U.
        # El borde medido entra 5+5+10 = 20 y sale 15: residual +5.
        red = self._red(
            (b, c, d),
            (
                ("A1->B", "SKU-1", "pieza", 5, 5),
                ("A2->B", "SKU-1", "pieza", 5, 5),
                ("E->C", "SKU-1", "pieza", 10, 10),
                ("C->D", "SKU-1", "pieza", 15, 15),
                ("F->D", "SKU-1", "pieza", 10, 10),
            ),
        )
        self.assertEqual(len(red.cortes_con_fuga), 1)
        corte = red.cortes_con_fuga[0]
        self.assertEqual(corte.vertices, ("B", "C"))
        self.assertEqual((corte.sku, corte.unidad), ("SKU-1", "pieza"))
        self.assertEqual(corte.residual, 5)
        self.assertEqual(
            corte.frontera, ("A1->B", "A2->B", "C->D", "E->C")
        )
        self.assertEqual(red.obstrucciones_positividad, ())
        self.assertEqual(red.flujos_deducidos, ())
        # El caudal escalar cierra y aun asi la red no se conserva: la fuga es
        # del corte contraido, no del total.
        self.assertTrue(red.flujo_tipado.cierra)
        self.assertEqual(red.delta_flujo, 0)
        self.assertFalse(red.conservado)
        self.assertFalse(red.cierra_flujo)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["cortes_con_fuga"],
            [
                {
                    "vertices": ["B", "C"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "residual": 5,
                    "frontera": ["A1->B", "A2->B", "C->D", "E->C"],
                }
            ],
        )
        self.assertIn("corte con fuga | B C | SKU-1 | pieza | residual +5", "\n".join(red.lineas()))
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.digest(), red.digest())
        self.assertEqual(vuelta.cortes_con_fuga, red.cortes_con_fuga)
        _sys.stderr.write(
            "MEDICION | P-136a | corte B C | residual +5 | frontera_rota\n"
        )

    def test_p136b_el_residual_lleva_signo_y_el_cero_no_se_publica(self) -> None:
        pagina, b, c, d = self._fuga_de_corte()
        # Sale mas de lo que entra: residual -5, que es acumulacion negativa.
        negativa = self._red(
            (b, c, d),
            (
                ("A1->B", "SKU-1", "pieza", 5, 5),
                ("A2->B", "SKU-1", "pieza", 5, 5),
                ("E->C", "SKU-1", "pieza", 10, 10),
                ("C->D", "SKU-1", "pieza", 25, 25),
                ("F->D", "SKU-1", "pieza", 10, 10),
            ),
        )
        self.assertEqual(negativa.cortes_con_fuga[0].residual, -5)
        # Borde exacto: el mismo corte no publica nada y la red se conserva.
        exacta = self._red(
            (b, c, d),
            (
                ("A1->B", "SKU-1", "pieza", 5, 5),
                ("A2->B", "SKU-1", "pieza", 5, 5),
                ("E->C", "SKU-1", "pieza", 10, 10),
                ("C->D", "SKU-1", "pieza", 20, 20),
                ("F->D", "SKU-1", "pieza", 10, 10),
            ),
        )
        self.assertEqual(exacta.cortes_con_fuga, ())
        self.assertEqual(exacta.obstrucciones_positividad, ())
        self.assertEqual(exacta.flujos_deducidos, ())
        self.assertTrue(exacta.conservado)
        self.assertIs(exacta.veredicto, _V.INTACTA)
        datos = a_dict_red(exacta)
        for clave in ("cortes_con_fuga", "obstrucciones_positividad", "flujos_deducidos"):
            self.assertNotIn(clave, datos)
        _sys.stderr.write(
            "MEDICION | P-136b | residual con signo | -5 | exacto 0 no publica\n"
        )

    def test_p136c_una_rama_ciega_entrante_no_puede_absorber_un_delta_positivo(
        self,
    ) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        b = self._etapa("B", pagina, ("U", "A"))
        d = self._etapa("D", pagina, ("B", "F"))
        # B recibe 120 medidos y declara 100: le faltan 20. Su unica rama ciega
        # es entrante, asi que la ecuacion es -x = 20, sin solucion x >= 0.
        red = self._red(
            (b, d),
            (
                ("A->B", "SKU-1", "pieza", 120, 120),
                ("B->D", "SKU-1", "pieza", 100, 100),
                ("F->D", "SKU-1", "pieza", 0, 0),
            ),
        )
        self.assertEqual(len(red.obstrucciones_positividad), 1)
        obstruccion = red.obstrucciones_positividad[0]
        self.assertEqual(obstruccion.vertices, ("B",))
        self.assertEqual((obstruccion.sku, obstruccion.unidad), ("SKU-1", "pieza"))
        self.assertEqual(obstruccion.bordes, ("U->B",))
        self.assertEqual(obstruccion.delta_agregado, 20)
        self.assertEqual(red.cortes_con_fuga, ())
        self.assertEqual(red.flujos_deducidos, ())
        self.assertFalse(red.conservado)
        self.assertFalse(red.cierra_flujo)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["obstrucciones_positividad"],
            [
                {
                    "vertices": ["B"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["U->B"],
                    "delta_agregado": 20,
                }
            ],
        )
        self.assertIn(
            "obstruccion de positividad | B | SKU-1 | pieza | delta_agregado +20",
            "\n".join(red.lineas()),
        )
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-136c | obstruccion B | -x = 20 | sin solucion\n"
        )

    def test_p136d_la_unica_rama_ciega_queda_forzada_a_30(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        b = self._etapa("B", pagina, ("U", "A"))
        d = self._etapa("D", pagina, ("B", "F"))
        # B declara 30 y no recibe nada medido: su unica rama ciega entrante
        # tiene que ser exactamente 30. La deduccion no mejora el veredicto.
        red = self._red(
            (b, d),
            (
                ("A->B", "SKU-1", "pieza", 0, 0),
                ("B->D", "SKU-1", "pieza", 30, 30),
                ("F->D", "SKU-1", "pieza", 0, 0),
            ),
        )
        self.assertEqual(
            [
                (deducido.etiqueta, deducido.sku, deducido.unidad, deducido.cantidad)
                for deducido in red.flujos_deducidos
            ],
            [("U->B", "SKU-1", "pieza", 30)],
        )
        self.assertEqual(red.cortes_con_fuga, ())
        self.assertEqual(red.obstrucciones_positividad, ())
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["flujos_deducidos"],
            [{"etiqueta": "U->B", "sku": "SKU-1", "unidad": "pieza", "cantidad": 30}],
        )
        self.assertIn("flujo deducido | U->B | SKU-1 | pieza | cantidad 30", "\n".join(red.lineas()))
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.flujos_deducidos, red.flujos_deducidos)
        self.assertEqual(vuelta.digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-136d | rama ciega U->B | forzada a 30 | intacta\n"
        )

    def test_p136e_dos_ramas_ciegas_paralelas_bajan_los_grados_de_libertad_a_cero(
        self,
    ) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        # Dos ramas A->B con el mismo borde y distinto veredicto: no son dos
        # copias de la misma rama, pero si dos columnas identicas de incidencia.
        b = componer_dag(
            (
                _salto("A", "B", pagina),
                _salto("A", "B", pagina, veredicto=_V.REUBICADA),
            ),
            "B",
            pagina.filas,
        )
        d = self._etapa("D", pagina, ("B", "F"))
        red = self._red(
            (b, d),
            (
                ("B->D", "SKU-1", "pieza", 0, 0),
                ("F->D", "SKU-1", "pieza", 0, 0),
            ),
        )
        self.assertEqual(
            [(deducido.etiqueta, deducido.cantidad) for deducido in red.flujos_deducidos],
            [("A->B#1", 0), ("A->B#2", 0)],
        )
        incidencia = red.incidencia
        assert incidencia is not None
        # La nulidad estructural era 1; la no-negatividad ya la cerro.
        self.assertEqual(incidencia["grados_libertad_estructurales"], 1)
        self.assertEqual(incidencia["grados_libertad_no_medidos"], 0)
        self.assertEqual(incidencia["pivotes_para_cerrar"], [])
        datos = a_dict_red(red)
        self.assertNotIn("pivotes_para_cerrar", datos["incidencia"])
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.REUBICADA)
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.incidencia, red.incidencia)
        _sys.stderr.write(
            "MEDICION | P-136e | paralelas A->B | grados 1 -> 0 | 2 deducidas\n"
        )

    def test_p136f_una_deduccion_no_tapa_una_obstruccion(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        b = componer_dag(
            (
                _salto("A", "B", pagina),
                _salto("A", "B", pagina, veredicto=_V.REUBICADA),
            ),
            "B",
            pagina.filas,
        )
        e = self._etapa("E", pagina, ("W", "X"))
        d = self._etapa("D", pagina, ("B", "E", "F"))
        red = self._red(
            (b, e, d),
            (
                ("B->D", "SKU-1", "pieza", 0, 0),
                ("E->D", "SKU-1", "pieza", 100, 100),
                ("F->D", "SKU-1", "pieza", 0, 0),
                ("X->E", "SKU-1", "pieza", 120, 120),
            ),
        )
        # La componente B se deduce a cero; la E sigue siendo infactible. El
        # veredicto es el peor de los dos: deducir no es conservar.
        self.assertEqual(
            [deducido.etiqueta for deducido in red.flujos_deducidos],
            ["A->B#1", "A->B#2"],
        )
        self.assertEqual(len(red.obstrucciones_positividad), 1)
        self.assertEqual(red.obstrucciones_positividad[0].vertices, ("E",))
        self.assertFalse(red.conservado)
        self.assertFalse(red.cierra_flujo)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        datos = a_dict_red(red)
        self.assertIn("flujos_deducidos", datos)
        self.assertIn("obstrucciones_positividad", datos)
        _sys.stderr.write(
            "MEDICION | P-136f | deduccion + obstruccion | gana frontera_rota\n"
        )

    def test_p136g_el_recibo_tipado_del_anillo_8_conserva_su_digest(self) -> None:
        ruta = _os.path.join(_RAIZ, "examples", "dictamen-red-tipado-b2b", "recibo.json")
        with _io.open(ruta, encoding="utf-8") as flujo:
            datos = _json.load(flujo)
        self.assertEqual(datos["digest_red"], self._DIGESTO_ANILLO8)
        for clave in ("cortes_con_fuga", "obstrucciones_positividad", "flujos_deducidos"):
            self.assertNotIn(clave, datos)
        red = desde_dict_red(datos)
        self.assertEqual(red.digest(), self._DIGESTO_ANILLO8)
        self.assertEqual(red.cortes_con_fuga, ())
        self.assertEqual(red.obstrucciones_positividad, ())
        self.assertEqual(red.flujos_deducidos, ())
        self.assertEqual(red.incidencia["grados_libertad_no_medidos"], 0)
        self.assertNotIn("grados_libertad_estructurales", red.incidencia)
        _sys.stderr.write(
            "MEDICION | P-136g | anillo 8 compatible | digest d194c70f\n"
        )

    def test_p136h_toda_fuga_obstruccion_o_deduccion_manipulada_levanta(
        self,
    ) -> None:
        pagina, b, c, d = self._fuga_de_corte()
        fuga = a_dict_red(
            self._red(
                (b, c, d),
                (
                    ("A1->B", "SKU-1", "pieza", 5, 5),
                    ("A2->B", "SKU-1", "pieza", 5, 5),
                    ("E->C", "SKU-1", "pieza", 10, 10),
                    ("C->D", "SKU-1", "pieza", 15, 15),
                    ("F->D", "SKU-1", "pieza", 10, 10),
                ),
            )
        )
        mutaciones = (
            ("cortes_con_fuga", 0, "residual", 4),
            ("cortes_con_fuga", 0, "vertices", ["B"]),
        )
        for clave, indice, campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(fuga))
            alterado[clave][indice][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)

        pagina = _pagina("a.tsv", "b.tsv")
        obstruccion = a_dict_red(
            self._red(
                (self._etapa("B", pagina, ("U", "A")), self._etapa("D", pagina, ("B", "F"))),
                (
                    ("A->B", "SKU-1", "pieza", 120, 120),
                    ("B->D", "SKU-1", "pieza", 100, 100),
                    ("F->D", "SKU-1", "pieza", 0, 0),
                ),
            )
        )
        alterado = _json.loads(_json.dumps(obstruccion))
        alterado["obstrucciones_positividad"][0]["delta_agregado"] = 19
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)

        deduccion = a_dict_red(
            self._red(
                (self._etapa("B", pagina, ("U", "A")), self._etapa("D", pagina, ("B", "F"))),
                (
                    ("A->B", "SKU-1", "pieza", 0, 0),
                    ("B->D", "SKU-1", "pieza", 30, 30),
                    ("F->D", "SKU-1", "pieza", 0, 0),
                ),
            )
        )
        alterado = _json.loads(_json.dumps(deduccion))
        alterado["flujos_deducidos"][0]["cantidad"] = 29
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)

        paralela = a_dict_red(
            self._red(
                (
                    componer_dag(
                        (
                            _salto("A", "B", pagina),
                            _salto("A", "B", pagina, veredicto=_V.REUBICADA),
                        ),
                        "B",
                        pagina.filas,
                    ),
                    self._etapa("D", pagina, ("B", "F")),
                ),
                (
                    ("B->D", "SKU-1", "pieza", 0, 0),
                    ("F->D", "SKU-1", "pieza", 0, 0),
                ),
            )
        )
        alterado = _json.loads(_json.dumps(paralela))
        alterado["incidencia"]["grados_libertad_estructurales"] = 2
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-136h | campos anillo 9 manipulados | 5 levantadas\n"
        )

    def test_p136i_el_orden_de_las_etapas_no_cambia_el_corte(self) -> None:
        pagina, b, c, d = self._fuga_de_corte()
        partidas = (
            ("A1->B", "SKU-1", "pieza", 5, 5),
            ("A2->B", "SKU-1", "pieza", 5, 5),
            ("E->C", "SKU-1", "pieza", 10, 10),
            ("C->D", "SKU-1", "pieza", 15, 15),
            ("F->D", "SKU-1", "pieza", 10, 10),
        )
        directa = self._red((b, c, d), partidas)
        inversa = self._red((d, c, b), partidas)
        self.assertEqual(inversa.digest(), directa.digest())
        self.assertEqual(inversa.cortes_con_fuga, directa.cortes_con_fuga)
        datos = a_dict_red(inversa)
        self.assertEqual(
            datos["cortes_con_fuga"][0]["vertices"],
            sorted(datos["cortes_con_fuga"][0]["vertices"]),
        )
        _sys.stderr.write(
            "MEDICION | P-136i | orden de etapas | 2 ordenes | 1 digest\n"
        )

    def test_p136j_sin_cortes_ciegos_las_claves_del_anillo_9_no_aparecen(
        self,
    ) -> None:
        _, b, c, d = self._diamante()
        red = self._red(
            (b, c, d),
            (
                ("A1->B", "SKU-1", "pieza", 10, 10),
                ("A2->B", "SKU-1", "pieza", 10, 10),
                ("A1->C", "SKU-1", "pieza", 10, 10),
                ("A2->C", "SKU-1", "pieza", 10, 10),
                ("B->D", "SKU-1", "pieza", 20, 20),
                ("C->D", "SKU-1", "pieza", 20, 20),
            ),
        )
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        datos = a_dict_red(red)
        for clave in ("cortes_con_fuga", "obstrucciones_positividad", "flujos_deducidos"):
            self.assertNotIn(clave, datos)
        self.assertNotIn("grados_libertad_estructurales", datos["incidencia"])
        self.assertNotIn("pivotes_para_cerrar", datos["incidencia"])
        _sys.stderr.write(
            "MEDICION | P-136j | red sin cortes ciegos | claves anillo 9 ausentes\n"
        )


class TestRedAnillo10(_unittest.TestCase):
    """P-137 — el corte ciego tiene rango: intervalo, rayo o entero imposible.

    QUE MIDE. Que el simplex exacto del anillo 9 se extienda a **todas** las
    aristas ciegas de una componente, no solo a las forzadas. Una arista cuyo
    caudal queda en `[10, 15]` es incertidumbre acotada y se publica como
    `intervalo_flujo_ciego`; una que puede crecer sin tocar el borde medido es
    `arista_no_acotada` (circulacion libre); y una que solo admite una fraccion
    de la unidad mayor declarada —`2x1 + 2x2 = 5`— es una
    `obstruccion_de_integridad` aunque el sistema racional tenga solucion. La
    incertidumbre no rompe la frontera; la obstruccion si.
    """

    _DIGESTO_ANILLO8 = (
        "d194c70f89d4461d410d7da3eaf75ec373b9d3ae9da3c73a65a0eace5df510ab"
    )

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        etapas,
        partidas: Sequence[Tuple[str, str, str, int, int]],
        conversiones: Sequence[ConversionUnidad] = (),
    ) -> "ReciboRed":
        return componer_red_dag(
            etapas,
            flujo_tipado=FlujoTipado(
                tuple(PartidaTipada(*partida) for partida in partidas),
                tuple(conversiones),
            ),
        )

    def _intervalo(self):
        pagina = _pagina("a.tsv", "b.tsv")
        return (
            pagina,
            self._etapa("W", pagina, ("U", "M")),
            self._etapa("V", pagina, ("W", "A")),
            self._etapa("Z", pagina, ("V", "ZZ")),
        )

    def _obstruccion_de_dos(self, cantidad: int):
        pagina = _pagina("a.tsv", "b.tsv")
        return (
            pagina,
            self._etapa("V", pagina, ("A", "U")),
            self._etapa("Z", pagina, ("V", "ZZ")),
        ), (
            ("V->Z", "SKU-1", "pieza", cantidad, cantidad),
            ("ZZ->Z", "SKU-1", "pieza", 0, 0),
        )

    def test_p137a_una_arista_ciega_acotada_publica_su_banda_exacta(self) -> None:
        pagina, w, v, z = self._intervalo()
        # W y V son interiores y W->V no la mide nadie. El borde medido entra
        # 10 por W y sale 15 por V: W->V tiene que transportar entre 10 y 15.
        red = self._red(
            (w, v, z),
            (
                ("M->W", "SKU-1", "pieza", 10, 10),
                ("V->Z", "SKU-1", "pieza", 15, 15),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
        )
        self.assertEqual(len(red.intervalos_flujo_ciego), 1)
        intervalo = red.intervalos_flujo_ciego[0]
        self.assertEqual(intervalo.vertices, ("V", "W"))
        self.assertEqual(intervalo.etiqueta, "W->V")
        self.assertEqual((intervalo.sku, intervalo.unidad), ("SKU-1", "pieza"))
        self.assertEqual(intervalo.minimo, 10)
        self.assertEqual(intervalo.maximo, 15)
        self.assertEqual(red.aristas_no_acotadas, ())
        # La incertidumbre no es una fuga: el corte puede cerrar sin saber cuanto.
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["intervalos_flujo_ciego"],
            [
                {
                    "vertices": ["V", "W"],
                    "etiqueta": "W->V",
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "minimo": "10",
                    "maximo": "15",
                }
            ],
        )
        _sys.stderr.write(
            "MEDICION | P-137a | arista ciega W->V | [10, 15] | intacta\n"
        )

    def test_p137b_dos_ramas_ciegas_paralelas_tienen_techo_infinito(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        # B recibe dos ramas ciegas del SKU-2. La salida B->D esta medida para
        # el SKU-1: para el SKU-2 no acota nada, asi que cada rama puede crecer
        # sin mover un solo borde medido de su fibra.
        b = self._etapa("B", pagina, ("A", "U", "M"))
        d = self._etapa("D", pagina, ("B", "F"))
        red = self._red(
            (b, d),
            (
                ("M->B", "SKU-2", "pieza", 10, 10),
                ("B->D", "SKU-1", "pieza", 40, 40),
                ("F->D", "SKU-1", "pieza", 0, 0),
            ),
        )
        self.assertEqual(
            [
                (arista.etiqueta, arista.sku, arista.minimo, arista.motivo)
                for arista in red.aristas_no_acotadas
            ],
            [
                ("A->B", "SKU-2", 0, "circulacion_libre"),
                ("U->B", "SKU-2", 0, "circulacion_libre"),
            ],
        )
        self.assertEqual(red.intervalos_flujo_ciego, ())
        datos = a_dict_red(red)
        self.assertEqual(
            [arista["maximo"] for arista in datos["aristas_no_acotadas"]],
            ["inf", "inf"],
        )
        self.assertEqual(
            [arista["motivo"] for arista in datos["aristas_no_acotadas"]],
            ["circulacion_libre", "circulacion_libre"],
        )
        _sys.stderr.write(
            "MEDICION | P-137b | paralelas A->B y U->B | maximo inf | 2 aristas\n"
        )

    def test_p137c_dos_por_uno_mas_dos_por_dos_igual_a_cinco_no_tiene_entero(
        self,
    ) -> None:
        (_, v, z), partidas = self._obstruccion_de_dos(5)
        red = self._red(
            (v, z),
            partidas,
            (ConversionUnidad("SKU-1", "caja", "pieza", 2),),
        )
        # 2 x1 + 2 x2 = 5 es racionalmente factible (2.5 + 0) pero ningun
        # numero entero de cajas lo cierra: el residuo -5 no es multiplo de 2.
        self.assertEqual(red.obstrucciones_positividad, ())
        self.assertEqual(len(red.obstrucciones_integridad), 1)
        obstruccion = red.obstrucciones_integridad[0]
        self.assertEqual(obstruccion.vertices, ("V",))
        self.assertEqual(obstruccion.bordes, ("A->V", "U->V"))
        self.assertEqual(obstruccion.granularidad, 2)
        self.assertEqual(obstruccion.residuos, (("V", 1),))
        self.assertEqual(obstruccion.delta_agregado, -5)
        self.assertFalse(red.conservado)
        self.assertFalse(red.cierra_flujo)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["obstrucciones_integridad"],
            [
                {
                    "vertices": ["V"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["A->V", "U->V"],
                    "granularidad": 2,
                    "residuos": [["V", 1]],
                    "delta_agregado": -5,
                }
            ],
        )
        _sys.stderr.write(
            "MEDICION | P-137c | 2x1 + 2x2 = 5 | residuo 1 mod 2 | frontera rota\n"
        )

    def test_p137d_dos_por_uno_mas_dos_por_dos_igual_a_seis_si_tiene_entero(
        self,
    ) -> None:
        (_, v, z), partidas = self._obstruccion_de_dos(6)
        red = self._red(
            (v, z),
            partidas,
            (ConversionUnidad("SKU-1", "caja", "pieza", 2),),
        )
        # 2 x1 + 2 x2 = 6 se cierra con 3 cajas: cero falsos positivos.
        self.assertEqual(red.obstrucciones_integridad, ())
        self.assertTrue(red.conservado)
        self.assertTrue(red.cierra_flujo)
        self.assertIs(red.veredicto, _V.INTACTA)
        datos = a_dict_red(red)
        self.assertNotIn("obstrucciones_integridad", datos)
        _sys.stderr.write(
            "MEDICION | P-137d | 2x1 + 2x2 = 6 | residuo 0 mod 2 | intacta\n"
        )

    def test_p137e_el_almacen_ciego_proyecta_cajas_a_piezas_y_delata_el_residuo(
        self,
    ) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        # (1) Borde completamente medido: entran 10 cajas = 120 piezas y salen
        # 100. El corte {V,W} no se promedia: fuga de 20 piezas.
        v = self._etapa("V", pagina, ("A", "M"))
        w = self._etapa("W", pagina, ("V", "B"))
        z = self._etapa("Z", pagina, ("W", "ZZ"))
        fuga = self._red(
            (v, w, z),
            (
                ("A->V", "SKU-1", "caja", 10, 10),
                ("M->V", "SKU-1", "pieza", 0, 0),
                ("B->W", "SKU-1", "pieza", 0, 0),
                ("W->Z", "SKU-1", "pieza", 100, 100),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
            (ConversionUnidad("SKU-1", "caja", "pieza", 12),),
        )
        self.assertEqual(len(fuga.cortes_con_fuga), 1)
        corte = fuga.cortes_con_fuga[0]
        self.assertEqual(corte.vertices, ("V", "W"))
        self.assertEqual((corte.unidad, corte.residual), ("pieza", 20))
        self.assertFalse(fuga.conservado)
        self.assertIs(fuga.veredicto, _V.FRONTERA_ROTA)

        # (2) Borde ciego: la unica arista sin medir tendria que llevar 100/12
        # cajas. Hay solucion racional, no entera: obstruccion de integridad.
        v = self._etapa("V", pagina, ("A", "M"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        ciego = self._red(
            (v, z),
            (
                ("M->V", "SKU-1", "pieza", 0, 0),
                ("V->Z", "SKU-1", "pieza", 100, 100),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
            (ConversionUnidad("SKU-1", "caja", "pieza", 12),),
        )
        self.assertEqual(len(ciego.obstrucciones_integridad), 1)
        obstruccion = ciego.obstrucciones_integridad[0]
        self.assertEqual(obstruccion.bordes, ("A->V",))
        self.assertEqual(obstruccion.granularidad, 12)
        self.assertEqual(obstruccion.residuos, (("V", 8),))
        self.assertEqual(obstruccion.delta_agregado, -100)
        self.assertFalse(ciego.cierra_flujo)
        self.assertIs(ciego.veredicto, _V.FRONTERA_ROTA)
        _sys.stderr.write(
            "MEDICION | P-137e | 1 caja = 12 pieza | fuga 20 y residuo 8 | rota\n"
        )

    def test_p137f_los_recibos_de_los_anillos_8_y_9_conservan_su_cuerpo(
        self,
    ) -> None:
        ruta = _os.path.join(
            _RAIZ, "examples", "dictamen-red-tipado-b2b", "recibo.json"
        )
        with _io.open(ruta, encoding="utf-8") as flujo:
            datos = _json.load(flujo)
        self.assertEqual(datos["digest_red"], self._DIGESTO_ANILLO8)
        for clave in (
            "intervalos_flujo_ciego",
            "aristas_no_acotadas",
            "obstrucciones_integridad",
        ):
            self.assertNotIn(clave, datos)
        red = desde_dict_red(datos)
        self.assertEqual(red.digest(), self._DIGESTO_ANILLO8)
        self.assertEqual(red.intervalos_flujo_ciego, ())
        self.assertEqual(red.aristas_no_acotadas, ())
        self.assertEqual(red.obstrucciones_integridad, ())

        pagina = _pagina("a.tsv", "b.tsv")
        b = componer_dag(
            (
                _salto("A", "B", pagina),
                _salto("A", "B", pagina, veredicto=_V.REUBICADA),
            ),
            "B",
            pagina.filas,
        )
        d = self._etapa("D", pagina, ("B", "F"))
        anillo9 = self._red(
            (b, d),
            (
                ("B->D", "SKU-1", "pieza", 0, 0),
                ("F->D", "SKU-1", "pieza", 0, 0),
            ),
        )
        self.assertEqual(
            [(deducido.etiqueta, deducido.cantidad) for deducido in anillo9.flujos_deducidos],
            [("A->B#1", 0), ("A->B#2", 0)],
        )
        cuerpo = a_dict_red(anillo9)
        for clave in (
            "intervalos_flujo_ciego",
            "aristas_no_acotadas",
            "obstrucciones_integridad",
        ):
            self.assertNotIn(clave, cuerpo)
        vuelta = desde_dict_red(_json.loads(_json.dumps(cuerpo)))
        self.assertEqual(vuelta.digest(), anillo9.digest())
        _sys.stderr.write(
            "MEDICION | P-137f | anillos 8 y 9 | digest d194c70f | claves ausentes\n"
        )

    def test_p137g_toda_cota_o_obstruccion_manipulada_levanta(self) -> None:
        pagina, w, v, z = self._intervalo()
        intervalo = a_dict_red(
            self._red(
                (w, v, z),
                (
                    ("M->W", "SKU-1", "pieza", 10, 10),
                    ("V->Z", "SKU-1", "pieza", 15, 15),
                    ("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
            )
        )
        for campo, valor in (
            ("minimo", "9"),
            ("maximo", "16"),
            ("vertices", ["W"]),
            ("etiqueta", "X->V"),
        ):
            alterado = _json.loads(_json.dumps(intervalo))
            alterado["intervalos_flujo_ciego"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)

        pagina = _pagina("a.tsv", "b.tsv")
        b = self._etapa("B", pagina, ("A", "U", "M"))
        d = self._etapa("D", pagina, ("B", "F"))
        no_acotada = a_dict_red(
            self._red(
                (b, d),
                (
                    ("M->B", "SKU-2", "pieza", 10, 10),
                    ("B->D", "SKU-1", "pieza", 40, 40),
                    ("F->D", "SKU-1", "pieza", 0, 0),
                ),
            )
        )
        for campo, valor in (
            ("minimo", "1"),
            ("maximo", "12"),
            ("motivo", "cota"),
            ("etiqueta", "X->B"),
        ):
            alterado = _json.loads(_json.dumps(no_acotada))
            alterado["aristas_no_acotadas"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)

        (_, v, z), partidas = self._obstruccion_de_dos(5)
        integridad = a_dict_red(
            self._red(
                (v, z),
                partidas,
                (ConversionUnidad("SKU-1", "caja", "pieza", 2),),
            )
        )
        for campo, valor in (
            ("granularidad", 3),
            ("residuos", [["V", 0]]),
            ("delta_agregado", -4),
            ("bordes", ["A->V"]),
        ):
            alterado = _json.loads(_json.dumps(integridad))
            alterado["obstrucciones_integridad"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-137g | cotas y obstrucciones manipuladas | 12 levantadas\n"
        )

    def test_p137h_una_caja_doce_piezas_divisible_se_deduce_en_piezas(
        self,
    ) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "M"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        red = self._red(
            (v, z),
            (
                ("M->V", "SKU-1", "pieza", 0, 0),
                ("V->Z", "SKU-1", "pieza", 120, 120),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
            (ConversionUnidad("SKU-1", "caja", "pieza", 12),),
        )
        # 12 cajas enteras son 120 piezas: la deduccion se publica en la unidad
        # terminal, no en la mayor, y no hay obstruccion.
        self.assertEqual(red.obstrucciones_integridad, ())
        self.assertEqual(
            [(deducido.etiqueta, deducido.unidad, deducido.cantidad) for deducido in red.flujos_deducidos],
            [("A->V", "pieza", 120)],
        )
        self.assertEqual(red.intervalos_flujo_ciego, ())
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        _sys.stderr.write(
            "MEDICION | P-137h | 1 caja = 12 pieza | deduce 120 pieza | intacta\n"
        )

    def test_p137i_el_orden_de_las_etapas_no_cambia_intervalos_ni_obstrucciones(
        self,
    ) -> None:
        pagina, w, v, z = self._intervalo()
        partidas = (
            ("M->W", "SKU-1", "pieza", 10, 10),
            ("V->Z", "SKU-1", "pieza", 15, 15),
            ("ZZ->Z", "SKU-1", "pieza", 0, 0),
        )
        directa = self._red((w, v, z), partidas)
        inversa = self._red((z, v, w), partidas)
        self.assertEqual(inversa.digest(), directa.digest())
        self.assertEqual(
            inversa.intervalos_flujo_ciego, directa.intervalos_flujo_ciego
        )
        self.assertEqual(a_dict_red(inversa), a_dict_red(directa))

        (_, v2, z2), partidas2 = self._obstruccion_de_dos(5)
        regla = (ConversionUnidad("SKU-1", "caja", "pieza", 2),)
        directa = self._red((v2, z2), partidas2, regla)
        inversa = self._red((z2, v2), partidas2, regla)
        self.assertEqual(inversa.digest(), directa.digest())
        self.assertEqual(
            inversa.obstrucciones_integridad, directa.obstrucciones_integridad
        )
        _sys.stderr.write(
            "MEDICION | P-137i | orden de etapas | 2 ordenes | 1 digest\n"
        )

    def test_p137j_un_piso_cero_no_se_publica_como_intervalo(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        # Dos ramas ciegas entran a B y una salida medida de 30 las acota en
        # [0, 30] cada una. El piso cero es la no-negatividad, no una cota: no
        # se publica intervalo y el recibo conserva las claves del anillo 9.
        b = self._etapa("B", pagina, ("A", "C"))
        d = self._etapa("D", pagina, ("B", "E"))
        red = self._red(
            (b, d),
            (
                ("B->D", "SKU-1", "pieza", 30, 30),
                ("E->D", "SKU-1", "pieza", 0, 0),
            ),
        )
        self.assertEqual(red.intervalos_flujo_ciego, ())
        self.assertEqual(red.aristas_no_acotadas, ())
        self.assertEqual(red.flujos_deducidos, ())
        datos = a_dict_red(red)
        for clave in (
            "intervalos_flujo_ciego",
            "aristas_no_acotadas",
            "obstrucciones_integridad",
        ):
            self.assertNotIn(clave, datos)
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        _sys.stderr.write(
            "MEDICION | P-137j | piso cero [0, 30] | sin intervalo | intacta\n"
        )


class TestRedAnillo11(_unittest.TestCase):
    """P-138 — el empaque heterogeneo y el techo tambien tienen certificado.

    QUE MIDE. Que el corte ciego no se cierre con «hay solucion racional»: con
    empaques distintos por arista, `12 x1 + 10 x2 = 14` es divisible por el gcd
    (2) y aun asi no tiene combinacion entera no negativa, mientras que `= 22`
    si (`12 + 10`). Publica `frobenius_no_representable` y no degrada el caso
    representable. Que un techo por arista convierta un rayo infinito en banda
    finita y que un corte que no cabe publique `obstrucciones_capacidad` con su
    `exceso` entero. Y que la infactibilidad viaje con un testigo de Farkas
    entero: `y^T M + beta^T >= 0` y `y^T b + beta^T u < 0`, comprobado por
    multiplicacion entera, sin LP y sin importar `protocol`.
    """

    _DIGESTO_ANILLO8 = (
        "d194c70f89d4461d410d7da3eaf75ec373b9d3ae9da3c73a65a0eace5df510ab"
    )

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        etapas,
        partidas: Sequence[Tuple[str, str, str, int, int]],
        empaques: Sequence[EmpaqueDeArista] = (),
        capacidades: Sequence[CapacidadDeArista] = (),
    ) -> "ReciboRed":
        return componer_red_dag(
            etapas,
            flujo_tipado=FlujoTipado(
                tuple(PartidaTipada(*partida) for partida in partidas),
                (),
                tuple(empaques),
                tuple(capacidades),
            ),
        )

    def _empaques(self) -> Tuple[EmpaqueDeArista, ...]:
        return (
            EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
            EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
        )

    def _frobenius(self, cantidad: int, capacidades=()) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return self._red(
            (v, z),
            (
                ("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
            self._empaques(),
            capacidades,
        )

    def test_p138a_doce_por_uno_mas_diez_por_dos_igual_a_catorce_no_se_representa(
        self,
    ) -> None:
        red = self._frobenius(14)
        # gcd(12, 10) = 2 divide a 14: el residuo clasico no lo ve. El
        # semigrupo {12a + 10b} empieza en 22, asi que 14 no tiene entero.
        self.assertEqual(red.obstrucciones_positividad, ())
        self.assertEqual(len(red.obstrucciones_integridad), 1)
        obstruccion = red.obstrucciones_integridad[0]
        self.assertEqual(obstruccion.motivo, "frobenius_no_representable")
        self.assertEqual(obstruccion.vertices, ("V",))
        self.assertEqual(obstruccion.bordes, ("A->V", "U->V"))
        self.assertEqual(obstruccion.granularidad, 2)
        self.assertEqual(obstruccion.objetivo, 14)
        self.assertEqual(obstruccion.residuos, ())
        self.assertEqual(obstruccion.empaques, (("A->V", 12), ("U->V", 10)))
        self.assertEqual(obstruccion.delta_agregado, -14)
        self.assertFalse(red.conservado)
        self.assertFalse(red.cierra_flujo)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["obstrucciones_integridad"],
            [
                {
                    "vertices": ["V"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["A->V", "U->V"],
                    "granularidad": 2,
                    "residuos": [],
                    "delta_agregado": -14,
                    "motivo": "frobenius_no_representable",
                    "objetivo": 14,
                    "empaques": [["A->V", 12], ["U->V", 10]],
                }
            ],
        )
        _sys.stderr.write(
            "MEDICION | P-138a | 12x1 + 10x2 = 14 | gcd 2, objetivo 14 | rota\n"
        )

    def test_p138b_doce_por_uno_mas_diez_por_dos_igual_a_veintidos_si_se_representa(
        self,
    ) -> None:
        red = self._frobenius(22)
        # 22 = 12 + 10: el mismo corte con objetivo representable no se marca.
        self.assertEqual(red.obstrucciones_integridad, ())
        self.assertTrue(red.conservado)
        self.assertTrue(red.cierra_flujo)
        self.assertIs(red.veredicto, _V.INTACTA)
        datos = a_dict_red(red)
        self.assertNotIn("obstrucciones_integridad", datos)
        _sys.stderr.write(
            "MEDICION | P-138b | 12 + 10 = 22 | sin Frobenius | intacta\n"
        )

    def test_p138c_un_techo_por_arista_publica_capacidad_y_exceso(
        self,
    ) -> None:
        red = self._frobenius(
            30,
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 1),
            ),
        )
        # 12 x1 + 10 x2 = 30 pide mas de una caja por arista; el maximo con
        # techo es 22 y sobran 8 piezas, que cuestan una caja extra.
        self.assertEqual(len(red.obstrucciones_capacidad), 1)
        obstruccion = red.obstrucciones_capacidad[0]
        self.assertEqual(obstruccion.vertices, ("V",))
        self.assertEqual(obstruccion.bordes, ("A->V", "U->V"))
        self.assertEqual(obstruccion.capacidad_total, 2)
        self.assertEqual(obstruccion.exceso, 1)
        self.assertFalse(red.conservado)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["obstrucciones_capacidad"],
            [
                {
                    "vertices": ["V"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["A->V", "U->V"],
                    "capacidad_total": 2,
                    "exceso": 1,
                }
            ],
        )
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-138c | techos 1 y 1, objetivo 30 | exceso 1 | rota\n"
        )

    def test_p138d_el_testigo_de_capacidad_cierra_por_multiplicacion_entera(
        self,
    ) -> None:
        red = self._frobenius(
            30,
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 1),
            ),
        )
        self.assertEqual(len(red.testigos_farkas), 1)
        testigo = red.testigos_farkas[0]
        self.assertEqual(testigo.motivo, "capacidad")
        self.assertEqual(testigo.y, (1,))
        self.assertEqual(testigo.beta, (12, 10))
        # La matriz en unidades de paquete es [-12, -10] y el derecho -30.
        matriz = [[-12, -10]]
        terminos = [-30]
        bordes = [1, 1]
        for columna in range(2):
            izquierda = sum(
                testigo.y[fila] * matriz[fila][columna]
                for fila in range(len(matriz))
            ) + testigo.beta[columna]
            self.assertGreaterEqual(izquierda, 0)
        derecha = sum(
            testigo.y[fila] * terminos[fila] for fila in range(len(terminos))
        ) + sum(
            testigo.beta[columna] * bordes[columna] for columna in range(len(bordes))
        )
        self.assertLess(derecha, 0)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["testigos_farkas"],
            [
                {
                    "vertices": ["V"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["A->V", "U->V"],
                    "y": [1],
                    "motivo": "capacidad",
                    "beta": [12, 10],
                }
            ],
        )
        _sys.stderr.write(
            "MEDICION | P-138d | testigo y=1, beta=12,10 | yM+beta>=0, yb+bu<0\n"
        )

    def test_p138e_la_infactibilidad_de_positividad_tambien_trae_su_testigo(
        self,
    ) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        # V recibe 5 medidos y no declara salida; las dos entradas ciegas
        # tendrian que aportar -5, imposible con x >= 0 y coeficientes -1.
        v = self._etapa("V", pagina, ("A", "U", "M"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        red = self._red(
            (v, z),
            (
                ("M->V", "SKU-1", "pieza", 5, 5),
                ("V->Z", "SKU-1", "pieza", 0, 0),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
        )
        self.assertEqual(len(red.obstrucciones_positividad), 1)
        self.assertEqual(len(red.testigos_farkas), 1)
        testigo = red.testigos_farkas[0]
        self.assertEqual(testigo.motivo, "positividad")
        self.assertEqual(testigo.y, (-1,))
        self.assertEqual(testigo.beta, ())
        self.assertEqual(testigo.bordes, ("A->V", "U->V"))
        # y = -1: y M = (1, 1) >= 0 y y b = -5 < 0.
        self.assertEqual([testigo.y[0] * coeficiente for coeficiente in (-1, -1)], [1, 1])
        self.assertLess(testigo.y[0] * 5, 0)
        self.assertNotIn("beta", a_dict_red(red)["testigos_farkas"][0])
        _sys.stderr.write(
            "MEDICION | P-138e | positividad y=-1 | sin beta | frontera rota\n"
        )

    def test_p138f_los_recibos_anteriores_conservan_cuerpo_y_digesto(self) -> None:
        ruta = _os.path.join(
            _RAIZ, "examples", "dictamen-red-tipado-b2b", "recibo.json"
        )
        with _io.open(ruta, encoding="utf-8") as flujo:
            datos = _json.load(flujo)
        self.assertEqual(datos["digest_red"], self._DIGESTO_ANILLO8)
        for clave in (
            "obstrucciones_capacidad",
            "testigos_farkas",
        ):
            self.assertNotIn(clave, datos)
        for clave in ("empaques", "capacidades"):
            self.assertNotIn(clave, datos["flujo_tipado"])
        red = desde_dict_red(datos)
        self.assertEqual(red.digest(), self._DIGESTO_ANILLO8)
        self.assertEqual(red.flujo_tipado.empaques, ())
        self.assertEqual(red.flujo_tipado.capacidades, ())
        self.assertEqual(red.obstrucciones_capacidad, ())
        self.assertEqual(red.testigos_farkas, ())
        _sys.stderr.write(
            "MEDICION | P-138f | recibo anillo 8 | d194c70f | claves ausentes\n"
        )

    def test_p138g_toda_obstruccion_o_testigo_manipulado_levanta(self) -> None:
        frobenius = a_dict_red(self._frobenius(14))
        for campo, valor in (
            ("motivo", "residuo"),
            ("objetivo", 12),
            ("granularidad", 1),
            ("empaques", [["A->V", 11], ["U->V", 10]]),
        ):
            alterado = _json.loads(_json.dumps(frobenius))
            alterado["obstrucciones_integridad"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)

        capacidad = a_dict_red(
            self._frobenius(
                30,
                (
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 1),
                ),
            )
        )
        for seccion, campo, valor in (
            ("obstrucciones_capacidad", "exceso", 2),
            ("obstrucciones_capacidad", "capacidad_total", 3),
            ("obstrucciones_capacidad", "bordes", ["A->V"]),
            ("testigos_farkas", "y", [2]),
            ("testigos_farkas", "beta", [1, 1]),
            ("testigos_farkas", "motivo", "positividad"),
        ):
            alterado = _json.loads(_json.dumps(capacidad))
            alterado[seccion][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)

        for seccion, campo, valor in (
            ("empaques", "factor_entero", 11),
            ("capacidades", "capacidad_maxima", 2),
        ):
            alterado = _json.loads(_json.dumps(capacidad))
            alterado["flujo_tipado"][seccion][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-138g | Frobenius, capacidad y testigos | 12 levantadas\n"
        )

    def test_p138h_el_techo_convierte_el_rayo_en_banda_o_delata_el_corte(
        self,
    ) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        w = self._etapa("W", pagina, ("U", "M"))
        v = self._etapa("V", pagina, ("W", "A"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        partidas = (
            ("M->W", "SKU-1", "pieza", 10, 10),
            ("V->Z", "SKU-1", "pieza", 15, 15),
            ("ZZ->Z", "SKU-1", "pieza", 0, 0),
        )
        sin_techo = self._red((w, v, z), partidas)
        self.assertEqual(
            [
                (intervalo.etiqueta, intervalo.minimo, intervalo.maximo)
                for intervalo in sin_techo.intervalos_flujo_ciego
            ],
            [("W->V", 10, 15)],
        )
        con_techo = self._red(
            (w, v, z),
            partidas,
            (),
            (CapacidadDeArista("W->V", "SKU-1", "pieza", 12),),
        )
        bandas = {
            intervalo.etiqueta: (intervalo.minimo, intervalo.maximo)
            for intervalo in con_techo.intervalos_flujo_ciego
        }
        self.assertEqual(bandas["W->V"], (10, 12))
        self.assertEqual(con_techo.aristas_no_acotadas, ())
        self.assertTrue(con_techo.conservado)
        self.assertIs(con_techo.veredicto, _V.INTACTA)

        techo_corto = self._red(
            (w, v, z),
            partidas,
            (),
            (CapacidadDeArista("W->V", "SKU-1", "pieza", 9),),
        )
        self.assertEqual(techo_corto.intervalos_flujo_ciego, ())
        self.assertEqual(len(techo_corto.obstrucciones_capacidad), 1)
        self.assertFalse(techo_corto.conservado)
        self.assertIs(techo_corto.veredicto, _V.FRONTERA_ROTA)
        _sys.stderr.write(
            "MEDICION | P-138h | cap 12 -> [10, 12], cap 9 -> obstruye | rota\n"
        )

    def test_p138i_el_orden_de_etapas_y_empaques_no_cambia_el_digesto(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        partidas = (
            ("V->Z", "SKU-1", "pieza", 30, 30),
            ("ZZ->Z", "SKU-1", "pieza", 0, 0),
        )
        capacidades = (
            CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
            CapacidadDeArista("U->V", "SKU-1", "pieza", 1),
        )
        directa = self._red((v, z), partidas, self._empaques(), capacidades)
        inversa = self._red(
            (z, v), partidas, tuple(reversed(self._empaques())), tuple(reversed(capacidades))
        )
        self.assertEqual(inversa.digest(), directa.digest())
        self.assertEqual(a_dict_red(inversa), a_dict_red(directa))
        self.assertEqual(
            inversa.testigos_farkas, directa.testigos_farkas
        )
        _sys.stderr.write(
            "MEDICION | P-138i | 2 ordenes de etapas y empaques | 1 digest\n"
        )

    def test_p138j_el_exceso_de_capacidad_es_un_techo_exacto_no_un_piso(
        self,
    ) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        # 4 x1 + 6 x2 = 13 con una caja por arista: ampliar los techos cuesta
        # 1/2 en total; el exceso publicado es su techo entero, 1, no 0.
        red = self._red(
            (v, z),
            (
                ("V->Z", "SKU-1", "pieza", 13, 13),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 4),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 6),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 1),
            ),
        )
        self.assertEqual(len(red.obstrucciones_capacidad), 1)
        exceso = red.obstrucciones_capacidad[0].exceso
        self.assertIsInstance(exceso, int)
        self.assertEqual(exceso, 1)
        self.assertEqual(red.obstrucciones_capacidad[0].capacidad_total, 2)
        self.assertFalse(red.conservado)
        _sys.stderr.write(
            "MEDICION | P-138j | 4x1 + 6x2 = 13, techos 1 | exceso 1 exacto\n"
        )


class TestRedAnillo12(_unittest.TestCase):
    """P-139 — la mochila acotada, la contraccion entera y Gomory.

    QUE MIDE. Que un corte ciego no se cierre con «hay solucion racional» cuando
    los techos por arista convierten el Frobenius en una mochila acotada sin
    solucion: `12 x1 + 10 x2 = 24` con `u = (1, 2)` pasa la LP y el semigrupo
    sin cotas, pero no tiene entero; `= 32` si (`1, 2`) y no se marca. Que la
    proyeccion entera contraiga la banda racional (`3 x1 + 2 x2 = 7` fuerza
    `(1, 2)`; `= 22` con piso `x1 >= 1` deja `x1` par entre 2 y 6) y que un
    piso declarado participe del testigo de Farkas con `alpha >= 0`. Y que cada
    obstruccion viaje con un testigo de Chvatal-Gomory comprobable por
    aritmetica entera, sin LP, reempaquetado ni ramificacion.
    """

    _DIGESTO_ANILLO8 = (
        "d194c70f89d4461d410d7da3eaf75ec373b9d3ae9da3c73a65a0eace5df510ab"
    )
    _DIGESTO_ANILLO10 = (
        "fa3992cbf4e2e6a9a11b500dd8a185733286aec196285d0cfb8232d6bd105279"
    )
    _DIGESTO_ANILLO11 = (
        "f34f53f9ee7305f95ff4795c1f47d48890b4bc9aaeab8d02ca9a2985b83e1c61"
    )
    _GENERADOR = _os.path.join(_RAIZ, "examples", "generar_dictamen_b2b.py")
    _PLANTILLA = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        etapas,
        partidas: Sequence[Tuple[str, str, str, int, int]],
        empaques: Sequence[EmpaqueDeArista] = (),
        capacidades: Sequence[CapacidadDeArista] = (),
    ) -> "ReciboRed":
        return componer_red_dag(
            etapas,
            flujo_tipado=FlujoTipado(
                tuple(PartidaTipada(*partida) for partida in partidas),
                (),
                tuple(empaques),
                tuple(capacidades),
            ),
        )

    def _canonica(
        self,
        cantidad: int,
        empaques: Sequence[EmpaqueDeArista],
        capacidades: Sequence[CapacidadDeArista] = (),
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return self._red(
            (v, z),
            (
                ("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
            empaques,
            capacidades,
        )

    def _empaques(self, primero: int = 12, segundo: int = 10):
        return (
            EmpaqueDeArista("A->V", "SKU-1", "pieza", primero),
            EmpaqueDeArista("U->V", "SKU-1", "pieza", segundo),
        )

    def _techos(self, primero, segundo):
        return (
            CapacidadDeArista("A->V", "SKU-1", "pieza", primero),
            CapacidadDeArista("U->V", "SKU-1", "pieza", segundo),
        )

    def _cargar(self, ruta: str, nombre: str):
        especificacion = _importlib_util.spec_from_file_location(nombre, ruta)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def test_p139a_la_mochila_acotada_publica_sus_cotas_y_su_motivo(self) -> None:
        red = self._canonica(24, self._empaques(), self._techos(1, 2))
        # 12 x1 + 10 x2 = 24: la LP con techos (1, 2) es factible (x1 = 2/3,
        # x2 = 8/5) y el semigrupo sin cotas contiene 24 (2 * 12), pero no hay
        # entero dentro de la caja. La obstruccion nombra la mochila.
        self.assertEqual(red.obstrucciones_positividad, ())
        self.assertEqual(red.obstrucciones_capacidad, ())
        self.assertEqual(len(red.obstrucciones_integridad), 1)
        obstruccion = red.obstrucciones_integridad[0]
        self.assertEqual(obstruccion.motivo, "mochila_acotada_infactible")
        self.assertEqual(obstruccion.objetivo, 24)
        self.assertEqual(obstruccion.cotas, (("A->V", 0, 1), ("U->V", 0, 2)))
        self.assertEqual(obstruccion.empaques, (("A->V", 12), ("U->V", 10)))
        self.assertEqual(obstruccion.residuos, ())
        self.assertFalse(red.conservado)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["obstrucciones_integridad"],
            [
                {
                    "vertices": ["V"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["A->V", "U->V"],
                    "granularidad": 1,
                    "residuos": [],
                    "delta_agregado": -24,
                    "motivo": "mochila_acotada_infactible",
                    "objetivo": 24,
                    "empaques": [["A->V", 12], ["U->V", 10]],
                    "cotas": [["A->V", 0, 1], ["U->V", 0, 2]],
                }
            ],
        )
        _sys.stderr.write(
            "MEDICION | P-139a | 12x1 + 10x2 = 24, techos 1 y 2 | rota\n"
        )

    def test_p139b_el_mismo_corte_con_treinta_y_dos_deduce_uno_y_dos(self) -> None:
        red = self._canonica(32, self._empaques(), self._techos(1, 2))
        # 32 = 12 * 1 + 10 * 2: la caja contiene exactamente un entero.
        self.assertEqual(red.obstrucciones_integridad, ())
        self.assertEqual(red.testigos_gomory, ())
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        self.assertEqual(
            [(d.etiqueta, d.cantidad, d.motivo) for d in red.flujos_deducidos],
            [("A->V", 12, ""), ("U->V", 20, "")],
        )
        datos = a_dict_red(red)
        self.assertNotIn("obstrucciones_integridad", datos)
        self.assertNotIn("testigos_gomory", datos)
        _sys.stderr.write(
            "MEDICION | P-139b | 12x1 + 10x2 = 32, techos 1 y 2 | intacta\n"
        )

    def test_p139c_tres_por_uno_mas_dos_por_dos_igual_a_siete_fuerza_uno_y_dos(
        self,
    ) -> None:
        red = self._canonica(7, self._empaques(3, 2))
        # La banda racional de x1 es [0, 7/3], pero 7 - 3 x1 debe ser par:
        # x1 = 1 y x2 = 2. La deduccion no es la banda clasica del anillo 9.
        self.assertEqual(red.obstrucciones_integridad, ())
        self.assertEqual(red.intervalos_flujo_ciego, ())
        self.assertTrue(red.conservado)
        self.assertEqual(
            [(d.etiqueta, d.cantidad, d.motivo) for d in red.flujos_deducidos],
            [("A->V", 3, "deduccion_diofantica"), ("U->V", 4, "deduccion_diofantica")],
        )
        self.assertEqual(red.grados_libertad_no_medidos, 0)
        self.assertEqual(red.pivotes_para_cerrar, ())
        datos = a_dict_red(red)
        self.assertEqual(
            datos["flujos_deducidos"],
            [
                {
                    "etiqueta": "A->V",
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "cantidad": 3,
                    "motivo": "deduccion_diofantica",
                },
                {
                    "etiqueta": "U->V",
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "cantidad": 4,
                    "motivo": "deduccion_diofantica",
                },
            ],
        )
        _sys.stderr.write(
            "MEDICION | P-139c | 3x1 + 2x2 = 7 | (1, 2), DOF 0 | intacta\n"
        )

    def test_p139d_la_banda_entera_contrae_la_banda_racional(self) -> None:
        # 3 x1 + 2 x2 = 22 con x1 >= 1: la LP deja x1 en [1, 22/3], pero la
        # paridad fuerza x1 par entre 2 y 6 (x2 entre 2 y 8).
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        red = self._red(
            (v, z),
            (
                ("V->Z", "SKU-1", "pieza", 22, 22),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
            self._empaques(3, 2),
            (CapacidadDeArista("A->V", "SKU-1", "pieza", None, 1),),
        )
        self.assertEqual(
            [
                (intervalo.etiqueta, intervalo.minimo, intervalo.maximo)
                for intervalo in red.intervalos_flujo_ciego
            ],
            [("A->V", 6, 18), ("U->V", 4, 16)],
        )
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        _sys.stderr.write(
            "MEDICION | P-139d | 3x1 + 2x2 = 22, x1 >= 1 | [6,18] y [4,16]\n"
        )

    def test_p139e_el_piso_declarado_entra_en_el_testigo_de_farkas(self) -> None:
        # 3 x1 + 2 x2 = 4 con x1, x2 >= 1: el minimo es 5 y el corte es
        # infactible. Con y = -1, alpha = (3, 2): yM - alpha = 0 y
        # yb - alpha l = -4 - 5 = -9 < 0.
        red = self._canonica(
            4,
            self._empaques(3, 2),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", None, 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", None, 1),
            ),
        )
        self.assertEqual(len(red.obstrucciones_capacidad), 1)
        self.assertEqual(len(red.testigos_farkas), 1)
        testigo = red.testigos_farkas[0]
        self.assertEqual(testigo.motivo, "capacidad")
        self.assertEqual(testigo.y, (-1,))
        self.assertEqual(testigo.beta, (0, 0))
        self.assertEqual(testigo.alpha, (3, 2))
        matriz = [[-3, -2]]
        terminos = [-4]
        inferiores = [1, 1]
        for columna in range(2):
            izquierda = sum(
                testigo.y[fila] * matriz[fila][columna]
                for fila in range(len(matriz))
            ) + testigo.beta[columna] - testigo.alpha[columna]
            self.assertGreaterEqual(izquierda, 0)
        derecha = sum(
            testigo.y[fila] * terminos[fila] for fila in range(len(terminos))
        ) + sum(
            testigo.beta[columna] * 1 for columna in range(2)
        ) - sum(
            testigo.alpha[columna] * inferiores[columna] for columna in range(2)
        )
        self.assertLess(derecha, 0)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["testigos_farkas"],
            [
                {
                    "vertices": ["V"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["A->V", "U->V"],
                    "y": [-1],
                    "motivo": "capacidad",
                    "alpha": [3, 2],
                }
            ],
        )
        self.assertNotIn("beta", datos["testigos_farkas"][0])
        _sys.stderr.write(
            "MEDICION | P-139e | piso 1 y 1, y=-1, alpha=3,2 | rota\n"
        )

    def test_p139f_el_testigo_de_gomory_cierra_por_aritmetica_entera(self) -> None:
        red = self._canonica(24, self._empaques(), self._techos(1, 2))
        self.assertEqual(len(red.testigos_gomory), 1)
        testigo = red.testigos_gomory[0]
        self.assertEqual(
            (testigo.motivo, testigo.variable, testigo.modulo, testigo.residuo),
            ("mochila_acotada_infactible", "A->V", 5, 2),
        )
        coeficientes = testigo.coeficientes
        termino = testigo.termino
        # Aritmetica entera: gcd(12, 10) = 2 divide a -24; aislando A->V queda
        # (-12 / 2) x1 = -12 (mod 5), es decir 4 x1 = 3 (mod 5), x1 = 2 (mod 5).
        self.assertEqual((coeficientes, termino), ((-12, -10), -24))
        divisor = 0
        for coeficiente in coeficientes:
            divisor = _math.gcd(divisor, abs(coeficiente))
        self.assertEqual((divisor, termino % divisor), (2, 0))
        modulo = 5
        factor = ((-12 // 2) % modulo)
        self.assertEqual(_math.gcd(factor, modulo), 1)
        inverso = pow(factor, -1, modulo)
        self.assertEqual((factor * testigo.residuo) % modulo, ((-24 // 2) % modulo))
        self.assertEqual((inverso * ((-24 // 2) % modulo)) % modulo, 2)
        # La banda implicada de A->V es [1, 1]: el residuo 2 no cabe.
        self.assertEqual((testigo.inferiores, testigo.superiores), ((0, 0), (1, 2)))
        self.assertGreater(1 + ((testigo.residuo - 1) % modulo), 1)
        plantilla = self._cargar(self._PLANTILLA, "plantilla_gomory")
        self.assertTrue(plantilla._testigo_gomory_cierra(a_dict_red(red)["testigos_gomory"][0]))
        mutado = a_dict_red(red)["testigos_gomory"][0]
        mutado["residuo"] = 3
        self.assertFalse(plantilla._testigo_gomory_cierra(mutado))
        _sys.stderr.write(
            "MEDICION | P-139f | Gomory mod 5, residuo 2 | cierra\n"
        )

    def test_p139g_los_recibos_de_los_anillos_8_y_10_conservan_su_digesto(
        self,
    ) -> None:
        for directorio, digesto in (
            ("dictamen-red-tipado-b2b", self._DIGESTO_ANILLO8),
            ("dictamen-red-b2b", self._DIGESTO_ANILLO10),
        ):
            ruta = _os.path.join(_RAIZ, "examples", directorio, "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            self.assertEqual(datos["digest_red"], digesto)
            for clave in (
                "obstrucciones_integridad",
                "obstrucciones_capacidad",
                "testigos_farkas",
                "testigos_gomory",
            ):
                self.assertNotIn(clave, datos)
            if "flujo_tipado" in datos:
                for clave in ("empaques", "capacidades"):
                    self.assertNotIn(clave, datos["flujo_tipado"])
            red = desde_dict_red(datos)
            self.assertEqual(red.digest(), digesto)
            self.assertEqual(red.testigos_gomory, ())
        _sys.stderr.write(
            "MEDICION | P-139g | anillos 8 y 10 | d194c70f y fa3992cb\n"
        )

    def test_p139h_un_recibo_del_anillo_11_conserva_cuerpo_y_digesto(self) -> None:
        red = self._canonica(30, self._empaques(), self._techos(1, 1))
        self.assertEqual(red.digest(), self._DIGESTO_ANILLO11)
        self.assertEqual(red.testigos_gomory, ())
        self.assertEqual(red.flujos_deducidos, ())
        self.assertEqual(len(red.obstrucciones_capacidad), 1)
        self.assertEqual(red.obstrucciones_capacidad[0].exceso, 1)
        self.assertEqual(
            [(t.motivo, t.y, t.beta, t.alpha) for t in red.testigos_farkas],
            [("capacidad", (1,), (12, 10), (0, 0))],
        )
        datos = a_dict_red(red)
        self.assertNotIn("testigos_gomory", datos)
        self.assertNotIn("cotas", datos["obstrucciones_capacidad"][0])
        vuelta = desde_dict_red(_json.loads(_json.dumps(datos)))
        self.assertEqual(vuelta.digest(), self._DIGESTO_ANILLO11)
        _sys.stderr.write(
            "MEDICION | P-139h | anillo 11, techos 1 y 1 | f34f53f9\n"
        )

    def test_p139i_toda_cota_o_testigo_manipulado_levanta(self) -> None:
        mochila = a_dict_red(self._canonica(24, self._empaques(), self._techos(1, 2)))
        for seccion, campo, valor in (
            ("obstrucciones_integridad", "cotas", [["A->V", 0, 0], ["U->V", 0, 2]]),
            ("obstrucciones_integridad", "motivo", "frobenius_no_representable"),
            ("testigos_gomory", "residuo", 3),
            ("testigos_gomory", "modulo", 4),
            ("testigos_gomory", "variable", ""),
            ("testigos_gomory", "inferiores", [0, 1]),
        ):
            alterado = _json.loads(_json.dumps(mochila))
            alterado[seccion][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        for campo, valor in (
            ("capacidad_maxima", 0),
            ("capacidad_minima", 3),
            ("capacidad_minima", -1),
        ):
            alterado = _json.loads(_json.dumps(mochila))
            alterado["flujo_tipado"]["capacidades"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-139i | cotas y testigos | 9 levantadas\n"
        )

    def test_p139j_el_verificador_autonomo_distingue_rota_de_intacta_y_mutada(
        self,
    ) -> None:
        generador = self._cargar(self._GENERADOR, "generador_anillo12")
        casos = (
            (self._canonica(24, self._empaques(), self._techos(1, 2)), 1),
            (self._canonica(32, self._empaques(), self._techos(1, 2)), 0),
            (self._canonica(7, self._empaques(3, 2)), 0),
        )
        with _tempfile.TemporaryDirectory() as temporal:
            for indice, (red, esperado) in enumerate(casos):
                destino = _os.path.join(temporal, "paquete-%d" % indice)
                generador.generar(a_dict_red(red), destino)
                resultado = _subprocess.run(
                    [_sys.executable, "-B", _os.path.join(destino, "verificar_recibo.py")],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(resultado.returncode, esperado, resultado.stdout + resultado.stderr)
                self.assertIn("red |", resultado.stdout)
            with _io.open(_os.path.join(destino, "verificar_recibo.py"), encoding="utf-8") as flujo:
                fuente = flujo.read()
            self.assertNotIn("import protocol", fuente)
            self.assertNotIn("from protocol", fuente)
            roto = _os.path.join(temporal, "paquete-0")
            ruta = _os.path.join(roto, "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                texto = flujo.read()
            self.assertIn('"modulo": 5', texto)
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(texto.replace('"modulo": 5', '"modulo": 6', 1))
            resultado = _subprocess.run(
                [_sys.executable, "-B", _os.path.join(roto, "verificar_recibo.py")],
                capture_output=True,
                text=True,
            )
            self.assertEqual(resultado.returncode, 2, resultado.stdout + resultado.stderr)
        _sys.stderr.write(
            "MEDICION | P-139j | verificador RC 1, 0 y 2 | sin protocol\n"
        )


class TestRedAnillo13(_unittest.TestCase):
    """P-140 — reticulo acoplado, casco entero y capacidades compartidas.

    QUE MIDE. Que el corte ciego deje de razonar fila por fila cuando la
    obstruccion vive en la combinacion de filas: `2 x1 + x2 = 2` y
    `x1 + 2 x2 = 2` son factibles por separado, pero `3 (x1 + x2) = 4` no
    tiene solucion entera (P-140a). Que la dimension exacta del casco entero
    caiga por debajo de la racional: `2 x1 + 2 x2 + 3 x3 = 2` con techo 1 deja
    dos puntos enteros y una relacion implicita `x1 + x2 = 1` (P-140b). Y que
    una capacidad compartida que liga varios bordes pueda volver infactible un
    corte racionalmente factible, con certificado entero (`3 x1 + 2 x2 = 5`,
    `3 x1 + 3 x2 <= 5`) o con un Farkas extendido cuando la LP con la
    capacidad ya no tiene solucion (P-140c/P-140d).
    """

    _DIGESTO_ANILLO8 = (
        "d194c70f89d4461d410d7da3eaf75ec373b9d3ae9da3c73a65a0eace5df510ab"
    )
    _DIGESTO_ANILLO10 = (
        "fa3992cbf4e2e6a9a11b500dd8a185733286aec196285d0cfb8232d6bd105279"
    )
    _DIGESTO_ANILLO11 = (
        "f34f53f9ee7305f95ff4795c1f47d48890b4bc9aaeab8d02ca9a2985b83e1c61"
    )
    _GENERADOR = _os.path.join(_RAIZ, "examples", "generar_dictamen_b2b.py")
    _PLANTILLA = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        etapas,
        partidas: Sequence[Tuple[str, str, str, int, int]],
        empaques: Sequence[EmpaqueDeArista] = (),
        capacidades: Sequence[CapacidadDeArista] = (),
        compartidas: Sequence[RestriccionCompartida] = (),
    ) -> "ReciboRed":
        return componer_red_dag(
            etapas,
            flujo_tipado=FlujoTipado(
                tuple(PartidaTipada(*partida) for partida in partidas),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
            ),
        )

    def _canonica(
        self,
        cantidad: int,
        empaques: Sequence[EmpaqueDeArista],
        capacidades: Sequence[CapacidadDeArista] = (),
        compartidas: Sequence[RestriccionCompartida] = (),
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return self._red(
            (v, z),
            (
                ("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
            empaques,
            capacidades,
            compartidas,
        )

    def _empaques(self, primero: int = 3, segundo: int = 2):
        return (
            EmpaqueDeArista("A->V", "SKU-1", "pieza", primero),
            EmpaqueDeArista("U->V", "SKU-1", "pieza", segundo),
        )

    def _capacidad_compartida(self, capacidad: int) -> RestriccionCompartida:
        return RestriccionCompartida(
            "vol", "SKU-1", "pieza", ("A->V", "U->V"), (3, 3), capacidad
        )

    def _reparto(
        self,
        origenes: Sequence[str],
        empaques: Sequence[EmpaqueDeArista],
        capacidades: Sequence[CapacidadDeArista],
        cantidad: int,
        compartidas: Sequence[RestriccionCompartida] = (),
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, origenes)
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return self._red(
            (v, z),
            (
                ("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                ("ZZ->Z", "SKU-1", "pieza", 0, 0),
            ),
            empaques,
            capacidades,
            compartidas,
        )

    def _cargar(self, ruta: str, nombre: str):
        especificacion = _importlib_util.spec_from_file_location(nombre, ruta)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def test_p140a_dos_filas_factibles_no_hacen_un_sistema_entero(self) -> None:
        # 2 x1 + x2 = 2 y x1 + 2 x2 = 2: la LP existe por separado, pero
        # lambda = (1, 1) da 3 x1 + 3 x2 = 4, imposible en enteros.
        self.assertEqual(
            _testigo_reticulo_acoplado([[2, 1], [1, 2]], [2, 2]),
            ((1, 1), (3, 3), 4, 3, 1),
        )
        # El contrapunto positivo del mismo reticulo si tiene solucion (1, 2).
        self.assertIsNone(_testigo_reticulo_acoplado([[2, 1], [1, 2]], [4, 5]))
        _sys.stderr.write(
            "MEDICION | P-140a | 2x1+x2=2 y x1+2x2=2 | lambda (1,1), mod 3\n"
        )

    def test_p140b_el_casco_entero_contrae_la_dimension_racional(self) -> None:
        # 2 x1 + 2 x2 + 3 x3 = 2 con techo 1: la relajacion tiene dimension 2,
        # pero solo (1, 0, 0) y (0, 1, 0) son enteros; x3 = 0 y x1 + x2 = 1.
        self.assertEqual(
            _dimension_racional([[2, 2, 3]], [2], [0, 0, 0], [1, 1, 1]), 2
        )
        self.assertEqual(
            _casco_entero([[2, 2, 3]], [2], [0, 0, 0], [1, 1, 1]),
            (
                2,
                1,
                2,
                (((0, 0, 1), 0), ((1, 1, 0), 1)),
                ((2, 0),),
                "",
                4,
                _Fraction(1, 2),
                ((0, 1),),
            ),
        )
        _sys.stderr.write(
            "MEDICION | P-140b | dim_Q 2 y dim_Z 1, x3=0 y x1+x2=1\n"
        )

    def test_p140c_la_capacidad_compartida_forzó_una_variable_a_cero(self) -> None:
        # 3 x1 + 2 x2 = 5 con 3 x1 + 3 x2 <= 5: la LP es (5/3, 0). Restando la
        # capacidad de la igualdad queda x2 = 0 y despues 3 x1 = 5, imposible.
        compartida = self._capacidad_compartida(5)
        self.assertEqual(
            _certificado_compartido(
                [[3, 2]],
                [5],
                [compartida],
                ("A->V", "U->V"),
                [0, 0],
                [None, None],
            ),
            ((1, -1), "vol", 1, (3, 0), 5, 3, 2),
        )
        # Con capacidad 9 el entero (1, 1) existe: no hay certificado.
        self.assertIsNone(
            _certificado_compartido(
                [[3, 2]],
                [5],
                [self._capacidad_compartida(9)],
                ("A->V", "U->V"),
                [0, 0],
                [None, None],
            )
        )
        _sys.stderr.write(
            "MEDICION | P-140c | 3x1+2x2=5 y 3x1+3x2<=5 | x2=0, 3x1=5\n"
        )

    def test_p140d_el_farkas_extendido_lleva_el_multiplicador_compartido(self) -> None:
        # 3 x1 + 2 x2 = 5 con x1 + x2 <= 1 no tiene solucion racional. Con
        # y = -1 y gamma = 3: -M + 3 C = (0, 1) >= 0 y -5 + 3 = -2 < 0.
        testigo = _farkas_extendido(
            [[3, 2]], [5], [None, None], [0, 0], [((1, 1), 1)]
        )
        self.assertEqual(testigo, ((-1,), (0, 0), (0, 0), (3,)))
        y, beta, alpha, gamma = testigo
        for columna in range(2):
            izquierda = (
                y[0] * 3
                if columna == 0
                else y[0] * 2
            ) + beta[columna] - alpha[columna] + gamma[0] * 1
            self.assertGreaterEqual(izquierda, 0)
        derecha = y[0] * 5 + gamma[0] * 1
        self.assertLess(derecha, 0)
        # La misma igualdad con capacidad 9 si es factible: no hay Farkas.
        self.assertIsNone(
            _farkas_extendido(
                [[3, 2]], [5], [None, None], [0, 0], [((3, 3), 9)]
            )
        )
        _sys.stderr.write(
            "MEDICION | P-140d | y=-1 y gamma=3 | Farkas extendido cierra\n"
        )

    def test_p140e_la_capacidad_compartida_infactible_publica_su_certificado(
        self,
    ) -> None:
        red = self._canonica(
            5, self._empaques(), (), (self._capacidad_compartida(5),)
        )
        self.assertEqual(red.obstrucciones_capacidad, ())
        self.assertEqual(len(red.obstrucciones_integridad), 1)
        obstruccion = red.obstrucciones_integridad[0]
        self.assertEqual(obstruccion.motivo, "restriccion_compartida_infactible")
        self.assertEqual(obstruccion.combinacion, (1, 1))
        self.assertEqual(obstruccion.restriccion, "vol")
        self.assertEqual(obstruccion.empaques, ())
        self.assertEqual(len(red.testigos_gomory), 1)
        testigo = red.testigos_gomory[0]
        self.assertEqual(
            (testigo.motivo, testigo.modulo, testigo.residuo),
            ("restriccion_compartida_infactible", 3, 1),
        )
        self.assertFalse(red.conservado)
        self.assertIs(red.veredicto, _V.FRONTERA_ROTA)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["obstrucciones_integridad"],
            [
                {
                    "vertices": ["V"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["A->V", "U->V"],
                    "granularidad": 1,
                    "residuos": [],
                    "delta_agregado": -5,
                    "motivo": "restriccion_compartida_infactible",
                    "combinacion": [1, 1],
                    "restriccion": "vol",
                }
            ],
        )
        self.assertNotIn("objetivo", datos["obstrucciones_integridad"][0])
        self.assertNotIn("empaques", datos["obstrucciones_integridad"][0])
        _sys.stderr.write(
            "MEDICION | P-140e | 3x1+2x2=5 y 3x1+3x2<=5 | rota\n"
        )

    def test_p140f_la_lp_infactible_con_la_capacidad_publica_gamma(self) -> None:
        # 3 x1 + 2 x2 = 5 con 3 x1 + 3 x2 <= 1: ni la relajacion tiene solucion.
        red = self._canonica(5, self._empaques(), (), (self._capacidad_compartida(1),))
        self.assertEqual(len(red.obstrucciones_integridad), 1)
        self.assertEqual(
            red.obstrucciones_integridad[0].motivo,
            "restriccion_compartida_infactible",
        )
        self.assertEqual(red.obstrucciones_integridad[0].combinacion, ())
        self.assertEqual(len(red.testigos_farkas), 1)
        self.assertEqual(
            (red.testigos_farkas[0].motivo, red.testigos_farkas[0].gamma),
            ("restriccion_compartida", (1,)),
        )
        self.assertFalse(red.conservado)
        datos = a_dict_red(red)
        self.assertEqual(
            datos["testigos_farkas"],
            [
                {
                    "vertices": ["V"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["A->V", "U->V"],
                    "y": [1],
                    "motivo": "restriccion_compartida",
                    "gamma": [1],
                }
            ],
        )
        _sys.stderr.write(
            "MEDICION | P-140f | 3x1+3x2<=1 | Farkas con gamma 1\n"
        )

    def test_p140g_el_casco_entero_viaja_en_el_recibo_y_no_rompe_la_conservacion(
        self,
    ) -> None:
        empaques = (
            EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
            EmpaqueDeArista("U->V", "SKU-1", "pieza", 2),
            EmpaqueDeArista("W->V", "SKU-1", "pieza", 3),
        )
        capacidades = tuple(
            CapacidadDeArista(etiqueta, "SKU-1", "pieza", 1)
            for etiqueta in ("A->V", "U->V", "W->V")
        )
        red = self._reparto(("A", "U", "W"), empaques, capacidades, 2)
        self.assertEqual(red.obstrucciones_integridad, ())
        self.assertEqual(red.testigos_gomory, ())
        self.assertTrue(red.conservado)
        self.assertIs(red.veredicto, _V.INTACTA)
        self.assertEqual(len(red.cascos_enteros), 1)
        casco = red.cascos_enteros[0]
        self.assertEqual(
            (casco.dimension_racional, casco.dimension_entera, casco.puntos),
            (2, 1, 2),
        )
        self.assertIn(((1, 1, 0), 1), casco.relaciones)
        self.assertEqual(casco.fijas, (("W->V", 0),))
        self.assertEqual(
            a_dict_red(red)["cascos_enteros"],
            [
                {
                    "vertices": ["V"],
                    "sku": "SKU-1",
                    "unidad": "pieza",
                    "bordes": ["A->V", "U->V", "W->V"],
                    "dimension_racional": 2,
                    "dimension_entera": 1,
                    "puntos": 2,
                    "relaciones": [[[0, 0, 1], 0], [[1, 1, 0], 1]],
                    "fijas": [["W->V", 0]],
                    "volumen_caja": 4,
                    "densidad_reticulo": [1, 2],
                    "acoplamientos": [["A->V", "U->V"]],
                }
            ],
        )
        _sys.stderr.write(
            "MEDICION | P-140g | casco dim_Q 2 y dim_Z 1 | intacta\n"
        )

    def test_p140h_toda_restriccion_o_campo_del_anillo13_manipulado_levanta(
        self,
    ) -> None:
        compartida = self._capacidad_compartida(5)
        infactible = a_dict_red(
            self._canonica(5, self._empaques(), (), (compartida,))
        )
        farkas = a_dict_red(
            self._canonica(5, self._empaques(), (), (self._capacidad_compartida(1),))
        )
        casco = a_dict_red(
            self._reparto(
                ("A", "U", "W"),
                (
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("W->V", "SKU-1", "pieza", 3),
                ),
                tuple(
                    CapacidadDeArista(etiqueta, "SKU-1", "pieza", 1)
                    for etiqueta in ("A->V", "U->V", "W->V")
                ),
                2,
            )
        )
        for base in (infactible, farkas, casco):
            self.assertEqual(
                a_dict_red(desde_dict_red(_json.loads(_json.dumps(base)))), base
            )
        mutaciones = (
            (infactible, ("obstrucciones_integridad", 0, "combinacion"), [1, -1]),
            (infactible, ("obstrucciones_integridad", 0, "restriccion"), "otra"),
            (infactible, ("obstrucciones_integridad", 0, "motivo"), "residuo"),
            (farkas, ("testigos_farkas", 0, "gamma"), [2]),
            (farkas, ("testigos_farkas", 0, "motivo"), "capacidad"),
            (casco, ("cascos_enteros", 0, "dimension_entera"), 2),
            (casco, ("cascos_enteros", 0, "relaciones"), [[[1, 1, 0], 0]]),
            (casco, ("cascos_enteros", 0, "fijas"), []),
            (infactible, ("flujo_tipado", "restricciones_compartidas"), []),
        )
        for base, ruta, valor in mutaciones:
            alterado = _json.loads(_json.dumps(base))
            puntero = alterado
            for clave in ruta[:-1]:
                puntero = puntero[clave]
            puntero[ruta[-1]] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        for campo, valor in (
            ("capacidad", 6),
            ("coeficientes", [3, 2]),
            ("bordes", ["U->V", "A->V"]),
            ("etiqueta", "otra"),
        ):
            alterado = _json.loads(_json.dumps(infactible))
            alterado["flujo_tipado"]["restricciones_compartidas"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-140h | 13 mutaciones del anillo 13 | levantadas\n"
        )

    def test_p140i_los_anillos_anteriores_conservan_digesto_y_cuerpo(self) -> None:
        for directorio, digesto in (
            ("dictamen-red-tipado-b2b", self._DIGESTO_ANILLO8),
            ("dictamen-red-b2b", self._DIGESTO_ANILLO10),
        ):
            ruta = _os.path.join(_RAIZ, "examples", directorio, "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            self.assertEqual(datos["digest_red"], digesto)
            for clave in ("cascos_enteros",):
                self.assertNotIn(clave, datos)
            if "flujo_tipado" in datos:
                self.assertNotIn(
                    "restricciones_compartidas", datos["flujo_tipado"]
                )
            red = desde_dict_red(datos)
            self.assertEqual(red.digest(), digesto)
            self.assertEqual(red.cascos_enteros, ())
        red = self._canonica(30, self._empaques(12, 10), (
            CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
            CapacidadDeArista("U->V", "SKU-1", "pieza", 1),
        ))
        self.assertEqual(red.digest(), self._DIGESTO_ANILLO11)
        self.assertEqual(red.cascos_enteros, ())
        self.assertEqual(red.flujo_tipado.restricciones_compartidas, ())
        datos = a_dict_red(red)
        self.assertNotIn("cascos_enteros", datos)
        self.assertNotIn("restricciones_compartidas", datos["flujo_tipado"])
        _sys.stderr.write(
            "MEDICION | P-140i | anillos 8, 10 y 11 | mismos digestos\n"
        )

    def test_p140j_el_verificador_autonomo_recomputa_el_anillo13(self) -> None:
        generador = self._cargar(self._GENERADOR, "generador_anillo13")
        casos = (
            (
                self._canonica(
                    5, self._empaques(), (), (self._capacidad_compartida(5),)
                ),
                1,
            ),
            (
                self._canonica(
                    5, self._empaques(), (), (self._capacidad_compartida(1),)
                ),
                1,
            ),
            (
                self._reparto(
                    ("A", "U", "W"),
                    (
                        EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                        EmpaqueDeArista("U->V", "SKU-1", "pieza", 2),
                        EmpaqueDeArista("W->V", "SKU-1", "pieza", 3),
                    ),
                    tuple(
                        CapacidadDeArista(etiqueta, "SKU-1", "pieza", 1)
                        for etiqueta in ("A->V", "U->V", "W->V")
                    ),
                    2,
                ),
                0,
            ),
        )
        with _tempfile.TemporaryDirectory() as temporal:
            for indice, (red, esperado) in enumerate(casos):
                destino = _os.path.join(temporal, "paquete-%d" % indice)
                generador.generar(a_dict_red(red), destino)
                resultado = _subprocess.run(
                    [
                        _sys.executable,
                        "-B",
                        _os.path.join(destino, "verificar_recibo.py"),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    resultado.returncode,
                    esperado,
                    resultado.stdout + resultado.stderr,
                )
                self.assertIn("red |", resultado.stdout)
            with _io.open(
                _os.path.join(temporal, "paquete-0", "verificar_recibo.py"),
                encoding="utf-8",
            ) as flujo:
                fuente = flujo.read()
            self.assertNotIn("import protocol", fuente)
            self.assertNotIn("from protocol", fuente)
            ruta = _os.path.join(temporal, "paquete-0", "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                texto = flujo.read()
            self.assertIn('"combinacion": [', texto)
            self.assertIn('"restriccion": "vol"', texto)
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(texto.replace('"modulo": 3', '"modulo": 4', 1))
            resultado = _subprocess.run(
                [
                    _sys.executable,
                    "-B",
                    _os.path.join(temporal, "paquete-0", "verificar_recibo.py"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                resultado.returncode, 2, resultado.stdout + resultado.stderr
            )
            ruta = _os.path.join(temporal, "paquete-2", "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                texto = flujo.read()
            self.assertIn('"dimension_entera": 1', texto)
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(
                    texto.replace('"dimension_entera": 1', '"dimension_entera": 2', 1)
                )
            resultado = _subprocess.run(
                [
                    _sys.executable,
                    "-B",
                    _os.path.join(temporal, "paquete-2", "verificar_recibo.py"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                resultado.returncode, 2, resultado.stdout + resultado.stderr
            )
        _sys.stderr.write(
            "MEDICION | P-140j | verificador RC 1, 1, 0 y 2 | sin protocol\n"
        )


class TestRedAnillo14(_unittest.TestCase):
    """P-141 — densidad entera, brecha de integralidad y reparacion L1.

    QUE MIDE. Que el casco entero publique cuanto de la caja racional ocupa
    `P_Z` (`rho = |P_Z| / prod(u_e - l_e + 1)`) y que dos aristas libres puedan
    estar acopladas sin que su proyeccion sea un producto (P-141a/P-141b). Que
    un objetivo entero declarado sobre los bordes ciegos separe el optimo
    racional del entero y certifique la brecha con un dual exacto (P-141c). Que
    un corte sin plan entero publique su reparacion L1 minima y que una
    capacidad compartida publique el margen entero que le queda antes de
    vaciarse (P-141d/P-141e). Y que esos campos viajen en el recibo, se
    recomputen desde las partidas y que el verificador autonomo los refute si
    se tocan (P-141f a P-141j).
    """

    _DIGESTO_ANILLO8 = (
        "d194c70f89d4461d410d7da3eaf75ec373b9d3ae9da3c73a65a0eace5df510ab"
    )
    _DIGESTO_ANILLO10 = (
        "fa3992cbf4e2e6a9a11b500dd8a185733286aec196285d0cfb8232d6bd105279"
    )
    _DIGESTO_ANILLO11 = (
        "f34f53f9ee7305f95ff4795c1f47d48890b4bc9aaeab8d02ca9a2985b83e1c61"
    )
    _GENERADOR = _os.path.join(_RAIZ, "examples", "generar_dictamen_b2b.py")

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red_tres(
        self,
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
        ponderaciones=(),
        perturbaciones=(),
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U", "W"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
                objetivo,
                tuple(ponderaciones),
                tuple(perturbaciones),
            ),
        )

    def _red_dos(
        self,
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
        ponderaciones=(),
        perturbaciones=(),
        dual_entero: bool = False,
        perturbaciones_acopladas=(),
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
                objetivo,
                tuple(ponderaciones),
                tuple(perturbaciones),
                dual_entero,
                tuple(perturbaciones_acopladas),
            ),
        )

    def _empaques_tres(self, primero: int, segundo: int, tercero: int):
        return (
            EmpaqueDeArista("A->V", "SKU-1", "pieza", primero),
            EmpaqueDeArista("U->V", "SKU-1", "pieza", segundo),
            EmpaqueDeArista("W->V", "SKU-1", "pieza", tercero),
        )

    def _techos_tres(self):
        return tuple(
            CapacidadDeArista(etiqueta, "SKU-1", "pieza", 1)
            for etiqueta in ("A->V", "U->V", "W->V")
        )

    def _cargar(self, ruta: str, nombre: str):
        especificacion = _importlib_util.spec_from_file_location(nombre, ruta)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _mutar(self, base, ruta, valor):
        alterado = _json.loads(_json.dumps(base))
        puntero = alterado
        for clave in ruta[:-1]:
            puntero = puntero[clave]
        puntero[ruta[-1]] = valor
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)

    def test_p141a_la_caja_racional_acota_el_cardinal_entero(self) -> None:
        # 2 x1 + 2 x2 + 3 x3 = 2 con techo 1: la relajacion permite una caja de
        # 4 celdas (2 * 2 * 1) y solo dos son enteras; rho = 1/2.
        self.assertEqual(
            _casco_entero([[2, 2, 3]], [2], [0, 0, 0], [1, 1, 1]),
            (
                2,
                1,
                2,
                (((0, 0, 1), 0), ((1, 1, 0), 1)),
                ((2, 0),),
                "",
                4,
                _Fraction(1, 2),
                ((0, 1),),
            ),
        )
        _sys.stderr.write(
            "MEDICION | P-141a | 2x1+2x2+3x3=2 | caja 4, |P_Z| 2, rho 1/2\n"
        )

    def test_p141b_el_acoplamiento_no_rectangular_es_un_par_libre(self) -> None:
        # La diagonal (0,0),(1,1) no es el producto de sus proyecciones; la
        # caja completa si lo es y no publica acoplamiento.
        self.assertEqual(
            _acoplamientos_no_rectangulares(((0, 0), (1, 1))), ((0, 1),)
        )
        self.assertEqual(
            _acoplamientos_no_rectangulares(
                ((0, 0), (0, 1), (1, 0), (1, 1))
            ),
            (),
        )
        # Las coordenadas fijas de un casco no cuentan como libres.
        self.assertEqual(
            _acoplamientos_no_rectangulares(((0, 0, 7), (1, 1, 7))), ((0, 1),)
        )
        _sys.stderr.write(
            "MEDICION | P-141b | diagonal vs producto | acopla (0,1)\n"
        )

    def test_p141c_la_brecha_separa_el_optimo_racional_del_entero(self) -> None:
        # min x1 + x2 + 10 x3 con 2 x1 + 2 x2 + x3 = 3, techo 1: la relajacion
        # alcanza 3/2 en (1, 1/2, 0); el entero minimo vale 11 en (1, 0, 1) o
        # (0, 1, 1); la brecha es 19/2.
        brecha = _brecha_integralidad(
            [[2, 2, 1]], [3], [0, 0, 0], [1, 1, 1], [1, 1, 10], "minimizar"
        )
        self.assertIsNotNone(brecha)
        assert brecha is not None
        self.assertEqual(
            (
                brecha[0],
                brecha[1],
                brecha[2],
                brecha[3],
                brecha[7],
            ),
            (
                _Fraction(3, 2),
                11,
                _Fraction(19, 2),
                (0, 1, 1),
                _Fraction(-3, 2),
            ),
        )
        # El dual certifica -3/2, el optimo del objetivo efectivo (minimizar).
        self.assertEqual(brecha[4], (_Fraction(-1, 2),))
        self.assertEqual(brecha[6], (_Fraction(0), _Fraction(0), _Fraction(19, 2)))
        # El mismo corte maximizando alcanza 11 con enteros: brecha cero.
        maxima = _brecha_integralidad(
            [[2, 2, 1]], [3], [0, 0, 0], [1, 1, 1], [1, 1, 10], "maximizar"
        )
        self.assertIsNotNone(maxima)
        assert maxima is not None
        self.assertEqual((maxima[0], maxima[1], maxima[2]), (11, 11, 0))
        _sys.stderr.write(
            "MEDICION | P-141c | 2x1+2x2+x3=3 | 3/2 vs 11, brecha 19/2\n"
        )

    def test_p141d_la_reparacion_l1_es_el_plan_entero_mas_barato(self) -> None:
        # 12 x1 + 10 x2 = 24 con x1 <= 1, x2 <= 2: ningun entero la satisface;
        # (1, 1) deja residuo -2 y es el mas barato de corregir.
        self.assertEqual(
            _reparacion_entera([[12, 10]], [24], [0, 0], [1, 2]),
            (2, (1, 1), (-2,)),
        )
        # En la red la fila de incidencia va negada: el mismo punto deja +2.
        self.assertEqual(
            _reparacion_entera([[-12, -10]], [-24], [0, 0], [1, 2]),
            (2, (1, 1), (2,)),
        )
        _sys.stderr.write(
            "MEDICION | P-141d | 12x1+10x2=24 | (1,1) a distancia L1 2\n"
        )

    def test_p141e_el_margen_entero_vacia_la_capacidad_compartida(self) -> None:
        # 3 x1 + 2 x2 = 5 con 3 x1 + 3 x2 <= 9 deja (1, 1): c . x = 6. Para
        # vaciarla hay que bajar la capacidad a 5, un decremento de 4.
        self.assertEqual(
            _margen_entero_minimo([[3, 2]], [5], [0, 0], [1, 1], [3, 3], 9),
            (4, (1, 1)),
        )
        # Con capacidad 5 el entero ya no cabe: el margen es cero.
        self.assertEqual(
            _margen_entero_minimo([[3, 2]], [5], [0, 0], [1, 1], [3, 3], 5),
            (0, ()),
        )
        _sys.stderr.write(
            "MEDICION | P-141e | 3x1+2x2=5 y 3x1+3x2<=9 | margen 4\n"
        )

    def test_p141f_el_recibo_publica_volumen_densidad_y_acoplamiento(self) -> None:
        red = self._red_tres(
            2, self._empaques_tres(2, 2, 3), self._techos_tres()
        )
        self.assertTrue(red.conservado)
        self.assertEqual(len(red.cascos_enteros), 1)
        casco = red.cascos_enteros[0]
        self.assertEqual(casco.puntos, 2)
        self.assertEqual(casco.volumen_caja, 4)
        self.assertEqual(casco.densidad_reticulo, _Fraction(1, 2))
        self.assertEqual(casco.acoplamientos, (("A->V", "U->V"),))
        self.assertEqual(casco.fijas, (("W->V", 0),))
        datos = a_dict_red(red)
        self.assertEqual(
            datos["cascos_enteros"][0]["volumen_caja"], 4
        )
        self.assertEqual(
            datos["cascos_enteros"][0]["densidad_reticulo"], [1, 2]
        )
        self.assertEqual(
            datos["cascos_enteros"][0]["acoplamientos"], [["A->V", "U->V"]]
        )
        self.assertNotIn("brechas_integralidad", datos)
        self.assertNotIn("reparaciones_enteras", datos)
        self.assertNotIn("margenes_enteros", datos)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-141f | caja 4, rho 1/2, acopla A/U | conserva\n"
        )

    def test_p141g_el_objetivo_viaja_y_la_brecha_no_rompe_la_conservacion(
        self,
    ) -> None:
        objetivo = ObjetivoDeAristas(
            "minimizar", (("A->V", 1), ("U->V", 1), ("W->V", 10))
        )
        red = self._red_tres(
            3,
            self._empaques_tres(2, 2, 1),
            self._techos_tres(),
            objetivo=objetivo,
        )
        self.assertTrue(red.conservado)
        self.assertEqual(len(red.brechas_integralidad), 1)
        brecha = red.brechas_integralidad[0]
        self.assertEqual(
            (
                brecha.optimo_racional,
                brecha.optimo_entero,
                brecha.brecha,
                brecha.testigo_entero,
            ),
            (_Fraction(3, 2), 11, _Fraction(19, 2), (0, 1, 1)),
        )
        datos = a_dict_red(red)
        self.assertEqual(
            datos["flujo_tipado"]["objetivo"],
            {
                "sentido": "minimizar",
                "pesos": [["A->V", 1], ["U->V", 1], ["W->V", 10]],
            },
        )
        self.assertEqual(datos["brechas_integralidad"][0]["brecha"], [19, 2])
        self.assertEqual(
            datos["brechas_integralidad"][0]["dual_valor"], [-3, 2]
        )
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-141g | objetivo min 1,1,10 | brecha 19/2, conserva\n"
        )

    def test_p141h_el_recibo_publica_reparacion_y_margen(self) -> None:
        reparacion = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
        )
        self.assertFalse(reparacion.conservado)
        self.assertEqual(len(reparacion.reparaciones_enteras), 1)
        entera = reparacion.reparaciones_enteras[0]
        self.assertEqual(entera.distancia_l1_minima, 2)
        self.assertEqual(entera.testigo_x, (1, 1))
        self.assertEqual(tuple(abs(v) for v in entera.residuo_filas), (2,))
        datos_reparacion = a_dict_red(reparacion)
        self.assertEqual(
            datos_reparacion["reparaciones_enteras"][0]["distancia_l1_minima"], 2
        )
        self.assertEqual(
            datos_reparacion["reparaciones_enteras"][0]["testigo_x"], [1, 1]
        )

        margen = self._red_dos(
            5,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 3),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            (),
            (RestriccionCompartida("vol", "SKU-1", "pieza", ("A->V", "U->V"), (3, 3), 9),),
        )
        self.assertTrue(margen.conservado)
        self.assertEqual(
            [
                (m.etiqueta, m.margen_entero_minimo, m.testigo)
                for m in margen.margenes_enteros
            ],
            [("vol", 4, (1, 1))],
        )
        datos_margen = a_dict_red(margen)
        self.assertEqual(
            datos_margen["margenes_enteros"][0]["margen_entero_minimo"], 4
        )
        self.assertEqual(desde_dict_red(datos_margen).digest(), margen.digest())
        _sys.stderr.write(
            "MEDICION | P-141h | reparacion (1,1) y margen 4 | viajan\n"
        )

    def test_p141i_las_trece_mutaciones_del_anillo14_se_levantan(self) -> None:
        casco = a_dict_red(
            self._red_tres(2, self._empaques_tres(2, 2, 3), self._techos_tres())
        )
        brecha = a_dict_red(
            self._red_tres(
                3,
                self._empaques_tres(2, 2, 1),
                self._techos_tres(),
                objetivo=ObjetivoDeAristas(
                    "minimizar", (("A->V", 1), ("U->V", 1), ("W->V", 10))
                ),
            )
        )
        reparacion = a_dict_red(
            self._red_dos(
                24,
                (
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
                ),
                (
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
            )
        )
        margen = a_dict_red(
            self._red_dos(
                5,
                (
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 3),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                (),
                (RestriccionCompartida("vol", "SKU-1", "pieza", ("A->V", "U->V"), (3, 3), 9),),
            )
        )
        mutaciones = (
            (brecha, ("flujo_tipado", "objetivo", "sentido"), "maximizar"),
            (brecha, ("flujo_tipado", "objetivo", "pesos", 0, 1), 2),
            (brecha, ("brechas_integralidad", 0, "optimo_entero"), 10),
            (brecha, ("brechas_integralidad", 0, "brecha"), [0, 1]),
            (brecha, ("brechas_integralidad", 0, "dual_valor"), [3, 2]),
            (casco, ("cascos_enteros", 0, "volumen_caja"), 8),
            (casco, ("cascos_enteros", 0, "densidad_reticulo"), [1, 4]),
            (casco, ("cascos_enteros", 0, "acoplamientos"), []),
            (casco, ("cascos_enteros", 0, "puntos"), 1),
            (reparacion, ("reparaciones_enteras", 0, "distancia_l1_minima"), 4),
            (reparacion, ("reparaciones_enteras", 0, "testigo_x"), [0, 1]),
            (margen, ("margenes_enteros", 0, "margen_entero_minimo"), 5),
            (margen, ("margenes_enteros", 0, "testigo"), [0, 1]),
        )
        for base, ruta, valor in mutaciones:
            self._mutar(base, ruta, valor)
        for directorio, digesto in (
            ("dictamen-red-tipado-b2b", self._DIGESTO_ANILLO8),
            ("dictamen-red-b2b", self._DIGESTO_ANILLO10),
        ):
            ruta = _os.path.join(_RAIZ, "examples", directorio, "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                datos = _json.load(flujo)
            self.assertEqual(datos["digest_red"], digesto)
        _sys.stderr.write(
            "MEDICION | P-141i | 13 mutaciones del anillo 14 | levantadas\n"
        )

    def test_p141j_el_verificador_autonomo_recomputa_el_anillo14(self) -> None:
        generador = self._cargar(self._GENERADOR, "generador_anillo14")
        casos = (
            (
                self._red_tres(2, self._empaques_tres(2, 2, 3), self._techos_tres()),
                0,
            ),
            (
                self._red_tres(
                    3,
                    self._empaques_tres(2, 2, 1),
                    self._techos_tres(),
                    objetivo=ObjetivoDeAristas(
                        "minimizar", (("A->V", 1), ("U->V", 1), ("W->V", 10))
                    ),
                ),
                0,
            ),
            (
                self._red_dos(
                    24,
                    (
                        EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                        EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
                    ),
                    (
                        CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                        CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                    ),
                ),
                1,
            ),
            (
                self._red_dos(
                    5,
                    (
                        EmpaqueDeArista("A->V", "SKU-1", "pieza", 3),
                        EmpaqueDeArista("U->V", "SKU-1", "pieza", 2),
                    ),
                    (),
                    (RestriccionCompartida("vol", "SKU-1", "pieza", ("A->V", "U->V"), (3, 3), 9),),
                ),
                0,
            ),
        )
        with _tempfile.TemporaryDirectory() as temporal:
            for indice, (red, esperado) in enumerate(casos):
                destino = _os.path.join(temporal, "paquete-%d" % indice)
                generador.generar(a_dict_red(red), destino)
                resultado = _subprocess.run(
                    [
                        _sys.executable,
                        "-B",
                        _os.path.join(destino, "verificar_recibo.py"),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    resultado.returncode,
                    esperado,
                    resultado.stdout + resultado.stderr,
                )
                self.assertIn("red |", resultado.stdout)
            with _io.open(
                _os.path.join(temporal, "paquete-1", "verificar_recibo.py"),
                encoding="utf-8",
            ) as flujo:
                fuente = flujo.read()
            self.assertNotIn("import protocol", fuente)
            self.assertNotIn("from protocol", fuente)
            ruta = _os.path.join(temporal, "paquete-1", "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                texto = flujo.read()
            self.assertIn('"brecha": [\n', texto)
            self.assertIn('"dimension_entera"', texto)
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(texto.replace('"optimo_entero": 11', '"optimo_entero": 10', 1))
            resultado = _subprocess.run(
                [
                    _sys.executable,
                    "-B",
                    _os.path.join(temporal, "paquete-1", "verificar_recibo.py"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                resultado.returncode, 2, resultado.stdout + resultado.stderr
            )
        _sys.stderr.write(
            "MEDICION | P-141j | verificador RC 0, 0, 1 y 0 | sin protocol\n"
        )


class TestRedAnillo15(_unittest.TestCase):
    """Falsadores del anillo 15: L1 ponderada, radio direccional y frontera."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red_dos(
        self,
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
        ponderaciones=(),
        perturbaciones=(),
        dual_entero: bool = False,
        perturbaciones_acopladas=(),
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
                objetivo,
                tuple(ponderaciones),
                tuple(perturbaciones),
                dual_entero,
                tuple(perturbaciones_acopladas),
            ),
        )

    def _mutar(self, base, ruta, valor):
        alterado = _json.loads(_json.dumps(base))
        puntero = alterado
        for clave in ruta[:-1]:
            puntero = puntero[clave]
        puntero[ruta[-1]] = valor
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)

    def _cargar(self, ruta: str, nombre: str):
        especificacion = _importlib_util.spec_from_file_location(nombre, ruta)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def test_p151a_la_ponderacion_mueve_el_testigo_de_la_reparacion(self) -> None:
        # M = [[1, 1], [1, 2]], b = (0, 2), caja [0, 2]^2. Sin pesos gana
        # (0, 1) a distancia 1; con pesos (3, 1) gana (0, 0) a distancia 2.
        self.assertEqual(
            _reparacion_entera([[1, 1], [1, 2]], [0, 2], [0, 0], [2, 2]),
            (1, (0, 1), (1, 0)),
        )
        self.assertEqual(
            _reparacion_entera(
                [[1, 1], [1, 2]], [0, 2], [0, 0], [2, 2], pesos=(3, 1)
            ),
            (2, (0, 0), (0, -2)),
        )
        _sys.stderr.write(
            "MEDICION | P-151a | pesos (3,1) mueven (0,1)->(0,0) | 2\n"
        )

    def test_p151b_el_certificado_por_congruencia_es_solido(self) -> None:
        # 4 x1 + 6 x2 = 1 no tiene entero; (0, 0) deja residuo -1 a distancia
        # 2 con peso 2. La banda [1, 1] no contiene multiplos de gcd(4,6)=2.
        certificado = _certificado_minimalidad(
            [[4, 6]], [1], [0, 0], [1, 1], [2], 2, (0, 0)
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "congruencia")
        self.assertEqual(certificado.modulo, 2)
        self.assertEqual(certificado.residuo, -1)
        self.assertEqual(certificado.banda_prohibida, (1, 1))
        # Con dos filas no se publica un dual pequeno: solo el barrido exacto.
        barrido = _certificado_minimalidad(
            [[1, 1], [1, 2]],
            [0, 2],
            [0, 0],
            [2, 2],
            [3, 1],
            2,
            (0, 0),
        )
        self.assertIsNotNone(barrido)
        assert barrido is not None
        self.assertEqual(barrido.metodo, "barrido_lexicografico")
        self.assertEqual(barrido.puntos_explorados, 9)
        _sys.stderr.write(
            "MEDICION | P-151b | congruencia modulo 2 y barrido de 9 | solidos\n"
        )

    def test_p151c_la_reparacion_ponderada_viaja_con_su_certificado(self) -> None:
        red = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
        )
        self.assertEqual(len(red.reparaciones_enteras), 1)
        reparacion = red.reparaciones_enteras[0]
        self.assertEqual(reparacion.distancia_l1_minima, 6)
        self.assertEqual(reparacion.testigo_x, (1, 1))
        self.assertEqual(reparacion.ponderaciones, (("V", 3),))
        self.assertIsNotNone(reparacion.certificado)
        assert reparacion.certificado is not None
        self.assertEqual(reparacion.certificado.metodo, "barrido_lexicografico")
        datos = a_dict_red(red)
        self.assertEqual(
            datos["flujo_tipado"]["ponderaciones"], [{"etiqueta": "V", "peso": 3}]
        )
        entrada = datos["reparaciones_enteras"][0]
        self.assertEqual(entrada["ponderaciones"], [["V", 3]])
        self.assertEqual(entrada["certificado"]["metodo"], "barrido_lexicografico")
        self.assertEqual(entrada["certificado"]["distancia"], 6)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-151c | reparacion ponderada 6 y certificado | viajan\n"
        )

    def test_p151d_el_radio_direccional_aguanta_cuatro_pasos(self) -> None:
        # 2 x1 + 3 x2 = 6 con x1 <= 3, x2 <= 2. La fila se guarda
        # negativa, asi que la direccion +1 baja el termino en 1 por paso:
        # 5, 4, 3 y 2 siguen alcanzables; 1 rompe en t = 5.
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=(PerturbacionDeclarada("V", 1),),
        )
        self.assertEqual(len(red.radios_estabilidad), 1)
        radio = red.radios_estabilidad[0]
        self.assertEqual((radio.radio, radio.estable, radio.ruptura), (4, True, 5))
        self.assertEqual(radio.punto_estable, (1, 0))
        self.assertEqual(radio.motivo, "")
        self.assertEqual(radio.distancia_ruptura, 1)
        self.assertEqual(radio.testigo_ruptura, (0, 0))
        datos = a_dict_red(red)
        self.assertEqual(
            datos["flujo_tipado"]["perturbaciones"],
            [{"vertice": "V", "direccion": 1}],
        )
        entrada = datos["radios_estabilidad"][0]
        self.assertEqual((entrada["radio"], entrada["ruptura"]), (4, 5))
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-151d | radio 4, ruptura 5 | viajan\n"
        )

    def test_p151e_sin_plan_inicial_el_radio_es_cero(self) -> None:
        red = self._red_dos(
            23,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=(PerturbacionDeclarada("V", 1),),
        )
        radio = red.radios_estabilidad[0]
        self.assertEqual((radio.radio, radio.estable, radio.ruptura), (0, False, 0))
        self.assertEqual(radio.motivo, "sin_plan_entero_inicial")
        self.assertEqual(radio.distancia_ruptura, 1)
        self.assertEqual(radio.testigo_ruptura, (1, 1))
        self.assertEqual(radio.punto_estable, ())
        _sys.stderr.write(
            "MEDICION | P-151e | corte roto en t=0 | radio 0\n"
        )

    def test_p151f_el_defecto_de_frontera_refuta_la_superaditividad(self) -> None:
        # G1 y G2 tienen deficit firmado 1/2 cada uno; la compuesta tambien.
        # El defecto de frontera es -1/2: el todo es MENOS que las partes.
        def brecha(nombre: str, racional, entero: int) -> BrechaIntegralidad:
            return BrechaIntegralidad(
                vertices=(nombre,),
                sku="SKU-1",
                unidad="pieza",
                bordes=(nombre + "->x",),
                sentido="maximizar",
                optimo_racional=_Fraction(racional),
                optimo_entero=entero,
                brecha=_Fraction(racional) - entero,
                testigo_entero=(entero,),
            )

        izquierda = brecha("G1", _Fraction(1, 2), 0)
        derecha = brecha("G2", _Fraction(1, 2), 0)
        compuesta = brecha("G1+G2", _Fraction(1, 2), 0)
        defecto, lazo_racional, lazo_entero = _defecto_de_frontera(
            izquierda, derecha, compuesta
        )
        self.assertEqual(defecto, _Fraction(-1, 2))
        self.assertEqual(lazo_racional, _Fraction(1, 2))
        self.assertEqual(lazo_entero, 0)
        # deficit(G1+G2) = 1/2 < 1 = deficit(G1) + deficit(G2): la
        # superaditividad es falsa y la identidad exacta la reemplaza.
        deficit_compuesta = (
            compuesta.optimo_racional - compuesta.optimo_entero
        )
        self.assertEqual(
            deficit_compuesta,
            (
                izquierda.optimo_racional
                - izquierda.optimo_entero
                + derecha.optimo_racional
                - derecha.optimo_entero
                + defecto
            ),
        )
        _sys.stderr.write(
            "MEDICION | P-151f | defecto -1/2 | superaditividad refutada\n"
        )

    def test_p151g_las_mutaciones_del_anillo15_se_levantan(self) -> None:
        ponderada = a_dict_red(
            self._red_dos(
                24,
                (
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
                ),
                (
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                ponderaciones=(PonderacionDeVertice("V", 3),),
            )
        )
        perturbada = a_dict_red(
            self._red_dos(
                22,
                (
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
                ),
                (
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                perturbaciones=(PerturbacionDeclarada("V", -1),),
            )
        )
        mutaciones = (
            (ponderada, ("flujo_tipado", "ponderaciones", 0, "peso"), 1),
            (ponderada, ("reparaciones_enteras", 0, "distancia_l1_minima"), 2),
            (ponderada, ("reparaciones_enteras", 0, "ponderaciones", 0, 1), 1),
            (ponderada, ("reparaciones_enteras", 0, "certificado", "metodo"), "congruencia"),
            (ponderada, ("reparaciones_enteras", 0, "certificado", "puntos_explorados"), 1),
            (perturbada, ("flujo_tipado", "perturbaciones", 0, "direccion"), 1),
            (perturbada, ("radios_estabilidad", 0, "radio"), 5),
            (perturbada, ("radios_estabilidad", 0, "ruptura"), 7),
            (perturbada, ("radios_estabilidad", 0, "punto_estable"), [0, 1]),
        )
        for base, ruta, valor in mutaciones:
            self._mutar(base, ruta, valor)
        _sys.stderr.write(
            "MEDICION | P-151g | 9 mutaciones del anillo 15 | levantadas\n"
        )

    def test_p151h_el_verificador_autonomo_recomputa_el_anillo15(self) -> None:
        generador = self._cargar(
            _os.path.join(_RAIZ, "examples", "generar_dictamen_b2b.py"),
            "generador_anillo15",
        )
        ponderada = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
        )
        perturbada = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=(PerturbacionDeclarada("V", 1),),
        )
        with _tempfile.TemporaryDirectory() as temporal:
            for indice, (red, esperado) in enumerate(
                ((ponderada, 1), (perturbada, 0))
            ):
                destino = _os.path.join(temporal, "paquete-%d" % indice)
                generador.generar(a_dict_red(red), destino)
                resultado = _subprocess.run(
                    [
                        _sys.executable,
                        "-B",
                        _os.path.join(destino, "verificar_recibo.py"),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    resultado.returncode,
                    esperado,
                    resultado.stdout + resultado.stderr,
                )
            with _io.open(
                _os.path.join(temporal, "paquete-1", "verificar_recibo.py"),
                encoding="utf-8",
            ) as flujo:
                fuente = flujo.read()
            self.assertNotIn("import protocol", fuente)
            self.assertNotIn("from protocol", fuente)
            ruta = _os.path.join(temporal, "paquete-1", "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                texto = flujo.read()
            self.assertIn('"radios_estabilidad"', texto)
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(texto.replace('"radio": 4', '"radio": 5', 1))
            resultado = _subprocess.run(
                [
                    _sys.executable,
                    "-B",
                    _os.path.join(temporal, "paquete-1", "verificar_recibo.py"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                resultado.returncode, 2, resultado.stdout + resultado.stderr
            )
        _sys.stderr.write(
            "MEDICION | P-151h | verificador RC 1 y 0 | radio mutado RC 2\n"
        )

    def test_p151i_sin_anillo15_el_cuerpo_del_anillo14_no_cambia(self) -> None:
        red = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
        )
        datos = a_dict_red(red)
        self.assertNotIn("ponderaciones", datos["flujo_tipado"])
        self.assertNotIn("perturbaciones", datos["flujo_tipado"])
        self.assertNotIn("radios_estabilidad", datos)
        entrada = datos["reparaciones_enteras"][0]
        self.assertNotIn("ponderaciones", entrada)
        self.assertNotIn("certificado", entrada)
        self.assertEqual(entrada["distancia_l1_minima"], 2)
        _sys.stderr.write(
            "MEDICION | P-151i | anillo 14 intacto sin anillo 15 | conserva\n"
        )


class TestRedAnillo16(_unittest.TestCase):
    """Falsadores del anillo 16: dual entero, interferencia y Delta_3."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red_dos(
        self,
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
        ponderaciones=(),
        perturbaciones=(),
        dual_entero: bool = False,
        perturbaciones_acopladas=(),
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
                objetivo,
                tuple(ponderaciones),
                tuple(perturbaciones),
                dual_entero,
                tuple(perturbaciones_acopladas),
            ),
        )

    def _mutar(self, base, ruta, valor):
        alterado = _json.loads(_json.dumps(base))
        puntero = alterado
        for clave in ruta[:-1]:
            puntero = puntero[clave]
        puntero[ruta[-1]] = valor
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)

    def _cargar(self, ruta: str, nombre: str):
        especificacion = _importlib_util.spec_from_file_location(nombre, ruta)
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _brecha(
        self, nombre: str, racional, entero: int, sentido: str = "maximizar"
    ) -> BrechaIntegralidad:
        return BrechaIntegralidad(
            vertices=(nombre,),
            sku="SKU-1",
            unidad="pieza",
            bordes=(nombre + "->x",),
            sentido=sentido,
            optimo_racional=_Fraction(racional),
            optimo_entero=entero,
            brecha=_Fraction(racional) - entero,
            testigo_entero=(entero,),
        )

    def test_p161a_la_cota_dual_entera_es_multicelda(self) -> None:
        # M = [[2,0],[0,2]], b = (1,0), caja [0,1]^2: lambda=(-1,-1)
        # lleva b a -1 y el reticulado a los pares [-4,0]; la cota es 1.
        self.assertEqual(
            _cota_dual_entera(
                [[2, 0], [0, 2]], [1, 0], [0, 0], [1, 1], [1, 1]
            ),
            (1, (-1, -1), -4, 0, 2, 8),
        )
        # La misma cota con una fila de signo opuesto: M=[[1,1],[1,-1]].
        self.assertEqual(
            _cota_dual_entera(
                [[1, 1], [1, -1]], [1, 0], [0, 0], [1, 1], [1, 1]
            ),
            (1, (-1, -1), -2, 0, 2, 8),
        )
        self.assertEqual(_distancia_a_reticulo(5, -10, 10, 3), 1)
        self.assertEqual(_distancia_a_reticulo(5, 0, 0, 3), 5)
        self.assertIsNone(_distancia_a_reticulo(4, 1, 2, 3))
        _sys.stderr.write(
            "MEDICION | P-161a | cota dual 1 con lambda (-1,-1) | 8 duales\n"
        )

    def test_p161b_el_dual_certifica_y_cede_ante_el_barrido(self) -> None:
        certificado = _certificado_minimalidad(
            [[1, 1], [1, 2]],
            [0, 2],
            [0, 0],
            [2, 2],
            [3, 1],
            2,
            (0, 0),
            dual=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "dual_entero")
        self.assertEqual(certificado.multiplicadores, (-3, 1))
        self.assertEqual(certificado.cota_dual, 2)
        self.assertEqual(certificado.rango_dual, (-6, 0))
        self.assertEqual(certificado.puntos_explorados, 20)
        # Con un presupuesto de un solo dual no se alcanza la cota y el
        # certificado cae al barrido exacto del anillo 15.
        fallback = _certificado_minimalidad(
            [[1, 1], [1, 2]],
            [0, 2],
            [0, 0],
            [2, 2],
            [3, 1],
            2,
            (0, 0),
            dual=True,
            limite_duales=1,
        )
        self.assertIsNotNone(fallback)
        assert fallback is not None
        self.assertEqual(fallback.metodo, "barrido_lexicografico")
        self.assertEqual(fallback.puntos_explorados, 9)
        self.assertEqual(LIMITE_DUALES, 20000)
        _sys.stderr.write(
            "MEDICION | P-161b | dual 20 pasos y barrido 9 | cede\n"
        )

    def test_p161c_el_certificado_dual_viaja_con_sus_multiplicadores(self) -> None:
        certificado = CertificadoMinimalidad(
            metodo="dual_entero",
            filas=2,
            columnas=2,
            distancia=2,
            modulo=1,
            puntos_explorados=20,
            limite_puntos=LIMITE_DUALES,
            multiplicadores=(-3, 1),
            cota_dual=2,
            rango_dual=(-6, 0),
        )
        reparacion = ReparacionEntera(
            vertices=("V",),
            sku="SKU-1",
            unidad="pieza",
            bordes=("A->V", "U->V"),
            distancia_l1_minima=2,
            testigo_x=(0, 0),
            residuo_filas=(0, -2),
            ponderaciones=(("V", 3),),
            certificado=certificado,
        )
        cuerpo = _reparacion_entera_dict(reparacion)
        self.assertEqual(
            cuerpo["certificado"],
            {
                "metodo": "dual_entero",
                "filas": 2,
                "columnas": 2,
                "distancia": 2,
                "multiplicadores": [-3, 1],
                "cota_dual": 2,
                "rango_dual": [-6, 0],
                "limite_puntos": LIMITE_DUALES,
            },
        )
        # El interruptor del anillo 16a viaja y se recomputa: con el activo
        # pero sin cota suficiente, la reparacion conserva el barrido.
        red = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
            dual_entero=True,
        )
        datos = a_dict_red(red)
        self.assertIs(datos["flujo_tipado"]["dual_entero"], True)
        entrada = datos["reparaciones_enteras"][0]
        self.assertEqual(entrada["certificado"]["metodo"], "barrido_lexicografico")
        self.assertNotIn("multiplicadores", entrada["certificado"])
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-161c | dual con multiplicadores | viaja\n"
        )

    def test_p161d_la_interferencia_acoplada_lleva_signo(self) -> None:
        def acoplada(direccion_primera: int, direccion_segunda: int):
            primera = PerturbacionDeclarada("V", direccion_primera)
            segunda = PerturbacionDeclarada("V", direccion_segunda)
            return (
                (primera, segunda),
                (PerturbacionBidireccional(primera, segunda),),
            )

        perturbaciones, pares = acoplada(1, 2)
        positiva = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=perturbaciones,
            perturbaciones_acopladas=pares,
        )
        self.assertEqual(len(positiva.estabilidades_bidireccionales), 1)
        estabilidad = positiva.estabilidades_bidireccionales[0]
        self.assertEqual(
            (
                estabilidad.radio_primera,
                estabilidad.radio_segunda,
                estabilidad.radio_diagonal,
                estabilidad.interferencia,
            ),
            (4, 3, 2, 1),
        )
        self.assertEqual(estabilidad.punto_diagonal, (0, 0))
        self.assertEqual(estabilidad.ruptura_diagonal, 3)
        self.assertEqual(estabilidad.motivo, "")
        self.assertEqual(estabilidad.distancia_diagonal, 3)
        self.assertEqual(estabilidad.testigo_diagonal, (0, 0))
        self.assertEqual(estabilidad.residuo_diagonal, (-3,))
        datos = a_dict_red(positiva)
        entrada = datos["estabilidades_bidireccionales"][0]
        self.assertEqual(entrada["interferencia"], 1)
        self.assertEqual(entrada["radio_diagonal"], 2)
        self.assertEqual(desde_dict_red(datos).digest(), positiva.digest())

        perturbaciones, pares = acoplada(1, -1)
        negativa = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=perturbaciones,
            perturbaciones_acopladas=pares,
        )
        sinergia = negativa.estabilidades_bidireccionales[0]
        self.assertEqual(sinergia.interferencia, -12)
        self.assertEqual(sinergia.radio_diagonal, LIMITE_RADIO)
        self.assertEqual(sinergia.motivo, "limite_de_radio")
        self.assertLess(sinergia.interferencia, 0)
        _sys.stderr.write(
            "MEDICION | P-161d | interferencia +1 y -12 | firma\n"
        )

    def test_p161e_sin_plan_inicial_la_interferencia_es_cero(self) -> None:
        primera = PerturbacionDeclarada("V", 1)
        segunda = PerturbacionDeclarada("V", 2)
        red = self._red_dos(
            23,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=(primera, segunda),
            perturbaciones_acopladas=(PerturbacionBidireccional(primera, segunda),),
        )
        estabilidad = red.estabilidades_bidireccionales[0]
        self.assertEqual(
            (
                estabilidad.radio_primera,
                estabilidad.radio_segunda,
                estabilidad.radio_diagonal,
                estabilidad.interferencia,
                estabilidad.motivo,
            ),
            (0, 0, 0, 0, "sin_plan_entero_inicial"),
        )
        self.assertEqual(estabilidad.punto_diagonal, ())
        self.assertEqual(estabilidad.distancia_diagonal, 1)
        self.assertEqual(estabilidad.testigo_diagonal, (1, 1))
        self.assertEqual(estabilidad.residuo_diagonal, (1,))
        _sys.stderr.write(
            "MEDICION | P-161e | corte roto en t=0 | radios 0\n"
        )

    def test_p161f_el_limite_acoplado_es_declarado(self) -> None:
        # La diagonal que cancela el desplazamiento nunca rompe: radio 16 y
        # motivo del limite; un indice o una direccion invalidos no publican.
        self.assertEqual(
            _radio_bidireccional(
                [[1, 0], [0, 1]], [0, 0], [0, 0], [3, 3], (0, 1), (0, -1)
            ),
            (3, 0, 16, -16, (0, 0), 17, "limite_de_radio", None),
        )
        self.assertIsNone(
            _radio_bidireccional(
                [[1, 0], [0, 1]], [0, 0], [0, 0], [1, 1], (2, 1), (1, 1)
            )
        )
        self.assertIsNone(
            _radio_bidireccional(
                [[1, 0], [0, 1]], [0, 0], [0, 0], [1, 1], (0, 0), (1, 1)
            )
        )
        self.assertEqual(LIMITE_RADIO, 16)
        _sys.stderr.write(
            "MEDICION | P-161f | diagonal 16 y motivo | limite\n"
        )

    def test_p161g_el_defecto_ternario_distingue_sinergia_y_merma(self) -> None:
        simple_a = self._brecha("A", 3, 2)
        simple_b = self._brecha("B", 3, 2)
        simple_c = self._brecha("C", 3, 2)
        par_ab = self._brecha("AB", 3, 2)
        par_ac = self._brecha("AC", 3, 2)
        par_bc = self._brecha("BC", 3, 2)
        for triple, esperado in ((3, 1), (2, 0), (1, -1)):
            compuesta = self._brecha("ABC", triple, 2)
            delta_3, delta_ab, delta_ac, delta_bc = _defecto_ternario(
                simple_a,
                simple_b,
                simple_c,
                par_ab,
                par_ac,
                par_bc,
                compuesta,
            )
            self.assertEqual(
                (delta_ab, delta_ac, delta_bc),
                (_Fraction(-1), _Fraction(-1), _Fraction(-1)),
            )
            self.assertEqual(delta_3, _Fraction(esperado))
            # La identidad de Mobius cierra con el deficit de la compuesta.
            self.assertEqual(
                compuesta.optimo_racional - compuesta.optimo_entero,
                (
                    simple_a.optimo_racional
                    - simple_a.optimo_entero
                    + simple_b.optimo_racional
                    - simple_b.optimo_entero
                    + simple_c.optimo_racional
                    - simple_c.optimo_entero
                    + delta_ab
                    + delta_ac
                    + delta_bc
                    + delta_3
                ),
            )
        with self.assertRaises(ContratoViolado):
            _defecto_ternario(
                self._brecha("A", 3, 2, sentido="minimizar"),
                simple_b,
                simple_c,
                par_ab,
                par_ac,
                par_bc,
                self._brecha("ABC", 3, 2),
            )
        with self.assertRaises(ContratoViolado):
            _defecto_ternario(
                simple_a,
                simple_b,
                simple_c,
                par_ab,
                par_ac,
                par_bc,
                self._brecha("ABC", 3, 2),
                deficit_vacio=0.0,
            )
        _sys.stderr.write(
            "MEDICION | P-161g | Delta_3 +1, 0 y -1 | Mobius\n"
        )

    def test_p161h_las_mutaciones_del_anillo16_se_levantan(self) -> None:
        ponderada = a_dict_red(
            self._red_dos(
                24,
                (
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
                ),
                (
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                ponderaciones=(PonderacionDeVertice("V", 3),),
                dual_entero=True,
            )
        )
        primera = PerturbacionDeclarada("V", 1)
        segunda = PerturbacionDeclarada("V", 2)
        acoplada = a_dict_red(
            self._red_dos(
                6,
                (
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                (
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                perturbaciones=(primera, segunda),
                perturbaciones_acopladas=(PerturbacionBidireccional(primera, segunda),),
            )
        )
        mutaciones = (
            (ponderada, ("flujo_tipado", "dual_entero"), 1),
            (
                ponderada,
                ("reparaciones_enteras", 0, "certificado", "metodo"),
                "dual_entero",
            ),
            (
                acoplada,
                ("flujo_tipado", "perturbaciones_acopladas", 0, "segunda", "direccion"),
                3,
            ),
            (
                acoplada,
                ("estabilidades_bidireccionales", 0, "interferencia"),
                0,
            ),
            (
                acoplada,
                ("estabilidades_bidireccionales", 0, "radio_primera"),
                5,
            ),
            (
                acoplada,
                ("estabilidades_bidireccionales", 0, "punto_diagonal"),
                [1, 0],
            ),
        )
        for base, ruta, valor in mutaciones:
            self._mutar(base, ruta, valor)
        _sys.stderr.write(
            "MEDICION | P-161h | 6 mutaciones del anillo 16 | levantadas\n"
        )

    def test_p161i_el_verificador_autonomo_recomputa_el_anillo16(self) -> None:
        generador = self._cargar(
            _os.path.join(_RAIZ, "examples", "generar_dictamen_b2b.py"),
            "generador_anillo16",
        )
        dual = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
            dual_entero=True,
        )
        primera = PerturbacionDeclarada("V", 1)
        segunda = PerturbacionDeclarada("V", 2)
        acoplada = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=(primera, segunda),
            perturbaciones_acopladas=(PerturbacionBidireccional(primera, segunda),),
        )
        with _tempfile.TemporaryDirectory() as temporal:
            for indice, (red, esperado) in enumerate(((dual, 1), (acoplada, 0))):
                destino = _os.path.join(temporal, "paquete-%d" % indice)
                generador.generar(a_dict_red(red), destino)
                resultado = _subprocess.run(
                    [
                        _sys.executable,
                        "-B",
                        _os.path.join(destino, "verificar_recibo.py"),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    resultado.returncode,
                    esperado,
                    resultado.stdout + resultado.stderr,
                )
            with _io.open(
                _os.path.join(temporal, "paquete-0", "verificar_recibo.py"),
                encoding="utf-8",
            ) as flujo:
                fuente = flujo.read()
            self.assertNotIn("import protocol", fuente)
            self.assertNotIn("from protocol", fuente)
            with _io.open(
                _os.path.join(temporal, "paquete-0", "recibo.json"),
                encoding="utf-8",
            ) as flujo:
                texto_dual = flujo.read()
            self.assertIn('"dual_entero": true', texto_dual)
            ruta = _os.path.join(temporal, "paquete-1", "recibo.json")
            with _io.open(ruta, encoding="utf-8") as flujo:
                texto = flujo.read()
            self.assertIn('"estabilidades_bidireccionales"', texto)
            self.assertIn('"interferencia": 1', texto)
            with _io.open(ruta, "w", encoding="utf-8") as flujo:
                flujo.write(texto.replace('"interferencia": 1', '"interferencia": 2', 1))
            resultado = _subprocess.run(
                [
                    _sys.executable,
                    "-B",
                    _os.path.join(temporal, "paquete-1", "verificar_recibo.py"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                resultado.returncode, 2, resultado.stdout + resultado.stderr
            )
        _sys.stderr.write(
            "MEDICION | P-161i | verificador RC 1 y 0 | interferencia mutada RC 2\n"
        )

    def test_p161j_sin_anillo16_el_cuerpo_del_anillo15_no_cambia(self) -> None:
        red = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
        )
        datos = a_dict_red(red)
        self.assertNotIn("dual_entero", datos["flujo_tipado"])
        self.assertNotIn("perturbaciones_acopladas", datos["flujo_tipado"])
        self.assertNotIn("estabilidades_bidireccionales", datos)
        entrada = datos["reparaciones_enteras"][0]
        self.assertEqual(entrada["certificado"]["metodo"], "barrido_lexicografico")
        self.assertNotIn("multiplicadores", entrada["certificado"])
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-161j | anillo 15 intacto sin anillo 16 | conserva\n"
        )


class TestRedAnillo17(_unittest.TestCase):
    """Falsadores del anillo 17: CG acotado, malla conjunta y Mobius."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red_dos(
        self,
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
        ponderaciones=(),
        perturbaciones=(),
        dual_entero: bool = False,
        perturbaciones_acopladas=(),
        dual_cg: bool = False,
        capacidad_balance=(),
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
                objetivo,
                tuple(ponderaciones),
                tuple(perturbaciones),
                dual_entero,
                tuple(perturbaciones_acopladas),
                dual_cg,
                tuple(capacidad_balance),
            ),
        )

    def test_p171a_el_semigrupo_acotado_es_exacto(self) -> None:
        # La caja [0,3] x [0,2] con coeficientes (2,3) alcanza todo salvo el 1
        # y el 11: la congruencia del anillo 16 no ve ese hueco, el semigrupo si.
        self.assertEqual(
            _alcanzables_cg((2, 3), (0, 0), (3, 2)),
            (0, 12, (0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12)),
        )
        self.assertIsNone(_alcanzables_cg((2, 3), (0, 0), (3, 2), limite_cg=5))
        self.assertIsNone(_alcanzables_cg((1,), (2,), (1,)))
        coeficientes = (3, -2, 5)
        inferiores = (0, -1, 0)
        superiores = (2, 1, 2)
        bajo, alto, valores = _alcanzables_cg(
            coeficientes, inferiores, superiores
        )
        esperado = sorted(
            {
                sum(c * x for c, x in zip(coeficientes, punto))
                for punto in _itertools.product(
                    *(
                        range(low, high + 1)
                        for low, high in zip(inferiores, superiores)
                    )
                )
            }
        )
        self.assertEqual(valores, tuple(esperado))
        self.assertEqual((bajo, alto), (esperado[0], esperado[-1]))
        self.assertEqual(LIMITE_CG, 20000)
        _sys.stderr.write(
            "MEDICION | P-171a | semigrupo 2,3 y 3,-2,5 | exacto\n"
        )

    def test_p171b_la_cota_cg_ve_el_hueco_del_reticulado(self) -> None:
        # M = [[2,3]], b = 4, caja [0,1]^2: el reticulado [-5,0] con modulo 1
        # dice distancia 0 porque 4 esta en rango; el conjunto exacto omite el
        # 4 (-5,-3,-2,0) y la cota correcta es 1.
        self.assertEqual(
            _cota_dual_cg(
                [[2, 3]], [4], [0, 0], [1, 1], [1], 1
            ),
            (1, (-1,), -5, 0, 1, 1, -5, (-5, 0), (-5, -3, -2, 0)),
        )
        self.assertEqual(
            _cota_dual_entera([[2, 3]], [4], [0, 0], [1, 1], [1])[0],
            0,
        )
        self.assertIsNone(
            _cota_dual_cg(
                [[2, 3]], [4], [0, 0], [1, 1], [1], 1, limite_cg=1
            )
        )
        self.assertIsNone(
            _cota_dual_cg(
                [[2, 3]], [4], [0, 0], [1, None], [1], 1
            )
        )
        _sys.stderr.write(
            "MEDICION | P-171b | reticulado 0 y CG 1 | hueco\n"
        )

    def test_p171c_el_certificado_cg_viaja_con_base_y_rango(self) -> None:
        certificado = _certificado_minimalidad(
            [[1, 1], [1, 2]],
            [0, 2],
            [0, 0],
            [2, 2],
            [3, 1],
            2,
            (0, 0),
            dual_cg=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "dual_cg")
        self.assertEqual(
            (
                certificado.multiplicadores,
                certificado.cota_dual,
                certificado.rango_dual,
            ),
            ((-3, -1), 2, (-18, 0)),
        )
        self.assertEqual(
            (
                certificado.base_cg,
                certificado.rango_cg,
                certificado.alcanzables_cg,
            ),
            (-4, (-18, 0), (-18, -14, -13, -10, -9, -8, -5, -4, 0)),
        )
        ambos = _certificado_minimalidad(
            [[1, 1], [1, 2]],
            [0, 2],
            [0, 0],
            [2, 2],
            [3, 1],
            2,
            (0, 0),
            dual=True,
            dual_cg=True,
        )
        self.assertEqual(ambos.metodo, "dual_cg")
        reparacion = ReparacionEntera(
            vertices=("V",),
            sku="SKU-1",
            unidad="pieza",
            bordes=("A->V", "U->V"),
            distancia_l1_minima=2,
            testigo_x=(0, 0),
            residuo_filas=(0, -2),
            ponderaciones=(("V", 3),),
            certificado=certificado,
        )
        self.assertEqual(
            _reparacion_entera_dict(reparacion)["certificado"],
            {
                "metodo": "dual_cg",
                "filas": 2,
                "columnas": 2,
                "distancia": 2,
                "multiplicadores": [-3, -1],
                "cota_dual": 2,
                "rango_dual": [-18, 0],
                "base_cg": -4,
                "rango_cg": [-18, 0],
                "alcanzables_cg": [
                    -18,
                    -14,
                    -13,
                    -10,
                    -9,
                    -8,
                    -5,
                    -4,
                    0,
                ],
                "limite_puntos": LIMITE_DUALES,
            },
        )
        sin_lista = CertificadoMinimalidad(
            metodo="dual_cg",
            filas=1,
            columnas=2,
            distancia=3,
            multiplicadores=(1,),
            cota_dual=3,
            rango_dual=(0, 4),
            base_cg=1,
            rango_cg=(0, 4),
            alcanzables_cg=(),
        )
        cuerpo = _reparacion_entera_dict(
            ReparacionEntera(
                vertices=("V",),
                sku="SKU-1",
                unidad="pieza",
                bordes=("A->V", "U->V"),
                distancia_l1_minima=3,
                testigo_x=(0, 0),
                residuo_filas=(3,),
                ponderaciones=(("V", 1),),
                certificado=sin_lista,
            )
        )["certificado"]
        self.assertNotIn("alcanzables_cg", cuerpo)
        _sys.stderr.write(
            "MEDICION | P-171c | base -4 y rango -18..0 | viaja\n"
        )

    def test_p171d_la_factibilidad_racional_es_exacta(self) -> None:
        self.assertEqual(
            _resolver_exacto([[2, 0], [0, 3]], [4, 9]),
            (_Fraction(2), _Fraction(3)),
        )
        self.assertIsNone(_resolver_exacto([[1, 1], [1, 1]], [0, 1]))
        # 2x = 1 tiene solucion racional x = 1/2 en [0,2] pero ningun entero.
        self.assertTrue(_factible_racional([[2]], [1], [0], [2]))
        self.assertIsNone(_primer_punto_entero([[2]], [1], [0], [2]))
        self.assertEqual(_primer_punto_entero([[2]], [4], [0], [2]), (2,))
        self.assertFalse(_factible_racional([[2]], [5], [0], [2]))
        self.assertIsNone(
            _factible_racional([[1]], [0], [0], [1], limite_racional=0)
        )
        _sys.stderr.write(
            "MEDICION | P-171d | racional 1/2 sin entero | separa\n"
        )

    def test_p171e_la_malla_separa_racional_de_entero(self) -> None:
        malla = _radio_capacidad_balance(
            [[2, 3]], [5], [0, 0], [2, 2], 0, 1, 0, 1, 4, 4
        )
        self.assertEqual(
            malla,
            (3, 1, 1, 1, True, 11, 8, ((0, 4), (1, 2), (2, 0)), ""),
        )
        assert malla is not None
        for capacidad, balance in malla[7]:
            terminos = [5 + balance]
            superiores = [2 - capacidad, 2]
            self.assertTrue(
                _factible_racional([[2, 3]], terminos, [0, 0], superiores)
            )
            self.assertIsNone(
                _primer_punto_entero([[2, 3]], terminos, [0, 0], superiores)
            )
        _sys.stderr.write(
            "MEDICION | P-171e | 11 racionales y 8 enteros | malla\n"
        )

    def test_p171f_la_malla_declara_sus_limites(self) -> None:
        inicial = _radio_capacidad_balance(
            [[2]], [1], [0], [1], 0, 1, 0, 1, 3, 3
        )
        self.assertEqual(
            inicial,
            (0, 0, 0, 0, False, 2, 1, ((0, 0),), "sin_plan_entero_inicial"),
        )
        limite = _radio_capacidad_balance(
            [[1, 1]], [0], [0, 0], [3, 3], 0, 1, 0, 1, 2, 2
        )
        self.assertEqual(
            limite,
            (2, 2, 2, 2, True, 9, 9, (), "limite_de_malla"),
        )
        self.assertIsNone(
            _radio_capacidad_balance(
                [[1]], [0], [0], [1], 0, 1, 0, 0, 2, 2
            )
        )
        self.assertIsNone(
            _radio_capacidad_balance(
                [[1]], [0], [0], [1], 1, 1, 0, 1, 2, 2
            )
        )
        self.assertEqual((LIMITE_MALLA, LIMITE_RACIONAL), (8, 200000))
        _sys.stderr.write(
            "MEDICION | P-171f | malla rota y limite 2 | declara\n"
        )

    def test_p171g_la_transformada_de_mobius_es_inversible(self) -> None:
        def reconstruir(deltas, k):
            salida = {}
            for mascara in range(1, 1 << k):
                total = _Fraction(0)
                subconjunto = mascara
                while True:
                    # delta_vacio = 0: la inversa solo suma subconjuntos no
                    # vacios, y `_mobius_de_defectos` no publica la clave 0.
                    if subconjunto:
                        total += deltas[subconjunto]
                    if subconjunto == 0:
                        break
                    subconjunto = (subconjunto - 1) & mascara
                salida[mascara] = total
            return salida

        for k in (3, 4):
            crudo = {
                mascara: _Fraction(mascara * mascara + 1, mascara + 2)
                for mascara in range(1, 1 << k)
            }
            deltas = _mobius_de_defectos(crudo, k)
            self.assertEqual(reconstruir(deltas, k), crudo)
        self.assertEqual(
            _mobius_de_defectos(
                {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: _Fraction(3)}, 3
            )[7],
            _Fraction(3),
        )
        with self.assertRaises(ContratoViolado):
            _mobius_de_defectos({1: _Fraction(0)}, 2)
        with self.assertRaises(ContratoViolado):
            _mobius_de_defectos(
                {
                    1: 0.5,
                    2: 0,
                    3: 0,
                    4: 0,
                    5: 0,
                    6: 0,
                    7: 0,
                },
                3,
            )
        with self.assertRaises(ContratoViolado):
            _mobius_de_defectos(
                {mascara: 0 for mascara in range(1, 7)}, 3
            )
        with self.assertRaises(ContratoViolado):
            _mobius_de_defectos(
                {mascara: 0 for mascara in range(1, 9)}, 3
            )
        _sys.stderr.write(
            "MEDICION | P-171g | ida y vuelta k 3 y 4 | inversa\n"
        )

    def test_p171h_el_acoplamiento_predice_el_soporte(self) -> None:
        arbol = ((0, 1), (1, 2))
        clase, soporte, _ = _criterio_de_acoplamiento(arbol, 3)
        self.assertEqual((clase, soporte), ("arbol", (1, 2, 3, 4, 6)))
        self.assertNotIn(7, soporte)
        self.assertEqual(
            _mobius_de_defectos(
                {1: 0, 2: 0, 3: 2, 4: 0, 5: 0, 6: 5, 7: 7}, 3
            )[7],
            0,
        )
        triangulo = ((0, 1), (1, 2), (0, 2))
        self.assertEqual(
            _criterio_de_acoplamiento(triangulo, 3),
            ("un_ciclo", (1, 2, 3, 4, 5, 6, 7), ()),
        )
        # Un triangulo si es un clique: admite una interaccion triple que el
        # arbol no puede generar. Con mu7 = 13 y pares 2+3+5, el triple mide 3.
        self.assertEqual(
            _mobius_de_defectos(
                {1: 0, 2: 0, 3: 2, 4: 0, 5: 3, 6: 5, 7: 13}, 3
            )[7],
            3,
        )
        arbol4 = ((0, 1), (1, 2), (2, 3))
        _, soporte4, _ = _criterio_de_acoplamiento(arbol4, 4)
        self.assertTrue(all(bin(m).count("1") < 3 for m in soporte4))
        ciclo4 = ((0, 1), (1, 2), (2, 3), (0, 3))
        clase4, soporte4c, _ = _criterio_de_acoplamiento(ciclo4, 4)
        self.assertEqual(clase4, "un_ciclo")
        self.assertNotIn(15, soporte4c)
        parcial = ((0, 1), (1, 2), (0, 2), (2, 3))
        clasep, soportep, _ = _criterio_de_acoplamiento(parcial, 4)
        self.assertEqual(clasep, "ciclo_parcial")
        self.assertIn(7, soportep)
        self.assertNotIn(15, soportep)
        self.assertEqual(
            _cliques_de_acoplamiento(arbol, 3), ((0, 1), (1, 2))
        )
        self.assertEqual(
            _soporte_de_mobius(triangulo, 3), (1, 2, 3, 4, 5, 6, 7)
        )
        _sys.stderr.write(
            "MEDICION | P-171h | arbol sin triples y ciclo 3 con 7 | soporte\n"
        )

    def test_p171i_la_red_publica_cg_y_malla(self) -> None:
        con_cg = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
            dual_cg=True,
        )
        certificado = con_cg.reparaciones_enteras[0].certificado
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "dual_cg")
        self.assertEqual(certificado.distancia, 6)
        datos = a_dict_red(con_cg)
        self.assertIs(datos["flujo_tipado"]["dual_cg"], True)
        self.assertEqual(
            datos["reparaciones_enteras"][0]["certificado"]["metodo"],
            "dual_cg",
        )
        self.assertEqual(
            desde_dict_red(datos).digest(), con_cg.digest()
        )

        conjunta = PerturbacionCapacidadBalance("V", "A->V", 1, 1, 4, 4)
        con_malla = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            capacidad_balance=(conjunta,),
        )
        malla = con_malla.estabilidades_capacidad_balance[0]
        self.assertEqual(
            (
                malla.radio_balance,
                malla.radio_capacidad,
                malla.radio_balance_seguro,
                malla.radio_capacidad_seguro,
                malla.seguro,
                malla.celdas_racionales,
                malla.celdas_enteras,
                malla.interferencias_reticulares,
                malla.motivo,
            ),
            (4, 3, 4, 1, True, 20, 16, ((2, 2), (3, 1), (3, 2), (3, 4)), ""),
        )
        datos_malla = a_dict_red(con_malla)
        self.assertEqual(
            datos_malla["flujo_tipado"]["perturbaciones_capacidad_balance"],
            [
                {
                    "vertice": "V",
                    "borde": "A->V",
                    "delta_balance": 1,
                    "delta_capacidad": 1,
                    "limite_balance": 4,
                    "limite_capacidad": 4,
                }
            ],
        )
        entrada = datos_malla["estabilidades_capacidad_balance"][0]
        self.assertEqual(entrada["interferencias_reticulares"], [[2, 2], [3, 1], [3, 2], [3, 4]])
        self.assertEqual(entrada["radio_capacidad_seguro"], 1)
        self.assertEqual(
            desde_dict_red(datos_malla).digest(), con_malla.digest()
        )
        _sys.stderr.write(
            "MEDICION | P-171i | CG 6 y malla 20/16 | publica\n"
        )

    def test_p171j_sin_anillo17_el_cuerpo_del_anillo16_no_cambia(self) -> None:
        red = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
        )
        datos = a_dict_red(red)
        self.assertNotIn("dual_cg", datos["flujo_tipado"])
        self.assertNotIn(
            "perturbaciones_capacidad_balance", datos["flujo_tipado"]
        )
        self.assertNotIn("estabilidades_capacidad_balance", datos)
        entrada = datos["reparaciones_enteras"][0]
        self.assertEqual(entrada["certificado"]["metodo"], "barrido_lexicografico")
        self.assertNotIn("base_cg", entrada["certificado"])
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())

        conjunta = PerturbacionCapacidadBalance("V", "A->V", 1, 1, 4, 4)
        con_malla = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            capacidad_balance=(conjunta,),
        )
        alterado = _json.loads(_json.dumps(a_dict_red(con_malla)))
        alterado["estabilidades_capacidad_balance"][0]["radio_capacidad"] += 1
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        alterado = _json.loads(_json.dumps(a_dict_red(red)))
        alterado["flujo_tipado"]["dual_cg"] = "si"
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)

        for invalida in (
            lambda: PerturbacionCapacidadBalance("V", "A->V", 0, 1, 2, 2),
            lambda: PerturbacionCapacidadBalance("V", "A->V", 1, 0, 2, 2),
            lambda: PerturbacionCapacidadBalance(" V", "A->V", 1, 1, 2, 2),
            lambda: PerturbacionCapacidadBalance("V", "A->V", 1, 1, -1, 2),
        ):
            with self.assertRaises(ContratoViolado):
                invalida()
        _sys.stderr.write(
            "MEDICION | P-171j | anillo 16 intacto sin anillo 17 | conserva\n"
        )


class TestRedAnillo18(_unittest.TestCase):
    """Falsadores del anillo 18: pareja fuerte, costo por celda y Mobius."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red_dos(
        self,
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
        ponderaciones=(),
        perturbaciones=(),
        dual_entero: bool = False,
        perturbaciones_acopladas=(),
        dual_cg: bool = False,
        capacidad_balance=(),
        dualidad_fuerte: bool = False,
        descomposicion_mobius: bool = False,
        dualidad_fuerte_rango2: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
                objetivo,
                tuple(ponderaciones),
                tuple(perturbaciones),
                dual_entero,
                tuple(perturbaciones_acopladas),
                dual_cg,
                tuple(capacidad_balance),
                dualidad_fuerte,
                descomposicion_mobius,
                dualidad_fuerte_rango2,
            ),
        )

    def test_p181a_la_pareja_fuerte_domina_a_toda_cota_escalar(self) -> None:
        # M = [[-4,-4],[-4,-4]], b = [-1,1], caja [0,1]^2, w = [2,1]. La
        # distancia ponderada es 3 en (0,0); la mejor cota escalar solo ve 2.
        matriz = [[-4, -4], [-4, -4]]
        terminos = [-1, 1]
        lows = [0, 0]
        highs = [1, 1]
        pesos = [2, 1]
        self.assertEqual(
            _cota_fuerte_cg(
                matriz, terminos, lows, highs, pesos, 3, (0, 0)
            ),
            (3, (2, -1), 4, (0, 1), 1),
        )
        self.assertEqual(
            _reparacion_entera(
                matriz, terminos, lows, highs, pesos=pesos
            )[0],
            3,
        )
        self.assertEqual(
            _cota_dual_entera(matriz, terminos, lows, highs, pesos)[0], 2
        )
        self.assertIsNone(
            _cota_dual_cg(matriz, terminos, lows, highs, pesos, 3)
        )
        certificado = _certificado_minimalidad(
            matriz,
            terminos,
            lows,
            highs,
            pesos,
            3,
            (0, 0),
            dualidad_fuerte=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "dualidad_fuerte_cg")
        self.assertTrue(certificado.igualdad_fuerte)
        self.assertEqual(
            (
                certificado.multiplicadores_filas,
                certificado.divisor_cg,
                certificado.cota_fuerte_cg,
                certificado.pareja_fuerte,
            ),
            ((2, -1), 4, 3, (0, 1)),
        )
        self.assertEqual(LIMITE_FUERTE, 20000)
        _sys.stderr.write(
            "MEDICION | P-181a | pareja 3 y escalar 2 | domina\n"
        )

    def test_p181b_sin_pareja_que_cierre_el_certificado_cede(self) -> None:
        # Cuatro filas [1] con b = 0..3: la distancia es 4 y ninguna pareja
        # supera 3, asi que el 18a no publica una cota floja: cede al barrido.
        matriz = [[1], [1], [1], [1]]
        terminos = [0, 1, 2, 3]
        lows = [0]
        highs = [3]
        pesos = [1, 1, 1, 1]
        self.assertEqual(
            _reparacion_entera(
                matriz, terminos, lows, highs, pesos=pesos
            )[0],
            4,
        )
        self.assertIsNone(
            _cota_fuerte_cg(matriz, terminos, lows, highs, pesos, 4, (1,))
        )
        certificado = _certificado_minimalidad(
            matriz,
            terminos,
            lows,
            highs,
            pesos,
            4,
            (1,),
            dualidad_fuerte=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "barrido_lexicografico")
        self.assertFalse(certificado.igualdad_fuerte)
        self.assertEqual(certificado.multiplicadores_filas, ())
        self.assertEqual(certificado.pareja_fuerte, ())
        reparacion = ReparacionEntera(
            vertices=("V",),
            sku="SKU-1",
            unidad="pieza",
            bordes=("A->V",),
            distancia_l1_minima=4,
            testigo_x=(1,),
            residuo_filas=(1, 0, -1, -2),
            ponderaciones=(("V", 1),),
            certificado=certificado,
        )
        cuerpo = _reparacion_entera_dict(reparacion)["certificado"]
        self.assertEqual(cuerpo["metodo"], "barrido_lexicografico")
        for clave in (
            "multiplicadores_filas",
            "divisor_cg",
            "cota_fuerte_cg",
            "pareja_fuerte",
            "igualdad_fuerte",
        ):
            self.assertNotIn(clave, cuerpo)
        _sys.stderr.write(
            "MEDICION | P-181b | pareja maxima 3 y distancia 4 | cede\n"
        )

    def test_p181c_la_dualidad_fuerte_viaja_y_se_recomputa(self) -> None:
        certificado = CertificadoMinimalidad(
            metodo="dualidad_fuerte_cg",
            filas=2,
            columnas=2,
            distancia=3,
            modulo=4,
            puntos_explorados=1,
            limite_puntos=LIMITE_FUERTE,
            multiplicadores=(2, -1),
            cota_dual=3,
            igualdad_fuerte=True,
            multiplicadores_filas=(2, -1),
            divisor_cg=4,
            cota_fuerte_cg=3,
            pareja_fuerte=(0, 1),
        )
        reparacion = ReparacionEntera(
            vertices=("V",),
            sku="SKU-1",
            unidad="pieza",
            bordes=("A->V", "U->V"),
            distancia_l1_minima=3,
            testigo_x=(0, 0),
            residuo_filas=(1, -1),
            ponderaciones=(("V", 2), ("V", 1)),
            certificado=certificado,
        )
        self.assertEqual(
            _reparacion_entera_dict(reparacion)["certificado"],
            {
                "metodo": "dualidad_fuerte_cg",
                "filas": 2,
                "columnas": 2,
                "distancia": 3,
                "limite_puntos": LIMITE_FUERTE,
                "multiplicadores_filas": [2, -1],
                "divisor_cg": 4,
                "cota_fuerte_cg": 3,
                "pareja_fuerte": [0, 1],
                "igualdad_fuerte": True,
            },
        )
        red = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
            dualidad_fuerte=True,
        )
        datos = a_dict_red(red)
        self.assertIs(datos["flujo_tipado"]["dualidad_fuerte"], True)
        certificado_red = datos["reparaciones_enteras"][0]["certificado"]
        self.assertIn(
            certificado_red["metodo"],
            ("dualidad_fuerte_cg", "barrido_lexicografico", "dual_entero"),
        )
        if certificado_red["metodo"] != "dualidad_fuerte_cg":
            self.assertNotIn("pareja_fuerte", certificado_red)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["flujo_tipado"]["dualidad_fuerte"] = 1
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-181c | dualidad fuerte viaja y recomputa | fiel\n"
        )

    def test_p181d_la_malla_publica_costo_exacto_por_celda(self) -> None:
        malla = _radio_capacidad_balance(
            [[2, 3]],
            [5],
            [0, 0],
            [2, 2],
            0,
            1,
            0,
            1,
            4,
            4,
            detalle_celdas=True,
        )
        self.assertIsNotNone(malla)
        assert malla is not None
        self.assertEqual(
            malla[:9],
            (3, 1, 1, 1, True, 11, 8, ((0, 4), (1, 2), (2, 0)), ""),
        )
        self.assertEqual(len(malla), 10)
        celdas = {(celda.capacidad, celda.balance): celda for celda in malla[9]}
        self.assertEqual(len(celdas), 25)
        self.assertEqual(
            (
                celdas[(0, 0)].estado,
                celdas[(0, 0)].costo_racional,
                celdas[(0, 0)].costo_entero,
                celdas[(0, 0)].brecha_celda,
            ),
            ("entera", 0, 0, 0),
        )
        self.assertEqual(
            (
                celdas[(2, 0)].estado,
                celdas[(2, 0)].costo_racional,
                celdas[(2, 0)].costo_entero,
                celdas[(2, 0)].brecha_celda,
                celdas[(2, 0)].obstruccion_local,
            ),
            ("racional", 0, 1, 1, (0,)),
        )
        self.assertEqual(
            (
                celdas[(2, 2)].estado,
                celdas[(2, 2)].costo_racional,
                celdas[(2, 2)].costo_entero,
                celdas[(2, 2)].brecha_celda,
            ),
            ("vacia", 1, 1, 0),
        )
        self.assertEqual(
            (
                celdas[(0, 4)].estado,
                celdas[(0, 4)].costo_racional,
                celdas[(0, 4)].costo_entero,
                celdas[(0, 4)].brecha_celda,
            ),
            ("racional", 0, 1, 1),
        )
        self.assertEqual(
            (
                celdas[(4, 0)].estado,
                celdas[(4, 0)].costo_racional,
                celdas[(4, 0)].costo_entero,
                celdas[(4, 0)].brecha_celda,
            ),
            ("vacia", None, None, None),
        )
        self.assertIsInstance(malla[9][0], DetalleCelda)
        _sys.stderr.write(
            "MEDICION | P-181d | 25 celdas con costo y brecha | exacto\n"
        )

    def test_p181e_sin_detalle_la_malla_conserva_el_cuerpo_17(self) -> None:
        base = _radio_capacidad_balance(
            [[2, 3]], [5], [0, 0], [2, 2], 0, 1, 0, 1, 4, 4
        )
        explicito = _radio_capacidad_balance(
            [[2, 3]],
            [5],
            [0, 0],
            [2, 2],
            0,
            1,
            0,
            1,
            4,
            4,
            detalle_celdas=False,
        )
        self.assertEqual(base, explicito)
        self.assertEqual(len(base), 9)
        self.assertIsNone(
            _radio_capacidad_balance(
                [[2, 3]], [5], [0, 0], [2, None], 0, 1, 0, 1, 4, 4
            )
        )
        conjunta = PerturbacionCapacidadBalance("V", "A->V", 1, 1, 4, 4)
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            capacidad_balance=(conjunta,),
        )
        self.assertEqual(red.estabilidades_capacidad_balance[0].detalle_celdas, ())
        datos = a_dict_red(red)
        self.assertNotIn(
            "detalle_celdas",
            datos["flujo_tipado"]["perturbaciones_capacidad_balance"][0],
        )
        self.assertNotIn(
            "detalle_celdas", datos["estabilidades_capacidad_balance"][0]
        )
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-181e | sin detalle la malla mide 9 | conserva\n"
        )

    def test_p181f_los_costos_son_monotonos_y_la_brecha_no_es_negativa(self) -> None:
        malla = _radio_capacidad_balance(
            [[2, 3]],
            [5],
            [0, 0],
            [2, 2],
            0,
            1,
            0,
            1,
            4,
            4,
            detalle_celdas=True,
        )
        self.assertIsNotNone(malla)
        assert malla is not None
        celdas = {(celda.capacidad, celda.balance): celda for celda in malla[9]}

        def no_decreciente(valores) -> bool:
            previo = None
            for valor in valores:
                if valor is None:
                    previo = None
                    continue
                if previo is not None:
                    if valor < previo:
                        return False
                previo = valor
            return True

        for balance in range(5):
            enteros = [
                celdas[(capacidad, balance)].costo_entero
                for capacidad in range(5)
            ]
            racionales = [
                celdas[(capacidad, balance)].costo_racional
                for capacidad in range(5)
            ]
            self.assertTrue(no_decreciente(enteros), (balance, enteros))
            self.assertTrue(no_decreciente(racionales), (balance, racionales))
        for celda in celdas.values():
            if celda.costo_entero is None:
                self.assertIsNone(celda.costo_racional)
                continue
            assert celda.costo_racional is not None
            assert celda.brecha_celda is not None
            self.assertLessEqual(celda.costo_racional, celda.costo_entero)
            self.assertEqual(
                celda.brecha_celda,
                _Fraction(celda.costo_entero) - celda.costo_racional,
            )
            self.assertGreaterEqual(celda.brecha_celda, 0)
        _sys.stderr.write(
            "MEDICION | P-181f | costos monotonos y brecha >= 0 | orden\n"
        )

    def test_p181g_el_detalle_viaja_y_el_testigo_no_se_inventa(self) -> None:
        conjunta = PerturbacionCapacidadBalance(
            "V", "A->V", 1, 1, 4, 4, detalle_celdas=True
        )
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            capacidad_balance=(conjunta,),
        )
        estabilidad = red.estabilidades_capacidad_balance[0]
        self.assertEqual(len(estabilidad.detalle_celdas), 25)
        datos = a_dict_red(red)
        self.assertIs(
            datos["flujo_tipado"]["perturbaciones_capacidad_balance"][0][
                "detalle_celdas"
            ],
            True,
        )
        celdas = datos["estabilidades_capacidad_balance"][0]["detalle_celdas"]
        self.assertEqual(len(celdas), 25)
        self.assertEqual(
            set(celdas[0]),
            {
                "capacidad",
                "balance",
                "estado",
                "costo_racional",
                "costo_entero",
                "brecha_celda",
                "testigo_x",
                "residuo",
                "obstruccion_local",
            },
        )
        self.assertEqual(celdas[0]["estado"], "entera")
        self.assertEqual(celdas[0]["brecha_celda"], [0, 1])
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["estabilidades_capacidad_balance"][0]["detalle_celdas"][0][
            "costo_entero"
        ] = 7
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-181g | detalle viaja y su costo se recomputa | fiel\n"
        )

    def test_p181h_la_clave_de_unicidad_ignora_el_detalle(self) -> None:
        pagina = _pagina("a.tsv", "b.tsv")
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6)
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                (partida,),
                (),
                (),
                (),
                (),
                None,
                (),
                (),
                False,
                (),
                False,
                (
                    PerturbacionCapacidadBalance("V", "A->V", 1, 1, 4, 4),
                    PerturbacionCapacidadBalance(
                        "V", "A->V", 1, 1, 4, 4, detalle_celdas=True
                    ),
                ),
            )
        with self.assertRaises(ContratoViolado):
            PerturbacionCapacidadBalance(
                "V", "A->V", 1, 1, 4, 4, detalle_celdas=1  # type: ignore[arg-type]
            )
        self.assertEqual(pagina.filas, _pagina("a.tsv", "b.tsv").filas)
        _sys.stderr.write(
            "MEDICION | P-181h | misma malla y detalle distinto | rechaza\n"
        )

    def test_p181i_mobius_descompone_el_defecto_del_corte(self) -> None:
        p1 = PerturbacionDeclarada("V", 1)
        p2 = PerturbacionDeclarada("V", 2)
        p3 = PerturbacionDeclarada("V", 3)
        acopladas = (
            PerturbacionBidireccional(p1, p2),
            PerturbacionBidireccional(p2, p3),
        )
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=(p1, p2, p3),
            perturbaciones_acopladas=acopladas,
            descomposicion_mobius=True,
        )
        self.assertEqual(len(red.descomposiciones_mobius), 1)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsInstance(descomposicion, DescomposicionMobius)
        self.assertEqual(
            descomposicion.modulos, (("V", 1), ("V", 2), ("V", 3))
        )
        defectos = dict(descomposicion.defectos_subconjuntos)
        dividendos = dict(descomposicion.dividendos_mobius)
        self.assertEqual(
            defectos, {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 1, 7: 0}
        )
        self.assertEqual(
            dividendos, {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 1, 7: -1}
        )
        for mascara in range(1, 8):
            reconstruido = sum(
                valor
                for subconjunto, valor in dividendos.items()
                if subconjunto & mascara == subconjunto
            )
            self.assertEqual(reconstruido, defectos[mascara], mascara)
        self.assertEqual(descomposicion.clase_topologica, "arbol")
        self.assertEqual(
            descomposicion.soporte_en_cliques, (1, 2, 3, 4, 6)
        )
        datos = a_dict_red(red)
        self.assertIs(datos["flujo_tipado"]["descomposicion_mobius"], True)
        publicada = datos["descomposiciones_mobius"][0]
        self.assertEqual(
            publicada["modulos"],
            [
                {"vertice": "V", "direccion": 1},
                {"vertice": "V", "direccion": 2},
                {"vertice": "V", "direccion": 3},
            ],
        )
        self.assertEqual(publicada["clase_topologica"], "arbol")
        self.assertEqual(publicada["soporte_en_cliques"], [1, 2, 3, 4, 6])
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-181i | Mobius 3 modulos e inversa | exacto\n"
        )

    def test_p181j_sin_bandera_no_hay_mobius_y_el_tamano_se_rechaza(self) -> None:
        p1 = PerturbacionDeclarada("V", 1)
        p2 = PerturbacionDeclarada("V", 2)
        p3 = PerturbacionDeclarada("V", 3)
        argumentos = dict(
            cantidad=6,
            empaques=(
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            capacidades=(
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=(p1, p2, p3),
            perturbaciones_acopladas=(
                PerturbacionBidireccional(p1, p2),
                PerturbacionBidireccional(p2, p3),
            ),
        )
        sin = self._red_dos(**argumentos)
        self.assertEqual(sin.descomposiciones_mobius, ())
        datos = a_dict_red(sin)
        self.assertNotIn("descomposicion_mobius", datos["flujo_tipado"])
        self.assertNotIn("descomposiciones_mobius", datos)
        assert _descomposicion_mobius_de_corte(
            [[1, 0], [0, 1]],
            [0, 0],
            [0, 0],
            [1, 1],
            ("V",),
            "SKU-1",
            "pieza",
            ("a", "b"),
            (("V", 1), ("V", 2)),
            (),
        ) is None
        con = self._red_dos(**argumentos, descomposicion_mobius=True)
        datos_con = a_dict_red(con)
        alterado = _json.loads(_json.dumps(datos_con))
        alterado["descomposiciones_mobius"][0]["dividendos_mobius"][0][
            "valor"
        ] = [1, 1]
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        alterado = _json.loads(_json.dumps(datos_con))
        alterado["flujo_tipado"]["descomposicion_mobius"] = "si"
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-181j | sin bandera calla y el tamano se rechaza | guarda\n"
        )


class TestRedAnillo19(_unittest.TestCase):
    """Falsadores del anillo 19: CG de rango 2, curvatura de malla y nervio."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red_dos(
        self,
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
        ponderaciones=(),
        perturbaciones=(),
        dual_entero: bool = False,
        perturbaciones_acopladas=(),
        dual_cg: bool = False,
        capacidad_balance=(),
        dualidad_fuerte: bool = False,
        descomposicion_mobius: bool = False,
        dualidad_fuerte_rango2: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
                objetivo,
                tuple(ponderaciones),
                tuple(perturbaciones),
                dual_entero,
                tuple(perturbaciones_acopladas),
                dual_cg,
                tuple(capacidad_balance),
                dualidad_fuerte,
                descomposicion_mobius,
                dualidad_fuerte_rango2,
            ),
        )

    def test_p191a_el_rango_2_gana_al_rango_1_sobre_tres_filas(self) -> None:
        # Tres filas iguales: la mejor pareja del 18a solo cierra 2 de 3. Al
        # repartir las filas en dos grupos (una contra dos), el minimo L1
        # agregado sube a 3 y certifica el optimo sin barrer.
        matriz = [[-3], [-3], [-3]]
        terminos = [-2, -2, -2]
        lows = [0]
        highs = [2]
        pesos = [1, 1, 1]
        self.assertEqual(
            _reparacion_entera(
                matriz, terminos, lows, highs, pesos=pesos
            )[0],
            3,
        )
        self.assertIsNone(
            _cota_fuerte_cg(matriz, terminos, lows, highs, pesos, 3, (1,))
        )
        self.assertEqual(
            _cota_fuerte_rango2(
                matriz, terminos, lows, highs, pesos, 3, (1,)
            ),
            (3, (-1, -1, -1), 3, ((0,), (1, 2)), 1),
        )
        certificado = _certificado_minimalidad(
            matriz,
            terminos,
            lows,
            highs,
            pesos,
            3,
            (1,),
            dualidad_fuerte=True,
            dualidad_fuerte_rango2=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "dualidad_fuerte_rango2")
        self.assertEqual(certificado.pasos_cg, 2)
        self.assertEqual(certificado.cota_cg_rango2, 3)
        self.assertEqual(certificado.grupos_rango2, ((0,), (1, 2)))
        self.assertTrue(certificado.igualdad_rango2)
        self.assertEqual(certificado.divisor_cg, 3)
        self.assertEqual(LIMITE_RANGO2, 20000)
        _sys.stderr.write(
            "MEDICION | P-191a | rango 2 cierra 3 y el 18a solo 2 | gana\n"
        )

    def test_p191b_sin_tres_filas_activas_el_rango_2_cede(self) -> None:
        # Dos filas: la particion de rango 2 no existe y el 18a conserva el
        # certificado. Con tres filas pero una sin residuo tampoco hay dos
        # grupos no vacios con peso: el 19a cede igual.
        matriz = [[-4, -4], [-4, -4]]
        terminos = [-1, 1]
        lows = [0, 0]
        highs = [1, 1]
        pesos = [2, 1]
        self.assertIsNone(
            _cota_fuerte_rango2(matriz, terminos, lows, highs, pesos, 3, (0, 0))
        )
        certificado = _certificado_minimalidad(
            matriz,
            terminos,
            lows,
            highs,
            pesos,
            3,
            (0, 0),
            dualidad_fuerte=True,
            dualidad_fuerte_rango2=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "dualidad_fuerte_cg")
        con_cero = [[-4, -4], [-4, -4], [0, 0]]
        self.assertIsNone(
            _cota_fuerte_rango2(
                con_cero, [-1, 1, 0], lows, highs, [2, 1, 1], 3, (0, 0)
            )
        )
        _sys.stderr.write(
            "MEDICION | P-191b | sin tres residuos el rango 2 cede al 18a | cede\n"
        )

    def test_p191c_la_bandera_rango_2_viaja_y_se_rechaza_mal_tipada(self) -> None:
        red = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
            dualidad_fuerte=True,
            dualidad_fuerte_rango2=True,
        )
        datos = a_dict_red(red)
        self.assertIs(datos["flujo_tipado"]["dualidad_fuerte_rango2"], True)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["flujo_tipado"]["dualidad_fuerte_rango2"] = 1
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-191c | bandera rango 2 fiel y mal tipada rechazada | guarda\n"
        )

    def test_p191d_la_malla_publica_su_geometria_y_su_frontera(self) -> None:
        malla = _radio_capacidad_balance(
            [[2, 3]],
            [5],
            [0, 0],
            [2, 2],
            0,
            1,
            0,
            1,
            4,
            4,
            detalle_celdas=True,
            geometria_malla=True,
        )
        self.assertIsNotNone(malla)
        assert malla is not None
        self.assertEqual(len(malla), 11)
        self.assertEqual(
            malla[:9],
            (3, 1, 1, 1, True, 11, 8, ((0, 4), (1, 2), (2, 0)), ""),
        )
        self.assertIsInstance(malla[9], tuple)
        self.assertIsInstance(malla[10], GeometriaMalla)
        self.assertEqual(malla[10], _geometria_de_malla(malla[9], 4, 4))
        self.assertEqual(
            malla[10],
            GeometriaMalla(
                monotonia_capacidad="no_decreciente",
                monotonia_balance="no_monotona",
                choques_superaditivos=((0, 1, 1), (1, 2, 2)),
                frontera_pareto_entera=((0, _Fraction(0, 1)),),
            ),
        )
        _sys.stderr.write(
            "MEDICION | P-191d | malla con geometria exacta y Pareto | exacto\n"
        )

    def test_p191e_sin_geometria_la_malla_conserva_su_cuerpo(self) -> None:
        base = _radio_capacidad_balance(
            [[2, 3]], [5], [0, 0], [2, 2], 0, 1, 0, 1, 4, 4
        )
        explicito = _radio_capacidad_balance(
            [[2, 3]],
            [5],
            [0, 0],
            [2, 2],
            0,
            1,
            0,
            1,
            4,
            4,
            detalle_celdas=False,
            geometria_malla=False,
        )
        self.assertEqual(base, explicito)
        self.assertEqual(len(base), 9)
        interior = _radio_capacidad_balance(
            [[2, 3]],
            [5],
            [0, 0],
            [2, 2],
            0,
            1,
            0,
            1,
            4,
            4,
            geometria_malla=True,
        )
        self.assertEqual(len(interior), 11)
        self.assertEqual(interior[9], ())
        self.assertIsInstance(interior[10], GeometriaMalla)
        with self.assertRaises(ContratoViolado):
            PerturbacionCapacidadBalance(
                "V", "A->V", 1, 1, 4, 4, geometria_malla=True
            )
        _sys.stderr.write(
            "MEDICION | P-191e | sin geometria mide 9 y el detalle es obligatorio | conserva\n"
        )

    def test_p191f_los_choques_son_curvatura_positiva_y_la_frontera_no_se_domina(
        self,
    ) -> None:
        malla = _radio_capacidad_balance(
            [[2, 3]],
            [5],
            [0, 0],
            [2, 2],
            0,
            1,
            0,
            1,
            4,
            4,
            detalle_celdas=True,
            geometria_malla=True,
        )
        assert malla is not None
        celdas = {
            (celda.capacidad, celda.balance): celda for celda in malla[9]
        }
        choques = []
        for capacidad in range(4):
            for balance in range(4):
                arriba = celdas[(capacidad, balance)].costo_entero
                derecha = celdas[(capacidad + 1, balance)].costo_entero
                abajo = celdas[(capacidad, balance + 1)].costo_entero
                diagonal = celdas[(capacidad + 1, balance + 1)].costo_entero
                if None in (arriba, derecha, abajo, diagonal):
                    continue
                curvatura = arriba + diagonal - derecha - abajo
                if curvatura > 0:
                    choques.append((capacidad, balance, curvatura))
        geometria = malla[10]
        self.assertEqual(geometria.choques_superaditivos, tuple(sorted(choques)))
        pares = {
            (celda.costo_entero, celda.costo_racional)
            for celda in malla[9]
            if celda.costo_entero is not None
            and celda.costo_racional is not None
        }

        def domina(primero, segundo) -> bool:
            return (
                primero[0] <= segundo[0]
                and primero[1] <= segundo[1]
                and (primero[0] < segundo[0] or primero[1] < segundo[1])
            )

        esperada = tuple(
            sorted(
                par
                for par in pares
                if not any(domina(otro, par) for otro in pares if otro != par)
            )
        )
        self.assertEqual(geometria.frontera_pareto_entera, esperada)
        self.assertIn(
            geometria.monotonia_capacidad,
            ("no_decreciente", "no_monotona", "indefinida"),
        )
        self.assertIn(
            geometria.monotonia_balance,
            ("no_decreciente", "no_monotona", "indefinida"),
        )
        _sys.stderr.write(
            "MEDICION | P-191f | choques positivos y frontera no dominada | orden\n"
        )

    def test_p191g_la_geometria_viaja_se_recomputa_y_no_se_inventa(self) -> None:
        conjunta = PerturbacionCapacidadBalance(
            "V",
            "A->V",
            1,
            1,
            4,
            4,
            detalle_celdas=True,
            geometria_malla=True,
        )
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            capacidad_balance=(conjunta,),
        )
        estabilidad = red.estabilidades_capacidad_balance[0]
        self.assertIsInstance(estabilidad.geometria, GeometriaMalla)
        datos = a_dict_red(red)
        crudo = datos["flujo_tipado"]["perturbaciones_capacidad_balance"][0]
        self.assertIs(crudo["detalle_celdas"], True)
        self.assertIs(crudo["geometria_malla"], True)
        publicada = datos["estabilidades_capacidad_balance"][0]["geometria_malla"]
        self.assertEqual(
            set(publicada),
            {
                "monotonia_capacidad",
                "monotonia_balance",
                "choques_superaditivos",
                "frontera_pareto_entera",
            },
        )
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["estabilidades_capacidad_balance"][0]["geometria_malla"][
            "choques_superaditivos"
        ] = [[9, 9, 9]]
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        alterado = _json.loads(_json.dumps(datos))
        del alterado["flujo_tipado"]["perturbaciones_capacidad_balance"][0][
            "detalle_celdas"
        ]
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-191g | geometria fiel, recomputada y exigida | guarda\n"
        )

    def test_p191h_el_nervio_mide_betti_1_y_rechaza_aristas_ajenas(self) -> None:
        self.assertEqual(
            _homologia_del_nervio([(0, 1), (1, 2)], 3),
            (3, ((0, 1), (1, 2)), 1, 0, True, True),
        )
        self.assertEqual(
            _homologia_del_nervio([(0, 1), (1, 2), (0, 2)], 3),
            (3, ((0, 1), (0, 2), (1, 2)), 1, 1, False, False),
        )
        self.assertEqual(
            _homologia_del_nervio([(0, 1)], 4),
            (4, ((0, 1),), 3, 0, True, True),
        )
        with self.assertRaises(ContratoViolado):
            _homologia_del_nervio([(0, 3)], 3)
        with self.assertRaises(ContratoViolado):
            _homologia_del_nervio([(1, 1)], 3)
        _sys.stderr.write(
            "MEDICION | P-191h | arbol 0, ciclo 1 y aristas ajenas | exacto\n"
        )

    def test_p191i_un_bosque_anula_los_dividendos_de_clique(self) -> None:
        argumentos = dict(
            matriz=[[1, 0], [0, 1]],
            terminos=[0, 0],
            inferiores=[0, 0],
            superiores=[1, 1],
            vertices=("V",),
            sku="SKU-1",
            unidad="pieza",
            bordes=("a", "b"),
            modulos=(("V", 1), ("V", 2), ("V", 3)),
        )
        arbol = _descomposicion_mobius_de_corte(
            acopladas=(
                (("V", 1), ("V", 2)),
                (("V", 2), ("V", 3)),
            ),
            **argumentos,
        )
        self.assertIsNotNone(arbol)
        assert arbol is not None
        self.assertEqual(arbol.clase_topologica, "arbol")
        self.assertEqual(arbol.componentes, 1)
        self.assertEqual(arbol.betti_1, 0)
        self.assertTrue(arbol.es_bosque)
        self.assertTrue(arbol.anulamiento_orden_superior)
        self.assertNotEqual(dict(arbol.dividendos_mobius)[7], 0)
        _sys.stderr.write(
            "MEDICION | P-191i | arbol b1=0 anula el dividendo de clique | anula\n"
        )

    def test_p191j_el_ciclo_rompe_el_bosque_y_el_tamano_se_rechaza(self) -> None:
        argumentos = dict(
            matriz=[[1, 0], [0, 1]],
            terminos=[0, 0],
            inferiores=[0, 0],
            superiores=[1, 1],
            vertices=("V",),
            sku="SKU-1",
            unidad="pieza",
            bordes=("a", "b"),
            modulos=(("V", 1), ("V", 2), ("V", 3)),
        )
        ciclo = _descomposicion_mobius_de_corte(
            acopladas=(
                (("V", 1), ("V", 2)),
                (("V", 2), ("V", 3)),
                (("V", 1), ("V", 3)),
            ),
            **argumentos,
        )
        self.assertIsNotNone(ciclo)
        assert ciclo is not None
        self.assertEqual(ciclo.clase_topologica, "un_ciclo")
        self.assertEqual(ciclo.componentes, 1)
        self.assertEqual(ciclo.betti_1, 1)
        self.assertFalse(ciclo.es_bosque)
        self.assertFalse(ciclo.anulamiento_orden_superior)
        self.assertIsNone(
            _descomposicion_mobius_de_corte(
                acopladas=(),
                **{
                    **argumentos,
                    "modulos": (("V", 1), ("V", 2)),
                },
            )
        )
        _sys.stderr.write(
            "MEDICION | P-191j | ciclo b1=1 rompe el bosque y dos modulos | rechaza\n"
        )


class TestRedAnillo20(_unittest.TestCase):
    """Falsadores del anillo 20: rango CG minimal, energia de malla y ciclos."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red_dos(
        self,
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
        ponderaciones=(),
        perturbaciones=(),
        dual_entero: bool = False,
        perturbaciones_acopladas=(),
        dual_cg: bool = False,
        capacidad_balance=(),
        dualidad_fuerte: bool = False,
        descomposicion_mobius: bool = False,
        dualidad_fuerte_rango2: bool = False,
        rango_cg_minimal: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                (
                    PartidaTipada("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                (),
                tuple(empaques),
                tuple(capacidades),
                tuple(compartidas),
                objetivo,
                tuple(ponderaciones),
                tuple(perturbaciones),
                dual_entero,
                tuple(perturbaciones_acopladas),
                dual_cg,
                tuple(capacidad_balance),
                dualidad_fuerte,
                descomposicion_mobius,
                dualidad_fuerte_rango2,
                rango_cg_minimal,
            ),
        )

    def test_p201a_el_rango_0_se_certifica_sin_cortes(self) -> None:
        # La relajacion racional ya cae en un punto entero: su techo es la
        # distancia entera y ningun corte hace falta.
        matriz = [[2]]
        terminos = [-1]
        lows = [0]
        highs = [1]
        pesos = [1]
        self.assertEqual(
            _reparacion_entera(
                matriz, terminos, lows, highs, pesos=pesos
            )[0],
            1,
        )
        certificado = _rango_cg_minimal(
            matriz, terminos, lows, highs, pesos, 1, (0,)
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "rango_cg_minimal")
        self.assertEqual(certificado.rango_cg_minimal, 0)
        self.assertEqual(certificado.pasos_cg, 0)
        self.assertEqual(certificado.cota_rango_0, 1)
        self.assertEqual(certificado.mejor_cota_rango_1, 1)
        self.assertEqual(certificado.cota_rango_2, 1)
        self.assertFalse(certificado.irreducible_a_rango_inferior)
        self.assertEqual(certificado.puntos_explorados, 1)
        self.assertEqual(certificado.limite_puntos, 0)
        por_metodo = _certificado_minimalidad(
            matriz,
            terminos,
            lows,
            highs,
            pesos,
            1,
            (0,),
            rango_cg_minimal=True,
        )
        self.assertIsNotNone(por_metodo)
        assert por_metodo is not None
        self.assertEqual(por_metodo.metodo, "rango_cg_minimal")
        self.assertEqual(por_metodo.rango_cg_minimal, 0)
        _sys.stderr.write(
            "MEDICION | P-201a | relajacion entera certifica rango 0 | sin corte\n"
        )

    def test_p201b_el_rango_1_cierra_con_la_pareja_fuerte(self) -> None:
        # Dos filas iguales: la proyeccion de la pareja sube a 2 y el rango 0
        # solo ve 0. El testigo fuerte es el que firma el certificado.
        matriz = [[-3], [-3]]
        terminos = [-2, -2]
        lows = [0]
        highs = [1]
        pesos = [1, 1]
        self.assertEqual(
            _reparacion_entera(
                matriz, terminos, lows, highs, pesos=pesos
            )[0],
            2,
        )
        self.assertEqual(
            _mejor_cota_dual_cg(matriz, terminos, lows, highs, pesos, 2)[0], 2
        )
        self.assertEqual(
            _mejor_cota_fuerte_cg(matriz, terminos, lows, highs, pesos, 2),
            (2, (0, 1)),
        )
        certificado = _rango_cg_minimal(
            matriz, terminos, lows, highs, pesos, 2, (1,)
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.rango_cg_minimal, 1)
        self.assertEqual(certificado.cota_rango_0, 0)
        self.assertEqual(certificado.mejor_cota_rango_1, 2)
        self.assertEqual(certificado.cota_rango_2, 2)
        self.assertTrue(certificado.irreducible_a_rango_inferior)
        self.assertTrue(certificado.igualdad_fuerte)
        self.assertEqual(
            (
                certificado.multiplicadores_filas,
                certificado.divisor_cg,
                certificado.cota_fuerte_cg,
                certificado.pareja_fuerte,
            ),
            ((-1, -1), 6, 2, (0, 1)),
        )
        _sys.stderr.write(
            "MEDICION | P-201b | pareja fuerte firma el rango 1 | exacto\n"
        )

    def test_p201c_el_rango_1_cierra_con_la_clausura_dual(self) -> None:
        # Tres filas identicas: ninguna pareja cierra 3, pero la clausura CG
        # de una fila alcanza 3 con modulo 9. El dual es el testigo.
        matriz = [[-3, -3], [-3, -3], [-3, -3]]
        terminos = [-2, -2, -2]
        lows = [0, 0]
        highs = [1, 1]
        pesos = [1, 1, 1]
        self.assertEqual(
            _reparacion_entera(
                matriz, terminos, lows, highs, pesos=pesos
            )[0],
            3,
        )
        self.assertEqual(
            _mejor_cota_fuerte_cg(matriz, terminos, lows, highs, pesos, 3),
            (2, (1, 2)),
        )
        dual = _mejor_cota_dual_cg(matriz, terminos, lows, highs, pesos, 3)
        self.assertIsNotNone(dual)
        assert dual is not None
        self.assertEqual(dual[0], 3)
        certificado = _rango_cg_minimal(
            matriz, terminos, lows, highs, pesos, 3, (0, 1)
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.rango_cg_minimal, 1)
        self.assertEqual(certificado.cota_rango_0, 0)
        self.assertEqual(certificado.mejor_cota_rango_1, 3)
        self.assertFalse(certificado.igualdad_fuerte)
        self.assertEqual(
            (
                certificado.multiplicadores,
                certificado.modulo,
                certificado.divisor_cg,
                certificado.rango_cg,
                certificado.base_cg,
            ),
            ((-1, -1, -1), 9, 9, (0, 18), 9),
        )
        self.assertEqual(certificado.alcanzables_cg, (0, 9, 18))
        _sys.stderr.write(
            "MEDICION | P-201c | clausura dual firma el rango 1 | modulo 9\n"
        )

    def test_p201d_el_rango_2_solo_aparece_si_el_1_no_cierra(self) -> None:
        # Con b = (-2,-2,1) el rango 0 ve 3 y el rango 1 tambien 3; solo la
        # particion en dos grupos sube a 5 y certifica el optimo.
        matriz = [[-3, -3], [-3, -3], [-3, -3]]
        terminos = [-2, -2, 1]
        lows = [0, 0]
        highs = [1, 1]
        pesos = [1, 1, 1]
        self.assertEqual(
            _reparacion_entera(
                matriz, terminos, lows, highs, pesos=pesos
            )[0],
            5,
        )
        self.assertEqual(
            _mejor_cota_fuerte_cg(matriz, terminos, lows, highs, pesos, 5),
            (3, (1, 2)),
        )
        self.assertEqual(
            _mejor_cota_fuerte_rango2(matriz, terminos, lows, highs, pesos, 5, (0, 0)),
            (5, ((0, 1), (2,))),
        )
        certificado = _rango_cg_minimal(
            matriz, terminos, lows, highs, pesos, 5, (0, 0)
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.rango_cg_minimal, 2)
        self.assertEqual(certificado.pasos_cg, 2)
        self.assertEqual(certificado.cota_rango_0, 3)
        self.assertEqual(certificado.mejor_cota_rango_1, 3)
        self.assertEqual(certificado.cota_rango_2, 5)
        self.assertEqual(certificado.multiplicadores, (1, 1, -1))
        self.assertEqual(certificado.divisor_cg, 3)
        self.assertEqual(certificado.cota_cg_rango2, 5)
        self.assertEqual(certificado.grupos_rango2, ((0, 1), (2,)))
        self.assertTrue(certificado.igualdad_rango2)
        _sys.stderr.write(
            "MEDICION | P-201d | rango 2 sube de 3 a 5 y firma | escala\n"
        )

    def test_p201e_sin_cota_hasta_rango_2_el_certificado_cede(self) -> None:
        # Cuatro filas con b = (-2,-2,0,1): ninguna cota de rango <= 2 llega
        # a 5. El metodo devuelve None y la certificacion cae al barrido.
        matriz = [[-4, -4], [-4, -4], [-4, -4], [-4, 1]]
        terminos = [-2, -2, 0, 1]
        lows = [0, 0]
        highs = [1, 1]
        pesos = [1, 1, 1, 1]
        self.assertEqual(
            _reparacion_entera(
                matriz, terminos, lows, highs, pesos=pesos
            )[0],
            5,
        )
        self.assertIsNone(
            _rango_cg_minimal(matriz, terminos, lows, highs, pesos, 5, (0, 0))
        )
        certificado = _certificado_minimalidad(
            matriz,
            terminos,
            lows,
            highs,
            pesos,
            5,
            (0, 0),
            dualidad_fuerte=True,
            dualidad_fuerte_rango2=True,
            rango_cg_minimal=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.metodo, "barrido_lexicografico")
        sin_bandera = _certificado_minimalidad(
            matriz,
            terminos,
            lows,
            highs,
            pesos,
            5,
            (0, 0),
            dualidad_fuerte=True,
            dualidad_fuerte_rango2=True,
        )
        self.assertEqual(sin_bandera.metodo, "barrido_lexicografico")
        _sys.stderr.write(
            "MEDICION | P-201e | sin cota de rango 2 cede al barrido | None\n"
        )

    def test_p201f_las_cotas_flojas_no_certifican_y_los_mal_tipos_se_ven(self) -> None:
        # Una cota que no iguala la distancia nunca certifica; una caja
        # infinita o pesos invalidos se rechazan sin excepcion.
        matriz = [[1], [1], [1], [1]]
        terminos = [0, 1, 2, 3]
        pesos = [1, 1, 1, 1]
        self.assertEqual(
            _mejor_cota_fuerte_cg(matriz, terminos, [0], [3], pesos, 4),
            (3, (0, 3)),
        )
        self.assertIsNone(
            _rango_cg_minimal([], [], [], [], [], 0, ())
        )
        self.assertIsNone(
            _rango_cg_minimal(matriz, terminos, [0], [None], pesos, 4, (1,))
        )
        self.assertIsNone(
            _rango_cg_minimal(matriz, terminos, [0], [3], [1, 1, 1], 4, (1,))
        )
        self.assertIsNone(
            _rango_cg_minimal(matriz, terminos, [0], [3], [1, 1, 1, 0], 4, (1,))
        )
        self.assertIsNone(
            _rango_cg_minimal(matriz, terminos, [0], [3], pesos, 4, (1, 0))
        )
        self.assertIsNone(
            _mejor_cota_dual_cg(matriz, terminos, [0], [3], pesos, 0)
        )
        self.assertIsNone(
            _mejor_cota_fuerte_cg(matriz, terminos, [0], [3], [1, 1], 4)
        )
        _sys.stderr.write(
            "MEDICION | P-201f | cota floja no firma y el mal tipo cede | guarda\n"
        )

    def test_p201g_la_bandera_de_rango_viaja_y_el_certificado_se_recomputa(
        self,
    ) -> None:
        red = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
            rango_cg_minimal=True,
        )
        self.assertEqual(len(red.reparaciones_enteras), 1)
        reparacion = red.reparaciones_enteras[0]
        self.assertEqual(reparacion.distancia_l1_minima, 6)
        self.assertIsNotNone(reparacion.certificado)
        assert reparacion.certificado is not None
        self.assertEqual(reparacion.certificado.metodo, "rango_cg_minimal")
        self.assertEqual(reparacion.certificado.rango_cg_minimal, 1)
        datos = a_dict_red(red)
        self.assertIs(datos["flujo_tipado"]["rango_cg_minimal"], True)
        publicada = datos["reparaciones_enteras"][0]["certificado"]
        self.assertEqual(publicada["metodo"], "rango_cg_minimal")
        self.assertEqual(publicada["rango_cg_minimal"], 1)
        self.assertEqual(publicada["pasos_cg"], 1)
        self.assertEqual(publicada["cota_rango_0"], 0)
        self.assertEqual(publicada["mejor_cota_rango_1"], 6)
        self.assertEqual(publicada["cota_rango_2"], 6)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["reparaciones_enteras"][0]["certificado"]["cota_rango_0"] = 99
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        alterado = _json.loads(_json.dumps(datos))
        alterado["flujo_tipado"]["rango_cg_minimal"] = 1
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        sin = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
        )
        datos_sin = a_dict_red(sin)
        self.assertNotIn("rango_cg_minimal", datos_sin["flujo_tipado"])
        self.assertNotEqual(
            datos_sin["reparaciones_enteras"][0]["certificado"]["metodo"],
            "rango_cg_minimal",
        )
        _sys.stderr.write(
            "MEDICION | P-201g | bandera fiel, recomputada y mal tipada | guarda\n"
        )

    def test_p201h_la_energia_de_la_malla_telescopa_en_la_frontera(self) -> None:
        malla = _radio_capacidad_balance(
            [[2, 3]],
            [5],
            [0, 0],
            [2, 2],
            0,
            1,
            0,
            1,
            4,
            4,
            detalle_celdas=True,
            geometria_malla=True,
            energia_malla=True,
        )
        self.assertIsNotNone(malla)
        assert malla is not None
        self.assertEqual(len(malla), 12)
        self.assertIsInstance(malla[11], EnergiaMalla)
        energia = malla[11]
        self.assertEqual(
            (
                energia.curvatura_acumulada,
                energia.borde_telescopico,
                energia.identidad_telescopica,
                energia.excedente_marginal,
                energia.deficit_marginal,
                energia.excedente_neto,
            ),
            (1, 1, True, 3, -2, 1),
        )
        self.assertEqual(
            energia.excedente_neto,
            energia.excedente_marginal + energia.deficit_marginal,
        )
        self.assertEqual(
            energia, _energia_de_malla(malla[9], 4, 4, malla[1], malla[2])
        )
        vacia = _radio_capacidad_balance(
            [[2, 3]],
            [5],
            [0, 0],
            [2, 2],
            0,
            1,
            0,
            1,
            4,
            4,
            geometria_malla=True,
            energia_malla=True,
        )
        self.assertIsNotNone(vacia)
        assert vacia is not None
        self.assertEqual(vacia[9], ())
        self.assertEqual(vacia[11], malla[11])
        _sys.stderr.write(
            "MEDICION | P-201h | curvatura 1 telescopa y la vacia se anula | exacto\n"
        )

    def test_p201i_la_energia_exige_geometria_y_viaja_recomputada(self) -> None:
        with self.assertRaises(ContratoViolado):
            PerturbacionCapacidadBalance(
                "V", "A->V", 1, 1, 4, 4, energia_malla=True
            )
        conjunta = PerturbacionCapacidadBalance(
            "V",
            "A->V",
            1,
            1,
            4,
            4,
            detalle_celdas=True,
            geometria_malla=True,
            energia_malla=True,
        )
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            capacidad_balance=(conjunta,),
        )
        estabilidad = red.estabilidades_capacidad_balance[0]
        self.assertIsInstance(estabilidad.energia, EnergiaMalla)
        assert estabilidad.energia is not None
        self.assertTrue(estabilidad.energia.identidad_telescopica)
        datos = a_dict_red(red)
        crudo = datos["flujo_tipado"]["perturbaciones_capacidad_balance"][0]
        self.assertIs(crudo["energia_malla"], True)
        publicada = datos["estabilidades_capacidad_balance"][0]["energia_malla"]
        self.assertEqual(
            set(publicada),
            {
                "curvatura_acumulada",
                "borde_telescopico",
                "identidad_telescopica",
                "excedente_marginal",
                "deficit_marginal",
                "excedente_neto",
                "celdas_envolvente_pareto",
                "excedente_pareto_vs_caja",
            },
        )
        self.assertEqual(
            publicada["curvatura_acumulada"], publicada["borde_telescopico"]
        )
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["estabilidades_capacidad_balance"][0]["energia_malla"][
            "curvatura_acumulada"
        ] = 99
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        alterado = _json.loads(_json.dumps(datos))
        alterado["flujo_tipado"]["perturbaciones_capacidad_balance"][0][
            "energia_malla"
        ] = "si"
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-201i | energia fiel, exigida y recomputada | guarda\n"
        )

    def test_p201j_el_bosque_y_el_ciclo_fundamental_se_publican(self) -> None:
        self.assertEqual(
            _homologia_del_nervio([(0, 1), (1, 2)], 3, con_ciclos=True),
            (
                3,
                ((0, 1), (1, 2)),
                1,
                0,
                True,
                True,
                ((0, 1), (1, 2)),
                (),
            ),
        )
        self.assertEqual(
            _homologia_del_nervio([(0, 1), (0, 2), (1, 2)], 3, con_ciclos=True),
            (
                3,
                ((0, 1), (0, 2), (1, 2)),
                1,
                1,
                False,
                False,
                ((0, 1), (0, 2)),
                ((1, 0, 2),),
            ),
        )
        with self.assertRaises(ContratoViolado):
            _homologia_del_nervio([(0, 3)], 3, con_ciclos=True)
        p1 = PerturbacionDeclarada("V", 1)
        p2 = PerturbacionDeclarada("V", 2)
        p3 = PerturbacionDeclarada("V", 3)
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=(p1, p2, p3),
            perturbaciones_acopladas=(
                PerturbacionBidireccional(p1, p2),
                PerturbacionBidireccional(p2, p3),
                PerturbacionBidireccional(p1, p3),
            ),
            descomposicion_mobius=True,
        )
        descomposicion = red.descomposiciones_mobius[0]
        self.assertEqual(descomposicion.clase_topologica, "un_ciclo")
        self.assertEqual(descomposicion.betti_1, 1)
        self.assertEqual(descomposicion.bosque_generador, ((0, 1), (0, 2)))
        self.assertEqual(descomposicion.ciclos_fundamentales, ((1, 0, 2),))
        self.assertEqual(descomposicion.soporte_en_ciclos, (6, 7))
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        self.assertEqual(publicada["bosque_generador"], [[0, 1], [0, 2]])
        self.assertEqual(publicada["ciclos_fundamentales"], [[1, 0, 2]])
        self.assertEqual(publicada["soporte_en_ciclos"], [6, 7])
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["descomposiciones_mobius"][0]["ciclos_fundamentales"] = [[0, 1, 2]]
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-201j | bosque y ciclo fundamental publicados | exacto\n"
        )


class TestRedAnillo21(_unittest.TestCase):
    """Falsadores del anillo 21: brecha CG, regimen de malla y Gram de ciclos."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red_dos(
        self,
        cantidad: int,
        empaques,
        capacidades=(),
        compartidas=(),
        objetivo=None,
        ponderaciones=(),
        perturbaciones=(),
        dual_entero: bool = False,
        perturbaciones_acopladas=(),
        dual_cg: bool = False,
        capacidad_balance=(),
        dualidad_fuerte: bool = False,
        descomposicion_mobius: bool = False,
        dualidad_fuerte_rango2: bool = False,
        rango_cg_minimal: bool = False,
        descomposicion_brecha_cg: bool = False,
        gram_ciclos: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", cantidad, cantidad),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=tuple(empaques),
                capacidades=tuple(capacidades),
                restricciones_compartidas=tuple(compartidas),
                objetivo=objetivo,
                ponderaciones=tuple(ponderaciones),
                perturbaciones=tuple(perturbaciones),
                dual_entero=dual_entero,
                perturbaciones_acopladas=tuple(perturbaciones_acopladas),
                dual_cg=dual_cg,
                perturbaciones_capacidad_balance=tuple(capacidad_balance),
                dualidad_fuerte=dualidad_fuerte,
                descomposicion_mobius=descomposicion_mobius,
                dualidad_fuerte_rango2=dualidad_fuerte_rango2,
                rango_cg_minimal=rango_cg_minimal,
                descomposicion_brecha_cg=descomposicion_brecha_cg,
                gram_ciclos=gram_ciclos,
            ),
        )

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo21", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def _detalle(self, capacidad: int, balance: int, costo_entero: int):
        return DetalleCelda(
            capacidad,
            balance,
            "entera" if costo_entero == 0 else "vacia",
            _Fraction(costo_entero),
            costo_entero,
            _Fraction(0),
        )

    def _energia(
        self, curvatura: int, excedente: int, deficit: int
    ) -> "EnergiaMalla":
        return EnergiaMalla(
            curvatura, curvatura, True, excedente, deficit, excedente + deficit
        )

    def test_p211a_la_brecha_cg_separa_racional_y_salto(self) -> None:
        # La relajacion ya es entera: la brecha racional es cero y no hay
        # salto de rango. Con b = (-1, -1) la relajacion cae en 1/2 y la
        # unica parte no entera de la brecha es el techo racional.
        optimo = _rango_cg_minimal(
            [[2]],
            [-1],
            [0],
            [1],
            [1],
            1,
            (0,),
            descomposicion_brecha_cg=True,
        )
        self.assertIsNotNone(optimo)
        assert optimo is not None
        self.assertEqual(optimo.rango_cg_minimal, 0)
        self.assertEqual(optimo.delta_rango_0, _Fraction(0))
        self.assertEqual(optimo.delta_rango_1, 0)
        self.assertEqual(optimo.delta_rango_2, 0)
        self.assertEqual(optimo.delta_residual_superior, 0)
        self.assertEqual(optimo.filas_activas_cg, 0)
        self.assertEqual(
            optimo.delta_rango_0
            + optimo.delta_rango_1
            + optimo.delta_rango_2
            + optimo.delta_residual_superior,
            _Fraction(optimo.distancia)
            - _costo_racional_l1([[2]], [-1], [0], [1]),
        )
        fraccion = _rango_cg_minimal(
            [[-2], [-1]],
            (-1, -1),
            [0],
            [1],
            [1, 1],
            1,
            (1,),
            descomposicion_brecha_cg=True,
        )
        self.assertIsNotNone(fraccion)
        assert fraccion is not None
        self.assertEqual(fraccion.rango_cg_minimal, 0)
        self.assertEqual(fraccion.delta_rango_0, _Fraction(1, 2))
        self.assertEqual(fraccion.delta_rango_1, 0)
        self.assertEqual(fraccion.delta_rango_2, 0)
        self.assertEqual(fraccion.filas_activas_cg, 0)
        plantilla = self._plantilla()
        espejo = plantilla._rango_cg_minimal(
            [[-2], [-1]],
            (-1, -1),
            [0],
            [1],
            [1, 1],
            1,
            (1,),
            descomposicion_brecha_cg=True,
        )
        self.assertEqual(espejo["delta_rango_0"], [1, 2])
        self.assertEqual(espejo["filas_activas_cg"], 0)
        _sys.stderr.write(
            "MEDICION | P-211a | brecha racional 1/2 aislada | exacta\n"
        )

    def test_p211b_el_rango_1_fuerte_firma_su_salto(self) -> None:
        # Dos filas iguales: la pareja fuerte sube la cota de 0 a 2. El salto
        # entero es 2 y las filas activas son las dos filas de la pareja.
        certificado = _rango_cg_minimal(
            [[-3], [-3]],
            [-2, -2],
            [0],
            [1],
            [1, 1],
            2,
            (1,),
            descomposicion_brecha_cg=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.rango_cg_minimal, 1)
        self.assertEqual(certificado.delta_rango_0, _Fraction(0))
        self.assertEqual(certificado.delta_rango_1, 2)
        self.assertEqual(certificado.delta_rango_2, 0)
        self.assertEqual(certificado.delta_residual_superior, 0)
        self.assertEqual(certificado.filas_activas_cg, 2)
        self.assertEqual(
            certificado.delta_rango_0
            + certificado.delta_rango_1
            + certificado.delta_rango_2
            + certificado.delta_residual_superior,
            _Fraction(certificado.distancia),
        )
        _sys.stderr.write(
            "MEDICION | P-211b | pareja fuerte aporta salto 2 | exacto\n"
        )

    def test_p211c_el_rango_2_firma_su_salto_sin_pareja(self) -> None:
        # La particion en dos grupos sube la cota de 3 a 5: el salto de rango
        # 1 es nulo y el de rango 2 vale 2. Las filas activas suman los dos
        # grupos de la particion.
        certificado = _rango_cg_minimal(
            [[-3, -3], [-3, -3], [-3, -3]],
            [-2, -2, 1],
            [0, 0],
            [1, 1],
            [1, 1, 1],
            5,
            (0, 0),
            descomposicion_brecha_cg=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.rango_cg_minimal, 2)
        self.assertEqual(certificado.delta_rango_0, _Fraction(0))
        self.assertEqual(certificado.delta_rango_1, 0)
        self.assertEqual(certificado.delta_rango_2, 2)
        self.assertEqual(certificado.delta_residual_superior, 0)
        self.assertEqual(certificado.filas_activas_cg, 3)
        self.assertEqual(
            certificado.delta_rango_0
            + certificado.delta_rango_1
            + certificado.delta_rango_2
            + certificado.delta_residual_superior,
            _Fraction(certificado.distancia)
            - _costo_racional_l1(
                [[-3, -3], [-3, -3], [-3, -3]], [-2, -2, 1], [0, 0], [1, 1]
            ),
        )
        _sys.stderr.write(
            "MEDICION | P-211c | particion rango 2 aporta salto 2 | exacto\n"
        )

    def test_p211d_la_clausura_dual_aporta_el_salto_del_rango_1(self) -> None:
        # Tres filas identicas: ninguna pareja cierra 3, pero la clausura CG
        # de una fila lo alcanza. El salto de rango 1 vale 3 y las filas
        # activas son los multiplicadores no nulos del dual.
        certificado = _rango_cg_minimal(
            [[-3, -3], [-3, -3], [-3, -3]],
            [-2, -2, -2],
            [0, 0],
            [1, 1],
            [1, 1, 1],
            3,
            (0, 1),
            descomposicion_brecha_cg=True,
        )
        self.assertIsNotNone(certificado)
        assert certificado is not None
        self.assertEqual(certificado.rango_cg_minimal, 1)
        self.assertEqual(certificado.delta_rango_0, _Fraction(0))
        self.assertEqual(certificado.delta_rango_1, 3)
        self.assertEqual(certificado.delta_rango_2, 0)
        self.assertEqual(certificado.filas_activas_cg, 3)
        _sys.stderr.write(
            "MEDICION | P-211d | dual CG aporta salto 3 | exacto\n"
        )

    def test_p211e_la_brecha_viaja_y_se_recomputa(self) -> None:
        red = self._red_dos(
            24,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 12),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 10),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 1),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            ponderaciones=(PonderacionDeVertice("V", 3),),
            rango_cg_minimal=True,
            descomposicion_brecha_cg=True,
        )
        certificado = red.reparaciones_enteras[0].certificado
        assert certificado is not None
        self.assertEqual(certificado.delta_rango_0, _Fraction(0))
        self.assertEqual(certificado.delta_rango_1, 6)
        self.assertEqual(certificado.delta_rango_2, 0)
        self.assertEqual(certificado.filas_activas_cg, 1)
        datos = a_dict_red(red)
        self.assertIs(datos["flujo_tipado"]["descomposicion_brecha_cg"], True)
        publicada = datos["reparaciones_enteras"][0]["certificado"]
        self.assertEqual(
            (
                publicada["delta_rango_0"],
                publicada["delta_rango_1"],
                publicada["delta_rango_2"],
                publicada["delta_residual_superior"],
                publicada["filas_activas_cg"],
            ),
            ([0, 1], 6, 0, 0, 1),
        )
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["reparaciones_enteras"][0]["certificado"]["delta_rango_1"] = 5
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                partidas=(PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1),),
                descomposicion_brecha_cg=True,
            )
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        mutado = _json.loads(_json.dumps(datos))
        mutado["reparaciones_enteras"][0]["certificado"]["delta_rango_1"] = 5
        with self.assertRaises(ValueError):
            plantilla.verificar_red(mutado, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-211e | brecha fiel, exigida y recomputada | guarda\n"
        )

    def test_p211f_el_regimen_clasifica_la_curvatura(self) -> None:
        # Una superficie plana es aditiva; una con un solo choque positivo es
        # supermodular; una con un solo choque negativo es submodular.
        plano = (
            self._detalle(0, 0, 0),
            self._detalle(1, 0, 0),
            self._detalle(0, 1, 0),
            self._detalle(1, 1, 0),
        )
        self.assertEqual(
            _regimen_de_malla(plano, 1, 1, self._energia(0, 0, 0)),
            RegimenMalla("aditivo_separable", 0, 0, ()),
        )
        supermodular = (
            self._detalle(0, 0, 0),
            self._detalle(1, 0, 1),
            self._detalle(0, 1, 1),
            self._detalle(1, 1, 5),
        )
        self.assertEqual(
            _regimen_de_malla(supermodular, 1, 1, self._energia(3, 3, 0)),
            RegimenMalla("supermodular_global", 3, 0, ((0, 0, 1),)),
        )
        submodular = (
            self._detalle(0, 0, 0),
            self._detalle(1, 0, 2),
            self._detalle(0, 1, 2),
            self._detalle(1, 1, 1),
        )
        self.assertEqual(
            _regimen_de_malla(submodular, 1, 1, self._energia(-3, 0, -3)),
            RegimenMalla("submodular_global", 0, -3, ((0, 0, 2),)),
        )
        with self.assertRaises(ContratoViolado):
            _regimen_de_malla(plano, 1, 1, self._energia(5, 3, -1))
        _sys.stderr.write(
            "MEDICION | P-211f | regimen aditivo/super/sub | exacto\n"
        )

    def test_p211g_el_regimen_mixto_publica_los_saltos_de_frontera(self) -> None:
        # La malla real mezcla choques positivos y negativos: regimen mixto,
        # flujo superaditivo 3 y subaditivo -2. Cada celda de la envolvente
        # publica el menor incremento no negativo al salir hacia arriba.
        conjunto = PerturbacionCapacidadBalance(
            "V",
            "A->V",
            1,
            1,
            4,
            4,
            detalle_celdas=True,
            geometria_malla=True,
            energia_malla=True,
            regimen_malla=True,
        )
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            capacidad_balance=(conjunto,),
        )
        regimen = red.estabilidades_capacidad_balance[0].regimen
        assert regimen is not None
        self.assertEqual(regimen.regimen_curvatura, "mixto")
        self.assertEqual(regimen.flujo_superaditivo, 3)
        self.assertEqual(regimen.flujo_subaditivo, -2)
        self.assertEqual(
            regimen.saltos_frontera_pareto,
            ((1, 2, 1), (2, 1, 1), (2, 4, 1), (3, 0, 1), (3, 3, 1)),
        )
        datos = a_dict_red(red)
        publicada = datos["estabilidades_capacidad_balance"][0]["regimen_malla"]
        self.assertEqual(publicada["regimen_curvatura"], "mixto")
        self.assertEqual(
            publicada["saltos_frontera_pareto"],
            [[1, 2, 1], [2, 1, 1], [2, 4, 1], [3, 0, 1], [3, 3, 1]],
        )
        _sys.stderr.write(
            "MEDICION | P-211g | regimen mixto y 5 saltos | exacto\n"
        )

    def test_p211h_el_regimen_exige_energia_y_viaja_recomputado(self) -> None:
        conjunto = PerturbacionCapacidadBalance(
            "V",
            "A->V",
            1,
            1,
            4,
            4,
            detalle_celdas=True,
            geometria_malla=True,
            energia_malla=True,
            regimen_malla=True,
        )
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            capacidad_balance=(conjunto,),
        )
        datos = a_dict_red(red)
        print_flags = datos["flujo_tipado"]["perturbaciones_capacidad_balance"][0]
        self.assertIs(print_flags["regimen_malla"], True)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["estabilidades_capacidad_balance"][0]["regimen_malla"][
            "flujo_superaditivo"
        ] = 99
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        with self.assertRaises(ContratoViolado):
            PerturbacionCapacidadBalance(
                "V", "A->V", 1, 1, 4, 4, regimen_malla=True
            )
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        mutado = _json.loads(_json.dumps(datos))
        mutado["estabilidades_capacidad_balance"][0]["regimen_malla"][
            "flujo_subaditivo"
        ] = 0
        with self.assertRaises(ValueError):
            plantilla.verificar_red(mutado, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-211h | regimen fiel, exigido y recomputado | guarda\n"
        )

    def test_p211i_el_gram_de_ciclos_mide_solapamiento_y_rango(self) -> None:
        # El triangulo tiene un ciclo de 3 aristas: Gram (3), rango F_2 1.
        self.assertEqual(
            _homologia_del_nervio([(0, 1), (0, 2), (1, 2)], 3, con_gram=True),
            (
                3,
                ((0, 1), (0, 2), (1, 2)),
                1,
                1,
                False,
                False,
                ((0, 1), (0, 2)),
                ((1, 0, 2),),
                ((3,),),
                1,
                True,
                0,
            ),
        )
        # Dos triangulos que comparten solo el vertice 2: Gram diagonal.
        self.assertEqual(
            _homologia_del_nervio(
                [(0, 1), (0, 2), (1, 2), (2, 3), (2, 4), (3, 4)],
                5,
                con_gram=True,
            )[8:],
            (((3, 0), (0, 3)), 2, True, 0),
        )
        # Dos triangulos que comparten la arista (0, 1): Gram con 1 fuera de
        # la diagonal y rango F_2 todavia 2.
        self.assertEqual(
            _homologia_del_nervio(
                [(0, 1), (1, 2), (2, 0), (0, 3), (3, 1)], 4, con_gram=True
            )[8:],
            (((3, 1), (1, 3)), 2, False, 1),
        )
        _sys.stderr.write(
            "MEDICION | P-211i | Gram de ciclos y rango F_2 | exacto\n"
        )

    def test_p211j_el_gram_viaja_y_exige_la_descomposicion(self) -> None:
        p1 = PerturbacionDeclarada("V", 1)
        p2 = PerturbacionDeclarada("V", 2)
        p3 = PerturbacionDeclarada("V", 3)
        red = self._red_dos(
            6,
            (
                EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
            ),
            (
                CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
            ),
            perturbaciones=(p1, p2, p3),
            perturbaciones_acopladas=(
                PerturbacionBidireccional(p1, p2),
                PerturbacionBidireccional(p2, p3),
                PerturbacionBidireccional(p1, p3),
            ),
            descomposicion_mobius=True,
            gram_ciclos=True,
        )
        descomposicion = red.descomposiciones_mobius[0]
        self.assertEqual(descomposicion.matriz_gram_ciclos, ((3,),))
        self.assertEqual(descomposicion.rango_ciclos_f2, 1)
        self.assertTrue(descomposicion.ciclos_disjuntos_en_aristas)
        self.assertEqual(descomposicion.solapamiento_maximo_aristas, 0)
        self.assertEqual(descomposicion.rango_ciclos_f2, descomposicion.betti_1)
        datos = a_dict_red(red)
        self.assertIs(datos["flujo_tipado"]["gram_ciclos"], True)
        publicada = datos["descomposiciones_mobius"][0]
        self.assertEqual(publicada["matriz_gram_ciclos"], [[3]])
        self.assertEqual(publicada["rango_ciclos_f2"], 1)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        alterado = _json.loads(_json.dumps(datos))
        alterado["descomposiciones_mobius"][0]["matriz_gram_ciclos"] = [[9]]
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                partidas=(PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1),),
                gram_ciclos=True,
            )
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        mutado = _json.loads(_json.dumps(datos))
        mutado["descomposiciones_mobius"][0]["matriz_gram_ciclos"] = [[9]]
        with self.assertRaises(ValueError):
            plantilla.verificar_red(mutado, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-211j | Gram fiel, exigido y recomputado | guarda\n"
        )


class TestRedAnillo22(_unittest.TestCase):
    """Falsadores del anillo 22: espectro exacto del Gram de ciclos."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        modulos: int,
        descomposicion_mobius: bool = True,
        gram_ciclos: bool = True,
        espectro_gram: bool = False,
        congruencia_gram: bool = False,
        smith_gram: bool = False,
        gram_orientado: bool = False,
        hodge_ciclos: bool = False,
        cotas_espectrales_gram: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        acopladas = tuple(
            PerturbacionBidireccional(primera, segunda)
            for indice, primera in enumerate(perturbaciones)
            for segunda in perturbaciones[indice + 1 :]
        )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                dual_entero=False,
                perturbaciones_acopladas=acopladas,
                dual_cg=False,
                perturbaciones_capacidad_balance=(),
                dualidad_fuerte=False,
                descomposicion_mobius=descomposicion_mobius,
                dualidad_fuerte_rango2=False,
                rango_cg_minimal=False,
                descomposicion_brecha_cg=False,
                gram_ciclos=gram_ciclos,
                espectro_gram=espectro_gram,
                congruencia_gram=congruencia_gram,
                smith_gram=smith_gram,
                gram_orientado=gram_orientado,
                hodge_ciclos=hodge_ciclos,
                cotas_espectrales_gram=cotas_espectrales_gram,
            ),
        )

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo22", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p221a_el_polinomio_caracteristico_es_exacto(self) -> None:
        # Los cuatro Gram que ya publica el anillo 21 tienen polinomio monico
        # con coeficientes enteros: ninguna raiz se calcula, solo el polinomio.
        self.assertEqual(_polinomio_caracteristico(((3,),)), (1, -3))
        self.assertEqual(
            _polinomio_caracteristico(((3, 1), (1, 3))), (1, -6, 8)
        )
        self.assertEqual(
            _polinomio_caracteristico(
                ((3, 1, 1), (1, 3, 1), (1, 1, 3))
            ),
            (1, -9, 24, -20),
        )
        self.assertEqual(
            _polinomio_caracteristico(((3, 0), (0, 3))), (1, -6, 9)
        )
        espectro = _espectro_de_gram(
            ((3, 1, 1), (1, 3, 1), (1, 1, 3)), 3, con_espectro=True
        )
        self.assertIsNotNone(espectro)
        assert espectro is not None
        self.assertEqual(espectro.polinomio_caracteristico, (1, -9, 24, -20))
        self.assertEqual(espectro.traza, 9)
        self.assertEqual(espectro.determinante, 20)
        self.assertEqual(espectro.rango, 3)
        self.assertEqual(espectro.norma_frobenius, 33)
        _sys.stderr.write(
            "MEDICION | P-221a | polinomio caracteristico exacto | entero\n"
        )

    def test_p221b_la_congruencia_da_pivotes_e_inercia(self) -> None:
        # G = L D L^T sobre los menores principales: los pivotes multiplican
        # el determinante y la inercia de Sylvester es definida positiva.
        menores, pivotes, positivos, negativos, ceros = _congruencia_de_gram(
            ((3, 1, 1), (1, 3, 1), (1, 1, 3))
        )
        self.assertEqual(menores, (3, 8, 20))
        self.assertEqual(
            pivotes, (_Fraction(3), _Fraction(8, 3), _Fraction(5, 2))
        )
        self.assertEqual((positivos, negativos, ceros), (3, 0, 0))
        producto = _Fraction(1)
        for pivote in pivotes:
            producto *= pivote
        self.assertEqual(producto, _Fraction(20))
        menores, pivotes, positivos, negativos, ceros = _congruencia_de_gram(
            ((3, 1), (1, 3))
        )
        self.assertEqual(menores, (3, 8))
        self.assertEqual(pivotes, (_Fraction(3), _Fraction(8, 3)))
        self.assertEqual((positivos, negativos, ceros), (2, 0, 0))
        _sys.stderr.write(
            "MEDICION | P-221b | pivotes e inercia definida positiva | 3/8/20\n"
        )

    def test_p221c_smith_mide_la_torsion_par(self) -> None:
        # K4: invariantes (1, 2, 10). El rango entero es 3 pero sobre F_2 el
        # Gram solo tiene rango 1: el deficit 2 es torsion par, y v_2(20) = 2.
        self.assertEqual(
            _smith_normal_form(((3, 1, 1), (1, 3, 1), (1, 1, 3))),
            (1, 2, 10),
        )
        self.assertEqual(
            _smith_normal_form(((3, 1), (1, 3))), (1, 8)
        )
        self.assertEqual(_smith_normal_form(((3,),)), (3,))
        self.assertEqual(
            _smith_normal_form(((3, 0), (0, 3))), (3, 3)
        )
        self.assertEqual(
            _rango_modulo(((3, 1, 1), (1, 3, 1), (1, 1, 3)), 2), 1
        )
        self.assertEqual(_valuacion_2(20), 2)
        espectro = _espectro_de_gram(
            ((3, 1, 1), (1, 3, 1), (1, 1, 3)), 3, con_smith=True
        )
        self.assertIsNotNone(espectro)
        assert espectro is not None
        self.assertEqual(espectro.invariantes_smith, (1, 2, 10))
        self.assertEqual(espectro.rango_f2, 1)
        self.assertEqual(espectro.deficit_f2, 2)
        self.assertEqual(espectro.valuacion_2, 2)
        _sys.stderr.write(
            "MEDICION | P-221c | torsion par detectada por Smith | deficit 2\n"
        )

    def test_p221d_cada_bandera_publica_solo_su_lectura(self) -> None:
        matriz = ((3, 1, 1), (1, 3, 1), (1, 1, 3))
        self.assertIsNone(_espectro_de_gram(matriz, 3))
        solo_espectro = _espectro_de_gram(matriz, 3, con_espectro=True)
        assert solo_espectro is not None
        self.assertEqual(solo_espectro.polinomio_caracteristico, (1, -9, 24, -20))
        self.assertEqual(solo_espectro.traza, 9)
        self.assertEqual(solo_espectro.menores_principales, ())
        self.assertEqual(solo_espectro.invariantes_smith, ())
        solo_congruencia = _espectro_de_gram(matriz, 3, con_congruencia=True)
        assert solo_congruencia is not None
        self.assertEqual(solo_congruencia.polinomio_caracteristico, ())
        self.assertEqual(solo_congruencia.traza, 0)
        self.assertEqual(solo_congruencia.menores_principales, (3, 8, 20))
        self.assertEqual(len(solo_congruencia.pivotes_congruencia), 3)
        self.assertEqual(solo_congruencia.invariantes_smith, ())
        solo_smith = _espectro_de_gram(matriz, 3, con_smith=True)
        assert solo_smith is not None
        self.assertEqual(solo_smith.polinomio_caracteristico, ())
        self.assertEqual(solo_smith.menores_principales, ())
        self.assertEqual(solo_smith.invariantes_smith, (1, 2, 10))
        self.assertEqual(solo_smith.rango_f2, 1)
        self.assertEqual(solo_smith.deficit_f2, 2)
        _sys.stderr.write(
            "MEDICION | P-221d | banderas aisladas no inventan campos | parcial\n"
        )

    def test_p221e_el_espectro_refuta_gram_invalido(self) -> None:
        with self.assertRaises(ContratoViolado):
            _espectro_de_gram(((3, 1), (2, 3)), 2, con_espectro=True)
        with self.assertRaises(ContratoViolado):
            _espectro_de_gram(((0,),), 1, con_espectro=True)
        with self.assertRaises(ContratoViolado):
            _espectro_de_gram(((2, 2), (2, 2)), 2, con_smith=True)
        with self.assertRaises(ContratoViolado):
            _espectro_de_gram(((3,),), 2, con_espectro=True)
        _sys.stderr.write(
            "MEDICION | P-221e | Gram no simetrico, nulo o sin rango | refuta\n"
        )

    def test_p221f_el_espectro_viaja_en_la_red(self) -> None:
        red = self._red(
            4,
            espectro_gram=True,
            congruencia_gram=True,
            smith_gram=True,
        )
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsInstance(descomposicion.espectro_gram, EspectroGram)
        espectro = descomposicion.espectro_gram
        assert espectro is not None
        self.assertEqual(espectro.polinomio_caracteristico, (1, -9, 24, -20))
        self.assertEqual(espectro.determinante, 20)
        self.assertEqual(espectro.menores_principales, (3, 8, 20))
        self.assertEqual(espectro.invariantes_smith, (1, 2, 10))
        self.assertEqual(espectro.deficit_f2, 2)
        datos = a_dict_red(red)
        self.assertIs(datos["flujo_tipado"]["espectro_gram"], True)
        self.assertIs(datos["flujo_tipado"]["congruencia_gram"], True)
        self.assertIs(datos["flujo_tipado"]["smith_gram"], True)
        publicada = datos["descomposiciones_mobius"][0]
        self.assertEqual(
            publicada["polinomio_caracteristico_gram"], [1, -9, 24, -20]
        )
        self.assertEqual(publicada["determinante_gram"], 20)
        self.assertEqual(publicada["menores_principales_gram"], [3, 8, 20])
        self.assertEqual(
            publicada["pivotes_congruencia_gram"],
            [[3, 1], [8, 3], [5, 2]],
        )
        self.assertEqual(publicada["invariantes_smith_gram"], [1, 2, 10])
        self.assertEqual(publicada["rango_gram_f2"], 1)
        self.assertEqual(publicada["deficit_f2_gram"], 2)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-221f | espectro viaja y revalida | K4\n"
        )

    def test_p221g_las_banderas_exigen_gram_y_descomposicion(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        for bandera in ("espectro_gram", "congruencia_gram", "smith_gram"):
            with self.assertRaises(ContratoViolado):
                FlujoTipado(partidas=(partida,), **{bandera: True})
            with self.assertRaises(ContratoViolado):
                FlujoTipado(
                    partidas=(partida,),
                    descomposicion_mobius=True,
                    gram_ciclos=True,
                    **{bandera: "si"},
                )
        FlujoTipado(
            partidas=(partida,),
            descomposicion_mobius=True,
            gram_ciclos=True,
            espectro_gram=True,
        )
        _sys.stderr.write(
            "MEDICION | P-221g | banderas exigen gram y tipo booleano | guarda\n"
        )

    def test_p221h_la_red_refuta_cada_campo_manipulado(self) -> None:
        datos = a_dict_red(
            self._red(
                4,
                espectro_gram=True,
                congruencia_gram=True,
                smith_gram=True,
            )
        )
        mutaciones = (
            ("polinomio_caracteristico_gram", [1, -9, 24, -21]),
            ("determinante_gram", 21),
            ("menores_principales_gram", [3, 8, 21]),
            ("pivotes_congruencia_gram", [[3, 1], [8, 3], [7, 2]]),
            ("invariantes_smith_gram", [1, 2, 11]),
            ("rango_gram_f2", 2),
            ("deficit_f2_gram", 1),
            ("valuacion_2_gram", 3),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-221h | cada campo del espectro refuta su mutacion | 8\n"
        )

    def test_p221i_el_verificador_recomputa_el_espectro(self) -> None:
        red = self._red(
            4,
            espectro_gram=True,
            congruencia_gram=True,
            smith_gram=True,
        )
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("polinomio_caracteristico_gram", [1, -9, 24, -21]),
            ("invariantes_smith_gram", [1, 2, 11]),
            ("deficit_f2_gram", 1),
        ):
            mutado = _json.loads(_json.dumps(datos))
            mutado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(mutado, self._procedencia(red))
        sin_gram = _json.loads(_json.dumps(datos))
        sin_gram["flujo_tipado"]["gram_ciclos"] = False
        with self.assertRaises(ValueError):
            plantilla.verificar_red(sin_gram, self._procedencia(red))
        no_booleano = _json.loads(_json.dumps(datos))
        no_booleano["flujo_tipado"]["espectro_gram"] = "si"
        with self.assertRaises(ValueError):
            plantilla.verificar_red(no_booleano, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-221i | verificador autonomo recomputa | refuta\n"
        )

    def test_p221j_sin_banderas_el_anillo_21_no_cambia(self) -> None:
        red = self._red(4, gram_ciclos=True)
        self.assertIsNone(red.descomposiciones_mobius[0].espectro_gram)
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        for campo in (
            "polinomio_caracteristico_gram",
            "traza_gram",
            "determinante_gram",
            "menores_principales_gram",
            "pivotes_congruencia_gram",
            "invariantes_smith_gram",
            "rango_gram_f2",
            "deficit_f2_gram",
            "valuacion_2_gram",
        ):
            self.assertNotIn(campo, publicada)
        self.assertEqual(publicada["matriz_gram_ciclos"][0], [3, 1, 1])
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-221j | anillo 22 apagado conserva el 21 | intacto\n"
        )


class TestRedAnillo23(_unittest.TestCase):
    """Falsadores del anillo 23: Gram orientado, Hodge y cotas exactas."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        modulos: int,
        descomposicion_mobius: bool = True,
        gram_ciclos: bool = True,
        espectro_gram: bool = False,
        congruencia_gram: bool = False,
        smith_gram: bool = False,
        gram_orientado: bool = False,
        hodge_ciclos: bool = False,
        cotas_espectrales_gram: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        acopladas = tuple(
            PerturbacionBidireccional(primera, segunda)
            for indice, primera in enumerate(perturbaciones)
            for segunda in perturbaciones[indice + 1 :]
        )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                dual_entero=False,
                perturbaciones_acopladas=acopladas,
                dual_cg=False,
                perturbaciones_capacidad_balance=(),
                dualidad_fuerte=False,
                descomposicion_mobius=descomposicion_mobius,
                dualidad_fuerte_rango2=False,
                rango_cg_minimal=False,
                descomposicion_brecha_cg=False,
                gram_ciclos=gram_ciclos,
                espectro_gram=espectro_gram,
                congruencia_gram=congruencia_gram,
                smith_gram=smith_gram,
                gram_orientado=gram_orientado,
                hodge_ciclos=hodge_ciclos,
                cotas_espectrales_gram=cotas_espectrales_gram,
            ),
        )

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo23", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p231a_el_gram_orientado_cuenta_bosques(self) -> None:
        # K4: la orientacion canonica `(min, max)` da
        # G~ = ((3,1,-1),(1,3,1),(-1,1,3)), det 16, frente al Gram no
        # orientado de determinante 20. La brecha 4 es la firma de la
        # orientacion.
        red = self._red(4, gram_orientado=True)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsInstance(descomposicion.gram_orientado, GramOrientado)
        orientado = descomposicion.gram_orientado
        assert orientado is not None
        self.assertEqual(
            orientado.matriz_incidencia,
            ((-1, 1, 0, -1, 0, 0), (-1, 0, 1, 0, -1, 0), (0, -1, 1, 0, 0, -1)),
        )
        self.assertEqual(
            orientado.matriz_gram, ((3, 1, -1), (1, 3, 1), (-1, 1, 3))
        )
        self.assertEqual(orientado.bosques_generadores, 16)
        self.assertEqual(orientado.determinante_no_orientado, 20)
        self.assertEqual(orientado.diferencia_det_paridad, 4)
        _sys.stderr.write(
            "MEDICION | P-231a | gram orientado cuenta bosques | tau 16\n"
        )

    def test_p231b_kirchhoff_contrasta_el_determinante(self) -> None:
        # El determinante del Gram orientado es el numero de bosques
        # generadores; el menor del laplaciano lo confirma sin ciclos.
        self.assertEqual(
            _bosques_generadores_por_kirchhoff(
                ((0, 1), (1, 2), (0, 2)), 3
            ),
            3,
        )
        self.assertEqual(
            _bosques_generadores_por_kirchhoff(
                ((0, 1), (1, 2), (0, 2), (1, 3), (2, 3)), 4
            ),
            8,
        )
        self.assertEqual(
            _bosques_generadores_por_kirchhoff(
                ((0, 1), (1, 2), (0, 2), (3, 4), (4, 5), (3, 5)), 6
            ),
            9,
        )
        self.assertEqual(
            _bosques_generadores_por_kirchhoff(
                ((0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3)), 4
            ),
            16,
        )
        self.assertEqual(
            _bosques_generadores_por_kirchhoff(((0, 1), (1, 2)), 3), 1
        )
        _sys.stderr.write(
            "MEDICION | P-231b | Kirchhoff contrasta el determinante | 3/8/9/16\n"
        )

    def test_p231c_smith_orientado_vs_no_orientado(self) -> None:
        # K4: el Gram orientado tiene Smith (1, 4, 4); el no orientado
        # (1, 2, 10). La incidencia B~_C tiene rango F_2 3 (sin deficit)
        # pero G~ mod 2 solo rango 1: dos unidades pares desaparecen.
        red = self._red(4, gram_orientado=True)
        orientado = red.descomposiciones_mobius[0].gram_orientado
        assert orientado is not None
        self.assertEqual(orientado.invariantes_smith, (1, 4, 4))
        self.assertEqual(orientado.rango_orientado_f2, 3)
        self.assertEqual(orientado.deficit_f2_orientado, 0)
        self.assertEqual(orientado.rango_gram_orientado_f2, 1)
        self.assertEqual(orientado.deficit_gram_orientado_f2, 2)
        self.assertEqual(orientado.valuacion_2_orientada, 4)
        self.assertEqual(
            _smith_normal_form(((3, 1, 1), (1, 3, 1), (1, 1, 3))),
            (1, 2, 10),
        )
        _sys.stderr.write(
            "MEDICION | P-231c | Smith orientado mide la torsion par | 1,4,4\n"
        )

    def test_p231d_las_banderas_publican_solo_su_lectura(self) -> None:
        # `gram_orientado` sola no inventa Hodge ni cotas; `hodge_ciclos`
        # sola no publica cotas; `cotas_espectrales_gram` exige Hodge.
        red = self._red(4, gram_orientado=True)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNotNone(descomposicion.gram_orientado)
        self.assertIsNone(descomposicion.hodge_ciclos)
        self.assertIsNone(descomposicion.cotas_espectrales_gram)
        red_hodge = self._red(4, gram_orientado=True, hodge_ciclos=True)
        descomposicion_hodge = red_hodge.descomposiciones_mobius[0]
        self.assertIsNotNone(descomposicion_hodge.hodge_ciclos)
        self.assertIsNone(descomposicion_hodge.cotas_espectrales_gram)
        red_cotas = self._red(
            4,
            gram_orientado=True,
            hodge_ciclos=True,
            cotas_espectrales_gram=True,
        )
        self.assertIsNotNone(
            red_cotas.descomposiciones_mobius[0].cotas_espectrales_gram
        )
        _sys.stderr.write(
            "MEDICION | P-231d | banderas aisladas no inventan campos | parcial\n"
        )

    def test_p231e_el_gram_orientado_refuta_entradas_invalidas(self) -> None:
        with self.assertRaises(ContratoViolado):
            _incidencia_orientada_de_ciclos(((0, 1, 0),), ((0, 1), (1, 2)), 1)
        with self.assertRaises(ContratoViolado):
            _incidencia_orientada_de_ciclos(((0, 1),), ((0, 1),), 1)
        with self.assertRaises(ContratoViolado):
            _gram_orientado(((1, 0), (0, 1)), ((1, 0), (0, 1)), ((0, 1),), 2, 1)
        with self.assertRaises(ContratoViolado):
            _adjunta_entera(((1, 2, 3), (4, 5, 6)))
        with self.assertRaises(ContratoViolado):
            _hodge_de_ciclos(((1, 0),), ((3,),), ((1,),), 3, 1)
        with self.assertRaises(ContratoViolado):
            _cotas_espectrales_de_gram(((3,),), ((1,),), 0)
        _sys.stderr.write(
            "MEDICION | P-231e | entradas invalidas refutadas | refuta\n"
        )

    def test_p231f_el_hodge_viaja_en_la_red(self) -> None:
        red = self._red(
            4,
            gram_orientado=True,
            hodge_ciclos=True,
            cotas_espectrales_gram=True,
        )
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsInstance(descomposicion.hodge_ciclos, HodgeCiclos)
        hodge = descomposicion.hodge_ciclos
        assert hodge is not None
        self.assertEqual(hodge.holonomia, (1, 1, 1))
        self.assertEqual(
            hodge.adjunta_gram,
            ((8, -4, 4), (-4, 8, -4), (4, -4, 8)),
        )
        self.assertEqual(
            hodge.flujo_armonico,
            (
                _Fraction(-1, 2),
                _Fraction(0),
                _Fraction(1, 2),
                _Fraction(-1, 2),
                _Fraction(0),
                _Fraction(-1, 2),
            ),
        )
        self.assertEqual(hodge.energia_hodge, _Fraction(1))
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        self.assertEqual(publicada["energia_hodge"], [1, 1])
        self.assertEqual(publicada["bosques_generadores"], 16)
        self.assertEqual(
            publicada["flujo_armonico_hodge"],
            [[-1, 2], [0, 1], [1, 2], [-1, 2], [0, 1], [-1, 2]],
        )
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-231f | Hodge viaja y revalida | energia 1\n"
        )

    def test_p231g_las_banderas_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        for bandera in (
            "gram_orientado",
            "hodge_ciclos",
            "cotas_espectrales_gram",
        ):
            with self.assertRaises(ContratoViolado):
                FlujoTipado(partidas=(partida,), **{bandera: True})
            dependencias = {
                "partidas": (partida,),
                "descomposicion_mobius": True,
                "gram_ciclos": True,
            }
            if bandera != "gram_orientado":
                dependencias["gram_orientado"] = True
            if bandera == "cotas_espectrales_gram":
                dependencias["hodge_ciclos"] = True
            dependencias[bandera] = "si"
            with self.assertRaises(ContratoViolado):
                FlujoTipado(**dependencias)
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                partidas=(partida,),
                descomposicion_mobius=True,
                gram_ciclos=True,
                hodge_ciclos=True,
            )
        FlujoTipado(
            partidas=(partida,),
            descomposicion_mobius=True,
            gram_ciclos=True,
            gram_orientado=True,
            hodge_ciclos=True,
            cotas_espectrales_gram=True,
        )
        _sys.stderr.write(
            "MEDICION | P-231g | banderas exigen su lectura previa | guarda\n"
        )

    def test_p231h_la_red_refuta_cada_campo_manipulado(self) -> None:
        datos = a_dict_red(
            self._red(
                4,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
            )
        )
        mutaciones = (
            ("bosques_generadores", 15),
            ("determinante_no_orientado_gram", 21),
            ("diferencia_det_paridad", 5),
            ("invariantes_smith_orientado", [1, 4, 5]),
            ("rango_orientado_f2", 2),
            ("deficit_f2_orientado", 1),
            ("rango_gram_orientado_f2", 2),
            ("deficit_gram_orientado_f2", 1),
            ("valuacion_2_orientada", 3),
            ("energia_hodge", [2, 1]),
            ("lambda_min_cota_gram", [3, 4]),
            ("lambda_max_cota_gram", 8),
            ("kappa_cota_gram", [27, 3]),
            ("polinomio_caracteristico_orientado", [1, -9, 24, -15]),
            ("matriz_gram_orientado", [[3, 1, 1], [1, 3, 1], [1, 1, 3]]),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-231h | cada campo orientado refuta su mutacion | 15\n"
        )

    def test_p231i_el_verificador_recomputa_el_anillo_23(self) -> None:
        red = self._red(
            4,
            gram_orientado=True,
            hodge_ciclos=True,
            cotas_espectrales_gram=True,
        )
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("bosques_generadores", 15),
            ("diferencia_det_paridad", 5),
            ("energia_hodge", [2, 1]),
            ("lambda_max_cota_gram", 8),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        sin_dependencia = _json.loads(_json.dumps(datos))
        sin_dependencia["flujo_tipado"]["hodge_ciclos"] = False
        with self.assertRaises(ValueError):
            plantilla.verificar_red(sin_dependencia, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-231i | verificador autonomo recomputa | refuta\n"
        )

    def test_p231j_sin_banderas_el_anillo_22_no_cambia(self) -> None:
        red = self._red(
            4,
            espectro_gram=True,
            congruencia_gram=True,
            smith_gram=True,
        )
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.gram_orientado)
        self.assertIsNone(descomposicion.hodge_ciclos)
        self.assertIsNone(descomposicion.cotas_espectrales_gram)
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        for campo in (
            "incidencia_orientada_ciclos",
            "matriz_gram_orientado",
            "bosques_generadores",
            "determinante_no_orientado_gram",
            "diferencia_det_paridad",
            "invariantes_smith_orientado",
            "rango_orientado_f2",
            "deficit_f2_orientado",
            "rango_gram_orientado_f2",
            "deficit_gram_orientado_f2",
            "valuacion_2_orientada",
            "holonomia_hodge",
            "adjunta_gram_orientado",
            "flujo_armonico_hodge",
            "energia_hodge",
            "lambda_min_cota_gram",
            "lambda_max_cota_gram",
            "kappa_cota_gram",
            "polinomio_caracteristico_orientado",
        ):
            self.assertNotIn(campo, publicada)
        self.assertEqual(publicada["determinante_gram"], 20)
        self.assertEqual(publicada["invariantes_smith_gram"], [1, 2, 10])
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-231j | anillo 23 apagado conserva el 22 | intacto\n"
        )


class TestRedAnillo24(_unittest.TestCase):
    """Falsadores del anillo 24: Hodge-Helmholtz, Foster y gauge."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        modulos: int = 4,
        hodge_helmholtz: bool = False,
        proyector_hodge_foster: bool = False,
        cotas_potencia_gram: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        acopladas = tuple(
            PerturbacionBidireccional(primera, segunda)
            for indice, primera in enumerate(perturbaciones)
            for segunda in perturbaciones[indice + 1 :]
        )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                perturbaciones_acopladas=acopladas,
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=hodge_helmholtz,
                proyector_hodge_foster=proyector_hodge_foster,
                cotas_potencia_gram=cotas_potencia_gram,
            ),
        )

    def _completa(self) -> "ReciboRed":
        return self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
        )

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo24", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p241a_la_incidencia_nodal_anula_los_ciclos(self) -> None:
        # El operador `D` pone -1 en el vertice menor y +1 en el mayor;
        # su producto con la incidencia orientada de ciclos es cero:
        # toda circulacion de ciclos es solenoidal (divergencia nodal nula).
        red = self._red(4, hodge_helmholtz=True)
        descomposicion = red.descomposiciones_mobius[0]
        helmholtz = descomposicion.hodge_helmholtz
        self.assertIsInstance(helmholtz, HodgeHelmholtz)
        assert helmholtz is not None
        self.assertEqual(
            helmholtz.incidencia_nodos,
            (
                (-1, -1, -1, 0, 0, 0),
                (1, 0, 0, -1, -1, 0),
                (0, 1, 0, 1, 0, -1),
                (0, 0, 1, 0, 1, 1),
            ),
        )
        orientado = descomposicion.gram_orientado
        assert orientado is not None
        for vertice in range(len(helmholtz.incidencia_nodos)):
            for ciclo in range(len(orientado.matriz_incidencia)):
                producto = sum(
                    helmholtz.incidencia_nodos[vertice][columna]
                    * orientado.matriz_incidencia[ciclo][columna]
                    for columna in range(len(helmholtz.flujo_interfaz))
                )
                self.assertEqual(producto, 0)
        self.assertEqual(
            _incidencia_nodo_arista(((0, 1), (1, 2)), 3),
            ((-1, 0), (1, -1), (0, 1)),
        )
        _sys.stderr.write(
            "MEDICION | P-241a | incidencia nodal anula ciclos | D B~^T 0\n"
        )

    def test_p241b_hodge_helmholtz_separa_el_flujo(self) -> None:
        # Sobre K4 el flujo canonico f = (1,...,1) se parte en un ciclo
        # de energia 1 y un gradiente de energia 5; Pitagoras 6 = 5 + 1 y
        # la razon de frustracion ciclica es 1/6.
        red = self._red(4, hodge_helmholtz=True)
        helmholtz = red.descomposiciones_mobius[0].hodge_helmholtz
        assert helmholtz is not None
        self.assertEqual(helmholtz.flujo_interfaz, (1, 1, 1, 1, 1, 1))
        self.assertEqual(
            helmholtz.flujo_ciclico,
            (
                _Fraction(1, 2),
                _Fraction(0),
                _Fraction(-1, 2),
                _Fraction(1, 2),
                _Fraction(0),
                _Fraction(1, 2),
            ),
        )
        self.assertEqual(
            helmholtz.flujo_gradiente,
            (
                _Fraction(1, 2),
                _Fraction(1),
                _Fraction(3, 2),
                _Fraction(1, 2),
                _Fraction(1),
                _Fraction(1, 2),
            ),
        )
        for columna in range(6):
            self.assertEqual(
                helmholtz.flujo_ciclico[columna]
                + helmholtz.flujo_gradiente[columna],
                _Fraction(1),
            )
        self.assertEqual(helmholtz.energia_total, 6)
        self.assertEqual(helmholtz.energia_gradiente, _Fraction(5))
        self.assertEqual(helmholtz.energia_ciclica, _Fraction(1))
        self.assertEqual(helmholtz.razon_frustracion_ciclica, _Fraction(1, 6))
        self.assertTrue(helmholtz.conservacion_nodal)
        self.assertTrue(helmholtz.holonomia_nula_gradiente)
        self.assertTrue(helmholtz.ortogonalidad_hodge)
        self.assertTrue(helmholtz.pitagoras_discreto)
        _sys.stderr.write(
            "MEDICION | P-241b | Hodge-Helmholtz separa f | 6 = 5 + 1\n"
        )

    def test_p241c_el_proyector_cumple_la_ley_de_foster(self) -> None:
        # Pi_C^2 = tau Pi_C, Pi_grad = tau I - Pi_C, trazas tau b_1 = 48 y
        # tau(|V|-c) = 48, y cada resistencia efectiva de K4 vale 1/2 con
        # suma 3 = |V| - c.
        red = self._red(
            4, hodge_helmholtz=True, proyector_hodge_foster=True
        )
        proyector = red.descomposiciones_mobius[0].proyector_hodge_foster
        self.assertIsInstance(proyector, ProyectorHodgeFoster)
        assert proyector is not None
        self.assertEqual(proyector.tau, 16)
        self.assertEqual(
            proyector.proyector_ciclico,
            (
                (8, -4, -4, 4, 4, 0),
                (-4, 8, -4, -4, 0, 4),
                (-4, -4, 8, 0, -4, -4),
                (4, -4, 0, 8, -4, 4),
                (4, 0, -4, -4, 8, -4),
                (0, 4, -4, 4, -4, 8),
            ),
        )
        self.assertEqual(
            proyector.proyector_gradiente,
            (
                (8, 4, 4, -4, -4, 0),
                (4, 8, 4, 4, 0, -4),
                (4, 4, 8, 0, 4, 4),
                (-4, 4, 0, 8, 4, -4),
                (-4, 0, 4, 4, 8, 4),
                (0, -4, 4, -4, 4, 8),
            ),
        )
        self.assertTrue(proyector.idempotencia_ciclica)
        self.assertTrue(proyector.idempotencia_gradiente)
        self.assertTrue(proyector.ortogonalidad_proyectores)
        self.assertEqual(proyector.traza_ciclica, 48)
        self.assertEqual(proyector.traza_ciclica_esperada, 48)
        self.assertEqual(proyector.traza_gradiente, 48)
        self.assertEqual(proyector.traza_gradiente_esperada, 48)
        self.assertEqual(
            proyector.resistencias_efectivas,
            tuple(_Fraction(1, 2) for _ in range(6)),
        )
        self.assertEqual(proyector.suma_resistencias, _Fraction(3))
        self.assertEqual(proyector.suma_resistencias_esperada, 3)
        self.assertTrue(proyector.ley_foster)
        _sys.stderr.write(
            "MEDICION | P-241c | Foster cierra sumas | 6 x 1/2 = 3\n"
        )

    def test_p241d_las_banderas_del_anillo_24_cascada(self) -> None:
        # `hodge_helmholtz` sola no inventa proyector ni potencias; el
        # proyector exige Helmholtz y las potencias exigen el proyector.
        red = self._red(4, hodge_helmholtz=True)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNotNone(descomposicion.hodge_helmholtz)
        self.assertIsNone(descomposicion.proyector_hodge_foster)
        self.assertIsNone(descomposicion.cotas_potencia_gram)
        red_proyector = self._red(
            4, hodge_helmholtz=True, proyector_hodge_foster=True
        )
        descomposicion_proyector = red_proyector.descomposiciones_mobius[0]
        self.assertIsNotNone(descomposicion_proyector.proyector_hodge_foster)
        self.assertIsNone(descomposicion_proyector.cotas_potencia_gram)
        red_completa = self._completa()
        self.assertIsNotNone(
            red_completa.descomposiciones_mobius[0].cotas_potencia_gram
        )
        _sys.stderr.write(
            "MEDICION | P-241d | banderas 24 en cascada | parcial\n"
        )

    def test_p241e_las_ayudas_del_anillo_24_refutan(self) -> None:
        with self.assertRaises(ContratoViolado):
            _incidencia_nodo_arista(((0, 0),), 2)
        with self.assertRaises(ContratoViolado):
            _incidencia_nodo_arista(((0, 2),), 2)
        with self.assertRaises(ContratoViolado):
            _techo_raiz_entera(-1)
        with self.assertRaises(ContratoViolado):
            _hodge_helmholtz(((-1,), (1,)), ((1, 0),), ((1,),), ((1,),), 1, 2, 2)
        with self.assertRaises(ContratoViolado):
            _proyector_hodge_foster((), (), (), 0, 1, 2, 1)
        with self.assertRaises(ContratoViolado):
            _cotas_potencia_gram((), ((3,),), ((1,),), 3, None, _Fraction(1), 3)
        self.assertEqual(_techo_raiz_entera(0), 0)
        self.assertEqual(_techo_raiz_entera(1), 1)
        self.assertEqual(_techo_raiz_entera(2), 2)
        self.assertEqual(_techo_raiz_entera(9), 3)
        self.assertEqual(_techo_raiz_entera(10), 4)
        self.assertEqual(_matriz_unimodular_de_gauge(0), ())
        self.assertEqual(_matriz_unimodular_de_gauge(1), ((-1,),))
        for tamano in (2, 3, 5):
            gauge = _matriz_unimodular_de_gauge(tamano)
            self.assertIn(_determinante_entero(gauge), (-1, 1))
        _sys.stderr.write(
            "MEDICION | P-241e | ayudas 24 refutan entradas invalidas | refuta\n"
        )
    def test_p241f_el_anillo_24_viaja_en_la_red(self) -> None:
        red = self._completa()
        descomposicion = red.descomposiciones_mobius[0]
        potencias = descomposicion.cotas_potencia_gram
        self.assertIsInstance(potencias, CotasPotenciaGram)
        assert potencias is not None
        self.assertEqual(potencias.matriz_gauge, ((1, 1, 0), (0, 1, 0), (0, 0, 1)))
        self.assertTrue(potencias.proyector_ciclico_invariante)
        self.assertTrue(potencias.resistencias_invariantes)
        self.assertEqual(potencias.traza_gram_cuadrado, 33)
        self.assertEqual(potencias.traza_adjunta_cuadrado, 288)
        self.assertEqual(potencias.raiz_techo_gram, 6)
        self.assertEqual(potencias.raiz_techo_adjunta, 17)
        self.assertEqual(potencias.lambda_min_cuad, _Fraction(16, 17))
        self.assertEqual(potencias.lambda_max_cuad, 6)
        self.assertEqual(potencias.kappa_cuad, _Fraction(51, 8))
        self.assertTrue(potencias.signo_bajo_positivo)
        self.assertTrue(potencias.signo_alto_positivo)
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        self.assertEqual(publicada["tau_proyector"], 16)
        self.assertEqual(publicada["energia_total_helmholtz"], 6)
        self.assertEqual(publicada["energia_ciclica_helmholtz"], [1, 1])
        self.assertEqual(publicada["razon_frustracion_ciclica"], [1, 6])
        self.assertEqual(publicada["lambda_min_cuad"], [16, 17])
        self.assertEqual(publicada["lambda_max_cuad"], 6)
        self.assertEqual(publicada["kappa_cuad"], [51, 8])
        self.assertEqual(
            publicada["resistencias_efectivas"],
            [[1, 2], [1, 2], [1, 2], [1, 2], [1, 2], [1, 2]],
        )
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-241f | anillo 24 viaja y revalida | cuad 16/17 a 6\n"
        )

    def test_p241g_las_banderas_24_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        base = {
            "partidas": (partida,),
            "descomposicion_mobius": True,
            "gram_ciclos": True,
            "gram_orientado": True,
            "hodge_ciclos": True,
            "cotas_espectrales_gram": True,
        }
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **{**base, "cotas_espectrales_gram": False},
                hodge_helmholtz=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **{**base, "hodge_helmholtz": False},
                proyector_hodge_foster=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **{**base, "proyector_hodge_foster": False},
                cotas_potencia_gram=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **{**base, "cotas_espectrales_gram": False},
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **{**base, "hodge_helmholtz": False},
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
            )
        FlujoTipado(
            **base,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
        )
        _sys.stderr.write(
            "MEDICION | P-241g | banderas 24 exigen su lectura previa | guarda\n"
        )

    def test_p241h_la_red_refuta_cada_campo_del_anillo_24(self) -> None:
        datos = a_dict_red(self._completa())
        mutaciones = (
            ("incidencia_nodos_helmholtz", [[1, 0, 0, 0, 0, 0], [0, 1, 0, 0, 0, 0], [0, 0, 1, 0, 0, 0], [0, 0, 0, 1, 0, 0]]),
            ("flujo_interfaz_helmholtz", [0, 0, 0, 0, 0, 0]),
            ("flujo_ciclico_helmholtz", [[0, 1], [0, 1], [0, 1], [0, 1], [0, 1], [0, 1]]),
            ("flujo_gradiente_helmholtz", [[1, 1], [1, 1], [1, 1], [1, 1], [1, 1], [1, 1]]),
            ("energia_total_helmholtz", 5),
            ("energia_gradiente_helmholtz", [4, 1]),
            ("energia_ciclica_helmholtz", [2, 1]),
            ("razon_frustracion_ciclica", [1, 3]),
            ("conservacion_nodal_helmholtz", False),
            ("holonomia_nula_gradiente", False),
            ("ortogonalidad_hodge", False),
            ("pitagoras_discreto", False),
            ("proyector_ciclico", [[0] * 6 for _ in range(6)]),
            ("proyector_gradiente", [[0] * 6 for _ in range(6)]),
            ("tau_proyector", 15),
            ("idempotencia_ciclica", False),
            ("idempotencia_gradiente", False),
            ("ortogonalidad_proyectores", False),
            ("traza_ciclica", 47),
            ("traza_gradiente", 47),
            ("traza_ciclica_esperada", 47),
            ("traza_gradiente_esperada", 47),
            ("resistencias_efectivas", [[1, 3] for _ in range(6)]),
            ("suma_resistencias", [2, 1]),
            ("suma_resistencias_esperada", 2),
            ("ley_foster", False),
            ("matriz_gauge", [[1, 0, 0], [0, 1, 0], [0, 0, 1]]),
            ("proyector_ciclico_invariante", False),
            ("resistencias_invariantes", False),
            ("traza_gram_cuadrado", 32),
            ("traza_adjunta_cuadrado", 287),
            ("raiz_techo_gram", 5),
            ("raiz_techo_adjunta", 16),
            ("lambda_min_cuad", [1, 1]),
            ("lambda_max_cuad", 5),
            ("kappa_cuad", [50, 8]),
            ("signo_bajo_positivo", False),
            ("signo_alto_positivo", False),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-241h | cada campo del anillo 24 refuta | 38\n"
        )

    def test_p241i_el_verificador_recomputa_el_anillo_24(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("energia_total_helmholtz", 5),
            ("tau_proyector", 15),
            ("ley_foster", False),
            ("lambda_min_cuad", [1, 1]),
            ("matriz_gauge", [[1, 0, 0], [0, 1, 0], [0, 0, 1]]),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        sin_dependencia = _json.loads(_json.dumps(datos))
        sin_dependencia["flujo_tipado"]["proyector_hodge_foster"] = False
        with self.assertRaises(ValueError):
            plantilla.verificar_red(sin_dependencia, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-241i | verificador autonomo recomputa el 24 | refuta\n"
        )

    def test_p241j_sin_banderas_el_anillo_23_no_cambia(self) -> None:
        red = self._red(4)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.hodge_helmholtz)
        self.assertIsNone(descomposicion.proyector_hodge_foster)
        self.assertIsNone(descomposicion.cotas_potencia_gram)
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        for campo in (
            "incidencia_nodos_helmholtz",
            "flujo_interfaz_helmholtz",
            "flujo_ciclico_helmholtz",
            "flujo_gradiente_helmholtz",
            "energia_total_helmholtz",
            "energia_gradiente_helmholtz",
            "energia_ciclica_helmholtz",
            "razon_frustracion_ciclica",
            "conservacion_nodal_helmholtz",
            "holonomia_nula_gradiente",
            "ortogonalidad_hodge",
            "pitagoras_discreto",
            "proyector_ciclico",
            "proyector_gradiente",
            "tau_proyector",
            "idempotencia_ciclica",
            "idempotencia_gradiente",
            "ortogonalidad_proyectores",
            "traza_ciclica",
            "traza_gradiente",
            "traza_ciclica_esperada",
            "traza_gradiente_esperada",
            "resistencias_efectivas",
            "suma_resistencias",
            "suma_resistencias_esperada",
            "ley_foster",
            "matriz_gauge",
            "proyector_ciclico_invariante",
            "resistencias_invariantes",
            "traza_gram_cuadrado",
            "traza_adjunta_cuadrado",
            "raiz_techo_gram",
            "raiz_techo_adjunta",
            "lambda_min_cuad",
            "lambda_max_cuad",
            "kappa_cuad",
            "signo_bajo_positivo",
            "signo_alto_positivo",
        ):
            self.assertNotIn(campo, publicada)
        self.assertEqual(
            red.digest(),
            "8849a80a715b63aa82dde7d9d7277902088a2e556c457006232e68219914adae",
        )
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-241j | anillo 24 apagado conserva el 23 | intacto\n"
        )


class TestRedAnillo25(_unittest.TestCase):
    """Falsadores del anillo 25: laplaciano nodal, cirugia y dualidad."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        modulos: int = 4,
        hodge_helmholtz: bool = False,
        proyector_hodge_foster: bool = False,
        cotas_potencia_gram: bool = False,
        laplaciano_foster_global: bool = False,
        cirugia_kirchhoff: bool = False,
        dualidad_matrix_tree: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        acopladas = tuple(
            PerturbacionBidireccional(primera, segunda)
            for indice, primera in enumerate(perturbaciones)
            for segunda in perturbaciones[indice + 1 :]
        )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                perturbaciones_acopladas=acopladas,
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=hodge_helmholtz,
                proyector_hodge_foster=proyector_hodge_foster,
                cotas_potencia_gram=cotas_potencia_gram,
                laplaciano_foster_global=laplaciano_foster_global,
                cirugia_kirchhoff=cirugia_kirchhoff,
                dualidad_matrix_tree=dualidad_matrix_tree,
            ),
        )

    def _completa(self) -> "ReciboRed":
        return self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
        )

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo25", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p251a_el_laplaciano_nodal_y_su_pseudoinversa(self) -> None:
        # Sobre K4, `L = D D^T = 4 I - J`; su pseudoinversa de Moore-Penrose
        # vale `(1/4) I - (1/16) J`, con diagonal 3/16 y fuera -1/16. Se
        # verifican las dos identidades de Penrose, la simetria y las filas
        # nulas.
        red = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
        )
        laplaciano = red.descomposiciones_mobius[0].laplaciano_foster_global
        self.assertIsInstance(laplaciano, LaplacianoFosterGlobal)
        assert laplaciano is not None
        self.assertEqual(
            laplaciano.laplaciano_nodos,
            (
                (3, -1, -1, -1),
                (-1, 3, -1, -1),
                (-1, -1, 3, -1),
                (-1, -1, -1, 3),
            ),
        )
        pseudo = laplaciano.pseudoinversa_laplaciana
        for i in range(4):
            for j in range(4):
                valor = _Fraction(3, 16) if i == j else _Fraction(-1, 16)
                self.assertEqual(pseudo[i][j], valor)
        self.assertEqual(
            _incidencia_nodo_arista(
                ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)), 4
            ),
            (
                (-1, -1, -1, 0, 0, 0),
                (1, 0, 0, -1, -1, 0),
                (0, 1, 0, 1, 0, -1),
                (0, 0, 1, 0, 1, 1),
            ),
        )
        self.assertTrue(laplaciano.pseudoinversa_valida)
        self.assertTrue(laplaciano.simetria_pseudoinversa)
        self.assertTrue(laplaciano.filas_nulas_pseudoinversa)
        self.assertEqual(
            _pseudoinversa_laplaciana(
                ((3, -1, -1, -1), (-1, 3, -1, -1), (-1, -1, 3, -1), (-1, -1, -1, 3)),
                ((0, 1, 2, 3),),
            ),
            [[_Fraction(3, 16) if i == j else _Fraction(-1, 16) for j in range(4)] for i in range(4)],
        )
        _sys.stderr.write(
            "MEDICION | P-251a | pseudoinversa de K4 | 3/16 y -1/16\n"
        )

    def test_p251b_el_potencial_reconstruye_el_gradiente(self) -> None:
        # `phi = L^+ (D f)` con `f = (1,...,1)` da (-3/4,-1/4,1/4,3/4) y
        # `D^T phi` reproduce exactamente el gradiente del anillo 24a.
        red = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
        )
        laplaciano = red.descomposiciones_mobius[0].laplaciano_foster_global
        assert laplaciano is not None
        self.assertEqual(laplaciano.divergencia_nodal, (-3, -1, 1, 3))
        self.assertEqual(
            laplaciano.potencial_armonico,
            (_Fraction(-3, 4), _Fraction(-1, 4), _Fraction(1, 4), _Fraction(3, 4)),
        )
        self.assertEqual(
            laplaciano.flujo_gradiente_reconstruido,
            (
                _Fraction(1, 2),
                _Fraction(1),
                _Fraction(3, 2),
                _Fraction(1, 2),
                _Fraction(1),
                _Fraction(1, 2),
            ),
        )
        helmholtz = red.descomposiciones_mobius[0].hodge_helmholtz
        assert helmholtz is not None
        self.assertEqual(
            laplaciano.flujo_gradiente_reconstruido,
            helmholtz.flujo_gradiente,
        )
        self.assertTrue(laplaciano.potencial_reconstruye_gradiente)
        _sys.stderr.write(
            "MEDICION | P-251b | potencial armonico reconstruye gradiente | exacto\n"
        )

    def test_p251c_la_resistencia_nodal_y_kirchhoff(self) -> None:
        # La matriz de resistencia nodal de K4 tiene ceros en la diagonal y
        # 1/2 fuera; cumple la desigualdad triangular, coincide con `R_eff`
        # en las aristas y `Kf = 3 = 4 tr(L^+)`.
        red = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
        )
        laplaciano = red.descomposiciones_mobius[0].laplaciano_foster_global
        assert laplaciano is not None
        for i in range(4):
            for j in range(4):
                valor = _Fraction(0) if i == j else _Fraction(1, 2)
                self.assertEqual(laplaciano.matriz_resistencia_nodal[i][j], valor)
        self.assertTrue(laplaciano.desigualdad_triangular)
        self.assertTrue(laplaciano.identidad_arista)
        self.assertEqual(laplaciano.kirchhoff_por_componente, (_Fraction(3),))
        self.assertEqual(
            laplaciano.kirchhoff_esperado_por_componente, (_Fraction(3),)
        )
        self.assertEqual(laplaciano.indice_kirchhoff, _Fraction(3))
        self.assertTrue(laplaciano.indice_kirchhoff_cerrado)
        _sys.stderr.write(
            "MEDICION | P-251c | resistencia nodal y Kirchhoff | Kf 3\n"
        )

    def test_p251d_la_cirugia_de_borrado_contraccion(self) -> None:
        # En K4 cada arista da 16 = 8 + 8 y `tau/e = tau R_eff = 8`; en K3
        # da 3 = 1 + 2; un puente da 1 = 0 + 1. Las aristas de K4 no son
        # puentes; las de un camino si.
        red = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
        )
        cirugia = red.descomposiciones_mobius[0].cirugia_kirchhoff
        self.assertIsInstance(cirugia, CirugiaKirchhoff)
        assert cirugia is not None
        self.assertEqual(cirugia.bosques_totales, 16)
        self.assertEqual(cirugia.bosques_por_componente, (16,))
        self.assertEqual(cirugia.tau_borrada, (8, 8, 8, 8, 8, 8))
        self.assertEqual(cirugia.tau_contraida, (8, 8, 8, 8, 8, 8))
        self.assertEqual(cirugia.es_puente, (False,) * 6)
        self.assertEqual(
            cirugia.resistencias_efectivas,
            tuple(_Fraction(1, 2) for _ in range(6)),
        )
        self.assertTrue(cirugia.cirugia_cierra)
        self.assertTrue(cirugia.identidad_resistencia)
        triangulo = self._red(
            3,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
        ).descomposiciones_mobius[0].cirugia_kirchhoff
        assert triangulo is not None
        self.assertEqual(triangulo.bosques_totales, 3)
        self.assertEqual(triangulo.tau_borrada, (1, 1, 1))
        self.assertEqual(triangulo.tau_contraida, (2, 2, 2))
        self.assertEqual(
            triangulo.resistencias_efectivas,
            tuple(_Fraction(2, 3) for _ in range(3)),
        )
        self.assertEqual(_conteo_de_arboles_conexo(((0, 1), (1, 2)), 3), 1)
        self.assertEqual(_conteo_de_arboles_conexo(((1, 2),), 3), 0)
        self.assertEqual(
            _conteo_de_arboles_conexo(((0, 1), (0, 2), (1, 2)), 3), 3
        )
        self.assertEqual(
            _contraer_arista(((0, 1), (0, 2), (1, 2)), (0, 1), 3),
            (((0, 1), (0, 1)), 2),
        )
        _sys.stderr.write(
            "MEDICION | P-251d | borrado-contraccion | 16 = 8 + 8 y 3 = 1 + 2\n"
        )

    def test_p251e_los_cofactores_nodales_son_uniformes(self) -> None:
        # Todo cofactor del laplaciano nodal de K4 vale 16 = det(G~); en K3
        # vale 3 = det(G~). Ambos hechos se comprueban en enteros puros.
        red = self._completa()
        dualidad = red.descomposiciones_mobius[0].dualidad_matrix_tree
        self.assertIsInstance(dualidad, DualidadMatrixTree)
        assert dualidad is not None
        self.assertEqual(dualidad.componentes, (4,))
        self.assertEqual(dualidad.cofactores, ((16, 16, 16, 16),))
        self.assertEqual(dualidad.determinantes_gram, (16,))
        self.assertTrue(dualidad.cofactores_uniformes)
        self.assertTrue(dualidad.equivalencia_nodal_ciclica)
        triangulo = self._red(
            3,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
        ).descomposiciones_mobius[0].dualidad_matrix_tree
        assert triangulo is not None
        self.assertEqual(triangulo.cofactores, ((3, 3, 3),))
        self.assertEqual(triangulo.determinantes_gram, (3,))
        self.assertTrue(triangulo.cofactores_uniformes)
        _sys.stderr.write(
            "MEDICION | P-251e | cofactores nodales uniformes | 16 y 3\n"
        )

    def test_p251f_las_banderas_del_anillo_25_cascada(self) -> None:
        # El laplaciano no inventa cirugia ni dualidad; la cirugia no
        # inventa dualidad; la cadena completa publica los tres.
        solo_laplaciano = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
        ).descomposiciones_mobius[0]
        self.assertIsNotNone(solo_laplaciano.laplaciano_foster_global)
        self.assertIsNone(solo_laplaciano.cirugia_kirchhoff)
        self.assertIsNone(solo_laplaciano.dualidad_matrix_tree)
        con_cirugia = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
        ).descomposiciones_mobius[0]
        self.assertIsNotNone(con_cirugia.cirugia_kirchhoff)
        self.assertIsNone(con_cirugia.dualidad_matrix_tree)
        completa = self._completa().descomposiciones_mobius[0]
        self.assertIsNotNone(completa.laplaciano_foster_global)
        self.assertIsNotNone(completa.cirugia_kirchhoff)
        self.assertIsNotNone(completa.dualidad_matrix_tree)
        _sys.stderr.write(
            "MEDICION | P-251f | banderas 25 en cascada | parcial\n"
        )

    def test_p251g_las_banderas_25_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        base = {
            "partidas": (partida,),
            "descomposicion_mobius": True,
            "gram_ciclos": True,
            "gram_orientado": True,
            "hodge_ciclos": True,
            "cotas_espectrales_gram": True,
            "hodge_helmholtz": True,
            "proyector_hodge_foster": True,
        }
        with self.assertRaises(ContratoViolado):
            FlujoTipado(**base, laplaciano_foster_global=True)
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                cotas_potencia_gram=True,
                cirugia_kirchhoff=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                cotas_potencia_gram=True,
                dualidad_matrix_tree=True,
            )
        FlujoTipado(
            **base,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
        )
        _sys.stderr.write(
            "MEDICION | P-251g | banderas 25 exigen su lectura previa | guarda\n"
        )

    def test_p251h_la_red_refuta_cada_campo_del_anillo_25(self) -> None:
        datos = a_dict_red(self._completa())
        mutaciones = (
            ("laplaciano_nodos", [[0] * 4 for _ in range(4)]),
            ("pseudoinversa_laplaciana", [[[0, 1] for _ in range(4)] for _ in range(4)]),
            ("divergencia_nodal", [0, 0, 0, 0]),
            ("potencial_armonico", [[0, 1] for _ in range(4)]),
            ("flujo_gradiente_reconstruido", [[0, 1] for _ in range(6)]),
            ("matriz_resistencia_nodal", [[[0, 1] for _ in range(4)] for _ in range(4)]),
            ("kirchhoff_por_componente", [[2, 1]]),
            ("kirchhoff_esperado_por_componente", [[2, 1]]),
            ("indice_kirchhoff", [2, 1]),
            ("pseudoinversa_valida", False),
            ("simetria_pseudoinversa", False),
            ("filas_nulas_pseudoinversa", False),
            ("potencial_reconstruye_gradiente", False),
            ("desigualdad_triangular", False),
            ("identidad_arista", False),
            ("indice_kirchhoff_cerrado", False),
            ("aristas_cirugia", [[0, 1]]),
            ("bosques_totales", 15),
            ("bosques_por_componente", [15]),
            ("tau_borrada", [7, 8, 8, 8, 8, 8]),
            ("tau_contraida", [9, 8, 8, 8, 8, 8]),
            ("es_puente", [True] * 6),
            ("resistencias_efectivas_cirugia", [[1, 3] for _ in range(6)]),
            ("cirugia_cierra", False),
            ("identidad_resistencia", False),
            ("componentes_dualidad", [3]),
            ("cofactores_nodales", [[15, 16, 16, 16]]),
            ("determinantes_gram_dualidad", [15]),
            ("cofactores_uniformes", False),
            ("equivalencia_nodal_ciclica", False),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), self._completa().digest())
        _sys.stderr.write(
            "MEDICION | P-251h | cada campo del anillo 25 refuta | 30\n"
        )

    def test_p251i_el_verificador_recomputa_el_anillo_25(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("indice_kirchhoff", [2, 1]),
            ("tau_borrada", [7, 8, 8, 8, 8, 8]),
            ("cofactores_nodales", [[15, 16, 16, 16]]),
            ("pseudoinversa_valida", False),
            ("cirugia_cierra", False),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        alterado = _json.loads(_json.dumps(datos))
        alterado["descomposiciones_mobius"][0]["pseudoinversa_laplaciana"][0][0] = [4, 16]
        with self.assertRaises(ValueError):
            plantilla.verificar_red(alterado, self._procedencia(red))
        sin_dependencia = _json.loads(_json.dumps(datos))
        sin_dependencia["flujo_tipado"]["cirugia_kirchhoff"] = False
        with self.assertRaises(ValueError):
            plantilla.verificar_red(sin_dependencia, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-251i | verificador autonomo recomputa el 25 | refuta\n"
        )

    def test_p251j_sin_banderas_el_anillo_24_no_cambia(self) -> None:
        red = self._red(4)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.laplaciano_foster_global)
        self.assertIsNone(descomposicion.cirugia_kirchhoff)
        self.assertIsNone(descomposicion.dualidad_matrix_tree)
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        for campo in (
            "laplaciano_nodos",
            "pseudoinversa_laplaciana",
            "divergencia_nodal",
            "potencial_armonico",
            "flujo_gradiente_reconstruido",
            "matriz_resistencia_nodal",
            "kirchhoff_por_componente",
            "kirchhoff_esperado_por_componente",
            "indice_kirchhoff",
            "pseudoinversa_valida",
            "simetria_pseudoinversa",
            "filas_nulas_pseudoinversa",
            "potencial_reconstruye_gradiente",
            "desigualdad_triangular",
            "identidad_arista",
            "indice_kirchhoff_cerrado",
            "aristas_cirugia",
            "bosques_totales",
            "bosques_por_componente",
            "tau_borrada",
            "tau_contraida",
            "es_puente",
            "resistencias_efectivas_cirugia",
            "cirugia_cierra",
            "identidad_resistencia",
            "componentes_dualidad",
            "cofactores_nodales",
            "determinantes_gram_dualidad",
            "cofactores_uniformes",
            "equivalencia_nodal_ciclica",
        ):
            self.assertNotIn(campo, publicada)
        self.assertEqual(
            red.digest(),
            "8849a80a715b63aa82dde7d9d7277902088a2e556c457006232e68219914adae",
        )
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        completa = a_dict_red(self._completa())["descomposiciones_mobius"][0]
        self.assertEqual(completa["lambda_min_cuad"], [16, 17])
        self.assertEqual(completa["lambda_max_cuad"], 6)
        self.assertEqual(completa["kappa_cuad"], [51, 8])
        _sys.stderr.write(
            "MEDICION | P-251j | anillo 25 apagado conserva el 24 | intacto\n"
        )


class TestRedAnillo26(_unittest.TestCase):
    """Falsadores del anillo 26: zeta espectral, Ihara-Bass y Ricci-Forman."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        modulos: int = 4,
        hodge_helmholtz: bool = False,
        proyector_hodge_foster: bool = False,
        cotas_potencia_gram: bool = False,
        laplaciano_foster_global: bool = False,
        cirugia_kirchhoff: bool = False,
        dualidad_matrix_tree: bool = False,
        zeta_espectral_laplaciano: bool = False,
        zeta_ihara_bass: bool = False,
        curvatura_ricci_forman: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        acopladas = tuple(
            PerturbacionBidireccional(primera, segunda)
            for indice, primera in enumerate(perturbaciones)
            for segunda in perturbaciones[indice + 1 :]
        )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                perturbaciones_acopladas=acopladas,
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=hodge_helmholtz,
                proyector_hodge_foster=proyector_hodge_foster,
                cotas_potencia_gram=cotas_potencia_gram,
                laplaciano_foster_global=laplaciano_foster_global,
                cirugia_kirchhoff=cirugia_kirchhoff,
                dualidad_matrix_tree=dualidad_matrix_tree,
                zeta_espectral_laplaciano=zeta_espectral_laplaciano,
                zeta_ihara_bass=zeta_ihara_bass,
                curvatura_ricci_forman=curvatura_ricci_forman,
            ),
        )

    def _completa(self) -> "ReciboRed":
        return self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
            zeta_ihara_bass=True,
            curvatura_ricci_forman=True,
        )

    def _espectral(self, aristas, n: int) -> ZetaEspectralLaplaciano:
        componentes = _componentes_del_nervio(aristas, n)
        incidencia = _incidencia_nodo_arista(aristas, n)
        laplaciano = [
            [
                sum(
                    incidencia[i][arista] * incidencia[j][arista]
                    for arista in range(len(aristas))
                )
                for j in range(n)
            ]
            for i in range(n)
        ]
        pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
        determinantes = tuple(
            _conteo_de_arboles_conexo(aristas, n) for _ in componentes
        )
        return _zeta_espectral_laplaciano(
            laplaciano,
            pseudo,
            aristas,
            componentes,
            determinantes,
        )

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo26", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p261a_la_zeta_espectral_del_laplaciano(self) -> None:
        # Sobre K4, `zeta(0) = 3`, los momentos son 12, 48 y 192, la parte
        # polar vale 3/4 y `det*(L) = 64 = 4 * 16`.
        red = self._completa()
        zeta = red.descomposiciones_mobius[0].zeta_espectral_laplaciano
        self.assertIsInstance(zeta, ZetaEspectralLaplaciano)
        assert zeta is not None
        self.assertEqual(zeta.componentes, (4,))
        self.assertEqual(zeta.zeta_cero, 3)
        self.assertEqual(zeta.momentos, (12, 48, 192))
        self.assertEqual(zeta.traza_pseudoinversa, _Fraction(3, 4))
        self.assertEqual(zeta.determinante_regularizado, 64)
        self.assertEqual(zeta.producto_arboles, 64)
        self.assertEqual(zeta.indice_kirchhoff, _Fraction(3))
        self.assertTrue(zeta.momento_uno_cierra)
        self.assertTrue(zeta.momento_dos_cierra)
        self.assertTrue(zeta.determinante_cierra)
        self.assertTrue(zeta.polar_cierra)
        _sys.stderr.write(
            "MEDICION | P-261a | zeta espectral de K4 | 12, 48, 192 y 64\n"
        )

    def test_p261b_la_zeta_espectral_en_un_arbol_y_un_enlace(self) -> None:
        # En el camino P3 el laplaciano tiene traza 4, `tr(L^2) = 10`,
        # `tr(L^3) = 28`, la parte polar 4/3 y `det* = 3`; en un unico
        # enlace valen 2, 4, 8, 1/2 y 2.
        camino = self._espectral(((0, 1), (1, 2)), 3)
        self.assertEqual(camino.componentes, (3,))
        self.assertEqual(camino.zeta_cero, 2)
        self.assertEqual(camino.momentos, (4, 10, 28))
        self.assertEqual(camino.traza_pseudoinversa, _Fraction(4, 3))
        self.assertEqual(camino.determinante_regularizado, 3)
        self.assertEqual(camino.producto_arboles, 3)
        self.assertEqual(camino.indice_kirchhoff, _Fraction(4))
        self.assertTrue(camino.determinante_cierra)
        self.assertTrue(camino.polar_cierra)
        enlace = self._espectral(((0, 1),), 2)
        self.assertEqual(enlace.zeta_cero, 1)
        self.assertEqual(enlace.momentos, (2, 4, 8))
        self.assertEqual(enlace.traza_pseudoinversa, _Fraction(1, 2))
        self.assertEqual(enlace.determinante_regularizado, 2)
        self.assertEqual(enlace.producto_arboles, 2)
        self.assertEqual(enlace.indice_kirchhoff, _Fraction(1))
        _sys.stderr.write(
            "MEDICION | P-261b | zeta del camino y del enlace | 3 y 2\n"
        )

    def test_p261c_la_zeta_de_ihara_bass_en_k4(self) -> None:
        # `Z^-1` de K4 es `1 - 8u^3 - 6u^4 + 16u^6 + 24u^7 - 3u^8 - 16u^9
        # - 24u^10 + 16u^12`, anula en `u = 1` con orden 3 y coeficiente 256.
        zeta = self._completa().descomposiciones_mobius[0].zeta_ihara_bass
        self.assertIsInstance(zeta, ZetaIharaBass)
        assert zeta is not None
        self.assertEqual(
            zeta.coeficientes,
            (1, 0, 0, -8, -6, 0, 16, 24, -3, -16, -24, 0, 16),
        )
        self.assertEqual(zeta.grado, 12)
        self.assertEqual(zeta.cota_grado, 12)
        self.assertEqual(zeta.constante, 1)
        self.assertEqual(zeta.valor_en_uno, 0)
        self.assertEqual(zeta.orden_en_uno, 3)
        self.assertEqual(zeta.coeficiente_orden, 256)
        self.assertTrue(zeta.identidad_bass)
        self.assertTrue(zeta.identidad_arboles)
        self.assertTrue(zeta.grado_cierra)
        self.assertTrue(zeta.constante_unidad)
        self.assertTrue(zeta.anula_en_uno)
        _sys.stderr.write(
            "MEDICION | P-261c | Ihara-Bass de K4 | orden 3 y 256\n"
        )

    def test_p261d_la_zeta_de_ihara_bass_en_k3_c4_y_arbol(self) -> None:
        # K3 da `1 - 2u^3 + u^6` con orden 2 y coeficiente 9; C4 da
        # `1 - 2u^4 + u^8` con orden 2 y coeficiente 16; el camino P3 da 1.
        triangulo = self._red(
            3,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
            zeta_ihara_bass=True,
        ).descomposiciones_mobius[0].zeta_ihara_bass
        assert triangulo is not None
        self.assertEqual(triangulo.coeficientes, (1, 0, 0, -2, 0, 0, 1))
        self.assertEqual(triangulo.grado, 6)
        self.assertEqual(triangulo.orden_en_uno, 2)
        self.assertEqual(triangulo.coeficiente_orden, 9)
        ciclo = _zeta_ihara_bass(
            ((0, 1), (1, 2), (2, 3), (3, 0)), 4, ((0, 1, 2, 3),)
        )
        self.assertEqual(ciclo.coeficientes, (1, 0, 0, 0, -2, 0, 0, 0, 1))
        self.assertEqual(ciclo.grado, 8)
        self.assertEqual(ciclo.orden_en_uno, 2)
        self.assertEqual(ciclo.coeficiente_orden, 16)
        camino = _zeta_ihara_bass(((0, 1), (1, 2)), 3, ((0, 1, 2),))
        self.assertEqual(camino.coeficientes, (1,))
        self.assertEqual(camino.grado, 0)
        self.assertEqual(camino.valor_en_uno, 1)
        self.assertEqual(camino.orden_en_uno, 0)
        self.assertEqual(camino.coeficiente_orden, 1)
        self.assertTrue(camino.anula_en_uno)
        _sys.stderr.write(
            "MEDICION | P-261d | Ihara-Bass de K3, C4 y arbol | 9, 16 y 1\n"
        )

    def test_p261e_la_curvatura_de_ricci_forman(self) -> None:
        # En K4 cada arista vale +4 y el total +24; en K3 cada arista +3 y
        # el total +9; en un unico enlace el total +2; en C4 todo vale 0.
        completa = self._completa().descomposiciones_mobius[0]
        ricci = completa.curvatura_ricci_forman
        self.assertIsInstance(ricci, CurvaturaRicciForman)
        assert ricci is not None
        self.assertEqual(ricci.curvaturas, (4,) * 6)
        self.assertEqual(ricci.escalares, (12,) * 4)
        self.assertEqual(ricci.total, 24)
        self.assertEqual(ricci.formula_total, 24)
        self.assertEqual(ricci.triangulos, 4)
        self.assertTrue(ricci.total_cierra)
        triangulo = self._red(
            3,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
            zeta_ihara_bass=True,
            curvatura_ricci_forman=True,
        ).descomposiciones_mobius[0].curvatura_ricci_forman
        assert triangulo is not None
        self.assertEqual(triangulo.curvaturas, (3, 3, 3))
        self.assertEqual(triangulo.escalares, (6, 6, 6))
        self.assertEqual(triangulo.total, 9)
        self.assertEqual(triangulo.triangulos, 1)
        enlace = _curvatura_ricci_forman(((0, 1),), 2)
        self.assertEqual(enlace.curvaturas, (2,))
        self.assertEqual(enlace.total, 2)
        self.assertEqual(enlace.triangulos, 0)
        ciclo = _curvatura_ricci_forman(
            ((0, 1), (1, 2), (2, 3), (3, 0)), 4
        )
        self.assertEqual(ciclo.curvaturas, (0, 0, 0, 0))
        self.assertEqual(ciclo.total, 0)
        self.assertEqual(ciclo.formula_total, 0)
        _sys.stderr.write(
            "MEDICION | P-261e | Ricci-Forman de K4, K3 y enlace | 24, 9 y 2\n"
        )

    def test_p261f_las_banderas_del_anillo_26_cascada(self) -> None:
        # La zeta espectral no inventa Ihara ni Ricci; Ihara no inventa
        # Ricci; la cadena completa publica las tres piezas.
        solo_espectral = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
        ).descomposiciones_mobius[0]
        self.assertIsNotNone(solo_espectral.zeta_espectral_laplaciano)
        self.assertIsNone(solo_espectral.zeta_ihara_bass)
        self.assertIsNone(solo_espectral.curvatura_ricci_forman)
        con_ihara = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
            zeta_ihara_bass=True,
        ).descomposiciones_mobius[0]
        self.assertIsNotNone(con_ihara.zeta_ihara_bass)
        self.assertIsNone(con_ihara.curvatura_ricci_forman)
        completa = self._completa().descomposiciones_mobius[0]
        self.assertIsNotNone(completa.zeta_espectral_laplaciano)
        self.assertIsNotNone(completa.zeta_ihara_bass)
        self.assertIsNotNone(completa.curvatura_ricci_forman)
        _sys.stderr.write(
            "MEDICION | P-261f | banderas 26 en cascada | parcial\n"
        )

    def test_p261g_las_banderas_26_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        base = {
            "partidas": (partida,),
            "descomposicion_mobius": True,
            "gram_ciclos": True,
            "gram_orientado": True,
            "hodge_ciclos": True,
            "cotas_espectrales_gram": True,
            "hodge_helmholtz": True,
            "proyector_hodge_foster": True,
            "cotas_potencia_gram": True,
            "laplaciano_foster_global": True,
            "cirugia_kirchhoff": True,
        }
        with self.assertRaises(ContratoViolado):
            FlujoTipado(**base, zeta_espectral_laplaciano=True)
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                dualidad_matrix_tree=True,
                zeta_ihara_bass=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                dualidad_matrix_tree=True,
                zeta_espectral_laplaciano=True,
                curvatura_ricci_forman=True,
            )
        FlujoTipado(
            **base,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
            zeta_ihara_bass=True,
            curvatura_ricci_forman=True,
        )
        _sys.stderr.write(
            "MEDICION | P-261g | banderas 26 exigen su lectura previa | guarda\n"
        )

    def test_p261h_la_red_refuta_cada_campo_del_anillo_26(self) -> None:
        datos = a_dict_red(self._completa())
        mutaciones = (
            ("zeta_componentes", [3]),
            ("zeta_cero", 2),
            ("zeta_momentos", [12, 48, 191]),
            ("zeta_traza_pseudoinversa", [1, 2]),
            ("zeta_determinante_regularizado", 63),
            ("zeta_producto_arboles", 63),
            ("zeta_indice_kirchhoff", [2, 1]),
            ("zeta_momento_uno_cierra", False),
            ("zeta_momento_dos_cierra", False),
            ("zeta_determinante_cierra", False),
            ("zeta_polar_cierra", False),
            ("ihara_coeficientes", [1]),
            ("ihara_grado", 11),
            ("ihara_cota_grado", 11),
            ("ihara_constante", 2),
            ("ihara_valor_en_uno", 1),
            ("ihara_orden_en_uno", 2),
            ("ihara_coeficiente_orden", 255),
            ("ihara_identidad_bass", False),
            ("ihara_identidad_arboles", False),
            ("ihara_grado_cierra", False),
            ("ihara_constante_unidad", False),
            ("ihara_anula_en_uno", False),
            ("ricci_aristas", [[0, 1]]),
            ("ricci_curvaturas", [4, 4, 4, 4, 4, 3]),
            ("ricci_escalares", [12, 12, 12, 11]),
            ("ricci_total", 23),
            ("ricci_formula_total", 23),
            ("ricci_triangulos", 3),
            ("ricci_aristas_cierran", False),
            ("ricci_escalares_cierran", False),
            ("ricci_total_cierra", False),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), self._completa().digest())
        _sys.stderr.write(
            "MEDICION | P-261h | cada campo del anillo 26 refuta | 33\n"
        )

    def test_p261i_el_verificador_recomputa_el_anillo_26(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("zeta_cero", 2),
            ("zeta_momentos", [12, 48, 191]),
            ("zeta_determinante_regularizado", 63),
            ("ihara_grado", 11),
            ("ihara_orden_en_uno", 2),
            ("ricci_total", 23),
            ("ricci_curvaturas", [4, 4, 4, 4, 4, 3]),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        alterado = _json.loads(_json.dumps(datos))
        alterado["descomposiciones_mobius"][0]["ihara_coeficientes"][3] = -7
        with self.assertRaises(ValueError):
            plantilla.verificar_red(alterado, self._procedencia(red))
        sin_dependencia = _json.loads(_json.dumps(datos))
        sin_dependencia["flujo_tipado"]["zeta_ihara_bass"] = False
        with self.assertRaises(ValueError):
            plantilla.verificar_red(sin_dependencia, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-261i | verificador autonomo recomputa el 26 | refuta\n"
        )

    def test_p261j_sin_banderas_el_anillo_25_no_cambia(self) -> None:
        red = self._red(4)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.zeta_espectral_laplaciano)
        self.assertIsNone(descomposicion.zeta_ihara_bass)
        self.assertIsNone(descomposicion.curvatura_ricci_forman)
        publicada = a_dict_red(red)["descomposiciones_mobius"][0]
        for campo in (
            "zeta_componentes",
            "zeta_cero",
            "zeta_momentos",
            "zeta_traza_pseudoinversa",
            "zeta_determinante_regularizado",
            "zeta_producto_arboles",
            "zeta_indice_kirchhoff",
            "zeta_momento_uno_cierra",
            "zeta_momento_dos_cierra",
            "zeta_determinante_cierra",
            "zeta_polar_cierra",
            "ihara_coeficientes",
            "ihara_grado",
            "ihara_cota_grado",
            "ihara_constante",
            "ihara_valor_en_uno",
            "ihara_orden_en_uno",
            "ihara_coeficiente_orden",
            "ihara_identidad_bass",
            "ihara_identidad_arboles",
            "ihara_grado_cierra",
            "ihara_constante_unidad",
            "ihara_anula_en_uno",
            "ricci_aristas",
            "ricci_curvaturas",
            "ricci_escalares",
            "ricci_total",
            "ricci_formula_total",
            "ricci_triangulos",
            "ricci_aristas_cierran",
            "ricci_escalares_cierran",
            "ricci_total_cierra",
        ):
            self.assertNotIn(campo, publicada)
        self.assertEqual(
            red.digest(),
            "8849a80a715b63aa82dde7d9d7277902088a2e556c457006232e68219914adae",
        )
        self.assertEqual(desde_dict_red(a_dict_red(red)).digest(), red.digest())
        completa25 = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
        )
        self.assertEqual(
            completa25.digest(),
            "0ef8659fa092e3c4c209f6a25117617f22dae092fec46501b86996088bd9a703",
        )
        completa = a_dict_red(self._completa())["descomposiciones_mobius"][0]
        self.assertEqual(completa["lambda_min_cuad"], [16, 17])
        self.assertEqual(completa["indice_kirchhoff"], [3, 1])
        self.assertEqual(completa["ihara_grado"], 12)
        _sys.stderr.write(
            "MEDICION | P-261j | anillo 26 apagado conserva el 25 | intacto\n"
        )


class TestRedAnillo27(_unittest.TestCase):
    """Falsadores del anillo 27: Hashimoto, formula explicita y Gauss-Bonnet."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        modulos: int = 4,
        hodge_helmholtz: bool = False,
        proyector_hodge_foster: bool = False,
        cotas_potencia_gram: bool = False,
        laplaciano_foster_global: bool = False,
        cirugia_kirchhoff: bool = False,
        dualidad_matrix_tree: bool = False,
        zeta_espectral_laplaciano: bool = False,
        zeta_ihara_bass: bool = False,
        curvatura_ricci_forman: bool = False,
        operador_hashimoto: bool = False,
        formula_explicita_ihara: bool = False,
        gauss_bonnet_2d: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        acopladas = tuple(
            PerturbacionBidireccional(primera, segunda)
            for indice, primera in enumerate(perturbaciones)
            for segunda in perturbaciones[indice + 1 :]
        )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                perturbaciones_acopladas=acopladas,
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=hodge_helmholtz,
                proyector_hodge_foster=proyector_hodge_foster,
                cotas_potencia_gram=cotas_potencia_gram,
                laplaciano_foster_global=laplaciano_foster_global,
                cirugia_kirchhoff=cirugia_kirchhoff,
                dualidad_matrix_tree=dualidad_matrix_tree,
                zeta_espectral_laplaciano=zeta_espectral_laplaciano,
                zeta_ihara_bass=zeta_ihara_bass,
                curvatura_ricci_forman=curvatura_ricci_forman,
                operador_hashimoto=operador_hashimoto,
                formula_explicita_ihara=formula_explicita_ihara,
                gauss_bonnet_2d=gauss_bonnet_2d,
            ),
        )

    def _completa(self) -> "ReciboRed":
        return self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
            zeta_ihara_bass=True,
            curvatura_ricci_forman=True,
            operador_hashimoto=True,
            formula_explicita_ihara=True,
            gauss_bonnet_2d=True,
        )

    def _bass(self, aristas, n: int):
        return _zeta_ihara_bass(
            aristas, n, _componentes_del_nervio(aristas, n)
        ).coeficientes

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo27", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p271a_el_operador_de_hashimoto_de_k4(self) -> None:
        # Sobre K4 el operador de Hashimoto tiene 12 arcos, 24 unos y
        # `det(I - uB)` de grado 12 que iguala la zeta de Ihara-Bass.
        hashimoto = self._completa().descomposiciones_mobius[0].operador_hashimoto
        assert hashimoto is not None
        self.assertEqual(hashimoto.numero_arcos, 12)
        self.assertEqual(hashimoto.suma_salidas, 24)
        self.assertEqual(hashimoto.grado, 12)
        self.assertEqual(hashimoto.cota_grado, 12)
        self.assertEqual(
            hashimoto.coeficientes,
            (1, 0, 0, -8, -6, 0, 16, 24, -3, -16, -24, 0, 16),
        )
        self.assertTrue(hashimoto.coincide_con_bass)
        self.assertTrue(hashimoto.matriz_cierra)
        self.assertEqual(len(hashimoto.matriz), 12)
        self.assertEqual(sum(sum(fila) for fila in hashimoto.matriz), 24)
        _sys.stderr.write(
            "MEDICION | P-271a | Hashimoto de K4 | 12 arcos y 24 unos\n"
        )

    def test_p271b_hashimoto_de_k3_c4_y_arbol(self) -> None:
        k3 = _operador_hashimoto(
            ((0, 1), (1, 2), (2, 0)), 3, self._bass(((0, 1), (1, 2), (2, 0)), 3)
        )
        self.assertEqual(k3.numero_arcos, 6)
        self.assertEqual(k3.suma_salidas, 6)
        self.assertEqual(k3.grado, 6)
        self.assertEqual(k3.coeficientes, (1, 0, 0, -2, 0, 0, 1))
        c4 = _operador_hashimoto(
            ((0, 1), (1, 2), (2, 3), (3, 0)),
            4,
            self._bass(((0, 1), (1, 2), (2, 3), (3, 0)), 4),
        )
        self.assertEqual(c4.numero_arcos, 8)
        self.assertEqual(c4.suma_salidas, 8)
        self.assertEqual(c4.grado, 8)
        self.assertEqual(c4.coeficientes, (1, 0, 0, 0, -2, 0, 0, 0, 1))
        p3 = _operador_hashimoto(((0, 1), (1, 2)), 3, self._bass(((0, 1), (1, 2)), 3))
        self.assertEqual(p3.numero_arcos, 4)
        self.assertEqual(p3.suma_salidas, 2)
        self.assertEqual(p3.grado, 0)
        self.assertEqual(p3.coeficientes, (1,))
        enlace = _operador_hashimoto(((0, 1),), 2, self._bass(((0, 1),), 2))
        self.assertEqual(enlace.numero_arcos, 2)
        self.assertEqual(enlace.suma_salidas, 0)
        self.assertEqual(enlace.coeficientes, (1,))
        _sys.stderr.write(
            "MEDICION | P-271b | Hashimoto de K3, C4 y arbol | 6, 8 y 0\n"
        )

    def test_p271c_la_formula_explicita_de_k4(self) -> None:
        formula = self._completa().descomposiciones_mobius[0].formula_explicita_ihara
        assert formula is not None
        self.assertEqual(formula.momentos, (0, 0, 24, 24, 0, 96))
        self.assertEqual(formula.orden_truncado, 6)
        self.assertTrue(formula.primeros_cierran)
        self.assertTrue(formula.identidad_cierra)
        _sys.stderr.write(
            "MEDICION | P-271c | formula explicita de K4 | 0, 0, 24, 24, 0, 96\n"
        )

    def test_p271d_la_formula_explicita_de_k3_c4_y_arbol(self) -> None:
        k3 = _formula_explicita_ihara(
            ((0, 1), (1, 2), (2, 0)), 3, self._bass(((0, 1), (1, 2), (2, 0)), 3)
        )
        self.assertEqual(k3.momentos, (0, 0, 6, 0, 0, 6))
        self.assertTrue(k3.identidad_cierra)
        c4 = _formula_explicita_ihara(
            ((0, 1), (1, 2), (2, 3), (3, 0)),
            4,
            self._bass(((0, 1), (1, 2), (2, 3), (3, 0)), 4),
        )
        self.assertEqual(c4.momentos, (0, 0, 0, 8, 0, 0))
        self.assertTrue(c4.identidad_cierra)
        p3 = _formula_explicita_ihara(
            ((0, 1), (1, 2)), 3, self._bass(((0, 1), (1, 2)), 3)
        )
        self.assertEqual(p3.momentos, (0, 0, 0, 0, 0, 0))
        self.assertTrue(p3.identidad_cierra)
        enlace = _formula_explicita_ihara(((0, 1),), 2, self._bass(((0, 1),), 2))
        self.assertEqual(enlace.momentos, (0, 0, 0, 0, 0, 0))
        _sys.stderr.write(
            "MEDICION | P-271d | formula explicita de K3, C4 y arbol | 6, 8 y 0\n"
        )

    def test_p271e_gauss_bonnet_de_k4(self) -> None:
        gauss = self._completa().descomposiciones_mobius[0].gauss_bonnet_2d
        assert gauss is not None
        self.assertEqual(gauss.curvaturas, (3, 3, 3, 3))
        self.assertEqual(gauss.total, 12)
        self.assertEqual(gauss.chi_2, 2)
        self.assertEqual(gauss.delta_2d, 0)
        self.assertEqual(gauss.formula_total, 12)
        self.assertEqual(gauss.triangulos, 4)
        self.assertTrue(gauss.aristas_en_dos_triangulos)
        self.assertTrue(gauss.curvaturas_cierran)
        self.assertTrue(gauss.total_cierra)
        self.assertTrue(gauss.es_superficie_triangular_cerrada)
        _sys.stderr.write(
            "MEDICION | P-271e | Gauss-Bonnet de K4 | 12 = 12 + 0 cerrada\n"
        )

    def test_p271f_gauss_bonnet_de_k3_c4_y_arbol(self) -> None:
        k3 = _gauss_bonnet_2d(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(k3.curvaturas, (3, 3, 3))
        self.assertEqual(k3.total, 9)
        self.assertEqual(k3.chi_2, 1)
        self.assertEqual(k3.delta_2d, 3)
        self.assertEqual(k3.formula_total, 9)
        self.assertFalse(k3.es_superficie_triangular_cerrada)
        c4 = _gauss_bonnet_2d(((0, 1), (1, 2), (2, 3), (3, 0)), 4)
        self.assertEqual(c4.curvaturas, (2, 2, 2, 2))
        self.assertEqual(c4.total, 8)
        self.assertEqual(c4.chi_2, 0)
        self.assertEqual(c4.delta_2d, 8)
        self.assertFalse(c4.es_superficie_triangular_cerrada)
        p3 = _gauss_bonnet_2d(((0, 1), (1, 2)), 3)
        self.assertEqual(p3.curvaturas, (4, 2, 4))
        self.assertEqual(p3.total, 10)
        self.assertEqual(p3.delta_2d, 4)
        enlace = _gauss_bonnet_2d(((0, 1),), 2)
        self.assertEqual(enlace.curvaturas, (4, 4))
        self.assertEqual(enlace.total, 8)
        self.assertEqual(enlace.delta_2d, 2)
        self.assertFalse(enlace.es_superficie_triangular_cerrada)
        _sys.stderr.write(
            "MEDICION | P-271f | Gauss-Bonnet de K3, C4 y enlace | 9, 8 y 8\n"
        )

    def test_p271g_las_banderas_27_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        base = {
            "partidas": (partida,),
            "descomposicion_mobius": True,
            "gram_ciclos": True,
            "gram_orientado": True,
            "hodge_ciclos": True,
            "cotas_espectrales_gram": True,
            "hodge_helmholtz": True,
            "proyector_hodge_foster": True,
            "cotas_potencia_gram": True,
            "laplaciano_foster_global": True,
            "cirugia_kirchhoff": True,
            "dualidad_matrix_tree": True,
            "zeta_espectral_laplaciano": True,
            "zeta_ihara_bass": True,
        }
        with self.assertRaises(ContratoViolado):
            FlujoTipado(**base, operador_hashimoto=True)
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                curvatura_ricci_forman=True,
                formula_explicita_ihara=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                curvatura_ricci_forman=True,
                operador_hashimoto=True,
                gauss_bonnet_2d=True,
            )
        FlujoTipado(
            **base,
            curvatura_ricci_forman=True,
            operador_hashimoto=True,
            formula_explicita_ihara=True,
            gauss_bonnet_2d=True,
        )
        _sys.stderr.write(
            "MEDICION | P-271g | banderas 27 exigen su lectura previa | guarda\n"
        )

    def test_p271h_la_red_refuta_cada_campo_del_anillo_27(self) -> None:
        datos = a_dict_red(self._completa())
        mutaciones = (
            ("hashimoto_arcos", [[0, 1]]),
            ("hashimoto_matriz", [[0]]),
            ("hashimoto_coeficientes", [1]),
            ("hashimoto_grado", 11),
            ("hashimoto_cota_grado", 11),
            ("hashimoto_numero_arcos", 11),
            ("hashimoto_suma_salidas", 23),
            ("hashimoto_coincide_con_bass", False),
            ("hashimoto_matriz_cierra", False),
            ("formula_momentos", [0, 0, 24, 24, 0, 95]),
            ("formula_orden_truncado", 5),
            ("formula_identidad_cierra", False),
            ("formula_primeros_cierran", False),
            ("gauss_curvaturas", [3, 3, 3, 2]),
            ("gauss_total", 11),
            ("gauss_chi_2", 1),
            ("gauss_delta_2d", 3),
            ("gauss_formula_total", 9),
            ("gauss_triangulos", 3),
            ("gauss_aristas_en_dos_triangulos", False),
            ("gauss_curvaturas_cierran", False),
            ("gauss_total_cierra", False),
            ("gauss_es_superficie_triangular_cerrada", False),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), self._completa().digest())
        _sys.stderr.write(
            "MEDICION | P-271h | cada campo del anillo 27 refuta | 23\n"
        )

    def test_p271i_el_verificador_recomputa_el_anillo_27(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("hashimoto_grado", 11),
            ("hashimoto_numero_arcos", 11),
            ("hashimoto_suma_salidas", 23),
            ("formula_momentos", [0, 0, 24, 24, 0, 95]),
            ("gauss_total", 11),
            ("gauss_curvaturas", [3, 3, 3, 2]),
            ("gauss_es_superficie_triangular_cerrada", False),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))

        alterado = _json.loads(_json.dumps(datos))
        alterado["descomposiciones_mobius"][0]["hashimoto_coeficientes"][3] = -7
        with self.assertRaises(ValueError):
            plantilla.verificar_red(alterado, self._procedencia(red))
        sin_dependencia = _json.loads(_json.dumps(datos))
        sin_dependencia["flujo_tipado"]["formula_explicita_ihara"] = False
        with self.assertRaises(ValueError):
            plantilla.verificar_red(sin_dependencia, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-271i | verificador autonomo recomputa el 27 | refuta\n"
        )

    def test_p271j_sin_banderas_el_anillo_26_no_cambia(self) -> None:
        red = self._red(4)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.operador_hashimoto)
        self.assertIsNone(descomposicion.formula_explicita_ihara)
        self.assertIsNone(descomposicion.gauss_bonnet_2d)
        publicada = a_dict_red(red)["descomposiciones_mobius"][0]
        for campo in (
            "hashimoto_arcos",
            "hashimoto_matriz",
            "hashimoto_coeficientes",
            "hashimoto_grado",
            "hashimoto_cota_grado",
            "hashimoto_numero_arcos",
            "hashimoto_suma_salidas",
            "hashimoto_coincide_con_bass",
            "hashimoto_matriz_cierra",
            "formula_momentos",
            "formula_orden_truncado",
            "formula_identidad_cierra",
            "formula_primeros_cierran",
            "gauss_curvaturas",
            "gauss_total",
            "gauss_chi_2",
            "gauss_delta_2d",
            "gauss_formula_total",
            "gauss_triangulos",
            "gauss_aristas_en_dos_triangulos",
            "gauss_curvaturas_cierran",
            "gauss_total_cierra",
            "gauss_es_superficie_triangular_cerrada",
        ):
            self.assertNotIn(campo, publicada)
        self.assertEqual(
            red.digest(),
            "8849a80a715b63aa82dde7d9d7277902088a2e556c457006232e68219914adae",
        )
        self.assertEqual(desde_dict_red(a_dict_red(red)).digest(), red.digest())
        completa26 = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
            zeta_ihara_bass=True,
            curvatura_ricci_forman=True,
        )
        self.assertEqual(
            completa26.digest(),
            "044550aa9a30116f6b714aac43f060507ce49e8c5b706f293e6219ba491ee3bc",
        )
        completa = a_dict_red(self._completa())["descomposiciones_mobius"][0]
        self.assertEqual(completa["ihara_grado"], 12)
        self.assertEqual(completa["hashimoto_grado"], 12)
        self.assertTrue(completa["gauss_es_superficie_triangular_cerrada"])
        _sys.stderr.write(
            "MEDICION | P-271j | anillo 27 apagado conserva el 26 | intacto\n"
        )


class TestRedAnillo28(_unittest.TestCase):
    """Falsadores del anillo 28: primas, ecuacion funcional y Hodge."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        modulos: int = 4,
        hodge_helmholtz: bool = False,
        proyector_hodge_foster: bool = False,
        cotas_potencia_gram: bool = False,
        laplaciano_foster_global: bool = False,
        cirugia_kirchhoff: bool = False,
        dualidad_matrix_tree: bool = False,
        zeta_espectral_laplaciano: bool = False,
        zeta_ihara_bass: bool = False,
        curvatura_ricci_forman: bool = False,
        operador_hashimoto: bool = False,
        formula_explicita_ihara: bool = False,
        gauss_bonnet_2d: bool = False,
        geodesicas_primas_ihara: bool = False,
        ecuacion_funcional_ihara: bool = False,
        hodge_simplicial_2d: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        acopladas = tuple(
            PerturbacionBidireccional(primera, segunda)
            for indice, primera in enumerate(perturbaciones)
            for segunda in perturbaciones[indice + 1 :]
        )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                perturbaciones_acopladas=acopladas,
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=hodge_helmholtz,
                proyector_hodge_foster=proyector_hodge_foster,
                cotas_potencia_gram=cotas_potencia_gram,
                laplaciano_foster_global=laplaciano_foster_global,
                cirugia_kirchhoff=cirugia_kirchhoff,
                dualidad_matrix_tree=dualidad_matrix_tree,
                zeta_espectral_laplaciano=zeta_espectral_laplaciano,
                zeta_ihara_bass=zeta_ihara_bass,
                curvatura_ricci_forman=curvatura_ricci_forman,
                operador_hashimoto=operador_hashimoto,
                formula_explicita_ihara=formula_explicita_ihara,
                gauss_bonnet_2d=gauss_bonnet_2d,
                geodesicas_primas_ihara=geodesicas_primas_ihara,
                ecuacion_funcional_ihara=ecuacion_funcional_ihara,
                hodge_simplicial_2d=hodge_simplicial_2d,
            ),
        )

    def _completa(self) -> "ReciboRed":
        return self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
            zeta_ihara_bass=True,
            curvatura_ricci_forman=True,
            operador_hashimoto=True,
            formula_explicita_ihara=True,
            gauss_bonnet_2d=True,
            geodesicas_primas_ihara=True,
            ecuacion_funcional_ihara=True,
            hodge_simplicial_2d=True,
        )

    def _bass(self, aristas, n: int):
        return _zeta_ihara_bass(
            aristas, n, _componentes_del_nervio(aristas, n)
        ).coeficientes

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo28", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p281a_las_geodesicas_primas_de_k4(self) -> None:
        # Sobre K4 la inversion de Mobius de tr(B^k) da 8 primas de longitud
        # 3, 6 de longitud 4 y 12 de longitud 6; la mitad sin orientar y el
        # producto de Euler coincide con det(I - uB) hasta u^6.
        primas = self._completa().descomposiciones_mobius[0].geodesicas_primas_ihara
        assert primas is not None
        self.assertEqual(primas.momentos, (0, 0, 24, 24, 0, 96))
        self.assertEqual(primas.primas, (0, 0, 8, 6, 0, 12))
        self.assertEqual(primas.primas_sin_orientar, (0, 0, 4, 3, 0, 6))
        self.assertEqual(primas.producto_euler, (1, 0, 0, -8, -6, 0, 16))
        self.assertEqual(primas.orden, 6)
        self.assertTrue(primas.transformada_cierra)
        self.assertTrue(primas.primas_pares)
        self.assertTrue(primas.euler_cierra)
        _sys.stderr.write(
            "MEDICION | P-281a | primas de K4 | 0, 0, 8, 6, 0, 12\n"
        )

    def test_p281b_las_geodesicas_primas_de_k3_c4_y_arbol(self) -> None:
        k3 = ((0, 1), (1, 2), (2, 0))
        c4 = ((0, 1), (1, 2), (2, 3), (3, 0))
        p3 = ((0, 1), (1, 2))
        primas_k3 = _geodesicas_primas_ihara(
            k3, 3, self._bass(k3, 3)
        )
        self.assertEqual(primas_k3.primas, (0, 0, 2, 0, 0, 0))
        self.assertEqual(primas_k3.primas_sin_orientar, (0, 0, 1, 0, 0, 0))
        self.assertTrue(primas_k3.euler_cierra)
        primas_c4 = _geodesicas_primas_ihara(
            c4, 4, self._bass(c4, 4)
        )
        self.assertEqual(primas_c4.primas, (0, 0, 0, 2, 0, 0))
        self.assertEqual(primas_c4.primas_sin_orientar, (0, 0, 0, 1, 0, 0))
        primas_p3 = _geodesicas_primas_ihara(
            p3, 3, self._bass(p3, 3)
        )
        self.assertEqual(primas_p3.primas, (0, 0, 0, 0, 0, 0))
        self.assertEqual(primas_p3.producto_euler, (1, 0, 0, 0, 0, 0, 0))
        self.assertTrue(primas_p3.euler_cierra)
        for primas in (primas_k3, primas_c4, primas_p3):
            self.assertTrue(
                all(valor % 2 == 0 for valor in primas.primas)
            )
        _sys.stderr.write(
            "MEDICION | P-281b | primas de K3, C4 y arbol | 2, 2 y 0\n"
        )

    def test_p281c_la_ecuacion_funcional_de_k4(self) -> None:
        funcional = (
            self._completa().descomposiciones_mobius[0].ecuacion_funcional_ihara
        )
        assert funcional is not None
        self.assertEqual(
            funcional.q0, (1, 0, 2, -8, -3, -16, 8, 0, 16)
        )
        self.assertEqual(funcional.exponente, 2)
        self.assertEqual(funcional.grado, 8)
        self.assertTrue(funcional.es_regular)
        self.assertEqual(funcional.grado_regular, 3)
        self.assertEqual(funcional.defecto_regularidad, 0)
        self.assertEqual(funcional.defecto_funcional, 0)
        self.assertTrue(funcional.bass_cierra)
        self.assertTrue(funcional.funcional_cierra)
        self.assertTrue(funcional.simetria_cierra)
        _sys.stderr.write(
            "MEDICION | P-281c | funcional de K4 | palindromo q=3\n"
        )

    def test_p281d_la_ecuacion_funcional_de_k3_c4_y_arbol(self) -> None:
        k3 = ((0, 1), (1, 2), (2, 0))
        c4 = ((0, 1), (1, 2), (2, 3), (3, 0))
        p3 = ((0, 1), (1, 2))
        funcional_k3 = _ecuacion_funcional_ihara(k3, 3)
        self.assertEqual(funcional_k3.q0, (1, 0, 0, -2, 0, 0, 1))
        self.assertEqual(funcional_k3.exponente, 0)
        self.assertEqual(funcional_k3.grado_regular, 2)
        self.assertTrue(funcional_k3.simetria_cierra)
        funcional_c4 = _ecuacion_funcional_ihara(c4, 4)
        self.assertEqual(
            funcional_c4.q0, (1, 0, 0, 0, -2, 0, 0, 0, 1)
        )
        self.assertEqual(funcional_c4.exponente, 0)
        self.assertEqual(funcional_c4.grado_regular, 2)
        self.assertTrue(funcional_c4.simetria_cierra)
        funcional_p3 = _ecuacion_funcional_ihara(p3, 3)
        self.assertEqual(funcional_p3.q0, (1, 0, -1))
        self.assertEqual(funcional_p3.exponente, -1)
        self.assertFalse(funcional_p3.es_regular)
        self.assertEqual(funcional_p3.defecto_regularidad, 1)
        self.assertTrue(funcional_p3.bass_cierra)
        self.assertFalse(funcional_p3.simetria_cierra)
        _sys.stderr.write(
            "MEDICION | P-281d | funcional de K3, C4 y P3 | 0, 0 y -1\n"
        )

    def test_p281e_el_hodge_simplicial_de_k4(self) -> None:
        hodge = self._completa().descomposiciones_mobius[0].hodge_simplicial_2d
        assert hodge is not None
        self.assertEqual(hodge.betti, (1, 0, 1))
        self.assertEqual(hodge.chi, 2)
        self.assertEqual(hodge.triangulos, ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)))
        self.assertEqual(hodge.energia_total, _Fraction(6))
        self.assertEqual(hodge.energia_gradiente, _Fraction(5))
        self.assertEqual(hodge.energia_rizo, _Fraction(1))
        self.assertEqual(hodge.energia_armonica, _Fraction(0))
        self.assertEqual(hodge.armonico, (_Fraction(0),) * 6)
        self.assertTrue(hodge.borde_anula)
        self.assertTrue(hodge.euler_poincare)
        self.assertTrue(hodge.gradiente_exacto)
        self.assertTrue(hodge.rizo_exacto)
        self.assertTrue(hodge.armonico_en_nucleo)
        self.assertTrue(hodge.ortogonalidades_cierran)
        self.assertTrue(hodge.pitagoras_cierra)
        self.assertTrue(hodge.descomposicion_cierra)
        _sys.stderr.write(
            "MEDICION | P-281e | Hodge de K4 | 6 = 5 + 1 + 0\n"
        )

    def test_p281f_el_hodge_simplicial_de_c4_y_arbol(self) -> None:
        c4 = ((0, 1), (1, 2), (2, 3), (3, 0))
        p3 = ((0, 1), (1, 2))
        hodge_c4 = _hodge_simplicial_2d(c4, 4)
        self.assertEqual(hodge_c4.betti, (1, 1, 0))
        self.assertEqual(hodge_c4.chi, 0)
        self.assertEqual(hodge_c4.energia_total, _Fraction(4))
        self.assertEqual(hodge_c4.energia_gradiente, _Fraction(3))
        self.assertEqual(hodge_c4.energia_rizo, _Fraction(0))
        self.assertEqual(hodge_c4.energia_armonica, _Fraction(1))
        self.assertEqual(
            hodge_c4.armonico,
            (
                _Fraction(1, 2),
                _Fraction(-1, 2),
                _Fraction(1, 2),
                _Fraction(1, 2),
            ),
        )
        hodge_p3 = _hodge_simplicial_2d(p3, 3)
        self.assertEqual(hodge_p3.betti, (1, 0, 0))
        self.assertEqual(hodge_p3.chi, 1)
        self.assertEqual(hodge_p3.energia_total, _Fraction(2))
        self.assertEqual(hodge_p3.energia_gradiente, _Fraction(2))
        self.assertEqual(hodge_p3.energia_armonica, _Fraction(0))
        for hodge in (hodge_c4, hodge_p3):
            self.assertTrue(hodge.descomposicion_cierra)
        _sys.stderr.write(
            "MEDICION | P-281f | Hodge de C4 y P3 | 4 = 3 + 1 y 2 = 2\n"
        )

    def test_p281g_las_banderas_28_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        base = {
            "partidas": (partida,),
            "descomposicion_mobius": True,
            "gram_ciclos": True,
            "gram_orientado": True,
            "hodge_ciclos": True,
            "cotas_espectrales_gram": True,
            "hodge_helmholtz": True,
            "proyector_hodge_foster": True,
            "cotas_potencia_gram": True,
            "laplaciano_foster_global": True,
            "cirugia_kirchhoff": True,
            "dualidad_matrix_tree": True,
            "zeta_espectral_laplaciano": True,
            "zeta_ihara_bass": True,
            "curvatura_ricci_forman": True,
            "operador_hashimoto": True,
            "formula_explicita_ihara": True,
        }
        with self.assertRaises(ContratoViolado):
            FlujoTipado(**base, geodesicas_primas_ihara=True)
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                gauss_bonnet_2d=True,
                ecuacion_funcional_ihara=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                gauss_bonnet_2d=True,
                geodesicas_primas_ihara=True,
                hodge_simplicial_2d=True,
            )
        FlujoTipado(
            **base,
            gauss_bonnet_2d=True,
            geodesicas_primas_ihara=True,
            ecuacion_funcional_ihara=True,
            hodge_simplicial_2d=True,
        )
        _sys.stderr.write(
            "MEDICION | P-281g | banderas 28 exigen su lectura previa | guarda\n"
        )

    def test_p281h_la_red_refuta_cada_campo_del_anillo_28(self) -> None:
        datos = a_dict_red(self._completa())
        mutaciones = (
            ("geodesicas_momentos", [0, 0, 24, 24, 0, 95]),
            ("geodesicas_primas", [0, 0, 8, 6, 0, 11]),
            ("geodesicas_sin_orientar", [0, 0, 4, 3, 0, 5]),
            ("geodesicas_producto_euler", [1, 0, 0, -8, -6, 0, 15]),
            ("geodesicas_determinante", [1, 0, 0, -8, -6, 0, 16]),
            ("geodesicas_orden", 5),
            ("geodesicas_transformada_cierra", False),
            ("geodesicas_primas_pares", False),
            ("geodesicas_euler_cierra", False),
            ("funcional_q0", [1, 0, 2, -8, -3, -16, 8, 0, 15]),
            ("funcional_coeficientes", [1, 0, 2, -8, -3, -16, 8, 0]),
            ("funcional_exponente", 1),
            ("funcional_grado", 7),
            ("funcional_es_regular", False),
            ("funcional_grado_regular", 2),
            ("funcional_defecto_regularidad", 1),
            ("funcional_defecto", 1),
            ("funcional_bass_cierra", False),
            ("funcional_cierra", False),
            ("funcional_simetria_cierra", False),
            ("hodge_simplicial_aristas", [[0, 1]]),
            ("hodge_simplicial_triangulos", [[0, 1, 2]]),
            ("hodge_simplicial_incidencia", [[0]]),
            ("hodge_simplicial_borde_2", [[0]]),
            ("hodge_simplicial_laplaciano_1", [[0]]),
            ("hodge_simplicial_laplaciano_2", [[0]]),
            ("hodge_simplicial_betti", [1, 0, 0]),
            ("hodge_simplicial_chi", 1),
            ("hodge_simplicial_gradiente", [[0, 1]]),
            ("hodge_simplicial_rizo", [[0, 1]]),
            ("hodge_simplicial_armonico", [[0, 1]]),
            ("hodge_simplicial_energia_total", [5, 1]),
            ("hodge_simplicial_energia_gradiente", [6, 1]),
            ("hodge_simplicial_energia_rizo", [0, 1]),
            ("hodge_simplicial_energia_armonica", [1, 1]),
            ("hodge_simplicial_borde_anula", False),
            ("hodge_simplicial_euler_poincare", False),
            ("hodge_simplicial_gradiente_exacto", False),
            ("hodge_simplicial_rizo_exacto", False),
            ("hodge_simplicial_armonico_en_nucleo", False),
            ("hodge_simplicial_ortogonalidades", False),
            ("hodge_simplicial_pitagoras", False),
            ("hodge_simplicial_cierra", False),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), self._completa().digest())
        _sys.stderr.write(
            "MEDICION | P-281h | cada campo del anillo 28 refuta | 42\n"
        )

    def test_p281i_el_verificador_recomputa_el_anillo_28(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("geodesicas_primas", [0, 0, 8, 6, 0, 11]),
            ("geodesicas_producto_euler", [1, 0, 0, -8, -6, 0, 15]),
            ("funcional_q0", [1, 0, 2, -8, -3, -16, 8, 0, 15]),
            ("funcional_simetria_cierra", False),
            ("hodge_simplicial_betti", [1, 0, 0]),
            ("hodge_simplicial_energia_total", [5, 1]),
            ("hodge_simplicial_cierra", False),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        alterado = _json.loads(_json.dumps(datos))
        alterado["descomposiciones_mobius"][0]["geodesicas_primas"][2] = 7
        with self.assertRaises(ValueError):
            plantilla.verificar_red(alterado, self._procedencia(red))
        sin_dependencia = _json.loads(_json.dumps(datos))
        sin_dependencia["flujo_tipado"]["geodesicas_primas_ihara"] = False
        with self.assertRaises(ValueError):
            plantilla.verificar_red(sin_dependencia, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-281i | verificador autonomo recomputa el 28 | refuta\n"
        )

    def test_p281j_sin_banderas_el_anillo_27_no_cambia(self) -> None:
        red = self._red(4)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.geodesicas_primas_ihara)
        self.assertIsNone(descomposicion.ecuacion_funcional_ihara)
        self.assertIsNone(descomposicion.hodge_simplicial_2d)
        publicada = a_dict_red(red)["descomposiciones_mobius"][0]
        for campo in (
            "geodesicas_momentos",
            "geodesicas_primas",
            "geodesicas_sin_orientar",
            "geodesicas_producto_euler",
            "geodesicas_determinante",
            "geodesicas_orden",
            "geodesicas_transformada_cierra",
            "geodesicas_primas_pares",
            "geodesicas_euler_cierra",
            "funcional_q0",
            "funcional_coeficientes",
            "funcional_exponente",
            "funcional_grado",
            "funcional_es_regular",
            "funcional_grado_regular",
            "funcional_defecto_regularidad",
            "funcional_defecto",
            "funcional_bass_cierra",
            "funcional_cierra",
            "funcional_simetria_cierra",
            "hodge_simplicial_aristas",
            "hodge_simplicial_triangulos",
            "hodge_simplicial_incidencia",
            "hodge_simplicial_borde_2",
            "hodge_simplicial_laplaciano_1",
            "hodge_simplicial_laplaciano_2",
            "hodge_simplicial_betti",
            "hodge_simplicial_chi",
            "hodge_simplicial_gradiente",
            "hodge_simplicial_rizo",
            "hodge_simplicial_armonico",
            "hodge_simplicial_energia_total",
            "hodge_simplicial_energia_gradiente",
            "hodge_simplicial_energia_rizo",
            "hodge_simplicial_energia_armonica",
            "hodge_simplicial_borde_anula",
            "hodge_simplicial_euler_poincare",
            "hodge_simplicial_gradiente_exacto",
            "hodge_simplicial_rizo_exacto",
            "hodge_simplicial_armonico_en_nucleo",
            "hodge_simplicial_ortogonalidades",
            "hodge_simplicial_pitagoras",
            "hodge_simplicial_cierra",
        ):
            self.assertNotIn(campo, publicada)
        self.assertEqual(
            red.digest(),
            "8849a80a715b63aa82dde7d9d7277902088a2e556c457006232e68219914adae",
        )
        self.assertEqual(desde_dict_red(a_dict_red(red)).digest(), red.digest())
        completa27 = self._red(
            4,
            hodge_helmholtz=True,
            proyector_hodge_foster=True,
            cotas_potencia_gram=True,
            laplaciano_foster_global=True,
            cirugia_kirchhoff=True,
            dualidad_matrix_tree=True,
            zeta_espectral_laplaciano=True,
            zeta_ihara_bass=True,
            curvatura_ricci_forman=True,
            operador_hashimoto=True,
            formula_explicita_ihara=True,
            gauss_bonnet_2d=True,
        )
        self.assertEqual(
            completa27.digest(),
            "7695fb794156a7ef25e8ce16b99941603fc713374c637287589bbc141e148c8d",
        )
        completa = a_dict_red(self._completa())["descomposiciones_mobius"][0]
        self.assertEqual(completa["geodesicas_primas"], [0, 0, 8, 6, 0, 12])
        self.assertEqual(completa["funcional_grado"], 8)
        self.assertEqual(completa["hodge_simplicial_chi"], 2)
        _sys.stderr.write(
            "MEDICION | P-281j | anillo 28 apagado conserva el 27 | intacto\n"
        )


class TestRedAnillo29(_unittest.TestCase):
    """Falsadores del anillo 29: Tellegen, corte minimo y Cheeger."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        modulos: int = 4,
        energia_dirichlet_tellegen: bool = False,
        capacidad_corte_energia: bool = False,
        autonomia_cheeger_modular: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        acopladas = tuple(
            PerturbacionBidireccional(primera, segunda)
            for indice, primera in enumerate(perturbaciones)
            for segunda in perturbaciones[indice + 1 :]
        )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                perturbaciones_acopladas=acopladas,
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
                laplaciano_foster_global=True,
                cirugia_kirchhoff=True,
                dualidad_matrix_tree=True,
                zeta_espectral_laplaciano=True,
                zeta_ihara_bass=True,
                curvatura_ricci_forman=True,
                operador_hashimoto=True,
                formula_explicita_ihara=True,
                gauss_bonnet_2d=True,
                geodesicas_primas_ihara=True,
                ecuacion_funcional_ihara=True,
                hodge_simplicial_2d=True,
                energia_dirichlet_tellegen=energia_dirichlet_tellegen,
                capacidad_corte_energia=capacidad_corte_energia,
                autonomia_cheeger_modular=autonomia_cheeger_modular,
            ),
        )

    def _completa(self) -> "ReciboRed":
        return self._red(
            4,
            energia_dirichlet_tellegen=True,
            capacidad_corte_energia=True,
            autonomia_cheeger_modular=True,
        )

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo29", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p291a_la_energia_de_tellegen_en_k4_k3_c4_y_arbol(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0].energia_dirichlet_tellegen
        assert k4 is not None
        self.assertEqual(k4.energia_total, _Fraction(6))
        self.assertEqual(k4.energia_util, _Fraction(5))
        self.assertEqual(k4.energia_parasita, _Fraction(1))
        self.assertEqual(k4.energia_rizo, _Fraction(1))
        self.assertEqual(k4.energia_armonica, _Fraction(0))
        self.assertEqual(k4.tellegen, _Fraction(5))
        self.assertTrue(k4.gradiente_reconstruye)
        self.assertTrue(k4.divergencia_nula)
        self.assertTrue(k4.pitagoras_cierra)
        self.assertTrue(k4.tellegen_cierra)
        self.assertTrue(k4.rizo_cierra)
        self.assertTrue(k4.descomposicion_cierra)
        k3 = _energia_dirichlet_tellegen(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(k3.energia_total, _Fraction(3))
        self.assertEqual(k3.energia_util, _Fraction(8, 3))
        self.assertEqual(k3.energia_rizo, _Fraction(1, 3))
        self.assertEqual(k3.energia_armonica, _Fraction(0))
        c4 = _energia_dirichlet_tellegen(
            ((0, 1), (1, 2), (2, 3), (3, 0)), 4
        )
        self.assertEqual(c4.energia_total, _Fraction(4))
        self.assertEqual(c4.energia_util, _Fraction(3))
        self.assertEqual(c4.energia_rizo, _Fraction(0))
        self.assertEqual(c4.energia_armonica, _Fraction(1))
        p4 = _energia_dirichlet_tellegen(((0, 1), (1, 2), (2, 3)), 4)
        self.assertEqual(p4.energia_total, _Fraction(3))
        self.assertEqual(p4.energia_util, _Fraction(3))
        self.assertEqual(p4.energia_parasita, _Fraction(0))
        for energia in (k3, c4, p4):
            self.assertTrue(energia.descomposicion_cierra)
        _sys.stderr.write(
            "MEDICION | P-291a | Tellegen de K4, K3, C4 y P4 | "
            "6=5+1+0, 3=8/3+1/3, 4=3+0+1, 3=3\n"
        )

    def test_p291b_la_energia_sin_aristas_y_la_divergencia(self) -> None:
        vacio = _energia_dirichlet_tellegen((), 3)
        self.assertEqual(vacio.aristas, ())
        self.assertEqual(vacio.divergencia, (0, 0, 0))
        self.assertEqual(vacio.energia_total, _Fraction(0))
        self.assertEqual(vacio.energia_util, _Fraction(0))
        self.assertEqual(vacio.tellegen, _Fraction(0))
        self.assertTrue(vacio.descomposicion_cierra)
        k4 = _energia_dirichlet_tellegen(
            ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)), 4
        )
        self.assertEqual(k4.divergencia, (-3, -1, 1, 3))
        self.assertEqual(
            k4.potencial,
            (
                _Fraction(-3, 4),
                _Fraction(-1, 4),
                _Fraction(1, 4),
                _Fraction(3, 4),
            ),
        )
        self.assertEqual(
            k4.gradiente,
            (
                _Fraction(1, 2),
                _Fraction(1),
                _Fraction(3, 2),
                _Fraction(1, 2),
                _Fraction(1),
                _Fraction(1, 2),
            ),
        )
        self.assertEqual(
            k4.parasita,
            (
                _Fraction(1, 2),
                _Fraction(0),
                _Fraction(-1, 2),
                _Fraction(1, 2),
                _Fraction(0),
                _Fraction(1, 2),
            ),
        )
        _sys.stderr.write(
            "MEDICION | P-291b | grafo vacio y divergencia de K4 | 0 y (-3,-1,1,3)\n"
        )

    def test_p291c_el_flujo_maximo_entero_por_par(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0].capacidad_corte_energia
        assert k4 is not None
        self.assertEqual(k4.flujo_global, 3)
        self.assertEqual(k4.par_critico, (0, 1))
        self.assertEqual(k4.corte_global, 3)
        self.assertEqual(k4.flujos, (3, 3, 3, 3, 3, 3))
        self.assertTrue(all(producto >= 1 for producto in k4.productos))
        self.assertTrue(k4.foster_cierra)
        self.assertTrue(k4.cota_grado_cierra)
        self.assertTrue(k4.corte_cierra)
        self.assertTrue(k4.capacidad_cierra)
        k3 = _capacidad_corte_energia(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(k3.flujo_global, 2)
        self.assertEqual(k3.flujos, (2, 2, 2))
        c4 = _capacidad_corte_energia(
            ((0, 1), (1, 2), (2, 3), (3, 0)), 4
        )
        self.assertEqual(c4.flujo_global, 2)
        p4 = _capacidad_corte_energia(((0, 1), (1, 2), (2, 3)), 4)
        self.assertEqual(p4.flujo_global, 1)
        estrella = _capacidad_corte_energia(
            ((0, 1), (0, 2), (0, 3)), 4
        )
        self.assertEqual(estrella.flujo_global, 1)
        _sys.stderr.write(
            "MEDICION | P-291c | flujo maximo de K4, K3, C4, P4, estrella | "
            "3, 2, 2, 1, 1\n"
        )

    def test_p291d_el_flujo_maximo_en_grafos_partidos_y_vacios(self) -> None:
        dos = _capacidad_corte_energia(((0, 1), (2, 3)), 4)
        self.assertEqual(dos.pares, ((0, 1), (2, 3)))
        self.assertEqual(dos.flujos, (1, 1))
        self.assertEqual(dos.flujo_global, 1)
        self.assertTrue(dos.foster_cierra)
        vacio = _capacidad_corte_energia((), 3)
        self.assertEqual(vacio.pares, ())
        self.assertEqual(vacio.flujo_global, 0)
        self.assertEqual(vacio.par_critico, (-1, -1))
        self.assertEqual(vacio.corte_global, 0)
        self.assertTrue(vacio.capacidad_cierra)
        aislado = _capacidad_corte_energia(((0, 1),), 3)
        self.assertEqual(aislado.pares, ((0, 1),))
        self.assertEqual(aislado.flujo_global, 1)
        self.assertTrue(aislado.capacidad_cierra)
        _sys.stderr.write(
            "MEDICION | P-291d | flujo en dos aristas, vacio y aislado | 1, 0, 1\n"
        )

    def test_p291e_la_autonomia_y_la_constante_de_cheeger(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0].autonomia_cheeger_modular
        assert k4 is not None
        self.assertEqual(k4.volumen, 12)
        self.assertEqual(k4.h, _Fraction(2, 3))
        self.assertEqual(k4.autonomia, _Fraction(1, 3))
        self.assertEqual(k4.conjunto_critico, (0, 1))
        self.assertEqual(k4.volumen_critico, 6)
        self.assertEqual(k4.corte_critico, 4)
        self.assertEqual(k4.internas_criticas, 1)
        self.assertEqual(k4.rayleigh, _Fraction(4, 3))
        self.assertEqual(k4.cota_inferior, _Fraction(2, 9))
        self.assertEqual(k4.cota_superior, _Fraction(4, 3))
        self.assertTrue(k4.rayleigh_en_banda)
        self.assertTrue(k4.rayleigh_cierra)
        self.assertTrue(k4.autonomia_cierra)
        self.assertTrue(k4.cheeger_cierra)
        c4 = _autonomia_cheeger_modular(
            ((0, 1), (1, 2), (2, 3), (3, 0)), 4
        )
        self.assertEqual(c4.h, _Fraction(1, 2))
        self.assertEqual(c4.autonomia, _Fraction(1, 2))
        self.assertEqual(c4.rayleigh, _Fraction(1))
        p4 = _autonomia_cheeger_modular(((0, 1), (1, 2), (2, 3)), 4)
        self.assertEqual(p4.h, _Fraction(1, 3))
        self.assertEqual(p4.autonomia, _Fraction(2, 3))
        estrella = _autonomia_cheeger_modular(((0, 1), (0, 2), (0, 3)), 4)
        self.assertEqual(estrella.h, _Fraction(1))
        self.assertEqual(estrella.autonomia, _Fraction(0))
        for cheeger in (c4, p4, estrella):
            self.assertTrue(cheeger.cheeger_cierra)
        _sys.stderr.write(
            "MEDICION | P-291e | Cheeger de K4, C4, P4, estrella | "
            "h=2/3, 1/2, 1/3, 1\n"
        )

    def test_p291f_cheeger_en_grafos_partidos_y_vacios(self) -> None:
        dos = _autonomia_cheeger_modular(((0, 1), (2, 3)), 4)
        self.assertEqual(dos.volumen, 4)
        self.assertEqual(dos.h, _Fraction(0))
        self.assertEqual(dos.autonomia, _Fraction(1))
        self.assertEqual(dos.conjunto_critico, (0, 1))
        self.assertEqual(dos.rayleigh, _Fraction(0))
        self.assertTrue(dos.cheeger_cierra)
        vacio = _autonomia_cheeger_modular((), 3)
        self.assertEqual(vacio.volumen, 0)
        self.assertEqual(vacio.h, _Fraction(0))
        self.assertEqual(vacio.autonomia, _Fraction(1))
        self.assertEqual(vacio.conjuntos, ())
        self.assertTrue(vacio.cheeger_cierra)
        _sys.stderr.write(
            "MEDICION | P-291f | Cheeger partido y vacio | h=0 y h=0\n"
        )

    def test_p291g_las_banderas_29_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        base = {
            "partidas": (partida,),
            "descomposicion_mobius": True,
            "gram_ciclos": True,
            "gram_orientado": True,
            "hodge_ciclos": True,
            "cotas_espectrales_gram": True,
            "hodge_helmholtz": True,
            "proyector_hodge_foster": True,
            "cotas_potencia_gram": True,
            "laplaciano_foster_global": True,
            "cirugia_kirchhoff": True,
            "dualidad_matrix_tree": True,
            "zeta_espectral_laplaciano": True,
            "zeta_ihara_bass": True,
            "curvatura_ricci_forman": True,
            "operador_hashimoto": True,
            "formula_explicita_ihara": True,
            "gauss_bonnet_2d": True,
            "geodesicas_primas_ihara": True,
            "ecuacion_funcional_ihara": True,
        }
        with self.assertRaises(ContratoViolado):
            FlujoTipado(**base, energia_dirichlet_tellegen=True)
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                hodge_simplicial_2d=True,
                capacidad_corte_energia=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                hodge_simplicial_2d=True,
                energia_dirichlet_tellegen=True,
                autonomia_cheeger_modular=True,
            )
        FlujoTipado(
            **base,
            hodge_simplicial_2d=True,
            energia_dirichlet_tellegen=True,
            capacidad_corte_energia=True,
            autonomia_cheeger_modular=True,
        )
        _sys.stderr.write(
            "MEDICION | P-291g | banderas 29 exigen su lectura previa | guarda\n"
        )

    def test_p291h_la_red_refuta_cada_campo_del_anillo_29(self) -> None:
        datos = a_dict_red(self._completa())
        mutaciones = (
            ("energia_tellegen_aristas", [[0, 1]]),
            ("energia_tellegen_divergencia", [0, 0, 0, 0]),
            ("energia_tellegen_potencial", [[0, 1]]),
            ("energia_tellegen_gradiente", [[0, 1]]),
            ("energia_tellegen_parasita", [[0, 1]]),
            ("energia_tellegen_total", [5, 1]),
            ("energia_tellegen_util", [6, 1]),
            ("energia_tellegen_parasita_total", [1, 2]),
            ("energia_tellegen_rizo", [0, 1]),
            ("energia_tellegen_armonica", [1, 1]),
            ("energia_tellegen_tellegen", [4, 1]),
            ("energia_tellegen_gradiente_reconstruye", False),
            ("energia_tellegen_divergencia_nula", False),
            ("energia_tellegen_pitagoras", False),
            ("energia_tellegen_identidad", False),
            ("energia_tellegen_rizo_cierra", False),
            ("energia_tellegen_cierra", False),
            ("capacidad_corte_aristas", [[0, 1]]),
            ("capacidad_corte_grados", [1, 1, 1, 1]),
            ("capacidad_corte_pares", [[0, 2]]),
            ("capacidad_corte_flujos", [1]),
            ("capacidad_corte_resistencias", [[1, 1]]),
            ("capacidad_corte_productos", [[1, 2]]),
            ("capacidad_corte_lados", [[0]]),
            ("capacidad_corte_tamanos", [1]),
            ("capacidad_corte_flujo_global", 2),
            ("capacidad_corte_par_critico", [0, 2]),
            ("capacidad_corte_corte_global", 2),
            ("capacidad_corte_foster", False),
            ("capacidad_corte_cota_grado", False),
            ("capacidad_corte_corte_cierra", False),
            ("capacidad_corte_global_cierra", False),
            ("capacidad_corte_cierra", False),
            ("autonomia_cheeger_grados", [1, 1, 1, 1]),
            ("autonomia_cheeger_volumen", 11),
            ("autonomia_cheeger_conjuntos", [[0]]),
            ("autonomia_cheeger_cortes", [0]),
            ("autonomia_cheeger_ratios", [[1, 1]]),
            ("autonomia_cheeger_h", [1, 2]),
            ("autonomia_cheeger_autonomia", [1, 2]),
            ("autonomia_cheeger_conjunto_critico", [1]),
            ("autonomia_cheeger_volumen_critico", 1),
            ("autonomia_cheeger_corte_critico", 0),
            ("autonomia_cheeger_internas_criticas", 0),
            ("autonomia_cheeger_vector_prueba", [[1, 1]]),
            ("autonomia_cheeger_rayleigh", [1, 1]),
            ("autonomia_cheeger_cota_inferior", [0, 1]),
            ("autonomia_cheeger_cota_superior", [1, 1]),
            ("autonomia_cheeger_rayleigh_en_banda", False),
            ("autonomia_cheeger_rayleigh_cierra", False),
            ("autonomia_cheeger_autonomia_cierra", False),
            ("autonomia_cheeger_cierra", False),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), self._completa().digest())
        _sys.stderr.write(
            "MEDICION | P-291h | cada campo del anillo 29 refuta | %d\n"
            % len(mutaciones)
        )

    def test_p291i_el_verificador_recomputa_el_anillo_29(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("energia_tellegen_total", [5, 1]),
            ("energia_tellegen_util", [6, 1]),
            ("energia_tellegen_identidad", False),
            ("capacidad_corte_flujo_global", 2),
            ("capacidad_corte_par_critico", [0, 2]),
            ("capacidad_corte_foster", False),
            ("autonomia_cheeger_h", [1, 2]),
            ("autonomia_cheeger_rayleigh", [1, 1]),
            ("autonomia_cheeger_cierra", False),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        for bandera, previa in (
            ("energia_dirichlet_tellegen", "hodge_simplicial_2d"),
            ("capacidad_corte_energia", "energia_dirichlet_tellegen"),
            ("autonomia_cheeger_modular", "capacidad_corte_energia"),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["flujo_tipado"][previa] = False
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-291i | verificador autonomo recomputa el 29 | refuta\n"
        )

    def test_p291j_sin_banderas_el_anillo_28_no_cambia(self) -> None:
        red = self._red(4)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.energia_dirichlet_tellegen)
        self.assertIsNone(descomposicion.capacidad_corte_energia)
        self.assertIsNone(descomposicion.autonomia_cheeger_modular)
        publicada = a_dict_red(red)["descomposiciones_mobius"][0]
        for campo in (
            "energia_tellegen_aristas",
            "energia_tellegen_divergencia",
            "energia_tellegen_potencial",
            "energia_tellegen_gradiente",
            "energia_tellegen_parasita",
            "energia_tellegen_total",
            "energia_tellegen_util",
            "energia_tellegen_parasita_total",
            "energia_tellegen_rizo",
            "energia_tellegen_armonica",
            "energia_tellegen_tellegen",
            "energia_tellegen_gradiente_reconstruye",
            "energia_tellegen_divergencia_nula",
            "energia_tellegen_pitagoras",
            "energia_tellegen_identidad",
            "energia_tellegen_rizo_cierra",
            "energia_tellegen_cierra",
            "capacidad_corte_aristas",
            "capacidad_corte_grados",
            "capacidad_corte_pares",
            "capacidad_corte_flujos",
            "capacidad_corte_resistencias",
            "capacidad_corte_productos",
            "capacidad_corte_lados",
            "capacidad_corte_tamanos",
            "capacidad_corte_flujo_global",
            "capacidad_corte_par_critico",
            "capacidad_corte_corte_global",
            "capacidad_corte_foster",
            "capacidad_corte_cota_grado",
            "capacidad_corte_corte_cierra",
            "capacidad_corte_global_cierra",
            "capacidad_corte_cierra",
            "autonomia_cheeger_grados",
            "autonomia_cheeger_volumen",
            "autonomia_cheeger_conjuntos",
            "autonomia_cheeger_cortes",
            "autonomia_cheeger_ratios",
            "autonomia_cheeger_h",
            "autonomia_cheeger_autonomia",
            "autonomia_cheeger_conjunto_critico",
            "autonomia_cheeger_volumen_critico",
            "autonomia_cheeger_corte_critico",
            "autonomia_cheeger_internas_criticas",
            "autonomia_cheeger_vector_prueba",
            "autonomia_cheeger_rayleigh",
            "autonomia_cheeger_cota_inferior",
            "autonomia_cheeger_cota_superior",
            "autonomia_cheeger_rayleigh_en_banda",
            "autonomia_cheeger_rayleigh_cierra",
            "autonomia_cheeger_autonomia_cierra",
            "autonomia_cheeger_cierra",
        ):
            self.assertNotIn(campo, publicada)
        completa28 = self._red(
            4,
            energia_dirichlet_tellegen=False,
            capacidad_corte_energia=False,
            autonomia_cheeger_modular=False,
        )
        self.assertEqual(
            completa28.digest(),
            "5302b59db41ac13bf1a0a899e506c5a1e6a7d5e6ff7cf0b5c52141f034b6873d",
        )
        self.assertEqual(
            desde_dict_red(a_dict_red(red)).digest(), red.digest()
        )
        completa = a_dict_red(self._completa())["descomposiciones_mobius"][0]
        self.assertEqual(completa["energia_tellegen_total"], [6, 1])
        self.assertEqual(completa["capacidad_corte_flujo_global"], 3)
        self.assertEqual(completa["autonomia_cheeger_h"], [2, 3])
        _sys.stderr.write(
            "MEDICION | P-291j | anillo 29 apagado conserva el 28 | intacto\n"
        )


class TestRedAnillo30(_unittest.TestCase):
    """Falsadores del anillo 30: Rayleigh N-1, informacion y Gauss."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes], nodo, pagina.filas
        )

    def _red(
        self,
        modulos: int = 4,
        energia_dirichlet_tellegen: bool = False,
        capacidad_corte_energia: bool = False,
        autonomia_cheeger_modular: bool = False,
        sensibilidad_energetica_enlace: bool = False,
        centralidad_informacion_red: bool = False,
        particion_autonomia_dual: bool = False,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        acopladas = tuple(
            PerturbacionBidireccional(primera, segunda)
            for indice, primera in enumerate(perturbaciones)
            for segunda in perturbaciones[indice + 1 :]
        )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                perturbaciones_acopladas=acopladas,
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
                laplaciano_foster_global=True,
                cirugia_kirchhoff=True,
                dualidad_matrix_tree=True,
                zeta_espectral_laplaciano=True,
                zeta_ihara_bass=True,
                curvatura_ricci_forman=True,
                operador_hashimoto=True,
                formula_explicita_ihara=True,
                gauss_bonnet_2d=True,
                geodesicas_primas_ihara=True,
                ecuacion_funcional_ihara=True,
                hodge_simplicial_2d=True,
                energia_dirichlet_tellegen=energia_dirichlet_tellegen,
                capacidad_corte_energia=capacidad_corte_energia,
                autonomia_cheeger_modular=autonomia_cheeger_modular,
                sensibilidad_energetica_enlace=sensibilidad_energetica_enlace,
                centralidad_informacion_red=centralidad_informacion_red,
                particion_autonomia_dual=particion_autonomia_dual,
            ),
        )

    def _completa(self) -> "ReciboRed":
        return self._red(
            4,
            energia_dirichlet_tellegen=True,
            capacidad_corte_energia=True,
            autonomia_cheeger_modular=True,
            sensibilidad_energetica_enlace=True,
            centralidad_informacion_red=True,
            particion_autonomia_dual=True,
        )

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo30", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p301a_la_sensibilidad_rayleigh_en_k4_y_k3(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0]
        sensibilidad = k4.sensibilidad_energetica_enlace
        assert sensibilidad is not None
        self.assertEqual(
            sensibilidad.aristas,
            ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)),
        )
        self.assertEqual(
            sensibilidad.potencias,
            (
                _Fraction(1, 4),
                _Fraction(1),
                _Fraction(9, 4),
                _Fraction(1, 4),
                _Fraction(1),
                _Fraction(1, 4),
            ),
        )
        self.assertEqual(
            sensibilidad.resistencias, (_Fraction(1, 2),) * 6
        )
        self.assertEqual(
            sensibilidad.energias,
            (
                _Fraction(1, 2),
                _Fraction(2),
                _Fraction(9, 2),
                _Fraction(1, 2),
                _Fraction(2),
                _Fraction(1, 2),
            ),
        )
        self.assertEqual(sensibilidad.suma_potencias, _Fraction(5))
        self.assertEqual(sensibilidad.energia_util, _Fraction(5))
        self.assertEqual(sensibilidad.arista_critica, (0, 3))
        self.assertEqual(sensibilidad.potencia_critica, _Fraction(9, 4))
        self.assertEqual(sensibilidad.energia_critica, _Fraction(9, 2))
        self.assertTrue(sensibilidad.potencias_suman)
        self.assertTrue(sensibilidad.n1_cierra)
        self.assertTrue(sensibilidad.sensibilidad_cierra)
        k3 = _sensibilidad_energetica_enlace(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(k3.energia_util, _Fraction(8, 3))
        self.assertEqual(k3.arista_critica, (0, 2))
        self.assertEqual(k3.potencia_critica, _Fraction(16, 9))
        self.assertEqual(k3.energia_critica, _Fraction(16, 3))
        self.assertTrue(k3.n1_cierra)
        _sys.stderr.write(
            "MEDICION | P-301a | Rayleigh N-1 de K4 y K3 | 9/2 y 16/3\n"
        )

    def test_p301b_la_sensibilidad_no_cobra_los_puentes(self) -> None:
        p4 = _sensibilidad_energetica_enlace(((0, 1), (1, 2), (2, 3)), 4)
        self.assertEqual(p4.es_puente, (True, True, True))
        self.assertEqual(p4.energias, (_Fraction(0),) * 3)
        self.assertEqual(p4.arista_critica, (-1, -1))
        self.assertEqual(p4.energia_critica, _Fraction(0))
        self.assertTrue(p4.sensibilidad_cierra)
        vacio = _sensibilidad_energetica_enlace((), 3)
        self.assertEqual(vacio.energia_util, _Fraction(0))
        self.assertEqual(vacio.arista_critica, (-1, -1))
        self.assertTrue(vacio.n1_cierra)
        self.assertTrue(vacio.sensibilidad_cierra)
        _sys.stderr.write(
            "MEDICION | P-301b | arboles y vacio no pagan Rayleigh | 0\n"
        )

    def test_p301c_la_centralidad_de_informacion(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0].centralidad_informacion_red
        assert k4 is not None
        self.assertEqual(k4.componentes, ((0, 1, 2, 3),))
        self.assertEqual(k4.resistencias_totales, (_Fraction(3, 2),) * 4)
        self.assertEqual(k4.centralidades, (_Fraction(8, 3),) * 4)
        self.assertEqual(k4.kirchhoff, (_Fraction(3),))
        self.assertEqual(k4.nodo_central, 0)
        self.assertEqual(k4.centralidad_maxima, _Fraction(8, 3))
        self.assertEqual(k4.suma_resistencias, _Fraction(6))
        self.assertEqual(k4.kirchhoff_total, _Fraction(3))
        self.assertTrue(k4.kirchhoff_cierra)
        self.assertTrue(k4.identidad_cierra)
        self.assertTrue(k4.centralidad_cierra)
        k3 = _centralidad_informacion_red(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(k3.centralidades, (_Fraction(9, 4),) * 3)
        c4 = _centralidad_informacion_red(((0, 1), (1, 2), (2, 3), (3, 0)), 4)
        self.assertEqual(c4.centralidades, (_Fraction(8, 5),) * 4)
        self.assertEqual(c4.kirchhoff, (_Fraction(5),))
        p4 = _centralidad_informacion_red(((0, 1), (1, 2), (2, 3)), 4)
        self.assertEqual(
            p4.centralidades,
            (_Fraction(2, 3), _Fraction(1), _Fraction(1), _Fraction(2, 3)),
        )
        for centralidad in (k3, c4, p4):
            self.assertTrue(centralidad.centralidad_cierra)
        _sys.stderr.write(
            "MEDICION | P-301c | Stephenson-Zelen de K4, K3, C4, P4 | "
            "8/3, 9/4, 8/5, 1\n"
        )

    def test_p301d_la_centralidad_en_grafos_partidos_y_aislados(self) -> None:
        dos = _centralidad_informacion_red(((0, 1), (2, 3)), 4)
        self.assertEqual(dos.componentes, ((0, 1), (2, 3)))
        self.assertEqual(
            dos.centralidades, (_Fraction(2), _Fraction(2), _Fraction(2), _Fraction(2))
        )
        self.assertEqual(dos.kirchhoff, (_Fraction(1), _Fraction(1)))
        aislado = _centralidad_informacion_red(((0, 1),), 3)
        self.assertEqual(aislado.centralidades, (_Fraction(2), _Fraction(2), _Fraction(0)))
        self.assertEqual(aislado.nodo_central, 0)
        vacio = _centralidad_informacion_red((), 3)
        self.assertEqual(vacio.centralidades, (_Fraction(0),) * 3)
        self.assertEqual(vacio.nodo_central, 0)
        self.assertEqual(vacio.centralidad_maxima, _Fraction(0))
        self.assertTrue(vacio.centralidad_cierra)
        _sys.stderr.write(
            "MEDICION | P-301d | partidos y aislados publican 0 | 2, 2, 0\n"
        )

    def test_p301e_la_particion_dual_y_el_flujo_de_gauss(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0].particion_autonomia_dual
        assert k4 is not None
        self.assertEqual(k4.componentes, ((0, 1, 2, 3),))
        self.assertEqual(k4.conjuntos, ((0, 1),))
        self.assertEqual(k4.complementos, ((2, 3),))
        self.assertEqual(k4.cortes, (4,))
        self.assertEqual(k4.volumenes, (6,))
        self.assertEqual(k4.volumenes_complemento, (6,))
        self.assertEqual(k4.autonomias, (_Fraction(1, 3),))
        self.assertEqual(k4.autonomias_complemento, (_Fraction(1, 3),))
        self.assertEqual(k4.flujos_gauss, (-4,))
        self.assertEqual(k4.flujos_frontera, (-4,))
        self.assertTrue(k4.gauss_cierra)
        self.assertTrue(k4.dual_cierra)
        self.assertTrue(k4.particion_cierra)
        k3 = _particion_autonomia_dual(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(k3.conjuntos, ((0,),))
        self.assertEqual(k3.complementos, ((1, 2),))
        self.assertEqual(k3.autonomias, (_Fraction(0),))
        self.assertEqual(k3.autonomias_complemento, (_Fraction(1, 2),))
        self.assertEqual(k3.flujos_gauss, (-2,))
        self.assertLessEqual(k3.autonomias[0], k3.autonomias_complemento[0])
        self.assertTrue(k3.particion_cierra)
        _sys.stderr.write(
            "MEDICION | P-301e | Gauss y particion dual de K4 y K3 | -4 y 0<1/2\n"
        )

    def test_p301f_la_particion_en_grafos_partidos_y_vacios(self) -> None:
        dos = _particion_autonomia_dual(((0, 1), (2, 3)), 4)
        self.assertEqual(dos.conjuntos, ((0,), (2,)))
        self.assertEqual(dos.complementos, ((1,), (3,)))
        self.assertEqual(dos.volumenes, (1, 1))
        self.assertEqual(dos.volumenes_complemento, (1, 1))
        self.assertTrue(dos.gauss_cierra)
        self.assertTrue(dos.dual_cierra)
        vacio = _particion_autonomia_dual((), 3)
        self.assertEqual(vacio.conjuntos, ())
        self.assertEqual(vacio.cortes, ())
        self.assertTrue(vacio.gauss_cierra)
        self.assertTrue(vacio.dual_cierra)
        self.assertTrue(vacio.particion_cierra)
        _sys.stderr.write(
            "MEDICION | P-301f | partidos y vacio cierran sin corte | conforme\n"
        )

    def test_p301g_las_banderas_30_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        base = {
            "partidas": (partida,),
            "descomposicion_mobius": True,
            "gram_ciclos": True,
            "gram_orientado": True,
            "hodge_ciclos": True,
            "cotas_espectrales_gram": True,
            "hodge_helmholtz": True,
            "proyector_hodge_foster": True,
            "cotas_potencia_gram": True,
            "laplaciano_foster_global": True,
            "cirugia_kirchhoff": True,
            "dualidad_matrix_tree": True,
            "zeta_espectral_laplaciano": True,
            "zeta_ihara_bass": True,
            "curvatura_ricci_forman": True,
            "operador_hashimoto": True,
            "formula_explicita_ihara": True,
            "gauss_bonnet_2d": True,
            "geodesicas_primas_ihara": True,
            "ecuacion_funcional_ihara": True,
        }
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                sensibilidad_energetica_enlace=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                centralidad_informacion_red=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                particion_autonomia_dual=True,
            )
        FlujoTipado(
            **base,
            hodge_simplicial_2d=True,
            energia_dirichlet_tellegen=True,
            capacidad_corte_energia=True,
            autonomia_cheeger_modular=True,
            sensibilidad_energetica_enlace=True,
            centralidad_informacion_red=True,
            particion_autonomia_dual=True,
        )
        _sys.stderr.write(
            "MEDICION | P-301g | banderas 30 exigen su lectura previa | guarda\n"
        )

    def test_p301h_la_red_refuta_cada_campo_del_anillo_30(self) -> None:
        datos = a_dict_red(self._completa())
        mutaciones = (
            ("sensibilidad_enlace_aristas", [[0, 1]]),
            ("sensibilidad_enlace_potencias", [[1, 2]]),
            ("sensibilidad_enlace_resistencias", [[1, 1]]),
            ("sensibilidad_enlace_energias", [[1, 2]]),
            ("sensibilidad_enlace_es_puente", [True, False, False, False, False, False]),
            ("sensibilidad_enlace_suma_potencias", [4, 1]),
            ("sensibilidad_enlace_energia_util", [6, 1]),
            ("sensibilidad_enlace_arista_critica", [0, 2]),
            ("sensibilidad_enlace_potencia_critica", [1, 1]),
            ("sensibilidad_enlace_energia_critica", [9, 4]),
            ("sensibilidad_enlace_potencias_suman", False),
            ("sensibilidad_enlace_n1_cierra", False),
            ("sensibilidad_enlace_cierra", False),
            ("centralidad_informacion_componentes", [[0, 1, 2]]),
            ("centralidad_informacion_resistencias_totales", [[1, 1]]),
            ("centralidad_informacion_centralidades", [[1, 1]]),
            ("centralidad_informacion_kirchhoff", [[2, 1]]),
            ("centralidad_informacion_nodo_central", 1),
            ("centralidad_informacion_maxima", [1, 1]),
            ("centralidad_informacion_suma_resistencias", [4, 1]),
            ("centralidad_informacion_kirchhoff_total", [2, 1]),
            ("centralidad_informacion_kirchhoff_cierra", False),
            ("centralidad_informacion_identidad_cierra", False),
            ("centralidad_informacion_cierra", False),
            ("particion_autonoma_componentes", [[0, 1, 2]]),
            ("particion_autonoma_conjuntos", [[0]]),
            ("particion_autonoma_complementos", [[1, 2, 3]]),
            ("particion_autonoma_cortes", [3]),
            ("particion_autonoma_volumenes", [3]),
            ("particion_autonoma_volumenes_complemento", [9]),
            ("particion_autonoma_autonomias", [[0, 1]]),
            ("particion_autonoma_autonomias_complemento", [[1, 2]]),
            ("particion_autonoma_flujos_gauss", [-2]),
            ("particion_autonoma_flujos_frontera", [-3]),
            ("particion_autonoma_gauss_cierra", False),
            ("particion_autonoma_dual_cierra", False),
            ("particion_autonoma_cierra", False),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), self._completa().digest())
        _sys.stderr.write(
            "MEDICION | P-301h | cada campo del anillo 30 refuta | %d\n"
            % len(mutaciones)
        )

    def test_p301i_el_verificador_recomputa_el_anillo_30(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("sensibilidad_enlace_energia_util", [6, 1]),
            ("sensibilidad_enlace_arista_critica", [0, 2]),
            ("sensibilidad_enlace_energia_critica", [9, 4]),
            ("sensibilidad_enlace_n1_cierra", False),
            ("centralidad_informacion_centralidades", [[1, 1]]),
            ("centralidad_informacion_kirchhoff", [[2, 1]]),
            ("centralidad_informacion_cierra", False),
            ("particion_autonoma_conjuntos", [[0]]),
            ("particion_autonoma_flujos_gauss", [-2]),
            ("particion_autonoma_dual_cierra", False),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        for bandera, previa in (
            ("sensibilidad_energetica_enlace", "autonomia_cheeger_modular"),
            ("centralidad_informacion_red", "sensibilidad_energetica_enlace"),
            ("particion_autonomia_dual", "centralidad_informacion_red"),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["flujo_tipado"][previa] = False
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-301i | verificador autonomo recomputa el 30 | refuta\n"
        )

    def test_p301j_sin_banderas_el_anillo_29_no_cambia(self) -> None:
        red = self._red(4)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.sensibilidad_energetica_enlace)
        self.assertIsNone(descomposicion.centralidad_informacion_red)
        self.assertIsNone(descomposicion.particion_autonomia_dual)
        publicada = a_dict_red(red)["descomposiciones_mobius"][0]
        for campo in (
            "sensibilidad_enlace_aristas",
            "sensibilidad_enlace_potencias",
            "sensibilidad_enlace_resistencias",
            "sensibilidad_enlace_energias",
            "sensibilidad_enlace_es_puente",
            "sensibilidad_enlace_suma_potencias",
            "sensibilidad_enlace_energia_util",
            "sensibilidad_enlace_arista_critica",
            "sensibilidad_enlace_potencia_critica",
            "sensibilidad_enlace_energia_critica",
            "sensibilidad_enlace_potencias_suman",
            "sensibilidad_enlace_n1_cierra",
            "sensibilidad_enlace_cierra",
            "centralidad_informacion_componentes",
            "centralidad_informacion_resistencias_totales",
            "centralidad_informacion_centralidades",
            "centralidad_informacion_kirchhoff",
            "centralidad_informacion_nodo_central",
            "centralidad_informacion_maxima",
            "centralidad_informacion_suma_resistencias",
            "centralidad_informacion_kirchhoff_total",
            "centralidad_informacion_kirchhoff_cierra",
            "centralidad_informacion_identidad_cierra",
            "centralidad_informacion_cierra",
            "particion_autonoma_componentes",
            "particion_autonoma_conjuntos",
            "particion_autonoma_complementos",
            "particion_autonoma_cortes",
            "particion_autonoma_volumenes",
            "particion_autonoma_volumenes_complemento",
            "particion_autonoma_autonomias",
            "particion_autonoma_autonomias_complemento",
            "particion_autonoma_flujos_gauss",
            "particion_autonoma_flujos_frontera",
            "particion_autonoma_gauss_cierra",
            "particion_autonoma_dual_cierra",
            "particion_autonoma_cierra",
        ):
            self.assertNotIn(campo, publicada)
        base29 = self._red(
            4,
            energia_dirichlet_tellegen=True,
            capacidad_corte_energia=True,
            autonomia_cheeger_modular=True,
        )
        self.assertEqual(
            base29.digest(),
            "89ba7fc6d342e90e76108bd7a6a0c5d330d6ccaf6339e1eb5388e9287c446d0d",
        )
        completa28 = self._red(4)
        self.assertEqual(
            completa28.digest(),
            "5302b59db41ac13bf1a0a899e506c5a1e6a7d5e6ff7cf0b5c52141f034b6873d",
        )
        self.assertEqual(
            desde_dict_red(a_dict_red(red)).digest(), red.digest()
        )
        self.assertEqual(
            self._completa().digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        _sys.stderr.write(
            "MEDICION | P-301j | anillo 30 apagado conserva el 29 | intacto\n"
        )


class TestRedAnillo31(_unittest.TestCase):
    """Falsadores del anillo 31: LODF, metrica biarmonica y amortiguamiento."""

    def _etapa(self, nodo: str, pagina, origenes: Sequence[str]):
        return componer_dag(
            [_salto(origen, nodo, pagina) for origen in origenes],
            nodo,
            pagina.filas,
        )

    def _red(
        self,
        modulos: int = 4,
        distribucion_contingencia_lodf: bool = False,
        metrica_biarmonica_red: bool = False,
        amortiguamiento_capacitivo_red: bool = False,
        contingencia_doble_woodbury: bool = False,
        curvatura_resistencia_devriendt: bool = False,
        momentos_espectrales_superiores: bool = False,
        metrica_resistencia_foster: bool = False,
        tiempos_impacto_kemeny: bool = False,
        sensibilidad_kirchhoff_braess: bool = False,
        atribucion_energia_kirchhoff: bool = False,
        impedancia_multiterminal: bool = False,
        cheeger_resistivo_corte: bool = False,
        participacion_biarmonica: bool = False,
        divergencia_foster_kirchhoff: bool = False,
        dualidad_platonicas: bool = False,
        arboles_generadores_kirchhoff: bool = False,
        invariantes_vieta_espectrales: bool = False,
        dualidad_resistiva_planar: bool = False,
        impedancia_transferencia_kirchhoff: bool = False,
        momentos_newton_girard: bool = False,
        euler_resistivo_platonicos: bool = False,
        tellegen_ortogonal_ciclo_corte: bool = False,
        cota_kirchhoff_conectividad: bool = False,
        wiener_kirchhoff_platonicos: bool = False,
        shapley_resistivo_foster: bool = False,
        sandwich_sturm_conectividad: bool = False,
        flujo_thomson_platonicos: bool = False,
        kemeny_hitting_commute: bool = False,
        sturm_normalizado_cheeger: bool = False,
        kemeny_hitting_platonicos: bool = False,
        rayleigh_arboles_generadores: bool = False,
        tetali_biarmonico: bool = False,
        distancia_regular_platonicos: bool = False,
        kirchhoff_menor_forests: bool = False,
        energia_dirichlet_armonicas: bool = False,
        arboles_generadores_platonicos: bool = False,
        reduccion_kron_schur: bool = False,
        foster_ciclos_ortogonalidad: bool = False,
        antipodal_espectral_platonicos: bool = False,
        ley_triangulo_kron_arboles: bool = False,
        dirichlet_neumann_rayleigh: bool = False,
        polinomio_bosques_platonicos: bool = False,
        seccion_canonica_kron: bool = False,
        testigos_fibra_kron: bool = False,
        rango_jacobiano_kron: bool = False,
        energia_armonica_schur: bool = False,
        curvatura_hiperdual_kron: bool = False,
        balance_grados_libertad_kron: bool = False,
        identificabilidad_aristas_kron: bool = False,
        monotonicidad_rayleigh_schur: bool = False,
        espectro_steklov_frontera: bool = False,
        certificado_sturm_steklov: bool = False,
        matroide_circuitos_kron: bool = False,
        invariancia_pesos_primos: bool = False,
        anatomia_degeneracion_rref: bool = False,
        ley_exacta_ydelta_parametrica: bool = False,
        cota_cheeger_steklov: bool = False,
        veronese_schur_kron: bool = False,
        acoplamientos=None,
    ) -> "ReciboRed":
        pagina = _pagina("a.tsv", "b.tsv")
        v = self._etapa("V", pagina, ("A", "U"))
        z = self._etapa("Z", pagina, ("V", "ZZ"))
        perturbaciones = tuple(
            PerturbacionDeclarada("V", direccion)
            for direccion in range(1, modulos + 1)
        )
        if acoplamientos is None:
            acopladas = tuple(
                PerturbacionBidireccional(primera, segunda)
                for indice, primera in enumerate(perturbaciones)
                for segunda in perturbaciones[indice + 1 :]
            )
        else:
            acopladas = tuple(
                PerturbacionBidireccional(
                    perturbaciones[primero], perturbaciones[segundo]
                )
                for primero, segundo in acoplamientos
            )
        return componer_red_dag(
            (v, z),
            flujo_tipado=FlujoTipado(
                partidas=(
                    PartidaTipada("V->Z", "SKU-1", "pieza", 6, 6),
                    PartidaTipada("ZZ->Z", "SKU-1", "pieza", 0, 0),
                ),
                conversiones=(),
                empaques=(
                    EmpaqueDeArista("A->V", "SKU-1", "pieza", 2),
                    EmpaqueDeArista("U->V", "SKU-1", "pieza", 3),
                ),
                capacidades=(
                    CapacidadDeArista("A->V", "SKU-1", "pieza", 3),
                    CapacidadDeArista("U->V", "SKU-1", "pieza", 2),
                ),
                restricciones_compartidas=(),
                objetivo=None,
                ponderaciones=(),
                perturbaciones=perturbaciones,
                perturbaciones_acopladas=acopladas,
                descomposicion_mobius=True,
                gram_ciclos=True,
                gram_orientado=True,
                hodge_ciclos=True,
                cotas_espectrales_gram=True,
                hodge_helmholtz=True,
                proyector_hodge_foster=True,
                cotas_potencia_gram=True,
                laplaciano_foster_global=True,
                cirugia_kirchhoff=True,
                dualidad_matrix_tree=True,
                zeta_espectral_laplaciano=True,
                zeta_ihara_bass=True,
                curvatura_ricci_forman=True,
                operador_hashimoto=True,
                formula_explicita_ihara=True,
                gauss_bonnet_2d=True,
                geodesicas_primas_ihara=True,
                ecuacion_funcional_ihara=True,
                hodge_simplicial_2d=True,
                energia_dirichlet_tellegen=True,
                capacidad_corte_energia=True,
                autonomia_cheeger_modular=True,
                sensibilidad_energetica_enlace=True,
                centralidad_informacion_red=True,
                particion_autonomia_dual=True,
                distribucion_contingencia_lodf=(
                    distribucion_contingencia_lodf
                ),
                metrica_biarmonica_red=metrica_biarmonica_red,
                amortiguamiento_capacitivo_red=(
                    amortiguamiento_capacitivo_red
                ),
                contingencia_doble_woodbury=(
                    contingencia_doble_woodbury
                ),
                curvatura_resistencia_devriendt=(
                    curvatura_resistencia_devriendt
                ),
                momentos_espectrales_superiores=(
                    momentos_espectrales_superiores
                ),
                metrica_resistencia_foster=metrica_resistencia_foster,
                tiempos_impacto_kemeny=tiempos_impacto_kemeny,
                sensibilidad_kirchhoff_braess=(
                    sensibilidad_kirchhoff_braess
                ),
                atribucion_energia_kirchhoff=(
                    atribucion_energia_kirchhoff
                ),
                impedancia_multiterminal=impedancia_multiterminal,
                cheeger_resistivo_corte=cheeger_resistivo_corte,
                participacion_biarmonica=participacion_biarmonica,
                divergencia_foster_kirchhoff=divergencia_foster_kirchhoff,
                dualidad_platonicas=dualidad_platonicas,
                arboles_generadores_kirchhoff=arboles_generadores_kirchhoff,
                invariantes_vieta_espectrales=invariantes_vieta_espectrales,
                dualidad_resistiva_planar=dualidad_resistiva_planar,
                impedancia_transferencia_kirchhoff=(
                    impedancia_transferencia_kirchhoff
                ),
                momentos_newton_girard=momentos_newton_girard,
                euler_resistivo_platonicos=euler_resistivo_platonicos,
                tellegen_ortogonal_ciclo_corte=(
                    tellegen_ortogonal_ciclo_corte
                ),
                cota_kirchhoff_conectividad=cota_kirchhoff_conectividad,
                wiener_kirchhoff_platonicos=wiener_kirchhoff_platonicos,
                shapley_resistivo_foster=shapley_resistivo_foster,
                sandwich_sturm_conectividad=sandwich_sturm_conectividad,
                flujo_thomson_platonicos=flujo_thomson_platonicos,
                kemeny_hitting_commute=kemeny_hitting_commute,
                sturm_normalizado_cheeger=sturm_normalizado_cheeger,
                kemeny_hitting_platonicos=kemeny_hitting_platonicos,
                rayleigh_arboles_generadores=rayleigh_arboles_generadores,
                tetali_biarmonico=tetali_biarmonico,
                distancia_regular_platonicos=distancia_regular_platonicos,
                kirchhoff_menor_forests=kirchhoff_menor_forests,
                energia_dirichlet_armonicas=energia_dirichlet_armonicas,
                arboles_generadores_platonicos=(
                    arboles_generadores_platonicos
                ),
                reduccion_kron_schur=reduccion_kron_schur,
                foster_ciclos_ortogonalidad=foster_ciclos_ortogonalidad,
                antipodal_espectral_platonicos=antipodal_espectral_platonicos,
                ley_triangulo_kron_arboles=ley_triangulo_kron_arboles,
                dirichlet_neumann_rayleigh=dirichlet_neumann_rayleigh,
                polinomio_bosques_platonicos=polinomio_bosques_platonicos,
                seccion_canonica_kron=seccion_canonica_kron,
                testigos_fibra_kron=testigos_fibra_kron,
                rango_jacobiano_kron=rango_jacobiano_kron,
                energia_armonica_schur=energia_armonica_schur,
                curvatura_hiperdual_kron=curvatura_hiperdual_kron,
                balance_grados_libertad_kron=balance_grados_libertad_kron,
                identificabilidad_aristas_kron=(
                    identificabilidad_aristas_kron
                ),
                monotonicidad_rayleigh_schur=monotonicidad_rayleigh_schur,
                espectro_steklov_frontera=espectro_steklov_frontera,
                certificado_sturm_steklov=certificado_sturm_steklov,
                matroide_circuitos_kron=matroide_circuitos_kron,
                invariancia_pesos_primos=invariancia_pesos_primos,
                anatomia_degeneracion_rref=anatomia_degeneracion_rref,
                ley_exacta_ydelta_parametrica=(
                    ley_exacta_ydelta_parametrica
                ),
                cota_cheeger_steklov=cota_cheeger_steklov,
                veronese_schur_kron=veronese_schur_kron,
            ),
        )

    def _completa(self) -> "ReciboRed":
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
        )

    def _plantilla(self):
        ruta = _os.path.join(_RAIZ, "examples", "plantilla_verificar_recibo.py")
        especificacion = _importlib_util.spec_from_file_location(
            "plantilla_anillo31", ruta
        )
        modulo = _importlib_util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        return modulo

    def _procedencia(self, red) -> Dict[str, object]:
        return {
            "esquema": "procedencia-red-b2b/1",
            "fuente": "examples/generar_dictamen_b2b.py",
            "etapas": [
                {"nodo": etapa.nodo, "ramas": [], "salida": None}
                for etapa in red.etapas
            ],
        }

    def test_p311a_la_matriz_x_y_los_lodf_en_k4_y_k3(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0]
        distribuida = k4.distribucion_contingencia_lodf
        assert distribuida is not None
        self.assertEqual(
            distribuida.aristas,
            ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)),
        )
        self.assertEqual(
            distribuida.resistencias, (_Fraction(1, 2),) * 6
        )
        self.assertEqual(distribuida.es_puente, (False,) * 6)
        for fila in range(6):
            for columna in range(6):
                if fila == columna:
                    continue
                self.assertIn(
                    distribuida.matriz_x[fila][columna],
                    (
                        _Fraction(0),
                        _Fraction(1, 4),
                        _Fraction(-1, 4),
                    ),
                )
            self.assertEqual(
                distribuida.matriz_x[fila][fila],
                distribuida.resistencias[fila],
            )
        for fila, columna, valor in distribuida.lodf:
            self.assertNotEqual(fila, columna)
            self.assertIn(
                valor,
                (
                    _Fraction(0),
                    _Fraction(1, 2),
                    _Fraction(-1, 2),
                ),
            )
        self.assertIn(
            _Fraction(1, 2),
            tuple(valor for _, _, valor in distribuida.lodf),
        )
        self.assertEqual(distribuida.arista_critica, (0, 3))
        self.assertTrue(distribuida.simetria_x_cierra)
        self.assertTrue(distribuida.idempotencia_x_cierra)
        self.assertTrue(distribuida.diagonal_x_cierra)
        self.assertTrue(distribuida.lodf_cierra)
        k3 = _distribucion_contingencia_lodf(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(k3.resistencias, (_Fraction(2, 3),) * 3)
        for fila, columna, valor in k3.lodf:
            self.assertIn(valor, (_Fraction(1), _Fraction(-1)))
        self.assertEqual(k3.arista_critica, (0, 2))
        self.assertTrue(k3.lodf_cierra)
        _sys.stderr.write(
            "MEDICION | P-311a | X = D L+ D^T y LODF de K4 y K3 | 1/2 y 1\n"
        )

    def test_p311b_la_conservacion_nodal_usa_el_signo_de_salida(self) -> None:
        aristas = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
        distribuida = _distribucion_contingencia_lodf(aristas, 4)
        self.assertTrue(distribuida.conservacion_cierra)
        indice = distribuida.aristas.index((0, 1))
        denominador = 1 - distribuida.resistencias[indice]
        for extremo, esperado in ((0, 1), (1, -1), (2, 0), (3, 0)):
            total = _Fraction(0)
            total_crudo = _Fraction(0)
            for fila, (origen, destino) in enumerate(distribuida.aristas):
                if fila == indice:
                    continue
                salida = 0
                if origen == extremo:
                    salida = 1
                elif destino == extremo:
                    salida = -1
                else:
                    continue
                valor = distribuida.matriz_x[fila][indice] / denominador
                total += salida * valor
                total_crudo += -salida * valor
            self.assertEqual(total, _Fraction(esperado))
            if extremo == 0:
                self.assertEqual(total_crudo, _Fraction(-1))
        arbol = _distribucion_contingencia_lodf(((0, 1), (1, 2), (2, 3)), 4)
        self.assertEqual(arbol.es_puente, (True, True, True))
        self.assertEqual(arbol.lodf, ())
        self.assertTrue(arbol.conservacion_cierra)
        _sys.stderr.write(
            "MEDICION | P-311b | signo de salida 1, -1, 0 | conforme\n"
        )

    def test_p311c_la_contingencia_reproduce_el_flujo_reducido(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0]
        distribuida = k4.distribucion_contingencia_lodf
        assert distribuida is not None
        self.assertTrue(distribuida.contingencia_cierra)
        self.assertTrue(distribuida.contingencia_critica_cierra)
        self.assertEqual(
            distribuida.contingencia_critica,
            (
                (0, 1, _Fraction(5, 4)),
                (0, 2, _Fraction(7, 4)),
                (1, 2, _Fraction(1, 2)),
                (1, 3, _Fraction(7, 4)),
                (2, 3, _Fraction(5, 4)),
            ),
        )
        k3 = _distribucion_contingencia_lodf(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(
            k3.contingencia_critica,
            ((0, 1, _Fraction(2)), (1, 2, _Fraction(2))),
        )
        c4 = _distribucion_contingencia_lodf(
            ((0, 1), (1, 2), (2, 3), (3, 0)), 4
        )
        self.assertEqual(
            c4.contingencia_critica,
            (
                (0, 1, _Fraction(2)),
                (1, 2, _Fraction(2)),
                (2, 3, _Fraction(2)),
            ),
        )
        for grafo in (k3, c4):
            self.assertTrue(grafo.contingencia_cierra)
            self.assertTrue(grafo.contingencia_critica_cierra)
        _sys.stderr.write(
            "MEDICION | P-311c | contingencia g + LODF g_e en K4, K3, C4 | "
            "conforme\n"
        )

    def test_p311d_la_metrica_biarmonica_y_su_cota(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0]
        metrica = k4.metrica_biarmonica_red
        assert metrica is not None
        self.assertEqual(
            metrica.distancias_cuadradas, (_Fraction(1, 8),) * 6
        )
        self.assertEqual(metrica.suma_total, _Fraction(3, 4))
        self.assertEqual(metrica.trazas, (_Fraction(3, 16),))
        self.assertTrue(metrica.cota_cierra)
        self.assertTrue(metrica.identidad_cierra)
        k3 = _metrica_biarmonica_red(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(k3.distancias_cuadradas, (_Fraction(2, 9),) * 3)
        self.assertEqual(k3.suma_total, _Fraction(2, 3))
        for metrica_grafo in (metrica, k3):
            for distancia, resistencia in zip(
                metrica_grafo.distancias_cuadradas,
                metrica_grafo.resistencias,
            ):
                self.assertEqual(
                    2 * distancia, resistencia * resistencia
                )
        c4 = _metrica_biarmonica_red(
            ((0, 1), (1, 2), (2, 3), (3, 0)), 4
        )
        self.assertEqual(
            c4.distancias_cuadradas,
            (
                _Fraction(5, 16),
                _Fraction(1, 2),
                _Fraction(5, 16),
                _Fraction(5, 16),
                _Fraction(1, 2),
                _Fraction(5, 16),
            ),
        )
        self.assertEqual(c4.suma_total, _Fraction(9, 4))
        p4 = _metrica_biarmonica_red(((0, 1), (1, 2), (2, 3)), 4)
        self.assertEqual(
            p4.distancias_cuadradas,
            (
                _Fraction(3, 4),
                _Fraction(11, 4),
                _Fraction(5),
                _Fraction(1),
                _Fraction(11, 4),
                _Fraction(3, 4),
            ),
        )
        self.assertEqual(p4.suma_total, _Fraction(13))
        for grafo in (c4, p4):
            self.assertTrue(grafo.cota_cierra)
            self.assertTrue(grafo.identidad_cierra)
            self.assertTrue(grafo.metrica_cierra)
        _sys.stderr.write(
            "MEDICION | P-311d | biarmonica de K4, K3, C4, P4 | 3/4, 2/3, "
            "9/4, 13\n"
        )

    def test_p311e_la_metrica_en_grafos_partidos_y_vacios(self) -> None:
        k2 = _metrica_biarmonica_red(((0, 1),), 2)
        self.assertEqual(k2.distancias_cuadradas, (_Fraction(1, 2),))
        self.assertEqual(k2.suma_total, _Fraction(1, 2))
        partido = _metrica_biarmonica_red(((0, 1), (2, 3)), 4)
        self.assertEqual(partido.componentes, ((0, 1), (2, 3)))
        self.assertEqual(partido.pares, ((0, 1), (2, 3)))
        self.assertEqual(partido.trazas, (_Fraction(1, 4), _Fraction(1, 4)))
        self.assertEqual(partido.sumas, (_Fraction(1, 2), _Fraction(1, 2)))
        self.assertEqual(partido.suma_total, _Fraction(1))
        vacio = _metrica_biarmonica_red((), 4)
        self.assertEqual(vacio.pares, ())
        self.assertEqual(vacio.distancias_cuadradas, ())
        self.assertEqual(vacio.suma_total, _Fraction(0))
        self.assertEqual(vacio.trazas, (_Fraction(0),) * 4)
        for grafo in (k2, partido, vacio):
            self.assertTrue(grafo.cota_cierra)
            self.assertTrue(grafo.identidad_cierra)
            self.assertTrue(grafo.metrica_cierra)
        _sys.stderr.write(
            "MEDICION | P-311e | K2, partido y vacio en biarmonica | 1/2, 1, 0\n"
        )

    def test_p311f_el_amortiguamiento_capacitivo_y_la_isotropia(self) -> None:
        k4 = self._completa().descomposiciones_mobius[0]
        amortiguamiento = k4.amortiguamiento_capacitivo_red
        assert amortiguamiento is not None
        self.assertEqual(amortiguamiento.kirchhoff, (_Fraction(3),))
        self.assertEqual(amortiguamiento.sumas, (_Fraction(3, 4),))
        self.assertEqual(amortiguamiento.amortiguamientos, (_Fraction(4),))
        self.assertEqual(amortiguamiento.isotropias, (True,))
        self.assertTrue(amortiguamiento.amortiguamiento_cierra)
        k3 = _amortiguamiento_capacitivo_red(((0, 1), (1, 2), (2, 0)), 3)
        self.assertEqual(k3.amortiguamientos, (_Fraction(3),))
        self.assertEqual(k3.isotropias, (True,))
        c4 = _amortiguamiento_capacitivo_red(
            ((0, 1), (1, 2), (2, 3), (3, 0)), 4
        )
        self.assertEqual(c4.kirchhoff, (_Fraction(5),))
        self.assertEqual(c4.amortiguamientos, (_Fraction(20, 9),))
        self.assertEqual(c4.isotropias, (False,))
        p4 = _amortiguamiento_capacitivo_red(((0, 1), (1, 2), (2, 3)), 4)
        self.assertEqual(p4.kirchhoff, (_Fraction(10),))
        self.assertEqual(p4.amortiguamientos, (_Fraction(10, 13),))
        self.assertEqual(p4.isotropias, (False,))
        k2 = _amortiguamiento_capacitivo_red(((0, 1),), 2)
        self.assertEqual(k2.amortiguamientos, (_Fraction(2),))
        self.assertEqual(k2.isotropias, (True,))
        for grafo in (k3, c4, p4, k2):
            self.assertTrue(grafo.cota_cierra)
        _sys.stderr.write(
            "MEDICION | P-311f | Lambda de K4, K3, C4, P4, K2 | 4, 3, 20/9, "
            "10/13, 2\n"
        )

    def test_p311g_las_banderas_31_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        base = {
            "partidas": (partida,),
            "descomposicion_mobius": True,
            "gram_ciclos": True,
            "gram_orientado": True,
            "hodge_ciclos": True,
            "cotas_espectrales_gram": True,
            "hodge_helmholtz": True,
            "proyector_hodge_foster": True,
            "cotas_potencia_gram": True,
            "laplaciano_foster_global": True,
            "cirugia_kirchhoff": True,
            "dualidad_matrix_tree": True,
            "zeta_espectral_laplaciano": True,
            "zeta_ihara_bass": True,
            "curvatura_ricci_forman": True,
            "operador_hashimoto": True,
            "formula_explicita_ihara": True,
            "gauss_bonnet_2d": True,
            "geodesicas_primas_ihara": True,
            "ecuacion_funcional_ihara": True,
            "hodge_simplicial_2d": True,
            "energia_dirichlet_tellegen": True,
            "capacidad_corte_energia": True,
            "autonomia_cheeger_modular": True,
            "sensibilidad_energetica_enlace": True,
            "centralidad_informacion_red": True,
        }
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                distribucion_contingencia_lodf=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                particion_autonomia_dual=True,
                metrica_biarmonica_red=True,
            )
        with self.assertRaises(ContratoViolado):
            FlujoTipado(
                **base,
                particion_autonomia_dual=True,
                distribucion_contingencia_lodf=True,
                amortiguamiento_capacitivo_red=True,
            )
        FlujoTipado(
            **base,
            particion_autonomia_dual=True,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
        )
        _sys.stderr.write(
            "MEDICION | P-311g | banderas 31 exigen su lectura previa | guarda\n"
        )

    def test_p311h_la_red_refuta_cada_campo_del_anillo_31(self) -> None:
        datos = a_dict_red(self._completa())
        mutaciones = (
            ("contingencia_aristas", [[0, 1]]),
            ("contingencia_resistencias", [[1, 1]]),
            ("contingencia_es_puente", [True] * 6),
            ("contingencia_matriz_x", [[[0, 1]]]),
            ("contingencia_lodf", [[0, 1, 0, 1]]),
            ("contingencia_flujo_base", [[0, 1]]),
            ("contingencia_simetria_x_cierra", False),
            ("contingencia_idempotencia_x_cierra", False),
            ("contingencia_diagonal_x_cierra", False),
            ("contingencia_conservacion_cierra", False),
            ("contingencia_cierra", False),
            ("contingencia_arista_critica", [0, 2]),
            ("contingencia_critica", [[0, 1, 0, 1]]),
            ("contingencia_critica_cierra", False),
            ("contingencia_lodf_cierra", False),
            ("metrica_biarmonica_componentes", [[0, 1, 2]]),
            ("metrica_biarmonica_pares", [[0, 1]]),
            ("metrica_biarmonica_distancias_cuadradas", [[0, 1]]),
            ("metrica_biarmonica_resistencias", [[0, 1]]),
            ("metrica_biarmonica_cotas", [False] * 6),
            ("metrica_biarmonica_trazas", [[1, 1]]),
            ("metrica_biarmonica_sumas", [[1, 1]]),
            ("metrica_biarmonica_suma_total", [1, 1]),
            ("metrica_biarmonica_cota_cierra", False),
            ("metrica_biarmonica_identidad_cierra", False),
            ("metrica_biarmonica_cierra", False),
            ("amortiguamiento_componentes", [[0, 1, 2]]),
            ("amortiguamiento_kirchhoff", [[1, 1]]),
            ("amortiguamiento_sumas", [[1, 1]]),
            ("amortiguamiento_amortiguamientos", [[1, 1]]),
            ("amortiguamiento_cotas", [False]),
            ("amortiguamiento_isotropias", [False]),
            ("amortiguamiento_cota_cierra", False),
            ("amortiguamiento_cierra", False),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(
            desde_dict_red(datos).digest(), self._completa().digest()
        )
        _sys.stderr.write(
            "MEDICION | P-311h | cada campo del anillo 31 refuta | %d\n"
            % len(mutaciones)
        )

    def test_p311i_el_verificador_recomputa_el_anillo_31(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("contingencia_arista_critica", [0, 2]),
            ("contingencia_lodf", [[0, 1, 0, 1]]),
            ("contingencia_conservacion_cierra", False),
            ("contingencia_cierra", False),
            ("metrica_biarmonica_suma_total", [1, 1]),
            ("metrica_biarmonica_distancias_cuadradas", [[0, 1]]),
            ("metrica_biarmonica_identidad_cierra", False),
            ("amortiguamiento_amortiguamientos", [[1, 1]]),
            ("amortiguamiento_isotropias", [False]),
            ("amortiguamiento_cierra", False),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        for bandera, previa in (
            ("distribucion_contingencia_lodf", "particion_autonomia_dual"),
            ("metrica_biarmonica_red", "distribucion_contingencia_lodf"),
            ("amortiguamiento_capacitivo_red", "metrica_biarmonica_red"),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["flujo_tipado"][previa] = False
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-311i | verificador autonomo recomputa el 31 | refuta\n"
        )

    def test_p311j_sin_banderas_el_anillo_30_no_cambia(self) -> None:
        red = self._red(4)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.distribucion_contingencia_lodf)
        self.assertIsNone(descomposicion.metrica_biarmonica_red)
        self.assertIsNone(descomposicion.amortiguamiento_capacitivo_red)
        publicada = a_dict_red(red)["descomposiciones_mobius"][0]
        for campo in (
            "contingencia_aristas",
            "contingencia_resistencias",
            "contingencia_es_puente",
            "contingencia_matriz_x",
            "contingencia_lodf",
            "contingencia_flujo_base",
            "contingencia_simetria_x_cierra",
            "contingencia_idempotencia_x_cierra",
            "contingencia_diagonal_x_cierra",
            "contingencia_conservacion_cierra",
            "contingencia_cierra",
            "contingencia_arista_critica",
            "contingencia_critica",
            "contingencia_critica_cierra",
            "contingencia_lodf_cierra",
            "metrica_biarmonica_componentes",
            "metrica_biarmonica_pares",
            "metrica_biarmonica_distancias_cuadradas",
            "metrica_biarmonica_resistencias",
            "metrica_biarmonica_cotas",
            "metrica_biarmonica_trazas",
            "metrica_biarmonica_sumas",
            "metrica_biarmonica_suma_total",
            "metrica_biarmonica_cota_cierra",
            "metrica_biarmonica_identidad_cierra",
            "metrica_biarmonica_cierra",
            "amortiguamiento_componentes",
            "amortiguamiento_kirchhoff",
            "amortiguamiento_sumas",
            "amortiguamiento_amortiguamientos",
            "amortiguamiento_cotas",
            "amortiguamiento_isotropias",
            "amortiguamiento_cota_cierra",
            "amortiguamiento_cierra",
        ):
            self.assertNotIn(campo, publicada)
        self.assertEqual(
            desde_dict_red(a_dict_red(red)).digest(), red.digest()
        )
        self.assertEqual(
            red.digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        _sys.stderr.write(
            "MEDICION | P-311j | anillo 31 apagado conserva el 30 | intacto\n"
        )


class TestRedAnillo32(_unittest.TestCase):
    """Falsadores del anillo 32: Woodbury-Schur, Devriendt y momentos."""

    _etapa = TestRedAnillo31._etapa
    _red = TestRedAnillo31._red
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K4 = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
    _K3 = ((0, 1), (0, 2), (1, 2))
    _C4 = ((0, 1), (1, 2), (2, 3), (3, 0))
    _P4 = ((0, 1), (1, 2), (2, 3))
    _K2 = ((0, 1),)
    _BARBELL = ((0, 1), (1, 2), (3, 4), (4, 5))
    _PARTIDO = ((0, 1), (1, 2), (2, 0), (3, 4))

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
        )

    def _energia(self, aristas, num_vertices, divergencia):
        incidencia = _matriz_incidencia_1(aristas, num_vertices)
        laplaciano = _laplaciano_nodal(incidencia, num_vertices)
        componentes = _componentes_del_nervio(aristas, num_vertices)
        pseudo = _pseudoinversa_laplaciana(laplaciano, componentes)
        potencial = _matriz_por_vector(pseudo, divergencia)
        gradiente = tuple(
            sum(
                (
                    incidencia[vertice][columna]
                    * potencial[vertice]
                    for vertice in range(num_vertices)
                ),
                0,
            )
            for columna in range(len(aristas))
        )
        return sum(
            (_Fraction(valor) ** 2 for valor in gradiente), _Fraction(0)
        )

    def test_p321a_la_matriz_x_es_proyeccion_ortogonal(self) -> None:
        aristas = self._K4
        distribuida = _distribucion_contingencia_lodf(aristas, 4)
        matriz = distribuida.matriz_x
        for fila in range(6):
            for columna in range(6):
                self.assertEqual(
                    matriz[fila][columna], matriz[columna][fila]
                )
                producto = sum(
                    (
                        matriz[fila][paso] * matriz[paso][columna]
                        for paso in range(6)
                    ),
                    _Fraction(0),
                )
                self.assertEqual(producto, matriz[fila][columna])
            self.assertEqual(matriz[fila][fila], _Fraction(1, 2))
        for fila in range(6):
            for columna in range(6):
                if fila != columna:
                    self.assertIn(
                        matriz[fila][columna],
                        (_Fraction(0), _Fraction(1, 4), _Fraction(-1, 4)),
                    )
        doble = _contingencia_doble_woodbury(aristas, 4)
        self.assertEqual(doble.aristas, aristas)
        self.assertEqual(len(doble.pares), 15)
        for (primera, segunda), determinante in zip(
            doble.pares, doble.determinantes
        ):
            esperado = (
                (1 - matriz[primera][primera])
                * (1 - matriz[segunda][segunda])
                - matriz[primera][segunda] * matriz[segunda][primera]
            )
            self.assertEqual(determinante, esperado)
            self.assertIn(determinante, (_Fraction(3, 16), _Fraction(1, 4)))
        self.assertEqual(doble.desconectan, (False,) * 15)
        self.assertTrue(doble.criterio_cierra)
        self.assertTrue(doble.contingencia_doble_cierra)
        _sys.stderr.write(
            "MEDICION | P-321a | X = D^T L+ D proyeccion y Delta_2 en K4 | "
            "3/16 y 1/4\n"
        )

    def test_p321b_el_criterio_de_corte_doble_es_exacto(self) -> None:
        grafos = (
            ("K4", self._K4, 4, 15, 0),
            ("K3", self._K3, 3, 3, 3),
            ("C4", self._C4, 4, 6, 6),
            ("P4", self._P4, 4, 3, 3),
            ("K2", self._K2, 2, 0, 0),
            ("V4", (), 4, 0, 0),
            ("BARBELL", self._BARBELL, 6, 6, 6),
            ("PARTIDO", self._PARTIDO, 5, 6, 6),
        )
        for nombre, aristas, k, totales, criticos in grafos:
            doble = _contingencia_doble_woodbury(aristas, k)
            self.assertEqual(len(doble.pares), totales, nombre)
            componentes = _componentes_del_nervio(aristas, k)
            for indice, (primera, segunda) in enumerate(doble.pares):
                restantes = tuple(
                    arista
                    for posicion, arista in enumerate(doble.aristas)
                    if posicion not in (primera, segunda)
                )
                descuartizada = len(
                    _componentes_del_nervio(restantes, k)
                ) > len(componentes)
                self.assertEqual(doble.desconectan[indice], descuartizada)
                self.assertEqual(
                    doble.determinantes[indice] == 0, descuartizada
                )
                self.assertEqual(
                    doble.sobrecostos[indice] is None, descuartizada
                )
            self.assertEqual(
                sum(1 for valor in doble.desconectan if valor), criticos
            )
            self.assertTrue(doble.criterio_cierra)
        k4 = _contingencia_doble_woodbury(self._K4, 4)
        self.assertEqual(
            k4.sobrecostos,
            (
                _Fraction(14, 3),
                _Fraction(26, 3),
                _Fraction(2, 3),
                _Fraction(2),
                _Fraction(1),
                _Fraction(38, 3),
                _Fraction(14, 3),
                _Fraction(4),
                _Fraction(2),
                _Fraction(5),
                _Fraction(38, 3),
                _Fraction(26, 3),
                _Fraction(14, 3),
                _Fraction(2, 3),
                _Fraction(14, 3),
            ),
        )
        self.assertEqual(k4.energia_base, _Fraction(5))
        self.assertEqual(k4.par_critico, (1, 2))
        self.assertEqual(k4.sobrecosto_critico, _Fraction(38, 3))
        _sys.stderr.write(
            "MEDICION | P-321b | Delta_2 = 0 si y solo si el par desconecta | "
            "15, 3, 6, 3, 6, 6\n"
        )

    def test_p321c_el_sobrecosto_de_woodbury_cierra(self) -> None:
        aristas = self._K4
        incidencia = _matriz_incidencia_1(aristas, 4)
        divergencia = tuple(
            sum(incidencia[vertice]) for vertice in range(4)
        )
        base = self._energia(aristas, 4, divergencia)
        doble = _contingencia_doble_woodbury(aristas, 4)
        self.assertEqual(doble.energia_base, base)
        for indice, (primera, segunda) in enumerate(doble.pares):
            restantes = tuple(
                arista
                for posicion, arista in enumerate(doble.aristas)
                if posicion not in (primera, segunda)
            )
            directo = self._energia(restantes, 4, divergencia) - base
            self.assertEqual(doble.sobrecostos[indice], directo)
        self.assertTrue(doble.sobrecosto_cierra)
        _sys.stderr.write(
            "MEDICION | P-321c | sobrecosto Woodbury contra resolucion "
            "directa | 15/15\n"
        )

    def test_p321d_la_curvatura_de_resistencia_de_devriendt(self) -> None:
        esperados = (
            ("K4", self._K4, 4, (_Fraction(2, 3),) * 4, _Fraction(8, 3)),
            ("K3", self._K3, 3, (_Fraction(3, 4),) * 3, _Fraction(9, 4)),
            ("C4", self._C4, 4, (_Fraction(2, 5),) * 4, _Fraction(8, 5)),
            ("K2", self._K2, 2, (_Fraction(1),) * 2, _Fraction(2)),
        )
        for nombre, aristas, k, kappa, total in esperados:
            curvatura = _curvatura_resistencia_devriendt(aristas, k)
            self.assertEqual(curvatura.componentes, (tuple(range(k)),), nombre)
            self.assertEqual(curvatura.curvaturas, (kappa,), nombre)
            self.assertEqual(curvatura.curvaturas_totales, (total,), nombre)
            self.assertEqual(curvatura.nodos_expuestos, (tuple(range(k)),))
            self.assertEqual(curvatura.nodos_planos, ((),))
            self.assertEqual(curvatura.identidades, (True,))
            self.assertEqual(curvatura.positividades, (True,))
            pseudo = _pseudoinversa_laplaciana(
                _laplaciano_nodal(
                    _matriz_incidencia_1(aristas, k), k
                ),
                _componentes_del_nervio(aristas, k),
            )
            matriz = [
                [
                    _Fraction(0)
                    if primera == segunda
                    else pseudo[primera][primera]
                    + pseudo[segunda][segunda]
                    - 2 * pseudo[primera][segunda]
                    for segunda in range(k)
                ]
                for primera in range(k)
            ]
            self.assertEqual(
                tuple(
                    sum(
                        (
                            matriz[fila][columna] * kappa[columna]
                            for columna in range(k)
                        ),
                        _Fraction(0),
                    )
                    for fila in range(k)
                ),
                (_Fraction(1),) * k,
            )
            self.assertTrue(curvatura.identidad_cierra)
        _sys.stderr.write(
            "MEDICION | P-321d | kappa = R_C^-1 1 en K4, K3, C4, K2 | "
            "8/3, 9/4, 8/5, 2\n"
        )

    def test_p321e_los_nodos_expuestos_y_planos(self) -> None:
        p4 = _curvatura_resistencia_devriendt(self._P4, 4)
        self.assertEqual(
            p4.curvaturas,
            ((_Fraction(1, 3), _Fraction(0), _Fraction(0), _Fraction(1, 3)),),
        )
        self.assertEqual(p4.curvaturas_totales, (_Fraction(2, 3),))
        self.assertEqual(p4.nodos_expuestos, ((0, 3),))
        self.assertEqual(p4.nodos_planos, ((1, 2),))
        aislado = _curvatura_resistencia_devriendt((), 4)
        self.assertEqual(aislado.componentes, ((0,), (1,), (2,), (3,)))
        self.assertEqual(aislado.curvaturas, ((), (), (), ()))
        self.assertEqual(
            aislado.curvaturas_totales, (_Fraction(0),) * 4
        )
        self.assertEqual(aislado.positividades, (False,) * 4)
        self.assertEqual(aislado.nodos_planos, ((0,), (1,), (2,), (3,)))
        barra = _curvatura_resistencia_devriendt(self._BARBELL, 6)
        self.assertEqual(barra.componentes, ((0, 1, 2), (3, 4, 5)))
        self.assertEqual(
            barra.curvaturas,
            (
                (_Fraction(1, 2), _Fraction(0), _Fraction(1, 2)),
                (_Fraction(1, 2), _Fraction(0), _Fraction(1, 2)),
            ),
        )
        self.assertEqual(
            barra.curvaturas_totales, (_Fraction(1), _Fraction(1))
        )
        _sys.stderr.write(
            "MEDICION | P-321e | expuestos y planos de P4 y V4 | "
            "(0,3) y (1,2)\n"
        )

    def test_p321f_los_momentos_espectrales_superiores(self) -> None:
        esperados = (
            ("K4", self._K4, 4, (3, 4), (3, 16), (3, 64), (1, 1)),
            ("K3", self._K3, 3, (2, 3), (2, 9), (2, 27), (1, 1)),
            ("C4", self._C4, 4, (5, 4), (9, 16), (17, 64), (85, 81)),
            ("P4", self._P4, 4, (5, 2), (13, 4), (41, 8), (205, 169)),
            ("K2", self._K2, 2, (1, 2), (1, 4), (1, 8), (1, 1)),
        )
        for nombre, aristas, k, t1, t2, t3, rho in esperados:
            momentos = _momentos_espectrales_superiores(aristas, k)
            self.assertEqual(
                momentos.trazas_1, (_Fraction(*t1),), nombre
            )
            self.assertEqual(
                momentos.trazas_2, (_Fraction(*t2),), nombre
            )
            self.assertEqual(
                momentos.trazas_3, (_Fraction(*t3),), nombre
            )
            self.assertEqual(
                momentos.dispersiones, (_Fraction(*rho),), nombre
            )
            self.assertTrue(momentos.cota_cierra)
            self.assertEqual(
                momentos.isotropias, (_Fraction(*rho) == 1,)
            )
        aislado = _momentos_espectrales_superiores((), 4)
        self.assertEqual(
            aislado.trazas_1, (_Fraction(0),) * 4
        )
        self.assertEqual(
            aislado.dispersiones, (_Fraction(0),) * 4
        )
        _sys.stderr.write(
            "MEDICION | P-321f | T_1, T_2, T_3 y rho en K4, K3, C4, P4, K2 | "
            "3/64, 2/27, 17/64, 41/8, 1/8\n"
        )

    def test_p321g_la_desigualdad_de_momentos_de_schatten(self) -> None:
        for nombre, aristas, k in (
            ("K4", self._K4, 4),
            ("K3", self._K3, 3),
            ("C4", self._C4, 4),
            ("P4", self._P4, 4),
            ("K2", self._K2, 2),
            ("V4", (), 4),
            ("BARBELL", self._BARBELL, 6),
            ("PARTIDO", self._PARTIDO, 5),
        ):
            momentos = _momentos_espectrales_superiores(aristas, k)
            for t1, t2, t3, rho, cota, isotropia in zip(
                momentos.trazas_1,
                momentos.trazas_2,
                momentos.trazas_3,
                momentos.dispersiones,
                momentos.cotas,
                momentos.isotropias,
            ):
                self.assertLessEqual(t2 * t2, t1 * t3, nombre)
                self.assertTrue(cota)
                if t2 != 0:
                    self.assertEqual(rho == 1, isotropia)
                    self.assertEqual(rho, t1 * t3 / (t2 * t2))
                else:
                    self.assertTrue(isotropia)
                    self.assertEqual(rho, 0)
        p4 = _momentos_espectrales_superiores(self._P4, 4)
        self.assertEqual(
            p4.trazas_2[0] ** 2, _Fraction(169, 16)
        )
        self.assertEqual(
            p4.trazas_1[0] * p4.trazas_3[0], _Fraction(205, 16)
        )
        self.assertLessEqual(_Fraction(169, 16), _Fraction(205, 16))
        _sys.stderr.write(
            "MEDICION | P-321g | T_2^2 <= T_1 T_3 y rho = 1 solo si "
            "isotropo | 169/16 <= 205/16\n"
        )

    def test_p321h_las_banderas_32_exigen_dependencias(self) -> None:
        partida = PartidaTipada("V->Z", "SKU-1", "pieza", 1, 1)
        base = {
            "partidas": (partida,),
            "descomposicion_mobius": True,
            "gram_ciclos": True,
            "gram_orientado": True,
            "hodge_ciclos": True,
            "cotas_espectrales_gram": True,
            "hodge_helmholtz": True,
            "proyector_hodge_foster": True,
            "cotas_potencia_gram": True,
            "laplaciano_foster_global": True,
            "cirugia_kirchhoff": True,
            "dualidad_matrix_tree": True,
            "zeta_espectral_laplaciano": True,
            "zeta_ihara_bass": True,
            "curvatura_ricci_forman": True,
            "operador_hashimoto": True,
            "formula_explicita_ihara": True,
            "gauss_bonnet_2d": True,
            "geodesicas_primas_ihara": True,
            "ecuacion_funcional_ihara": True,
            "hodge_simplicial_2d": True,
            "energia_dirichlet_tellegen": True,
            "capacidad_corte_energia": True,
            "autonomia_cheeger_modular": True,
            "sensibilidad_energetica_enlace": True,
            "centralidad_informacion_red": True,
            "particion_autonomia_dual": True,
            "distribucion_contingencia_lodf": True,
            "metrica_biarmonica_red": True,
            "amortiguamiento_capacitivo_red": True,
        }
        for bandera, dependencia in (
            ("contingencia_doble_woodbury", "amortiguamiento_capacitivo_red"),
            ("curvatura_resistencia_devriendt", "contingencia_doble_woodbury"),
            ("momentos_espectrales_superiores", "curvatura_resistencia_devriendt"),
        ):
            completa = dict(base)
            completa["contingencia_doble_woodbury"] = True
            completa["curvatura_resistencia_devriendt"] = True
            completa["momentos_espectrales_superiores"] = True
            FlujoTipado(**completa)
            rota = dict(completa)
            rota[dependencia] = False
            with self.assertRaises(ContratoViolado):
                FlujoTipado(**rota)
        datos = a_dict_red(self._completa())
        for bandera, dependencia in (
            ("contingencia_doble_woodbury", "amortiguamiento_capacitivo_red"),
            ("curvatura_resistencia_devriendt", "contingencia_doble_woodbury"),
            ("momentos_espectrales_superiores", "curvatura_resistencia_devriendt"),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["flujo_tipado"][dependencia] = False
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        _sys.stderr.write(
            "MEDICION | P-321h | banderas 32 en cascada | refuta\n"
        )

    def test_p321i_el_verificador_recomputa_el_anillo_32(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, self._procedencia(red))
        for campo, valor in (
            ("contingencia_doble_pares", [[0, 1]]),
            ("contingencia_doble_determinantes", [[1, 1]]),
            ("contingencia_doble_desconectan", [True] * 15),
            ("contingencia_doble_sobrecostos", None),
            ("contingencia_doble_energia_base", [1, 1]),
            ("contingencia_doble_par_critico", [0, 1]),
            ("contingencia_doble_sobrecosto_critico", [1, 1]),
            ("contingencia_doble_criterio_cierra", False),
            ("contingencia_doble_cierra", False),
            ("curvatura_resistencia_valores", [[[1, 1]] * 4]),
            ("curvatura_resistencia_totales", [[1, 1]]),
            ("curvatura_resistencia_expuestos", [[0]]),
            ("curvatura_resistencia_planos", [[1, 2, 3]]),
            ("curvatura_resistencia_identidades", [False]),
            ("curvatura_resistencia_cierra", False),
            ("momentos_espectrales_trazas_1", [[1, 1]]),
            ("momentos_espectrales_trazas_3", [[1, 1]]),
            ("momentos_espectrales_dispersiones", [[2, 1]]),
            ("momentos_espectrales_cotas", [False]),
            ("momentos_espectrales_isotropias", [False]),
            ("momentos_espectrales_cierra", False),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(
                    alterado, self._procedencia(red)
                )
        for bandera, previa in (
            ("contingencia_doble_woodbury", "amortiguamiento_capacitivo_red"),
            ("curvatura_resistencia_devriendt", "contingencia_doble_woodbury"),
            ("momentos_espectrales_superiores", "curvatura_resistencia_devriendt"),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["flujo_tipado"][previa] = False
            with self.assertRaises(ValueError):
                plantilla.verificar_red(
                    alterado, self._procedencia(red)
                )
        _sys.stderr.write(
            "MEDICION | P-321i | verificador autonomo recomputa el 32 | "
            "refuta\n"
        )

    def test_p321j_sin_banderas_el_anillo_31_no_cambia(self) -> None:
        red = self._red(4)
        descomposicion = red.descomposiciones_mobius[0]
        self.assertIsNone(descomposicion.contingencia_doble_woodbury)
        self.assertIsNone(descomposicion.curvatura_resistencia_devriendt)
        self.assertIsNone(descomposicion.momentos_espectrales_superiores)
        publicada = a_dict_red(red)["descomposiciones_mobius"][0]
        for campo in (
            "contingencia_doble_aristas",
            "contingencia_doble_pares",
            "contingencia_doble_determinantes",
            "contingencia_doble_desconectan",
            "contingencia_doble_sobrecostos",
            "contingencia_doble_energia_base",
            "contingencia_doble_par_critico",
            "contingencia_doble_sobrecosto_critico",
            "contingencia_doble_criterio_cierra",
            "contingencia_doble_sobrecosto_cierra",
            "contingencia_doble_cierra",
            "curvatura_resistencia_componentes",
            "curvatura_resistencia_valores",
            "curvatura_resistencia_totales",
            "curvatura_resistencia_expuestos",
            "curvatura_resistencia_planos",
            "curvatura_resistencia_identidades",
            "curvatura_resistencia_positividades",
            "curvatura_resistencia_identidad_cierra",
            "curvatura_resistencia_cierra",
            "momentos_espectrales_componentes",
            "momentos_espectrales_trazas_1",
            "momentos_espectrales_trazas_2",
            "momentos_espectrales_trazas_3",
            "momentos_espectrales_dispersiones",
            "momentos_espectrales_cotas",
            "momentos_espectrales_isotropias",
            "momentos_espectrales_cota_cierra",
            "momentos_espectrales_cierra",
        ):
            self.assertNotIn(campo, publicada)
        self.assertEqual(
            red.digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        completa = self._completa()
        publicada_32 = a_dict_red(completa)["descomposiciones_mobius"][0]
        for campo in (
            "contingencia_doble_pares",
            "contingencia_doble_determinantes",
            "contingencia_doble_sobrecostos",
            "curvatura_resistencia_valores",
            "curvatura_resistencia_totales",
            "momentos_espectrales_trazas_1",
            "momentos_espectrales_trazas_2",
            "momentos_espectrales_trazas_3",
            "momentos_espectrales_dispersiones",
        ):
            self.assertIn(campo, publicada_32)
        self.assertEqual(
            desde_dict_red(a_dict_red(completa)).digest(),
            completa.digest(),
        )
        self.assertEqual(
            completa.digest(),
            "8cd8f7fe764609b13b9497d45d250980a25f2947e517c31b9a6fc611f9ac5bac",
        )
        _sys.stderr.write(
            "MEDICION | P-321j | anillo 32 apagado conserva el 31 | intacto\n"
        )


class TestRedAnillo33(_unittest.TestCase):
    """Falsadores del anillo 33: Foster, Kemeny y Braess."""

    _etapa = TestRedAnillo31._etapa
    _red = TestRedAnillo31._red
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K4 = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
    _K3 = ((0, 1), (0, 2), (1, 2))
    _C4 = ((0, 1), (1, 2), (2, 3), (3, 0))
    _P4 = ((0, 1), (1, 2), (2, 3))
    _K13 = ((2, 0), (2, 1), (2, 3))
    _PAW = ((2, 0), (2, 1), (2, 3), (0, 1))

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
        )

    def test_p331a_la_identidad_de_foster_cierra_por_componente(self) -> None:
        for aristas, num_vertices, objetivo in (
            (self._K4, 4, 3),
            (self._K3, 3, 2),
            (self._C4, 4, 3),
            (self._P4, 4, 3),
            (self._K13, 4, 3),
        ):
            metrica = _metrica_resistencia_foster(aristas, num_vertices)
            self.assertEqual(metrica.traza_x, _Fraction(objetivo))
            self.assertEqual(metrica.traza_objetivo, _Fraction(objetivo))
            self.assertTrue(metrica.foster_cierra)
            self.assertTrue(metrica.metrica_cierra)
            for componente, suma in zip(
                metrica.componentes, metrica.foster_componentes
            ):
                self.assertEqual(suma, _Fraction(len(componente) - 1))
            self.assertEqual(
                sum(metrica.foster_componentes, _Fraction(0)),
                _Fraction(objetivo),
            )
        _sys.stderr.write(
            "MEDICION | P-331a | Tr(X) = suma R_e = n - c por componente | "
            "K4=3 K3=2 C4=3 P4=3 K13=3\n"
        )

    def test_p331b_el_defecto_de_corte_anula_solo_si_separa(self) -> None:
        k4 = _metrica_resistencia_foster(self._K4, 4)
        self.assertEqual(set(k4.defectos_corte), {_Fraction(1, 2)})
        self.assertFalse(any(k4.separaciones_estrictas))
        p4 = _metrica_resistencia_foster(self._P4, 4)
        defectos = dict(zip(p4.separaciones, p4.defectos_corte))
        self.assertEqual(defectos[(1, 0, 2)], _Fraction(0))
        self.assertEqual(defectos[(1, 0, 3)], _Fraction(0))
        self.assertEqual(defectos[(0, 1, 3)], _Fraction(2))
        estrella = _metrica_resistencia_foster(self._K13, 4)
        separa = dict(zip(estrella.separaciones, estrella.defectos_corte))
        self.assertEqual(separa[(2, 0, 1)], _Fraction(0))
        self.assertEqual(separa[(2, 0, 3)], _Fraction(0))
        self.assertEqual(separa[(0, 1, 2)], _Fraction(2))
        for metrica in (p4, estrella):
            for defecto, estricta in zip(
                metrica.defectos_corte,
                metrica.separaciones_estrictas,
            ):
                self.assertGreaterEqual(defecto, 0)
                self.assertEqual(defecto == 0, estricta)
        _sys.stderr.write(
            "MEDICION | P-331b | delta_R = 0 si y solo si v separa | "
            "P4 (1;0,2)=0 K13 (2;0,1)=0 K4 todo 1/2\n"
        )

    def test_p331c_la_recurrencia_del_impacto_se_cumple(self) -> None:
        k4 = _tiempos_impacto_kemeny(self._K4, 4)
        self.assertTrue(k4.recurrencia_cierra)
        self.assertTrue(k4.tiempos_cierran)
        self.assertEqual(set(k4.tiempos_directos), {_Fraction(3)})
        k3 = _tiempos_impacto_kemeny(self._K3, 3)
        self.assertEqual(set(k3.tiempos_directos), {_Fraction(2)})
        self.assertEqual(set(k3.tiempos_inversos), {_Fraction(2)})
        _sys.stderr.write(
            "MEDICION | P-331c | (P H)_uv = H_uv - 1 | K4 H=3 K3 H=2\n"
        )

    def test_p331d_la_conmutacion_y_el_kemeny_no_dependen_del_origen(
        self,
    ) -> None:
        for aristas, num_vertices in (
            (self._C4, 4),
            (self._P4, 4),
            (self._K13, 4),
        ):
            tiempos = _tiempos_impacto_kemeny(aristas, num_vertices)
            self.assertTrue(tiempos.conmutacion_cierra)
            self.assertTrue(tiempos.kemeny_cierra)
            grado_total = 2 * len(aristas)
            for conmutacion, resistencia in zip(
                tiempos.conmutaciones,
                tiempos.resistencias,
            ):
                self.assertEqual(
                    conmutacion,
                    _Fraction(grado_total) * resistencia,
                )
        p4 = _tiempos_impacto_kemeny(self._P4, 4)
        self.assertEqual(
            p4.conmutaciones[0],
            _Fraction(2 * 3) * p4.resistencias[0],
        )
        _sys.stderr.write(
            "MEDICION | P-331d | H_uv + H_vu = 2W R_uv y K no depende de u | "
            "C4 P4 K13\n"
        )

    def test_p331e_la_constante_de_kemeny_es_exacta(self) -> None:
        esperados = (
            (self._K4, 4, _Fraction(9, 4)),
            (self._K3, 3, _Fraction(4, 3)),
            (self._C4, 4, _Fraction(5, 2)),
            (self._P4, 4, _Fraction(19, 6)),
            (self._K13, 4, _Fraction(5, 2)),
            (self._PAW, 4, _Fraction(61, 24)),
        )
        for aristas, num_vertices, valor in esperados:
            tiempos = _tiempos_impacto_kemeny(aristas, num_vertices)
            self.assertEqual(tiempos.kemeny_componentes, (valor,))
        _sys.stderr.write(
            "MEDICION | P-331e | Kemeny exacto | K4=9/4 K3=4/3 C4=5/2 "
            "P4=19/6 K13=5/2 pata=61/24\n"
        )

    def test_p331f_el_indice_de_kirchhoff_es_n_por_la_traza(self) -> None:
        esperados = (
            (self._K4, 4, _Fraction(3)),
            (self._K3, 3, _Fraction(2)),
            (self._C4, 4, _Fraction(5)),
            (self._P4, 4, _Fraction(10)),
            (self._K13, 4, _Fraction(9)),
            (self._PAW, 4, _Fraction(19, 3)),
        )
        for aristas, num_vertices, valor in esperados:
            tiempos = _tiempos_impacto_kemeny(aristas, num_vertices)
            self.assertEqual(tiempos.kirchhoff, valor)
        _sys.stderr.write(
            "MEDICION | P-331f | K_f = n T_1 | K4=3 K3=2 C4=5 P4=10 "
            "K13=9 pata=19/3\n"
        )

    def test_p331g_la_sensibilidad_al_retirar_una_arista_es_cerrada(
        self,
    ) -> None:
        for aristas, num_vertices, valor in (
            (self._K4, 4, _Fraction(1)),
            (self._K3, 3, _Fraction(2)),
            (self._C4, 4, _Fraction(5)),
        ):
            sensibilidad = _sensibilidad_kirchhoff_braess(
                aristas, num_vertices
            )
            self.assertTrue(sensibilidad.retiro_cierra)
            self.assertEqual(
                set(sensibilidad.retiro_sensibilidades), {valor}
            )
            self.assertEqual(set(sensibilidad.retiro_directos), {valor})
            self.assertGreater(valor, 0)
        estrella = _sensibilidad_kirchhoff_braess(self._K13, 4)
        self.assertEqual(estrella.retiros, ())
        _sys.stderr.write(
            "MEDICION | P-331g | Delta K_f(-e) = m d_biharm^2/(1-R_e) | "
            "K4=1 K3=2 C4=5\n"
        )

    def test_p331h_la_sensibilidad_al_anadir_una_arista_es_cerrada(
        self,
    ) -> None:
        ciclo = _sensibilidad_kirchhoff_braess(self._C4, 4)
        self.assertTrue(ciclo.anadido_cierra)
        self.assertEqual(ciclo.anadidos, ((0, 2), (1, 3)))
        self.assertEqual(
            set(ciclo.anadido_sensibilidades), {_Fraction(-1)}
        )
        linea = _sensibilidad_kirchhoff_braess(self._P4, 4)
        self.assertEqual(
            linea.anadidos, ((0, 2), (0, 3), (1, 3))
        )
        self.assertEqual(
            linea.anadido_sensibilidades,
            (_Fraction(-11, 3), _Fraction(-5), _Fraction(-11, 3)),
        )
        self.assertTrue(linea.anadido_cierra)
        _sys.stderr.write(
            "MEDICION | P-331h | Delta K_f(+f) = -m d_biharm^2/(1+R) < 0 | "
            "C4 -1 P4 -11/3 -5 -11/3\n"
        )

    def test_p331i_el_detector_de_braess_encuentra_la_pata(self) -> None:
        sensibilidad = _sensibilidad_kirchhoff_braess(self._K13, 4)
        self.assertEqual(sensibilidad.braess, ((0, 1), (0, 3), (1, 3)))
        self.assertEqual(sensibilidad.testigo, (0, 1))
        self.assertEqual(sensibilidad.kf_antes, _Fraction(9))
        self.assertEqual(sensibilidad.kf_despues, _Fraction(19, 3))
        self.assertEqual(sensibilidad.delta_kf, _Fraction(-8, 3))
        self.assertEqual(sensibilidad.kemeny_antes, _Fraction(5, 2))
        self.assertEqual(sensibilidad.kemeny_despues, _Fraction(61, 24))
        self.assertEqual(sensibilidad.delta_kemeny, _Fraction(1, 24))
        self.assertTrue(sensibilidad.braess_cierra)
        self.assertTrue(sensibilidad.sensibilidad_cierra)
        _sys.stderr.write(
            "MEDICION | P-331i | Braess K13+(0,1) -> pata | "
            "K_f -8/3 Kemeny +1/24\n"
        )

    def test_p331j_la_cascada_y_la_no_regresion_se_conservan(self) -> None:
        base_32 = dict(
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
        )
        with self.assertRaises(ContratoViolado):
            self._red(4, metrica_resistencia_foster=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, tiempos_impacto_kemeny=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, sensibilidad_kirchhoff_braess=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                **base_32,
                metrica_resistencia_foster=True,
                sensibilidad_kirchhoff_braess=True,
            )
        red = self._completa()
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        for campo in (
            "foster_traza",
            "foster_objetivo",
            "foster_separaciones",
            "foster_defectos",
            "kemeny_kirchhoff",
            "kemeny_valores",
            "braess_testigo",
            "braess_delta_kemeny",
            "sensibilidad_kirchhoff_cierra",
        ):
            self.assertIn(campo, publicada)
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        plantilla.verificar_red(datos, procedencia)
        for campo, valor in (
            ("foster_traza", [4, 1]),
            ("foster_objetivo", [4, 1]),
            ("foster_componentes", [[2, 1]]),
            ("foster_defectos", [[1, 1]]),
            ("foster_separaciones_estrictas", [True] * 12),
            ("foster_cierra", False),
            ("metrica_resistencia_cierra", False),
            ("kemeny_kirchhoff", [4, 1]),
            ("kemeny_valores", [[2, 1]]),
            ("kemeny_tiempos_directos", [[1, 1]]),
            ("kemeny_conmutaciones", [[1, 1]]),
            ("kemeny_cierra", False),
            ("tiempos_impacto_cierra", False),
            ("kirchhoff_retiro_sensibilidades", [[2, 1]]),
            ("kirchhoff_anadidos", [[0, 1]]),
            ("braess_testigo", [0, 1]),
            ("braess_delta_kemeny", [1, 24]),
            ("sensibilidad_kirchhoff_cierra", False),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
        for bandera, previa in (
            ("metrica_resistencia_foster", "momentos_espectrales_superiores"),
            ("tiempos_impacto_kemeny", "metrica_resistencia_foster"),
            ("sensibilidad_kirchhoff_braess", "tiempos_impacto_kemeny"),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["flujo_tipado"][previa] = False
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
        mutada = _json.loads(_json.dumps(datos))
        mutada["descomposiciones_mobius"][0]["foster_traza"] = [4, 1]
        with self.assertRaises(ContratoViolado):
            desde_dict_red(mutada)
        sin_banderas = self._red(4)
        for campo in (
            "foster_traza",
            "kemeny_kirchhoff",
            "braess_testigo",
        ):
            self.assertNotIn(
                campo,
                a_dict_red(sin_banderas)["descomposiciones_mobius"][0],
            )
        self.assertEqual(
            sin_banderas.digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        completa_32 = self._red(4, **base_32)
        self.assertEqual(
            completa_32.digest(),
            "8cd8f7fe764609b13b9497d45d250980a25f2947e517c31b9a6fc611f9ac5bac",
        )
        _sys.stderr.write(
            "MEDICION | P-331j | cascada 33 y no regresion 5-32 | "
            "intacta\n"
        )


class TestRedAnillo34(_unittest.TestCase):
    """Falsadores del anillo 34: energia por arista, impedancia y Cheeger."""

    _etapa = TestRedAnillo31._etapa
    _red = TestRedAnillo31._red
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K4 = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
    _K3 = ((0, 1), (0, 2), (1, 2))
    _C4 = ((0, 1), (1, 2), (2, 3), (3, 0))
    _P4 = ((0, 1), (1, 2), (2, 3))
    _P3 = ((0, 1), (1, 2))
    _K13 = ((2, 0), (2, 1), (2, 3))
    _PAW = ((2, 0), (2, 1), (2, 3), (0, 1))
    _K2 = ((0, 1),)

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
        )

    def _atribucion(self):
        return _atribucion_energia_kirchhoff(self._PAW, 4)

    def test_p341a_la_corriente_al_cuadrado_suma_la_energia(self) -> None:
        for aristas, num_vertices in (
            (self._K4, 4),
            (self._K3, 3),
            (self._C4, 4),
            (self._P4, 4),
        ):
            energia = _atribucion_energia_kirchhoff(aristas, num_vertices)
            self.assertTrue(energia.corriente_cierra)
            self.assertTrue(energia.energia_cierra)
            self.assertTrue(energia.atribucion_cierra)
            self.assertEqual(energia.corrientes, energia.energias)
            componente = energia.componentes[0]
            _orden, _componentes, _grados, pseudo = _pseudo_de_la_red(
                aristas, num_vertices
            )
            cuadrado = _cuadrado_de_la_pseudo(pseudo)
            for (primero, segundo), valor in zip(
                energia.aristas, energia.energias
            ):
                self.assertEqual(
                    valor,
                    _Fraction(len(componente))
                    * _distancia_biarmonica_cuadrada(
                        cuadrado, primero, segundo
                    ),
                )
            self.assertEqual(
                sum(energia.energias, _Fraction(0)),
                sum(energia.kirchhoff, _Fraction(0)),
            )
        k4 = _atribucion_energia_kirchhoff(self._K4, 4)
        self.assertEqual(set(k4.corrientes), {_Fraction(1, 2)})
        c4 = _atribucion_energia_kirchhoff(self._C4, 4)
        self.assertEqual(set(c4.corrientes), {_Fraction(5, 4)})
        p4 = _atribucion_energia_kirchhoff(self._P4, 4)
        self.assertEqual(p4.corrientes, (_Fraction(3), _Fraction(4), _Fraction(3)))
        _sys.stderr.write(
            "MEDICION | P-341a | suma_(s<t) (i_e^st)^2 = n_C d_biharm^2(e) | "
            "K4=1/2 C4=5/4 P4=(3,4,3)\n"
        )

    def test_p341b_la_atribucion_es_una_particion_de_la_unidad(self) -> None:
        casos = {
            (self._K4, 4): (1, _Fraction(1, 6), _Fraction(3)),
            (self._K3, 3): (1, _Fraction(1, 3), _Fraction(2)),
            (self._C4, 4): (1, _Fraction(1, 4), _Fraction(5)),
            (self._P4, 4): (1, None, _Fraction(10)),
            (self._K13, 4): (1, _Fraction(1, 3), _Fraction(9)),
            (self._PAW, 4): (1, None, _Fraction(19, 3)),
            (self._P3, 3): (1, _Fraction(1, 2), _Fraction(4)),
            (self._K2, 2): (1, _Fraction(1), _Fraction(1)),
        }
        for (aristas, num_vertices), (componentes, eta, kirchhoff) in casos.items():
            energia = _atribucion_energia_kirchhoff(aristas, num_vertices)
            self.assertEqual(len(energia.componentes), componentes)
            self.assertEqual(sum(energia.sumas, _Fraction(0)), _Fraction(componentes))
            for suma in energia.sumas:
                self.assertEqual(suma, _Fraction(1))
            if eta is not None:
                self.assertEqual(set(energia.atribuciones), {eta})
            self.assertEqual(sum(energia.kirchhoff, _Fraction(0)), kirchhoff)
            self.assertEqual(energia.kirchhoff, energia.objetivos)
        p4 = _atribucion_energia_kirchhoff(self._P4, 4)
        self.assertEqual(
            p4.atribuciones,
            (_Fraction(3, 10), _Fraction(2, 5), _Fraction(3, 10)),
        )
        pata = _atribucion_energia_kirchhoff(self._PAW, 4)
        self.assertEqual(
            pata.atribuciones,
            (
                _Fraction(8, 57),
                _Fraction(11, 57),
                _Fraction(11, 57),
                _Fraction(9, 19),
            ),
        )
        _sys.stderr.write(
            "MEDICION | P-341b | sum_e eta_e = 1 por componente | "
            "K4=1/6 P4=(3/10,2/5,3/10) pata=(8/57,11/57,11/57,9/19)\n"
        )

    def test_p341c_el_singleton_recupera_la_resistencia_ordinaria(self) -> None:
        for aristas, num_vertices in (
            (self._K4, 4),
            (self._K3, 3),
            (self._C4, 4),
            (self._P4, 4),
            (self._K13, 4),
            (self._PAW, 4),
            (self._K2, 2),
        ):
            impedancia = _impedancia_multiterminal(aristas, num_vertices)
            self.assertTrue(impedancia.singleton_cierra)
            self.assertTrue(impedancia.impedancia_cierra)
            self.assertEqual(len(impedancia.pares), len(impedancia.directos))
            for par, directo in zip(
                impedancia.pares, impedancia.directos
            ):
                self.assertLess(par[0], par[1])
                self.assertGreater(directo, 0)
        k4 = _impedancia_multiterminal(self._K4, 4)
        valores = {
            par: valor
            for par, valor in zip(k4.terminales, k4.resistencias)
            if len(par[0]) == 1 and len(par[1]) == 1
        }
        self.assertEqual(set(valores.values()), {_Fraction(1, 2)})
        _sys.stderr.write(
            "MEDICION | P-341c | R_eff({u},{v}) = R_uv | K4 todo 1/2\n"
        )

    def test_p341d_la_impedancia_multiterminal_es_exacta(self) -> None:
        k4 = _impedancia_multiterminal(self._K4, 4)
        valores = dict(zip(k4.terminales, k4.resistencias))
        self.assertEqual(valores[((0,), (1,))], _Fraction(1, 2))
        self.assertEqual(
            valores[((0, 1), (2, 3))], _Fraction(1, 4)
        )
        c4 = _impedancia_multiterminal(self._C4, 4)
        valores_c4 = dict(zip(c4.terminales, c4.resistencias))
        self.assertEqual(valores_c4[((0,), (2,))], _Fraction(1))
        self.assertEqual(
            valores_c4[((0, 1), (2, 3))], _Fraction(1, 2)
        )
        self.assertGreaterEqual(
            valores[((0,), (1,))], valores[((0, 1), (2, 3))]
        )
        self.assertGreaterEqual(
            valores_c4[((0,), (2,))], valores_c4[((0, 1), (2, 3))]
        )
        _sys.stderr.write(
            "MEDICION | P-341d | KKT R_eff(A,B)=a-b | "
            "K4 1/2>=1/4 C4 1>=1/2\n"
        )

    def test_p341e_la_monotonia_de_rayleigh_y_la_conductancia_cierran(
        self,
    ) -> None:
        for aristas, num_vertices in (
            (self._K4, 4),
            (self._C4, 4),
            (self._P4, 4),
            (self._K13, 4),
        ):
            impedancia = _impedancia_multiterminal(aristas, num_vertices)
            self.assertTrue(impedancia.rayleigh_cierra)
            self.assertTrue(impedancia.conductancia_cierra)
            self.assertGreater(impedancia.comparaciones, 0)
            for valor, conductancia in zip(
                impedancia.resistencias, impedancia.conductancias
            ):
                self.assertGreater(valor, 0)
                self.assertEqual(valor * conductancia, _Fraction(1))
            for indice, (primera, segunda) in enumerate(
                impedancia.terminales
            ):
                for otro, (primera_otra, segunda_otra) in enumerate(
                    impedancia.terminales
                ):
                    if not set(primera) <= set(primera_otra):
                        continue
                    if not set(segunda) <= set(segunda_otra):
                        continue
                    self.assertLessEqual(
                        impedancia.resistencias[otro],
                        impedancia.resistencias[indice],
                    )
        _sys.stderr.write(
            "MEDICION | P-341e | Rayleigh R(A',B') <= R(A,B) y C_eff=1/R_eff | "
            "cierra\n"
        )

    def test_p341f_la_constante_de_cheeger_es_exacta(self) -> None:
        for aristas, num_vertices, objetivo in (
            (self._K4, 4, _Fraction(2)),
            (self._K3, 3, _Fraction(2)),
            (self._C4, 4, _Fraction(1)),
            (self._P4, 4, _Fraction(1, 2)),
            (self._K13, 4, _Fraction(1)),
            (self._PAW, 4, _Fraction(1)),
            (self._P3, 3, _Fraction(1)),
            (self._K2, 2, _Fraction(1)),
        ):
            corte = _cheeger_resistivo_corte(aristas, num_vertices)
            self.assertEqual(corte.valores, (objetivo,))
            self.assertTrue(corte.cheeger_cierra)
            for frontera, valor in zip(
                corte.fronteras,
                corte.resistencias,
            ):
                self.assertEqual(valor, _Fraction(1, frontera))
                self.assertLessEqual(valor, _Fraction(1))
        _sys.stderr.write(
            "MEDICION | P-341f | h = min |dS|/|S| | "
            "K4=2 K3=2 C4=1 P4=1/2 K13=1 pata=1 P3=1 K2=1\n"
        )

    def test_p341g_el_sandwich_y_la_equipotencia_del_corte_cierran(
        self,
    ) -> None:
        for aristas, num_vertices in (
            (self._K4, 4),
            (self._C4, 4),
            (self._P4, 4),
            (self._K13, 4),
            (self._PAW, 4),
        ):
            corte = _cheeger_resistivo_corte(aristas, num_vertices)
            self.assertTrue(corte.sandwich_cierra)
            self.assertTrue(corte.equipotencia_cierra)
            self.assertGreater(len(corte.conjuntos), 0)
            for inferior, valor, superior, equipotencial in zip(
                corte.inferiores,
                corte.resistencias,
                corte.superiores,
                corte.equipotenciales,
            ):
                self.assertLessEqual(inferior, valor)
                self.assertLessEqual(valor, superior)
                self.assertEqual(valor, inferior)
                self.assertTrue(equipotencial)
                self.assertEqual(equipotencial, valor == inferior)
            for conjunto, componente, frontera in zip(
                corte.conjuntos,
                corte.componentes_de_corte,
                corte.fronteras,
            ):
                self.assertLessEqual(
                    len(conjunto),
                    len(corte.componentes[componente]) // 2,
                )
                self.assertGreaterEqual(frontera, 1)
        p4 = _cheeger_resistivo_corte(self._P4, 4)
        self.assertEqual(
            p4.inferiores,
            tuple(_Fraction(1, cantidad) for cantidad in p4.fronteras),
        )
        _sys.stderr.write(
            "MEDICION | P-341g | 1/|dS| <= R_eff <= promedio | "
            "igualdad si y solo si corte equipotencial\n"
        )

    def test_p341h_la_cascada_y_la_serializacion_del_anillo_cierran(
        self,
    ) -> None:
        base_33 = dict(
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
        )
        with self.assertRaises(ContratoViolado):
            self._red(4, atribucion_energia_kirchhoff=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, impedancia_multiterminal=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, cheeger_resistivo_corte=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                **base_33,
                impedancia_multiterminal=True,
            )
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                **base_33,
                atribucion_energia_kirchhoff=True,
                cheeger_resistivo_corte=True,
            )
        red = self._completa()
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        for campo in (
            "atribucion_aristas",
            "atribucion_energias",
            "atribucion_atribuciones",
            "atribucion_kirchhoff",
            "impedancia_terminales",
            "impedancia_resistencias",
            "impedancia_conductancias",
            "impedancia_rayleigh_cierra",
            "cheeger_valores",
            "cheeger_fronteras",
            "cheeger_resistencias",
            "cheeger_sandwich_cierra",
        ):
            self.assertIn(campo, publicada)
        for bandera, previa in (
            (
                "atribucion_energia_kirchhoff",
                "sensibilidad_kirchhoff_braess",
            ),
            ("impedancia_multiterminal", "atribucion_energia_kirchhoff"),
            ("cheeger_resistivo_corte", "impedancia_multiterminal"),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["flujo_tipado"][previa] = False
            with self.assertRaises(ValueError):
                self._plantilla().verificar_red(alterado, self._procedencia(red))
        sin_banderas = self._red(4)
        for campo in (
            "atribucion_aristas",
            "impedancia_terminales",
            "cheeger_valores",
        ):
            self.assertNotIn(
                campo,
                a_dict_red(sin_banderas)["descomposiciones_mobius"][0],
            )
        _sys.stderr.write(
            "MEDICION | P-341h | cascada 34 y campos publicados | cierra\n"
        )

    def test_p341i_el_verificador_autonomo_recomputa_cada_campo(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        procedencia = self._procedencia(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, procedencia)
        mutaciones = (
            ("atribucion_aristas", [[0, 1]]),
            ("atribucion_energias", [[1, 1]]),
            ("atribucion_corrientes", [[1, 1]]),
            ("atribucion_atribuciones", [[1, 1]]),
            ("atribucion_sumas", [[1, 2]]),
            ("atribucion_kirchhoff", [[1, 1]]),
            ("atribucion_objetivos", [[1, 1]]),
            ("atribucion_trazas", [[1, 1]]),
            ("atribucion_corriente_cierra", False),
            ("atribucion_energia_cierra", False),
            ("atribucion_cierra", False),
            ("impedancia_terminales", [[[0], [1]]]),
            ("impedancia_resistencias", [[1, 1]]),
            ("impedancia_conductancias", [[1, 1]]),
            ("impedancia_pares", [[0, 1]]),
            ("impedancia_directos", [[1, 1]]),
            ("impedancia_comparaciones", 0),
            ("impedancia_singleton_cierra", False),
            ("impedancia_conductancia_cierra", False),
            ("impedancia_rayleigh_cierra", False),
            ("impedancia_cierra", False),
            ("cheeger_valores", [[1, 1]]),
            ("cheeger_conjuntos", [[0]]),
            ("cheeger_componentes_de_corte", [0]),
            ("cheeger_fronteras", [1]),
            ("cheeger_resistencias", [[1, 1]]),
            ("cheeger_inferiores", [[1, 1]]),
            ("cheeger_superiores", [[1, 1]]),
            ("cheeger_sandwich", [False]),
            ("cheeger_equipotenciales", [False]),
            ("cheeger_cierra", False),
            ("cheeger_sandwich_cierra", False),
            ("cheeger_equipotencia_cierra", False),
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(
            desde_dict_red(datos).digest(), red.digest()
        )
        _sys.stderr.write(
            "MEDICION | P-341i | verificador autonomo refuta %d campos y "
            "rehash | ContratoViolado\n" % len(mutaciones)
        )

    def test_p341j_la_no_regresion_de_los_anillos_5_a_33_es_intacta(
        self,
    ) -> None:
        sin_banderas = self._red(4)
        self.assertEqual(
            sin_banderas.digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        completa_32 = self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
        )
        self.assertEqual(
            completa_32.digest(),
            "8cd8f7fe764609b13b9497d45d250980a25f2947e517c31b9a6fc611f9ac5bac",
        )
        completa_33 = self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
        )
        self.assertEqual(
            completa_33.digest(),
            "f323ff5d862f6d37cb31e2e639bba17ade4ef014d2fffceb5bda52a5ec576732",
        )
        _sys.stderr.write(
            "MEDICION | P-341j | anillos 5-33 intactos byte a byte | "
            "3 digests\n"
        )


class TestRedAnillo35(_unittest.TestCase):
    """Falsadores del anillo 35: participacion, Foster y platonicas."""

    _red = TestRedAnillo31._red
    _etapa = TestRedAnillo31._etapa
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K4 = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
    _C4 = ((0, 1), (1, 2), (2, 3), (3, 0))
    _P4 = ((0, 1), (1, 2), (2, 3))
    _P3 = ((0, 1), (1, 2))
    _K13 = ((2, 0), (2, 1), (2, 3))
    _PAW = ((2, 0), (2, 1), (2, 3), (0, 1))
    _K2 = ((0, 1),)
    _TET = _K4
    _CUBE = (
        (0, 1),
        (0, 2),
        (0, 4),
        (1, 3),
        (1, 5),
        (2, 3),
        (2, 6),
        (3, 7),
        (4, 5),
        (4, 6),
        (5, 7),
        (6, 7),
    )
    _OCT = tuple(
        (primero, segundo)
        for primero in range(6)
        for segundo in range(primero + 1, 6)
        if primero // 2 != segundo // 2
    )
    _ICO = tuple(
        [(0, 1 + indice) for indice in range(5)]
        + [(1 + indice, 1 + (indice + 1) % 5) for indice in range(5)]
        + [(6 + indice, 6 + (indice + 1) % 5) for indice in range(5)]
        + [(11, 6 + indice) for indice in range(5)]
        + [(1 + indice, 6 + indice) for indice in range(5)]
        + [(1 + indice, 6 + (indice - 1) % 5) for indice in range(5)]
    )
    _DOD = tuple(
        [(indice, (indice + 1) % 5) for indice in range(5)]
        + [(15 + indice, 15 + (indice + 1) % 5) for indice in range(5)]
        + [(5 + indice, 5 + (indice + 1) % 10) for indice in range(10)]
        + [(indice, 5 + 2 * indice) for indice in range(5)]
        + [(15 + indice, 5 + (2 * indice + 1) % 10) for indice in range(5)]
    )

    _div_ico = None
    _div_dod = None
    _dual_ico = None
    _dual_dod = None
    _dual_tet = None
    _dual_cubo = None
    _dual_oct = None

    @classmethod
    def setUpClass(cls) -> None:
        cls._div_ico = _divergencia_foster_kirchhoff(cls._ICO, 12)
        cls._div_dod = _divergencia_foster_kirchhoff(cls._DOD, 20)
        cls._dual_tet = _dualidad_platonicas(cls._TET, 4)
        cls._dual_cubo = _dualidad_platonicas(cls._CUBE, 8)
        cls._dual_oct = _dualidad_platonicas(cls._OCT, 6)
        cls._dual_ico = _dualidad_platonicas(cls._ICO, 12)
        cls._dual_dod = _dualidad_platonicas(cls._DOD, 20)

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
        )

    @staticmethod
    def _divide(poli, factor):
        resto = [int(valor) for valor in poli]
        grado = len(factor) - 1
        cociente = [0] * (len(resto) - grado)
        for posicion in range(len(resto) - 1, grado - 1, -1):
            coeficiente = resto[posicion] // factor[-1]
            cociente[posicion - grado] = coeficiente
            for indice, valor in enumerate(factor):
                resto[posicion - grado + indice] -= coeficiente * valor
        return cociente, resto

    def test_p351a_la_participacion_biarmonica_es_una_particion(self) -> None:
        casos = (
            (self._K4, 4),
            (self._C4, 4),
            (self._P4, 4),
            (self._P3, 3),
            (self._K13, 4),
            (self._PAW, 4),
            (self._K2, 2),
            (self._ICO, 12),
            (self._DOD, 20),
        )
        for aristas, num_vertices in casos:
            participacion = _participacion_biarmonica(aristas, num_vertices)
            atribucion = _atribucion_energia_kirchhoff(aristas, num_vertices)
            self.assertTrue(participacion.participacion_cierra)
            self.assertTrue(participacion.foster_cierra)
            self.assertTrue(participacion.variacion_cierra)
            self.assertEqual(
                participacion.participaciones, atribucion.atribuciones
            )
            self.assertEqual(
                participacion.foster, participacion.foster
            )
            for suma in participacion.sumas:
                self.assertEqual(suma, _Fraction(1))
            for suma in participacion.sumas_foster:
                self.assertEqual(suma, _Fraction(1))
            for indice, componente in enumerate(participacion.componentes):
                locales = [
                    valor
                    for (primero, _segundo), valor in zip(
                        participacion.aristas,
                        participacion.participaciones,
                    )
                    if primero in componente
                ]
                cuadrado_suma = sum(
                    (valor * valor for valor in locales), _Fraction(0)
                )
                self.assertEqual(
                    participacion.numeros_efectivos[indice],
                    _Fraction(1) / cuadrado_suma,
                )
                self.assertEqual(
                    participacion.concentraciones[indice],
                    max(locales) / min(locales),
                )
        k4 = _participacion_biarmonica(self._K4, 4)
        self.assertEqual(k4.numeros_efectivos, (_Fraction(6),))
        self.assertEqual(k4.concentraciones, (_Fraction(1),))
        p4 = _participacion_biarmonica(self._P4, 4)
        self.assertEqual(
            p4.participaciones,
            (_Fraction(3, 10), _Fraction(2, 5), _Fraction(3, 10)),
        )
        self.assertEqual(p4.numeros_efectivos, (_Fraction(50, 17),))
        self.assertEqual(p4.concentraciones, (_Fraction(4, 3),))
        self.assertEqual(p4.variaciones, (_Fraction(1, 15),))
        self.assertEqual(p4.chi_cuadrados, (_Fraction(1, 50),))
        pata = _participacion_biarmonica(self._PAW, 4)
        self.assertEqual(
            pata.participaciones,
            (
                _Fraction(8, 57),
                _Fraction(11, 57),
                _Fraction(11, 57),
                _Fraction(9, 19),
            ),
        )
        self.assertEqual(pata.numeros_efectivos, (_Fraction(361, 115),))
        self.assertEqual(pata.concentraciones, (_Fraction(27, 8),))
        self.assertEqual(pata.variaciones, (_Fraction(8, 57),))
        self.assertEqual(pata.chi_cuadrados, (_Fraction(35, 361),))
        _sys.stderr.write(
            "MEDICION | P-351a | eta_e = d_biharm^2/T1 y particion | "
            "P4=(3/10,2/5,3/10) N=50/17 rho=4/3\n"
        )

    def test_p351b_la_ley_de_foster_suma_n_menos_1(self) -> None:
        for aristas, num_vertices in (
            (self._K4, 4),
            (self._C4, 4),
            (self._P4, 4),
            (self._K13, 4),
            (self._PAW, 4),
            (self._ICO, 12),
            (self._DOD, 20),
        ):
            participacion = _participacion_biarmonica(aristas, num_vertices)
            _orden, componentes, _grados, pseudo = _pseudo_de_la_red(
                aristas, num_vertices
            )
            for indice, componente in enumerate(componentes):
                tamano = len(componente)
                resistencias = []
                for (primero, segundo), phi in zip(
                    participacion.aristas, participacion.foster
                ):
                    if primero not in componente:
                        continue
                    resistencia = (
                        pseudo[primero][primero]
                        + pseudo[segundo][segundo]
                        - 2 * pseudo[primero][segundo]
                    )
                    resistencias.append(resistencia)
                    self.assertEqual(
                        phi, resistencia / _Fraction(tamano - 1)
                    )
                self.assertEqual(
                    sum(resistencias, _Fraction(0)),
                    _Fraction(tamano - 1),
                )
                self.assertEqual(
                    participacion.sumas_foster[indice], _Fraction(1)
                )
        _sys.stderr.write(
            "MEDICION | P-351b | phi_e = R_eff/(n-1) y sum R_eff = n-1 | "
            "cierra\n"
        )

    def test_p351c_la_divergencia_foster_detecta_la_anisotropia(self) -> None:
        for aristas, num_vertices, isotropa in (
            (self._K4, 4, True),
            (self._C4, 4, True),
            (self._P4, 4, True),
            (self._P3, 3, True),
            (self._K13, 4, True),
            (self._PAW, 4, False),
            (self._K2, 2, True),
            (self._ICO, 12, True),
            (self._DOD, 20, True),
        ):
            divergencia = _divergencia_foster_kirchhoff(
                aristas, num_vertices
            )
            self.assertTrue(divergencia.foster_cierra)
            self.assertTrue(divergencia.divergencia_cierra)
            self.assertTrue(divergencia.isotropia_cierra)
            self.assertEqual(divergencia.isotropias, (isotropa,))
            for indice, componente in enumerate(divergencia.componentes):
                cantidad = sum(
                    1
                    for primero, _segundo in divergencia.aristas
                    if primero in componente
                )
                uniforme = _Fraction(1, cantidad)
                self.assertEqual(
                    divergencia.uniformes[indice], uniforme
                )
                self.assertEqual(
                    divergencia.isotropias[indice],
                    divergencia.variaciones[indice] == 0,
                )
                self.assertEqual(
                    divergencia.isotropias[indice],
                    divergencia.chi_cuadrados[indice] == 0,
                )
                self.assertEqual(
                    divergencia.isotropias[indice],
                    divergencia.desviaciones[indice] == 0,
                )
        pata = _divergencia_foster_kirchhoff(self._PAW, 4)
        self.assertEqual(pata.variaciones, (_Fraction(1, 12),))
        self.assertEqual(pata.chi_cuadrados, (_Fraction(1, 27),))
        self.assertEqual(pata.desviaciones, (_Fraction(1, 12),))
        self.assertEqual(
            pata.foster,
            (
                _Fraction(2, 9),
                _Fraction(2, 9),
                _Fraction(2, 9),
                _Fraction(1, 3),
            ),
        )
        self.assertEqual(self._div_ico.foster, tuple([_Fraction(1, 30)] * 30))
        self.assertEqual(self._div_dod.foster, tuple([_Fraction(1, 30)] * 30))
        self.assertEqual(
            sum(self._div_ico.foster, _Fraction(0)), _Fraction(1)
        )
        self.assertEqual(
            sum(self._div_dod.foster, _Fraction(0)), _Fraction(1)
        )
        _sys.stderr.write(
            "MEDICION | P-351c | isotropia = (TV=0) = (chi2=0) | "
            "pata TV=1/12 chi2=1/27 ICO/DOD uniforme\n"
        )

    def test_p351d_la_dualidad_platonicas_intercambia_los_solidos(
        self,
    ) -> None:
        casos = {
            "tetraedro": (self._dual_tet, (4, 6, 3, 4, 4, 3)),
            "cubo": (self._dual_cubo, (8, 12, 5, 6, 6, 7)),
            "octaedro": (self._dual_oct, (6, 12, 7, 8, 8, 5)),
            "icosaedro": (self._dual_ico, (12, 30, 19, 20, 20, 11)),
            "dodecaedro": (self._dual_dod, (20, 30, 11, 12, 12, 19)),
        }
        for nombre, (dualidad, firma) in casos.items():
            self.assertEqual(
                (
                    dualidad.vertices[0],
                    dualidad.aristas[0],
                    dualidad.betti[0],
                    dualidad.caras[0],
                    dualidad.vertices_duales[0],
                    dualidad.betti_dual[0],
                ),
                firma,
                nombre,
            )
            self.assertTrue(dualidad.euler_cierra)
            self.assertTrue(dualidad.reducido_cierra)
            self.assertEqual(dualidad.vertices[0] - dualidad.aristas[0] + dualidad.caras[0], 2)
            self.assertEqual(dualidad.caras[0], dualidad.betti[0] + 1)
        tet = self._dual_tet
        self.assertEqual(tet.vertices, tet.vertices_duales)
        self.assertEqual(tet.betti, tet.betti_dual)
        cubo, octaedro = self._dual_cubo, self._dual_oct
        self.assertEqual(cubo.vertices_duales, octaedro.vertices)
        self.assertEqual(cubo.betti_dual, octaedro.betti)
        self.assertEqual(octaedro.vertices_duales, cubo.vertices)
        self.assertEqual(octaedro.betti_dual, cubo.betti)
        ico, dod = self._dual_ico, self._dual_dod
        self.assertEqual((ico.betti[0], ico.vertices[0] - 1), (19, 11))
        self.assertEqual((dod.betti[0], dod.vertices[0] - 1), (11, 19))
        self.assertEqual((ico.vertices[0], ico.betti[0]), (dod.vertices_duales[0], dod.betti_dual[0]))
        self.assertEqual((dod.vertices[0], dod.betti[0]), (ico.vertices_duales[0], ico.betti_dual[0]))
        _sys.stderr.write(
            "MEDICION | P-351d | dualidad planar ICO<->DOD TET autodual | "
            "beta1 19<->11\n"
        )

    def test_p351e_el_cheeger_de_las_platonicas_es_exacto(self) -> None:
        for dualidad, h, dmax in (
            (self._dual_tet, _Fraction(2), 3),
            (self._dual_cubo, _Fraction(1), 3),
            (self._dual_oct, _Fraction(2), 4),
            (self._dual_ico, _Fraction(5, 3), 5),
            (self._dual_dod, _Fraction(3, 5), 3),
        ):
            self.assertEqual(dualidad.cheegers, (h,))
            self.assertEqual(dualidad.grados_maximos, (dmax,))
            self.assertEqual(
                dualidad.inferiores, (h * h / _Fraction(2 * dmax),)
            )
            self.assertEqual(dualidad.superiores, (2 * h,))
            self.assertLessEqual(dualidad.inferiores[0], dualidad.testigos[0])
            self.assertLessEqual(
                dualidad.testigos[0], dualidad.superiores[0]
            )
        self.assertEqual(self._dual_ico.testigos, (_Fraction(10, 3),))
        self.assertEqual(self._dual_dod.testigos, (_Fraction(6, 5),))
        _sys.stderr.write(
            "MEDICION | P-351e | h exacto por fuerza bruta | "
            "ICO=5/3 DOD=3/5\n"
        )

    def test_p351f_el_sandwich_se_certifica_sin_aproximar_la_raiz(
        self,
    ) -> None:
        casos = (
            (self._dual_ico, 10, 20, _Fraction(5, 18), _Fraction(10, 3)),
            (self._dual_dod, 6, 4, _Fraction(3, 50), _Fraction(6, 5)),
        )
        for dualidad, lineal, constante, inferior, superior in casos:
            self.assertEqual(dualidad.inferiores, (inferior,))
            self.assertEqual(dualidad.superiores, (superior,))
            self.assertEqual(dualidad.psd, (True,))
            self.assertEqual(dualidad.sandwich, (True,))
            self.assertTrue(dualidad.psd_cierra)
            self.assertTrue(dualidad.sandwich_cierra)
            reducido = dualidad.reducidos[0]
            self.assertEqual(reducido[-1], 1)
            self.assertEqual(len(reducido), dualidad.vertices[0])
            factor = (constante, -lineal, 1)
            _cociente, resto = self._divide(reducido, factor)
            self.assertEqual(
                resto, [0] * len(reducido), "el factor cuadratico no divide"
            )
            discriminante = lineal * lineal - 4 * constante
            self.assertEqual(discriminante, 20)
            self.assertNotEqual(
                _math.isqrt(discriminante) ** 2, discriminante
            )
            izquierda = _Fraction(lineal) - 2 * inferior
            self.assertGreater(izquierda, 0)
            self.assertGreater(izquierda * izquierda, discriminante)
            derecha = _Fraction(lineal) - 2 * superior
            if derecha > 0:
                self.assertLess(derecha * derecha, discriminante)
        _sys.stderr.write(
            "MEDICION | P-351f | P~ factor t^2-10t+20 / t^2-6t+4 | "
            "lambda2=5-sqrt5 y 3-sqrt5 sin aproximar\n"
        )

    def test_p351g_la_cascada_y_la_serializacion_del_anillo_cierran(
        self,
    ) -> None:
        base_34 = dict(
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
        )
        with self.assertRaises(ContratoViolado):
            self._red(4, participacion_biarmonica=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, divergencia_foster_kirchhoff=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, dualidad_platonicas=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, **base_34, divergencia_foster_kirchhoff=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, **base_34, dualidad_platonicas=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                **base_34,
                participacion_biarmonica=True,
                dualidad_platonicas=True,
            )
        red = self._completa()
        datos = a_dict_red(red)
        publicada = datos["descomposiciones_mobius"][0]
        for campo in (
            "participacion_valores",
            "participacion_numeros_efectivos",
            "participacion_concentraciones",
            "participacion_variaciones",
            "participacion_chi_cuadrados",
            "divergencia_uniformes",
            "divergencia_variaciones",
            "divergencia_chi_cuadrados",
            "divergencia_desviaciones",
            "divergencia_isotropias",
            "dualidad_betti",
            "dualidad_vertices_duales",
            "dualidad_reducidos",
            "dualidad_cheegers",
            "dualidad_inferiores",
            "dualidad_superiores",
            "dualidad_psd",
            "dualidad_sandwich",
        ):
            self.assertIn(campo, publicada)
        for bandera in (
            "participacion_biarmonica",
            "divergencia_foster_kirchhoff",
            "dualidad_platonicas",
        ):
            self.assertIs(datos["flujo_tipado"][bandera], True)
        for bandera, previa in (
            ("participacion_biarmonica", "cheeger_resistivo_corte"),
            ("divergencia_foster_kirchhoff", "participacion_biarmonica"),
            ("dualidad_platonicas", "divergencia_foster_kirchhoff"),
        ):
            alterado = _json.loads(_json.dumps(datos))
            alterado["flujo_tipado"][previa] = False
            with self.assertRaises(ValueError):
                self._plantilla().verificar_red(
                    alterado, self._procedencia(red)
                )
        sin_banderas = self._red(4)
        for campo in (
            "participacion_valores",
            "divergencia_desviaciones",
            "dualidad_cheegers",
        ):
            self.assertNotIn(
                campo,
                a_dict_red(sin_banderas)["descomposiciones_mobius"][0],
            )
        _sys.stderr.write(
            "MEDICION | P-351g | cascada 35 y campos publicados | cierra\n"
        )

    def test_p351h_el_verificador_autonomo_recomputa_cada_campo(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        procedencia = self._procedencia(red)
        plantilla = self._plantilla()
        plantilla.verificar_red(datos, procedencia)
        booleanos = (
            "participacion_cierra",
            "participacion_foster_cierra",
            "participacion_variacion_cierra",
            "divergencia_foster_cierra",
            "divergencia_cierra",
            "divergencia_isotropia_cierra",
            "dualidad_euler_cierra",
            "dualidad_reducido_cierra",
            "dualidad_psd_cierra",
            "dualidad_sandwich_cierra",
        )
        mutaciones = [
            (campo, False)
            for campo in booleanos
        ]
        mutaciones.extend(
            (
                ("participacion_componentes", [[0]]),
                ("participacion_aristas", [[0, 1]]),
                ("participacion_valores", [[1, 7]]),
                ("participacion_foster", [[1, 7]]),
                ("participacion_sumas", [[1, 2]]),
                ("participacion_sumas_foster", [[1, 2]]),
                ("participacion_numeros_efectivos", [[1, 2]]),
                ("participacion_concentraciones", [[2, 1]]),
                ("participacion_variaciones", [[1, 2]]),
                ("participacion_chi_cuadrados", [[1, 2]]),
                ("divergencia_componentes", [[0]]),
                ("divergencia_aristas", [[0, 1]]),
                ("divergencia_foster", [[1, 7]]),
                ("divergencia_uniformes", [[1, 7]]),
                ("divergencia_sumas", [[1, 2]]),
                ("divergencia_variaciones", [[1, 2]]),
                ("divergencia_chi_cuadrados", [[1, 2]]),
                ("divergencia_desviaciones", [[1, 2]]),
                ("divergencia_isotropias", [False]),
                ("dualidad_componentes", [[0]]),
                ("dualidad_vertices", [5]),
                ("dualidad_aristas", [7]),
                ("dualidad_betti", [2]),
                ("dualidad_caras", [3]),
                ("dualidad_vertices_duales", [3]),
                ("dualidad_betti_dual", [2]),
                ("dualidad_reducidos", [[2]]),
                ("dualidad_grados_maximos", [2]),
                ("dualidad_cheegers", [[1, 2]]),
                ("dualidad_inferiores", [[1, 2]]),
                ("dualidad_superiores", [[1, 2]]),
                ("dualidad_testigos", [[1, 2]]),
                ("dualidad_psd", [False]),
                ("dualidad_sandwich", [False]),
            )
        )
        for campo, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            alterado["descomposiciones_mobius"][0][campo] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(
            desde_dict_red(datos).digest(), red.digest()
        )
        _sys.stderr.write(
            "MEDICION | P-351h | verificador autonomo refuta %d campos y "
            "rehash | ContratoViolado\n" % len(mutaciones)
        )

    def test_p351i_la_no_regresion_del_anillo_34_es_intacta(self) -> None:
        base_33 = dict(
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
        )
        self.assertEqual(
            self._red(4).digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        self.assertEqual(
            self._red(4, **base_33).digest(),
            "f323ff5d862f6d37cb31e2e639bba17ade4ef014d2fffceb5bda52a5ec576732",
        )
        completa_34 = self._red(
            4,
            **base_33,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
        )
        self.assertEqual(
            completa_34.digest(),
            "44e8ca6c4075788d5538ce2e5a4ce60745cab6bb46f1a7b60a46ba332152b89a",
        )
        _sys.stderr.write(
            "MEDICION | P-351i | anillos 5-34 intactos byte a byte | "
            "3 digests\n"
        )

    def test_p351j_el_verificador_refuta_una_mutacion_de_un_byte(
        self,
    ) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        alterado = _json.loads(_json.dumps(datos))
        valores = alterado["descomposiciones_mobius"][0][
            "participacion_valores"
        ]
        self.assertEqual(valores[0], [1, 6])
        valores[0] = [1, 7]
        with self.assertRaises(ValueError):
            self._plantilla().verificar_red(
                alterado, self._procedencia(red)
            )
        alterado["digest_red"] = _hashlib.sha256(
            _json.dumps(
                alterado,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-351j | mutacion de un byte rehasheada | "
            "ContratoViolado\n"
        )


class TestRedAnillo36(_unittest.TestCase):
    """Falsadores del anillo 36: Kirchhoff, Vieta y dualidad resistiva."""

    _red = TestRedAnillo31._red
    _etapa = TestRedAnillo31._etapa
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K3 = ((0, 1), (1, 2), (2, 0))
    _K4 = TestRedAnillo35._K4
    _C4 = TestRedAnillo35._C4
    _P4 = TestRedAnillo35._P4
    _P3 = TestRedAnillo35._P3
    _K13 = TestRedAnillo35._K13
    _PAW = TestRedAnillo35._PAW
    _K2 = TestRedAnillo35._K2
    _TET = TestRedAnillo35._TET
    _CUBE = TestRedAnillo35._CUBE
    _OCT = TestRedAnillo35._OCT
    _ICO = TestRedAnillo35._ICO
    _DOD = TestRedAnillo35._DOD

    _PLATONICAS = (
        ("tetraedro", _TET, 4, 16, 8, _Fraction(1, 2)),
        ("cubo", _CUBE, 8, 384, 224, _Fraction(7, 12)),
        ("octaedro", _OCT, 6, 384, 160, _Fraction(5, 12)),
        ("icosaedro", _ICO, 12, 5184000, 1900800, _Fraction(11, 30)),
        ("dodecaedro", _DOD, 20, 5184000, 3283200, _Fraction(19, 30)),
    )

    _VIETA = (
        ("tetraedro", _TET, 4, _Fraction(3, 4), 3, _Fraction(3, 16)),
        ("cubo", _CUBE, 8, _Fraction(29, 12), _Fraction(58, 3), _Fraction(139, 144)),
        ("octaedro", _OCT, 6, _Fraction(13, 12), _Fraction(13, 2), _Fraction(35, 144)),
        ("icosaedro", _ICO, 12, _Fraction(7, 3), 28, _Fraction(53, 90)),
        ("dodecaedro", _DOD, 20, _Fraction(137, 15), _Fraction(548, 3), _Fraction(3197, 450)),
    )

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
            arboles_generadores_kirchhoff=True,
            invariantes_vieta_espectrales=True,
            dualidad_resistiva_planar=True,
        )

    def _concatenadas(self):
        aristas: list = []
        desplazamiento = 0
        for _clase, grafo, numero, *_resto in self._PLATONICAS:
            aristas.extend(
                (primero + desplazamiento, segundo + desplazamiento)
                for primero, segundo in grafo
            )
            desplazamiento += numero
        return tuple(aristas), desplazamiento

    def test_p361a_matrix_tree_cuenta_los_arboles_y_marca_puentes(
        self,
    ) -> None:
        casos = (
            (self._K3, 3, 3, (2, 2, 2), (False, False, False)),
            (self._C4, 4, 4, (3, 3, 3, 3), (False,) * 4),
            (self._P4, 4, 1, (1, 1, 1), (True, True, True)),
            (self._P3, 3, 1, (1, 1), (True, True)),
            (self._K13, 4, 1, (1, 1, 1), (True, True, True)),
            (self._PAW, 4, 3, (2, 2, 2, 3), (False, False, False, True)),
            (self._K2, 2, 1, (1,), (True,)),
        )
        for aristas, numero, total, contribuciones, puentes in casos:
            conteo = _arboles_generadores_kirchhoff(aristas, numero)
            self.assertEqual(
                conteo.totales, (total,), (aristas, numero)
            )
            self.assertEqual(
                conteo.decomposiciones, contribuciones, (aristas, numero)
            )
            self.assertEqual(conteo.puentes, puentes, (aristas, numero))
            self.assertTrue(conteo.arboles_cierra)
            self.assertTrue(conteo.descomposicion_cierra)
            self.assertTrue(conteo.ley_cierra)
            self.assertTrue(conteo.puente_cierra)
        _sys.stderr.write(
            "MEDICION | P-361a | Matrix-Tree exacto en 7 grafos y puentes | "
            "int\n"
        )

    def test_p361b_la_descomposicion_por_arista_cierra(self) -> None:
        casos = (
            (self._K3, 3),
            (self._C4, 4),
            (self._P4, 4),
            (self._PAW, 4),
            (self._TET, 4),
            (self._CUBE, 8),
            (self._OCT, 6),
            (self._ICO, 12),
            (self._DOD, 20),
        )
        for aristas, numero in casos:
            conteo = _arboles_generadores_kirchhoff(aristas, numero)
            self.assertTrue(conteo.descomposicion_cierra)
            self.assertTrue(conteo.ley_cierra)
            for indice, (primero, segundo) in enumerate(
                conteo.aristas_ordenadas
            ):
                total = conteo.totales[conteo.aristas_componente[indice]]
                contribucion = conteo.decomposiciones[indice]
                self.assertIsInstance(contribucion, int)
                self.assertEqual(
                    contribucion,
                    total * conteo.resistencias[indice],
                )
                self.assertEqual(
                    conteo.sumas[conteo.aristas_componente[indice]],
                    conteo.esperadas[conteo.aristas_componente[indice]],
                )
        _sys.stderr.write(
            "MEDICION | P-361b | tau_e = tau * R_eff y suma (n-1)tau | "
            "int\n"
        )

    def test_p361c_el_numero_de_arboles_de_las_platonicas(self) -> None:
        for clase, grafo, numero, total, _contribucion, _resistencia in (
            self._PLATONICAS
        ):
            conteo = _arboles_generadores_kirchhoff(grafo, numero)
            self.assertEqual(
                conteo.totales, (total,), clase
            )
            self.assertEqual(
                conteo.sumas, ((numero - 1) * total,), clase
            )
        _sys.stderr.write(
            "MEDICION | P-361c | tau(TET,CUBO,OCT,ICO,DOD) = "
            "16,384,384,5184000,5184000 | int\n"
        )

    def test_p361d_el_producto_de_autovalores_es_n_tau(self) -> None:
        for clase, grafo, numero, total, _contribucion, _resistencia in (
            self._PLATONICAS
        ):
            vieta = _invariantes_vieta_espectrales(grafo, numero)
            self.assertEqual(vieta.productos, (numero * total,), clase)
            self.assertEqual(vieta.totales, (total,), clase)
            self.assertTrue(vieta.producto_cierra)
            reducido = vieta.reducidos[0]
            self.assertEqual(len(reducido), numero)
            self.assertEqual(reducido[-1], 1)
            self.assertEqual(
                reducido[0], ((-1) ** (numero - 1)) * numero * total
            )
        _sys.stderr.write(
            "MEDICION | P-361d | |P~_L(0)| = red[0] = n*tau | int\n"
        )

    def test_p361e_la_traza_inversa_y_la_constante_de_kemeny(self) -> None:
        for clase, grafo, numero, traza, kemeny, _segundo in self._VIETA:
            vieta = _invariantes_vieta_espectrales(grafo, numero)
            self.assertEqual(vieta.trazas_inversas, (traza,), clase)
            self.assertEqual(vieta.kemenys, (kemeny,), clase)
            self.assertEqual(vieta.kemenys, vieta.kemenys_directos, clase)
            self.assertEqual(
                vieta.kemenys[0], _Fraction(numero) * traza, clase
            )
            reducido = vieta.reducidos[0]
            self.assertEqual(
                traza, _Fraction(-reducido[1], reducido[0]), clase
            )
            self.assertTrue(vieta.traza_cierra)
            self.assertTrue(vieta.kemeny_cierra)
        _sys.stderr.write(
            "MEDICION | P-361e | T1 y K_f de las cinco platonicas | "
            "Fraction\n"
        )

    def test_p361f_el_segundo_momento_inverso_cierra(self) -> None:
        for clase, grafo, numero, _traza, _kemeny, segundo in self._VIETA:
            vieta = _invariantes_vieta_espectrales(grafo, numero)
            self.assertEqual(
                vieta.segundos_momentos, (segundo,), clase
            )
            self.assertEqual(
                vieta.segundos_momentos, vieta.segundos_directos, clase
            )
            reducido = vieta.reducidos[0]
            calculado = _Fraction(
                reducido[1] * reducido[1]
                - 2 * reducido[0] * reducido[2],
                reducido[0] * reducido[0],
            )
            self.assertEqual(calculado, segundo, clase)
            self.assertTrue(vieta.momento_cierra)
        _sys.stderr.write(
            "MEDICION | P-361f | T2 = sum 1/lambda^2 | Fraction\n"
        )

    def test_p361g_la_dualidad_resistiva_intercambia_las_leyes(
        self,
    ) -> None:
        aristas, numero = self._concatenadas()
        dualidad = _dualidad_resistiva_planar(aristas, numero)
        self.assertEqual(
            dualidad.clases,
            ("tetraedro", "cubo", "octaedro", "icosaedro", "dodecaedro"),
        )
        self.assertEqual(dualidad.pares, ((0, 0), (1, 2), (3, 4)))
        self.assertTrue(dualidad.uniformidad_cierra)
        self.assertTrue(dualidad.descomposicion_cierra)
        self.assertTrue(dualidad.tau_dual_cierra)
        self.assertTrue(dualidad.resistencia_dual_cierra)
        self.assertTrue(dualidad.arista_dual_cierra)
        self.assertEqual(
            dualidad.totales, (16, 384, 384, 5184000, 5184000)
        )
        _sys.stderr.write(
            "MEDICION | P-361g | tau=tau*, R+R*=1, tau_e+tau_e*=tau | int\n"
        )

    def test_p361h_la_resistencia_uniforme_de_cada_solido(self) -> None:
        for clase, grafo, numero, total, contribucion, resistencia in (
            self._PLATONICAS
        ):
            conteo = _arboles_generadores_kirchhoff(grafo, numero)
            self.assertEqual(
                set(conteo.resistencias), {resistencia}, clase
            )
            self.assertEqual(
                set(conteo.decomposiciones), {contribucion}, clase
            )
            self.assertEqual(contribucion, total * resistencia, clase)
        _sys.stderr.write(
            "MEDICION | P-361h | R uniforme y tau_e por solido | Fraction\n"
        )

    def test_p361i_la_no_regresion_de_los_anillos_34_y_35(self) -> None:
        base_34 = dict(
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
        )
        self.assertEqual(
            self._red(4).digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        self.assertEqual(
            self._red(4, **base_34).digest(),
            "44e8ca6c4075788d5538ce2e5a4ce60745cab6bb46f1a7b60a46ba332152b89a",
        )
        anillo_35 = self._red(
            4,
            **base_34,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
        )
        self.assertEqual(
            anillo_35.digest(),
            "4082107052100eb66adbae1bdf1b4422471e3004123cdc0d68b62466ee6a1dea",
        )
        self.assertEqual(
            self._completa().digest(),
            "05e2c231c62b61daf006f7b02bb05b0f0757df4df92dfd8e1858b57b0ba79790",
        )
        _sys.stderr.write(
            "MEDICION | P-361i | anillos 5-35 intactos byte a byte | "
            "4 digests\n"
        )

    def test_p361j_el_verificador_refuta_una_mutacion_de_un_byte(
        self,
    ) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        alterado = _json.loads(_json.dumps(datos))
        valores = alterado["descomposiciones_mobius"][0][
            "arboles_decomposiciones"
        ]
        self.assertEqual(valores[0], 8)
        valores[0] = 9
        with self.assertRaises(ValueError):
            self._plantilla().verificar_red(
                alterado, self._procedencia(red)
            )
        alterado["digest_red"] = _hashlib.sha256(
            _json.dumps(
                alterado,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(ContratoViolado):
            desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-361j | mutacion de un byte rehasheada | "
            "ContratoViolado\n"
        )


class TestRedAnillo37(_unittest.TestCase):
    """Falsadores del anillo 37: transferencia, Newton-Girard y Euler."""

    _red = TestRedAnillo36._red
    _etapa = TestRedAnillo36._etapa
    _plantilla = TestRedAnillo36._plantilla
    _procedencia = TestRedAnillo36._procedencia
    _concatenadas = TestRedAnillo36._concatenadas

    _K3 = TestRedAnillo36._K3
    _K4 = TestRedAnillo36._K4
    _C4 = TestRedAnillo36._C4
    _P4 = TestRedAnillo36._P4
    _P3 = TestRedAnillo36._P3
    _K13 = TestRedAnillo36._K13
    _PAW = TestRedAnillo36._PAW
    _K2 = TestRedAnillo36._K2
    _TET = TestRedAnillo36._TET
    _CUBE = TestRedAnillo36._CUBE
    _OCT = TestRedAnillo36._OCT
    _ICO = TestRedAnillo36._ICO
    _DOD = TestRedAnillo36._DOD

    _PLATONICAS = (
        ("tetraedro", _TET, 4, 3, (12, 48, 192, 768)),
        ("cubo", _CUBE, 8, 5, (24, 96, 432, 2112)),
        ("octaedro", _OCT, 6, 7, (24, 120, 624, 3360)),
        ("icosaedro", _ICO, 12, 19, (60, 360, 2280, 14880)),
        ("dodecaedro", _DOD, 20, 11, (60, 240, 1080, 5160)),
    )

    _ESPECTRO = (
        ("tetraedro", _TET, 4, _Fraction(3, 4), 3),
        ("cubo", _CUBE, 8, _Fraction(29, 12), _Fraction(58, 3)),
        ("octaedro", _OCT, 6, _Fraction(13, 12), _Fraction(13, 2)),
        ("icosaedro", _ICO, 12, _Fraction(7, 3), 28),
        ("dodecaedro", _DOD, 20, _Fraction(137, 15), _Fraction(548, 3)),
    )

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
            arboles_generadores_kirchhoff=True,
            invariantes_vieta_espectrales=True,
            dualidad_resistiva_planar=True,
            impedancia_transferencia_kirchhoff=True,
            momentos_newton_girard=True,
            euler_resistivo_platonicos=True,
        )

    def test_p371a_la_impedancia_de_transferencia_cierra(self) -> None:
        casos = (
            (self._K3, 3),
            (self._K4, 4),
            (self._C4, 4),
            (self._P4, 4),
            (self._K13, 4),
            (self._PAW, 4),
            (self._K2, 2),
            (self._TET, 4),
            (self._CUBE, 8),
            (self._OCT, 6),
            (self._ICO, 12),
            (self._DOD, 20),
        )
        for aristas, numero in casos:
            transferencia = _impedancia_transferencia_kirchhoff(
                aristas, numero
            )
            self.assertTrue(transferencia.contraccion_cierra, aristas)
            self.assertTrue(transferencia.diagonal_cierra, aristas)
            self.assertTrue(transferencia.idempotencia_cierra, aristas)
            self.assertTrue(transferencia.traza_cierra, aristas)
            self.assertTrue(transferencia.ortogonalidad_cierra, aristas)
            self.assertEqual(
                transferencia.trazas_corte, (numero - 1,), aristas
            )
            for indice in range(len(transferencia.aristas_ordenadas)):
                componente = transferencia.aristas_componente[indice]
                self.assertEqual(
                    transferencia.deleciones[indice]
                    + transferencia.contracciones[indice],
                    transferencia.totales[componente],
                    (aristas, indice),
                )
        _sys.stderr.write(
            "MEDICION | P-371a | Z_edge = B^T L^+ B y "
            "tau = tau(C\\\\e) + tau(C/e) | int\n"
        )

    def test_p371b_la_ortogonalidad_de_kirchhoff_en_ciclos(self) -> None:
        aristas, numero = self._concatenadas()
        transferencia = _impedancia_transferencia_kirchhoff(
            aristas, numero
        )
        self.assertEqual(
            transferencia.ciclos_fundamentales, (3, 5, 7, 19, 11)
        )
        self.assertEqual(
            transferencia.residuos_ciclo, (0, 0, 0, 0, 0)
        )
        self.assertTrue(transferencia.ortogonalidad_cierra)
        tetra = _impedancia_transferencia_kirchhoff(self._TET, 4)
        matriz = tetra.impedancias
        tamano = 6
        for paso in range(tamano):
            self.assertEqual(
                matriz[paso * tamano + paso], _Fraction(1, 2)
            )
        _sys.stderr.write(
            "MEDICION | P-371b | sum_f sigma(f) Z_{e,f} = 0 en toda base "
            "de ciclos | Fraction\n"
        )

    def test_p371c_newton_girard_reproduce_las_trazas(self) -> None:
        for clase, grafo, numero, _ciclos, potencias in self._PLATONICAS:
            newton = _momentos_newton_girard(grafo, numero)
            self.assertEqual(newton.potencias, (potencias,), clase)
            self.assertEqual(
                newton.potencias, newton.potencias_directas, clase
            )
            self.assertTrue(newton.newton_cierra, clase)
            self.assertEqual(newton.vertices, (numero,), clase)
        _sys.stderr.write(
            "MEDICION | P-371c | p_k = c1..c4 por Newton-Girard | int\n"
        )

    def test_p371d_la_isotropia_iguala_solo_en_los_completos(self) -> None:
        casos = (
            (self._K2, 2, True),
            (self._K3, 3, True),
            (self._K4, 4, True),
            (self._C4, 4, False),
            (self._P4, 4, False),
            (self._PAW, 4, False),
            (self._TET, 4, True),
            (self._CUBE, 8, False),
            (self._OCT, 6, False),
            (self._ICO, 12, False),
            (self._DOD, 20, False),
        )
        for aristas, numero, completo in casos:
            newton = _momentos_newton_girard(aristas, numero)
            self.assertEqual(newton.completos, (completo,), aristas)
            self.assertEqual(newton.igualdades, (completo,), aristas)
            self.assertTrue(newton.isotropias[0], aristas)
            self.assertTrue(newton.isotropia_cierra, aristas)
        k4 = _momentos_newton_girard(self._K4, 4)
        self.assertEqual(k4.productos_isotropia, (_Fraction(9),))
        self.assertEqual(k4.cotas, (9,))
        cubo = _momentos_newton_girard(self._CUBE, 8)
        self.assertEqual(cubo.productos_isotropia, (_Fraction(58),))
        self.assertEqual(cubo.cotas, (49,))
        _sys.stderr.write(
            "MEDICION | P-371d | tr(L) T1 >= (n-1)^2, igualdad iff K_n | "
            "Fraction\n"
        )

    def test_p371e_el_euler_resistivo_de_los_pares_duales(self) -> None:
        aristas, numero = self._concatenadas()
        euler = _euler_resistivo_platonicos(aristas, numero)
        self.assertEqual(
            euler.clases,
            ("tetraedro", "cubo", "octaedro", "icosaedro", "dodecaedro"),
        )
        self.assertEqual(euler.pares, ((0, 0), (1, 2), (3, 4)))
        self.assertEqual(euler.lados, (6, 12, 30))
        self.assertEqual(euler.euler, (2, 2, 2))
        self.assertEqual(euler.sumas_resistencia, (6, 12, 30))
        self.assertEqual(euler.caras, (4, 6, 8, 20, 12))
        self.assertTrue(euler.euler_cierra)
        self.assertTrue(euler.resistencia_dual_cierra)
        self.assertTrue(euler.platonicas_cierra)
        self.assertTrue(euler.kemeny_cierra)
        _sys.stderr.write(
            "MEDICION | P-371e | sum (R_e + R_e*) = |E| = V + F - 2 | int\n"
        )

    def test_p371f_el_espectro_de_kirchhoff_de_las_platonicas(self) -> None:
        aristas, numero = self._concatenadas()
        euler = _euler_resistivo_platonicos(aristas, numero)
        esperadas = tuple(clase for clase, _g, _n, _t, _k in self._ESPECTRO)
        self.assertEqual(euler.clases, esperadas)
        self.assertEqual(
            euler.trazas_inversas,
            tuple(traza for _c, _g, _n, traza, _k in self._ESPECTRO),
        )
        self.assertEqual(
            euler.kemenys,
            tuple(kemeny for _c, _g, _n, _t, kemeny in self._ESPECTRO),
        )
        for indice, (_c, _g, tamano, traza, _k) in enumerate(
            self._ESPECTRO
        ):
            self.assertEqual(
                euler.kemenys[indice], _Fraction(tamano) * traza
            )
        self.assertTrue(euler.kemeny_cierra)
        propio = _euler_resistivo_platonicos(self._TET, 4)
        self.assertEqual(propio.pares, ((0, 0),))
        self.assertEqual(propio.trazas_inversas, (_Fraction(3, 4),))
        with self.assertRaises(ContratoViolado):
            _euler_resistivo_platonicos(self._CUBE, 8)
        with self.assertRaises(ContratoViolado):
            _euler_resistivo_platonicos(self._ICO, 12)
        _sys.stderr.write(
            "MEDICION | P-371f | T1 y K_f exactos de las cinco solidos | "
            "Fraction\n"
        )

    def test_p371g_la_cascada_de_indicadores_es_estricta(self) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, impedancia_transferencia_kirchhoff=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, momentos_newton_girard=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, euler_resistivo_platonicos=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                dualidad_resistiva_planar=True,
                momentos_newton_girard=True,
            )
        red = self._completa()
        cuerpo = a_dict_red(red)
        self.assertTrue(
            cuerpo["flujo_tipado"]["impedancia_transferencia_kirchhoff"]
        )
        self.assertTrue(
            cuerpo["flujo_tipado"]["momentos_newton_girard"]
        )
        self.assertTrue(
            cuerpo["flujo_tipado"]["euler_resistivo_platonicos"]
        )
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for prefijo in (
            "impedancia_transferencia_",
            "newton_girard_",
            "euler_resistivo_",
        ):
            self.assertTrue(
                any(
                    clave.startswith(prefijo)
                    for clave in descomposicion
                ),
                prefijo,
            )
        _sys.stderr.write(
            "MEDICION | P-371g | cascada 37a -> 37b -> 37c estricta | "
            "ContratoViolado\n"
        )

    def test_p371h_la_no_regresion_de_los_anillos_34_a_36(self) -> None:
        base_34 = dict(
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
        )
        self.assertEqual(
            self._red(4).digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        self.assertEqual(
            self._red(4, **base_34).digest(),
            "44e8ca6c4075788d5538ce2e5a4ce60745cab6bb46f1a7b60a46ba332152b89a",
        )
        anillo_35 = self._red(
            4,
            **base_34,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
        )
        self.assertEqual(
            anillo_35.digest(),
            "4082107052100eb66adbae1bdf1b4422471e3004123cdc0d68b62466ee6a1dea",
        )
        self.assertEqual(
            TestRedAnillo36._completa(self).digest(),
            "05e2c231c62b61daf006f7b02bb05b0f0757df4df92dfd8e1858b57b0ba79790",
        )
        completa = self._completa()
        self.assertEqual(
            desde_dict_red(a_dict_red(completa)).digest(),
            completa.digest(),
        )
        _sys.stderr.write(
            "MEDICION | P-371h | anillos 5-36 intactos byte a byte | "
            "4 digests\n"
        )

    def test_p371i_el_verificador_refuta_mutaciones_de_un_byte(
        self,
    ) -> None:
        red = self._completa()
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        objetivos = (
            ("impedancia_transferencia_matriz", 0, 0),
            ("newton_girard_potencias", 0, 2),
            ("euler_resistivo_kemenys", 0, 0),
        )
        for clave, indice, posicion in objetivos:
            alterado = _json.loads(_json.dumps(datos))
            descomposicion = alterado["descomposiciones_mobius"][0]
            descomposicion[clave][indice][posicion] += 1
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-371i | mutacion de Z_edge, p3 y K_f rehasheada | "
            "ContratoViolado\n"
        )

    def test_p371j_el_verificador_acepta_el_recibo_intacto(self) -> None:
        red = self._completa()
        plantilla = self._plantilla()
        datos = a_dict_red(red)
        plantilla.verificar_red(datos, self._procedencia(red))
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-371j | verificador autocontenido acepta 37 | "
            "RC 0\n"
        )


class TestRedAnillo38(_unittest.TestCase):
    """Falsadores del anillo 38: Tellegen, cota de Kirchhoff y Wiener."""

    _red = TestRedAnillo31._red
    _etapa = TestRedAnillo31._etapa
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K3 = TestRedAnillo36._K3
    _K4 = TestRedAnillo36._K4
    _C4 = TestRedAnillo36._C4
    _P4 = TestRedAnillo36._P4
    _P3 = TestRedAnillo36._P3
    _K13 = TestRedAnillo36._K13
    _PAW = TestRedAnillo36._PAW
    _K2 = TestRedAnillo36._K2
    _TET = TestRedAnillo36._TET
    _CUBE = TestRedAnillo36._CUBE
    _OCT = TestRedAnillo36._OCT
    _ICO = TestRedAnillo36._ICO
    _DOD = TestRedAnillo36._DOD

    _SOLIDOS = (
        ("tetraedro", _TET, 4, 3, _Fraction(1, 2), _Fraction(1, 2)),
        ("cubo", _CUBE, 8, 5, _Fraction(5, 12), _Fraction(7, 12)),
        ("octaedro", _OCT, 6, 7, _Fraction(7, 12), _Fraction(5, 12)),
        ("icosaedro", _ICO, 12, 19, _Fraction(19, 30), _Fraction(11, 30)),
        ("dodecaedro", _DOD, 20, 11, _Fraction(11, 30), _Fraction(19, 30)),
    )

    _COTAS = (
        ("tetraedro", _TET, 4, _Fraction(4), _Fraction(1), True),
        ("cubo", _CUBE, 8, _Fraction(84, 29), _Fraction(58, 49), False),
        ("octaedro", _OCT, 6, _Fraction(60, 13), _Fraction(26, 25), False),
        ("icosaedro", _ICO, 12, _Fraction(33, 7), _Fraction(140, 121), False),
        (
            "dodecaedro",
            _DOD,
            20,
            _Fraction(285, 137),
            _Fraction(548, 361),
            False,
        ),
    )

    _WIENER = (
        ("tetraedro", _TET, 4, 6, _Fraction(3), _Fraction(3)),
        ("cubo", _CUBE, 8, 48, _Fraction(58, 3), _Fraction(86, 3)),
        ("octaedro", _OCT, 6, 18, _Fraction(13, 2), _Fraction(23, 2)),
        ("icosaedro", _ICO, 12, 108, _Fraction(28), _Fraction(80)),
        ("dodecaedro", _DOD, 20, 500, _Fraction(548, 3), _Fraction(952, 3)),
    )

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
            arboles_generadores_kirchhoff=True,
            invariantes_vieta_espectrales=True,
            dualidad_resistiva_planar=True,
            impedancia_transferencia_kirchhoff=True,
            momentos_newton_girard=True,
            euler_resistivo_platonicos=True,
            tellegen_ortogonal_ciclo_corte=True,
            cota_kirchhoff_conectividad=True,
            wiener_kirchhoff_platonicos=True,
        )

    def _concatenadas(self):
        aristas: list = []
        desplazamiento = 0
        for _clase, grafo, numero, *_resto in self._SOLIDOS:
            aristas.extend(
                (primero + desplazamiento, segundo + desplazamiento)
                for primero, segundo in grafo
            )
            desplazamiento += numero
        return tuple(aristas), desplazamiento

    def test_p381a_tellegen_parte_el_espacio_en_ciclos_y_corte(self) -> None:
        aristas, numero = self._concatenadas()
        tellegen = _tellegen_ortogonal_ciclo_corte(aristas, numero)
        self.assertEqual(
            tellegen.trazas_ciclo,
            tuple(ciclos for _c, _g, _n, ciclos, _d, _r in self._SOLIDOS),
        )
        self.assertEqual(tellegen.residuos_tellegen, (0,) * 5)
        self.assertEqual(tellegen.ortogonalidades, (True,) * 5)
        self.assertTrue(tellegen.idempotencia_cierra)
        self.assertTrue(tellegen.anulacion_cierra)
        self.assertTrue(tellegen.traza_cierra)
        self.assertTrue(tellegen.tellegen_cierra)
        for indice, (_c, _g, tamano, _ciclos, _d, _r) in enumerate(
            self._SOLIDOS
        ):
            self.assertEqual(tellegen.vertices[indice], tamano)
        tetra = _tellegen_ortogonal_ciclo_corte(self._TET, 4)
        self.assertEqual(tetra.diagonales, (_Fraction(1, 2),) * 6)
        self.assertEqual(tetra.totales, (16,))
        _sys.stderr.write(
            "MEDICION | P-381a | P_cyc^2 = P_cyc, P_cut P_cyc = 0, "
            "tr P_cyc = beta_1 | int\n"
        )

    def test_p381b_la_diagonal_es_la_fraccion_de_arboles(self) -> None:
        for clase, grafo, numero, _ciclos, diagonal, resistencia in (
            self._SOLIDOS
        ):
            tellegen = _tellegen_ortogonal_ciclo_corte(grafo, numero)
            self.assertEqual(
                tellegen.diagonales, (diagonal,) * len(grafo), clase
            )
            self.assertTrue(tellegen.diagonal_cierra, clase)
            for indice, arista in enumerate(grafo):
                self.assertEqual(
                    tellegen.diagonales[indice] + resistencia,
                    _Fraction(1),
                    (clase, arista),
                )
                self.assertEqual(
                    tellegen.diagonales[indice],
                    _Fraction(
                        tellegen.deleciones[indice], tellegen.totales[0]
                    ),
                    (clase, arista),
                )
        _sys.stderr.write(
            "MEDICION | P-381b | (P_cyc)_ee = tau(C\\\\e)/tau(C) = "
            "1 - R_eff(e) | Fraction\n"
        )

    def test_p381c_la_cota_de_kirchhoff_es_racional_y_estricta(self) -> None:
        for clase, grafo, numero, cota, _kappa, completo in self._COTAS:
            conectividad = _cota_kirchhoff_conectividad(grafo, numero)
            self.assertEqual(conectividad.cotas_lambda, (cota,), clase)
            self.assertTrue(conectividad.cota_cierra, clase)
            if completo:
                self.assertEqual(conectividad.igualdades, (True,), clase)
                self.assertEqual(conectividad.raices_antes, (0,), clase)
                self.assertEqual(conectividad.estrictas, (False,), clase)
            else:
                self.assertEqual(conectividad.igualdades, (False,), clase)
                self.assertGreaterEqual(conectividad.raices_antes[0], 1)
                self.assertEqual(conectividad.estrictas, (True,), clase)
        k4 = _cota_kirchhoff_conectividad(self._K4, 4)
        self.assertEqual(k4.cotas_lambda, (_Fraction(4),))
        _sys.stderr.write(
            "MEDICION | P-381c | lambda_2 <= (n-1)/T1 por Sturm, "
            "igualdad iff K_n | Fraction\n"
        )

    def test_p381d_la_dispersion_espectral_baja_a_uno_solo_en_k_n(
        self,
    ) -> None:
        casos = (
            (self._K2, 2, True),
            (self._K3, 3, True),
            (self._K4, 4, True),
            (self._C4, 4, False),
            (self._P4, 4, False),
            (self._PAW, 4, False),
            (self._TET, 4, True),
            (self._CUBE, 8, False),
            (self._OCT, 6, False),
            (self._ICO, 12, False),
            (self._DOD, 20, False),
        )
        for aristas, numero, completo in casos:
            conectividad = _cota_kirchhoff_conectividad(aristas, numero)
            self.assertTrue(conectividad.dispersion_cierra, aristas)
            self.assertEqual(conectividad.completos, (completo,), aristas)
            self.assertEqual(
                conectividad.kappas[0] == 1, completo, aristas
            )
            self.assertGreaterEqual(conectividad.kappas[0], _Fraction(1))
        for clase, grafo, numero, _cota, kappa, _completo in self._COTAS:
            conectividad = _cota_kirchhoff_conectividad(grafo, numero)
            self.assertEqual(conectividad.kappas, (kappa,), clase)
            self.assertEqual(
                conectividad.trazas[0] * conectividad.trazas_inversas[0]
                >= _Fraction((numero - 1) * (numero - 1)),
                True,
                clase,
            )
        _sys.stderr.write(
            "MEDICION | P-381d | kappa_spec = tr(L) T1/(n-1)^2 >= 1, "
            "igualdad iff K_n | Fraction\n"
        )

    def test_p381e_el_indice_de_wiener_exacto_de_los_solidos(self) -> None:
        aristas, numero = self._concatenadas()
        wiener = _wiener_kirchhoff_platonicos(aristas, numero)
        self.assertEqual(
            wiener.distancias,
            tuple(suma for _c, _g, _n, suma, _k, _h in self._WIENER),
        )
        self.assertEqual(
            wiener.kemenys,
            tuple(kemeny for _c, _g, _n, _s, kemeny, _h in self._WIENER),
        )
        self.assertEqual(
            wiener.holguras,
            tuple(holgura for _c, _g, _n, _s, _k, holgura in self._WIENER),
        )
        self.assertEqual(
            wiener.diametros, (1, 3, 2, 3, 5)
        )
        self.assertTrue(wiener.cota_wiener_cierra)
        self.assertTrue(wiener.cota_pares_cierra)
        _sys.stderr.write(
            "MEDICION | P-381e | W(G) = (1/2) sum d(u,v) por BFS | int\n"
        )

    def test_p381f_wiener_acota_kirchhoff_con_igualdad_en_arboles(
        self,
    ) -> None:
        arboles = (
            (self._K2, 2),
            (self._P3, 3),
            (self._P4, 4),
            (self._K13, 4),
        )
        for aristas, numero in arboles:
            wiener = _wiener_kirchhoff_platonicos(aristas, numero)
            self.assertTrue(wiener.arboles, aristas)
            self.assertEqual(wiener.holguras, (_Fraction(0),), aristas)
            self.assertEqual(wiener.igualdades, (True,), aristas)
            self.assertTrue(wiener.holgura_cierra, aristas)
        for clase, grafo, numero, suma, kemeny, holgura in self._WIENER:
            wiener = _wiener_kirchhoff_platonicos(grafo, numero)
            self.assertEqual(wiener.distancias, (suma,), clase)
            self.assertEqual(wiener.kemenys, (kemeny,), clase)
            self.assertLess(kemeny, _Fraction(suma), clase)
            self.assertEqual(wiener.holguras, (holgura,), clase)
            self.assertEqual(wiener.arboles, (False,), clase)
            self.assertEqual(wiener.igualdades, (False,), clase)
        _sys.stderr.write(
            "MEDICION | P-381f | K_f <= W, igualdad iff arbol | Fraction\n"
        )

    def test_p381g_la_resistencia_iguala_la_distancia_solo_en_puentes(
        self,
    ) -> None:
        for clase, grafo, numero, _ciclos, _d, _r in self._SOLIDOS:
            wiener = _wiener_kirchhoff_platonicos(grafo, numero)
            self.assertEqual(wiener.pares_unicos, (0,), clase)
            self.assertEqual(wiener.pares_iguales, (0,), clase)
            self.assertTrue(wiener.igualdad_pares_cierra, clase)
        for aristas, numero in (
            (self._K2, 2),
            (self._P3, 3),
            (self._P4, 4),
            (self._K13, 4),
        ):
            wiener = _wiener_kirchhoff_platonicos(aristas, numero)
            self.assertEqual(
                wiener.pares_unicos, (numero * (numero - 1) // 2,), aristas
            )
            self.assertEqual(
                wiener.pares_iguales, wiener.pares_unicos, aristas
            )
            self.assertTrue(wiener.igualdad_pares_cierra, aristas)
        _sys.stderr.write(
            "MEDICION | P-381g | R_eff(u,v) <= d(u,v), igualdad iff "
            "camino unico | int\n"
        )

    def test_p381h_la_cascada_de_indicadores_es_estricta(self) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, tellegen_ortogonal_ciclo_corte=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, cota_kirchhoff_conectividad=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, wiener_kirchhoff_platonicos=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, euler_resistivo_platonicos=True,
                      cota_kirchhoff_conectividad=True)
        red = self._completa()
        cuerpo = a_dict_red(red)
        for clave in (
            "tellegen_ortogonal_ciclo_corte",
            "cota_kirchhoff_conectividad",
            "wiener_kirchhoff_platonicos",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave])
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for prefijo in ("tellegen_", "cota_kirchhoff_", "wiener_"):
            self.assertTrue(
                any(
                    clave.startswith(prefijo)
                    for clave in descomposicion
                ),
                prefijo,
            )
        _sys.stderr.write(
            "MEDICION | P-381h | cascada 38a -> 38b -> 38c estricta | "
            "ContratoViolado\n"
        )

    def test_p381i_el_verificador_refuta_mutaciones_de_un_byte(
        self,
    ) -> None:
        red = self._completa()
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        objetivos = (
            ("tellegen_diagonales", 0, 0),
            ("cota_kirchhoff_cotas", 0, 0),
            ("wiener_distancias", 0, None),
        )
        for clave, indice, posicion in objetivos:
            alterado = _json.loads(_json.dumps(datos))
            descomposicion = alterado["descomposiciones_mobius"][0]
            if posicion is None:
                descomposicion[clave][indice] += 2
            else:
                descomposicion[clave][indice][posicion] += 1
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-381i | mutacion de P_cyc, cota y W rehasheada | "
            "ContratoViolado\n"
        )

    def test_p381j_la_no_regresion_de_los_anillos_5_a_37(self) -> None:
        base_34 = dict(
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
        )
        self.assertEqual(
            self._red(4).digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        self.assertEqual(
            self._red(4, **base_34).digest(),
            "44e8ca6c4075788d5538ce2e5a4ce60745cab6bb46f1a7b60a46ba332152b89a",
        )
        anillo_35 = self._red(
            4,
            **base_34,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
        )
        self.assertEqual(
            anillo_35.digest(),
            "4082107052100eb66adbae1bdf1b4422471e3004123cdc0d68b62466ee6a1dea",
        )
        self.assertEqual(
            TestRedAnillo36._completa(self).digest(),
            "05e2c231c62b61daf006f7b02bb05b0f0757df4df92dfd8e1858b57b0ba79790",
        )
        self.assertEqual(
            TestRedAnillo37._completa(self).digest(),
            "65f46cc715946e440452371c2161ec40656125553699c592b51c448a85b0b215",
        )
        completa = self._completa()
        self.assertEqual(
            desde_dict_red(a_dict_red(completa)).digest(),
            completa.digest(),
        )
        plantilla = self._plantilla()
        plantilla.verificar_red(a_dict_red(completa), self._procedencia(completa))
        _sys.stderr.write(
            "MEDICION | P-381j | anillos 5-37 intactos byte a byte | "
            "5 digests\n"
        )


class TestRedAnillo39(_unittest.TestCase):
    """Falsadores del anillo 39: Shapley, sandwich de Sturm y Thomson."""

    _red = TestRedAnillo31._red
    _etapa = TestRedAnillo31._etapa
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K3 = TestRedAnillo36._K3
    _K4 = TestRedAnillo36._K4
    _C4 = TestRedAnillo36._C4
    _P4 = TestRedAnillo36._P4
    _P3 = TestRedAnillo36._P3
    _K13 = TestRedAnillo36._K13
    _PAW = TestRedAnillo36._PAW
    _K2 = TestRedAnillo36._K2
    _TET = TestRedAnillo36._TET
    _CUBE = TestRedAnillo36._CUBE
    _OCT = TestRedAnillo36._OCT
    _ICO = TestRedAnillo36._ICO
    _DOD = TestRedAnillo36._DOD

    _SOLIDOS = (
        ("tetraedro", _TET, 4, 6),
        ("cubo", _CUBE, 8, 12),
        ("octaedro", _OCT, 6, 12),
        ("icosaedro", _ICO, 12, 30),
        ("dodecaedro", _DOD, 20, 30),
    )

    _SHAPLEY = (
        ("tetraedro", _Fraction(1, 2), True, _Fraction(3), _Fraction(3)),
        ("cubo", _Fraction(7, 12), True, _Fraction(7), _Fraction(7)),
        ("octaedro", _Fraction(5, 12), True, _Fraction(5), _Fraction(5)),
        ("icosaedro", None, False, _Fraction(0), _Fraction(11)),
        ("dodecaedro", None, False, _Fraction(0), _Fraction(19)),
    )

    _SANDWICH = (
        (
            "tetraedro",
            _TET,
            4,
            _Fraction(3),
            _Fraction(4, 3),
            _Fraction(4),
            1,
            True,
            True,
        ),
        (
            "cubo",
            _CUBE,
            8,
            _Fraction(58, 3),
            _Fraction(12, 29),
            _Fraction(84, 29),
            1,
            False,
            False,
        ),
        (
            "octaedro",
            _OCT,
            6,
            _Fraction(13, 2),
            _Fraction(12, 13),
            _Fraction(60, 13),
            1,
            False,
            False,
        ),
        (
            "icosaedro",
            _ICO,
            12,
            _Fraction(28),
            _Fraction(3, 7),
            _Fraction(33, 7),
            1,
            False,
            False,
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            _Fraction(548, 3),
            _Fraction(15, 137),
            _Fraction(285, 137),
            2,
            False,
            False,
        ),
    )

    _THOMSON = (
        (
            "tetraedro",
            _TET,
            4,
            ((0, 1), (0, 1)),
            (_Fraction(1, 2), _Fraction(1, 2)),
            (1, 1),
            (_Fraction(1, 2), _Fraction(1, 2)),
        ),
        (
            "cubo",
            _CUBE,
            8,
            ((0, 1), (0, 7)),
            (_Fraction(7, 12), _Fraction(5, 6)),
            (1, 3),
            (_Fraction(7, 12), _Fraction(5, 18)),
        ),
        (
            "octaedro",
            _OCT,
            6,
            ((0, 2), (0, 1)),
            (_Fraction(5, 12), _Fraction(1, 2)),
            (1, 2),
            (_Fraction(5, 12), _Fraction(1, 4)),
        ),
        (
            "icosaedro",
            _ICO,
            12,
            ((0, 1), (0, 11)),
            (_Fraction(11, 30), _Fraction(1, 2)),
            (1, 3),
            (_Fraction(11, 30), _Fraction(1, 6)),
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            ((0, 1), (0, 17)),
            (_Fraction(19, 30), _Fraction(7, 6)),
            (1, 5),
            (_Fraction(19, 30), _Fraction(7, 30)),
        ),
    )

    _WHEAT = ((0, 1), (0, 2), (1, 2), (1, 3), (2, 3))

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
            arboles_generadores_kirchhoff=True,
            invariantes_vieta_espectrales=True,
            dualidad_resistiva_planar=True,
            impedancia_transferencia_kirchhoff=True,
            momentos_newton_girard=True,
            euler_resistivo_platonicos=True,
            tellegen_ortogonal_ciclo_corte=True,
            cota_kirchhoff_conectividad=True,
            wiener_kirchhoff_platonicos=True,
            shapley_resistivo_foster=True,
            sandwich_sturm_conectividad=True,
            flujo_thomson_platonicos=True,
        )

    def _concatenadas(self):
        aristas: list = []
        desplazamiento = 0
        for _clase, grafo, numero, _aristas in self._SOLIDOS:
            aristas.extend(
                (primero + desplazamiento, segundo + desplazamiento)
                for primero, segundo in grafo
            )
            desplazamiento += numero
        return tuple(aristas), desplazamiento

    def test_p391a_shapley_es_eficiente_y_coincide_con_foster(self) -> None:
        aristas, numero = self._concatenadas()
        shapley = _shapley_resistivo_foster(aristas, numero)
        self.assertEqual(
            shapley.aristas,
            tuple(cantidad for _c, _g, _n, cantidad in self._SOLIDOS),
        )
        self.assertEqual(
            shapley.enumeradas,
            tuple(enumerada for _c, _v, enumerada, _e, _f in self._SHAPLEY),
        )
        self.assertEqual(
            shapley.eficiencias,
            tuple(eficiencia for _c, _v, _e, eficiencia, _f in self._SHAPLEY),
        )
        self.assertEqual(
            shapley.fosters,
            tuple(foster for _c, _v, _e, _f, foster in self._SHAPLEY),
        )
        self.assertEqual(shapley.separaciones, (False,) * 5)
        self.assertEqual(shapley.igualdades, (True, True, True, False, False))
        self.assertEqual(shapley.simetrias, (True, True, True, False, False))
        self.assertTrue(shapley.eficiencia_cierra)
        self.assertTrue(shapley.foster_cierra)
        self.assertTrue(shapley.puente_cierra)
        self.assertTrue(shapley.simetria_cierra)
        for indice, (_c, _g, tamano, cantidad) in enumerate(self._SOLIDOS):
            self.assertEqual(shapley.vertices[indice], tamano)
            self.assertEqual(len(shapley.resistencias[indice]), cantidad)
            self.assertEqual(
                sum(shapley.resistencias[indice], _Fraction(0)),
                _Fraction(tamano - 1),
            )
        for indice, (_c, valor, enumerada, _e, _f) in enumerate(self._SHAPLEY):
            if not enumerada:
                continue
            self.assertEqual(shapley.shapleys[indice], (valor,) * len(
                shapley.shapleys[indice]
            ))
            self.assertEqual(
                sum(shapley.shapleys[indice], _Fraction(0)),
                _Fraction(shapley.vertices[indice] - 1),
            )
        _sys.stderr.write(
            "MEDICION | P-391a | sum phi = n-1 = sum R_eff y phi = "
            "(n-1)/m en aristas transitivas | Fraction\n"
        )

    def test_p391b_shapley_y_resistencia_se_separan_en_wheatstone(
        self,
    ) -> None:
        shapley = _shapley_resistivo_foster(self._WHEAT, 4)
        self.assertEqual(shapley.aristas, (5,))
        self.assertTrue(shapley.enumeradas[0])
        self.assertEqual(
            shapley.shapleys[0],
            (
                _Fraction(37, 60),
                _Fraction(37, 60),
                _Fraction(8, 15),
                _Fraction(37, 60),
                _Fraction(37, 60),
            ),
        )
        self.assertEqual(
            shapley.resistencias[0],
            (
                _Fraction(5, 8),
                _Fraction(5, 8),
                _Fraction(1, 2),
                _Fraction(5, 8),
                _Fraction(5, 8),
            ),
        )
        self.assertEqual(shapley.shapleys[0][2], _Fraction(8, 15))
        self.assertNotEqual(shapley.shapleys[0][2], shapley.resistencias[0][2])
        self.assertEqual(shapley.eficiencias, (_Fraction(3),))
        self.assertEqual(shapley.fosters, (_Fraction(3),))
        self.assertEqual(shapley.separaciones, (True,))
        self.assertEqual(shapley.igualdades, (False,))
        self.assertTrue(shapley.simetria_cierra)
        _sys.stderr.write(
            "MEDICION | P-391b | phi_diag = 8/15 != R_eff = 1/2 en "
            "K4 menos arista | Fraction\n"
        )

    def test_p391c_los_puentes_tienen_shapley_uno(self) -> None:
        for aristas, numero in (
            (self._K2, 2),
            (self._K3, 3),
            (self._P3, 3),
            (self._P4, 4),
            (self._K13, 4),
            (self._PAW, 4),
            (self._C4, 4),
        ):
            shapley = _shapley_resistivo_foster(aristas, numero)
            self.assertTrue(shapley.puente_cierra, aristas)
            self.assertEqual(shapley.fosters, (_Fraction(numero - 1),))
            puentes = shapley.shapleys[0]
            self.assertEqual(
                sum(puentes, _Fraction(0)), _Fraction(numero - 1)
            )
            for indice, valor in enumerate(puentes):
                if valor == 1:
                    self.assertEqual(
                        shapley.resistencias[0][indice], _Fraction(1)
                    )
        paw = _shapley_resistivo_foster(self._PAW, 4)
        self.assertEqual(
            paw.shapleys[0], (_Fraction(2, 3), _Fraction(2, 3),
                              _Fraction(2, 3), _Fraction(1))
        )
        _sys.stderr.write(
            "MEDICION | P-391c | phi_e = 1 = R_eff en todo puente | int\n"
        )

    def test_p391d_el_sandwich_de_sturm_es_racional_y_exacto(self) -> None:
        for (
            clase,
            grafo,
            numero,
            kf,
            inferior,
            superior,
            entre,
            igualdad,
            completo,
        ) in self._SANDWICH:
            sandwich = _sandwich_sturm_conectividad(grafo, numero)
            self.assertEqual(sandwich.kfs, (kf,), clase)
            self.assertEqual(sandwich.inferiores, (inferior,), clase)
            self.assertEqual(sandwich.superiores, (superior,), clase)
            self.assertEqual(sandwich.raices_inferiores, (0,), clase)
            self.assertEqual(sandwich.raices_entre, (entre,), clase)
            self.assertEqual(sandwich.estrictas, (True,), clase)
            self.assertEqual(sandwich.igualdades, (igualdad,), clase)
            self.assertEqual(sandwich.completos, (completo,), clase)
            self.assertEqual(sandwich.degenerados, (False,), clase)
            self.assertEqual(inferior * kf, _Fraction(numero), clase)
            self.assertEqual(
                superior * kf, _Fraction(numero * (numero - 1)), clase
            )
            self.assertLess(inferior, superior, clase)
        self.assertTrue(
            _sandwich_sturm_conectividad(self._TET, 4).sandwich_cierra
        )
        tetra = _sandwich_sturm_conectividad(self._TET, 4)
        self.assertTrue(tetra.sandwich_cierra)
        self.assertTrue(tetra.igualdad_cierra)
        _sys.stderr.write(
            "MEDICION | P-391d | n/K_f < lambda_2 <= n(n-1)/K_f por "
            "Sturm, igualdad iff K_n | Fraction\n"
        )

    def test_p391e_el_sandwich_relaja_el_caso_degenerado(self) -> None:
        sandwich = _sandwich_sturm_conectividad(self._K2, 2)
        self.assertEqual(sandwich.kfs, (_Fraction(1),))
        self.assertEqual(sandwich.inferiores, (_Fraction(2),))
        self.assertEqual(sandwich.superiores, (_Fraction(2),))
        self.assertEqual(sandwich.degenerados, (True,))
        self.assertEqual(sandwich.igualdades, (True,))
        self.assertEqual(sandwich.completos, (True,))
        self.assertTrue(sandwich.sandwich_cierra)
        for aristas, numero, esperado in (
            (self._K3, 3, True),
            (self._K4, 4, True),
            (self._C4, 4, False),
            (self._P4, 4, False),
            (self._K13, 4, False),
        ):
            sandwich = _sandwich_sturm_conectividad(aristas, numero)
            self.assertEqual(sandwich.igualdades, (esperado,), aristas)
            self.assertEqual(sandwich.completos, (esperado,), aristas)
            self.assertTrue(sandwich.sandwich_cierra, aristas)
        _sys.stderr.write(
            "MEDICION | P-391e | n=2 degenerado con lambda_2 = 2 = n/K_f | "
            "int\n"
        )

    def test_p391f_el_flujo_de_thomson_minimiza_la_disipacion(self) -> None:
        for (
            clase,
            grafo,
            numero,
            pares,
            resistencias,
            distancias,
            eficiencias,
        ) in self._THOMSON:
            thomson = _flujo_thomson_platonicos(grafo, numero)
            self.assertEqual(thomson.pares, (pares,), clase)
            self.assertEqual(thomson.resistencias, (resistencias,), clase)
            self.assertEqual(thomson.distancias, (distancias,), clase)
            self.assertEqual(thomson.disipaciones, (resistencias,), clase)
            self.assertEqual(thomson.eficiencias, (eficiencias,), clase)
            self.assertTrue(thomson.kcl_cierra, clase)
            self.assertTrue(thomson.kvl_cierra, clase)
            self.assertTrue(thomson.disipacion_cierra, clase)
            self.assertTrue(thomson.cota_cierra, clase)
            for indice, valor in enumerate(resistencias):
                self.assertEqual(valor, thomson.disipaciones[0][indice])
                self.assertLessEqual(valor, distancias[indice], clase)
                self.assertEqual(
                    eficiencias[indice],
                    valor / distancias[indice],
                    clase,
                )
        _sys.stderr.write(
            "MEDICION | P-391f | B i = e_u - e_v, P_cyc i = 0 y "
            "P_Kirch = R_eff <= d | Fraction\n"
        )

    def test_p391g_en_un_arbol_el_flujo_es_el_camino_minimo(
        self,
    ) -> None:
        for aristas, numero in (
            (self._K2, 2),
            (self._P3, 3),
            (self._P4, 4),
            (self._K13, 4),
        ):
            thomson = _flujo_thomson_platonicos(aristas, numero)
            self.assertEqual(
                thomson.eficiencias, ((_Fraction(1),) * 2,), aristas
            )
            self.assertEqual(
                thomson.disipaciones, thomson.resistencias, aristas
            )
            self.assertEqual(thomson.distancias[0][0], 1, aristas)
            self.assertEqual(len(thomson.pares[0]), 2, aristas)
        _sys.stderr.write(
            "MEDICION | P-391g | eta_par = R_eff/d = 1 en todo arbol | int\n"
        )

    def test_p391h_la_cascada_de_indicadores_es_estricta(self) -> None:
        base = dict(
            euler_resistivo_platonicos=True,
            tellegen_ortogonal_ciclo_corte=True,
            cota_kirchhoff_conectividad=True,
            wiener_kirchhoff_platonicos=True,
        )
        with self.assertRaises(ContratoViolado):
            self._red(4, shapley_resistivo_foster=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, **base, sandwich_sturm_conectividad=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                **base,
                shapley_resistivo_foster=True,
                flujo_thomson_platonicos=True,
            )
        red = self._completa()
        cuerpo = a_dict_red(red)
        for clave in (
            "shapley_resistivo_foster",
            "sandwich_sturm_conectividad",
            "flujo_thomson_platonicos",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave])
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for prefijo in ("shapley_", "sandwich_", "thomson_"):
            self.assertTrue(
                any(
                    clave.startswith(prefijo) for clave in descomposicion
                ),
                prefijo,
            )
        _sys.stderr.write(
            "MEDICION | P-391h | cascada 39a -> 39b -> 39c estricta | "
            "ContratoViolado\n"
        )

    def test_p391i_el_verificador_refuta_mutaciones_de_un_byte(
        self,
    ) -> None:
        red = self._completa()
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        objetivos = (
            ("shapley_valores", 0, 0, 0),
            ("sandwich_inferiores", 0, 0, None),
            ("thomson_disipaciones", 0, 0, 0),
        )
        for clave, indice, posicion, tercero in objetivos:
            alterado = _json.loads(_json.dumps(datos))
            descomposicion = alterado["descomposiciones_mobius"][0]
            if tercero is None:
                descomposicion[clave][indice][posicion] += 1
            else:
                descomposicion[clave][indice][posicion][tercero] += 1
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-391i | mutacion de phi_e, sandwich y P_Kirch "
            "rehasheada | ContratoViolado\n"
        )

    def test_p391j_la_no_regresion_de_los_anillos_5_a_38(self) -> None:
        base_34 = dict(
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
        )
        self.assertEqual(
            self._red(4).digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        self.assertEqual(
            self._red(4, **base_34).digest(),
            "44e8ca6c4075788d5538ce2e5a4ce60745cab6bb46f1a7b60a46ba332152b89a",
        )
        anillo_35 = self._red(
            4,
            **base_34,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
        )
        self.assertEqual(
            anillo_35.digest(),
            "4082107052100eb66adbae1bdf1b4422471e3004123cdc0d68b62466ee6a1dea",
        )
        self.assertEqual(
            TestRedAnillo36._completa(self).digest(),
            "05e2c231c62b61daf006f7b02bb05b0f0757df4df92dfd8e1858b57b0ba79790",
        )
        self.assertEqual(
            TestRedAnillo37._completa(self).digest(),
            "65f46cc715946e440452371c2161ec40656125553699c592b51c448a85b0b215",
        )
        self.assertEqual(
            TestRedAnillo38._completa(self).digest(),
            "a8a71e74b0b46e1101a66c8a6dfb92d4f70b70cc649c327b21013d3bccd32c59",
        )
        self.assertEqual(
            self._red(
                4,
                **base_34,
                participacion_biarmonica=True,
                divergencia_foster_kirchhoff=True,
                dualidad_platonicas=True,
                arboles_generadores_kirchhoff=True,
                invariantes_vieta_espectrales=True,
                dualidad_resistiva_planar=True,
                impedancia_transferencia_kirchhoff=True,
                momentos_newton_girard=True,
                euler_resistivo_platonicos=True,
                tellegen_ortogonal_ciclo_corte=True,
                cota_kirchhoff_conectividad=True,
                wiener_kirchhoff_platonicos=True,
                shapley_resistivo_foster=True,
            ).digest(),
            "830f6d00b2eb9bfabf5dfa1e3f2bfd3b0326545a41f273584bb43073b83af840",
        )
        completa = self._completa()
        self.assertEqual(
            completa.digest(),
            "59cadba4d7a27a61eab634dab37a2a00452a6078961649e5f315e148754acbbb",
        )
        self.assertEqual(
            desde_dict_red(a_dict_red(completa)).digest(),
            completa.digest(),
        )
        plantilla = self._plantilla()
        plantilla.verificar_red(a_dict_red(completa), self._procedencia(completa))
        _sys.stderr.write(
            "MEDICION | P-391j | anillos 5-38 intactos byte a byte | "
            "5 digests\n"
        )


class TestRedAnillo40(_unittest.TestCase):
    """Falsadores del anillo 40: impacto, sandwich normalizado y Kemeny."""

    _red = TestRedAnillo31._red
    _etapa = TestRedAnillo31._etapa
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K3 = TestRedAnillo36._K3
    _K4 = TestRedAnillo36._K4
    _C4 = TestRedAnillo36._C4
    _P4 = TestRedAnillo36._P4
    _P3 = TestRedAnillo36._P3
    _K13 = TestRedAnillo36._K13
    _PAW = TestRedAnillo36._PAW
    _K2 = TestRedAnillo36._K2
    _TET = TestRedAnillo36._TET
    _CUBE = TestRedAnillo36._CUBE
    _OCT = TestRedAnillo36._OCT
    _ICO = TestRedAnillo36._ICO
    _DOD = TestRedAnillo36._DOD

    _SOLIDOS = (
        ("tetraedro", _TET, 4, 6),
        ("cubo", _CUBE, 8, 12),
        ("octaedro", _OCT, 6, 12),
        ("icosaedro", _ICO, 12, 30),
        ("dodecaedro", _DOD, 20, 30),
    )

    _KEMENY = (
        ("tetraedro", _TET, 4, _Fraction(9, 4), 1),
        ("cubo", _CUBE, 8, _Fraction(29, 4), 1),
        ("octaedro", _OCT, 6, _Fraction(13, 3), 1),
        ("icosaedro", _ICO, 12, _Fraction(35, 3), 1),
        ("dodecaedro", _DOD, 20, _Fraction(137, 5), 2),
    )

    _PLATONICOS = (
        (
            "tetraedro",
            _TET,
            4,
            6,
            _Fraction(9, 4),
            _Fraction(3, 4),
            (1,),
            (_Fraction(3),),
        ),
        (
            "cubo",
            _CUBE,
            8,
            12,
            _Fraction(29, 4),
            _Fraction(29, 12),
            (1, 2, 3),
            (_Fraction(7), _Fraction(9), _Fraction(10)),
        ),
        (
            "octaedro",
            _OCT,
            6,
            12,
            _Fraction(13, 3),
            _Fraction(13, 12),
            (1, 2),
            (_Fraction(5), _Fraction(6)),
        ),
        (
            "icosaedro",
            _ICO,
            12,
            30,
            _Fraction(35, 3),
            _Fraction(7, 3),
            (1, 2, 3),
            (_Fraction(11), _Fraction(14), _Fraction(15)),
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            30,
            _Fraction(137, 5),
            _Fraction(137, 15),
            (1, 2, 3, 4, 5),
            (
                _Fraction(19),
                _Fraction(27),
                _Fraction(32),
                _Fraction(34),
                _Fraction(35),
            ),
        ),
    )

    _CHEEGER = (
        ("K4", _K4, 4, _Fraction(2, 3), 1),
        ("C4", _C4, 4, _Fraction(1, 2), 2),
        ("P4", _P4, 4, _Fraction(1, 3), 1),
        ("P3", _P3, 3, _Fraction(1), 2),
        ("pata", _PAW, 4, _Fraction(1, 2), 1),
        ("cubo", _CUBE, 8, _Fraction(1, 3), 3),
        ("octaedro", _OCT, 6, _Fraction(1, 2), 2),
        ("icosaedro", _ICO, 12, _Fraction(1, 3), 1),
    )

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
            arboles_generadores_kirchhoff=True,
            invariantes_vieta_espectrales=True,
            dualidad_resistiva_planar=True,
            impedancia_transferencia_kirchhoff=True,
            momentos_newton_girard=True,
            euler_resistivo_platonicos=True,
            tellegen_ortogonal_ciclo_corte=True,
            cota_kirchhoff_conectividad=True,
            wiener_kirchhoff_platonicos=True,
            shapley_resistivo_foster=True,
            sandwich_sturm_conectividad=True,
            flujo_thomson_platonicos=True,
            kemeny_hitting_commute=True,
            sturm_normalizado_cheeger=True,
            kemeny_hitting_platonicos=True,
        )

    def test_p401a_el_impacto_resuelve_los_sistemas_de_primer_paso(
        self,
    ) -> None:
        hitting = _kemeny_hitting_commute(self._K4, 4)
        self.assertEqual(
            hitting.pares,
            tuple(
                (origen, destino)
                for origen in range(4)
                for destino in range(4)
                if origen != destino
            ),
        )
        self.assertEqual(hitting.hitting, (_Fraction(3),) * 12)
        self.assertEqual(hitting.conmutaciones, (_Fraction(6),) * 12)
        self.assertEqual(hitting.resistencias, (_Fraction(1, 2),) * 12)
        self.assertEqual(hitting.faraday, (_Fraction(6),) * 12)
        self.assertEqual(hitting.kemenys, (_Fraction(9, 4),))
        self.assertTrue(hitting.dos_vias_cierra)
        self.assertTrue(hitting.recurrencia_cierra)
        self.assertTrue(hitting.conmutacion_cierra)
        self.assertTrue(hitting.kemeny_cierra)
        self.assertTrue(hitting.resistencia_simetrica)
        _sys.stderr.write(
            "MEDICION | P-401a | H=3, H+H=6=2mR_eff y K=9/4 en K4 | "
            "Fraction\n"
        )

    def test_p401b_el_impacto_es_asimetrico_y_la_resistencia_simetrica(
        self,
    ) -> None:
        for aristas, num_vertices, maximo in (
            (self._P4, 4, _Fraction(9)),
            (self._PAW, 4, _Fraction(9)),
            (self._C4, 4, _Fraction(4)),
            (self._K13, 4, _Fraction(6)),
        ):
            hitting = _kemeny_hitting_commute(aristas, num_vertices)
            self.assertEqual(
                max(hitting.hitting),
                maximo,
                aristas,
            )
            self.assertTrue(hitting.dos_vias_cierra, aristas)
            self.assertTrue(hitting.recurrencia_cierra, aristas)
            self.assertTrue(hitting.conmutacion_cierra, aristas)
            self.assertTrue(hitting.kemeny_cierra, aristas)
            self.assertTrue(hitting.resistencia_simetrica, aristas)
            for (origen, destino), valor, conmutacion, resistencia in zip(
                hitting.pares,
                hitting.hitting,
                hitting.conmutaciones,
                hitting.resistencias,
            ):
                self.assertEqual(
                    conmutacion,
                    valor
                    + hitting.hitting[
                        hitting.pares.index((destino, origen))
                    ],
                )
                self.assertGreater(valor, _Fraction(0))
                self.assertEqual(
                    conmutacion,
                    2 * (len(aristas)) * resistencia,
                )
        camino = _kemeny_hitting_commute(self._P4, 4)
        pares = dict(zip(camino.pares, camino.hitting))
        self.assertEqual(pares[(0, 1)], _Fraction(1))
        self.assertEqual(pares[(1, 0)], _Fraction(5))
        self.assertEqual(pares[(0, 3)], _Fraction(9))
        self.assertEqual(pares[(3, 0)], _Fraction(9))
        self.assertNotEqual(pares[(0, 1)], pares[(1, 0)])
        _sys.stderr.write(
            "MEDICION | P-401b | H(0,1)=1 != H(1,0)=5 y R_eff simetrica | "
            "Fraction\n"
        )

    def test_p401c_la_constante_de_kemeny_no_depende_del_origen(
        self,
    ) -> None:
        for aristas, num_vertices, valor in (
            (self._K4, 4, _Fraction(9, 4)),
            (self._C4, 4, _Fraction(5, 2)),
            (self._P4, 4, _Fraction(19, 6)),
            (self._P3, 3, _Fraction(3, 2)),
            (self._PAW, 4, _Fraction(61, 24)),
            (self._K13, 4, _Fraction(5, 2)),
            (self._K2, 2, _Fraction(1, 2)),
        ):
            hitting = _kemeny_hitting_commute(aristas, num_vertices)
            self.assertEqual(hitting.kemenys, (valor,), aristas)
            self.assertTrue(hitting.kemeny_cierra, aristas)
        vacia = _kemeny_hitting_commute((), 3)
        self.assertEqual(vacia.kemenys, (_Fraction(0),) * 3)
        self.assertEqual(vacia.pares, ())
        self.assertEqual(vacia.hitting, ())
        _sys.stderr.write(
            "MEDICION | P-401c | K4=9/4 C4=5/2 P4=19/6 pata=61/24 | "
            "Fraction\n"
        )

    def test_p401d_el_sandwich_normalizado_es_racional_y_estricto(
        self,
    ) -> None:
        for nombre, aristas, numero, kemeny, entre in self._KEMENY:
            normalizado = _sturm_normalizado_cheeger(aristas, numero)
            self.assertEqual(normalizado.kemenys, (kemeny,), nombre)
            self.assertEqual(
                normalizado.inferiores, (_Fraction(1) / kemeny,), nombre
            )
            self.assertEqual(
                normalizado.superiores,
                (_Fraction(numero - 1) / kemeny,),
                nombre,
            )
            self.assertEqual(normalizado.vertices, (numero,), nombre)
            self.assertEqual(normalizado.raices_inferiores, (0,), nombre)
            self.assertEqual(normalizado.raices_entre, (entre,), nombre)
            self.assertEqual(
                normalizado.igualdades,
                (numero == 4 and aristas == self._TET,),
                nombre,
            )
            self.assertEqual(normalizado.degenerados, (False,), nombre)
            self.assertTrue(normalizado.sandwich_cierra, nombre)
            self.assertTrue(normalizado.igualdad_cierra, nombre)
        for aristas, numero in (
            (self._K4, 4),
            (self._C4, 4),
            (self._P4, 4),
            (self._PAW, 4),
            (self._P3, 3),
        ):
            normalizado = _sturm_normalizado_cheeger(aristas, numero)
            self.assertLess(
                normalizado.inferiores[0], normalizado.superiores[0]
            )
            self.assertEqual(normalizado.raices_inferiores, (0,))
            self.assertGreaterEqual(normalizado.raices_entre[0], 1)
        _sys.stderr.write(
            "MEDICION | P-401d | 1/K < mu_2 <= (n-1)/K con igualdad solo "
            "en K4 | Fraction\n"
        )

    def test_p401e_cheeger_mohar_encierra_el_autovalor_normalizado(
        self,
    ) -> None:
        for nombre, aristas, numero, phi, entre in self._CHEEGER:
            normalizado = _sturm_normalizado_cheeger(aristas, numero)
            self.assertEqual(normalizado.conductancias, (phi,), nombre)
            self.assertEqual(
                normalizado.cheegers_inferiores,
                (phi * phi / 2,),
                nombre,
            )
            self.assertEqual(
                normalizado.cheegers_superiores, (2 * phi,), nombre
            )
            self.assertEqual(
                normalizado.raices_cheeger_inferiores, (0,), nombre
            )
            self.assertEqual(
                normalizado.raices_cheeger, (entre,), nombre
            )
            self.assertEqual(normalizado.enumeradas, (True,), nombre)
            self.assertLessEqual(phi, _Fraction(1), nombre)
            self.assertTrue(normalizado.cheeger_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-401e | phi^2/2 <= mu_2 <= 2 phi con phi exacta | "
            "Fraction\n"
        )

    def test_p401f_los_bordes_degenerados_y_las_redes_grandes_cierran(
        self,
    ) -> None:
        borde = _sturm_normalizado_cheeger(self._K2, 2)
        self.assertEqual(borde.inferiores, (_Fraction(2),))
        self.assertEqual(borde.superiores, (_Fraction(2),))
        self.assertEqual(borde.raices_inferiores, (1,))
        self.assertEqual(borde.raices_entre, (0,))
        self.assertEqual(borde.degenerados, (True,))
        self.assertEqual(borde.igualdades, (True,))
        self.assertTrue(borde.sandwich_cierra)
        grande = _sturm_normalizado_cheeger(self._DOD, 20)
        self.assertEqual(grande.enumeradas, (False,))
        self.assertEqual(grande.conductancias, (_Fraction(0),))
        self.assertEqual(grande.cheegers_inferiores, (_Fraction(0),))
        self.assertEqual(grande.cheegers_superiores, (_Fraction(0),))
        self.assertEqual(grande.raices_cheeger, (0,))
        self.assertTrue(grande.sandwich_cierra)
        self.assertTrue(grande.cheeger_cierra)
        separada = _sturm_normalizado_cheeger(((0, 1), (2, 3)), 4)
        self.assertEqual(
            separada.kemenys, (_Fraction(1, 2), _Fraction(1, 2))
        )
        self.assertEqual(
            separada.conductancias, (_Fraction(1), _Fraction(1))
        )
        self.assertTrue(separada.sandwich_cierra)
        vacia = _sturm_normalizado_cheeger((), 3)
        self.assertEqual(vacia.kemenys, (_Fraction(0),) * 3)
        self.assertEqual(vacia.degenerados, (True, True, True))
        self.assertEqual(vacia.enumeradas, (False, False, False))
        self.assertTrue(vacia.sandwich_cierra)
        _sys.stderr.write(
            "MEDICION | P-401f | n=2, n>12, red separada y vacia cierran | "
            "int\n"
        )

    def test_p401g_los_platonicos_tienen_kemeny_exacto_y_perfil_uniforme(
        self,
    ) -> None:
        for (
            nombre,
            aristas,
            numero,
            cantidad,
            kemeny,
            traza,
            distancias,
            perfil,
        ) in self._PLATONICOS:
            platonicos = _kemeny_hitting_platonicos(aristas, numero)
            self.assertEqual(platonicos.vertices, (numero,), nombre)
            self.assertEqual(platonicos.aristas, (cantidad,), nombre)
            self.assertEqual(platonicos.kemenys, (kemeny,), nombre)
            self.assertEqual(
                platonicos.trazas_inversas, (traza,), nombre
            )
            self.assertEqual(platonicos.regulares, (True,), nombre)
            self.assertEqual(platonicos.espectrales, (kemeny,), nombre)
            self.assertEqual(platonicos.distancias, (distancias,), nombre)
            self.assertEqual(platonicos.perfiles, (perfil,), nombre)
            self.assertEqual(
                platonicos.minimos, (min(perfil),), nombre
            )
            self.assertEqual(
                platonicos.maximos, (max(perfil),), nombre
            )
            hitting = _kemeny_hitting_commute(aristas, numero)
            self.assertEqual(
                platonicos.medias,
                (
                    sum(hitting.hitting, _Fraction(0))
                    / len(hitting.hitting),
                ),
                nombre,
            )
            self.assertEqual(platonicos.minimos, (min(hitting.hitting),))
            self.assertEqual(platonicos.maximos, (max(hitting.hitting),))
            self.assertEqual(platonicos.uniformidades, (True,), nombre)
            self.assertEqual(platonicos.simetrias, (True,), nombre)
            self.assertTrue(platonicos.conmutacion_cierra, nombre)
            self.assertTrue(platonicos.espectral_cierra, nombre)
            self.assertTrue(platonicos.kemeny_cierra, nombre)
            self.assertTrue(platonicos.simetria_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-401g | K = d T_1 y perfil por distancia en las "
            "cinco platonicas | Fraction\n"
        )

    def test_p401h_la_cascada_de_indicadores_es_estricta(self) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, kemeny_hitting_commute=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, sturm_normalizado_cheeger=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, kemeny_hitting_platonicos=True)
        red = self._completa()
        cuerpo = a_dict_red(red)
        for clave in (
            "kemeny_hitting_commute",
            "sturm_normalizado_cheeger",
            "kemeny_hitting_platonicos",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave])
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for prefijo in ("hitting_", "normalizado_", "platonicos_"):
            self.assertTrue(
                any(
                    clave.startswith(prefijo) for clave in descomposicion
                ),
                prefijo,
            )
        _sys.stderr.write(
            "MEDICION | P-401h | cascada 40a -> 40b -> 40c estricta | "
            "ContratoViolado\n"
        )

    def test_p401i_el_verificador_refuta_mutaciones_de_un_byte(
        self,
    ) -> None:
        red = self._completa()
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        objetivos = (
            ("hitting_valores", 0, 0),
            ("normalizado_superiores", 0, 0),
            ("platonicos_kemenys", 0, 0),
        )
        for clave, indice, posicion in objetivos:
            alterado = _json.loads(_json.dumps(datos))
            descomposicion = alterado["descomposiciones_mobius"][0]
            descomposicion[clave][indice][posicion] += 1
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        _sys.stderr.write(
            "MEDICION | P-401i | mutacion de H, mu_2 y K platonicos "
            "rehasheada | ContratoViolado\n"
        )

    def test_p401j_la_no_regresion_de_los_anillos_5_a_39(self) -> None:
        base_34 = dict(
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
        )
        self.assertEqual(
            self._red(4).digest(),
            "7e0efde114b8b34daf5e48be8fe994939a8ad5224b609f943ed9a56239651b04",
        )
        self.assertEqual(
            self._red(4, **base_34).digest(),
            "44e8ca6c4075788d5538ce2e5a4ce60745cab6bb46f1a7b60a46ba332152b89a",
        )
        anillo_35 = self._red(
            4,
            **base_34,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
        )
        self.assertEqual(
            anillo_35.digest(),
            "4082107052100eb66adbae1bdf1b4422471e3004123cdc0d68b62466ee6a1dea",
        )
        self.assertEqual(
            TestRedAnillo36._completa(self).digest(),
            "05e2c231c62b61daf006f7b02bb05b0f0757df4df92dfd8e1858b57b0ba79790",
        )
        self.assertEqual(
            TestRedAnillo37._completa(self).digest(),
            "65f46cc715946e440452371c2161ec40656125553699c592b51c448a85b0b215",
        )
        self.assertEqual(
            TestRedAnillo38._completa(self).digest(),
            "a8a71e74b0b46e1101a66c8a6dfb92d4f70b70cc649c327b21013d3bccd32c59",
        )
        self.assertEqual(
            TestRedAnillo39._completa(self).digest(),
            "59cadba4d7a27a61eab634dab37a2a00452a6078961649e5f315e148754acbbb",
        )
        completa = self._completa()
        self.assertEqual(
            completa.digest(),
            "c8ec77bf57327220d31411d8adeaf451b3e5c6776a46ef2f2e8aba91e9b50cd7",
        )
        self.assertEqual(
            desde_dict_red(a_dict_red(completa)).digest(),
            completa.digest(),
        )
        plantilla = self._plantilla()
        plantilla.verificar_red(a_dict_red(completa), self._procedencia(completa))
        _sys.stderr.write(
            "MEDICION | P-401j | anillos 5-39 intactos y anillo 40 exacto | "
            "8 digests\n"
        )


class TestRedAnillo41(_unittest.TestCase):
    """Falsadores del anillo 41: Rayleigh, Tetali y distancia regular."""

    _red = TestRedAnillo31._red
    _etapa = TestRedAnillo31._etapa
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K2 = TestRedAnillo36._K2
    _K3 = TestRedAnillo36._K3
    _K4 = TestRedAnillo36._K4
    _C4 = TestRedAnillo36._C4
    _P4 = TestRedAnillo36._P4
    _P3 = TestRedAnillo36._P3
    _K13 = TestRedAnillo36._K13
    _PAW = TestRedAnillo36._PAW
    _TET = TestRedAnillo36._TET
    _CUBE = TestRedAnillo36._CUBE
    _OCT = TestRedAnillo36._OCT
    _ICO = TestRedAnillo36._ICO
    _DOD = TestRedAnillo36._DOD

    _SOLIDOS = (
        ("tetraedro", _TET, 4, 6, 16, _Fraction(1, 2)),
        ("cubo", _CUBE, 8, 12, 384, _Fraction(7, 12)),
        ("octaedro", _OCT, 6, 12, 384, _Fraction(5, 12)),
        ("icosaedro", _ICO, 12, 30, 5184000, _Fraction(11, 30)),
        ("dodecaedro", _DOD, 20, 30, 5184000, _Fraction(19, 30)),
    )

    _BIARMONICO = (
        ("tetraedro", _TET, 4, _Fraction(3, 4), _Fraction(3, 16)),
        ("cubo", _CUBE, 8, _Fraction(29, 12), _Fraction(139, 144)),
        ("octaedro", _OCT, 6, _Fraction(13, 12), _Fraction(35, 144)),
        ("icosaedro", _ICO, 12, _Fraction(7, 3), _Fraction(53, 90)),
        ("dodecaedro", _DOD, 20, _Fraction(137, 15), _Fraction(3197, 450)),
    )

    _INTERSECCIONES = (
        ("tetraedro", _TET, 4, 3, 1, (1, 3), (3, 0), (0, 1), (0, 2)),
        ("cubo", _CUBE, 8, 3, 3, (1, 3, 3, 1), (3, 2, 1, 0), (0, 1, 2, 3), (0, 0, 0, 0)),
        ("octaedro", _OCT, 6, 4, 2, (1, 4, 1), (4, 1, 0), (0, 1, 4), (0, 2, 0)),
        ("icosaedro", _ICO, 12, 5, 3, (1, 5, 5, 1), (5, 2, 1, 0), (0, 1, 2, 5), (0, 2, 2, 0)),
        (
            "dodecaedro",
            _DOD,
            20,
            3,
            5,
            (1, 3, 6, 6, 3, 1),
            (3, 2, 1, 1, 1, 0),
            (0, 1, 1, 1, 2, 3),
            (0, 0, 1, 1, 0, 0),
        ),
    )

    _RADIAL = (
        (
            "tetraedro",
            _TET,
            4,
            (0, _Fraction(1, 2)),
            (_Fraction(1, 2),),
            (),
        ),
        (
            "cubo",
            _CUBE,
            8,
            (0, _Fraction(7, 12), _Fraction(3, 4), _Fraction(5, 6)),
            (_Fraction(7, 12), _Fraction(1, 6), _Fraction(1, 12)),
            (_Fraction(1, 4), _Fraction(1, 4)),
        ),
        (
            "octaedro",
            _OCT,
            6,
            (0, _Fraction(5, 12), _Fraction(1, 2)),
            (_Fraction(5, 12), _Fraction(1, 12)),
            (_Fraction(1, 3),),
        ),
        (
            "icosaedro",
            _ICO,
            12,
            (0, _Fraction(11, 30), _Fraction(7, 15), _Fraction(1, 2)),
            (_Fraction(11, 30), _Fraction(1, 10), _Fraction(1, 30)),
            (_Fraction(1, 6), _Fraction(1, 6)),
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            (
                0,
                _Fraction(19, 30),
                _Fraction(9, 10),
                _Fraction(16, 15),
                _Fraction(17, 15),
                _Fraction(7, 6),
            ),
            (
                _Fraction(19, 30),
                _Fraction(4, 15),
                _Fraction(1, 6),
                _Fraction(1, 15),
                _Fraction(1, 30),
            ),
            (
                _Fraction(1, 10),
                _Fraction(1, 10),
                _Fraction(1, 10),
                _Fraction(1, 10),
            ),
        ),
    )

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
            arboles_generadores_kirchhoff=True,
            invariantes_vieta_espectrales=True,
            dualidad_resistiva_planar=True,
            impedancia_transferencia_kirchhoff=True,
            momentos_newton_girard=True,
            euler_resistivo_platonicos=True,
            tellegen_ortogonal_ciclo_corte=True,
            cota_kirchhoff_conectividad=True,
            wiener_kirchhoff_platonicos=True,
            shapley_resistivo_foster=True,
            sandwich_sturm_conectividad=True,
            flujo_thomson_platonicos=True,
            kemeny_hitting_commute=True,
            sturm_normalizado_cheeger=True,
            kemeny_hitting_platonicos=True,
            rayleigh_arboles_generadores=True,
            tetali_biarmonico=True,
            distancia_regular_platonicos=True,
        )

    def test_p411a_la_correlacion_de_rayleigh_suma_foster_en_k4_y_c4(
        self,
    ) -> None:
        rayleigh = _rayleigh_arboles_generadores(self._K4, 4)
        self.assertEqual(rayleigh.arboles, (16,))
        self.assertEqual(rayleigh.contribuciones, ((8,) * 6,))
        self.assertEqual(rayleigh.resistencias, ((_Fraction(1, 2),) * 6,))
        self.assertEqual(rayleigh.trazas, (_Fraction(3),))
        self.assertEqual(
            rayleigh.cortes,
            (
                (
                    (
                        _Fraction(1, 2),
                        _Fraction(1, 4),
                        _Fraction(1, 4),
                        _Fraction(-1, 4),
                        _Fraction(-1, 4),
                        _Fraction(0),
                    ),
                    (
                        _Fraction(1, 4),
                        _Fraction(1, 2),
                        _Fraction(1, 4),
                        _Fraction(1, 4),
                        _Fraction(0),
                        _Fraction(-1, 4),
                    ),
                    (
                        _Fraction(1, 4),
                        _Fraction(1, 4),
                        _Fraction(1, 2),
                        _Fraction(0),
                        _Fraction(1, 4),
                        _Fraction(1, 4),
                    ),
                    (
                        _Fraction(-1, 4),
                        _Fraction(1, 4),
                        _Fraction(0),
                        _Fraction(1, 2),
                        _Fraction(1, 4),
                        _Fraction(-1, 4),
                    ),
                    (
                        _Fraction(-1, 4),
                        _Fraction(0),
                        _Fraction(1, 4),
                        _Fraction(1, 4),
                        _Fraction(1, 2),
                        _Fraction(1, 4),
                    ),
                    (
                        _Fraction(0),
                        _Fraction(-1, 4),
                        _Fraction(1, 4),
                        _Fraction(-1, 4),
                        _Fraction(1, 4),
                        _Fraction(1, 2),
                    ),
                ),
            ),
        )
        self.assertEqual(
            rayleigh.determinantes,
            (
                (
                    _Fraction(3, 16),
                    _Fraction(3, 16),
                    _Fraction(3, 16),
                    _Fraction(3, 16),
                    _Fraction(1, 4),
                    _Fraction(3, 16),
                    _Fraction(3, 16),
                    _Fraction(1, 4),
                    _Fraction(3, 16),
                    _Fraction(1, 4),
                    _Fraction(3, 16),
                    _Fraction(3, 16),
                    _Fraction(3, 16),
                    _Fraction(3, 16),
                    _Fraction(3, 16),
                ),
            ),
        )
        self.assertTrue(rayleigh.foster_cierra)
        self.assertTrue(rayleigh.corte_cierra)
        self.assertTrue(rayleigh.menor_cierra)
        self.assertTrue(rayleigh.arbol_cierra)
        ciclo = _rayleigh_arboles_generadores(self._C4, 4)
        self.assertEqual(ciclo.arboles, (4,))
        self.assertEqual(ciclo.resistencias, ((_Fraction(3, 4),) * 4,))
        self.assertEqual(ciclo.trazas, (_Fraction(3),))
        self.assertEqual(
            ciclo.determinantes,
            (
                (
                    _Fraction(1, 2),
                    _Fraction(1, 2),
                    _Fraction(1, 2),
                    _Fraction(1, 2),
                    _Fraction(1, 2),
                    _Fraction(1, 2),
                ),
            ),
        )
        contador = 0
        for izquierda in range(4):
            for derecha in range(izquierda + 1, 4):
                self.assertEqual(
                    ciclo.determinantes[0][contador],
                    ciclo.resistencias[0][izquierda]
                    * ciclo.resistencias[0][derecha]
                    - ciclo.cortes[0][izquierda][derecha] ** 2,
                )
                contador += 1
        self.assertTrue(ciclo.foster_cierra)
        self.assertTrue(ciclo.menor_cierra)
        self.assertTrue(ciclo.arbol_cierra)
        _sys.stderr.write(
            "MEDICION | P-411a | tau=16, p_e=1/2 y Foster 3 = n-1 en K4 | "
            "Fraction\n"
        )

    def test_p411b_las_cinco_platonicas_cuentan_sus_arboles_y_foster(
        self,
    ) -> None:
        for nombre, aristas, numero, cantidad, tau, probabilidad in (
            self._SOLIDOS
        ):
            rayleigh = _rayleigh_arboles_generadores(aristas, numero)
            self.assertEqual(rayleigh.arboles, (tau,), nombre)
            self.assertEqual(
                rayleigh.contribuciones,
                ((probabilidad * tau,) * cantidad,),
                nombre,
            )
            self.assertEqual(
                rayleigh.resistencias,
                ((probabilidad,) * cantidad,),
                nombre,
            )
            self.assertEqual(
                rayleigh.trazas, (_Fraction(numero - 1),), nombre
            )
            self.assertTrue(rayleigh.foster_cierra, nombre)
            self.assertTrue(rayleigh.corte_cierra, nombre)
            self.assertTrue(rayleigh.menor_cierra, nombre)
            self.assertTrue(rayleigh.arbol_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-411b | tau y p_e = R_eff en las cinco platonicas | "
            "int\n"
        )

    def test_p411c_tetali_es_antisimetrica_y_simetrica_solo_si_regular(
        self,
    ) -> None:
        for aristas, numero, regular in (
            (self._K4, 4, True),
            (self._C4, 4, True),
            (self._CUBE, 8, True),
            (self._OCT, 6, True),
            (self._P4, 4, False),
            (self._P3, 3, False),
            (self._PAW, 4, False),
            (self._K13, 4, False),
        ):
            tetali = _tetali_biarmonico(aristas, numero)
            self.assertEqual(tetali.asimetrias, tetali.identidades, aristas)
            self.assertEqual(tetali.regulares, (regular,), aristas)
            self.assertTrue(tetali.tetali_cierra, aristas)
            self.assertEqual(
                tetali.simetricas, (regular,), aristas
            )
            self.assertEqual(
                tetali.diagonales_constantes, (regular,), aristas
            )
            self.assertTrue(tetali.simetria_cierra, aristas)
            componentes = tetali.componentes[0]
            pares = [
                (origen, destino)
                for origen in componentes
                for destino in componentes
                if origen != destino
            ]
            valores = dict(zip(pares, tetali.asimetrias[0]))
            for (origen, destino), valor in zip(
                pares, tetali.asimetrias[0]
            ):
                self.assertEqual(valor, -valores[(destino, origen)])
        _sys.stderr.write(
            "MEDICION | P-411c | H(u,v)-H(v,u) antisimetrica y simetria "
            "solo regular | Fraction\n"
        )

    def test_p411d_el_sandwich_biarmonico_es_exacto_y_estricto(
        self,
    ) -> None:
        for aristas, numero, traza, cuadrado, inferior, superior in (
            (self._K4, 4, _Fraction(3, 4), _Fraction(3, 16), _Fraction(3, 16), _Fraction(9, 16)),
            (self._C4, 4, _Fraction(5, 4), _Fraction(9, 16), _Fraction(25, 48), _Fraction(25, 16)),
            (self._P4, 4, _Fraction(5, 2), _Fraction(13, 4), _Fraction(25, 12), _Fraction(25, 4)),
            (self._P3, 3, _Fraction(4, 3), _Fraction(10, 9), _Fraction(8, 9), _Fraction(16, 9)),
            (self._PAW, 4, _Fraction(19, 12), _Fraction(169, 144), _Fraction(361, 432), _Fraction(361, 144)),
            (self._K13, 4, _Fraction(9, 4), _Fraction(33, 16), _Fraction(27, 16), _Fraction(81, 16)),
        ):
            tetali = _tetali_biarmonico(aristas, numero)
            self.assertEqual(tetali.trazas, (traza,), aristas)
            self.assertEqual(tetali.trazas_cuadradas, (cuadrado,), aristas)
            self.assertEqual(tetali.inferiores, (inferior,), aristas)
            self.assertEqual(tetali.superiores, (superior,), aristas)
            self.assertEqual(
                tetali.mitades, (numero * cuadrado,), aristas
            )
            self.assertEqual(tetali.degenerados, (False,), aristas)
            self.assertEqual(
                tetali.igualdades,
                (cuadrado == inferior,),
                aristas,
            )
            self.assertLessEqual(inferior, cuadrado, aristas)
            self.assertLess(cuadrado, superior, aristas)
            self.assertTrue(tetali.biarmonico_cierra, aristas)
            self.assertTrue(tetali.sandwich_cierra, aristas)
            self.assertTrue(tetali.estricto_cierra, aristas)
            self.assertTrue(tetali.igualdad_cierra, aristas)
        borde = _tetali_biarmonico(self._K2, 2)
        self.assertEqual(borde.trazas, (_Fraction(1, 2),))
        self.assertEqual(borde.trazas_cuadradas, (_Fraction(1, 4),))
        self.assertEqual(borde.inferiores, (_Fraction(1, 4),))
        self.assertEqual(borde.superiores, (_Fraction(1, 4),))
        self.assertEqual(borde.degenerados, (True,))
        self.assertEqual(borde.igualdades, (True,))
        self.assertTrue(borde.sandwich_cierra)
        _sys.stderr.write(
            "MEDICION | P-411d | 1/2 sum ||L+(e_u-e_v)||^2 = n tr(L+^2) y "
            "sandwich | Fraction\n"
        )

    def test_p411e_el_sandwich_biarmonico_en_las_cinco_platonicas(
        self,
    ) -> None:
        for nombre, aristas, numero, traza, cuadrado in self._BIARMONICO:
            tetali = _tetali_biarmonico(aristas, numero)
            self.assertEqual(tetali.trazas, (traza,), nombre)
            self.assertEqual(tetali.trazas_cuadradas, (cuadrado,), nombre)
            self.assertEqual(tetali.mitades, (numero * cuadrado,), nombre)
            self.assertEqual(tetali.degenerados, (False,), nombre)
            self.assertTrue(tetali.biarmonico_cierra, nombre)
            self.assertTrue(tetali.sandwich_cierra, nombre)
            self.assertTrue(tetali.estricto_cierra, nombre)
            self.assertTrue(tetali.igualdad_cierra, nombre)
            self.assertTrue(tetali.simetria_cierra, nombre)
            self.assertEqual(
                tetali.igualdades,
                (aristas == self._TET,),
                nombre,
            )
        _sys.stderr.write(
            "MEDICION | P-411e | traza y traza cuadrada de L+ en las cinco "
            "platonicas | Fraction\n"
        )

    def test_p411f_las_platonicas_publican_sus_numeros_de_interseccion(
        self,
    ) -> None:
        for (
            nombre,
            aristas,
            numero,
            grado,
            diametro,
            capas,
            interseccion_b,
            interseccion_c,
            interseccion_a,
        ) in self._INTERSECCIONES:
            distancia = _distancia_regular_platonicos(aristas, numero)
            self.assertEqual(distancia.vertices, (numero,), nombre)
            self.assertEqual(distancia.diametros, (diametro,), nombre)
            self.assertEqual(distancia.capas, (capas,), nombre)
            self.assertEqual(
                distancia.intersecciones_b, (interseccion_b,), nombre
            )
            self.assertEqual(
                distancia.intersecciones_c, (interseccion_c,), nombre
            )
            self.assertEqual(
                distancia.adyacencias_a, (interseccion_a,), nombre
            )
            self.assertEqual(distancia.regulares, (True,), nombre)
            self.assertEqual(
                distancia.uniformidades_resistencia,
                ((True,) * (diametro + 1),),
                nombre,
            )
            self.assertEqual(
                distancia.uniformidades_impacto,
                ((True,) * (diametro + 1),),
                nombre,
            )
            for nivel in range(diametro + 1):
                self.assertEqual(
                    interseccion_c[nivel]
                    + interseccion_a[nivel]
                    + interseccion_b[nivel],
                    grado,
                    nombre,
                )
            self.assertTrue(distancia.regular_cierra, nombre)
            self.assertTrue(distancia.recurrencia_cierra, nombre)
            self.assertTrue(distancia.radial_cierra, nombre)
            self.assertTrue(distancia.estructura_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-411f | numeros de interseccion exactos en las cinco "
            "platonicas | int\n"
        )

    def test_p411g_la_recurrencia_radial_reproduce_las_resistencias(
        self,
    ) -> None:
        for (
            nombre,
            aristas,
            numero,
            resistencias,
            deltas,
            recurrencias,
        ) in self._RADIAL:
            distancia = _distancia_regular_platonicos(aristas, numero)
            self.assertEqual(
                distancia.resistencias_capa, (resistencias,), nombre
            )
            self.assertEqual(distancia.deltas, (deltas,), nombre)
            self.assertEqual(
                distancia.recurrencias, (recurrencias,), nombre
            )
            self.assertEqual(
                distancia.objetivos,
                (
                    (_Fraction(2, numero),) * len(recurrencias),
                ),
                nombre,
            )
            self.assertEqual(
                distancia.deltas[0][0],
                _Fraction(numero - 1, len(aristas)),
                nombre,
            )
            self.assertTrue(distancia.recurrencia_cierra, nombre)
            self.assertTrue(distancia.radial_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-411g | c_k Delta_{k-1} - b_k Delta_k = 2/n en las "
            "cinco platonicas | Fraction\n"
        )

    def test_p411h_la_distancia_no_regular_se_publica_sin_refutar(
        self,
    ) -> None:
        for aristas, numero, diametro in (
            (self._P4, 4, 3),
            (self._P3, 3, 2),
            (self._PAW, 4, 2),
        ):
            distancia = _distancia_regular_platonicos(aristas, numero)
            self.assertEqual(distancia.regulares, (False,), aristas)
            self.assertFalse(distancia.regular_cierra, aristas)
            self.assertEqual(distancia.diametros, (diametro,), aristas)
            self.assertEqual(
                len(distancia.recurrencias[0]), diametro - 1, aristas
            )
            self.assertEqual(
                distancia.objetivos,
                ((_Fraction(2, numero),) * (diametro - 1),),
                aristas,
            )
            self.assertTrue(distancia.estructura_cierra, aristas)
            self.assertNotEqual(
                distancia.recurrencias, distancia.objetivos, aristas
            )
        ciclo = _distancia_regular_platonicos(self._C4, 4)
        self.assertEqual(ciclo.regulares, (True,))
        self.assertEqual(ciclo.recurrencias, ((_Fraction(1, 2),),))
        self.assertEqual(ciclo.objetivos, ((_Fraction(1, 2),),))
        self.assertTrue(ciclo.recurrencia_cierra)
        _sys.stderr.write(
            "MEDICION | P-411h | P4, P3 y pata publican regular_cierra=False "
            "sin refutar | Fraction\n"
        )

    def test_p411i_la_cascada_y_los_prefijos_del_anillo_son_estrictos(
        self,
    ) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, rayleigh_arboles_generadores=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                sturm_normalizado_cheeger=True,
                kemeny_hitting_platonicos=True,
                tetali_biarmonico=True,
            )
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                sturm_normalizado_cheeger=True,
                kemeny_hitting_platonicos=True,
                rayleigh_arboles_generadores=True,
                distancia_regular_platonicos=True,
            )
        red = self._completa()
        cuerpo = a_dict_red(red)
        for clave in (
            "rayleigh_arboles_generadores",
            "tetali_biarmonico",
            "distancia_regular_platonicos",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave])
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for prefijo in ("rayleigh_", "tetali_", "distancia_"):
            self.assertTrue(
                any(
                    clave.startswith(prefijo) for clave in descomposicion
                ),
                prefijo,
            )
        _sys.stderr.write(
            "MEDICION | P-411i | cascada 41a -> 41b -> 41c estricta | "
            "ContratoViolado\n"
        )

    def test_p411j_el_verificador_refuta_mutaciones_y_no_regresan_los_anillos(
        self,
    ) -> None:
        red = self._completa()
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        objetivos = (
            ("rayleigh_arboles", 0),
            ("tetali_trazas", 0),
            ("distancia_intersecciones_b", 0),
        )
        for clave, indice in objetivos:
            alterado = _json.loads(_json.dumps(datos))
            descomposicion = alterado["descomposiciones_mobius"][0]
            descomposicion[clave][indice] = (
                descomposicion[clave][indice] + 1
                if isinstance(descomposicion[clave][indice], int)
                else [descomposicion[clave][indice][0] + 1, descomposicion[clave][indice][1]]
            )
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        self.assertEqual(
            TestRedAnillo40._completa(self).digest(),
            "c8ec77bf57327220d31411d8adeaf451b3e5c6776a46ef2f2e8aba91e9b50cd7",
        )
        self.assertEqual(
            red.digest(),
            "27b7de23d30ab925097925db124d0894fc070004a208446183b54a7515c74810",
        )
        self.assertEqual(
            desde_dict_red(a_dict_red(red)).digest(),
            red.digest(),
        )
        plantilla.verificar_red(a_dict_red(red), self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-411j | mutaciones rehasheadas y anillos 5-40 "
            "intactos | ContratoViolado\n"
        )


class TestRedAnillo42(_unittest.TestCase):
    """Falsadores del anillo 42: Kirchhoff, Dirichlet y perfil forestal."""

    _red = TestRedAnillo31._red
    _etapa = TestRedAnillo31._etapa
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K2 = TestRedAnillo36._K2
    _K3 = TestRedAnillo36._K3
    _K4 = TestRedAnillo36._K4
    _C4 = TestRedAnillo36._C4
    _P4 = TestRedAnillo36._P4
    _P3 = TestRedAnillo36._P3
    _K13 = TestRedAnillo36._K13
    _PAW = TestRedAnillo36._PAW
    _TET = TestRedAnillo36._TET
    _CUBE = TestRedAnillo36._CUBE
    _OCT = TestRedAnillo36._OCT
    _ICO = TestRedAnillo36._ICO
    _DOD = TestRedAnillo36._DOD

    _SOLIDOS = TestRedAnillo41._SOLIDOS
    _BIARMONICO = TestRedAnillo41._BIARMONICO

    _DOS_FORESTALES = (
        ("tetraedro", _TET, 4, 16, 48),
        ("cubo", _CUBE, 8, 384, 7424),
        ("octaedro", _OCT, 6, 384, 2496),
        ("icosaedro", _ICO, 12, 5184000, 145152000),
        ("dodecaedro", _DOD, 20, 5184000, 946944000),
    )

    _DIRICHLET = (
        (
            "tetraedro",
            _TET,
            4,
            ((0, 6),),
            ((_Fraction(0), _Fraction(12)),),
            ((_Fraction(0), _Fraction(3)),),
        ),
        (
            "cubo",
            _CUBE,
            8,
            ((0, 12, 12, 4),),
            (
                (
                    _Fraction(0),
                    _Fraction(144, 7),
                    _Fraction(16),
                    _Fraction(24, 5),
                ),
            ),
            (
                (
                    _Fraction(0),
                    _Fraction(7),
                    _Fraction(9),
                    _Fraction(10, 3),
                ),
            ),
        ),
        (
            "octaedro",
            _OCT,
            6,
            ((0, 12, 3),),
            ((_Fraction(0), _Fraction(144, 5), _Fraction(6)),),
            ((_Fraction(0), _Fraction(5), _Fraction(3, 2)),),
        ),
        (
            "icosaedro",
            _ICO,
            12,
            ((0, 30, 30, 6),),
            (
                (
                    _Fraction(0),
                    _Fraction(900, 11),
                    _Fraction(450, 7),
                    _Fraction(12),
                ),
            ),
            (
                (
                    _Fraction(0),
                    _Fraction(11),
                    _Fraction(14),
                    _Fraction(3),
                ),
            ),
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            ((0, 30, 60, 60, 30, 10),),
            (
                (
                    _Fraction(0),
                    _Fraction(900, 19),
                    _Fraction(200, 3),
                    _Fraction(225, 4),
                    _Fraction(450, 17),
                    _Fraction(60, 7),
                ),
            ),
            (
                (
                    _Fraction(0),
                    _Fraction(19),
                    _Fraction(54),
                    _Fraction(64),
                    _Fraction(34),
                    _Fraction(35, 3),
                ),
            ),
        ),
    )

    def _completa(self):
        return self._red(
            4,
            distribucion_contingencia_lodf=True,
            metrica_biarmonica_red=True,
            amortiguamiento_capacitivo_red=True,
            contingencia_doble_woodbury=True,
            curvatura_resistencia_devriendt=True,
            momentos_espectrales_superiores=True,
            metrica_resistencia_foster=True,
            tiempos_impacto_kemeny=True,
            sensibilidad_kirchhoff_braess=True,
            atribucion_energia_kirchhoff=True,
            impedancia_multiterminal=True,
            cheeger_resistivo_corte=True,
            participacion_biarmonica=True,
            divergencia_foster_kirchhoff=True,
            dualidad_platonicas=True,
            arboles_generadores_kirchhoff=True,
            invariantes_vieta_espectrales=True,
            dualidad_resistiva_planar=True,
            impedancia_transferencia_kirchhoff=True,
            momentos_newton_girard=True,
            euler_resistivo_platonicos=True,
            tellegen_ortogonal_ciclo_corte=True,
            cota_kirchhoff_conectividad=True,
            wiener_kirchhoff_platonicos=True,
            shapley_resistivo_foster=True,
            sandwich_sturm_conectividad=True,
            flujo_thomson_platonicos=True,
            kemeny_hitting_commute=True,
            sturm_normalizado_cheeger=True,
            kemeny_hitting_platonicos=True,
            rayleigh_arboles_generadores=True,
            tetali_biarmonico=True,
            distancia_regular_platonicos=True,
            kirchhoff_menor_forests=True,
            energia_dirichlet_armonicas=True,
            arboles_generadores_platonicos=True,
        )

    def test_p421a_los_cofactores_de_matrix_tree_suman_tau_en_k4_y_c4(
        self,
    ) -> None:
        completo = _kirchhoff_menor_forests(self._K4, 4)
        self.assertEqual(completo.vertices, (4,))
        self.assertEqual(completo.aristas, (6,))
        self.assertEqual(completo.arboles, (16,))
        self.assertEqual(completo.menores, (64,))
        self.assertEqual(completo.menores_dos, (48,))
        self.assertEqual(completo.trazas, (_Fraction(3, 4),))
        self.assertEqual(completo.resistencias, (_Fraction(3),))
        self.assertEqual(completo.caracteristicas, (48,))
        self.assertTrue(completo.menor_cierra)
        self.assertTrue(completo.traza_cierra)
        self.assertTrue(completo.dos_forestal_cierra)
        self.assertTrue(completo.resistencia_cierra)
        self.assertTrue(completo.caracteristica_cierra)
        ciclo = _kirchhoff_menor_forests(self._C4, 4)
        self.assertEqual(ciclo.arboles, (4,))
        self.assertEqual(ciclo.menores, (16,))
        self.assertEqual(ciclo.menores_dos, (20,))
        self.assertEqual(ciclo.trazas, (_Fraction(5, 4),))
        self.assertEqual(ciclo.resistencias, (_Fraction(5),))
        self.assertEqual(ciclo.caracteristicas, (20,))
        self.assertTrue(ciclo.menor_cierra)
        self.assertTrue(ciclo.dos_forestal_cierra)
        _sys.stderr.write(
            "MEDICION | P-421a | suma de cofactores = n tau y c_{n-2} = "
            "n tau tr(L+) en K4 y C4 | int\n"
        )

    def test_p421b_las_platonicas_publican_sus_cofactores_y_menores(
        self,
    ) -> None:
        for nombre, aristas, numero, tau, dos in self._DOS_FORESTALES:
            menor = _kirchhoff_menor_forests(aristas, numero)
            self.assertEqual(menor.arboles, (tau,), nombre)
            self.assertEqual(menor.menores, (numero * tau,), nombre)
            self.assertEqual(menor.menores_dos, (dos,), nombre)
            self.assertEqual(menor.caracteristicas, (dos,), nombre)
            self.assertTrue(menor.menor_cierra, nombre)
            self.assertTrue(menor.dos_forestal_cierra, nombre)
            self.assertTrue(menor.caracteristica_cierra, nombre)
        for nombre, aristas, numero, traza, _cuadrado in self._BIARMONICO:
            menor = _kirchhoff_menor_forests(aristas, numero)
            self.assertEqual(menor.trazas, (traza,), nombre)
            self.assertEqual(
                menor.resistencias, (numero * traza,), nombre
            )
            self.assertTrue(menor.traza_cierra, nombre)
            self.assertTrue(menor.resistencia_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-421b | cofactores, menores de orden n-2 y traza de "
            "L+ en las cinco platonicas | int\n"
        )

    def test_p421c_el_bosque_de_dos_componentes_cierra_en_toda_red(
        self,
    ) -> None:
        for aristas, numero in (
            (self._K2, 2),
            (self._K3, 3),
            (self._P3, 3),
            (self._P4, 4),
            (self._PAW, 4),
            (self._K13, 4),
            (self._C4, 4),
            (self._K4, 4),
        ):
            menor = _kirchhoff_menor_forests(aristas, numero)
            self.assertTrue(menor.menor_cierra, aristas)
            self.assertTrue(menor.traza_cierra, aristas)
            self.assertTrue(menor.dos_forestal_cierra, aristas)
            self.assertTrue(menor.resistencia_cierra, aristas)
            self.assertTrue(menor.caracteristica_cierra, aristas)
            self.assertEqual(
                menor.menores_dos[0],
                menor.caracteristicas[0],
                aristas,
            )
        borde = _kirchhoff_menor_forests(self._K2, 2)
        self.assertEqual(borde.menores, (2,))
        self.assertEqual(borde.menores_dos, (1,))
        self.assertEqual(borde.trazas, (_Fraction(1, 2),))
        self.assertEqual(borde.caracteristicas, (1,))
        _sys.stderr.write(
            "MEDICION | P-421c | c_{n-2} = sum_{(u,v)} det L^{(u,v)} y "
            "traza de L+ en toda red | Fraction\n"
        )

    def test_p421d_la_extension_armonica_satisface_dirichlet(
        self,
    ) -> None:
        for aristas, numero, energias, resistencias in (
            (
                self._K4,
                4,
                ((_Fraction(0), _Fraction(12)),),
                ((_Fraction(0), _Fraction(3)),),
            ),
            (
                self._C4,
                4,
                ((_Fraction(0), _Fraction(16, 3), _Fraction(2)),),
                ((_Fraction(0), _Fraction(3), _Fraction(2)),),
            ),
            (
                self._P4,
                4,
                (
                    (
                        _Fraction(0),
                        _Fraction(3),
                        _Fraction(1),
                        _Fraction(1, 3),
                    ),
                ),
                (
                    (
                        _Fraction(0),
                        _Fraction(3),
                        _Fraction(4),
                        _Fraction(3),
                    ),
                ),
            ),
        ):
            dirichlet = _energia_dirichlet_armonicas(aristas, numero)
            self.assertEqual(dirichlet.armonicas, (True,), aristas)
            self.assertEqual(dirichlet.extensiones, (True,), aristas)
            self.assertEqual(dirichlet.dirichlet, (True,), aristas)
            self.assertEqual(dirichlet.conductancias, (True,), aristas)
            self.assertEqual(dirichlet.variacionales, (True,), aristas)
            self.assertEqual(dirichlet.energias_capa, energias, aristas)
            self.assertEqual(
                dirichlet.resistencias_capa, resistencias, aristas
            )
            self.assertTrue(dirichlet.armonica_cierra, aristas)
            self.assertTrue(dirichlet.extension_cierra, aristas)
            self.assertTrue(dirichlet.dirichlet_cierra, aristas)
            self.assertTrue(dirichlet.conductancia_cierra, aristas)
            self.assertTrue(dirichlet.variacional_cierra, aristas)
        _sys.stderr.write(
            "MEDICION | P-421d | E(g) R_eff = 1 y E(g+h) = E(g) + E(h) en "
            "K4, C4 y P4 | Fraction\n"
        )

    def test_p421e_las_capas_radiales_de_las_platonicas_suman_energia(
        self,
    ) -> None:
        for (
            nombre,
            aristas,
            numero,
            pares,
            energias,
            resistencias,
        ) in self._DIRICHLET:
            dirichlet = _energia_dirichlet_armonicas(aristas, numero)
            self.assertEqual(dirichlet.pares_capa, pares, nombre)
            self.assertEqual(dirichlet.energias_capa, energias, nombre)
            self.assertEqual(
                dirichlet.resistencias_capa, resistencias, nombre
            )
            self.assertEqual(
                dirichlet.uniformidades_energia,
                ((True,) * len(pares[0]),),
                nombre,
            )
            self.assertEqual(
                dirichlet.uniformidades_resistencia,
                ((True,) * len(pares[0]),),
                nombre,
            )
            for nivel, cantidad in enumerate(pares[0]):
                if cantidad:
                    self.assertEqual(
                        energias[0][nivel]
                        * (resistencias[0][nivel] / cantidad),
                        _Fraction(cantidad),
                        nombre,
                    )
            self.assertTrue(dirichlet.armonica_cierra, nombre)
            self.assertTrue(dirichlet.dirichlet_cierra, nombre)
            self.assertTrue(dirichlet.conductancia_cierra, nombre)
            self.assertTrue(dirichlet.variacional_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-421e | energia y resistencia por capa radial en las "
            "cinco platonicas | Fraction\n"
        )

    def test_p421f_el_perfil_forestal_reproduce_tau_por_capa(
        self,
    ) -> None:
        for (
            nombre,
            aristas,
            numero,
            cantidad,
            tau,
            probabilidad,
        ) in self._SOLIDOS:
            forestal = _arboles_generadores_platonicos(aristas, numero)
            self.assertEqual(forestal.clases, (nombre,), nombre)
            self.assertEqual(forestal.arboles, (tau,), nombre)
            self.assertEqual(
                forestal.borde_forestal,
                (tau * (numero - 1),),
                nombre,
            )
            self.assertEqual(
                forestal.borde_resistencia,
                (_Fraction(numero - 1),),
                nombre,
            )
            self.assertEqual(forestal.dos_forestales[0] >
                             0, True, nombre)
            self.assertEqual(
                forestal.pares,
                ((numero * (numero - 1) // 2, forestal.diametros[0]),),
                nombre,
            )
            self.assertEqual(
                forestal.uniformidades_forestal,
                ((True,) * (forestal.diametros[0] + 1),),
                nombre,
            )
            self.assertEqual(
                forestal.uniformidades_resistencia,
                ((True,) * (forestal.diametros[0] + 1),),
                nombre,
            )
            self.assertEqual(
                forestal.borde_resistencia[0],
                _Fraction(cantidad) * probabilidad,
                nombre,
            )
            self.assertTrue(forestal.forestal_cierra, nombre)
            self.assertTrue(forestal.dos_forestal_cierra, nombre)
            self.assertTrue(forestal.uniformidad_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-421f | tau_{u,v} = tau R_eff por capa y borde "
            "forestal en las cinco platonicas | int\n"
        )

    def test_p421g_la_dualidad_planar_cierra_entre_las_platonicas(
        self,
    ) -> None:
        aristas = []
        desplazamiento = 0
        for _nombre, grafo, numero in (
            ("tetraedro", self._TET, 4),
            ("cubo", self._CUBE, 8),
            ("octaedro", self._OCT, 6),
            ("icosaedro", self._ICO, 12),
            ("dodecaedro", self._DOD, 20),
        ):
            aristas.extend(
                (primero + desplazamiento, segundo + desplazamiento)
                for primero, segundo in grafo
            )
            desplazamiento += numero
        forestal = _arboles_generadores_platonicos(
            tuple(aristas), desplazamiento
        )
        self.assertEqual(
            forestal.clases,
            ("tetraedro", "cubo", "octaedro", "icosaedro", "dodecaedro"),
        )
        self.assertTrue(forestal.forestal_cierra)
        self.assertTrue(forestal.dos_forestal_cierra)
        self.assertTrue(forestal.uniformidad_cierra)
        self.assertTrue(forestal.tau_dual_cierra)
        self.assertTrue(forestal.borde_dual_cierra)
        self.assertTrue(forestal.arbol_dual_cierra)
        self.assertEqual(forestal.arboles[1], forestal.arboles[2])
        self.assertEqual(forestal.arboles[3], forestal.arboles[4])
        self.assertEqual(
            forestal.borde_forestal[1] + forestal.borde_forestal[2],
            12 * forestal.arboles[1],
        )
        self.assertEqual(
            forestal.borde_forestal[3] + forestal.borde_forestal[4],
            30 * forestal.arboles[3],
        )
        self.assertEqual(
            forestal.borde_resistencia[1]
            + forestal.borde_resistencia[2],
            _Fraction(12),
        )
        self.assertEqual(
            forestal.borde_resistencia[3]
            + forestal.borde_resistencia[4],
            _Fraction(30),
        )
        _sys.stderr.write(
            "MEDICION | P-421g | tau y borde forestal se emparejan por "
            "dualidad planar | Fraction\n"
        )

    def test_p421h_la_cascada_y_los_prefijos_del_anillo_son_estrictos(
        self,
    ) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, kirchhoff_menor_forests=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                distancia_regular_platonicos=True,
                kirchhoff_menor_forests=True,
                energia_dirichlet_armonicas=True,
            )
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                distancia_regular_platonicos=True,
                kirchhoff_menor_forests=True,
                energia_dirichlet_armonicas=True,
                arboles_generadores_platonicos=True,
            )
        red = self._completa()
        cuerpo = a_dict_red(red)
        for clave in (
            "kirchhoff_menor_forests",
            "energia_dirichlet_armonicas",
            "arboles_generadores_platonicos",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave])
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for prefijo in ("menor_", "dirichlet_", "forestal_"):
            self.assertTrue(
                any(
                    clave.startswith(prefijo) for clave in descomposicion
                ),
                prefijo,
            )
        _sys.stderr.write(
            "MEDICION | P-421h | cascada 42a -> 42b -> 42c estricta | "
            "ContratoViolado\n"
        )

    def test_p421i_el_verificador_refuta_mutaciones_y_no_regresan_los_anillos(
        self,
    ) -> None:
        red = self._completa()
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        objetivos = (
            ("menor_cofactores", 0),
            ("dirichlet_energias_capa", 0),
            ("forestal_borde_resistencia", 0),
        )
        for clave, indice in objetivos:
            alterado = _json.loads(_json.dumps(datos))
            descomposicion = alterado["descomposiciones_mobius"][0]
            if isinstance(descomposicion[clave][indice], int):
                descomposicion[clave][indice] += 1
            elif isinstance(descomposicion[clave][indice][0], list):
                descomposicion[clave][indice][0][0] += 1
            else:
                descomposicion[clave][indice][0] += 1
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        self.assertEqual(
            TestRedAnillo41._completa(self).digest(),
            "27b7de23d30ab925097925db124d0894fc070004a208446183b54a7515c74810",
        )
        self.assertEqual(
            red.digest(),
            "b309f445cebdf0750cab77498222a956cf350cb251fa40409c2902629191a74c",
        )
        self.assertEqual(
            desde_dict_red(a_dict_red(red)).digest(),
            red.digest(),
        )
        plantilla.verificar_red(a_dict_red(red), self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-421i | mutaciones rehasheadas y anillos 5-41 "
            "intactos | ContratoViolado\n"
        )


class TestRedAnillo43(_unittest.TestCase):
    """Falsadores del anillo 43: Kron-Schur, Foster y espectro antipodal."""

    _red = TestRedAnillo31._red
    _etapa = TestRedAnillo31._etapa
    _plantilla = TestRedAnillo31._plantilla
    _procedencia = TestRedAnillo31._procedencia

    _K2 = TestRedAnillo36._K2
    _K4 = TestRedAnillo36._K4
    _C4 = TestRedAnillo36._C4
    _TET = TestRedAnillo36._TET
    _CUBE = TestRedAnillo36._CUBE
    _OCT = TestRedAnillo36._OCT
    _ICO = TestRedAnillo36._ICO
    _DOD = TestRedAnillo36._DOD

    _SOLIDOS = TestRedAnillo42._SOLIDOS
    _BIARMONICO = TestRedAnillo42._BIARMONICO

    _KRON = (
        (
            "tetraedro",
            _TET,
            4,
            16,
            _Fraction(8),
            _Fraction(2),
            _Fraction(3),
            _Fraction(16, 3),
            (_Fraction(1, 2), _Fraction(1, 2), _Fraction(1, 2)),
        ),
        (
            "cubo",
            _CUBE,
            8,
            384,
            _Fraction(224),
            _Fraction(12, 7),
            _Fraction(114),
            _Fraction(64, 19),
            (_Fraction(7, 12), _Fraction(7, 12), _Fraction(3, 4)),
        ),
        (
            "octaedro",
            _OCT,
            6,
            384,
            _Fraction(192),
            _Fraction(2),
            _Fraction(56),
            _Fraction(48, 7),
            (_Fraction(1, 2), _Fraction(5, 12), _Fraction(5, 12)),
        ),
        (
            "icosaedro",
            _ICO,
            12,
            5184000,
            _Fraction(1900800),
            _Fraction(30, 11),
            _Fraction(522720),
            _Fraction(1200, 121),
            (_Fraction(11, 30), _Fraction(11, 30), _Fraction(11, 30)),
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            5184000,
            _Fraction(3283200),
            _Fraction(30, 19),
            _Fraction(1905120),
            _Fraction(400, 147),
            (_Fraction(19, 30), _Fraction(9, 10), _Fraction(19, 30)),
        ),
    )

    _FOSTER = (
        ("tetraedro", _TET, 4, 3, 3),
        ("cubo", _CUBE, 8, 5, 7),
        ("octaedro", _OCT, 6, 7, 5),
        ("icosaedro", _ICO, 12, 19, 11),
        ("dodecaedro", _DOD, 20, 11, 19),
    )

    _POLINOMIOS = (
        ("tetraedro", _TET, 4, 16, (((0, 1), 1), ((-4, 1), 3))),
        (
            "cubo",
            _CUBE,
            8,
            384,
            (((0, 1), 1), ((-2, 1), 3), ((-4, 1), 3), ((-6, 1), 1)),
        ),
        (
            "octaedro",
            _OCT,
            6,
            384,
            (((0, 1), 1), ((-4, 1), 3), ((-6, 1), 2)),
        ),
        (
            "icosaedro",
            _ICO,
            12,
            5184000,
            (((0, 1), 1), ((20, -10, 1), 3), ((-6, 1), 5)),
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            5184000,
            (
                ((0, 1), 1),
                ((4, -6, 1), 3),
                ((-2, 1), 5),
                ((-3, 1), 4),
                ((-5, 1), 4),
            ),
        ),
    )

    _ANTIPODAL = (
        (
            "tetraedro",
            _TET,
            4,
            (1, 3),
            (0, 3),
            (_Fraction(0), _Fraction(3, 2)),
            _Fraction(3, 2),
            _Fraction(3, 4),
            (_Fraction(1, 2), _Fraction(1, 2), _Fraction(1, 2)),
        ),
        (
            "cubo",
            _CUBE,
            8,
            (1, 3, 3, 1),
            (0, 3, 3, 1),
            (
                _Fraction(0),
                _Fraction(7, 4),
                _Fraction(9, 4),
                _Fraction(5, 6),
            ),
            _Fraction(29, 6),
            _Fraction(29, 12),
            (_Fraction(5, 6),),
        ),
        (
            "octaedro",
            _OCT,
            6,
            (1, 4, 1),
            (0, 4, 1),
            (_Fraction(0), _Fraction(5, 3), _Fraction(1, 2)),
            _Fraction(13, 6),
            _Fraction(13, 12),
            (_Fraction(1, 2),),
        ),
        (
            "icosaedro",
            _ICO,
            12,
            (1, 5, 5, 1),
            (0, 5, 5, 1),
            (
                _Fraction(0),
                _Fraction(11, 6),
                _Fraction(7, 3),
                _Fraction(1, 2),
            ),
            _Fraction(14, 3),
            _Fraction(7, 3),
            (_Fraction(1, 2),),
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            (1, 3, 6, 6, 3, 1),
            (0, 3, 6, 6, 3, 1),
            (
                _Fraction(0),
                _Fraction(19, 10),
                _Fraction(27, 5),
                _Fraction(32, 5),
                _Fraction(17, 5),
                _Fraction(7, 6),
            ),
            _Fraction(274, 15),
            _Fraction(137, 15),
            (_Fraction(7, 6),),
        ),
    )

    _BASE = {
        "distribucion_contingencia_lodf": True,
        "metrica_biarmonica_red": True,
        "amortiguamiento_capacitivo_red": True,
        "contingencia_doble_woodbury": True,
        "curvatura_resistencia_devriendt": True,
        "momentos_espectrales_superiores": True,
        "metrica_resistencia_foster": True,
        "tiempos_impacto_kemeny": True,
        "sensibilidad_kirchhoff_braess": True,
        "atribucion_energia_kirchhoff": True,
        "impedancia_multiterminal": True,
        "cheeger_resistivo_corte": True,
        "participacion_biarmonica": True,
        "divergencia_foster_kirchhoff": True,
        "dualidad_platonicas": True,
        "arboles_generadores_kirchhoff": True,
        "invariantes_vieta_espectrales": True,
        "dualidad_resistiva_planar": True,
        "impedancia_transferencia_kirchhoff": True,
        "momentos_newton_girard": True,
        "euler_resistivo_platonicos": True,
        "tellegen_ortogonal_ciclo_corte": True,
        "cota_kirchhoff_conectividad": True,
        "wiener_kirchhoff_platonicos": True,
        "shapley_resistivo_foster": True,
        "sandwich_sturm_conectividad": True,
        "flujo_thomson_platonicos": True,
        "kemeny_hitting_commute": True,
        "sturm_normalizado_cheeger": True,
        "kemeny_hitting_platonicos": True,
        "rayleigh_arboles_generadores": True,
        "tetali_biarmonico": True,
        "distancia_regular_platonicos": True,
        "kirchhoff_menor_forests": True,
        "energia_dirichlet_armonicas": True,
        "arboles_generadores_platonicos": True,
        "reduccion_kron_schur": True,
        "foster_ciclos_ortogonalidad": True,
        "antipodal_espectral_platonicos": True,
    }

    def _completa(self):
        return self._red(4, **dict(self._BASE))

    def _incidencia_y_corte(self, aristas, numero):
        orden, _componentes, grados, pseudo = _pseudo_de_la_red(
            aristas, numero
        )
        incidencia = _matriz_incidencia_1(orden, numero)
        traspuesta = [
            [incidencia[vertice][arista] for vertice in range(numero)]
            for arista in range(len(orden))
        ]
        corte = [
            [
                sum(
                    traspuesta[primera][vertice]
                    * pseudo[vertice][otro]
                    * incidencia[otro][segunda]
                    for vertice in range(numero)
                    for otro in range(numero)
                )
                for segunda in range(len(orden))
            ]
            for primera in range(len(orden))
        ]
        nodal = [
            [
                sum(
                    incidencia[vertice][primera]
                    * corte[primera][segunda]
                    * traspuesta[segunda][otro]
                    for primera in range(len(orden))
                    for segunda in range(len(orden))
                )
                for otro in range(numero)
            ]
            for vertice in range(numero)
        ]
        return incidencia, corte, nodal, orden, grados

    def test_p431a_la_reduccion_de_kron_es_exacta_en_k4(self) -> None:
        klein = _reduccion_kron_schur(self._K4, 4)
        self.assertEqual(klein.componentes, ((0, 1, 2, 3),))
        self.assertEqual(klein.vertices, (4,))
        self.assertEqual(klein.aristas, (6,))
        self.assertEqual(klein.terminales, ((0, 1),))
        self.assertEqual(klein.terminales_tres, ((0, 1, 2),))
        self.assertEqual(
            klein.reducidos,
            (
                (
                    (_Fraction(2), _Fraction(-2)),
                    (_Fraction(-2), _Fraction(2)),
                ),
            ),
        )
        self.assertEqual(
            klein.reducidos_tres,
            (
                (
                    (
                        _Fraction(8, 3),
                        _Fraction(-4, 3),
                        _Fraction(-4, 3),
                    ),
                    (
                        _Fraction(-4, 3),
                        _Fraction(8, 3),
                        _Fraction(-4, 3),
                    ),
                    (
                        _Fraction(-4, 3),
                        _Fraction(-4, 3),
                        _Fraction(8, 3),
                    ),
                ),
            ),
        )
        self.assertEqual(klein.resistencias, ((_Fraction(1, 2),),))
        self.assertEqual(
            klein.resistencias_tres,
            ((_Fraction(1, 2), _Fraction(1, 2), _Fraction(1, 2)),),
        )
        self.assertEqual(klein.determinantes, (_Fraction(8),))
        self.assertEqual(klein.determinantes_tres, (_Fraction(3),))
        self.assertEqual(klein.forestales, (16,))
        self.assertEqual(klein.tau_reducido, (_Fraction(2),))
        self.assertEqual(klein.tau_reducido_tres, (_Fraction(16, 3),))
        for posicion, fila in enumerate(klein.reducidos[0]):
            self.assertEqual(sum(fila), 0)
            self.assertGreater(fila[posicion], 0)
        self.assertLess(klein.reducidos[0][0][1], 0)
        for cierra in (
            klein.simetria_cierra,
            klein.anulacion_cierra,
            klein.negatividad_cierra,
            klein.resistencia_cierra,
            klein.forestal_cierra,
        ):
            self.assertTrue(cierra)
        _sys.stderr.write(
            "MEDICION | P-431a | Kron-Schur sobre los terminales de K4: "
            "R = 1/2, det = 8 y tau = 16 | Fraction\n"
        )

    def test_p431b_las_platonicas_conservan_tau_al_reducir(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            tau,
            determinante,
            tau_red,
            determinante_tres,
            tau_red_tres,
            resistencias_tres,
        ) in self._KRON:
            klein = _reduccion_kron_schur(aristas, numero)
            self.assertEqual(klein.forestales, (tau,), nombre)
            self.assertEqual(klein.determinantes, (determinante,), nombre)
            self.assertEqual(klein.tau_reducido, (tau_red,), nombre)
            self.assertEqual(
                klein.determinantes_tres, (determinante_tres,), nombre
            )
            self.assertEqual(
                klein.tau_reducido_tres, (tau_red_tres,), nombre
            )
            self.assertEqual(
                klein.resistencias_tres, (resistencias_tres,), nombre
            )
            self.assertEqual(
                klein.determinantes[0] * klein.tau_reducido[0], tau, nombre
            )
            self.assertEqual(
                klein.determinantes_tres[0] * klein.tau_reducido_tres[0],
                tau,
                nombre,
            )
            self.assertEqual(len(klein.terminales[0]), 2, nombre)
            self.assertEqual(len(klein.terminales_tres[0]), 3, nombre)
            for posicion, fila in enumerate(klein.reducidos[0]):
                self.assertEqual(sum(fila), 0, nombre)
                for indice, valor in enumerate(fila):
                    if indice == posicion:
                        self.assertGreater(valor, 0, nombre)
                    else:
                        self.assertLessEqual(valor, 0, nombre)
            for posicion in range(len(klein.reducidos[0])):
                for otra in range(len(klein.reducidos[0])):
                    self.assertEqual(
                        klein.reducidos[0][posicion][otra],
                        klein.reducidos[0][otra][posicion],
                        nombre,
                    )
            for cierra in (
                klein.simetria_cierra,
                klein.anulacion_cierra,
                klein.negatividad_cierra,
                klein.resistencia_cierra,
                klein.forestal_cierra,
            ):
                self.assertTrue(cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-431b | tau = tau(L_red) det(L_II) en las cinco "
            "platonicas | Fraction\n"
        )

    def test_p431c_los_terminales_cortos_y_las_islas_son_exactos(self) -> None:
        borde = _reduccion_kron_schur(self._K2, 2)
        self.assertEqual(
            borde.reducidos,
            (
                (
                    (_Fraction(1), _Fraction(-1)),
                    (_Fraction(-1), _Fraction(1)),
                ),
            ),
        )
        self.assertEqual(borde.resistencias, ((_Fraction(1),),))
        self.assertEqual(borde.terminales_tres, ((),))
        self.assertEqual(borde.reducidos_tres, ((),))
        self.assertEqual(borde.resistencias_tres, ((),))
        self.assertEqual(borde.determinantes_tres, (_Fraction(1),))
        self.assertEqual(borde.tau_reducido_tres, (_Fraction(1),))
        ciclo = _reduccion_kron_schur(self._C4, 4)
        self.assertEqual(
            ciclo.reducidos,
            (
                (
                    (_Fraction(4, 3), _Fraction(-4, 3)),
                    (_Fraction(-4, 3), _Fraction(4, 3)),
                ),
            ),
        )
        self.assertEqual(ciclo.resistencias, ((_Fraction(3, 4),),))
        self.assertEqual(
            ciclo.resistencias_tres,
            ((_Fraction(3, 4), _Fraction(1), _Fraction(3, 4)),),
        )
        self.assertEqual(ciclo.determinantes, (_Fraction(3),))
        self.assertEqual(ciclo.determinantes_tres, (_Fraction(2),))
        self.assertEqual(ciclo.tau_reducido, (_Fraction(4, 3),))
        self.assertEqual(ciclo.tau_reducido_tres, (_Fraction(2),))
        self.assertEqual(
            ciclo.determinantes[0] * ciclo.tau_reducido[0], 4
        )
        self.assertEqual(
            ciclo.determinantes_tres[0] * ciclo.tau_reducido_tres[0], 4
        )
        partida = _reduccion_kron_schur(((0, 1), (2, 3)), 5)
        self.assertEqual(partida.componentes, ((0, 1), (2, 3), (4,)))
        self.assertEqual(partida.terminales, ((0, 1), (0, 1), (0,)))
        self.assertEqual(partida.terminales_tres, ((), (), ()))
        self.assertEqual(partida.resistencias, ((_Fraction(1),),
                                                (_Fraction(1),), ()))
        self.assertEqual(partida.reducidos_tres, ((), (), ()))
        self.assertEqual(partida.forestales, (1, 1, 1))
        for cierra in (
            partida.simetria_cierra,
            partida.anulacion_cierra,
            partida.negatividad_cierra,
            partida.resistencia_cierra,
            partida.forestal_cierra,
        ):
            self.assertTrue(cierra)
        _sys.stderr.write(
            "MEDICION | P-431c | terminales incompletos, bucles e islas en "
            "Kron-Schur | Fraction\n"
        )

    def test_p431d_el_corte_nodal_conserva_los_grados(self) -> None:
        incidencia, corte, nodal, orden, grados = self._incidencia_y_corte(
            self._K4, 4
        )
        self.assertEqual(len(orden), 6)
        self.assertEqual(
            tuple(nodal[vertice][vertice] for vertice in range(4)), grados
        )
        self.assertEqual(sum(corte[arista][arista] for arista in range(6)), 3)
        klein = _foster_ciclos_ortogonalidad(self._K4, 4)
        self.assertEqual(klein.betti_1, (3,))
        self.assertEqual(klein.bosques, (0,))
        self.assertEqual(klein.trazas_corte, (3,))
        self.assertEqual(klein.conservaciones, (True,))
        for nombre, aristas, numero, betti, traza in self._FOSTER:
            foster = _foster_ciclos_ortogonalidad(aristas, numero)
            self.assertEqual(foster.betti_1, (betti,), nombre)
            self.assertEqual(foster.bosques, (0,), nombre)
            self.assertEqual(foster.trazas_corte, (traza,), nombre)
            self.assertEqual(foster.conservaciones, (True,), nombre)
            self.assertEqual(traza, numero - 1, nombre)
            self.assertTrue(foster.conservacion_cierra, nombre)
            self.assertTrue(foster.foster_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-431d | (B P_corte B^T)_vv = d_v y tr P_corte = n-1 "
            "en K4 y las platonicas | Fraction\n"
        )

    def test_p431e_los_ciclos_fundamentales_son_ortogonales_al_corte(
        self,
    ) -> None:
        incidencia, corte, _nodal, orden, _grados = self._incidencia_y_corte(
            self._K4, 4
        )
        klein = _foster_ciclos_ortogonalidad(self._K4, 4)
        self.assertEqual(klein.cuerdas, ((3, 4, 5),))
        self.assertEqual(
            klein.soportes,
            (
                (
                    ((0, -1), (1, 1), (3, -1)),
                    ((0, -1), (2, 1), (4, -1)),
                    ((1, -1), (2, 1), (5, -1)),
                ),
            ),
        )
        for soporte in klein.soportes[0]:
            vector = [0] * len(orden)
            for posicion, signo in soporte:
                vector[posicion] = signo
            for fila in range(4):
                self.assertEqual(
                    sum(
                        incidencia[fila][columna] * vector[columna]
                        for columna in range(len(orden))
                    ),
                    0,
                )
            for fila in range(len(orden)):
                self.assertEqual(
                    sum(
                        corte[fila][columna] * vector[columna]
                        for columna in range(len(orden))
                    ),
                    0,
                )
            for fila in range(len(orden)):
                self.assertEqual(
                    sum(
                        (
                            (1 if fila == columna else 0)
                            - corte[fila][columna]
                        )
                        * vector[columna]
                        for columna in range(len(orden))
                    ),
                    vector[fila],
                )
        self.assertEqual(klein.cierres, (True, True, True))
        self.assertEqual(klein.anulaciones, (True, True, True))
        self.assertEqual(klein.fijaciones, (True, True, True))
        for nombre, aristas, numero, betti, _traza in self._FOSTER:
            foster = _foster_ciclos_ortogonalidad(aristas, numero)
            self.assertEqual(len(foster.cuerdas[0]), betti, nombre)
            self.assertEqual(len(foster.soportes[0]), betti, nombre)
            self.assertEqual(foster.cierres, (True,) * betti, nombre)
            self.assertEqual(foster.anulaciones, (True,) * betti, nombre)
            self.assertEqual(foster.fijaciones, (True,) * betti, nombre)
            for indice, soporte in enumerate(foster.soportes[0]):
                for vertice, coeficiente in soporte:
                    self.assertIn(vertice, range(len(aristas)), nombre)
                    self.assertNotEqual(coeficiente, 0)
            self.assertTrue(foster.cierre_cierra, nombre)
            self.assertTrue(foster.anulacion_cierra, nombre)
            self.assertTrue(foster.fijacion_cierra, nombre)
            self.assertTrue(foster.ortogonalidad_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-431e | B c_f = 0, P_corte c_f = 0 y P_ciclo c_f = "
            "c_f en K4 y las platonicas | Fraction\n"
        )

    def test_p431f_el_polinomio_caracteristico_factoriza_exacto(self) -> None:
        def multiplicar(izquierda, derecha):
            resultado = [0] * (len(izquierda) + len(derecha) - 1)
            for indice, coeficiente in enumerate(izquierda):
                for posicion, factor in enumerate(derecha):
                    resultado[indice + posicion] += coeficiente * factor
            return resultado

        for nombre, aristas, numero, tau, factores in self._POLINOMIOS:
            anti = _antipodal_espectral_platonicos(aristas, numero)
            esperado = [1]
            for coeficientes, exponente in factores:
                for _repeticion in range(exponente):
                    esperado = multiplicar(esperado, list(coeficientes))
            self.assertEqual(anti.grados, (numero,), nombre)
            self.assertEqual(list(anti.polinomios[0]), esperado, nombre)
            self.assertEqual(anti.derivadas, (numero * tau,), nombre)
            self.assertEqual(abs(anti.polinomios[0][1]), numero * tau, nombre)
            self.assertEqual(anti.forestales, (tau,), nombre)
            self.assertTrue(anti.espectro_cierra, nombre)
            self.assertTrue(anti.derivada_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-431f | factorizacion entera del polinomio "
            "caracteristico y |P'(0)| = n tau | int\n"
        )

    def test_p431g_la_suma_de_foster_radial_es_exacta(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            _capas,
            _pares,
            _resistencias,
            radial,
            traza,
            _antipodales,
        ) in self._ANTIPODAL:
            anti = _antipodal_espectral_platonicos(aristas, numero)
            self.assertEqual(anti.trazas, (traza,), nombre)
            self.assertEqual(anti.foster_radial, (radial,), nombre)
            self.assertEqual(anti.foster_radial[0], 2 * traza, nombre)
            self.assertTrue(anti.foster_cierra, nombre)
        for nombre, aristas, numero, traza, _cuadrado in self._BIARMONICO:
            anti = _antipodal_espectral_platonicos(aristas, numero)
            self.assertEqual(anti.trazas, (traza,), nombre)
        _sys.stderr.write(
            "MEDICION | P-431g | suma de Foster radial = n L+_00 + tr L+ = "
            "2 tr L+ en las platonicas | Fraction\n"
        )

    def test_p431h_las_antipodales_reproducen_la_resistencia_radial(
        self,
    ) -> None:
        for (
            nombre,
            aristas,
            numero,
            capas,
            pares,
            resistencias,
            _radial,
            _traza,
            antipodales,
        ) in self._ANTIPODAL:
            anti = _antipodal_espectral_platonicos(aristas, numero)
            self.assertEqual(anti.clases, (nombre,), nombre)
            self.assertEqual(anti.capas, (capas,), nombre)
            self.assertEqual(anti.pares_capa, (pares,), nombre)
            self.assertEqual(
                anti.resistencias_capa, (resistencias,), nombre
            )
            self.assertEqual(
                anti.uniformidades_capa,
                ((True,) * len(capas),),
                nombre,
            )
            self.assertEqual(anti.antipodales, (antipodales,), nombre)
            self.assertEqual(anti.antipodal_uniforme, (True,), nombre)
            self.assertTrue(anti.antipodal_cierra, nombre)
            self.assertEqual(len(resistencias), len(capas), nombre)
        _sys.stderr.write(
            "MEDICION | P-431h | resistencia antipodal por capa radial en las "
            "cinco platonicas | Fraction\n"
        )

    def test_p431i_la_cascada_y_los_prefijos_del_anillo_son_estrictos(
        self,
    ) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, reduccion_kron_schur=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, foster_ciclos_ortogonalidad=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, antipodal_espectral_platonicos=True)
        for clave, previa in (
            ("reduccion_kron_schur", "arboles_generadores_platonicos"),
            ("foster_ciclos_ortogonalidad", "reduccion_kron_schur"),
            ("antipodal_espectral_platonicos", "foster_ciclos_ortogonalidad"),
        ):
            rota = dict(self._BASE)
            rota[clave] = True
            rota[previa] = False
            with self.assertRaises(ContratoViolado):
                self._red(4, **rota)
        red = self._completa()
        cuerpo = a_dict_red(red)
        for clave in (
            "reduccion_kron_schur",
            "foster_ciclos_ortogonalidad",
            "antipodal_espectral_platonicos",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave])
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for prefijo in ("kron_", "foster_", "antipodal_"):
            self.assertTrue(
                any(
                    clave.startswith(prefijo) for clave in descomposicion
                ),
                prefijo,
            )
        _sys.stderr.write(
            "MEDICION | P-431i | cascada 43a -> 43b -> 43c estricta | "
            "ContratoViolado\n"
        )

    def test_p431j_el_verificador_refuta_mutaciones_y_no_regresan_los_anillos(
        self,
    ) -> None:
        red = self._completa()
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        objetivos = (
            "kron_resistencias",
            "foster_trazas_corte",
            "antipodal_forestales",
        )
        for clave in objetivos:
            alterado = _json.loads(_json.dumps(datos))
            descomposicion = alterado["descomposiciones_mobius"][0]
            if isinstance(descomposicion[clave][0], int):
                descomposicion[clave][0] += 1
            elif isinstance(descomposicion[clave][0][0], list):
                descomposicion[clave][0][0][0] += 1
            else:
                descomposicion[clave][0][0] += 1
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(desde_dict_red(datos).digest(), red.digest())
        self.assertEqual(
            TestRedAnillo42._completa(self).digest(),
            "b309f445cebdf0750cab77498222a956cf350cb251fa40409c2902629191a74c",
        )
        self.assertEqual(
            red.digest(),
            "7ca3202772e7ee9b07dc874e67234e3393a899e8d2ed7ff96f054ed97cfea14e",
        )
        self.assertEqual(
            desde_dict_red(a_dict_red(red)).digest(),
            red.digest(),
        )
        plantilla.verificar_red(a_dict_red(red), self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-431j | mutaciones rehasheadas y anillos 5-42 "
            "intactos | ContratoViolado\n"
        )


class TestRedAnillo44(_unittest.TestCase):
    """Falsadores del anillo 44: triangulo, Rayleigh-Foster y bosques."""

    _red = TestRedAnillo43._red
    _etapa = TestRedAnillo43._etapa
    _plantilla = TestRedAnillo43._plantilla
    _procedencia = TestRedAnillo43._procedencia

    _K2 = TestRedAnillo43._K2
    _K4 = TestRedAnillo43._K4
    _C4 = TestRedAnillo43._C4
    _P4 = TestRedAnillo42._P4
    _PAW = TestRedAnillo42._PAW
    _TET = TestRedAnillo43._TET
    _CUBE = TestRedAnillo43._CUBE
    _OCT = TestRedAnillo43._OCT
    _ICO = TestRedAnillo43._ICO
    _DOD = TestRedAnillo43._DOD

    _STAR4 = ((0, 1), (0, 2), (0, 3))

    _BASE = TestRedAnillo43._BASE
    _BASE44 = dict(TestRedAnillo43._BASE)
    _BASE44["ley_triangulo_kron_arboles"] = True
    _BASE44["dirichlet_neumann_rayleigh"] = True
    _BASE44["polinomio_bosques_platonicos"] = True

    def _completa(self):
        return self._red(4, **dict(self._BASE44))

    _LEY = (
        ("tetraedro", _TET, 4, 24, 0, 24, 0),
        ("cubo", _CUBE, 8, 336, 0, 336, 0),
        ("octaedro", _OCT, 6, 120, 0, 120, 0),
        ("icosaedro", _ICO, 12, 1320, 0, 1320, 0),
        ("dodecaedro", _DOD, 20, 6840, 0, 6840, 0),
        ("K2", _K2, 2, 0, 0, 0, 0),
        ("P4", _P4, 4, 24, 8, 16, 8),
        ("STAR4", _STAR4, 4, 24, 6, 18, 6),
        ("C4", _C4, 4, 24, 0, 24, 0),
        ("PAW", _PAW, 4, 24, 4, 20, 4),
    )

    _CANONICAS = (
        (
            "tetraedro",
            _TET,
            4,
            (0, 1, 2),
            (_Fraction(4, 3),) * 3,
            _Fraction(1, 2),
            False,
        ),
        (
            "cubo",
            _CUBE,
            8,
            (0, 1, 2),
            (_Fraction(24, 19), _Fraction(40, 57), _Fraction(24, 19)),
            _Fraction(3, 4),
            False,
        ),
        (
            "octaedro",
            _OCT,
            6,
            (0, 1, 2),
            (_Fraction(8, 7), _Fraction(12, 7), _Fraction(12, 7)),
            _Fraction(1, 2),
            False,
        ),
        (
            "icosaedro",
            _ICO,
            12,
            (0, 1, 2),
            (_Fraction(20, 11),) * 3,
            _Fraction(11, 30),
            False,
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            (0, 1, 2),
            (
                _Fraction(60, 49),
                _Fraction(60, 49),
                _Fraction(220, 441),
            ),
            _Fraction(11, 30),
            False,
        ),
        ("K2", _K2, 2, (), (), _Fraction(0), False),
        (
            "P4",
            _P4,
            4,
            (0, 1, 2),
            (_Fraction(1), _Fraction(1), _Fraction(0)),
            _Fraction(0),
            True,
        ),
        (
            "STAR4",
            _STAR4,
            4,
            (0, 1, 2),
            (_Fraction(1), _Fraction(0), _Fraction(1)),
            _Fraction(2),
            False,
        ),
        (
            "C4",
            _C4,
            4,
            (0, 1, 2),
            (_Fraction(1), _Fraction(1), _Fraction(1, 2)),
            _Fraction(1, 2),
            False,
        ),
        (
            "PAW",
            _PAW,
            4,
            (0, 1, 2),
            (_Fraction(1), _Fraction(1), _Fraction(1)),
            _Fraction(2, 3),
            False,
        ),
    )

    _NEUMANN = (
        (
            "tetraedro",
            _TET,
            4,
            (0, 1, 2),
            _Fraction(8, 3),
            (0, 1),
            _Fraction(1, 2),
            _Fraction(1, 3),
            16,
            24,
        ),
        (
            "cubo",
            _CUBE,
            8,
            (0, 1, 2),
            _Fraction(48, 19),
            (0, 1),
            _Fraction(7, 12),
            _Fraction(7, 19),
            384,
            608,
        ),
        (
            "octaedro",
            _OCT,
            6,
            (0, 1, 2),
            _Fraction(20, 7),
            (0, 2),
            _Fraction(5, 12),
            _Fraction(5, 17),
            384,
            544,
        ),
        (
            "icosaedro",
            _ICO,
            12,
            (0, 1, 2),
            _Fraction(40, 11),
            (0, 1),
            _Fraction(11, 30),
            _Fraction(11, 41),
            5184000,
            7084800,
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            (0, 1, 2),
            _Fraction(760, 441),
            (0, 1),
            _Fraction(19, 30),
            _Fraction(19, 49),
            5184000,
            8467200,
        ),
        (
            "K2",
            _K2,
            2,
            (0, 1),
            _Fraction(1),
            (0, 1),
            _Fraction(1),
            _Fraction(1, 2),
            1,
            2,
        ),
        (
            "P4",
            _P4,
            4,
            (0, 1, 2),
            _Fraction(1),
            (0, 1),
            _Fraction(1),
            _Fraction(1, 2),
            1,
            2,
        ),
        (
            "STAR4",
            _STAR4,
            4,
            (0, 1, 2),
            _Fraction(2),
            (0, 1),
            _Fraction(1),
            _Fraction(1, 2),
            1,
            2,
        ),
        (
            "C4",
            _C4,
            4,
            (0, 1, 2),
            _Fraction(3, 2),
            (0, 1),
            _Fraction(3, 4),
            _Fraction(3, 7),
            4,
            7,
        ),
        (
            "PAW",
            _PAW,
            4,
            (0, 1, 2),
            _Fraction(2),
            (0, 1),
            _Fraction(2, 3),
            _Fraction(2, 5),
            3,
            5,
        ),
    )

    _BOSQUES = (
        (
            "tetraedro",
            _TET,
            4,
            "tetraedro",
            (64, 48, 12, 1),
            16,
            64,
            125,
            48,
            _Fraction(3, 4),
        ),
        (
            "cubo",
            _CUBE,
            8,
            "cubo",
            (3072, 7424, 7488, 4080, 1296, 240, 24, 1),
            384,
            3072,
            23625,
            7424,
            _Fraction(29, 12),
        ),
        (
            "octaedro",
            _OCT,
            6,
            "octaedro",
            (2304, 2496, 1072, 228, 24, 1),
            384,
            2304,
            6125,
            2496,
            _Fraction(13, 12),
        ),
        (
            "icosaedro",
            _ICO,
            12,
            "icosaedro",
            (
                62208000,
                145152000,
                151027200,
                92563200,
                37167360,
                10278080,
                1999776,
                274080,
                25960,
                1620,
                60,
                1,
            ),
            5184000,
            62208000,
            500697337,
            145152000,
            _Fraction(7, 3),
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            "dodecaedro",
            (
                103680000,
                946944000,
                3956083200,
                10062677760,
                17500613888,
                22151582400,
                21200220000,
                15725392800,
                9188186040,
                4272053076,
                1589097980,
                473430705,
                112616640,
                21221620,
                3124488,
                351510,
                29160,
                1680,
                60,
                1,
            ),
            5184000,
            103680000,
            107307307008,
            946944000,
            _Fraction(137, 15),
        ),
        (
            "K2",
            _K2,
            2,
            "otro",
            (2, 1),
            1,
            2,
            3,
            1,
            _Fraction(1, 2),
        ),
        (
            "P4",
            _P4,
            4,
            "otro",
            (4, 10, 6, 1),
            1,
            4,
            21,
            10,
            _Fraction(5, 2),
        ),
        (
            "STAR4",
            _STAR4,
            4,
            "otro",
            (4, 9, 6, 1),
            1,
            4,
            20,
            9,
            _Fraction(9, 4),
        ),
        (
            "C4",
            _C4,
            4,
            "otro",
            (16, 20, 8, 1),
            4,
            16,
            45,
            20,
            _Fraction(5, 4),
        ),
        (
            "PAW",
            _PAW,
            4,
            "otro",
            (12, 19, 8, 1),
            3,
            12,
            40,
            19,
            _Fraction(19, 12),
        ),
    )

    _DORADO = (
        (
            "icosaedro",
            _ICO,
            12,
            (20, 10, 1),
            20,
            (7776, 6480, 2160, 360, 30, 1),
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            (4, 6, 1),
            20,
            (
                1620000,
                7506000,
                15886800,
                20331240,
                17546762,
                10781121,
                4850328,
                1617324,
                399612,
                72246,
                9288,
                804,
                42,
                1,
            ),
        ),
    )

    @staticmethod
    def _convolucion(izquierda, derecha):
        producto = [0] * (len(izquierda) + len(derecha) - 1)
        for indice, valor in enumerate(izquierda):
            for orden, otro in enumerate(derecha):
                producto[indice + orden] += valor * otro
        while len(producto) > 1 and producto[-1] == 0:
            producto.pop()
        return tuple(producto)

    def test_p441a_la_desigualdad_triangular_es_exacta(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            ternas,
            separaciones,
            positivas,
            anulaciones,
        ) in self._LEY:
            ley = _ley_triangulo_kron_arboles(aristas, numero)
            self.assertEqual(ley.ternas, (ternas,), nombre)
            self.assertEqual(ley.separaciones, (separaciones,), nombre)
            self.assertEqual(ley.positivas, (positivas,), nombre)
            self.assertEqual(ley.anulaciones, (anulaciones,), nombre)
            self.assertEqual(positivas + anulaciones, ternas, nombre)
            self.assertEqual(separaciones, anulaciones, nombre)
            self.assertTrue(ley.triangulo_cierra, nombre)
            self.assertTrue(ley.separacion_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-441a | Delta >= 0 en 10 grafos y 8736 ternas | "
            "Fraction\n"
        )

    def test_p441b_el_exceso_se_anula_solo_con_separacion(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            canonicas,
            conductancias,
            delta,
            separa,
        ) in self._CANONICAS:
            ley = _ley_triangulo_kron_arboles(aristas, numero)
            self.assertEqual(ley.canonicas, (canonicas,), nombre)
            self.assertEqual(ley.deltas, (delta,), nombre)
            self.assertEqual(ley.separa_canonica, (separa,), nombre)
            if canonicas:
                self.assertEqual(delta == 0, separa, nombre)
        _sys.stderr.write(
            "MEDICION | P-441b | Delta = 0 si y solo si v separa u de w | "
            "Fraction\n"
        )

    def test_p441c_la_terna_canonica_reconstruye_kron(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            canonicas,
            conductancias,
            delta,
            separa,
        ) in self._CANONICAS:
            ley = _ley_triangulo_kron_arboles(aristas, numero)
            self.assertEqual(ley.conductancias, (conductancias,), nombre)
            self.assertTrue(ley.reconstruccion_cierra, nombre)
            if conductancias:
                c_uv, c_vw, c_uw = conductancias
                suma = c_uv * c_vw + c_vw * c_uw + c_uw * c_uv
                if suma != 0:
                    self.assertEqual(delta, 2 * c_uw / suma, nombre)
        _sys.stderr.write(
            "MEDICION | P-441c | Delta = 2 c_uw / S reconstruido del Schur | "
            "Fraction\n"
        )

    def test_p441d_puente_y_aditividad_coinciden_en_arboles(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            _ternas,
            _separaciones,
            _positivas,
            _anulaciones,
        ) in self._LEY:
            ley = _ley_triangulo_kron_arboles(aristas, numero)
            self.assertTrue(ley.puente_cierra, nombre)
            self.assertTrue(ley.aditividad_cierra, nombre)
            es_arbol = len(aristas) == numero - 1
            if es_arbol:
                self.assertEqual(ley.aristas, (len(aristas),), nombre)
                self.assertEqual(ley.vertices, (numero,), nombre)
        _sys.stderr.write(
            "MEDICION | P-441d | m = n - 1 si y solo si toda arista es "
            "puente y R aditiva | conforme\n"
        )

    def test_p441e_la_energia_armonica_iguala_la_entrada_neumann(
        self,
    ) -> None:
        for (
            nombre,
            aristas,
            numero,
            terminales,
            energia,
            arista,
            _r,
            _r_prima,
            _tau,
            _tau_prima,
        ) in self._NEUMANN:
            neu = _dirichlet_neumann_rayleigh(aristas, numero)
            self.assertEqual(neu.terminales, (terminales,), nombre)
            self.assertEqual(neu.energias, (energia,), nombre)
            self.assertEqual(neu.fronteras, (energia,), nombre)
            self.assertTrue(neu.energia_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-441e | E(phi) = phi^T L_red phi = (L_red)_00 | "
            "Fraction\n"
        )

    def test_p441f_rayleigh_foster_es_exacto_bajo_perturbacion(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            _terminales,
            _energia,
            arista,
            r,
            r_prima,
            tau,
            tau_prima,
        ) in self._NEUMANN:
            neu = _dirichlet_neumann_rayleigh(aristas, numero)
            self.assertEqual(neu.aristas_perturbadas, (arista,), nombre)
            self.assertEqual(neu.resistencias, (r,), nombre)
            self.assertEqual(neu.resistencias_perturbadas, (r_prima,), nombre)
            self.assertEqual(r_prima, r / (1 + r), nombre)
            self.assertEqual(neu.forestales, (tau,), nombre)
            self.assertEqual(neu.forestales_perturbados, (tau_prima,), nombre)
            self.assertEqual(tau_prima, tau * (1 + r), nombre)
            self.assertTrue(neu.rayleigh_cierra, nombre)
            self.assertTrue(neu.forestal_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-441f | R' = R/(1+R) y tau' = tau (1+R) | Fraction\n"
        )

    def test_p441g_la_perturbacion_no_aumenta_las_resistencias(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            _terminales,
            _energia,
            _arista,
            _r,
            _r_prima,
            _tau,
            _tau_prima,
        ) in self._NEUMANN:
            neu = _dirichlet_neumann_rayleigh(aristas, numero)
            self.assertTrue(neu.monotonia_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-441g | R' <= R en todo par tras delta = 1 | "
            "Fraction\n"
        )

    def test_p441h_el_polinomio_de_bosques_cumple_sus_identidades(
        self,
    ) -> None:
        for (
            nombre,
            aristas,
            numero,
            clase,
            polinomio,
            tau,
            f0,
            total,
            f1,
            traza,
        ) in self._BOSQUES:
            bos = _polinomio_bosques_platonicos(aristas, numero)
            self.assertEqual(bos.clases, (clase,), nombre)
            self.assertEqual(bos.polinomios, (polinomio,), nombre)
            self.assertEqual(bos.grados, (len(polinomio) - 1,), nombre)
            self.assertEqual(bos.forestales, (tau,), nombre)
            self.assertEqual(bos.primeros, (f0,), nombre)
            self.assertEqual(bos.totales, (total,), nombre)
            self.assertEqual(bos.derivadas, (f1,), nombre)
            self.assertEqual(bos.trazas, (traza,), nombre)
            self.assertEqual(f0, numero * tau, nombre)
            self.assertEqual(f0, polinomio[0], nombre)
            self.assertEqual(f1, polinomio[1], nombre)
            self.assertEqual(sum(polinomio), total, nombre)
            self.assertEqual(_Fraction(f1), _Fraction(f0) * traza, nombre)
            self.assertTrue(bos.bosque_cierra, nombre)
            self.assertTrue(bos.derivada_cierra, nombre)
            self.assertTrue(bos.total_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-441h | F(0) = n tau, F(1) = det(I + L) y "
            "f_1 = f_0 tr L+ | Fraction\n"
        )

    def test_p441i_el_discriminante_dorado_es_exacto(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            factor,
            discriminante,
            cociente,
        ) in self._DORADO:
            bos = _polinomio_bosques_platonicos(aristas, numero)
            self.assertEqual(bos.cuadraticas, (factor,), nombre)
            self.assertEqual(bos.multiplicidades, (3,), nombre)
            self.assertEqual(bos.discriminantes, (discriminante,), nombre)
            self.assertEqual(bos.cocientes, (cociente,), nombre)
            self.assertEqual(
                factor[1] * factor[1] - 4 * factor[0] * factor[2],
                discriminante,
                nombre,
            )
            self.assertTrue(bos.cuadratica_cierra, nombre)
            self.assertTrue(bos.discriminante_cierra, nombre)
            cubo = self._convolucion(
                self._convolucion(factor, factor), factor
            )
            self.assertEqual(
                self._convolucion(cubo, list(cociente)),
                bos.polinomios[0],
                nombre,
            )
        self.assertEqual(
            _polinomio_bosques_platonicos(self._TET, 4).cuadraticas,
            ((),),
        )
        _sys.stderr.write(
            "MEDICION | P-441i | (x^2 + 10x + 20)^3 y (x^2 + 6x + 4)^3 | "
            "disc = 20\n"
        )

    def test_p441j_la_cascada_y_las_mutaciones_refutan(self) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, ley_triangulo_kron_arboles=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, dirichlet_neumann_rayleigh=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, polinomio_bosques_platonicos=True)
        for clave, previa in (
            ("ley_triangulo_kron_arboles", "antipodal_espectral_platonicos"),
            ("dirichlet_neumann_rayleigh", "ley_triangulo_kron_arboles"),
            (
                "polinomio_bosques_platonicos",
                "dirichlet_neumann_rayleigh",
            ),
        ):
            rota = dict(self._BASE44)
            rota[clave] = True
            rota[previa] = False
            with self.assertRaises(ContratoViolado):
                self._red(4, **rota)
        red = self._completa()
        cuerpo = a_dict_red(red)
        for clave in (
            "ley_triangulo_kron_arboles",
            "dirichlet_neumann_rayleigh",
            "polinomio_bosques_platonicos",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave])
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for clave in (
            "ley_ternas",
            "neumann_energias",
            "polinomio_bosques_polinomios",
        ):
            self.assertIn(clave, descomposicion)
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        for clave in (
            "ley_ternas",
            "neumann_energias",
            "polinomio_bosques_totales",
        ):
            alterado = _json.loads(_json.dumps(datos))
            des = alterado["descomposiciones_mobius"][0]
            valor = des[clave][0]
            if isinstance(valor, list):
                des[clave][0][0] += 1
            else:
                des[clave][0] += 1
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        self.assertEqual(
            TestRedAnillo43._completa(self).digest(),
            "7ca3202772e7ee9b07dc874e67234e3393a899e8d2ed7ff96f054ed97cfea14e",
        )
        self.assertEqual(
            red.digest(),
            "1e87e9eca67c1f308bd8dcf5356a41aa777ae099fcf5ecd7d40af9eb2417a9e4",
        )
        self.assertEqual(
            desde_dict_red(a_dict_red(red)).digest(),
            red.digest(),
        )
        plantilla.verificar_red(a_dict_red(red), self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-441j | cascada 44a -> 44b -> 44c y mutaciones "
            "rehasheadas | ContratoViolado\n"
        )


class TestRedAnillo45(_unittest.TestCase):
    """Falsadores del anillo 45: seccion de Kron, fibra y jacobiano."""

    _red = TestRedAnillo43._red
    _etapa = TestRedAnillo43._etapa
    _plantilla = TestRedAnillo43._plantilla
    _procedencia = TestRedAnillo43._procedencia

    _K2 = TestRedAnillo43._K2
    _K4 = TestRedAnillo43._K4
    _C4 = TestRedAnillo43._C4
    _P4 = TestRedAnillo42._P4
    _PAW = TestRedAnillo42._PAW
    _TET = TestRedAnillo43._TET
    _CUBE = TestRedAnillo43._CUBE
    _OCT = TestRedAnillo43._OCT
    _ICO = TestRedAnillo43._ICO
    _DOD = TestRedAnillo43._DOD

    _STAR4 = ((0, 1), (0, 2), (0, 3))
    _WHEEL5 = (
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 0),
        (4, 0),
        (4, 1),
        (4, 2),
        (4, 3),
    )

    _BASE = TestRedAnillo43._BASE
    _BASE45 = dict(TestRedAnillo44._BASE44)
    _BASE45["seccion_canonica_kron"] = True
    _BASE45["testigos_fibra_kron"] = True
    _BASE45["rango_jacobiano_kron"] = True

    def _completa(self):
        return self._red(4, **dict(self._BASE45))

    _SECCION = (
        (
            "tetraedro",
            _TET,
            4,
            (0, 1, 2),
            1,
            3,
            3,
            (_Fraction(4, 3), _Fraction(4, 3), _Fraction(4, 3)),
            3,
            3,
            True,
        ),
        (
            "cubo",
            _CUBE,
            8,
            (0, 1, 2),
            5,
            3,
            3,
            (_Fraction(24, 19), _Fraction(24, 19), _Fraction(40, 57)),
            3,
            9,
            True,
        ),
        (
            "octaedro",
            _OCT,
            6,
            (0, 1, 2),
            3,
            3,
            3,
            (_Fraction(8, 7), _Fraction(12, 7), _Fraction(12, 7)),
            3,
            9,
            True,
        ),
        (
            "icosaedro",
            _ICO,
            12,
            (0, 1, 2),
            9,
            3,
            3,
            (
                _Fraction(20, 11),
                _Fraction(20, 11),
                _Fraction(20, 11),
            ),
            3,
            27,
            True,
        ),
        (
            "dodecaedro",
            _DOD,
            20,
            (0, 1, 2),
            17,
            3,
            3,
            (
                _Fraction(60, 49),
                _Fraction(220, 441),
                _Fraction(60, 49),
            ),
            3,
            27,
            True,
        ),
        (
            "K2",
            _K2,
            2,
            (0, 1),
            0,
            1,
            1,
            (_Fraction(1),),
            1,
            0,
            False,
        ),
        (
            "P4",
            _P4,
            4,
            (0, 1, 2),
            1,
            3,
            2,
            (_Fraction(1), _Fraction(0), _Fraction(1)),
            2,
            1,
            True,
        ),
        (
            "STAR4",
            _STAR4,
            4,
            (0, 1, 2),
            1,
            3,
            2,
            (_Fraction(1), _Fraction(1), _Fraction(0)),
            2,
            1,
            True,
        ),
        (
            "C4",
            _C4,
            4,
            (0, 1, 2),
            1,
            3,
            3,
            (_Fraction(1), _Fraction(1, 2), _Fraction(1)),
            3,
            1,
            True,
        ),
        (
            "PAW",
            _PAW,
            4,
            (0, 1, 2),
            1,
            3,
            3,
            (_Fraction(1), _Fraction(1), _Fraction(1)),
            3,
            1,
            True,
        ),
        (
            "WHEEL5",
            _WHEEL5,
            5,
            (0, 1, 2),
            2,
            3,
            3,
            (
                _Fraction(15, 11),
                _Fraction(9, 11),
                _Fraction(15, 11),
            ),
            3,
            5,
            True,
        ),
    )

    _WYE = (
        _Fraction(1),
        _Fraction(2),
        _Fraction(3),
    )
    _DELTA = (
        _Fraction(1, 3),
        _Fraction(1, 2),
        _Fraction(1),
    )
    _WYE_DELTA_RESISTENCIAS = (
        _Fraction(3, 2),
        _Fraction(4, 3),
        _Fraction(5, 6),
    )
    _CAMINO = (
        (_Fraction(1), _Fraction(2)),
        (_Fraction(3, 4), _Fraction(6)),
    )

    @staticmethod
    def _laplaciano_de_la_seccion(tamano, pares, conductancias):
        seccion = [[_Fraction(0)] * tamano for _ in range(tamano)]
        for (primero, segundo), valor in zip(pares, conductancias):
            seccion[primero][primero] += valor
            seccion[segundo][segundo] += valor
            seccion[primero][segundo] -= valor
            seccion[segundo][primero] -= valor
        return seccion

    def test_p451a_la_seccion_canonica_reproduce_kron(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            terminales,
            _interiores,
            pares,
            aristas_seccion,
            conductancias,
            _rango,
            _dof,
            _no_inyectiva,
        ) in self._SECCION:
            seccion = _seccion_canonica_kron(aristas, numero)
            self.assertEqual(seccion.terminales, (terminales,), nombre)
            self.assertEqual(seccion.pares, (pares,), nombre)
            self.assertEqual(
                seccion.aristas_seccion, (aristas_seccion,), nombre
            )
            self.assertEqual(seccion.conductancias, (conductancias,), nombre)
            self.assertTrue(seccion.seccion_cierra, nombre)
            self.assertTrue(seccion.positividad_cierra, nombre)
            self.assertTrue(seccion.anulacion_cierra, nombre)
            matriz = seccion.reducidos[0]
            tamano = len(terminales)
            for fila in range(tamano):
                self.assertEqual(
                    sum(matriz[fila * tamano : (fila + 1) * tamano]),
                    0,
                    nombre,
                )
                for columna in range(tamano):
                    if fila != columna:
                        self.assertLessEqual(
                            matriz[fila * tamano + columna], 0, nombre
                        )
            for indice, (primero, segundo) in enumerate(
                (i, j)
                for i in range(tamano)
                for j in range(i + 1, tamano)
            ):
                self.assertEqual(
                    -matriz[primero * tamano + segundo],
                    conductancias[indice],
                    nombre,
                )
        _sys.stderr.write(
            "MEDICION | P-451a | L_red = L_TT - L_TI L_II^-1 L_IT en 11 "
            "grafos | Fraction\n"
        )

    def test_p451b_la_seccion_no_tiene_interiores(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            terminales,
            _interiores,
            pares,
            _aristas_seccion,
            conductancias,
            _rango,
            _dof,
            _no_inyectiva,
        ) in self._SECCION:
            seccion = _seccion_canonica_kron(aristas, numero)
            self.assertTrue(seccion.resistencia_cierra, nombre)
            tamano = len(terminales)
            reconstruido = self._laplaciano_de_la_seccion(
                tamano,
                (
                    (primero, segundo)
                    for primero in range(tamano)
                    for segundo in range(primero + 1, tamano)
                ),
                conductancias,
            )
            aplanado = [
                valor for fila in reconstruido for valor in fila
            ]
            self.assertEqual(seccion.reducidos[0], tuple(aplanado), nombre)
            self.assertEqual(len(seccion.resistencias[0]), pares, nombre)
        _sys.stderr.write(
            "MEDICION | P-451b | la grafica de terminales reproduce L_red sin "
            "vertices interiores | Fraction\n"
        )

    def test_p451c_la_seccion_olvida_los_interiores(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            terminales,
            interiores,
            _pares,
            _aristas_seccion,
            _conductancias,
            _rango,
            _dof,
            no_inyectiva,
        ) in self._SECCION:
            seccion = _seccion_canonica_kron(aristas, numero)
            self.assertEqual(seccion.vertices, (numero,), nombre)
            self.assertEqual(seccion.interiores, (interiores,), nombre)
            self.assertEqual(
                seccion.no_inyectiva, (no_inyectiva,), nombre
            )
            self.assertEqual(
                interiores, numero - len(terminales), nombre
            )
            self.assertEqual(
                no_inyectiva, numero > len(terminales), nombre
            )
        _sys.stderr.write(
            "MEDICION | P-451c | n > |T| si y solo si la seccion pierde "
            "vertices | Fraction\n"
        )

    def test_p451d_la_estrella_y_el_triangulo_son_indistinguibles(self) -> None:
        testigos = _testigos_fibra_kron(self._TET, 4)
        self.assertEqual(testigos.wye_conductancias, self._WYE)
        self.assertEqual(testigos.delta_conductancias, self._DELTA)
        self.assertEqual(
            testigos.wye_delta_resistencias,
            self._WYE_DELTA_RESISTENCIAS,
        )
        self.assertTrue(testigos.wye_delta_cierra)
        r12, r13, r23 = self._WYE_DELTA_RESISTENCIAS
        w1, w2, w3 = self._WYE
        self.assertEqual(r12, 1 / w1 + 1 / w2)
        self.assertEqual(r13, 1 / w1 + 1 / w3)
        self.assertEqual(r23, 1 / w2 + 1 / w3)
        self.assertEqual((r12, r13, r23), self._WYE_DELTA_RESISTENCIAS)
        delta = self._DELTA
        total = w1 + w2 + w3
        for conductancia, producto in zip(
            delta, (w1 * w2, w1 * w3, w2 * w3)
        ):
            self.assertEqual(conductancia, producto / total)
        directa = delta[0]
        serie = 1 / (1 / delta[1] + 1 / delta[2])
        self.assertEqual(1 / (directa + serie), _Fraction(3, 2))
        _sys.stderr.write(
            "MEDICION | P-451d | Y(1,2,3) y Delta(1/3,1/2,1) dan el mismo "
            "L_red | Fraction\n"
        )

    def test_p451e_el_camino_oculto_es_una_fibra_no_trivial(self) -> None:
        testigos = _testigos_fibra_kron(self._TET, 4)
        self.assertEqual(testigos.camino_conductancias, self._CAMINO)
        self.assertEqual(
            testigos.camino_resistencias,
            (_Fraction(3, 2), _Fraction(3, 2)),
        )
        self.assertTrue(testigos.camino_cierra)
        self.assertTrue(testigos.fibra_cierra)
        primera, segunda = self._CAMINO
        self.assertEqual(1 / primera[0] + 1 / primera[1], _Fraction(3, 2))
        self.assertEqual(1 / segunda[0] + 1 / segunda[1], _Fraction(3, 2))
        _sys.stderr.write(
            "MEDICION | P-451e | (1,2) y (3/4,6) comparten R = 3/2 | "
            "Fraction\n"
        )

    def test_p451f_el_rango_exacto_fija_los_grados_de_libertad(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            _terminales,
            _interiores,
            pares,
            _aristas_seccion,
            _conductancias,
            rango,
            dof,
            _no_inyectiva,
        ) in self._SECCION:
            rango_kron = _rango_jacobiano_kron(aristas, numero)
            self.assertEqual(rango_kron.rangos, (rango,), nombre)
            self.assertEqual(
                rango_kron.grados_libertad, (dof,), nombre
            )
            self.assertEqual(rango_kron.pares, (pares,), nombre)
            self.assertEqual(
                dof, len(aristas) - rango, nombre
            )
            self.assertLessEqual(rango, min(pares, len(aristas)), nombre)
            self.assertTrue(rango_kron.rango_cierra, nombre)
            self.assertTrue(rango_kron.dof_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-451f | dof = m - rango(J) en 11 grafos | "
            "Fraction\n"
        )

    def test_p451g_la_rueda_de_cuatro_terminales_pierde_dos(self) -> None:
        rango = _rango_jacobiano_kron(self._WHEEL5, 5)
        self.assertEqual(rango.testigos, (
            "estrella_3",
            "camino_oculto",
            "rueda_5",
        ))
        self.assertEqual(rango.testigos_vertices, (4, 3, 5))
        self.assertEqual(rango.testigos_aristas, (3, 2, 8))
        self.assertEqual(
            rango.testigos_terminales, ((0, 1, 2), (0, 2), (0, 1, 2, 3))
        )
        self.assertEqual(rango.testigos_pares, (3, 1, 6))
        self.assertEqual(rango.testigos_rangos, (3, 1, 6))
        self.assertEqual(rango.testigos_grados, (0, 1, 2))
        rueda = rango.testigos_jacobianos[2]
        self.assertEqual(len(rueda), 6)
        self.assertTrue(all(len(fila) == 8 for fila in rueda))
        _sys.stderr.write(
            "MEDICION | P-451g | rueda de 5 vertices y 4 terminales: 8 - 6 "
            "= 2 | Fraction\n"
        )

    def test_p451h_estrella_y_camino_fijan_el_jacobiano(self) -> None:
        rango = _rango_jacobiano_kron(self._TET, 4)
        estrella = rango.testigos_jacobianos[0]
        self.assertEqual(
            estrella,
            (
                (
                    _Fraction(2, 9),
                    _Fraction(2, 9),
                    _Fraction(-1, 9),
                ),
                (
                    _Fraction(2, 9),
                    _Fraction(-1, 9),
                    _Fraction(2, 9),
                ),
                (
                    _Fraction(-1, 9),
                    _Fraction(2, 9),
                    _Fraction(2, 9),
                ),
            ),
        )
        camino = rango.testigos_jacobianos[1]
        self.assertEqual(
            camino,
            ((_Fraction(1, 4), _Fraction(1, 4)),),
        )
        _sys.stderr.write(
            "MEDICION | P-451h | J de la estrella (2/9) y del camino (1/4) | "
            "Fraction\n"
        )

    def test_p451i_el_jacobiano_tiene_la_forma_de_la_reduccion(self) -> None:
        for (
            nombre,
            aristas,
            numero,
            _terminales,
            _interiores,
            pares,
            _aristas_seccion,
            _conductancias,
            _rango,
            _dof,
            _no_inyectiva,
        ) in self._SECCION:
            rango = _rango_jacobiano_kron(aristas, numero)
            jacobiano = rango.jacobianos[0]
            self.assertEqual(len(jacobiano), pares, nombre)
            self.assertTrue(
                all(len(fila) == len(aristas) for fila in jacobiano),
                nombre,
            )
            self.assertEqual(rango.aristas, (len(aristas),), nombre)
            self.assertEqual(rango.vertices, (numero,), nombre)
            self.assertEqual(
                rango.terminales[0], tuple(range(min(3, numero))), nombre
            )
        _sys.stderr.write(
            "MEDICION | P-451i | J es de P x m y las terminales son las "
            "primeras | Fraction\n"
        )

    def test_p451j_la_cascada_y_las_mutaciones_refutan(self) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, seccion_canonica_kron=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, testigos_fibra_kron=True)
        with self.assertRaises(ContratoViolado):
            self._red(4, rango_jacobiano_kron=True)
        for clave, previa in (
            ("seccion_canonica_kron", "polinomio_bosques_platonicos"),
            ("testigos_fibra_kron", "seccion_canonica_kron"),
            ("rango_jacobiano_kron", "testigos_fibra_kron"),
        ):
            rota = dict(self._BASE45)
            rota[clave] = True
            rota[previa] = False
            with self.assertRaises(ContratoViolado):
                self._red(4, **rota)
        red = self._completa()
        cuerpo = a_dict_red(red)
        for clave in (
            "seccion_canonica_kron",
            "testigos_fibra_kron",
            "rango_jacobiano_kron",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave])
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for clave in (
            "seccion_conductancias",
            "fibra_wye_delta_cierra",
            "jacobiano_grados_libertad",
        ):
            self.assertIn(clave, descomposicion)
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        def perturba(valor):
            if isinstance(valor, bool):
                return not valor, True
            if isinstance(valor, list):
                for indice in range(len(valor)):
                    nuevo, hecho = perturba(valor[indice])
                    if hecho:
                        valor[indice] = nuevo
                        return valor, True
                return valor, False
            if isinstance(valor, int):
                return valor + 1, True
            return valor, False

        for clave in (
            "seccion_conductancias",
            "fibra_wye_delta_cierra",
            "jacobiano_rangos",
        ):
            alterado = _json.loads(_json.dumps(datos))
            des = alterado["descomposiciones_mobius"][0]
            des[clave], _hecho = perturba(des[clave])
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        plantilla.verificar_red(a_dict_red(red), self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-451j | cascada 45a -> 45b -> 45c y mutaciones "
            "rehasheadas | ContratoViolado\n"
        )


class TestRedAnillo46(_unittest.TestCase):
    """Falsadores del anillo 46: armonica, curvatura hiperdual y balance."""

    _red = TestRedAnillo43._red
    _etapa = TestRedAnillo43._etapa
    _plantilla = TestRedAnillo43._plantilla
    _procedencia = TestRedAnillo43._procedencia

    _K2 = TestRedAnillo43._K2
    _K4 = TestRedAnillo43._K4
    _C4 = TestRedAnillo43._C4
    _P4 = TestRedAnillo42._P4
    _PAW = TestRedAnillo42._PAW
    _TET = TestRedAnillo43._TET
    _CUBE = TestRedAnillo43._CUBE
    _OCT = TestRedAnillo43._OCT
    _ICO = TestRedAnillo43._ICO
    _DOD = TestRedAnillo43._DOD

    _STAR4 = ((0, 1), (0, 2), (0, 3))
    _WHEEL5 = (
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 0),
        (4, 0),
        (4, 1),
        (4, 2),
        (4, 3),
    )

    _BASE46 = dict(TestRedAnillo45._BASE45)
    _BASE46["energia_armonica_schur"] = True
    _BASE46["curvatura_hiperdual_kron"] = True
    _BASE46["balance_grados_libertad_kron"] = True

    def _completa(self):
        return self._red(4, **dict(self._BASE46))

    _ARMONICA = (
        ("tetraedro", _K4, 4, (0, 1, 2, 1), _Fraction(8), _Fraction(3)),
        ("cuadrado", _C4, 4, (0, 1, 2, 1), _Fraction(4), _Fraction(2)),
        ("estrella", _STAR4, 4, (0, 1, 2, 0), _Fraction(5), _Fraction(1)),
        ("camino", _P4, 4, (0, 1, 2, 2), _Fraction(2), _Fraction(1)),
        (
            "rueda",
            _WHEEL5,
            5,
            (0, 1, 2, 1, 1),
            _Fraction(6),
            _Fraction(3),
        ),
    )

    @staticmethod
    def _laplaciano(numero: int, aristas) -> List[List[int]]:
        matriz = [[0] * numero for _ in range(numero)]
        for primero, segundo in aristas:
            matriz[primero][primero] += 1
            matriz[segundo][segundo] += 1
            matriz[primero][segundo] -= 1
            matriz[segundo][primero] -= 1
        return matriz

    def test_p461a_la_extension_interior_es_armonica(self) -> None:
        for nombre, aristas, numero, _extension, _energia, _brecha in (
            self._ARMONICA
        ):
            armonica = _energia_armonica_schur(aristas, numero)
            self.assertEqual(len(armonica.equilibrios), 1, nombre)
            self.assertTrue(
                all(valor == 0 for valor in armonica.equilibrios[0]),
                nombre,
            )
            self.assertEqual(
                armonica.energias, armonica.energias_seccion, nombre
            )
            self.assertTrue(armonica.equilibrio_cierra, nombre)
            self.assertTrue(armonica.energia_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-461a | (L u*)_I = 0 y u*^T L u* = u_T^T L_red "
            "u_T en 5 grafos | Fraction\n"
        )

    def test_p461b_pitagoras_energetico_y_brecha(self) -> None:
        for nombre, aristas, numero, _extension, energia, brecha in (
            self._ARMONICA
        ):
            armonica = _energia_armonica_schur(aristas, numero)
            self.assertEqual(armonica.energias, (energia,), nombre)
            self.assertEqual(armonica.brechas, (brecha,), nombre)
            self.assertEqual(
                armonica.energias_perturbadas,
                (energia + brecha,),
                nombre,
            )
            self.assertTrue(armonica.pitagoras_cierra, nombre)
        sin_interior = _energia_armonica_schur(
            ((0, 1), (0, 2), (1, 2)), 3
        )
        self.assertEqual(sin_interior.interiores, (0,))
        self.assertEqual(sin_interior.brechas, (_Fraction(0),))
        self.assertEqual(
            sin_interior.extensiones[0], sin_interior.potenciales_frontera[0]
        )
        self.assertTrue(sin_interior.pitagoras_cierra)
        _sys.stderr.write(
            "MEDICION | P-461b | E(u* + d) = E(u*) + d^T L_II d con "
            "brecha > 0 solo con interior | Fraction\n"
        )

    def test_p461c_la_brecha_es_la_diagonal_interior(self) -> None:
        for nombre, aristas, numero, extension, _energia, brecha in (
            self._ARMONICA
        ):
            armonica = _energia_armonica_schur(aristas, numero)
            terminales = armonica.terminales[0]
            self.assertEqual(
                tuple(extension[posicion] for posicion in terminales),
                armonica.potenciales_frontera[0],
                nombre,
            )
            laplaciano = self._laplaciano(numero, aristas)
            interior = [
                indice
                for indice in range(numero)
                if indice not in terminales
            ]
            self.assertEqual(
                brecha, _Fraction(laplaciano[interior[0]][interior[0]]),
                nombre,
            )
            self.assertEqual(
                armonica.extensiones[0], tuple(_Fraction(v) for v in extension)
            )
        _sys.stderr.write(
            "MEDICION | P-461c | u*|_T = u_T y la brecha es L_II[0][0] en "
            "5 grafos | Fraction\n"
        )

    def test_p461d_la_curvatura_distingue_plano_de_curvo(self) -> None:
        curvatura = _curvatura_hiperdual_kron(self._WHEEL5, 5)
        self.assertEqual(
            curvatura.testigos, ("delta_3", "estrella_3", "camino_oculto")
        )
        self.assertEqual(
            curvatura.testigos_lineales, (True, False, False)
        )
        self.assertEqual(curvatura.testigos_curvos, (False, True, True))
        plano = curvatura.testigos_curvaturas[0]
        self.assertTrue(all(valor == 0 for fila in plano for valor in fila))
        estrella = curvatura.testigos_curvaturas[1]
        self.assertTrue(
            any(valor != 0 for fila in estrella for valor in fila)
        )
        camino = curvatura.testigos_curvaturas[2]
        self.assertTrue(
            any(valor != 0 for fila in camino for valor in fila)
        )
        self.assertTrue(curvatura.lineal_cierra)
        self.assertTrue(curvatura.curvatura_cierra)
        _sys.stderr.write(
            "MEDICION | P-461d | el plano lineal y el interior oculto "
            "curvan en Q[e1,e2]/(e1^2,e2^2) | Fraction\n"
        )

    def test_p461e_el_hessiano_es_simetrico_y_exacto(self) -> None:
        curvatura = _curvatura_hiperdual_kron(self._WHEEL5, 5)
        hessiano = curvatura.curvaturas[0]
        tamaño = len(hessiano)
        for fila in range(tamaño):
            for columna in range(tamaño):
                self.assertEqual(
                    hessiano[fila][columna],
                    hessiano[columna][fila],
                )
        # orden canonico: (0,1), (0,3), (0,4), (1,2), (1,4), (2,3),
        # (2,4), (3,4). Las aristas terminal-terminal van en fila nula.
        self.assertEqual(hessiano[0], (_Fraction(0),) * tamaño)
        self.assertEqual(hessiano[3], (_Fraction(0),) * tamaño)
        self.assertEqual(hessiano[1][1], _Fraction(48, 1331))
        self.assertEqual(hessiano[2][2], _Fraction(126, 1331))
        self.assertEqual(hessiano[4][4], _Fraction(192, 1331))
        self.assertEqual(hessiano[1][2], _Fraction(25, 1331))
        self.assertNotEqual(hessiano[1][2], 0)
        _sys.stderr.write(
            "MEDICION | P-461e | H de la rueda: 48, 126 y 192 sobre 1331; "
            "filas terminal-terminal nulas | Fraction\n"
        )

    def test_p461f_el_hiperdual_se_cuadra_a_dos_e1e2(self) -> None:
        semilla = _HiperDualKron(0, 1, 1, 0)
        self.assertEqual(semilla * semilla, _HiperDualKron(0, 0, 0, 2))
        self.assertEqual(
            _HiperDualKron(1, 1, 0, 0) * _HiperDualKron(1, 0, 1, 0),
            _HiperDualKron(1, 1, 1, 1),
        )
        valor = _HiperDualKron(2, 3, 5, 7)
        self.assertEqual(valor * valor.inverso(), _HiperDualKron(1))
        with self.assertRaises(Exception):
            _HiperDualKron(0, 1, 0, 0).inverso()
        _sys.stderr.write(
            "MEDICION | P-461f | (e1 + e2)^2 = 2 e1 e2 y a * a^-1 = 1 | "
            "Fraction\n"
        )

    def test_p461g_el_balance_m_es_rango_mas_dof(self) -> None:
        for nombre, aristas, numero, _extension, _energia, _brecha in (
            self._ARMONICA
        ):
            balance = _balance_grados_libertad_kron(aristas, numero)
            aristas_totales = balance.aristas[0]
            rango = balance.rangos[0]
            dof = balance.grados_libertad[0]
            self.assertEqual(aristas_totales, rango + dof, nombre)
            self.assertEqual(
                balance.betti[0],
                aristas_totales - balance.vertices[0] + 1,
                nombre,
            )
            self.assertGreaterEqual(rango, 0, nombre)
            self.assertGreaterEqual(dof, 0, nombre)
            self.assertTrue(balance.balance_cierra, nombre)
            self.assertTrue(balance.betti_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-461g | m = rango + dof y beta_1 = m - n + 1 en "
            "5 grafos | Fraction\n"
        )

    def test_p461h_la_ley_de_foster_reducida_cierra(self) -> None:
        for nombre, aristas, numero, _extension, _energia, _brecha in (
            self._ARMONICA
        ):
            balance = _balance_grados_libertad_kron(aristas, numero)
            self.assertEqual(
                balance.foster_esperado[0],
                len(balance.terminales[0]) - 1,
                nombre,
            )
            self.assertEqual(
                balance.foster[0], balance.foster_esperado[0], nombre
            )
            self.assertTrue(balance.foster_cierra, nombre)
        rueda = _balance_grados_libertad_kron(self._WHEEL5, 5)
        self.assertEqual(rueda.testigos, ("estrella_3", "delta_3", "camino_oculto", "rueda_5"))
        self.assertEqual(rueda.testigos_foster[-1], _Fraction(3))
        self.assertEqual(rueda.testigos_esperado[-1], 3)
        _sys.stderr.write(
            "MEDICION | P-461h | sum_e w_e R_eff(e) = |T| - 1, y la rueda "
            "de 4 terminales da 3 | Fraction\n"
        )

    def test_p461i_los_testigos_fijan_rango_betti_y_foster(self) -> None:
        balance = _balance_grados_libertad_kron(self._WHEEL5, 5)
        self.assertEqual(balance.testigos_rangos, (3, 3, 1, 6))
        self.assertEqual(balance.testigos_grados, (0, 0, 1, 2))
        self.assertEqual(balance.testigos_betti, (0, 1, 0, 4))
        self.assertEqual(
            balance.testigos_foster,
            (_Fraction(2), _Fraction(2), _Fraction(1), _Fraction(3)),
        )
        rueda = balance.testigos_rangos[-1] + balance.testigos_grados[-1]
        self.assertEqual(rueda, balance.testigos_aristas[-1])
        _sys.stderr.write(
            "MEDICION | P-461i | testigos (rango, dof, beta_1, Foster) = "
            "(3,0,0,2), (3,0,1,2), (1,1,0,1), (6,2,4,3) | Fraction\n"
        )

    def test_p461j_la_cascada_y_las_mutaciones_refutan(self) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, energia_armonica_schur=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                testigos_fibra_kron=True,
                rango_jacobiano_kron=True,
                curvatura_hiperdual_kron=True,
            )
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                testigos_fibra_kron=True,
                rango_jacobiano_kron=True,
                energia_armonica_schur=True,
                balance_grados_libertad_kron=True,
            )
        red = self._completa()
        self.assertEqual(
            red.digest(),
            "7bda4ecf57784374c1cc874a947646f8625978ea314f6baa8b888ea896fb2ee8",
        )
        self.assertEqual(
            desde_dict_red(a_dict_red(red)).digest(), red.digest()
        )
        cuerpo = a_dict_red(red)
        for clave in (
            "seccion_canonica_kron",
            "testigos_fibra_kron",
            "rango_jacobiano_kron",
            "energia_armonica_schur",
            "curvatura_hiperdual_kron",
            "balance_grados_libertad_kron",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave], clave)
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for clave in (
            "armonica_energias_seccion",
            "curvatura_hessianos",
            "balance_dof",
        ):
            self.assertIn(clave, descomposicion)
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)
        datos = a_dict_red(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        def perturba(valor):
            if isinstance(valor, bool):
                return not valor, True
            if isinstance(valor, list):
                for indice in range(len(valor)):
                    nuevo, hecho = perturba(valor[indice])
                    if hecho:
                        valor[indice] = nuevo
                        return valor, True
                return valor, False
            if isinstance(valor, int):
                return valor + 1, True
            return valor, False

        for clave in (
            "armonica_energias_seccion",
            "curvatura_hessianos",
            "balance_dof",
        ):
            alterado = _json.loads(_json.dumps(datos))
            des = alterado["descomposiciones_mobius"][0]
            des[clave], _hecho = perturba(des[clave])
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        plantilla.verificar_red(a_dict_red(red), self._procedencia(red))
        _sys.stderr.write(
            "MEDICION | P-461j | cascada 46a -> 46b -> 46c y mutaciones "
            "rehasheadas | ContratoViolado\n"
        )


class TestRedAnillo47(_unittest.TestCase):
    """Falsadores del anillo 47: aristas, Rayleigh-Schur y Steklov."""

    _red = TestRedAnillo43._red
    _etapa = TestRedAnillo43._etapa
    _plantilla = TestRedAnillo43._plantilla
    _procedencia = TestRedAnillo43._procedencia

    _K2 = TestRedAnillo43._K2
    _K4 = TestRedAnillo43._K4
    _C4 = TestRedAnillo43._C4
    _STAR4 = TestRedAnillo46._STAR4
    _WHEEL5 = TestRedAnillo46._WHEEL5

    _HIBRIDO = ((0, 1), (1, 2), (0, 3), (2, 3))
    _APENDICE = ((0, 1), (1, 2), (2, 3))
    _CAMINO = ((0, 1), (1, 2))

    _BASE47 = dict(TestRedAnillo46._BASE46)
    _BASE47["identificabilidad_aristas_kron"] = True
    _BASE47["monotonicidad_rayleigh_schur"] = True
    _BASE47["espectro_steklov_frontera"] = True

    def _completa(self):
        return self._red(4, **dict(self._BASE47))

    def test_p471a_la_frontera_identifica_todas_las_aristas_sin_fibra(
        self,
    ) -> None:
        ide = _identificabilidad_aristas_kron(self._WHEEL5, 5)
        self.assertEqual(
            ide.testigos[:2], ("estrella_3", "delta_3")
        )
        self.assertEqual(
            ide.testigos_etiquetas[0], ("identificable",) * 3
        )
        self.assertEqual(
            ide.testigos_etiquetas[1], ("identificable",) * 3
        )
        self.assertEqual(ide.testigos_grados[:2], (0, 0))
        self.assertEqual(ide.testigos_identificables[:2], (3, 3))
        triangulo = _identificabilidad_aristas_kron(
            ((0, 1), (0, 2), (1, 2)), 3
        )
        self.assertEqual(triangulo.grados_libertad, (0,))
        self.assertEqual(triangulo.nucleos, ((),))
        self.assertEqual(triangulo.columnas_nulas, ((),))
        self.assertEqual(
            triangulo.etiquetas, (("identificable",) * 3,)
        )
        self.assertTrue(triangulo.particion_cierra)
        self.assertTrue(triangulo.nucleo_cierra)
        self.assertTrue(triangulo.rango_cierra)
        _sys.stderr.write(
            "MEDICION | P-471a | sin fibra interior el 100% de las aristas "
            "es identificable | Fraction\n"
        )

    def test_p471b_la_fibra_interior_absorbe_solo_sus_aristas(
        self,
    ) -> None:
        hibrido = _identificabilidad_aristas_kron(self._HIBRIDO, 4)
        self.assertEqual(
            hibrido.etiquetas,
            (
                (
                    "identificable",
                    "acoplada_a_fibra_interior",
                    "identificable",
                    "acoplada_a_fibra_interior",
                ),
            ),
        )
        self.assertEqual(hibrido.identificables, (2,))
        self.assertEqual(hibrido.acopladas, (2,))
        self.assertEqual(hibrido.grados_libertad, (1,))
        self.assertEqual(
            hibrido.nucleos,
            (((_Fraction(0), _Fraction(-1), _Fraction(0), _Fraction(1)),),),
        )
        # La arista colgante es exactamente la que no toca la frontera.
        self.assertEqual(hibrido.columnas_nulas, ((),))
        camino = _identificabilidad_aristas_kron(self._CAMINO, 3)
        self.assertEqual(
            camino.etiquetas, (("identificable", "identificable"),)
        )
        testigos = _identificabilidad_aristas_kron(self._WHEEL5, 5)
        self.assertEqual(
            testigos.testigos_etiquetas[2],
            ("acoplada_a_fibra_interior",) * 2,
        )
        self.assertEqual(
            testigos.testigos_etiquetas[4],
            (
                "identificable",
                "identificable",
                "acoplada_a_fibra_interior",
                "acoplada_a_fibra_interior",
            ),
        )
        self.assertEqual(testigos.testigos_grados[2:5], (1, 2, 1))
        self.assertTrue(testigos.particion_cierra)
        self.assertTrue(testigos.nucleo_cierra)
        self.assertTrue(testigos.rango_cierra)
        _sys.stderr.write(
            "MEDICION | P-471b | en el hibrido (0,1),(1,2) son "
            "identificables y las aristas al interior 3 absorben el nucleo | "
            "Fraction\n"
        )

    def test_p471c_la_conductancia_duplicada_no_aumenta_la_resistencia(
        self,
    ) -> None:
        mono = _monotonicidad_rayleigh_schur(self._WHEEL5, 5)
        for indice in range(len(mono.componentes)):
            for delta in mono.deltas[indice]:
                self.assertLessEqual(delta, 0, indice)
            for arista in range(mono.aristas[indice]):
                for nueva, previa in zip(
                    mono.resistencias_perturbadas[indice][arista],
                    mono.resistencias[indice],
                ):
                    self.assertLessEqual(nueva, previa, indice)
        self.assertTrue(mono.monotonia_cierra)
        self.assertTrue(mono.resistencia_cierra)
        self.assertEqual(mono.monotonias, (True,))
        self.assertEqual(mono.resistencias_monotonas, (True,))
        _sys.stderr.write(
            "MEDICION | P-471c | K_f(2 w_e) <= K_f(w) y R_eff no crece en "
            "cada arista | Fraction\n"
        )

    def test_p471d_el_incremento_estricto_es_la_columna_no_nula(
        self,
    ) -> None:
        for aristas, numero in (
            (self._WHEEL5, 5),
            (self._HIBRIDO, 4),
            (self._APENDICE, 4),
        ):
            mono = _monotonicidad_rayleigh_schur(aristas, numero)
            for indice in range(len(mono.componentes)):
                flojas = tuple(
                    arista
                    for arista in range(mono.aristas[indice])
                    if not mono.estrictos[indice][arista]
                )
                self.assertEqual(
                    flojas, mono.columnas_nulas[indice], (aristas, numero)
                )
        apendice = _monotonicidad_rayleigh_schur(self._APENDICE, 4)
        self.assertEqual(apendice.deltas, ((-_Fraction(1), -_Fraction(1), _Fraction(0)),))
        self.assertEqual(apendice.estrictos, ((True, True, False),))
        self.assertEqual(apendice.columnas_nulas, ((2,),))
        self.assertTrue(mono.estricto_cierra)
        _sys.stderr.write(
            "MEDICION | P-471d | dK_f < 0 si y solo si J[:, e] != 0; el "
            "apendice da delta 0 | Fraction\n"
        )

    def test_p471e_el_polinomio_de_steklov_y_la_traza(self) -> None:
        steklov = _espectro_steklov_frontera(self._WHEEL5, 5)
        esperados = (
            (_Fraction(0), _Fraction(1), _Fraction(-2), _Fraction(1)),
            (_Fraction(0), _Fraction(9), _Fraction(-6), _Fraction(1)),
            (_Fraction(0), _Fraction(-1), _Fraction(1)),
            (
                _Fraction(0),
                _Fraction(-45),
                _Fraction(39),
                _Fraction(-11),
                _Fraction(1),
            ),
            (_Fraction(0), _Fraction(6), _Fraction(-5), _Fraction(1)),
            (_Fraction(0), _Fraction(3), _Fraction(-4), _Fraction(1)),
        )
        self.assertEqual(steklov.testigos_polinomios, esperados)
        for indice, polinomio in enumerate(steklov.polinomios):
            lado = steklov.grados[indice]
            self.assertEqual(len(polinomio), lado + 1, indice)
            self.assertEqual(polinomio[0], 0, indice)
            self.assertEqual(polinomio[lado], 1, indice)
            self.assertEqual(
                polinomio[lado - 1], -steklov.trazas[indice], indice
            )
            self.assertEqual(
                (-1) ** (lado - 1) * polinomio[1],
                lado * steklov.taus[indice],
                indice,
            )
        self.assertTrue(steklov.espectro_cierra)
        _sys.stderr.write(
            "MEDICION | P-471e | c0 = 0, c_s = 1, -c_{s-1} = traza y "
            "(-1)^{s-1} c1 = s tau | Fraction\n"
        )

    def test_p471f_kirchhoff_de_frontera_y_cota_de_rayleigh(self) -> None:
        steklov = _espectro_steklov_frontera(self._WHEEL5, 5)
        for indice, lado in enumerate(steklov.grados):
            if lado < 2:
                continue
            polinomio = steklov.polinomios[indice]
            self.assertNotEqual(polinomio[1], 0, indice)
            formula = -_Fraction(lado) * polinomio[2] / polinomio[1]
            self.assertEqual(formula, steklov.kirchhoff[indice], indice)
            self.assertEqual(
                formula, steklov.kirchhoff_formula[indice], indice
            )
            inferior = _Fraction(lado) / steklov.kirchhoff[indice]
            superior = (
                _Fraction(lado * (lado - 1)) / steklov.kirchhoff[indice]
            )
            self.assertEqual(inferior, steklov.cotas_inferiores[indice])
            self.assertEqual(superior, steklov.cotas_superiores[indice])
            self.assertGreater(inferior, 0, indice)
            self.assertLessEqual(inferior, superior, indice)
            resto = polinomio[1:]
            valor = _Fraction(0)
            for coeficiente in reversed(resto):
                valor = valor * inferior + coeficiente
            self.assertGreaterEqual(
                (-1) ** (lado - 1) * valor, 0, indice
            )
        self.assertTrue(steklov.kirchhoff_cierra)
        self.assertTrue(steklov.rayleigh_cierra)
        self.assertEqual(
            steklov.testigos_kirchhoff,
            (
                _Fraction(6),
                _Fraction(2),
                _Fraction(2),
                _Fraction(52, 15),
                _Fraction(5, 2),
                _Fraction(4),
            ),
        )
        _sys.stderr.write(
            "MEDICION | P-471f | K_f = -s c2 / c1 y s/K_f certifica la "
            "cota de Rayleigh | Fraction\n"
        )

    def test_p471g_la_cascada_es_estricta(self) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, identificabilidad_aristas_kron=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                energia_armonica_schur=True,
                curvatura_hiperdual_kron=True,
                balance_grados_libertad_kron=True,
                monotonicidad_rayleigh_schur=True,
            )
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                energia_armonica_schur=True,
                curvatura_hiperdual_kron=True,
                balance_grados_libertad_kron=True,
                identificabilidad_aristas_kron=True,
                espectro_steklov_frontera=True,
            )
        red = self._completa()
        self.assertEqual(
            red.digest(),
            "59cc3c819edb48c06e3488b967a47e6e0f788d61ea68c4f026ddf5d7d1fa204c",
        )
        cuerpo = a_dict_red(red)
        for clave in (
            "identificabilidad_aristas_kron",
            "monotonicidad_rayleigh_schur",
            "espectro_steklov_frontera",
        ):
            self.assertTrue(cuerpo["flujo_tipado"][clave], clave)
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for clave in (
            "id_aristas_etiquetas",
            "monotonia_deltas",
            "steklov_polinomios",
        ):
            self.assertIn(clave, descomposicion)
        self.assertEqual(
            desde_dict_red(_json.loads(_json.dumps(cuerpo))).digest(),
            red.digest(),
        )
        _sys.stderr.write(
            "MEDICION | P-471g | cascada 47a -> 47b -> 47c estricta y "
            "digest 59cc3c... | ContratoViolado\n"
        )

    def test_p471h_sin_banderas_el_anillo_46_es_byte_a_byte(self) -> None:
        red = self._red(
            4,
            **dict(TestRedAnillo46._BASE46),
        )
        self.assertEqual(
            red.digest(),
            "7bda4ecf57784374c1cc874a947646f8625978ea314f6baa8b888ea896fb2ee8",
        )
        cuerpo = a_dict_red(red)
        descomposicion = cuerpo["descomposiciones_mobius"][0]
        for prefijo in ("id_aristas_", "monotonia_", "steklov_"):
            self.assertFalse(
                any(
                    clave.startswith(prefijo) for clave in descomposicion
                ),
                prefijo,
            )
        self.assertNotIn("identificabilidad_aristas_kron", cuerpo["flujo_tipado"])
        _sys.stderr.write(
            "MEDICION | P-471h | sin banderas el anillo 46 conserva su "
            "digest exacto | Fraction\n"
        )

    def test_p471i_el_verificador_refuta_la_clasificacion_mutada(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        etiquetas = (
            ("id_aristas_etiquetas", "identificable"),
            ("id_aristas_testigos_etiquetas", "acoplada_a_fibra_interior"),
        )
        for clave, valor in etiquetas:
            alterado = _json.loads(_json.dumps(datos))
            des = alterado["descomposiciones_mobius"][0]
            des[clave][0][0] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        plantilla.verificar_red(a_dict_red(red), procedencia)
        _sys.stderr.write(
            "MEDICION | P-471i | la particion de aristas mutada refuta aun "
            "rehasheada | ContratoViolado\n"
        )

    def test_p471j_el_verificador_refuta_kirchhoff_y_polinomio(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        mutaciones = (
            ("monotonia_kirchhoff", (0,), [99, 1]),
            ("monotonia_deltas", (0,), [99, 1]),
            ("steklov_kirchhoff", (0,), [99, 1]),
            ("steklov_polinomios", (0, 1), [99, 1]),
            ("steklov_cotas_inferiores", (0,), [99, 1]),
        )
        for clave, ruta, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            des = alterado["descomposiciones_mobius"][0]
            destino = des[clave]
            for paso in ruta[:-1]:
                destino = destino[paso]
            destino[ruta[-1]] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        plantilla.verificar_red(a_dict_red(red), procedencia)
        _sys.stderr.write(
            "MEDICION | P-471j | K_f y P_{Lambda_T}(t) mutados refutan aun "
            "rehasheados | ContratoViolado\n"
        )

    def test_p471k_la_prueba_de_signo_no_certifica_raices(self) -> None:
        steklov = _espectro_steklov_frontera(self._WHEEL5, 5)
        rueda = steklov.testigos.index("rueda_5")
        polinomio = steklov.testigos_polinomios[rueda]
        lado = len(polinomio) - 1
        resto = _podar_polinomio(polinomio[1:])
        cadena = _cadena_sturm(resto)
        punto = _Fraction(4)
        valor = _Fraction(0)
        for coeficiente in reversed(resto):
            valor = valor * punto + coeficiente
        self.assertGreaterEqual((-1) ** (lado - 1) * valor, 0)
        self.assertEqual(
            _contar_raices_abiertas(cadena, _Fraction(0), punto), 1
        )
        self.assertEqual(
            _contar_raices_abiertas(
                cadena,
                _Fraction(0),
                steklov.testigos_cotas_inferiores[rueda],
            ),
            0,
        )
        _sys.stderr.write(
            "MEDICION | P-471k | el signo en t=4 de rueda_5 pasa y aun asi "
            "hay una raiz en (0,4): la prueba de signo no certifica raices | "
            "Fraction\n"
        )


class TestRedAnillo48(_unittest.TestCase):
    """Falsadores del anillo 48: Sturm, matroide y pesos primos."""

    _red = TestRedAnillo43._red
    _etapa = TestRedAnillo43._etapa
    _plantilla = TestRedAnillo43._plantilla
    _procedencia = TestRedAnillo43._procedencia

    _K2 = TestRedAnillo43._K2
    _K4 = TestRedAnillo43._K4
    _C4 = TestRedAnillo43._C4
    _STAR4 = TestRedAnillo46._STAR4
    _WHEEL5 = TestRedAnillo46._WHEEL5

    _HIBRIDO = ((0, 1), (1, 2), (0, 3), (2, 3))
    _APENDICE = ((0, 1), (1, 2), (2, 3))
    _CAMINO = ((0, 1), (1, 2))
    _DELTA3 = ((0, 1), (0, 2), (1, 2))
    _ESTRELLA3 = ((0, 3), (1, 3), (2, 3))
    _CRUZ = ((0, 3), (0, 4), (1, 3), (1, 4), (2, 3), (2, 4))

    _BASE48 = dict(TestRedAnillo47._BASE47)
    _BASE48["certificado_sturm_steklov"] = True
    _BASE48["matroide_circuitos_kron"] = True
    _BASE48["invariancia_pesos_primos"] = True

    _TESTIGOS = (
        ("estrella_3", _ESTRELLA3, 4),
        ("delta_3", _DELTA3, 3),
        ("camino_oculto", _CAMINO, 3),
        ("rueda_5", _WHEEL5, 5),
        ("mezcla_b", _HIBRIDO, 4),
        ("apendice", _APENDICE, 4),
    )

    def _completa(self):
        return self._red(4, **dict(self._BASE48))

    def test_p481a_el_certificado_de_sturm_no_ve_raices_bajo_t0(
        self,
    ) -> None:
        sturm = _certificado_sturm_steklov(self._WHEEL5, 5)
        self.assertEqual(sturm.testigos_cuentas, (0,) * 6)
        self.assertEqual(
            sturm.testigos_multiplicidades, (2, 2, 1, 2, 1, 1)
        )
        self.assertEqual(sturm.cuentas, (0,))
        self.assertEqual(sturm.certificados, (True,))
        self.assertEqual(sturm.multiplicidades, (1,))
        self.assertTrue(sturm.sturm_cierra)
        self.assertTrue(sturm.multiplicidad_cierra)
        _sys.stderr.write(
            "MEDICION | P-481a | q_sf no tiene raices distintas en (0, t0) "
            "en ninguno de los seis testigos | Fraction\n"
        )

    def test_p481b_el_intervalo_aisla_una_sola_raiz(self) -> None:
        sturm = _certificado_sturm_steklov(self._WHEEL5, 5)
        for indice in range(len(sturm.testigos)):
            inferior = sturm.testigos_intervalos_inferiores[indice]
            superior = sturm.testigos_intervalos_superiores[indice]
            ancho = sturm.testigos_anchos[indice]
            self.assertEqual(ancho, superior - inferior, indice)
            self.assertGreaterEqual(ancho, 0, indice)
            self.assertLessEqual(ancho, _Fraction(1, 64), indice)
            cadena = _cadena_sturm(
                sturm.testigos_polinomios_libres[indice]
            )
            self.assertEqual(
                _contar_raices_abiertas(cadena, inferior, superior),
                1 if inferior < superior else 0,
                indice,
            )
        self.assertEqual(
            sturm.testigos_intervalos_inferiores,
            (
                _Fraction(1),
                _Fraction(3),
                _Fraction(1),
                _Fraction(765, 256),
                _Fraction(639, 320),
                _Fraction(255, 256),
            ),
        )
        self.assertTrue(sturm.aislamiento_cierra)
        _sys.stderr.write(
            "MEDICION | P-481b | cada intervalo racional aisla lambda_2 y "
            "su ancho no pasa de 1/64 | Fraction\n"
        )

    def test_p481c_el_testigo_exacto_da_intervalo_puntual(self) -> None:
        red = self._completa()
        descomposicion = a_dict_red(red)["descomposiciones_mobius"][0]
        self.assertEqual(descomposicion["sturm_inferiores"], [[4, 1]])
        self.assertEqual(descomposicion["sturm_superiores"], [[4, 1]])
        self.assertEqual(descomposicion["sturm_anchos"], [[0, 1]])
        self.assertEqual(descomposicion["sturm_multiplicidades"], [2])
        self.assertEqual(descomposicion["sturm_t0s"], [[2, 1]])
        _sys.stderr.write(
            "MEDICION | P-481c | en K4 con T = (0,1,2) lambda_2 = 4 es "
            "racional: el intervalo se cierra en un punto | Fraction\n"
        )

    def test_p481d_los_coloops_son_el_rango_que_cae(self) -> None:
        matroide = _matroide_circuitos_kron(self._WHEEL5, 5)
        self.assertEqual(matroide.rangos, (3,))
        self.assertEqual(matroide.coloops, ((),))
        self.assertEqual(matroide.grados_libertad, (5,))
        self.assertTrue(matroide.coloops_cierra)
        self.assertTrue(matroide.circuitos_cierra)
        self.assertTrue(matroide.particion_cierra)
        for nombre, aristas, vertices in self._TESTIGOS:
            identificabilidad = _identificabilidad_aristas_kron(
                aristas, vertices
            )
            matroide = _matroide_circuitos_kron(aristas, vertices)
            for indice, etiquetas in enumerate(
                identificabilidad.etiquetas
            ):
                esperados = tuple(
                    orden
                    for orden, etiqueta in enumerate(etiquetas)
                    if etiqueta == "identificable"
                )
                self.assertEqual(
                    matroide.coloops[indice], esperados, (nombre, indice)
                )
        _sys.stderr.write(
            "MEDICION | P-481d | coloop = arista identificable de 47a en "
            "las dos lecturas y en los seis testigos | Fraction\n"
        )

    def test_p481e_y_delta_comparten_el_matroide(self) -> None:
        matroide = _matroide_circuitos_kron(self._WHEEL5, 5)
        self.assertTrue(matroide.yd_cierra)
        self.assertEqual(
            matroide.yd_polinomios[0], matroide.yd_polinomios[1]
        )
        self.assertEqual(matroide.yd_kirchhoff[0], matroide.yd_kirchhoff[1])
        self.assertEqual(matroide.yd_coloops[0], matroide.yd_coloops[1])
        self.assertEqual(matroide.yd_clases[0], matroide.yd_clases[1])
        self.assertEqual(
            matroide.yd_polinomios[0],
            (
                _Fraction(0),
                _Fraction(9),
                _Fraction(-6),
                _Fraction(1),
            ),
        )
        self.assertEqual(matroide.yd_kirchhoff[0], _Fraction(2))
        _sys.stderr.write(
            "MEDICION | P-481e | estrella con pesos (3,3,3) y triangulo "
            "con (1,1,1) dan el mismo P, K_f y matroide | Fraction\n"
        )

    def test_p481f_rango_y_coloops_sobreviven_a_los_primos(self) -> None:
        primos = _invariancia_pesos_primos(self._WHEEL5, 5)
        self.assertTrue(primos.rango_cierra)
        self.assertTrue(primos.coloops_cierra)
        self.assertTrue(primos.testigos_cierra)
        self.assertEqual(primos.rangos, primos.rangos_primos)
        self.assertEqual(primos.coloops, primos.coloops_primos)
        self.assertEqual(primos.testigos_invariantes, (True,) * 6)
        for nombre, aristas, vertices in self._TESTIGOS:
            medido = _invariancia_pesos_primos(aristas, vertices)
            self.assertEqual(medido.rangos, medido.rangos_primos, nombre)
            self.assertEqual(medido.coloops, medido.coloops_primos, nombre)
        _sys.stderr.write(
            "MEDICION | P-481f | rango y coloops no cambian con los pesos "
            "primos en los seis testigos | Fraction\n"
        )

    def test_p481g_la_particion_si_cambia_con_los_primos(self) -> None:
        medido = _invariancia_pesos_primos(self._CRUZ, 5)
        self.assertEqual(
            medido.clases, (((0, 1), (2, 3), (4, 5)),)
        )
        self.assertEqual(medido.clases_primos, (((0, 1, 2, 3, 4, 5),),))
        self.assertEqual(medido.clases_divergen, (0,))
        self.assertEqual(medido.clases_invariante, (False,))
        self.assertEqual(medido.rangos, medido.rangos_primos)
        self.assertEqual(medido.coloops, medido.coloops_primos)
        self.assertTrue(medido.rango_cierra)
        self.assertTrue(medido.coloops_cierra)
        _sys.stderr.write(
            "MEDICION | P-481g | la particion en clases acopladas NO es "
            "invariante: la cruz n=5 pasa de 3 clases a 1 | Fraction\n"
        )

    def test_p481h_la_cascada_48_es_estricta(self) -> None:
        with self.assertRaises(ContratoViolado):
            self._red(4, certificado_sturm_steklov=True)
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                espectro_steklov_frontera=True,
                matroide_circuitos_kron=True,
            )
        with self.assertRaises(ContratoViolado):
            self._red(
                4,
                espectro_steklov_frontera=True,
                certificado_sturm_steklov=True,
                invariancia_pesos_primos=True,
            )
        _sys.stderr.write(
            "MEDICION | P-481h | 48a exige 47c, 48b exige 48a y 48c exige "
            "48b | ContratoViolado\n"
        )

    def test_p481i_sin_banderas_el_anillo_47_es_byte_a_byte(self) -> None:
        red = self._red(4, **dict(TestRedAnillo47._BASE47))
        self.assertEqual(
            red.digest(),
            "59cc3c819edb48c06e3488b967a47e6e0f788d61ea68c4f026ddf5d7d1fa204c",
        )
        descomposicion = a_dict_red(red)["descomposiciones_mobius"][0]
        for prefijo in ("sturm_", "matroide_", "primos_"):
            self.assertFalse(
                any(
                    clave.startswith(prefijo) for clave in descomposicion
                ),
                prefijo,
            )
        _sys.stderr.write(
            "MEDICION | P-481i | sin banderas 48 el anillo 47 conserva su "
            "digest exacto | Fraction\n"
        )

    def test_p481j_el_verificador_refuta_cada_bloque_48(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        mutaciones = (
            ("sturm_cuentas", (0,), 1),
            ("sturm_t0s", (0,), [99, 1]),
            ("sturm_inferiores", (0,), [5, 1]),
            ("sturm_multiplicidades", (0,), 1),
            ("matroide_coloops", (0,), [0]),
            ("matroide_rangos", (0,), 2),
            ("matroide_yd_kirchhoff", (0,), [3, 1]),
            ("primos_pesos", (0, 0), 3),
            ("primos_rangos_primos", (0,), 2),
            ("primos_clases_divergen", (), [0]),
        )
        for clave, ruta, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            des = alterado["descomposiciones_mobius"][0]
            destino = des[clave]
            for paso in ruta[:-1]:
                destino = destino[paso]
            if ruta:
                destino[ruta[-1]] = valor
            else:
                des[clave] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        plantilla.verificar_red(a_dict_red(red), procedencia)
        _sys.stderr.write(
            "MEDICION | P-481j | Sturm, matroide y primos mutados refutan "
            "aun rehasheados | ContratoViolado\n"
        )


class TestRedAnillo49(_unittest.TestCase):
    """Falsadores del anillo 49: degeneracion, Y-Delta y Cheeger-Steklov."""

    _red = TestRedAnillo43._red
    _etapa = TestRedAnillo43._etapa
    _plantilla = TestRedAnillo43._plantilla
    _procedencia = TestRedAnillo43._procedencia

    _K2 = TestRedAnillo43._K2
    _K4 = TestRedAnillo43._K4
    _C4 = TestRedAnillo43._C4
    _STAR4 = TestRedAnillo46._STAR4
    _WHEEL5 = TestRedAnillo46._WHEEL5

    _HIBRIDO = TestRedAnillo48._HIBRIDO
    _APENDICE = TestRedAnillo48._APENDICE
    _CAMINO = TestRedAnillo48._CAMINO
    _DELTA3 = TestRedAnillo48._DELTA3
    _ESTRELLA3 = TestRedAnillo48._ESTRELLA3
    _CRUZ = TestRedAnillo48._CRUZ

    _BASE49 = dict(TestRedAnillo48._BASE48)
    _BASE49["anatomia_degeneracion_rref"] = True
    _BASE49["ley_exacta_ydelta_parametrica"] = True
    _BASE49["cota_cheeger_steklov"] = True

    _TESTIGOS = TestRedAnillo48._TESTIGOS

    def _completa(self):
        return self._red(4, **dict(self._BASE49))

    def test_p491a_la_particion_intrinseca_igual_a_la_fundamental(
        self,
    ) -> None:
        for nombre, aristas, vertices in self._TESTIGOS:
            anatomia = _anatomia_degeneracion_rref(aristas, vertices)
            matroide = _matroide_circuitos_kron(aristas, vertices)
            self.assertEqual(anatomia.coloops, matroide.coloops, nombre)
            self.assertEqual(anatomia.clases, matroide.clases, nombre)
            self.assertEqual(
                anatomia.clases_intrinsecas, matroide.clases, nombre
            )
            self.assertEqual(
                anatomia.clases, anatomia.clases_intrinsecas, nombre
            )
            self.assertTrue(all(anatomia.intrinseca_igual), nombre)
            self.assertTrue(anatomia.intrinseca_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-491a | todos los circuitos minimales dan la misma "
            "particion que los fundamentales en los seis testigos | Fraction\n"
        )

    def test_p491b_los_dos_lotes_primos_son_indistinguibles(self) -> None:
        for nombre, aristas, vertices in self._TESTIGOS:
            anatomia = _anatomia_degeneracion_rref(aristas, vertices)
            self.assertEqual(anatomia.rangos_a, anatomia.rangos_b, nombre)
            self.assertEqual(anatomia.coloops_a, anatomia.coloops_b, nombre)
            self.assertEqual(anatomia.clases_a, anatomia.clases_b, nombre)
            self.assertEqual(anatomia.rangos, anatomia.rangos_a, nombre)
            self.assertEqual(anatomia.coloops, anatomia.coloops_a, nombre)
            self.assertTrue(all(anatomia.rango_invariante), nombre)
            self.assertTrue(all(anatomia.coloops_invariante), nombre)
            self.assertTrue(all(anatomia.clases_ab_invariante), nombre)
            self.assertTrue(anatomia.primos_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-491b | rango, coloops y clases son identicos para "
            "los lotes primos A = 2..29 y B = 31..71 | Fraction\n"
        )

    def test_p491c_los_pesos_unitarios_refinan_la_particion(self) -> None:
        anatomia = _anatomia_degeneracion_rref(self._CRUZ, 5)
        self.assertEqual(
            anatomia.clases, (((0, 1), (2, 3), (4, 5)),)
        )
        self.assertEqual(anatomia.clases_a, (((0, 1, 2, 3, 4, 5),),))
        self.assertEqual(
            anatomia.clases_intrinsecas, anatomia.clases
        )
        self.assertEqual(anatomia.unidad_refina, (True,))
        self.assertEqual(anatomia.degeneran, (0,))
        self.assertTrue(anatomia.degeneracion_cierra)
        generica = set(anatomia.clases_a[0][0])
        for bloque in anatomia.clases[0]:
            self.assertTrue(set(bloque) <= generica, bloque)
        self.assertNotEqual(anatomia.clases, anatomia.clases_a)
        _sys.stderr.write(
            "MEDICION | P-491c | la cruz n=5 pasa de 3 clases unitarias a 1 "
            "generica: los pesos unitarios solo refinan | Fraction\n"
        )

    def test_p491d_la_transformada_ydelta_es_inversible(self) -> None:
        ley = _ley_exacta_ydelta_parametrica(self._WHEEL5, 5)
        self.assertEqual(
            ley.y3,
            (_Fraction(1), _Fraction(2), _Fraction(3)),
        )
        self.assertEqual(
            ley.delta3,
            (_Fraction(1, 3), _Fraction(1, 2), _Fraction(1)),
        )
        self.assertEqual(ley.y3_recuperada, ley.y3)
        self.assertEqual(
            ley.delta4,
            (
                _Fraction(2, 11),
                _Fraction(3, 11),
                _Fraction(5, 11),
                _Fraction(6, 11),
                _Fraction(10, 11),
                _Fraction(15, 11),
            ),
        )
        self.assertEqual(ley.y4_recuperada, ley.y4)
        self.assertTrue(ley.inversa_cierra)
        _sys.stderr.write(
            "MEDICION | P-491d | y=(1,2,3) y (1,2,3,5) vuelven exactas tras "
            "pasar por Delta y por la inversa terminal a terminal | Fraction\n"
        )

    def test_p491e_estrella_y_delta_comparten_espectro(self) -> None:
        ley = _ley_exacta_ydelta_parametrica(self._WHEEL5, 5)
        self.assertEqual(ley.polinomio_estrella, ley.polinomio_delta)
        self.assertEqual(
            ley.polinomio_estrella,
            (
                _Fraction(0),
                _Fraction(3),
                _Fraction(-11, 3),
                _Fraction(1),
            ),
        )
        self.assertEqual(ley.kirchhoff_estrella, _Fraction(11, 3))
        self.assertEqual(
            ley.kirchhoff_estrella, ley.kirchhoff_delta
        )
        self.assertEqual(ley.cuenta_estrella, 0)
        self.assertEqual(ley.cuenta_estrella, ley.cuenta_delta)
        self.assertTrue(ley.espectro_cierra)
        _sys.stderr.write(
            "MEDICION | P-491e | estrella (1,2,3) y Delta (1/3,1/2,1) dan el "
            "mismo P=(0,3,-11/3,1), K_f=11/3 y cuenta de Sturm 0 | Fraction\n"
        )

    def test_p491f_el_hessiano_separa_estrella_y_delta(self) -> None:
        ley = _ley_exacta_ydelta_parametrica(self._WHEEL5, 5)
        self.assertTrue(ley.afin_delta)
        self.assertTrue(ley.no_lineal_estrella)
        self.assertEqual(
            ley.hessiano_delta,
            (
                (_Fraction(0), _Fraction(0), _Fraction(0)),
                (_Fraction(0), _Fraction(0), _Fraction(0)),
                (_Fraction(0), _Fraction(0), _Fraction(0)),
            ),
        )
        self.assertEqual(ley.hessiano_estrella[0][0], _Fraction(5, 54))
        self.assertEqual(ley.hessiano_estrella[0][1], _Fraction(-11, 108))
        self.assertNotEqual(ley.hessiano_estrella, ley.hessiano_delta)
        self.assertTrue(ley.hessiano_cierra)
        _sys.stderr.write(
            "MEDICION | P-491f | en hiperduales la Delta tiene hessiano nulo "
            "y la estrella no: primer orden no basta | Fraction\n"
        )

    def test_p491g_el_sandwich_cheeger_steklov_cierra(self) -> None:
        cota = _cota_cheeger_steklov(self._WHEEL5, 5)
        self.assertEqual(cota.grados_maximos, (_Fraction(30, 11),))
        self.assertEqual(cota.cheegers, (_Fraction(24, 11),))
        self.assertEqual(cota.cotas_inferiores, (_Fraction(48, 55),))
        self.assertEqual(cota.cotas_superiores, (_Fraction(36, 11),))
        self.assertEqual(cota.cuentas_inferiores, (0,))
        self.assertEqual(cota.cuentas_superiores, (1,))
        self.assertTrue(cota.intercalados[0])
        self.assertTrue(cota.dobles_cheeger[0])
        self.assertLessEqual(
            cota.cotas_inferiores[0], _Fraction(3)
        )
        self.assertLessEqual(
            _Fraction(3), cota.cotas_superiores[0]
        )
        indice = cota.testigos.index("rueda_5")
        self.assertEqual(cota.testigos_cheegers[indice], _Fraction(3, 2))
        self.assertEqual(
            cota.testigos_grados_maximos[indice], _Fraction(11, 4)
        )
        self.assertEqual(
            cota.testigos_inferiores[indice], _Fraction(9, 22)
        )
        self.assertEqual(cota.testigos_superiores[indice], _Fraction(3))
        self.assertEqual(
            cota.testigos_cuentas_inferiores[indice], 0
        )
        self.assertEqual(
            cota.testigos_cuentas_superiores[indice], 1
        )
        self.assertTrue(cota.testigos_intercalados[indice])
        self.assertTrue(cota.cheeger_cierra)
        self.assertTrue(cota.rayleigh_cierra)
        self.assertTrue(cota.intercalado_cierra)
        _sys.stderr.write(
            "MEDICION | P-491g | rueda_5 con T=(0,1,2,3) da h=3/2, d_max=11/4, "
            "L=9/22 <= lambda_2=3 <= U=3 | Fraction\n"
        )

    def test_p491h_la_cascada_49_es_estricta(self) -> None:
        base = dict(TestRedAnillo48._BASE48)
        base["invariancia_pesos_primos"] = False
        base["anatomia_degeneracion_rref"] = True
        with self.assertRaises(ContratoViolado):
            self._red(4, **base)
        base = dict(self._BASE49)
        base["anatomia_degeneracion_rref"] = False
        with self.assertRaises(ContratoViolado):
            self._red(4, **base)
        base = dict(self._BASE49)
        base["ley_exacta_ydelta_parametrica"] = False
        with self.assertRaises(ContratoViolado):
            self._red(4, **base)
        _sys.stderr.write(
            "MEDICION | P-491h | 49a exige la invariancia, 49b la anatomia y "
            "49c la ley Y-Delta | ContratoViolado\n"
        )

    def test_p491i_sin_banderas_el_anillo_48_es_byte_a_byte(self) -> None:
        red = self._red(4, **dict(TestRedAnillo48._BASE48))
        self.assertEqual(
            red.digest(),
            "9842d1a5cb8400a0e48465368bbf32fd02a3ed69d075232e6b74ad3f1a6241bc",
        )
        descomposicion = a_dict_red(red)["descomposiciones_mobius"][0]
        for prefijo in ("anatomia_", "ydelta_", "cota_cheeger_"):
            self.assertFalse(
                any(
                    clave.startswith(prefijo) for clave in descomposicion
                ),
                prefijo,
            )
        _sys.stderr.write(
            "MEDICION | P-491i | sin banderas 49 el anillo 48 conserva su "
            "digest exacto | Fraction\n"
        )

    def test_p491j_el_verificador_refuta_cada_bloque_49(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        mutaciones = (
            ("anatomia_rangos", (0,), 9),
            ("anatomia_clases_intrinsecas", (0,), [[0]]),
            ("anatomia_unidad_refina", (0,), True),
            ("ydelta_cuenta_estrella", (), 1),
            ("ydelta_hessiano_estrella", (0, 0), [9, 1]),
            ("ydelta_afin_delta", (), False),
            ("cota_cheeger_cheegers", (0,), [9, 1]),
            ("cota_cheeger_cuentas_inferiores", (0,), 1),
            ("cota_cheeger_intercalados", (0,), False),
        )
        for clave, ruta, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            des = alterado["descomposiciones_mobius"][0]
            destino = des[clave]
            for paso in ruta[:-1]:
                destino = destino[paso]
            if ruta:
                destino[ruta[-1]] = valor
            else:
                des[clave] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        plantilla.verificar_red(a_dict_red(red), procedencia)
        _sys.stderr.write(
            "MEDICION | P-491j | anatomia, Y-Delta y Cheeger mutados refutan "
            "aun rehasheados | ContratoViolado\n"
        )


class TestRedAnillo53(_unittest.TestCase):
    """Falsadores del anillo 53: Veronese, Schur, corredor y Cauchy-Binet."""

    _red = TestRedAnillo43._red
    _etapa = TestRedAnillo43._etapa
    _plantilla = TestRedAnillo43._plantilla
    _procedencia = TestRedAnillo43._procedencia

    _WHEEL5 = TestRedAnillo46._WHEEL5
    _CRUZ = TestRedAnillo48._CRUZ
    _ESTRELLA3 = TestRedAnillo48._ESTRELLA3
    _DELTA3 = TestRedAnillo48._DELTA3
    _CAMINO = TestRedAnillo48._CAMINO
    _HIBRIDO = TestRedAnillo48._HIBRIDO
    _APENDICE = TestRedAnillo48._APENDICE

    _BASE53 = dict(TestRedAnillo49._BASE49)
    _BASE53["veronese_schur_kron"] = True

    _TESTIGOS = TestRedAnillo48._TESTIGOS

    _KATR = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))

    def _completa(self):
        return self._red(4, **dict(self._BASE53))

    def test_p531a_el_rango_es_dimension_mas_frontera(self) -> None:
        for nombre, aristas, vertices in self._TESTIGOS:
            ley = _ley_veronese_schur(aristas, vertices)
            for indice in range(len(ley.componentes)):
                self.assertEqual(
                    ley.rangos[indice],
                    ley.dimensiones[indice] + ley.fronteras[indice],
                    nombre,
                )
                self.assertLessEqual(
                    ley.rangos[indice], ley.techos[indice], nombre
                )
                self.assertTrue(ley.invariancias[indice], nombre)
                self.assertTrue(ley.veronese_cierres[indice], nombre)
            self.assertTrue(ley.veronese_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-531a | en los seis testigos rango = |E(G[I])| + "
            "|I_frontera| bajo los tres lotes de pesos | Fraction\n"
        )

    def test_p531b_la_rueda54_alcanza_el_techo(self) -> None:
        ley = _ley_veronese_schur(self._WHEEL5, 5)
        self.assertEqual(ley.rangos, (3,))
        self.assertEqual(ley.dimensiones, (1,))
        self.assertEqual(ley.fronteras, (2,))
        self.assertEqual(ley.techos, (3,))
        self.assertEqual(ley.interiores, (2,))
        self.assertTrue(ley.invariancias[0])
        _sys.stderr.write(
            "MEDICION | P-531b | rueda_5 con T=(0,1,2): rango 3 = 1 arista "
            "interior + 2 vertices de frontera, y el techo 3 | Fraction\n"
        )

    def test_p531c_el_exponente_k_no_es_invariante(self) -> None:
        rueda = _ley_veronese_schur(self._WHEEL5, 5)
        cruz = _ley_veronese_schur(self._CRUZ, 5)
        delta = _ley_veronese_schur(self._DELTA3, 3)
        self.assertEqual(rueda.exponentes, (3,))
        self.assertEqual(cruz.exponentes, (2,))
        self.assertEqual(delta.exponentes, (0,))
        self.assertEqual(len({rueda.exponentes, cruz.exponentes,
                              delta.exponentes}), 3)
        for ley in (rueda, cruz, delta):
            self.assertEqual(
                ley.exponentes[0] == 0, ley.hessianos_nulos[0]
            )
            self.assertTrue(ley.ceros_cierres[0])
        _sys.stderr.write(
            "MEDICION | P-531c | k vale 0, 2 y 3 en tres testigos: k es el "
            "punto w, no un invariante del grafo | Fraction\n"
        )

    def test_p531d_cauchy_binet_iguala_kirchhoff(self) -> None:
        for nombre, aristas, vertices in self._TESTIGOS:
            ley = _ley_veronese_schur(aristas, vertices)
            for indice in range(len(ley.componentes)):
                self.assertEqual(
                    ley.bases[indice],
                    ley.determinantes[indice],
                    nombre,
                )
                self.assertTrue(ley.volumenes_cierres[indice], nombre)
            self.assertTrue(ley.volumen_cierra, nombre)
        rueda = _ley_veronese_schur(self._WHEEL5, 5)
        self.assertEqual(rueda.bases, (11,))
        self.assertEqual(rueda.determinantes, (11,))
        _sys.stderr.write(
            "MEDICION | P-531d | sum_S det(B_S)^2 = det L_II en los seis "
            "testigos; rueda_5 da 11 bases y 11 bosques | int\n"
        )

    def test_p531e_el_soporte_cae_en_el_corredor_total(self) -> None:
        for nombre, aristas, vertices in self._TESTIGOS:
            ley = _ley_veronese_schur(aristas, vertices)
            self.assertTrue(ley.soporte_cierra, nombre)
        _sys.stderr.write(
            "MEDICION | P-531e | todo par cruzado vivo cae en el corredor "
            "total y todo bloque muerto se apaga por vista o por puerta | "
            "Fraction\n"
        )

    def test_p531f_la_cascada_exige_cheeger(self) -> None:
        base = dict(self._BASE53)
        base["veronese_schur_kron"] = True
        base["cota_cheeger_steklov"] = False
        with self.assertRaises(ContratoViolado):
            self._red(4, **base)
        _sys.stderr.write(
            "MEDICION | P-531f | 53 exige la cota de Cheeger-Steklov, y esta "
            "exige la ley Y-Delta | ContratoViolado\n"
        )

    def test_p531g_sin_bandera_el_anillo_49_es_byte_a_byte(self) -> None:
        red = self._red(4, **dict(TestRedAnillo49._BASE49))
        self.assertEqual(
            red.digest(),
            "f5b87ee54bab9cf6325836818576438a00c020a4c8a3b3aed970506b368e4bfd",
        )
        descomposicion = a_dict_red(red)["descomposiciones_mobius"][0]
        self.assertFalse(
            any(
                clave.startswith("veronese_") for clave in descomposicion
            )
        )
        _sys.stderr.write(
            "MEDICION | P-531g | sin bandera 53 el anillo 49 conserva su "
            "digest exacto | Fraction\n"
        )

    def test_p531h_con_bandera_publica_las_cuatro_leyes(self) -> None:
        red = self._completa()
        descomposicion = a_dict_red(red)["descomposiciones_mobius"][0]
        for clave in (
            "veronese_rangos",
            "veronese_dimensiones",
            "veronese_fronteras",
            "veronese_techos",
            "veronese_bases",
            "veronese_determinantes",
            "veronese_exponentes",
            "veronese_cubiertos",
            "veronese_ceros_cubiertos",
        ):
            self.assertIn(clave, descomposicion)
        self.assertTrue(descomposicion["veronese_cierra"])
        self.assertTrue(descomposicion["veronese_soporte_cierra"])
        self.assertTrue(descomposicion["veronese_volumen_cierra"])
        self.assertTrue(descomposicion["veronese_ceros_cierra"])
        self.assertTrue(descomposicion["veronese_testigos_cierra"])
        self.assertTrue(descomposicion["veronese_completo"])
        self.assertTrue(descomposicion["veronese_ceros_completo"])
        _sys.stderr.write(
            "MEDICION | P-531h | con la bandera el recibo publica rango, "
            "soporte, volumen, k y sus presupuestos | bool\n"
        )

    def test_p531i_el_verificador_refuta_cada_bloque_53(self) -> None:
        red = self._completa()
        datos = a_dict_red(red)
        plantilla = self._plantilla()
        procedencia = self._procedencia(red)

        def rehash(alterado):
            alterado["digest_red"] = _hashlib.sha256(
                _json.dumps(
                    alterado,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            return alterado

        mutaciones = (
            ("veronese_rangos", (0,), 9),
            ("veronese_dimensiones", (0,), 9),
            ("veronese_bases", (0,), 99),
            ("veronese_determinantes", (0,), 99),
            ("veronese_exponentes", (0,), 9),
            ("veronese_volumen_cierra", (), False),
            ("veronese_soporte_cierra", (), False),
            ("veronese_ceros_cierra", (), False),
            ("veronese_testigos_cierra", (), False),
        )
        for clave, ruta, valor in mutaciones:
            alterado = _json.loads(_json.dumps(datos))
            des = alterado["descomposiciones_mobius"][0]
            if ruta:
                des[clave][ruta[0]] = valor
            else:
                des[clave] = valor
            with self.assertRaises(ValueError):
                plantilla.verificar_red(alterado, procedencia)
            alterado = rehash(alterado)
            with self.assertRaises(ContratoViolado):
                desde_dict_red(alterado)
        plantilla.verificar_red(a_dict_red(red), procedencia)
        _sys.stderr.write(
            "MEDICION | P-531i | rango, base, k, volumen, soporte y testigos "
            "mutados refutan aun rehasheados | ContratoViolado\n"
        )
