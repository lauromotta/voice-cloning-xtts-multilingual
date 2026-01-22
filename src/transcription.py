"""
Módulo de Transcrição de Áudio com Whisper e Gemini
Feature adicionada em: 2026-01-20

IMPORTANTE: Este módulo NÃO modifica nenhum código existente.
Reutiliza text_adapter e gemini_key_manager para manter compatibilidade.
"""

import whisper
import logging
from pathlib import Path
from typing import Optional, Dict, Any
import hashlib
import json
from datetime import datetime
import google.generativeai as genai

# Reutilizar módulos existentes (SEM modificar)
from .text_adapter import adaptar_texto_gemini, configurar_gemini, obter_melhor_modelo
from .gemini_key_manager import get_key_manager

logger = logging.getLogger(__name__)

# Cache de modelos Whisper carregados (evita recarregar)
_whisper_models_cache: Dict[str, Any] = {}


def _chamar_gemini_direto(prompt: str, max_retries: int = 3) -> Optional[str]:
    """
    Chama Gemini diretamente com um prompt, SEM aplicar template TTS.
    Usa o gerenciador de chaves para rotação automática.

    Args:
        prompt: Prompt completo para enviar ao Gemini
        max_retries: Número máximo de tentativas

    Returns:
        Resposta do Gemini ou None se falhar
    """
    key_manager = get_key_manager()

    for attempt in range(max_retries):
        current_key = key_manager.get_current_key()
        if not current_key:
            logger.warning("Nenhuma chave Gemini disponível")
            return None

        # Configurar Gemini
        if not configurar_gemini(current_key):
            continue

        # Obter melhor modelo
        model_name = obter_melhor_modelo(current_key)
        if not model_name:
            continue

        try:
            # Configurar modelo
            generation_config = {
                "temperature": 0.7,
                "max_output_tokens": 8192,
                "top_p": 0.95,
                "top_k": 40,
            }

            model = genai.GenerativeModel(
                model_name=model_name,
                generation_config=generation_config
            )

            # Gerar resposta
            response = model.generate_content(prompt)

            if response and response.text:
                texto_resposta = response.text.strip()
                logger.info(f"Gemini respondeu com sucesso (modelo: {model_name})")
                return texto_resposta
            else:
                logger.warning("Gemini retornou resposta vazia")
                return None

        except Exception as e:
            error_msg = str(e)
            logger.error(f"Erro ao chamar Gemini (tentativa {attempt + 1}/{max_retries}): {error_msg}")

            # Se for erro de quota, rotacionar chave
            if key_manager.is_quota_error(error_msg):
                logger.warning("Erro de quota, rotacionando para próxima chave...")
                key_manager.mark_key_failed(current_key, error_msg)
                continue

            # Para outros erros, tentar novamente com backoff
            if attempt < max_retries - 1:
                import time
                wait_time = 2 ** attempt
                logger.info(f"Aguardando {wait_time}s antes de tentar novamente...")
                time.sleep(wait_time)

    logger.error("Esgotadas todas as tentativas de chamar Gemini")
    return None


def transcrever_audio(
    audio_path: str,
    modelo: str = "base",
    idioma: Optional[str] = None
) -> Dict[str, Any]:
    """
    Transcreve áudio usando Whisper (OpenAI).

    Args:
        audio_path: Caminho do arquivo de áudio
        modelo: Modelo Whisper (tiny, base, small, medium, large)
        idioma: Código do idioma (pt, en, es, etc.) ou None para auto-detecção

    Returns:
        Dict com:
        - sucesso: bool
        - texto: str (transcrição)
        - stats: dict (idioma detectado, duração, etc.)
        - erro: str (se falhou)
    """
    try:
        logger.info(f"Iniciando transcrição: {audio_path} com modelo {modelo}")

        # Carregar modelo (usa cache se já carregado)
        if modelo not in _whisper_models_cache:
            logger.info(f"Carregando modelo Whisper: {modelo}")
            _whisper_models_cache[modelo] = whisper.load_model(modelo)

        model = _whisper_models_cache[modelo]

        # Transcrever
        logger.info("Processando áudio com Whisper...")
        result = model.transcribe(
            audio_path,
            language=idioma,
            verbose=False
        )

        texto = result["text"].strip()

        logger.info(f"Transcrição concluída: {len(texto)} caracteres")

        return {
            "sucesso": True,
            "texto": texto,
            "stats": {
                "language": result.get("language", "unknown"),
                "duration": result.get("duration", 0),
                "modelo": modelo
            }
        }

    except Exception as e:
        logger.error(f"Erro na transcrição: {e}")
        import traceback
        traceback.print_exc()
        return {
            "sucesso": False,
            "texto": "",
            "erro": str(e)
        }


def revisar_transcricao_gemini(texto: str) -> Dict[str, Any]:
    """
    Revisa e corrige transcrição usando Gemini.
    Reutiliza adaptar_texto_gemini() com prompt customizado.

    QUOTA: 1 requisição Gemini

    Args:
        texto: Texto transcrito para revisar

    Returns:
        Dict com:
        - sucesso: bool
        - texto_revisado: str
        - stats: dict (modelo usado, etc.)
        - erro: str (se falhou)
    """
    try:
        logger.info("Revisando transcrição com Gemini...")

        # Prompt customizado para revisão
        prompt_revisao = f"""
Você é um revisor de transcrições de áudio em português brasileiro.

TAREFA: Revisar e corrigir a transcrição abaixo, mantendo o significado original.

INSTRUÇÕES:
1. Corrija erros de transcrição (palavras erradas, homófonos)
2. Ajuste pontuação para melhor leitura
3. Normalize o texto (maiúsculas/minúsculas corretas)
4. Expanda abreviações quando necessário (ex: "vc" → "você")
5. NÃO adicione ou remova informações
6. NÃO mude o estilo ou tom do texto
7. Mantenha a naturalidade da fala

TRANSCRIÇÃO ORIGINAL:
{texto}

TRANSCRIÇÃO REVISADA (apenas o texto corrigido):
"""

        # Chamar Gemini diretamente (sem template TTS)
        texto_revisado = _chamar_gemini_direto(prompt_revisao)

        # Se retornou None ou vazio, considerar falha
        if not texto_revisado or not texto_revisado.strip():
            return {
                "sucesso": False,
                "texto_revisado": texto,
                "erro": "Gemini não retornou resposta válida"
            }

        texto_revisado = texto_revisado.strip()

        logger.info(f"Revisão concluída: {len(texto)} → {len(texto_revisado)} caracteres")

        return {
            "sucesso": True,
            "texto_revisado": texto_revisado,
            "stats": {
                "modelo_usado": "gemini-flash-lite",
                "caracteres_original": len(texto),
                "caracteres_revisado": len(texto_revisado)
            }
        }

    except Exception as e:
        logger.error(f"Erro na revisão: {e}")
        import traceback
        traceback.print_exc()
        return {
            "sucesso": False,
            "texto_revisado": texto,
            "erro": str(e)
        }


def traduzir_texto_gemini(texto: str, idioma_destino: str) -> Dict[str, Any]:
    """
    Traduz texto usando Gemini.
    Reutiliza adaptar_texto_gemini() com prompt customizado.

    QUOTA: 1 requisição Gemini

    Args:
        texto: Texto para traduzir
        idioma_destino: Idioma de destino (Inglês, Espanhol, etc.)

    Returns:
        Dict com:
        - sucesso: bool
        - texto_traduzido: str
        - stats: dict (modelo usado, etc.)
        - erro: str (se falhou)
    """
    try:
        logger.info(f"Traduzindo texto para {idioma_destino}...")

        # Prompt customizado para tradução
        prompt_traducao = f"""
Você é um tradutor profissional especializado em {idioma_destino}.

TAREFA: Traduzir o texto abaixo do português brasileiro para {idioma_destino}.

INSTRUÇÕES:
1. Mantenha o significado e contexto original
2. Preserve o tom e estilo do texto
3. Use linguagem natural no idioma de destino
4. NÃO adicione explicações ou comentários
5. Retorne APENAS a tradução

TEXTO ORIGINAL (Português):
{texto}

TRADUÇÃO ({idioma_destino}):
"""

        # Chamar Gemini diretamente (sem template TTS)
        texto_traduzido = _chamar_gemini_direto(prompt_traducao)

        # Se retornou None ou vazio, considerar falha
        if not texto_traduzido or not texto_traduzido.strip():
            return {
                "sucesso": False,
                "texto_traduzido": "",
                "erro": "Gemini não retornou resposta válida"
            }

        texto_traduzido = texto_traduzido.strip()

        logger.info(f"Tradução concluída: {len(texto)} → {len(texto_traduzido)} caracteres")

        return {
            "sucesso": True,
            "texto_traduzido": texto_traduzido,
            "stats": {
                "modelo_usado": "gemini-flash",
                "idioma_destino": idioma_destino,
                "caracteres_original": len(texto),
                "caracteres_traduzido": len(texto_traduzido)
            }
        }

    except Exception as e:
        logger.error(f"Erro na tradução: {e}")
        import traceback
        traceback.print_exc()
        return {
            "sucesso": False,
            "texto_traduzido": "",
            "erro": str(e)
        }


# ═══════════════════════════════════════════════════════════
# CACHE DE TRANSCRIÇÕES
# ═══════════════════════════════════════════════════════════

def _get_cache_path() -> Path:
    """Retorna o diretório de cache de transcrições."""
    cache_dir = Path("cache/transcricoes")
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


def _get_audio_hash(audio_path: str) -> str:
    """Gera hash MD5 do arquivo de áudio."""
    md5 = hashlib.md5()
    with open(audio_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            md5.update(chunk)
    return md5.hexdigest()


def salvar_transcricao_cache(
    audio_path: str,
    modelo: str,
    idioma: str,
    resultado: Dict[str, Any]
) -> bool:
    """
    Salva transcrição no cache.

    Args:
        audio_path: Caminho do áudio
        modelo: Modelo Whisper usado
        idioma: Idioma usado (ou "auto")
        resultado: Resultado da transcrição

    Returns:
        bool: True se salvou com sucesso
    """
    try:
        audio_hash = _get_audio_hash(audio_path)
        cache_key = f"{audio_hash}_{modelo}_{idioma}"
        cache_file = _get_cache_path() / f"{cache_key}.json"

        cache_data = {
            "audio_path": audio_path,
            "audio_hash": audio_hash,
            "modelo": modelo,
            "idioma": idioma,
            "timestamp": datetime.now().isoformat(),
            "resultado": resultado
        }

        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, ensure_ascii=False, indent=2)

        logger.info(f"Transcrição salva no cache: {cache_file.name}")
        return True

    except Exception as e:
        logger.warning(f"Erro ao salvar cache: {e}")
        return False


def buscar_transcricao_cache(
    audio_path: str,
    modelo: str,
    idioma: str
) -> Optional[Dict[str, Any]]:
    """
    Busca transcrição no cache.

    Args:
        audio_path: Caminho do áudio
        modelo: Modelo Whisper usado
        idioma: Idioma usado (ou "auto")

    Returns:
        Dict com resultado ou None se não encontrado
    """
    try:
        audio_hash = _get_audio_hash(audio_path)
        cache_key = f"{audio_hash}_{modelo}_{idioma}"
        cache_file = _get_cache_path() / f"{cache_key}.json"

        if not cache_file.exists():
            return None

        with open(cache_file, "r", encoding="utf-8") as f:
            cache_data = json.load(f)

        logger.info(f"Transcrição encontrada no cache: {cache_file.name}")
        return cache_data.get("resultado")

    except Exception as e:
        logger.warning(f"Erro ao buscar cache: {e}")
        return None
