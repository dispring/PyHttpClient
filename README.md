# PyHttpClient

Простой HTTP-клиент для командной строки.

```sh
python -m pip install -r requirements.txt
python -m pyhttpclient https://example.com
python -m pyhttpclient https://example.com -X POST -H "Content-Type: text/plain" -d "hello"
python -m pyhttpclient https://example.com -t 5 -o response.html
python -m pyhttpclient https://example.com --cookie-jar cookies.txt
python -m pyhttpclient https://example.com/private -u "user:password"
python -m pyhttpclient https://example.com/first https://example.com/second
python -m pyhttpclient wss://example.com/ws -d "hello"
```

Метод по умолчанию — GET. `-d` передаёт тело запроса в UTF-8.
Флаг `-H` можно повторять для нескольких заголовков. Для одного имени берётся последнее значение.
Тело ответа выводится в stdout по мере получения. `-o` записывает его частями во временный файл
и заменяет файл назначения после успешного получения всего ответа, в том числе при статусах HTTP 4xx/5xx.
`-t` задаёт таймаут подключения и ожидания данных в секундах, по умолчанию 10.
Сетевые ошибки и статусы HTTP 4xx/5xx выводятся в stderr, код завершения — 1.

`--cookie-jar` сохраняет полученные cookie. Передайте тот же путь при следующем запуске,
чтобы отправить подходящие для запроса cookie. Для ручной передачи используйте
`-H "Cookie: session=abc"`. Пути для `--output` и `--cookie-jar` должны указывать на разные файлы.
`--output` также отказывается перезаписывать существующий файл cookie в формате Netscape.

HTTP-редиректы 301, 302, 303, 307 и 308 обрабатываются автоматически (до 30 переходов).
`-u`, `--user` или `--auth` задают Basic-авторизацию в формате `пользователь:пароль`.
Для защищённой передачи учётных данных используйте HTTPS.

Клиент выполняет запросы асинхронно. Если передать несколько URL, то запросы выполняются
по порядку через одну HTTP-сессию с повторным использованием соединений (keep-alive).
Тела ответов последовательно выводятся в stdout. `-o` доступен для одного URL.

Для WebSocket используйте `ws://` или `wss://`. С `-d` клиент отправляет одно текстовое
сообщение и выводит первый ответ, без `-d` принимает сообщения до закрытия соединения.
Текстовые сообщения выводятся в UTF-8, двоичные — в исходном виде, без добавления разделителей.
Флаги `-H`, `-u`, `-t`, `-o` и `--cookie-jar` применяются также к WebSocket.

Асинхронная сессия доступна в Python-коде и позволяет выполнять несколько запросов параллельно:

```python
import asyncio
from pyhttpclient.client import client_session

async def main():
    async with client_session() as session:
        async def fetch(url):
            async with session.get(url) as response:
                async for chunk in response.content.iter_chunked(64 * 1024):
                    print(chunk)

        await asyncio.gather(fetch("https://example.com/first"),
                             fetch("https://example.com/second"))

asyncio.run(main())
```

Запуск тестов:

```sh
python -m pytest
```
