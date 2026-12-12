# Arquitetura atual e proposta

## Estado observado em 12/12/2026

O repositório contém duas interfaces Python:

- `app.py`, aplicação web Flask com templates Jinja em `templates/`.
- `main.py` e `views/`, aplicação desktop CustomTkinter.

As duas usam `controllers/`, `models/`, `utils/` e `config.py`. O banco SQLite é aberto por `models/database.py`, com caminho padrão `ket_finance.db` ou variável `KET_DB_PATH`. O arquivo do banco não está no repositório. A aplicação Flask cria a conexão ao importar `app.py`; não há camada de API separada.

O README e parte da documentação descrevem apenas o desktop e dizem que o JSON é o armazenamento local. O próprio código e `ARCHITECTURE.md` indicam SQLite como fonte operacional atual e JSON como formato legado/compatibilidade. A documentação existente precisa ser alinhada depois da definição da migração.

## Arquitetura proposta para Salom Finance

- Frontend: React + Vite + TypeScript; Tailwind e shadcn/ui; Recharts.
- Backend: FastAPI + Pydantic + SQLAlchemy + Alembic, organizado em `api`, `services`, `repositories`, `models`, `schemas`, `importers` e `ai`.
- Banco: SQLite local inicialmente, com tipos e acesso preparados para PostgreSQL.
- Execução: serviço local vinculado somente a `127.0.0.1`; frontend e API iniciados por um comando na fase final.
- Dados: valores monetários em centavos inteiros; `usuario_id` derivado da sessão autenticada em toda operação.
- Desktop atual: preservar integralmente em `legacy/` após a aprovação do plano de migração.

Esta proposta assume provisoriamente as recomendações do texto de entrada. Stack visual, gráficos e provedor de IA continuam sujeitos à escolha da usuária; IA deve ficar desligada por padrão.

## Reaproveitamento e limites

Regras dos controllers, validadores, parser OFX/CSV, motor de regras, exportação Excel e modelos oferecem referência para a nova aplicação. Não devem ser importados diretamente para a API sem revisão: usam `float`, formato de data localizado e pressupostos de estado global/conexão compartilhada. Templates Flask não são o frontend React solicitado. A implementação de autenticação, isolamento multiusuário, CSRF, criptografia de backup e migrações Alembic não foi encontrada.

## Estrutura-alvo

```text
docs/
src/backend/app/{api,services,repositories,models,schemas,importers,ai}/
src/backend/migrations/
src/frontend/src/{app,features,components,lib,styles}/
scripts/
data/                 # fora do Git
legacy/               # app atual preservado
```

Não criar a estrutura de implementação antes da aprovação desta Fase 0.
