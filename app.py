"""
Tutor de la nube (v2.0.0) — Universidad Santo Tomás · Maestría en Ciencia de Datos.

Aplicación web con Gradio 6, Docker y Render (plan Free) alineada al Manual de Identidad Visual USTA.
Pestañas: Inicio (con panel de observabilidad), Explicar, Quiz, Comparar y Preguntar.
"""
import base64
import os
import gradio as gr

import dibujo
import gemini_cliente as gc
import tutor
from temario import CAPITULOS, TEMAS

APP_VERSION = "2.1.2"
EQUIPO = (
    "Karol Nathaly Romero González · Daniela Suárez Miranda · "
    "Diana Dorado · Christian Camilo Gómez Bautista"
)


def _cargar_escudo_base64():
    """Carga el escudo oficial USTA como Data URI para evitar problemas de rutas en contenedores."""
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "escudo_usta.png")
    if not os.path.exists(ruta):
        return ""
    with open(ruta, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _construir_hero_html():
    escudo_uri = _cargar_escudo_base64()
    logo_html = (
        f'<div class="usta-logo-box"><img src="{escudo_uri}" alt="Escudo Universidad Santo Tomás" /></div>'
        if escudo_uri else ""
    )
    return f"""
    <div class="usta-hero">
      <div class="usta-hero-stripes"></div>
      <div class="usta-hero-content">
        {logo_html}
        <div class="usta-hero-text">
          <div class="usta-badges">
            <span class="usta-badge usta-badge-gold">v{APP_VERSION}</span>
            <span class="usta-badge">Maestría en Ciencia de Datos</span>
            <span class="usta-badge">Render Free · Docker</span>
          </div>
          <h1>Tutor de la Nube</h1>
          <p class="usta-subtitle">
            Computación en la Nube · Universidad Santo Tomás · Facultad de Estadística
          </p>
          <p class="usta-team">
            <strong>Equipo:</strong> {EQUIPO}
          </p>
        </div>
      </div>
      <div class="usta-gold-bar"></div>
    </div>
    """


TARJETAS_INICIO = """
<div class="usta-cards-grid">
  <div class="usta-card">
    <div class="usta-card-top">
      <span class="usta-card-icon">📖</span>
      <span class="usta-pill pill-hybrid">Reglas + Gemini</span>
    </div>
    <h3>Explicar</h3>
    <p>Ideas clave, diagrama base y tabla multinube al instante. Con Gemini genera explicación en 3 niveles (incl. MLOps), caché y descarga en <code>.md</code>.</p>
  </div>
  <div class="usta-card">
    <div class="usta-card-top">
      <span class="usta-card-icon">📝</span>
      <span class="usta-pill pill-hybrid">Banco fijo o Gemini</span>
    </div>
    <h3>Quiz</h3>
    <p>5 preguntas validadas y calificadas con reglas fijas, retroalimentación inmediata, gráfico con promedio acumulado y diagnóstico por capítulo.</p>
  </div>
  <div class="usta-card">
    <div class="usta-card-top">
      <span class="usta-card-icon">🔀</span>
      <span class="usta-pill pill-rules">100% Reglas fijas</span>
    </div>
    <h3>Comparar</h3>
    <p>32 categorías en Google Cloud, AWS y Azure con filtro por capítulo, buscador y recomendador por escenarios reales de Ciencia de Datos.</p>
  </div>
  <div class="usta-card">
    <div class="usta-card-top">
      <span class="usta-card-icon">💬</span>
      <span class="usta-pill pill-ai">Gemini + Privacidad</span>
    </div>
    <h3>Preguntar</h3>
    <p>Chat con el tutor sobre el tema actual (máx. 10 preguntas por conversación) y redacción automática de correos, teléfonos y claves (incl. <code>AQ.</code>).</p>
  </div>
  <div class="usta-card">
    <div class="usta-card-top">
      <span class="usta-card-icon">🧭</span>
      <span class="usta-pill pill-hybrid">Test 10 preguntas</span>
    </div>
    <h3>Asesor Cloud</h3>
    <p>Diagnóstico interactivo de 10 preguntas que orienta qué servicio y especificaciones requiere tu proyecto con diagrama USTA, tabla multinube y guía <code>.md</code>.</p>
  </div>
</div>
"""

CSS_USTA = """
:root {
  --usta-navy-deep: #031530;
  --usta-navy: #102B52;
  --usta-blue: #1C457C;
  --usta-blue-mid: #1E4F8E;
  --usta-cyan: #00A0D5;
  --usta-gold: #EDBE4A;
  --usta-orange: #DE9044;
  --usta-red: #C73A3A;
  --usta-slate: #73818D;
  --usta-bg: #F4F7FB;
}

.gradio-container {
  font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif !important;
  max-width: 1280px !important;
  margin: 0 auto !important;
}

/* Banner institucional USTA inspirado en el Manual de Identidad Visual */
.usta-hero {
  position: relative;
  overflow: hidden;
  border-radius: 14px;
  background: linear-gradient(125deg, #031530 0%, #102B52 52%, #1E4F8E 100%);
  color: #FFFFFF;
  box-shadow: 0 10px 28px rgba(16, 43, 82, 0.22);
  margin-bottom: 14px;
}

.usta-hero-stripes {
  position: absolute;
  inset: 0;
  background: repeating-linear-gradient(
    -45deg,
    transparent 0px,
    transparent 26px,
    rgba(237, 190, 74, 0.08) 26px,
    rgba(237, 190, 74, 0.08) 28px
  );
  pointer-events: none;
}

.usta-hero-content {
  position: relative;
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 20px 26px 18px 26px;
  flex-wrap: wrap;
}

.usta-logo-box {
  background: #FFFFFF;
  border-radius: 50%;
  padding: 7px;
  width: 84px;
  height: 84px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.28);
  border: 2px solid #EDBE4A;
  flex-shrink: 0;
}

.usta-logo-box img {
  width: 70px;
  height: 70px;
  object-fit: contain;
  display: block;
}

.usta-hero-text {
  flex: 1;
  min-width: 260px;
}

.usta-hero-text h1 {
  margin: 4px 0 4px 0 !important;
  font-size: 1.85rem !important;
  font-weight: 700 !important;
  color: #FFFFFF !important;
  letter-spacing: -0.01em;
}

.usta-subtitle {
  margin: 0 0 6px 0 !important;
  font-size: 0.98rem !important;
  color: #DCE8F8 !important;
}

.usta-team {
  margin: 0 !important;
  font-size: 0.85rem !important;
  color: #F2CC4D !important;
}

.usta-team strong {
  color: #FFFFFF !important;
}

.usta-badges {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 4px;
}

.usta-badge {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.14);
  color: #FFFFFF;
  border: 1px solid rgba(255, 255, 255, 0.24);
}

.usta-badge-gold {
  background: #EDBE4A;
  color: #031530;
  border-color: #EDBE4A;
}

.usta-gold-bar {
  height: 5px;
  background: linear-gradient(90deg, #EDBE4A 0%, #DE9044 55%, #00A0D5 100%);
}

/* Tarjetas de módulos en Inicio */
.usta-cards-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 14px;
  margin: 8px 0 16px 0;
}

.usta-card {
  background: #FFFFFF;
  border: 1px solid #DCE4EE;
  border-top: 4px solid #1C457C;
  border-radius: 10px;
  padding: 14px 16px;
  box-shadow: 0 2px 8px rgba(16, 43, 82, 0.06);
}

.usta-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.usta-card-icon {
  font-size: 1.35rem;
}

.usta-card h3 {
  margin: 2px 0 6px 0 !important;
  font-size: 1.05rem !important;
  color: #102B52 !important;
  font-weight: 700 !important;
}

.usta-card p {
  margin: 0 !important;
  font-size: 0.87rem !important;
  line-height: 1.45;
  color: #334155 !important;
}

.usta-pill {
  font-size: 0.72rem;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
}

.pill-hybrid { background: #E6F0FA; color: #1C457C; }
.pill-rules  { background: #E3F6FC; color: #006E94; }
.pill-ai     { background: #FEF3DC; color: #9A5A0F; }

/* Panel de observabilidad */
.usta-obs-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
  gap: 12px;
  margin: 8px 0 12px 0;
}

.usta-kpi {
  background: #F8FAFC;
  border: 1px solid #DCE4EE;
  border-left: 4px solid #00A0D5;
  border-radius: 8px;
  padding: 10px 14px;
}

.usta-kpi-label {
  font-size: 0.74rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #64748B;
  font-weight: 700;
}

.usta-kpi-value {
  font-size: 1.25rem;
  font-weight: 700;
  color: #102B52;
  margin-top: 2px;
}

.usta-kpi-sub {
  font-size: 0.76rem;
  color: #475569;
  margin-top: 2px;
}

.usta-progress-track {
  width: 100%;
  height: 7px;
  background: #E2E8F0;
  border-radius: 999px;
  overflow: hidden;
  margin-top: 6px;
}

.usta-progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #1C457C, #00A0D5);
  border-radius: 999px;
}

/* Botones primarios y pestañas con Azul Institucional USTA */
button.primary {
  background: linear-gradient(180deg, #1E4F8E 0%, #1C457C 100%) !important;
  border-color: #102B52 !important;
  color: #FFFFFF !important;
  font-weight: 600 !important;
}

button.primary:hover {
  background: #102B52 !important;
}

.chip-row {
  gap: 8px !important;
  flex-wrap: wrap !important;
}

.usta-footer {
  margin-top: 14px;
  padding: 12px 16px;
  border-radius: 10px;
  background: #F8FAFC;
  border: 1px solid #DCE4EE;
  border-left: 4px solid #EDBE4A;
  font-size: 0.84rem;
  color: #1E293B !important;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.usta-footer span,
.usta-footer strong {
  color: #1E293B !important;
}

.usta-card code,
.usta-kpi-label,
.usta-kpi-value,
.usta-kpi-sub {
  color: #102B52 !important;
}

.usta-kpi-label {
  color: #475569 !important;
}

.usta-kpi-sub {
  color: #334155 !important;
}

.usta-card code {
  background: #EEF2F7;
  padding: 1px 5px;
  border-radius: 4px;
  color: #102B52 !important;
}

/* Soporte nativo para Modo Oscuro (Dark Mode en Gradio / macOS) */
.dark .usta-card {
  background: #0B1B34 !important;
  border-color: #1E3A5F !important;
  border-top-color: #00A0D5 !important;
}

.dark .usta-card h3 {
  color: #FFFFFF !important;
}

.dark .usta-card p {
  color: #CBD5E1 !important;
}

.dark .usta-card code {
  background: #162B4D !important;
  color: #F2CC4D !important;
}

.dark .usta-kpi {
  background: #0B1B34 !important;
  border-color: #1E3A5F !important;
}

.dark .usta-kpi-label {
  color: #94A3B8 !important;
}

.dark .usta-kpi-value {
  color: #FFFFFF !important;
}

.dark .usta-kpi-sub {
  color: #CBD5E1 !important;
}

.dark .usta-progress-track {
  background: #1E3A5F !important;
}

.dark .usta-footer {
  background: #0B1B34 !important;
  border-color: #1E3A5F !important;
  border-left-color: #EDBE4A !important;
  color: #E2E8F0 !important;
}

.dark .usta-footer span,
.dark .usta-footer strong {
  color: #E2E8F0 !important;
}

.dark .usta-footer strong {
  color: #F2CC4D !important;
}

.dark .pill-hybrid { background: #16335B; color: #93C5FD; }
.dark .pill-rules  { background: #0C3B4E; color: #7DD3FC; }
.dark .pill-ai     { background: #452B08; color: #FCD34D; }

/* Tablas limpias sin cortes a mitad de palabra */
.usta-table-wrap {
  overflow-x: auto;
}

.usta-table-wrap table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.86rem;
}

.usta-table-wrap th {
  white-space: nowrap !important;
  word-break: keep-all !important;
  overflow-wrap: normal !important;
  padding: 8px 10px !important;
}

.usta-table-wrap td {
  word-break: normal !important;
  overflow-wrap: break-word !important;
  hyphens: none !important;
  padding: 7px 10px !important;
}

/* Tabla de eventos de observabilidad */
.usta-events-box {
  margin-top: 8px;
  border-radius: 10px;
  border: 1px solid #DCE4EE;
  background: #F8FAFC;
  overflow-x: auto;
}

.usta-events-title {
  padding: 8px 14px;
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #102B52 !important;
  border-bottom: 1px solid #DCE4EE;
}

.usta-events-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.82rem;
}

.usta-events-table th {
  text-align: left;
  padding: 7px 12px;
  color: #475569 !important;
  border-bottom: 1px solid #E2E8F0;
  white-space: nowrap;
}

.usta-events-table td {
  padding: 7px 12px;
  color: #1E293B !important;
  border-bottom: 1px solid #EEF2F7;
  white-space: nowrap;
}

.dark .usta-events-box {
  background: #0B1B34 !important;
  border-color: #1E3A5F !important;
}

.dark .usta-events-title {
  color: #F2CC4D !important;
  border-bottom-color: #1E3A5F !important;
}

.dark .usta-events-table th {
  color: #94A3B8 !important;
  border-bottom-color: #1E3A5F !important;
}

.dark .usta-events-table td {
  color: #E2E8F0 !important;
  border-bottom-color: #152949 !important;
}
"""

TEMA_USTA = gr.themes.Soft(
    primary_hue="blue",
    secondary_hue="sky",
    neutral_hue="slate",
)


def panel_observabilidad_html():
    """Renderiza KPIs en vivo y el registro de eventos recientes (Observabilidad — Tema 4.5)."""
    m = gc.obtener_metricas()
    pct_disponible = round((m["restantes"] / m["limite_diario"]) * 100) if m["limite_diario"] else 0
    lat_str = f"{m['latencia_promedio_ms']} ms" if m["llamadas_exitosas"] else "—"
    ultima_str = f"Última: {m['ultima_latencia_ms']} ms" if m["ultima_latencia_ms"] is not None else "Sin llamadas aún"

    eventos = m.get("eventos") or []
    if eventos:
        filas_ev = "".join(
            f"<tr><td>{ev['hora']}</td><td>{ev['operacion']}</td><td>{ev['origen']}</td>"
            f"<td>{ev['latencia_ms']} ms</td><td>{ev['estado']}</td></tr>"
            for ev in eventos
        )
    else:
        filas_ev = (
            "<tr><td colspan='5' style='opacity:0.8;'>"
            "Aún no hay consultas registradas en este contenedor. Haga clic en «Probar conexión con Gemini» o use cualquier pestaña con IA."
            "</td></tr>"
        )

    return f"""
    <div class="usta-obs-grid">
      <div class="usta-kpi" style="border-left-color:#1C457C;">
        <div class="usta-kpi-label">Cuota diaria Gemini</div>
        <div class="usta-kpi-value">{m['restantes']} / {m['limite_diario']}</div>
        <div class="usta-progress-track">
          <div class="usta-progress-fill" style="width:{pct_disponible}%;"></div>
        </div>
        <div class="usta-kpi-sub">Usadas hoy: {m['usadas']} · Fallos: {m['llamadas_fallidas']}</div>
      </div>
      <div class="usta-kpi" style="border-left-color:#00A0D5;">
        <div class="usta-kpi-label">Latencia API promedio</div>
        <div class="usta-kpi-value">{lat_str}</div>
        <div class="usta-kpi-sub">{ultima_str}</div>
      </div>
      <div class="usta-kpi" style="border-left-color:#EDBE4A;">
        <div class="usta-kpi-label">Caché en memoria</div>
        <div class="usta-kpi-value">{m['aciertos_cache']} hits ({m['tasa_cache_pct']}%)</div>
        <div class="usta-kpi-sub">Entradas activas: {m['entradas_cache']} · 0 cuota</div>
      </div>
      <div class="usta-kpi" style="border-left-color:#102B52;">
        <div class="usta-kpi-label">Modelo &amp; Contenedor</div>
        <div class="usta-kpi-value" style="font-size:1.0rem;">{m['modelo']}</div>
        <div class="usta-kpi-sub">Inicio: {m['inicio_utc']}</div>
      </div>
    </div>
    <div class="usta-events-box">
      <div class="usta-events-title">Registro de actividad reciente (telemetría en memoria · sin datos personales)</div>
      <table class="usta-events-table">
        <thead>
          <tr><th>Hora</th><th>Operación</th><th>Origen</th><th>Latencia</th><th>Estado</th></tr>
        </thead>
        <tbody>{filas_ev}</tbody>
      </table>
    </div>
    """


def probar_conexion():
    """Hace una consulta corta a Gemini para verificar la clave y actualiza el panel de observabilidad."""
    try:
        r = gc.preguntar("Responde en una sola frase: ¿qué es la computación en la nube?",
                         etiqueta="Prueba conexión")
        lat = gc.obtener_metricas().get("ultima_latencia_ms")
        return f"✅ Conexión correcta ({lat} ms). Gemini respondió:\n" + r.text, panel_observabilidad_html()
    except Exception as e:
        return f"❌ No fue posible conectar con Gemini: {e}", panel_observabilidad_html()


with gr.Blocks(title="Tutor de la Nube · USTA") as demo:
    gr.HTML(_construir_hero_html())
    tema_actual = gr.State(None)       # tema explicado más reciente de esta persona (lo usa el chat)

    with gr.Tabs():
        with gr.Tab("🏠 Inicio"):
            gr.HTML(TARJETAS_INICIO)
            gr.Markdown("### 📡 Panel de observabilidad en vivo")
            obs_panel = gr.HTML(panel_observabilidad_html())
            with gr.Row():
                boton_prueba = gr.Button("🔌 Probar conexión con Gemini", variant="primary", scale=2)
                boton_refrescar = gr.Button("🔄 Actualizar métricas", variant="secondary", scale=1)
            salida_prueba = gr.Textbox(label="Resultado de la prueba de conectividad", lines=3)
            boton_prueba.click(probar_conexion, outputs=[salida_prueba, obs_panel])
            boton_refrescar.click(panel_observabilidad_html, outputs=[obs_panel])

            gr.Markdown("### 🗺️ Mapa del temario (4 capítulos · 20 temas)")
            gr.Image(dibujo.mapa_temario(CAPITULOS, TEMAS), label="Temario del curso", show_label=False)
        with gr.Tab("📖 Explicar"):
            tutor.pestana_explicar(tema_actual)
        with gr.Tab("📝 Quiz"):
            tutor.pestana_quiz()
        with gr.Tab("🔀 Comparar"):
            tutor.pestana_comparar()
        with gr.Tab("💬 Preguntar"):
            tutor.pestana_preguntar(tema_actual)
        with gr.Tab("🧭 Asesor Cloud"):
            tutor.pestana_asesor()

    gr.HTML(f"""
    <div class="usta-footer">
      <span>⚠️ <strong>Privacidad:</strong> no escriba claves, contraseñas ni datos personales. En la capa gratuita de Gemini, Google puede usar consultas para mejorar sus productos.</span>
      <span><strong>Tutor de la Nube v{APP_VERSION}</strong> · Universidad Santo Tomás · Maestría en Ciencia de Datos</span>
    </div>
    """)
    demo.load(panel_observabilidad_html, outputs=obs_panel)


if __name__ == "__main__":
    # Render asigna el puerto en la variable PORT; en local se usa 7860.
    # En Gradio 6, theme y css se pasan a demo.launch().
    demo.launch(
        server_name="0.0.0.0",
        server_port=int(os.environ.get("PORT", "7860")),
        theme=TEMA_USTA,
        css=CSS_USTA,
    )
