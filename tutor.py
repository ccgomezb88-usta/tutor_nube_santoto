"""
Servicios del Tutor de la nube y sus pestañas.

- Explicar:  ideas clave y diagrama base sin IA; con un clic, Gemini explica el tema paso a paso.
- Quiz:      5 preguntas de Gemini o del banco fijo; la app califica con reglas fijas.
- Comparar:  tabla de equivalentes GCP / AWS / Azure y buscador (sin IA).
- Preguntar: chat sobre el tema elegido, con un máximo de preguntas por tema.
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
    "Escribe en español, con frases cortas y en un tono respetuoso que trate al estudiante de usted. "
    "El público son estudiantes de pregrado con bases de programación pero sin experiencia en infraestructura. "
    "Usa Google Cloud como plataforma principal y menciona AWS y Azure cuando ayude a comparar. "
    "Usa solo nombres oficiales y vigentes de los servicios; si no estás seguro de un nombre o de un dato "
    "actual, dilo. No inventes precios ni cifras. Vertex AI ahora se llama Gemini Enterprise Agent Platform."
)

INSTRUCCIONES_EXPLICAR = (
    "Eres el tutor del curso universitario Computación en la Nube. Explica el tema que se indica, "
    "apoyándote en las ideas clave del temario. " + REGLAS_COMUNES +
    " El diagrama debe tener de 3 a 6 componentes con nombres cortos (máximo 4 palabras) y flechas solo "
    "entre esos componentes, usando sus nombres exactos."
)

INSTRUCCIONES_QUIZ = (
    "Eres el tutor del curso Computación en la Nube. Escribe exactamente 5 preguntas de selección múltiple "
    "sobre el tema indicado, con 4 opciones distintas cada una y una sola correcta. Las opciones incorrectas "
    "deben ser creíbles. Incluye al menos una pregunta de aplicación (un caso corto). " + REGLAS_COMUNES
)

INSTRUCCIONES_CHAT = (
    "Eres el tutor del curso Computación en la Nube. Responde la pregunta en máximo 150 palabras. "
    "Si la pregunta no tiene que ver con la nube, los datos o el curso, dilo con amabilidad y vuelve al tema. "
    "Termina con una pregunta corta que invite a pensar. " + REGLAS_COMUNES
)

PREGUNTAS_EJEMPLO = {
    "¿IaaS o PaaS?": "¿Cuál es la diferencia entre IaaS y PaaS? Deme un ejemplo de cada uno en Google Cloud.",
    "¿Cloud Run o GKE?": "¿Cuándo conviene Cloud Run y cuándo conviene GKE?",
    "¿Región o zona?": "¿Qué diferencia hay entre una región y una zona, y por qué importa?",
}
BUSQUEDAS_EJEMPLO = {"Lambda": "Lambda", "BigQuery": "BigQuery", "Blob Storage": "Blob Storage"}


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


# ---------- Explicar ----------

def ver_tema(etiqueta):
    """Muestra al instante las ideas clave, el diagrama base y la tabla del tema (no usa IA)."""
    tema_id = reglas.id_tema(etiqueta)
    return (reglas.ideas_clave(tema_id), _diagrama_base(tema_id), _tabla_tema(tema_id))


def explicar(etiqueta, nivel, estado):
    """Pide a Gemini la explicación del tema; si falla, deja las ideas clave y el diagrama base."""
    try:
        tema_id = reglas.id_tema(etiqueta)
    except ValueError as e:
        return f"✍️ {e}", gr.skip(), gr.skip(), estado
    tabla = _tabla_tema(tema_id)
    detalle = ("Explica con más detalle técnico y un ejemplo con comandos o servicios concretos."
               if nivel == "Con más detalle" else "Explica en nivel básico, sin tecnicismos innecesarios.")
    try:
        r = gc.preguntar(_contexto_tema(tema_id) + "\n" + detalle, esquema=Explicacion,
                         instrucciones=INSTRUCCIONES_EXPLICAR)
        e = r.parsed.model_dump() if r.parsed else json.loads(r.text)
    except Exception as error:
        aviso = (f"⚠️ No fue posible consultar a Gemini: {error}\n\n"
                 "Mientras tanto, estas son las ideas clave escritas en el temario (no usan IA):\n\n")
        return aviso + reglas.ideas_clave(tema_id), _diagrama_base(tema_id), tabla, estado

    limpio = reglas.limpiar_diagrama(e.get("componentes", []), e.get("conexiones", []))
    if limpio:
        funciones = {c["nombre"].strip(): c.get("funcion", "") for c in e.get("componentes", [])}
        imagen = dibujo.diagrama_tema(reglas.etiqueta_tema(tema_id), limpio[0], limpio[1], funciones)
        nota_diagrama = "Diagrama propuesto por Gemini y revisado por la app."
    else:
        imagen = _diagrama_base(tema_id)
        nota_diagrama = "Gemini no propuso un diagrama válido; se muestra el diagrama base del temario."

    pasos = "\n".join(f"{i}. {p}" for i, p in enumerate(e.get("pasos", []), start=1))
    texto = (f"### {reglas.etiqueta_tema(tema_id)}\n"
             f"**Idea central.** {e.get('idea_central', '')}\n\n"
             f"**Analogía.** {e.get('analogia', '')}\n\n"
             f"**Paso a paso.**\n{pasos}\n\n"
             f"**Ejemplo en ciencia de datos.** {e.get('ejemplo_datos', '')}\n\n"
             f"**Error frecuente.** {e.get('error_frecuente', '')}\n\n"
             f"**Pregunta para pensar.** {e.get('pregunta_para_pensar', '')}\n\n"
             f"_{nota_diagrama} La tabla de equivalentes es fija y no la escribe Gemini._")
    return texto, imagen, tabla, _nuevo_estado(tema_id, e.get("idea_central", ""))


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
    """Califica con reglas fijas, explica cada respuesta y actualiza el gráfico de progreso."""
    if not quiz:
        return "Primero cree un quiz con uno de los dos botones.", gr.skip(), historial
    puntaje, revision = reglas.calificar(quiz, [r1, r2, r3, r4, r5])
    tema = quiz[0].get("tema", "")
    historial = historial + [{"tema": tema or f"quiz {len(historial) + 1}", "puntaje": puntaje}]
    mensaje = ("¡Muy bien!" if puntaje >= 4 else "Vamos bien; repase las que fallaron."
               if puntaje == 3 else "Conviene repasar el tema en la pestaña Explicar y volver a intentarlo.")
    texto = f"### Puntaje: {puntaje} de {len(quiz)}\n{mensaje}\n\n{revision}"
    return texto, dibujo.grafico_progreso(historial), historial


def _con_tema(funcion):
    """Marca cada pregunta con el número del tema, para el gráfico de progreso."""
    def envoltura(etiqueta):
        salida = funcion(etiqueta)
        tema_id = reglas.id_tema(etiqueta)
        for p in salida[6]:
            p["tema"] = tema_id
        return salida
    return envoltura


# ---------- Comparar ----------

def comparar_capitulo(opcion):
    return reglas.a_markdown(reglas.tabla_capitulo(opcion))


def comparar_busqueda(texto):
    mensaje, tabla = reglas.buscar_servicio(texto)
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
                f"⛔ Se usaron las {LIMITE_CHAT} preguntas de este tema. Explique otro tema para seguir.")

    mensaje, ocultos = reglas.ocultar_datos(mensaje)
    contexto = _contexto_tema(estado["tema"]) if estado["tema"] else "Tema: el curso en general."
    # La conversación se envía completa: Gemini no recuerda nada entre una consulta y otra
    conversacion = [types.Content(role="model" if m["role"] == "assistant" else "user",
                                  parts=[types.Part(text=m["content"])]) for m in historial]
    conversacion.append(types.Content(role="user", parts=[types.Part(text=mensaje)]))
    aviso = ("" if not ocultos else " 🔒 Se ocultó 1 dato personal antes de enviar la pregunta." if ocultos == 1
             else f" 🔒 Se ocultaron {ocultos} datos personales antes de enviar la pregunta.")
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


def contexto_actual(estado):
    """Texto que dice sobre qué tema se está conversando."""
    if not estado or not estado["tema"]:
        return (f"Conversando sobre **el curso en general**. Para hablar de un tema, explíquelo primero "
                f"en la pestaña 📖 Explicar. Máximo {LIMITE_CHAT} preguntas.")
    return f"Conversando sobre **{reglas.etiqueta_tema(estado['tema'])}**. Máximo {LIMITE_CHAT} preguntas."


def _al_cambiar_estado(estado):
    """Actualiza el contexto, la conversación y el contador cuando se explica un tema nuevo."""
    if not estado:
        return contexto_actual(None), [], ""
    usadas = sum(1 for m in estado["historial"] if m["role"] == "user")
    return contexto_actual(estado), estado["historial"], f"Preguntas usadas: {usadas} de {LIMITE_CHAT}."


# ---------- Pestañas ----------

def botones_ejemplo(titulo, ejemplos, caja):
    """Un botón por ejemplo; al hacer clic, el navegador llena la caja sin pasar por el servidor."""
    gr.Markdown(f"**{titulo}** (clic para llenar la caja)")
    for etiqueta, texto in ejemplos.items():
        gr.Button(etiqueta, size="sm").click(None, None, caja, js=f"() => {json.dumps(texto)}")


def pestana_explicar(estado):
    gr.Markdown("Elija un tema: las ideas clave, el diagrama y la tabla aparecen al instante y **sin usar IA**. "
                "Con «Explicar con Gemini» se obtiene la explicación completa (1 consulta).")
    with gr.Row():
        with gr.Column(scale=1):
            tema = gr.Dropdown(reglas.ETIQUETAS, value=reglas.ETIQUETAS[0], label="Tema del curso")
            nivel = gr.Radio(["Básico", "Con más detalle"], value="Básico", label="Nivel de la explicación")
            boton = gr.Button("Explicar con Gemini", variant="primary")
            texto = gr.Markdown(reglas.ideas_clave("1.1"))
        with gr.Column(scale=2):
            imagen = gr.Image(label="Diagrama del tema", value=_diagrama_base("1.1"))
            gr.Markdown("**Equivalentes en Google Cloud, AWS y Azure** (tabla fija, no la escribe Gemini)")
            tabla = gr.Markdown(_tabla_tema("1.1"))
    tema.change(ver_tema, inputs=[tema], outputs=[texto, imagen, tabla])
    boton.click(explicar, inputs=[tema, nivel, estado], outputs=[texto, imagen, tabla, estado])


def pestana_quiz():
    gr.Markdown("Elija un tema y cree un quiz de 5 preguntas. La app califica con reglas fijas "
                "(sin IA) y explica cada respuesta.")
    quiz = gr.State([])
    historial = gr.State([])
    with gr.Row():
        tema = gr.Dropdown(reglas.ETIQUETAS, value=reglas.ETIQUETAS[0], label="Tema del quiz", scale=2)
        con_ia = gr.Button("Crear quiz con Gemini", variant="primary", scale=1)
        sin_ia = gr.Button("Practicar sin IA (banco fijo)", scale=1)
    encabezado = gr.Markdown("Todavía no hay un quiz. Use uno de los dos botones.")
    radios = [gr.Radio(choices=[], label=f"Pregunta {n}", visible=False) for n in range(1, 6)]
    calificar = gr.Button("Calificar", variant="primary")
    resultado = gr.Markdown()
    progreso = gr.Image(label="Progreso de esta sesión", value=dibujo.grafico_progreso([]), height=320)
    salidas = [encabezado, *radios, quiz, resultado]
    con_ia.click(_con_tema(quiz_gemini), inputs=[tema], outputs=salidas)
    sin_ia.click(_con_tema(quiz_banco), inputs=[tema], outputs=salidas)
    calificar.click(calificar_quiz, inputs=[quiz, historial, *radios], outputs=[resultado, progreso, historial])


def pestana_comparar():
    gr.Markdown("Tabla fija de servicios equivalentes en las tres nubes principales. **No usa IA ni cuota.** "
                "Nombres vigentes a diciembre de 2026; conviene confirmarlos en la documentación oficial.")
    with gr.Row():
        capitulo = gr.Dropdown(reglas.OPCIONES_CAPITULO, value=reglas.OPCIONES_CAPITULO[0],
                               label="Filtrar por capítulo", scale=1)
        with gr.Column(scale=1):
            busqueda = gr.Textbox(label="Buscar un servicio", placeholder="Por ejemplo: Lambda, BigQuery, Blob")
            buscar = gr.Button("Buscar equivalentes", variant="primary")
            botones_ejemplo("Búsquedas de ejemplo", BUSQUEDAS_EJEMPLO, busqueda)
    mensaje = gr.Markdown()
    tabla = gr.Markdown(reglas.a_markdown(reglas.tabla_equivalentes()))
    capitulo.change(comparar_capitulo, inputs=[capitulo], outputs=[tabla])
    buscar.click(comparar_busqueda, inputs=[busqueda], outputs=[mensaje, tabla])
    busqueda.submit(comparar_busqueda, inputs=[busqueda], outputs=[mensaje, tabla])


def pestana_preguntar(estado):
    contexto = gr.Markdown(contexto_actual(None))
    chat = gr.Chatbot(label="Conversación con el tutor", height=420)
    with gr.Row():
        mensaje = gr.Textbox(show_label=False, scale=4, placeholder="Escriba su pregunta y presione Enter")
        enviar = gr.Button("Enviar", scale=1)
    contador = gr.Markdown()
    botones_ejemplo("Preguntas de ejemplo", PREGUNTAS_EJEMPLO, mensaje)
    # Cada tema explicado empieza una conversación nueva (y cada respuesta actualiza la vista)
    estado.change(_al_cambiar_estado, inputs=[estado], outputs=[contexto, chat, contador])
    enviar.click(conversar, inputs=[mensaje, estado], outputs=[chat, mensaje, estado, contador])
    mensaje.submit(conversar, inputs=[mensaje, estado], outputs=[chat, mensaje, estado, contador])
