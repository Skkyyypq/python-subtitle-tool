"""
Production-ready обёртка над faster-whisper с поддержкой 2-pass транскрипции.

Поддерживает:
- GPU/CPU inference
- Batch processing
- 2-pass систему (быстрая + точная модель)
- Word-level timestamps
- Confidence-aware retry
- Автоматическое определение проблемных сегментов
"""

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import numpy as np
import torch
from faster_whisper import WhisperModel
from tqdm import tqdm

logger = logging.getLogger(__name__)


@dataclass
class TranscriptionResult:
    """Результат транскрипции одного сегмента."""

    text: str
    words: List[Dict[str, Union[str, float]]]
    avg_logprob: float
    no_speech_prob: float
    language: str
    confidence: float
    model_used: str = "unknown"
    processing_time: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Преобразовать в словарь."""
        return {
            "text": self.text,
            "words": self.words,
            "avg_logprob": self.avg_logprob,
            "no_speech_prob": self.no_speech_prob,
            "language": self.language,
            "confidence": self.confidence,
            "model_used": self.model_used,
            "processing_time": self.processing_time,
        }

    def is_low_quality(
        self, logprob_threshold: float = -0.7, no_speech_threshold: float = 0.6
    ) -> bool:
        """
        Проверить, является ли сегмент низкокачественным.

        Args:
            logprob_threshold: Порог для avg_logprob
            no_speech_threshold: Порог для no_speech_prob

        Returns:
            True если сегмент требует повторной обработки
        """
        return (
            self.avg_logprob < logprob_threshold
            or self.no_speech_prob > no_speech_threshold
        )


class WhisperEngine:
    """
    Production-ready обёртка над faster-whisper с 2-pass системой.

    Поддерживает автоматический выбор устройства (GPU/CPU), batch processing,
    двухпроходную транскрипцию и confidence-aware retry.
    """

    AVAILABLE_MODELS = [
        "tiny",
        "tiny.en",
        "base",
        "base.en",
        "small",
        "small.en",
        "medium",
        "medium.en",
        "large-v1",
        "large-v2",
        "large-v3",
        "large-v3-turbo",
    ]

    def __init__(
        self,
        fast_model: str = "large-v3-turbo",
        accurate_model: str = "large-v3",
        device: Optional[str] = None,
        compute_type: str = "auto",
        num_workers: int = 1,
        download_root: Optional[str] = None,
        enable_two_pass: bool = True,
        logprob_threshold: float = -0.7,
        no_speech_threshold: float = 0.6,
    ):
        """
        Инициализация Whisper Engine.

        Args:
            fast_model: Модель для первого прохода (быстрая)
            accurate_model: Модель для второго прохода (точная)
            device: Устройство ("cuda", "cpu" или None для автоопределения)
            compute_type: Тип вычислений ("float16", "int8", "auto")
            num_workers: Количество потоков для CPU inference
            download_root: Директория для загрузки моделей
            enable_two_pass: Включить 2-pass систему
            logprob_threshold: Порог avg_logprob для определения плохих сегментов
            no_speech_threshold: Порог no_speech_prob для определения плохих сегментов
        """
        self.fast_model_name = fast_model
        self.accurate_model_name = accurate_model
        self.enable_two_pass = enable_two_pass
        self.logprob_threshold = logprob_threshold
        self.no_speech_threshold = no_speech_threshold

        # Автоопределение устройства
        # CTranslate2 поддерживает sm_120 (RTX 5070 Ti) в отличие от PyTorch.
        # Передаём "cuda" напрямую — faster-whisper использует CTranslate2 для GPU.
        if device is None or device == "auto":
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device

        # Автоопределение compute_type
        # float16 — оптимальный выбор для современных GPU через CTranslate2
        if compute_type == "auto":
            if self.device == "cuda":
                self.compute_type = "float16"
            else:
                self.compute_type = "int8"
        else:
            self.compute_type = compute_type

        logger.info(
            f"Инициализация WhisperEngine на {self.device} с {self.compute_type}"
        )

        # Загрузка моделей
        self.fast_model: Optional[WhisperModel] = None
        self.accurate_model: Optional[WhisperModel] = None
        self.model_name = fast_model  # Для обратной совместимости

        try:
            logger.info(f"Загрузка быстрой модели: {fast_model}")
            self.fast_model = WhisperModel(
                fast_model,
                device=self.device,
                compute_type=self.compute_type,
                num_workers=num_workers,
                download_root=download_root,
            )
            logger.info(f"Быстрая модель {fast_model} загружена успешно")

            # Загружаем точную модель только если включен 2-pass и модели разные
            if enable_two_pass and fast_model != accurate_model:
                logger.info(f"Загрузка точной модели: {accurate_model}")
                self.accurate_model = WhisperModel(
                    accurate_model,
                    device=self.device,
                    compute_type=self.compute_type,
                    num_workers=num_workers,
                    download_root=download_root,
                )
                logger.info(f"Точная модель {accurate_model} загружена успешно")
            else:
                self.accurate_model = self.fast_model

        except Exception as e:
            logger.error(f"Ошибка загрузки моделей: {e}")
            raise RuntimeError(f"Не удалось загрузить модели Whisper: {e}") from e

        self.num_workers = num_workers

    def transcribe_segment(
        self,
        audio: Union[str, Path, np.ndarray],
        language: Optional[str] = None,
        task: str = "transcribe",
        beam_size: int = 5,
        best_of: int = 5,
        temperature: Union[float, List[float]] = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
        vad_filter: bool = True,
        word_timestamps: bool = True,
        retry_on_failure: bool = True,
    ) -> TranscriptionResult:
        """
        Транскрибировать один аудио сегмент с поддержкой 2-pass системы.

        Args:
            audio: Путь к аудио файлу или numpy array
            language: Язык аудио (None для автоопределения)
            task: Задача ("transcribe" или "translate")
            beam_size: Размер beam для beam search
            best_of: Количество кандидатов для sampling
            temperature: Температура для sampling
            vad_filter: Использовать VAD фильтр
            word_timestamps: Генерировать word-level timestamps
            retry_on_failure: Повторить с точной моделью если результат плохой

        Returns:
            TranscriptionResult с текстом, словами и метриками
        """
        start_time = time.time()

        try:
            # Pass 1: быстрая модель
            if self.fast_model is None:
                raise RuntimeError("Модель не загружена")

            result = self._transcribe_with_model(
                model=self.fast_model,
                model_name=self.fast_model_name,
                audio=audio,
                language=language,
                task=task,
                beam_size=beam_size,
                best_of=best_of,
                temperature=temperature,
                vad_filter=vad_filter,
                word_timestamps=word_timestamps,
            )

            result.processing_time = time.time() - start_time

            # Проверяем качество
            if (
                retry_on_failure
                and self.enable_two_pass
                and result.is_low_quality(
                    self.logprob_threshold, self.no_speech_threshold
                )
            ):
                logger.warning(
                    f"Низкое качество транскрипции (logprob={result.avg_logprob:.3f}, "
                    f"no_speech={result.no_speech_prob:.3f}). Повторный проход с точной моделью."
                )

                # Pass 2: точная модель с другими параметрами
                if self.accurate_model is None:
                    raise RuntimeError("Точная модель не загружена")

                result = self._transcribe_with_model(
                    model=self.accurate_model,
                    model_name=self.accurate_model_name,
                    audio=audio,
                    language=language
                    or result.language,  # Используем определённый язык
                    task=task,
                    beam_size=beam_size + 5,  # Увеличиваем beam size
                    best_of=best_of + 5,
                    temperature=0.0,  # Более консервативный sampling
                    vad_filter=vad_filter,
                    word_timestamps=word_timestamps,
                )

                result.processing_time = time.time() - start_time

            return result

        except Exception as e:
            logger.error(f"Ошибка транскрипции сегмента: {e}")
            raise RuntimeError(f"Не удалось транскрибировать сегмент: {e}") from e

    def transcribe_batch(
        self,
        audio_segments: List[Union[str, Path, np.ndarray]],
        language: Optional[str] = None,
        task: str = "transcribe",
        beam_size: int = 5,
        best_of: int = 5,
        temperature: Union[float, List[float]] = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
        vad_filter: bool = True,
        word_timestamps: bool = True,
        show_progress: bool = True,
    ) -> List[TranscriptionResult]:
        """
        Транскрибировать несколько сегментов с автоматическим 2-pass.

        Args:
            audio_segments: Список путей к аудио или numpy arrays
            language: Язык аудио (None для автоопределения)
            task: Задача ("transcribe" или "translate")
            beam_size: Размер beam для beam search
            best_of: Количество кандидатов для sampling
            temperature: Температура для sampling
            vad_filter: Использовать VAD фильтр
            word_timestamps: Генерировать word-level timestamps
            show_progress: Показывать прогресс-бар

        Returns:
            Список TranscriptionResult для каждого сегмента
        """
        logger.info(f"Начало batch транскрипции {len(audio_segments)} сегментов")

        results = []
        low_quality_segments = []

        # Pass 1: обработка всех сегментов быстрой моделью
        if self.fast_model is None:
            raise RuntimeError("Модель не загружена")

        iterator = tqdm(
            audio_segments, desc="Pass 1 (Fast model)", disable=not show_progress
        )

        for idx, audio in enumerate(iterator):
            try:
                result = self._transcribe_with_model(
                    model=self.fast_model,
                    model_name=self.fast_model_name,
                    audio=audio,
                    language=language,
                    task=task,
                    beam_size=beam_size,
                    best_of=best_of,
                    temperature=temperature,
                    vad_filter=vad_filter,
                    word_timestamps=word_timestamps,
                )

                results.append(result)

                # Помечаем низкокачественные сегменты
                if result.is_low_quality(
                    self.logprob_threshold, self.no_speech_threshold
                ):
                    low_quality_segments.append(idx)

            except Exception as e:
                logger.error(f"Ошибка обработки сегмента {idx}: {e}")
                # Создаём пустой результат
                results.append(
                    TranscriptionResult(
                        text="",
                        words=[],
                        avg_logprob=-1.0,
                        no_speech_prob=1.0,
                        language=language or "unknown",
                        confidence=0.0,
                        model_used=self.fast_model_name,
                    )
                )

        # Pass 2: повторная обработка проблемных сегментов точной моделью
        if self.enable_two_pass and low_quality_segments:
            if self.accurate_model is None:
                logger.warning("Точная модель не загружена, пропуск Pass 2")
            else:
                logger.info(
                    f"Обнаружено {len(low_quality_segments)} низкокачественных сегментов. "
                    f"Повторная обработка точной моделью."
                )

                iterator = tqdm(
                    low_quality_segments,
                    desc="Pass 2 (Accurate model)",
                    disable=not show_progress,
                )

                for idx in iterator:
                    try:
                        audio = audio_segments[idx]
                        old_result = results[idx]

                        result = self._transcribe_with_model(
                            model=self.accurate_model,
                            model_name=self.accurate_model_name,
                            audio=audio,
                            language=language or old_result.language,
                            task=task,
                            beam_size=beam_size + 5,
                            best_of=best_of + 5,
                            temperature=0.0,
                            vad_filter=vad_filter,
                            word_timestamps=word_timestamps,
                        )

                        # Заменяем только если новый результат лучше
                        if result.avg_logprob > old_result.avg_logprob:
                            results[idx] = result
                            logger.debug(
                                f"Сегмент {idx}: улучшение качества "
                                f"({old_result.avg_logprob:.3f} -> {result.avg_logprob:.3f})"
                            )
                        else:
                            logger.debug(
                                f"Сегмент {idx}: качество не улучшилось, оставляем старый результат"
                            )

                    except Exception as e:
                        logger.error(f"Ошибка повторной обработки сегмента {idx}: {e}")

        logger.info(
            f"Batch транскрипция завершена. "
            f"Обработано: {len(results)}, переделано: {len(low_quality_segments)}"
        )

        return results

    def _transcribe_with_model(
        self,
        model: WhisperModel,
        model_name: str,
        audio: Union[str, Path, np.ndarray],
        language: Optional[str],
        task: str,
        beam_size: int,
        best_of: int,
        temperature: Union[float, List[float]],
        vad_filter: bool,
        word_timestamps: bool,
    ) -> TranscriptionResult:
        """
        Внутренний метод для транскрипции с конкретной моделью.

        Args:
            model: Экземпляр WhisperModel
            model_name: Название модели для логирования
            audio: Аудио данные
            language: Язык
            task: Задача
            beam_size: Размер beam
            best_of: Количество кандидатов
            temperature: Температура
            vad_filter: VAD фильтр
            word_timestamps: Word timestamps

        Returns:
            TranscriptionResult
        """
        start_time = time.time()

        # Преобразуем Path в str для faster-whisper
        audio_input = str(audio) if isinstance(audio, Path) else audio

        # Выполняем транскрипцию
        segments, info = model.transcribe(
            audio_input,
            language=language,
            task=task,
            beam_size=beam_size,
            best_of=best_of,
            temperature=temperature,
            vad_filter=vad_filter,
            word_timestamps=word_timestamps,
        )

        # Собираем результаты
        all_text = []
        all_words = []
        total_logprob = 0.0
        total_no_speech_prob = 0.0
        segment_count = 0

        for segment in segments:
            all_text.append(segment.text)
            total_logprob += segment.avg_logprob
            total_no_speech_prob += segment.no_speech_prob
            segment_count += 1

            # Собираем word timestamps если доступны
            if word_timestamps and hasattr(segment, "words") and segment.words:
                for word in segment.words:
                    all_words.append(
                        {
                            "word": word.word,
                            "start": word.start,
                            "end": word.end,
                            "probability": word.probability,
                        }
                    )

        # Вычисляем средние значения
        avg_logprob = total_logprob / max(segment_count, 1)
        avg_no_speech_prob = total_no_speech_prob / max(segment_count, 1)

        # Вычисляем confidence
        confidence = self._calculate_confidence(avg_logprob, avg_no_speech_prob)

        processing_time = time.time() - start_time

        return TranscriptionResult(
            text=" ".join(all_text).strip(),
            words=all_words,
            avg_logprob=avg_logprob,
            no_speech_prob=avg_no_speech_prob,
            language=info.language,
            confidence=confidence,
            model_used=model_name,
            processing_time=processing_time,
        )

    def _calculate_confidence(self, avg_logprob: float, no_speech_prob: float) -> float:
        """
        Вычислить уровень уверенности (0-1) на основе метрик.

        Args:
            avg_logprob: Средний log probability
            no_speech_prob: Вероятность отсутствия речи

        Returns:
            Confidence score от 0 до 1
        """
        # Нормализуем avg_logprob (обычно от -1 до 0)
        logprob_score = max(0.0, min(1.0, (avg_logprob + 1.0)))

        # Инвертируем no_speech_prob
        speech_score = 1.0 - no_speech_prob

        # Взвешенное среднее
        confidence = 0.7 * logprob_score + 0.3 * speech_score

        return max(0.0, min(1.0, confidence))

    def get_model_info(self) -> Dict[str, Any]:
        """
        Получить информацию о загруженных моделях.

        Returns:
            Словарь с информацией о моделях
        """
        return {
            "fast_model": self.fast_model_name,
            "accurate_model": self.accurate_model_name,
            "device": self.device,
            "compute_type": self.compute_type,
            "two_pass_enabled": self.enable_two_pass,
            "logprob_threshold": self.logprob_threshold,
            "no_speech_threshold": self.no_speech_threshold,
            "cuda_available": torch.cuda.is_available(),
        }

    def __del__(self):
        """Cleanup при удалении объекта."""
        try:
            if hasattr(self, "fast_model") and self.fast_model is not None:
                del self.fast_model
            if hasattr(self, "accurate_model") and self.accurate_model is not None:
                if self.accurate_model != self.fast_model:
                    del self.accurate_model
        except Exception as e:
            logger.debug(f"Ошибка при cleanup: {e}")

    def __repr__(self) -> str:
        """Строковое представление."""
        return (
            f"WhisperEngine(fast={self.fast_model_name}, "
            f"accurate={self.accurate_model_name}, "
            f"device={self.device}, "
            f"two_pass={self.enable_two_pass})"
        )


def create_whisper_engine(
    model_size: str = "auto",
    device: Optional[str] = None,
    enable_two_pass: bool = True,
    **kwargs,
) -> WhisperEngine:
    """
    Фабричная функция для создания WhisperEngine с умными настройками по умолчанию.

    Args:
        model_size: Размер модели ("auto", "tiny", "small", "medium", "large")
        device: Устройство (None для автоопределения)
        enable_two_pass: Включить 2-pass систему
        **kwargs: Дополнительные аргументы для WhisperEngine

    Returns:
        Настроенный экземпляр WhisperEngine
    """
    # Умный выбор моделей в зависимости от размера
    model_configs = {
        "tiny": ("tiny", "base"),
        "small": ("small", "medium"),
        "medium": ("medium", "large-v3"),
        "large": ("large-v3-turbo", "large-v3"),
        "auto": ("large-v3-turbo", "large-v3"),
    }

    fast_model, accurate_model = model_configs.get(model_size, model_configs["auto"])

    logger.info(f"Создание WhisperEngine с конфигурацией: {model_size}")

    return WhisperEngine(
        fast_model=fast_model,
        accurate_model=accurate_model,
        device=device,
        enable_two_pass=enable_two_pass,
        **kwargs,
    )


if __name__ == "__main__":
    # Пример использования
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # Создаём engine
    engine = create_whisper_engine(model_size="large", enable_two_pass=True)

    print(f"Engine создан: {engine}")
    print(f"Информация о модели: {engine.get_model_info()}")

    # Пример транскрипции (требуется реальный аудио файл)
    # result = engine.transcribe_segment("audio.wav", language="ru")
    # print(f"Текст: {result.text}")
    # print(f"Confidence: {result.confidence:.2f}")
    # print(f"Слов: {len(result.words)}")
