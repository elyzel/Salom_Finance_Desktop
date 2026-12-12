# Roadmap proposto

| Fase | Entrega | Critério de aceite |
|---|---|---|
| 0. Diagnóstico | Inventário, arquitetura, modelo, regras, riscos, limpeza e plano | Plano e decisões aprovados |
| 1. Fundação | Estrutura web, SQLite/Alembic, API, login, layout e migração inicial | Contagens, saldos e totais reconciliados com a fonte aprovada |
| 2. Lançamentos | Contas, categorias, receitas, despesas, transferências, parcelas e agendamentos | Fluxo diário funcional e valores consistentes |
| 3. Orçamento e início | Planejamento mensal, dashboard, previsto x realizado | Totais iguais aos lançamentos e regras aprovadas |
| 4. Importação | OFX/CSV, duplicados, regras, revisão e integração de IA opcional | Reimportação não cria duplicados; confirmação explícita antes de gravar |
| 5. Metas e patrimônio | Aportes, investimentos, snapshots e relatórios | Visões diária, mensal, semestral e anual disponíveis |
| 6. Acabamento | Responsividade, acessibilidade, exportações, backup, PDF, limpeza final e inicialização | Instalação local por um comando e recuperação validada |

Trabalhar uma fase por vez. Ao concluir cada fase, entregar resumo, como conferir e pendências, e aguardar aprovação antes de iniciar a seguinte. O desktop atual só pode ser proposto para remoção após a aprovação da migração.

## Estado da Fase 1

A estrutura web, schema inicial, autenticação e layout base estão implementados. A migração do JSON está pronta e foi exercitada com dados fictícios. A importação para a conta real ainda depende da criação da conta local pela usuária; a base JSON original permanece intacta. O SQLite legado não foi encontrado na pasta do projeto nem indicado por `KET_DB_PATH` nesta sessão.
