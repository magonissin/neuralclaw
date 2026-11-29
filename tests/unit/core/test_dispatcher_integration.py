import sys
import os
import json
SCRIPTS_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../scripts"))
if SCRIPTS_PATH not in sys.path: sys.path.insert(0, SCRIPTS_PATH)
import pytest
from unittest.mock import patch, MagicMock
from core.dispatcher import build_context

def test_build_context_pipeline():
    mock_chroma_instance = MagicMock()
    mock_chroma_instance.search_active_rag.return_value = ["[MEMÓRIA_ATIVA: test.md]\nRAG Content"]
    
    mock_memory_instance = MagicMock()
    mock_memory_instance.get_l1_context.return_value = "L1 Wakeup Content"
    
    mock_config = MagicMock()
    mock_config.is_rag_enabled.return_value = True
    mock_config.get_rag_query_n.return_value = 1
    
    mock_parser = MagicMock()
    mock_parser.extract_intent.return_value = {"project_id": "teste"}
    
    messages = [{"role": "user", "content": "/projeto teste Execute algo"}]
    
    result_messages = build_context(
        messages=messages, 
        config_svc=mock_config, 
        chroma_repo=mock_chroma_instance, 
        memory_repo=mock_memory_instance,
        parser_svc=mock_parser,
        user_text="/projeto teste Execute algo"
    )
    
    assert len(result_messages) == 2  # System prompt + Original user message
    system_msg = result_messages[0]
    assert system_msg["role"] == "system"
    assert "L1: WAKE-UP LOGS (AAAK)" in system_msg["content"]
    assert "L3: VERBATIM LAYER (CHROMA)" in system_msg["content"]
    assert "RAG Content" in system_msg["content"]
