# Plano de migração e riscos

## Estratégia

1. Identificar e congelar fontes: preservar o JSON original, localizar o arquivo SQLite ativo configurado por `KET_DB_PATH` e registrar versões/checksums; não escrever na fonte durante extração.
2. Mapear os dois formatos em uma área de staging protegida, sem enviar dados para nuvem. Resolver conflitos e duplicatas por ID e assinatura revisável.
3. Definir o modelo SQLAlchemy/Alembic com centavos inteiros e `usuario_id`; criar usuário local e importar tudo em transação para uma base nova.
4. Comparar contagem, totais por tipo/período/conta, saldos, parcelas, metas, CDB e ações; documentar diferenças antes de ativar a aplicação nova.
5. Manter desktop e base antiga disponíveis em `legacy/` até aprovação explícita da migração.

## Bloqueadores identificados

- `dados_financeiros.json` existe e está rastreado pelo Git apesar de `.gitignore` listar o nome. A regra de ignore não remove arquivo já rastreado.
- O arquivo SQLite não está nesta pasta, mas o código atual o abre como base operacional por padrão; também pode ser apontado por `KET_DB_PATH`. É necessário descobrir sua localização e confirmar qual conjunto contém os dados atuais antes de migrar.
- README diz JSON e 100% offline; código web atual diz SQLite. Nenhum dos dois textos, por si só, prova qual fonte contém o estado mais recente.
- Schema atual usa `REAL`; orçamento e imports incluem caminhos adicionais que o JSON não cobre.
- A pasta `legacy/` não existe ainda. A movimentação do código deve preservar caminhos/imports até a nova aplicação estar isolada.

## Riscos e mitigação

| Risco | Mitigação proposta |
|---|---|
| Perder ou duplicar lançamentos por migrar JSON e SQLite juntos | Confirmar fonte oficial, usar staging, IDs de origem, deduplicação e reconciliação revisável |
| Divergência de saldos por ajustes históricos | Comparar saldo armazenado e saldo recalculado por conta; relatar diferença e pedir regra |
| Arredondamento ao converter `REAL` para centavos | Conversão decimal explícita e relatório de resíduos por registro antes do commit |
| Expor dados financeiros | Não colocar dados reais em testes/docs; backup local e acesso restrito; IA desligada |
| Migrar estado de orçamento/importação incompleto | Inventariar cada tabela SQLite e definir conversão/arquivo antes de ativar |
| Perder história patrimonial não registrada | Marcar períodos aproximados e não inventar snapshots sem origem verificável |

## Cópias de segurança feitas antes do diagnóstico

Foi copiada a pasta completa do projeto, incluindo `.git`, para a pasta de visualizações do Codex `SalomFinance-backup-20261212`, e uma cópia separada do JSON foi colocada nela como `dados_financeiros.json.copia-separada`. SHA-256 do JSON original e das duas cópias foi igual no momento da cópia. Essa cópia fica fora do repositório e não deve ser publicada.

## Estado da Fase 1

O pedido para executar a Fase 1 confirma o uso do JSON como fonte de migração desta etapa. A conta de destino é criada pela usuária no app; o script não pede senha nem a armazena em linha de comando. A prévia e os testes fictícios passaram. A importação real aguarda o endereço de e-mail da conta recém-criada. O SQLite antigo não foi localizado nesta pasta nem por `KET_DB_PATH`, então não foi incorporado nem sobrescrito.
