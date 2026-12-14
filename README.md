# PyHttpClient

Простой HTTP-клиент для командной строки.

```sh
python -m pip install -r requirements.txt
python -m pyhttpclient https://example.com
```

Клиент отправляет GET-запрос и выводит тело ответа в стандартный вывод.
Сетевые ошибки и статусы HTTP 4xx/5xx выводятся в stderr, код завершения — 1.

Запуск тестов:

```sh
python -m unittest discover -s tests -v
```
