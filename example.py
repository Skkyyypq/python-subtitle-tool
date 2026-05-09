#!/usr/bin/env python3
"""
Примеры использования Auto-Subtitles как Python библиотеки.
"""

from pathlib import Path

from subtitles import SubtitlePipeline, burn_subtitles, export_srt


def example_basic():
    """Базовый пример: транскрипция без перевода."""
    print("=== Example 1: Basic Transcription ===")

    pipeline = SubtitlePipeline(
        vad_mode="silero", model_size="large-v3-turbo", enable_cache=True
    )

    results = pipeline.process(
        input_path=Path("video.mp4"),
        output_path=Path("video.srt"),
        source_lang="ru",
        target_lang=None,  # Без перевода
        show_progress=True,
    )

    print(f"Success: {results['success']}")
    print(f"Segments: {len(results['segments'])}")


def example_with_translation():
    """Пример с переводом."""
    print("=== Example 2: With Translation ===")

    pipeline = SubtitlePipeline(
        vad_mode="silero", model_size="large-v3-turbo", enable_cache=True
    )

    results = pipeline.process(
        input_path=Path("video.mp4"),
        output_path=Path("video_en.srt"),
        source_lang="ru",
        target_lang="en",
        translator_backend="google",
        show_progress=True,
    )

    print(f"Translated {len(results['segments'])} segments")


def example_pro_mode():
    """Пример с максимальным качеством (Pro-mode)."""
    print("=== Example 3: Pro Mode (Maximum Quality) ===")

    pipeline = SubtitlePipeline(
        pro_mode=True,  # Включает все лучшие фичи
        model_size="large-v3",
        enable_two_pass=True,
        device="cuda",
    )

    results = pipeline.process(
        input_path=Path("video.mp4"),
        output_path=Path("video_pro.srt"),
        source_lang="ru",
        target_lang="en",
        show_progress=True,
    )

    print("Pro-mode features:")
    print("- Silero VAD")
    print("- 2-pass Whisper (large-v3)")
    print("- Context-aware translation")
    print("- Audio analyzer")
    print("- Smart line breaking")


def example_fast_mode():
    """Пример быстрой обработки."""
    print("=== Example 4: Fast Mode ===")

    pipeline = SubtitlePipeline(
        vad_mode="off",  # Без VAD для скорости
        model_size="small",  # Маленькая модель
        enable_two_pass=False,
        batch_size=8,  # Больший batch
    )

    results = pipeline.process(
        input_path=Path("video.mp4"),
        output_path=Path("video_fast.srt"),
        source_lang="ru",
        show_progress=True,
    )

    print(f"Fast processing: {len(results['segments'])} segments")


def example_multiple_exports():
    """Пример экспорта в разные форматы."""
    print("=== Example 5: Multiple Export Formats ===")

    pipeline = SubtitlePipeline()

    results = pipeline.process(
        input_path=Path("video.mp4"), output_path=Path("temp.srt"), source_lang="ru"
    )

    if results["success"]:
        segments = results["segments"]

        # Экспорт в разные форматы
        export_srt(segments, Path("output.srt"))
        print("Exported: output.srt")

        from subtitles import export_json, export_txt, export_vtt

        export_vtt(segments, Path("output.vtt"))
        print("Exported: output.vtt")

        export_json(segments, Path("output.json"))
        print("Exported: output.json")

        export_txt(segments, Path("output.txt"))
        print("Exported: output.txt")


def example_with_burning():
    """Пример с запеканием субтитров в видео."""
    print("=== Example 6: Burn Subtitles into Video ===")

    # Сначала генерируем субтитры
    pipeline = SubtitlePipeline()
    results = pipeline.process(
        input_path=Path("video.mp4"),
        output_path=Path("subtitles.srt"),
        source_lang="ru",
        target_lang="en",
    )

    if results["success"]:
        # Запекаем в видео
        burn_subtitles(
            video_path=Path("video.mp4"),
            subtitle_path=Path("subtitles.srt"),
            output_path=Path("video_with_subs.mp4"),
            font_size=24,
            font_color="white",
            outline_color="black",
            use_gpu=True,
        )
        print("Video with burned subtitles: video_with_subs.mp4")


def example_batch_processing():
    """Пример пакетной обработки нескольких видео."""
    print("=== Example 7: Batch Processing ===")

    video_files = [Path("video1.mp4"), Path("video2.mp4"), Path("video3.mp4")]

    pipeline = SubtitlePipeline(
        model_size="large-v3-turbo",
        enable_cache=True,  # Кэш ускорит повторную обработку
    )

    for video in video_files:
        if not video.exists():
            print(f"Skipping {video} (not found)")
            continue

        output = video.with_suffix(".srt")
        print(f"Processing {video}...")

        results = pipeline.process(
            input_path=video,
            output_path=output,
            source_lang="ru",
            show_progress=False,  # Отключаем прогресс для batch
        )

        if results["success"]:
            print(f"✓ {output} ({len(results['segments'])} segments)")
        else:
            print(f"✗ {video} failed: {results.get('error')}")


def example_custom_configuration():
    """Пример с кастомной конфигурацией."""
    print("=== Example 8: Custom Configuration ===")

    # Создаём pipeline с custom параметрами
    from cache import Cache
    from segmenter import Segmenter

    # Custom cache directory
    cache = Cache(cache_dir=Path("./my_cache"), enabled=True)

    # Custom segmenter settings
    segmenter = Segmenter(
        min_segment_length=2.0,  # Короче минимум
        max_segment_length=20.0,  # Длиннее максимум
        gap_merge_threshold=0.3,  # Больший gap
        padding=0.3,  # Больше padding
    )

    print("Custom configuration applied")


def example_error_handling():
    """Пример обработки ошибок."""
    print("=== Example 9: Error Handling ===")

    pipeline = SubtitlePipeline()

    try:
        results = pipeline.process(
            input_path=Path("nonexistent.mp4"),
            output_path=Path("output.srt"),
            source_lang="ru",
        )

        if not results["success"]:
            print(f"Error: {results.get('error', 'Unknown error')}")

            # Можно попробовать с другими параметрами
            print("Retrying with different settings...")
            results = pipeline.process(
                input_path=Path("video.mp4"),
                output_path=Path("output.srt"),
                source_lang="ru",
            )

    except FileNotFoundError as e:
        print(f"File not found: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")


def example_statistics():
    """Пример получения статистики."""
    print("=== Example 10: Statistics ===")

    pipeline = SubtitlePipeline(enable_cache=True)

    results = pipeline.process(
        input_path=Path("video.mp4"),
        output_path=Path("output.srt"),
        source_lang="ru",
        target_lang="en",
    )

    if results["success"]:
        print("\nProcessing Statistics:")
        print(f"- VAD segments: {results['stats'].get('vad_segments', 0)}")
        print(f"- Optimized segments: {results['stats'].get('optimized_segments', 0)}")
        print(
            f"- Transcribed segments: {results['stats'].get('transcribed_segments', 0)}"
        )
        print(f"- Final segments: {len(results['segments'])}")

        # Cache stats
        cache_stats = results["stats"].get("cache", {})
        print(f"\nCache:")
        print(f"- VAD cached: {cache_stats.get('vad', 0)} entries")
        print(f"- ASR cached: {cache_stats.get('asr', 0)} entries")
        print(f"- Translation cached: {cache_stats.get('translation', 0)} entries")

        # Segment analysis
        if results["segments"]:
            avg_duration = sum(
                s["end"] - s["start"] for s in results["segments"]
            ) / len(results["segments"])
            print(f"\nSegments:")
            print(f"- Average duration: {avg_duration:.1f}s")
            print(
                f"- Total duration: {sum(s['end'] - s['start'] for s in results['segments']):.1f}s"
            )


if __name__ == "__main__":
    print("Auto-Subtitles - Examples\n")

    # Запустите нужный пример
    # example_basic()
    # example_with_translation()
    # example_pro_mode()
    # example_fast_mode()
    # example_multiple_exports()
    # example_with_burning()
    # example_batch_processing()
    # example_custom_configuration()
    # example_error_handling()
    example_statistics()
