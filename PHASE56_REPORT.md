# Phase 56 — Recuperação por troca completa

## Escopo
- Agrupa mensagens de usuário e a resposta seguinte em uma unidade de contexto.
- Classifica a troca completa com o ranker local da Phase 54, permitindo que evidências distribuídas entre pergunta e resposta contribuam para a relevância.
- Preserva o trecho mais recente da conversa e só inclui trocas antigas completas dentro do orçamento de mensagens.
- Mensagens isoladas/sem par continuam elegíveis como unidades individuais.
- Mantém a ordem cronológica, o limite de caracteres e o fallback para trocas completas recentes quando não há correspondência lexical.

## Arquivos
- `server/app/neural/context.py`: agrupamento e seleção de turnos completos.
- `server/tests/test_context_retrieval.py`: 3 testes adicionais para pares completos, orçamento insuficiente e mensagens sem par.
- Android `4.16.0` / `versionCode 62`.

## Validação local
- `python -m compileall -q app tests ../sandbox_runner`: PASS.
- `python -m unittest discover -s tests -v`: 188 testes PASS (185 anteriores + 3 novos).
- GitHub Actions APK/Docker ainda pendentes nesta branch.
- Nenhum deploy Railway e nenhum teste físico no Moto G20 nesta fase.

## Limites
O agrupamento depende da sequência de papéis user/assistant e o ranking continua lexical. Conversas com respostas ausentes, conteúdo muito fragmentado ou sem correspondência lexical podem ser recuperadas apenas pelo fallback de recência.
