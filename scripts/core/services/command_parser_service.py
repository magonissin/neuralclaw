import re

class CommandParserService:
    """
    Serviço centralizado para extração de intenções via Regex.
    Mitiga acoplamento de regexes no core processual.
    """
    def extract_intent(self, text: str) -> dict:
        if not text:
            return {"project_id": "global"}
            
        m = re.search(r"/projeto\s+(\w+)", text.lower())
        project_id = m.group(1) if m else "global"
        
        return {
            "project_id": project_id
        }
