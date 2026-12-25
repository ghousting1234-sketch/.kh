# JARVIS GENESIS — Master Specification

**Documento central de continuidade técnica.** Esta especificação é a fonte de verdade para os chats e frentes de desenvolvimento do JARVIS GENESIS. Quando houver divergência com uma ideia antiga, prevalecem o código existente, os testes e as decisões aprovadas aqui registradas.

## 1. Identidade e diretrizes

- **Nome oficial:** JARVIS GENESIS.
- **Produto:** um único assistente Android com um núcleo de inteligência e serviços de suporte; não dividir em bots ou aplicativos independentes.
- **Intelligence:** Hybrid.
- **Autonomy:** Supervised.
- **Priority:** All.
- **Plataforma inicial de aceitação:** Android 11+, com teste físico obrigatório no Moto G20.
- **Idioma principal da interface:** português brasileiro.
- **Provedor online pretendido:** TurboRouter, com os modelos FABLE e OPUS sujeitos à configuração real da conta e ao teste de conectividade.
- **Diretriz de segurança:** ações externas e operações de consequência exigem autorização explícita. Não interpretar aprovação de um plano como autorização para executar todas as etapas sem as confirmações previstas.

## 2. Repositório e proteção de escopo

- **Repositório:** `ghousting1234-sketch/.kh`.
- **Branch de desenvolvimento desta integração:** `jarvis-genesis/phase52-master-intent-orchestrator`.
- **PR de integração:** #52, ainda em revisão/validação.
- **A branch `main` não deve receber novas integrações enquanto os checks, revisão e gates de aceitação estiverem pendentes.**
- Preserve o volume Railway `myx-frs-data` em `/mnt/frs-data`. Não apagar, recriar ou migrar esse volume como parte de uma fase Android.
- O repositório `Discord.bot` é outro projeto. Não editar, renomear, implantar nem usar como destino de alterações do JARVIS.
- Nunca colocar API keys, tokens, códigos de pareamento, prompts privados, dados pessoais, conteúdo de conversa ou segredos em código, commits, README, relatórios ou logs.

## 3. Arquitetura lógica

### 3.1 Aplicativo Android
Responsável pela interface e pelas capacidades locais: conversas, Mini Chat flutuante, sessões, memória, projetos, pesquisa, ferramentas, fluxos, laboratório de dados, voz, tela compartilhada e painel de comando. Preferências e dados sensíveis do dispositivo devem usar os armazenamentos cifrados existentes; a chave local é protegida pelo Android Keystore.

### 3.2 JARVIS Core (API)
Serviço backend autenticado por dispositivo. Centraliza conversas e operações remotas com escopo por dispositivo/projeto/sessão, valida contratos de resposta, registra diagnósticos sanitizados e intermedeia pesquisa, planejamento e ferramentas. O cliente Android deve usar o endpoint HTTPS configurado e validado, não um domínio placeholder.

### 3.3 Neural Core e provedores
A camada de inteligência usa um contrato compatível com respostas OpenAI, com normalização de texto/multimodal e streaming. O estado de configuração de um provedor não prova que ele está online: chamadas reais, credenciais e modelo devem ser testados. O fallback não pode misturar silenciosamente respostas depois que uma resposta remota começou a ser entregue.

### 3.4 Persistência e isolamento
Sessões, memórias, projetos, pesquisas, arquivos, permissões e execuções são isolados por dispositivo e, quando aplicável, por projeto/sessão. Memória contextual de projeto começa desligada e só é ativada explicitamente. Desativar recuperação de memória não apaga registros; excluir projeto segue as regras de exclusão e desvinculação documentadas nas fases implementadas.

### 3.5 Sandbox
O runner Python é um serviço separado do Core. Não recebe segredos nem o volume persistente do Core. A imagem de CI testa limites e isolamento; isso não substitui deploy separado, hardening real, isolamento de rede/filesystem/capabilities e testes adversariais antes de qualquer utilização em produção.

## 4. Capacidades implementadas por fase

> Os status abaixo refletem registros do repositório e da PR. “CI PASS” significa apenas que a execução indicada passou; não significa aceite físico ou prontidão de produção.

| Fase | Capacidade | Status / limite conhecido |
|---|---|---|
| 31–34 | Conversas, memória remota, contrato de resposta, diagnósticos e sincronização de sessão | Base implementada; workflows anteriores registram testes aprovados. |
| 35 | Memória por projeto, classificação de lembranças e vínculo de conversa | Implementada; recuperação contextual começa desligada. |
| 36 | Captura de tela resiliente a rotação e mudança de resolução | Implementada; captura usa MediaProjection, ImageReader e limite de taxa. **O Mini Chat ainda aparece nos pixels capturados; instrução textual ao modelo para ignorá-lo não é remoção visual.** |
| 37 | Registro de pesquisa e referências | Implementado; referência manual começa como NÃO VERIFICADA. |
| 38 | Grafo de tarefas e aprovação supervisionada | Planos de 1–30 etapas com dependências acíclicas; a fase cria e aprova planos, não executa comandos genéricos. |
| 39 | Code Forge | Arquivos de texto por projeto, versões e diff; não executa código. |
| 40 | Sandbox | Runner separado; requer implantação endurecida e testes adversariais antes de produção. |
| 41 | Revisão por passes | Passes de arquitetura, segurança e verificação usam o mesmo Neural Core configurado; não são agentes independentes nem executam ferramentas. |
| 42 | Perfil de voz | Pitch/velocidade e seleção best-effort de voz pt-BR instalada. Não é voz proprietária nem clonagem de voz. |
| 43 | Data Lab | Análise local de CSV e arrays JSON. XLSX e geração de mídia não estão configurados nesta fase. |
| 44 | Hardening | Headers de segurança, no-store em rotas autenticadas e Android 4.4.0 / code 50. |
| 45 | Pesquisa com páginas consultadas | Allowlist explícita de domínios HTTPS; redirecionamentos recusados, limites de tamanho/ritmo e metadados cifrados. Não é crawling geral. |
| 46 | Síntese documental | Síntese extrativa/determinística de páginas realmente consultadas, com citações. Ausência de evidência não prova falsidade. |
| 47 | Mapa de afirmações/evidências | Sugere trechos candidatos com citações; exige revisão humana, sem veredito automático verdadeiro/falso. |
| 48 | Catálogo de ferramentas autorizadas | Catálogo fechado e versionado; ferramentas desconhecidas, shell arbitrário, HTTP genérico e acesso a credenciais são bloqueados. |
| 49 | Execução supervisionada | Handlers internos fixos, autorização prévia e segunda confirmação literal; cada autorização é consumida uma vez. |
| 50 | Workflows supervisionados | Fluxos de até 20 etapas usando ferramentas fixas; cada etapa exige autorização e confirmação próprias. Sem autoexecução, repetição ou paralelismo automático. |
| 51 | Endpoint móvel e provedor online | Android configura/valida endpoint HTTPS, persiste URL cifrada e testa resposta real do provedor antes de trocar configuração. Requer endpoint, credenciais e modelo válidos. |
| 52 | Master Intent Orchestrator / Command Center | Classifica pedidos, valida escopo por sessão/projeto, preserva restrições, sinaliza ambiguidade e expõe disponibilidade/limitações de capacidades. Converte pedidos claros em plano supervisionado; não executa plano automaticamente. Android 4.12.0 / versionCode 58. |
| 53 | Brain Dashboard + Local-first Privacy + Reactor HUD | Cérebro autenticado somente leitura com telemetria de provedor/modelo, inferência, memória/sessões, visão, capacidades, planos/workflows; roteamento local-first para marcadores sensíveis com fallback Ollama e HUD nativo. Não executa planos nem altera código automaticamente. Android 4.13.0 / versionCode 59. |
| 54 | Ranked Context Memory | Ranking lexical BM25-style local, escopo de dispositivo/projeto e respeito a memory_enabled; sem embeddings ou envio de memória a provedor remoto. Android 4.14.0 / versionCode 60. |
| 55 | Contextual Conversation Recall | Recuperação lexical de mensagens antigas relevantes sob orçamento, preservando mensagens recentes/cronologia e fallback por recência. Android 4.15.0 / versionCode 61. |
| 56 | Complete-turn Recall | Recupera turnos user/assistant completos quando cabem no orçamento; mensagens sem par permanecem unidades individuais. Android 4.16.0 / versionCode 62. |
| 57 | Multimodal Privacy & Screen Consent | Captura privada por padrão; usa visão local quando configurada e só autoriza envio de quadros ao provedor remoto mediante `allow_remote_screen_vision` explícito. Contratos `/v1/chat` e `/v1/chat/stream` exigem `include_screen` junto do consentimento remoto; Mini Chat e wake-word propagam a mesma preferência. Android 4.17.0 / versionCode 63. |

## 5. Limites que não devem ser apresentados como recursos prontos

Até haver implementação, configuração e testes específicos, não anunciar como concluído:
- pesquisa web irrestrita, crawling geral ou “132 conectores” ativos;
- um diretório fixo de milhares de sites com consulta garantida;
- vários agentes independentes com modelos separados;
- terminal/shell geral, execução arbitrária de código ou escrita irrestrita;
- controle irrestrito do Android ou automação sem confirmação;
- geração de imagem/vídeo sem provedor configurado;
- voz proprietária/clonada;
- deploy Railway de produção, APK release assinado ou compatibilidade física comprovada.

O registro de capacidades do Command Center deve informar `available`, `limited` ou `not_configured` conforme a configuração e a evidência real, nunca inferir disponibilidade pela existência de uma tela ou classe de código.

## 6. Problemas e pendências conhecidos

1. **Aceite visual do Mini Chat:** a janela flutuante é translúcida e arrastável, mas a captura atual ainda inclui seus pixels. A próxima implementação de visão deve resolver isso de forma verificável no Android 11 sem ocultar o conteúdo do aplicativo que está atrás do overlay. Não considerar uma instrução textual ao modelo como solução.
2. **Teste físico:** validar permissões, MediaProjection, overlay, rotação, teclado, áudio, segundo plano, reconexão e consumo no Moto G20 / Android 11.
3. **Provedor live:** configurar endpoint Core HTTPS e credencial TurboRouter fora do código; testar FABLE e OPUS com resposta real e sem expor a chave.
4. **Produção do sandbox:** implantar isoladamente, com rede/filesystem/capabilities reduzidos e testes adversariais; não ligar ao Core por simples conveniência.
5. **Release:** preparar APK assinado apenas depois de CI, teste autenticado end-to-end, aceite físico e plano de rollback.
6. **Pipeline de fonte:** a cadeia antiga de patches compactados da Phase 51 apresentou corrupção em CI. A branch da Phase 52 foi alterada para restaurar a fonte da Phase 51 a partir do artefato de inspeção de uma execução bem-sucedida e aplicar apenas o patch da Phase 52. Essa solução ainda precisa passar pelo CI da Phase 52 e depende da retenção do artefato de origem.

## 7. Estado de validação conhecido (25/12/2026)

- A PR #51 possui uma execução de CI bem-sucedida, run `51733680839`, que gerou o artefato `jarvis-genesis-phase51-source-inspection`. Esse artefato foi recuperado como base de fonte da Phase 51.
- A execução antiga `51732809537` falhou na reconstrução do patch da Phase 51 com `xz: (stdin): Compressed data is corrupt` e `patch unexpectedly ends in middle of line`; os testes seguintes foram ignorados.
- A Phase 52 foi validada nas execuções `51736264983` e `51736271912`: reconstrução, backend, sandbox, APK debug, SHA-256, Core Docker, runner Docker e smoke test — PASS.
- Phase 53 foi implementada no fonte reconstruído da Phase 52 e empacotada em `.jarvis-overlay/phase53-brain-observability.patch.xz.b64`. O workflow aplica o patch após o hotfix da Phase 52 e valida o SHA-256 antes de aplicar.
- Validação local da Phase 53: `compileall`, 168 testes backend, 9 testes do runner, `git diff --check` e dry-run do patch sobre a base Phase 52 — PASS.
- A Phase 53 combina o Brain Dashboard original da Phase 52 com o roteamento local-first e Reactor HUD; o workflow usa o patch combinado verificado por SHA-256.
- A Phase 57 foi implementada sobre a linha 53–56 preservando a aba Cérebro: consentimento para visão remota desligado por padrão, fallback local preferido e permissão propagada nos caminhos de chat/voz. A CI separada da Phase 57 (run `51743925874`) passou com backend, sandbox, APK Debug, checksum, Docker e smoke test; a PR #64 executa a validação ponta a ponta da combinação 53–57.
- As Phases 54–56 foram integradas na PR #62, branch `jarvis-genesis/phase53-56-mainline-integration`, commit de código validado `59ad654b39b5e4d41332b46ff7c0a13d99c417c0`.
- CI integrado #542, run `51742296522`: reconstrução, aplicação dos overlays, testes backend/sandbox, APK Debug, SHA-256, artefatos, Docker Core/runner e smoke test isolado — **SUCCESS em todas as etapas**.
- O painel Cérebro usa endpoint autenticado `GET /v1/brain/overview`, somente leitura e escopado ao dispositivo. Exibe status real de provedor/modelo/visão, telemetria, memória/sessões, erros sanitizados, capacidades, planos e workflows. Não alega ver GitHub Actions, fazer correções autônomas ou executar planos.
- A PR #64 (`jarvis-genesis/phase57-integrated-brain-consent`) contém a integração combinada 53–57; CI integrado ainda em execução no registro desta revisão. O APK Debug Phase 57 isolado passou no run `51743925874`, mas a validação final combinada precisa passar separadamente.
- Ainda não há aceite físico Moto G20/Android 11, APK release assinado, chamada live autenticada com TurboRouter ou deploy de produção declarado. O APK Debug integrado é o artefato `17832040658` (1.071.829 bytes; SHA-256 `ed2545f10611af02ebb4b9889eb4705710ddbc2c471130ac82886a71cdd19da2`); fonte reconstruída `17831617980`.
- O sandbox continua serviço separado e exige isolamento de produção e testes adversariais antes de uso real.

## 8. Protocolo obrigatório para os três chats

Antes de propor ou implementar uma fase:
1. Ler este documento e consultar o código atual da branch de desenvolvimento.
2. Trabalhar na mesma branch e PR ativas quando o escopo for o mesmo; não abrir outra PR nem criar uma segunda implementação do cérebro.
3. Conferir o último commit e o diff antes de editar. Se outro chat alterou os mesmos arquivos, preservar as alterações e integrar por patch pequeno, sem sobrescrever silenciosamente.
4. Escolher uma área delimitada; não recriar módulos que já existem.
5. Separar claramente **ideia**, **implementado**, **testado localmente**, **CI aprovado** e **aceito no aparelho/produção**.
6. Ao concluir, registrar arquivos alterados, interfaces/API afetadas, migrações, testes executados, resultados exatos e limitações.
7. Atualizar esta especificação quando uma decisão, contrato, fase ou status mudar; nunca apenas acrescentar ideias sem evidência.
8. Não fazer deploy, mesclar na `main`, apagar dados ou ampliar permissões de execução sem os gates e aprovações exigidos.

### Modelo de relatório de cada chat

- **Escopo da fase:**
- **Estado inicial verificado:**
- **Arquivos alterados:**
- **Comportamento implementado:**
- **Testes executados e resultado:**
- **CI / APK / Docker:**
- **Teste físico / produção:**
- **Pendências e riscos:**
- **Atualização necessária nesta especificação:**

---
**Regra principal:** JARVIS GENESIS permanece um único produto, com uma única fonte de verdade. A ambição pode crescer; as afirmações de conclusão só crescem junto com evidência verificável.
