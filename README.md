# JARVIS GENESIS 3.5.0 — Control Center (Phase 16)

O projeto mantém o nome oficial **JARVIS GENESIS**. A versão de produção permanece 3.4.1 até que a Phase 16 passe pela revisão, integração e implantação.

## Phase 16 — Control Center & Provider Gateway

A branch `jarvis-genesis/phase-16-control-center` prepara:
- Dashboard administrativo responsivo em `/console`.
- Autenticação administrativa separada por `JARVIS_CONTROL_TOKEN`; a interface fecha o acesso se o segredo não estiver configurado.
- Ajustes validados do motor aplicados em runtime e persistidos criptografados.
- Adaptador de API OpenAI-compatible para texto, SSE e imagens autorizadas.
- Chaves guardadas no servidor, sem retorno ao navegador ou inclusão no APK.
- Teste de catálogo de modelos sem executar geração de texto nem enviar prompts.

O provedor externo permanece desativado até o operador configurar endpoint, modelo e chave e optar explicitamente por aplicar. APIs externas podem cobrar pelo uso. A presença do modelo no catálogo não comprova suporte a imagens.

## Validação

- Testes locais do backend: 63 aprovados.
- Python compileall e sintaxe JavaScript: aprovados.
- GitHub Actions valida a reconstrução das camadas, testes backend, build Docker e APK debug.
- A versão 3.5.0 ainda não foi implantada em produção; o CI remoto está sendo reexecutado após uma correção de empacotamento.

## Recursos protegidos

Preserve o volume persistente `myx-frs-data` em `/mnt/frs-data`. O projeto separado `Discord.bot` não faz parte do JARVIS e não deve ser alterado. Nunca coloque `JARVIS_CONTROL_TOKEN`, chaves de API, códigos de pareamento ou tokens em commits, APKs, HTML ou logs.
