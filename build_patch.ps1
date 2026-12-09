# Builds the WarElephants Harmony patch DLL straight into the module.
# No project file / NuGet needed - single csc.exe invocation against the game assemblies.
#
#   powershell -ExecutionPolicy Bypass -File build_patch.ps1
#
# The game must be CLOSED (the DLL is locked while it runs).

$ErrorActionPreference = "Stop"

$game = "C:\Program Files (x86)\Steam\steamapps\common\Mount & Blade II Bannerlord"
$bin  = Join-Path $game "bin\Win64_Shipping_Client"
$nat  = Join-Path $game "Modules\Native\bin\Win64_Shipping_Client"
$sbv  = Join-Path $game "Modules\SandBox\bin\Win64_Shipping_Client"
$har  = Join-Path $game "Modules\Bannerlord.Harmony\bin\Win64_Shipping_Client\0Harmony.dll"
$ns   = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\netstandard.dll"
$csc  = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"

$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
# every .cs in the folder, so new behaviours do not need a build-script edit
$srcDir = Join-Path $repo "src\WarElephants"
$src = @(Get-ChildItem -Path $srcDir -Filter *.cs | ForEach-Object { $_.FullName })
$out  = Join-Path $repo "Modules\WarElephants\bin\Win64_Shipping_Client"

New-Item -ItemType Directory -Force -Path $out | Out-Null

$refs = @(
    $ns, $har,
    (Join-Path $bin "TaleWorlds.Core.dll"),
    (Join-Path $bin "TaleWorlds.Library.dll"),
    (Join-Path $bin "TaleWorlds.MountAndBlade.dll"),
    (Join-Path $bin "TaleWorlds.ObjectSystem.dll"),
    (Join-Path $bin "TaleWorlds.Engine.dll"),
    (Join-Path $bin "TaleWorlds.InputSystem.dll"),
    (Join-Path $bin "TaleWorlds.Localization.dll"),
    (Join-Path $bin "TaleWorlds.SaveSystem.dll"),
    (Join-Path $bin "TaleWorlds.DotNet.dll"),
    (Join-Path $nat "TaleWorlds.MountAndBlade.View.dll"),
    (Join-Path $sbv "SandBox.View.dll"),
    (Join-Path $bin "TaleWorlds.CampaignSystem.dll"),
    # the elephant formation's order-card icon, marker and shout (ElephantFormationUi.cs)
    (Join-Path $bin "TaleWorlds.MountAndBlade.ViewModelCollection.dll"),
    (Join-Path $bin "TaleWorlds.MountAndBlade.GauntletUI.Widgets.dll"),
    (Join-Path $bin "TaleWorlds.GauntletUI.dll"),
    (Join-Path $bin "TaleWorlds.TwoDimension.dll"),
    (Join-Path $bin "TaleWorlds.Engine.GauntletUI.dll"),
    # the order of battle screen's class icon: a widget's bound data (GauntletView)
    (Join-Path $bin "TaleWorlds.GauntletUI.Data.dll"),
    # TaleWorlds.Library's Vec2 has a System.Numerics.Vector2 overload, so any
    # new Vec2(x, y) needs this even though nothing here uses it directly
    (Join-Path $bin "System.Numerics.Vectors.dll")
)

$missing = $refs | Where-Object { -not (Test-Path $_) }
if ($missing) {
    Write-Host "Missing references:" -ForegroundColor Red
    $missing | ForEach-Object { Write-Host "  $_" }
    exit 1
}

$dll = Join-Path $out "WarElephants.dll"
$args = @("/nologo", "/target:library", "/optimize+", "/out:`"$dll`"") +
        ($refs | ForEach-Object { "/r:`"$_`"" }) +
        ($src | ForEach-Object { "`"$_`"" })

& $csc $args
if ($LASTEXITCODE -ne 0) { Write-Host "BUILD FAILED" -ForegroundColor Red; exit 1 }

$f = Get-Item $dll
Write-Host ("BUILT {0}  {1} bytes  {2}" -f $f.FullName, $f.Length, $f.LastWriteTime) -ForegroundColor Green
Write-Host "Runtime log will appear at: $out\warelephants_patch.log"

