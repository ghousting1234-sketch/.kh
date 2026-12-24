# JARVIS GENESIS 2.6 — File Forge

## Escopo implementado

- Nova aba `Arquivos` na Hub Android.
- Importação através do seletor de documentos do Android (`ACTION_OPEN_DOCUMENT`), permitindo múltipla seleção.
- Cópias dos documentos selecionados guardadas em `filesDir/file-forge`, com nome normalizado e ID aleatório.
- Criptografia local AES-GCM por arquivo com chave não exportável do Android Keystore.
- Listagem, tamanho legível e remoção individual com confirmação.
- Exportação ZIP com `ACTION_CREATE_DOCUMENT`, respeitando o destino escolhido pela pessoa.
- `manifest.json` registra formato, data, nome final, tamanho e SHA-256 por arquivo.

## Limites

- Até 20 arquivos no espaço File Forge.
- Até 2 MiB por arquivo e 20 MiB totais.
- Arquivos vazios são recusados.
- Nomes de entrada são reduzidos a nomes simples, sem caminho ou caracteres de controle.
- Colisões de nomes no ZIP recebem sufixos numéricos; o nome `manifest.json` fica reservado para o manifesto.
- A importação não salva permissões persistentes de URI: os bytes são copiados imediatamente após a seleção.
- Nenhuma permissão ampla `READ_EXTERNAL_STORAGE` / `MANAGE_EXTERNAL_STORAGE` foi adicionada.
- Nenhum conteúdo é enviado ao Core remoto nesta fase.

## Segurança e privacidade

O aplicativo lê somente URIs que o usuário escolheu no seletor nativo. Os bytes são copiados para diretório privado do app e protegidos em repouso por AES-GCM com chave Android Keystore. A geração do ZIP descriptografa os arquivos apenas em memória durante a exportação e grava no URI de destino escolhido. O app não extrai ZIPs, não executa arquivos e não faz varredura do armazenamento.

## Verificação pendente

O workflow deve reconstruir as camadas 2.3–2.5, aplicar o patch 2.6, rodar a suíte backend e compilar `assembleDebug`. Ainda é necessário instalar o APK em Android 11 / Moto G20 e testar importação múltipla, remoção e exportação no dispositivo físico. CI verde não substitui esse teste manual.
