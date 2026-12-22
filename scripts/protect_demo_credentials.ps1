[CmdletBinding()]
param([Parameter(Mandatory)][string]$Path)

$ErrorActionPreference = 'Stop'
$env:PSModulePath = [IO.Path]::Combine($PSHOME, 'Modules')
$Root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$DemoRoot = [IO.Path]::GetFullPath((Join-Path $Root '.tools/demo')) + [IO.Path]::DirectorySeparatorChar
$Target = [IO.Path]::GetFullPath($Path)
if (-not $Target.StartsWith($DemoRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Only an owned demo credentials file can be protected by this helper.'
}
$Relative = $Target.Substring($DemoRoot.Length)
if (-not [regex]::IsMatch($Relative, '^[a-z0-9][a-z0-9-]{0,39}\\private\.env$')) {
    throw 'Expected the bounded demo run directory and private.env filename.'
}
$Parent = $Target
while ($Parent.Length -gt $Root.Length) {
    $Item = Get-Item -LiteralPath $Parent -Force
    if ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'Demo credentials paths must not contain reparse points.'
    }
    $Parent = [IO.Path]::GetDirectoryName($Parent)
}
if ((Get-Item -LiteralPath $Target -Force).PSIsContainer) { throw 'A credentials file is required.' }
$User = [Security.Principal.WindowsIdentity]::GetCurrent().User
$Allowed = @($User.Value, 'S-1-5-18')
$Acl = [Security.AccessControl.FileSecurity]::new()
$Acl.SetAccessRuleProtection($true, $false)
foreach ($Sid in $Allowed) {
    $Acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
        [Security.Principal.SecurityIdentifier]::new($Sid), 'FullControl', 'Allow'))
}
$File = [IO.FileInfo]::new($Target)
if ($PSVersionTable.PSEdition -eq 'Desktop') {
    $File.SetAccessControl($Acl)
} else {
    [IO.FileSystemAclExtensions]::SetAccessControl($File, $Acl)
}
$Verified = Get-Acl -LiteralPath $Target
$Rules = @($Verified.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]))
if (-not $Verified.AreAccessRulesProtected -or $Rules.Count -ne 2 -or @($Rules | Where-Object {
    $_.IdentityReference.Value -notin $Allowed -or $_.IsInherited -or
    $_.AccessControlType -ne 'Allow' -or $_.FileSystemRights -ne 'FullControl'
}).Count) {
    throw 'Owner-and-SYSTEM-only credentials permissions were not established.'
}
@{ passed = $true; kind = 'windows_acl'; owner_and_system_only = $true; contents_read = $false } | ConvertTo-Json -Compress
