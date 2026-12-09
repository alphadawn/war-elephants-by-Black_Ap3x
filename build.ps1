<#
.SYNOPSIS
    Regenerate everything: mesh, FBX, module XML, preview render, viewer page.
.EXAMPLE
    .\build.ps1              # full rebuild
    .\build.ps1 -SkipRender  # skip the slow software render
#>
param([switch]$SkipRender)

$ErrorActionPreference = "Stop"
$tools = Join-Path $PSScriptRoot "tools"

function Step($label, $script) {
    Write-Host "`n== $label" -Foreground Cyan
    Push-Location $tools
    try {
        & py $script
        if ($LASTEXITCODE -ne 0) { throw "$script exited $LASTEXITCODE" }
    } finally { Pop-Location }
}

Step "mesh, skin weights, rigged FBX" "elephant.py"
Step "binary FBX (Blender/Kit)"     "fbx_binary.py"
Step "skeleton_scales.xml"            "gen_xml.py"
Step "verification"                   "verify.py"
if (-not $SkipRender) { Step "preview render" "render.py" }
Step "interactive viewer"             "make_viewer.py"

Write-Host "`n== module XML validation" -Foreground Cyan
& (Join-Path $tools "validate_xml.ps1")

Write-Host "`nBuild complete. Next: import art\war_elephant.fbx in the Modding Kit," -Foreground Green
Write-Host "then run .\deploy.ps1 - see README.md step 3." -Foreground Green
