$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$backendPython = Join-Path $root 'src\backend\.venv\Scripts\python.exe'
$envFile = Join-Path $root '.env'
$npmCmd = (Get-Command npm.cmd -ErrorAction SilentlyContinue).Source
if (-not $npmCmd) { $npmCmd = Join-Path $env:ProgramFiles 'nodejs\npm.cmd' }
if (-not (Test-Path -LiteralPath $npmCmd)) { throw 'Node.js com npm não encontrado. Instale Node.js LTS e abra um novo terminal.' }
if (-not (Test-Path -LiteralPath $backendPython)) { throw 'Ambiente Python não preparado. Siga a seção Preparar o ambiente do README.' }
if (-not (Test-Path -LiteralPath $envFile)) { & python (Join-Path $PSScriptRoot 'gerar_env.py') }
Push-Location $root
$api = $null
try {
    & $backendPython -m alembic -c src/backend/alembic.ini upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao atualizar o schema.' }
    $api = Start-Process -FilePath $backendPython -ArgumentList @('-m','uvicorn','app.main:app','--app-dir','src/backend','--host','127.0.0.1','--port','8000') -WorkingDirectory $root -WindowStyle Hidden -PassThru
    Start-Sleep -Seconds 2
    if ($api.HasExited) { throw 'A API encerrou durante a inicialização.' }
    & $npmCmd --prefix src/frontend run dev
    if ($LASTEXITCODE -ne 0) { throw 'O servidor Vite encerrou com erro.' }
}
finally {
    if ($api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force }
    Pop-Location
}
