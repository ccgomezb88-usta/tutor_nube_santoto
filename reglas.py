"""
Reglas fijas del Tutor de la nube: no usan IA, no gastan cuota y siempre dan el mismo resultado.

- ocultar_datos: tapa correos, números largos y claves antes de enviar un texto a Gemini.
- etiqueta_tema / id_tema: convierten entre "2.3" y "2.3 · Almacenamiento en la nube".
- tabla_equivalentes, tabla_capitulo, buscar_servicio: tabla de servicios GCP / AWS / Azure.
- diagrama_base, limpiar_diagrama: comprueban el diagrama que propone Gemini.
- pregunta_valida, preparar_quiz, quiz_del_banco, calificar: arman y califican los quiz.
"""
import random
import re
import unicodedata

import pandas as pd

from temario import BANCO_QUIZ, CAPITULOS, EQUIVALENTES, TEMAS

COLUMNAS = ["Categoría", "Google Cloud", "AWS", "Azure", "Para qué sirve"]
PREGUNTAS_POR_QUIZ = 5

# ---------- Privacidad ----------

_PATRONES_PRIVADOS = [
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),                 # correos electrónicos
    re.compile(r"\b(?:AIza[\w-]{20,}|hf_\w{20,}|ghp_\w{20,}|sk-[\w-]{20,})"),   # claves conocidas
    re.compile(r"\b\d[\d .-]{6,}\d\b"),                       # cédulas, teléfonos y cuentas
]


def ocultar_datos(texto):
    """Reemplaza datos personales y claves por *** y dice cuántos encontró."""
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
        return (f"No encontré «{texto}» en la tabla. Revise la escritura o busque una parte del nombre."
                , tabla_equivalentes())
    gcp, aws, azure, uso = EQUIVALENTES[filas[0]]
    mensaje = (f"**{filas[0]}** ({uso[0].lower() + uso[1:]}): en Google Cloud es **{gcp}**, en AWS es **{aws}** "
               f"y en Azure es **{azure}**.")
    if len(filas) > 1:
        mensaje += f" Se encontraron {len(filas)} filas con «{texto}»."
    return mensaje, tabla_equivalentes(filas)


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


# ---------- Quiz ----------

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
