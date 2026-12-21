Set-StrictMode -Version Latest

class WordHealthSnapshot {
    [bool]$DocumentHealthy
    [bool]$ProxyHealthy
    [int]$PublicHttp
    [int]$ApplicationHttp
    [int]$EditorApiHttp = 200
    [bool]$DiskHealthy = $true
    [string[]]$StoppedServices = @()
}

class WordSupervisorState {
    [int]$Schema = 1
    [string]$Target = ''
    [int]$Failures = 0
    [long]$LastProbe = 0
    [long]$LastAttempt = 0
    [long[]]$Recoveries = @()
    [string]$Incident = ''
}

class WordRecoveryPlan {
    [string]$Action
    [string]$Target
    [string]$Reason
    WordRecoveryPlan([string]$action, [string]$target, [string]$reason) {
        $this.Action = $action
        $this.Target = $target
        $this.Reason = $reason
    }
}

function Get-WordRecoveryTarget {
    param([WordHealthSnapshot]$Snapshot)
    $allowed = @('DsDocServiceSvc', 'DsConverterSvc', 'DsProxySvc')
    foreach ($service in $allowed) {
        if ($Snapshot.StoppedServices -contains $service) { return $service }
    }
    if (-not $Snapshot.DocumentHealthy) { return 'DsDocServiceSvc' }
    if (-not $Snapshot.ProxyHealthy) { return 'DsProxySvc' }
    if ($Snapshot.PublicHttp -in @(502, 503, 504) -or $Snapshot.EditorApiHttp -in @(502, 503, 504)) {
        return 'pool:word-engine-proxy'
    }
    if ($Snapshot.ApplicationHttp -in @(502, 503, 504)) { return 'pool:CM_AMSAC' }
    if ($Snapshot.ApplicationHttp -eq 0 -and $Snapshot.PublicHttp -eq 200 -and $Snapshot.EditorApiHttp -eq 200) {
        return 'pool:CM_AMSAC'
    }
    return ''
}

function Get-WordRecoveryPlan {
    param([WordHealthSnapshot]$Snapshot, [WordSupervisorState]$State, [long]$Now)
    if ($Now -lt $State.LastProbe) { return [WordRecoveryPlan]::new('Alert', '', 'ClockRollback') }
    $State.LastProbe = $Now
    $State.Recoveries = @($State.Recoveries | Where-Object { $_ -gt ($Now - 3600) })
    $target = Get-WordRecoveryTarget $Snapshot
    if (-not $target) {
        $State.Failures = 0
        $State.Target = ''
        if (-not $Snapshot.DiskHealthy) { return [WordRecoveryPlan]::new('Alert', '', 'LowDisk') }
        if ($Snapshot.PublicHttp -ne 200 -or $Snapshot.ApplicationHttp -ne 200 -or $Snapshot.EditorApiHttp -ne 200) {
            return [WordRecoveryPlan]::new('Alert', '', 'PublicConnectivity')
        }
        return [WordRecoveryPlan]::new('None', '', 'Healthy')
    }
    if ($State.Target -eq $target) { $State.Failures++ } else { $State.Target = $target; $State.Failures = 1 }
    if (-not $Snapshot.DiskHealthy) { return [WordRecoveryPlan]::new('Alert', $target, 'LowDisk') }
    if ($State.Failures -lt 3) { return [WordRecoveryPlan]::new('Wait', $target, 'ConfirmingFailure') }
    if ($State.LastAttempt -gt 0 -and ($Now - $State.LastAttempt) -lt 300) {
        return [WordRecoveryPlan]::new('Wait', $target, 'Cooldown')
    }
    if ($State.Recoveries.Count -ge 3) { return [WordRecoveryPlan]::new('Alert', $target, 'RecoveryBudgetExhausted') }
    # Reservar antes de ejecutar: un fallo del supervisor no reinicia el presupuesto.
    $State.Recoveries += $Now
    $State.LastAttempt = $Now
    $State.Failures = 0
    return [WordRecoveryPlan]::new('Recover', $target, 'ConfirmedFailure')
}
