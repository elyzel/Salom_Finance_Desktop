# Aplicações anteriores preservadas

Esta pasta guarda o app desktop CustomTkinter e a aplicação web Flask anteriores ao Salom Finance. Seus módulos e documentação foram movidos integralmente para cá; `dados_financeiros.json` e arquivos de dados pessoais permanecem na raiz e não foram alterados.

O app desktop pode ser iniciado a partir desta pasta com `python main.py` depois de instalar `legacy/requirements.txt`. O Flask anterior pode ser executado com `flask --app app run --host 127.0.0.1` no diretório `legacy`.

O banco SQLite antigo não foi encontrado nesta árvore. O Flask antigo escuta em `127.0.0.1` quando iniciado pelo comando acima; não use o `app.run()` de depuração incluído no arquivo antigo fora de um ambiente isolado.
