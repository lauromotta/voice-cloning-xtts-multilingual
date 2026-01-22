"""
Módulo de Otimização de Dicção
Responsável por melhorar a inteligibilidade do texto para TTS.
"""

import re
import logging
from typing import Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Mapeamento de números por extenso
NUMEROS_EXTENSO = {
    "0": "zero", "1": "um", "2": "dois", "3": "três", "4": "quatro",
    "5": "cinco", "6": "seis", "7": "sete", "8": "oito", "9": "nove",
    "10": "dez", "11": "onze", "12": "doze", "13": "treze", "14": "quatorze",
    "15": "quinze", "16": "dezesseis", "17": "dezessete", "18": "dezoito",
    "19": "dezenove", "20": "vinte", "30": "trinta", "40": "quarenta",
    "50": "cinquenta", "60": "sessenta", "70": "setenta", "80": "oitenta",
    "90": "noventa", "100": "cem", "200": "duzentos", "300": "trezentos",
    "400": "quatrocentos", "500": "quinhentos", "600": "seiscentos",
    "700": "setecentos", "800": "oitocentos", "900": "novecentos",
    "1000": "mil"
}

# Siglas comuns e suas pronúncias
SIGLAS_PRONUNCIA = {
    "EUA": "E U A",
    "ONU": "O N U",
    "OMS": "O M S",
    "PIB": "P I B",
    "IBGE": "I B G E",
    "INSS": "I N S S",
    "CPF": "C P F",
    "RG": "R G",
    "CNH": "C N H",
    "CNPJ": "C N P J",
    "GPS": "G P S",
    "CEO": "C E O",
    "CTO": "C T O",
    "CFO": "C F O",
    "TI": "T I",
    "IA": "I A",
    "AI": "A I",
    "API": "A P I",
    "URL": "U R L",
    "HTTP": "H T T P",
    "HTTPS": "H T T P S",
    "PDF": "P D F",
    "USB": "U S B",
    "HD": "H D",
    "SSD": "S S D",
    "RAM": "R A M",
    "ROM": "R O M",
    "TV": "T V",
    "DVD": "D V D",
    "CD": "C D",
}

# Abreviações comuns
ABREVIACOES = {
    "Dr.": "Doutor",
    "Dra.": "Doutora",
    "Sr.": "Senhor",
    "Sra.": "Senhora",
    "Srta.": "Senhorita",
    "Prof.": "Professor",
    "Profa.": "Professora",
    "Eng.": "Engenheiro",
    "Adv.": "Advogado",
    "etc.": "etcétera",
    "ex.": "exemplo",
    "p.ex.": "por exemplo",
    "obs.": "observação",
    "tel.": "telefone",
    "pág.": "página",
    "págs.": "páginas",
    "fig.": "figura",
    "cap.": "capítulo",
    "vol.": "volume",
    "ed.": "edição",
    "art.": "artigo",
    "inc.": "inciso",
    "n.": "número",
    "nº": "número",
    "Nº": "Número",
    "R$": "reais",
    "US$": "dólares",
    "€": "euros",
    "km": "quilômetros",
    "m": "metros",
    "cm": "centímetros",
    "mm": "milímetros",
    "kg": "quilogramas",
    "g": "gramas",
    "mg": "miligramas",
    "L": "litros",
    "mL": "mililitros",
    "h": "horas",
    "min": "minutos",
    "seg": "segundos",
}


def otimizar_diccao(texto: str, substituir_pontuacao: bool = False) -> str:
    """
    Otimiza texto para melhor dicção e inteligibilidade.

    Args:
        texto: Texto original
        substituir_pontuacao: Se deve substituir símbolos de pontuação por texto

    Returns:
        Texto otimizado para TTS
    """
    if not texto:
        return texto

    resultado = texto

    # Etapa 1: Expandir abreviações
    resultado = _expandir_abreviacoes(resultado)

    # Etapa 2: Processar siglas
    resultado = _processar_siglas(resultado)

    # Etapa 3: Processar números (desabilitado - pode causar problemas)
    # resultado = _processar_numeros(resultado)

    # Etapa 4: Remover símbolos problemáticos (opcional)
    if substituir_pontuacao:
        resultado = _substituir_simbolos_por_texto(resultado)

    # Etapa 5: Quebrar frases longas
    resultado = _quebrar_frases_longas(resultado)

    # Etapa 6: Inserir vírgulas estratégicas
    resultado = _inserir_virgulas_estrategicas(resultado)

    # Etapa 7: Separar consoantes difíceis
    resultado = _melhorar_pronuncia_consoantes(resultado)

    # Etapa 8: Normalizar espaços e pontuação
    resultado = _normalizar_texto(resultado)

    logger.info("Dicção otimizada com sucesso")
    return resultado


def _expandir_abreviacoes(texto: str) -> str:
    """Expande abreviações comuns."""
    resultado = texto

    # Ordenar por comprimento (mais longas primeiro) para evitar substituições parciais
    abreviacoes_ordenadas = sorted(ABREVIACOES.items(), key=lambda x: len(x[0]), reverse=True)

    for abrev, extenso in abreviacoes_ordenadas:
        # Escapar caracteres especiais do regex
        pattern = re.escape(abrev)

        # Substituir apenas quando:
        # 1. Está no início da palavra (\b) ou após espaço
        # 2. É seguido por espaço, fim de linha ou pontuação
        resultado = re.sub(
            rf'(?<!\w){pattern}(?=\s|$|[,;:!?])',
            extenso,
            resultado
        )

    return resultado


def _processar_siglas(texto: str) -> str:
    """Processa siglas conhecidas para melhor pronúncia."""
    resultado = texto
    for sigla, pronuncia in SIGLAS_PRONUNCIA.items():
        pattern = rf'\b{sigla}\b'
        resultado = re.sub(pattern, pronuncia, resultado)
    return resultado


def _processar_numeros(texto: str) -> str:
    """Converte números pequenos para extenso."""
    resultado = texto

    # Processar anos (manter como está)
    # Anos entre 1900-2100 são mantidos
    resultado = re.sub(
        r'\b(19|20)\d{2}\b',
        lambda m: _numero_para_extenso_ano(m.group()),
        resultado
    )

    # Processar porcentagens
    resultado = re.sub(
        r'(\d+(?:,\d+)?)\s*%',
        lambda m: f"{_numero_para_extenso(m.group(1))} por cento",
        resultado
    )

    # Processar números pequenos (0-20) isolados
    resultado = re.sub(
        r'\b(\d{1,2})\b(?!\d)',
        lambda m: _numero_para_extenso(m.group(1)) if int(m.group(1)) <= 20 else m.group(1),
        resultado
    )

    return resultado


def _numero_para_extenso(num_str: str) -> str:
    """Converte número string para extenso."""
    num_str = num_str.replace(",", ".")
    try:
        if "." in num_str:
            partes = num_str.split(".")
            inteiro = NUMEROS_EXTENSO.get(partes[0], partes[0])
            decimal = " vírgula " + " ".join(
                NUMEROS_EXTENSO.get(d, d) for d in partes[1]
            )
            return inteiro + decimal
        return NUMEROS_EXTENSO.get(num_str, num_str)
    except Exception:
        return num_str


def _numero_para_extenso_ano(ano: str) -> str:
    """Converte ano para forma falada natural."""
    try:
        ano_int = int(ano)
        if 2000 <= ano_int <= 2009:
            return f"dois mil e {NUMEROS_EXTENSO.get(str(ano_int - 2000), str(ano_int - 2000))}"
        elif 2010 <= ano_int <= 2099:
            dezena = ano_int - 2000
            if dezena in [10, 11, 12, 13, 14, 15, 16, 17, 18, 19]:
                return f"dois mil e {NUMEROS_EXTENSO.get(str(dezena), str(dezena))}"
            else:
                d = dezena // 10 * 10
                u = dezena % 10
                if u == 0:
                    return f"dois mil e {NUMEROS_EXTENSO.get(str(d), str(d))}"
                return f"dois mil e {NUMEROS_EXTENSO.get(str(d), str(d))} e {NUMEROS_EXTENSO.get(str(u), str(u))}"
        return ano
    except Exception:
        return ano


def _quebrar_frases_longas(texto: str, max_palavras: int = 25) -> str:
    """Quebra frases longas em partes menores."""
    linhas = texto.split('\n')
    resultado = []

    for linha in linhas:
        if not linha.strip():
            resultado.append(linha)
            continue

        # Dividir por frases
        frases = re.split(r'([.!?]+)', linha)
        nova_linha = []

        for i in range(0, len(frases) - 1, 2):
            frase = frases[i]
            pontuacao = frases[i + 1] if i + 1 < len(frases) else ""

            palavras = frase.split()
            if len(palavras) > max_palavras:
                # Quebrar em pontos naturais
                frase_quebrada = _encontrar_ponto_quebra(frase, max_palavras)
                nova_linha.append(frase_quebrada + pontuacao)
            else:
                nova_linha.append(frase + pontuacao)

        # Adicionar última parte se existir
        if len(frases) % 2 == 1 and frases[-1].strip():
            nova_linha.append(frases[-1])

        resultado.append(' '.join(nova_linha))

    return '\n'.join(resultado)


def _encontrar_ponto_quebra(frase: str, max_palavras: int) -> str:
    """Encontra ponto natural para quebrar frase."""
    palavras = frase.split()
    if len(palavras) <= max_palavras:
        return frase

    # Conectores que indicam pontos de quebra
    conectores = [
        'que', 'e', 'mas', 'porém', 'contudo', 'entretanto',
        'quando', 'onde', 'porque', 'pois', 'como', 'assim',
        'então', 'portanto', 'logo', 'ou', 'nem', 'seja',
        'embora', 'apesar', 'mesmo', 'ainda', 'já'
    ]

    melhor_ponto = max_palavras
    for i, palavra in enumerate(palavras[:max_palavras + 5]):
        if palavra.lower() in conectores and i > 10:
            melhor_ponto = i
            break

    parte1 = ' '.join(palavras[:melhor_ponto])
    parte2 = ' '.join(palavras[melhor_ponto:])

    if parte2:
        # Recursivamente quebrar parte2 se ainda for longa
        if len(palavras[melhor_ponto:]) > max_palavras:
            parte2 = _encontrar_ponto_quebra(parte2, max_palavras)
        return f"{parte1},\n{parte2}"

    return parte1


def _inserir_virgulas_estrategicas(texto: str) -> str:
    """Insere vírgulas em pontos estratégicos para melhor ritmo."""
    resultado = texto

    # Antes de conjunções adversativas
    resultado = re.sub(
        r'\s+(mas|porém|contudo|entretanto|todavia)\s+',
        r', \1 ',
        resultado,
        flags=re.IGNORECASE
    )

    # Após advérbios iniciais
    resultado = re.sub(
        r'^(Hoje|Ontem|Amanhã|Agora|Então|Assim|Logo|Portanto|Finalmente|Inicialmente|Primeiramente)\s+',
        r'\1, ',
        resultado,
        flags=re.MULTILINE
    )

    # Após expressões de tempo
    resultado = re.sub(
        r'^(Neste momento|Neste contexto|Neste sentido|Por outro lado|Por sua vez|Em seguida|Além disso|Dessa forma|Desse modo)\s+',
        r'\1, ',
        resultado,
        flags=re.MULTILINE
    )

    return resultado


def _substituir_simbolos_por_texto(texto: str) -> str:
    """Remove símbolos que podem ser falados incorretamente."""
    # Mapeamento de símbolos para texto
    substituicoes = {
        " . ": " ponto ",
        "...": " reticências ",
        " ! ": " exclamação ",
        " ? ": " interrogação ",
    }

    resultado = texto
    for simbolo, texto_equivalente in substituicoes.items():
        resultado = resultado.replace(simbolo, texto_equivalente)

    return resultado


def _melhorar_pronuncia_consoantes(texto: str) -> str:
    """Melhora pronúncia de encontros consonantais difíceis."""
    resultado = texto

    # Adicionar espaço sutil entre consoantes difíceis em contextos específicos
    # Isso é sutil e não altera o texto significativamente

    # Palavras com pronúncia difícil podem ter hifens leves
    palavras_dificeis = {
        "abstrair": "abs-trair",
        "construir": "cons-truir",
        "destruir": "des-truir",
        "instruir": "ins-truir",
        "obstruir": "obs-truir",
    }

    for palavra, pronuncia in palavras_dificeis.items():
        resultado = re.sub(
            rf'\b{palavra}\b',
            pronuncia.replace("-", ""),  # Remover hifens, só servem de guia
            resultado,
            flags=re.IGNORECASE
        )

    return resultado


def _normalizar_texto(texto: str) -> str:
    """Normaliza espaços e pontuação."""
    resultado = texto

    # Remover espaços múltiplos
    resultado = re.sub(r' +', ' ', resultado)

    # Remover espaços antes de pontuação
    resultado = re.sub(r'\s+([,.!?;:])', r'\1', resultado)

    # Garantir espaço após pontuação
    resultado = re.sub(r'([,.!?;:])(?=[A-Za-záéíóúâêîôûãõàèìòùç])', r'\1 ', resultado)

    # Remover linhas em branco múltiplas
    resultado = re.sub(r'\n\s*\n\s*\n', '\n\n', resultado)

    # Remover espaços no início e fim de linhas
    linhas = [linha.strip() for linha in resultado.split('\n')]
    resultado = '\n'.join(linhas)

    return resultado.strip()


def analisar_complexidade_texto(texto: str) -> dict:
    """
    Analisa a complexidade do texto para TTS.

    Args:
        texto: Texto a analisar

    Returns:
        Dicionário com métricas de complexidade
    """
    palavras = texto.split()
    frases = re.split(r'[.!?]+', texto)
    frases = [f for f in frases if f.strip()]

    # Calcular métricas
    total_palavras = len(palavras)
    total_frases = len(frases)
    media_palavras_frase = total_palavras / max(total_frases, 1)

    # Contar palavras longas (mais de 4 sílabas aproximadamente)
    palavras_longas = sum(1 for p in palavras if len(p) > 10)

    # Contar números
    numeros = len(re.findall(r'\d+', texto))

    # Contar siglas
    siglas = len(re.findall(r'\b[A-Z]{2,}\b', texto))

    return {
        "total_palavras": total_palavras,
        "total_frases": total_frases,
        "media_palavras_frase": round(media_palavras_frase, 1),
        "palavras_longas": palavras_longas,
        "numeros": numeros,
        "siglas": siglas,
        "complexidade": _calcular_indice_complexidade(
            media_palavras_frase, palavras_longas, numeros, siglas
        )
    }


def _calcular_indice_complexidade(
    media_palavras: float,
    palavras_longas: int,
    numeros: int,
    siglas: int
) -> str:
    """Calcula índice de complexidade."""
    score = 0

    if media_palavras > 20:
        score += 2
    elif media_palavras > 15:
        score += 1

    if palavras_longas > 10:
        score += 1

    if numeros > 5:
        score += 1

    if siglas > 3:
        score += 1

    if score <= 1:
        return "baixa"
    elif score <= 3:
        return "média"
    else:
        return "alta"
