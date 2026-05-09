"""
Сегментация и оптимизация аудио сегментов.
Объединяет близкие сегменты и разбивает слишком длинные.
"""

import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


class Segmenter:
    """Оптимизация сегментов после VAD."""

    def __init__(
        self,
        min_segment_length: float = 3.0,
        max_segment_length: float = 15.0,
        gap_merge_threshold: float = 0.2,
        padding: float = 0.2,
    ):
        """
        Инициализация сегментатора.

        Args:
            min_segment_length: Минимальная длина сегмента (секунды)
            max_segment_length: Максимальная длина сегмента (секунды)
            gap_merge_threshold: Максимальный разрыв для объединения (секунды)
            padding: Padding вокруг сегментов (секунды)
        """
        self.MIN_SEG = min_segment_length
        self.MAX_SEG = max_segment_length
        self.GAP_MERGE = gap_merge_threshold
        self.PADDING = padding

        logger.info(
            f"Segmenter initialized: min={self.MIN_SEG}s, max={self.MAX_SEG}s, "
            f"gap={self.GAP_MERGE}s, padding={self.PADDING}s"
        )

    def process(
        self, segments: List[Dict[str, float]], audio_duration: float
    ) -> List[Dict[str, float]]:
        """
        Обрабатывает сегменты: merge → split → padding.

        Args:
            segments: List of {"start": float, "end": float}
            audio_duration: Общая длительность аудио (для обрезки padding)

        Returns:
            Оптимизированные сегменты
        """
        if not segments:
            return []

        logger.info(f"Processing {len(segments)} segments")

        # Шаг 1: Объединяем близкие сегменты
        merged = self.merge_segments(segments)
        logger.info(f"After merge: {len(merged)} segments")

        # Шаг 2: Разбиваем длинные сегменты
        split = self.split_segments(merged)
        logger.info(f"After split: {len(split)} segments")

        # Шаг 3: Добавляем padding
        padded = self.add_padding(split, audio_duration)
        logger.info(f"After padding: {len(padded)} segments")

        # Шаг 4: Удаляем слишком короткие сегменты
        filtered = self.filter_short_segments(padded)
        logger.info(f"After filtering: {len(filtered)} segments")

        return filtered

    def merge_segments(
        self, segments: List[Dict[str, float]]
    ) -> List[Dict[str, float]]:
        """
        Объединяет сегменты с малым разрывом между ними.

        Args:
            segments: List of {"start": float, "end": float}

        Returns:
            Объединённые сегменты
        """
        if len(segments) <= 1:
            return segments

        # Сортируем по времени начала
        sorted_segs = sorted(segments, key=lambda x: x["start"])

        merged = []
        current = sorted_segs[0].copy()

        for next_seg in sorted_segs[1:]:
            gap = next_seg["start"] - current["end"]

            if gap <= self.GAP_MERGE:
                # Объединяем
                current["end"] = next_seg["end"]
            else:
                # Сохраняем текущий и начинаем новый
                merged.append(current)
                current = next_seg.copy()

        # Добавляем последний сегмент
        merged.append(current)

        return merged

    def split_segments(
        self, segments: List[Dict[str, float]]
    ) -> List[Dict[str, float]]:
        """
        Разбивает слишком длинные сегменты на части.

        Args:
            segments: List of {"start": float, "end": float}

        Returns:
            Разбитые сегменты
        """
        split = []

        for seg in segments:
            duration = seg["end"] - seg["start"]

            if duration <= self.MAX_SEG:
                # Сегмент нормальной длины
                split.append(seg)
            else:
                # Разбиваем на части
                num_parts = int(duration / self.MAX_SEG) + 1
                part_duration = duration / num_parts

                for i in range(num_parts):
                    part_start = seg["start"] + i * part_duration
                    part_end = min(seg["start"] + (i + 1) * part_duration, seg["end"])

                    split.append({"start": part_start, "end": part_end})

                logger.debug(
                    f"Split segment {seg['start']:.1f}-{seg['end']:.1f}s "
                    f"into {num_parts} parts"
                )

        return split

    def add_padding(
        self, segments: List[Dict[str, float]], max_duration: float
    ) -> List[Dict[str, float]]:
        """
        Добавляет padding вокруг сегментов.

        Args:
            segments: List of {"start": float, "end": float}
            max_duration: Максимальная длительность (для обрезки)

        Returns:
            Сегменты с padding
        """
        padded = []

        for seg in segments:
            padded_seg = {
                "start": max(0.0, seg["start"] - self.PADDING),
                "end": min(max_duration, seg["end"] + self.PADDING),
            }
            padded.append(padded_seg)

        return padded

    def filter_short_segments(
        self, segments: List[Dict[str, float]]
    ) -> List[Dict[str, float]]:
        """
        Удаляет слишком короткие сегменты.

        Args:
            segments: List of {"start": float, "end": float}

        Returns:
            Отфильтрованные сегменты
        """
        filtered = []

        for seg in segments:
            duration = seg["end"] - seg["start"]

            if duration >= self.MIN_SEG:
                filtered.append(seg)
            else:
                logger.debug(
                    f"Filtered out short segment: {seg['start']:.1f}-{seg['end']:.1f}s "
                    f"({duration:.1f}s)"
                )

        return filtered

    def merge_overlapping_segments(
        self, segments: List[Dict[str, float]]
    ) -> List[Dict[str, float]]:
        """
        Объединяет перекрывающиеся сегменты.

        Полезно после добавления padding, когда сегменты могут начать перекрываться.

        Args:
            segments: List of {"start": float, "end": float}

        Returns:
            Сегменты без перекрытий
        """
        if len(segments) <= 1:
            return segments

        # Сортируем по времени начала
        sorted_segs = sorted(segments, key=lambda x: x["start"])

        merged = []
        current = sorted_segs[0].copy()

        for next_seg in sorted_segs[1:]:
            if next_seg["start"] <= current["end"]:
                # Перекрытие - объединяем
                current["end"] = max(current["end"], next_seg["end"])
            else:
                # Нет перекрытия - сохраняем текущий
                merged.append(current)
                current = next_seg.copy()

        # Добавляем последний сегмент
        merged.append(current)

        return merged

    def align_to_word_boundaries(
        self, segments: List[Dict[str, float]], words: List[Dict[str, Any]]
    ) -> List[Dict[str, float]]:
        """
        Выравнивает границы сегментов по словам.

        Использует word timestamps от Whisper для более точного разбиения.

        Args:
            segments: List of {"start": float, "end": float}
            words: List of word timestamps от Whisper
                   [{"word": str, "start": float, "end": float}, ...]

        Returns:
            Выровненные сегменты
        """
        if not words:
            return segments

        aligned = []

        for seg in segments:
            # Находим слова в этом сегменте
            seg_words = [
                w
                for w in words
                if w["start"] >= seg["start"] and w["end"] <= seg["end"]
            ]

            if seg_words:
                # Выравниваем по первому и последнему слову
                aligned_seg = {
                    "start": seg_words[0]["start"],
                    "end": seg_words[-1]["end"],
                }
                aligned.append(aligned_seg)
            else:
                # Нет слов в сегменте - оставляем как есть
                aligned.append(seg)

        return aligned

    def optimize_for_readability(
        self,
        segments: List[Dict[str, float]],
        words: List[Dict[str, Any]],
        max_words_per_segment: int = 15,
    ) -> List[Dict[str, float]]:
        """
        Оптимизирует сегменты для читаемости.

        Разбивает сегменты так, чтобы в каждом было не более N слов,
        и разбиение происходило на естественных паузах.

        Args:
            segments: List of {"start": float, "end": float}
            words: List of word timestamps
            max_words_per_segment: Максимум слов в сегменте

        Returns:
            Оптимизированные сегменты
        """
        optimized = []

        for seg in segments:
            # Находим слова в сегменте
            seg_words = [
                w
                for w in words
                if w["start"] >= seg["start"] and w["end"] <= seg["end"]
            ]

            if len(seg_words) <= max_words_per_segment:
                # Сегмент нормальный
                optimized.append(seg)
                continue

            # Разбиваем на части
            for i in range(0, len(seg_words), max_words_per_segment):
                chunk = seg_words[i : i + max_words_per_segment]
                if chunk:
                    optimized.append(
                        {"start": chunk[0]["start"], "end": chunk[-1]["end"]}
                    )

        return optimized

    def get_segment_stats(self, segments: List[Dict[str, float]]) -> Dict[str, float]:
        """
        Вычисляет статистику по сегментам.

        Args:
            segments: List of {"start": float, "end": float}

        Returns:
            Dict со статистикой
        """
        if not segments:
            return {
                "count": 0,
                "total_duration": 0.0,
                "avg_duration": 0.0,
                "min_duration": 0.0,
                "max_duration": 0.0,
            }

        durations = [seg["end"] - seg["start"] for seg in segments]

        return {
            "count": len(segments),
            "total_duration": sum(durations),
            "avg_duration": sum(durations) / len(durations),
            "min_duration": min(durations),
            "max_duration": max(durations),
        }
