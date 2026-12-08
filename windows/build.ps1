param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
Push-Location (Join-Path $PSScriptRoot "..")
try {
    & $Python -m PyInstaller --noconfirm --clean --onedir --windowed `
        --name E7-Shop-Reroller `
        --add-data "assets/cov.png:assets" --add-data "assets/mys.png:assets" `
        --add-data "assets/fb.png:assets" --add-data "assets/gui:assets/gui" `
        secret_shop_gui.py
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed (exit $LASTEXITCODE)" }

    $bundle = Join-Path $PWD "dist/E7-Shop-Reroller"
    $exe = Join-Path $bundle "E7-Shop-Reroller.exe"
    $smokeLog = Join-Path $PWD "build/windows-smoke.log"
    $smoke = Start-Process -FilePath $exe -ArgumentList @("--smoke-test", ('"{0}"' -f $smokeLog)) `
        -WorkingDirectory $bundle -WindowStyle Hidden -PassThru
    if (-not $smoke.WaitForExit(60000)) {
        $smoke.Kill()
        throw "Bundle smoke test timed out"
    }
    if ($smoke.ExitCode -ne 0) {
        if (Test-Path -LiteralPath $smokeLog) { Get-Content -LiteralPath $smokeLog }
        throw "Bundle smoke test failed (exit $($smoke.ExitCode))"
    }

    Copy-Item LICENSE, README.md -Destination $bundle
    Compress-Archive -LiteralPath $bundle -DestinationPath "dist/E7-Shop-Reroller-windows-x64.zip" -Force
}
finally {
    Pop-Location
}
