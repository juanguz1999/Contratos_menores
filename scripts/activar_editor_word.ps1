param(
    [Parameter(Mandatory=$true)][string]$SiteName,
    [Parameter(Mandatory=$true)][string]$DocumentServerRoot,
    [Parameter(Mandatory=$true)][Uri]$PublicUrl,
    [Uri]$InternalUrl = 'http://localhost:8082',
    [switch]$Deshabilitar,
    [switch]$Reiniciar
)
# Ejecutar solo con autorizacion para configurar JWT y reiniciar el sitio indicado.
# Nunca escribe secretos en el repositorio, .env ni en la salida de PowerShell.
$ErrorActionPreference = 'Stop'
Import-Module WebAdministration
if ($PublicUrl.Scheme -ne 'https' -or $PublicUrl.UserInfo -or $InternalUrl.UserInfo) {
    throw 'La URL publica debe usar HTTPS y las URLs no deben contener credenciales.'
}
if (-not (Get-Website -Name $SiteName)) { throw 'No existe el sitio IIS indicado.' }
$taskConfigPath = Join-Path $DocumentServerRoot 'config\local.json'
$taskProvider = Get-Content -LiteralPath $taskConfigPath -Raw | ConvertFrom-Json
$taskKey = [string]$taskProvider.services.CoAuthoring.secret.inbox.string
if ($taskKey.Length -lt 32 -or $taskKey -cne [string]$taskProvider.services.CoAuthoring.secret.outbox.string) {
    throw 'El motor debe tener una clave de al menos 32 caracteres, compartida entre entrada y salida.'
}
[Reflection.Assembly]::LoadFrom("$env:windir\System32\inetsrv\Microsoft.Web.Administration.dll") | Out-Null
$taskManager = [Microsoft.Web.Administration.ServerManager]::new()
try {
    $taskEnv = $taskManager.GetApplicationHostConfiguration().GetSection(
        'system.webServer/aspNetCore', $SiteName).GetCollection('environmentVariables')
    $taskValues = @{
        ONLYOFFICE_PUBLIC_URL = $PublicUrl.AbsoluteUri.TrimEnd('/')
        ONLYOFFICE_INTERNAL_URL = $InternalUrl.AbsoluteUri.TrimEnd('/')
        ONLYOFFICE_JWT_SECRET = $taskKey
        WORD_EDITOR_ENABLED = $(if ($Deshabilitar) { 'false' } else { 'true' })
    }
    foreach ($taskName in $taskValues.Keys) {
        $taskItem = $taskEnv | Where-Object { $_.GetAttributeValue('name') -eq $taskName } | Select-Object -First 1
        if ($taskItem) {
            $taskItem.SetAttributeValue('value', $taskValues[$taskName])
        } else {
            $taskItem = $taskEnv.CreateElement('environmentVariable')
            $taskItem.SetAttributeValue('name', $taskName)
            $taskItem.SetAttributeValue('value', $taskValues[$taskName])
            # Add devuelve el elemento, que contiene el secreto: suprimir toda salida.
            [void]$taskEnv.Add($taskItem)
        }
    }
    $taskManager.CommitChanges()
} finally {
    $taskManager.Dispose()
    Remove-Variable taskKey,taskProvider,taskValues,taskEnv,taskItem -ErrorAction SilentlyContinue
}
if ($Reiniciar) {
    $taskPool = (Get-Item "IIS:\Sites\$SiteName").ApplicationPool
    Restart-WebAppPool -Name $taskPool
}
Write-Output 'Configuracion de Word actualizada en IIS, sin modificar .env.'
