# app/helpers/coevaluation_helper.py
"""
Instrumento de Co-evaluación Docente AmbLeMa HQS (versión 1).

Fuente única del catálogo de ítems, la escala y el cálculo de resultados:
el front y el backoffice lo reciben desde la API, no lo duplican.
"""


import hashlib
import binascii
import os


INSTRUMENT_VERSION = 1
MIN_SCORE = 0
MAX_SCORE = 7

DIMENSIONS = [
    {"code": "A", "name": "Aplicación de las estrategias ordinarias de AmbLeMa"},
    {"code": "B", "name": "Herramientas Pedagógicas"},
    {"code": "C", "name": "Organización, Participación y Eventos Especiales"},
]

ITEMS = [
    {"number": 1, "dimension": "A", "title": "Hora TAL",
     "question": "¿Aplica y mantiene la estrategia de la Hora TAL todos los días en el aula y en sintonía con el resto de la escuela?"},
    {"number": 2, "dimension": "A", "title": "Momento X",
     "question": "¿Planifica y desarrolla, a diario, el Momento X con sus estudiantes?"},
    {"number": 3, "dimension": "A", "title": "Ingenio Matemático",
     "question": "¿Promueve y ejercita el momento de Ingenio Matemático cada día?"},
    {"number": 4, "dimension": "A", "title": "Actividades de formación docente",
     "question": "¿Participa activamente en alguna o algunas de las propuestas formativas a lo largo del año (Programa Papagayo, Khan Academy, JUMP Math u otras)?"},
    {"number": 5, "dimension": "A", "title": "Módulo ambiental",
     "question": "¿Propone y participa en estrategias o actividades que mejoren los indicadores del IAA (Índice Ambiental AmbLeMa) de la escuela: limpieza de la escuela, separación de desechos, cuidado de la biodiversidad, buen uso del agua e impacto en la comunidad?"},
    {"number": 6, "dimension": "A", "title": "ProAmb (Proyecto Ambiental AmbLeMa)",
     "question": "¿Planifica y desarrolla, con sus estudiantes, los diferentes ecotemas del ProAmb del año escolar (Bosque de Chocolate, Venezuela Megadiversa o Feria Científica)?"},
    {"number": 7, "dimension": "B", "title": "Uso del Vademécum",
     "question": "¿Consulta y utiliza el Vademécum AmbLeMa como guía de sus actividades?"},
    {"number": 8, "dimension": "B", "title": "Conocer y comunicar diagnósticos",
     "question": "¿Conoce, analiza y tiene presente los resultados de los diagnósticos de sus estudiantes?"},
    {"number": 9, "dimension": "B", "title": "Mejora en diagnósticos",
     "question": "¿Conoce las metas propuestas para su grado y busca estrategias para que sus estudiantes mejoren en los resultados?"},
    {"number": 10, "dimension": "B", "title": "AAA (Aula Activa AmbLeMa)",
     "question": "¿Planifica y prepara con anticipación la participación de sus estudiantes en la AAA?"},
    {"number": 11, "dimension": "C", "title": "Asistencia",
     "question": "¿Mantiene una asistencia constante y puntual a las actividades escolares y de AmbLeMa?"},
    {"number": 12, "dimension": "C", "title": "Amblemonedas",
     "question": "¿Implementa el sistema de Amblemonedas como incentivo pedagógico en el grupo?"},
    {"number": 13, "dimension": "C", "title": "Bodega AmbLeMa",
     "question": "¿Participa y aporta ideas para el buen desarrollo de las Bodegas AmbLeMa?"},
    {"number": 14, "dimension": "C", "title": "Actividad especial 2do lapso",
     "question": "¿Apoya y colabora activamente en la organización de la actividad especial del 2do lapso?"},
    {"number": 15, "dimension": "C", "title": "Feria AmbLeMa",
     "question": "¿Planifica con su grupo la participación en la Feria AmbLeMa?"},
]

N_ITEMS = len(ITEMS)
MAX_TOTAL = N_ITEMS * MAX_SCORE  # 105

SCALE = [
    {"score": 0, "label": "No iniciado / Sin evidencia",
     "description": "No se ejecuta la práctica ni existe evidencia de aplicación en el aula."},
    {"score": 1, "label": "Arranque Incipiente",
     "description": "Se realiza de forma muy esporádica o aislada; requiere orientación inicial constante."},
    {"score": 2, "label": "En Desarrollo Temprano",
     "description": "Se observa la intención y activación básica, pero con baja frecuencia."},
    {"score": 3, "label": "En Proceso de Consolidación",
     "description": "Se aplica con cierta regularidad, aunque requiere mayor constancia y seguimiento."},
    {"score": 4, "label": "Aceptable / Básico",
     "description": "Se cumple regularmente siguiendo los lineamientos fundamentales de la herramienta."},
    {"score": 5, "label": "Funcional / Sólido",
     "description": "Cumplimiento constante, estructurado y adecuado de lo esperado en el estándar."},
    {"score": 6, "label": "Desempeño Avanzado",
     "description": "Alto nivel de compromiso, integración fluida y resultados evidentes en el grupo."},
    {"score": 7, "label": "Excelente / Óptimo",
     "description": "Aplicación continua, sobresaliente, totalmente autónoma e innovadora."},
]

# Ordenados de mayor a menor; minTotal en puntos sobre 105 (equivale a 80/60/40 %).
LEVELS = [
    {"code": "excellence", "label": "Docente HQS con Excelencia", "minTotal": 84, "minPercentage": 80},
    {"code": "commitment", "label": "Docente HQS con Compromiso", "minTotal": 63, "minPercentage": 60},
    {"code": "progress", "label": "Docente HQS en Avance", "minTotal": 42, "minPercentage": 40},
    {"code": "beginning", "label": "Docente en Fase Inicial (Requiere acompañamiento prioritario)", "minTotal": 0, "minPercentage": 0},
]
LEVEL_CODES = [level["code"] for level in LEVELS]

STATUS_NOT_STARTED = "not_started"
STATUS_PENDING_TEACHER = "pending_teacher"
STATUS_PENDING_COORDINATOR = "pending_coordinator"
STATUS_COMPLETED = "completed"
STATUS_LABELS = {
    STATUS_NOT_STARTED: "Sin iniciar",
    STATUS_PENDING_TEACHER: "Pendiente docente",
    STATUS_PENDING_COORDINATOR: "Pendiente coordinador",
    STATUS_COMPLETED: "Completada",
}

GRADE_NAMES = {
    "0": "Preescolar",
    "1": "1er Grado",
    "2": "2do Grado",
    "3": "3er Grado",
    "4": "4to Grado",
    "5": "5to Grado",
    "6": "6to Grado",
}


def get_instrument():
    """Catálogo serializable que consumen front y backoffice."""
    return {
        "version": INSTRUMENT_VERSION,
        "minScore": MIN_SCORE,
        "maxScore": MAX_SCORE,
        "maxTotal": MAX_TOTAL,
        "dimensions": DIMENSIONS,
        "items": ITEMS,
        "scale": SCALE,
        "levels": LEVELS,
    }


def get_level(total):
    """Nivel según el puntaje total (0-105). None si no hay total."""
    if total is None:
        return None
    for level in LEVELS:
        if total >= level["minTotal"]:
            return level
    return LEVELS[-1]


def get_level_label(code):
    for level in LEVELS:
        if level["code"] == code:
            return level["label"]
    return None


def compute_results(teacherScores, coordinatorScores):
    """
    Promedio por ítem, total (sobre 105), porcentaje y nivel.
    El promedio de cada ítem es la parte entera de (docente + coordinador) / 2,
    por lo que el total también es entero. Devuelve None si falta algún lado.
    """
    if not teacherScores or not coordinatorScores:
        return None
    if len(teacherScores) != N_ITEMS or len(coordinatorScores) != N_ITEMS:
        return None
    # Puntajes enteros y no negativos: // equivale a truncar (p. ej. (4 + 3) // 2 = 3).
    averages = [int(t + c) // 2 for t, c in zip(teacherScores, coordinatorScores)]
    total = sum(averages)
    percentage = round(total * 100 / MAX_TOTAL, 2)
    level = get_level(total)
    return {
        "averages": averages,
        "totalScore": total,
        "percentage": percentage,
        "level": level["code"],
    }


def school_index(percentages):
    """Índice de Docentes HQS de la escuela: promedio de los % completados."""
    values = [p for p in percentages if p is not None]
    if not values:
        return None
    return round(sum(values) / len(values), 2)


def field_value(obj, name, default=None):
    """Lee un campo de un documento MongoEngine o de un dict crudo (as_pymongo)."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def coevaluation_status(teacherSubmittedAt, coordinatorSubmittedAt):
    """Estatus según quién ya envió su evaluación."""
    hasTeacher = teacherSubmittedAt is not None
    hasCoordinator = coordinatorSubmittedAt is not None
    if hasTeacher and hasCoordinator:
        return STATUS_COMPLETED
    if hasCoordinator:
        return STATUS_PENDING_TEACHER
    if hasTeacher:
        return STATUS_PENDING_COORDINATOR
    return STATUS_NOT_STARTED


def sections_label(sections, teacherId):
    """
    Grados y secciones del PECA asignados al docente, p. ej. '3er Grado A, 4to Grado B'.
    sections: documentos Section o dicts crudos.
    """
    labels = []
    ordered = sorted(sections or [], key=lambda s: (
        field_value(s, "grade") or "", field_value(s, "name") or ""))
    for section in ordered:
        if field_value(section, "isDeleted", False):
            continue
        teacher = field_value(section, "teacher")
        if teacher and str(field_value(teacher, "id")) == str(teacherId):
            grade = field_value(section, "grade")
            labels.append(f'{GRADE_NAMES.get(grade, grade or "")} {field_value(section, "name") or ""}'.strip())
    return ", ".join(labels)


def generate_token():
    """Token aleatorio de 256 bits (hex)."""
    return binascii.hexlify(os.urandom(32)).decode("ascii")


def hash_token(token):
    """SHA-256 del token: en BD solo se guarda el hash."""
    if token is None:
        return None
    if not isinstance(token, bytes):
        token = token.encode("utf-8")
    return hashlib.sha256(token).hexdigest()
