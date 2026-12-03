"""
Reglas fijas del Tutor de la nube (v2.0.0): no usan IA, no gastan cuota y siempre dan el mismo resultado.

- ocultar_datos: tapa correos, números largos y claves (incluyendo nuevas claves AQ. de Google AI Studio).
- etiqueta_tema / id_tema: convierten entre "2.3" y "2.3 · Almacenamiento en la nube".
- tabla_equivalentes, tabla_capitulo, buscar_servicio, recomendar_caso_uso: tabla y guía multinube sin IA.
- diagrama_base, limpiar_diagrama: comprueban el diagrama que propone Gemini.
- pregunta_valida, preparar_quiz, quiz_del_banco, calificar, resumen_por_capitulo: quiz y diagnóstico.
- generar_ficha_markdown: exporta una ficha de estudio en Markdown lista para descargar.
"""
import datetime
import os
import random
import re
import tempfile
import unicodedata

import pandas as pd

from temario import BANCO_QUIZ, CAPITULOS, EQUIVALENTES, TEMAS

COLUMNAS = ["Categoría", "Google Cloud", "AWS", "Azure", "Para qué sirve"]
PREGUNTAS_POR_QUIZ = 5
_DIR_FICHAS = os.path.join(tempfile.gettempdir(), "tutor_nube_fichas")

# ---------- Privacidad ----------

_PATRONES_PRIVADOS = [
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),                                        # correos electrónicos
    re.compile(r"\b(?:AQ\.[\w.-]{20,}|AIza[\w-]{20,}|hf_\w{20,}|ghp_\w{20,}|sk-[\w-]{20,})"),  # claves API (incl. AQ.)
    re.compile(r"\b\d[\d .-]{6,}\d\b"),                                              # cédulas, teléfonos y cuentas
]


def ocultar_datos(texto):
    """Reemplaza datos personales y claves (incluyendo AQ.) por *** y dice cuántos encontró."""
    total = 0
    for patron in _PATRONES_PRIVADOS:
        texto, n = patron.subn("***", texto)
        total += n
    return texto, total


# ---------- Temas ----------

def etiqueta_tema(tema_id):
    return f"{tema_id} · {TEMAS[tema_id]['titulo']}"


def id_tema(etiqueta):
    """Recibe "2.3 · Almacenamiento en la nube" (o solo "2.3") y devuelve "2.3"."""
    tema_id = (etiqueta or "").split(" · ")[0].strip()
    if tema_id not in TEMAS:
        raise ValueError("Elija un tema de la lista.")
    return tema_id


ETIQUETAS = [etiqueta_tema(t) for t in TEMAS]
OPCIONES_CAPITULO = ["Todos los capítulos"] + [f"Capítulo {n} · {nombre}" for n, nombre in CAPITULOS.items()]


def ideas_clave(tema_id):
    """Texto con las ideas clave escritas a mano para el tema (no usa IA)."""
    tema = TEMAS[tema_id]
    lineas = [f"### {etiqueta_tema(tema_id)}",
              f"Capítulo {tema_id.split('.')[0]} · {CAPITULOS[int(tema_id.split('.')[0])]}",
              "", "**Ideas clave del tema:**"]
    lineas += [f"- {idea}" for idea in tema["claves"]]
    return "\n".join(lineas)


# ---------- Tabla multinube ----------

def _fila(categoria):
    gcp, aws, azure, uso = EQUIVALENTES[categoria]
    return [categoria, gcp, aws, azure, uso]


def tabla_equivalentes(categorias=None):
    """Tabla GCP / AWS / Azure de las categorías pedidas (todas si no se indica ninguna)."""
    categorias = categorias or list(EQUIVALENTES)
    return pd.DataFrame([_fila(c) for c in categorias if c in EQUIVALENTES], columns=COLUMNAS)


def tabla_capitulo(opcion):
    """Tabla de los servicios que aparecen en los temas de un capítulo."""
    if not opcion or opcion == OPCIONES_CAPITULO[0]:
        return tabla_equivalentes()
    numero = opcion.split(" · ")[0].replace("Capítulo", "").strip()
    categorias = []
    for tema_id, tema in TEMAS.items():
        if tema_id.split(".")[0] == numero:
            categorias += [c for c in tema["servicios"] if c not in categorias]
    return tabla_equivalentes(categorias)


def a_markdown(tabla):
    """Convierte la tabla en texto Markdown, que Gradio muestra con columnas ajustadas a la página."""
    filas = ["| " + " | ".join(tabla.columns) + " |", "|" + "---|" * len(tabla.columns)]
    filas += ["| " + " | ".join(str(v) for v in fila) + " |" for fila in tabla.itertuples(index=False)]
    return "\n".join(filas)


def _normalizar(texto):
    """Minúsculas y sin tildes, para buscar «lambda», «Lambda» o «lámbda» igual."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sin_tildes.lower()).strip()


def buscar_servicio(texto):
    """Busca un servicio o una categoría en la tabla. Devuelve (mensaje, tabla)."""
    consulta = _normalizar(texto or "")
    if len(consulta) < 2:
        return "Escriba el nombre de un servicio, por ejemplo Lambda, BigQuery o Blob Storage.", tabla_equivalentes()
    filas = [c for c, datos in EQUIVALENTES.items()
             if consulta in _normalizar(" ".join((c,) + datos))]
    if not filas:
        return (f"No encontré «{texto}» en la tabla. Revise la escritura o busque una parte del nombre.",
                tabla_equivalentes())
    gcp, aws, azure, uso = EQUIVALENTES[filas[0]]
    mensaje = (f"**{filas[0]}** ({uso[0].lower() + uso[1:]}): en Google Cloud es **{gcp}**, en AWS es **{aws}** "
               f"y en Azure es **{azure}**.")
    if len(filas) > 1:
        mensaje += f" Se encontraron {len(filas)} filas con «{texto}»."
    return mensaje, tabla_equivalentes(filas)


# ---------- Recomendador por caso de uso (100% reglas fijas, sin IA) ----------

CASOS_USO = {
    "Publicar una app web en contenedor (como Tutor de la nube)": {
        "categorias": ["Contenedores sin servidor", "Registro de imágenes", "Construcción automática (CI/CD)",
                       "Gestión de secretos"],
        "resumen": ("Arquitectura recomendada para apps con Dockerfile y tráfico variable: "
                    "construcción automática desde GitHub, registro privado de imágenes, ejecución serverless "
                    "que escala a cero y gestión segura de la clave de API fuera del código."),
    },
    "Analizar millones de filas con SQL (Data Warehouse + Data Lake)": {
        "categorias": ["Almacenamiento de objetos", "Almacén de datos analítico", "Orquestación de flujos de trabajo"],
        "resumen": ("Patrón analítico clásico en ciencia de datos: los archivos crudos llegan a un bucket "
                    "de objetos, un orquestador ejecuta transformaciones y el data warehouse responde consultas SQL "
                    "a gran escala sin administrar servidores."),
    },
    "Entrenar, versionar y desplegar modelos de Machine Learning (MLOps)": {
        "categorias": ["Plataforma de aprendizaje automático", "Almacenamiento de objetos",
                       "Contenedores sin servidor", "Monitoreo y métricas"],
        "resumen": ("Ciclo MLOps completo: datasets en almacenamiento de objetos, pipelines reproducibles en "
                    "la plataforma gestionada de ML, servicio de inferencia en contenedor y monitoreo de deriva (drift)."),
    },
    "Construir un asistente corporativo con IA generativa y RAG": {
        "categorias": ["Modelos de IA generativa por API", "Búsqueda vectorial", "Almacenamiento de objetos",
                       "Gestión de secretos"],
        "resumen": ("Patrón RAG (Retrieval-Augmented Generation): los documentos propios se indexan como "
                    "embeddings en un motor vectorial para recuperar contexto verificado antes de consultar el LLM por API."),
    },
    "Procesar telemetría de sensores IoT en tiempo real (Streaming)": {
        "categorias": ["Plataforma IoT", "Mensajería (publicar y suscribir)", "Procesamiento de flujos de datos",
                       "Almacén de datos analítico"],
        "resumen": ("Flujo desacoplado de ingestión continua: los sensores publican eventos en mensajería "
                    "Pub/Sub, un motor de streaming limpia y agrega ventanas de tiempo y escribe en el data warehouse."),
    },
    "Validar seguridad, costos y observabilidad antes de producción": {
        "categorias": ["Gestión de identidades y accesos", "Gestión de secretos", "Monitoreo y métricas",
                       "Registros (logs)", "Costos y presupuestos"],
        "resumen": ("Pilares del marco Well-Architected: mínimo privilegio (IAM), secretos fuera del código, "
                    "métricas y logs centralizados, más presupuestos y alertas para evitar cobros inesperados."),
    },
}

OPCIONES_CASOS_USO = ["Seleccione un escenario de Ciencia de Datos / Nube…"] + list(CASOS_USO.keys())


def recomendar_caso_uso(opcion):
    """Devuelve explicación fija + tabla multinube para un escenario dado (sin IA ni cuota)."""
    if not opcion or opcion not in CASOS_USO:
        return ("Elija un escenario de la lista para ver la arquitectura multinube recomendada "
                "(100% reglas fijas, sin gastar cuota)."), tabla_equivalentes()
    caso = CASOS_USO[opcion]
    mensaje = f"**Escenario:** {opcion}\n\n{caso['resumen']}"
    return mensaje, tabla_equivalentes(caso["categorias"])


# ---------- Diagramas ----------

def diagrama_base(tema_id):
    """Componentes y conexiones del diagrama escrito a mano para el tema."""
    componentes, conexiones = [], []
    for linea in TEMAS[tema_id]["diagrama"]:
        flecha, accion = linea.split(" : ")
        origen, destino = [p.strip() for p in flecha.split(" > ")]
        for nombre in (origen, destino):
            if nombre not in componentes:
                componentes.append(nombre)
        conexiones.append((origen, destino, accion.strip()))
    return componentes, conexiones


def limpiar_diagrama(componentes, conexiones, maximo=6):
    """
    Revisa el diagrama que propone Gemini: máximo 6 componentes sin repetir y solo flechas
    entre componentes que existen. Si queda muy pobre, devuelve None para usar el diagrama base.
    """
    nombres = []
    for c in componentes:
        nombre = (c.get("nombre") or "").strip()[:40]
        if nombre and nombre.lower() not in [n.lower() for n in nombres]:
            nombres.append(nombre)
    nombres = nombres[:maximo]
    por_minuscula = {n.lower(): n for n in nombres}
    flechas = []
    for c in conexiones:
        origen = por_minuscula.get((c.get("origen") or "").strip().lower())
        destino = por_minuscula.get((c.get("destino") or "").strip().lower())
        if origen and destino and origen != destino:
            flechas.append((origen, destino, (c.get("accion") or "").strip()[:30]))
    if len(nombres) < 2 or not flechas:
        return None
    return nombres, flechas[:8]


# ---------- Quiz y diagnóstico ----------

def pregunta_valida(p):
    """Una pregunta sirve si tiene enunciado, 4 opciones distintas y una correcta entre 0 y 3."""
    try:
        opciones = [str(o).strip() for o in p["opciones"]]
        return (bool(str(p["enunciado"]).strip()) and len(opciones) == 4
                and all(opciones) and len(set(o.lower() for o in opciones)) == 4
                and int(p["correcta"]) in range(4))
    except (KeyError, TypeError, ValueError):
        return False


def _mezclar(p, azar):
    """Cambia el orden de las opciones y guarda el texto de la correcta."""
    opciones = [str(o).strip() for o in p["opciones"]]
    correcta = opciones[int(p["correcta"])]
    azar.shuffle(opciones)
    return {"enunciado": str(p["enunciado"]).strip(), "opciones": opciones,
            "correcta": correcta, "explicacion": str(p.get("explicacion", "")).strip()}


def quiz_del_banco(tema_id, azar=None):
    """5 preguntas del banco fijo: primero las del tema y luego otras del mismo capítulo."""
    azar = azar or random.Random()
    capitulo = tema_id.split(".")[0]
    del_tema = [q for q in BANCO_QUIZ if q[0] == tema_id]
    del_capitulo = [q for q in BANCO_QUIZ if q[0].split(".")[0] == capitulo and q[0] != tema_id]
    azar.shuffle(del_capitulo)
    elegidas = (del_tema + del_capitulo)[:PREGUNTAS_POR_QUIZ]
    return [_mezclar({"enunciado": e, "opciones": o, "correcta": c, "explicacion": x}, azar)
            for _, e, o, c, x in elegidas]


def preparar_quiz(preguntas, tema_id, azar=None):
    """
    Deja solo las preguntas válidas de Gemini y completa con el banco fijo hasta llegar a 5.
    Devuelve (quiz, cuántas se reemplazaron).
    """
    azar = azar or random.Random()
    validas = [_mezclar(p, azar) for p in preguntas if pregunta_valida(p)][:PREGUNTAS_POR_QUIZ]
    faltan = PREGUNTAS_POR_QUIZ - len(validas)
    if faltan:
        usados = {q["enunciado"] for q in validas}
        extra = [q for q in quiz_del_banco(tema_id, azar) if q["enunciado"] not in usados]
        validas += extra[:faltan]
    return validas, faltan


def calificar(quiz, respuestas):
    """Compara cada respuesta con la correcta. Devuelve (puntaje, texto con la revisión)."""
    puntaje, lineas = 0, []
    for n, (p, r) in enumerate(zip(quiz, respuestas), start=1):
        if r == p["correcta"]:
            puntaje += 1
            lineas.append(f"**{n}. ✅ Correcta.** {p['explicacion']}")
        elif not r:
            lineas.append(f"**{n}. ⬜ Sin responder.** La correcta es «{p['correcta']}». {p['explicacion']}")
        else:
            lineas.append(f"**{n}. ❌ Incorrecta.** Usted eligió «{r}»; la correcta es «{p['correcta']}». "
                          f"{p['explicacion']}")
    return puntaje, "\n\n".join(lineas)


def resumen_por_capitulo(historial):
    """Genera un diagnóstico estadístico por capítulo en Markdown a partir del historial de quiz."""
    if not historial:
        return "_Califique al menos un quiz para ver el diagnóstico por capítulo._"
    por_cap = {}
    for item in historial:
        tema = str(item.get("tema", ""))
        cap_str = tema.split(".")[0] if "." in tema else ""
        cap = int(cap_str) if cap_str.isdigit() and int(cap_str) in CAPITULOS else None
        clave = f"Cap. {cap} · {CAPITULOS[cap]}" if cap else "General"
        por_cap.setdefault(clave, []).append(item["puntaje"])

    total_pts = [h["puntaje"] for h in historial]
    prom_global = sum(total_pts) / len(total_pts)
    aprobados = sum(1 for p in total_pts if p >= 3)
    tasa = round((aprobados / len(total_pts)) * 100)

    lineas = [
        f"**Resumen de sesión:** {len(total_pts)} intento(s) · Promedio **{prom_global:.1f}/5** · "
        f"Tasa de aprobación (≥3/5): **{tasa}%**",
        "",
        "| Capítulo | Intentos | Promedio | Mejor | Estado |",
        "|---|---:|---:|---:|---|",
    ]
    for clave, scores in por_cap.items():
        prom = sum(scores) / len(scores)
        mejor = max(scores)
        estado = "🟢 Dominado" if prom >= 4.0 else "🟡 En progreso" if prom >= 3.0 else "🔴 Reforzar"
        lineas.append(f"| {clave} | {len(scores)} | {prom:.1f} / 5 | {mejor} / 5 | {estado} |")
    return "\n".join(lineas)


# ---------- Exportación de ficha de estudio ----------

def generar_ficha_markdown(tema_id, contenido_md, tabla_md, nivel="Básico"):
    """Crea un archivo .md temporal con la ficha de estudio del tema y devuelve su ruta."""
    os.makedirs(_DIR_FICHAS, exist_ok=True)
    # Limpieza rotativa: conservar máximo 25 fichas recientes para no acumular archivos en Render
    archivos = sorted(
        (os.path.join(_DIR_FICHAS, f) for f in os.listdir(_DIR_FICHAS) if f.endswith(".md")),
        key=os.path.getmtime,
    )
    for viejo in archivos[:-25]:
        try:
            os.remove(viejo)
        except OSError:
            pass

    fecha = datetime.date.today().isoformat()
    slug = tema_id.replace(".", "_")
    ruta = os.path.join(_DIR_FICHAS, f"ficha_tema_{slug}.md")
    documento = (
        f"# Ficha de Estudio — Tutor de la Nube (USTA)\n\n"
        f"- **Tema:** {etiqueta_tema(tema_id)}\n"
        f"- **Nivel:** {nivel}\n"
        f"- **Fecha:** {fecha}\n"
        f"- **Programa:** Maestría en Ciencia de Datos · Universidad Santo Tomás\n\n"
        f"---\n\n"
        f"{contenido_md}\n\n"
        f"---\n\n"
        f"## Equivalentes Multinube (Google Cloud · AWS · Azure)\n\n"
        f"{tabla_md}\n"
    )
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(documento)
    return ruta
