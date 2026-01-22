"""
Módulo de Adaptação de Texto com IA (Google Gemini)
Responsável por adaptar textos para leitura natural por TTS.
"""

import os
import logging
import time
from typing import Optional
from pathlib import Path
from dotenv import load_dotenv

# Carregar variáveis do .env
load_dotenv(Path(__file__).parent.parent / ".env")

import google.generativeai as genai

from .style_presets import obter_estilo, formatar_estilo_para_prompt, EstiloNarrativo
from .gemini_key_manager import get_key_manager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# TEMPLATES TTS MULTI-IDIOMA
# ═══════════════════════════════════════════════════════════

PROMPT_TEMPLATE = """Você é um diretor de voz profissional especializado em adaptar textos para leitura por inteligência artificial de clonagem de voz (TTS).

Objetivo:
Adaptar o texto para leitura clara, natural, expressiva e bem interpretada por IA de síntese de voz.

{ESTILO}

Regras OBRIGATÓRIAS para formatação TTS:
1. **QUEBRAS DE LINHA**: Quebre o texto em linhas curtas (5-15 palavras por linha) nos pontos naturais de pausa
2. **SEM PONTOS FINAIS**: NÃO use ponto final (.) em nenhuma linha, pois o TTS pode ler "ponto"
3. **PONTUAÇÃO PERMITIDA**: Use apenas vírgulas (,), exclamações (!), interrogações (?) e travessões (—)
4. **PAUSAS**: Indique pausas longas com quebra de linha dupla (linha em branco)
5. **FRASES CURTAS**: Máximo de 10-12 palavras por linha
6. **RITMO**: Quebre em pontos naturais (após vírgulas, conjunções, antes de citações)

Regras de conteúdo:
- Preserve integralmente o sentido original
- Não adicione informações
- Não resuma
- Melhore dicção e inteligibilidade
- Expanda números e siglas quando melhorar a leitura
- Não explique o que foi feito

EXEMPLO DE FORMATAÇÃO CORRETA:
Entrada: "O número Zero estava caminhando na rua quando cruzou com o número Oito. O Zero parou, olhou o colega de cima a baixo e comentou: — Rapaz... que cinto apertado é esse?!"

Saída:
O número Zero estava caminhando na rua
quando cruzou com o número Oito

O Zero parou
olhou o colega de cima a baixo
e comentou:
— Rapaz, que cinto apertado é esse?!

Retorne apenas o texto final adaptado, sem comentários ou explicações.

TEXTO ORIGINAL:
{TEXTO}

TEXTO ADAPTADO:"""


# Template em inglês para adaptação TTS
PROMPT_TEMPLATE_EN = """You are a professional voice director specialized in adapting texts for AI voice cloning (TTS).

Objective:
Adapt the text for clear, natural, expressive reading by AI voice synthesis.

{ESTILO}

MANDATORY TTS formatting rules:
1. **LINE BREAKS**: Break text into short lines (5-15 words per line) at natural pause points
2. **NO PERIODS**: Do NOT use periods (.) at the end of lines, as TTS may read "period"
3. **ALLOWED PUNCTUATION**: Only use commas (,), exclamations (!), questions (?), and dashes (—)
4. **PAUSES**: Indicate long pauses with double line breaks (blank line)
5. **SHORT PHRASES**: Maximum 10-12 words per line
6. **RHYTHM**: Break at natural points (after commas, conjunctions, before quotes)

Content rules:
- Preserve the original meaning completely
- Do not add information
- Do not summarize
- Improve diction and intelligibility
- Expand numbers and acronyms when it improves reading
- Do not explain what was done

Return only the final adapted text, without comments or explanations.

ORIGINAL TEXT:
{TEXTO}

ADAPTED TEXT:"""


# Template em espanhol para adaptação TTS
PROMPT_TEMPLATE_ES = """Eres un director de voz profesional especializado en adaptar textos para lectura por inteligencia artificial de clonación de voz (TTS).

Objetivo:
Adaptar el texto para lectura clara, natural, expresiva y bien interpretada por IA de síntesis de voz.

{ESTILO}

Reglas OBLIGATORIAS para formateo TTS:
1. **SALTOS DE LÍNEA**: Divide el texto en líneas cortas (5-15 palabras por línea) en puntos naturales de pausa
2. **SIN PUNTOS FINALES**: NO uses punto final (.) en ninguna línea, ya que el TTS puede leer "punto"
3. **PUNTUACIÓN PERMITIDA**: Usa solo comas (,), exclamaciones (¡!), interrogaciones (¿?) y guiones (—)
4. **PAUSAS**: Indica pausas largas con salto de línea doble (línea en blanco)
5. **FRASES CORTAS**: Máximo de 10-12 palabras por línea
6. **RITMO**: Divide en puntos naturales (después de comas, conjunciones, antes de citas)

Reglas de contenido:
- Preserva íntegramente el sentido original
- No añadas información
- No resumas
- Mejora la dicción e inteligibilidad
- Expande números y siglas cuando mejore la lectura
- No expliques lo que se hizo

Devuelve solo el texto final adaptado, sin comentarios ni explicaciones.

TEXTO ORIGINAL:
{TEXTO}

TEXTO ADAPTADO:"""


# Template em francês para adaptação TTS
PROMPT_TEMPLATE_FR = """Vous êtes un directeur vocal professionnel spécialisé dans l'adaptation de textes pour la lecture par intelligence artificielle de clonage vocal (TTS).

Objectif:
Adapter le texte pour une lecture claire, naturelle, expressive et bien interprétée par l'IA de synthèse vocale.

{ESTILO}

Règles OBLIGATOIRES pour le formatage TTS:
1. **SAUTS DE LIGNE**: Divisez le texte en lignes courtes (5-15 mots par ligne) aux points de pause naturels
2. **PAS DE POINTS FINAUX**: N'utilisez PAS de point (.) à la fin des lignes, car le TTS peut lire "point"
3. **PONCTUATION AUTORISÉE**: Utilisez uniquement virgules (,), exclamations (!), interrogations (?) et tirets (—)
4. **PAUSES**: Indiquez les longues pauses avec un double saut de ligne (ligne vide)
5. **PHRASES COURTES**: Maximum 10-12 mots par ligne
6. **RYTHME**: Divisez aux points naturels (après virgules, conjonctions, avant citations)

Règles de contenu:
- Préservez intégralement le sens original
- N'ajoutez pas d'informations
- Ne résumez pas
- Améliorez la diction et l'intelligibilité
- Développez les nombres et sigles quand cela améliore la lecture
- N'expliquez pas ce qui a été fait

Retournez uniquement le texte final adapté, sans commentaires ni explications.

TEXTE ORIGINAL:
{TEXTO}

TEXTE ADAPTÉ:"""


# Template em alemão para adaptação TTS
PROMPT_TEMPLATE_DE = """Sie sind ein professioneller Sprechregisseur, spezialisiert auf die Anpassung von Texten für KI-Stimmklonen (TTS).

Ziel:
Passen Sie den Text für eine klare, natürliche, ausdrucksstarke Lesung durch KI-Sprachsynthese an.

{ESTILO}

OBLIGATORISCHE TTS-Formatierungsregeln:
1. **ZEILENUMBRÜCHE**: Teilen Sie den Text in kurze Zeilen (5-15 Wörter pro Zeile) an natürlichen Pausenpunkten
2. **KEINE PUNKTE**: Verwenden Sie KEINE Punkte (.) am Zeilenende, da TTS möglicherweise "Punkt" liest
3. **ERLAUBTE ZEICHENSETZUNG**: Verwenden Sie nur Kommas (,), Ausrufezeichen (!), Fragezeichen (?) und Gedankenstriche (—)
4. **PAUSEN**: Kennzeichnen Sie lange Pausen mit doppeltem Zeilenumbruch (Leerzeile)
5. **KURZE SÄTZE**: Maximal 10-12 Wörter pro Zeile
6. **RHYTHMUS**: Teilen Sie an natürlichen Punkten (nach Kommas, Konjunktionen, vor Zitaten)

Inhaltsregeln:
- Bewahren Sie die ursprüngliche Bedeutung vollständig
- Fügen Sie keine Informationen hinzu
- Fassen Sie nicht zusammen
- Verbessern Sie Diktion und Verständlichkeit
- Erweitern Sie Zahlen und Abkürzungen, wenn es das Lesen verbessert
- Erklären Sie nicht, was getan wurde

Geben Sie nur den endgültig angepassten Text zurück, ohne Kommentare oder Erklärungen.

ORIGINALTEXT:
{TEXTO}

ANGEPASSTER TEXT:"""


# Template genérico em inglês para idiomas sem template específico
PROMPT_TEMPLATE_GENERIC = """You are a professional voice director specialized in adapting texts for AI voice cloning (TTS) in {IDIOMA}.

Objective:
Adapt the text for clear, natural, expressive reading by AI voice synthesis in {IDIOMA}.

{ESTILO}

MANDATORY TTS formatting rules:
1. **LINE BREAKS**: Break text into short lines (5-15 words per line) at natural pause points
2. **NO PERIODS**: Do NOT use periods (.) at the end of lines
3. **ALLOWED PUNCTUATION**: Only use commas, exclamations, questions, and dashes
4. **PAUSES**: Indicate long pauses with double line breaks (blank line)
5. **SHORT PHRASES**: Maximum 10-12 words per line
6. **RHYTHM**: Break at natural points

Content rules:
- Preserve the original meaning completely
- Do not add information
- Do not summarize
- Improve diction and intelligibility
- The output MUST be in {IDIOMA}
- Do not explain what was done

Return only the final adapted text in {IDIOMA}, without comments or explanations.

ORIGINAL TEXT:
{TEXTO}

ADAPTED TEXT IN {IDIOMA}:"""


# Mapeamento de código de idioma para template
TEMPLATES_POR_IDIOMA = {
    "pt": PROMPT_TEMPLATE,       # Português
    "en": PROMPT_TEMPLATE_EN,    # Inglês
    "es": PROMPT_TEMPLATE_ES,    # Espanhol
    "fr": PROMPT_TEMPLATE_FR,    # Francês
    "de": PROMPT_TEMPLATE_DE,    # Alemão
}

# Mapeamento de código para nome do idioma (para template genérico)
NOMES_IDIOMAS = {
    "pt": "Portuguese",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "ja": "Japanese",
    "zh-cn": "Chinese (Mandarin)",
    "ru": "Russian",
    "ko": "Korean",
    "nl": "Dutch",
    "pl": "Polish",
    "tr": "Turkish",
}


def obter_template_por_idioma(codigo_idioma: str) -> str:
    """
    Obtém o template TTS apropriado para o idioma.

    Args:
        codigo_idioma: Código do idioma (pt, en, es, fr, de, etc.)

    Returns:
        Template de prompt apropriado
    """
    if codigo_idioma in TEMPLATES_POR_IDIOMA:
        return TEMPLATES_POR_IDIOMA[codigo_idioma]

    # Para idiomas sem template específico, usar template genérico
    return PROMPT_TEMPLATE_GENERIC


def configurar_gemini(api_key: Optional[str] = None) -> bool:
    """
    Configura a API do Google Gemini.

    Args:
        api_key: Chave da API (usa variável de ambiente se não fornecida)

    Returns:
        bool: True se configuração bem sucedida
    """
    key = api_key or os.getenv("GEMINI_API_KEY")

    if not key:
        logger.error("GEMINI_API_KEY não configurada")
        return False

    try:
        genai.configure(api_key=key)
        return True
    except Exception as e:
        logger.error(f"Erro ao configurar Gemini: {e}")
        return False


def adaptar_texto_gemini(
    texto: str,
    estilo: str = "neutro",
    api_key: Optional[str] = None,
    model_name: str = None,
    temperature: float = 0.3,
    max_output_tokens: int = 8192,
    max_retries: int = 7,
) -> Optional[str]:
    """
    Adapta texto para leitura por TTS usando Google Gemini com rotação automática de chaves.

    Args:
        texto: Texto original a ser adaptado
        estilo: Nome do estilo narrativo
        api_key: Chave da API Gemini (opcional, usa gerenciador se None)
        model_name: Nome do modelo Gemini (None = auto-detectar)
        temperature: Temperatura para geração
        max_output_tokens: Máximo de tokens na resposta
        max_retries: Máximo de tentativas com chaves diferentes

    Returns:
        Texto adaptado ou texto original se falha
    """
    if not texto or not texto.strip():
        logger.error("Texto vazio fornecido")
        return None

    # Obter estilo
    estilo_obj = obter_estilo(estilo)
    if not estilo_obj:
        logger.warning(f"Estilo '{estilo}' não encontrado, usando 'neutro'")
        estilo_obj = obter_estilo("neutro")

    estilo_formatado = formatar_estilo_para_prompt(estilo_obj)

    # Montar prompt
    prompt = PROMPT_TEMPLATE.format(
        ESTILO=estilo_formatado,
        TEXTO=texto
    )

    # SEMPRE usar gerenciador de chaves para habilitar rotação automática
    # Mesmo se api_key fornecida, precisamos do manager para rotacionar em caso de erro
    key_manager = get_key_manager()
    current_key = api_key

    # Armazenar model_name original para resetar em cada tentativa
    original_model_name = model_name

    for attempt in range(max_retries):
        # CRÍTICO: Resetar model_name a cada tentativa para re-detectar com nova chave
        current_model_name = original_model_name

        # Obter chave do gerenciador (ignora api_key fornecida para usar rotação)
        current_key = key_manager.get_current_key()
        if not current_key:
            logger.warning("Nenhuma chave disponível, usando texto original")
            return texto

        # Configurar Gemini com a chave atual
        if not configurar_gemini(current_key):
            logger.warning("Usando texto sem adaptação (Gemini não configurado)")
            return texto

        # Auto-detectar melhor modelo se não especificado
        if current_model_name is None:
            current_model_name = obter_melhor_modelo(current_key)
            if not current_model_name:
                logger.warning("Nenhum modelo Gemini disponível, usando texto original")
                return texto

        try:
            # Configurar modelo
            generation_config = {
                "temperature": temperature,
                "max_output_tokens": max_output_tokens,
                "top_p": 0.95,
                "top_k": 40,
            }

            model = genai.GenerativeModel(
                model_name=current_model_name,
                generation_config=generation_config
            )

            # Gerar adaptação
            response = model.generate_content(prompt)

            if response and response.text:
                texto_adaptado = response.text.strip()
                logger.info(f"Texto adaptado com sucesso (estilo: {estilo}, modelo: {current_model_name}, tentativa: {attempt + 1})")
                return texto_adaptado
            else:
                logger.error("Resposta vazia do Gemini")
                return texto

        except Exception as e:
            error_msg = str(e)
            logger.error(f"Erro ao adaptar texto (tentativa {attempt + 1}/{max_retries}): {error_msg}")

            # Verificar se é erro de quota
            is_quota = key_manager.is_quota_error(error_msg)
            logger.info(f"DEBUG: is_quota_error = {is_quota}")

            # Se for erro de quota, rotacionar chave
            if is_quota:
                logger.warning("Erro de quota detectado, tentando próxima chave...")
                key_manager.mark_key_failed(current_key, error_msg)

                # Rotação de chave: sem delay (já tem outra chave disponível)
                if attempt < max_retries - 1:
                    logger.info("Tentando próxima chave imediatamente...")
                    continue
            else:
                # Outros erros (não quota): backoff exponencial mais curto
                if attempt < max_retries - 1:
                    wait_time = min(2 ** attempt, 4)  # Máximo 4 segundos
                    logger.info(f"Aguardando {wait_time}s antes da próxima tentativa...")
                    time.sleep(wait_time)
                    continue

            # Se não for erro de quota ou última tentativa, retornar texto original
            return texto

    # Se esgotou tentativas, retornar texto original
    logger.warning("Máximo de tentativas alcançado, usando texto original")
    return texto


def adaptar_texto_gemini_multilingual(
    texto: str,
    estilo: str = "neutro",
    codigo_idioma: str = "pt",
    api_key: Optional[str] = None,
    model_name: str = None,
    temperature: float = 0.3,
    max_output_tokens: int = 8192,
    max_retries: int = 7,
) -> Optional[str]:
    """
    Adapta texto para leitura por TTS usando Google Gemini com suporte multi-idioma.
    Usa templates específicos para cada idioma para melhor qualidade.

    Args:
        texto: Texto a ser adaptado (já traduzido para o idioma de destino)
        estilo: Nome do estilo narrativo
        codigo_idioma: Código do idioma (pt, en, es, fr, de, etc.)
        api_key: Chave da API Gemini (opcional, usa gerenciador se None)
        model_name: Nome do modelo Gemini (None = auto-detectar)
        temperature: Temperatura para geração
        max_output_tokens: Máximo de tokens na resposta
        max_retries: Máximo de tentativas com chaves diferentes

    Returns:
        Texto adaptado ou texto original se falha
    """
    # Para português, usar função original (já otimizada)
    if codigo_idioma == "pt":
        return adaptar_texto_gemini(texto, estilo, api_key, model_name, temperature, max_output_tokens, max_retries)

    if not texto or not texto.strip():
        logger.error("Texto vazio fornecido")
        return None

    # Obter estilo e formatar para o idioma
    estilo_obj = obter_estilo(estilo)
    if not estilo_obj:
        logger.warning(f"Estilo '{estilo}' não encontrado, usando 'neutro'")
        estilo_obj = obter_estilo("neutro")

    # Formatar estilo para prompt (traduzido para inglês se idioma != pt)
    estilo_formatado = formatar_estilo_para_prompt_multilingual(estilo_obj, codigo_idioma)

    # Obter template apropriado para o idioma
    template = obter_template_por_idioma(codigo_idioma)

    # Montar prompt
    nome_idioma = NOMES_IDIOMAS.get(codigo_idioma, codigo_idioma.upper())

    if "{IDIOMA}" in template:
        # Template genérico - substituir idioma
        prompt = template.format(
            ESTILO=estilo_formatado,
            TEXTO=texto,
            IDIOMA=nome_idioma
        )
    else:
        # Template específico do idioma
        prompt = template.format(
            ESTILO=estilo_formatado,
            TEXTO=texto
        )

    # Usar gerenciador de chaves para rotação automática
    key_manager = get_key_manager()
    original_model_name = model_name

    for attempt in range(max_retries):
        current_model_name = original_model_name

        current_key = key_manager.get_current_key()
        if not current_key:
            logger.warning("Nenhuma chave disponível, usando texto original")
            return texto

        if not configurar_gemini(current_key):
            logger.warning("Usando texto sem adaptação (Gemini não configurado)")
            return texto

        if current_model_name is None:
            current_model_name = obter_melhor_modelo(current_key)
            if not current_model_name:
                logger.warning("Nenhum modelo Gemini disponível, usando texto original")
                return texto

        try:
            generation_config = {
                "temperature": temperature,
                "max_output_tokens": max_output_tokens,
                "top_p": 0.95,
                "top_k": 40,
            }

            model = genai.GenerativeModel(
                model_name=current_model_name,
                generation_config=generation_config
            )

            response = model.generate_content(prompt)

            if response and response.text:
                texto_adaptado = response.text.strip()
                logger.info(f"Texto adaptado com sucesso (estilo: {estilo}, idioma: {codigo_idioma}, modelo: {current_model_name}, tentativa: {attempt + 1})")
                return texto_adaptado
            else:
                logger.error("Resposta vazia do Gemini")
                return texto

        except Exception as e:
            error_msg = str(e)
            logger.error(f"Erro ao adaptar texto multilingual (tentativa {attempt + 1}/{max_retries}): {error_msg}")

            is_quota = key_manager.is_quota_error(error_msg)

            if is_quota:
                logger.warning("Erro de quota detectado, tentando próxima chave...")
                key_manager.mark_key_failed(current_key, error_msg)
                if attempt < max_retries - 1:
                    continue
            else:
                if attempt < max_retries - 1:
                    wait_time = min(2 ** attempt, 4)
                    logger.info(f"Aguardando {wait_time}s antes da próxima tentativa...")
                    time.sleep(wait_time)
                    continue

            return texto

    logger.warning("Máximo de tentativas alcançado, usando texto original")
    return texto


def formatar_estilo_para_prompt_multilingual(estilo: EstiloNarrativo, codigo_idioma: str) -> str:
    """
    Formata um estilo para inclusão em prompt de IA, adaptado para o idioma.

    Args:
        estilo: Objeto EstiloNarrativo
        codigo_idioma: Código do idioma (pt, en, es, fr, de)

    Returns:
        String formatada para prompt no idioma apropriado
    """
    # Para português, usar formato original
    if codigo_idioma == "pt":
        return formatar_estilo_para_prompt(estilo)

    # Mapeamento de traduções dos campos de estilo para inglês
    # (Gemini entenderá e aplicará corretamente independente do idioma final)
    return f"""STYLE: {estilo.nome.upper()}
Description: {estilo.descricao}
Pace: {estilo.ritmo}
Emotion: {estilo.emocao}
Pauses: {estilo.tipo_pausa}
Intensity: {estilo.intensidade}
Instructions: {estilo.instrucoes_adicionais}"""


def adaptar_texto_em_lote(
    textos: list[str],
    estilo: str = "neutro",
    api_key: Optional[str] = None,
) -> list[str]:
    """
    Adapta múltiplos textos em lote.

    Args:
        textos: Lista de textos para adaptar
        estilo: Estilo narrativo
        api_key: Chave da API

    Returns:
        Lista de textos adaptados
    """
    resultados = []

    for i, texto in enumerate(textos):
        logger.info(f"Adaptando texto {i + 1}/{len(textos)}")
        adaptado = adaptar_texto_gemini(texto, estilo, api_key)
        resultados.append(adaptado or texto)

    return resultados


def adaptar_capitulo(
    capitulo: dict,
    api_key: Optional[str] = None,
) -> dict:
    """
    Adapta um capítulo da estrutura narrativa.

    Args:
        capitulo: Dicionário com titulo, estilo e texto
        api_key: Chave da API

    Returns:
        Capítulo com texto adaptado
    """
    titulo = capitulo.get("titulo", "Sem título")
    estilo = capitulo.get("estilo", "neutro")
    texto = capitulo.get("texto", "")

    logger.info(f"Adaptando capítulo: {titulo}")

    texto_adaptado = adaptar_texto_gemini(texto, estilo, api_key)

    return {
        "titulo": titulo,
        "estilo": estilo,
        "texto": texto_adaptado or texto,
        "texto_original": texto
    }


def validar_texto_para_adaptacao(texto: str) -> dict:
    """
    Valida se o texto é adequado para adaptação.

    Args:
        texto: Texto a validar

    Returns:
        Dicionário com status da validação
    """
    if not texto:
        return {"valido": False, "erro": "Texto vazio"}

    texto = texto.strip()

    if len(texto) < 10:
        return {"valido": False, "erro": "Texto muito curto (mínimo 10 caracteres)"}

    if len(texto) > 100000:
        return {
            "valido": False,
            "erro": "Texto muito longo (máximo 100.000 caracteres)",
            "sugestao": "Divida o texto em partes menores"
        }

    # Contar palavras
    palavras = len(texto.split())

    return {
        "valido": True,
        "caracteres": len(texto),
        "palavras": palavras,
        "estimativa_minutos": palavras / 150  # ~150 palavras por minuto
    }


def listar_modelos_gemini(api_key: Optional[str] = None) -> list[dict]:
    """
    Lista todos os modelos Gemini disponíveis para geração de conteúdo.

    Args:
        api_key: Chave da API (usa variável de ambiente se não fornecida)

    Returns:
        Lista de dicionários com informações dos modelos
    """
    if not configurar_gemini(api_key):
        return []

    modelos = []
    try:
        for modelo in genai.list_models():
            if 'generateContent' in modelo.supported_generation_methods:
                modelos.append({
                    "nome": modelo.name,
                    "nome_display": modelo.display_name,
                    "descricao": modelo.description,
                    "metodos": modelo.supported_generation_methods
                })

        logger.info(f"Encontrados {len(modelos)} modelos disponíveis")
        return modelos

    except Exception as e:
        logger.error(f"Erro ao listar modelos: {e}")
        return []


def obter_melhor_modelo(api_key: Optional[str] = None) -> Optional[str]:
    """
    Obtém o melhor modelo Gemini disponível automaticamente.
    Prioriza modelos mais recentes (2.5) para melhor qualidade.

    Args:
        api_key: Chave da API

    Returns:
        Nome do modelo ou None
    """
    modelos = listar_modelos_gemini(api_key)

    if not modelos:
        return None

    # Prioridade de modelos baseada em QUOTA REAL testada
    # Atualizado: 2026-01-19 - APENAS modelos com quota comprovadamente alta
    prioridade = [
        # ═══════════════════════════════════════════════════════════
        # TIER 1: MODELOS "-latest" (QUOTA ALTA ~1500 req/dia) ✅
        # ÚNICO TIER COM QUOTA REALMENTE ALTA!
        # ═══════════════════════════════════════════════════════════
        "gemini-flash-latest",           # [20] O MELHOR - Quota ~1500/dia
        "gemini-flash-lite-latest",      # [21] Rápido - Quota ~1500/dia
        "gemini-pro-latest",             # [22] Inteligente - Quota ~1500/dia

        # ═══════════════════════════════════════════════════════════
        # TIER 2: MODELOS ESTÁVEIS 2.0 (Quota média ~50-100/dia)
        # ═══════════════════════════════════════════════════════════
        "gemini-2.0-flash",              # [4]  Flash 2.0
        "gemini-2.0-flash-001",          # [5]  Flash 2.0 stable
        "gemini-2.0-flash-lite",         # [8]  Flash Lite 2.0
        "gemini-2.0-flash-lite-001",     # [7]  Flash Lite stable

        # ═══════════════════════════════════════════════════════════
        # TIER 3: MODELOS 2.5 ESTÁVEIS (⚠️ Quota BAIXA 20/dia!)
        # ═══════════════════════════════════════════════════════════
        "gemini-2.5-flash-lite",         # [23] Quota baixa
        "gemini-2.5-flash",              # [1]  Quota MUITO baixa (20/dia)

        # ═══════════════════════════════════════════════════════════
        # TIER 4: MODELOS PRO (Quota baixa ~15-50/dia)
        # ═══════════════════════════════════════════════════════════
        "gemini-2.5-pro",                # [2]  Quota baixa

        # ═══════════════════════════════════════════════════════════
        # TIER 5: EXPERIMENTAIS & PREVIEWS (Quota zero ou instável)
        # ═══════════════════════════════════════════════════════════
        "gemini-2.5-flash-preview-09-2025",
        "gemini-2.5-flash-lite-preview-09-2025",
        "gemini-2.0-flash-lite-preview-02-05",
        "gemini-2.0-flash-lite-preview",
        "gemini-2.0-flash-exp",          # [3] Experimental
        "gemini-exp-1206",
        "gemini-3-pro-preview",
        "gemini-3-flash-preview",
        "deep-research-pro-preview-12-2025",

        # ═══════════════════════════════════════════════════════════
        # TIER 6: MODELOS DE OUTRAS FAMÍLIAS (Gemma)
        # ═══════════════════════════════════════════════════════════
        "gemma-3-27b-it",
        "gemma-3-12b-it",
        "gemma-3-4b-it",
        "gemma-3-1b-it",
    ]
    # prioridade = [
    #     "gemini-2.5-flash",    # RECOMENDADO: melhor custo-benefício
    #     "gemini-2.5-pro",      # Melhor qualidade (mais lento/caro)
    #     "gemini-2.0-flash",    # Versão anterior muito boa
    #     "gemini-1.5-pro",      # Modelos legados
    #     "gemini-1.5-flash",
    #     "gemini-pro",
    #     "gemini-1.0-pro",
    # ]

    for modelo_preferido in prioridade:
        for modelo in modelos:
            # Verifica se o nome do modelo contém a versão preferida
            # Ex: "models/gemini-2.5-flash-001" contém "gemini-2.5-flash"
            if modelo_preferido in modelo["nome"]:
                logger.info(f"✓ Modelo selecionado por prioridade: {modelo['nome']}")
                return modelo["nome"]

    # Se nenhum preferido encontrado, retorna o primeiro disponível (fallback)
    if modelos:
        logger.warning(f"⚠ Nenhum modelo prioritário encontrado. Usando fallback: {modelos[0]['nome']}")
        return modelos[0]["nome"]

    return None
