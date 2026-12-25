from __future__ import annotations
import unittest
from app.neural.context import ContextBuilder


class ContextRetrievalTests(unittest.TestCase):
    def test_history_retrieval_keeps_recent_exchange_and_relevant_older_context(self):
        builder = ContextBuilder(max_history_messages=4, max_history_chars=2000, max_memory_chars=0)
        history = [
            {"role": "user", "content": "O projeto Aurora usa Kotlin e Compose no Android."},
            {"role": "assistant", "content": "Aurora foi estruturado com Kotlin e Jetpack Compose."},
            {"role": "user", "content": "Hoje quero falar sobre receitas de bolo."},
            {"role": "assistant", "content": "Podemos revisar a receita de bolo."},
            {"role": "user", "content": "Me explica o clima de amanhã."},
            {"role": "assistant", "content": "Vamos conferir a previsão quando houver dados atuais."},
        ]
        messages = builder.build(history, [], "Como está a arquitetura Kotlin do Aurora?")
        selected = messages[1:-1]
        self.assertTrue(any("Kotlin" in item["content"] for item in selected))
        self.assertEqual(selected[-1]["content"], history[-1]["content"])
        self.assertEqual([item["role"] for item in selected], ["user", "assistant", "user", "assistant"])

    def test_history_without_relevant_match_falls_back_to_recent_messages(self):
        builder = ContextBuilder(max_history_messages=2, max_history_chars=2000, max_memory_chars=0)
        history = [
            {"role": "user", "content": "Conversa antiga sobre música clássica."},
            {"role": "assistant", "content": "A música clássica tem vários períodos."},
            {"role": "user", "content": "Último assunto sobre jardinagem."},
        ]
        messages = builder.build(history, [], "Quero entender astronomia.")
        self.assertEqual(messages[1:-1], history[-2:])

    def test_recall_returns_complete_user_assistant_exchange(self):
        builder = ContextBuilder(max_history_messages=4, max_history_chars=2000, max_memory_chars=0)
        history = [
            {"role": "user", "content": "No projeto Aurora, qual estratégia de arquitetura devemos usar?"},
            {"role": "assistant", "content": "Para Aurora, recomendo separar domínio, dados e interface em Kotlin."},
            {"role": "user", "content": "Agora vamos falar sobre culinária."},
            {"role": "assistant", "content": "Podemos explorar receitas e ingredientes."},
            {"role": "user", "content": "Qual é o tempo de viagem?"},
            {"role": "assistant", "content": "Depende da rota e do meio de transporte."},
        ]
        messages = builder.build(history, [], "Retome a arquitetura do Aurora em Kotlin.")
        selected = messages[1:-1]
        self.assertEqual([item["content"] for item in selected], [
            history[0]["content"], history[1]["content"], history[4]["content"], history[5]["content"]
        ])

    def test_recall_never_keeps_only_half_of_an_older_exchange(self):
        builder = ContextBuilder(max_history_messages=3, max_history_chars=2000, max_memory_chars=0)
        history = [
            {"role": "user", "content": "O projeto Aurora precisa de arquitetura Kotlin."},
            {"role": "assistant", "content": "A arquitetura Kotlin do Aurora deve separar módulos."},
            {"role": "user", "content": "Assunto recente de jardinagem."},
            {"role": "assistant", "content": "Vamos falar sobre plantas."},
        ]
        messages = builder.build(history, [], "Aurora arquitetura Kotlin")
        self.assertEqual(messages[1:-1], history[-2:])

    def test_unpaired_messages_are_preserved_as_single_history_units(self):
        builder = ContextBuilder(max_history_messages=3, max_history_chars=2000, max_memory_chars=0)
        history = [
            {"role": "assistant", "content": "Nota anterior sobre o projeto Atlas."},
            {"role": "user", "content": "Nova conversa sobre jardinagem."},
            {"role": "assistant", "content": "Podemos começar pelas plantas."},
            {"role": "user", "content": "Continuando."},
        ]
        messages = builder.build(history, [], "Recupere a nota do projeto Atlas")
        selected = messages[1:-1]
        self.assertEqual(selected[0]["content"], history[0]["content"])
        self.assertEqual(selected[-2:], history[-2:])

    def test_history_selection_preserves_chronological_order(self):
        builder = ContextBuilder(max_history_messages=4, max_history_chars=2000, max_memory_chars=0)
        history = [
            {"role": "user", "content": "Etapa antiga: Kotlin arquitetura do projeto."},
            {"role": "assistant", "content": "Detalhe Kotlin arquitetura e estrutura."},
            {"role": "user", "content": "Assunto aleatório de futebol."},
            {"role": "assistant", "content": "Comentário de jogo."},
            {"role": "user", "content": "Continuando agora."},
            {"role": "assistant", "content": "Pode continuar."},
        ]
        messages = builder.build(history, [], "Retome a arquitetura Kotlin do projeto.")
        contents = [item["content"] for item in messages[1:-1]]
        self.assertLess(contents.index(history[0]["content"]), contents.index(history[1]["content"]))


if __name__ == "__main__":
    unittest.main()
