<#
.SYNOPSIS
    Install the WarElephants module into Mount & Blade II: Bannerlord.

.EXAMPLE
    .\deploy.ps1              # copy the module in
    .\deploy.ps1 -Link        # junction instead, so edits go live (needs admin)
    .\deploy.ps1 -WhatIf      # show what would happen
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$Game = "C:\Program Files (x86)\Steam\steamapps\common\Mount & Blade II Bannerlord",
    [switch]$Link
)

$ErrorActionPreference = "Stop"
$src = Join-Path $PSScriptRoot "Modules\WarElephants"
$dst = Join-Path $Game "Modules\WarElephants"

if (-not (Test-Path $src)) { throw "Module source not found: $src" }
if (-not (Test-Path (Join-Path $Game "bin"))) { throw "Bannerlord not found at: $Game" }

# The mesh names in elephants.xml only resolve if an AssetPackage supplies
# them: 'war_elephant' (the mount) and 'elephant_howdah' (the barding).
$pkg = Join-Path $src "AssetPackages"
$tpac = @(if (Test-Path $pkg) { Get-ChildItem $pkg -Filter *.tpac -ErrorAction SilentlyContinue })
if ($tpac.Count -eq 0) {
    Write-Host "NOTE: no .tpac in Modules\WarElephants\AssetPackages." -Foreground Yellow
    Write-Host "      The XML will load, but neither the elephant nor the howdah" -Foreground Yellow
    Write-Host "      has a mesh yet. Import art\war_elephant_realistic.fbx (as war_elephant)," -Foreground Yellow
    Write-Host "      art\elephant_howdah.fbx, and war_elephant_rear_attack_2.fbx in the Modding Kit." -Foreground Yellow
    Write-Host ""
} else {
    Write-Host ("AssetPackages: " + ($tpac | ForEach-Object { "{0} ({1:N0} KB)" -f $_.Name, ($_.Length / 1KB) }) -join ", ") -Foreground Cyan
    Write-Host "Check in-game that BOTH meshes resolve: the mount 'war_elephant'" -Foreground Cyan
    Write-Host "and the harness 'elephant_howdah'. If the howdah is invisible," -Foreground Cyan
    Write-Host "it was not saved into the package - re-import elephant_howdah.fbx." -Foreground Cyan
    Write-Host ""
}

if (Test-Path $dst) {
    $item = Get-Item $dst -Force
    if ($item.LinkType) {
        if ($PSCmdlet.ShouldProcess($dst, "remove existing link")) {
            $item.Delete()
        }
    } elseif ($PSCmdlet.ShouldProcess($dst, "remove existing copy")) {
        Remove-Item $dst -Recurse -Force
    }
}

if ($Link) {
    if ($PSCmdlet.ShouldProcess($dst, "junction -> $src")) {
        $null = New-Item -ItemType Junction -Path $dst -Target $src
        Write-Host "Linked $dst -> $src" -Foreground Green
    }
} else {
    if ($PSCmdlet.ShouldProcess($dst, "copy from $src")) {
        Copy-Item $src $dst -Recurse -Force
        Write-Host "Copied module to $dst" -Foreground Green
    }
}

# The Modding Kit needs BOTH folders on the deployed module. AssetPackages
# holds the compiled .tpac the game loads; EmAssetPackages is the editor's
# editable-package folder, and the Resource Browser only lists modules that
# have it - without it the module never appears in the import tree.
foreach ($folder in "AssetPackages", "EmAssetPackages") {
    $dstPkg = Join-Path $dst $folder
    if (-not (Test-Path $dstPkg)) {
        $null = New-Item -ItemType Directory -Path $dstPkg -Force
    }
}

Write-Host ""
Write-Host "Next: launch the game, enable 'War Elephants' in the launcher's" -Foreground Cyan
Write-Host "Single Player mod list, and load it AFTER Native/SandBoxCore/Sandbox." -Foreground Cyan
