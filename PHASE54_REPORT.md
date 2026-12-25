# Phase 54 — Recuperação contextual de memória local

## Escopo
- Substitui a contagem simples de ocorrências por uma classificação lexical BM25 executada localmente no Core.
- Normaliza acentos e pontuação e remove palavras funcionais comuns em português e inglês.
- Considera frequência do termo, raridade no conjunto, tamanho do documento, cobertura da consulta e correspondência de expressões.
- Usa recência e memória explicitamente salva como pequenos desempates, sem permitir que esses fatores superem relevância textual real.
- Preserva a separação por dispositivo, o escopo de projeto e a preferência existente que permite ou desativa memória por projeto.
- Não envia texto, tokens ou conteúdo de memória para embeddings ou provedores remotos.

## Arquivos
- `server/app/neural/memory_ranker.py`: ranker puro, sem dependências externas.
- `server/app/main.py`: carregamento de metadados de memória/conversa e integração com o ranker.
- `server/tests/test_memory_ranker.py`: 8 testes de regressão.
- Android `4.14.0` / `versionCode 60`: versão de cliente emparelhada com esta revisão do Core.

## Verificação local
- `python -m compileall -q app tests ../sandbox_runner`: PASS.
- `python -m unittest discover -s tests -v`: 182 testes PASS (174 anteriores + 8 novos).
- O build Gradle/APK e os testes Docker desta fase dependem do GitHub Actions.
- Teste físico no Moto G20 e deploy no Railway não realizados.

## Limites
A recuperação continua lexical, não é busca vetorial nem compreensão semântica profunda. O ranking melhora a seleção de contexto sem prometer recuperar toda memória relevante. O APK Android é o cliente; o código Python do Core é validado como artefato de fonte para o serviço, não incorporado como runtime Python dentro do APK.
