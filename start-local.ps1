$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$frontend = Join-Path $root 'frontend'
$backend = Join-Path $root 'backend'
if (!(Test-Path -LiteralPath $python)) { throw 'Create the root .venv first. See README.md.' }
if (!(Test-Path -LiteralPath (Join-Path $frontend 'node_modules\vite'))) {
    throw 'Install frontend dependencies with npm --prefix frontend ci.'
}
$npm = (Get-Command npm.cmd -ErrorAction Stop).Source
$logs = Join-Path $root '.local-run'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$run = [guid]::NewGuid().ToString('N')
$stdout = Join-Path $logs "$run.stdout.log"
$stderr = Join-Path $logs "$run.stderr.log"
$server = $null
$previousApi = $env:VITE_API_BASE_URL
try {
    $server = Start-Process -FilePath $python -WorkingDirectory $backend -WindowStyle Hidden -PassThru `
        -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000') `
        -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    $health = $null
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        if ($server.HasExited) { throw "Backend exited. See $stderr" }
        try { $health = Invoke-RestMethod 'http://127.0.0.1:8000/api/health' -TimeoutSec 2 } catch { }
        if ($health -and $health.status -eq 'ok') { break }
        Start-Sleep -Seconds 1
    }
    if (!$health -or $health.status -ne 'ok') { throw "Backend did not become ready. See $stderr" }
    Write-Host 'Backend: http://127.0.0.1:8000'
    if (!$health.supabase_connected) {
        Write-Warning 'Supabase is not configured. See backend/.env and README.md for database-backed features.'
    }
    $env:VITE_API_BASE_URL = 'http://127.0.0.1:8000'
    Push-Location $frontend
    try { & $npm run dev -- --host 127.0.0.1 --port 5173 --strictPort }
    finally { Pop-Location }
}
finally {
    $env:VITE_API_BASE_URL = $previousApi
    if ($server -and !$server.HasExited) { Stop-Process -Id $server.Id }
}
