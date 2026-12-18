param(
    [Parameter(Mandatory=$true)][string]$SiteName,
    [Parameter(Mandatory=$true)][string]$ProxyRoot,
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$VirtualPath = 'word-engine',
    [ValidateRange(1024,65535)][int]$Port = 8082
)
$ErrorActionPreference = 'Stop'
Import-Module WebAdministration
$taskSite = Get-Website -Name $SiteName
if (-not $taskSite) { throw 'No existe el sitio IIS indicado.' }
$taskRoot = [IO.Path]::GetFullPath($ProxyRoot)
$taskExisting = Get-WebApplication -Site $SiteName -Name $VirtualPath
if ($taskExisting -and [IO.Path]::GetFullPath($taskExisting.PhysicalPath) -ne $taskRoot) {
    throw 'La ruta virtual ya pertenece a otra aplicacion.'
}
if (-not (Get-WindowsFeature Web-WebSockets).Installed) { throw 'IIS necesita Web-WebSockets.' }
if (-not (Get-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.webServer/proxy' -Name enabled).Value) {
    throw 'ARR debe estar habilitado en IIS antes de configurar el editor.'
}
New-Item -ItemType Directory -Path $taskRoot -Force | Out-Null
$taskConfig = @"
<?xml version="1.0" encoding="utf-8"?>
<configuration><system.webServer>
  <webSocket enabled="true" />
  <!-- ONLYOFFICE usa /cache/files/data; la excepcion solo rige en este proxy. -->
  <security><requestFiltering><hiddenSegments><remove segment="data" /></hiddenSegments></requestFiltering></security>
  <rewrite><rules><clear />
    <rule name="OnlyofficeProxy" stopProcessing="true">
      <match url="(.*)" />
      <serverVariables>
        <set name="HTTP_X_FORWARDED_HOST" value="{HTTP_HOST}/$VirtualPath" />
        <set name="HTTP_X_FORWARDED_PROTO" value="https" />
      </serverVariables>
      <action type="Rewrite" url="http://localhost:$Port/{R:1}" appendQueryString="true" />
    </rule>
  </rules></rewrite>
</system.webServer></configuration>
"@
$taskConfigPath = Join-Path $taskRoot 'web.config'
if ((Test-Path -LiteralPath $taskConfigPath) -and -not $taskExisting) {
    throw 'La carpeta contiene una configuracion previa; use una carpeta dedicada al editor.'
}
[IO.File]::WriteAllText($taskConfigPath, $taskConfig, [Text.UTF8Encoding]::new($false))
foreach ($taskVariable in 'HTTP_X_FORWARDED_HOST','HTTP_X_FORWARDED_PROTO') {
    $taskFilter = "system.webServer/rewrite/allowedServerVariables/add[@name='$taskVariable']"
    if (-not (Get-WebConfiguration -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter $taskFilter)) {
        Add-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.webServer/rewrite/allowedServerVariables' -Name '.' -Value @{name=$taskVariable}
    }
}
$taskPool = "$VirtualPath-proxy"
if (-not (Test-Path -LiteralPath "IIS:\AppPools\$taskPool")) {
    New-WebAppPool -Name $taskPool | Out-Null
    Set-ItemProperty -LiteralPath "IIS:\AppPools\$taskPool" -Name managedRuntimeVersion -Value ''
}
if (-not $taskExisting) {
    New-WebApplication -Site $SiteName -Name $VirtualPath -PhysicalPath $taskRoot -ApplicationPool $taskPool | Out-Null
}
Set-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Location "$SiteName/$VirtualPath" -Filter 'system.webServer/security/access' -Name sslFlags -Value 'Ssl'
Write-Output 'Proxy de Word configurado. La aplicacion permanece deshabilitada hasta configurar JWT y verificar el guardado real.'
