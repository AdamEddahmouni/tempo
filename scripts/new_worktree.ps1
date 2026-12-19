<#
.SYNOPSIS
Create an isolated git worktree for a workstream.

.EXAMPLE
./scripts/new_worktree.ps1 -Workstream w1 -Slug engine

Creates .worktrees/w1-engine on branch wp/w1-engine from main.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^w\d{1,2}$')]
    [string]$Workstream,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-z0-9][a-z0-9-]*$')]
    [string]$Slug,

    [string]$Base = "main"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$branch = "wp/$Workstream-$Slug"
$path = Join-Path $repoRoot ".worktrees/$Workstream-$Slug"

if (Test-Path -LiteralPath $path) {
    throw "Worktree path already exists: $path"
}

$existingBranch = git -C $repoRoot branch --list $branch
if ($existingBranch) {
    throw "Branch already exists: $branch. Use 'git worktree add $path $branch' explicitly."
}

git -C $repoRoot worktree add $path -b $branch $Base
if ($LASTEXITCODE -ne 0) {
    throw "git worktree add failed with exit code $LASTEXITCODE"
}

Write-Output "Created worktree: $path"
Write-Output "Branch: $branch (from $Base)"
