# Предпросмотр ответа для чата и почты

Кабинет передаёт номер черновика и канал в POST /v1/preview. Сервис начинает оба запроса вместе и ждёт, пока придут текст и подпись. Отправки пользователю нет. HTTPX направляет оба внутренних запроса в MockTransport, который имитирует задержки без сети.

## Первый запуск

Открыть [файлы блока 2.2](https://github.com/abat-voix/ai-tools-and-links-2/tree/main/examples/m2/m2_b2). В локальной копии репозитория перейти в `examples/m2/m2_b2`. Для запуска нужны Python 3.12 и [uv](https://docs.astral.sh/uv/getting-started/installation/). Ключ модели не требуется.

Схемы запроса и ответа находятся в `app/schemas/preview.py`, обработчик в `app/routers/preview.py`, а логика подготовки ответа в `app/services/preview.py`.

```bash
uv sync --locked
uv run ruff check .
uv run pytest -q
uv run python compare.py
uv run uvicorn app.main:app --reload
```

Ожидаются 12 пройденных проверок. Сравнение использует одни и те же источники с паузами 300 и 200 мс. Ориентиры около 500 и 300 мс, точные значения зависят от нагрузки. В первом варианте запросы идут по очереди, во втором обе операции запускает asyncio.gather.

Открыть адрес сервера с путём /docs. В POST /v1/preview нажать Try it out, вставить тело и нажать Execute.

```json
{"draft_id": 42, "channel": "email"}
```

Ответ 200

```json
{
  "draft_id": 42,
  "text": "Нажмите «Забыли пароль?» на странице входа.",
  "signature": "С уважением, служба поддержки"
}
```

Второй способ из другого терминала (bash)

```bash
curl -i -X POST http://127.0.0.1:8000/v1/preview -H 'Content-Type: application/json' -d '{"draft_id":42,"channel":"email"}'
```

| Тело POST /v1/preview | Что ожидать |
|---|---|
| `{"draft_id": 42}` | 200, подпись «Поддержка» для чата |
| `{"draft_id": 99}` | 404, черновик не найден |
| `{"draft_id": "42"}` | 422, в detail[0].loc указаны body и draft_id |
| `{"draft_id": 0}` | 422, номер должен быть положительным |
| `{"draft_id": 42, "channel": "sms"}` | 422, такого канала пока нет |
| `{"draft_id": 42, "chanell": "email"}` | 422, лишнее поле chanell |

Во всех успешных ответах только draft_id, text, signature. Внутренний ключ internal_channel отсекает модель ответа. Проверить прежние GET /health и GET /drafts/42. Оба по-прежнему возвращают 200. В /openapi.json посмотреть PreviewIn и PreviewOut.

Если тест сообщает, что зависимость не инициализирована, проверить запуск LifespanManager и передачу manager.app в ASGITransport. Сам ASGITransport не запускает жизненный цикл.
