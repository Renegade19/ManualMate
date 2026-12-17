# Источники

## Проверенные источники КТ2

Дата проверки: 2026-11-20. Русские PDF получены из [каталога руководств МБ РУС](https://mbrus.ru/being-an-owner/catalog-of-technical-accessories/instruction-manuals). Названия, издания, прямые ссылки и SHA-256 — в [corpus/manifest.json](../corpus/manifest.json). Исходные PDF сохраняются локально и не публикуются.

| ID | Руководство | Издание | Использование |
| --- | --- | --- | --- |
| `w205-manual` | C-класс седан W205, COMAND | 09/2018 | Карточки D01–D10 |
| `w213-manual` | E-класс седан W213, MBUX | 06/2020 | Карточки D11–D20 |
| `x253-manual` | GLC X253, MBUX | 03/2020 | Карточки D21–D30 |

Каждая карточка связана с печатной страницей, PDF-страницей и якорем текста; подготовка воспроизводится через `python scripts/prepare_corpus.py --download`. Сверялись исходные страницы разделов ASSYST PLUS, моторного масла, давления шин и предупреждений при проверке охлаждающей жидкости. Карточки — короткие пересказы, не дословное извлечение и не замена полному руководству.

Контрольные результаты КТ3 относятся к 30 карточкам D01–D30. Сервисная книжка конкретного автомобиля в базе отсутствует.

**Права:** оригинальные руководства защищены авторским правом. В Git нет полных PDF и полного извлечённого текста; сохраняются ссылки, хеши и краткие адаптированные карточки с указанием источников.

## Сервисные рекомендации для России

Дополнение для веб-приложения сверено 17 декабря 2026 года. Карточки являются кратким пересказом публикаций дилера и независимых сервисов. Источник, модель и применимость сохраняются для каждой рекомендации.

Коды двигателей в интерфейсе сверены с разделами о двигателях на страницах ASTOR для W205, W213 и X253. Каталог перечисляет распространённые варианты поколения. Применимость каждой карточки определяется отдельно.

| Публикация | Что включено |
| --- | --- |
| [МБ-Измайлово, общие интервалы](https://mb-i.ru/service/tekhnicheskoe-obsluzhivanie-mercedes-benz/) | Отдельные интервалы для бензиновых и дизельных автомобилей, календарный срок |
| [ASTOR, W205](https://astor-mercedes.ru/models/c-klass/w205/) | ТО A/B, тормозная жидкость, колодки, 9G-Tronic, осмотр ГРМ M274 |
| [ASTOR, W213](https://astor-mercedes.ru/models/e-klass/w213/) | ТО A/B и условия обслуживания 9G-Tronic |
| [ASTOR, X253](https://astor-mercedes.ru/models/glc/x253/) | ТО A/B, тормозная жидкость, колодки, 9G-Tronic, осмотр ГРМ M274, профилактика раздатки 4MATIC |
| [ЭВИС-МОТОРС, W213](https://www.evis-motors.ru/uslugi/tehnicheskoe-obsluzhivanie/mercedes/w213/) | Тормозная жидкость, проверки колодок, интервалы замены масла и фильтров |

## Заправочные объёмы и технические допуски

| Документ | Какие сведения использованы |
| --- | --- |
| [W205, русское руководство 09/2018](https://static.oneweb.mercedes-benz.com/css-oom-assets/ru-az/pdf/mercedes-c-класс-седан-2018-сентябрь-w205-command-руководство-по-эксплуатации-1.pdf#page=483) | Стр. 479–481: объём моторного масла при замене с фильтром, допуск тормозной жидкости, концентрация охлаждающей жидкости |
| [W213, русское руководство 06/2022, копия документа Mercedes-Benz](https://ru.scribd.com/document/922720944/mercedes-e-класс-седан-2022-июнь-w213-mbux-руководство-по-эксплуатации-1) | Стр. 350, 401, 411–416: показания при доливе, затяжка колёс, дизельное топливо, AdBlue, заправка масла и тормозная жидкость |
| [X253, русское руководство 03/2020](https://static.oneweb.mercedes-benz.com/css-oom-assets/ru-kz/pdf/mercedes-glc-внедорожник-2020-март-x253-mbux-руководство-по-эксплуатации-1.pdf#page=378) | Стр. 359, 374–375: колёса, объём масла при замене с фильтром, тормозная жидкость и антифриз |
| [X253, англоязычное руководство 03/2019](https://static.oneweb.mercedes-benz.com/css-oom-assets/en-ng/pdf/mercedes-glc-suv-2019-march-x253-mbux-owners-manual-1.pdf#page=544) | Стр. 541: две явно указанные дизельные модификации, 300 d и 400 d 4MATIC |
| [Mercedes-Benz Operating Fluids, MB 223.2](https://operatingfluids.mercedes-benz.com/api/v1/categories/Motor%C3%B6l/sheets/223.2?lang=de) | Глобальные допуски моторных масел с ограничениями по двигателям. Западноевропейские дополнительные допуски не переносятся на рынок РФ |
| [MB 310.1](https://operatingfluids.mercedes-benz.com/api/v1/categories/Frostschutz/sheets/310.1?lang=en) и [МБ РУС](https://mbrus.ru/being-an-owner/original-parts/spare-parts) | Типы охлаждающих жидкостей, обозначения допусков и проверка при низком уровне |
| [MB 236.17](https://operatingfluids.mercedes-benz.com/sheet/236.17/en) | Для ATF применимость устанавливается по таблице агрегатов MB 231.1. Объём и точный допуск конкретной коробки из общего названия 9G-Tronic не выводятся |
| [Daimler WIS AR27.00-P-0270EWN](https://youcanic.com/wp-content/uploads/2021/02/418750d1543632933-725-9g-trans-service-info-725-oil-fill.pdf#page=4) и [каталог VAICO](https://exhibitorsearch.messefrankfurt.com/images/original/mics/10000007202401/0011013149/1656402534721_vaico_getriebe_v05_de-en-pl.pdf#page=132) | Для 725.0 заправка и контроль уровня, ссылка на таблицу объёмов WIS, количество жидкости в совместимых сервисных наборах |
| [MEYLE через AUTODOC](https://www.autodoc.de/autoteile/teilesatz-olwechsel-automatikgetriebe-13575/mercedes-benz/c-klasse/c-class-w205/100750-c-180-205-040-205-140), [VAICO V30-2256](https://www.vierol-shop.de/produkt/V30-2256) и [V30-2256-XXL](https://www.vierol-shop.de/produkt/V30-2256-XXL) | Для W205 с 7G-Tronic Plus приведены объёмы замены по MEYLE для C 180 с 722.995 и A89 и количество ATF в совместимых комплектах VAICO |

Указанные объёмы относятся к конкретной строке и изданию таблицы. Для E 220 d издание 06/2022 даёт два объёма; данные по VIN в базе отсутствуют.

## Методы

- Методические указания к НИРС (ОАД), МГТУ им. Н. Э. Баумана, кафедра ИУ5, 2026 — BM25, Recall@k, MRR.
- Robertson S., Zaragoza H. The Probabilistic Relevance Framework: BM25 and Beyond. Foundations and Trends in Information Retrieval, 2009.
- Manning C., Raghavan P., Schütze H. Introduction to Information Retrieval. Cambridge University Press, 2008.
- Lewis P. et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS, 2020.

## Технологии

- pymorphy3 (лемматизация): https://github.com/no-plagiarism/pymorphy3
- FastAPI: https://fastapi.tiangolo.com/
- Ollama: https://ollama.com/
- pypdf: https://pypdf.readthedocs.io/
- pdfplumber: https://github.com/jsvine/pdfplumber
