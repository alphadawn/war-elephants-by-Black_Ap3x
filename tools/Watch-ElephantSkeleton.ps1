<#
.SYNOPSIS
    Watches the elephant mesh tpac and re-applies the skeleton transplant whenever
    the Modding Kit overwrites it.

.DESCRIPTION
    A Kit import or Save regenerates war_elephant_body_geo.tpac from the FBX. The
    FBX has no SkeletonUserData, so the regenerated tpac comes back with
    Usage='other', 60 empty Bodies and 0 constraints - and the elephant goes
    invisible in world again.

    Leave this running while you work in the Kit. After each save it waits for the
    file to settle, checks whether the skeleton needs fixing, and re-runs the
    transplant only if it does. It is idempotent: a file that is already correct is
    left alone.

    Stop it with Ctrl+C.

.PARAMETER Once
    Check and fix a single time, then exit. Use this if you would rather run it
    manually after each save than leave a watcher open.

.PARAMETER NoClipCheck
    Skip the animation clip sanity check (quad_movement on the right clips).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\Watch-ElephantSkeleton.ps1
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\Watch-ElephantSkeleton.ps1 -Once
#>
[CmdletBinding()]
param(
    [string] $Tpac,
    [switch] $Once,
    [switch] $NoClipCheck,
    [int]    $PollSeconds = 2,
    [int]    $SettleMs    = 1500
)

$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
if (-not $Tpac) {
    $Tpac = Join-Path $Root 'Modules\WarElephants\Assets\war_elephant\war_elephant_body_geo.tpac'
}
$Transplant = Join-Path $Root 'tools\elephant_skeleton_transplant.py'
$ClipCheck  = Join-Path $Root 'tools\check_clip_flags.py'

function Write-Stamp {
    param([string]$Message, [string]$Colour = 'Gray')
    Write-Host ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $Message) -ForegroundColor $Colour
}

function Get-Python {
    foreach ($c in @('python', 'py')) {
        $cmd = Get-Command $c -ErrorAction SilentlyContinue
        if ($cmd) { return $cmd.Source }
    }
    throw "Python not found on PATH. Install it, or run the transplant manually."
}

# Wait until the file stops changing AND can be opened for read - the Kit may
# still be writing when the timestamp first moves.
function Wait-ForSettle {
    param([string]$Path)
    $deadline = (Get-Date).AddSeconds(60)
    $last = $null
    while ((Get-Date) -lt $deadline) {
        if (-not (Test-Path $Path)) { Start-Sleep -Milliseconds $SettleMs; continue }
        $fi = Get-Item $Path -Force
        $sig = "$($fi.Length)|$($fi.LastWriteTimeUtc.Ticks)"
        if ($sig -eq $last) {
            try {
                $fs = [System.IO.File]::Open($Path, 'Open', 'Read', 'None')
                $fs.Close()
                return $true            # stable and not locked
            } catch {
                # still held by the Kit
            }
        }
        $last = $sig
        Start-Sleep -Milliseconds $SettleMs
    }
    return $false
}

function Invoke-FixIfNeeded {
    param([string]$Python)

    if (-not (Wait-ForSettle -Path $Tpac)) {
        Write-Stamp "file never settled (still locked after 60s) - skipping" 'Yellow'
        return
    }

    & $Python $Transplant $Tpac --check | ForEach-Object { Write-Stamp "  $_" }
    $code = $LASTEXITCODE

    switch ($code) {
        0 {
            Write-Stamp "skeleton already correct - nothing to do" 'DarkGray'
        }
        2 {
            Write-Stamp "skeleton reset by the Kit - re-applying transplant..." 'Yellow'
            $out = & $Python $Transplant $Tpac 2>&1
            if ($LASTEXITCODE -eq 0) {
                $out | Where-Object { $_ -match 'Usage|Bodies|Constraints|Wrote|Backup' } |
                    ForEach-Object { Write-Stamp "  $_" }
                & $Python $Transplant $Tpac --check | ForEach-Object { Write-Stamp "  $_" }
                if ($LASTEXITCODE -eq 0) {
                    Write-Stamp "FIXED - elephant will render in world" 'Green'
                } else {
                    Write-Stamp "transplant ran but verification FAILED - check manually" 'Red'
                }
            } else {
                Write-Stamp "transplant FAILED:" 'Red'
                $out | ForEach-Object { Write-Stamp "  $_" 'Red' }
            }
        }
        default {
            Write-Stamp "could not read the skeleton (exit $code) - is the mesh imported?" 'Red'
        }
    }

    if (-not $NoClipCheck) {
        $clip = & $Python $ClipCheck 2>&1
        $clipCode = $LASTEXITCODE
        $clip | ForEach-Object { Write-Stamp "  $_" $(if ($clipCode -eq 0) { 'DarkGray' } else { 'Red' }) }
    }
}

# ----------------------------------------------------------------------------

$python = Get-Python

Write-Host ""
Write-Host "  Elephant skeleton auto-fix" -ForegroundColor Cyan
Write-Host "  --------------------------" -ForegroundColor Cyan
Write-Host "  watching : $Tpac"
Write-Host "  python   : $python"
Write-Host ""

if (-not (Test-Path $Tpac)) {
    Write-Stamp "tpac does not exist yet - will wait for it to appear" 'Yellow'
}

Write-Stamp "initial check..."
Invoke-FixIfNeeded -Python $python

if ($Once) {
    Write-Host ""
    Write-Stamp "done (-Once)" 'Cyan'
    exit 0
}

Write-Host ""
Write-Stamp "watching for Kit saves - press Ctrl+C to stop" 'Cyan'

$lastSig = ''
if (Test-Path $Tpac) {
    $fi = Get-Item $Tpac -Force
    $lastSig = "$($fi.Length)|$($fi.LastWriteTimeUtc.Ticks)"
}

while ($true) {
    Start-Sleep -Seconds $PollSeconds
    if (-not (Test-Path $Tpac)) { continue }

    $fi  = Get-Item $Tpac -Force
    $sig = "$($fi.Length)|$($fi.LastWriteTimeUtc.Ticks)"
    if ($sig -eq $lastSig) { continue }

    Write-Host ""
    Write-Stamp "tpac changed - the Kit saved" 'White'
    Invoke-FixIfNeeded -Python $python

    # Re-read AFTER our own write so we do not retrigger on it.
    $fi = Get-Item $Tpac -Force
    $lastSig = "$($fi.Length)|$($fi.LastWriteTimeUtc.Ticks)"
}
