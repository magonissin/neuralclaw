"""
[NC-SHADOW-OPS] Percutor SMTP B2B (Attacker)
Doutrina: Absolute Lean | Plain Text | Zero Headers Ruidosos | Jitter Humano.
Responsabilidade: Consumir leads pendentes do Vault e disparar misseis SMTP precisos.
"""

import smtplib
import ssl
import time
import random
import argparse
import sys
import os
from datetime import datetime
from email.message import EmailMessage

# Caminho para orquestração
sys.path.append(r"D:\neuralclaw")
from scripts.core.services.config_service import ConfigService
from scripts.core.services.hunter_vault import HunterVault, _log_error

WAR_ROOM_PATH = r"D:\neuralclaw\memory\00_WAR_ROOM.md"

# === MONTADOR DE VOZ (V260.54-S) ===
# Doutrina: A IA extrai o átomo (foco). O Python monta a bomba (copy).
# Traduz palavras-chave do foco para linguagem de Sócio de escritório.
FOCUS_TO_CONTEXT = {
    "reestruturação": "processos de reestruturação e reorganização societária",
    "reorganização": "processos de reestruturação e reorganização societária",
    "m&a": "due diligence e reestruturação societária",
    "fusões": "due diligence e reestruturação societária",
    "aquisições": "due diligence e reestruturação societária",
    "tributário": "planejamento fiscal complexo",
    "tributária": "planejamento fiscal complexo",
    "fiscal": "planejamento fiscal complexo",
    "societário": "governança corporativa e compliance societário",
    "societária": "governança corporativa e compliance societário",
    "empresarial": "assessoria jurídica a operações empresariais complexas",
    "bancário": "regulação financeira e operações bancárias estruturadas",
    "financeiro": "regulação financeira e operações bancárias estruturadas",
    "imobiliário": "estruturação de grandes operações imobiliárias",
    "energia": "regulação e contratos no setor energético",
    "contencioso": "gestão de passivo e litígio de alto risco",
    "arbitragem": "arbitragem e resolução de disputas complexas",
    "compliance": "programas de compliance e governança corporativa",
}
DEFAULT_CONTEXT = "operações jurídicas de alto nível"

# === SPINTAX ANTI-SPAM (V260.54-S) ===
# Randomiza as extremidades do e-mail para evadir hashes de provedores.
# A proposta de valor (linha 2) permanece fixa — é o núcleo de conversão.
ABERTURAS = [
    "Vi que vocês atuam fortemente em",
    "Acompanhando o trabalho de vocês em",
    "Notei o foco do escritório em",
]
CTAS = [
    "Faz sentido trocar 15 minutos esta semana?",
    "Teria espaço para uma rápida conexão?",
    "Vale a pena falarmos brevemente?",
]


def resolve_context(foco: str) -> str:
    """Traduz o átomo (foco) em linguagem de Sócio via dicionário."""
    foco_lower = foco.lower()
    for keyword, context in FOCUS_TO_CONTEXT.items():
        if keyword in foco_lower:
            return context
    return DEFAULT_CONTEXT


class ShadowAttacker:
    def __init__(self):
        self.config = ConfigService()
        self.vault = HunterVault()

        # Credenciais e Endpoints SMTP (Fail-Fast aplicado aqui pq no config é opcional no discovery)
        self.host = self.config.get_smtp_host()
        self.port = self.config.get_smtp_port()
        self.user = self.config.get_smtp_user()
        self.password = self.config.get_smtp_pass()
        self.sender_name = self.config.get_sender_name()
        self.sender_email = self.config.get_sender_email()

    def _validate_armory(self) -> bool:
        """Lei Paul: O Percutor não dispara lixo ou chaves ausentes."""
        missing = []
        if not self.host: missing.append("SMTP_HOST")
        if not self.user: missing.append("SMTP_USER")
        if not self.password: missing.append("SMTP_PASS")
        if not self.sender_email: missing.append("FROM_EMAIL")
        if missing:
            print(f"[❌ PERCUTOR] Colapso de Armamento. Variáveis ausentes: {', '.join(missing)}")
            return False
        return True

    def human_jitter(self):
        """Simula o retardo cognitivo humano entre despachos. (8s a 25s)"""
        delay = random.uniform(8.0, 25.0)
        print(f"  ↳ [JITTER] Aguardando {delay:.2f}s para não alertar os filtros...")
        time.sleep(delay)

    def log_to_war_room(self, company: str, email: str):
        """Registro cirúrgico da agressão no diário oficial do sistema."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"\n# EMAIL_SENT {company} -> {email} | {timestamp}\n"
        try:
            with open(WAR_ROOM_PATH, "a", encoding="utf-8") as f:
                f.write(entry)
        except Exception as e:
            _log_error(e, "[ATTACKER] Falha ao escrever no War Room")

    def build_payload(self, lead: dict) -> EmailMessage:
        """
        MONTADOR DE VOZ (V260.54-S) — Gera Plain Text Puro.
        A copy é 100% Python: foco (átomo do Vault) → dicionário → f-string.
        Zero dependência do LLM na geração do e-mail.
        Sem imagens. Sem HTML-Parts. Sem X-Mailer.
        """
        msg = EmailMessage()
        company = lead["company_name"]

        # Resgate do átomo e tradução via dicionário
        # Sutura V260.54-S: .get() com fallback duplo — imune a KeyError e foco mutante do qwen
        foco = lead.get("sniper_copy") or DEFAULT_CONTEXT
        foco = foco.strip() or DEFAULT_CONTEXT  # guard contra string em branco
        contexto = resolve_context(foco)

        # Spintax: extremidades rotativas, proposta de valor fixa
        abertura = random.choice(ABERTURAS)
        cta = random.choice(CTAS)

        # Montagem da Sniper Copy via f-string (3 linhas: Hook + Resultado + CTA)
        subject = f"Uma ideia rápida para {company}"
        body = (
            f"Olá,\n\n"
            f"{abertura} {contexto}.\n"
            f"Desenvolvemos um processo que reduz 40% o tempo de triagem documental nesse tipo de operação.\n\n"
            f"{cta}\n\n"
            f"Cumprimentos,\n"
            f"{self.sender_name}"
        )

        msg.set_content(body)
        msg['Subject'] = subject
        msg['From'] = f"{self.sender_name} <{self.sender_email}>"
        msg['To'] = lead["email"]
        msg['Date'] = datetime.now().strftime("%a, %d %b %Y %H:%M:%S %z")

        return msg

    def fire(self, dry_run: bool = True):
        """A Guilhotina de Disparo. Bate no Vault e aciona o SMTP."""
        if not self._validate_armory(): return
            
        print(f"\n{'='*60}")
        mode_str = "DRY-RUN (Simulação)" if dry_run else "LIVE FIRE (Letal)"
        print(f"🚀 INICIANDO OPERAÇÃO PERCUTOR: {mode_str}")
        print(f"{'='*60}\n")

        targets = self.vault.get_pending_targets(limit=30)
        
        if not targets:
            print("[✅ PERCUTOR] Arsenal vazio. Nenhum lead pendente de ataque.")
            return

        print(f"[*] Motores aquecidos. Munições na agulha: {len(targets)} alvos High-Ticket.")

        # Inicializa conexão
        server = None
        if not dry_run and self.password != "<DRY_RUN_SENTINEL_NO_SMTP>":
            try:
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(self.host, self.port, context=context)
                server.login(self.user, self.password)
                print(f"[*] Conexão SMTP blindada estabelecida com {self.host}.")
            except Exception as e:
                print(f"[❌ PERCUTOR] Falha de conexão SMTP: {e}")
                return

        count = 0
        try:
            for lead in targets:
                domain = lead["domain"]
                email = lead["email"]
                company = lead["company_name"]
                
                print(f"\n[+] Alvejando: {company} ({email})")
                
                if self.password == "<DRY_RUN_SENTINEL_NO_SMTP>" or dry_run:
                    print(f"  ↳ [DRY-RUN] Disparo abortado. Marcando como enviado localmente.")
                    # Telemetria: Mostrar o que seria enviado
                    msg_preview = self.build_payload(lead)
                    print(f"  ↳ [PREVIEW] Assunto: {msg_preview['Subject']}")
                    print(f"  ↳ [PREVIEW] Corpo:\n---\n{msg_preview.get_content()}---")
                else:
                    msg = self.build_payload(lead)
                    try:
                        if server:
                            server.send_message(msg)
                            print("  ↳ [SMTP] Míssil entregue ao MTA.")
                        else:
                            print("  ↳ [❌ FAIL] Conexão SMTP não estabelecida.")
                            continue
                    except Exception as e:
                        print(f"  ↳ [❌ FAIL] Erro de disparo: {e}")
                        continue
                
                # Marca como processado
                self.vault.mark_as_sent(domain)
                self.log_to_war_room(company, email)
                count += 1
                
                # Comporta-se como um humano a preencher e-mails
                self.human_jitter()
                
        finally:
            if server:
                server.quit()
        
        print(f"\n{'-'*60}")
        print(f"✅ OPERAÇÃO PERCUTOR CONCLUÍDA | Leads Atingidos: {count}")
        print(f"{'-'*60}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NeuralClaw SMTP Attacker (Percutor B2B)")
    # Argumento obrigatório para disparo real (Fail-safe contra tiro acidental)
    parser.add_argument("--live", action="store_true", help="Desativa o modo Dry-Run e executa envios REAIS")
    args = parser.parse_args()

    attacker = ShadowAttacker()
    # Passa True (dry-run) se --live não for acionado
    attacker.fire(dry_run=not args.live)
