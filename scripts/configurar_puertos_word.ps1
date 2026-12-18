param(
    [Parameter(Mandatory=$true)][string]$DocumentServerRoot,
    [ValidateRange(1024,65535)][int]$PublicPort = 8082,
    [ValidateRange(1024,65535)][int]$InternalPort = 8083
)
$ErrorActionPreference = 'Stop'
if ($PublicPort -eq $InternalPort) { throw 'Los puertos externo e interno deben ser distintos.' }
$taskRoot = [IO.Path]::GetFullPath($DocumentServerRoot)
$taskProxy = Join-Path $taskRoot 'nginx\conf\ds.conf'
$taskUpstream = Join-Path $taskRoot 'nginx\conf\includes\http-common.conf'
$taskOverride = Join-Path $taskRoot 'config\local-production-windows.json'
if (-not (Test-Path -LiteralPath $taskProxy) -or -not (Test-Path -LiteralPath $taskUpstream)) {
    throw 'No se encontro una instalacion nativa compatible de ONLYOFFICE.'
}
$taskProxyText = [IO.File]::ReadAllText($taskProxy)
$taskUpstreamText = [IO.File]::ReadAllText($taskUpstream)
$taskTarget = "server 127.0.0.1:$InternalPort "
if (-not $taskUpstreamText.Contains('server localhost:8000 ') -and -not $taskUpstreamText.Contains($taskTarget)) {
    throw 'El upstream tiene una configuracion distinta; no se sobrescribio.'
}
if (-not (Test-Path -LiteralPath $taskOverride)) {
    if (Get-NetTCPConnection -State Listen -LocalPort $InternalPort -ErrorAction SilentlyContinue) {
        throw 'El puerto interno ya esta ocupado.'
    }
    $taskJson = @{services=@{CoAuthoring=@{server=@{port=$InternalPort;host='127.0.0.1'}}}} | ConvertTo-Json -Depth 5
    [IO.File]::WriteAllText($taskOverride, $taskJson, [Text.UTF8Encoding]::new($false))
}
$taskProxyText = $taskProxyText.Replace("listen 0.0.0.0:$PublicPort;", "listen 127.0.0.1:$PublicPort;").Replace("listen [::]:$PublicPort default_server;", "listen [::1]:$PublicPort default_server;")
[IO.File]::WriteAllText($taskProxy, $taskProxyText, [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText($taskUpstream, $taskUpstreamText.Replace('server localhost:8000 ', $taskTarget), [Text.UTF8Encoding]::new($false))
Restart-Service -Name 'DsDocServiceSvc'
Restart-Service -Name 'DsProxySvc'
Write-Output 'Puertos del motor configurados. Verifique healthcheck antes de habilitar la integracion.'
