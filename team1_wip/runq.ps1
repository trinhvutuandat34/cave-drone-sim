# Run sim jobs two at a time, detached. One job per line of the jobs file: <name> <python args...>
# (# comments and blank lines skipped). Each job writes <name>.log / <name>.err beside the jobs file;
# <jobs>.done appears when all have finished.
param([string]$Jobs, [int]$Max = 2, [string]$After = "")
while ($After -and -not (Test-Path $After)) { Start-Sleep 30 }    # chain behind another queue's .done file
$py = "C:\Users\user\miniforge3\envs\cave-drone\python.exe"
$wd = Split-Path -Parent (Resolve-Path $Jobs)
$procs = @()
foreach ($line in Get-Content $Jobs) {
    $line = $line.Trim()
    if (-not $line -or $line.StartsWith("#")) { continue }
    $parts = $line -split '\s+'
    $name, $rest = $parts[0], $parts[1..($parts.Length - 1)]
    while (@($procs | Where-Object { -not $_.HasExited }).Count -ge $Max) { Start-Sleep 15 }
    $procs += Start-Process -FilePath $py -ArgumentList $rest -WorkingDirectory $wd -RedirectStandardOutput "$wd\$name.log" `
        -RedirectStandardError "$wd\$name.err" -WindowStyle Hidden -PassThru
}
$procs | Wait-Process
"done $(Get-Date)" | Out-File "$Jobs.done"
