from pathlib import Path
import secrets

root = Path(__file__).resolve().parents[1]
target = root / ".env"
if target.exists():
    raise SystemExit(".env já existe; mantive o arquivo atual.")
example = (root / ".env.example").read_text(encoding="utf-8")
example = example.replace("replace-with-at-least-32-random-bytes", secrets.token_urlsafe(48))
target.write_text(example, encoding="utf-8")
print(".env criado com chave aleatória. O segredo não foi exibido.")
