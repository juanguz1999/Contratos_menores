param(
    [Parameter(Mandatory=$true)][uri]$DocumentHealth,
    [Parameter(Mandatory=$true)][uri]$ProxyHealth,
    [Parameter(Mandatory=$true)][uri]$PublicHealth,
    [Parameter(Mandatory=$true)][uri]$ApplicationHealth,
    [string[]]$StorageDrives = @('C', 'E')
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$taskName = 'CM Word Supervisor'
$taskIdentity = [Security.Principal.WindowsIdentity]::GetCurrent()
$taskPrincipal = New-Object Security.Principal.WindowsPrincipal($taskIdentity)
if (-not $taskPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Se requiere una consola elevada para instalar la supervision.'
}
$services = @('DsDocServiceSvc', 'DsConverterSvc', 'DsProxySvc')
foreach ($name in $services) { $null = Get-Service -Name $name }
foreach ($uri in @($DocumentHealth, $ProxyHealth, $PublicHealth, $ApplicationHealth)) {
    if ($uri.UserInfo -or $uri.Query -or $uri.Fragment -or
        ($uri.Scheme -ne 'https' -and -not ($uri.Scheme -eq 'http' -and $uri.IsLoopback))) {
        throw 'Las sondas requieren HTTPS o HTTP de loopback, sin credenciales ni parametros.'
    }
}
foreach ($drive in $StorageDrives) { $null = Get-PSDrive -Name $drive }
if ($PublicHealth.Scheme -ne $ApplicationHealth.Scheme -or $PublicHealth.Authority -ne $ApplicationHealth.Authority) {
    throw 'La aplicacion y Word publico deben pertenecer al mismo origen IIS.'
}
$runtime = Join-Path $env:ProgramData 'ContratosMenores\WordSupervisor'
$runtimeParent = Split-Path $runtime -Parent
if ((Test-Path -LiteralPath $runtimeParent) -and
    ((Get-Item -LiteralPath $runtimeParent).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'El directorio padre del supervisor no puede ser un enlace.'
}
if (Test-Path -LiteralPath $runtime) {
    if ((Get-Item -LiteralPath $runtime).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'El directorio del supervisor no puede ser un enlace.'
    }
} else { $null = New-Item -Path $runtime -ItemType Directory -Force }
$directoryAcl = New-Object Security.AccessControl.DirectorySecurity
$directoryAcl.SetSecurityDescriptorSddlForm('O:BAG:BAD:PAI(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)')
Set-Acl -LiteralPath $runtime -AclObject $directoryAcl
foreach ($existing in Get-ChildItem -LiteralPath $runtime -Force) {
    if ($existing.PSIsContainer -or ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'La carpeta del supervisor solo admite archivos regulares.'
    }
    $existingAcl = New-Object Security.AccessControl.FileSecurity
    $existingAcl.SetSecurityDescriptorSddlForm('O:BAG:BAD:PAI(A;;FA;;;SY)(A;;FA;;;BA)')
    Set-Acl -LiteralPath $existing.FullName -AclObject $existingAcl
}
foreach ($file in 'word_supervisor.ps1', 'word_supervision_policy.ps1') {
    $target = Join-Path $runtime $file
    if ((Test-Path -LiteralPath $target) -and
        ((Get-Item -LiteralPath $target).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Archivo enlazado no permitido.' }
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination ($target + '.pending') -Force
    Move-Item -LiteralPath ($target + '.pending') -Destination $target -Force
}
$configuration = Join-Path $runtime 'configuration.json'
[pscustomobject]@{
    DocumentHealth = $DocumentHealth.AbsoluteUri; ProxyHealth = $ProxyHealth.AbsoluteUri
    PublicHealth = $PublicHealth.AbsoluteUri; ApplicationHealth = $ApplicationHealth.AbsoluteUri
    StorageDrives = $StorageDrives
} | ConvertTo-Json | Set-Content -LiteralPath ($configuration + '.pending') -Encoding UTF8
Move-Item -LiteralPath ($configuration + '.pending') -Destination $configuration -Force
. (Join-Path $PSScriptRoot 'word_supervision_policy.ps1')
$statePath = Join-Path $runtime 'state.json'
if (-not (Test-Path -LiteralPath $statePath)) {
    [WordSupervisorState]::new() | ConvertTo-Json | Set-Content -LiteralPath $statePath -Encoding UTF8
}
foreach ($file in Get-ChildItem -LiteralPath $runtime -File) {
    if ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Archivo enlazado no permitido.' }
    $fileAcl = New-Object Security.AccessControl.FileSecurity
    $fileAcl.SetSecurityDescriptorSddlForm('O:BAG:BAD:PAI(A;;FA;;;SY)(A;;FA;;;BA)')
    Set-Acl -LiteralPath $file.FullName -AclObject $fileAcl
}
if (-not [Diagnostics.EventLog]::SourceExists('CMWordSupervisor')) {
    New-EventLog -LogName Application -Source CMWordSupervisor
}
. (Join-Path $PSScriptRoot 'word_service_recovery.ps1')
foreach ($name in $services) {
    Set-WordServiceRecovery $name
    Set-Service -Name $name -StartupType Automatic
}
$arguments = '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy RemoteSigned -File "{0}" -ConfigurationPath "{1}"' -f (Join-Path $runtime 'word_supervisor.ps1'), $configuration
$action = New-ScheduledTaskAction -Execute (Join-Path $PSHOME 'powershell.exe') -Argument $arguments
$periodic = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
$boot = New-ScheduledTaskTrigger -AtStartup
$boot.Delay = 'PT60S'
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$null = Register-ScheduledTask -TaskName $taskName -Action $action -Trigger @($periodic, $boot) -Settings $settings -Principal $principal -Force
Start-ScheduledTask -TaskName $taskName
Write-Output 'Supervision instalada. Verifique status.json, el resultado de la tarea y el registro CMWordSupervisor.'
