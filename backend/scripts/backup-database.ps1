param(
    [string]$Database = $env:DB_NAME,
    [string]$DatabaseUser = $env:DB_USER
)

$ErrorActionPreference = "Stop"
$backendRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$backupRoot = Join-Path $backendRoot "backups"
$envFile = Join-Path $backendRoot ".env"

if ((-not $Database -or -not $DatabaseUser) -and (Test-Path -LiteralPath $envFile)) {
    foreach ($line in Get-Content -LiteralPath $envFile) {
        if (-not $Database -and $line -match '^\s*DB_NAME\s*=\s*(.+?)\s*$') {
            $Database = $Matches[1].Trim('"').Trim("'")
        }
        if (-not $DatabaseUser -and $line -match '^\s*DB_USER\s*=\s*(.+?)\s*$') {
            $DatabaseUser = $Matches[1].Trim('"').Trim("'")
        }
    }
}

if (-not $Database -or -not $DatabaseUser) {
    throw "Set DB_NAME and DB_USER before creating a backup."
}
if ($Database -notmatch '^[A-Za-z0-9_.-]+$' -or $DatabaseUser -notmatch '^[A-Za-z0-9_.-]+$') {
    throw "DB_NAME and DB_USER contain unsupported characters."
}

if (-not (Test-Path -LiteralPath $backupRoot)) {
    New-Item -ItemType Directory -Path $backupRoot | Out-Null
}

$resolvedBackupRoot = (Resolve-Path -LiteralPath $backupRoot).Path
if (-not $resolvedBackupRoot.StartsWith($backendRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Backup output must remain inside the backend directory."
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$outputPath = Join-Path $resolvedBackupRoot "edumind-$timestamp.sql"
$errorPath = "$outputPath.error.log"
$processInfo = New-Object System.Diagnostics.ProcessStartInfo
$processInfo.FileName = "docker"
$processInfo.Arguments = "exec edumind-postgres pg_dump -U $DatabaseUser -d $Database --clean --if-exists --no-owner"
$processInfo.UseShellExecute = $false
$processInfo.CreateNoWindow = $true
$processInfo.RedirectStandardOutput = $true
$processInfo.RedirectStandardError = $true

$process = New-Object System.Diagnostics.Process
$process.StartInfo = $processInfo
[void]$process.Start()
$outputStream = [System.IO.File]::Create($outputPath)
try {
    $process.StandardOutput.BaseStream.CopyTo($outputStream)
}
finally {
    $outputStream.Dispose()
}
$errorText = $process.StandardError.ReadToEnd()
$process.WaitForExit()

if ($process.ExitCode -ne 0) {
    [System.IO.File]::WriteAllText($errorPath, $errorText)
    throw "Database backup failed. Review $errorPath."
}

Write-Output "Backup created: $outputPath"
