# Importação de extratos

## Fluxo atual

1. A pessoa escolhe uma conta e envia OFX, QFX, CSV ou PDF pela tela Importar extrato.
2. A API lê o arquivo em memória (limite de 5 MB) e devolve até 10.000 linhas reconhecidas para revisão. Nenhuma linha é persistida nesta etapa.
3. Data, descrição, valor, tipo e categoria são revisáveis. Transferências também exigem conta de destino. Regras locais podem sugerir categoria.
4. Duplicatas prováveis são desmarcadas. Pode haver falso positivo quando a origem não fornece identificador e existem dois lançamentos iguais; é possível marcar essa ocorrência manualmente.
5. A confirmação grava linhas selecionadas, atualiza saldos e cria regras marcadas na revisão em uma única transação. A operação limita-se a 1.000 linhas.

## Formatos reconhecidos

- OFX/QFX: blocos `STMTTRN`, data `DTPOSTED`, valor `TRNAMT`, tipo `TRNTYPE`, descrição `MEMO` ou `NAME` e identificador `FITID`.
- CSV: separadores vírgula ou ponto e vírgula; cabeçalhos de data (`Data`, `Date`), descrição (`Descrição`, `Histórico`, `Memo`) e valor (`Valor`, `Amount`) ou colunas de crédito e débito. Valores usam conversão decimal para centavos inteiros.
- PDF com texto selecionável: extração textual com reconhecimento aproximado de linhas no formato data, descrição, valor e, opcionalmente, marcador `D`/`C`. No leiaute de extrato com tabela `Data / Lançamentos / Descrição / Valor`, o parser limita a leitura à tabela, combina descrições quebradas em mais de uma linha e ignora saldos diários compostos somente por data e valor, além das seções posteriores de posição consolidada e limites. Revise cada linha na prévia, pois o leiaute varia entre bancos. PDF escaneado por imagem, protegido por senha ou sem texto selecionável não é suportado; OCR fica para uma fase futura.
- Codificação UTF-8 é preferida; arquivos sem UTF-8 são lidos como Windows-1252.
- Linhas com data ou valor inválidos são ignoradas e a quantidade aparece na revisão para conferência do arquivo original. Uma prévia sem linhas válidas apresenta erro.

## Duplicidade e regras

Quando o OFX traz FITID, a impressão digital usa a conta e esse identificador. Sem FITID, e para CSV/PDF, usa conta, data, tipo, valor em centavos e descrição sem diferenças de acentos/caixa. Uma chave parcial única por usuário protege contra reimportação, inclusive quando várias pessoas usam o banco local.

Regras aprendidas guardam a frase da descrição, o tipo e a categoria. A primeira regra correspondente sugere uma categoria na prévia. A pessoa pode revisar ou remover as regras na própria página de importação.

## IA e privacidade

Não há provedor de IA configurado. O arquivo não é salvo nem transmitido a terceiros. A IA ficará para depois de concluídas todas as fases do projeto; até lá, a classificação é feita apenas por regras locais.
