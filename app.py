"""
Tutor de la nube: app web para estudiar el curso Computación en la Nube con ayuda de Gemini.

Pestañas: Inicio, Explicar, Quiz, Comparar y Preguntar.
Los servicios están en tutor.py; el temario, en temario.py; las reglas fijas, en reglas.py;
los dibujos, en dibujo.py.
"""
import os
import gradio as gr

import dibujo
import gemini_cliente as gc
import tutor
from temario import CAPITULOS, TEMAS

INICIO = """## ¿Qué hace esta app?
| Pestaña | Para qué sirve | ¿Usa Gemini? |
|---|---|---|
| 📖 **Explicar** | Ideas clave, diagrama y tabla de cada tema; con un clic, la explicación completa. | Solo al hacer clic en «Explicar con Gemini» |
| 📝 **Quiz** | 5 preguntas por tema, calificadas por la app, con la explicación de cada respuesta. | Solo en «Crear quiz con Gemini» |
| 🔀 **Comparar** | Servicios equivalentes en Google Cloud, AWS y Azure, con buscador. | No |
| 💬 **Preguntar** | Conversa con el tutor sobre el tema elegido: hasta 10 preguntas por tema. | Sí |

El temario tiene los 4 capítulos del libro del curso y 20 temas."""


def estado_cuota():
    return f"**Cuota de hoy:** quedan {gc.consultas_restantes()} de {gc.LIMITE_DIARIO} consultas."


def probar_conexion():
    """Hace una consulta corta a Gemini para verificar la clave y el modelo."""
    try:
        r = gc.preguntar("Responde en una sola frase: ¿qué es la computación en la nube?")
        return "✅ Conexión correcta. Gemini respondió:\n" + r.text, estado_cuota()
    except Exception as e:
        return f"❌ No fue posible conectar con Gemini: {e}", estado_cuota()


with gr.Blocks(title="Tutor de la nube") as demo:
    gr.Markdown("# 🎓 Tutor de la nube\n"
                "Computación en la Nube · Facultad de Estadística, Universidad Santo Tomás")
    tema_actual = gr.State(None)       # tema explicado más reciente de esta persona (lo usa el chat)

    with gr.Tabs():
        with gr.Tab("Inicio"):
            gr.Markdown(INICIO)
            gr.Image(dibujo.mapa_temario(CAPITULOS, TEMAS), label="Temario del curso", show_label=True)
            cuota = gr.Markdown(estado_cuota())
            boton_prueba = gr.Button("Probar conexión con Gemini", variant="primary")
            salida_prueba = gr.Textbox(label="Resultado de la prueba", lines=3)
            boton_prueba.click(probar_conexion, outputs=[salida_prueba, cuota])
        with gr.Tab("📖 Explicar"):
            tutor.pestana_explicar(tema_actual)
        with gr.Tab("📝 Quiz"):
            tutor.pestana_quiz()
        with gr.Tab("🔀 Comparar"):
            tutor.pestana_comparar()
        with gr.Tab("💬 Preguntar"):
            tutor.pestana_preguntar(tema_actual)

    gr.Markdown("⚠️ No escriba claves, contraseñas ni datos personales: en la capa gratuita de Gemini, "
                "Google puede usar las consultas para mejorar sus productos.")
    demo.load(estado_cuota, outputs=cuota)      # actualiza la cuota al abrir la página


if __name__ == "__main__":
    # Render asigna el puerto en la variable PORT; en el computador se usa 7860.
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", "7860")))
