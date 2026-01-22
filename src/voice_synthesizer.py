"""
Módulo de Síntese de Voz com XTTS v2
Responsável pela geração de áudio usando clonagem de voz.
"""

import os
import logging
from pathlib import Path
from typing import Optional
import torch

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Variável global para cache do modelo
_MODELO_XTTS = None
_MODELO_CONFIG = None


def verificar_cuda() -> dict:
    """
    Verifica disponibilidade e status da GPU CUDA.

    Returns:
        Dicionário com informações da GPU
    """
    cuda_disponivel = torch.cuda.is_available()

    info = {
        "cuda_disponivel": cuda_disponivel,
        "versao_torch": torch.__version__,
        "versao_cuda": torch.version.cuda if cuda_disponivel else None,
        "device": "cuda" if cuda_disponivel else "cpu",
    }

    if cuda_disponivel:
        info["gpu_nome"] = torch.cuda.get_device_name(0)
        info["gpu_memoria_total"] = f"{torch.cuda.get_device_properties(0).total_memory / 1e9:.2f} GB"
        info["gpu_memoria_alocada"] = f"{torch.cuda.memory_allocated(0) / 1e9:.2f} GB"

    return info


def inicializar_xtts(
    model_name: str = "tts_models/multilingual/multi-dataset/xtts_v2",
    use_gpu: bool = True,
    force_reload: bool = False,
) -> bool:
    """
    Inicializa o modelo XTTS v2.

    Args:
        model_name: Nome do modelo no Coqui TTS
        use_gpu: Se deve usar GPU
        force_reload: Se deve recarregar mesmo se já carregado

    Returns:
        bool: True se inicialização bem sucedida
    """
    global _MODELO_XTTS, _MODELO_CONFIG

    if _MODELO_XTTS is not None and not force_reload:
        logger.info("Modelo XTTS já inicializado")
        return True

    try:
        from TTS.api import TTS

        # Verificar GPU
        gpu_info = verificar_cuda()
        device = "cuda" if use_gpu and gpu_info["cuda_disponivel"] else "cpu"

        logger.info(f"Inicializando XTTS v2 no dispositivo: {device}")

        if gpu_info["cuda_disponivel"]:
            logger.info(f"GPU detectada: {gpu_info.get('gpu_nome', 'N/A')}")

        # Carregar modelo
        _MODELO_XTTS = TTS(model_name=model_name).to(device)
        _MODELO_CONFIG = {
            "model_name": model_name,
            "device": device,
            "use_gpu": device == "cuda"
        }

        logger.info("Modelo XTTS v2 inicializado com sucesso")
        return True

    except ImportError as e:
        logger.error(f"TTS não instalado. Execute: pip install TTS")
        logger.error(f"Erro: {e}")
        return False

    except Exception as e:
        logger.error(f"Erro ao inicializar XTTS: {e}")
        return False


def _limpar_texto_para_tts(texto: str) -> str:
    """
    Limpa e normaliza texto antes de enviar para TTS.
    Remove duplicações e caracteres problemáticos.

    IMPORTANTE: Remove TODOS os pontos finais para evitar que o TTS fale "ponto".
    O XTTS já entende pausas naturais sem precisar de pontuação.
    """
    import re

    # Remover múltiplos espaços
    texto = re.sub(r'\s+', ' ', texto)

    # Remover quebras de linha múltiplas
    texto = re.sub(r'\n+', ' ', texto)

    # Remover caracteres especiais problemáticos que podem ser lidos
    texto = texto.replace('...', '')
    texto = texto.replace('..', '')

    # ESTRATÉGIA AGRESSIVA: Remover TODOS os pontos finais de frases
    # Substituir ponto + espaço + letra maiúscula por apenas espaço (entre frases)
    texto = re.sub(r'\.\s+([A-Z])', r' \1', texto)

    # Remover ponto final do texto completo
    texto = re.sub(r'\.\s*$', '', texto)

    # Remover pontos isolados que sobraram
    texto = re.sub(r'\s+\.\s+', ' ', texto)

    # Preservar abreviações comuns (Dr., Sr., etc.) - converter ponto em nada
    # As abreviações já foram expandidas pelo diction_optimizer, então pode remover

    # Remover TODOS os pontos restantes (solução radical mas efetiva)
    texto = texto.replace('.', '')

    # Remover espaços antes de pontuação restante
    texto = re.sub(r'\s+([,!?;:])', r'\1', texto)

    # Garantir espaço após pontuação
    texto = re.sub(r'([,!?;:])(?=[A-Za-z])', r'\1 ', texto)

    # Remover vírgulas e pontuação extras no final
    texto = texto.rstrip('.,;:!?')

    # Limpar espaços múltiplos novamente
    texto = re.sub(r'\s+', ' ', texto)

    return texto.strip()


def gerar_audio_xtts(
    texto: str,
    speaker_wav: str,
    saida: str,
    language: str = "pt",
    temperature: float = 0.7,
    length_penalty: float = 1.0,
    repetition_penalty: float = 2.0,
    top_k: int = 50,
    top_p: float = 0.85,
    speed: float = 1.0,
) -> bool:
    """
    Gera áudio usando XTTS v2 com clonagem de voz.

    Args:
        texto: Texto para sintetizar
        speaker_wav: Caminho do áudio de referência da voz
        saida: Caminho do arquivo de saída
        language: Código do idioma (pt para português)
        temperature: Temperatura para geração (0.0-1.0)
        length_penalty: Penalidade de comprimento
        repetition_penalty: Penalidade de repetição
        top_k: Top-K sampling
        top_p: Top-P (nucleus) sampling
        speed: Velocidade de fala (1.0 = normal)

    Returns:
        bool: True se sucesso
    """
    global _MODELO_XTTS

    if not texto or not texto.strip():
        logger.error("Texto vazio fornecido")
        return False

    speaker_wav = Path(speaker_wav)
    saida = Path(saida)

    if not speaker_wav.exists():
        logger.error(f"Áudio de referência não encontrado: {speaker_wav}")
        return False

    # Garantir diretório de saída existe
    saida.parent.mkdir(parents=True, exist_ok=True)

    # Inicializar modelo se necessário
    if _MODELO_XTTS is None:
        if not inicializar_xtts():
            return False

    try:
        # Limpar e normalizar texto antes de sintetizar
        texto_limpo = _limpar_texto_para_tts(texto)
        logger.info(f"Gerando áudio para texto ({len(texto_limpo)} caracteres)")

        # Gerar áudio
        # IMPORTANTE: split_sentences=False para evitar que o TTS leia "ponto"
        # O texto já foi segmentado antes pelo text_segmenter
        _MODELO_XTTS.tts_to_file(
            text=texto_limpo,
            speaker_wav=str(speaker_wav),
            language=language,
            file_path=str(saida),
            split_sentences=False,
        )

        if saida.exists():
            logger.info(f"Áudio gerado: {saida}")
            return True
        else:
            logger.error("Arquivo de áudio não foi criado")
            return False

    except Exception as e:
        logger.error(f"Erro na síntese de voz: {e}")
        return False


def gerar_audios_em_lote(
    segmentos: list[str],
    speaker_wav: str,
    output_dir: str,
    prefixo: str = "segmento",
    language: str = "pt",
    callback: Optional[callable] = None,
) -> list[str]:
    """
    Gera áudios para múltiplos segmentos de texto.

    Args:
        segmentos: Lista de textos para sintetizar
        speaker_wav: Caminho do áudio de referência
        output_dir: Diretório de saída
        prefixo: Prefixo para nomes de arquivos
        language: Código do idioma
        callback: Função callback para progresso (recebe índice, total, status)

    Returns:
        Lista de caminhos dos áudios gerados
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    audios_gerados = []
    total = len(segmentos)

    for i, texto in enumerate(segmentos):
        arquivo_saida = output_dir / f"{prefixo}_{i:04d}.wav"

        if callback:
            callback(i, total, "processando")

        sucesso = gerar_audio_xtts(
            texto=texto,
            speaker_wav=speaker_wav,
            saida=str(arquivo_saida),
            language=language
        )

        if sucesso:
            audios_gerados.append(str(arquivo_saida))
            if callback:
                callback(i, total, "sucesso")
        else:
            logger.warning(f"Falha ao gerar segmento {i}")
            if callback:
                callback(i, total, "falha")

    logger.info(f"Gerados {len(audios_gerados)}/{total} áudios")
    return audios_gerados


def gerar_audio_capitulo(
    capitulo: dict,
    speaker_wav: str,
    output_dir: str,
    segmentar: bool = True,
    max_chars_segmento: int = 250,
) -> dict:
    """
    Gera áudio para um capítulo completo.

    Args:
        capitulo: Dicionário com titulo, estilo e texto
        speaker_wav: Caminho do áudio de referência
        output_dir: Diretório de saída
        segmentar: Se deve segmentar o texto
        max_chars_segmento: Máximo de caracteres por segmento

    Returns:
        Dicionário com informações do áudio gerado
    """
    from .text_segmenter import segmentar_texto

    titulo = capitulo.get("titulo", "capitulo")
    texto = capitulo.get("texto_adaptado") or capitulo.get("texto", "")
    indice = capitulo.get("indice", 0)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Criar subdiretório para o capítulo
    capitulo_dir = output_dir / f"capitulo_{indice:02d}_{_sanitizar_nome(titulo)}"
    capitulo_dir.mkdir(parents=True, exist_ok=True)

    if segmentar:
        segmentos = segmentar_texto(texto, max_chars=max_chars_segmento)
    else:
        segmentos = [texto]

    # Gerar áudios dos segmentos
    audios = gerar_audios_em_lote(
        segmentos=segmentos,
        speaker_wav=speaker_wav,
        output_dir=str(capitulo_dir),
        prefixo=f"seg",
    )

    return {
        "titulo": titulo,
        "indice": indice,
        "diretorio": str(capitulo_dir),
        "audios": audios,
        "total_segmentos": len(segmentos),
        "segmentos_gerados": len(audios),
    }


def _sanitizar_nome(nome: str) -> str:
    """Remove caracteres inválidos de nome de arquivo."""
    import re
    nome = re.sub(r'[<>:"/\\|?*]', '', nome)
    nome = nome.replace(' ', '_')
    return nome[:30]


def liberar_modelo():
    """Libera memória do modelo XTTS."""
    global _MODELO_XTTS, _MODELO_CONFIG

    if _MODELO_XTTS is not None:
        del _MODELO_XTTS
        _MODELO_XTTS = None
        _MODELO_CONFIG = None

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        logger.info("Modelo XTTS liberado da memória")


def obter_info_modelo() -> dict:
    """
    Obtém informações do modelo carregado.

    Returns:
        Dicionário com informações do modelo
    """
    global _MODELO_XTTS, _MODELO_CONFIG

    if _MODELO_XTTS is None:
        return {"carregado": False}

    return {
        "carregado": True,
        "config": _MODELO_CONFIG,
        "gpu_info": verificar_cuda() if _MODELO_CONFIG.get("use_gpu") else None
    }


def testar_sintese(
    speaker_wav: str,
    output_path: str = "teste_sintese.wav",
) -> bool:
    """
    Realiza teste rápido de síntese de voz.

    Args:
        speaker_wav: Caminho do áudio de referência
        output_path: Caminho para áudio de teste

    Returns:
        bool: True se teste bem sucedido
    """
    texto_teste = (
        "Este é um teste de síntese de voz. "
        "Se você está ouvindo esta mensagem, "
        "o sistema de clonagem de voz está funcionando corretamente."
    )

    return gerar_audio_xtts(
        texto=texto_teste,
        speaker_wav=speaker_wav,
        saida=output_path,
    )
