"""
Cliente de Gemini de la app Tutor de la nube (v2.0.0).

Mejoras respecto a v1.0.0:
- Lee la clave de la variable de entorno GEMINI_API_KEY (nunca va en el código).
- Cuota justa: solo descuenta 1 consulta cuando Gemini responde con éxito (no penaliza errores 429/503).
- Caché en memoria acotada (LRU simple) para reutilizar explicaciones repetidas con latencia <5 ms y 0 cuota.
- Observabilidad en vivo: mide latencia (ms), llamadas exitosas/fallidas y tasa de aciertos de caché.
"""
from collections import OrderedDict
import datetime
import os
import threading
import time

from google import genai
from google.genai import errors, types

MODELO = os.environ.get("GEMINI_MODELO", "gemini-3.5-flash-lite")
LIMITE_DIARIO = int(os.environ.get("LIMITE_DIARIO", "50"))   # consultas por día para toda la app
MAX_CACHE = int(os.environ.get("MAX_CACHE", "60"))           # máximo de entradas en caché (RAM liviana)

_cliente = None                        # se crea la primera vez que se usa
_bloqueo = threading.Lock()            # evita condiciones de carrera entre sesiones
_cache: OrderedDict = OrderedDict()
_inicio_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

_estado = {
    "fecha": None,
    "usadas": 0,
    "llamadas_exitosas": 0,
    "llamadas_fallidas": 0,
    "aciertos_cache": 0,
    "latencia_total_ms": 0.0,
    "ultima_latencia_ms": None,
    "eventos": [],
}
_MAX_EVENTOS = 8


def _registrar_evento(operacion, origen, latencia_ms, estado):
    """Guarda los últimos eventos operativos (ring buffer en memoria, sin datos personales)."""
    hora = datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S UTC")
    _estado["eventos"].insert(0, {
        "hora": hora,
        "operacion": operacion,
        "origen": origen,
        "latencia_ms": latencia_ms,
        "estado": estado,
    })
    del _estado["eventos"][_MAX_EVENTOS:]


def _obtener_cliente():
    """Crea el cliente de Gemini una sola vez, con la clave del entorno."""
    global _cliente
    if _cliente is None:
        clave = os.environ.get("GEMINI_API_KEY")
        if not clave:
            raise RuntimeError("Falta la variable de entorno GEMINI_API_KEY.")
        _cliente = genai.Client(api_key=clave)
    return _cliente


def _reiniciar_si_cambio_el_dia():
    hoy = datetime.date.today()
    if _estado["fecha"] != hoy:
        _estado["fecha"] = hoy
        _estado["usadas"] = 0


def consultas_restantes():
    """Cuántas consultas le quedan hoy a la app."""
    with _bloqueo:
        _reiniciar_si_cambio_el_dia()
        return max(LIMITE_DIARIO - _estado["usadas"], 0)


def obtener_cache(clave, etiqueta="Caché"):
    """Devuelve el valor en caché si existe y registra el acierto."""
    with _bloqueo:
        if clave in _cache:
            _cache.move_to_end(clave)
            _estado["aciertos_cache"] += 1
            _registrar_evento(etiqueta, "⚡ Caché", 1, "⚡ Hit (0 cuota)")
            return _cache[clave]
        return None


def guardar_cache(clave, valor):
    """Guarda un resultado en caché con límite fijo para proteger la RAM del contenedor."""
    with _bloqueo:
        _cache[clave] = valor
        _cache.move_to_end(clave)
        while len(_cache) > MAX_CACHE:
            _cache.popitem(last=False)


def limpiar_cache():
    """Vacía la caché en memoria."""
    with _bloqueo:
        _cache.clear()


def obtener_metricas():
    """Retorna métricas operativas en vivo para el panel de observabilidad."""
    with _bloqueo:
        _reiniciar_si_cambio_el_dia()
        exitosas = _estado["llamadas_exitosas"]
        aciertos = _estado["aciertos_cache"]
        total_atendidas = exitosas + aciertos
        latencia_prom = round(_estado["latencia_total_ms"] / exitosas) if exitosas else 0
        tasa_cache = round((aciertos / total_atendidas) * 100, 1) if total_atendidas else 0.0
        usadas = _estado["usadas"]
        return {
            "modelo": MODELO,
            "limite_diario": LIMITE_DIARIO,
            "usadas": usadas,
            "restantes": max(LIMITE_DIARIO - usadas, 0),
            "llamadas_exitosas": exitosas,
            "llamadas_fallidas": _estado["llamadas_fallidas"],
            "aciertos_cache": aciertos,
            "entradas_cache": len(_cache),
            "tasa_cache_pct": tasa_cache,
            "latencia_promedio_ms": latencia_prom,
            "ultima_latencia_ms": _estado["ultima_latencia_ms"],
            "inicio_utc": _inicio_utc,
            "eventos": list(_estado["eventos"]),
        }


def preguntar(contenido, esquema=None, instrucciones=None, etiqueta="Consulta Gemini"):
    """
    Envía una consulta a Gemini y devuelve la respuesta completa.

    contenido:      texto del mensaje, o una lista de mensajes (conversación).
    esquema:        clase de Pydantic; si se da, Gemini responde un JSON con esos campos.
    instrucciones:  rol y reglas del servicio; van como system_instruction, que Gemini
                    respeta mejor que si van dentro del mensaje.
    """
    with _bloqueo:
        _reiniciar_si_cambio_el_dia()
        if _estado["usadas"] >= LIMITE_DIARIO:
            raise RuntimeError("Se agotó la cuota diaria de la app. Intenta de nuevo mañana.")

    opciones = {}
    if instrucciones:
        opciones["system_instruction"] = instrucciones
    if esquema is not None:
        opciones["response_mime_type"] = "application/json"
        opciones["response_schema"] = esquema
    configuracion = types.GenerateContentConfig(**opciones) if opciones else None

    inicio = time.perf_counter()
    for intento in (1, 2):
        try:
            respuesta = _obtener_cliente().models.generate_content(
                model=MODELO, contents=contenido, config=configuracion
            )
            latencia_ms = round((time.perf_counter() - inicio) * 1000)
            with _bloqueo:
                _reiniciar_si_cambio_el_dia()
                _estado["usadas"] += 1
                _estado["llamadas_exitosas"] += 1
                _estado["latencia_total_ms"] += latencia_ms
                _estado["ultima_latencia_ms"] = latencia_ms
                _registrar_evento(etiqueta, "Gemini API", latencia_ms, "✅ OK")
            return respuesta
        except errors.ServerError:
            if intento == 2:            # segundo fallo seguido: no se descuenta cuota
                with _bloqueo:
                    _estado["llamadas_fallidas"] += 1
                    _registrar_evento(etiqueta, "Gemini API", round((time.perf_counter() - inicio) * 1000), "⚠️ Saturado (503)")
                raise RuntimeError("Gemini está saturado en este momento. Intenta de nuevo en un minuto.")
            time.sleep(4)               # error 500 o 503: se espera y se reintenta una vez
        except errors.ClientError as e:
            with _bloqueo:
                _estado["llamadas_fallidas"] += 1
                _registrar_evento(etiqueta, "Gemini API", round((time.perf_counter() - inicio) * 1000), f"⚠️ Error {e.code}")
            if e.code == 429:
                raise RuntimeError("Se alcanzó el límite de consultas por minuto de Gemini. "
                                   "Espera un minuto e intenta de nuevo.")
            raise
        except Exception:
            with _bloqueo:
                _estado["llamadas_fallidas"] += 1
                _registrar_evento(etiqueta, "Gemini API", round((time.perf_counter() - inicio) * 1000), "❌ Error")
            raise
