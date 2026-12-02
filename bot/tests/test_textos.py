"""Pruebas puras de textos.py y carga de configuración (sin red ni Telegram)."""

from __future__ import annotations

import pytest

from harvest_bot import textos
from harvest_bot.principal import cargar_config, parsear_chats_permitidos


def test_formato_pesos_y_horas():
    assert textos.formato_pesos(18500.4) == "$18,500 MXN"
    assert textos.formato_pesos(-1250) == "-$1,250 MXN"
    assert textos.formato_pesos(None) == "—"
    assert textos.formato_horas(2.84) == "2.8 h"
    assert textos.formato_horas(None) == "—"


def test_texto_ayuda_y_estado():
    ayuda = textos.texto_ayuda()
    for cmd in ("/estado", "/ayuda", "/escenarios", "/correr", "/campo", "/recomendar"):
        assert cmd in ayuda

    est = textos.texto_estado(
        {"estado": "ok", "schema_version": "2.2", "simulador": "real"},
        "http://127.0.0.1:8000",
    )
    assert "OK" in est
    assert "2.2" in est
    assert "real" in est
    assert "http://127.0.0.1:8000" in est


def test_texto_escenarios_y_detalle():
    datos = {
        "grupos": {
            "principal": {"titulo": "Campo real", "orden": 1},
            "prueba": {"titulo": "Escenarios de prueba", "orden": 3},
        },
        "estrategias_info": {
            "anticipada_plus": {"titulo": "Aviso anticipado + desde la bodega"},
            "base": {"titulo": "Reactiva"},
        },
        "escenarios": [
            {
                "nombre": "escenario_g_real",
                "titulo": "El Pueblito · máquinas reales",
                "descripcion": "Campo real de 25.5 ha.",
                "grupo": "principal",
                "recomendado": True,
                "duracion_aprox_s": 40,
                "con_azar": True,
                "estrategia_sugerida": "anticipada_plus",
                "estrategias": ["base", "anticipada_plus"],
            },
            {
                "nombre": "escenario_a",
                "titulo": "A · campo chico",
                "grupo": "prueba",
                "recomendado": False,
                "duracion_aprox_s": 1,
                "con_azar": False,
                "estrategias": ["base"],
            },
        ],
    }
    lista = textos.texto_escenarios(datos)
    assert "[Campo real]" in lista
    assert "El Pueblito · máquinas reales (recomendado)" in lista
    assert "~40 s" in lista
    assert "[Escenarios de prueba]" in lista

    detalle = textos.texto_detalle_escenario(datos["escenarios"][0], datos["estrategias_info"])
    assert "Campo real de 25.5 ha." in detalle
    assert "Aviso anticipado + desde la bodega (sugerida)" in detalle
    assert "con azar" in detalle


def test_texto_resumen_corrida_real_y_ticks():
    trace_real = {
        "meta": {"escenario": "escenario_g_real"},
        "metricas": {
            "agentes": {"cosechadoras": 2, "carros": 2},
            "hectareas": 25.5,
            "tiempo_completacion_h": 2.84,
            "tiempo_ocioso_total_h": 0.1,
            "porcentaje_ocioso": 3.5,
            "toneladas_entregadas": 114.8,
            "porcentaje_entregado": 100.0,
            "combustible_usado": 382.4,
            "litros_por_ha": 15.0,
            "ha_por_hora": 9.0,
            "colisiones": 0,
        },
    }
    res_real = textos.texto_resumen_corrida(
        "escenario_g_real",
        trace_real,
        estrategia="anticipada_plus",
        seed=3,
        url_trace="http://127.0.0.1:8000/api/escenarios/escenario_g_real/trace?estrategia=anticipada_plus&seed=3",
    )
    assert "2.8 h" in res_real
    assert "114.8 t" in res_real
    assert "382.4 L" in res_real
    assert "15.0 L/ha" in res_real
    assert "Colisiones: 0" in res_real
    assert "Trace completo (JSON):" in res_real

    trace_a = {
        "meta": {"escenario": "escenario_a"},
        "metricas": {
            "agentes": {"cosechadoras": 1, "carros": 1},
            "tiempo_completacion": 134,
            "tiempo_ocioso_cosechadora": 50,
            "tiempo_ocioso_total": 50,
            "porcentaje_ocioso": 37.0,
            "grano_total_entregado": 48,
            "porcentaje_entregado": 100.0,
            "num_ciclos": 5,
            "colisiones": 0,
            "costo_total": 450.0,
        },
    }
    res_a = textos.texto_resumen_corrida("escenario_a", trace_a)
    assert "134 ticks" in res_a
    assert "50 ticks promedio" in res_a
    assert "Costo J: 450.0" in res_a


def test_validar_parametros_campo_replica_mensajes_del_servidor():
    limites = {
        "lado_minimo_m": 60,
        "hectareas_max": 200,
        "max_cosechadoras": 4,
        "max_carros": 4,
        "plazo_dias_max": 30,
        "modos_de_cobro": ["hora", "dia", "ha"],
    }
    assert textos.validar_parametros_campo(limites, 1000, 1000, cosechadoras=2, carros=2, plazo_dias=1) == []

    err_chico = textos.validar_parametros_campo(limites, 50, 200)
    assert any("el lado más corto debe medir al menos 60 m" in e for e in err_chico)

    err_grande = textos.validar_parametros_campo(limites, 2000, 2000)
    assert any("límite es 200 ha" in e for e in err_grande)

    err_flota = textos.validar_parametros_campo(limites, 300, 200, cosechadoras=5, carros=0, plazo_dias=0, modo="mes")
    assert len(err_flota) == 4


def test_texto_resumen_campo_y_recomendacion():
    eco = {
        "modo_cobro": "hora",
        "flota": {"cosechadoras": 2, "carros": 2},
        "hectareas": 100.0,
        "horas": 8.4,
        "dias": 1,
        "toneladas_entregadas": 450.0,
        "toneladas_perdidas": 0.0,
        "litros_diesel": 1500.0,
        "litros_por_ha": 15.0,
        "costos": {
            "renta_cosechadoras": 35000.0,
            "renta_carros": 15000.0,
            "diesel": 38000.0,
            "perdidas_por_retraso": 0.0,
            "total_cosecha": 88000.0,
        },
        "valor_cosecha": 2000000.0,
        "ganancia_cosecha": 1912000.0,
        "ganancia_cosecha_por_ha": 19120.0,
        "utilidad_ciclo": -300000.0,
        "punto_de_equilibrio_t_ha": 11.4,
        "ocio_h": {"cosechadora_1": 0.2, "cosechadora_2": 0.3, "carro_1": 0.0},
    }
    txt = textos.texto_resumen_campo(1000, 1000, eco, url_dashboard="http://127.0.0.1:8000/dashboard/simulacion")
    assert "$1,912,000 MXN" in txt
    assert "-$300,000 MXN" in txt
    assert "11.4 t/ha" in txt
    assert "Dashboard en la computadora del servidor:" in txt

    en_fila = textos.texto_avance_recomendacion(
        {"id": "r2", "estado": "en_fila", "lugar_en_fila": 2, "campo": {"largo_m": 1000, "ancho_m": 1000}, "plazo_dias": 1}
    )
    assert "lugar 2 de la fila" in en_fila

    corriendo = textos.texto_avance_recomendacion(
        {
            "id": "r2",
            "estado": "corriendo",
            "avance": {"hechas": 3, "total": 6},
            "campo": {"largo_m": 1000, "ancho_m": 1000},
            "plazo_dias": 1,
        }
    )
    assert "3 de 6 corridas" in corriendo

    terminada = textos.texto_avance_recomendacion(
        {
            "id": "r2",
            "estado": "terminada",
            "campo": {"largo_m": 1000, "ancho_m": 1000},
            "plazo_dias": 1,
            "resultado": {
                "campo": {"largo_m": 1000, "ancho_m": 1000, "hectareas": 100.0},
                "plazo_dias": 1,
                "recomendada": [2, 2],
                "mayor_ganancia": [3, 2],
                "empate": True,
                "flotas": [
                    {"flota": [2, 2], "ganancia_media": 1900000, "ganancia_ic95": 5000, "costo_cosecha_medio": 90000, "horas_medias": 8.5, "dias_medios": 1},
                    {"flota": [3, 2], "ganancia_media": 1901000, "ganancia_ic95": 6000, "costo_cosecha_medio": 95000, "horas_medias": 7.1, "dias_medios": 1},
                ],
                "fuera_de_plazo": [{"flota": [1, 1], "dias_max": 2, "horas_max": 18.2}],
                "sensibilidad": [{"precio": "diesel", "factor": 1.2, "cambia": False}],
            },
        },
        url_dashboard="http://127.0.0.1:8000/dashboard/r2",
    )
    assert "2+2 (2 cosechadoras, 2 carros)" in terminada
    assert "empatada estadísticamente con 3+2" in terminada
    assert "Descartadas por exceder el plazo: 1+1" in terminada
    assert "la recomendación no cambia" in terminada
    assert "http://127.0.0.1:8000/dashboard/r2" in terminada


def test_cargar_config_y_chats_permitidos():
    cfg = cargar_config(
        {"TELEGRAM_TOKEN": "123:ABC", "HARVEST_URL": "http://127.0.0.1:8000/", "CHATS_PERMITIDOS": "111, 222"}
    )
    assert cfg.telegram_token == "123:ABC"
    assert cfg.harvest_url == "http://127.0.0.1:8000"
    assert cfg.chats_permitidos == frozenset({111, 222})

    with pytest.raises(ValueError, match="TELEGRAM_TOKEN"):
        cargar_config({"CHATS_PERMITIDOS": "111"})

    with pytest.raises(ValueError, match="CHATS_PERMITIDOS"):
        cargar_config({"TELEGRAM_TOKEN": "123:ABC", "CHATS_PERMITIDOS": ""})

    with pytest.raises(ValueError, match="no numérico"):
        parsear_chats_permitidos("111, abc")
