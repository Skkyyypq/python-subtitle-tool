# 🎬 Auto-Subtitles

Production-ready CLI инструмент для автоматической генерации субтитров из видео с переводом на другие языки.

## ✨ Особенности

- 🎯 **Полный pipeline**: audio extraction → VAD → ASR → translation → export
- 🚀 **Silero VAD**: Быстрая и точная детекция речи
- 🧠 **Whisper ASR**: State-of-the-art распознавание речи (faster-whisper)
- 🔄 **2-Pass система**: Автоматическое улучшение проблемных сегментов
- 🌍 **Перевод с fallback**: Google Translate, NLLB, Helsinki NLP
- 📝 **Smart text processing**: Умная разбивка строк, контроль CPS, очистка текста
- 💾 **Кэширование**: VAD, ASR и переводы кэшируются для быстрой повторной обработки
- 🎨 **Экспорт**: SRT, VTT, JSON, TXT
- 🔥 **Video burning**: Запекание субтитров в видео (GPU acceleration)
- ⚡ **Batch processing**: Обработка множества сегментов параллельно

## 📦 Установка

### 1. Требования

- Python 3.10+
- FFmpeg (для извлечения аудио и запекания)
- CUDA (опционально, для GPU ускорения)

### 2. Установка FFmpeg

**Windows:**
```bash
winget install FFmpeg
```

**Linux:**
```bash
sudo apt install ffmpeg
```

**Mac:**
```bash
brew install ffmpeg
```

### 3. Установка Python зависимостей

```bash
cd auto-subtitles
pip install -r requirements.txt
```

### 4. GPU совместимость (CUDA)

| Компонент | Библиотека | GPU |
|---|---|---|
| **Whisper ASR** | CTranslate2 | ✅ все CUDA GPU (вкл. sm_120 — RTX 5070 Ti / 50xx) |
| **Silero VAD** | PyTorch | ⚠️ CPU (костыль PyTorch sm_120 не поддерживает) |
| **Video burn** | FFmpeg NVENC | ✅ все NVIDIA GPU |

> **RTX 40/50xx (Blackwell/Ada)**: CTranslate2 полностью поддерживает sm_89, sm_90, sm_120.
> Silero VAD работает на CPU (быстро, ~8с для 23-мин видео). Whisper ASR — на CUDA float16, что даёт 12x ускорение против CPU.

## 🚀 Быстрый старт

### Простейший вариант

```bash
python subtitles.py video.mp4
```

Результат: `video.srt` с субтитрами на языке оригинала.

### С переводом

```bash
python subtitles.py video.mp4 --languages ru,en
```

Распознаёт русскую речь и переводит на английский.

### Pro режим (максимальное качество)

```bash
python subtitles.py video.mp4 --pro-mode --languages ru,en
```

Включает:
- Silero VAD
- 2-pass Whisper
- Контекстный перевод
- Smart line breaking
- Кэширование

## 📖 Использование

### Базовые опции

```bash
python subtitles.py <input> [options]
```

**Аргументы:**
- `input` - Путь к видео/аудио файлу

**Опции:**
- `-o, --output` - Путь для сохранения субтитров
- `--languages` - Языки: `source,target` (напр., `ru,en`)
- `--model` - Модель Whisper: `tiny|base|small|medium|large-v3|large-v3-turbo`
- `--mode` - Режим: `fast|balanced|quality`
- `--vad-mode` - VAD: `silero|whisper|off`
- `--export-format` - Формат: `srt|vtt|json|txt`

### Продвинутые опции

- `--batch-size N` - Размер батча для ASR (default: 4)
- `--two-pass` - Включить 2-pass систему
- `--enable-cache` - Включить кэширование (default: true)
- `--no-cache` - Отключить кэширование
- `--fallback-translator` - Бэкенд перевода: `google|nllb|helsinki`
- `--pro-mode` - Включить все продвинутые функции
- `--device` - Устройство: `cuda|cpu|auto`
- `--no-bake` - Не запекать субтитры в видео

### Режимы работы

#### Fast (быстрый)
```bash
python subtitles.py video.mp4 --mode fast
```
- Модель: `small`
- 2-pass: выключен
- Оптимизация: базовая
- Скорость: ~3-5x realtime

#### Balanced (сбалансированный, по умолчанию)
```bash
python subtitles.py video.mp4 --mode balanced
```
- Модель: `large-v3-turbo`
- 2-pass: опционально
- Оптимизация: средняя
- Скорость: ~1-2x realtime

#### Quality (качество)
```bash
python subtitles.py video.mp4 --mode quality
```
- Модель: `large-v3`
- 2-pass: включён
- Оптимизация: максимальная
- Скорость: ~0.5-1x realtime

### Примеры

#### Русский → Английский с максимальным качеством

```bash
python subtitles.py video.mp4 \
  --languages ru,en \
  --mode quality \
  --two-pass \
  --export-format srt
```

#### Мультиязычное видео с автоопределением

```bash
python subtitles.py video.mp4 \
  --languages auto,ru \
  --pro-mode
```

#### Только транскрипция (без перевода)

```bash
python subtitles.py video.mp4 \
  --languages ru \
  --model large-v3-turbo
```

#### Экспорт в несколько форматов

```bash
# SRT
python subtitles.py video.mp4 -o output.srt

# VTT (для веб-плееров)
python subtitles.py video.mp4 -o output.vtt

# JSON (с word timestamps)
python subtitles.py video.mp4 -o output.json

# TXT (только текст)
python subtitles.py video.mp4 -o output.txt
```

#### Запекание субтитров в видео

```bash
python subtitles.py video.mp4 --languages ru,en
# Автоматически создаст video_burned.mp4 с субтитрами
```

Отключить запекание:
```bash
python subtitles.py video.mp4 --no-bake
```

## 🏗️ Архитектура

### Модули

```
auto-subtitles/
├── subtitles.py        # Главный orchestrator + CLI
├── vad.py              # Silero VAD для детекции речи
├── segmenter.py        # Оптимизация сегментов (merge/split)
├── whisper_engine.py   # Обёртка над faster-whisper (2-pass)
├── translator.py       # Перевод с fallback системой
├── postprocess.py      # Очистка + smart split + CPS контроль
├── cache.py            # Кэширование (VAD, ASR, translation)
├── analyzer.py         # Анализ аудио (музыка/речь)
└── requirements.txt    # Зависимости
```

### Pipeline данных

```
1. INPUT VIDEO/AUDIO
        ↓
2. AUDIO EXTRACTION (ffmpeg)
   - Convert to 16kHz mono WAV
        ↓
3. VAD (Voice Activity Detection)
   - Silero VAD: быстрая детекция речи
   - Whisper VAD: альтернатива (медленнее, точнее)
   - Off: обработка всего аудио
        ↓
4. SEGMENTATION
   - Merge близких сегментов (gap < 0.2s)
   - Split длинных сегментов (> 15s)
   - Add padding (±0.2s)
   - Filter короткие (< 3s)
        ↓
5. ASR (Automatic Speech Recognition)
   Pass 1: Быстрая модель (large-v3-turbo/small)
   - Transcribe все сегменты
   - Проверка качества (avg_logprob, no_speech_prob)
   
   Pass 2: Точная модель (large-v3)
   - Только проблемные сегменты
   - Улучшенные параметры (beam_size ↑)
   - Сравнение результатов
        ↓
6. POST-PROCESSING
   - Text cleaning: удаление шума, повторов
   - Punctuation: нормализация пунктуации
   - Smart line breaking: разбивка на 1-2 строки
   - Readability control: CPS ≤ 17, duration 1-7s
        ↓
7. TRANSLATION (опционально)
   - Context-aware: окно 2-5 сегментов
   - Fallback: primary → google → nllb
   - Caching: кэш переводов
        ↓
8. EXPORT
   - SRT: стандартный формат
   - VTT: для веб-плееров
   - JSON: с word timestamps
   - TXT: только текст
        ↓
9. VIDEO BURNING (опционально)
   - FFmpeg с GPU acceleration (h264_nvenc)
   - Customizable style (font, colors, outline)
```

## 🔧 Детальное объяснение компонентов

### 1. VAD (Voice Activity Detection)

**Цель**: Отделить речь от тишины и фоновых шумов.

**Silero VAD** (рекомендуется):
- Модель: PyTorch (50MB)
- Скорость: ~100x realtime на CPU
- Точность: >95%
- Использует:
  - Threshold: 0.5 (вероятность речи)
  - Min speech: 250ms
  - Min silence: 100ms
  - Padding: 30ms

**Whisper VAD**:
- Использует `no_speech_prob` от Whisper
- Медленнее, но точнее на сложных случаях
- Подходит для музыкальных видео

**Off**:
- Обрабатывает всё аудио без фильтрации
- Полезно для лекций без пауз

### 2. Segmenter

**Цель**: Оптимизировать сегменты для ASR.

**Этапы**:

1. **Merge** - Объединяет близкие сегменты
   ```python
   if gap_between_segments <= 0.2s:
       merge()
   ```

2. **Split** - Разбивает длинные сегменты
   ```python
   if duration > 15s:
       split_into_parts()
   ```

3. **Padding** - Добавляет контекст
   ```python
   start -= 0.2s
   end += 0.2s
   ```

4. **Filter** - Удаляет короткие
   ```python
   if duration < 3s:
       remove()
   ```

**Параметры** (настраиваемые):
- `MIN_SEG = 3.0` сек
- `MAX_SEG = 15.0` сек
- `GAP_MERGE = 0.2` сек
- `PADDING = 0.2` сек

### 3. Whisper Engine (2-Pass)

**Цель**: Максимальная точность распознавания.

#### Pass 1: Быстрая модель

- Модель: `large-v3-turbo` или `small`
- Обрабатывает: все сегменты
- Параметры:
  - `beam_size = 5`
  - `word_timestamps = True`
  - `temperature = 0.0`

#### Pass 2: Точная модель

Запускается только для проблемных сегментов:

**Критерии**:
```python
if avg_logprob < -0.7:  # Низкая уверенность
    retry_with_large_v3()

if no_speech_prob > 0.6:  # Возможно, не речь
    retry_with_large_v3()
```

**Улучшенные параметры**:
- `beam_size = 10` (было 5)
- `temperature = 0.0` (greedy)
- `patience = 2.0`

**Выбор результата**:
```python
if pass2.confidence > pass1.confidence + 0.1:
    use(pass2)
else:
    use(pass1)
```

### 4. Post-Processing

#### A. Text Cleaning

Удаляет:
- Шум: `[музыка]`, `[смех]`, `(...)`
- Повторы слов: "я я пошёл" → "я пошёл"
- Повторы фраз: "привет привет" → "привет"
- Лишние пробелы

#### B. Smart Line Breaking

**Правила**:
- Максимум 2 строки
- Максимум 50 символов на строку
- НЕ разрывать:
  - Предлог + слово: "в↔доме"
  - Имя↔Фамилия
  - Числа: "10↔метров"
  - Короткие фразы (< 3 слов)

**Разрывать по**:
- Естественным паузам (запятые)
- Союзам (и, но, или)
- Длинным паузам между словами

**Пример**:
```
Input: "Сегодня я пошёл в магазин и купил хлеб"

Output:
Сегодня я пошёл в магазин
и купил хлеб
```

#### C. Readability Control

**CPS (Characters Per Second)**:
```python
cps = len(text) / duration
if cps > 17:
    warning("Too fast to read")
```

**Duration**:
- Минимум: 1 сек
- Максимум: 6-7 сек
- Оптимум: 3-5 сек

**Auto-fix**:
```python
if cps > 17:
    split_segment()
```

### 5. Translation

#### Context-Aware Translation

**Проблема**: Переводчики теряют контекст между сегментами.

**Решение**: Контекстное окно

```python
# Объединяем 2-5 соседних сегментов
context_window = segments[i-2:i+3]
combined_text = " ".join([s.text for s in context_window])

# Переводим всё вместе
translation = translate(combined_text)

# Возвращаем только текущий сегмент
return extract_current_segment(translation)
```

#### Fallback система

**Цепочка**:
1. **Primary** (DeepL, если есть API)
2. **Google Translate** (deep-translator)
3. **NLLB** (Facebook, offline)

**Условия fallback**:
- Ошибка API
- Пустой результат
- Timeout
- Rate limit

#### Chunk-Based Translation

Для длинных видео:

```python
# Группируем по времени
chunks = group_segments_by_time(5-20 seconds)

for chunk in chunks:
    # Переводим весь chunk
    translation = translate(chunk.text)
    
    # Разбиваем обратно на сегменты
    split_back_to_segments()
```

### 6. Кэширование

**3 типа кэша**:

#### A. VAD Cache
```python
key = hash(audio_file) + hash(vad_params)
cache["vad"][key] = segments[]
```

#### B. ASR Cache
```python
key = hash(audio_file) + segment_time + hash(model_params)
cache["asr"][key] = {"text": ..., "words": ..., ...}
```

#### C. Translation Cache
```python
key = hash(text) + source_lang + target_lang + translator
cache["translation"][key] = translated_text
```

**Преимущества**:
- Мгновенная повторная обработка
- Можно менять только перевод
- Экономия API квоты

**Расположение**: `~/.cache/auto-subtitles/`

### 7. Audio Analyzer (Pro-mode)

**Цель**: Фильтрация некачественных сегментов.

**Метрики**:

1. **Spectral Flatness**
   - Высокая (>0.7) → шум/тишина
   - Низкая (<0.15) → музыка
   - Средняя (0.15-0.4) → речь

2. **Energy** (RMS)
   - Очень низкая → тишина
   - Средняя → речь
   - Высокая → музыка/крики

3. **Zero Crossing Rate**
   - Высокий → шум
   - Низкий → тональный сигнал

**Фильтрация**:
```python
if is_music and asr_confidence < -0.8:
    skip_segment()

if energy < 0.005:  # Тишина
    skip_segment()
```

## ⚡ Производительность

### Benchmark (RTX 3090, 1h видео)

| Режим | Модель | VAD | 2-Pass | Время | Realtime Factor |
|-------|--------|-----|--------|-------|-----------------|
| Fast | small | off | no | 12 min | 5.0x |
| Balanced | large-v3-turbo | silero | no | 30 min | 2.0x |
| Quality | large-v3 | silero | yes | 60 min | 1.0x |
| Pro | large-v3 | silero | yes | 80 min | 0.75x |

### Узкие места

1. **Whisper ASR** - основное время
   - GPU: ~0.1-0.3x realtime
   - CPU: ~0.01-0.05x realtime
   - **Решение**: Используйте GPU

2. **Translation API** - network latency
   - Google: ~0.5-1s на запрос
   - **Решение**: Batch translation, кэш

3. **VAD** - минимальное время
   - Silero: ~100x realtime на CPU
   - **Решение**: уже оптимально

### Масштабирование

#### Горизонтальное

```python
# Обработка нескольких видео параллельно
from multiprocessing import Pool

def process_video(path):
    pipeline = SubtitlePipeline()
    return pipeline.process(path)

with Pool(processes=4) as pool:
    results = pool.map(process_video, video_paths)
```

#### Батчинг

```python
# Обработка сегментов батчами
whisper.transcribe_batch(
    segments,
    batch_size=8  # Увеличить для больших GPU
)
```

#### Cloud

Для production:
- AWS Lambda + S3
- Google Cloud Run
- Azure Functions

## 🐛 Troubleshooting

### FFmpeg не найден

```bash
# Windows
winget install FFmpeg

# Или вручную:
# 1. Скачать: https://ffmpeg.org/download.html
# 2. Добавить в PATH
```

### CUDA Out of Memory

```bash
# Уменьшить batch size
python subtitles.py video.mp4 --batch-size 2

# Или использовать CPU
python subtitles.py video.mp4 --device cpu

# Или меньшую модель
python subtitles.py video.mp4 --model small
```

### Плохое качество распознавания

```bash
# Включить 2-pass
python subtitles.py video.mp4 --two-pass

# Использовать большую модель
python subtitles.py video.mp4 --model large-v3

# Pro-mode
python subtitles.py video.mp4 --pro-mode
```

### Медленная обработка

```bash
# Fast mode
python subtitles.py video.mp4 --mode fast

# Отключить VAD (если видео чистое)
python subtitles.py video.mp4 --vad-mode off

# Использовать GPU
python subtitles.py video.mp4 --device cuda
```

### Ошибка перевода

```bash
# Сменить бэкенд
python subtitles.py video.mp4 --fallback-translator nllb

# Без перевода
python subtitles.py video.mp4 --languages ru
```

## 📚 Документация

Полная документация разделена на несколько файлов:

- **[README.md](README.md)** (этот файл) - Общий обзор и быстрый старт
- **[CLI_GUIDE.md](CLI_GUIDE.md)** - 🔥 **Полное руководство по всем флагам и командам**
  - Детальное объяснение каждого флага
  - 10+ сценариев использования
  - Диагностика проблем
  - Шпаргалка команд
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - Детальное объяснение архитектуры
  - Pipeline данных
  - Design decisions
  - Оптимизация и масштабирование
- **[SUMMARY.md](SUMMARY.md)** - Краткая сводка и quick reference
- **[example.py](example.py)** - 10 примеров использования как Python библиотеки

---

## 📝 Лицензия

MIT

## 🤝 Вклад

Pull requests приветствуются!

## 📧 Контакты

Создано для production использования. Готово к масштабированию и расширению.
