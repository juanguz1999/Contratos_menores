param([Parameter(Mandatory=$true)][string]$ConfigurationPath, [switch]$FunctionsOnly)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'word_supervision_policy.ps1')
$eventSource = 'CMWordSupervisor'
$serviceNames = @('DsDocServiceSvc', 'DsConverterSvc', 'DsProxySvc')

function Write-WordEvent {
    param([string]$Message, [string]$Kind = 'Warning', [int]$Id = 4100)
    Write-EventLog -LogName Application -Source $eventSource -EntryType $Kind -EventId $Id -Message $Message
}

function Get-ProbeResult {
    param([uri]$Uri, [bool]$ExpectTrue = $false, [string]$ExpectedMarker = '')
    if ($Uri.UserInfo -or $Uri.Query -or $Uri.Fragment -or
        ($Uri.Scheme -ne 'https' -and -not ($Uri.Scheme -eq 'http' -and $Uri.IsLoopback))) {
        throw 'UnsafeProbeConfiguration'
    }
    try {
        $response = Invoke-WebRequest -Uri $Uri -UseBasicParsing -TimeoutSec 5 -MaximumRedirection 0
        if ($ExpectTrue -and $response.Content.Trim() -ne 'true') { return 502 }
        if ($ExpectedMarker -and -not $response.Content.Contains($ExpectedMarker)) { return 422 }
        return [int]$response.StatusCode
    } catch {
        if ($_.Exception.Response) { return [int]$_.Exception.Response.StatusCode }
        return 0
    }
}

function Read-WordState {
    param([string]$Path)
    $raw = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($raw.Schema -ne 1 -or $raw.Failures -lt 0 -or $raw.LastProbe -lt 0 -or
        $raw.LastAttempt -lt 0 -or @($raw.Recoveries).Count -gt 100) { throw 'InvalidSupervisorState' }
    $state = [WordSupervisorState]::new()
    foreach ($name in 'Target','Failures','LastProbe','LastAttempt','Recoveries','Incident') { $state.$name = $raw.$name }
    return $state
}

function Save-WordJson {
    param([string]$Path, [object]$Value)
    $temporary = $Path + '.pending'
    $Value | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $temporary -Encoding UTF8
    Move-Item -LiteralPath $temporary -Destination $Path -Force
}

function Repair-WordTarget {
    param([string]$Target)
    if ($Target -in $serviceNames) {
        $service = Get-Service -Name $Target
        if ($service.Status -eq 'Running') {
            $service.Stop()
            $service.WaitForStatus('Stopped', [TimeSpan]::FromSeconds(20))
        }
        $service.Refresh()
        if ($service.Status -eq 'Stopped') { $service.Start() }
        $service.WaitForStatus('Running', [TimeSpan]::FromSeconds(20))
        return
    }
    if ($Target -notin @('pool:word-engine-proxy', 'pool:CM_AMSAC')) { throw 'UnauthorizedRecoveryTarget' }
    Import-Module WebAdministration
    $name = $Target.Substring(5)
    if ((Get-WebAppPoolState -Name $name).Value -eq 'Stopped') { Start-WebAppPool -Name $name }
    else { Restart-WebAppPool -Name $name }
}

function Invoke-WordSupervision {
    $config = Get-Content -LiteralPath $ConfigurationPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $statePath = Join-Path $PSScriptRoot 'state.json'
    $state = Read-WordState $statePath
    $snapshot = [WordHealthSnapshot]::new()
    $snapshot.DocumentHealthy = (Get-ProbeResult $config.DocumentHealth $true) -eq 200
    $snapshot.ProxyHealthy = (Get-ProbeResult $config.ProxyHealth $true) -eq 200
    $snapshot.PublicHttp = Get-ProbeResult $config.PublicHealth $true
    $apiUri = [uri]::new([uri]$config.PublicHealth, 'web-apps/apps/api/documents/api.js')
    $snapshot.EditorApiHttp = Get-ProbeResult $apiUri $false 'DocsAPI'
    $snapshot.ApplicationHttp = Get-ProbeResult $config.ApplicationHealth
    $snapshot.StoppedServices = @($serviceNames | Where-Object { (Get-Service -Name $_).Status -ne 'Running' })
    $snapshot.DiskHealthy = @($config.StorageDrives | Where-Object {
        (Get-PSDrive -Name $_).Free -lt 2GB
    }).Count -eq 0
    $now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    $plan = Get-WordRecoveryPlan $snapshot $state $now
    $incident = $plan.Reason + ':' + $plan.Target
    if ($state.Incident -ne $incident -or $plan.Action -eq 'Recover') {
        $kind = if ($plan.Reason -eq 'Healthy') { 'Information' } else { 'Warning' }
        Write-WordEvent ('WordSupervisor ' + $plan.Action + ' ' + $incident) $kind
    }
    $state.Incident = $incident
    Save-WordJson $statePath $state
    Save-WordJson (Join-Path $PSScriptRoot 'status.json') ([pscustomobject]@{
        CheckedAt = $now; Snapshot = $snapshot; Plan = $plan; RecoveriesLastHour = $state.Recoveries.Count
    })
    if ($plan.Action -eq 'Recover') {
        try { Repair-WordTarget $plan.Target }
        catch { Write-WordEvent ('WordSupervisor recovery failed: ' + $plan.Target) 'Error' 4101; throw 'RecoveryFailed' }
    }
}

if ($FunctionsOnly) { return }
$mutex = New-Object System.Threading.Mutex($false, 'Global\CMWordSupervisor')
$acquired = $false
try {
    try { $acquired = $mutex.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $acquired = $true }
    if ($acquired) { Invoke-WordSupervision }
} catch {
    # No imprimir excepciones de red: pueden contener URLs o detalles del servidor.
    Write-WordEvent 'WordSupervisor could not finish. Check protected configuration, state, services and storage.' 'Error' 4102
    exit 1
} finally {
    if ($acquired) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
