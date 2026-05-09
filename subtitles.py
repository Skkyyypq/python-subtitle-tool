#!/usr/bin/env python3
"""
Production-ready CLI инструмент для генерации субтитров с переводом.
Полный pipeline: audio extraction → VAD → ASR → translation → export
"""

import argparse
import json
import logging
import re
import subprocess
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from analyzer import AudioAnalyzer
from cache import Cache
from postprocess import SubtitlePostProcessor
from segmenter import Segmenter
from tqdm import tqdm
from translator import SubtitleTranslator
from vad import SileroVAD, WhisperVAD, extract_audio
from whisper_engine import create_whisper_engine

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler("subtitles.log")],
)
logger = logging.getLogger(__name__)


class SubtitlePipeline:
    """Главный pipeline для генерации субтитров."""

    def __init__(
        self,
        vad_mode: str = "silero",
        model_size: str = "large-v3-turbo",
        enable_two_pass: bool = False,
        enable_cache: bool = True,
        batch_size: int = 4,
        device: str = "auto",
        pro_mode: bool = False,
    ):
        """
        Инициализация pipeline.

        Args:
            vad_mode: "silero", "whisper", "off"
            model_size: Размер Whisper модели
            enable_two_pass: Включить 2-pass систему
            enable_cache: Включить кэширование
            batch_size: Размер батча для ASR
            device: "cuda", "cpu", "auto"
            pro_mode: Включить все продвинутые фичи
        """
        logger.info("Initializing SubtitlePipeline")

        # Pro-mode settings
        if pro_mode:
            vad_mode = "silero"
            enable_two_pass = True
            enable_cache = True
            logger.info("Pro-mode enabled")

        # Cache
        self.cache = Cache(enabled=enable_cache)

        # VAD
        self.vad_mode = vad_mode
        self.vad = None
        if vad_mode == "silero":
            self.vad = SileroVAD(device=device if device != "auto" else None)
            logger.info("VAD: Silero")
        elif vad_mode == "whisper":
            logger.info("VAD: Whisper (will be initialized with ASR)")
        else:
            logger.info("VAD: Disabled")

        # Segmenter
        self.segmenter = Segmenter(
            min_segment_length=0.5,
            max_segment_length=15.0,
            gap_merge_threshold=1.0,
            padding=0.2,
        )

        # Whisper ASR
        self.whisper = create_whisper_engine(
            model_size=model_size,
            enable_two_pass=enable_two_pass,
            device=device,
        )
        self.batch_size = batch_size  # Сохраняем для использования

        # Whisper VAD if needed
        if vad_mode == "whisper":
            self.vad = WhisperVAD(self.whisper)

        # Analyzer
        self.analyzer = AudioAnalyzer() if pro_mode else None

        # Post-processor
        self.postprocessor = SubtitlePostProcessor()

        # Translator
        self.translator = None

        self.pro_mode = pro_mode

        logger.info(
            f"Pipeline initialized: model={model_size}, 2-pass={enable_two_pass}"
        )

    def process(
        self,
        input_path: Path,
        output_path: Path,
        source_lang: str = "auto",
        target_lang: Optional[str] = None,
        translator_backend: str = "google",
        show_progress: bool = True,
    ) -> Dict:
        """
        Полный pipeline обработки видео/аудио.

        Args:
            input_path: Путь к входному файлу
            output_path: Путь для сохранения субтитров
            source_lang: Язык источника или "auto"
            target_lang: Язык перевода (None = без перевода)
            translator_backend: Бэкенд перевода
            show_progress: Показывать прогресс

        Returns:
            Dict с результатами и статистикой
        """
        logger.info(f"Processing: {input_path}")

        results = {
            "input": str(input_path),
            "output": str(output_path),
            "stats": {},
            "segments": [],
        }

        try:
            # Step 1: Extract audio
            audio_path = self._extract_audio(input_path)
            logger.info(f"Audio extracted: {audio_path}")

            # Step 2: VAD
            vad_segments = self._run_vad(audio_path, show_progress)
            logger.info(f"VAD: {len(vad_segments)} segments")
            results["stats"]["vad_segments"] = len(vad_segments)

            # Step 3: Optimize segments
            optimized_segments = self._optimize_segments(vad_segments, audio_path)
            logger.info(f"Optimized: {len(optimized_segments)} segments")
            results["stats"]["optimized_segments"] = len(optimized_segments)

            # Step 4: ASR (Whisper)
            transcribed = self._transcribe(
                audio_path, optimized_segments, source_lang, show_progress
            )
            logger.info(f"Transcribed: {len(transcribed)} segments")
            results["stats"]["transcribed_segments"] = len(transcribed)

            # Step 5: Post-processing
            processed = self._postprocess(transcribed, show_progress)
            logger.info(f"Post-processed: {len(processed)} segments")

            # Step 6: Translation (if needed)
            if target_lang:
                translated = self._translate(
                    processed,
                    source_lang,
                    target_lang,
                    translator_backend,
                    show_progress,
                )
                logger.info(f"Translated: {len(translated)} segments")
                results["segments"] = translated
            else:
                results["segments"] = processed

            # Step 7: Export
            self._export(results["segments"], output_path)
            logger.info(f"Exported to: {output_path}")

            results["success"] = True
            results["stats"]["cache"] = self.cache.get_cache_stats()

        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            results["success"] = False
            results["error"] = str(e)

        return results

    def _extract_audio(self, input_path: Path) -> Path:
        """Извлекает аудио из видео."""
        return extract_audio(input_path)

    def _run_vad(self, audio_path: Path, show_progress: bool) -> List[Dict]:
        """Запускает VAD."""
        if self.vad is None:
            # No VAD - return full audio as one segment
            import torchaudio

            info = torchaudio.info(str(audio_path))
            duration = info.num_frames / info.sample_rate
            return [{"start": 0.0, "end": duration}]

        # Check cache
        vad_params = {"mode": self.vad_mode}
        cached = self.cache.load_vad(audio_path, vad_params)
        if cached:
            return cached

        # Run VAD
        segments = self.vad.detect_speech(audio_path)

        # Save to cache
        self.cache.save_vad(audio_path, vad_params, segments)

        return segments

    def _optimize_segments(self, segments: List[Dict], audio_path: Path) -> List[Dict]:
        """Оптимизирует сегменты."""
        import torchaudio

        info = torchaudio.info(str(audio_path))
        duration = info.num_frames / info.sample_rate

        return self.segmenter.process(segments, duration)

    def _transcribe(
        self, audio_path: Path, segments: List[Dict], language: str, show_progress: bool
    ) -> List[Dict]:
        """Транскрибирует сегменты."""
        results = []

        segments_iter: Any = segments
        if show_progress:
            segments_iter = tqdm(segments, desc="Transcribing")

        for seg in segments_iter:
            # Check cache
            asr_params = {"model": self.whisper.model_name, "language": language}
            cached = self.cache.load_asr(audio_path, seg, asr_params)

            if cached:
                results.append(cached)
                continue

            # Transcribe
            try:
                # Extract segment audio
                import torchaudio

                wav, sr = torchaudio.load(
                    str(audio_path),
                    frame_offset=int(seg["start"] * 16000),
                    num_frames=int((seg["end"] - seg["start"]) * 16000),
                )

                # Save temp segment
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    temp_path = Path(f.name)
                    torchaudio.save(temp_path, wav, sr)

                # Transcribe
                result = self.whisper.transcribe_segment(
                    str(temp_path), language=language if language != "auto" else None
                )

                # Clean up
                temp_path.unlink()

                # Convert to dict
                result_dict = {
                    "start": seg["start"],
                    "end": seg["end"],
                    "text": result.text,
                    "words": result.words,
                    "confidence": result.confidence,
                    "language": result.language,
                }

                # Save to cache
                self.cache.save_asr(audio_path, seg, asr_params, result_dict)

                results.append(result_dict)

            except Exception as e:
                logger.error(
                    f"Transcription failed for segment {seg['start']:.1f}s: {e}"
                )
                # Add empty result
                results.append(
                    {
                        "start": seg["start"],
                        "end": seg["end"],
                        "text": "",
                        "words": [],
                        "confidence": 0.0,
                        "language": "unknown",
                    }
                )

        return results

    def _postprocess(self, segments: List[Dict], show_progress: bool) -> List[Dict]:
        """Постобработка текста."""
        results = []

        segments_iter: Any = segments
        if show_progress:
            segments_iter = tqdm(segments, desc="Post-processing")

        for seg in segments_iter:
            try:
                processed = self.postprocessor.process(seg)
                results.append(processed)
            except Exception as e:
                logger.error(f"Post-processing failed: {e}")
                results.append(seg)

        return results

    def _translate(
        self,
        segments: List[Dict],
        source_lang: str,
        target_lang: str,
        backend: str,
        show_progress: bool,
    ) -> List[Dict]:
        """Переводит сегменты."""
        # Инициализируем translator с языками
        from translator import TranslatorType

        # Преобразуем backend в TranslatorType
        backend_map = {
            "google": TranslatorType.GOOGLE,
            "nllb": TranslatorType.NLLB,
            "helsinki": TranslatorType.HELSINKI,
        }
        translator_type = backend_map.get(backend, TranslatorType.GOOGLE)

        if (
            self.translator is None
            or self.translator.source_lang != source_lang
            or self.translator.target_lang != target_lang
        ):
            self.translator = SubtitleTranslator(
                source_lang=source_lang,
                target_lang=target_lang,
                primary_translator=translator_type,
                cache=self.cache,
            )

        if self.pro_mode:
            # Context translation - переводим каждый сегмент с контекстом
            results = []
            for i in range(len(segments)):
                result = self.translator.translate_with_context(segments, i)
                results.append(result)
        else:
            # Simple batch translation
            results = self.translator.translate_batch(segments)

        # После перевода добавляем line-breaking для переведённого текста
        for seg in results:
            trans_text = seg.get("translation", "")
            if trans_text and "lines" not in seg:
                seg["lines"] = self.postprocessor.line_breaker.split_into_lines(
                    trans_text
                )

        return results

    def _export(self, segments: List[Dict], output_path: Path):
        """Экспортирует субтитры."""
        ext = output_path.suffix.lower()

        if ext == ".srt":
            export_srt(segments, output_path)
        elif ext == ".vtt":
            export_vtt(segments, output_path)
        elif ext == ".json":
            export_json(segments, output_path)
        elif ext == ".txt":
            export_txt(segments, output_path)
        else:
            logger.warning(f"Unknown format {ext}, defaulting to SRT")
            export_srt(segments, output_path.with_suffix(".srt"))


def export_srt(segments: List[Dict], output_path: Path):
    """Экспортирует в SRT формат."""
    with open(output_path, "w", encoding="utf-8") as f:
        idx = 1
        for seg in segments:
            start = format_timestamp(seg["start"])
            end = format_timestamp(seg["end"])

            # Get text (translation if available, else original)
            text = seg.get("translation", seg.get("text", ""))

            # Get lines if available
            if "lines" in seg and seg["lines"]:
                text = "\n".join(seg["lines"])

            # Пропускаем пустые сегменты
            if not text.strip():
                continue

            f.write(f"{idx}\n")
            f.write(f"{start} --> {end}\n")
            f.write(f"{text}\n\n")
            idx += 1


def export_vtt(segments: List[Dict], output_path: Path):
    """Экспортирует в WebVTT формат."""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("WEBVTT\n\n")

        for seg in segments:
            start = format_timestamp(seg["start"], vtt=True)
            end = format_timestamp(seg["end"], vtt=True)

            text = seg.get("translation", seg.get("text", ""))
            if "lines" in seg and seg["lines"]:
                text = "\n".join(seg["lines"])

            # Пропускаем пустые сегменты
            if not text.strip():
                continue

            f.write(f"{start} --> {end}\n")
            f.write(f"{text}\n\n")


def export_json(segments: List[Dict], output_path: Path):
    """Экспортирует в JSON формат."""
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(segments, f, indent=2, ensure_ascii=False)


def export_txt(segments: List[Dict], output_path: Path):
    """Экспортирует в TXT формат."""
    with open(output_path, "w", encoding="utf-8") as f:
        for seg in segments:
            text = seg.get("translation", seg.get("text", ""))
            if text:
                f.write(f"{text}\n")


def format_timestamp(seconds: float, vtt: bool = False) -> str:
    """Форматирует timestamp для субтитров."""
    td = timedelta(seconds=seconds)
    hours = int(td.total_seconds() // 3600)
    minutes = int((td.total_seconds() % 3600) // 60)
    secs = int(td.total_seconds() % 60)
    millis = int((seconds % 1) * 1000)

    if vtt:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"
    else:
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def burn_subtitles(
    video_path: Path,
    subtitle_path: Path,
    output_path: Path,
    font_size: int = 24,
    font_color: str = "white",
    outline_color: str = "black",
    use_gpu: bool = True,
):
    """
    Запекает субтитры в видео.

    Args:
        video_path: Путь к видео
        subtitle_path: Путь к субтитрам (SRT)
        output_path: Путь для сохранения
        font_size: Размер шрифта
        font_color: Цвет текста
        outline_color: Цвет обводки
        use_gpu: Использовать GPU (h264_nvenc)
    """
    logger.info("Burning subtitles into video...")

    # FFmpeg subtitle filter на Windows ломает на путях с буквой диска (C:/...).
    # Решение: используем только имя файла + cwd=subtitle_dir при вызове subprocess.
    # Это работает на любой ОС без экранирования.
    subtitle_abs = subtitle_path.resolve()
    subtitle_dir = str(subtitle_abs.parent)  # рабочая директория для subprocess
    subtitle_name = subtitle_abs.name  # только имя файла — без пути

    # Subtitle filter
    subtitle_filter = (
        f"subtitles={subtitle_name}:force_style='"
        f"FontSize={font_size},"
        f"PrimaryColour=&H{color_to_hex(font_color)},"
        f"OutlineColour=&H{color_to_hex(outline_color)},"
        f"OutlineWidth=2,"
        f"MarginV=20'"
    )

    # Codec
    codec = "h264_nvenc" if use_gpu else "libx264"

    # FFmpeg command
    cmd = [
        "ffmpeg",
        "-i",
        str(video_path),
        "-vf",
        subtitle_filter,
        "-c:v",
        codec,
        "-c:a",
        "copy",
        "-y",
        str(output_path),
    ]

    try:
        subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            cwd=subtitle_dir,  # FFmpeg видит subtitle_name как локальный файл
        )
        logger.info(f"Video saved to: {output_path}")
    except subprocess.CalledProcessError as e:
        err = e.stderr.decode(errors="replace") if e.stderr else str(e)
        logger.error(f"FFmpeg failed: {err}")
        raise


def color_to_hex(color: str) -> str:
    """Конвертирует название цвета в hex для ASS."""
    colors = {
        "white": "FFFFFF",
        "black": "000000",
        "yellow": "00FFFF",
        "red": "0000FF",
        "green": "00FF00",
        "blue": "FF0000",
    }
    return colors.get(color.lower(), "FFFFFF")


def main():
    """Главная функция CLI."""
    parser = argparse.ArgumentParser(
        description="Production-ready subtitle generator with translation"
    )

    # Input/Output
    parser.add_argument("input", type=str, help="Input video/audio file")
    parser.add_argument("-o", "--output", type=str, help="Output subtitle file")

    # VAD
    parser.add_argument(
        "--vad-mode",
        choices=["silero", "whisper", "off"],
        default="silero",
        help="VAD mode",
    )

    # Languages
    parser.add_argument(
        "--languages",
        type=str,
        default="auto",
        help="Languages: source,target (e.g., ru,en)",
    )

    # Model
    parser.add_argument(
        "--model",
        choices=["tiny", "base", "small", "medium", "large-v3", "large-v3-turbo"],
        default="large-v3-turbo",
        help="Whisper model size",
    )

    # Mode
    parser.add_argument(
        "--mode",
        choices=["fast", "balanced", "quality"],
        default="balanced",
        help="Processing mode",
    )

    # Advanced
    parser.add_argument("--batch-size", type=int, default=4, help="Batch size for ASR")
    parser.add_argument("--two-pass", action="store_true", help="Enable 2-pass ASR")
    parser.add_argument(
        "--enable-cache", action="store_true", default=True, help="Enable caching"
    )
    parser.add_argument("--no-cache", action="store_true", help="Disable caching")
    parser.add_argument(
        "--fallback-translator",
        choices=["google", "nllb", "helsinki"],
        default="google",
        help="Fallback translator",
    )
    parser.add_argument("--pro-mode", action="store_true", help="Enable pro features")
    parser.add_argument("--device", choices=["cuda", "cpu", "auto"], default="auto")

    # Export
    parser.add_argument(
        "--export-format",
        choices=["srt", "vtt", "json", "txt"],
        default="srt",
        help="Export format",
    )
    parser.add_argument("--no-bake", action="store_true", help="Don't burn into video")

    args = parser.parse_args()

    # Parse languages
    if "," in args.languages:
        source_lang, target_lang = args.languages.split(",", 1)
    else:
        source_lang = args.languages
        target_lang = None

    # Apply mode presets
    if args.mode == "fast":
        args.model = "small"
        args.two_pass = False
        args.pro_mode = False
    elif args.mode == "quality":
        args.model = "large-v3"
        args.two_pass = True
        args.pro_mode = True

    # Input/Output paths
    input_path = Path(args.input)
    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        sys.exit(1)

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = input_path.with_suffix(f".{args.export_format}")

    # Cache
    enable_cache = args.enable_cache and not args.no_cache

    # Initialize pipeline
    logger.info("=== Auto-Subtitles ===")
    logger.info(f"Input: {input_path}")
    logger.info(f"Output: {output_path}")
    logger.info(f"Mode: {args.mode}")
    logger.info(f"Model: {args.model}")
    logger.info(f"VAD: {args.vad_mode}")
    logger.info(f"Languages: {source_lang} -> {target_lang or 'none'}")

    pipeline = SubtitlePipeline(
        vad_mode=args.vad_mode,
        model_size=args.model,
        enable_two_pass=args.two_pass,
        enable_cache=enable_cache,
        batch_size=args.batch_size,
        device=args.device,
        pro_mode=args.pro_mode,
    )

    # Process
    results = pipeline.process(
        input_path,
        output_path,
        source_lang=source_lang,
        target_lang=target_lang,
        translator_backend=args.fallback_translator,
        show_progress=True,
    )

    # Print results
    if results["success"]:
        logger.info("=== Success ===")
        logger.info(f"Segments: {len(results['segments'])}")
        logger.info(f"Output: {output_path}")

        if results.get("stats"):
            logger.info(f"Stats: {json.dumps(results['stats'], indent=2)}")

        # Burn subtitles if requested
        if not args.no_bake and input_path.suffix.lower() in [
            ".mp4",
            ".mkv",
            ".avi",
            ".mov",
        ]:
            try:
                burned_path = output_path.parent / f"{output_path.stem}_burned.mp4"
                burn_subtitles(
                    input_path, output_path, burned_path, use_gpu=(args.device != "cpu")
                )
                logger.info(f"Burned video: {burned_path}")
            except Exception as e:
                logger.error(f"Failed to burn subtitles: {e}")
    else:
        logger.error("=== Failed ===")
        logger.error(f"Error: {results.get('error', 'Unknown error')}")
        sys.exit(1)


if __name__ == "__main__":
    main()
