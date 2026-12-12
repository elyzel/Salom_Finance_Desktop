# Inventário e revisão de limpeza — Fase 0

Data: 12/12/2026. Inspeção da árvore de trabalho; nenhum arquivo foi removido ou movido.

## Inventário observado

- Git: `.git/` presente; branch `main` limpa no início da inspeção, HEAD `b837f11` (`Atualização aos Clientes para Interface Web`). Há um commit local, mas a existência de commit não torna segura a remoção de dados.
- Aplicação web: `app.py`, `templates/`, Flask e arquivos para parser/importação, regras e exportação.
- Aplicação desktop: `main.py`, `views/`, launcher `KetFinance.bat`, modelos/controllers/utilitários compartilhados.
- Dados e artefatos: `dados_financeiros.json` rastreado pelo Git, `metas_orcamento.xlsx`; nenhum arquivo `ket_finance.db` encontrado nesta árvore.
- Documentação e configuração: README, ARCHITECTURE, DOCS, LIMPEZA, CHANGELOG_CORRECOES, RELATORIO_REVISAO, TROUBLESHOOTING, Dockerfile e docker-compose.
- Na árvore verificada não foram encontrados `__pycache__`, `.pyc`, `.venv`/`venv`, `node_modules`, `build/`, `dist/`, logs ou arquivos temporários. Nenhuma pasta `Relatorios_*` foi encontrada. O inventário não inclui arquivos fora do projeto que possam ser referenciados por `KET_DB_PATH`.

## Candidatos à remoção

| Arquivo/pasta | Motivo potencial | Evidência de não uso | Risco | Recomendação |
|---|---|---|---|---|
| Nenhum candidato seguro nesta fase | Não há lixo de build/cache/log/temporário observado. O código desktop segue citado pelo README e launcher; o app web usa os módulos compartilhados. | Não há evidência suficiente de que qualquer fonte ou artefato do projeto seja dispensável. | Alto para código/data sem confirmar referências e base ativa. | Não remover; reavaliar após migração aprovada e repetir inventário na Fase 6. |

## Itens protegidos ou retidos

- `dados_financeiros.json`: protegido pelo pedido e ainda rastreado no Git. Não alterado; `.gitignore` não afeta arquivos já rastreados. Planejar remoção do versionamento e eventual substituição dos dados por fixture fictícia somente em etapa aprovada, depois de backup e revisão do histórico.
- Bancos, backups e relatórios: nenhum banco local ou `Relatorios_*` foi localizado nesta árvore; não procurar/remover fora dela sem saber o caminho configurado. `metas_orcamento.xlsx` foi mantido por poder conter dados do usuário.
- Desktop: manter inteiro até a aprovação da migração; só depois considerar consolidá-lo em `legacy/`.
- `.git`, `.env` e licença: não tocar.

## Documentação antiga sobre limpeza

`LIMPEZA.md` registra remoções passadas de arquivos que não existem na árvore atual. Essa lista não prova que os arquivos remanescentes estejam sem uso. `ARCHITECTURE.md`, `DOCS.md` e README divergem do estado observado; são documentação a corrigir, não lixo a apagar.

## Confirmações antes de qualquer limpeza futura

Exigir cópia completa atualizada, confirmar commit/estado limpo, verificar referências e uso, classificar dados pessoais, apresentar lista concreta para aprovação e então limpar apenas a lista aprovada. Após limpeza aprovada, atualizar `.gitignore`, iniciar a aplicação e executar os testes solicitados na fase. Nenhum desses passos de limpeza foi realizado agora.
