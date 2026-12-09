<#
.SYNOPSIS
Creates WarElephants' full horse action set from the installed Native set.

.DESCRIPTION
Bannerlord action sets do not support inheritance. This copies Native's
as_horse mapping verbatim under a new id. Pass -UseCustomRear only after the
custom clip has been confirmed to exist in the client AssetPackages .tpac.
Run it again after a Bannerlord update to refresh the copied stock mappings.
#>
[CmdletBinding()]
param(
    [string]$Game = "C:\Program Files (x86)\Steam\steamapps\common\Mount & Blade II Bannerlord",
    [switch]$UseCustomRear
)

$ErrorActionPreference = "Stop"
$nativePath = Join-Path $Game "Modules\Native\ModuleData\action_sets.xml"
$outputPath = Join-Path (Split-Path -Parent $PSScriptRoot) "Modules\WarElephants\ModuleData\action_sets.xml"

if (-not (Test-Path -LiteralPath $nativePath)) {
    throw "Native action-set file not found: $nativePath"
}

[xml]$native = Get-Content -LiteralPath $nativePath
$horseSet = $native.SelectSingleNode('/action_sets/action_set[@id="as_horse"]')
if ($null -eq $horseSet) {
    throw "Could not find Native action set 'as_horse'."
}

$output = New-Object System.Xml.XmlDocument
$null = $output.AppendChild($output.CreateXmlDeclaration("1.0", "utf-8", $null))
$root = $output.CreateElement("action_sets")
$null = $output.AppendChild($root)
$null = $root.AppendChild($output.CreateComment("Native as_horse snapshot; only the two rear mappings below differ."))
$elephantSet = $output.ImportNode($horseSet, $true)
$elephantSet.SetAttribute("id", "as_war_elephant")

if ($UseCustomRear) {
    foreach ($type in "act_horse_rear", "act_horse_rear_damaged") {
        $action = $elephantSet.SelectSingleNode("action[@type='$type']")
        if ($null -eq $action) {
            throw "Native as_horse is missing required action '$type'."
        }
        $action.SetAttribute("animation", "war_elephant_rear_attack_2")
    }
}

$null = $root.AppendChild($elephantSet)
$settings = New-Object System.Xml.XmlWriterSettings
$settings.Indent = $true
$settings.Encoding = New-Object System.Text.UTF8Encoding($false)
$writer = [System.Xml.XmlWriter]::Create($outputPath, $settings)
try {
    $output.Save($writer)
} finally {
    $writer.Dispose()
}

Write-Host "Wrote $outputPath"
if ($UseCustomRear) {
    Write-Host "Copied $($elephantSet.SelectNodes('action').Count) horse actions; rear slots use war_elephant_rear_attack_2."
} else {
    Write-Host "Copied $($elephantSet.SelectNodes('action').Count) horse actions; Native rear clips retained for a safe fallback."
}
