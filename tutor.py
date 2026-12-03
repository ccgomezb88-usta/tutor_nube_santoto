"""
Servicios del Tutor de la nube y sus pestañas (v2.0.0).

Mejoras respecto a v1.0.0:
- Enfoque adaptado a Maestría en Ciencia de Datos (con 3er nivel: Ciencia de Datos / MLOps).
- Caché en memoria para explicaciones (ahorra cuota y responde en <5 ms) + opción de regenerar.
- Exportación de ficha de estudio en Markdown (.md) descargable.
- Diagnóstico estadístico por capítulo en Quiz.
- Guía interactiva por caso de uso en Comparar (100% reglas fijas, sin IA).
- Botón «Nueva conversación» en Preguntar y botones de ejemplo dispuestos en fila horizontal.
"""
import json

import gradio as gr
from google.genai import types

import dibujo
import gemini_cliente as gc
import reglas
from esquemas import Explicacion, Quiz
from temario import TEMAS

LIMITE_CHAT = 10            # preguntas por tema en el chat

REGLAS_COMUNES = (
    "Escribe en español, con frases claras y en un tono respetuoso y académico que trate al estudiante de usted. "
    "El público son estudiantes de Maestría en Ciencia de Datos con bases de programación y estadística, "
    "que buscan diseñar y desplegar soluciones reales en la nube. "
    "Usa Google Cloud como plataforma principal y menciona AWS y Azure cuando ayude a comparar. "
    "Usa solo nombres oficiales y vigentes de los servicios; si no estás seguro de un nombre o de un dato "
    "actual, dilo. No inventes precios ni cifras. Vertex AI ahora se llama Gemini Enterprise Agent Platform."
)

INSTRUCCIONES_EXPLICAR = (
    "Eres el tutor del curso de posgrado Computación en la Nube (Maestría en Ciencia de Datos, USTA). "
    "Explica el tema que se indica apoyándote en las ideas clave del temario. " + REGLAS_COMUNES +
    " El diagrama debe tener de 3 a 6 componentes con nombres cortos (máximo 4 palabras) y flechas solo "
    "entre esos componentes, usando sus nombres exactos."
)

INSTRUCCIONES_QUIZ = (
    "Eres el tutor del curso Computación en la Nube (Maestría en Ciencia de Datos). Escribe exactamente "
    "5 preguntas de selección múltiple sobre el tema indicado, con 4 opciones distintas cada una y una sola "
    "correcta. Las opciones incorrectas deben ser creíbles. Incluye al menos una pregunta de aplicación "
    "(un caso corto de ciencia de datos o arquitectura en la nube). " + REGLAS_COMUNES
)

INSTRUCCIONES_CHAT = (
    "Eres el tutor del curso Computación en la Nube (Maestría en Ciencia de Datos). Responde la pregunta "
    "en máximo 160 palabras, con rigor técnico y claridad. "
    "Si la pregunta no tiene que ver con la nube, ciencia de datos o el curso, dilo con amabilidad y vuelve al tema. "
    "Termina con una pregunta corta que invite a pensar. " + REGLAS_COMUNES
)

PREGUNTAS_EJEMPLO = {
    "¿IaaS o PaaS?": "¿Cuál es la diferencia entre IaaS y PaaS? Deme un ejemplo de cada uno en Google Cloud.",
    "¿Cloud Run o GKE?": "¿Cuándo conviene Cloud Run y cuándo conviene GKE?",
    "¿Región o zona?": "¿Qué diferencia hay entre una región y una zona, y por qué importa?",
    "¿Render vs. Cloud Run?": "¿Qué cambiaría para publicar esta app en Cloud Run en lugar de Render?",
}
BUSQUEDAS_EJEMPLO = {"Lambda": "Lambda", "BigQuery": "BigQuery", "Blob Storage": "Blob Storage", "Cloud Run": "Cloud Run"}

NIVELES_EXPLICACION = ["Básico", "Con más detalle", "Ciencia de Datos / MLOps"]


def _contexto_tema(tema_id):
    """Datos del temario que se le pasan a Gemini para que no se salga del tema."""
    tema = TEMAS[tema_id]
    servicios = reglas.tabla_equivalentes(tema["servicios"]).to_dict("records")
    return (f"Tema {reglas.etiqueta_tema(tema_id)}.\nIdeas clave del temario:\n- "
            + "\n- ".join(tema["claves"])
            + "\nServicios relacionados (Google Cloud, AWS, Azure):\n"
            + json.dumps(servicios, ensure_ascii=False))


def _diagrama_base(tema_id):
    componentes, conexiones = reglas.diagrama_base(tema_id)
    return dibujo.diagrama_tema(reglas.etiqueta_tema(tema_id), componentes, conexiones)


def _tabla_tema(tema_id):
    return reglas.a_markdown(reglas.tabla_equivalentes(TEMAS[tema_id]["servicios"]))


def _nuevo_estado(tema_id, resumen):
    """Memoria del chat: el tema actual, un resumen y una conversación vacía."""
    return {"tema": tema_id, "resumen": resumen, "historial": []}


def _formatear_explicacion(tema_id, e, nota_diagrama, origen_badge):
    pasos = "\n".join(f"{i}. {p}" for i, p in enumerate(e.get("pasos", []), start=1))
    return (f"### {reglas.etiqueta_tema(tema_id)}\n"
            f"> {origen_badge}\n\n"
            f"**Idea central.** {e.get('idea_central', '')}\n\n"
            f"**Analogía.** {e.get('analogia', '')}\n\n"
            f"**Paso a paso.**\n{pasos}\n\n"
            f"**Ejemplo en ciencia de datos.** {e.get('ejemplo_datos', '')}\n\n"
            f"**Error frecuente.** {e.get('error_frecuente', '')}\n\n"
            f"**Pregunta para pensar.** {e.get('pregunta_para_pensar', '')}\n\n"
            f"_{nota_diagrama} La tabla de equivalentes es fija y no la escribe Gemini._")


# ---------- Explicar ----------

def ver_tema(etiqueta):
    """Muestra al instante las ideas clave, el diagrama base, la tabla y la ficha descargable (sin IA)."""
    tema_id = reglas.id_tema(etiqueta)
    texto = reglas.ideas_clave(tema_id)
    tabla = _tabla_tema(tema_id)
    ficha = reglas.generar_ficha_markdown(tema_id, texto, tabla, nivel="Ideas clave (sin IA)")
    return texto, _diagrama_base(tema_id), tabla, ficha


def explicar(etiqueta, nivel, ignorar_cache, estado):
    """Pide a Gemini la explicación del tema usando caché en memoria; si falla, mantiene el respaldo sin IA."""
    try:
        tema_id = reglas.id_tema(etiqueta)
    except ValueError as e:
        return f"✍️ {e}", gr.skip(), gr.skip(), estado, gr.skip()

    tabla = _tabla_tema(tema_id)
    clave_cache = (tema_id, nivel)

    # 1) Consultar caché en memoria (0 cuota, <5 ms) salvo que se pida regenerar
    if not ignorar_cache:
        en_cache = gc.obtener_cache(clave_cache)
        if en_cache is not None:
            e = en_cache["datos"]
            limpio = reglas.limpiar_diagrama(e.get("componentes", []), e.get("conexiones", []))
            if limpio:
                funciones = {c["nombre"].strip(): c.get("funcion", "") for c in e.get("componentes", [])}
                imagen = dibujo.diagrama_tema(reglas.etiqueta_tema(tema_id), limpio[0], limpio[1], funciones)
                nota_diagrama = "Diagrama propuesto por Gemini y revisado por la app."
            else:
                imagen = _diagrama_base(tema_id)
                nota_diagrama = "Gemini no propuso un diagrama válido; se muestra el diagrama base del temario."
            badge = f"⚡ **Servido desde caché en memoria** · Nivel: {nivel} · 0 cuota consumida"
            texto = _formatear_explicacion(tema_id, e, nota_diagrama, badge)
            ficha = reglas.generar_ficha_markdown(tema_id, texto, tabla, nivel=nivel)
            return texto, imagen, tabla, _nuevo_estado(tema_id, e.get("idea_central", "")), ficha

    # 2) Llamada real a Gemini con el nivel seleccionado
    if nivel == "Ciencia de Datos / MLOps":
        detalle = ("Explica con enfoque de Maestría en Ciencia de Datos y MLOps: conecta con pipelines de "
                   "entrenamiento/inferencia, reproducibilidad, costos y buenas prácticas de producción.")
    elif nivel == "Con más detalle":
        detalle = "Explica con más detalle técnico y un ejemplo con comandos o servicios concretos."
    else:
        detalle = "Explica en nivel claro y estructurado, sin tecnicismos innecesarios."

    try:
        r = gc.preguntar(_contexto_tema(tema_id) + "\n" + detalle, esquema=Explicacion,
                         instrucciones=INSTRUCCIONES_EXPLICAR)
        e = r.parsed.model_dump() if r.parsed else json.loads(r.text)
        gc.guardar_cache(clave_cache, {"datos": e})
    except Exception as error:
        aviso = (f"⚠️ No fue posible consultar a Gemini: {error}\n\n"
                 "Mientras tanto, estas son las ideas clave escritas en el temario (no usan IA):\n\n")
        texto = aviso + reglas.ideas_clave(tema_id)
        ficha = reglas.generar_ficha_markdown(tema_id, texto, tabla, nivel="Respaldo sin IA")
        return texto, _diagrama_base(tema_id), tabla, estado, ficha

    limpio = reglas.limpiar_diagrama(e.get("componentes", []), e.get("conexiones", []))
    if limpio:
        funciones = {c["nombre"].strip(): c.get("funcion", "") for c in e.get("componentes", [])}
        imagen = dibujo.diagrama_tema(reglas.etiqueta_tema(tema_id), limpio[0], limpio[1], funciones)
        nota_diagrama = "Diagrama propuesto por Gemini y revisado por la app."
    else:
        imagen = _diagrama_base(tema_id)
        nota_diagrama = "Gemini no propuso un diagrama válido; se muestra el diagrama base del temario."

    latencia = gc.obtener_metricas().get("ultima_latencia_ms")
    lat_txt = f" · {latencia} ms" if latencia is not None else ""
    badge = f"✨ **Generado por Gemini** · Nivel: {nivel}{lat_txt} · Guardado en caché"
    texto = _formatear_explicacion(tema_id, e, nota_diagrama, badge)
    ficha = reglas.generar_ficha_markdown(tema_id, texto, tabla, nivel=nivel)
    return texto, imagen, tabla, _nuevo_estado(tema_id, e.get("idea_central", "")), ficha


# ---------- Quiz ----------

def _mostrar_quiz(quiz, encabezado):
    """Devuelve el encabezado, las 5 preguntas como botones de opción y limpia el resultado anterior."""
    radios = [gr.Radio(choices=p["opciones"], value=None, label=f"{n}. {p['enunciado']}", visible=True)
              for n, p in enumerate(quiz, start=1)]
    return [encabezado, *radios, quiz, "Marque una opción en cada pregunta y haga clic en «Calificar»."]


def quiz_gemini(etiqueta):
    """Crea 5 preguntas con Gemini; las que no cumplen las reglas se cambian por preguntas del banco."""
    tema_id = reglas.id_tema(etiqueta)
    try:
        r = gc.preguntar(_contexto_tema(tema_id), esquema=Quiz, instrucciones=INSTRUCCIONES_QUIZ)
        datos = r.parsed.model_dump() if r.parsed else json.loads(r.text)
        quiz, cambiadas = reglas.preparar_quiz(datos.get("preguntas", []), tema_id)
        nota = ("" if not cambiadas else " Se cambió 1 pregunta que no cumplía las reglas por una del banco."
                if cambiadas == 1 else
                f" Se cambiaron {cambiadas} preguntas que no cumplían las reglas por preguntas del banco.")
        encabezado = f"**Quiz creado por Gemini · {reglas.etiqueta_tema(tema_id)}.**{nota}"
    except Exception as error:
        quiz = reglas.quiz_del_banco(tema_id)
        encabezado = (f"⚠️ No fue posible consultar a Gemini: {error} "
                      f"Se usa el banco fijo · {reglas.etiqueta_tema(tema_id)}.")
    return _mostrar_quiz(quiz, encabezado)


def quiz_banco(etiqueta):
    """5 preguntas del banco fijo del temario (no usa IA ni cuota)."""
    tema_id = reglas.id_tema(etiqueta)
    return _mostrar_quiz(reglas.quiz_del_banco(tema_id),
                         f"**Quiz del banco fijo (sin IA) · {reglas.etiqueta_tema(tema_id)}.**")


def calificar_quiz(quiz, historial, r1, r2, r3, r4, r5):
    """Califica con reglas fijas, explica cada respuesta y actualiza gráfico + diagnóstico por capítulo."""
    if not quiz:
        return ("Primero cree un quiz con uno de los dos botones.",
                gr.skip(), reglas.resumen_por_capitulo(historial), historial)
    puntaje, revision = reglas.calificar(quiz, [r1, r2, r3, r4, r5])
    tema = quiz[0].get("tema", "")
    historial = historial + [{"tema": tema or f"quiz {len(historial) + 1}", "puntaje": puntaje}]
    mensaje = ("¡Excelente dominio!" if puntaje >= 4 else "Vamos bien; repase las que fallaron."
               if puntaje == 3 else "Conviene repasar el tema en la pestaña Explicar y volver a intentarlo.")
    texto = f"### Puntaje: {puntaje} de {len(quiz)}\n{mensaje}\n\n{revision}"
    return texto, dibujo.grafico_progreso(historial), reglas.resumen_por_capitulo(historial), historial


def _con_tema(funcion):
    """Marca cada pregunta con el número del tema, para el gráfico de progreso y diagnóstico."""
    def envoltura(etiqueta):
        salida = funcion(etiqueta)
        tema_id = reglas.id_tema(etiqueta)
        for p in salida[6]:
            p["tema"] = tema_id
        return salida
    return envoltura


# ---------- Comparar ----------

def comparar_capitulo(opcion):
    return "", reglas.a_markdown(reglas.tabla_capitulo(opcion))


def comparar_busqueda(texto):
    mensaje, tabla = reglas.buscar_servicio(texto)
    return mensaje, reglas.a_markdown(tabla)


def comparar_caso_uso(opcion):
    mensaje, tabla = reglas.recomendar_caso_uso(opcion)
    return mensaje, reglas.a_markdown(tabla)


# ---------- Preguntar ----------

def conversar(mensaje, estado):
    """Responde una pregunta sobre el tema actual, con la conversación anterior como contexto."""
    estado = estado or _nuevo_estado(None, "")
    historial = estado["historial"]
    usadas = sum(1 for m in historial if m["role"] == "user")
    if not mensaje or not mensaje.strip():
        return historial, "", estado, f"Preguntas usadas: {usadas} de {LIMITE_CHAT}."
    if usadas >= LIMITE_CHAT:
        return (historial, mensaje, estado,
                f"⛔ Se usaron las {LIMITE_CHAT} preguntas de este tema. Use «Nueva conversación» o explique otro tema.")

    mensaje, ocultos = reglas.ocultar_datos(mensaje)
    contexto = _contexto_tema(estado["tema"]) if estado["tema"] else "Tema: el curso en general."
    conversacion = [types.Content(role="model" if m["role"] == "assistant" else "user",
                                  parts=[types.Part(text=m["content"])]) for m in historial]
    conversacion.append(types.Content(role="user", parts=[types.Part(text=mensaje)]))
    aviso = ("" if not ocultos else " 🔒 Se ocultó 1 dato sensible antes de enviar la pregunta." if ocultos == 1
             else f" 🔒 Se ocultaron {ocultos} datos sensibles antes de enviar la pregunta.")
    try:
        r = gc.preguntar(conversacion, instrucciones=INSTRUCCIONES_CHAT + "\n" + contexto)
        respuesta = r.text or "No obtuve respuesta. Intente reformular la pregunta."
    except Exception as e:
        vista = historial + [{"role": "user", "content": mensaje},
                             {"role": "assistant", "content": f"❌ No fue posible responder: {e}"}]
        return vista, mensaje, estado, f"Preguntas usadas: {usadas} de {LIMITE_CHAT}.{aviso}"

    historial = historial + [{"role": "user", "content": mensaje}, {"role": "assistant", "content": respuesta}]
    estado = {**estado, "historial": historial}
    return historial, "", estado, f"Preguntas usadas: {usadas + 1} de {LIMITE_CHAT}.{aviso}"


def reiniciar_chat(estado):
    """Reinicia el historial de chat conservando el tema actual."""
    tema_id = estado["tema"] if estado else None
    resumen = estado.get("resumen", "") if estado else ""
    nuevo = _nuevo_estado(tema_id, resumen)
    return [], "", nuevo, f"Preguntas usadas: 0 de {LIMITE_CHAT}. Conversación reiniciada."


def contexto_actual(estado):
    """Texto que dice sobre qué tema se está conversando."""
    if not estado or not estado["tema"]:
        return (f"Conversando sobre **el curso en general**. Para hablar de un tema específico, explíquelo primero "
                f"en la pestaña 📖 Explicar. Máximo {LIMITE_CHAT} preguntas por conversación.")
    return f"Conversando sobre **{reglas.etiqueta_tema(estado['tema'])}**. Máximo {LIMITE_CHAT} preguntas."


def _al_cambiar_estado(estado):
    """Actualiza el contexto, la conversación y el contador cuando se explica un tema nuevo."""
    if not estado:
        return contexto_actual(None), [], ""
    usadas = sum(1 for m in estado["historial"] if m["role"] == "user")
    return contexto_actual(estado), estado["historial"], f"Preguntas usadas: {usadas} de {LIMITE_CHAT}."


# ---------- Pestañas ----------

def botones_ejemplo(titulo, ejemplos, caja):
    """Botones de ejemplo en fila horizontal tipo chips; llenan la caja en el navegador sin costo de servidor."""
    gr.Markdown(f"**{titulo}** *(clic para llenar la caja)*")
    with gr.Row(elem_classes=["chip-row"]):
        for etiqueta, texto in ejemplos.items():
            gr.Button(etiqueta, size="sm", variant="secondary").click(
                None, None, caja, js=f"() => {json.dumps(texto)}"
            )


def pestana_explicar(estado):
    gr.Markdown("Elija un tema: las ideas clave, el diagrama y la tabla aparecen al instante **sin usar IA**. "
                "Con **«Explicar con Gemini»** obtiene la explicación estructurada (usa caché automática para ahorrar cuota).")
    texto_inicial = reglas.ideas_clave("1.1")
    tabla_inicial = _tabla_tema("1.1")
    ficha_inicial = reglas.generar_ficha_markdown("1.1", texto_inicial, tabla_inicial, nivel="Ideas clave (sin IA)")
    with gr.Row():
        with gr.Column(scale=5):
            tema = gr.Dropdown(reglas.ETIQUETAS, value=reglas.ETIQUETAS[0], label="Tema del curso")
            nivel = gr.Radio(NIVELES_EXPLICACION, value="Básico", label="Nivel de la explicación")
            ignorar_cache = gr.Checkbox(label="Regenerar con Gemini (ignorar caché)", value=False)
            with gr.Row():
                boton = gr.Button("✨ Explicar con Gemini", variant="primary", scale=2)
                descargar = gr.DownloadButton("📥 Descargar ficha (.md)", value=ficha_inicial, scale=1)
            texto = gr.Markdown(texto_inicial)
        with gr.Column(scale=6):
            imagen = gr.Image(label="Diagrama del tema", value=_diagrama_base("1.1"))
            gr.Markdown("**Equivalentes en Google Cloud, AWS y Azure** *(tabla fija, no la escribe Gemini)*")
            tabla = gr.Markdown(tabla_inicial)
    tema.change(ver_tema, inputs=[tema], outputs=[texto, imagen, tabla, descargar])
    boton.click(explicar, inputs=[tema, nivel, ignorar_cache, estado],
                outputs=[texto, imagen, tabla, estado, descargar])


def pestana_quiz():
    gr.Markdown("Elija un tema y cree un quiz de 5 preguntas. La app valida y califica con **reglas fijas "
                "(sin IA)**, explica cada respuesta y construye el diagnóstico de su sesión.")
    quiz = gr.State([])
    historial = gr.State([])
    with gr.Row():
        tema = gr.Dropdown(reglas.ETIQUETAS, value=reglas.ETIQUETAS[0], label="Tema del quiz", scale=2)
        con_ia = gr.Button("✨ Crear quiz con Gemini", variant="primary", scale=1)
        sin_ia = gr.Button("📚 Practicar sin IA (banco fijo)", variant="secondary", scale=1)
    encabezado = gr.Markdown("Todavía no hay un quiz. Use uno de los dos botones.")
    radios = [gr.Radio(choices=[], label=f"Pregunta {n}", visible=False) for n in range(1, 6)]
    calificar = gr.Button("✅ Calificar respuestas", variant="primary")
    resultado = gr.Markdown()
    with gr.Row():
        with gr.Column(scale=3):
            progreso = gr.Image(label="Progreso de esta sesión", value=dibujo.grafico_progreso([]), height=340)
        with gr.Column(scale=2):
            gr.Markdown("#### 📊 Diagnóstico por capítulo")
            diagnostico = gr.Markdown(reglas.resumen_por_capitulo([]))
    salidas = [encabezado, *radios, quiz, resultado]
    con_ia.click(_con_tema(quiz_gemini), inputs=[tema], outputs=salidas)
    sin_ia.click(_con_tema(quiz_banco), inputs=[tema], outputs=salidas)
    calificar.click(calificar_quiz, inputs=[quiz, historial, *radios],
                    outputs=[resultado, progreso, diagnostico, historial])


def pestana_comparar():
    gr.Markdown("Tabla fija de **32 categorías** de servicios equivalentes en Google Cloud, AWS y Azure. "
                "**100% reglas fijas — no usa IA ni gasta cuota.** Nombres vigentes a diciembre de 2026.")
    with gr.Row():
        with gr.Column(scale=1):
            capitulo = gr.Dropdown(reglas.OPCIONES_CAPITULO, value=reglas.OPCIONES_CAPITULO[0],
                                   label="Filtrar por capítulo")
            caso_uso = gr.Dropdown(reglas.OPCIONES_CASOS_USO, value=reglas.OPCIONES_CASOS_USO[0],
                                   label="🧭 Recomendador por caso de uso (sin IA)")
        with gr.Column(scale=1):
            busqueda = gr.Textbox(label="Buscar un servicio", placeholder="Por ejemplo: Lambda, BigQuery, Blob")
            buscar = gr.Button("🔍 Buscar equivalentes", variant="primary")
            botones_ejemplo("Búsquedas de ejemplo", BUSQUEDAS_EJEMPLO, busqueda)
    mensaje = gr.Markdown()
    tabla = gr.Markdown(reglas.a_markdown(reglas.tabla_equivalentes()))
    capitulo.change(comparar_capitulo, inputs=[capitulo], outputs=[mensaje, tabla])
    caso_uso.change(comparar_caso_uso, inputs=[caso_uso], outputs=[mensaje, tabla])
    buscar.click(comparar_busqueda, inputs=[busqueda], outputs=[mensaje, tabla])
    busqueda.submit(comparar_busqueda, inputs=[busqueda], outputs=[mensaje, tabla])


def pestana_preguntar(estado):
    contexto = gr.Markdown(contexto_actual(None))
    chat = gr.Chatbot(label="Conversación con el tutor", height=420)
    with gr.Row():
        mensaje = gr.Textbox(show_label=False, scale=5, placeholder="Escriba su pregunta y presione Enter…")
        enviar = gr.Button("Enviar", variant="primary", scale=1)
        limpiar = gr.Button("🔄 Nueva conversación", variant="secondary", scale=1)
    contador = gr.Markdown(f"Preguntas usadas: 0 de {LIMITE_CHAT}.")
    botones_ejemplo("Preguntas de ejemplo", PREGUNTAS_EJEMPLO, mensaje)
    estado.change(_al_cambiar_estado, inputs=[estado], outputs=[contexto, chat, contador])
    enviar.click(conversar, inputs=[mensaje, estado], outputs=[chat, mensaje, estado, contador])
    mensaje.submit(conversar, inputs=[mensaje, estado], outputs=[chat, mensaje, estado, contador])
    limpiar.click(reiniciar_chat, inputs=[estado], outputs=[chat, mensaje, estado, contador])
