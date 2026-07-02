$claudeDir = "$env:USERPROFILE\.claude"

New-Item -ItemType Directory -Force -Path "$claudeDir\skills", "$claudeDir\plugins", "$claudeDir\sessions", "$claudeDir\projects" | Out-Null

if (!(Test-Path "$claudeDir\history.jsonl")) {
    New-Item -ItemType File "$claudeDir\history.jsonl" | Out-Null
}
if (!(Test-Path "$env:USERPROFILE\.claude.json")) {
    New-Item -ItemType File "$env:USERPROFILE\.claude.json" | Out-Null
}

# Touch files via WSL so Docker (Rancher Desktop/WSL2 backend) can see them at /mnt/c/...
wsl -e sh -c 'mkdir -p /mnt/c/Users/'$env:USERPROFILE'/.claude/skills /mnt/c/Users/'$env:USERPROFILE'/.claude/plugins /mnt/c/Users/'$env:USERPROFILE'/.claude/sessions /mnt/c/Users/'$env:USERPROFILE'/.claude/projects; touch /mnt/c/Users/'$env:USERPROFILE'/.claude.json /mnt/c/Users/'$env:USERPROFILE'/.claude/history.jsonl'
