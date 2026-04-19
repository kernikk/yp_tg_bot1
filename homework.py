"""Telegram bot for tracking Praktikum homework statuses."""

import logging
import os
import sys
import time
from http import HTTPStatus

import requests
import telebot
from dotenv import load_dotenv

load_dotenv()

PRACTICUM_TOKEN = os.getenv('PRACTICUM_TOKEN')
TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

RETRY_PERIOD = 600
ENDPOINT = 'https://practicum.yandex.ru/api/user_api/homework_statuses/'
HEADERS = {'Authorization': f'OAuth {PRACTICUM_TOKEN}'}

HOMEWORK_VERDICTS = {
    'approved': 'Работа проверена: ревьюеру всё понравилось. Ура!',
    'reviewing': 'Работа взята на проверку ревьюером.',
    'rejected': 'Работа проверена: у ревьюера есть замечания.',
}

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def check_tokens():
    """Check that all required environment variables are present."""
    tokens = {
        'PRACTICUM_TOKEN': PRACTICUM_TOKEN,
        'TELEGRAM_TOKEN': TELEGRAM_TOKEN,
        'TELEGRAM_CHAT_ID': TELEGRAM_CHAT_ID,
    }
    missing_tokens = [
        token_name for token_name, token_value in tokens.items()
        if not token_value
    ]
    if missing_tokens:
        for token_name in missing_tokens:
            logger.critical(
                'Отсутствует обязательная переменная окружения: %s',
                token_name
            )
        return False
    return True


def send_message(bot, message):
    """Send message to Telegram chat."""
    try:
        bot.send_message(TELEGRAM_CHAT_ID, message)
        logger.debug('Бот отправил сообщение: "%s"', message)
    except Exception as error:
        logger.error('Сбой при отправке сообщения в Telegram: %s', error)


def get_api_answer(timestamp):
    """Send request to Praktikum API and return decoded JSON response."""
    try:
        response = requests.get(
            ENDPOINT,
            headers=HEADERS,
            params={'from_date': timestamp},
            timeout=10,
        )
    except requests.RequestException as error:
        raise ConnectionError(
            f'Ошибка при запросе к API Практикума: {error}'
        )

    if response.status_code != HTTPStatus.OK:
        raise RuntimeError(
            f'Эндпоинт {ENDPOINT} недоступен. '
            f'Код ответа API: {response.status_code}'
        )

    try:
        return response.json()
    except ValueError as error:
        raise TypeError('Ответ API не преобразуется в JSON.') from error


def check_response(response):
    """Validate API response and return homework list."""
    if not isinstance(response, dict):
        raise TypeError('Ответ API должен быть словарём.')

    if 'homeworks' not in response:
        raise KeyError('В ответе API отсутствует ключ "homeworks".')

    homeworks = response['homeworks']
    if not isinstance(homeworks, list):
        raise TypeError('Ключ "homeworks" должен содержать список.')

    return homeworks


def parse_status(homework):
    """Extract homework status and return status message."""
    if 'homework_name' not in homework:
        raise KeyError('В ответе API отсутствует ключ "homework_name".')
    if 'status' not in homework:
        raise KeyError('В ответе API отсутствует ключ "status".')

    homework_name = homework['homework_name']
    homework_status = homework['status']

    if homework_status not in HOMEWORK_VERDICTS:
        raise ValueError(
            f'Неожиданный статус домашней работы: {homework_status}'
        )

    verdict = HOMEWORK_VERDICTS[homework_status]
    return (
        f'Изменился статус проверки работы "{homework_name}". {verdict}'
    )


def main():
    """Run the bot polling loop."""
    if not check_tokens():
        sys.exit('Отсутствуют обязательные переменные окружения.')

    bot = telebot.TeleBot(TELEGRAM_TOKEN)
    timestamp = int(time.time())
    last_error_message = ''

    while True:
        try:
            response = get_api_answer(timestamp)
            homeworks = check_response(response)
            current_timestamp = response.get('current_date', timestamp)

            if homeworks:
                homework = homeworks[0]
                message = parse_status(homework)
                send_message(bot, message)
            else:
                logger.debug('В ответе API нет новых статусов.')

            timestamp = current_timestamp
            last_error_message = ''

        except Exception as error:
            error_message = f'Сбой в работе программы: {error}'
            logger.error(error_message)
            if error_message != last_error_message:
                send_message(bot, error_message)
                last_error_message = error_message

        time.sleep(RETRY_PERIOD)


if __name__ == '__main__':
    main()