"""
Funciones de dibujo del Tutor de la nube: convierten datos en imágenes PNG con Matplotlib.

Regla de diseño de la app: Gemini describe y la app dibuja.
"""
import tempfile
import textwrap

import matplotlib
matplotlib.use("Agg")                 # dibuja sin pantalla (servidor)
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

COLORES = ["#17877B", "#4F5FB8", "#C77B12", "#6B7A89", "#2E8B57", "#0E2A3A", "#A23B72"]
COLOR_CAPITULO = {1: "#0E2A3A", 2: "#4F5FB8", 3: "#17877B", 4: "#A23B72"}


def _guardar(fig):
    """Guarda la figura en un PNG temporal y devuelve su ruta."""
    archivo = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    fig.savefig(archivo.name, dpi=150, bbox_inches="tight", pad_inches=0.4)   # margen para la etiqueta de Gradio
    plt.close(fig)
    return archivo.name


def _niveles(componentes, conexiones):
    """Ubica cada componente en una columna: los que no reciben flechas van a la izquierda."""
    nivel = {c: 0 for c in componentes}
    for _ in range(len(componentes)):          # repetir basta para recorrer cadenas largas
        for origen, destino, _accion in conexiones:
            if nivel[destino] < nivel[origen] + 1 <= len(componentes):
                nivel[destino] = nivel[origen] + 1
    # Un componente que solo envía flechas se acerca a sus destinos (evita flechas largas que cruzan)
    reciben = {d for _o, d, _a in conexiones}
    for c in componentes:
        destinos = [nivel[d] for o, d, _a in conexiones if o == c]
        if c not in reciben and destinos:
            nivel[c] = max(min(destinos) - 1, 0)
    return nivel


def diagrama_tema(titulo, componentes, conexiones, funciones=None):
    """
    Dibuja un diagrama de cajas y flechas de izquierda a derecha.
    componentes: lista de nombres. conexiones: lista de (origen, destino, acción).
    funciones: diccionario opcional nombre -> qué hace, que se escribe dentro de la caja.
    """
    funciones = funciones or {}
    nivel = _niveles(componentes, conexiones)
    columnas = {}
    for c in componentes:
        columnas.setdefault(nivel[c], []).append(c)
    ancho, alto = 2.8, (1.25 if funciones else 0.9)
    paso_x, paso_y = 4.4, alto + 0.75
    filas = max(len(v) for v in columnas.values())
    posicion = {}
    for col, nombres in columnas.items():
        desfase = (filas - len(nombres)) * paso_y / 2           # centra las columnas cortas
        for fila, nombre in enumerate(nombres):
            posicion[nombre] = (col * paso_x, -(fila * paso_y) - desfase)

    fig, ax = plt.subplots(figsize=(max(len(columnas) * 3.5, 7), filas * 1.55 + 1.4))
    for i, nombre in enumerate(componentes):
        x, y = posicion[nombre]
        ax.add_patch(FancyBboxPatch((x, y - alto / 2), ancho, alto,
                                    boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc=COLORES[i % len(COLORES)], ec="white", lw=1.5))
        texto = "\n".join(textwrap.wrap(nombre, 16)[:2])
        if nombre in funciones:
            ax.text(x + ancho / 2, y + 0.22, texto, ha="center", va="center", color="white",
                    fontsize=9.5, fontweight="bold")
            detalle = "\n".join(textwrap.wrap(funciones[nombre], 30)[:2])
            ax.text(x + ancho / 2, y - 0.3, detalle, ha="center", va="center", color="white", fontsize=6.8)
        else:
            ax.text(x + ancho / 2, y, texto, ha="center", va="center", color="white",
                    fontsize=10, fontweight="bold")
    for origen, destino, accion in conexiones:
        (x1, y1), (x2, y2) = posicion[origen], posicion[destino]
        if x2 > x1:                                     # flecha hacia la derecha
            inicio, fin, curva = (x1 + ancho, y1), (x2, y2), 0.0
        elif x2 < x1:                                   # flecha de regreso (hacia la izquierda)
            inicio, fin, curva = (x1, y1), (x2 + ancho, y2), 0.25
        else:                                           # misma columna: flecha curva por el lado
            inicio, fin, curva = (x1 + ancho, y1), (x2 + ancho, y2), -0.5
        ax.annotate("", xy=fin, xytext=inicio,
                    arrowprops=dict(arrowstyle="-|>", color="#C8443F", lw=1.6,
                                    connectionstyle=f"arc3,rad={curva}"))
        if accion:
            ax.text((inicio[0] + fin[0]) / 2, (inicio[1] + fin[1]) / 2 + 0.12,
                    textwrap.shorten(accion, 20, placeholder="…"), ha="center", va="bottom",
                    fontsize=8, color="#5A2A27",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9))
    xs = [p[0] for p in posicion.values()]
    ys = [p[1] for p in posicion.values()]
    ax.set_xlim(min(xs) - 0.4, max(xs) + ancho + 0.9)
    ax.set_ylim(min(ys) - alto, max(ys) + alto + 0.6)
    ax.set_title(textwrap.shorten(titulo, 80, placeholder="…"), fontsize=12, fontweight="bold", loc="left")
    ax.axis("off")
    return _guardar(fig)


def mapa_temario(capitulos, temas):
    """Dibuja los 4 capítulos del curso como columnas con sus temas."""
    fig, ax = plt.subplots(figsize=(15, 6.6))
    for n, nombre in capitulos.items():
        x = (n - 1) * 3.75
        color = COLOR_CAPITULO.get(n, "#6B7A89")
        ax.add_patch(FancyBboxPatch((x, 5.35), 3.45, 1.0, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    fc=color, ec="white"))
        ax.text(x + 1.72, 5.85, f"Capítulo {n}\n" + "\n".join(textwrap.wrap(nombre, 26)),
                ha="center", va="center", color="white", fontsize=10.5, fontweight="bold")
        propios = [(t, d) for t, d in temas.items() if t.split(".")[0] == str(n)]
        for j, (tema_id, datos) in enumerate(propios):
            y = 4.3 - j * 1.02
            ax.add_patch(FancyBboxPatch((x, y), 3.45, 0.86, boxstyle="round,pad=0.02,rounding_size=0.08",
                                        fc="#F2F4F6", ec=color, lw=1.4))
            texto = "\n".join(textwrap.wrap(f"{tema_id} {datos['titulo']}", 38)[:3])
            ax.text(x + 0.15, y + 0.43, texto, va="center", fontsize=8.8, color="#0E2A3A")
    ax.set_xlim(-0.2, 15)
    ax.set_ylim(-0.0, 6.5)
    ax.axis("off")
    return _guardar(fig)


def grafico_progreso(historial):
    """Barras con el puntaje de cada quiz calificado en esta sesión (de 0 a 5)."""
    fig, ax = plt.subplots(figsize=(7.5, 3.0))
    if not historial:
        ax.text(0.5, 0.5, "Todavía no hay quiz calificados en esta sesión.", ha="center", va="center",
                fontsize=11, color="#6B7A89")
        ax.axis("off")
        return _guardar(fig)
    inicio = max(len(historial) - 10, 0)                 # se muestran los 10 intentos más recientes
    historial = historial[inicio:]
    puntajes = [h["puntaje"] for h in historial]
    colores = ["#2E8B57" if p >= 4 else "#C77B12" if p == 3 else "#C8443F" for p in puntajes]
    etiquetas = [f"Intento {i}\n{h['tema']}" for i, h in enumerate(historial, start=inicio + 1)]
    ax.bar(range(len(puntajes)), puntajes, color=colores, width=0.6)
    for i, p in enumerate(puntajes):
        ax.text(i, p + 0.1, f"{p} de 5", ha="center", fontsize=9, fontweight="bold")
    ancho_eje = max(len(puntajes), 6)                    # barras angostas aunque haya un solo intento
    ax.set_xlim(-0.6, ancho_eje - 0.4)
    ax.axhline(3, ls="--", color="#6B7A89", lw=1)
    ax.text(ancho_eje - 0.45, 3.08, "meta: 3 de 5", ha="right", fontsize=8, color="#6B7A89")
    ax.set_xticks(range(len(puntajes)), etiquetas, fontsize=8)
    ax.set_ylim(0, 5.8)
    ax.set_yticks(range(6))
    ax.set_title("Progreso en los quiz de esta sesión", fontsize=11, fontweight="bold", loc="left")
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    return _guardar(fig)
