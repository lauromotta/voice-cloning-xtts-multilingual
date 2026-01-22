"""
Módulo de Pós-Processamento de Áudio
Responsável por unir, normalizar e finalizar áudios gerados.
"""

import subprocess
import logging
from pathlib import Path
from typing import Optional
import soundfile as sf
import numpy as np

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def pos_processar_audios(
    lista_de_audios: list[str],
    saida_final: str,
    pausa_entre_segmentos_ms: int = 300,
    pausa_entre_capitulos_ms: int = 1000,
    normalizar: bool = True,
    target_loudness: float = -16.0,
    formato_saida: str = "wav",
    sample_rate: int = 22050,
) -> bool:
    """
    Processa e une múltiplos arquivos de áudio em um único arquivo final.

    Args:
        lista_de_audios: Lista de caminhos dos arquivos de áudio
        saida_final: Caminho do arquivo de saída
        pausa_entre_segmentos_ms: Duração da pausa entre segmentos em ms
        pausa_entre_capitulos_ms: Duração da pausa entre capítulos em ms
        normalizar: Se deve normalizar o volume
        target_loudness: Nível de loudness alvo em LUFS
        formato_saida: Formato do arquivo de saída (wav, mp3, flac)
        sample_rate: Taxa de amostragem

    Returns:
        bool: True se sucesso
    """
    if not lista_de_audios:
        logger.error("Lista de áudios vazia")
        return False

    # Verificar se todos os arquivos existem
    arquivos_validos = []
    for audio in lista_de_audios:
        if Path(audio).exists():
            arquivos_validos.append(audio)
        else:
            logger.warning(f"Arquivo não encontrado: {audio}")

    if not arquivos_validos:
        logger.error("Nenhum arquivo de áudio válido encontrado")
        return False

    saida_final = Path(saida_final)
    saida_final.parent.mkdir(parents=True, exist_ok=True)

    try:
        # Criar silêncios
        silencio_segmento = _criar_silencio(pausa_entre_segmentos_ms, sample_rate)

        # Concatenar áudios
        audio_concatenado = _concatenar_audios(
            arquivos_validos,
            silencio_segmento,
            sample_rate
        )

        if audio_concatenado is None:
            return False

        # Normalizar se solicitado
        if normalizar:
            audio_concatenado = _normalizar_audio(audio_concatenado, target_loudness)

        # Salvar arquivo intermediário WAV
        temp_wav = saida_final.parent / f"temp_{saida_final.stem}.wav"
        sf.write(str(temp_wav), audio_concatenado, sample_rate)

        # Converter para formato final se necessário
        if formato_saida.lower() != "wav":
            sucesso = _converter_formato(str(temp_wav), str(saida_final), formato_saida)
            temp_wav.unlink()  # Remover temporário
            return sucesso
        else:
            # Mover para destino final com normalização de loudness via FFmpeg
            sucesso = _finalizar_com_ffmpeg(str(temp_wav), str(saida_final), target_loudness)
            temp_wav.unlink()
            return sucesso

    except Exception as e:
        logger.error(f"Erro no pós-processamento: {e}")
        return False


def _criar_silencio(duracao_ms: int, sample_rate: int) -> np.ndarray:
    """Cria array de silêncio com duração especificada."""
    num_samples = int(sample_rate * duracao_ms / 1000)
    return np.zeros(num_samples, dtype=np.float32)


def _concatenar_audios(
    lista_arquivos: list[str],
    silencio: np.ndarray,
    sample_rate: int
) -> Optional[np.ndarray]:
    """Concatena múltiplos arquivos de áudio com silêncio entre eles."""
    segmentos = []

    for i, arquivo in enumerate(lista_arquivos):
        try:
            audio, sr = sf.read(arquivo)

            # Converter para mono se necessário
            if len(audio.shape) > 1:
                audio = np.mean(audio, axis=1)

            # Reamostrar se necessário
            if sr != sample_rate:
                audio = _reamostrar(audio, sr, sample_rate)

            segmentos.append(audio)

            # Adicionar silêncio entre segmentos (exceto após o último)
            if i < len(lista_arquivos) - 1:
                segmentos.append(silencio)

        except Exception as e:
            logger.warning(f"Erro ao processar {arquivo}: {e}")
            continue

    if not segmentos:
        return None

    return np.concatenate(segmentos)


def _reamostrar(audio: np.ndarray, sr_original: int, sr_alvo: int) -> np.ndarray:
    """Reamostra áudio para taxa de amostragem alvo."""
    try:
        import librosa
        return librosa.resample(audio, orig_sr=sr_original, target_sr=sr_alvo)
    except ImportError:
        # Fallback simples se librosa não disponível
        ratio = sr_alvo / sr_original
        novo_tamanho = int(len(audio) * ratio)
        indices = np.linspace(0, len(audio) - 1, novo_tamanho).astype(int)
        return audio[indices]


def _normalizar_audio(audio: np.ndarray, target_db: float = -16.0) -> np.ndarray:
    """Normaliza volume do áudio para nível alvo."""
    # Calcular RMS atual
    rms = np.sqrt(np.mean(audio ** 2))

    if rms == 0:
        return audio

    # Calcular RMS alvo
    target_rms = 10 ** (target_db / 20)

    # Calcular ganho necessário
    ganho = target_rms / rms

    # Aplicar ganho com limitador para evitar clipping
    audio_normalizado = audio * ganho

    # Soft clipping para evitar distorção
    max_val = np.max(np.abs(audio_normalizado))
    if max_val > 0.99:
        audio_normalizado = np.tanh(audio_normalizado) * 0.99

    return audio_normalizado.astype(np.float32)


def _converter_formato(entrada: str, saida: str, formato: str) -> bool:
    """Converte áudio para formato especificado usando FFmpeg."""
    codecs = {
        "mp3": ["-codec:a", "libmp3lame", "-b:a", "192k"],
        "flac": ["-codec:a", "flac"],
        "ogg": ["-codec:a", "libvorbis", "-q:a", "6"],
        "m4a": ["-codec:a", "aac", "-b:a", "192k"],
    }

    codec_args = codecs.get(formato.lower(), [])

    cmd = [
        "ffmpeg", "-y",
        "-i", entrada,
        *codec_args,
        saida
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            logger.info(f"Áudio convertido para {formato}: {saida}")
            return True
        else:
            logger.error(f"Erro na conversão: {result.stderr}")
            return False
    except Exception as e:
        logger.error(f"Erro ao executar FFmpeg: {e}")
        return False


def _finalizar_com_ffmpeg(entrada: str, saida: str, target_loudness: float) -> bool:
    """Finaliza áudio com normalização de loudness via FFmpeg."""
    cmd = [
        "ffmpeg", "-y",
        "-i", entrada,
        "-af", f"loudnorm=I={target_loudness}:TP=-1.5:LRA=11",
        "-ar", "22050",
        "-ac", "1",
        saida
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            logger.info(f"Áudio finalizado: {saida}")
            return True
        else:
            logger.error(f"Erro na finalização: {result.stderr}")
            return False
    except Exception as e:
        logger.error(f"Erro ao executar FFmpeg: {e}")
        return False


def unir_capitulos(
    lista_diretorios_capitulos: list[str],
    saida_final: str,
    pausa_entre_capitulos_ms: int = 1000,
) -> bool:
    """
    Une áudios de múltiplos capítulos em um único arquivo.

    Args:
        lista_diretorios_capitulos: Lista de diretórios contendo áudios dos capítulos
        saida_final: Caminho do arquivo de saída
        pausa_entre_capitulos_ms: Pausa entre capítulos em ms

    Returns:
        bool: True se sucesso
    """
    todos_audios = []

    for dir_capitulo in lista_diretorios_capitulos:
        dir_path = Path(dir_capitulo)
        if not dir_path.exists():
            logger.warning(f"Diretório não encontrado: {dir_capitulo}")
            continue

        # Listar e ordenar áudios do capítulo
        audios_capitulo = sorted(dir_path.glob("*.wav"))
        todos_audios.extend([str(a) for a in audios_capitulo])

    if not todos_audios:
        logger.error("Nenhum áudio encontrado nos capítulos")
        return False

    return pos_processar_audios(
        lista_de_audios=todos_audios,
        saida_final=saida_final,
        pausa_entre_segmentos_ms=300,
        pausa_entre_capitulos_ms=pausa_entre_capitulos_ms,
    )


def adicionar_musica_fundo(
    audio_voz: str,
    audio_musica: str,
    saida: str,
    volume_musica: float = 0.1,
    fade_in_ms: int = 2000,
    fade_out_ms: int = 3000,
) -> bool:
    """
    Adiciona música de fundo ao áudio de voz.

    Args:
        audio_voz: Caminho do áudio de voz
        audio_musica: Caminho da música de fundo
        saida: Caminho de saída
        volume_musica: Volume da música (0.0 a 1.0)
        fade_in_ms: Duração do fade in em ms
        fade_out_ms: Duração do fade out em ms

    Returns:
        bool: True se sucesso
    """
    # Filtro para mixar voz e música com volume ajustado
    filter_complex = (
        f"[1:a]volume={volume_musica},"
        f"afade=t=in:st=0:d={fade_in_ms/1000},"
        f"afade=t=out:st=0:d={fade_out_ms/1000}[music];"
        f"[0:a][music]amix=inputs=2:duration=first[out]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", audio_voz,
        "-i", audio_musica,
        "-filter_complex", filter_complex,
        "-map", "[out]",
        saida
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            logger.info(f"Música de fundo adicionada: {saida}")
            return True
        else:
            logger.error(f"Erro ao adicionar música: {result.stderr}")
            return False
    except Exception as e:
        logger.error(f"Erro: {e}")
        return False


def analisar_audio(arquivo: str) -> dict:
    """
    Analisa propriedades de um arquivo de áudio.

    Args:
        arquivo: Caminho do arquivo de áudio

    Returns:
        Dicionário com informações do áudio
    """
    arquivo = Path(arquivo)

    if not arquivo.exists():
        return {"erro": "Arquivo não encontrado"}

    try:
        audio, sr = sf.read(str(arquivo))

        duracao = len(audio) / sr
        canais = 1 if len(audio.shape) == 1 else audio.shape[1]

        # Calcular RMS (volume médio)
        rms = np.sqrt(np.mean(audio ** 2))
        rms_db = 20 * np.log10(rms) if rms > 0 else -np.inf

        # Calcular pico
        pico = np.max(np.abs(audio))
        pico_db = 20 * np.log10(pico) if pico > 0 else -np.inf

        return {
            "arquivo": str(arquivo),
            "duracao_segundos": round(duracao, 2),
            "duracao_formatada": _formatar_duracao(duracao),
            "sample_rate": sr,
            "canais": canais,
            "rms_db": round(rms_db, 2),
            "pico_db": round(pico_db, 2),
            "samples": len(audio) if canais == 1 else audio.shape[0],
        }

    except Exception as e:
        return {"erro": str(e)}


def _formatar_duracao(segundos: float) -> str:
    """Formata duração em formato legível."""
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    segs = int(segundos % 60)

    if horas > 0:
        return f"{horas}h {minutos}m {segs}s"
    elif minutos > 0:
        return f"{minutos}m {segs}s"
    else:
        return f"{segs}s"


def criar_marcadores_tempo(
    lista_audios: list[str],
    titulos: list[str] = None,
) -> list[dict]:
    """
    Cria marcadores de tempo para capítulos.

    Args:
        lista_audios: Lista de arquivos de áudio
        titulos: Lista de títulos dos capítulos

    Returns:
        Lista de dicionários com marcadores
    """
    marcadores = []
    tempo_acumulado = 0.0

    for i, arquivo in enumerate(lista_audios):
        info = analisar_audio(arquivo)

        if "erro" not in info:
            titulo = titulos[i] if titulos and i < len(titulos) else f"Capítulo {i + 1}"

            marcadores.append({
                "indice": i,
                "titulo": titulo,
                "inicio_segundos": tempo_acumulado,
                "inicio_formatado": _formatar_duracao(tempo_acumulado),
                "duracao_segundos": info["duracao_segundos"],
            })

            tempo_acumulado += info["duracao_segundos"]

    return marcadores
