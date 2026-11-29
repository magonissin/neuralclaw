# NemoClaw Security Runbook

## Emergency Procedures

### 1. Compromised Secret
```powershell
# 1. Kill gateway immediately
Get-Process | Where-Object {$_.CommandLine -match "openclaw"} | Stop-Process -Force

# 2. Rotate the compromised token
# For Telegram: talk to @BotFather → /revoke
# For OpenRouter: dashboard.openrouter.ai → rotate key

# 3. Update vault
notepad d:\neuralclaw\security\vault\.env

# 4. Restart gateway
openclaw gateway
```

### 2. Agent Filesystem Breach
```powershell
# 1. Check recent file modifications
Get-ChildItem -Path "%USERPROFILE%" -Recurse -File |
  Where-Object {$_.LastWriteTime -gt (Get-Date).AddMinutes(-30)} |
  Sort-Object LastWriteTime -Descending | Select-Object -First 20

# 2. Verify PathGuard config
cat d:\neuralclaw\security\nemoclaw\pathguard.json

# 3. Review agent session logs
openclaw sessions list
```

### 3. Secrets Rotation Schedule
| Secret | Frequency | Method |
|:---|:---|:---|
| Telegram Bot Token | Monthly | @BotFather /revoke |
| OpenRouter API Key | Monthly | Dashboard rotate |
| Gateway Token | Quarterly | Edit .env + restart |

## Verification Commands
```powershell
# Check no plaintext secrets in config
Select-String -Path "%USERPROFILE%\.openclaw\openclaw.json" -Pattern "AAF|sk-or-" -Quiet
# Expected: False (no matches)
```
