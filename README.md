# 🎓 Tutor de la Nube — Universidad Santo Tomás

Aplicación web educativa para el curso **Computación en la Nube** de la **Maestría en Ciencia de Datos** (Facultad de Estadística, Universidad Santo Tomás), empaquetada en un contenedor **Docker** y desplegada en **Render (plan Free)** con **Auto-Deploy** desde GitHub y soporte de **Gemini API (`gemini-3.5-flash-lite`)**.

- **URL pública en producción:** https://tutor-nube-santoto.onrender.com
- **Versión actual:** `v2.1.0` (ver [CHANGELOG.md](CHANGELOG.md))
- **Equipo:** Karol Nathaly Romero González · Daniela Suárez Miranda · Diana Dorado · Christian Camilo Gómez Bautista

---

## Arquitectura en la nube

```text
Google Colab (prototipo inicial)
        │
        ▼
GitHub (ccgomezb88-usta/tutor_nube_santoto · SemVer + Tags)
        │  Auto-Deploy en cada push a main
        ▼
Render PaaS (Plan Free · Docker · Virginia US East · HTTPS)
   ├── Contenedor Python 3.11-slim (usuario no-root appuser + HEALTHCHECK)
   ├── Reglas fijas locales (temario, tabla multinube, banco de quiz, privacidad, Matplotlib)
   └── Variable de entorno GEMINI_API_KEY ──► Google Gemini API (gemini-3.5-flash-lite)
```

---

## Módulos del proyecto

| Archivo | Rol en la arquitectura | ¿Usa IA? |
|---|---|---|
| `app.py` | Interfaz web Gradio 6, identidad visual oficial USTA, panel de observabilidad y puerto `PORT` para Render | No (orquesta pestañas) |
| `tutor.py` | Lógica de las 5 pestañas (`Explicar`, `Quiz`, `Comparar`, `Preguntar`, `Asesor Cloud`) e instrucciones de sistema | Sí (bajo demanda) |
| `gemini_cliente.py` | Único cliente de Gemini: lee `GEMINI_API_KEY`, cuota diaria justa, caché LRU en memoria, reintentos y telemetría de latencia | Sí |
| `esquemas.py` | Esquemas Pydantic (`Explicacion`, `Quiz`, `Componente`, `Conexion`) para salida JSON estructurada | Define contrato IA |
| `temario.py` | Base verificada escrita a mano: 4 capítulos, 20 temas, 32 categorías multinube y 40 preguntas | No |
| `reglas.py` | Reglas deterministas: privacidad (incluye claves `AQ.`), validación de diagramas/quiz, calificación, diagnóstico por capítulo, recomendador por caso de uso, **test Asesor Cloud de 10 preguntas** y exportación `.md` | No |
| `dibujo.py` | Renderizado Matplotlib con paleta oficial USTA, limpieza rotativa de temporales y promedio acumulado | No |
| `assets/escudo_usta.png` | Escudo oficial de la Universidad Santo Tomás | No |
| `requirements.txt` | Dependencias fijadas con `==` para reproducibilidad | Contenedor |
| `Dockerfile` | Receta multi-capa sobre `python:3.11-slim`, usuario sin privilegios `appuser` y `HEALTHCHECK` | Contenedor |
| `.dockerignore` | Excluye `.git`, `.env`, caches y notebooks de la imagen Docker | Contenedor |

---

## Seguridad y variables de entorno

- **Nunca** se almacenan claves en el repositorio ni en la imagen Docker (`.gitignore` y `.dockerignore` bloquean `.env`).
- En producción (Render), se configura exclusivamente la variable de entorno:
  - `GEMINI_API_KEY`: clave de Google AI Studio (nivel gratuito).
  - Variables opcionales: `GEMINI_MODELO` (por defecto `gemini-3.5-flash-lite`), `LIMITE_DIARIO` (por defecto `50`), `MAX_CACHE` (por defecto `60`).
- La pestaña **Preguntar** aplica `reglas.ocultar_datos()` antes de enviar cualquier texto a Gemini, redactando correos, números largos y claves API (incluyendo `AQ.`, `AIza`, `hf_`, `ghp_` y `sk-`).

---

## Ejecución local

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export GEMINI_API_KEY="tu_clave_aqui"
python app.py
```

La aplicación quedará disponible en `http://localhost:7860`.

---

## Versionamiento

Este repositorio utiliza **Versionamiento Semántico (`MAJOR.MINOR.PATCH`)**, etiquetas anotadas de Git (`v1.0.0`, `v2.0.0`, `v2.1.0`) y commits convencionales (`feat:`, `fix:`, `style:`, `docs:`, `chore:`). Consulta el historial completo en [CHANGELOG.md](CHANGELOG.md).
