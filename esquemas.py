"""
Formularios (esquemas JSON) que Gemini debe llenar en el Tutor de la nube.

Con un esquema, Gemini no responde texto libre sino un JSON con estos campos exactos.
Así la app puede revisar la respuesta con reglas fijas y dibujar el diagrama ella misma.
"""
from pydantic import BaseModel, Field


class Componente(BaseModel):
    nombre: str = Field(description="Nombre corto del componente, de 1 a 4 palabras")
    funcion: str = Field(description="Qué hace el componente, en una frase corta")


class Conexion(BaseModel):
    origen: str = Field(description="Nombre exacto de un componente de la lista")
    destino: str = Field(description="Nombre exacto de otro componente de la lista")
    accion: str = Field(description="Verbo o frase corta que describe el paso, de 1 a 4 palabras")


class Explicacion(BaseModel):
    idea_central: str = Field(description="La idea principal del tema en dos o tres frases")
    analogia: str = Field(description="Una comparación con algo de la vida cotidiana")
    pasos: list[str] = Field(description="De 4 a 6 frases que explican el tema paso a paso")
    ejemplo_datos: str = Field(description="Un ejemplo aplicado a un proyecto de ciencia de datos")
    error_frecuente: str = Field(description="Una confusión común de los estudiantes y cómo evitarla")
    componentes: list[Componente] = Field(description="De 3 a 6 componentes para el diagrama del tema")
    conexiones: list[Conexion] = Field(description="De 2 a 7 flechas entre los componentes")
    pregunta_para_pensar: str = Field(description="Una pregunta abierta para comprobar lo aprendido")


class PreguntaQuiz(BaseModel):
    enunciado: str = Field(description="La pregunta, clara y corta")
    opciones: list[str] = Field(description="Exactamente 4 opciones distintas")
    correcta: int = Field(description="Posición de la opción correcta: 0, 1, 2 o 3")
    explicacion: str = Field(description="Por qué esa opción es la correcta, en una o dos frases")


class Quiz(BaseModel):
    preguntas: list[PreguntaQuiz] = Field(description="Exactamente 5 preguntas")
