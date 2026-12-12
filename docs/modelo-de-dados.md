# Modelo de dados: legado e destino

## O que existe no SQLite atual

`models/database.py` cria as tabelas `contas`, `transacoes`, `metas`, `acoes`, `cdb`, `metas_orcamento`, `orcamento_planejado`, `orcamento_planejado_itens`, `meta_investimentos`, `investimentos_movimentos`, `regras` e `importacao_rascunhos`. Valores são `REAL`, e as tabelas não têm `usuario_id`. Não há migrations versionadas; o schema é criado por `CREATE TABLE IF NOT EXISTS` na inicialização.

## O que existe no JSON legado

O formato contém contas e saldos, transações, metas, ações, CDB, meta global de investimentos e percentuais de orçamento. Transações guardam data como texto `dd/mm/aaaa`, valores decimais, tipo, categoria, descrição, conta, flags de agendamento/parcelamento e conta destino. O formato não representa diretamente histórico de aportes de metas, snapshots patrimoniais mensais, usuários, recorrências estruturadas, importações, nem todos os campos de planejamento que existem no SQLite. Não registrar neste documento conteúdo ou valores da instância pessoal.

## Modelo inicial recomendado para a web

- `usuarios`: identidade e hash Argon2id; sem senha em texto claro.
- `contas`, `categorias`: configurações pertencentes ao usuário.
- `lancamentos`: tipo, data, valor_centavos, conta, categoria, descrição, estado e campos de transferência.
- `grupos_parcelas`, `recorrencias`: origem e calendário de parcelas/agendamentos.
- `orcamentos` e `itens_orcamento`: período, receita planejada, despesas e destinações.
- `metas` e `aportes_meta`: alvo e histórico imutável de aportes/resgates.
- `investimentos` e `movimentos_investimento`: posição e histórico de movimentação.
- `snapshots_patrimonio`: fotografia por data, com componentes e origem dos valores.
- `importacoes` e `regras_categorizacao`: arquivo/revisão, identificadores contra duplicidade e regra aprendida.

Toda tabela de dados do usuário deve ter `usuario_id`, chaves estrangeiras e índices compostos que incluam o proprietário onde fizer sentido. Segredos e sessões não pertencem aos dados exportados. Definir estratégia de exclusão e unicidade por usuário antes de implementar.

## Pontos a decidir na modelagem

1. Localizar o SQLite usado pelo app e decidir se é a fonte oficial ou se o JSON deve ser migrado isoladamente. Não somar os dois conjuntos sem deduplicação e reconciliação.
2. Reconciliar saldos armazenados com o histórico, pois saldo inicial/ajustes podem não estar explicados por lançamentos.
3. Definir semântica de snapshots históricos e de valorização de ações/CDB; o histórico passado pode ser apenas aproximado.
4. Definir como cartão/fatura e dívidas serão representados antes de calcular patrimônio líquido.
5. Preservar IDs de origem para rastreabilidade e reexecução segura da migração.
