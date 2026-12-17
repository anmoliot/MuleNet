[CmdletBinding()]
param(
    [string]$KeeperReceipt = 'reports/local-preview-keeper.json',
    [ValidateRange(60, 180)][int]$Seconds = 90,
    [string]$Out = 'reports/local-preview-idle.json'
)

$ErrorActionPreference = 'Stop'
$Root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$Reports = [IO.Path]::GetFullPath((Join-Path $Root 'reports')) + [IO.Path]::DirectorySeparatorChar
$InputPath = [IO.Path]::GetFullPath((Join-Path $Root $KeeperReceipt))
$Output = [IO.Path]::GetFullPath((Join-Path $Root $Out))
if (-not $InputPath.StartsWith($Reports, [StringComparison]::OrdinalIgnoreCase) -or -not $Output.StartsWith($Reports, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Preview verification paths must remain under workspace reports.'
}
$Report = [ordered]@{
    passed = $false
    requested_idle_seconds = $Seconds
    public_internet_deployment = $false
    scope = 'Observed WSL boot continuity while this verifier makes no Linux calls during its idle interval; not future uptime, HTTP health or proof that no other client exists.'
    source_sha256 = @{ 'scripts/verify_preview_idle.ps1' = (Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant() }
}

try {
    $Keeper = Get-Content -LiteralPath $InputPath -Raw | ConvertFrom-Json
    if (-not $Keeper.passed -or $Keeper.state -ne 'running' -or $Keeper.task_name -notmatch '^MuleNetPreview-[0-9a-f]{12}$') {
        throw 'A passing running-keeper receipt is required.'
    }
    $Expected = (Get-FileHash -LiteralPath (Join-Path $Root 'scripts/start_local_preview.ps1') -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($Keeper.source_sha256.'scripts/start_local_preview.ps1' -ne $Expected) {
        throw 'Keeper source does not match its receipt.'
    }
    $Wsl = Join-Path $env:WINDIR 'System32\wsl.exe'
    $Task = Get-ScheduledTask -TaskName $Keeper.task_name
    if ($Task.State -ne 'Running' -or $Task.Triggers.Count -ne 0 -or $Task.Principal.RunLevel -ne 'Limited') {
        throw 'The bounded on-demand keeper is not running under the expected principal.'
    }
    $Before = (& $Wsl --user root --exec cat /proc/sys/kernel/random/boot_id).Trim()
    if ($LASTEXITCODE -ne 0 -or $Before -notmatch '^[a-f0-9-]{36}$') { throw 'Cannot observe WSL boot identity.' }
    $Clock = [Diagnostics.Stopwatch]::StartNew()
    Start-Sleep -Seconds $Seconds
    $After = (& $Wsl --user root --exec cat /proc/sys/kernel/random/boot_id).Trim()
    $Clock.Stop()
    if ($LASTEXITCODE -ne 0 -or $Before -ne $After -or (Get-ScheduledTask -TaskName $Keeper.task_name).State -ne 'Running') {
        throw 'WSL restarted or its keeper stopped during the observed interval.'
    }
    $Report.passed = $true
    $Report.same_boot_instance = $true
    $Report.elapsed_seconds = $Clock.Elapsed.TotalSeconds
    $Report.keeper_receipt_sha256 = (Get-FileHash -LiteralPath $InputPath -Algorithm SHA256).Hash.ToLowerInvariant()
    $Report.recorded_at = [DateTime]::UtcNow.ToString('o')
} catch {
    $Report.reason = 'Preview continuity verification failed; earlier success is not reused.'
    $Report.error_type = $_.Exception.GetType().Name
}

[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Output)) | Out-Null
[IO.File]::WriteAllText($Output, ($Report | ConvertTo-Json -Depth 8) + "`n", [Text.UTF8Encoding]::new($false))
$Report | ConvertTo-Json -Depth 8
if (-not $Report.passed) { exit 1 }
