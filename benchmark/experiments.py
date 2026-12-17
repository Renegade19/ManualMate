"""Изолированные изменения поиска на основном наборе, без вызова LLM."""

import argparse
import hashlib
import json
import time
from functools import partial
from pathlib import Path

from backend.settings import ROOT
from benchmark.metrics import retrieval_metrics
from search.bm25 import search
from search.index import Index, read_corpus
from search.preprocess import preprocess, query_terms


def run(output):
    corpus = read_corpus(ROOT / 'corpus/processed')
    questions = (ROOT / 'benchmark/questions.jsonl').read_bytes()
    docs = [json.loads(l) for l in corpus.decode().splitlines()]
    queries = [json.loads(l) for l in questions.decode().splitlines()]
    baseline = dict(lemmatize=True, stop_words=True, synonyms=True, k1=1.2, b=.75)
    variants = [('baseline', {}), ('no_lemma', {'lemmatize': False}),
                ('keep_stop_words', {'stop_words': False}), ('no_synonyms', {'synonyms': False}),
                ('k1_0.5', {'k1': .5}), ('k1_2.0', {'k1': 2.0}),
                ('b_0', {'b': 0}), ('b_1', {'b': 1})]
    reports = []
    for name, changes in variants:
        params = {**baseline, **changes}
        processing = {k: params[k] for k in ['lemmatize', 'stop_words']}
        index = Index(docs, tokenizer=partial(preprocess, **processing))
        rows = []
        for q in queries:
            started = time.perf_counter()
            terms = query_terms(q['query'], **processing, synonyms=params['synonyms'])
            hits = search(index, terms, q['model_code'], top_k=5, k1=params['k1'], b=params['b'])
            rows.append({**q, 'terms': terms, 'retrieved': [{'doc_id': h['doc_id'], 'score': h['score']} for h in hits],
                         'elapsed_ms': round((time.perf_counter()-started)*1000, 3)})
        reports.append({'variant': name, 'parameters': params, 'metrics': retrieval_metrics(rows, 5), 'results': rows})
    result = {'corpus_sha256': hashlib.sha256(corpus).hexdigest(), 'queries_sha256': hashlib.sha256(questions).hexdigest(),
              'question_set': 'main', 'k': 5, 'mrr_depth': 5, 'experiments': reports}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    for r in reports:
        print(r['variant'], r['metrics'])
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=ROOT/'benchmark/results/kt3-experiments.json')
    run(p.parse_args().output)
