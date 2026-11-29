# Disaster Recovery (DR) & Secrets Runbook
**Tier:** Critical
**Component:** Security Vault
**Location:** `.\security\vault`

Este runbook define os procedimentos em caso de perda de dados, corrupção do `.env` ou comprometimento de tokens.

## 1. Contexto de Segurança
Todo o ecossistema NeuralClaw extrai configuração sensível em tempo de execução. O arquivo `openclaw.json` **NUNCA DEVE CONTER SENHAS EM PLAINTEXT**. As credenciais residem no `.env`.
O script de rotação (`rotate.ps1`) cria periodicamente um snaphot cifrado (`.env.encrypted`).

## 2. Restauração de Emergência (Lost `.env`)
Se o `.env` for deletado ou corrompido, recupere através da DPAPI local:

```powershell
$EncryptedData = Get-Content ".\security\vault\.env.encrypted"
$SecureString = ConvertTo-SecureString $EncryptedData
$BSTR = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecureString)
$Plaintext = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($BSTR)
Set-Content ".\security\vault\.env" -Value $Plaintext
```

## 3. Rotação Manual de Chaves Vazadas
1. Revogar a chave imediatamente no provedor (Ex: BotFather no Telegram, OpenRouter API Keys).
2. Substituir no `.env` físico.
3. Executar o backup criptografado forçado: `.\rotate.ps1`
4. Reiniciar o Core Gateway: `openclaw restart`
