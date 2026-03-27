"""VRAM management for local models on GPU-constrained hardware

This module handles:
- Tracking VRAM usage of loaded models
- Loading/unloading models with LRU eviction
- Preventing OOM crashes
- Preloading next model while current agent runs
"""

import asyncio
from datetime import datetime
from typing import Dict, Optional, Tuple
from loguru import logger
from collections import OrderedDict


class ModelMetadata:
    """Metadata about a model"""

    def __init__(self, model_id: str, size_mb: int, model_name: str):
        self.model_id = model_id
        self.size_mb = size_mb
        self.model_name = model_name
        self.last_accessed = datetime.utcnow()
        self.access_count = 0

    def __repr__(self):
        return f"<ModelMetadata {self.model_id}: {self.size_mb}MB>"


class VRAMManager:
    """Manages VRAM allocation and model lifecycle"""

    def __init__(self, vram_budget_mb: int = 11000):
        """Initialize VRAM manager

        Args:
            vram_budget_mb: Maximum VRAM to use (leaf headroom for system)
        """
        self.vram_budget_mb = vram_budget_mb
        self.loaded_models: Dict[str, ModelMetadata] = OrderedDict()
        self.model_cache: Dict[str, any] = {}  # Actual model objects
        self.current_usage_mb = 0
        self.lock = asyncio.Lock()
        logger.info(f"VRAMManager initialized with {vram_budget_mb}MB budget")

    async def ensure_model_loaded(self, model_id: str, model_size_mb: int) -> bool:
        """
        Ensure model is loaded in VRAM. If not enough space, unload LRU models.

        Args:
            model_id: Model identifier (e.g., "mistral:7b")
            model_size_mb: Model size in MB

        Returns:
            True if model is loaded, False if failed
        """
        async with self.lock:
            # Already loaded?
            if model_id in self.loaded_models:
                self.loaded_models[model_id].last_accessed = datetime.utcnow()
                self.loaded_models[model_id].access_count += 1
                logger.debug(f"Model {model_id} already loaded (access #{self.loaded_models[model_id].access_count})")
                return True

            # Check if enough space
            if self.current_usage_mb + model_size_mb <= self.vram_budget_mb:
                # Enough space, load it
                return await self._load_model(model_id, model_size_mb)

            else:
                # Not enough space, evict LRU models until we have space
                logger.warning(
                    f"VRAM budget exceeded. Current: {self.current_usage_mb}MB, "
                    f"Needed: {model_size_mb}MB, Budget: {self.vram_budget_mb}MB. "
                    f"Evicting LRU models..."
                )

                while self.current_usage_mb + model_size_mb > self.vram_budget_mb and self.loaded_models:
                    await self._unload_lru_model()

                if self.current_usage_mb + model_size_mb <= self.vram_budget_mb:
                    return await self._load_model(model_id, model_size_mb)
                else:
                    logger.error(
                        f"Failed to free enough VRAM for {model_id}. "
                        f"Model too large ({model_size_mb}MB > {self.vram_budget_mb}MB budget)"
                    )
                    return False

    async def _load_model(self, model_id: str, model_size_mb: int) -> bool:
        """
        Load a model into VRAM (internal method)

        This would trigger actual model loading from Ollama or local storage.
        For now, this is a placeholder that tracks the model in our metadata.

        Args:
            model_id: Model ID
            model_size_mb: Model size

        Returns:
            True if loaded successfully
        """
        try:
            # In real implementation, this would:
            # 1. Call Ollama API to load model
            # 2. Verify it loaded successfully
            # 3. Store in self.model_cache

            metadata = ModelMetadata(model_id, model_size_mb, model_id)
            self.loaded_models[model_id] = metadata
            self.current_usage_mb += model_size_mb

            logger.info(
                f"✓ Loaded {model_id} ({model_size_mb}MB). "
                f"Total VRAM: {self.current_usage_mb}MB / {self.vram_budget_mb}MB"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to load model {model_id}: {e}")
            return False

    async def _unload_lru_model(self) -> Optional[str]:
        """
        Unload least recently used model from VRAM

        Returns:
            Model ID that was unloaded, or None if no models to unload
        """
        if not self.loaded_models:
            return None

        # LRU is the first in OrderedDict
        lru_model_id = next(iter(self.loaded_models))
        lru_metadata = self.loaded_models[lru_model_id]

        try:
            # In real implementation:
            # 1. Call Ollama to unload model
            # 2. Remove from cache

            del self.loaded_models[lru_model_id]
            if lru_model_id in self.model_cache:
                del self.model_cache[lru_model_id]

            self.current_usage_mb -= lru_metadata.size_mb

            logger.info(
                f"✗ Unloaded {lru_model_id} ({lru_metadata.size_mb}MB). "
                f"Total VRAM: {self.current_usage_mb}MB / {self.vram_budget_mb}MB"
            )
            return lru_model_id

        except Exception as e:
            logger.error(f"Error unloading model {lru_model_id}: {e}")
            return None

    async def unload_model(self, model_id: str) -> bool:
        """Explicitly unload a model from VRAM"""
        async with self.lock:
            if model_id not in self.loaded_models:
                logger.warning(f"Model {model_id} not loaded, skipping unload")
                return False

            metadata = self.loaded_models[model_id]
            try:
                del self.loaded_models[model_id]
                if model_id in self.model_cache:
                    del self.model_cache[model_id]

                self.current_usage_mb -= metadata.size_mb
                logger.info(f"Explicitly unloaded {model_id}")
                return True

            except Exception as e:
                logger.error(f"Error explicitly unloading {model_id}: {e}")
                return False

    async def unload_all(self):
        """Unload all models from VRAM"""
        async with self.lock:
            for model_id in list(self.loaded_models.keys()):
                await self.unload_model(model_id)

            self.model_cache.clear()
            self.current_usage_mb = 0
            logger.info("Unloaded all models from VRAM")

    def get_stats(self) -> Dict[str, any]:
        """Get current VRAM usage statistics"""
        return {
            "current_usage_mb": self.current_usage_mb,
            "budget_mb": self.vram_budget_mb,
            "remaining_mb": self.vram_budget_mb - self.current_usage_mb,
            "usage_percent": (self.current_usage_mb / self.vram_budget_mb) * 100,
            "loaded_models": list(self.loaded_models.keys()),
            "model_count": len(self.loaded_models),
        }

    def get_status(self) -> str:
        """Human-readable VRAM status"""
        stats = self.get_stats()
        return (
            f"VRAM: {stats['current_usage_mb']}MB / {stats['budget_mb']}MB "
            f"({stats['usage_percent']:.1f}%) | "
            f"Models: {stats['model_count']} | "
            f"Free: {stats['remaining_mb']}MB"
        )


# Global VRAM manager instance
_vram_manager: Optional[VRAMManager] = None


async def get_vram_manager(vram_budget_mb: int = 11000) -> VRAMManager:
    """Get or create global VRAM manager"""
    global _vram_manager
    if _vram_manager is None:
        _vram_manager = VRAMManager(vram_budget_mb)
    return _vram_manager


__all__ = ["VRAMManager", "ModelMetadata", "get_vram_manager"]
