[CmdletBinding()]
param(
    [ValidateRange(1, 12)][int]$Hours = 12,
    [switch]$Stop,
    [string]$Out = 'reports/local-preview-keeper.json'
)

$ErrorActionPreference = 'Stop'
$Root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$Reports = [IO.Path]::GetFullPath((Join-Path $Root 'reports')) + [IO.Path]::DirectorySeparatorChar
$Output = [IO.Path]::GetFullPath((Join-Path $Root $Out))
if (-not $Output.StartsWith($Reports, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Preview receipt must remain under the workspace reports directory.'
}
$Digest = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($Root))).ToLowerInvariant()
$Name = 'MuleNetPreview-' + $Digest.Substring(0, 12)
$Description = "MuleNet on-demand loopback preview keeper for $Root. No logon trigger or credentials."
$Shell = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
$Wsl = Join-Path $env:WINDIR 'System32\wsl.exe'
$Arguments = '-NoLogo -NoProfile -NonInteractive -WindowStyle Hidden -Command "& ''' + $Wsl + ''' --user root --exec sleep ' + ($Hours * 3600) + '; exit $LASTEXITCODE"'
$Existing = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue

if ($Existing -and ($Existing.Description -ne $Description -or $Existing.Actions.Count -ne 1 -or $Existing.Actions[0].Execute -ne $Shell -or $Existing.Triggers.Count -ne 0)) {
    throw 'An unrelated task occupies the preview name; it was not modified.'
}

if ($Stop) {
    if ($Existing) {
        Stop-ScheduledTask -TaskName $Name
        Unregister-ScheduledTask -TaskName $Name -Confirm:$false
    }
    $State = 'stopped'
} else {
    if ($Existing) {
        throw 'Preview task already exists. Use -Stop before deliberately starting a new bounded session.'
    }
    $Action = New-ScheduledTaskAction -Execute $Shell -Argument $Arguments
    $Principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().User.Value) -LogonType Interactive -RunLevel Limited
    $Settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours $Hours) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $Name -Action $Action -Principal $Principal -Settings $Settings -Description $Description | Out-Null
    Start-ScheduledTask -TaskName $Name
    Start-Sleep -Seconds 3
    $Task = Get-ScheduledTask -TaskName $Name
    if ($Task.State -ne 'Running') {
        throw 'The background preview keeper did not remain running; no uptime claim is made.'
    }
    $State = 'running'
}

$Report = [ordered]@{
    passed = $true
    recorded_at = [DateTime]::UtcNow.ToString('o')
    task_name = $Name
    state = $State
    maximum_hours = $Hours
    logon_trigger = $false
    windows_run_level = 'Limited'
    credentials_read_or_changed = $false
    services_reconfigured = $false
    source_sha256 = @{ 'scripts/start_local_preview.ps1' = (Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant() }
    scope = 'On-demand local WSL keeper, not service provisioning, HTTP health, public deployment or a guarantee through host sleep/logout.'
}
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Output)) | Out-Null
[IO.File]::WriteAllText($Output, ($Report | ConvertTo-Json -Depth 8) + "`n", [Text.UTF8Encoding]::new($false))
$Report | ConvertTo-Json -Depth 8
