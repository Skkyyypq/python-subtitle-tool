"""
Production-ready система перевода субтитров с fallback и контекстным переводом.
"""

import logging
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

from cache import Cache

logger = logging.getLogger(__name__)


class TranslatorType(Enum):
    """Типы поддерживаемых переводчиков."""

    GOOGLE = "google"
    HELSINKI = "helsinki"
    NLLB = "nllb"


class SubtitleTranslator:
    """
    Production-ready переводчик субтитров с fallback системой и кэшированием.

    Поддерживает:
    - Множественные переводчики с автоматическим fallback
    - Контекстный перевод (окно 2-5 сегментов)
    - Chunk-based перевод (блоки 5-20 сек)
    - Кэширование всех переводов
    - Пакетная обработка
    """

    def __init__(
        self,
        source_lang: str,
        target_lang: str,
        primary_translator: TranslatorType = TranslatorType.GOOGLE,
        cache: Optional[Cache] = None,
        cache_enabled: bool = True,
        context_window: int = 3,
        chunk_duration: float = 10.0,
    ):
        """
        Инициализация переводчика субтитров.

        Args:
            source_lang: Исходный язык (ISO 639-1 код, например 'en')
            target_lang: Целевой язык (ISO 639-1 код, например 'ru')
            primary_translator: Основной переводчик
            cache: Экземпляр Cache для кэширования переводов
            cache_enabled: Включить кэширование
            context_window: Размер контекстного окна (2-5 сегментов)
            chunk_duration: Длительность chunk для группового перевода (5-20 сек)
        """
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.primary_translator = primary_translator
        self.cache = cache or Cache(enabled=cache_enabled)

        # Валидация параметров
        self.context_window = max(2, min(5, context_window))
        self.chunk_duration = max(5.0, min(20.0, chunk_duration))

        # Fallback цепочка
        self.fallback_chain = [
            primary_translator,
            TranslatorType.GOOGLE,
            TranslatorType.NLLB,
        ]
        # Убираем дубликаты, сохраняя порядок
        seen = set()
        self.fallback_chain = [
            x for x in self.fallback_chain if not (x in seen or seen.add(x))
        ]

        # Ленивая инициализация переводчиков
        self._translators: Dict[TranslatorType, Optional[Any]] = {
            TranslatorType.GOOGLE: None,
            TranslatorType.HELSINKI: None,
            TranslatorType.NLLB: None,
        }

        # Статистика
        self.stats = {
            "total_translations": 0,
            "cache_hits": 0,
            "fallback_used": 0,
            "errors": 0,
        }

        logger.info(
            f"SubtitleTranslator initialized: {source_lang} -> {target_lang}, "
            f"primary={primary_translator.value}, fallback_chain={[t.value for t in self.fallback_chain]}"
        )

    def _get_translator(self, translator_type: TranslatorType) -> Optional[Any]:
        """
        Получает или инициализирует переводчик заданного типа.

        Args:
            translator_type: Тип переводчика

        Returns:
            Экземпляр переводчика или None при ошибке
        """
        # Возвращаем кэшированный переводчик
        if self._translators[translator_type] is not None:
            return self._translators[translator_type]

        try:
            if translator_type == TranslatorType.GOOGLE:
                from deep_translator import GoogleTranslator

                translator = GoogleTranslator(
                    source=self.source_lang, target=self.target_lang
                )
                self._translators[translator_type] = translator
                logger.info(f"Google Translator initialized")
                return translator

            elif translator_type == TranslatorType.HELSINKI:
                from transformers import MarianMTModel, MarianTokenizer

                model_name = (
                    f"Helsinki-NLP/opus-mt-{self.source_lang}-{self.target_lang}"
                )
                try:
                    tokenizer = MarianTokenizer.from_pretrained(model_name)
                    model = MarianMTModel.from_pretrained(model_name)
                    self._translators[translator_type] = {
                        "model": model,
                        "tokenizer": tokenizer,
                    }
                    logger.info(f"Helsinki Translator initialized: {model_name}")
                    return self._translators[translator_type]
                except Exception as e:
                    logger.warning(
                        f"Helsinki model not available for {self.source_lang}->{self.target_lang}: {e}"
                    )
                    return None

            elif translator_type == TranslatorType.NLLB:
                from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

                model_name = "facebook/nllb-200-distilled-600M"
                tokenizer = AutoTokenizer.from_pretrained(model_name)
                model = AutoModelForSeq2SeqLM.from_pretrained(model_name)

                # NLLB использует специальные коды языков
                lang_map = {
                    "en": "eng_Latn",
                    "ru": "rus_Cyrl",
                    "es": "spa_Latn",
                    "fr": "fra_Latn",
                    "de": "deu_Latn",
                    "it": "ita_Latn",
                    "pt": "por_Latn",
                    "pl": "pol_Latn",
                    "tr": "tur_Latn",
                    "uk": "ukr_Cyrl",
                    "zh": "zho_Hans",
                    "ja": "jpn_Jpan",
                    "ko": "kor_Hang",
                    "ar": "arb_Arab",
                }

                source_code = lang_map.get(self.source_lang, f"{self.source_lang}_Latn")
                target_code = lang_map.get(self.target_lang, f"{self.target_lang}_Latn")

                self._translators[translator_type] = {
                    "model": model,
                    "tokenizer": tokenizer,
                    "source_code": source_code,
                    "target_code": target_code,
                }
                logger.info(
                    f"NLLB Translator initialized: {source_code} -> {target_code}"
                )
                return self._translators[translator_type]

        except ImportError as e:
            logger.warning(f"Failed to import translator {translator_type.value}: {e}")
            return None
        except Exception as e:
            logger.error(
                f"Failed to initialize translator {translator_type.value}: {e}"
            )
            return None

    def _translate_with_engine(
        self, text: str, translator_type: TranslatorType
    ) -> Optional[str]:
        """
        Выполняет перевод с использованием конкретного движка.

        Args:
            text: Текст для перевода
            translator_type: Тип переводчика

        Returns:
            Переведенный текст или None при ошибке
        """
        translator = self._get_translator(translator_type)
        if translator is None:
            return None

        try:
            if translator_type == TranslatorType.GOOGLE:
                # GoogleTranslator из deep-translator
                return translator.translate(text)

            elif translator_type == TranslatorType.HELSINKI:
                # Helsinki NLP модели
                tokenizer = translator["tokenizer"]
                model = translator["model"]

                inputs = tokenizer(text, return_tensors="pt", padding=True)
                outputs = model.generate(**inputs)
                translation = tokenizer.decode(outputs[0], skip_special_tokens=True)
                return translation

            elif translator_type == TranslatorType.NLLB:
                # NLLB модели
                tokenizer = translator["tokenizer"]
                model = translator["model"]

                # Устанавливаем исходный язык
                tokenizer.src_lang = translator["source_code"]

                inputs = tokenizer(text, return_tensors="pt", padding=True)

                # Генерируем перевод с указанием целевого языка
                outputs = model.generate(
                    **inputs,
                    forced_bos_token_id=tokenizer.lang_code_to_id[
                        translator["target_code"]
                    ],
                    max_length=512,
                )

                translation = tokenizer.decode(outputs[0], skip_special_tokens=True)
                return translation

        except Exception as e:
            logger.error(f"Translation error with {translator_type.value}: {e}")
            return None

    def _translate_with_fallback(self, text: str) -> Tuple[str, TranslatorType]:
        """
        Переводит текст с использованием fallback цепочки.

        Args:
            text: Текст для перевода

        Returns:
            Кортеж (переведенный текст, использованный переводчик)

        Raises:
            RuntimeError: Если все переводчики не смогли выполнить перевод
        """
        for i, translator_type in enumerate(self.fallback_chain):
            logger.debug(f"Trying translator: {translator_type.value}")

            translation = self._translate_with_engine(text, translator_type)

            if translation and len(translation.strip()) > 0:
                if i > 0:
                    self.stats["fallback_used"] += 1
                    logger.info(
                        f"Fallback used: {translator_type.value} "
                        f"(primary {self.primary_translator.value} failed)"
                    )
                return translation, translator_type

        # Все переводчики не сработали
        self.stats["errors"] += 1
        raise RuntimeError(
            f"All translators failed for text: {text[:50]}... "
            f"Tried: {[t.value for t in self.fallback_chain]}"
        )

    def translate_segment(self, segment: Dict[str, Any]) -> Dict[str, Any]:
        """
        Переводит один сегмент субтитров.

        Args:
            segment: Словарь с полями:
                - text: str - текст для перевода
                - start: float - время начала (сек)
                - end: float - время окончания (сек)

        Returns:
            Словарь с полями:
                - text: str - исходный текст
                - translation: str - переведенный текст
                - translator_used: str - использованный переводчик
                - start: float - время начала
                - end: float - время окончания
        """
        text = segment["text"]

        # Проверяем кэш
        for translator_type in self.fallback_chain:
            cached = self.cache.load_translation(
                text, self.source_lang, self.target_lang, translator_type.value
            )
            if cached:
                self.stats["cache_hits"] += 1
                self.stats["total_translations"] += 1
                logger.debug(f"Cache hit for: {text[:30]}...")
                return {
                    "text": text,
                    "translation": cached,
                    "translator_used": translator_type.value,
                    "start": segment["start"],
                    "end": segment["end"],
                }

        # Переводим с fallback
        try:
            translation, translator_used = self._translate_with_fallback(text)

            # Сохраняем в кэш
            self.cache.save_translation(
                text,
                self.source_lang,
                self.target_lang,
                translator_used.value,
                translation,
            )

            self.stats["total_translations"] += 1

            return {
                "text": text,
                "translation": translation,
                "translator_used": translator_used.value,
                "start": segment["start"],
                "end": segment["end"],
            }

        except RuntimeError as e:
            logger.error(str(e))
            # Возвращаем оригинальный текст при ошибке
            return {
                "text": text,
                "translation": text,  # Fallback на оригинал
                "translator_used": "none (error)",
                "start": segment["start"],
                "end": segment["end"],
            }

    def translate_batch(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Переводит несколько сегментов субтитров пакетно.

        Args:
            segments: Список сегментов с полями text, start, end

        Returns:
            Список переведенных сегментов с полями:
                text, translation, translator_used, start, end
        """
        results = []

        for segment in segments:
            result = self.translate_segment(segment)
            results.append(result)

        logger.info(
            f"Batch translation complete: {len(segments)} segments, "
            f"cache hits: {self.stats['cache_hits']}/{self.stats['total_translations']}"
        )

        return results

    def translate_with_context(
        self,
        segments: List[Dict[str, Any]],
        target_index: int,
    ) -> Dict[str, Any]:
        """
        Переводит сегмент с учетом контекста соседних сегментов.

        Объединяет 2-5 соседних сегментов (context_window), переводит как единый текст,
        затем извлекает перевод целевого сегмента.

        Args:
            segments: Список всех сегментов
            target_index: Индекс целевого сегмента для перевода

        Returns:
            Переведенный целевой сегмент с полями:
                text, translation, translator_used, start, end
        """
        if not segments or target_index < 0 or target_index >= len(segments):
            raise ValueError(f"Invalid target_index: {target_index}")

        target_segment = segments[target_index]

        # Определяем окно контекста
        half_window = self.context_window // 2
        start_idx = max(0, target_index - half_window)
        end_idx = min(len(segments), target_index + half_window + 1)

        context_segments = segments[start_idx:end_idx]

        # Объединяем тексты с разделителями
        separator = " | "
        combined_text = separator.join([seg["text"] for seg in context_segments])

        # Пытаемся загрузить из кэша
        for translator_type in self.fallback_chain:
            cached = self.cache.load_translation(
                combined_text,
                self.source_lang,
                self.target_lang,
                translator_type.value,
            )
            if cached:
                # Извлекаем целевой перевод
                translations = cached.split(separator)
                target_offset = target_index - start_idx

                if 0 <= target_offset < len(translations):
                    self.stats["cache_hits"] += 1
                    self.stats["total_translations"] += 1

                    return {
                        "text": target_segment["text"],
                        "translation": translations[target_offset].strip(),
                        "translator_used": f"{translator_type.value} (context)",
                        "start": target_segment["start"],
                        "end": target_segment["end"],
                    }

        # Переводим объединенный текст
        try:
            translation, translator_used = self._translate_with_fallback(combined_text)

            # Сохраняем в кэш
            self.cache.save_translation(
                combined_text,
                self.source_lang,
                self.target_lang,
                translator_used.value,
                translation,
            )

            # Извлекаем целевой перевод
            translations = translation.split(separator)
            target_offset = target_index - start_idx

            if 0 <= target_offset < len(translations):
                target_translation = translations[target_offset].strip()
            else:
                # Fallback: используем весь перевод, если разделение не сработало
                logger.warning(
                    "Context translation split mismatch, using full translation"
                )
                target_translation = translation

            self.stats["total_translations"] += 1

            return {
                "text": target_segment["text"],
                "translation": target_translation,
                "translator_used": f"{translator_used.value} (context)",
                "start": target_segment["start"],
                "end": target_segment["end"],
            }

        except RuntimeError as e:
            logger.error(f"Context translation failed: {e}")
            # Fallback на обычный перевод без контекста
            return self.translate_segment(target_segment)

    def translate_chunks(
        self,
        segments: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Переводит сегменты группами (chunks) по времени.

        Объединяет сегменты в блоки длительностью chunk_duration (5-20 сек),
        переводит каждый блок как единое целое для лучшего контекста.

        Args:
            segments: Список сегментов для перевода

        Returns:
            Список переведенных сегментов
        """
        if not segments:
            return []

        results = []
        current_chunk = []
        chunk_start_time = segments[0]["start"]

        for segment in segments:
            # Проверяем, нужно ли создать новый chunk
            if segment["start"] - chunk_start_time >= self.chunk_duration:
                # Переводим текущий chunk
                if current_chunk:
                    chunk_results = self._translate_chunk(current_chunk)
                    results.extend(chunk_results)

                # Начинаем новый chunk
                current_chunk = [segment]
                chunk_start_time = segment["start"]
            else:
                current_chunk.append(segment)

        # Переводим последний chunk
        if current_chunk:
            chunk_results = self._translate_chunk(current_chunk)
            results.extend(chunk_results)

        logger.info(
            f"Chunk translation complete: {len(segments)} segments in "
            f"{len(segments) // max(1, int(self.chunk_duration))} chunks"
        )

        return results

    def _translate_chunk(
        self,
        chunk_segments: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Переводит один chunk сегментов как единое целое.

        Args:
            chunk_segments: Список сегментов в chunk

        Returns:
            Список переведенных сегментов
        """
        if not chunk_segments:
            return []

        # Объединяем тексты
        separator = " | "
        combined_text = separator.join([seg["text"] for seg in chunk_segments])

        # Проверяем кэш
        for translator_type in self.fallback_chain:
            cached = self.cache.load_translation(
                combined_text,
                self.source_lang,
                self.target_lang,
                translator_type.value,
            )
            if cached:
                # Разделяем перевод обратно
                translations = cached.split(separator)
                if len(translations) == len(chunk_segments):
                    self.stats["cache_hits"] += len(chunk_segments)
                    self.stats["total_translations"] += len(chunk_segments)

                    return [
                        {
                            "text": seg["text"],
                            "translation": trans.strip(),
                            "translator_used": f"{translator_type.value} (chunk)",
                            "start": seg["start"],
                            "end": seg["end"],
                        }
                        for seg, trans in zip(chunk_segments, translations)
                    ]

        # Переводим
        try:
            translation, translator_used = self._translate_with_fallback(combined_text)

            # Сохраняем в кэш
            self.cache.save_translation(
                combined_text,
                self.source_lang,
                self.target_lang,
                translator_used.value,
                translation,
            )

            # Разделяем перевод
            translations = translation.split(separator)

            # Если количество не совпадает, используем fallback
            if len(translations) != len(chunk_segments):
                logger.warning(
                    f"Chunk translation split mismatch: "
                    f"{len(translations)} vs {len(chunk_segments)}, "
                    f"falling back to individual translations"
                )
                return self.translate_batch(chunk_segments)

            self.stats["total_translations"] += len(chunk_segments)

            return [
                {
                    "text": seg["text"],
                    "translation": trans.strip(),
                    "translator_used": f"{translator_used.value} (chunk)",
                    "start": seg["start"],
                    "end": seg["end"],
                }
                for seg, trans in zip(chunk_segments, translations)
            ]

        except RuntimeError as e:
            logger.error(
                f"Chunk translation failed: {e}, falling back to individual translations"
            )
            return self.translate_batch(chunk_segments)

    def get_statistics(self) -> Dict[str, Any]:
        """
        Возвращает статистику работы переводчика.

        Returns:
            Словарь со статистикой:
                - total_translations: общее количество переводов
                - cache_hits: количество попаданий в кэш
                - cache_hit_rate: процент попаданий в кэш
                - fallback_used: количество использований fallback
                - errors: количество ошибок
        """
        total = self.stats["total_translations"]
        cache_hits = self.stats["cache_hits"]

        return {
            "total_translations": total,
            "cache_hits": cache_hits,
            "cache_hit_rate": (cache_hits / total * 100) if total > 0 else 0.0,
            "fallback_used": self.stats["fallback_used"],
            "errors": self.stats["errors"],
        }

    def reset_statistics(self) -> None:
        """Сбрасывает статистику."""
        self.stats = {
            "total_translations": 0,
            "cache_hits": 0,
            "fallback_used": 0,
            "errors": 0,
        }
        logger.info("Statistics reset")
