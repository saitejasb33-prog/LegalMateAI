"""Clean service facade bridging frontend components and backend/RAG modules."""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

from backend.chat_engine import ChatEngine, ChatTurnResult, ProviderUnavailableError
from backend.conversation_memory import Conversation, ConversationMemoryManager
from backend.provider_base import ProviderHealth
from config.settings import AppSettings, LEGAL_CATEGORIES, SettingsManager
from rag.clause_chunker import ClauseChunk
from rag.document_loader import DocumentManager, DocumentRecord


class LegalMateService:
    """Single clean backend API used by Streamlit UI and integration tests."""

    def __init__(self, settings_manager: Optional[SettingsManager] = None) -> None:
        self.settings_manager = settings_manager or SettingsManager()
        self.memory = ConversationMemoryManager()
        self.documents = DocumentManager()
        self.chat_engine = ChatEngine(
            settings_manager=self.settings_manager,
            memory_manager=self.memory,
            document_manager=self.documents,
        )

    # --- Settings & Provider Configuration ---
    def get_settings(self) -> AppSettings:
        return self.settings_manager.load_settings()

    def save_settings(self, settings: AppSettings) -> None:
        self.settings_manager.save_settings(settings)
        self.chat_engine.embedding_service.model_name = settings.embedding_model
        self.chat_engine.embedding_service.ollama_base_url = settings.ollama_base_url.rstrip("/")

    def has_gemini_key(self) -> bool:
        return bool(self.settings_manager.get_gemini_api_key())

    def get_masked_gemini_key(self) -> str:
        return self.settings_manager.mask_api_key(self.settings_manager.get_gemini_api_key())

    def test_and_save_gemini_key(self, api_key: str, save_on_success: bool = True) -> ProviderHealth:
        client = self.chat_engine.build_gemini_client()
        health = client.validate_api_key(api_key)
        if health.available and save_on_success:
            self.settings_manager.set_gemini_api_key(api_key)
            settings = self.get_settings()
            settings.gemini_key_validated = True
            if health.models and settings.gemini_model not in health.models:
                settings.gemini_model = health.models[0]
            self.save_settings(settings)
        return health

    def clear_gemini_key(self) -> None:
        self.settings_manager.clear_gemini_api_key()
        settings = self.get_settings()
        settings.gemini_key_validated = False
        self.save_settings(settings)

    def check_ollama(self, base_url: Optional[str] = None) -> ProviderHealth:
        if base_url is not None:
            settings = self.get_settings()
            settings.ollama_base_url = base_url.strip().rstrip("/")
            self.save_settings(settings)
        return self.chat_engine.build_ollama_client().health_check()

    def get_provider_statuses(self) -> Dict[str, ProviderHealth]:
        return self.chat_engine.get_provider_statuses()

    def needs_first_run_setup(self) -> bool:
        return not self.settings_manager.has_valid_initial_config()

    # --- Chat & Memory ---
    def list_conversations(self) -> List[Conversation]:
        return self.memory.list_conversations()

    def create_conversation(
        self,
        title: str = "New Conversation",
        category_focus: Optional[str] = None,
    ) -> Conversation:
        return self.memory.create_conversation(title=title, category_focus=category_focus)

    def get_conversation(self, conv_id: str) -> Optional[Conversation]:
        return self.memory.get_conversation(conv_id)

    def clear_conversation(self, conv_id: str) -> Optional[Conversation]:
        return self.memory.clear_conversation(conv_id)

    def delete_conversation(self, conv_id: str) -> bool:
        return self.memory.delete_conversation(conv_id)

    def delete_all_conversations(self) -> int:
        return self.memory.delete_all_conversations()

    def send_message(
        self,
        conversation_id: str,
        user_query: str,
        category_override: Optional[str] = None,
        stream_callback: Optional[Callable[[str], None]] = None,
    ) -> ChatTurnResult:
        return self.chat_engine.process_message(
            conversation_id=conversation_id,
            user_query=user_query,
            category_override=category_override,
            persist_user_message=True,
            stream_callback=stream_callback,
        )

    def regenerate_last_response(
        self,
        conversation_id: str,
        category_override: Optional[str] = None,
        stream_callback: Optional[Callable[[str], None]] = None,
    ) -> Optional[ChatTurnResult]:
        conv = self.memory.pop_last_assistant_message(conversation_id)
        if conv is None or not conv.messages:
            return None
        last_user = next((m for m in reversed(conv.messages) if m.role == "user"), None)
        if last_user is None:
            return None
        return self.chat_engine.process_message(
            conversation_id=conversation_id,
            user_query=last_user.content,
            category_override=category_override,
            persist_user_message=False,
            stream_callback=stream_callback,
        )

    # --- Documents & Knowledge Corpus ---
    def list_documents(self, category: Optional[str] = None) -> List[DocumentRecord]:
        return self.documents.list_documents(category=category)

    def get_category_summary(self) -> Dict[str, Dict[str, int]]:
        return self.documents.get_category_summary()

    def upload_document(
        self,
        data: bytes,
        filename: str,
        category: str,
        is_verified: bool = False,
        verification_note: str = "",
    ) -> DocumentRecord:
        settings = self.get_settings()
        return self.documents.ingest_uploaded_bytes(
            data=data,
            filename=filename,
            category=category,
            is_verified=is_verified,
            verification_note=verification_note,
            max_mb=settings.max_upload_mb,
        )

    def get_document_clauses(self, doc_id: str) -> List[ClauseChunk]:
        return self.documents.get_document_clauses(doc_id)

    def reindex_document(self, doc_id: str) -> DocumentRecord:
        settings = self.get_settings()
        return self.documents.reindex_document(doc_id, max_mb=settings.max_upload_mb)

    def update_document_verification(
        self,
        doc_id: str,
        is_verified: bool,
        verification_note: str = "",
    ) -> DocumentRecord:
        return self.documents.update_verification_status(
            doc_id=doc_id,
            is_verified=is_verified,
            verification_note=verification_note,
        )

    def delete_document(self, doc_id: str) -> bool:
        return self.documents.delete_document(doc_id, delete_file=True)

    @staticmethod
    def get_categories() -> Dict[str, Dict[str, str]]:
        return LEGAL_CATEGORIES
