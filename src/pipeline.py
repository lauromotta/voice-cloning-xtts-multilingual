"""
Módulo de Pipeline Principal
Orquestra todo o fluxo de clonagem de voz e geração de áudio.
"""

import json
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Callable
from datetime import datetime

from .audio_cleaner import limpar_audio, validar_audio_referencia
from .text_adapter import adaptar_texto_gemini, adaptar_capitulo
from .style_presets import obter_estilo, listar_estilos
from .diction_optimizer import otimizar_diccao
from .text_segmenter import segmentar_texto, estimar_duracao_audio
from .chapter_generator import (
    gerar_capitulos,
    processar_json_narrativo,
    processar_dict_narrativo,
    EstruturaCapitulos,
    Capitulo
)
from .voice_synthesizer import (
    gerar_audio_xtts,
    gerar_audios_em_lote,
    inicializar_xtts,
    liberar_modelo,
    verificar_cuda
)
from .audio_postprocessor import (
    pos_processar_audios,
    unir_capitulos,
    analisar_audio,
    criar_marcadores_tempo
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ConfiguracaoPipeline:
    """Configurações do pipeline de clonagem de voz."""

    # Configurações de áudio
    sample_rate: int = 22050
    max_chars_segmento: int = 250
    pausa_entre_segmentos_ms: int = 300
    pausa_entre_capitulos_ms: int = 1000

    # Configurações de processamento
    usar_gemini: bool = True
    otimizar_diccao: bool = True
    gerar_capitulos_auto: bool = True

    # Configurações de saída
    formato_saida: str = "wav"
    normalizar_audio: bool = True
    target_loudness: float = -16.0

    # Configurações de modelo
    usar_gpu: bool = True
    language: str = "pt"


@dataclass
class ResultadoPipeline:
    """Resultado da execução do pipeline."""
    sucesso: bool
    arquivo_saida: Optional[str] = None
    arquivos_intermediarios: list = field(default_factory=list)
    capitulos_processados: int = 0
    segmentos_gerados: int = 0
    duracao_total_segundos: float = 0.0
    erros: list = field(default_factory=list)
    metadados: dict = field(default_factory=dict)


class VoiceCloningPipeline:
    """
    Pipeline completo de clonagem de voz para produção de vídeos longos.

    Fluxo:
    1. Limpeza do áudio de referência
    2. Preparação e adaptação do texto
    3. Geração de estrutura de capítulos
    4. Síntese de voz por segmento
    5. Pós-processamento e união de áudios
    """

    def __init__(
        self,
        config: ConfiguracaoPipeline = None,
        output_dir: str = "output",
        temp_dir: str = "temp",
        gemini_api_key: str = None,
    ):
        """
        Inicializa o pipeline.

        Args:
            config: Configurações do pipeline
            output_dir: Diretório de saída
            temp_dir: Diretório temporário
            gemini_api_key: Chave da API Gemini
        """
        self.config = config or ConfiguracaoPipeline()
        self.output_dir = Path(output_dir)
        self.temp_dir = Path(temp_dir)
        self.gemini_api_key = gemini_api_key

        # Criar diretórios
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

        # Callback de progresso
        self._progress_callback: Optional[Callable] = None

        logger.info("Pipeline de clonagem de voz inicializado")

    def set_progress_callback(self, callback: Callable[[str, int, int], None]):
        """
        Define callback para acompanhamento de progresso.

        Args:
            callback: Função que recebe (etapa, atual, total)
        """
        self._progress_callback = callback

    def _report_progress(self, etapa: str, atual: int = 0, total: int = 0):
        """Reporta progresso via callback."""
        logger.info(f"[{etapa}] {atual}/{total}" if total > 0 else f"[{etapa}]")
        if self._progress_callback:
            self._progress_callback(etapa, atual, total)

    def processar(
        self,
        audio_referencia: str,
        texto: str,
        estilo: str = "documentario",
        titulo_obra: str = "Obra",
        nome_saida: str = None,
    ) -> ResultadoPipeline:
        """
        Processa texto simples com estilo único.

        Args:
            audio_referencia: Caminho do áudio de referência
            texto: Texto para sintetizar
            estilo: Estilo narrativo
            titulo_obra: Título da obra
            nome_saida: Nome do arquivo de saída

        Returns:
            ResultadoPipeline com informações do processamento
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nome_saida = nome_saida or f"audio_{timestamp}"

        resultado = ResultadoPipeline(sucesso=False)
        resultado.metadados["inicio"] = timestamp
        resultado.metadados["estilo"] = estilo

        try:
            # Etapa 1: Validar e limpar áudio de referência
            self._report_progress("Validando áudio de referência")

            validacao = validar_audio_referencia(audio_referencia)
            if not validacao["valido"]:
                resultado.erros.append(f"Áudio inválido: {validacao.get('erro')}")
                return resultado

            audio_limpo = self.temp_dir / "audio_referencia_limpo.wav"
            if not limpar_audio(audio_referencia, str(audio_limpo)):
                resultado.erros.append("Falha ao limpar áudio de referência")
                return resultado

            resultado.arquivos_intermediarios.append(str(audio_limpo))

            # Etapa 2: Preparar texto
            self._report_progress("Preparando texto")

            texto_processado = texto

            # Otimizar dicção
            if self.config.otimizar_diccao:
                texto_processado = otimizar_diccao(texto_processado)

            # Adaptar com Gemini
            if self.config.usar_gemini:
                texto_processado = adaptar_texto_gemini(
                    texto_processado,
                    estilo=estilo,
                    api_key=self.gemini_api_key
                ) or texto_processado

            # Etapa 3: Segmentar texto
            self._report_progress("Segmentando texto")

            segmentos = segmentar_texto(
                texto_processado,
                max_chars=self.config.max_chars_segmento
            )

            estimativa = estimar_duracao_audio(segmentos)
            resultado.metadados["estimativa_duracao"] = estimativa

            # Etapa 4: Inicializar modelo
            self._report_progress("Inicializando modelo XTTS")

            if not inicializar_xtts(use_gpu=self.config.usar_gpu):
                resultado.erros.append("Falha ao inicializar XTTS")
                return resultado

            # Etapa 5: Gerar áudios
            self._report_progress("Gerando áudios", 0, len(segmentos))

            segmentos_dir = self.temp_dir / f"segmentos_{timestamp}"
            segmentos_dir.mkdir(parents=True, exist_ok=True)

            def callback_sintese(idx, total, status):
                self._report_progress("Gerando áudios", idx + 1, total)

            audios_gerados = gerar_audios_em_lote(
                segmentos=segmentos,
                speaker_wav=str(audio_limpo),
                output_dir=str(segmentos_dir),
                prefixo="seg",
                language=self.config.language,
                callback=callback_sintese
            )

            resultado.segmentos_gerados = len(audios_gerados)
            resultado.arquivos_intermediarios.extend(audios_gerados)

            if not audios_gerados:
                resultado.erros.append("Nenhum áudio foi gerado")
                return resultado

            # Etapa 6: Pós-processamento
            self._report_progress("Finalizando áudio")

            arquivo_final = self.output_dir / f"{nome_saida}.{self.config.formato_saida}"

            if not pos_processar_audios(
                lista_de_audios=audios_gerados,
                saida_final=str(arquivo_final),
                pausa_entre_segmentos_ms=self.config.pausa_entre_segmentos_ms,
                normalizar=self.config.normalizar_audio,
                target_loudness=self.config.target_loudness,
                formato_saida=self.config.formato_saida
            ):
                resultado.erros.append("Falha no pós-processamento")
                return resultado

            # Analisar resultado
            info_audio = analisar_audio(str(arquivo_final))
            resultado.duracao_total_segundos = info_audio.get("duracao_segundos", 0)

            resultado.sucesso = True
            resultado.arquivo_saida = str(arquivo_final)
            resultado.metadados["info_audio"] = info_audio

            self._report_progress("Concluído")
            logger.info(f"Áudio final gerado: {arquivo_final}")

            return resultado

        except Exception as e:
            logger.error(f"Erro no pipeline: {e}")
            resultado.erros.append(str(e))
            return resultado

    def processar_capitulos(
        self,
        audio_referencia: str,
        estrutura: EstruturaCapitulos,
        nome_saida: str = None,
    ) -> ResultadoPipeline:
        """
        Processa estrutura de capítulos com estilos diferentes.

        Args:
            audio_referencia: Caminho do áudio de referência
            estrutura: Estrutura de capítulos
            nome_saida: Nome do arquivo de saída

        Returns:
            ResultadoPipeline
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nome_saida = nome_saida or f"obra_{timestamp}"

        resultado = ResultadoPipeline(sucesso=False)
        resultado.metadados["inicio"] = timestamp
        resultado.metadados["titulo_obra"] = estrutura.titulo_obra

        try:
            # Etapa 1: Validar e limpar áudio
            self._report_progress("Validando áudio de referência")

            audio_limpo = self.temp_dir / "audio_referencia_limpo.wav"
            if not limpar_audio(audio_referencia, str(audio_limpo)):
                resultado.erros.append("Falha ao limpar áudio")
                return resultado

            # Etapa 2: Inicializar modelo
            self._report_progress("Inicializando modelo XTTS")

            if not inicializar_xtts(use_gpu=self.config.usar_gpu):
                resultado.erros.append("Falha ao inicializar XTTS")
                return resultado

            # Etapa 3: Processar cada capítulo
            total_capitulos = len(estrutura.capitulos)
            diretorios_capitulos = []
            titulos_capitulos = []

            for i, capitulo in enumerate(estrutura.capitulos):
                self._report_progress(
                    f"Processando capítulo: {capitulo.titulo}",
                    i + 1,
                    total_capitulos
                )

                resultado_cap = self._processar_capitulo(
                    capitulo=capitulo,
                    audio_referencia=str(audio_limpo),
                    base_dir=self.temp_dir / f"capitulos_{timestamp}",
                )

                if resultado_cap["sucesso"]:
                    diretorios_capitulos.append(resultado_cap["diretorio"])
                    titulos_capitulos.append(capitulo.titulo)
                    resultado.capitulos_processados += 1
                    resultado.segmentos_gerados += resultado_cap["segmentos_gerados"]
                else:
                    resultado.erros.append(
                        f"Falha no capítulo {i}: {resultado_cap.get('erro')}"
                    )

            if not diretorios_capitulos:
                resultado.erros.append("Nenhum capítulo foi processado")
                return resultado

            # Etapa 4: Unir capítulos
            self._report_progress("Unindo capítulos")

            arquivo_final = self.output_dir / f"{nome_saida}.{self.config.formato_saida}"

            if not unir_capitulos(
                lista_diretorios_capitulos=diretorios_capitulos,
                saida_final=str(arquivo_final),
                pausa_entre_capitulos_ms=self.config.pausa_entre_capitulos_ms
            ):
                resultado.erros.append("Falha ao unir capítulos")
                return resultado

            # Criar marcadores
            marcadores = criar_marcadores_tempo(
                [str(Path(d) / "audio_capitulo.wav") for d in diretorios_capitulos],
                titulos_capitulos
            )
            resultado.metadados["marcadores"] = marcadores

            # Analisar resultado
            info_audio = analisar_audio(str(arquivo_final))
            resultado.duracao_total_segundos = info_audio.get("duracao_segundos", 0)

            resultado.sucesso = True
            resultado.arquivo_saida = str(arquivo_final)
            resultado.metadados["info_audio"] = info_audio

            self._report_progress("Concluído")
            return resultado

        except Exception as e:
            logger.error(f"Erro no pipeline: {e}")
            resultado.erros.append(str(e))
            return resultado

    def _processar_capitulo(
        self,
        capitulo: Capitulo,
        audio_referencia: str,
        base_dir: Path,
    ) -> dict:
        """Processa um único capítulo."""
        capitulo_dir = base_dir / f"cap_{capitulo.indice:02d}_{capitulo.titulo[:20]}"
        capitulo_dir.mkdir(parents=True, exist_ok=True)

        # Preparar texto
        texto = capitulo.texto

        if self.config.otimizar_diccao:
            texto = otimizar_diccao(texto)

        if self.config.usar_gemini:
            texto = adaptar_texto_gemini(
                texto,
                estilo=capitulo.estilo,
                api_key=self.gemini_api_key
            ) or texto

        # Segmentar
        segmentos = segmentar_texto(texto, max_chars=self.config.max_chars_segmento)

        # Gerar áudios
        audios = gerar_audios_em_lote(
            segmentos=segmentos,
            speaker_wav=audio_referencia,
            output_dir=str(capitulo_dir),
            prefixo="seg",
            language=self.config.language
        )

        if not audios:
            return {"sucesso": False, "erro": "Nenhum áudio gerado"}

        # Unir segmentos do capítulo
        audio_capitulo = capitulo_dir / "audio_capitulo.wav"
        pos_processar_audios(
            lista_de_audios=audios,
            saida_final=str(audio_capitulo),
            pausa_entre_segmentos_ms=self.config.pausa_entre_segmentos_ms
        )

        return {
            "sucesso": True,
            "diretorio": str(capitulo_dir),
            "audio": str(audio_capitulo),
            "segmentos_gerados": len(audios),
        }

    def processar_json(
        self,
        audio_referencia: str,
        json_path: str,
        nome_saida: str = None,
    ) -> ResultadoPipeline:
        """
        Processa arquivo JSON com estrutura de capítulos.

        Args:
            audio_referencia: Caminho do áudio de referência
            json_path: Caminho do arquivo JSON
            nome_saida: Nome do arquivo de saída

        Returns:
            ResultadoPipeline
        """
        estrutura = processar_json_narrativo(json_path)
        return self.processar_capitulos(audio_referencia, estrutura, nome_saida)

    def processar_texto_longo(
        self,
        audio_referencia: str,
        texto: str,
        titulo_obra: str = "Obra",
        nome_saida: str = None,
    ) -> ResultadoPipeline:
        """
        Processa texto longo gerando capítulos automaticamente.

        Args:
            audio_referencia: Caminho do áudio de referência
            texto: Texto completo
            titulo_obra: Título da obra
            nome_saida: Nome do arquivo de saída

        Returns:
            ResultadoPipeline
        """
        estrutura = gerar_capitulos(texto, titulo_obra)
        return self.processar_capitulos(audio_referencia, estrutura, nome_saida)

    def cleanup(self):
        """Limpa recursos e libera memória."""
        liberar_modelo()
        logger.info("Recursos liberados")

    @staticmethod
    def verificar_sistema() -> dict:
        """
        Verifica se o sistema está pronto para execução.

        Returns:
            Dicionário com status do sistema
        """
        status = {
            "pronto": True,
            "verificacoes": {}
        }

        # Verificar CUDA
        gpu_info = verificar_cuda()
        status["verificacoes"]["gpu"] = gpu_info
        if not gpu_info["cuda_disponivel"]:
            status["verificacoes"]["gpu"]["aviso"] = "GPU não disponível, usando CPU"

        # Verificar FFmpeg
        import subprocess
        try:
            result = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                text=True
            )
            status["verificacoes"]["ffmpeg"] = {
                "disponivel": result.returncode == 0,
                "versao": result.stdout.split('\n')[0] if result.returncode == 0 else None
            }
        except Exception:
            status["verificacoes"]["ffmpeg"] = {"disponivel": False}
            status["pronto"] = False

        # Verificar TTS
        try:
            from TTS.api import TTS
            status["verificacoes"]["tts"] = {"disponivel": True}
        except ImportError:
            status["verificacoes"]["tts"] = {"disponivel": False}
            status["pronto"] = False

        # Listar estilos disponíveis
        status["estilos_disponiveis"] = listar_estilos()

        return status
