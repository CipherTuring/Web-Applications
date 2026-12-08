"""Tarjetas de psicoeducación (contenido estático, en español).

Cada métrica desviada se asocia a una tarjeta (PLANIFICACION.md §5, punto 8).
El contenido es orientativo y no reemplaza la atención profesional.
"""

CARDS: dict[str, dict] = {
    "sleep": {
        "title": "Higiene del sueño",
        "summary": "Pequeños cambios para dormir mejor.",
        "tips": [
            "Acuéstate y levántate a la misma hora, también el fin de semana.",
            "Evita pantallas y cafeína en las 2 horas previas a dormir.",
            "Si no te duermes en 20 minutos, levántate y haz algo tranquilo.",
            "Deja la cama solo para dormir: estudia en otro lugar.",
        ],
    },
    "activity": {
        "title": "Activación conductual",
        "summary": "Moverte un poco ayuda al ánimo, aunque no tengas ganas.",
        "tips": [
            "Elige una actividad corta y concreta para hoy (10 minutos bastan).",
            "Camina por el campus o sal a tomar sol un rato.",
            "Anota cómo te sentiste antes y después: suele ayudar más de lo esperado.",
        ],
    },
    "social": {
        "title": "Conexión social",
        "summary": "El contacto con otras personas protege el bienestar.",
        "tips": [
            "Escribe hoy a una persona de confianza, aunque sea un mensaje corto.",
            "Come con alguien o estudia acompañado/a en la biblioteca.",
            "Los clubes y grupos de la universidad son una buena puerta de entrada.",
        ],
    },
    "mindfulness": {
        "title": "Atención plena",
        "summary": "Volver al presente baja el ruido mental.",
        "tips": [
            "Ejercicio 5-4-3-2-1: nombra 5 cosas que ves, 4 que oyes, 3 que tocas, "
            "2 que hueles y 1 que saboreas.",
            "Dedica 3 minutos a observar tu respiración sin cambiarla.",
            "Cuando notes un pensamiento repetitivo, nómbralo y vuelve a lo que haces.",
        ],
    },
    "stress": {
        "title": "Manejo del estrés académico",
        "summary": "Ordenar la carga la hace más manejable.",
        "tips": [
            "Divide las tareas grandes en pasos de 25 minutos (técnica Pomodoro).",
            "Prioriza: ¿qué vence primero y qué pesa más en la nota?",
            "Habla con tu docente o tutor/a si la carga no es manejable.",
        ],
    },
    "breathing": {
        "title": "Respiración guiada",
        "summary": "Respirar lento activa la respuesta de calma del cuerpo.",
        "tips": [
            "Inhala por la nariz 4 segundos, sostén 4 y exhala 6.",
            "Repite durante 2 minutos. Usa el ejercicio animado de esta página.",
        ],
    },
    "support": {
        "title": "Buscar apoyo",
        "summary": "Hablar con un profesional es un paso valiente.",
        "tips": [
            "La Unidad de Bienestar Estudiantil de Yachay Tech ofrece orientación.",
            "Si te sientes en peligro, usa los recursos de crisis de inmediato.",
        ],
    },
}

METRIC_TO_CARD = {
    "mood": "activity",
    "anxiety": "breathing",
    "sleep_hours": "sleep",
    "social": "social",
    "stress": "stress",
    "phq9": "support",
    "phq9_item9": "support",
    "gad7": "breathing",
}


def cards_for_metrics(metrics: list[str]) -> list[str]:
    out: list[str] = []
    for m in metrics:
        card = METRIC_TO_CARD.get(m, "mindfulness")
        if card not in out:
            out.append(card)
    return out or ["mindfulness"]
