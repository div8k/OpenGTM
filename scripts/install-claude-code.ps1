# Install the OpenGTM skill for Claude Code on Windows.
#   .\scripts\install-claude-code.ps1 -Personal
#   .\scripts\install-claude-code.ps1 -Project C:\path\to\project
#   add -Force to replace an existing install
param([switch]$Personal, [string]$Project, [switch]$Force)
$ErrorActionPreference = "Stop"
$src = Join-Path (Split-Path -Parent $PSScriptRoot) "skills\open-gtm"
if ($Personal) { $root = Join-Path $HOME ".claude\skills" }
elseif ($Project) { $root = Join-Path $Project ".claude\skills" }
else { Write-Error "Use -Personal or -Project <path>" }
$dest = Join-Path $root "open-gtm"
if (Test-Path $dest) {
  if (-not $Force) { Write-Error "$dest already exists. Re-run with -Force to replace it." }
  Remove-Item -Recurse -Force $dest
}
New-Item -ItemType Directory -Force -Path $root | Out-Null
Copy-Item -Recurse $src $dest
Write-Host "Installed OpenGTM skill to: $dest"
