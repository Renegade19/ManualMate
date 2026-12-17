# ManualMate

Помощник по техническому обслуживанию Mercedes-Benz C-класса W205, E-класса W213 и GLC X253. Находит документы собственным поиском BM25, формирует ответ локальной LLM и показывает источники с номерами страниц.

![Ответ с источниками](docs/images/kt3-live-desktop.png)

## Тема и пользователь

Пользователь — владелец автомобиля, которому нужны сведения об обслуживании с возможностью проверить первоисточник. Корпус охватывает ASSYST PLUS, проверку и долив моторного масла, давление шин и меры предосторожности при проверке охлаждающей жидкости.

## Что реализовано

| Компонент | Результат |
| --- | --- |
| Интерфейс | Выбор автомобиля, вопрос, ответ, источники и фрагменты, уточнение, отказ, обработка ошибок |
| Backend | FastAPI: `/api/ask`, `/api/vehicles`, `/api/health` |
| Поиск | Собственные инвертированный индекс и BM25, лемматизация pymorphy3, фильтр по модели |
| LLM | Ollama, `qwen2.5:7b`, ответ по найденному контексту |
| Корпус | 93 карточки для веб-приложения: руководства, российские сервисные публикации, технические данные Mercedes-Benz и каталоги комплектов |
| Benchmark | Основной 10 + 5, контрольный 6 + 3; эталоны, ≥3 релевантных документа, четыре метрики |

## Запуск системы

Python 3.11+ и [Ollama](https://ollama.com/download). Команды выполняются из корня репозитория.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Запустить приложение Ollama или `ollama serve` в отдельном терминале, загрузить модель и запустить сервер:

```bash
ollama pull qwen2.5:7b
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Интерфейс: <http://127.0.0.1:8000>. Состояние сервиса: <http://127.0.0.1:8000/api/health>. Документация API: <http://127.0.0.1:8000/docs>.

Готовые документы включены в репозиторий. Индекс строится автоматически при запуске и сохраняется в `.cache/index.json`. Адрес и модель Ollama задаются переменными `OLLAMA_URL` и `OLLAMA_MODEL`.

## Повтор проверки

```bash
python3 scripts/check_docs.py
python -m pytest -q
python -m benchmark.run --retrieval-only --output tmp/retrieval.json
python -m benchmark.experiments --output tmp/experiments-repeat.json
python -m benchmark.run --output tmp/main-repeat.json
python -m benchmark.run --questions benchmark/questions_holdout.jsonl --output tmp/holdout-repeat.json
python -m benchmark.score benchmark/results/kt3-main.json benchmark/results/kt3-main-reviews.json
python -m benchmark.score benchmark/results/kt3-holdout.json benchmark/results/kt3-holdout-reviews.json
```

Полный прогон вызывает LLM для выбранного набора (15 или 9 вопросов) и сохраняет выдачу и ответы; вопросы без контекста могут быть отклонены до LLM. Accuracy оценивается по полноте эталона и сохранению условий; оценки относятся к конкретному прогону. Две последние команды пересчитывают четыре метрики сохранённых результатов. Методика и разбор ошибок — [benchmark/README.md](benchmark/README.md).

## Итоги КТ3

Сохранённые метрики рассчитаны на D01–D30. Дополнительные карточки используются веб-приложением и не включались в сохранённые прогоны.

| Метрика | Основной (10 + 5) | Контрольный (6 + 3) |
| --- | --- | --- |
| Recall@5 | 1.000 | 0.833 |
| MRR@5 | 1.000 | 1.000 |
| Accuracy | 0.900 | 0.500 |
| Correct Rejection Rate | 1.000 | 1.000 |

Результаты получены с настоящей Ollama; полнота оценена по эталонам и источникам агентом, без независимого review команды. Неполные ответы и ошибки не скрыты. Контроль зафиксирован до прогона, настройки по нему не менялись.

[Исследовательский отчёт](docs/research-report.md) · [Презентация PDF](docs/presentation/ManualMate-KT3.pdf) · [Редактируемая PPTX](docs/presentation/ManualMate-KT3.pptx) · [Проверки](docs/verification.md) · [Живой показ](docs/demo-script.md)

## Запуск прототипа

Прототип КТ1 сохранён отдельно от рабочего режима:

```bash
python3 -m http.server 8080 --directory frontend
```

Адрес: <http://localhost:8080/?demo=1>. Демо-ответы помечены в интерфейсе и не участвуют в benchmark.

## Архитектура

```mermaid
flowchart LR
    F["Интерфейс"] -->|POST /api/ask| B["FastAPI"]
    B --> S["Собственный BM25"]
    S --> C["Руководства и сервисные рекомендации"]
    B --> L["Ollama"]
    B -->|ответ и источники| F
```

## Структура репозитория

| Каталог | Содержимое |
| --- | --- |
| `frontend/` | HTML, CSS, JavaScript и API-клиент |
| `backend/` | FastAPI и вызов Ollama |
| `search/` | Предобработка, индекс, BM25 |
| `corpus/` | Карточки D01–D30 и сервисные рекомендации для России |
| `benchmark/` | Вопросы, метрики, результаты прогонов |
| `tests/` | Тесты поиска, API и benchmark |
| `spec/` | Продуктовые и технические спецификации, команда и план |
| `docs/` | Контрольные точки, источники и скриншоты |
| `scripts/` | Подготовка корпуса и проверка документации |
| `.github/` | Workflow и шаблон Pull Request |

## Документация

[КТ1](docs/checkpoint-1.md) · [КТ2](docs/checkpoint-2.md) · [КТ3](docs/checkpoint-3.md) · [Архитектура](spec/tech/architecture.md) · [API](spec/tech/api.md) · [Поиск](spec/tech/rag.md) · [Проверки](spec/tech/testing.md) · [Команда](spec/team.md) · [Правила работы](CONTRIBUTING.md)

## Команда

| Участник | Роль |
| --- | --- |
| Парахневич Алексей ([@Renegade19](https://github.com/Renegade19)) | Backend |
| Александров Георгий ([@AlexandrovG](https://github.com/AlexandrovG)) | LLM |
| Черников Арсений ([@arseniy9606](https://github.com/arseniy9606)) | Frontend |
