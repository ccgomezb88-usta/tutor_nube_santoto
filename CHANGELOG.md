# Changelog

Todos los cambios relevantes de **Tutor de la Nube — USTA** se documentan en este archivo.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y este proyecto adopta [Versionamiento Semántico (SemVer)](https://semver.org/lang/es/).

---

## [2.1.2] — 2026-12-04

### Agregado
- **Registro de actividad reciente en Observabilidad (`gemini_cliente.py` + `app.py`):** mini-tabla en vivo dentro de `🏠 Inicio` con los últimos 8 eventos (hora UTC, operación, origen `Gemini API` vs. `⚡ Caché`, latencia en ms y estado), sin almacenar datos personales.

### Corregido
- **Solapamiento de etiquetas (`tutor.py`):** ocultada la etiqueta flotante de Gradio (`show_label=False`) en los diagramas y en el gráfico de progreso de `📝 Quiz` para evitar que tape el título de Matplotlib.
- **Legibilidad de tablas (`app.py` + `tutor.py`):** ajuste de proporciones y CSS (`.usta-table-wrap`) para evitar que los encabezados y celdas de las tablas multinube y de diagnóstico por capítulo se partan a mitad de palabra.

---

## [2.1.1] — 2026-12-04

### Corregido
- **Modo oscuro (`app.py`):** corregido el contraste del pie de página de privacidad (`.usta-footer`), las tarjetas de módulos (`.usta-card`) y los KPIs de observabilidad (`.usta-kpi`) cuando el navegador/Gradio usa tema oscuro (`.dark`), aplicando fondo institucional Azul Noche (`#0B1B34`) con texto claro de alto contraste y acento dorado (`#EDBE4A`).

---

## [2.1.0] — 2026-12-04

### Agregado
- **Nueva pestaña `🧭 Asesor Cloud` (Test interactivo de 10 preguntas)** en `reglas.py`, `tutor.py` y `app.py`:
  - Cuestionario de 10 preguntas guiadas alineadas a los 4 capítulos del curso (tipo de solución, despliegue, disponibilidad, presupuesto, administración de servidores, patrón de tráfico, datos, ingesta/streaming/IoT, IA/ML/RAG y operación/CI-CD).
  - Motor determinista `evaluar_asesor_cloud()` (0 cuota de Gemini) que recomienda modelo de servicio, especificaciones orientativas, perfil cualitativo de costo, tabla personalizada en Google Cloud / AWS / Azure (desde `temario.EQUIVALENTES`) y **diagrama de arquitectura USTA generado automáticamente**.
  - 3 perfiles rápidos de ejemplo precargables (*App Web IA/RAG*, *Pipeline Analítico + ML*, *Plataforma IoT Tiempo Real*).
  - Botón opcional **«✨ Ampliar con consejos de Gemini»** (1 consulta con caché en memoria) que genera plan de arranque en 4 pasos, dimensionamiento orientativo y riesgos a evitar.
  - Descarga de la especificación completa en Markdown (**`📥 Descargar guía (.md)`**).

### Corregido
- **Logs limpios (`dibujo.py`):** reemplazado `fontweight="medium"` por `fontweight="normal"` para eliminar el aviso de fuente `DejaVu Sans` en el contenedor `python:3.11-slim`.

---

## [2.0.0] — 2026-12-02

### Agregado
- **Identidad visual oficial USTA / SANTOTO** aplicada a toda la interfaz (`app.py`) y los gráficos (`dibujo.py`), siguiendo el *Manual de Identidad Visual de la Universidad Santo Tomás* (paleta `#031530`, `#102B52`, `#1C457C`, `#1E4F8E`, `#00A0D5`, `#EDBE4A`, `#DE9044`, `#C73A3A`, tipografía Helvetica y escudo oficial en `assets/escudo_usta.png`).
- **Créditos del equipo de Maestría en Ciencia de Datos** en el banner institucional (Paso 28 — Auto-Deploy): Karol Nathaly Romero González, Daniela Suárez Miranda, Diana Dorado y Christian Camilo Gómez Bautista.
- **Panel de observabilidad en vivo** en la pestaña `Inicio` (`gemini_cliente.py` + `app.py`): barra de cuota disponible, latencia promedio y última latencia (ms), hits y tasa de caché, modelo activo y hora de arranque del contenedor.
- **Caché en memoria acotada (LRU)** en `gemini_cliente.py` para explicaciones por `(tema, nivel)` con opción explícita de regeneración (`ignorar_cache`), reduciendo latencia a `<5 ms` y ahorrando cuota gratuita.
- **Tercer nivel de explicación** en `📖 Explicar`: *Ciencia de Datos / MLOps* además de *Básico* y *Con más detalle*.
- **Descarga de ficha de estudio en Markdown (`.md`)** en `📖 Explicar` (`reglas.generar_ficha_markdown` + `gr.DownloadButton`).
- **Diagnóstico estadístico por capítulo** en `📝 Quiz` (`reglas.resumen_por_capitulo`) y **línea de promedio acumulado** en el gráfico de progreso (`dibujo.grafico_progreso`).
- **Recomendador interactivo por caso de uso de Ciencia de Datos / Nube** en `🔀 Comparar` (`reglas.CASOS_USO`, 100% reglas fijas sin consumir cuota).
- **Botón «Nueva conversación»** en `💬 Preguntar` (`tutor.reiniciar_chat`) y botones de ejemplo en fila horizontal tipo *chips*.
- **Healthcheck sin dependencias extra** y etiquetas OCI en `Dockerfile`, además de archivo `VERSION` (`2.0.0`) y `CHANGELOG.md`.

### Cambiado
- Instrucciones de sistema en `tutor.py` actualizadas de pregrado a **Maestría en Ciencia de Datos (USTA)**.
- `app.py` adaptado a la firma nativa de **Gradio 6** (`theme` y `css` pasados a `demo.launch()`).
- Diagramas de Matplotlib en `dibujo.py` rediseñados con fondo `#F8FAFC`, sombras suaves, flechas en gris pizarra y línea dorada institucional.

### Corregido
- **Seguridad (`reglas.py`):** corregido el patrón de redacción en `ocultar_datos()` para ocultar también las claves nuevas de Google AI Studio que comienzan por `AQ.` (en v1.0.0 solo cubría `AIza...`, `hf_...`, `ghp_...` y `sk-...`).
- **Cuota justa (`gemini_cliente.py`):** la cuota diaria ahora solo se descuenta cuando Gemini responde con éxito; los errores transitorios (`429`, `500`, `503`) ya no descuentan consultas.
- **Gestión de disco (`dibujo.py`):** implementada limpieza rotativa de PNG temporales (máximo 40 archivos en `/tmp/tutor_nube_imgs`) para evitar acumulación en contenedores livianos de Render Free.

---

## [1.0.0] — 2026-12-02

### Agregado
- Implementación base del **Laboratorio 3 (Manual 07 — Tutor de la nube)** generada desde `Laboratorio_Tutor_Nube.ipynb`:
  - 7 módulos Python: `app.py`, `tutor.py`, `gemini_cliente.py`, `esquemas.py`, `temario.py`, `reglas.py`, `dibujo.py`.
  - 3 archivos de contenedor: `requirements.txt`, `Dockerfile`, `.dockerignore`.
  - Temario fijo con 4 capítulos, 20 temas, 32 categorías de servicios equivalentes en GCP/AWS/Azure y banco de 40 preguntas.
  - Primer despliegue público en **Render (plan Free)** conectado a GitHub con variable de entorno `GEMINI_API_KEY`.
