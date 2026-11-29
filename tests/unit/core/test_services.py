import sys, os
SCRIPTS_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../scripts"))
if SCRIPTS_PATH not in sys.path: sys.path.insert(0, SCRIPTS_PATH)
import pytest
from unittest.mock import patch, MagicMock
from core.services.command_parser_service import CommandParserService
from core.services.config_service import ConfigService

def test_extract_project_id():
    parser = CommandParserService()
    result = parser.extract_intent("/projeto nexus Olá, como vai?")
    assert result["project_id"] == "nexus"
    
def test_extract_no_project_id():
    parser = CommandParserService()
    result = parser.extract_intent("Texto sem projeto definido.")
    assert result["project_id"] == "global"

def test_config_service_defaults(monkeypatch):
    monkeypatch.delenv("NC_RAG_ENABLED", raising=False)
    config = ConfigService()
    assert config.is_rag_enabled() is True

@patch("core.services.chroma_repository.chromadb")
def test_chroma_repository_search(mock_chromadb):
    from core.services.chroma_repository import ChromaRepository
    # Mocking client and results
    mock_client = MagicMock()
    mock_chromadb.PersistentClient.return_value = mock_client
    
    # Mock internal dual_search returning shape
    with patch("core.services.chroma_repository.dual_search") as mock_dual:
        mock_dual.return_value = (
            "test_engine",
            {
                "documents": [["Fragmento 1", "Fragmento 2"]],
                "metadatas": [[{"file_path": "doc1.md"}, {"file_path": "doc2.md"}]]
            },
            0.1
        )
        
        repo = ChromaRepository(db_path="/fake/path")
        blocks = repo.search_active_rag("query teste", "global", n_results=2)
        
        mock_chromadb.PersistentClient.assert_called_once_with(path="/fake/path")
        mock_dual.assert_called_once()
        assert len(blocks) == 2
        assert "[MEMÓRIA_ATIVA: doc1.md]" in blocks[0]

@patch("core.services.memory_repository.sqlite3")
def test_memory_repository_l1(mock_sqlite3):
    from core.services.memory_repository import MemoryRepository
    
    mock_conn = MagicMock()
    mock_sqlite3.connect.return_value = mock_conn
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    
    # Simulate DB rows
    mock_cursor.fetchall.return_value = [("has_status", "ativo"), ("has_tag", "bug")]
    
    with patch("core.services.memory_repository.compress_for_l1") as mock_compress:
        mock_compress.return_value = "- ativo\n- bug"
        
        repo = MemoryRepository(db_path="/fake/db.sqlite")
        result = repo.get_l1_context("nexus", max_tokens=200)
        
        assert "ativo" in result
        mock_compress.assert_called_once()
