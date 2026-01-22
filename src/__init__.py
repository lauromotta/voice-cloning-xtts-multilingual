# Sistema de Clonagem de Voz - Backend
# Módulos do sistema

from .audio_cleaner import limpar_audio
from .text_adapter import adaptar_texto_gemini
from .style_presets import ESTILOS, obter_estilo
from .diction_optimizer import otimizar_diccao
from .text_segmenter import segmentar_texto
from .chapter_generator import gerar_capitulos, processar_json_narrativo
from .voice_synthesizer import gerar_audio_xtts, inicializar_xtts
from .audio_postprocessor import pos_processar_audios
from .pipeline import VoiceCloningPipeline

__version__ = "1.0.0"
__all__ = [
    "limpar_audio",
    "adaptar_texto_gemini",
    "ESTILOS",
    "obter_estilo",
    "otimizar_diccao",
    "segmentar_texto",
    "gerar_capitulos",
    "processar_json_narrativo",
    "gerar_audio_xtts",
    "inicializar_xtts",
    "pos_processar_audios",
    "VoiceCloningPipeline",
]
