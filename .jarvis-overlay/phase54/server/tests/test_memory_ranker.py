from __future__ import annotations
import unittest
from app.neural.memory_ranker import rank_memories, tokenize


class MemoryRankerTests(unittest.TestCase):
    def test_accent_normalization(self):
        self.assertEqual(tokenize("memória bancária"), ["memoria", "bancaria"])

    def test_stop_words_do_not_drive_retrieval(self):
        self.assertEqual(tokenize("eu quero que você faça isso"), ["quero", "faca"])

    def test_exact_multiword_match_ranks_above_partial_match(self):
        docs = [
            {"content": "A arquitetura do JARVIS usa memória semântica local."},
            {"content": "O JARVIS mantém um painel e memória de conversas."},
        ]
        ranked = rank_memories("memória semântica", docs, now=1_800_000_000)
        self.assertIn("semântica", ranked[0].content)

    def test_irrelevant_documents_are_excluded(self):
        ranked = rank_memories("Kotlin Android", [
            {"content": "O projeto usa Kotlin no Android."},
            {"content": "A receita leva farinha e água."},
        ])
        self.assertEqual(len(ranked), 1)
        self.assertIn("Kotlin", ranked[0].content)

    def test_explicit_fact_wins_close_tie(self):
        docs = [
            {"content": "Projeto Aurora usa Kotlin para Android", "kind": "chat", "source": "chat", "created_at": 100},
            {"content": "Projeto Aurora usa Kotlin para Android", "kind": "fact", "tag": "explicit", "source": "memory", "created_at": 100},
        ]
        ranked = rank_memories("Projeto Aurora Kotlin", docs, now=100)
        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0].kind, "fact")

    def test_newer_relevant_memory_gets_small_freshness_boost(self):
        docs = [
            {"content": "Jarvis usa provider Ollama local", "created_at": 100},
            {"content": "Jarvis usa provider Ollama local", "created_at": 900},
        ]
        ranked = rank_memories("provider Ollama", docs, now=1000)
        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0].created_at, 900)

    def test_empty_query_and_non_positive_limit_are_safe(self):
        docs = [{"content": "Jarvis Genesis Android"}]
        self.assertEqual(rank_memories("e a de", docs), [])
        self.assertEqual(rank_memories("Jarvis", docs, limit=0), [])

    def test_result_order_is_stable_for_equal_inputs(self):
        docs = [
            {"content": "Projeto Alpha Kotlin Android", "created_at": 100},
            {"content": "Projeto Beta Kotlin Android", "created_at": 200},
        ]
        first = rank_memories("Kotlin Android", docs, now=500)
        second = rank_memories("Kotlin Android", docs, now=500)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
