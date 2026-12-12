# Decisões de implementação — Fase 1

Data: 12/12/2026.

- Interface: React + Vite + TypeScript, Tailwind CSS e componentes locais no padrão shadcn/ui. Gráficos: Recharts 3.
- Backend: FastAPI, Pydantic, SQLAlchemy 2.0 e Alembic. O limite `SQLAlchemy <2.1` evita a extensão nativa obrigatória da linha 2.1 que foi bloqueada pela política deste Windows durante a validação.
- Banco local: SQLite em `data/salom.db`, ignorado pelo Git; schema criado exclusivamente via migrations.
- Rede: API e Vite vinculados a `127.0.0.1`. CORS aceita somente a origem local configurada.
- Autenticação: cadastro e login locais; Argon2id; token de sessão opaco armazenado como hash no banco; cookie HttpOnly, SameSite Strict, expiração, logout e CSRF.
- Limite de tentativas: cinco falhas por e-mail/IP a cada 15 minutos; chaves de rate limit armazenadas como HMAC.
- Senha: mínimo de 12 caracteres. Segredo de sessão aleatório criado em `.env`, fora do Git.
- IA: desativada e sem provedor selecionado. Nenhuma descrição financeira é enviada para fora da máquina.
- Legado: movido integralmente para `legacy/`; JSON e planilha pessoais permaneceram na raiz, sem alterações.
- Importação inicial: JSON só é escrito na nova base após comando `--apply`, dentro de uma transação e associado a usuário existente. A origem é somente leitura e o hash do arquivo impede reimportação idêntica.
