"""Пользовательские исключения для homework_bot."""


class APIRequestError(Exception):
    """Ошибка при запросе к API."""


class APIResponseError(Exception):
    """Некорректный ответ API."""


class StatusParseError(Exception):
    """Ошибка при разборе статуса домашней работы."""