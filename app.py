"""
Interface Gradio para Sistema de Clonagem de Voz
FASE 3: Com aba de Transcrição integrada
"""

import gradio as gr
from pathlib import Path
import os
from datetime import datetime
from pydub import AudioSegment
from pydub.effects import speedup
from langdetect import detect, LangDetectException

from src.pipeline import VoiceCloningPipeline, ConfiguracaoPipeline
from src.style_presets import ESTILOS
from src import transcription  # NOVO: módulo de transcrição
from src.text_adapter import adaptar_texto_gemini_multilingual  # Adaptação TTS multi-idioma

# Mapeamento de idiomas para códigos XTTS
IDIOMAS_AUDIO = {
    "Português (Original)": "pt",
    "Inglês": "en",
    "Espanhol": "es",
    "Francês": "fr",
    "Alemão": "de",
    "Italiano": "it",
    "Japonês": "ja",
    "Chinês": "zh-cn",
    "Russo": "ru",
    "Coreano": "ko",
    "Holandês": "nl",
    "Polonês": "pl",
    "Turco": "tr",
}

# Mapeamento langdetect → XTTS
MAPEAMENTO_LANGDETECT_XTTS = {
    "pt": "pt",
    "en": "en",
    "es": "es",
    "fr": "fr",
    "de": "de",
    "it": "it",
    "ja": "ja",
    "zh-cn": "zh-cn",
    "zh-tw": "zh-cn",  # Mapear chinês tradicional para simplificado
    "ru": "ru",
    "ko": "ko",
    "nl": "nl",
    "pl": "pl",
    "tr": "tr",
}

# Nomes dos idiomas detectados
NOMES_IDIOMAS_DETECTADOS = {
    "pt": "Português",
    "en": "Inglês",
    "es": "Espanhol",
    "fr": "Francês",
    "de": "Alemão",
    "it": "Italiano",
    "ja": "Japonês",
    "zh-cn": "Chinês",
    "ru": "Russo",
    "ko": "Coreano",
    "nl": "Holandês",
    "pl": "Polonês",
    "tr": "Turco",
}


def detectar_idioma_texto(texto: str) -> tuple:
    """
    Detecta automaticamente o idioma do texto.

    Args:
        texto: Texto para detectar idioma

    Returns:
        tuple: (codigo_idioma, nome_idioma)
        Exemplo: ("en", "Inglês")
    """
    if not texto or len(texto.strip()) < 10:
        return "pt", "Português"  # Default

    try:
        codigo_detectado = detect(texto)
        codigo_xtts = MAPEAMENTO_LANGDETECT_XTTS.get(codigo_detectado, "pt")
        nome_idioma = NOMES_IDIOMAS_DETECTADOS.get(codigo_xtts, "Desconhecido")
        return codigo_xtts, nome_idioma
    except LangDetectException:
        return "pt", "Português"  # Fallback em caso de erro


def atualizar_deteccao_idioma(texto: str) -> str:
    """
    Atualiza o label de idioma detectado quando texto muda.

    Args:
        texto: Texto para analisar

    Returns:
        String formatada para exibir no Markdown
    """
    if not texto or len(texto.strip()) < 10:
        return "🔍 **Idioma detectado:** (digite pelo menos 10 caracteres)"

    codigo, nome = detectar_idioma_texto(texto)
    return f"🔍 **Idioma detectado:** {nome}"


def listar_audios_referencia():
    """Lista todos os áudios disponíveis na pasta audio_input"""
    audio_dir = Path("audio_input")
    if not audio_dir.exists():
        audio_dir.mkdir(parents=True, exist_ok=True)
        return []

    # Extensões de áudio suportadas
    extensoes = [".wav", ".mp3", ".m4a", ".flac", ".ogg"]
    audios = []

    for ext in extensoes:
        audios.extend([str(f) for f in audio_dir.glob(f"*{ext}")])

    return sorted(audios)


def ajustar_velocidade_audio(audio_path, velocidade):
    """
    Ajusta a velocidade de um arquivo de áudio.

    Args:
        audio_path: Caminho do arquivo de áudio
        velocidade: Multiplicador de velocidade (1.0 = normal, 1.5 = 50% mais rápido, 0.8 = 20% mais lento)

    Returns:
        Caminho do arquivo ajustado
    """
    if velocidade == 1.0 or not audio_path:
        return audio_path

    try:
        # Carregar áudio
        audio = AudioSegment.from_wav(audio_path)

        # Ajustar velocidade
        audio_ajustado = speedup(audio, playback_speed=velocidade)

        # Criar nome do arquivo com velocidade
        path = Path(audio_path)
        arquivo_ajustado = path.parent / f"{path.stem}_velocidade_{velocidade}x{path.suffix}"

        # Exportar
        audio_ajustado.export(str(arquivo_ajustado), format="wav")

        return str(arquivo_ajustado)

    except Exception as e:
        print(f"Erro ao ajustar velocidade: {e}")
        return audio_path


def clonar_voz(audio_ref, texto, estilo, idioma_audio, traduzir, usar_gemini, progress=gr.Progress()):
    """
    Função principal que processa a clonagem de voz com detecção automática de idioma.

    Args:
        audio_ref: Caminho ou upload do áudio de referência
        texto: Texto para narrar
        estilo: Estilo narrativo selecionado
        idioma_audio: Idioma do áudio de saída
        traduzir: Se deve traduzir o texto (checkbox)
        usar_gemini: Se deve usar adaptação Gemini
        progress: Barra de progresso Gradio

    Returns:
        Tuple: (audio_path, status_message)
    """
    try:
        # Validações
        if not audio_ref:
            return None, "❌ Por favor, selecione ou faça upload de um áudio de referência"

        if not texto or not texto.strip():
            return None, "❌ Por favor, insira o texto para narração"

        # Atualizar progresso
        progress(0.08, desc="Detectando idioma do texto...")

        # Detectar idioma do texto automaticamente
        codigo_idioma_entrada, nome_idioma_entrada = detectar_idioma_texto(texto)
        print(f"🔍 Idioma detectado: {nome_idioma_entrada} ({codigo_idioma_entrada})")

        # Obter código do idioma de saída
        codigo_idioma_saida = IDIOMAS_AUDIO.get(idioma_audio, "pt")

        texto_final = texto
        texto_traduzido = False
        adaptacao_multilingual_aplicada = False

        # Se checkbox "Traduzir" marcado E idiomas diferentes, traduzir
        if traduzir and codigo_idioma_entrada != codigo_idioma_saida:
            progress(0.15, desc=f"Traduzindo {nome_idioma_entrada} → {idioma_audio}...")

            resultado_traducao = transcription.traduzir_texto_gemini(texto, idioma_audio)

            if resultado_traducao and resultado_traducao.get("sucesso"):
                texto_final = resultado_traducao["texto_traduzido"]
                texto_traduzido = True
                print(f"✅ Texto traduzido: {len(texto)} → {len(texto_final)} chars")
            else:
                # Se falhar tradução, avisar e usar idioma detectado como fallback
                erro = resultado_traducao.get("erro", "Erro desconhecido") if resultado_traducao else "Falha na tradução"
                print(f"⚠️ Aviso: {erro}, usando texto original no idioma detectado")
                codigo_idioma_saida = codigo_idioma_entrada

        # Se NÃO traduzir, usar o idioma detectado para XTTS
        if not traduzir or not texto_traduzido:
            codigo_idioma_saida = codigo_idioma_entrada
            print(f"📝 Usando texto no idioma detectado: {nome_idioma_entrada}")

        # Aplicar adaptação de estilo no idioma correto
        if usar_gemini:
            if codigo_idioma_saida == "pt":
                # Português usa pipeline normal (adaptação acontece dentro do pipeline)
                pass
            else:
                # Outros idiomas usam adaptação multilíngue antes do pipeline
                progress(0.18, desc=f"Aplicando estilo {estilo}...")
                texto_adaptado = adaptar_texto_gemini_multilingual(
                    texto=texto_final,
                    estilo=estilo,
                    codigo_idioma=codigo_idioma_saida
                )
                if texto_adaptado and texto_adaptado != texto_final:
                    texto_final = texto_adaptado
                    adaptacao_multilingual_aplicada = True
                    print(f"✅ Texto adaptado para estilo {estilo} em {codigo_idioma_saida}")

        # Configurar pipeline com idioma detectado/traduzido
        config = ConfiguracaoPipeline(
            usar_gemini=usar_gemini if codigo_idioma_saida == "pt" else False,
            normalizar_audio=True,
            otimizar_diccao=codigo_idioma_saida == "pt",
            language=codigo_idioma_saida,  # CRÍTICO: usar idioma correto para XTTS
        )

        pipeline = VoiceCloningPipeline(config)

        # Nome do arquivo de saída (incluir idioma se traduzido)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        sufixo_idioma = f"_{codigo_idioma_saida}" if codigo_idioma_saida != "pt" else ""
        output_file = f"output/gradio_{estilo}{sufixo_idioma}_{timestamp}.wav"

        progress(0.2, desc="Processando áudio...")

        # Processar
        resultado = pipeline.processar(
            audio_referencia=audio_ref,
            texto=texto_final,
            estilo=estilo,
            nome_saida=output_file
        )

        progress(1.0, desc="Concluído!")

        if resultado and resultado.sucesso and resultado.arquivo_saida:
            # Obter informações do arquivo
            output_path = Path(resultado.arquivo_saida)
            if output_path.exists():
                tamanho_kb = output_path.stat().st_size / 1024

                # Info de detecção e tradução
                info_idioma = f"🔍 **Idioma detectado:** {nome_idioma_entrada}\n"
                info_idioma += f"🌍 **Áudio gerado em:** {idioma_audio}\n"

                if texto_traduzido:
                    info_idioma += f"🔄 **Traduzido:** Sim ({len(texto)} → {len(texto_final)} chars)\n"
                    info_idioma += f"⚡ **Quota tradução:** 1 requisição Gemini"
                else:
                    info_idioma += f"🔄 **Traduzido:** Não"

                # Info sobre adaptação Gemini
                if adaptacao_multilingual_aplicada:
                    info_gemini = f"Sim (multilíngue - estilo aplicado em {idioma_audio})"
                elif codigo_idioma_saida != "pt" and usar_gemini:
                    info_gemini = "Parcial (tradução ok, estilo não aplicado)"
                else:
                    info_gemini = "Sim" if usar_gemini else "Não"

                status = f"""
✅ **Áudio gerado com sucesso!**

📁 **Arquivo:** `{resultado.arquivo_saida}`
📊 **Tamanho:** {tamanho_kb:.1f} KB
🎨 **Estilo:** {estilo}
{info_idioma}
🤖 **Adaptação TTS Gemini:** {info_gemini}
📝 **Caracteres processados:** {len(texto_final)}
📦 **Segmentos:** {resultado.segmentos_gerados}

🎧 Ouça o resultado abaixo e faça o download se desejar!
"""
                return str(output_path), status

        return None, "❌ Erro ao gerar áudio. Verifique os logs."

    except Exception as e:
        error_msg = f"❌ **Erro:** {str(e)}"
        print(f"Erro na interface: {e}")
        import traceback
        traceback.print_exc()
        return None, error_msg


def atualizar_lista_audios():
    """Atualiza a lista de áudios disponíveis"""
    audios = listar_audios_referencia()
    if not audios:
        return gr.Dropdown(choices=["Nenhum áudio encontrado"], value=None)
    return gr.Dropdown(choices=audios, value=audios[0] if audios else None)


# ═══════════════════════════════════════════════════════════
# FUNÇÕES DE TRANSCRIÇÃO (FASE 3)
# ═══════════════════════════════════════════════════════════

def processar_transcricao(
    audio_path,
    modelo_whisper,
    idioma,
    usar_cache,
    progress=gr.Progress()
):
    """
    Processa transcrição de áudio com Whisper.

    Returns:
        Tuple: (texto_transcrito, status_message)
    """
    try:
        if not audio_path:
            return "", "❌ Por favor, selecione ou faça upload de um áudio"

        progress(0.1, desc="Carregando modelo Whisper...")

        # Verificar cache primeiro (se habilitado)
        if usar_cache:
            cache_result = transcription.buscar_transcricao_cache(audio_path, modelo_whisper, idioma)
            if cache_result:
                progress(1.0, desc="Transcrição carregada do cache!")
                stats = cache_result.get("stats", {})
                status = f"""
✅ **Transcrição carregada do cache!**

📁 **Arquivo:** `{Path(audio_path).name}`
🤖 **Modelo:** {modelo_whisper}
🌍 **Idioma detectado:** {stats.get('language', 'N/A')}
📝 **Caracteres:** {len(cache_result['texto'])}
📊 **Palavras:** {len(cache_result['texto'].split())}
⚡ **Cache:** Sim (economia de tempo!)
"""
                return cache_result["texto"], status

        progress(0.3, desc="Transcrevendo áudio...")

        # Transcrever com Whisper
        resultado = transcription.transcrever_audio(
            audio_path=audio_path,
            modelo=modelo_whisper,
            idioma=idioma if idioma != "auto" else None
        )

        if not resultado or not resultado.get("sucesso"):
            erro = resultado.get("erro", "Erro desconhecido") if resultado else "Falha na transcrição"
            return "", f"❌ **Erro:** {erro}"

        texto = resultado["texto"]
        stats = resultado.get("stats", {})

        # Salvar no cache (se habilitado)
        if usar_cache:
            transcription.salvar_transcricao_cache(audio_path, modelo_whisper, idioma, resultado)

        progress(1.0, desc="Concluído!")

        status = f"""
✅ **Transcrição concluída com sucesso!**

📁 **Arquivo:** `{Path(audio_path).name}`
🤖 **Modelo:** {modelo_whisper}
🌍 **Idioma detectado:** {stats.get('language', 'N/A')}
📝 **Caracteres:** {len(texto)}
📊 **Palavras:** {len(texto.split())}
⚡ **Cache:** {"Sim" if usar_cache else "Não"}

💡 **Dica:** Você pode editar o texto abaixo antes de usar as opções do Gemini.
"""

        return texto, status

    except Exception as e:
        print(f"Erro na transcrição: {e}")
        import traceback
        traceback.print_exc()
        return "", f"❌ **Erro:** {str(e)}"


def processar_revisao_gemini(texto_original, progress=gr.Progress()):
    """
    Revisa e corrige texto usando Gemini (1 requisição).

    Returns:
        Tuple: (texto_revisado, status_message)
    """
    try:
        if not texto_original or not texto_original.strip():
            return "", "❌ Por favor, transcreva um áudio primeiro"

        progress(0.2, desc="Revisando com Gemini...")

        resultado = transcription.revisar_transcricao_gemini(texto_original)

        if not resultado or not resultado.get("sucesso"):
            erro = resultado.get("erro", "Erro desconhecido") if resultado else "Falha na revisão"
            return texto_original, f"❌ **Erro na revisão:** {erro}\n\n⚠️ Texto original mantido."

        texto_revisado = resultado["texto_revisado"]
        stats = resultado.get("stats", {})

        progress(1.0, desc="Revisão concluída!")

        # Calcular mudanças
        chars_orig = len(texto_original)
        chars_revisado = len(texto_revisado)
        diferenca = chars_revisado - chars_orig

        status = f"""
✅ **Revisão Gemini concluída!**

🤖 **Modelo usado:** {stats.get('modelo_usado', 'N/A')}
📝 **Caracteres originais:** {chars_orig}
📝 **Caracteres revisados:** {chars_revisado}
📊 **Diferença:** {diferenca:+d} caracteres
⚡ **Quota consumida:** 1 requisição

💡 **O que foi feito:**
- Correção de erros de transcrição
- Ajuste de pontuação
- Normalização de texto
- Expansão de abreviações (quando necessário)
"""

        return texto_revisado, status

    except Exception as e:
        print(f"Erro na revisão: {e}")
        import traceback
        traceback.print_exc()
        return texto_original, f"❌ **Erro:** {str(e)}\n\n⚠️ Texto original mantido."


def processar_traducao_gemini(texto_fonte, idioma_destino, progress=gr.Progress()):
    """
    Traduz texto usando Gemini (1 requisição).

    Returns:
        Tuple: (texto_traduzido, status_message)
    """
    try:
        if not texto_fonte or not texto_fonte.strip():
            return "", "❌ Por favor, insira um texto para traduzir"

        if not idioma_destino or idioma_destino == "Selecione":
            return "", "❌ Por favor, selecione o idioma de destino"

        progress(0.2, desc=f"Traduzindo para {idioma_destino}...")

        resultado = transcription.traduzir_texto_gemini(texto_fonte, idioma_destino)

        if not resultado or not resultado.get("sucesso"):
            erro = resultado.get("erro", "Erro desconhecido") if resultado else "Falha na tradução"
            return "", f"❌ **Erro na tradução:** {erro}"

        texto_traduzido = resultado["texto_traduzido"]
        stats = resultado.get("stats", {})

        progress(1.0, desc="Tradução concluída!")

        status = f"""
✅ **Tradução Gemini concluída!**

🌍 **Idioma destino:** {idioma_destino}
🤖 **Modelo usado:** {stats.get('modelo_usado', 'N/A')}
📝 **Caracteres originais:** {len(texto_fonte)}
📝 **Caracteres traduzidos:** {len(texto_traduzido)}
⚡ **Quota consumida:** 1 requisição

💡 **Tradução profissional** mantendo contexto e naturalidade.
"""

        return texto_traduzido, status

    except Exception as e:
        print(f"Erro na tradução: {e}")
        import traceback
        traceback.print_exc()
        return "", f"❌ **Erro:** {str(e)}"


# ═══════════════════════════════════════════════════════════
# INTERFACE GRADIO (FASE 3 - COM ABAS)
# ═══════════════════════════════════════════════════════════

# Criar interface
with gr.Blocks(title="Clonagem de Voz - XTTS v2") as app:

    # Cabeçalho
    gr.HTML("""
        <div style="text-align: center; padding: 20px;">
            <h1>🎙️ Sistema de Clonagem de Voz</h1>
            <p style="font-size: 1.1em; color: #666;">
                Powered by XTTS v2 + Google Gemini AI + Whisper
            </p>
            <p style="color: #999;">
                Clone qualquer voz e gere narrações profissionais em português
            </p>
        </div>
    """)

    # ═══════════════════════════════════════════════════════════
    # ESTRUTURA DE ABAS
    # ═══════════════════════════════════════════════════════════
    with gr.Tabs():

        # ═══════════════════════════════════════════════════════════
        # ABA 1: GERAR ÁUDIO (CLONAGEM DE VOZ)
        # ═══════════════════════════════════════════════════════════
        with gr.Tab("🎵 Gerar Áudio"):
            with gr.Row():
                # Coluna esquerda - Inputs
                with gr.Column(scale=1):
                    gr.Markdown("### 📤 Entrada")

                    # Seletor de áudio existente OU upload
                    with gr.Tabs():
                        with gr.Tab("📂 Áudios Salvos"):
                            audio_dropdown = gr.Dropdown(
                                choices=listar_audios_referencia(),
                                label="Selecione um áudio de referência",
                                info="Áudios da pasta audio_input/",
                                interactive=True
                            )
                            btn_atualizar = gr.Button("🔄 Atualizar lista", size="sm")

                        with gr.Tab("⬆️ Upload"):
                            audio_upload = gr.Audio(
                                label="Fazer upload de áudio",
                                type="filepath",
                                sources=["upload", "microphone"]
                            )

                    # Campo de texto
                    texto_input = gr.Textbox(
                        label="📝 Texto para narração",
                        placeholder="Digite ou cole o texto que deseja narrar...\n\nExemplo: A inteligência artificial está transformando o mundo.",
                        lines=8,
                        max_lines=15,
                        info="O texto será adaptado automaticamente para melhor pronúncia"
                    )

                    # Contador de caracteres
                    char_count = gr.Markdown("**Caracteres:** 0")

                    # Configurações
                    gr.Markdown("### ⚙️ Configurações")

                    # Label de idioma detectado automaticamente
                    idioma_detectado_label = gr.Markdown(
                        "🔍 **Idioma detectado:** (digite pelo menos 10 caracteres)",
                        visible=True
                    )

                    # Callback para atualizar contador de caracteres E detecção de idioma
                    def atualizar_info_texto(texto):
                        """Atualiza contador de caracteres e detecção de idioma"""
                        char_info = f"**Caracteres:** {len(texto) if texto else 0}"
                        idioma_info = atualizar_deteccao_idioma(texto)
                        return char_info, idioma_info

                    texto_input.change(
                        atualizar_info_texto,
                        inputs=[texto_input],
                        outputs=[char_count, idioma_detectado_label]
                    )

                    # Checkbox para habilitar tradução
                    traduzir_checkbox = gr.Checkbox(
                        label="🔄 Traduzir texto para outro idioma",
                        value=False,
                        info="Ative para traduzir o texto antes de gerar o áudio (1 req Gemini)"
                    )

                    # Seletor de idioma do áudio de saída
                    idioma_audio_dropdown = gr.Dropdown(
                        choices=list(IDIOMAS_AUDIO.keys()),
                        value="Português (Original)",
                        label="🌍 Idioma do Áudio de Saída",
                        info="Define o idioma que o XTTS usará para pronunciar o texto",
                        interactive=False  # Começa desabilitado (checkbox desmarcado)
                    )

                    # Callback para habilitar/desabilitar dropdown quando checkbox muda
                    traduzir_checkbox.change(
                        fn=lambda checked: gr.Dropdown(interactive=checked),
                        inputs=[traduzir_checkbox],
                        outputs=[idioma_audio_dropdown]
                    )

                    estilo_dropdown = gr.Dropdown(
                        choices=list(ESTILOS.keys()),
                        value="neutro",
                        label="🎨 Estilo de Narração",
                        info="Escolha o tom e ritmo da narração"
                    )

                    # Descrição do estilo
                    estilo_descricao = gr.Markdown(
                        ESTILOS["neutro"].descricao
                    )

                    estilo_dropdown.change(
                        lambda e: ESTILOS[e].descricao if e in ESTILOS else "",
                        inputs=[estilo_dropdown],
                        outputs=[estilo_descricao]
                    )

                    usar_gemini = gr.Checkbox(
                        label="🤖 Usar adaptação Gemini AI",
                        value=True,
                        info="Adapta o texto para melhor leitura por TTS (recomendado)"
                    )

                    # Botão de gerar
                    btn_gerar = gr.Button(
                        "🎵 Gerar Áudio",
                        variant="primary",
                        size="lg"
                    )

                # Coluna direita - Outputs
                with gr.Column(scale=1):
                    gr.Markdown("### 🎧 Resultado")

                    status_output = gr.Markdown(
                        """
                        <div style="padding: 20px; text-align: center; color: #999;">
                            <p>Configure os parâmetros à esquerda e clique em <strong>Gerar Áudio</strong></p>
                            <p>O processo pode levar alguns minutos...</p>
                        </div>
                        """
                    )

                    audio_output = gr.Audio(
                        label="Áudio Gerado (Original - Velocidade Normal)",
                        type="filepath",
                        elem_id="audio-output",
                        interactive=False
                    )

                    # Controle de velocidade
                    gr.Markdown("---")
                    gr.Markdown("### ⚡ Ajustar Velocidade")

                    velocidade_slider = gr.Slider(
                        minimum=0.5,
                        maximum=2.0,
                        value=1.0,
                        step=0.1,
                        label="Velocidade da Voz",
                        info="0.5x = muito lento | 1.0x = normal | 2.0x = muito rápido"
                    )

                    velocidade_info = gr.Markdown(
                        "**Velocidade atual:** 1.0x (Normal)"
                    )

                    velocidade_slider.change(
                        lambda v: f"**Velocidade atual:** {v}x " +
                                 ("(Muito lento)" if v <= 0.6 else
                                  "(Lento)" if v < 0.9 else
                                  "(Normal)" if v == 1.0 else
                                  "(Rápido)" if v < 1.5 else
                                  "(Muito rápido)"),
                        inputs=[velocidade_slider],
                        outputs=[velocidade_info]
                    )

                    btn_aplicar_velocidade = gr.Button(
                        "🎚️ Aplicar Velocidade e Preview",
                        variant="secondary",
                        size="sm"
                    )

                    audio_output_velocidade = gr.Audio(
                        label="Preview com Velocidade Ajustada",
                        type="filepath",
                        elem_id="audio-output-velocidade",
                        interactive=False,
                        visible=False
                    )

            # Exemplos
            gr.Markdown("---")
            gr.Markdown("### 💡 Exemplos de Textos")

            gr.Examples(
                examples=[
                    ["A Grande Muralha da China serpenteia por montanhas e desertos como um dragão de pedra, construída ao longo de mais de dois mil anos.", "documentario"],
                    ["Nas profundezas da floresta amazônica, milhares de espécies ainda desconhecidas aguardam para serem descobertas.", "documentario"],
                    ["Era uma vez, em um reino muito distante, um coelhinho chamado Pom Pom que adorava aventuras.", "infantil"],
                    ["Você é mais forte do que imagina! Acredite no seu potencial e conquiste seus sonhos!", "motivacional"],
                    ["O protocolo TCP/IP opera na camada de transporte, garantindo a entrega confiável de pacotes de dados.", "tecnico"],
                ],
                inputs=[texto_input, estilo_dropdown],
                label="Clique em um exemplo para carregar"
            )

        # ═══════════════════════════════════════════════════════════
        # ABA 2: TRANSCREVER (NOVO - FASE 3)
        # ═══════════════════════════════════════════════════════════
        with gr.Tab("🎤 Transcrever"):
            with gr.Row():
                # Coluna esquerda - Inputs
                with gr.Column(scale=1):
                    gr.Markdown("### 📤 Entrada de Áudio")

                    # Upload de áudio para transcrição
                    audio_transcricao = gr.Audio(
                        label="Áudio para transcrever",
                        type="filepath",
                        sources=["upload", "microphone"]
                    )

                    gr.Markdown("### ⚙️ Configurações Whisper")

                    # Modelo Whisper
                    modelo_whisper = gr.Dropdown(
                        choices=["tiny", "base", "small", "medium", "large"],
                        value="base",
                        label="🤖 Modelo Whisper",
                        info="tiny (39MB) | base (74MB) | small (244MB) | medium (769MB) | large (1.5GB)"
                    )

                    # Idioma
                    idioma_whisper = gr.Dropdown(
                        choices=["auto", "pt", "en", "es", "fr", "de", "it"],
                        value="auto",
                        label="🌍 Idioma do Áudio",
                        info="auto = detecção automática"
                    )

                    # Cache
                    usar_cache_transcricao = gr.Checkbox(
                        label="⚡ Usar cache de transcrições",
                        value=True,
                        info="Evita reprocessar o mesmo áudio (economiza tempo)"
                    )

                    # Botão de transcrever
                    btn_transcrever = gr.Button(
                        "🎤 Transcrever Áudio",
                        variant="primary",
                        size="lg"
                    )

                    gr.Markdown("---")
                    gr.Markdown("""
                    **ℹ️ Sobre Whisper:**
                    - ✅ **100% local** (0 quota Gemini)
                    - ✅ Suporta 99+ idiomas
                    - ✅ Modelos maiores = maior precisão
                    - ✅ Cache acelera reprocessamento
                    """)

                # Coluna direita - Outputs
                with gr.Column(scale=1):
                    gr.Markdown("### 📝 Transcrição")

                    status_transcricao = gr.Markdown(
                        """
                        <div style="padding: 20px; text-align: center; color: #999;">
                            <p>Faça upload de um áudio e clique em <strong>Transcrever Áudio</strong></p>
                            <p>A transcrição aparecerá aqui e poderá ser editada</p>
                        </div>
                        """
                    )

                    # Texto transcrito (editável)
                    texto_transcrito = gr.Textbox(
                        label="Texto Transcrito (editável)",
                        placeholder="A transcrição aparecerá aqui...",
                        lines=10,
                        max_lines=20,
                        interactive=True,
                        info="Você pode editar o texto antes de usar as opções abaixo"
                    )

                    # Contador de caracteres
                    char_count_transcricao = gr.Markdown("**Caracteres:** 0")

                    texto_transcrito.change(
                        lambda t: f"**Caracteres:** {len(t) if t else 0}",
                        inputs=[texto_transcrito],
                        outputs=[char_count_transcricao]
                    )

            # ═══════════════════════════════════════════════════════════
            # RECURSOS OPCIONAIS GEMINI (ACORDEÕES COLAPSADOS)
            # ═══════════════════════════════════════════════════════════
            gr.Markdown("---")
            gr.Markdown("### 🤖 Recursos Opcionais com Gemini AI")
            gr.Markdown("⚠️ **Atenção:** Cada recurso abaixo consome 1 requisição da quota Gemini")

            with gr.Row():
                # Acordeão 1: Revisão Gemini
                with gr.Column(scale=1):
                    with gr.Accordion("✨ Revisar e Corrigir Texto (1 req)", open=False):
                        gr.Markdown("""
                        **O que faz:**
                        - Corrige erros de transcrição
                        - Ajusta pontuação e gramática
                        - Normaliza texto para leitura fluida
                        - Expande abreviações quando necessário

                        **Quota:** 1 requisição Gemini
                        """)

                        btn_revisar = gr.Button(
                            "✨ Revisar Texto com Gemini",
                            variant="secondary",
                            size="sm"
                        )

                        status_revisao = gr.Markdown("")

                        texto_revisado = gr.Textbox(
                            label="Texto Revisado",
                            lines=8,
                            interactive=True,
                            info="Resultado da revisão Gemini"
                        )

                # Acordeão 2: Tradução Gemini
                with gr.Column(scale=1):
                    with gr.Accordion("🌍 Traduzir Texto (1 req)", open=False):
                        gr.Markdown("""
                        **O que faz:**
                        - Tradução profissional mantendo contexto
                        - Preserva naturalidade e tom
                        - Suporta 100+ idiomas

                        **Quota:** 1 requisição Gemini
                        """)

                        idioma_traducao = gr.Dropdown(
                            choices=["Selecione", "Inglês", "Espanhol", "Francês", "Alemão", "Italiano", "Japonês", "Chinês", "Russo"],
                            value="Selecione",
                            label="🌍 Idioma de destino",
                            info="Escolha o idioma para tradução"
                        )

                        btn_traduzir = gr.Button(
                            "🌍 Traduzir com Gemini",
                            variant="secondary",
                            size="sm"
                        )

                        status_traducao = gr.Markdown("")

                        texto_traduzido = gr.Textbox(
                            label="Texto Traduzido",
                            lines=8,
                            interactive=True,
                            info="Resultado da tradução Gemini"
                        )

            # Exemplos de transcrição
            gr.Markdown("---")
            gr.Markdown("### 💡 Casos de Uso")
            gr.Markdown("""
            **Transcrição é útil para:**
            - 📹 Transcrever vídeos do YouTube
            - 🎙️ Converter podcasts em texto
            - 📞 Transcrever reuniões e entrevistas
            - 🎬 Criar legendas para vídeos
            - 📚 Converter audiolivros em e-books
            - 🌍 Traduzir conteúdo falado para outros idiomas
            """)

    # Info adicional
    gr.Markdown("---")
    with gr.Accordion("ℹ️ Informações do Sistema", open=False):
        gr.Markdown("""
        **Tecnologias utilizadas:**
        - 🎙️ **XTTS v2**: Modelo de clonagem de voz de última geração
        - 🤖 **Google Gemini**: Adaptação inteligente de texto para TTS
        - 🎤 **OpenAI Whisper**: Transcrição de áudio em 99+ idiomas
        - 🎨 **17 Estilos**: Neutro, documentário, dramático, infantil, motivacional e mais
        - 🚀 **GPU**: Aceleração CUDA para geração rápida

        **Recursos:**
        - ✅ Clonagem de voz com apenas ~6 segundos de áudio
        - ✅ Transcrição local com Whisper (0 quota Gemini)
        - ✅ Revisão e tradução opcional com Gemini
        - ✅ Adaptação automática de texto para melhor pronúncia
        - ✅ Múltiplos estilos narrativos
        - ✅ Processamento em GPU
        - ✅ Rotação automática de 7 chaves Gemini (10.500 req/dia)
        - ✅ Cache inteligente de transcrições

        **Formatos suportados:**
        - Entrada: WAV, MP3, M4A, FLAC, OGG
        - Saída: WAV (alta qualidade)

        **Quota Gemini:**
        - 7 chaves × 1.500 req/dia = **10.500 requisições/dia**
        - Transcrição Whisper: **0 quota** (100% local)
        - Revisão Gemini: **1 req** por texto
        - Tradução Gemini: **1 req** por idioma
        """)

    # ═══════════════════════════════════════════════════════════
    # EVENTOS - ABA GERAR ÁUDIO
    # ═══════════════════════════════════════════════════════════
    btn_atualizar.click(
        fn=atualizar_lista_audios,
        outputs=[audio_dropdown]
    )

    # Simplificar: usar o áudio que estiver disponível
    btn_gerar.click(
        fn=lambda d, u, t, e, i, trad, g: clonar_voz(
            u if u else d,
            t, e, i, trad, g
        ),
        inputs=[audio_dropdown, audio_upload, texto_input, estilo_dropdown, idioma_audio_dropdown, traduzir_checkbox, usar_gemini],
        outputs=[audio_output, status_output]
    )

    # Evento para aplicar velocidade
    def aplicar_velocidade_preview(audio_path, velocidade):
        """Aplica velocidade e retorna preview"""
        if not audio_path:
            return None, gr.Audio(visible=False)

        if velocidade == 1.0:
            return audio_path, gr.Audio(visible=False)

        # Ajustar velocidade
        audio_ajustado = ajustar_velocidade_audio(audio_path, velocidade)

        return audio_ajustado, gr.Audio(visible=True)

    btn_aplicar_velocidade.click(
        fn=aplicar_velocidade_preview,
        inputs=[audio_output, velocidade_slider],
        outputs=[audio_output_velocidade, audio_output_velocidade]
    )

    # ═══════════════════════════════════════════════════════════
    # EVENTOS - ABA TRANSCREVER
    # ═══════════════════════════════════════════════════════════

    # Evento: Transcrever áudio
    btn_transcrever.click(
        fn=processar_transcricao,
        inputs=[audio_transcricao, modelo_whisper, idioma_whisper, usar_cache_transcricao],
        outputs=[texto_transcrito, status_transcricao]
    )

    # Evento: Revisar com Gemini
    btn_revisar.click(
        fn=processar_revisao_gemini,
        inputs=[texto_transcrito],
        outputs=[texto_revisado, status_revisao]
    )

    # Evento: Traduzir com Gemini
    btn_traduzir.click(
        fn=processar_traducao_gemini,
        inputs=[texto_transcrito, idioma_traducao],
        outputs=[texto_traduzido, status_traducao]
    )


# Iniciar aplicação
if __name__ == "__main__":
    print("🎙️ Iniciando Sistema de Clonagem de Voz...")
    print("📡 Abrindo interface web...")

    app.launch(
        server_name="127.0.0.1",
        server_port=7860,
        share=False,
        inbrowser=True,
        show_error=True,
        # FASE 2: Theme e CSS movidos para launch() (Gradio 6.0+)
        theme=gr.themes.Soft(
            primary_hue="blue",
            secondary_hue="cyan",
        ),
        css="""
        .gradio-container {
            max-width: 1200px !important;
        }
        #audio-output {
            min-height: 100px;
        }
        """
    )
