# JARVIS GENESIS — Phase 21: Vínculo Android e Slider de navegação

## Alterações
- O cartão **VINCULAR DISPOSITIVO ANDROID** foi movido para o início da aba Ajustes, logo abaixo do status do núcleo.
- O pareamento continua usando o código único gerado em **Centro de Controle > Segurança** e o endpoint existente; a chave administrativa não é gerada nem exposta pelo APK.
- Foi adicionado um Slider vertical ciano na borda direita da área de controles. Ele acompanha a rolagem e pode ser arrastado para navegar.
- Todas as abas do painel agora usam a mesma área rolável; a lista do File Forge deixou de ter uma rolagem interna separada.
- Versão Android: **3.6.1**, versionCode 38.

## Preservado
- Pareamento de uso único, autenticação por token de dispositivo e limite de tentativas.
- Uma única API Key TurboRouter compartilhada entre FABLE e OPUS, armazenada criptografada no servidor.
- Histórico, configurações, volume persistente e projeto separado Discord.bot.

## Testes
- python -m compileall -q app tests: aprovado.
- python -m unittest discover -s tests -v: **72 testes aprovados**.
- A compilação Kotlin/Android, geração do APK e build Docker ainda dependem do resultado do GitHub Actions da Phase 21.
