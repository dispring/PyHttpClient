# PyHttpClient

Простой HTTP-клиент для командной строки.

```sh
python -m pip install -r requirements.txt
python -m pyhttpclient https://example.com
python -m pyhttpclient https://example.com -X POST -H "Content-Type: text/plain" -d "hello"
python -m pyhttpclient https://example.com -t 5 -o response.html
```

Метод по умолчанию — GET. `-d` передаёт тело запроса в UTF-8.
Флаг `-H` можно повторять для нескольких заголовков. Для одного имени берётся последнее значение.
Тело ответа выводится в stdout. `-o` сохраняет его в файл, в том числе при статусах HTTP 4xx/5xx.
`-t` задаёт таймаут подключения и ожидания данных в секундах, по умолчанию 10.
Сетевые ошибки и статусы HTTP 4xx/5xx выводятся в stderr, код завершения — 1.

Запуск тестов:

```sh
python -m pytest
```
