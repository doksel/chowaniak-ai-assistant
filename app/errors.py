class AIServiceError(Exception):
    """Модель или embeddings вернули ошибку."""


class AIServiceUnavailableError(AIServiceError):
    """Модель или embeddings недоступны (сервер выключен, нет сети)."""