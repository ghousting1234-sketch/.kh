# PHASE 54 — Ranked Context Memory

## Escopo
Refinar a recuperação contextual usando os registros de memória e mensagens já persistidos. A fase não cria uma base paralela nem altera a API externa do Core.

## Arquivos
- `server/app/neural/memory_retrieval.py`: ranking determinístico e isolado.
- `server/app/main.py`: seleção de candidatos já escopados por dispositivo/projeto e envio ao novo ranking.
- `server/tests/test_memory_retrieval.py`: oito testes unitários.
- `docs/PHASE-54-MEMORY-RETRIEVAL.md`: especificação.

## Comportamento
- Normalização Unicode/acento e tokens inteiros.
- Stopwords PT-BR/inglês para reduzir ruído.
- Cobertura ponderada e frequência documental no conjunto candidato limitado.
- Prioridade moderada para registros explícitos do tipo decisão, requisito, preferência e fato.
- Trechos de conversa com peso inferior; influência de recência leve, sem descartar lembranças antigas.
- Deduplicação e limites de quantidade/caracteres mantidos.

## Preservações
- A consulta à memória continua limitada ao dispositivo autenticado.
- Memória de projeto continua dependendo do opt-in já existente.
- Nenhuma migração de banco, alteração de cifragem, mudança de endpoint público ou alteração Android.
- A aba Cérebro / Brain Dashboard do trabalho paralelo permanece preservada; esta fase não recria interface, telemetria ou roteamento.

## Validação local
- `python -m compileall -q app tests`: PASS.
- `python -m unittest discover -s tests -q` sobre a fonte da Phase 53 Brain Dashboard com o patch aplicado: 176 backend tests — PASS.
- `python -m unittest -q` em `sandbox_runner`: 9 tests — PASS.
- Patch dry-run/apply sobre o artefato fonte da Phase 53 Brain Dashboard: PASS.
- `xz -t` no overlay comprimido: PASS.
- CI GitHub da Phase 54: pendente no momento do relatório.
- Teste físico no Moto G20 e avaliação de qualidade com conversas reais: pendentes.

## Limites
O ranking é heurístico e determinístico, não um modelo semântico nem uma probabilidade calibrada. Não usa embeddings, vector database, chamadas externas ou reindexação assíncrona. A qualidade precisa ser avaliada com uma bateria consentida de casos representativos antes de ampliar seu peso no contexto.
