from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Mapping, Sequence

_TOKEN_RE = re.compile(r"[\\w]+", re.UNICODE)
_RAW_STOP_WORDS = """
a agora ainda algo algum alguma algumas alguns ao aos as assim ate com como da das de
dela dele deles demais do dos e ela elas ele eles em entre era essa essas esse esses
esta estao estas este estes eu foi foram isso isto ja la lhe lhes mais mas me mesmo
meu meus minha minhas muito na nas nem no nos nossa nossas nosso nossos num numa o os
ou para pela pelas pelo pelos por porque qual quando que quem se sem ser seu seus sua
suas tambem tem ter todo toda todos todas um uma umas uns voce voces the and for from
into is it of on or that this to was were with you your
"""
_STOP_WORDS = frozenset(_RAW_STOP_WORDS.split())


def normalize_token(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in folded if not unicodedata.combining(char))


def tokenize(value: str) -> list[str]:
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall(value):
        token = normalize_token(raw)
        if len(token) >= 2 and token not in _STOP_WORDS:
            tokens.append(token)
    return tokens


@dataclass(frozen=True, slots=True)
class RankedMemory:
    content: str
    score: float
    source: str = "memory"
    kind: str | None = None
    tag: str | None = None
    created_at: int = 0


def rank_memories(
    query: str,
    documents: Sequence[Mapping[str, object]],
    *,
    limit: int = 8,
    now: int | None = None,
) -> list[RankedMemory]:
    """Rank private snippets with local BM25-style lexical relevance."""
    query_tokens = tokenize(query)
    if not query_tokens or limit <= 0 or not documents:
        return []

    unique_query = list(dict.fromkeys(query_tokens))
    prepared: list[tuple[Mapping[str, object], str, list[str], Counter[str]]] = []
    document_frequency: Counter[str] = Counter()
    total_length = 0
    for document in documents:
        content = document.get("content")
        if not isinstance(content, str) or not content.strip():
            continue
        tokens = tokenize(content)
        if not tokens:
            continue
        counts = Counter(tokens)
        document_frequency.update(set(counts))
        total_length += len(tokens)
        prepared.append((document, content, tokens, counts))

    if not prepared:
        return []
    count = len(prepared)
    average_length = total_length / count if total_length else 1.0
    query_phrase = " ".join(query_tokens)
    timestamp = now if now is not None else 0
    ranked: list[RankedMemory] = []

    for document, content, tokens, frequencies in prepared:
        doc_length = len(tokens)
        score = 0.0
        matched = 0
        for term in unique_query:
            frequency = frequencies.get(term, 0)
            if not frequency:
                continue
            matched += 1
            df = document_frequency[term]
            inverse_frequency = math.log(1.0 + (count - df + 0.5) / (df + 0.5))
            denominator = frequency + 1.5 * (0.25 + 0.75 * doc_length / average_length)
            score += inverse_frequency * (frequency * 2.5) / denominator
        if score <= 0:
            continue

        coverage = matched / max(1, len(unique_query))
        score *= 1.0 + 0.20 * coverage
        if len(query_tokens) > 1 and query_phrase in " ".join(tokens):
            score += 0.85

        source = str(document.get("source") or "memory")
        kind = str(document.get("kind") or "") or None
        tag = str(document.get("tag") or "") or None
        try:
            created_at = int(document.get("created_at") or 0)
        except (TypeError, ValueError):
            created_at = 0

        if timestamp > 0 and 0 < created_at <= timestamp:
            age_days = (timestamp - created_at) / 86400.0
            score *= 1.0 + 0.08 * math.exp(-age_days / 120.0)
        if kind == "fact" or tag == "explicit":
            score *= 1.05
        if source == "memory":
            score *= 1.03

        ranked.append(RankedMemory(
            content=content, score=round(score, 8), source=source,
            kind=kind, tag=tag, created_at=created_at,
        ))

    ranked.sort(key=lambda item: (item.score, item.created_at), reverse=True)
    output: list[RankedMemory] = []
    seen: set[str] = set()
    for item in ranked:
        identity = item.content.strip()
        if identity in seen:
            continue
        seen.add(identity)
        output.append(item)
        if len(output) >= limit:
            break
    return output
