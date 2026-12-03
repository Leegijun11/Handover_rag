"""단어 검색(BM25)과 순위 합치기(RRF)."""
import re

import numpy as np
from rank_bm25 import BM25Okapi

TOKEN = re.compile(r"\w+")


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


class Lexical:
    def __init__(self, records: dict[str, dict]):
        self.ids = list(records)
        self.bm25 = BM25Okapi([tokenize(records[i]["text"]) for i in self.ids])

    def search(self, query: str, k: int, exclude_prefix: str | None = None) -> list[str]:
        scores = self.bm25.get_scores(tokenize(query))
        hits = []
        for position in np.argsort(-scores, kind="stable"):
            if scores[position] <= 0:
                break
            evidence_id = self.ids[position]
            if exclude_prefix and evidence_id.startswith(exclude_prefix):
                continue
            hits.append(evidence_id)
            if len(hits) == k:
                break
        return hits


def fuse(rankings: list[list[str]], constant: int, limit: int) -> list[str]:
    """순위 역수 합(Reciprocal Rank Fusion). 동점이면 먼저 나온 목록의 순서를 따른다."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, evidence_id in enumerate(ranking, 1):
            scores[evidence_id] = scores.get(evidence_id, 0.0) + 1.0 / (constant + rank)
    return sorted(scores, key=lambda i: -scores[i])[:limit]
