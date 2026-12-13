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

## Estado da Fase 2

Implementadas as telas de contas e categorias e o fluxo de lançamentos: receitas, despesas, transferências entre contas, divisão exata de centavos em parcelas, agendamentos, realização, edição e exclusão com reversão correta dos saldos. Leituras e alterações financeiras são isoladas por usuário; alterações exigem CSRF. Sete testes automatizados e o build de produção do frontend passaram. A base local permanece sem dados importados até a etapa explícita da Fase 1.

## Estado da Fase 3

Implementados orçamento por mês (receita fixa, despesas fixas nomeadas, investimento planejado e sobra planejada) e painel com saldo das contas, receitas e despesas confirmadas, sobra realizada, evolução diária, despesas por categoria, comparação com o orçamento, parcelas e próximos agendamentos. Transferências e agendamentos ficam fora dos totais realizados. O orçamento é isolado por usuário e período. O painel informa saldo em contas; investimentos e patrimônio consolidado dependem da Fase 5. As classificações de despesas fixas e variáveis ainda não existem nos lançamentos, então o painel compara despesas realizadas totais ao plano de despesas fixas sem afirmar que são a mesma classificação.

## Estado da Fase 4

Implementada a leitura de OFX/QFX, CSV e PDF com texto selecionável, prévia sem persistência, revisão de data/descrição/valor/tipo/categoria/conta, confirmação explícita, identificação de duplicados por FITID ou impressão digital dos campos e importação idempotente por usuário. Transferências identificadas podem ser revisadas com conta de destino. Correções podem virar regras locais de descrição e categoria, reaplicadas nas próximas prévias. PDFs escaneados por imagem ainda não têm OCR. Os testes usam apenas arquivos e dados fictícios. A IA fica para depois da conclusão de todas as fases do projeto.
