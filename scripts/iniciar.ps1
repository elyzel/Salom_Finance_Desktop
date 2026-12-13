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
$startedApi = $false
try {
    & $backendPython -m alembic -c src/backend/alembic.ini upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao atualizar o schema.' }

    $apiPort = 8000
    $listener = $null
    while ($apiPort -le 8010) {
        try {
            $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Parse('127.0.0.1'), $apiPort)
            $listener.Start()
            $listener.Stop()
            break
        } catch {
            if ($listener) { $listener.Stop() }
            $listener = $null
            $apiPort++
        }
    }
    if (-not $listener) { throw 'As portas 8000 a 8010 estão ocupadas. Feche outro servidor local e tente novamente.' }

    $webPort = 5173
    $webListener = $null
    while ($webPort -le 5183) {
        try {
            $webListener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Parse('127.0.0.1'), $webPort)
            $webListener.Start()
            $webListener.Stop()
            break
        } catch {
            if ($webListener) { $webListener.Stop() }
            $webListener = $null
            $webPort++
        }
    }
    if (-not $webListener) { throw 'As portas 5173 a 5183 estão ocupadas. Feche outro servidor web local e tente novamente.' }

    New-Item -ItemType Directory -Force -Path (Join-Path $root 'data') | Out-Null
    $stdout = Join-Path $root 'data\api-startup.log'
    $stderr = Join-Path $root 'data\api-startup-error.log'
    $env:SALOM_API_PORT = "$apiPort"
    $env:SALOM_WEB_PORT = "$webPort"
    $env:SALOM_ALLOWED_ORIGIN = "http://127.0.0.1:$webPort"
    $api = Start-Process -FilePath $backendPython -ArgumentList @('-m','uvicorn','app.main:app','--app-dir','src/backend','--host','127.0.0.1','--port',"$apiPort") -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    $startedApi = $true
    $apiReady = $false
    for ($attempt = 0; $attempt -lt 10; $attempt++) {
        Start-Sleep -Seconds 1
        if ($api.HasExited) { break }
        if ((Test-Path -LiteralPath $stderr) -and (Select-String -LiteralPath $stderr -Pattern "Uvicorn running on http://127.0.0.1:$apiPort" -Quiet)) {
            $apiReady = $true
            break
        }
    }
    if (-not $apiReady) {
        $detail = if (Test-Path -LiteralPath $stderr) { Get-Content -LiteralPath $stderr -Raw } else { '' }
        if ($api.HasExited -and $detail) { throw "A API encerrou durante a inicialização: $detail" }
        throw 'A API não iniciou. Consulte data\api-startup-error.log para ver o erro.'
    }

    Write-Host "API Salom Finance disponível na porta $apiPort."
    Write-Host "Abra http://127.0.0.1:$webPort para usar o aplicativo."
    & $npmCmd --prefix src/frontend run dev
    if ($LASTEXITCODE -ne 0) { throw 'O servidor Vite encerrou com erro.' }
}
finally {
    if ($startedApi -and $api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force }
    Remove-Item Env:\SALOM_API_PORT -ErrorAction SilentlyContinue
    Remove-Item Env:\SALOM_WEB_PORT -ErrorAction SilentlyContinue
    Remove-Item Env:\SALOM_ALLOWED_ORIGIN -ErrorAction SilentlyContinue
    Pop-Location
}
