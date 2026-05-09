"""
Анализ аудио для определения типа контента (музыка/речь/тишина).
Используется для фильтрации сегментов низкого качества.
"""

import logging
from pathlib import Path
from typing import Any, Dict, Tuple

import librosa  # type: ignore
import numpy as np

logger = logging.getLogger(__name__)


class AudioAnalyzer:
    """Анализ аудио характеристик для определения типа контента."""

    def __init__(self):
        """Инициализация анализатора."""
        # Пороги для классификации
        self.MUSIC_THRESHOLD = 0.15  # spectral flatness
        self.SPEECH_ENERGY_MIN = 0.01
        self.SPEECH_ENERGY_MAX = 0.95

    def analyze_segment(
        self, audio_path: Path, start: float, end: float, sr: int = 16000
    ) -> Dict[str, float]:
        """
        Анализирует аудио сегмент.

        Args:
            audio_path: Путь к аудио файлу
            start: Начало сегмента (секунды)
            end: Конец сегмента (секунды)
            sr: Sample rate

        Returns:
            Dict с метриками: {
                "spectral_flatness": float,
                "energy": float,
                "zcr": float,
                "is_music": bool,
                "is_speech": bool,
                "confidence": float
            }
        """
        try:
            # Загружаем только нужный сегмент
            duration = end - start
            y, _ = librosa.load(
                str(audio_path), sr=sr, offset=start, duration=duration, mono=True
            )

            if len(y) == 0:
                logger.warning(f"Empty segment {start:.1f}-{end:.1f}s")
                return self._empty_result()

            # Вычисляем метрики
            spectral_flatness = self._compute_spectral_flatness(y, sr)
            energy = self._compute_energy(y)
            zcr = self._compute_zero_crossing_rate(y)

            # Классификация
            is_music, is_speech, confidence = self._classify(
                spectral_flatness, energy, zcr
            )

            return {
                "spectral_flatness": float(spectral_flatness),
                "energy": float(energy),
                "zcr": float(zcr),
                "is_music": is_music,
                "is_speech": is_speech,
                "confidence": confidence,
            }

        except Exception as e:
            logger.error(f"Failed to analyze segment {start:.1f}-{end:.1f}s: {e}")
            return self._empty_result()

    def _compute_spectral_flatness(self, y: np.ndarray, sr: int) -> float:
        """
        Вычисляет spectral flatness.

        Высокое значение (близко к 1) → шум/тишина
        Низкое значение (близко к 0) → тональный сигнал (музыка/речь)
        """
        # STFT
        D = np.abs(librosa.stft(y))

        # Spectral flatness для каждого фрейма
        flatness = librosa.feature.spectral_flatness(S=D)

        # Медианное значение
        return float(np.median(flatness))

    def _compute_energy(self, y: np.ndarray) -> float:
        """
        Вычисляет нормализованную энергию сигнала.

        Returns:
            Energy в диапазоне [0, 1]
        """
        # RMS energy
        rms = librosa.feature.rms(y=y)
        energy = float(np.mean(rms))

        # Нормализуем
        return min(energy / 0.1, 1.0)  # 0.1 - примерная максимальная RMS для речи

    def _compute_zero_crossing_rate(self, y: np.ndarray) -> float:
        """
        Вычисляет zero crossing rate.

        Высокий ZCR → шум/невокальные звуки
        Низкий ZCR → тональный контент
        """
        zcr = librosa.feature.zero_crossing_rate(y)
        return float(np.mean(zcr))

    def _classify(
        self, spectral_flatness: float, energy: float, zcr: float
    ) -> Tuple[bool, bool, float]:
        """
        Классифицирует сегмент на основе метрик.

        Returns:
            (is_music, is_speech, confidence)
        """
        # Музыка: низкий spectral flatness, высокая энергия
        music_score = 0.0
        if spectral_flatness < self.MUSIC_THRESHOLD and energy > 0.3:
            music_score = (1.0 - spectral_flatness / self.MUSIC_THRESHOLD) * energy

        # Речь: умеренный spectral flatness, средняя энергия, средний ZCR
        speech_score = 0.0
        if (
            self.MUSIC_THRESHOLD <= spectral_flatness <= 0.4
            and self.SPEECH_ENERGY_MIN <= energy <= self.SPEECH_ENERGY_MAX
            and 0.02 <= zcr <= 0.15
        ):
            # Чем ближе к идеальным значениям, тем выше score
            sf_score = 1.0 - abs(spectral_flatness - 0.25) / 0.15
            energy_score = 1.0 - abs(energy - 0.3) / 0.3
            zcr_score = 1.0 - abs(zcr - 0.08) / 0.07
            speech_score = (sf_score + energy_score + zcr_score) / 3.0

        # Определяем класс
        is_music = music_score > speech_score and music_score > 0.5
        is_speech = speech_score > music_score and speech_score > 0.4
        confidence = max(music_score, speech_score)

        return is_music, is_speech, float(confidence)

    def _empty_result(self) -> Dict[str, float]:
        """Возвращает пустой результат при ошибке."""
        return {
            "spectral_flatness": 0.0,
            "energy": 0.0,
            "zcr": 0.0,
            "is_music": False,
            "is_speech": False,
            "confidence": 0.0,
        }

    def should_skip_segment(
        self, analysis: Dict[str, float], asr_confidence: float
    ) -> bool:
        """
        Определяет, нужно ли пропустить сегмент.

        Args:
            analysis: Результат analyze_segment()
            asr_confidence: Confidence от ASR (avg_logprob)

        Returns:
            True если сегмент нужно пропустить
        """
        # Если музыка и плохое распознавание речи
        if analysis["is_music"] and asr_confidence < -0.8:
            logger.debug("Skipping: music + low ASR confidence")
            return True

        # Если очень низкая энергия (тишина)
        if analysis["energy"] < 0.005:
            logger.debug("Skipping: silence")
            return True

        # Если очень высокий spectral flatness (шум)
        if analysis["spectral_flatness"] > 0.7:
            logger.debug("Skipping: noise")
            return True

        return False

    def get_segment_priority(self, analysis: Dict[str, float]) -> float:
        """
        Вычисляет приоритет сегмента для обработки.

        Args:
            analysis: Результат analyze_segment()

        Returns:
            Priority score (0.0 - 1.0), выше = важнее
        """
        if analysis["is_speech"]:
            return 1.0
        elif analysis["is_music"]:
            return 0.3
        else:
            # Основываемся на энергии
            return analysis["energy"] * 0.5


def extract_audio_features(audio_path: Path, sr: int = 16000) -> Dict[str, Any]:
    """
    Извлекает общие характеристики аудио файла.

    Args:
        audio_path: Путь к аудио файлу
        sr: Sample rate

    Returns:
        Dict с характеристиками
    """
    try:
        y, sr = librosa.load(str(audio_path), sr=sr, mono=True)

        duration = len(y) / sr

        # RMS energy
        rms = librosa.feature.rms(y=y)
        avg_energy = float(np.mean(rms))

        # Spectral centroid
        spectral_centroids = librosa.feature.spectral_centroid(y=y, sr=sr)
        avg_spectral_centroid = float(np.mean(spectral_centroids))

        # Tempo (опционально, может быть медленно)
        try:
            tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
            tempo = float(tempo)
        except Exception:
            tempo = 0.0

        return {
            "duration": duration,
            "sample_rate": sr,
            "avg_energy": avg_energy,
            "avg_spectral_centroid": avg_spectral_centroid,
            "tempo": tempo,
        }

    except Exception as e:
        logger.error(f"Failed to extract audio features: {e}")
        return {
            "duration": 0.0,
            "sample_rate": sr,
            "avg_energy": 0.0,
            "avg_spectral_centroid": 0.0,
            "tempo": 0.0,
        }
