"""Model management module - VRAM and model lifecycle"""

from src.model_manager.vram_manager import (
    VRAMManager,
    ModelMetadata,
    get_vram_manager,
)

__all__ = [
    "VRAMManager",
    "ModelMetadata",
    "get_vram_manager",
]
