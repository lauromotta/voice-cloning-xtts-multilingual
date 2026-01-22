"""
Módulo de Segmentação Inteligente de Texto
Responsável por dividir texto em segmentos adequados para TTS.
"""

import re
import logging
from typing import Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def segmentar_texto(
    texto: str,
    max_chars: int = 250,
    min_chars: int = 50,
    preservar_paragrafos: bool = True,
) -> list[str]:
    """
    Segmenta texto em partes adequadas para síntese TTS.

    Args:
        texto: Texto completo para segmentar
        max_chars: Máximo de caracteres por segmento
        min_chars: Mínimo de caracteres por segmento
        preservar_paragrafos: Se deve respeitar quebras de parágrafo

    Returns:
        Lista de segmentos de texto
    """
    if not texto or not texto.strip():
        return []

    texto = texto.strip()

    # Se texto é menor que o máximo, retornar como único segmento
    if len(texto) <= max_chars:
        return [texto]

    segmentos = []

    if preservar_paragrafos:
        # Primeiro dividir por parágrafos
        paragrafos = _dividir_paragrafos(texto)

        for paragrafo in paragrafos:
            if len(paragrafo) <= max_chars:
                segmentos.append(paragrafo)
            else:
                # Subdividir parágrafo longo
                sub_segmentos = _segmentar_paragrafo(paragrafo, max_chars, min_chars)
                segmentos.extend(sub_segmentos)
    else:
        segmentos = _segmentar_paragrafo(texto, max_chars, min_chars)

    # Mesclar segmentos muito pequenos
    segmentos = _mesclar_segmentos_pequenos(segmentos, min_chars, max_chars)

    # Limpar segmentos
    segmentos = [s.strip() for s in segmentos if s.strip()]

    logger.info(f"Texto segmentado em {len(segmentos)} partes")
    return segmentos


def _dividir_paragrafos(texto: str) -> list[str]:
    """Divide texto em parágrafos."""
    # Dividir por linhas em branco ou múltiplas quebras de linha
    paragrafos = re.split(r'\n\s*\n', texto)
    return [p.strip() for p in paragrafos if p.strip()]


def _segmentar_paragrafo(
    paragrafo: str,
    max_chars: int,
    min_chars: int
) -> list[str]:
    """
    Segmenta um parágrafo em partes menores.

    Prioridade de quebra:
    1. Ponto final
    2. Ponto de interrogação/exclamação
    3. Ponto e vírgula
    4. Dois pontos
    5. Vírgula
    """
    if len(paragrafo) <= max_chars:
        return [paragrafo]

    segmentos = []
    texto_restante = paragrafo

    while texto_restante:
        if len(texto_restante) <= max_chars:
            segmentos.append(texto_restante)
            break

        # Encontrar melhor ponto de quebra
        ponto_quebra = _encontrar_ponto_quebra_ideal(
            texto_restante, max_chars, min_chars
        )

        if ponto_quebra > 0:
            segmento = texto_restante[:ponto_quebra].strip()
            texto_restante = texto_restante[ponto_quebra:].strip()
            segmentos.append(segmento)
        else:
            # Fallback: quebrar no espaço mais próximo
            ponto_espaco = texto_restante.rfind(' ', min_chars, max_chars)
            if ponto_espaco > 0:
                segmentos.append(texto_restante[:ponto_espaco].strip())
                texto_restante = texto_restante[ponto_espaco:].strip()
            else:
                # Último recurso: quebrar no limite
                segmentos.append(texto_restante[:max_chars].strip())
                texto_restante = texto_restante[max_chars:].strip()

    return segmentos


def _encontrar_ponto_quebra_ideal(
    texto: str,
    max_chars: int,
    min_chars: int
) -> int:
    """
    Encontra o melhor ponto para quebrar o texto.

    Returns:
        Índice do ponto de quebra (após a pontuação) ou 0 se não encontrado
    """
    # Pontuações em ordem de prioridade
    pontuacoes = [
        (r'\. ', 2),      # Ponto final + espaço
        (r'\? ', 2),      # Interrogação + espaço
        (r'! ', 2),       # Exclamação + espaço
        (r'; ', 2),       # Ponto e vírgula + espaço
        (r': ', 2),       # Dois pontos + espaço
        (r', ', 2),       # Vírgula + espaço
        (r'\.\.\. ', 4),  # Reticências + espaço
    ]

    melhor_ponto = 0

    for pattern, offset in pontuacoes:
        # Procurar todas as ocorrências dentro do limite
        for match in re.finditer(pattern, texto[:max_chars]):
            pos = match.end()
            # Preferir pontos mais próximos do máximo (aproveitar melhor o espaço)
            # mas não muito próximos do mínimo
            if min_chars <= pos <= max_chars:
                if pos > melhor_ponto:
                    melhor_ponto = pos

        # Se encontrou ponto adequado com pontuação forte, usar
        if melhor_ponto > 0 and pattern in [r'\. ', r'\? ', r'! ']:
            break

    return melhor_ponto


def _mesclar_segmentos_pequenos(
    segmentos: list[str],
    min_chars: int,
    max_chars: int
) -> list[str]:
    """Mescla segmentos muito pequenos com o próximo."""
    if len(segmentos) <= 1:
        return segmentos

    resultado = []
    buffer = ""

    for segmento in segmentos:
        if buffer:
            candidato = buffer + " " + segmento
            if len(candidato) <= max_chars:
                buffer = candidato
            else:
                resultado.append(buffer)
                buffer = segmento
        elif len(segmento) < min_chars:
            buffer = segmento
        else:
            resultado.append(segmento)

    if buffer:
        if resultado and len(resultado[-1] + " " + buffer) <= max_chars:
            resultado[-1] = resultado[-1] + " " + buffer
        else:
            resultado.append(buffer)

    return resultado


def segmentar_para_xtts(
    texto: str,
    max_chars: int = 250,
) -> list[dict]:
    """
    Segmenta texto especificamente otimizado para XTTS v2.

    Args:
        texto: Texto para segmentar
        max_chars: Máximo de caracteres (recomendado 200-300 para XTTS)

    Returns:
        Lista de dicionários com segmento e metadados
    """
    segmentos_raw = segmentar_texto(texto, max_chars=max_chars)

    resultado = []
    for i, seg in enumerate(segmentos_raw):
        resultado.append({
            "indice": i,
            "texto": seg,
            "caracteres": len(seg),
            "palavras": len(seg.split()),
            "tem_pontuacao_final": bool(re.search(r'[.!?]$', seg)),
        })

    return resultado


def estimar_duracao_audio(
    segmentos: list[str],
    palavras_por_minuto: float = 150.0,
) -> dict:
    """
    Estima duração total do áudio baseado nos segmentos.

    Args:
        segmentos: Lista de segmentos de texto
        palavras_por_minuto: Taxa média de fala

    Returns:
        Dicionário com estimativas de duração
    """
    total_palavras = sum(len(s.split()) for s in segmentos)
    total_caracteres = sum(len(s) for s in segmentos)

    duracao_minutos = total_palavras / palavras_por_minuto
    duracao_segundos = duracao_minutos * 60

    return {
        "total_segmentos": len(segmentos),
        "total_palavras": total_palavras,
        "total_caracteres": total_caracteres,
        "duracao_estimada_segundos": round(duracao_segundos, 1),
        "duracao_estimada_minutos": round(duracao_minutos, 2),
        "duracao_formatada": _formatar_duracao(duracao_segundos),
    }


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


def dividir_por_sentencas(texto: str) -> list[str]:
    """
    Divide texto em sentenças individuais.

    Args:
        texto: Texto para dividir

    Returns:
        Lista de sentenças
    """
    # Padrão para detectar fim de sentença
    # Considera ponto, interrogação, exclamação seguidos de espaço e maiúscula
    # ou fim de texto
    sentencas = re.split(r'(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÎÔÛÃÕÀÈÌÒÙ])', texto)
    return [s.strip() for s in sentencas if s.strip()]


def agrupar_sentencas(
    sentencas: list[str],
    max_chars: int = 250,
) -> list[str]:
    """
    Agrupa sentenças em blocos adequados para TTS.

    Args:
        sentencas: Lista de sentenças
        max_chars: Máximo de caracteres por grupo

    Returns:
        Lista de grupos de sentenças
    """
    grupos = []
    grupo_atual = []
    chars_atual = 0

    for sentenca in sentencas:
        len_sentenca = len(sentenca)

        # Se sentença sozinha ultrapassa o limite
        if len_sentenca > max_chars:
            # Salvar grupo atual se existir
            if grupo_atual:
                grupos.append(" ".join(grupo_atual))
                grupo_atual = []
                chars_atual = 0

            # Adicionar sentença longa como grupo próprio
            # (será tratada pelo segmentador principal)
            grupos.append(sentenca)
            continue

        # Se adicionar sentença ultrapassa limite
        if chars_atual + len_sentenca + 1 > max_chars:
            grupos.append(" ".join(grupo_atual))
            grupo_atual = [sentenca]
            chars_atual = len_sentenca
        else:
            grupo_atual.append(sentenca)
            chars_atual += len_sentenca + 1

    # Adicionar último grupo
    if grupo_atual:
        grupos.append(" ".join(grupo_atual))

    return grupos
