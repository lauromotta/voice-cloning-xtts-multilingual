"""
Módulo de Geração e Processamento de Capítulos
Responsável por estruturar textos longos em capítulos narrativos.
"""

import json
import re
import logging
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, asdict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class Capitulo:
    """Representa um capítulo da narrativa."""
    titulo: str
    estilo: str
    texto: str
    indice: int = 0
    texto_adaptado: Optional[str] = None


@dataclass
class EstruturaCapitulos:
    """Estrutura completa de capítulos."""
    titulo_obra: str
    capitulos: list[Capitulo]
    metadados: dict = None

    def to_dict(self) -> dict:
        return {
            "titulo_obra": self.titulo_obra,
            "capitulos": [asdict(c) for c in self.capitulos],
            "metadados": self.metadados or {}
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


def gerar_capitulos(
    texto: str,
    titulo_obra: str = "Obra",
    detectar_divisoes: bool = True,
) -> EstruturaCapitulos:
    """
    Gera estrutura de capítulos a partir de texto longo.

    Args:
        texto: Texto completo
        titulo_obra: Título da obra
        detectar_divisoes: Se deve detectar divisões automáticas

    Returns:
        EstruturaCapitulos com capítulos gerados
    """
    if not texto or not texto.strip():
        return EstruturaCapitulos(
            titulo_obra=titulo_obra,
            capitulos=[],
            metadados={"erro": "Texto vazio"}
        )

    texto = texto.strip()
    capitulos = []

    if detectar_divisoes:
        # Tentar detectar divisões existentes no texto
        divisoes = _detectar_divisoes_texto(texto)
        if divisoes:
            for i, (titulo, conteudo) in enumerate(divisoes):
                estilo = _inferir_estilo_conteudo(conteudo, i, len(divisoes))
                capitulos.append(Capitulo(
                    titulo=titulo,
                    estilo=estilo,
                    texto=conteudo,
                    indice=i
                ))
        else:
            # Criar estrutura narrativa automática
            capitulos = _criar_estrutura_narrativa(texto)
    else:
        # Criar estrutura narrativa automática
        capitulos = _criar_estrutura_narrativa(texto)

    total_palavras = sum(len(c.texto.split()) for c in capitulos)

    return EstruturaCapitulos(
        titulo_obra=titulo_obra,
        capitulos=capitulos,
        metadados={
            "total_capitulos": len(capitulos),
            "total_palavras": total_palavras,
            "auto_gerado": True
        }
    )


def _detectar_divisoes_texto(texto: str) -> list[tuple[str, str]]:
    """
    Detecta divisões existentes no texto (capítulos, seções, etc.).

    Returns:
        Lista de tuplas (titulo, conteudo)
    """
    divisoes = []

    # Padrões comuns de divisão
    padroes = [
        # Capítulo 1, CAPÍTULO I, etc.
        r'^(?:CAP[ÍI]TULO|Cap[íi]tulo)\s*[\d]+[.:]*\s*[-–—]?\s*(.*)$',
        # Parte 1, PARTE I, etc.
        r'^(?:PARTE|Parte)\s*[\d]+[.:]*\s*[-–—]?\s*(.*)$',
        # Seção 1, SEÇÃO I, etc.
        r'^(?:SE[ÇC][ÃA]O|Se[çc][ãa]o)\s*[\d]+[.:]*\s*[-–—]?\s*(.*)$',
        # Números romanos ou arábicos isolados
        r'^(?:I{1,3}|IV|V|VI{0,3}|IX|X{0,3}|[\d]{1,2})[.:]\s*(.*)$',
        # Títulos em maiúsculas
        r'^([A-ZÁÉÍÓÚÂÊÎÔÛÃÕ][A-ZÁÉÍÓÚÂÊÎÔÛÃÕ\s]{5,50})$',
    ]

    linhas = texto.split('\n')
    divisao_atual = {"titulo": "", "conteudo": []}

    for linha in linhas:
        linha_strip = linha.strip()

        if not linha_strip:
            if divisao_atual["conteudo"]:
                divisao_atual["conteudo"].append("")
            continue

        encontrou_divisao = False
        for padrao in padroes:
            match = re.match(padrao, linha_strip, re.MULTILINE)
            if match:
                # Salvar divisão anterior
                if divisao_atual["titulo"] or divisao_atual["conteudo"]:
                    conteudo = '\n'.join(divisao_atual["conteudo"]).strip()
                    if conteudo:
                        titulo = divisao_atual["titulo"] or f"Seção {len(divisoes) + 1}"
                        divisoes.append((titulo, conteudo))

                # Iniciar nova divisão
                titulo_match = match.group(1) if match.groups() else linha_strip
                divisao_atual = {
                    "titulo": titulo_match.strip() or linha_strip,
                    "conteudo": []
                }
                encontrou_divisao = True
                break

        if not encontrou_divisao:
            divisao_atual["conteudo"].append(linha)

    # Adicionar última divisão
    if divisao_atual["conteudo"]:
        conteudo = '\n'.join(divisao_atual["conteudo"]).strip()
        if conteudo:
            titulo = divisao_atual["titulo"] or f"Seção {len(divisoes) + 1}"
            divisoes.append((titulo, conteudo))

    # Retornar apenas se encontrou divisões significativas
    if len(divisoes) >= 2:
        return divisoes
    return []


def _criar_estrutura_narrativa(texto: str) -> list[Capitulo]:
    """
    Cria estrutura narrativa automática (introdução, desenvolvimento, conclusão).
    """
    palavras = texto.split()
    total_palavras = len(palavras)

    if total_palavras < 100:
        # Texto muito curto - único capítulo
        return [Capitulo(
            titulo="Conteúdo",
            estilo="neutro",
            texto=texto,
            indice=0
        )]

    # Dividir em parágrafos
    paragrafos = [p.strip() for p in texto.split('\n\n') if p.strip()]

    if len(paragrafos) < 3:
        # Poucos parágrafos - criar divisão proporcional
        return _dividir_proporcional(texto, total_palavras)

    # Distribuir parágrafos em estrutura narrativa
    capitulos = []

    # Introdução (primeiros ~20% ou primeiros parágrafos)
    intro_end = max(1, len(paragrafos) // 5)
    texto_intro = '\n\n'.join(paragrafos[:intro_end])
    capitulos.append(Capitulo(
        titulo="Introdução",
        estilo="documentario",
        texto=texto_intro,
        indice=0
    ))

    # Desenvolvimento (60% central)
    dev_start = intro_end
    dev_end = len(paragrafos) - max(1, len(paragrafos) // 5)

    if dev_end > dev_start:
        # Subdividir desenvolvimento se for muito longo
        dev_paragrafos = paragrafos[dev_start:dev_end]

        if len(dev_paragrafos) > 6:
            # Dividir em 2-3 partes
            partes = _dividir_lista(dev_paragrafos, 3)
            for i, parte in enumerate(partes):
                capitulos.append(Capitulo(
                    titulo=f"Desenvolvimento {i + 1}",
                    estilo="narrativo",
                    texto='\n\n'.join(parte),
                    indice=len(capitulos)
                ))
        else:
            texto_dev = '\n\n'.join(dev_paragrafos)
            capitulos.append(Capitulo(
                titulo="Desenvolvimento",
                estilo="narrativo",
                texto=texto_dev,
                indice=len(capitulos)
            ))

    # Conclusão (últimos ~20%)
    texto_conclusao = '\n\n'.join(paragrafos[dev_end:])
    if texto_conclusao.strip():
        capitulos.append(Capitulo(
            titulo="Conclusão",
            estilo="reflexivo",
            texto=texto_conclusao,
            indice=len(capitulos)
        ))

    # Reindexar
    for i, cap in enumerate(capitulos):
        cap.indice = i

    return capitulos


def _dividir_proporcional(texto: str, total_palavras: int) -> list[Capitulo]:
    """Divide texto proporcionalmente quando não há parágrafos claros."""
    palavras = texto.split()

    # Dividir em 3 partes aproximadamente iguais
    terco = total_palavras // 3

    intro = ' '.join(palavras[:terco])
    desenv = ' '.join(palavras[terco:terco*2])
    conclusao = ' '.join(palavras[terco*2:])

    return [
        Capitulo(titulo="Introdução", estilo="documentario", texto=intro, indice=0),
        Capitulo(titulo="Desenvolvimento", estilo="narrativo", texto=desenv, indice=1),
        Capitulo(titulo="Conclusão", estilo="reflexivo", texto=conclusao, indice=2),
    ]


def _dividir_lista(lista: list, n: int) -> list[list]:
    """Divide lista em n partes aproximadamente iguais."""
    k, m = divmod(len(lista), n)
    return [lista[i * k + min(i, m):(i + 1) * k + min(i + 1, m)] for i in range(n)]


def _inferir_estilo_conteudo(conteudo: str, indice: int, total: int) -> str:
    """
    Infere estilo narrativo baseado no conteúdo e posição.
    """
    conteudo_lower = conteudo.lower()

    # Palavras-chave para diferentes estilos
    estilos_keywords = {
        "emocional": ["sentir", "coração", "emoção", "lágrima", "amor", "dor", "alegria", "tristeza"],
        "motivacional": ["sucesso", "conquistar", "alcançar", "motivação", "inspire", "sonho", "objetivo"],
        "suspense": ["mistério", "segredo", "oculto", "descobrir", "revelar", "escondido", "enigma"],
        "explicativo": ["portanto", "assim", "significa", "porque", "razão", "explicar", "entender"],
        "reflexivo": ["refletir", "pensar", "considerar", "filosofia", "existência", "sentido", "propósito"],
    }

    for estilo, keywords in estilos_keywords.items():
        if any(kw in conteudo_lower for kw in keywords):
            return estilo

    # Baseado na posição
    if indice == 0:
        return "documentario"  # Introdução
    elif indice == total - 1:
        return "reflexivo"  # Conclusão
    else:
        return "narrativo"  # Desenvolvimento


def processar_json_narrativo(json_path: str) -> EstruturaCapitulos:
    """
    Processa arquivo JSON com estrutura de capítulos.

    Args:
        json_path: Caminho para arquivo JSON

    Returns:
        EstruturaCapitulos
    """
    json_path = Path(json_path)

    if not json_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {json_path}")

    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    return processar_dict_narrativo(data)


def processar_dict_narrativo(data: dict) -> EstruturaCapitulos:
    """
    Processa dicionário com estrutura de capítulos.

    Formato esperado:
    {
        "titulo_obra": "Nome da Obra",
        "capitulos": [
            {"titulo": "...", "estilo": "...", "texto": "..."},
            ...
        ]
    }
    """
    titulo_obra = data.get("titulo_obra", "Obra sem título")
    capitulos_data = data.get("capitulos", [])

    capitulos = []
    for i, cap_data in enumerate(capitulos_data):
        capitulo = Capitulo(
            titulo=cap_data.get("titulo", f"Capítulo {i + 1}"),
            estilo=cap_data.get("estilo", "neutro"),
            texto=cap_data.get("texto", ""),
            indice=i
        )
        capitulos.append(capitulo)

    return EstruturaCapitulos(
        titulo_obra=titulo_obra,
        capitulos=capitulos,
        metadados=data.get("metadados", {})
    )


def criar_json_template(
    num_capitulos: int = 3,
    output_path: Optional[str] = None
) -> dict:
    """
    Cria template JSON para estrutura de capítulos.

    Args:
        num_capitulos: Número de capítulos no template
        output_path: Caminho para salvar arquivo (opcional)

    Returns:
        Dicionário com template
    """
    estilos_sugeridos = [
        "documentario", "narrativo", "narrativo",
        "emocional", "reflexivo", "conclusao"
    ]

    template = {
        "titulo_obra": "Título da Obra",
        "capitulos": []
    }

    for i in range(num_capitulos):
        estilo = estilos_sugeridos[i] if i < len(estilos_sugeridos) else "neutro"
        template["capitulos"].append({
            "titulo": f"Capítulo {i + 1}",
            "estilo": estilo,
            "texto": f"Texto do capítulo {i + 1}..."
        })

    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(template, f, ensure_ascii=False, indent=2)
        logger.info(f"Template salvo em: {output_path}")

    return template


def exportar_capitulos(
    estrutura: EstruturaCapitulos,
    output_dir: str,
    formato: str = "txt"
) -> list[str]:
    """
    Exporta capítulos para arquivos individuais.

    Args:
        estrutura: Estrutura de capítulos
        output_dir: Diretório de saída
        formato: Formato de arquivo (txt ou json)

    Returns:
        Lista de caminhos dos arquivos criados
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    arquivos = []

    for cap in estrutura.capitulos:
        nome_arquivo = f"{cap.indice:02d}_{_sanitizar_nome(cap.titulo)}.{formato}"
        caminho = output_dir / nome_arquivo

        if formato == "json":
            with open(caminho, 'w', encoding='utf-8') as f:
                json.dump(asdict(cap), f, ensure_ascii=False, indent=2)
        else:
            with open(caminho, 'w', encoding='utf-8') as f:
                f.write(f"# {cap.titulo}\n")
                f.write(f"# Estilo: {cap.estilo}\n\n")
                f.write(cap.texto)

        arquivos.append(str(caminho))

    logger.info(f"Exportados {len(arquivos)} capítulos para {output_dir}")
    return arquivos


def _sanitizar_nome(nome: str) -> str:
    """Remove caracteres inválidos de nome de arquivo."""
    nome = re.sub(r'[<>:"/\\|?*]', '', nome)
    nome = nome.replace(' ', '_')
    return nome[:50]  # Limitar tamanho
