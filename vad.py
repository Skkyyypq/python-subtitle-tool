"""
Voice Activity Detection (VAD) с использованием Silero VAD.
Быстрая и точная детекция речи для предварительной сегментации.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import torch
import torchaudio

logger = logging.getLogger(__name__)


class SileroVAD:
    """Обёртка над Silero VAD для детекции речи."""

    def __init__(self, device: Optional[str] = None):
        """
        Инициализация Silero VAD.

        Args:
            device: Игнорируется. Silero VAD всегда работает на CPU,
                    так как PyTorch может не поддерживать новые GPU (sm_120+).
                    Тяжёлая транскрипция выполняется на CUDA через CTranslate2.
        """
        # Принудительно CPU — Silero VAD использует PyTorch,
        # который не поддерживает RTX 40/50xx (sm_120) в текущей версии.
        # CTranslate2 (faster-whisper) поддерживает sm_120 и запускается на CUDA.
        self.device = "cpu"

        logger.info(
            f"Initializing Silero VAD on cpu (forced — PyTorch sm_120 workaround)"
        )

        # Загружаем модель
        try:
            self.model, self.utils = self._load_model()
            logger.info("Silero VAD loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Silero VAD: {e}")
            raise

    def _load_model(self):
        """Загружает Silero VAD модель."""
        result = torch.hub.load(
            repo_or_dir="snakers4/silero-vad",
            model="silero_vad",
            force_reload=False,
            onnx=False,
        )
        # torch.hub.load возвращает tuple
        if isinstance(result, tuple):
            model, utils = result
        else:
            model = result
            utils = None

        # Явно фиксируем модель на CPU
        if hasattr(model, "to"):
            model = model.to("cpu")  # type: ignore

        return model, utils

    def detect_speech(
        self,
        audio_path: Path,
        threshold: float = 0.5,
        min_speech_duration_ms: int = 250,
        max_speech_duration_s: float = float("inf"),
        min_silence_duration_ms: int = 100,
        window_size_samples: int = 1536,
        speech_pad_ms: int = 30,
        return_seconds: bool = True,
    ) -> List[Dict[str, float]]:
        """
        Детектирует речь в аудио файле.

        Args:
            audio_path: Путь к аудио файлу
            threshold: Порог вероятности речи (0.0-1.0)
            min_speech_duration_ms: Минимальная длительность речевого сегмента (мс)
            max_speech_duration_s: Максимальная длительность речевого сегмента (сек)
            min_silence_duration_ms: Минимальная длительность тишины между сегментами (мс)
            window_size_samples: Размер окна для анализа (1536 для 16kHz)
            speech_pad_ms: Padding вокруг речевого сегмента (мс)
            return_seconds: Возвращать timestamps в секундах (иначе в сэмплах)

        Returns:
            List of {"start": float, "end": float}
        """
        logger.info(f"Running VAD on {audio_path.name}")

        try:
            # Загружаем аудио
            wav = self._read_audio(audio_path)

            if wav is None or len(wav) == 0:
                logger.warning(f"Empty audio file: {audio_path}")
                return []

            # Получаем timestamps
            if self.utils is None:
                raise RuntimeError("VAD utils не загружены")

            (get_speech_timestamps, _, read_audio, *_) = self.utils

            # wav уже на CPU, модель на CPU — всё согласовано
            speech_timestamps = get_speech_timestamps(
                wav,
                self.model,
                threshold=threshold,
                sampling_rate=16000,
                min_speech_duration_ms=min_speech_duration_ms,
                max_speech_duration_s=max_speech_duration_s,
                min_silence_duration_ms=min_silence_duration_ms,
                window_size_samples=window_size_samples,
                speech_pad_ms=speech_pad_ms,
                return_seconds=return_seconds,
            )

            # Конвертируем в наш формат
            segments = []
            for ts in speech_timestamps:
                segments.append({"start": float(ts["start"]), "end": float(ts["end"])})

            logger.info(f"VAD detected {len(segments)} speech segments")
            return segments

        except Exception as e:
            logger.error(f"VAD failed: {e}")
            return []

    def _read_audio(
        self, audio_path: Path, target_sr: int = 16000
    ) -> Optional[torch.Tensor]:
        """
        Загружает аудио файл и конвертирует в нужный формат.

        Args:
            audio_path: Путь к аудио файлу
            target_sr: Целевой sample rate

        Returns:
            Tensor с аудио или None при ошибке
        """
        try:
            # Загружаем с torchaudio
            wav, sr = torchaudio.load(str(audio_path))

            # Конвертируем в mono
            if wav.shape[0] > 1:
                wav = wav.mean(dim=0, keepdim=True)

            # Resample если нужно
            if sr != target_sr:
                resampler = torchaudio.transforms.Resample(sr, target_sr)
                wav = resampler(wav)

            # Squeeze до 1D
            wav = wav.squeeze(0)

            return wav

        except Exception as e:
            logger.error(f"Failed to read audio {audio_path}: {e}")
            return None

    def get_speech_probability(
        self, audio_path: Path, start: float, end: float
    ) -> float:
        """
        Вычисляет вероятность наличия речи в сегменте.

        Args:
            audio_path: Путь к аудио файлу
            start: Начало сегмента (секунды)
            end: Конец сегмента (секунды)

        Returns:
            Вероятность речи (0.0-1.0)
        """
        try:
            # Загружаем сегмент
            wav, sr = torchaudio.load(
                str(audio_path),
                frame_offset=int(start * 16000),
                num_frames=int((end - start) * 16000),
            )

            if wav.shape[0] > 1:
                wav = wav.mean(dim=0, keepdim=True)

            wav = wav.squeeze(0)

            if len(wav) == 0:
                return 0.0

            # Получаем вероятность
            with torch.no_grad():
                speech_prob = self.model(wav.unsqueeze(0).to(self.device), 16000).item()  # type: ignore

            return float(speech_prob)

        except Exception as e:
            logger.error(f"Failed to get speech probability: {e}")
            return 0.0


class WhisperVAD:
    """
    VAD через faster-whisper CTranslate2.
    Использует встроенный Silero VAD через CTranslate2 (работает на любом CUDA включая sm_120).
    """

    def __init__(self, whisper_model):
        """
        Инициализация Whisper VAD.

        Args:
            whisper_model: Экземпляр WhisperEngine (из whisper_engine.py)
        """
        self.model = whisper_model  # WhisperEngine instance
        logger.info("Whisper VAD initialized (CTranslate2 built-in Silero VAD)")

    def detect_speech(
        self,
        audio_path: Path,
        segment_length: float = 30.0,  # не используется в этой реализации
        no_speech_threshold: float = 0.6,  # не используется
    ) -> List[Dict[str, float]]:
        """
        Детектирует речь через faster-whisper с vad_filter=True.

        Внутри faster-whisper использует Silero VAD через CTranslate2 —
        поддерживает sm_120, в отличие от Silero VAD через PyTorch.

        Returns:
            List of {"start": float, "end": float}
        """
        logger.info(f"Running Whisper VAD on {audio_path.name}")

        try:
            # Получаем faster_whisper.WhisperModel напрямую
            fast_model = self.model.fast_model

            # Транскрибируем с vad_filter=True: faster-whisper запустит встроенный Silero VAD
            # и вернёт сегменты с точными timestamps
            segments_gen, _ = fast_model.transcribe(
                str(audio_path),
                language=None,
                vad_filter=True,
                vad_parameters={
                    "threshold": 0.5,
                    "min_speech_duration_ms": 250,
                    "min_silence_duration_ms": 200,
                    "speech_pad_ms": 400,
                },
                word_timestamps=False,
                beam_size=1,  # минимальный бим — нам важны только timestamps
                temperature=0.0,
            )

            # Потребляем генератор и собираем сегменты
            result = []
            for seg in segments_gen:
                result.append({"start": float(seg.start), "end": float(seg.end)})

            logger.info(f"Whisper VAD detected {len(result)} speech segments")
            return result

        except Exception as e:
            logger.error(f"Whisper VAD failed: {e}")
            return []


def extract_audio(
    input_path: Path,
    output_path: Optional[Path] = None,
    sample_rate: int = 16000,
    channels: int = 1,
) -> Path:
    """
    Извлекает аудио из видео или конвертирует аудио файл.

    Args:
        input_path: Путь к входному файлу (видео или аудио)
        output_path: Путь для сохранения. Если None, создаётся temp файл
        sample_rate: Sample rate (Hz)
        channels: Количество каналов (1=mono, 2=stereo)

    Returns:
        Путь к извлечённому аудио
    """
    import subprocess
    import tempfile

    if output_path is None:
        # Создаём временный файл
        fd, temp_path_str = tempfile.mkstemp(suffix=".wav")
        import os

        os.close(fd)
        output_path = Path(temp_path_str)

    logger.info(f"Extracting audio from {input_path.name}")

    try:
        # Используем ffmpeg для извлечения
        cmd = [
            "ffmpeg",
            "-i",
            str(input_path),
            "-vn",  # Без видео
            "-acodec",
            "pcm_s16le",  # PCM 16-bit
            "-ar",
            str(sample_rate),  # Sample rate
            "-ac",
            str(channels),  # Channels
            "-y",  # Overwrite
            str(output_path),
        ]

        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)

        logger.info(f"Audio extracted to {output_path}")
        return output_path

    except subprocess.CalledProcessError as e:
        logger.error(f"FFmpeg failed: {e.stderr.decode()}")
        raise
    except FileNotFoundError:
        logger.error("FFmpeg not found. Please install ffmpeg.")
        raise
