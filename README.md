# Salom Finance

Aplicação web local para finanças pessoais. A interface nova usa React, Vite e TypeScript; a API usa FastAPI e o banco local usa SQLite com SQLAlchemy e Alembic. O serviço é configurado para escutar somente em `127.0.0.1`.

## Estado atual

As Fases 1, 2, 3 e 4 estão implementadas: estrutura e autenticação local, contas, categorias, receitas, despesas, transferências, parcelas, agendamentos, orçamento mensal, painel e importação revisável de OFX/QFX/CSV/PDF com detecção de duplicados e regras locais. PDFs com texto selecionável podem ser lidos; documentos escaneados por imagem ainda não têm OCR. A importação do JSON está em modo de prévia por padrão; a origem original não é alterada. A importação da base financeira real ainda depende da criação da conta local e de uma execução explícita do comando de importação. O legado permanece preservado em `legacy/`.

## Preparar o ambiente

Requisitos: Python 3.11 ou superior, Node.js com npm.

```powershell
python -m venv src/backend/.venv
src/backend/.venv/Scripts/python -m pip install -r src/backend/requirements.txt
npm --prefix src/frontend install
```

Crie `.env` copiando `.env.example` e substitua `SALOM_SECRET_KEY` por uma chave aleatória com ao menos 32 caracteres. O `.env`, banco e dados de trabalho estão ignorados pelo Git.

## Iniciar em desenvolvimento

Terminal 1, na raiz do projeto:

```powershell
src/backend/.venv/Scripts/python -m alembic -c src/backend/alembic.ini upgrade head
src/backend/.venv/Scripts/python -m uvicorn app.main:app --app-dir src/backend --host 127.0.0.1 --port 8000
```

Terminal 2, na raiz do projeto:

```powershell
npm --prefix src/frontend run dev
```

Abra <http://127.0.0.1:5173>. Crie uma conta com senha de no mínimo 12 caracteres. As senhas são armazenadas como hash Argon2id; a sessão usa cookie HttpOnly e token CSRF.

Para abrir o painel sem senha nesta etapa, use `/admin` no mesmo endereço local (por exemplo, <http://127.0.0.1:5173/admin>). Esse acesso cria uma sessão local chamada `admin@salom.local`; a rota `/` continua mostrando o login.

## Importar o JSON legado

O JSON em `dados_financeiros.json` não é modificado. A prévia valida o arquivo sem gravar dados:

```powershell
src/backend/.venv/Scripts/python scripts/migrar_json.py --source dados_financeiros.json
```

Depois de criar sua conta, faça a importação transacional para ela:

```powershell
src/backend/.venv/Scripts/python scripts/migrar_json.py --source dados_financeiros.json --email SEU_EMAIL --apply
```

A importação preserva saldos como saldos de abertura. O formato JSON não contém histórico de aportes de metas. A base resultante fica em `data/salom.db`, fora do Git.

## Pastas

- `src/backend/`: API, serviços, repositórios, modelos, schemas e migrations Alembic.
- `src/frontend/`: interface React organizada por funcionalidade.
- `scripts/`: utilitários de migração.
- `data/`: banco local fora do Git.
- `legacy/`: versão desktop e versão Flask anterior, mantidas durante a migração.
- `docs/`: arquitetura, modelo, regras, roadmap e decisões do projeto.

## Privacidade

Não há integração de IA nesta fase. O app não carrega fontes ou ativos de terceiros pela internet. Não compartilhe `.env`, bancos ou cópias de dados financeiros.
