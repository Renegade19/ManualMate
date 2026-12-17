"""Проверка документации: обязательные файлы, локальные ссылки, формат примера benchmark."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED = [
    "README.md",
    "CONTRIBUTING.md",
    "CHANGE_HISTORY.md",
    "frontend/index.html",
    "frontend/styles.css",
    "frontend/script.js",
    "frontend/api.js",
    "frontend/config.js",
    "frontend/demo.js",
    "frontend/README.md",
    "spec/product/product.md",
    "spec/product/scenarios.md",
    "spec/product/interface.md",
    "spec/tech/architecture.md",
    "spec/tech/api.md",
    "spec/tech/rag.md",
    "spec/tech/testing.md",
    "spec/team.md",
    "spec/plan.md",
    "spec/decisions.md",
    "docs/checkpoint-1.md",
    "docs/demo-script.md",
    "docs/repository-structure.md",
    "docs/sources.md",
    "docs/verification.md",
    "corpus/README.md",
    "benchmark/README.md",
    "benchmark/questions.jsonl",
    "corpus/manifest.json",
    "corpus/selection.json",
    "corpus/processed/D01.jsonl",
    "corpus/processed/D30.jsonl",
    "tests/test_api.py",
    "tests/test_search.py",
    "backend/app.py",
    "search/bm25.py",
    "docs/checkpoint-2.md",
    "docs/checkpoint-3.md",
    "docs/research-report.md",
    "docs/corpus-audit.md",
    "benchmark/questions_holdout.jsonl",
    "benchmark/final-config.json",
    "docs/presentation/ManualMate-KT3.pdf",
    "docs/presentation/ManualMate-KT3.pptx",
]

BENCHMARK_FIELDS = {"id", "split", "model_code", "query", "expected", "relevant"}
MODELS = {"W205", "W213", "X253"}
EXPECTED = {"answer", "clarify", "no_context"}

LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")


def check_required(errors):
    for rel in REQUIRED:
        if not (ROOT / rel).is_file():
            errors.append(f"нет обязательного файла: {rel}")
    return len(REQUIRED)


def check_links(errors):
    count = 0
    for md in sorted(ROOT.rglob("*.md")):
        if any(part in {".git", ".venv", "node_modules", ".cache", ".tools", "tmp"} for part in md.relative_to(ROOT).parts):
            continue
        for target in LINK.findall(md.read_text(encoding="utf-8")):
            if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                continue
            path = target.split("#", 1)[0]
            count += 1
            if not (md.parent / path).exists():
                errors.append(f"{md.relative_to(ROOT)}: битая ссылка {target}")
    return count


def check_benchmark(errors):
    count = 0
    for name in ["questions.jsonl", "questions_holdout.jsonl"]:
        path = ROOT / "benchmark" / name
        if not path.is_file():
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if not line.strip():
                continue
            count += 1
            try:
                item = json.loads(line)
                assert BENCHMARK_FIELDS <= item.keys()
                assert item["model_code"] in MODELS and item["expected"] in EXPECTED
                assert item["reference_answer"].strip()
                assert item["expected"] != "answer" or len(set(item["relevant"])) >= 3
            except (ValueError, KeyError, TypeError, AssertionError) as exc:
                errors.append(f"{name}, строка {number}: неверный вопрос ({exc})")
    return count


def check_checkpoint_data(errors):
    try:
        documents = [json.loads(line) for path in sorted((ROOT / "corpus/processed").glob("D[0-9][0-9].jsonl")) for line in path.read_text().splitlines() if line.strip()]
        questions = [json.loads(line) for line in (ROOT / "benchmark/questions.jsonl").read_text().splitlines() if line.strip()]
        manifest = json.loads((ROOT / "corpus/manifest.json").read_text())
        sources = {d["source_id"] for d in manifest["sources"]}
        if len(manifest["documents"]) != 30:
            errors.append("КТ2: manifest должен содержать 30 документов")
        ids = {d["doc_id"] for d in documents}
        if len(documents) != 30 or ids != {f"D{n:02d}" for n in range(1, 31)}:
            errors.append("КТ2: нужно ровно 30 уникальных документов D01–D30")
        for d in documents:
            if d["source_id"] not in sources or not d["text"].strip() or type(d["page"]) is not int or d["page"] < 1:
                errors.append(f"КТ2: неверные metadata документа {d['doc_id']}")
        if len(questions) != 15 or len({q["id"] for q in questions}) != 15:
            errors.append("КТ2: нужно 15 уникальных вопросов")
        if sum(q["expected"] == "answer" for q in questions) != 10 or sum(q["expected"] == "no_context" for q in questions) != 5:
            errors.append("КТ2: нужно 10 обычных вопросов и 5 ловушек")
        for q in questions:
            if not q["reference_answer"].strip() or not 1 <= len(q["query"]) <= 500 or q["model_code"] not in MODELS:
                errors.append(f"КТ2: неверный вопрос/эталон {q['id']}")
            if q["expected"] == "answer" and (len(set(q["relevant"])) < 3 or not set(q["relevant"]) <= ids):
                errors.append(f"КТ2: нужны ≥3 существующих релевантных ID у {q['id']}")
            if q["expected"] == "no_context" and q["relevant"]:
                errors.append(f"КТ2: ловушка {q['id']} содержит релевантные ID")
        if {d for q in questions for d in q["relevant"]} != ids:
            errors.append("КТ3: основной набор не покрывает все документы")
        models = {d["doc_id"]: d["models"] for d in documents}
        holdout = [json.loads(l) for l in (ROOT / "benchmark/questions_holdout.jsonl").read_text().splitlines() if l.strip()]
        if sum(q["expected"] == "answer" for q in holdout) != 6 or sum(q["expected"] == "no_context" for q in holdout) != 3:
            errors.append("КТ3: контрольный набор должен содержать 6 + 3")
        if {q["id"] for q in holdout} & {q["id"] for q in questions} or len({q["id"] for q in holdout}) != len(holdout):
            errors.append("КТ3: пересекающиеся или повторяющиеся ID контрольного набора")
        for q in questions + holdout:
            if any(d not in models or q["model_code"] not in models[d] for d in q["relevant"]):
                errors.append(f"КТ3: неверная релевантность модели у {q['id']}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append(f"КТ2: не удалось проверить данные: {exc}")


def main():
    errors = []
    files = check_required(errors)
    links = check_links(errors)
    questions = check_benchmark(errors)
    check_checkpoint_data(errors)
    for error in errors:
        print(f"FAIL {error}")
    if errors:
        return 1
    print(f"PASS: {files} обязательных файлов, {links} локальных ссылок, {questions} вопросов benchmark")
    return 0


if __name__ == "__main__":
    sys.exit(main())
