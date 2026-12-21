$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'word_supervisor.ps1') -ConfigurationPath 'unused-test-configuration' -FunctionsOnly
$passed = 0

function Assert-Equal {
    param($Actual, $Expected, [string]$Case)
    if ($Actual -ne $Expected) { throw ('FAILED: ' + $Case + '; got=' + $Actual + '; expected=' + $Expected) }
    $script:passed++
}

function New-HealthyProbe {
    $probe = [WordHealthSnapshot]::new()
    $probe.DocumentHealthy = $true
    $probe.ProxyHealthy = $true
    $probe.PublicHttp = 200
    $probe.ApplicationHttp = 200
    return $probe
}

$state = [WordSupervisorState]::new()
$probe = New-HealthyProbe
Assert-Equal (Get-WordRecoveryPlan $probe $state 10000).Action 'None' 'healthy: no restart'
$probe.DocumentHealthy = $false
Assert-Equal (Get-WordRecoveryPlan $probe $state 10060).Action 'Wait' 'first failure'
Assert-Equal (Get-WordRecoveryPlan $probe $state 10120).Action 'Wait' 'second failure'
$plan = Get-WordRecoveryPlan $probe $state 10180
Assert-Equal $plan.Action 'Recover' 'confirmed hung process'
Assert-Equal $plan.Target 'DsDocServiceSvc' 'only restart unhealthy document service'
Assert-Equal $state.Recoveries.Count 1 'reserve recovery before executing'
Get-WordRecoveryPlan $probe $state 10240 | Out-Null
Get-WordRecoveryPlan $probe $state 10300 | Out-Null
Assert-Equal (Get-WordRecoveryPlan $probe $state 10360).Reason 'Cooldown' 'restart storm protection'
$state.Recoveries = @(10000, 10100, 10200)
$state.LastAttempt = 10200
Assert-Equal (Get-WordRecoveryPlan $probe $state 11000).Reason 'RecoveryBudgetExhausted' 'hourly budget survives cycles'
Assert-Equal (Get-WordRecoveryPlan $probe $state 10900).Reason 'ClockRollback' 'clock rollback is fail closed'
Assert-Equal (Get-WordRecoveryPlan $probe $state 15000).Action 'Recover' 'expired budget allows recovery'

$probe = New-HealthyProbe
$probe.ProxyHealthy = $false
Assert-Equal (Get-WordRecoveryTarget $probe) 'DsProxySvc' 'proxy failure preserves editing service'
$probe = New-HealthyProbe
$probe.PublicHttp = 502
Assert-Equal (Get-WordRecoveryTarget $probe) 'pool:word-engine-proxy' 'public gateway only recycles child pool'
$probe = New-HealthyProbe
$probe.ApplicationHttp = 503
Assert-Equal (Get-WordRecoveryTarget $probe) 'pool:CM_AMSAC' 'application gateway has separate target'
$probe.ApplicationHttp = 0
Assert-Equal (Get-WordRecoveryTarget $probe) 'pool:CM_AMSAC' 'hung application recoverable when same-origin Word and SDK respond'
$probe = New-HealthyProbe
$probe.PublicHttp = 0
Assert-Equal (Get-WordRecoveryTarget $probe) '' 'DNS TLS and external network faults do not restart IIS'
Assert-Equal (Get-WordRecoveryPlan $probe ([WordSupervisorState]::new()) 10000).Action 'Alert' 'external connectivity alerts'
$probe.ApplicationHttp = 0
Assert-Equal (Get-WordRecoveryTarget $probe) '' 'shared external timeout does not recycle application'
$probe = New-HealthyProbe
$probe.StoppedServices = @('DsConverterSvc')
Assert-Equal (Get-WordRecoveryTarget $probe) 'DsConverterSvc' 'stopped converter can recover'
$probe.StoppedServices = @('postgresql-x64-17', 'W3SVC', 'DsExampleSvc')
Assert-Equal (Get-WordRecoveryTarget $probe) '' 'shared services and example excluded'
$probe.DocumentHealthy = $false
$probe.DiskHealthy = $false
$state = [WordSupervisorState]::new()
Assert-Equal (Get-WordRecoveryPlan $probe $state 10000).Reason 'LowDisk' 'no restart with exhausted storage'
Assert-Equal $state.Recoveries.Count 0 'low resources do not consume recovery budget'
$probe = New-HealthyProbe
$probe.EditorApiHttp = 503
Assert-Equal (Get-WordRecoveryTarget $probe) 'pool:word-engine-proxy' 'editor SDK gateway failure detected'
$probe.EditorApiHttp = 404
Assert-Equal (Get-WordRecoveryPlan $probe ([WordSupervisorState]::new()) 10000).Action 'Alert' 'missing SDK alerts without restart loop'
$probe = New-HealthyProbe
$state = [WordSupervisorState]::new()
$probe.DocumentHealthy = $false
Get-WordRecoveryPlan $probe $state 10000 | Out-Null
$probe.DocumentHealthy = $true
Get-WordRecoveryPlan $probe $state 10060 | Out-Null
$probe.DocumentHealthy = $false
Assert-Equal (Get-WordRecoveryPlan $probe $state 10120).Action 'Wait' 'healthy observation resets consecutive failures'

$state = [WordSupervisorState]::new()
$statePath = Join-Path ([IO.Path]::GetTempPath()) ('cm-word-state-' + [guid]::NewGuid().ToString('N') + '.json')
Save-WordJson $statePath $state
$restored = Read-WordState $statePath
Assert-Equal $restored.Schema 1 'atomic state roundtrip'
Assert-Equal $restored.Recoveries.Count 0 'empty recovery list survives serialization'
Assert-Equal (Test-Path -LiteralPath ($statePath + '.pending')) $false 'atomic rename completed'
Set-Content -LiteralPath $statePath -Value '{"Schema":9}' -Encoding UTF8
$rejected = $false
try { Read-WordState $statePath | Out-Null } catch { $rejected = $true }
Assert-Equal $rejected $true 'corrupt state cannot reset the recovery budget'
$rejected = $false
try { Get-ProbeResult ([uri]'http://example.invalid/healthcheck') | Out-Null } catch { $rejected = $true }
Assert-Equal $rejected $true 'nonlocal plaintext probes rejected before network access'
$rejected = $false
try { Repair-WordTarget 'postgresql-x64-17' } catch { $rejected = $true }
Assert-Equal $rejected $true 'adapter forbids restarting shared database'

# Dobles de los adaptadores: ejercitar las acciones sin tocar servicios ni IIS.
$script:fakeService = [pscustomobject]@{ Status = 'Running'; Stops = 0; Starts = 0 }
$script:fakeService | Add-Member ScriptMethod Stop { $this.Stops++; $this.Status = 'Stopped' }
$script:fakeService | Add-Member ScriptMethod Start { $this.Starts++; $this.Status = 'Running' }
$script:fakeService | Add-Member ScriptMethod Refresh { }
$script:fakeService | Add-Member ScriptMethod WaitForStatus {
    param($Expected, $Limit)
    if ($this.Status -ne $Expected) { throw 'FakeServiceUnexpectedState' }
}
function Get-Service {
    param([string]$Name)
    Assert-Equal $Name 'DsProxySvc' 'service adapter uses only selected service'
    return $script:fakeService
}
Repair-WordTarget 'DsProxySvc'
Assert-Equal $script:fakeService.Stops 1 'hung service stopped once'
Assert-Equal $script:fakeService.Starts 1 'hung service started once'
$script:fakeService.Status = 'Stopped'
Repair-WordTarget 'DsProxySvc'
Assert-Equal $script:fakeService.Stops 1 'already stopped service not stopped again'
Assert-Equal $script:fakeService.Starts 2 'already stopped service started'
$script:poolState = 'Started'
$script:poolAction = ''
function Import-Module { param([string]$Name); Assert-Equal $Name 'WebAdministration' 'IIS adapter module' }
function Get-WebAppPoolState { param([string]$Name); return [pscustomobject]@{ Value = $script:poolState } }
function Restart-WebAppPool { param([string]$Name); $script:poolAction = 'recycle:' + $Name }
function Start-WebAppPool { param([string]$Name); $script:poolAction = 'start:' + $Name }
Repair-WordTarget 'pool:word-engine-proxy'
Assert-Equal $script:poolAction 'recycle:word-engine-proxy' 'only child pool recycled'
$script:poolState = 'Stopped'
Repair-WordTarget 'pool:CM_AMSAC'
Assert-Equal $script:poolAction 'start:CM_AMSAC' 'stopped application pool started'

foreach ($file in 'word_supervision_policy.ps1','word_supervisor.ps1','word_service_recovery.ps1','install_word_supervisor.ps1') {
    $parseErrors = $null
    $tokens = $null
    $null = [Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $file), [ref]$tokens, [ref]$parseErrors)
    Assert-Equal @($parseErrors).Count 0 ('PowerShell syntax ' + $file)
}
Write-Output ($passed.ToString() + ' supervisor assertions passed; no production services stopped.')
