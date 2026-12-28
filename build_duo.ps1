$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python -m pip install -r requirements-duo.txt pyinstaller==6.16.0
if ($LASTEXITCODE) { throw 'Installing dependencies failed' }
$testCount = [int](python -c "import unittest; print(unittest.defaultTestLoader.discover('duo_tests').countTestCases())")
if ($LASTEXITCODE -or $testCount -lt 222) { throw 'Release test count below 222' }
python -m unittest discover -s duo_tests -v
if ($LASTEXITCODE) { throw 'Route tests failed' }
python -m PyInstaller --clean --noconfirm --onefile --windowed --name YOYO_DuoDungeon --version-file duo_version_info.txt --add-data "duo_profiles.json;." --add-data "duo_trails;duo_trails" duo_windows.py
if ($LASTEXITCODE) { throw 'Windows build failed' }
$test = Start-Process -FilePath .\dist\YOYO_DuoDungeon.exe -ArgumentList '--self-test' -Wait -PassThru
if ($test.ExitCode -ne 0) { throw 'Packaged profiles failed verification' }
$uiTest = Start-Process -FilePath .\dist\YOYO_DuoDungeon.exe -ArgumentList '--ui-self-test' -Wait -PassThru
if ($uiTest.ExitCode -ne 0) { throw 'Packaged UI failed verification' }
$fileName = 'YOYO_DuoDungeon_V2.2.1_RC4_Win64.exe'
Copy-Item .\dist\YOYO_DuoDungeon.exe (Join-Path dist $fileName) -Force
Copy-Item DUO-WINDOWS.md dist\使用说明.md -Force
Copy-Item DUO-V2-RELEASE.md dist\验收与回退.md -Force
$hash = (Get-FileHash (Join-Path dist $fileName) -Algorithm SHA256).Hash
$source = $env:GITHUB_SHA
if (-not $source) { $source = 'unknown' }
@{
  version = '2.2.1-rc4'
  author = '杜蕾斯'
  executable = $fileName
  source_commit = $source
  sha256 = $hash
  built_utc = (Get-Date).ToUniversalTime().ToString('o')
  discovered_tests = $testCount
  automated_test_suite_passed = $true
  packaged_profiles_self_test_passed = $true
  packaged_ui_self_test_passed = $true
  live_game_verified = $false
} | ConvertTo-Json | Set-Content -Encoding UTF8 dist\duo_release_manifest.json
Get-FileHash (Join-Path dist $fileName) -Algorithm SHA256
