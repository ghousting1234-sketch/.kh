# Jarvis 2.5 → 3.0 — Arquitetura e experiência

## Princípio visual

O MYX deve parecer um produto próprio do ecossistema MYSTRIX, não um painel administrativo genérico. A interface de referência é o MYX Command Studio (/myx).

- Identidade: azul-marinho profundo, ciano elétrico, prata e preto.
- Hierarquia: resumo do ambiente no topo, indicadores em cards, área de trabalho principal e navegação lateral.
- Layout responsivo: navegação horizontal e cards empilhados em telas pequenas; desktop com espaço de trabalho e painéis auxiliares.
- Estados reais: online, indisponível, aguardando configuração, revisão e planejado devem ser visualmente distintos.
- Acessibilidade: contraste, foco por teclado, controles com rótulos, texto alternativo e respeito a prefers-reduced-motion.
- Personalização: nome do workspace, atalhos e módulos visíveis conforme identidade e permissões da conta; não exibir dados de outro usuário.
- Segurança: páginas e APIs privadas exigem autorização no servidor. Ocultar um botão no frontend nunca substitui autorização.

## Jarvis 2.5 — Code Studio

Estado: implementação em revisão, sem deploy ativo nesta etapa.

- Painel web privado /myx, com indicadores reais de Gateway, SQLite, esquema da memória e configuração do MYX CORE.
- API de status não mostra tokens, chaves, URLs privadas ou valores de variáveis.
- Análise estática de Python com AST e métricas estruturais.
- Análise de métricas JavaScript, com a limitação de que a sintaxe não é validada por parser completo nesta etapa.
- Detecção de possíveis credenciais e usos de execução dinâmica, sem reproduzir valores encontrados.
- O código enviado não é executado, gravado no SQLite ou incluído em logs.
- O acesso é protegido pelo mesmo controle de Diretoria do site.

## Jarvis 2.6 — Control Plane

Estado: implementação em revisão (PR 2.6). Quadro de tarefas, aprovação independente, auditoria e nenhum executor habilitado.

Objetivo: transformar pedidos em tarefas revisáveis antes de qualquer ação.

- Quadro visual de tarefas com estados: rascunho, aguardando aprovação, aprovado, executando, concluído e falhou.
- Plano de execução que lista arquivos, recursos, permissões, riscos e resultado esperado.
- Pré-visualização de alterações (diff) e opção de simulação quando aplicável.
- Aprovação explícita por ação, com identidade do aprovador e escopo delimitado.
- Auditoria de início, aprovação, execução, saída e reversão.
- Nenhuma execução arbitrária de shell, deploy, banimento ou exclusão sem ferramenta específica, política e confirmação.

## Jarvis 2.7 — Agent Orchestrator

Estado: implementação consultiva em revisão; a execução depende do MYX CORE estar configurado.

Objetivo: agentes especializados sem transformar cada agente em um administrador irrestrito.

- Agentes separados para programação, manutenção Discord, dados MYSTRIX, documentação e pesquisa.
- Cada agente recebe apenas ferramentas e contexto necessários para a tarefa.
- Memórias isoladas por pessoa, workspace e agente; nenhum compartilhamento implícito entre membros.
- Coordenador delega tarefas e consolida resultados, mas não amplia permissões.
- Limites de chamadas, tempo, custo e número de etapas; encerramento seguro quando atingidos.
- Painel para acompanhar agente, tarefa, estado, permissões e evidências.

## Jarvis 2.8 — Integrações seguras

Estado: conectores read-only em revisão. GitHub valida metadados dos dois repositórios permitidos; Railway valida identidade somente quando token e URL Railway permitida forem configurados.

Objetivo: conectar ferramentas externas sem espalhar credenciais pelos bots.

- Integrações explícitas com GitHub, Railway e serviços MYSTRIX conforme permissões concedidas.
- Credenciais guardadas apenas no serviço responsável; não incluídas em prompts, respostas ou logs.
- Escopos mínimos, rotação/revogação e identidade de serviço entre aplicações.
- Pré-visualização de PR, deploy ou alteração antes de confirmar operações.
- Estado de conexão distinto de uma operação realmente bem-sucedida.
- Tratamento de limites, falhas, reautenticação e idempotência.

## Jarvis 2.9 — Observabilidade e resiliência

Estado: implementação em revisão. IDs de correlação, métricas agregadas de tarefas/agentes/conectores e eventos do painel são apresentados sem prompts, respostas ou credenciais.

Objetivo: mostrar o que aconteceu e por quê, sem adivinhar estado.

- Painel de saúde por provedor, serviço, agente e integração.
- Latência, erros, tentativas, quotas e consumo quando a fonte fornecer esses dados.
- IDs de correlação para acompanhar uma tarefa em todos os componentes.
- Histórico de execuções e auditoria com dados sensíveis mascarados.
- Alertas para indisponibilidade, excesso de tentativas, limite de custo e credencial expirada.
- Fallback de provedor apenas quando a troca não quebrar ferramentas ou contexto; registrar sempre qual provedor respondeu.

## Jarvis 3.0 — Unified Command

Estado: implementação integrada em revisão. O workspace oferece preferências visuais individuais, visibilidade de módulos e chat MYX temporário via MYX CORE; não existe persistência de chat nem execução de ações externas nesta interface.

Objetivo: reunir assistente, ferramentas, agentes e painéis num único workspace MYX.

- Workspace visual personalizável por usuário e função.
- Painéis modulares: visão geral, Code Studio, tarefas, agentes, integrações e observabilidade.
- Chat MYX integrado aos dados autorizados do workspace.
- A mesma identidade e navegação web/mobile, com comandos ! no Discord como interface complementar.
- Permissões consistentes entre painel, API, agentes e comandos.
- Histórico de tarefas verificável, exportável e apagável conforme as políticas do sistema.
- Modo seguro por padrão: leitura primeiro, alterações com aprovação, operações irreversíveis com confirmação explícita.

## Critérios para declarar uma versão concluída

1. Código integrado por PR e revisão de alterações.
2. CI verde para compilação, testes unitários, contratos e frontend.
3. Testes de autenticação, autorização, isolamento entre usuários e tratamento de erros.
4. Deploy identificado por commit e verificado nos logs/health checks.
5. Teste funcional no serviço real, sem expor segredos.
6. Documentação atualizada e procedimento de rollback conhecido.

Uma etapa no roadmap ou uma variável configurada não significa que um serviço esteja conectado. O estado só muda para concluído após evidência de execução real.
