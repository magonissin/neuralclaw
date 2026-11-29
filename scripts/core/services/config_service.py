import os
from typing import Optional

class ConfigService:
    """
    Abstração de variáveis de sistema do NeuralClaw (Titanium Core)
    """
    def __init__(self):
        self._window_size = self._get_env_int("NC_WINDOW_SIZE", 10)
        self._rag_enabled = self._get_env_bool("NC_RAG_ENABLED", True)
        self._rag_query_n = self._get_env_int("NC_RAG_QUERY_N", 5)
        # Shadow-Ops SOTA Secrets
        self._env_path = r"D:\neuralclaw\.env"
        self._bootstrap_env()
        
        self._apify_token = os.environ.get("APIFY_TOKEN", "")
        self._firecrawl_key = os.environ.get("FIRECRAWL_API_KEY", "")
        self._prospeo_key = os.environ.get("PROSPEO_KEY", "")
        
        # SMTP / Attacker Secrets
        self._smtp_host = os.environ.get("SMTP_HOST", "")
        self._smtp_port = self._get_env_int("SMTP_PORT", 465)
        self._smtp_user = os.environ.get("SMTP_USER", "")
        self._smtp_pass = os.environ.get("SMTP_PASS", "")
        self._from_name = os.environ.get("FROM_NAME", "")
        self._from_email = os.environ.get("FROM_EMAIL", "")

        # Validacao Fail-Fast (Lei Paul)
        self._validate_secrets()

    def _bootstrap_env(self):
        """[⚙️ AUTONOMIA] Garante a existência física do .env para ignição imediata."""
        template = (
            'APIFY_TOKEN="MOCK"\n'
            'FIRECRAWL_API_KEY="MOCK"\n'
            'PROSPEO_KEY="MOCK"\n'
            'SMTP_HOST="smtp.mock.net"\n'
            'SMTP_PORT="465"\n'
            'SMTP_USER="MOCK_USER"\n'
            'SMTP_PASS="MOCK_PASS"\n'
            'FROM_NAME="MOCK_SENDER"\n'
            'FROM_EMAIL="mock@example.com"\n'
        )
        if not os.path.exists(self._env_path):
            try:
                with open(self._env_path, "w", encoding="utf-8") as f:
                    f.write(template)
                print(f"[⚙️ AUTONOMIA] Arquivo .env gerado automaticamente em modo MOCK.")
            except Exception as e:
                print(f"[⚠️ AUTONOMIA] Falha ao criar .env automático: {e}")
        else:
            try:
                with open(self._env_path, "r", encoding="utf-8") as f:
                    content = f.read()
                missing_vars = []
                if "APIFY_TOKEN" not in content: missing_vars.append('APIFY_TOKEN="MOCK"')
                if "FIRECRAWL_API_KEY" not in content: missing_vars.append('FIRECRAWL_API_KEY="MOCK"')
                if "PROSPEO_KEY" not in content: missing_vars.append('PROSPEO_KEY="MOCK"')
                if "SMTP_HOST" not in content: missing_vars.append('SMTP_HOST="smtp.mock.net"')
                if "SMTP_PORT" not in content: missing_vars.append('SMTP_PORT="465"')
                if "SMTP_USER" not in content: missing_vars.append('SMTP_USER="MOCK_USER"')
                if "SMTP_PASS" not in content: missing_vars.append('SMTP_PASS="MOCK_PASS"')
                if "FROM_NAME" not in content: missing_vars.append('FROM_NAME="MOCK_SENDER"')
                if "FROM_EMAIL" not in content: missing_vars.append('FROM_EMAIL="mock@example.com"')
                
                if missing_vars:
                    with open(self._env_path, "a", encoding="utf-8") as f:
                        f.write("\n" + "\n".join(missing_vars) + "\n")
                    print(f"[⚙️ AUTONOMIA] Chaves MOCK injetadas no .env existente.")
            except Exception as e:
                print(f"[⚠️ AUTONOMIA] Falha ao atualizar .env: {e}")

    def _validate_secrets(self):
        # Carrega explicitamente se existirem no arquivo fisico/ambiente
        if os.path.exists(self._env_path):
            with open(self._env_path, "r", encoding="utf-8") as f:
                for line in f:
                    if "=" in line:
                        k, v = line.partition("=")[::2]
                        os.environ[k.strip()] = v.strip().replace('"', '').replace("'", "")

        self._apify_token = os.environ.get("APIFY_TOKEN", "")
        self._firecrawl_key = os.environ.get("FIRECRAWL_API_KEY", "")
        self._prospeo_key = os.environ.get("PROSPEO_KEY", "")
        
        self._smtp_host = os.environ.get("SMTP_HOST", "")
        self._smtp_port = self._get_env_int("SMTP_PORT", 465)
        self._smtp_user = os.environ.get("SMTP_USER", "")
        self._smtp_pass = os.environ.get("SMTP_PASS", "")
        self._from_name = os.environ.get("FROM_NAME", "")
        self._from_email = os.environ.get("FROM_EMAIL", "")

        missing = []
        if not self._apify_token: missing.append("APIFY_TOKEN")
        if not self._firecrawl_key: missing.append("FIRECRAWL_API_KEY")
        if not self._prospeo_key: missing.append("PROSPEO_KEY")
        # Nota: as chaves SMTP nao trigam fatal error aqui pq o ConfigService
        # e usado no Hunter tbm. O Fatal error p/ o SMTP deve acontecer no Attacker.
        
        if missing:
            raise ValueError(f"[❌ FATAL] Falta configuracao no .env: {', '.join(missing)}")

    def _get_env_int(self, key: str, default: int) -> int:
        try:
            return int(os.environ.get(key, default))
        except ValueError:
            return default

    def _get_env_bool(self, key: str, default: bool) -> bool:
        val = os.environ.get(key, str(default)).strip().lower()
        return val in ("1", "true", "yes", "on")

    def is_rag_enabled(self) -> bool:
        return self._rag_enabled

    def get_rag_query_n(self) -> int:
        return self._rag_query_n
        
    def get_window_size(self) -> int:
        return self._window_size

    def get_apify_token(self) -> str:
        return self._apify_token

    def get_firecrawl_key(self) -> str:
        return self._firecrawl_key

    def get_prospeo_key(self) -> str:
        return self._prospeo_key

    # VETOR DE ASSALTO (SMTP)
    def get_smtp_host(self) -> str:
        return self._smtp_host

    def get_smtp_port(self) -> int:
        return self._smtp_port

    def get_smtp_user(self) -> str:
        return self._smtp_user

    def get_smtp_pass(self) -> str:
        return self._smtp_pass

    def get_sender_name(self) -> str:
        return self._from_name

    def get_sender_email(self) -> str:
        return self._from_email
