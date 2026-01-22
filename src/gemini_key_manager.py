"""
Gerenciador de Chaves Gemini com Rotação Automática
Quando uma chave atinge o limite de quota, automaticamente tenta a próxima.
"""

import os
import logging
from typing import Optional, List
from pathlib import Path
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GeminiKeyManager:
    """Gerencia múltiplas chaves Gemini com rotação automática."""

    def __init__(self):
        """Inicializa o gerenciador de chaves."""
        # Carregar variáveis do .env
        load_dotenv(Path(__file__).parent.parent / ".env")

        # Carregar chaves
        self.keys = self._load_keys()
        self.current_index = 0
        self.failed_keys = set()

        if not self.keys:
            logger.warning("Nenhuma chave Gemini configurada")
        else:
            logger.info(f"Carregadas {len(self.keys)} chaves Gemini")

    def _load_keys(self) -> List[str]:
        """Carrega chaves do ambiente."""
        keys = []

        # Tentar carregar múltiplas chaves de GEMINI_API_KEYS (separadas por vírgula)
        keys_str = os.getenv("GEMINI_API_KEYS", "")
        if keys_str:
            keys = [k.strip() for k in keys_str.split(",") if k.strip()]

        # Se não houver múltiplas, tentar chave única
        if not keys:
            single_key = os.getenv("GEMINI_API_KEY", "")
            if single_key:
                keys = [single_key]

        return keys

    def get_current_key(self) -> Optional[str]:
        """
        Obtém a chave atual disponível.

        Returns:
            Chave API ou None se todas falharam
        """
        if not self.keys:
            return None

        # Se todas as chaves falharam, resetar e tentar novamente
        if len(self.failed_keys) >= len(self.keys):
            logger.warning("Todas as chaves falharam, resetando...")
            self.failed_keys.clear()
            self.current_index = 0

        # Procurar próxima chave disponível
        attempts = 0
        while attempts < len(self.keys):
            key = self.keys[self.current_index]

            if key not in self.failed_keys:
                logger.info(f"Usando chave Gemini #{self.current_index + 1}")
                return key

            # Tentar próxima chave
            self.current_index = (self.current_index + 1) % len(self.keys)
            attempts += 1

        return None

    def mark_key_failed(self, key: str, error_message: str = ""):
        """
        Marca uma chave como falhada e rotaciona para a próxima.

        Args:
            key: Chave que falhou
            error_message: Mensagem de erro opcional
        """
        if key in self.keys:
            self.failed_keys.add(key)
            key_index = self.keys.index(key)
            logger.warning(f"Chave #{key_index + 1} falhou: {error_message}")
            logger.info(f"Rotacionando para próxima chave...")

            # Mover para próxima chave
            self.current_index = (self.current_index + 1) % len(self.keys)

            remaining = len(self.keys) - len(self.failed_keys)
            logger.info(f"Chaves restantes disponíveis: {remaining}/{len(self.keys)}")

    def reset_failed_keys(self):
        """Reseta todas as chaves marcadas como falhas."""
        self.failed_keys.clear()
        self.current_index = 0
        logger.info("Todas as chaves foram resetadas")

    def get_next_key(self) -> Optional[str]:
        """
        Força rotação para próxima chave disponível.

        Returns:
            Próxima chave disponível ou None
        """
        self.current_index = (self.current_index + 1) % len(self.keys)
        return self.get_current_key()

    def get_stats(self) -> dict:
        """
        Obtém estatísticas sobre as chaves.

        Returns:
            Dicionário com estatísticas
        """
        return {
            "total_keys": len(self.keys),
            "failed_keys": len(self.failed_keys),
            "available_keys": len(self.keys) - len(self.failed_keys),
            "current_index": self.current_index,
        }

    def is_quota_error(self, error_message: str) -> bool:
        """
        Verifica se o erro é relacionado a quota/limite.

        Args:
            error_message: Mensagem de erro

        Returns:
            True se for erro de quota
        """
        quota_keywords = [
            "429",
            "quota",
            "rate limit",
            "limit exceeded",
            "too many requests",
            "exceeded your current quota",
        ]

        error_lower = error_message.lower()
        return any(keyword in error_lower for keyword in quota_keywords)


# Instância global do gerenciador
_key_manager = None


def get_key_manager() -> GeminiKeyManager:
    """
    Obtém instância global do gerenciador de chaves.

    Returns:
        GeminiKeyManager
    """
    global _key_manager
    if _key_manager is None:
        _key_manager = GeminiKeyManager()
    return _key_manager


def reset_key_manager():
    """Reseta o gerenciador de chaves (útil para testes)."""
    global _key_manager
    _key_manager = None
