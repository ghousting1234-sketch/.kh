# Phase 59 — Command Center HUD + Neural Engine Resilience

## Problemas observados
- A rota pública `GET /` não existia no FastAPI e devolvia HTTP 404, embora `/console` carregasse o Control Center.
- O último diagnóstico de produção reportou o provedor remoto TurboRouter/FABLE como não alcançável. O status pronto do modelo local não significava que a geração remota estava funcional.
- O painel precisava apresentar uma identidade visual consistente e estados operacionais reais sem inventar agentes, provedores ou métricas.

## Alterações
- `GET /` agora responde com redirecionamento HTTP 307 para `/console`.
- O Control Center foi redesenhado com tema navy/ciano, reactor HUD animado, navegação lateral e layout adaptável a celular e desktop.
- Os cards consomem `/v1/control/overview` e mostram o estado reportado pelo Core: provedor primário, alcançabilidade, fallback local, disponibilidade de visão, fila, latência e contadores sanitizados.
- O endpoint `/health` passou a expor metadados de diagnóstico seguros, incluindo disponibilidade do primário e fallback, sem revelar credenciais ou conteúdo de conversa.
- O provedor resiliente mantém um circuito de 45 segundos para falhas transitórias do provedor primário. Durante o cooldown, requisições elegíveis utilizam o fallback local sem repetir imediatamente uma conexão remota que acabou de falhar.
- Após o cooldown, uma única tentativa coordenada verifica novamente o primário. Sucesso limpa o circuito; nova falha renova o cooldown.
- Erros de autenticação e configuração continuam explícitos, sem fallback silencioso. Um stream não troca de provedor depois de entregar o primeiro token.
- A interface oferece um preset de limites de contexto e geração. Ele apenas preenche os campos; o operador precisa validar e aplicar os valores.

## Limites
- O circuito reduz tentativas repetidas durante uma falha transitória; não corrige credenciais inválidas, endpoint incorreto ou indisponibilidade persistente.
- A melhoria dos limites de contexto/tokens não altera pesos do modelo nem cria capacidade de raciocínio. Orçamentos maiores podem elevar latência e consumo de memória.
- O último health de produção observado reportava TurboRouter/FABLE não alcançável; não afirmar que o primário ficou online até uma verificação live após o deploy.
- Não foram criados agentes fictícios, provedores falsos, métricas simuladas ou contadores decorativos.
- Não houve mudança no volume persistente, no serviço Railway, nem no projeto separado Discord.bot nesta fase.

## Validação local
- `python -m compileall -q app tests`: PASS.
- `python -m unittest discover -s tests -q`: 206 testes PASS.
- `node --check` para o JavaScript embutido do painel: PASS.
- Auditoria de referências DOM: 74 IDs, 70 referências diretas, nenhuma referência ausente.
- `patch --dry-run -p1` contra a fonte inspecionada da Phase 58: PASS.
- GitHub Actions integrado, Docker, deploy e teste visual no Moto G20: pendentes até conclusão da CI/merge/deploy.

## Arquivos alterados
- `server/app/main.py`
- `server/app/neural/providers.py`
- `server/app/static/control-center.html`
- `server/tests/test_provider_fallback.py`
- `server/tests/test_control_center.py`
