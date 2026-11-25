<#
.SYNOPSIS
    Official Windows installer, updater, uninstaller, status inspector, and recovery tool for blender-skills.

.DESCRIPTION
    Manages centralized installation of the Blender Skills ecosystem (all Blender SKILL.md folders,
    shared references, profiles.json, pipeline state helpers, and executable validators) into TargetDir
    (default: $env:USERPROFILE\.agents\skills), while safely configuring discovery for Google Antigravity,
    Claude Code, and OpenAI Codex without touching unrelated third-party skills or MCP configurations.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -Agents antigravity,claude-code -Version v0.1.0-beta.1

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Update
#>
[CmdletBinding()]
param(
    [ValidateSet('Install', 'Update', 'Uninstall', 'Status', 'Versions', 'Recover')]
    [string]$Action = 'Install',

    [string[]]$Agents = @('auto'),

    [string]$Version = '',

    [string]$SourcePath = '',

    [string]$RepoUrl = 'https://github.com/Tsilveira1202/blender-skills.git',

    [string]$TargetDir = $(Join-Path $env:USERPROFILE '.agents\skills'),

    [string]$AntigravityConfigPath = $(Join-Path $env:USERPROFILE '.gemini\config\skills.json'),

    [string]$ClaudeSkillsDir = $(Join-Path $env:USERPROFILE '.claude\skills'),

    [string]$CodexSkillsDir = $(Join-Path $env:USERPROFILE '.codex\skills'),

    [string]$BackupRoot = '',

    [string]$BackupId = '',

    [switch]$DryRun,

    [switch]$Force,

    [switch]$SimulateFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Utf8NoBom = [System.Text.UTF8Encoding]::new($false)
$ManifestFileName = '.blender-skills-manifest.json'
$ManifestSchemaVersion = '1.0.0'

function Write-Info {
    param([string]$Message)
    Write-Host "[blender-skills] $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "[blender-skills] [OK] $Message" -ForegroundColor Green
}

function Write-WarnLine {
    param([string]$Message)
    Write-Host "[blender-skills] [WARN] $Message" -ForegroundColor Yellow
}

function Write-ErrLine {
    param([string]$Message)
    Write-Host "[blender-skills] [ERROR] $Message" -ForegroundColor Red
}

function Normalize-PathString {
    param([string]$PathValue)
    if ([string]::IsNullOrWhiteSpace($PathValue)) { return '' }
    try {
        return ([System.IO.Path]::GetFullPath($PathValue)).TrimEnd('\', '/')
    } catch {
        return $PathValue.TrimEnd('\', '/')
    }
}

function Write-Utf8NoBom {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Content
    )
    $parent = Split-Path -Path $Path -Parent
    if ($parent -and -not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    [System.IO.File]::WriteAllText($Path, $Content, $Utf8NoBom)
}

function Read-JsonObject {
    param([Parameter(Mandatory = $true)][string]$Path)
    $raw = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
    if ([string]::IsNullOrWhiteSpace($raw)) { return $null }
    return ($raw | ConvertFrom-Json)
}

function Write-JsonObject {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)]$Object
    )
    $json = $Object | ConvertTo-Json -Depth 12
    Write-Utf8NoBom -Path $Path -Content ($json + "`n")
}

function Resolve-BackupRoot {
    if (-not [string]::IsNullOrWhiteSpace($BackupRoot)) {
        return (Normalize-PathString $BackupRoot)
    }
    $targetParent = Split-Path -Path (Normalize-PathString $TargetDir) -Parent
    return (Join-Path $targetParent 'backups\blender-skills-installer')
}

function Resolve-AgentSelection {
    param([string[]]$Requested)
    $tokens = New-Object System.Collections.Generic.List[string]
    foreach ($item in $Requested) {
        if ([string]::IsNullOrWhiteSpace($item)) { continue }
        foreach ($part in ($item -split ',')) {
            $norm = $part.Trim().ToLowerInvariant()
            if ($norm) { $tokens.Add($norm) }
        }
    }
    if ($tokens.Count -eq 0) { $tokens.Add('auto') }

    $valid = @('auto', 'all', 'antigravity', 'claude-code', 'codex')
    foreach ($t in $tokens) {
        if ($valid -notcontains $t) {
            throw "Unsupported agent identifier '$t'. Valid values: $($valid -join ', ')."
        }
    }

    $selected = New-Object System.Collections.Generic.List[string]
    if ($tokens -contains 'all') {
        foreach ($a in @('antigravity', 'claude-code', 'codex')) { $selected.Add($a) }
        return ,$selected.ToArray()
    }

    if ($tokens -contains 'auto') {
        $agDir = Split-Path -Path $AntigravityConfigPath -Parent
        $agRoot = Split-Path -Path $agDir -Parent
        if ((Test-Path -LiteralPath $AntigravityConfigPath) -or (Test-Path -LiteralPath $agDir) -or ($agRoot -and (Test-Path -LiteralPath $agRoot))) {
            $selected.Add('antigravity')
        }
        $clParent = Split-Path -Path $ClaudeSkillsDir -Parent
        if ((Test-Path -LiteralPath $ClaudeSkillsDir) -or ($clParent -and (Test-Path -LiteralPath $clParent))) {
            $selected.Add('claude-code')
        }
        $cxParent = Split-Path -Path $CodexSkillsDir -Parent
        if ((Test-Path -LiteralPath $CodexSkillsDir) -or ($cxParent -and (Test-Path -LiteralPath $cxParent))) {
            $selected.Add('codex')
        }
        if ($selected.Count -eq 0) {
            # Safe baseline discovery when agent directories are not initialized yet
            $selected.Add('antigravity')
            $selected.Add('codex')
        }
    }

    foreach ($t in $tokens) {
        if ($t -in @('antigravity', 'claude-code', 'codex') -and -not ($selected -contains $t)) {
            $selected.Add($t)
        }
    }
    return ,$selected.ToArray()
}

function Get-PrerequisiteReport {
    $gitCmd = Get-Command git -ErrorAction SilentlyContinue
    $pyCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pyCmd) { $pyCmd = Get-Command py -ErrorAction SilentlyContinue }
    $npxCmd = Get-Command npx -ErrorAction SilentlyContinue

    $blenderPath = $null
    $blenderCmd = Get-Command blender -ErrorAction SilentlyContinue
    if ($blenderCmd) {
        $blenderPath = $blenderCmd.Source
    } else {
        $bfRoot = Join-Path $env:ProgramFiles 'Blender Foundation'
        if (Test-Path -LiteralPath $bfRoot) {
            $found = Get-ChildItem -LiteralPath $bfRoot -Filter 'blender.exe' -Recurse -Depth 2 -ErrorAction SilentlyContinue |
                Sort-Object FullName -Descending | Select-Object -First 1
            if ($found) { $blenderPath = $found.FullName }
        }
    }

    return [pscustomobject]@{
        git_available     = [bool]$gitCmd
        git_path          = if ($gitCmd) { $gitCmd.Source } else { $null }
        python_available  = [bool]$pyCmd
        python_path       = if ($pyCmd) { $pyCmd.Source } else { $null }
        blender_available = [bool]$blenderPath
        blender_path      = $blenderPath
        npx_available     = [bool]$npxCmd
    }
}

function Show-PrerequisiteGuidance {
    param($Prereqs, [bool]$NeedGit)
    if (-not $Prereqs.git_available) {
        if ($NeedGit) {
            throw "Git was not found on PATH and -SourcePath was not specified. Install Git for Windows (https://git-scm.com/download/win) and retry."
        } else {
            Write-WarnLine "Git not detected on PATH (optional when using local -SourcePath)."
        }
    }
    if (-not $Prereqs.python_available) {
        Write-WarnLine "Python 3 not detected on PATH. Python is required to run pipeline validators and QA checks (install Python 3.10+ manually)."
    }
    if (-not $Prereqs.blender_available) {
        Write-WarnLine "Blender executable not detected automatically. Blender 4.x/5.x + Blender MCP are required for 3D execution (do not auto-install; configure manually)."
    }
}

function Get-NormalizedVersionTuple {
    param([string]$TagName)
    $clean = $TagName.Trim()
    if ($clean.StartsWith('v')) { $clean = $clean.Substring(1) }
    if ($clean -match '^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z\.\-]+))?$') {
        $pre = $Matches[4]
        $isStable = [string]::IsNullOrEmpty($pre)
        return [pscustomobject]@{
            tag       = $TagName
            major     = [int]$Matches[1]
            minor     = [int]$Matches[2]
            patch     = [int]$Matches[3]
            is_stable = [int]$(if ($isStable) { 1 } else { 0 })
            pre       = if ($pre) { $pre } else { '' }
        }
    }
    return $null
}

function Invoke-GitCaptured {
    param([string[]]$GitArgs)
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $rawOut = & git @GitArgs 2>&1
        $rc = $LASTEXITCODE
        $lines = New-Object System.Collections.Generic.List[string]
        foreach ($entry in @($rawOut)) {
            if ($null -ne $entry) { $lines.Add($entry.ToString()) }
        }
        return [pscustomobject]@{
            exit_code = $rc
            lines     = $lines.ToArray()
            text      = (($lines.ToArray()) -join "`n").Trim()
        }
    } finally {
        $ErrorActionPreference = $prevEap
    }
}

function Get-RemoteTags {
    param([string]$Url)
    $res = Invoke-GitCaptured -GitArgs @('ls-remote', '--tags', '--refs', $Url)
    if ($res.exit_code -ne 0) {
        $joined = $res.text
        if ($joined -match '(?i)(authentication|could not read Username|terminal prompts disabled|403|401|repository .* not found)') {
            throw "Failed to access Git repository '$Url'. If this repository is private, sign in with Git Credential Manager (`git credential-manager`) or configure SSH keys in ssh-agent — never store tokens in scripts.`nDetails: $joined"
        }
        throw "git ls-remote failed for '$Url': $joined"
    }
    $tags = New-Object System.Collections.Generic.List[string]
    foreach ($line in $res.lines) {
        if ($line -match 'refs/tags/([^\s]+)$') {
            $tags.Add($Matches[1])
        }
    }
    return ,$tags.ToArray()
}

function Select-LatestTag {
    param([string[]]$Tags)
    $parsed = New-Object System.Collections.Generic.List[object]
    foreach ($t in $Tags) {
        $v = Get-NormalizedVersionTuple -TagName $t
        if ($null -ne $v) { $parsed.Add($v) }
    }
    if ($parsed.Count -eq 0) { return $null }
    $best = $parsed | Sort-Object `
        @{ Expression = 'major'; Descending = $true }, `
        @{ Expression = 'minor'; Descending = $true }, `
        @{ Expression = 'patch'; Descending = $true }, `
        @{ Expression = 'is_stable'; Descending = $true }, `
        @{ Expression = 'pre'; Descending = $true } | Select-Object -First 1
    return $best.tag
}

function Resolve-PackageSource {
    param([string]$StageDir)
    if (-not [string]::IsNullOrWhiteSpace($SourcePath)) {
        $resolvedSrc = Normalize-PathString $SourcePath
        if (-not (Test-Path -LiteralPath (Join-Path $resolvedSrc 'skills'))) {
            throw "Local -SourcePath '$resolvedSrc' does not contain a 'skills' directory."
        }
        $pkgVer = 'local-dev'
        $verFile = Join-Path $resolvedSrc 'VERSION'
        if (Test-Path -LiteralPath $verFile) {
            $pkgVer = ([System.IO.File]::ReadAllText($verFile)).Trim()
        }
        $commitSha = 'local-source'
        if ((Get-Command git -ErrorAction SilentlyContinue) -and (Test-Path -LiteralPath (Join-Path $resolvedSrc '.git'))) {
            $shaRes = Invoke-GitCaptured -GitArgs @('-C', $resolvedSrc, 'rev-parse', '--verify', 'HEAD')
            if ($shaRes.exit_code -eq 0 -and -not [string]::IsNullOrWhiteSpace($shaRes.text)) {
                $commitSha = $shaRes.text
            } else {
                $commitSha = 'uncommitted-local-source'
            }
        }
        return [pscustomobject]@{
            root       = $resolvedSrc
            skills_src = Join-Path $resolvedSrc 'skills'
            version    = if ($Version) { $Version } else { $pkgVer }
            commit     = $commitSha
            origin     = $resolvedSrc
        }
    }

    $requestedRef = $Version.Trim()
    if ([string]::IsNullOrWhiteSpace($requestedRef) -or $requestedRef -eq 'latest') {
        Write-Info "Querying available versions from $RepoUrl ..."
        $tags = Get-RemoteTags -Url $RepoUrl
        $bestTag = Select-LatestTag -Tags $tags
        if ($bestTag) {
            $requestedRef = $bestTag
            Write-Info "Selected latest published version tag: $requestedRef"
        } else {
            $requestedRef = ''
            Write-Info 'No tags found yet; cloning default branch.'
        }
    }

    $cloneArgs = @('clone', '--depth', '1', '-c', 'advice.detachedHead=false')
    if ($requestedRef) {
        $cloneArgs += @('--branch', $requestedRef)
    }
    $cloneArgs += @($RepoUrl, $StageDir)

    Write-Info "Fetching package from $RepoUrl ..."
    $cloneRes = Invoke-GitCaptured -GitArgs $cloneArgs
    if ($cloneRes.exit_code -ne 0) {
        $joined = $cloneRes.text
        if ($joined -match '(?i)(authentication|could not read Username|terminal prompts disabled|403|401|Permission denied|publickey)') {
            throw "Authentication required for '$RepoUrl'. Authenticate interactively via Git Credential Manager or ssh-agent before running this installer.`nDetails: $joined"
        }
        throw "git clone failed: $joined"
    }

    $skillsSrc = Join-Path $StageDir 'skills'
    if (-not (Test-Path -LiteralPath $skillsSrc)) {
        throw "Cloned repository does not contain a 'skills' directory at root."
    }
    $verFile = Join-Path $StageDir 'VERSION'
    $fileVer = if (Test-Path -LiteralPath $verFile) { ([System.IO.File]::ReadAllText($verFile)).Trim() } else { 'unknown' }
    $resolvedVer = if ($requestedRef) { $requestedRef } else { $fileVer }
    $shaRes = Invoke-GitCaptured -GitArgs @('-C', $StageDir, 'rev-parse', 'HEAD')
    $commitSha = if ($shaRes.exit_code -eq 0) { $shaRes.text } else { 'unknown' }

    return [pscustomobject]@{
        root       = $StageDir
        skills_src = $skillsSrc
        version    = $resolvedVer
        commit     = $commitSha
        origin     = $RepoUrl
    }
}

function Get-EcosystemDirectories {
    param([Parameter(Mandatory = $true)][string]$SkillsRootDir)
    $skills = New-Object System.Collections.Generic.List[string]
    $hasRefs = Test-Path -LiteralPath (Join-Path $SkillsRootDir 'references') -PathType Container
    foreach ($dir in (Get-ChildItem -LiteralPath $SkillsRootDir -Directory | Sort-Object Name)) {
        if ($dir.Name -eq 'references' -or $dir.Name.StartsWith('.')) { continue }
        if (Test-Path -LiteralPath (Join-Path $dir.FullName 'SKILL.md') -PathType Leaf) {
            $skills.Add($dir.Name)
        }
    }
    $managed = New-Object System.Collections.Generic.List[string]
    foreach ($s in $skills) { $managed.Add($s) }
    if ($hasRefs) { $managed.Add('references') }
    return [pscustomobject]@{
        skills       = $skills.ToArray()
        has_refs     = $hasRefs
        managed_dirs = $managed.ToArray()
    }
}

function Get-RelativeFileHashMap {
    param(
        [Parameter(Mandatory = $true)][string]$RootDir,
        [Parameter(Mandatory = $true)][string[]]$SubDirs
    )
    $map = [ordered]@{}
    foreach ($sub in $SubDirs) {
        $subPath = Join-Path $RootDir $sub
        if (-not (Test-Path -LiteralPath $subPath)) { continue }
        foreach ($f in (Get-ChildItem -LiteralPath $subPath -File -Recurse | Sort-Object FullName)) {
            $rel = $f.FullName.Substring($RootDir.Length).TrimStart('\', '/').Replace('\', '/')
            if ($rel -match '(^|/)__pycache__(/|$)|\.py[co]$') { continue }
            $hash = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            $map[$rel] = $hash
        }
    }
    return $map
}

function Copy-FilteredDirectory {
    param(
        [Parameter(Mandatory = $true)][string]$SourceDir,
        [Parameter(Mandatory = $true)][string]$DestDir
    )
    if (Test-Path -LiteralPath $DestDir) {
        Remove-Item -LiteralPath $DestDir -Recurse -Force
    }
    New-Item -ItemType Directory -Path $DestDir -Force | Out-Null
    foreach ($item in (Get-ChildItem -LiteralPath $SourceDir -Force)) {
        if ($item.Name -in @('__pycache__', '.skill-lock.json', '.DS_Store', 'Thumbs.db', $ManifestFileName)) { continue }
        if ($item.PSIsContainer) {
            Copy-FilteredDirectory -SourceDir $item.FullName -DestDir (Join-Path $DestDir $item.Name)
        } else {
            if ($item.Name -match '\.(py[co]|blend[12])$') { continue }
            Copy-Item -LiteralPath $item.FullName -Destination (Join-Path $DestDir $item.Name) -Force
        }
    }
}

function Test-IsReparsePoint {
    param([Parameter(Mandatory = $true)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    $item = Get-Item -LiteralPath $Path -Force
    return [bool]($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
}

function Get-JunctionTargetNormalized {
    param([Parameter(Mandatory = $true)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return '' }
    $item = Get-Item -LiteralPath $Path -Force
    $t = $item.Target
    if ($t -is [System.Array]) { $t = if ($t.Count -gt 0) { $t[0] } else { '' } }
    if ([string]::IsNullOrWhiteSpace($t)) { return '' }
    if ($t.StartsWith('\??\')) { $t = $t.Substring(4) }
    if ($t.StartsWith('\\?\')) { $t = $t.Substring(4) }
    return (Normalize-PathString $t)
}

function Remove-JunctionSafely {
    param([Parameter(Mandatory = $true)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return }
    if (-not (Test-IsReparsePoint -Path $Path)) {
        throw "Refusing to unlink non-reparse directory '$Path' as a junction."
    }
    # Directory.Delete(path, false) removes ONLY the junction entry without deleting target contents
    [System.IO.Directory]::Delete($Path, $false)
}

function Get-LocalModifiedFiles {
    param(
        [Parameter(Mandatory = $true)][string]$InstalledDir,
        [Parameter(Mandatory = $true)]$Manifest
    )
    $modified = New-Object System.Collections.Generic.List[string]
    if (-not $Manifest -or -not $Manifest.file_hashes) { return ,$modified.ToArray() }

    foreach ($prop in $Manifest.file_hashes.PSObject.Properties) {
        $rel = $prop.Name
        $expectedHash = [string]$prop.Value
        $fullPath = Join-Path $InstalledDir ($rel.Replace('/', '\'))
        if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
            $modified.Add("$rel (deleted locally)")
        } else {
            $actualHash = (Get-FileHash -LiteralPath $fullPath -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($actualHash -ne $expectedHash) {
                $modified.Add("$rel (modified locally)")
            }
        }
    }
    return ,$modified.ToArray()
}

function New-InstallerBackup {
    param(
        [Parameter(Mandatory = $true)][string]$InstalledDir,
        [Parameter(Mandatory = $true)][string]$BackupBaseDir,
        $Manifest,
        [string]$VersionLabel,
        [string[]]$FallbackManagedDirs
    )
    $stamp = (Get-Date).ToString('yyyyMMdd_HHmmss_fff')
    $safeVer = ($VersionLabel -replace '[^A-Za-z0-9._\-]', '_')
    $bId = "backup_${stamp}_${safeVer}"
    $bDir = Join-Path $BackupBaseDir $bId
    $bSkillsDir = Join-Path $bDir 'skills'
    New-Item -ItemType Directory -Path $bSkillsDir -Force | Out-Null

    $dirsToSave = @()
    if ($Manifest -and $Manifest.managed_dirs) {
        $dirsToSave = @($Manifest.managed_dirs)
    } elseif ($FallbackManagedDirs) {
        $dirsToSave = $FallbackManagedDirs
    }

    $savedDirs = New-Object System.Collections.Generic.List[string]
    foreach ($d in $dirsToSave) {
        $src = Join-Path $InstalledDir $d
        if (Test-Path -LiteralPath $src -PathType Container) {
            Copy-FilteredDirectory -SourceDir $src -DestDir (Join-Path $bSkillsDir $d)
            $savedDirs.Add($d)
        }
    }

    $mPath = Join-Path $InstalledDir $ManifestFileName
    if (Test-Path -LiteralPath $mPath -PathType Leaf) {
        Copy-Item -LiteralPath $mPath -Destination (Join-Path $bDir $ManifestFileName) -Force
    }
    if (Test-Path -LiteralPath $AntigravityConfigPath -PathType Leaf) {
        Copy-Item -LiteralPath $AntigravityConfigPath -Destination (Join-Path $bDir 'antigravity_skills.json') -Force
    }

    $meta = [pscustomobject]@{
        backup_id          = $bId
        created_at         = (Get-Date).ToString('o')
        version            = $VersionLabel
        target_dir         = Normalize-PathString $InstalledDir
        saved_dirs         = $savedDirs.ToArray()
        antigravity_config = Normalize-PathString $AntigravityConfigPath
    }
    Write-JsonObject -Path (Join-Path $bDir 'backup_meta.json') -Object $meta
    return $meta
}

function Sync-AntigravityConfig {
    param([Parameter(Mandatory = $true)][string]$NormalizedTargetDir)
    $cfgDir = Split-Path -Path $AntigravityConfigPath -Parent
    if ($cfgDir -and -not (Test-Path -LiteralPath $cfgDir)) {
        New-Item -ItemType Directory -Path $cfgDir -Force | Out-Null
    }
    $existedBefore = Test-Path -LiteralPath $AntigravityConfigPath -PathType Leaf
    $cfgObj = if ($existedBefore) { Read-JsonObject -Path $AntigravityConfigPath } else { [pscustomobject]@{ entries = @() } }
    if (-not $cfgObj.PSObject.Properties['entries'] -or $null -eq $cfgObj.entries) {
        $cfgObj | Add-Member -NotePropertyName 'entries' -NotePropertyValue @() -Force
    }

    $newEntries = New-Object System.Collections.Generic.List[object]
    $found = $false
    $ownedEntry = $false

    foreach ($ent in @($cfgObj.entries)) {
        $entNorm = Normalize-PathString ([string]$ent.path)
        if ($entNorm -ieq $NormalizedTargetDir) {
            $found = $true
            $excList = New-Object System.Collections.Generic.List[string]
            if ($ent.PSObject.Properties['exclude'] -and $ent.exclude) {
                foreach ($x in @($ent.exclude)) { $excList.Add([string]$x) }
            }
            if (-not ($excList -contains 'references')) {
                $excList.Add('references')
            }
            $newEntries.Add([pscustomobject]@{
                path    = $NormalizedTargetDir
                exclude = $excList.ToArray()
            })
        } else {
            $newEntries.Add($ent)
        }
    }

    if (-not $found) {
        $ownedEntry = $true
        $newEntries.Add([pscustomobject]@{
            path    = $NormalizedTargetDir
            exclude = @('references')
        })
    }

    $cfgObj.entries = $newEntries.ToArray()
    Write-JsonObject -Path $AntigravityConfigPath -Object $cfgObj
    return [pscustomobject]@{
        path        = Normalize-PathString $AntigravityConfigPath
        added_entry = $ownedEntry
        existed     = $existedBefore
    }
}

function Sync-JunctionMirror {
    param(
        [Parameter(Mandatory = $true)][string]$LinkRootDir,
        [Parameter(Mandatory = $true)][string]$NormalizedTargetDir,
        [Parameter(Mandatory = $true)][string[]]$DirNames,
        [string[]]$PreviouslyManagedLinks
    )
    if (-not (Test-Path -LiteralPath $LinkRootDir)) {
        New-Item -ItemType Directory -Path $LinkRootDir -Force | Out-Null
    }
    $createdLinks = New-Object System.Collections.Generic.List[string]
    $normLinkRoot = Normalize-PathString $LinkRootDir

    # Remove stale junctions owned by prior version if no longer in package
    if ($PreviouslyManagedLinks) {
        foreach ($oldLink in $PreviouslyManagedLinks) {
            $normOld = Normalize-PathString $oldLink
            if ($normOld.StartsWith($normLinkRoot, [System.StringComparison]::OrdinalIgnoreCase) -and (Test-Path -LiteralPath $normOld)) {
                $name = Split-Path -Path $normOld -Leaf
                if (-not ($DirNames -contains $name) -and (Test-IsReparsePoint -Path $normOld)) {
                    $tgt = Get-JunctionTargetNormalized -Path $normOld
                    if ($tgt.StartsWith($NormalizedTargetDir, [System.StringComparison]::OrdinalIgnoreCase)) {
                        Remove-JunctionSafely -Path $normOld
                    }
                }
            }
        }
    }

    foreach ($name in $DirNames) {
        $targetItem = Join-Path $NormalizedTargetDir $name
        if (-not (Test-Path -LiteralPath $targetItem)) { continue }
        $linkPath = Join-Path $LinkRootDir $name

        if (Test-Path -LiteralPath $linkPath) {
            if (Test-IsReparsePoint -Path $linkPath) {
                $curTarget = Get-JunctionTargetNormalized -Path $linkPath
                if ($curTarget -ieq (Normalize-PathString $targetItem)) {
                    $createdLinks.Add((Normalize-PathString $linkPath))
                    continue
                }
                if ($curTarget.StartsWith($NormalizedTargetDir, [System.StringComparison]::OrdinalIgnoreCase) -or $Force) {
                    Remove-JunctionSafely -Path $linkPath
                } else {
                    Write-WarnLine "Preserving existing junction at '$linkPath' -> '$curTarget' (use -Force to replace)."
                    continue
                }
            } else {
                if ($Force) {
                    $backupCopy = "$linkPath.pre-blender-skills.bak"
                    if (-not (Test-Path -LiteralPath $backupCopy)) {
                        Move-Item -LiteralPath $linkPath -Destination $backupCopy
                        Write-WarnLine "Backed up existing non-junction folder to '$backupCopy'."
                    } else {
                        Write-WarnLine "Preserving existing folder at '$linkPath' (backup suffix already exists)."
                        continue
                    }
                } else {
                    Write-WarnLine "Preserving unrelated directory at '$linkPath' (use -Force to replace)."
                    continue
                }
            }
        }

        New-Item -ItemType Junction -Path $linkPath -Target $targetItem | Out-Null
        $createdLinks.Add((Normalize-PathString $linkPath))
    }
    return ,$createdLinks.ToArray()
}

function Test-InstalledPackageIntegrity {
    param(
        [Parameter(Mandatory = $true)][string]$InstalledDir,
        [Parameter(Mandatory = $true)][string]$ManifestPath
    )
    if (-not (Test-Path -LiteralPath $InstalledDir -PathType Container)) {
        throw "Validation failed: TargetDir '$InstalledDir' missing."
    }
    if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
        throw "Validation failed: Manifest '$ManifestPath' missing."
    }
    $manifest = Read-JsonObject -Path $ManifestPath
    $catalog = Get-EcosystemDirectories -SkillsRootDir $InstalledDir
    if ($catalog.skills.Count -lt 1) {
        throw "Validation failed: zero valid SKILL.md folders discovered in '$InstalledDir'."
    }
    if (-not $catalog.has_refs) {
        throw "Validation failed: shared 'references/' directory missing in '$InstalledDir'."
    }
    $profilesPath = Join-Path $InstalledDir 'references\pipeline\profiles.json'
    if (-not (Test-Path -LiteralPath $profilesPath -PathType Leaf)) {
        throw "Validation failed: missing shared profiles.json at '$profilesPath'."
    }
    $null = Read-JsonObject -Path $profilesPath

    # Check SKILL.md frontmatter dynamically for all managed skills
    foreach ($sk in $catalog.skills) {
        $skMd = Join-Path $InstalledDir "$sk\SKILL.md"
        $head = [System.IO.File]::ReadAllText($skMd, [System.Text.Encoding]::UTF8)
        if (-not $head.StartsWith("---")) {
            throw "Validation failed: '$skMd' missing YAML frontmatter start."
        }
        if ($head -notmatch '(?m)^name:\s*\S+' -or $head -notmatch '(?m)^description:\s*\S+') {
            throw "Validation failed: '$skMd' missing required frontmatter 'name' or 'description'."
        }
    }

    # Check every registered junction resolves cleanly into InstalledDir
    $normTarget = Normalize-PathString $InstalledDir
    foreach ($j in @($manifest.junctions)) {
        if (-not (Test-Path -LiteralPath $j)) {
            throw "Validation failed: expected junction missing at '$j'."
        }
        $jt = Get-JunctionTargetNormalized -Path $j
        if (-not $jt.StartsWith($normTarget, [System.StringComparison]::OrdinalIgnoreCase)) {
            throw "Validation failed: junction '$j' resolves to '$jt' instead of '$normTarget'."
        }
    }

    return [pscustomobject]@{
        ok             = $true
        skills_count   = $catalog.skills.Count
        junction_count = @($manifest.junctions).Count
        version        = $manifest.version
    }
}

function Restore-FromBackupDir {
    param(
        [Parameter(Mandatory = $true)][string]$BackupDirPath,
        [Parameter(Mandatory = $true)][string]$TargetRootDir
    )
    $metaPath = Join-Path $BackupDirPath 'backup_meta.json'
    if (-not (Test-Path -LiteralPath $metaPath -PathType Leaf)) {
        throw "Backup metadata missing at '$metaPath'."
    }
    $meta = Read-JsonObject -Path $metaPath
    $bSkills = Join-Path $BackupDirPath 'skills'
    $oldManifestPath = Join-Path $BackupDirPath $ManifestFileName
    $curManifestPath = Join-Path $TargetRootDir $ManifestFileName

    $dirsToClean = New-Object System.Collections.Generic.HashSet[string]
    if (Test-Path -LiteralPath $curManifestPath) {
        $curM = Read-JsonObject -Path $curManifestPath
        foreach ($d in @($curM.managed_dirs)) { [void]$dirsToClean.Add([string]$d) }
        foreach ($j in @($curM.junctions)) {
            if ((Test-Path -LiteralPath $j) -and (Test-IsReparsePoint -Path $j)) {
                Remove-JunctionSafely -Path $j
            }
        }
    }
    foreach ($d in @($meta.saved_dirs)) { [void]$dirsToClean.Add([string]$d) }

    foreach ($d in $dirsToClean) {
        $dst = Join-Path $TargetRootDir $d
        if (Test-Path -LiteralPath $dst -PathType Container) {
            Remove-Item -LiteralPath $dst -Recurse -Force
        }
        $src = Join-Path $bSkills $d
        if (Test-Path -LiteralPath $src -PathType Container) {
            Copy-FilteredDirectory -SourceDir $src -DestDir $dst
        }
    }

    if (Test-Path -LiteralPath $oldManifestPath) {
        Copy-Item -LiteralPath $oldManifestPath -Destination $curManifestPath -Force
        $restoredM = Read-JsonObject -Path $curManifestPath
        $normT = Normalize-PathString $TargetRootDir
        # Recreate junctions recorded in restored manifest
        if ($restoredM.configured_agents -contains 'claude-code') {
            $null = Sync-JunctionMirror -LinkRootDir $ClaudeSkillsDir -NormalizedTargetDir $normT -DirNames @($restoredM.managed_dirs)
        }
        if (($restoredM.configured_agents -contains 'codex') -and ($restoredM.codex_mode -eq 'junctions')) {
            $null = Sync-JunctionMirror -LinkRootDir $CodexSkillsDir -NormalizedTargetDir $normT -DirNames @($restoredM.managed_dirs)
        }
    }

    $bAg = Join-Path $BackupDirPath 'antigravity_skills.json'
    if (Test-Path -LiteralPath $bAg -PathType Leaf) {
        Copy-Item -LiteralPath $bAg -Destination $AntigravityConfigPath -Force
    }
    return $meta
}

function Invoke-StatusAction {
    $normTarget = Normalize-PathString $TargetDir
    $mPath = Join-Path $normTarget $ManifestFileName
    $prereqs = Get-PrerequisiteReport
    $bRoot = Resolve-BackupRoot
    $backups = @()
    if (Test-Path -LiteralPath $bRoot) {
        $backups = @(Get-ChildItem -LiteralPath $bRoot -Directory | Sort-Object Name -Descending | Select-Object -ExpandProperty Name)
    }

    if (-not (Test-Path -LiteralPath $mPath -PathType Leaf)) {
        Write-WarnLine "No blender-skills installation manifest found at '$mPath'."
        [pscustomobject]@{
            installed     = $false
            target_dir    = $normTarget
            prerequisites = $prereqs
            backups       = $backups
        } | ConvertTo-Json -Depth 6
        return
    }

    $m = Read-JsonObject -Path $mPath
    $localMods = Get-LocalModifiedFiles -InstalledDir $normTarget -Manifest $m
    $catalog = Get-EcosystemDirectories -SkillsRootDir $normTarget

    [pscustomobject]@{
        installed           = $true
        package_name        = $m.package_name
        version             = $m.version
        source_commit       = $m.source_commit
        target_dir          = $normTarget
        installed_at        = $m.installed_at
        updated_at          = $m.updated_at
        configured_agents   = @($m.configured_agents)
        skills_discovered   = $catalog.skills.Count
        managed_dirs_count  = @($m.managed_dirs).Count
        junctions_count     = @($m.junctions).Count
        local_modifications = $localMods
        backups_available   = $backups
        prerequisites       = $prereqs
    } | ConvertTo-Json -Depth 6
}

function Invoke-VersionsAction {
    $normTarget = Normalize-PathString $TargetDir
    $mPath = Join-Path $normTarget $ManifestFileName
    $curVer = if (Test-Path -LiteralPath $mPath) { (Read-JsonObject -Path $mPath).version } else { 'not-installed' }
    $tags = @()
    if (-not [string]::IsNullOrWhiteSpace($SourcePath)) {
        $vf = Join-Path $SourcePath 'VERSION'
        if (Test-Path -LiteralPath $vf) { $tags = @(([System.IO.File]::ReadAllText($vf)).Trim()) }
    } else {
        $prereqs = Get-PrerequisiteReport
        if (-not $prereqs.git_available) { throw 'Git is required to query remote versions.' }
        $tags = Get-RemoteTags -Url $RepoUrl
    }
    $latest = Select-LatestTag -Tags $tags
    [pscustomobject]@{
        installed_version = $curVer
        latest_tag        = if ($latest) { $latest } else { 'main (no tags)' }
        available_tags    = $tags
        repo_url          = $RepoUrl
    } | ConvertTo-Json -Depth 6
}

function Invoke-InstallOrUpdateAction {
    $normTarget = Normalize-PathString $TargetDir
    $normDefaultGlobal = Normalize-PathString (Join-Path $env:USERPROFILE '.agents\skills')
    $mPath = Join-Path $normTarget $ManifestFileName
    $hasExistingManifest = Test-Path -LiteralPath $mPath -PathType Leaf
    $prevManifest = if ($hasExistingManifest) { Read-JsonObject -Path $mPath } else { $null }

    if ($Action -eq 'Update' -and -not $hasExistingManifest) {
        throw "Cannot run -Action Update because no existing installation manifest was found at '$mPath'. Run -Action Install first."
    }

    $prereqs = Get-PrerequisiteReport
    Show-PrerequisiteGuidance -Prereqs $prereqs -NeedGit ([string]::IsNullOrWhiteSpace($SourcePath))

    $selectedAgents = Resolve-AgentSelection -Requested $Agents
    $bRoot = Resolve-BackupRoot

    # Check local edits BEFORE modifying anything
    if ($prevManifest) {
        $localMods = Get-LocalModifiedFiles -InstalledDir $normTarget -Manifest $prevManifest
        if ($localMods.Count -gt 0 -and -not $Force) {
            $preview = ($localMods | Select-Object -First 10) -join '; '
            throw "Local modifications detected in $($localMods.Count) managed file(s): $preview. Re-run with -Force to create a backup and overwrite."
        }
    }

    $stageParent = Join-Path ([System.IO.Path]::GetTempPath()) ("bskills_stage_" + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stageParent -Force | Out-Null

    try {
        $pkg = Resolve-PackageSource -StageDir $stageParent
        $srcCatalog = Get-EcosystemDirectories -SkillsRootDir $pkg.skills_src
        if ($srcCatalog.skills.Count -lt 1 -or -not $srcCatalog.has_refs) {
            throw "Package source '$($pkg.skills_src)' is incomplete (skills=$($srcCatalog.skills.Count), references=$($srcCatalog.has_refs))."
        }

        if ($DryRun) {
            Write-Info "[DRY-RUN] Mode enabled — zero files or configs will be modified."
            [pscustomobject]@{
                dry_run           = $true
                action            = $Action
                target_dir        = $normTarget
                version           = $pkg.version
                commit            = $pkg.commit
                agents            = $selectedAgents
                skills_to_install = $srcCatalog.skills.Count
                has_references    = $srcCatalog.has_refs
                would_backup      = [bool]$prevManifest
            } | ConvertTo-Json -Depth 6
            return
        }

        if (-not (Test-Path -LiteralPath $normTarget)) {
            New-Item -ItemType Directory -Path $normTarget -Force | Out-Null
        }

        # Check for unmanaged collisions in TargetDir matching managed names
        $preExistingDirs = @()
        if (-not $prevManifest) {
            $collisions = New-Object System.Collections.Generic.List[string]
            foreach ($d in $srcCatalog.managed_dirs) {
                $cand = Join-Path $normTarget $d
                if (Test-Path -LiteralPath $cand -PathType Container) { $collisions.Add($d) }
            }
            $preExistingDirs = $collisions.ToArray()
        }

        $backupMeta = $null
        if ($prevManifest -or $preExistingDirs.Count -gt 0) {
            $bVer = if ($prevManifest) { [string]$prevManifest.version } else { 'pre-existing' }
            $backupMeta = New-InstallerBackup -InstalledDir $normTarget -BackupBaseDir $bRoot -Manifest $prevManifest -VersionLabel $bVer -FallbackManagedDirs $preExistingDirs
            Write-Info "Created rollback backup '$($backupMeta.backup_id)' at '$bRoot'."
        }

        try {
            # Remove managed dirs from prior manifest that were retired in newer version
            if ($prevManifest -and $prevManifest.managed_dirs) {
                foreach ($oldDir in @($prevManifest.managed_dirs)) {
                    if (-not ($srcCatalog.managed_dirs -contains $oldDir)) {
                        $oldPath = Join-Path $normTarget $oldDir
                        if (Test-Path -LiteralPath $oldPath -PathType Container) {
                            Remove-Item -LiteralPath $oldPath -Recurse -Force
                        }
                    }
                }
            }

            # Install each managed dir cleanly while preserving 3rd-party folders in TargetDir
            foreach ($d in $srcCatalog.managed_dirs) {
                $srcD = Join-Path $pkg.skills_src $d
                $dstD = Join-Path $normTarget $d
                Copy-FilteredDirectory -SourceDir $srcD -DestDir $dstD
            }

            if ($SimulateFailure) {
                throw 'Simulated failure triggered during update/install for rollback testing.'
            }

            $allJunctions = New-Object System.Collections.Generic.List[string]
            $agRecord = $null
            $codexMode = 'none'
            $prevJunctions = if ($prevManifest -and $prevManifest.junctions) { @($prevManifest.junctions) } else { @() }

            if ($selectedAgents -contains 'antigravity') {
                $agRecord = Sync-AntigravityConfig -NormalizedTargetDir $normTarget
                if ($prevManifest -and $prevManifest.antigravity_config -and $prevManifest.antigravity_config.added_entry) {
                    $agRecord.added_entry = $true
                }
                Write-Info "Configured Antigravity discovery in '$($agRecord.path)'."
            } else {
                if ($prevManifest -and $prevManifest.antigravity_config) {
                    $agRecord = $prevManifest.antigravity_config
                }
            }
            if ($selectedAgents -contains 'claude-code') {
                $clLinks = Sync-JunctionMirror -LinkRootDir $ClaudeSkillsDir -NormalizedTargetDir $normTarget -DirNames $srcCatalog.managed_dirs -PreviouslyManagedLinks $prevJunctions
                foreach ($l in $clLinks) { $allJunctions.Add($l) }
                Write-Info "Configured Claude Code junctions ($($clLinks.Count)) in '$ClaudeSkillsDir'."
            }
            if ($selectedAgents -contains 'codex') {
                if ($normTarget -ieq $normDefaultGlobal) {
                    $codexMode = 'native_agents_dir'
                    Write-Info "Codex configured via native '$normTarget' discovery (no duplicate junctions needed)."
                } else {
                    $codexMode = 'junctions'
                    $cxLinks = Sync-JunctionMirror -LinkRootDir $CodexSkillsDir -NormalizedTargetDir $normTarget -DirNames $srcCatalog.managed_dirs -PreviouslyManagedLinks $prevJunctions
                    foreach ($l in $cxLinks) { $allJunctions.Add($l) }
                    Write-Info "Configured Codex junctions ($($cxLinks.Count)) in '$CodexSkillsDir'."
                }
            }

            $fileHashes = Get-RelativeFileHashMap -RootDir $normTarget -SubDirs $srcCatalog.managed_dirs
            $backupHistory = New-Object System.Collections.Generic.List[object]
            if ($prevManifest -and $prevManifest.backups) {
                foreach ($b in @($prevManifest.backups)) { $backupHistory.Add($b) }
            }
            if ($backupMeta) {
                $backupHistory.Add([pscustomobject]@{
                    backup_id  = $backupMeta.backup_id
                    created_at = $backupMeta.created_at
                    version    = $backupMeta.version
                    path       = (Join-Path $bRoot $backupMeta.backup_id)
                })
            }

            $nowIso = (Get-Date).ToString('o')
            $installedAt = if ($prevManifest -and $prevManifest.installed_at) { [string]$prevManifest.installed_at } else { $nowIso }

            $manifestObj = [pscustomobject]@{
                schema_version     = $ManifestSchemaVersion
                package_name       = 'blender-skills'
                version            = $pkg.version
                source_url         = $pkg.origin
                source_commit      = $pkg.commit
                installed_at       = $installedAt
                updated_at         = $nowIso
                target_dir         = $normTarget
                configured_agents  = $selectedAgents
                codex_mode         = $codexMode
                managed_dirs       = $srcCatalog.managed_dirs
                skills_count       = $srcCatalog.skills.Count
                junctions          = $allJunctions.ToArray()
                antigravity_config = $agRecord
                backups            = $backupHistory.ToArray()
                file_hashes        = $fileHashes
            }
            Write-JsonObject -Path $mPath -Object $manifestObj

            $val = Test-InstalledPackageIntegrity -InstalledDir $normTarget -ManifestPath $mPath
            Write-Ok "$Action completed: version '$($val.version)', $($val.skills_count) skills, $($val.junction_count) junctions."
            [pscustomobject]@{
                ok             = $true
                action         = $Action
                version        = $val.version
                commit         = $pkg.commit
                target_dir     = $normTarget
                skills_count   = $val.skills_count
                junction_count = $val.junction_count
                agents         = $selectedAgents
                backup_created = if ($backupMeta) { $backupMeta.backup_id } else { $null }
            } | ConvertTo-Json -Depth 6
        } catch {
            $errMsg = $_.Exception.Message
            Write-ErrLine "$Action failed: $errMsg"
            if ($backupMeta) {
                $bPath = Join-Path $bRoot $backupMeta.backup_id
                Write-WarnLine "Initiating automatic rollback from '$bPath' ..."
                $null = Restore-FromBackupDir -BackupDirPath $bPath -TargetRootDir $normTarget
                Write-WarnLine "Rollback completed to prior state ('$($backupMeta.version)')."
            }
            throw
        }
    } finally {
        if (Test-Path -LiteralPath $stageParent) {
            Remove-Item -LiteralPath $stageParent -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function Invoke-RecoverAction {
    $normTarget = Normalize-PathString $TargetDir
    $bRoot = Resolve-BackupRoot
    if (-not (Test-Path -LiteralPath $bRoot -PathType Container)) {
        throw "Backup root directory '$bRoot' does not exist."
    }

    $chosen = if (-not [string]::IsNullOrWhiteSpace($BackupId)) {
        Join-Path $bRoot $BackupId
    } else {
        $latestDir = Get-ChildItem -LiteralPath $bRoot -Directory | Sort-Object Name -Descending | Select-Object -First 1
        if (-not $latestDir) { throw "No backups available under '$bRoot'." }
        $latestDir.FullName
    }

    if (-not (Test-Path -LiteralPath $chosen -PathType Container)) {
        throw "Specified backup directory not found: '$chosen'."
    }
    if ($DryRun) {
        Write-Info "[DRY-RUN] Would restore backup '$chosen' into '$normTarget'."
        return
    }

    $meta = Restore-FromBackupDir -BackupDirPath $chosen -TargetRootDir $normTarget
    $mPath = Join-Path $normTarget $ManifestFileName
    $val = if (Test-Path -LiteralPath $mPath) { Test-InstalledPackageIntegrity -InstalledDir $normTarget -ManifestPath $mPath } else { $null }
    Write-Ok "Recovered backup '$($meta.backup_id)' (version '$($meta.version)')."
    [pscustomobject]@{
        ok         = $true
        action     = 'Recover'
        backup_id  = $meta.backup_id
        version    = $meta.version
        validation = $val
    } | ConvertTo-Json -Depth 6
}

function Invoke-UninstallAction {
    $normTarget = Normalize-PathString $TargetDir
    $mPath = Join-Path $normTarget $ManifestFileName
    if (-not (Test-Path -LiteralPath $mPath -PathType Leaf)) {
        throw "Cannot uninstall: no installation manifest found at '$mPath'. Refusing indiscriminate deletion."
    }
    $m = Read-JsonObject -Path $mPath
    $localMods = Get-LocalModifiedFiles -InstalledDir $normTarget -Manifest $m
    if ($localMods.Count -gt 0 -and -not $Force) {
        $preview = ($localMods | Select-Object -First 10) -join '; '
        throw "Refusing uninstall: $($localMods.Count) locally modified managed file(s) detected ($preview). Use -Force to back up and uninstall."
    }

    if ($DryRun) {
        Write-Info "[DRY-RUN] Would remove $(@($m.managed_dirs).Count) managed directories and $(@($m.junctions).Count) junctions from manifest."
        return
    }

    $bRoot = Resolve-BackupRoot
    $backupMeta = New-InstallerBackup -InstalledDir $normTarget -BackupBaseDir $bRoot -Manifest $m -VersionLabel ([string]$m.version) -FallbackManagedDirs @()
    Write-Info "Safety backup saved as '$($backupMeta.backup_id)' before uninstall."

    # 1. Remove ONLY junctions registered in manifest pointing into TargetDir
    $removedJunctions = 0
    foreach ($j in @($m.junctions)) {
        if ((Test-Path -LiteralPath $j) -and (Test-IsReparsePoint -Path $j)) {
            $jt = Get-JunctionTargetNormalized -Path $j
            if ($jt.StartsWith($normTarget, [System.StringComparison]::OrdinalIgnoreCase)) {
                Remove-JunctionSafely -Path $j
                $removedJunctions++
            }
        }
    }

    # 2. Remove ONLY our Antigravity skills.json entry if we added it (preserving all user entries)
    if ($m.antigravity_config -and $m.antigravity_config.added_entry -and (Test-Path -LiteralPath $AntigravityConfigPath -PathType Leaf)) {
        $cfg = Read-JsonObject -Path $AntigravityConfigPath
        if ($cfg -and $cfg.PSObject.Properties['entries']) {
            $kept = New-Object System.Collections.Generic.List[object]
            foreach ($ent in @($cfg.entries)) {
                if ((Normalize-PathString ([string]$ent.path)) -ine $normTarget) {
                    $kept.Add($ent)
                }
            }
            $cfg.entries = $kept.ToArray()
            Write-JsonObject -Path $AntigravityConfigPath -Object $cfg
        }
    }

    # 3. Remove ONLY managed directories registered in manifest (3rd-party skills remain untouched)
    $removedDirs = 0
    foreach ($d in @($m.managed_dirs)) {
        $dp = Join-Path $normTarget $d
        if (Test-Path -LiteralPath $dp -PathType Container) {
            Remove-Item -LiteralPath $dp -Recurse -Force
            $removedDirs++
        }
    }
    Remove-Item -LiteralPath $mPath -Force

    Write-Ok "Uninstall completed: removed $removedDirs managed directories and $removedJunctions junctions. Third-party skills and MCP configs preserved."
    [pscustomobject]@{
        ok                = $true
        action            = 'Uninstall'
        removed_dirs      = $removedDirs
        removed_junctions = $removedJunctions
        backup_id         = $backupMeta.backup_id
    } | ConvertTo-Json -Depth 6
}

switch ($Action) {
    'Status'    { Invoke-StatusAction }
    'Versions'  { Invoke-VersionsAction }
    'Install'   { Invoke-InstallOrUpdateAction }
    'Update'    { Invoke-InstallOrUpdateAction }
    'Recover'   { Invoke-RecoverAction }
    'Uninstall' { Invoke-UninstallAction }
}
