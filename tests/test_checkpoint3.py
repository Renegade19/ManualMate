import hashlib
import json
from pathlib import Path

import pytest

from benchmark.score import score
from search.index import read_corpus
from search.preprocess import preprocess, query_terms

ROOT = Path(__file__).resolve().parents[1]


def test_main_covers_every_document_and_holdout_has_separate_ids():
    docs = {d['doc_id']: d for d in map(json.loads, read_corpus(ROOT/'corpus/processed').decode().splitlines())}
    sets = [[json.loads(l) for l in (ROOT/'benchmark'/name).read_text().splitlines()] for name in ['questions.jsonl', 'questions_holdout.jsonl']]
    assert {d for q in sets[0] for d in q['relevant']} == set(docs)
    assert len(sets[0]) == 15 and len(sets[1]) == 9
    assert not {q['id'] for q in sets[0]} & {q['id'] for q in sets[1]}
    for qs in sets:
        for q in qs:
            if q['expected'] == 'answer':
                assert len(set(q['relevant'])) >= 3
                assert q['reference_answer'].strip()
                assert all(q['model_code'] in docs[d]['models'] for d in q['relevant'])
            else:
                assert q['relevant'] == []


def test_preprocessing_ablation_changes_both_corpus_and_query():
    assert preprocess('Холодных шинах') == ['холодный', 'шина']
    assert preprocess('Холодных шинах', lemmatize=False) == ['холодных', 'шинах']
    assert 'в' in preprocess('в шинах', stop_words=False)
    assert 'жидкость' in query_terms('антифриз')
    assert query_terms('антифриз', synonyms=False) == ['антифриз']
    assert preprocess('не MB 229.5 5W-30 DOT4') == ['не', 'mb229.5', '5w-30', 'dot4']


def test_score_uses_actual_counts_and_rejects_duplicate_reviews(tmp_path):
    rows = [{'id': f'H{n}', 'expected': 'answer', 'relevant': ['A'], 'retrieved': [{'doc_id': 'A'}],
             'response': {'status': 'answer'}} for n in range(6)]
    rows += [{'id': f'T{n}', 'expected': 'no_context', 'relevant': [], 'retrieved': [],
              **({'error': 'offline'} if n == 0 else {'response': {'status': 'no_context'}})} for n in range(3)]
    path = tmp_path/'run.json'
    path.write_text(json.dumps({'complete': True, 'mode': 'ollama', 'parameters': {'k': 5}, 'results': rows}))
    reviews = {'report_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
               'answers': [{'id': f'H{n}', 'correct': n < 5, 'reason': 'Test'} for n in range(6)]}
    rp = tmp_path/'review.json'
    rp.write_text(json.dumps(reviews))
    result = score(path, rp)
    assert result['Accuracy'] == 5/6
    assert result['Correct Rejection Rate'] == 2/3
    reviews['answers'].append(reviews['answers'][0])
    rp.write_text(json.dumps(reviews))
    with pytest.raises(ValueError, match='без повторов'):
        score(path, rp)
