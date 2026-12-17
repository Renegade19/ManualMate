"""Общий путь RAG для HTTP API и benchmark."""

import re

from backend.llm.answer import generate_answer
from search.bm25 import search
from search.index import load_index
from search.preprocess import matched_terms, preprocess, query_terms

VEHICLES = [
    {"model_code": "W205", "name": "C-Класс", "body": "Седан", "years": "руководство 09/2018"},
    {"model_code": "W213", "name": "E-Класс", "body": "Седан", "years": "руководство 06/2020"},
    {"model_code": "X253", "name": "GLC", "body": "Кроссовер", "years": "руководство 03/2020"},
]
ENGINE_CODES = {
    "W205": ("M274", "M264", "OM651", "OM654"),
    "W213": ("M274", "M264", "M276", "M256", "OM654", "OM656"),
    "X253": ("M274", "M264", "OM651", "OM654"),
}
MILEAGE = re.compile(
    r"\bпробег(?:а|е|ом)?\s*[:=—-]?\s*\d|\d[\d \u00a0\u202f]*\s*(?:км\b|тыс\b|километр)",
    re.IGNORECASE,
)
SERVICE_PLAN = re.compile(
    r"\b(?:что\s+(?:нужно\s+)?(?:делать|сделать|менять|заменить|проверить)|какие\s+работы)\s+"
    r"(?:на|при)\s+(?:то\b|техобслуживани[ие])",
    re.IGNORECASE,
)
ATF_9G = re.compile(r"\b9\s*g\b|\b725[.,]0\d*\b", re.IGNORECASE)
ATF_7G = re.compile(r"\b7\s*g\b|\b722[.,]9\d*\b", re.IGNORECASE)
ATF_7G_CODE = re.compile(r"\b722[.,](9\d{2})\b")
TRIM = re.compile(r"\b(glc|[ceсе])\s*(\d{3})\s*(de\b|d\b|e\b)?\s*(4matic\b)?", re.IGNORECASE)


def oil_trims(text):
    return {
        "".join(part or "" for part in m.groups()).lower().translate(str.maketrans("се", "ce"))
        for m in TRIM.finditer(text)
    }


class RAGService:
    def __init__(self, settings, generator=generate_answer):
        self.settings = settings
        self.index = load_index(settings.corpus, settings.index, settings.service_corpus)
        self.generator = generator

    def vehicles(self):
        catalog = []
        for vehicle in VEHICLES:
            model = vehicle["model_code"]
            codes = ENGINE_CODES[model] if self.settings.service_corpus is not None else ()
            catalog.append({
                **vehicle,
                "engines": [{"code": code, "label": f"{code} — {'дизель' if code.startswith('OM') else 'бензин'}"} for code in codes],
                "documents": sum(model in d["models"] or "*" in d["models"] for d in self.index.documents.values()),
            })
        return catalog

    def retrieve(self, question, vehicle):
        terms = query_terms(question)
        engine = vehicle.get("engine") or next(
            (code for code in self.timing_engines(vehicle) if code.lower() in terms), None
        )
        return search(self.index, terms, vehicle["model_code"], top_k=self.settings.top_k,
                      k1=self.settings.k1, b=self.settings.b, engine=engine)

    def timing_engines(self, vehicle):
        return sorted({engine for d in self.index.documents.values()
                       if d.get("topic") == "timing" and vehicle["model_code"] in d["models"]
                       for engine in d.get("engines", [])})

    def oil_reference(self, question, vehicle, topic):
        cards = [d for d in self.index.documents.values()
                 if d.get("topic") == topic and vehicle["model_code"] in d["models"]]
        if topic == "oil_topup":
            return self.reference_answer(cards) if cards else self.refusal(
                vehicle, [], "Для долива сначала проверьте фактический уровень и сообщение на панели. Подтверждённого количества для этой ситуации в базе нет."
            )
        if topic == "oil_capacity":
            trims = oil_trims(question)
            years = set(re.findall(r"\b20\d{2}\b", question))
            matching = [d for d in cards if (not trims or trims & oil_trims(" / ".join(d["variants"])))
                        and (not years or str(d["reference_year"]) in years)]
            if len(matching) == 1 and len(trims) == len(years) == 1:
                return self.reference_answer(matching)
            choices = [{"label": f"{variant} · руководство {d['reference_year']}",
                        "question": f"Сколько литров моторного масла при замене с фильтром у {variant}, по руководству {d['reference_year']}?"}
                       for d in matching for variant in d["variants"]]
            message = "Уточните полное обозначение модификации и год издания руководства. Объём указан для замены масла вместе с фильтром."
        else:
            named = {code.upper() for code in re.findall(r"\bo?m\d+\b", question, re.IGNORECASE)}
            selected = vehicle.get("engine")
            if selected and named and named != {selected}:
                return self.refusal(vehicle, [], f"В списке выбран {selected}. Уточните двигатель, чтобы подобрать допуск по нужной таблице.")
            if selected or named:
                target = {selected} if selected else named
                matching = [d for d in cards if len(target) == 1 and target.issubset(d["engines"])]
                if len(matching) == 1:
                    return self.reference_answer(matching)
                return self.refusal(vehicle, [], "В базе нет подтверждённого допуска масла для указанного двигателя.")
            choices = [{"label": code, "question": f"Какой допуск моторного масла указан для двигателя {code}?"}
                       for d in cards for code in d["engines"]]
            message = "Выберите или укажите код двигателя, чтобы открыть соответствующую строку MB 223.2."
        if choices:
            return {"status": "clarify", "message": message, "options": choices}
        return self.refusal(vehicle, [], "В базе нет подтверждённого заправочного объёма или допуска для указанной комплектации.")

    def reference_answer(self, cards):
        hits = [{**card, "score": 0} for card in cards]
        points = [{"text": card["text"], "citations": [n]} for n, card in enumerate(cards, 1)]
        return self.answer_with_sources(points, hits, [])

    def transmission_oil_reference(self, question, vehicle):
        nine_speed = bool(ATF_9G.search(question))
        seven_speed = bool(ATF_7G.search(question))
        if nine_speed != seven_speed:
            topic = "transmission_capacity_9g" if nine_speed else "transmission_capacity_7g"
            cards = [d for d in self.index.documents.values()
                     if d.get("topic") == topic and vehicle["model_code"] in d["models"]]
            codes = {f"722.{suffix}" for suffix in ATF_7G_CODE.findall(question)}
            if codes:
                cards = [d for d in cards if not d.get("transmission_code") or codes == {d["transmission_code"]}]
            if cards:
                return self.reference_answer(cards)
            return self.refusal(vehicle, [], "В базе нет подтверждённого заправочного объёма для этой версии коробки и способа замены.")
        return {
            "status": "clarify",
            "message": "Уточните тип АКПП. При замене через поддон, сливе из гидротрансформатора и полной заправке нужны разные количества ATF.",
            "options": [
                {"label": "9G‑Tronic (725.0)", "question": "Сколько масла заливать при замене в АКПП 9G-Tronic 725.0?"},
                {"label": "7G‑Tronic (722.9)", "question": "Сколько масла заливать при замене в АКПП 7G-Tronic 722.9?"},
            ],
        }

    def refusal(self, vehicle, hits, message="В документах базы знаний нет ответа на этот вопрос."):
        return {"status": "no_context", "message": message,
                "searched": [{"doc_id": d["doc_id"], "title": f'{d["section"]} · {d["title"]}',
                              "hits": sum(h["doc_id"] == d["doc_id"] for h in hits)}
                             for d in self.index.documents.values() if vehicle["model_code"] in d["models"] or "*" in d["models"]]}

    def ask(self, question, vehicle, oil_component=None):
        if self.settings.service_corpus is not None and MILEAGE.search(question) and SERVICE_PLAN.search(question):
            options = [
                {"label": "Что входит в ТО A и ТО B?", "question": "Что входит в ТО A и ТО B?"},
                {"label": "Когда менять тормозную жидкость?", "question": "Через сколько лет меняют тормозную жидкость?"},
                {"label": "Масло и фильтр в 9G-Tronic", "question": "Через сколько км менять масло АКПП 9G-Tronic, если она установлена?"},
            ]
            message = (
                "По одному пробегу нельзя определить список работ. Для этого нужны пакет из ASSYST PLUS (A или B), "
                "дата и пробег последнего ТО и история замен жидкостей."
            )
            if vehicle["model_code"] == "X253":
                options.append({"label": "Масло в раздатке 4MATIC", "question": "Когда менять масло в раздатке 4MATIC?"})
                message += " Для раздаточной коробки также важно, есть ли 4MATIC."
            return {
                "status": "clarify",
                "message": message + " Здесь можно посмотреть регламенты по отдельным узлам.",
                "options": options,
            }
        normalized_question = re.sub(r"\bмасо\b", "масло", question, flags=re.IGNORECASE)
        terms = set(preprocess(normalized_question))
        if ATF_9G.search(normalized_question) or ATF_7G.search(normalized_question):
            terms.add("акпп")
        if {"грм", "газораспределение"} & terms:
            codes = self.timing_engines(vehicle)
            selected = vehicle.get("engine")
            named = {term.upper() for term in terms if re.fullmatch(r"o?m\d+", term)}
            if selected and named and named != {selected}:
                refusal = self.refusal(vehicle, [])
                refusal["message"] = f"В списке выбран двигатель {selected}, а в вопросе указан другой. Выберите нужный двигатель и повторите вопрос."
                return refusal
            if codes and not selected and not named:
                return {"status": "clarify", "message": "Укажите код двигателя: данные о приводе ГРМ зависят от двигателя.",
                        "options": [{"label": f"У меня {code}", "question": f"Что известно о проверке и замене ГРМ двигателя {code}?"}
                                    for code in codes]}
            target = {selected} if selected else named
            if self.settings.service_corpus is not None and not (len(target) == 1 and target.issubset(codes)):
                refusal = self.refusal(vehicle, [])
                refusal["message"] = "В базе нет подтверждённого регламента ГРМ для этой модели и двигателя."
                return refusal
        oil_components = {"моторный", "двигатель", "акпп", "мкпп", "коробка", "9g", "раздатка", "раздаточный", "редуктор", "мост"}
        topup = bool({"долить", "долив", "доливать"} & terms)
        fill = bool({"залить", "заливать", "заправить", "заправлять"} & terms)
        oil_quantity = "масло" in terms and (
            bool({"литр", "объем", "вместимость"} & terms)
            or ("сколько" in terms and (topup or fill))
            or bool(re.search(r"\bсколько\s+масл[ао]\b", normalized_question, re.IGNORECASE))
        )
        named_engine = any(re.fullmatch(r"o?m\d+", term) for term in terms)
        if "масло" in terms and oil_component is None and not terms.intersection(oil_components) and not named_engine:
            message = "Для какого узла нужен объём масла?" if oil_quantity else "Уточните, о каком масле идёт речь."
            return {"status": "clarify", "message": message, "options": [
                {"label": "Моторное масло", "question": question, "oil_component": "engine"},
                {"label": "Масло в АКПП", "question": question, "oil_component": "automatic_transmission"}]}
        if oil_component:
            scope = "моторное масло в двигателе" if oil_component == "engine" else "масло в АКПП"
            normalized_question = f"{normalized_question}\nУточнение: {scope}."
        non_motor_oil = {"акпп", "мкпп", "коробка", "9g", "раздатка", "раздаточный", "редуктор", "мост"}
        motor_oil = oil_component == "engine" or (oil_component is None and not terms.intersection(non_motor_oil))
        if oil_quantity:
            if not motor_oil:
                if self.settings.service_corpus is not None and not terms.intersection({"мкпп", "раздатка", "раздаточный", "редуктор", "мост"}):
                    return self.transmission_oil_reference(normalized_question, vehicle)
                return self.refusal(vehicle, [], "В базе нет подтверждённого заправочного объёма масла для этого узла.")
            topic = "oil_topup" if topup and not {"то", "замена"} & terms else "oil_capacity"
            return self.oil_reference(normalized_question, vehicle, topic)
        if "масло" in terms and motor_oil and {"допуск", "спецификация", "вязкость"} & terms and self.settings.service_corpus is not None:
            return self.oil_reference(normalized_question, vehicle, "oil_approval")
        if self.settings.service_corpus is not None and {"допуск", "спецификация"} & terms:
            if {"тормозной", "жидкость"} <= terms or "тормозуха" in terms:
                cards = [d for d in self.index.documents.values()
                         if d.get("topic") == "brake_fluid_spec" and vehicle["model_code"] in d["models"]]
                if cards:
                    return self.reference_answer(cards)
            if {"акпп", "9g"} & terms or oil_component == "automatic_transmission":
                if ATF_7G.search(normalized_question):
                    return self.refusal(vehicle, [], "Для проверки допуска ATF 7G-Tronic нужен полный код коробки и таблица применимости Mercedes-Benz.")
                cards = [d for d in self.index.documents.values()
                         if d.get("topic") == "transmission_spec" and vehicle["model_code"] in d["models"]]
                if cards:
                    return self.reference_answer(cards)
        hits = self.retrieve(normalized_question, vehicle)
        if not hits or hits[0]["score"] < self.settings.min_score:
            return self.refusal(vehicle, hits)
        answer = self.generator(normalized_question, vehicle, hits, self.settings)
        if answer.status == "no_context":
            return self.refusal(vehicle, hits)
        return self.answer_with_sources([p.model_dump() for p in answer.points], hits, query_terms(normalized_question))

    def answer_with_sources(self, points, hits, terms):
        sources = [{"n": n, **{k: h[k] for k in ["doc_id", "chunk_id", "title", "section", "page", "text", "score"]},
                    "source_url": h.get("source_url"),
                    "matched_terms": matched_terms(h["text"], terms)} for n, h in enumerate(hits, 1)]
        return {"status": "answer", "intro": "По найденным источникам:",
                "points": points, "warning": "Сверяйте применимость рекомендации к вашей комплектации и условиям эксплуатации.", "sources": sources}
