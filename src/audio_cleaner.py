"""
Módulo de Limpeza e Padronização de Áudio
Responsável por converter, limpar e normalizar áudios de entrada.
"""

import subprocess
import os
from pathlib import Path
from typing import Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def limpar_audio(
    entrada: str,
    saida: str,
    sample_rate: int = 22050,
    highpass_freq: int = 80,
    lowpass_freq: int = 8000,
    noise_reduction: float = 0.21,
    silence_threshold: int = -40,
    silence_duration: float = 0.5,
    normalize_level: float = -3.0,
) -> bool:
    """
    Limpa e padroniza áudio de entrada para uso com XTTS v2.

    Args:
        entrada: Caminho do arquivo de áudio de entrada (qualquer formato)
        saida: Caminho do arquivo WAV de saída
        sample_rate: Taxa de amostragem (padrão: 22050 Hz)
        highpass_freq: Frequência de corte high-pass em Hz
        lowpass_freq: Frequência de corte low-pass em Hz
        noise_reduction: Intensidade da redução de ruído (0.0 a 1.0)
        silence_threshold: Limiar de silêncio em dB
        silence_duration: Duração mínima de silêncio para remoção em segundos
        normalize_level: Nível de normalização em dB

    Returns:
        bool: True se sucesso, False se falha
    """
    entrada = Path(entrada)
    saida = Path(saida)

    if not entrada.exists():
        logger.error(f"Arquivo de entrada não encontrado: {entrada}")
        return False

    saida.parent.mkdir(parents=True, exist_ok=True)

    temp_dir = saida.parent / "temp_audio_clean"
    temp_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Etapa 1: Converter para WAV mono com sample rate correto
        temp_wav = temp_dir / "step1_converted.wav"
        cmd_convert = [
            "ffmpeg", "-y",
            "-i", str(entrada),
            "-ar", str(sample_rate),
            "-ac", "1",
            "-acodec", "pcm_s16le",
            str(temp_wav)
        ]
        _run_ffmpeg(cmd_convert, "Conversão para WAV")

        # Etapa 2: Aplicar filtros de frequência (high-pass e low-pass)
        temp_filtered = temp_dir / "step2_filtered.wav"
        cmd_filter = [
            "ffmpeg", "-y",
            "-i", str(temp_wav),
            "-af", f"highpass=f={highpass_freq},lowpass=f={lowpass_freq}",
            str(temp_filtered)
        ]
        _run_ffmpeg(cmd_filter, "Filtros de frequência")

        # Etapa 3: Redução de ruído leve usando anlmdn
        temp_denoised = temp_dir / "step3_denoised.wav"
        cmd_denoise = [
            "ffmpeg", "-y",
            "-i", str(temp_filtered),
            "-af", f"anlmdn=s={noise_reduction}:p=0.002:r=0.002:m=15",
            str(temp_denoised)
        ]
        _run_ffmpeg(cmd_denoise, "Redução de ruído")

        # Etapa 4: Remoção de silêncios excessivos
        temp_trimmed = temp_dir / "step4_trimmed.wav"
        silence_filter = (
            f"silenceremove=start_periods=1:start_duration=0.1:"
            f"start_threshold={silence_threshold}dB:"
            f"stop_periods=-1:stop_duration={silence_duration}:"
            f"stop_threshold={silence_threshold}dB"
        )
        cmd_silence = [
            "ffmpeg", "-y",
            "-i", str(temp_denoised),
            "-af", silence_filter,
            str(temp_trimmed)
        ]
        _run_ffmpeg(cmd_silence, "Remoção de silêncios")

        # Etapa 5: Normalização de volume
        cmd_normalize = [
            "ffmpeg", "-y",
            "-i", str(temp_trimmed),
            "-af", f"loudnorm=I=-16:TP={normalize_level}:LRA=11",
            "-ar", str(sample_rate),
            "-ac", "1",
            "-acodec", "pcm_s16le",
            str(saida)
        ]
        _run_ffmpeg(cmd_normalize, "Normalização")

        # Limpar arquivos temporários
        _cleanup_temp(temp_dir)

        logger.info(f"Áudio limpo salvo em: {saida}")
        return True

    except Exception as e:
        logger.error(f"Erro ao limpar áudio: {e}")
        _cleanup_temp(temp_dir)
        return False


def _run_ffmpeg(cmd: list, etapa: str) -> None:
    """
    Executa comando FFmpeg com tratamento de erros.

    Args:
        cmd: Lista de argumentos do comando
        etapa: Nome da etapa para logging
    """
    logger.info(f"Executando: {etapa}")
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"Erro em {etapa}: {result.stderr}")


def _cleanup_temp(temp_dir: Path) -> None:
    """
    Remove diretório temporário e seus arquivos.

    Args:
        temp_dir: Caminho do diretório temporário
    """
    try:
        for file in temp_dir.iterdir():
            file.unlink()
        temp_dir.rmdir()
    except Exception as e:
        logger.warning(f"Erro ao limpar temporários: {e}")


def validar_audio_referencia(
    audio_path: str,
    min_duration: float = 3.0,
    max_duration: float = 120.0,
) -> dict:
    """
    Valida se o áudio de referência é adequado para clonagem.

    Args:
        audio_path: Caminho do arquivo de áudio
        min_duration: Duração mínima em segundos
        max_duration: Duração máxima em segundos

    Returns:
        dict: Informações sobre a validação
    """
    audio_path = Path(audio_path)

    if not audio_path.exists():
        return {"valido": False, "erro": "Arquivo não encontrado"}

    # Obter duração usando ffprobe
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio_path)
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        return {"valido": False, "erro": "Não foi possível analisar o áudio"}

    try:
        duration = float(result.stdout.strip())
    except ValueError:
        return {"valido": False, "erro": "Duração inválida"}

    if duration < min_duration:
        return {
            "valido": False,
            "erro": f"Áudio muito curto ({duration:.1f}s). Mínimo: {min_duration}s",
            "duracao": duration
        }

    if duration > max_duration:
        return {
            "valido": False,
            "erro": f"Áudio muito longo ({duration:.1f}s). Máximo: {max_duration}s",
            "duracao": duration
        }

    return {
        "valido": True,
        "duracao": duration,
        "mensagem": f"Áudio válido com {duration:.1f} segundos"
    }


def extrair_trecho_audio(
    entrada: str,
    saida: str,
    inicio: float = 0.0,
    duracao: float = 10.0,
) -> bool:
    """
    Extrai um trecho específico do áudio.

    Args:
        entrada: Caminho do arquivo de entrada
        saida: Caminho do arquivo de saída
        inicio: Tempo de início em segundos
        duracao: Duração do trecho em segundos

    Returns:
        bool: True se sucesso
    """
    cmd = [
        "ffmpeg", "-y",
        "-i", str(entrada),
        "-ss", str(inicio),
        "-t", str(duracao),
        "-acodec", "pcm_s16le",
        str(saida)
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0
    except Exception as e:
        logger.error(f"Erro ao extrair trecho: {e}")
        return False
