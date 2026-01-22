"""
Script de configuração do projeto.
Execute: python setup.py
"""

import subprocess
import sys
import os
from pathlib import Path


def criar_diretorios():
    """Cria diretórios necessários."""
    diretorios = [
        "audio_input",
        "output",  # Corrigido: era "audio_output"
        "temp",
        "src",
    ]

    base = Path(__file__).parent

    for d in diretorios:
        dir_path = base / d
        dir_path.mkdir(parents=True, exist_ok=True)
        print(f"✓ Diretório criado: {d}")


def verificar_python():
    """Verifica versão do Python."""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print(f"✗ Python {version.major}.{version.minor} detectado")
        print("  Python 3.10+ é necessário")
        return False
    print(f"✓ Python {version.major}.{version.minor}.{version.micro}")
    return True


def verificar_ffmpeg():
    """Verifica se FFmpeg está instalado."""
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            # Pegar primeira linha da versão
            version_line = result.stdout.split('\n')[0]
            print(f"✓ FFmpeg instalado: {version_line}")
            return True
    except FileNotFoundError:
        pass
    except subprocess.TimeoutExpired:
        print("⚠ FFmpeg timeout (mas provavelmente está instalado)")
        return True

    print("✗ FFmpeg NÃO encontrado")
    print("  Windows: https://ffmpeg.org/download.html")
    print("  Linux: sudo apt install ffmpeg")
    print("  Mac: brew install ffmpeg")
    return False


def instalar_dependencias():
    """Instala dependências do projeto."""
    print("\nInstalando dependências do requirements.txt...")

    # Verificar se está em venv
    venv_path = Path(__file__).parent / ".venv"
    if venv_path.exists():
        print(f"✓ Ambiente virtual detectado: {venv_path}")
    else:
        print("⚠ Ambiente virtual não detectado")
        print("  Recomendado: python -m venv .venv")

    # Verificar se requirements.txt existe
    req_file = Path(__file__).parent / "requirements.txt"
    if not req_file.exists():
        print("✗ requirements.txt não encontrado")
        return False

    # Instalar requirements
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
            check=True,
            capture_output=True
        )
        print("✓ Dependências instaladas com sucesso")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ Erro ao instalar dependências: {e}")
        print(f"  Saída: {e.stderr.decode() if e.stderr else 'N/A'}")
        return False


def verificar_cuda():
    """Verifica se CUDA está disponível."""
    try:
        import torch
        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            print(f"✓ CUDA disponível: {gpu_name}")
            print(f"  Versão CUDA: {torch.version.cuda}")
            return True
        else:
            print("⚠ CUDA não disponível (usando CPU)")
            print("  Para usar GPU, instale PyTorch com CUDA:")
            print("  pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118")
            return False
    except ImportError:
        print("⚠ PyTorch não instalado ainda")
        return False


def verificar_gemini():
    """Verifica configuração das chaves Gemini."""
    # Verificar GEMINI_API_KEYS (plural, formato correto)
    api_keys = os.getenv("GEMINI_API_KEYS", "")
    if api_keys:
        keys_list = [k.strip() for k in api_keys.split(",") if k.strip()]
        print(f"✓ GEMINI_API_KEYS configurada ({len(keys_list)} chaves)")
        return True

    # Verificar GEMINI_API_KEY (singular, fallback)
    api_key = os.getenv("GEMINI_API_KEY", "")
    if api_key:
        print("✓ GEMINI_API_KEY configurada (1 chave)")
        return True

    # Verificar se arquivo .env existe
    env_file = Path(__file__).parent / ".env"
    if env_file.exists():
        print("⚠ Arquivo .env existe, mas chaves Gemini não detectadas")
        print("  Formato correto:")
        print("  GEMINI_API_KEYS=chave1,chave2,chave3")
    else:
        print("⚠ Chaves Gemini não configuradas")
        print("  1. Copie .env.example para .env")
        print("  2. Adicione suas chaves no formato:")
        print("     GEMINI_API_KEYS=chave1,chave2,chave3")
        print("  3. Obtenha chaves em: https://aistudio.google.com/app/apikey")

    return False


def verificar_langdetect():
    """Verifica se langdetect está instalado (detecção de idioma)."""
    try:
        import langdetect
        print("✓ langdetect instalado (detecção automática de idioma)")
        return True
    except ImportError:
        print("⚠ langdetect não instalado")
        return False


def verificar_japones():
    """Verifica suporte para japonês (cutlet)."""
    try:
        import cutlet
        print("✓ Suporte para Japonês instalado (cutlet)")
        return True
    except ImportError:
        print("⚠ Suporte para Japonês não instalado")
        print("  Instale com: pip install cutlet fugashi unidic-lite")
        return False


def main():
    """Executa configuração do projeto."""
    print("═" * 70)
    print("  CONFIGURAÇÃO - SISTEMA DE CLONAGEM DE VOZ MULTI-IDIOMA")
    print("═" * 70)
    print()

    # Verificar Python
    print("📌 Verificando Python...")
    if not verificar_python():
        print("\n✗ Configuração abortada: Python 3.10+ necessário")
        return
    print()

    # Criar diretórios
    print("📁 Criando diretórios necessários...")
    criar_diretorios()
    print()

    # Verificar FFmpeg
    print("🎬 Verificando FFmpeg...")
    verificar_ffmpeg()
    print()

    # Instalar dependências
    print("📦 Instalando dependências...")
    instalar_dependencias()
    print()

    # Verificar bibliotecas específicas
    print("🔍 Verificando bibliotecas adicionais...")
    verificar_langdetect()
    verificar_japones()
    print()

    # Verificar CUDA
    print("🎮 Verificando GPU/CUDA...")
    verificar_cuda()
    print()

    # Verificar Gemini
    print("🤖 Verificando API Gemini...")
    verificar_gemini()
    print()

    print("═" * 70)
    print("  ✓ CONFIGURAÇÃO CONCLUÍDA")
    print("═" * 70)
    print()
    print("📋 Próximos passos:")
    print()
    print("  1. Coloque seu áudio de referência em: audio_input/")
    print("     (Mínimo ~6 segundos de áudio limpo)")
    print()
    print("  2. Inicie o sistema:")
    print("     python app.py")
    print()
    print("  3. Acesse no navegador:")
    print("     http://127.0.0.1:7860")
    print()
    print("  4. Explore os 13 idiomas e 17 estilos de narração!")
    print()
    print("═" * 70)
    print()


if __name__ == "__main__":
    main()
