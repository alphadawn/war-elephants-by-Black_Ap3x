# Validate the module's XML against the schemas shipped with the game.
param(
    [string]$Game = "C:\Program Files (x86)\Steam\steamapps\common\Mount & Blade II Bannerlord"
)

$root = Split-Path -Parent $PSScriptRoot
# Ignore: errors the game's own schema gets wrong, so only real ones fail the run.
#   base_set - soln_action_sets.xsd does not declare it, but Native's own
#              action_sets.xml uses it and the engine reads it (2026-11-30).
# skeleton_scales.xml is not checked: SubModule.xml does not load it (it is inert).
$pairs = @(
    @{ Xml = "Modules\WarElephants\ModuleData\monsters.xml";        Xsd = "Monsters.xsd" },
    @{ Xml = "Modules\WarElephants\ModuleData\action_sets.xml";     Xsd = "soln_action_sets.xsd";
       Ignore = "The 'base_set' attribute is not declared" },
    @{ Xml = "Modules\WarElephants\ModuleData\items\elephants.xml"; Xsd = "Items.xsd" }
)

$fail = 0
foreach ($p in $pairs) {
    $xmlPath = Join-Path $root $p.Xml
    $xsdPath = Join-Path $Game "XmlSchemas\$($p.Xsd)"
    if (-not (Test-Path $xmlPath)) { Write-Host "MISSING $xmlPath" -Foreground Red; $fail++; continue }
    if (-not (Test-Path $xsdPath)) { Write-Host "no schema $($p.Xsd), skipped" -Foreground DarkGray; continue }

    $settings = New-Object System.Xml.XmlReaderSettings
    $settings.ValidationType = [System.Xml.ValidationType]::Schema
    $null = $settings.Schemas.Add($null, $xsdPath)
    $errors = New-Object System.Collections.ArrayList
    $handler = [System.Xml.Schema.ValidationEventHandler] {
        param($s, $e) $null = $errors.Add("$($e.Severity): $($e.Message)")
    }
    $settings.add_ValidationEventHandler($handler)

    $reader = [System.Xml.XmlReader]::Create($xmlPath, $settings)
    try { while ($reader.Read()) { } } finally { $reader.Close() }

    if ($p.Ignore) {
        $kept = @($errors | Where-Object { $_ -notlike "*$($p.Ignore)*" })
        $errors = New-Object System.Collections.ArrayList
        $kept | ForEach-Object { $null = $errors.Add($_) }
    }

    $name = Split-Path $p.Xml -Leaf
    if ($errors.Count -eq 0) {
        Write-Host ("  OK    {0,-22} vs {1}" -f $name, $p.Xsd) -Foreground Green
    } else {
        Write-Host ("  FAIL  {0,-22} vs {1}" -f $name, $p.Xsd) -Foreground Red
        $errors | Select-Object -First 12 | ForEach-Object { Write-Host "          $_" -Foreground Yellow }
        $fail++
    }
}
if ($fail) { Write-Host "`n$fail file(s) with problems." -Foreground Red; exit 1 }
Write-Host "`nAll module XML validates against the game schemas." -Foreground Green
