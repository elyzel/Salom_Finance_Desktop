# Regras de negócio levantadas

## Implementadas ou parcialmente observadas no legado

- Tipos de transação no controller: Receita, Despesa e Transferência.
- Lançamento agendado não altera saldo ao ser criado.
- Parcelamento cria lançamentos mensais, cada um com o valor integral informado; requer validação de arredondamento e regra de última parcela.
- Transferência debita a origem e credita o destino.
- Resumo mensal atual soma receitas e despesas; saldo é receitas menos despesas. Transferências não entram nessas somas.
- Orçamento mensal existe na aplicação Flask em rota `/orcamento`, com receita, itens fixos e destinações. As telas desktop têm uma função distinta de metas percentuais por categoria.
- Importação OFX/CSV/PDF, revisão e regras de classificação existem parcialmente no código atual. O prompt de destino prioriza PDF apenas na última fase.

## Regras alvo confirmadas pelo plano, ainda não garantidas pelo legado

- Guardar dinheiro em centavos inteiros; conversão de/para R$ apenas na fronteira de interface/importação/exportação.
- Sobra realizada = receitas − despesas fixas − despesas variáveis − investimentos, com transferências e aplicações não duplicadas como despesa.
- Sobra planejada = receita fixa − despesas fixas − investimento planejado.
- Percentual da despesa = valor ÷ receita fixa × 100; se a receita não existir, exibir traço.
- Patrimônio líquido = saldos das contas + investimentos − dívidas/faturas/parcelas a pagar.
- Progresso da meta = valor guardado ÷ alvo, exibido entre 0% e 100%; armazenar os aportes em histórico.
- Agendamentos não alteram saldos atuais.
- Importação só grava após revisão e confirmação; duplicados não podem ser importados novamente. Texto de extrato é dado não confiável, nunca instrução.
- IA opcional e desativada por padrão; se habilitada, enviar somente descrição sanitizada e tipo, nunca dados de conta ou pessoa.

## Cálculos ativos na Fase 3

- Orçamento mensal é guardado em linhas separadas por usuário e período `AAAA-MM`; os valores permanecem em centavos inteiros.
- Sobra planejada = receita fixa planejada − despesas fixas planejadas − investimento planejado.
- Percentual da despesa fixa planejada = valor da linha ÷ receita fixa planejada × 100; sem renda, a interface mostra um traço.
- No painel, receitas e despesas realizadas somam somente lançamentos confirmados do período. Transferências não entram como renda ou gasto e agendamentos ficam fora dos realizados.
- A sobra realizada exibida na Fase 3 = receitas confirmadas − despesas confirmadas. Movimentos de investimento ainda não existem na interface web e serão integrados quando a Fase 5 for executada.
- O gráfico diário e as despesas por categoria usam os mesmos lançamentos confirmados incluídos nos totais do painel.
- O saldo atual exibido no painel soma os saldos das contas não arquivadas. Ainda não é patrimônio líquido consolidado, pois investimentos e dívidas estão fora do escopo implementado até a Fase 5.

## Importação de extratos na Fase 4

- São aceitos OFX, QFX e CSV até 5 MB; o parser limita a leitura a 10.000 lançamentos e a confirmação a 1.000 linhas por operação.
- A prévia é processada em memória e não grava lançamentos. O saldo só muda após a confirmação explícita.
- OFX usa FITID quando disponível; sem FITID, e para CSV, a chave combina usuário/conta, data, tipo, valor em centavos e descrição normalizada. A chave única por usuário torna uma reimportação idempotente.
- Duplicatas prováveis começam desmarcadas. Como dois movimentos legítimos podem compartilhar a mesma data, descrição e valor, a usuária pode marcar uma duplicata para importá-la conscientemente; o Salom guarda uma chave alternativa para que reimportar o extrato original continue detectando-a.
- Uma transferência importada precisa de conta de destino; sem classificação como transferência, o movimento precisa de categoria compatível com receita ou despesa.
- Regras locais são aplicadas antes da revisão e nunca sobrepõem a edição confirmada. Uma regra nova só é guardada se for marcada na revisão; regras não enviam dados a serviços externos.
- A IA permanece desativada até a escolha explícita de um provedor. Nenhuma descrição de extrato é enviada para a nuvem nesta fase.

## Regras que precisam de reconciliação

O legado guarda valores como `float`/SQLite `REAL`; contas também têm saldos persistidos e o recalculador os deriva do histórico conhecido. Investimentos CDB e ações não são necessariamente movimentos sincronizados com as contas. A definição de despesas fixas/variáveis, pagamentos de cartão, dívidas e tratamento de estornos deve ser fixada antes de portar os cálculos. Não presumir que um saldo zero no JSON significa que o SQLite está vazio ou vice-versa.
