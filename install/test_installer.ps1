<#
.SYNOPSIS
    Isolated verification suite for install/blender-skills.ps1.
    Runs strictly inside a temporary directory and NEVER touches global agent directories.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$ScriptDir = Split-Path -Path $MyInvocation.MyCommand.Path -Parent
$RepoRoot = Split-Path -Path $ScriptDir -Parent
$InstallerPath = Join-Path $ScriptDir 'blender-skills.ps1'

function Assert-True {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw "ASSERTION FAILED: $Message" }
}

function Write-Utf8Plain {
    param([string]$Path, [string]$Content)
    $parent = Split-Path -Path $Path -Parent
    if ($parent -and -not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    [System.IO.File]::WriteAllText($Path, $Content, [System.Text.UTF8Encoding]::new($false))
}

function Invoke-InstallerRaw {
    param([string[]]$ArgList)
    $exe = (Get-Process -Id $PID).Path
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $joinedArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$InstallerPath`"") + $ArgList
    $psi.Arguments = ($joinedArgs -join ' ')
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.UseShellExecute = $false
    $p = [System.Diagnostics.Process]::Start($psi)
    $stdout = $p.StandardOutput.ReadToEnd()
    $stderr = $p.StandardError.ReadToEnd()
    $p.WaitForExit()
    return [pscustomobject]@{
        exit_code = $p.ExitCode
        stdout    = $stdout
        stderr    = $stderr
    }
}

$tmpRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("bskills_test_" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmpRoot -Force | Out-Null

try {
    Write-Host "=== 1. Creating small synthetic source fixtures (v1 & v2) ==="
    $fixV1 = Join-Path $tmpRoot 'fixture_v1'
    $fixV2 = Join-Path $tmpRoot 'fixture_v2'

    foreach ($fx in @(@{ dir = $fixV1; ver = '0.1.0-beta.1'; tag = 'V1_MARKER' }, @{ dir = $fixV2; ver = '0.2.0-beta.1'; tag = 'V2_MARKER' })) {
        $d = $fx.dir
        Write-Utf8Plain -Path (Join-Path $d 'VERSION') -Content "$($fx.ver)`n"
        foreach ($sk in @('blender-director', 'rigging', 'qa-review')) {
            Write-Utf8Plain -Path (Join-Path $d "skills\$sk\SKILL.md") -Content "---`nname: $sk`ndescription: Fixture $sk ($($fx.tag))`n---`n# $sk`nMarker: $($fx.tag)`nRef: ../references/pipeline/profiles.json`n"
        }
        Write-Utf8Plain -Path (Join-Path $d 'skills\blender-director\scripts\prepare_mcp_script.py') -Content "# $($fx.tag)`n"
        Write-Utf8Plain -Path (Join-Path $d 'skills\qa-review\scripts\run_qa_gate.py') -Content "# $($fx.tag)`n"
        Write-Utf8Plain -Path (Join-Path $d 'skills\references\pipeline\profiles.json') -Content "{ `"version`": `"$($fx.ver)`", `"marker`": `"$($fx.tag)`" }`n"
        Write-Utf8Plain -Path (Join-Path $d 'skills\references\pipeline\blender_common_helpers.py') -Content "# $($fx.tag)`n"
    }

    # Simulated isolated host agent directories
    $envRoot = Join-Path $tmpRoot 'isolated_home'
    $targetDir = Join-Path $envRoot '.agents\skills'
    $agCfg = Join-Path $envRoot '.gemini\config\skills.json'
    $mcpCfg = Join-Path $envRoot '.gemini\config\mcp_config.json'
    $claudeDir = Join-Path $envRoot '.claude\skills'
    $codexDir = Join-Path $envRoot '.codex\skills'
    $backupRoot = Join-Path $envRoot 'backups'

    # Pre-seed 3rd-party skill, unrelated skills.json entry, and dummy MCP config
    $thirdPartyTarget = Join-Path $targetDir 'third-party-demo\SKILL.md'
    Write-Utf8Plain -Path $thirdPartyTarget -Content "---`nname: third-party-demo`ndescription: Keep me safe`n---`n"
    Write-Utf8Plain -Path $agCfg -Content "{ `"entries`": [ { `"path`": `"./custom/other-skills`", `"exclude`": [] } ] }`n"
    Write-Utf8Plain -Path $mcpCfg -Content "{ `"mcpServers`": { `"blender`": { `"command`": `"uvx`" } } }`n"
    $mcpHashBefore = (Get-FileHash -LiteralPath $mcpCfg -Algorithm SHA256).Hash

    Write-Host "=== 2. Testing -DryRun ==="
    $rDry = Invoke-InstallerRaw @(
        '-Action', 'Install', '-SourcePath', "`"$fixV1`"", '-TargetDir', "`"$targetDir`"",
        '-AntigravityConfigPath', "`"$agCfg`"", '-ClaudeSkillsDir', "`"$claudeDir`"",
        '-CodexSkillsDir', "`"$codexDir`"", '-BackupRoot', "`"$backupRoot`"",
        '-Agents', 'antigravity,claude-code,codex', '-DryRun'
    )
    Assert-True ($rDry.exit_code -eq 0) "DryRun failed: $($rDry.stderr)"
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $targetDir 'blender-director'))) "DryRun mutated TargetDir!"
    Assert-True (-not (Test-Path -LiteralPath $claudeDir)) "DryRun created Claude dir!"

    Write-Host "=== 3. Testing clean install & 3rd-party preservation ==="
    $rInst = Invoke-InstallerRaw @(
        '-Action', 'Install', '-SourcePath', "`"$fixV1`"", '-TargetDir', "`"$targetDir`"",
        '-AntigravityConfigPath', "`"$agCfg`"", '-ClaudeSkillsDir', "`"$claudeDir`"",
        '-CodexSkillsDir', "`"$codexDir`"", '-BackupRoot', "`"$backupRoot`"",
        '-Agents', 'antigravity,claude-code,codex'
    )
    Assert-True ($rInst.exit_code -eq 0) "Clean install failed: $($rInst.stderr)`n$($rInst.stdout)"
    Assert-True (Test-Path -LiteralPath $thirdPartyTarget) "3rd-party skill deleted!"
    Assert-True (Test-Path -LiteralPath (Join-Path $targetDir 'blender-director\SKILL.md')) "blender-director missing"
    Assert-True (Test-Path -LiteralPath (Join-Path $targetDir 'references\pipeline\profiles.json')) "shared references missing"
    Assert-True (Test-Path -LiteralPath (Join-Path $claudeDir 'blender-director\SKILL.md')) "Claude junction missing"
    Assert-True (Test-Path -LiteralPath (Join-Path $codexDir 'references\pipeline\profiles.json')) "Codex custom junction missing"
    $agContent = ([System.IO.File]::ReadAllText($agCfg) | ConvertFrom-Json)
    Assert-True (@($agContent.entries).Count -eq 2) "Antigravity skills.json clobbered existing entry"
    Assert-True ((Get-FileHash -LiteralPath $mcpCfg -Algorithm SHA256).Hash -eq $mcpHashBefore) "mcp_config.json was altered!"

    Write-Host "=== 4. Testing idempotent reinstall ==="
    $rReinst = Invoke-InstallerRaw @(
        '-Action', 'Install', '-SourcePath', "`"$fixV1`"", '-TargetDir', "`"$targetDir`"",
        '-AntigravityConfigPath', "`"$agCfg`"", '-ClaudeSkillsDir', "`"$claudeDir`"",
        '-CodexSkillsDir', "`"$codexDir`"", '-BackupRoot', "`"$backupRoot`"",
        '-Agents', 'antigravity,claude-code,codex'
    )
    Assert-True ($rReinst.exit_code -eq 0) "Idempotent reinstall failed: $($rReinst.stderr)"

    Write-Host "=== 5. Testing -Action Status ==="
    $rStatus = Invoke-InstallerRaw @(
        '-Action', 'Status', '-TargetDir', "`"$targetDir`"", '-BackupRoot', "`"$backupRoot`""
    )
    Assert-True ($rStatus.exit_code -eq 0) "Status action failed"
    Assert-True ($rStatus.stdout -match '0\.1\.0-beta\.1') "Status missing version"

    Write-Host "=== 6. Testing local modification protection (Update without & with -Force) ==="
    $modFile = Join-Path $targetDir 'rigging\SKILL.md'
    Add-Content -LiteralPath $modFile -Value "`n# LOCAL_CUSTOM_EDIT`n"
    $rBlocked = Invoke-InstallerRaw @(
        '-Action', 'Update', '-SourcePath', "`"$fixV2`"", '-TargetDir', "`"$targetDir`"",
        '-AntigravityConfigPath', "`"$agCfg`"", '-ClaudeSkillsDir', "`"$claudeDir`"",
        '-CodexSkillsDir', "`"$codexDir`"", '-BackupRoot', "`"$backupRoot`"",
        '-Agents', 'antigravity,claude-code,codex'
    )
    Assert-True ($rBlocked.exit_code -ne 0) "Update silently overwrote local modification without -Force!"

    Write-Host "=== 7. Testing automatic rollback on mid-update failure ==="
    $rRollback = Invoke-InstallerRaw @(
        '-Action', 'Update', '-SourcePath', "`"$fixV2`"", '-TargetDir', "`"$targetDir`"",
        '-AntigravityConfigPath', "`"$agCfg`"", '-ClaudeSkillsDir', "`"$claudeDir`"",
        '-CodexSkillsDir', "`"$codexDir`"", '-BackupRoot', "`"$backupRoot`"",
        '-Agents', 'antigravity,claude-code,codex', '-Force', '-SimulateFailure'
    )
    Assert-True ($rRollback.exit_code -ne 0) "SimulatedFailure should have exited non-zero"
    $rolledText = [System.IO.File]::ReadAllText((Join-Path $targetDir 'blender-director\SKILL.md'))
    Assert-True ($rolledText -match 'V1_MARKER' -and $rolledText -notmatch 'V2_MARKER') "Automatic rollback did not restore V1_MARKER!"
    $rolledRig = [System.IO.File]::ReadAllText($modFile)
    Assert-True ($rolledRig -match 'LOCAL_CUSTOM_EDIT') "Automatic rollback lost backed-up local modification!"

    Write-Host "=== 8. Testing clean Update -Force to v2 & manual -Action Recover ==="
    $rUpd = Invoke-InstallerRaw @(
        '-Action', 'Update', '-SourcePath', "`"$fixV2`"", '-TargetDir', "`"$targetDir`"",
        '-AntigravityConfigPath', "`"$agCfg`"", '-ClaudeSkillsDir', "`"$claudeDir`"",
        '-CodexSkillsDir', "`"$codexDir`"", '-BackupRoot', "`"$backupRoot`"",
        '-Agents', 'antigravity,claude-code,codex', '-Force'
    )
    Assert-True ($rUpd.exit_code -eq 0) "Forced Update failed: $($rUpd.stderr)"
    Assert-True (([System.IO.File]::ReadAllText((Join-Path $targetDir 'blender-director\SKILL.md'))) -match 'V2_MARKER') "Update did not write V2_MARKER"

    $rRec = Invoke-InstallerRaw @(
        '-Action', 'Recover', '-TargetDir', "`"$targetDir`"", '-AntigravityConfigPath', "`"$agCfg`"",
        '-ClaudeSkillsDir', "`"$claudeDir`"", '-CodexSkillsDir', "`"$codexDir`"", '-BackupRoot', "`"$backupRoot`""
    )
    Assert-True ($rRec.exit_code -eq 0) "Recover failed: $($rRec.stderr)"
    Assert-True (([System.IO.File]::ReadAllText((Join-Path $targetDir 'blender-director\SKILL.md'))) -match 'V1_MARKER') "Recover did not restore V1_MARKER"

    Write-Host "=== 9. Testing selective -Action Uninstall ==="
    $rUninst = Invoke-InstallerRaw @(
        '-Action', 'Uninstall', '-TargetDir', "`"$targetDir`"", '-AntigravityConfigPath', "`"$agCfg`"",
        '-ClaudeSkillsDir', "`"$claudeDir`"", '-CodexSkillsDir', "`"$codexDir`"", '-BackupRoot', "`"$backupRoot`"", '-Force'
    )
    Assert-True ($rUninst.exit_code -eq 0) "Uninstall failed: $($rUninst.stderr)"
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $targetDir 'blender-director'))) "Managed skill not removed"
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $claudeDir 'blender-director'))) "Claude junction not removed"
    Assert-True (Test-Path -LiteralPath $thirdPartyTarget) "Uninstall deleted unrelated 3rd-party skill!"
    $agAfter = ([System.IO.File]::ReadAllText($agCfg) | ConvertFrom-Json)
    Assert-True (@($agAfter.entries).Count -eq 1 -and $agAfter.entries[0].path -eq './custom/other-skills') "Uninstall damaged existing skills.json entries!"
    Assert-True ((Get-FileHash -LiteralPath $mcpCfg -Algorithm SHA256).Hash -eq $mcpHashBefore) "Uninstall touched mcp_config.json!"

    Write-Host "=== 10. Full local repo package smoke install + static validation ==="
    $smokeRoot = Join-Path $tmpRoot 'smoke_full'
    $smokeTarget = Join-Path $smokeRoot '.agents\skills'
    $smokeAg = Join-Path $smokeRoot '.gemini\config\skills.json'
    $smokeClaude = Join-Path $smokeRoot '.claude\skills'
    $smokeCodex = Join-Path $smokeRoot '.codex\skills'
    $smokeBackup = Join-Path $smokeRoot 'backups'

    $rFull = Invoke-InstallerRaw @(
        '-Action', 'Install', '-SourcePath', "`"$RepoRoot`"", '-TargetDir', "`"$smokeTarget`"",
        '-AntigravityConfigPath', "`"$smokeAg`"", '-ClaudeSkillsDir', "`"$smokeClaude`"",
        '-CodexSkillsDir', "`"$smokeCodex`"", '-BackupRoot', "`"$smokeBackup`"",
        '-Agents', 'antigravity,claude-code,codex'
    )
    Assert-True ($rFull.exit_code -eq 0) "Full repo smoke install failed: $($rFull.stderr)`n$($rFull.stdout)"

    $smokeManifest = ([System.IO.File]::ReadAllText((Join-Path $smokeTarget '.blender-skills-manifest.json')) | ConvertFrom-Json)
    $actualSkills = @(Get-ChildItem -LiteralPath (Join-Path $RepoRoot 'skills') -Directory | Where-Object { $_.Name -ne 'references' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md')) }).Count
    Assert-True ($smokeManifest.skills_count -eq $actualSkills) "Manifest skills_count mismatch: $($smokeManifest.skills_count) != $actualSkills"

    $pyCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($pyCmd) {
        $runner = Join-Path $smokeTarget 'references\pipeline\tests\run_all_tests.py'
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $pOut = & $pyCmd.Source -B $runner --static-only --skills-manifest $smokeAg --claude-skills-dir $smokeClaude 2>&1
        $pyRc = $LASTEXITCODE
        $ErrorActionPreference = $prevEap
        if ($pyRc -ne 0) {
            throw "Isolated smoke static verification failed (rc=$pyRc):`n$($pOut | Out-String)"
        }
    }

    Write-Host "[OK] All 10 installer test scenarios + full isolated repo smoke check passed!" -ForegroundColor Green
} finally {
    if (Test-Path -LiteralPath $tmpRoot) {
        Remove-Item -LiteralPath $tmpRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
