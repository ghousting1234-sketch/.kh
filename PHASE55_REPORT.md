# Phase 55 — Recuperação contextual do histórico

## Escopo
- Usa a consulta atual para selecionar mensagens antigas relevantes quando o histórico excede o limite de contexto.
- Mantém as duas mensagens mais recentes da conversa e preenche as vagas restantes com mensagens históricas pontuadas pelo ranker local da Phase 54.
- Preserva a ordem cronológica, os limites de mensagens/caracteres e a filtragem de papéis; mensagens system/developer nunca entram como histórico.
- Quando não existe correspondência lexical útil, mantém o comportamento anterior de recência.
- A seleção usa apenas conteúdo já autorizado e carregado da sessão atual, sem cruzar dispositivos ou sessões.

## Arquivos
- `server/app/neural/context.py`: seleção query-aware do histórico.
- `server/tests/test_context_retrieval.py`: 3 regressões de relevância, fallback e cronologia.
- Android `4.15.0` / `versionCode 61`, pareado com o Core desta fase.

## Validação local
- `python -m compileall -q app tests ../sandbox_runner`: PASS.
- `python -m unittest discover -s tests -v`: 185 testes PASS (182 da Phase 54 + 3 novos).
- Build APK e Docker CI ainda pendentes nesta branch.
- Sem deploy Railway ou teste físico Moto G20 nesta fase.

## Limites
A recuperação do histórico continua lexical, usando o ranker BM25 local da Phase 54. Não equivale a embeddings ou entendimento semântico completo. O contexto ainda respeita orçamento fixo e pode deixar de fora mensagens que não coincidam lexicalmente.
