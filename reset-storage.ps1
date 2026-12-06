param([Parameter(Mandatory)][ValidateSet('Databases','Everything')][string]$Mode)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:PATH = (Join-Path $env:ProgramFiles 'Docker/Docker/resources/bin') + ';' + $env:PATH
$raw = docker compose config --format json
if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve the Compose project.' }
$config = ($raw -join [Environment]::NewLine) | ConvertFrom-Json
$keys = @('state','pg')
if ($Mode -eq 'Everything') { $keys += 'models' }
$existing = @(docker volume ls --format '{{.Name}}')
if ($LASTEXITCODE -ne 0) { throw 'Cannot list Docker volumes.' }
$targets = foreach ($key in $keys) {
    $volume = $config.volumes.$key.name
    if (!$volume) { throw "Cannot resolve volume: $key" }
    if ($volume -notin $existing) { continue }
    $labels = docker volume inspect --format '{{json .Labels}}' $volume
    if ($LASTEXITCODE -ne 0) { throw "Cannot inspect $volume" }
    $labels = $labels | ConvertFrom-Json
    if ($labels.'com.docker.compose.project' -ne $config.name -or
        $labels.'com.docker.compose.volume' -ne $key) { throw "Unexpected volume owner: $volume" }
    $volume
}
$files = Get-ChildItem -LiteralPath $PSScriptRoot -File | Where-Object {
    $_.Name -match '^(lab|telegram-[0-9]+)\.db(-wal|-shm|-journal)?$'
}
Write-Host "Permanent deletion. Volumes: $($targets -join ', '). Local SQLite files: $($files.Name -join ', ')."
Write-Host 'This also invalidates the LiteLLM application key. Close any host-side Python worker first.'
if ((Read-Host "Type DELETE-$Mode to confirm") -cne "DELETE-$Mode") { exit 0 }
docker compose down
if ($LASTEXITCODE -ne 0) { throw 'Could not stop the stack.' }
foreach ($v in $targets) {
    docker volume rm $v
    if ($LASTEXITCODE -ne 0) { throw "Could not remove $v" }
}
foreach ($f in $files) { Remove-Item -LiteralPath $f.FullName }
