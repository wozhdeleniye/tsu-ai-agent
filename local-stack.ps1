param([ValidateSet("start","stop")][string]$Action)
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$dockerRoot = Join-Path $env:ProgramFiles 'Docker/Docker'
$env:PATH = (Join-Path $dockerRoot 'resources/bin') + ';' + $env:PATH
if ($Action -eq 'stop') {
    docker compose stop
    exit $LASTEXITCODE
}
docker ps -q *> $null
if ($LASTEXITCODE -ne 0) {
    Start-Process (Join-Path $dockerRoot 'Docker Desktop.exe') -WindowStyle Hidden
    for ($i=0; $i -lt 60; $i++) {
        Start-Sleep 2
        docker ps -q *> $null
        if ($LASTEXITCODE -eq 0) { break }
    }
    if ($LASTEXITCODE -ne 0) { throw 'Docker Engine did not start.' }
}
docker compose up -d
if ($LASTEXITCODE -ne 0) { exit 1 }
$appId = docker compose ps -q app
foreach ($peer in @('proxy','sandbox')) {
    $peerId = docker compose ps -q $peer
    $network = docker inspect --format '{{range $name,$net := .NetworkSettings.Networks}}{{$name}}{{end}}' $peerId
    $attached = docker inspect --format '{{range $name,$net := .NetworkSettings.Networks}}{{$name}} {{end}}' $appId
    if ($network -notin $attached.Trim().Split(' ')) {
        docker network connect $network $appId
        if ($LASTEXITCODE -ne 0) { exit 1 }
    }
}
for ($i=0; $i -lt 90; $i++) {
    try {
        $null = Invoke-WebRequest -UseBasicParsing http://127.0.0.1:4000/health/liveliness -TimeoutSec 2
        break
    } catch {
        if ($i -eq 89) { throw 'LiteLLM did not become ready.' }
        Start-Sleep 2
    }
}
if ([Console]::IsInputRedirected) {
    docker compose exec -T app python agent.py --chat
} else {
    docker compose exec app python agent.py --chat
}
exit $LASTEXITCODE
