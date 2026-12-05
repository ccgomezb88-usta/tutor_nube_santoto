"""
Funciones de dibujo del Tutor de la nube (v2.0.0): convierten datos en imágenes PNG con Matplotlib.

Mejoras respecto a v1.0.0:
- Paleta cromática oficial del Manual de Identidad Visual de la Universidad Santo Tomás (USTA).
- Gestión y limpieza rotativa de archivos PNG temporales para evitar acumulación en disco (Render Free).
- Diagramas modernizados con sombras suaves, flechas en gris pizarra y tipografía limpia.
- Gráfico de progreso enriquecido con línea de promedio acumulado y métricas de sesión.
"""
import os
import tempfile
import textwrap
import uuid

import matplotlib
matplotlib.use("Agg")                 # dibuja sin pantalla (servidor)
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

# Paleta oficial Universidad Santo Tomás (Manual de Identidad Visual, págs. 24, 25 y 46)
USTA_AZUL_NOCHE = "#031530"
USTA_AZUL_OSCURO = "#102B52"
USTA_AZUL = "#1C457C"
USTA_AZUL_MEDIO = "#1E4F8E"
USTA_CIAN = "#00A0D5"
USTA_DORADO = "#DE9044"
USTA_AMARILLO = "#EDBE4A"
USTA_ROJO = "#C73A3A"
USTA_GRIS = "#73818D"
VERDE_OK = "#1E8E5A"
FONDO_CARD = "#F8FAFC"
BORDE_SUAVE = "#E2E8F0"

COLORES = [
    USTA_AZUL_OSCURO,
    USTA_AZUL_MEDIO,
    USTA_CIAN,
    USTA_DORADO,
    USTA_ROJO,
    USTA_GRIS,
    USTA_AZUL,
]
COLOR_CAPITULO = {
    1: USTA_AZUL_OSCURO,
    2: USTA_AZUL_MEDIO,
    3: USTA_CIAN,
    4: USTA_ROJO,
}

_DIR_IMAGENES = os.path.join(tempfile.gettempdir(), "tutor_nube_imgs")
_MAX_IMAGENES = 40

plt.rcParams["font.sans-serif"] = ["Helvetica Neue", "Helvetica", "DejaVu Sans", "Arial"]
plt.rcParams["axes.edgecolor"] = BORDE_SUAVE


def _limpiar_temporales():
    """Conserva únicamente los PNG más recientes para no llenar /tmp en el contenedor."""
    if not os.path.isdir(_DIR_IMAGENES):
        return
    archivos = sorted(
        (os.path.join(_DIR_IMAGENES, f) for f in os.listdir(_DIR_IMAGENES) if f.endswith(".png")),
        key=os.path.getmtime,
    )
    for viejo in archivos[:-_MAX_IMAGENES]:
        try:
            os.remove(viejo)
        except OSError:
            pass


def _guardar(fig):
    """Guarda la figura en un PNG temporal administrado y devuelve su ruta."""
    os.makedirs(_DIR_IMAGENES, exist_ok=True)
    _limpiar_temporales()
    ruta = os.path.join(_DIR_IMAGENES, f"fig_{uuid.uuid4().hex[:12]}.png")
    fig.savefig(ruta, dpi=160, bbox_inches="tight", pad_inches=0.35, facecolor=fig.get_facecolor())
    plt.close(fig)
    return ruta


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
    Dibuja un diagrama de cajas y flechas de izquierda a derecha con estética USTA.
    componentes: lista de nombres. conexiones: lista de (origen, destino, acción).
    funciones: diccionario opcional nombre -> qué hace, que se escribe dentro de la caja.
    """
    funciones = funciones or {}
    nivel = _niveles(componentes, conexiones)
    columnas = {}
    for c in componentes:
        columnas.setdefault(nivel[c], []).append(c)
    ancho, alto = 2.9, (1.3 if funciones else 0.92)
    paso_x, paso_y = 4.55, alto + 0.8
    filas = max(len(v) for v in columnas.values())
    posicion = {}
    for col, nombres in columnas.items():
        desfase = (filas - len(nombres)) * paso_y / 2
        for fila, nombre in enumerate(nombres):
            posicion[nombre] = (col * paso_x, -(fila * paso_y) - desfase)

    fig, ax = plt.subplots(figsize=(max(len(columnas) * 3.6, 7.4), filas * 1.6 + 1.55))
    fig.patch.set_facecolor(FONDO_CARD)
    ax.set_facecolor(FONDO_CARD)

    for i, nombre in enumerate(componentes):
        x, y = posicion[nombre]
        color = COLORES[i % len(COLORES)]
        # Sombra suave
        ax.add_patch(FancyBboxPatch((x + 0.06, y - alto / 2 - 0.06), ancho, alto,
                                    boxstyle="round,pad=0.02,rounding_size=0.14",
                                    fc="#CBD5E1", ec="none", alpha=0.45, zorder=1))
        # Caja principal
        ax.add_patch(FancyBboxPatch((x, y - alto / 2), ancho, alto,
                                    boxstyle="round,pad=0.02,rounding_size=0.14",
                                    fc=color, ec="white", lw=1.8, zorder=2))
        texto = "\n".join(textwrap.wrap(nombre, 17)[:2])
        if nombre in funciones:
            ax.text(x + ancho / 2, y + 0.24, texto, ha="center", va="center", color="white",
                    fontsize=9.5, fontweight="bold", zorder=3)
            detalle = "\n".join(textwrap.wrap(funciones[nombre], 31)[:2])
            ax.text(x + ancho / 2, y - 0.30, detalle, ha="center", va="center", color="#F1F5F9",
                    fontsize=6.9, zorder=3)
        else:
            ax.text(x + ancho / 2, y, texto, ha="center", va="center", color="white",
                    fontsize=9.8, fontweight="bold", zorder=3)

    for origen, destino, accion in conexiones:
        (x1, y1), (x2, y2) = posicion[origen], posicion[destino]
        if x2 > x1:
            inicio, fin, curva = (x1 + ancho, y1), (x2, y2), 0.0
        elif x2 < x1:
            inicio, fin, curva = (x1, y1), (x2 + ancho, y2), 0.25
        else:
            inicio, fin, curva = (x1 + ancho, y1), (x2 + ancho, y2), -0.5
        ax.annotate("", xy=fin, xytext=inicio, zorder=4,
                    arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.32",
                                    color="#475569", lw=1.75,
                                    connectionstyle=f"arc3,rad={curva}"))
        if accion:
            ax.text((inicio[0] + fin[0]) / 2, (inicio[1] + fin[1]) / 2 + 0.14,
                    textwrap.shorten(accion, 22, placeholder="…"), ha="center", va="bottom",
                    fontsize=7.9, color=USTA_AZUL_OSCURO, fontweight="normal", zorder=5,
                    bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#CBD5E1", lw=0.8, alpha=0.96))

    xs = [p[0] for p in posicion.values()]
    ys = [p[1] for p in posicion.values()]
    xmin, xmax = min(xs) - 0.45, max(xs) + ancho + 0.85
    ymin, ymax = min(ys) - alto, max(ys) + alto + 0.72
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_title(textwrap.shorten(titulo, 80, placeholder="…"),
                 fontsize=12, fontweight="bold", loc="left", color=USTA_AZUL_OSCURO, pad=12)
    # Línea dorada institucional bajo el título
    ax.plot([xmin, xmin + min(3.2, (xmax - xmin) * 0.35)], [ymax - 0.06, ymax - 0.06],
            color=USTA_AMARILLO, lw=2.6, solid_capstyle="round")
    ax.axis("off")
    return _guardar(fig)


def mapa_temario(capitulos, temas):
    """Dibuja los 4 capítulos del curso como columnas con identidad visual USTA."""
    fig, ax = plt.subplots(figsize=(15.4, 7.0))
    fig.patch.set_facecolor(FONDO_CARD)
    ax.set_facecolor(FONDO_CARD)

    for n, nombre in capitulos.items():
        x = (n - 1) * 3.8
        color = COLOR_CAPITULO.get(n, USTA_GRIS)
        # Encabezado de capítulo con sombra
        ax.add_patch(FancyBboxPatch((x + 0.05, 5.37), 3.48, 1.05,
                                    boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc="#CBD5E1", ec="none", alpha=0.45))
        ax.add_patch(FancyBboxPatch((x, 5.42), 3.48, 1.05,
                                    boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc=color, ec="white", lw=1.2))
        ax.plot([x + 0.25, x + 3.23], [5.48, 5.48], color=USTA_AMARILLO, lw=2.0, alpha=0.9)
        ax.text(x + 1.74, 5.96, f"Capítulo {n}\n" + "\n".join(textwrap.wrap(nombre, 26)),
                ha="center", va="center", color="white", fontsize=10.5, fontweight="bold")

        propios = [(t, d) for t, d in temas.items() if t.split(".")[0] == str(n)]
        for j, (tema_id, datos) in enumerate(propios):
            y = 4.30 - j * 1.04
            # Tarjeta blanca con acento lateral de color
            ax.add_patch(FancyBboxPatch((x + 0.04, y - 0.04), 3.48, 0.88,
                                        boxstyle="round,pad=0.02,rounding_size=0.09",
                                        fc="#E2E8F0", ec="none", alpha=0.5))
            ax.add_patch(FancyBboxPatch((x, y), 3.48, 0.88,
                                        boxstyle="round,pad=0.02,rounding_size=0.09",
                                        fc="white", ec=BORDE_SUAVE, lw=1.1))
            ax.add_patch(FancyBboxPatch((x + 0.02, y + 0.08), 0.10, 0.72,
                                        boxstyle="round,pad=0.01,rounding_size=0.04",
                                        fc=color, ec="none"))
            texto = "\n".join(textwrap.wrap(f"{tema_id} · {datos['titulo']}", 36)[:3])
            ax.text(x + 0.24, y + 0.44, texto, va="center", fontsize=8.7, color=USTA_AZUL_NOCHE)

    ax.set_xlim(-0.22, 15.15)
    ax.set_ylim(-0.08, 6.72)
    ax.axis("off")
    return _guardar(fig)


def grafico_progreso(historial):
    """Barras con el puntaje de cada quiz calificado + línea de promedio acumulado."""
    fig, ax = plt.subplots(figsize=(8.2, 3.4))
    fig.patch.set_facecolor(FONDO_CARD)
    ax.set_facecolor(FONDO_CARD)

    if not historial:
        ax.text(0.5, 0.54, "Todavía no hay quiz calificados en esta sesión.",
                ha="center", va="center", fontsize=11.5, fontweight="bold", color=USTA_AZUL_OSCURO)
        ax.text(0.5, 0.40, "Cree un quiz con Gemini o desde el banco fijo y haga clic en «Calificar».",
                ha="center", va="center", fontsize=9.2, color=USTA_GRIS)
        ax.axis("off")
        return _guardar(fig)

    inicio = max(len(historial) - 10, 0)
    ventana = historial[inicio:]
    puntajes = [h["puntaje"] for h in ventana]
    colores = [VERDE_OK if p >= 4 else USTA_DORADO if p == 3 else USTA_ROJO for p in puntajes]
    etiquetas = [f"Intento {i}\n{h['tema']}" for i, h in enumerate(ventana, start=inicio + 1)]

    x_vals = list(range(len(puntajes)))
    ax.bar(x_vals, puntajes, color=colores, width=0.56, edgecolor="white", linewidth=1.2, zorder=3)
    for i, p in enumerate(puntajes):
        ax.text(i, p + 0.14, f"{p}/5", ha="center", va="bottom",
                fontsize=9, fontweight="bold", color=USTA_AZUL_NOCHE, zorder=4)

    # Línea de promedio acumulado (enfoque Ciencia de Datos)
    if len(puntajes) >= 2:
        prom_acum = [sum(puntajes[:k + 1]) / (k + 1) for k in range(len(puntajes))]
        ax.plot(x_vals, prom_acum, color=USTA_AZUL_OSCURO, marker="o", markersize=5.5,
                lw=2.0, ls="-", label="Promedio acumulado", zorder=5)
        ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor=BORDE_SUAVE, fontsize=8)

    ancho_eje = max(len(puntajes), 6)
    ax.set_xlim(-0.6, ancho_eje - 0.4)
    ax.axhline(3, ls="--", color=USTA_GRIS, lw=1.2, zorder=2)
    ax.text(ancho_eje - 0.45, 3.10, "meta: 3/5", ha="right", fontsize=8.2, color=USTA_GRIS, fontweight="bold")
    ax.grid(axis="y", color=BORDE_SUAVE, linestyle=":", linewidth=0.9, zorder=1)

    todos = [h["puntaje"] for h in historial]
    prom_total = sum(todos) / len(todos)
    aprob = round(sum(1 for p in todos if p >= 3) / len(todos) * 100)
    ax.set_title(
        f"Progreso de esta sesión  ·  Promedio: {prom_total:.1f}/5  ·  Aprobación: {aprob}%  ·  Mejor: {max(todos)}/5",
        fontsize=10.4, fontweight="bold", loc="left", color=USTA_AZUL_OSCURO, pad=10,
    )
    ax.set_xticks(x_vals, etiquetas, fontsize=8.3, color=USTA_AZUL_NOCHE)
    ax.set_ylim(0, 5.9)
    ax.set_yticks(range(6))
    ax.tick_params(axis="y", labelsize=8.5, colors=USTA_GRIS)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    return _guardar(fig)
