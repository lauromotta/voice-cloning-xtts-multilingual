"""
Módulo de Presets de Estilo Narrativo
Define os estilos de leitura disponíveis para adaptação de texto.
"""

from typing import Optional
from dataclasses import dataclass


@dataclass
class EstiloNarrativo:
    """Representa um estilo de narração."""
    nome: str
    descricao: str
    ritmo: str
    emocao: str
    tipo_pausa: str
    intensidade: str
    instrucoes_adicionais: str = ""


ESTILOS: dict[str, EstiloNarrativo] = {
    "documentario": EstiloNarrativo(
        nome="documentario",
        descricao="Narração de documentário profissional",
        ritmo="moderado e constante",
        emocao="curiosidade controlada, autoridade informativa",
        tipo_pausa="pausas estratégicas para ênfase em dados e fatos",
        intensidade="média-alta, voz firme e confiante",
        instrucoes_adicionais="Use tom de autoridade sem ser pomposo. Transmita fascínio pelo assunto."
    ),

    "didatico": EstiloNarrativo(
        nome="didatico",
        descricao="Leitura educacional clara e explicativa",
        ritmo="lento a moderado, com pausas para absorção",
        emocao="paciência, clareza, acolhimento",
        tipo_pausa="pausas longas após conceitos importantes",
        intensidade="média, tom professoral amigável",
        instrucoes_adicionais="Enfatize palavras-chave. Separe bem as ideias. Tom de quem ensina com prazer."
    ),

    "narrativo": EstiloNarrativo(
        nome="narrativo",
        descricao="Narração de história envolvente",
        ritmo="variável conforme a narrativa",
        emocao="envolvimento emocional, imersão",
        tipo_pausa="pausas dramáticas e respiração natural",
        intensidade="variável, seguindo o arco narrativo",
        instrucoes_adicionais="Conte como uma história. Crie suspense onde apropriado. Varie o tom."
    ),

    "emocional": EstiloNarrativo(
        nome="emocional",
        descricao="Leitura com carga emocional intensa",
        ritmo="variável, acompanhando a emoção",
        emocao="profundidade emocional, sensibilidade",
        tipo_pausa="pausas reflexivas e respirações sentidas",
        intensidade="alta variação de intensidade emocional",
        instrucoes_adicionais="Permita que a emoção transpareça. Use variações de volume e ritmo."
    ),

    "reflexivo": EstiloNarrativo(
        nome="reflexivo",
        descricao="Narração contemplativa e filosófica",
        ritmo="lento e meditativo",
        emocao="introspecção, sabedoria, serenidade",
        tipo_pausa="pausas longas para contemplação",
        intensidade="baixa a média, tom íntimo",
        instrucoes_adicionais="Convide à reflexão. Tom de conversa íntima e profunda."
    ),

    "motivacional": EstiloNarrativo(
        nome="motivacional",
        descricao="Narração inspiradora e energizante",
        ritmo="dinâmico com crescendos",
        emocao="entusiasmo, determinação, esperança",
        tipo_pausa="pausas para impacto antes de frases-chave",
        intensidade="alta e crescente",
        instrucoes_adicionais="Construa energia progressivamente. Enfatize palavras de poder."
    ),

    "dramatico": EstiloNarrativo(
        nome="dramatico",
        descricao="Narração teatral com intensidade",
        ritmo="variável com contrastes marcantes",
        emocao="tensão, drama, profundidade",
        tipo_pausa="pausas teatrais para efeito",
        intensidade="alta com variações extremas",
        instrucoes_adicionais="Use contrastes de tom. Crie tensão. Momentos de silêncio são poderosos."
    ),

    "entusiasmado": EstiloNarrativo(
        nome="entusiasmado",
        descricao="Narração animada e vibrante",
        ritmo="rápido e energético",
        emocao="alegria, empolgação, vivacidade",
        tipo_pausa="pausas curtas, ritmo acelerado",
        intensidade="alta constante",
        instrucoes_adicionais="Transmita energia positiva. Sorria ao falar. Tom de descoberta."
    ),

    "jornalistico": EstiloNarrativo(
        nome="jornalistico",
        descricao="Narração de noticiário profissional",
        ritmo="moderado e preciso",
        emocao="objetividade, seriedade, clareza",
        tipo_pausa="pausas formais entre informações",
        intensidade="média-alta, tom assertivo",
        instrucoes_adicionais="Seja direto e claro. Tom de credibilidade. Articule bem números e nomes."
    ),

    "institucional": EstiloNarrativo(
        nome="institucional",
        descricao="Narração corporativa profissional",
        ritmo="moderado e constante",
        emocao="confiança, profissionalismo, seriedade",
        tipo_pausa="pausas formais e medidas",
        intensidade="média, tom equilibrado",
        instrucoes_adicionais="Tom corporativo sem ser frio. Transmita confiança e competência."
    ),

    "neutro": EstiloNarrativo(
        nome="neutro",
        descricao="Narração equilibrada sem ênfases especiais",
        ritmo="moderado e uniforme",
        emocao="neutralidade, equilíbrio",
        tipo_pausa="pausas naturais de respiração",
        intensidade="média constante",
        instrucoes_adicionais="Leitura clara e limpa. Sem ênfases exageradas. Natural e fluido."
    ),

    "lento": EstiloNarrativo(
        nome="lento",
        descricao="Narração pausada e deliberada",
        ritmo="lento com espaço entre palavras",
        emocao="calma, serenidade, foco",
        tipo_pausa="pausas frequentes e prolongadas",
        intensidade="baixa a média",
        instrucoes_adicionais="Cada palavra tem peso. Dê tempo para absorção. Respiração profunda."
    ),

    "rapido": EstiloNarrativo(
        nome="rapido",
        descricao="Narração acelerada e dinâmica",
        ritmo="rápido mas articulado",
        emocao="urgência, dinamismo, energia",
        tipo_pausa="pausas mínimas, fluxo contínuo",
        intensidade="média-alta constante",
        instrucoes_adicionais="Mantenha clareza mesmo com velocidade. Articule bem consoantes."
    ),

    "solene": EstiloNarrativo(
        nome="solene",
        descricao="Narração cerimonial e majestosa",
        ritmo="lento e majestoso",
        emocao="respeito, gravidade, reverência",
        tipo_pausa="pausas longas e significativas",
        intensidade="média com profundidade",
        instrucoes_adicionais="Tom de cerimônia. Cada palavra carrega peso. Voz grave e ressonante."
    ),

    "suspense": EstiloNarrativo(
        nome="suspense",
        descricao="Narração que cria tensão e mistério",
        ritmo="variável com desacelerações súbitas",
        emocao="tensão, mistério, antecipação",
        tipo_pausa="pausas dramáticas inesperadas",
        intensidade="variável, com momentos de sussurro",
        instrucoes_adicionais="Construa tensão progressivamente. Use pausas para criar expectativa."
    ),

    "explicativo": EstiloNarrativo(
        nome="explicativo",
        descricao="Narração técnica clara e detalhada",
        ritmo="moderado com ênfase em termos técnicos",
        emocao="clareza, precisão, didatismo",
        tipo_pausa="pausas após informações técnicas",
        intensidade="média, tom informativo",
        instrucoes_adicionais="Seja preciso. Enfatize termos importantes. Organize logicamente."
    ),

    "inspirador": EstiloNarrativo(
        nome="inspirador",
        descricao="Narração que eleva e inspira",
        ritmo="variável com momentos de elevação",
        emocao="esperança, possibilidade, transcendência",
        tipo_pausa="pausas para impacto emocional",
        intensidade="crescente em momentos-chave",
        instrucoes_adicionais="Transmita possibilidade. Tom de quem acredita no que diz."
    ),
}


def obter_estilo(nome: str) -> Optional[EstiloNarrativo]:
    """
    Obtém um estilo narrativo pelo nome.

    Args:
        nome: Nome do estilo

    Returns:
        EstiloNarrativo ou None se não encontrado
    """
    return ESTILOS.get(nome.lower())


def listar_estilos() -> list[str]:
    """
    Lista todos os estilos disponíveis.

    Returns:
        Lista com nomes dos estilos
    """
    return list(ESTILOS.keys())


def formatar_estilo_para_prompt(estilo: EstiloNarrativo) -> str:
    """
    Formata um estilo para inclusão em prompt de IA.

    Args:
        estilo: Objeto EstiloNarrativo

    Returns:
        String formatada para prompt
    """
    return f"""ESTILO: {estilo.nome.upper()}
Descrição: {estilo.descricao}
Ritmo: {estilo.ritmo}
Emoção: {estilo.emocao}
Pausas: {estilo.tipo_pausa}
Intensidade: {estilo.intensidade}
Instruções: {estilo.instrucoes_adicionais}"""


def obter_descricao_estilo(nome: str) -> str:
    """
    Obtém descrição resumida de um estilo.

    Args:
        nome: Nome do estilo

    Returns:
        Descrição do estilo ou mensagem de erro
    """
    estilo = obter_estilo(nome)
    if estilo:
        return estilo.descricao
    return f"Estilo '{nome}' não encontrado"
