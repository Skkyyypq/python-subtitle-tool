"""
Кэширование результатов VAD, ASR и переводов для ускорения повторной обработки.
"""

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class Cache:
    """Unified cache manager for VAD, ASR, and translation results."""

    def __init__(self, cache_dir: Optional[Path] = None, enabled: bool = True):
        """
        Инициализация кэша.

        Args:
            cache_dir: Директория для хранения кэша. По умолчанию .cache/
            enabled: Включить/выключить кэширование
        """
        self.enabled = enabled
        if not enabled:
            logger.info("Cache disabled")
            return

        self.cache_dir = cache_dir or Path.home() / ".cache" / "auto-subtitles"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        # Поддиректории для разных типов кэша
        self.vad_dir = self.cache_dir / "vad"
        self.asr_dir = self.cache_dir / "asr"
        self.translation_dir = self.cache_dir / "translation"

        for d in [self.vad_dir, self.asr_dir, self.translation_dir]:
            d.mkdir(exist_ok=True)

        logger.info(f"Cache initialized at: {self.cache_dir}")

    def _get_file_hash(self, file_path: Path) -> str:
        """Вычисляет SHA256 хэш файла."""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            # Читаем по блокам для больших файлов
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def _get_text_hash(self, text: str) -> str:
        """Вычисляет SHA256 хэш текста."""
        return hashlib.sha256(text.encode()).hexdigest()

    def _get_dict_hash(self, data: Dict[str, Any]) -> str:
        """Вычисляет хэш словаря (для параметров)."""
        json_str = json.dumps(data, sort_keys=True)
        return hashlib.sha256(json_str.encode()).hexdigest()

    # ========== VAD Cache ==========

    def get_vad_cache_key(self, audio_path: Path, params: Dict[str, Any]) -> str:
        """Генерирует ключ кэша для VAD."""
        file_hash = self._get_file_hash(audio_path)
        params_hash = self._get_dict_hash(params)
        return f"{file_hash}_{params_hash}"

    def load_vad(
        self, audio_path: Path, params: Dict[str, Any]
    ) -> Optional[List[Dict[str, float]]]:
        """
        Загружает VAD результаты из кэша.

        Returns:
            List of {"start": float, "end": float} or None if not cached
        """
        if not self.enabled:
            return None

        cache_key = self.get_vad_cache_key(audio_path, params)
        cache_file = self.vad_dir / f"{cache_key}.json"

        if not cache_file.exists():
            logger.debug(f"VAD cache miss: {audio_path.name}")
            return None

        try:
            with open(cache_file, "r") as f:
                data = json.load(f)
            logger.info(f"VAD cache hit: {audio_path.name} ({len(data)} segments)")
            return data
        except Exception as e:
            logger.warning(f"Failed to load VAD cache: {e}")
            return None

    def save_vad(
        self, audio_path: Path, params: Dict[str, Any], segments: List[Dict[str, float]]
    ) -> None:
        """Сохраняет VAD результаты в кэш."""
        if not self.enabled:
            return

        cache_key = self.get_vad_cache_key(audio_path, params)
        cache_file = self.vad_dir / f"{cache_key}.json"

        try:
            with open(cache_file, "w") as f:
                json.dump(segments, f, indent=2)
            logger.debug(f"VAD cached: {cache_file.name}")
        except Exception as e:
            logger.warning(f"Failed to save VAD cache: {e}")

    # ========== ASR Cache ==========

    def get_asr_cache_key(
        self, audio_path: Path, segment: Dict[str, float], params: Dict[str, Any]
    ) -> str:
        """Генерирует ключ кэша для ASR."""
        file_hash = self._get_file_hash(audio_path)
        # Округляем timestamps для более стабильного кэширования
        segment_str = f"{segment['start']:.2f}_{segment['end']:.2f}"
        params_hash = self._get_dict_hash(params)
        return f"{file_hash}_{segment_str}_{params_hash}"

    def load_asr(
        self, audio_path: Path, segment: Dict[str, float], params: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Загружает ASR результаты из кэша.

        Returns:
            Dict with "text", "words", "avg_logprob", etc. or None
        """
        if not self.enabled:
            return None

        cache_key = self.get_asr_cache_key(audio_path, segment, params)
        cache_file = self.asr_dir / f"{cache_key}.json"

        if not cache_file.exists():
            return None

        try:
            with open(cache_file, "r") as f:
                data = json.load(f)
            logger.debug(f"ASR cache hit for segment {segment['start']:.1f}s")
            return data
        except Exception as e:
            logger.warning(f"Failed to load ASR cache: {e}")
            return None

    def save_asr(
        self,
        audio_path: Path,
        segment: Dict[str, float],
        params: Dict[str, Any],
        result: Dict[str, Any],
    ) -> None:
        """Сохраняет ASR результаты в кэш."""
        if not self.enabled:
            return

        cache_key = self.get_asr_cache_key(audio_path, segment, params)
        cache_file = self.asr_dir / f"{cache_key}.json"

        try:
            with open(cache_file, "w") as f:
                json.dump(result, f, indent=2)
            logger.debug(f"ASR cached for segment {segment['start']:.1f}s")
        except Exception as e:
            logger.warning(f"Failed to save ASR cache: {e}")

    # ========== Translation Cache ==========

    def get_translation_cache_key(
        self, text: str, source_lang: str, target_lang: str, translator: str
    ) -> str:
        """Генерирует ключ кэша для перевода."""
        text_hash = self._get_text_hash(text)
        return f"{text_hash}_{source_lang}_{target_lang}_{translator}"

    def load_translation(
        self, text: str, source_lang: str, target_lang: str, translator: str
    ) -> Optional[str]:
        """
        Загружает перевод из кэша.

        Returns:
            Translated text or None
        """
        if not self.enabled:
            return None

        cache_key = self.get_translation_cache_key(
            text, source_lang, target_lang, translator
        )
        cache_file = self.translation_dir / f"{cache_key}.json"

        if not cache_file.exists():
            return None

        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            logger.debug(f"Translation cache hit: {text[:30]}...")
            return data["translation"]
        except Exception as e:
            logger.warning(f"Failed to load translation cache: {e}")
            return None

    def save_translation(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        translator: str,
        translation: str,
    ) -> None:
        """Сохраняет перевод в кэш."""
        if not self.enabled:
            return

        cache_key = self.get_translation_cache_key(
            text, source_lang, target_lang, translator
        )
        cache_file = self.translation_dir / f"{cache_key}.json"

        try:
            data = {
                "text": text,
                "translation": translation,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "translator": translator,
            }
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.debug(f"Translation cached: {text[:30]}...")
        except Exception as e:
            logger.warning(f"Failed to save translation cache: {e}")

    def clear_cache(self, cache_type: Optional[str] = None) -> None:
        """
        Очищает кэш.

        Args:
            cache_type: "vad", "asr", "translation" or None (all)
        """
        if not self.enabled:
            logger.info("Cache is disabled, nothing to clear")
            return

        dirs_to_clear = []
        if cache_type is None:
            dirs_to_clear = [self.vad_dir, self.asr_dir, self.translation_dir]
        elif cache_type == "vad":
            dirs_to_clear = [self.vad_dir]
        elif cache_type == "asr":
            dirs_to_clear = [self.asr_dir]
        elif cache_type == "translation":
            dirs_to_clear = [self.translation_dir]
        else:
            logger.error(f"Unknown cache type: {cache_type}")
            return

        for cache_dir in dirs_to_clear:
            for cache_file in cache_dir.glob("*.json"):
                try:
                    cache_file.unlink()
                except Exception as e:
                    logger.warning(f"Failed to delete {cache_file}: {e}")

        logger.info(f"Cache cleared: {cache_type or 'all'}")

    def get_cache_stats(self) -> Dict[str, int]:
        """Возвращает статистику кэша."""
        if not self.enabled:
            return {"vad": 0, "asr": 0, "translation": 0}

        return {
            "vad": len(list(self.vad_dir.glob("*.json"))),
            "asr": len(list(self.asr_dir.glob("*.json"))),
            "translation": len(list(self.translation_dir.glob("*.json"))),
        }
