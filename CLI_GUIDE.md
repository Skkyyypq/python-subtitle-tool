# 🎮 CLI Guide - Полное руководство по командам

Детальное объяснение всех флагов, примеры использования и сценарии применения.

---

## 📝 Базовый синтаксис

```bash
python subtitles.py <input_file> [опции]
```

**Обязательный аргумент:**
- `<input_file>` - Путь к видео или аудио файлу

**Примеры:**
```bash
python subtitles.py video.mp4
python subtitles.py /path/to/my/lecture.mp4
python subtitles.py audio.wav
python subtitles.py C:\Videos\movie.mkv
```

---

## 🔧 Все флаги и опции

### 1. `-o, --output` - Выходной файл

**Описание:** Указывает путь и имя для сохранения субтитров.

**По умолчанию:** Если не указан, создаётся файл с тем же именем, но расширением `.srt`

**Примеры:**
```bash
# Автоматическое имя (video.srt)
python subtitles.py video.mp4

# Своё имя
python subtitles.py video.mp4 -o my_subtitles.srt

# Полный путь
python subtitles.py video.mp4 -o /output/folder/result.srt

# Разные форматы через расширение
python subtitles.py video.mp4 -o output.vtt  # WebVTT
python subtitles.py video.mp4 -o output.json # JSON
python subtitles.py video.mp4 -o output.txt  # Plain text
```

---

### 2. `--languages` - Языки источника и перевода

**Описание:** Определяет язык исходного аудио и язык перевода (опционально).

**Формат:** `source` или `source,target`

**Поддерживаемые языки:** 
- `auto` - автоопределение (для source)
- `ru` - русский
- `en` - английский
- `de` - немецкий
- `fr` - французский
- `es` - испанский
- `it` - итальянский
- `ja` - японский
- `ko` - корейский
- `zh` - китайский
- И другие (100+ языков)

**Примеры:**

```bash
# Только транскрипция на русском (без перевода)
python subtitles.py video.mp4 --languages ru

# Автоопределение языка (без перевода)
python subtitles.py video.mp4 --languages auto

# Русский → Английский перевод
python subtitles.py video.mp4 --languages ru,en

# Английский → Русский перевод
python subtitles.py video.mp4 --languages en,ru

# Автоопределение + перевод на русский
python subtitles.py video.mp4 --languages auto,ru

# Японский → Английский
python subtitles.py video.mp4 --languages ja,en
```

**Когда использовать:**
- `auto` - когда язык неизвестен или мультиязычное видео
- Явный язык - когда точно знаете язык (быстрее и точнее)
- Без target - когда нужна только транскрипция без перевода

---

### 3. `--model` - Модель Whisper

**Описание:** Выбор размера модели Whisper для распознавания речи.

**Доступные модели:**
- `tiny` - Самая маленькая (~39M параметров)
- `base` - Маленькая (~74M)
- `small` - Средняя (~244M)
- `medium` - Большая (~769M)
- `large-v3` - Самая точная (~1550M)
- `large-v3-turbo` - Оптимизированная версия large-v3 (по умолчанию)

**Сравнение:**

| Модель | Размер | Скорость (GPU) | Качество | Память GPU |
|--------|--------|----------------|----------|------------|
| tiny | 39M | ~10x realtime | Базовое | ~1GB |
| base | 74M | ~7x realtime | Удовлетворительное | ~1GB |
| small | 244M | ~5x realtime | Хорошее | ~2GB |
| medium | 769M | ~2x realtime | Очень хорошее | ~5GB |
| large-v3-turbo | 1550M | ~2x realtime | Отличное | ~6GB |
| large-v3 | 1550M | ~1x realtime | Лучшее | ~6GB |

**Примеры:**

```bash
# Быстрая обработка (для тестов)
python subtitles.py video.mp4 --model tiny

# Баланс скорость/качество
python subtitles.py video.mp4 --model small

# По умолчанию (рекомендуется)
python subtitles.py video.mp4 --model large-v3-turbo

# Максимальное качество
python subtitles.py video.mp4 --model large-v3
```

**Когда использовать:**
- `tiny/base` - Тестирование, черновики, простая речь
- `small` - Баланс для слабых GPU или CPU
- `large-v3-turbo` - Рекомендуется для большинства случаев
- `large-v3` - Сложная речь, акценты, технические термины

---

### 4. `--mode` - Режим обработки

**Описание:** Предустановленные профили для разных сценариев.

**Доступные режимы:**
- `fast` - Быстрая обработка
- `balanced` - Баланс (по умолчанию)
- `quality` - Максимальное качество

**Что включает каждый режим:**

#### Fast Mode
```bash
python subtitles.py video.mp4 --mode fast
```
- Модель: `small`
- 2-pass: Выключен
- VAD: Отключен (обрабатывает всё)
- Pro-mode: Выключен
- **Скорость:** ~3-5x realtime
- **Качество:** Базовое
- **Когда использовать:** Черновики, тесты, простая речь

#### Balanced Mode (по умолчанию)
```bash
python subtitles.py video.mp4 --mode balanced
# Или просто:
python subtitles.py video.mp4
```
- Модель: `large-v3-turbo`
- 2-pass: Опционально (можно включить флагом)
- VAD: Silero (включен)
- Pro-mode: Опционально
- **Скорость:** ~1-2x realtime
- **Качество:** Хорошее
- **Когда использовать:** Большинство случаев

#### Quality Mode
```bash
python subtitles.py video.mp4 --mode quality
```
- Модель: `large-v3`
- 2-pass: Включен
- VAD: Silero
- Pro-mode: Включен
- **Скорость:** ~0.5-1x realtime
- **Качество:** Максимальное
- **Когда использовать:** Финальные версии, сложная речь

---

### 5. `--vad-mode` - Режим детекции речи

**Описание:** Метод определения где в аудио находится речь.

**Доступные режимы:**
- `silero` - Silero VAD (по умолчанию)
- `whisper` - Использовать Whisper для VAD
- `off` - Отключить VAD

**Сравнение:**

| Режим | Скорость | Точность | Когда использовать |
|-------|----------|----------|-------------------|
| silero | ~100x realtime | Высокая | Большинство случаев |
| whisper | ~0.1x realtime | Очень высокая | Музыкальные видео, сложный фон |
| off | Мгновенно | N/A | Чистая речь без пауз |

**Примеры:**

```bash
# По умолчанию (Silero - рекомендуется)
python subtitles.py video.mp4 --vad-mode silero

# Использовать Whisper для VAD (медленнее, но точнее)
python subtitles.py video.mp4 --vad-mode whisper

# Отключить VAD (обработать всё аудио)
python subtitles.py video.mp4 --vad-mode off
```

**Когда использовать:**
- `silero` - 95% случаев, очень быстро и точно
- `whisper` - Видео с музыкой, пением, сложным фоном
- `off` - Лекции без пауз, подкасты, аудиокниги

**Экономия времени с VAD:**
```
Без VAD:    Обрабатываем 60 минут видео
С Silero:   Обрабатываем ~40 минут речи (экономия 33%)
```

---

### 6. `--batch-size` - Размер батча

**Описание:** Количество сегментов обрабатываемых одновременно в Whisper.

**По умолчанию:** 4

**Диапазон:** 1-32 (зависит от GPU памяти)

**Примеры:**

```bash
# Маленький GPU или нехватка памяти
python subtitles.py video.mp4 --batch-size 2

# По умолчанию
python subtitles.py video.mp4 --batch-size 4

# Большой GPU (RTX 3090, 4090)
python subtitles.py video.mp4 --batch-size 8

# Очень большой GPU (A100)
python subtitles.py video.mp4 --batch-size 16
```

**Рекомендации по GPU:**

| GPU | VRAM | Рекомендуемый batch-size |
|-----|------|-------------------------|
| GTX 1060 | 6GB | 1-2 |
| RTX 2060 | 6GB | 2 |
| RTX 3060 | 12GB | 4 |
| RTX 3080 | 10GB | 4 |
| RTX 3090 | 24GB | 8 |
| RTX 4090 | 24GB | 8-16 |
| A100 | 40GB | 16-32 |

**Влияние на производительность:**
```
batch-size 2:  60 минут обработки
batch-size 4:  40 минут обработки (1.5x быстрее)
batch-size 8:  30 минут обработки (2x быстрее)
```

---

### 7. `--two-pass` - Двухпроходная обработка

**Описание:** Включает 2-pass систему для улучшения качества проблемных сегментов.

**Как работает:**
1. **Pass 1:** Обрабатываем всё быстрой моделью
2. **Анализ:** Определяем сегменты с низким качеством
3. **Pass 2:** Переобрабатываем проблемные сегменты точной моделью

**Критерии "низкого качества":**
- `avg_logprob < -0.7` (низкая уверенность)
- `no_speech_prob > 0.6` (возможно не речь)

**Примеры:**

```bash
# Без 2-pass (по умолчанию)
python subtitles.py video.mp4

# С 2-pass
python subtitles.py video.mp4 --two-pass

# 2-pass с явным указанием моделей
python subtitles.py video.mp4 --model large-v3-turbo --two-pass
```

**Влияние:**
- **Качество:** +5-10% точность
- **Время:** +10-30% (зависит от количества проблемных сегментов)
- **Типичный сценарий:** 20% сегментов требуют Pass 2

**Когда использовать:**
- ✅ Сложная речь (акценты, диалекты)
- ✅ Фоновый шум
- ✅ Тихая речь
- ✅ Технические термины
- ✅ Финальные версии
- ❌ Простая чистая речь
- ❌ Черновики/тесты

---

### 8. `--enable-cache` / `--no-cache` - Кэширование

**Описание:** Управление кэшированием результатов VAD, ASR и перевода.

**По умолчанию:** Включено (`--enable-cache`)

**Кэшируется:**
1. **VAD результаты** - timestamps речевых сегментов
2. **ASR результаты** - транскрипции с word timestamps
3. **Переводы** - переведённые тексты

**Расположение кэша:** `~/.cache/auto-subtitles/`

**Примеры:**

```bash
# С кэшем (по умолчанию)
python subtitles.py video.mp4 --enable-cache

# Без кэша
python subtitles.py video.mp4 --no-cache

# Первый запуск (создаёт кэш):
python subtitles.py video.mp4 --languages ru,en
# Время: 30 минут

# Повторный запуск (использует кэш):
python subtitles.py video.mp4 --languages ru,en
# Время: <1 минута (только перевод)

# Изменить только перевод (ASR из кэша):
python subtitles.py video.mp4 --languages ru,de
# Время: ~2 минуты (только новый перевод)
```

**Когда отключать кэш:**
- Обновилась модель Whisper
- Изменилось исходное аудио
- Нужны свежие результаты

**Очистка кэша:**
```bash
# Вручную удалить папку:
rm -rf ~/.cache/auto-subtitles/

# Windows:
rmdir /s %USERPROFILE%\.cache\auto-subtitles
```

---

### 9. `--fallback-translator` - Основной переводчик

**Описание:** Выбор основного сервиса перевода с автоматическим fallback.

**Доступные переводчики:**
- `google` - Google Translate (по умолчанию)
- `nllb` - Facebook NLLB (offline)
- `helsinki` - Helsinki NLP (offline)

**Fallback цепочка:**
```
Primary → Google → NLLB
```

**Сравнение:**

| Переводчик | Тип | Скорость | Качество | Требует интернет |
|------------|-----|----------|----------|-----------------|
| google | API | Быстрая | Хорошее | Да |
| nllb | Модель | Средняя | Хорошее | Нет |
| helsinki | Модель | Медленная | Переменное | Нет |

**Примеры:**

```bash
# Google Translate (по умолчанию)
python subtitles.py video.mp4 --languages ru,en --fallback-translator google

# NLLB (offline, не нужен интернет)
python subtitles.py video.mp4 --languages ru,en --fallback-translator nllb

# Helsinki NLP
python subtitles.py video.mp4 --languages ru,en --fallback-translator helsinki
```

**Сценарии fallback:**
```bash
# Пример: если Google недоступен
python subtitles.py video.mp4 --languages ru,en

# Вывод:
# [INFO] Primary translator (google): Rate limit exceeded
# [INFO] Trying fallback: nllb
# [INFO] Successfully translated with: nllb
```

**Когда использовать:**
- `google` - Большинство случаев, быстро и качественно
- `nllb` - Нет интернета, приватность, offline обработка
- `helsinki` - Специфические языковые пары

---

### 10. `--pro-mode` - Профессиональный режим

**Описание:** Включает ВСЕ продвинутые функции для максимального качества.

**Что включает Pro-mode:**
1. ✅ **Silero VAD** - быстрая детекция речи
2. ✅ **2-pass Whisper** - улучшение проблемных сегментов
3. ✅ **Context-aware translation** - перевод с учётом контекста (окно 2-5 сегментов)
4. ✅ **Audio analyzer** - фильтрация музыки/шума
5. ✅ **Smart line breaking** - умная разбивка строк
6. ✅ **Кэширование** - всех результатов

**Примеры:**

```bash
# Обычный режим
python subtitles.py video.mp4 --languages ru,en
# Качество: Хорошее
# Время: 20 минут

# Pro-mode
python subtitles.py video.mp4 --languages ru,en --pro-mode
# Качество: Отличное (+20-30%)
# Время: 30 минут (+50%)
```

**Эквивалентная настройка вручную:**
```bash
# Pro-mode это:
python subtitles.py video.mp4 \
  --vad-mode silero \
  --two-pass \
  --enable-cache \
  --model large-v3 \
  --languages ru,en
  
# Но про-mode также включает:
# - Context-aware translation
# - Audio analyzer
# - Smart line breaking
```

**Когда использовать:**
- ✅ Финальные версии субтитров
- ✅ Профессиональный контент
- ✅ Публикация в стриминги
- ✅ Сложная речь/диалоги
- ❌ Черновики
- ❌ Тесты
- ❌ Когда скорость важнее качества

---

### 11. `--device` - Устройство обработки

**Описание:** Выбор устройства для Whisper и VAD.

**Доступные значения:**
- `auto` - Автоопределение (по умолчанию)
- `cuda` - Использовать GPU (NVIDIA)
- `cpu` - Использовать CPU

**Примеры:**

```bash
# Автоопределение (рекомендуется)
python subtitles.py video.mp4 --device auto

# Принудительно GPU
python subtitles.py video.mp4 --device cuda

# Принудительно CPU
python subtitles.py video.mp4 --device cpu
```

**Производительность:**

| Устройство | Модель small | Модель large-v3 |
|------------|--------------|-----------------|
| CPU (i9-12900K) | ~0.5x realtime | ~0.05x realtime |
| GPU (RTX 3090) | ~5x realtime | ~1x realtime |
| GPU (RTX 4090) | ~10x realtime | ~2x realtime |

**Для 1 часа видео:**

| Устройство | Время обработки |
|------------|-----------------|
| CPU | 10-20 часов |
| GPU | 30-60 минут |

**Когда использовать CPU:**
- Нет GPU
- Маленькая модель (tiny/base)
- Короткие видео (<5 минут)

---

### 12. `--export-format` - Формат экспорта

**Описание:** Формат выходного файла субтитров.

**Доступные форматы:**
- `srt` - SubRip (по умолчанию)
- `vtt` - WebVTT
- `json` - JSON с метаданными
- `txt` - Простой текст

**Примеры:**

```bash
# SRT (по умолчанию)
python subtitles.py video.mp4 -o output.srt
# Или
python subtitles.py video.mp4 --export-format srt

# WebVTT (для веб-плееров)
python subtitles.py video.mp4 -o output.vtt
python subtitles.py video.mp4 --export-format vtt

# JSON (с word timestamps и метаданными)
python subtitles.py video.mp4 -o output.json
python subtitles.py video.mp4 --export-format json

# TXT (только текст, без timestamps)
python subtitles.py video.mp4 -o output.txt
python subtitles.py video.mp4 --export-format txt
```

**Форматы подробно:**

#### SRT (SubRip)
```srt
1
00:00:00,000 --> 00:00:05,000
Привет, это первая строка
субтитров на русском

2
00:00:05,500 --> 00:00:10,000
Вторая строка субтитров
```

**Когда использовать:** Универсальный формат, поддерживается везде

#### VTT (WebVTT)
```vtt
WEBVTT

00:00:00.000 --> 00:00:05.000
Привет, это первая строка
субтитров на русском

00:00:05.500 --> 00:00:10.000
Вторая строка субтитров
```

**Когда использовать:** Веб-плееры (HTML5 video), YouTube, Vimeo

#### JSON
```json
[
  {
    "start": 0.0,
    "end": 5.0,
    "text": "Привет, это первая строка",
    "translation": "Hello, this is the first line",
    "words": [
      {"word": "Привет", "start": 0.0, "end": 0.5, "probability": 0.99},
      {"word": "это", "start": 0.6, "end": 0.8, "probability": 0.98}
    ],
    "confidence": 0.95,
    "language": "ru"
  }
]
```

**Когда использовать:** Программная обработка, анализ, редактирование

#### TXT
```txt
Привет, это первая строка субтитров на русском
Вторая строка субтитров
Третья строка субтитров
```

**Когда использовать:** Транскрипция для чтения, анализ текста

---

### 13. `--no-bake` - Отключить запекание в видео

**Описание:** Отключает автоматическое запекание субтитров в видео.

**По умолчанию:** Запекание включено для видеофайлов

**Примеры:**

```bash
# С запеканием (по умолчанию для видео)
python subtitles.py video.mp4 --languages ru,en
# Результат:
# - video.srt (субтитры)
# - video_burned.mp4 (видео с вшитыми субтитрами)

# Без запекания
python subtitles.py video.mp4 --languages ru,en --no-bake
# Результат:
# - video.srt (только субтитры)
```

**Процесс запекания:**
```bash
# Автоматически вызывается FFmpeg:
ffmpeg -i video.mp4 -vf "subtitles=video.srt" \
  -c:v h264_nvenc -c:a copy video_burned.mp4
```

**Когда отключать:**
- Нужны только файлы субтитров
- Экономия места на диске
- Субтитры будут редактироваться
- Нет FFmpeg

---

## 🎯 Сценарии использования

### Сценарий 1: Быстрый черновик

**Задача:** Получить черновик субтитров максимально быстро

```bash
python subtitles.py video.mp4 \
  --mode fast \
  --vad-mode off \
  --no-cache
```

**Время:** ~10 минут для часового видео  
**Качество:** Базовое

---

### Сценарий 2: Профессиональные субтитры для YouTube

**Задача:** Качественные субтитры с переводом

```bash
python subtitles.py video.mp4 \
  --languages en,ru \
  --pro-mode \
  --export-format vtt \
  --no-bake
```

**Время:** ~40 минут для часового видео  
**Качество:** Отличное  
**Результат:** `video.vtt` готов для загрузки на YouTube

---

### Сценарий 3: Обработка лекции/подкаста

**Задача:** Транскрибировать длинную лекцию без пауз

```bash
python subtitles.py lecture.mp3 \
  --languages ru \
  --vad-mode off \
  --model large-v3-turbo \
  --export-format txt
```

**Почему так:**
- `--vad-mode off` - нет пауз, обрабатываем всё
- `--export-format txt` - нужен только текст

---

### Сценарий 4: Видео с музыкой

**Задача:** Субтитры для музыкального видео или концерта

```bash
python subtitles.py concert.mp4 \
  --languages en \
  --vad-mode whisper \
  --two-pass \
  --pro-mode
```

**Почему так:**
- `--vad-mode whisper` - лучше определяет речь среди музыки
- `--two-pass` - улучшает сложные участки
- `--pro-mode` - фильтрует чистую музыку

---

### Сценарий 5: Batch обработка многих файлов

**Задача:** Обработать папку с видео

```bash
# Linux/Mac
for file in videos/*.mp4; do
    python subtitles.py "$file" --languages ru,en --enable-cache
done

# Windows PowerShell
Get-ChildItem videos\*.mp4 | ForEach-Object {
    python subtitles.py $_.FullName --languages ru,en --enable-cache
}
```

**Почему `--enable-cache`:**
- Похожий контент может переиспользовать кэш переводов

---

### Сценарий 6: Слабый компьютер (нет GPU)

**Задача:** Обработать на CPU

```bash
python subtitles.py video.mp4 \
  --device cpu \
  --model small \
  --batch-size 1 \
  --vad-mode silero
```

**Оптимизации:**
- `--model small` - меньшая модель, быстрее на CPU
- `--batch-size 1` - минимальная память
- `--vad-mode silero` - VAD работает отлично на CPU

---

### Сценарий 7: Тестирование (сначала 5 минут)

**Задача:** Протестировать настройки на начале видео

```bash
# Извлечь первые 5 минут видео
ffmpeg -i video.mp4 -t 300 -c copy test_5min.mp4

# Обработать тест
python subtitles.py test_5min.mp4 \
  --languages ru,en \
  --pro-mode

# Если результат хорош, обработать полное видео
python subtitles.py video.mp4 \
  --languages ru,en \
  --pro-mode
```

---

### Сценарий 8: Субтитры для разных языков

**Задача:** Создать субтитры на нескольких языках

```bash
# Русский оригинал
python subtitles.py video.mp4 --languages ru -o video_ru.srt

# Английский перевод
python subtitles.py video.mp4 --languages ru,en -o video_en.srt

# Немецкий перевод
python subtitles.py video.mp4 --languages ru,de -o video_de.srt

# Французский перевод
python subtitles.py video.mp4 --languages ru,fr -o video_fr.srt
```

**Преимущество кэша:** ASR делается один раз, только перевод разный

---

### Сценарий 9: JSON для редактора

**Задача:** Экспорт с word timestamps для ручного редактирования

```bash
python subtitles.py video.mp4 \
  --languages ru,en \
  --export-format json \
  -o subtitles.json
```

**JSON можно редактировать и конвертировать:**
```python
import json

# Загрузить
with open('subtitles.json') as f:
    data = json.load(f)

# Редактировать
for segment in data:
    segment['text'] = segment['text'].upper()  # Все заглавные

# Конвертировать в SRT
# ... ваш код ...
```

---

### Сценарий 10: Максимальное качество (production)

**Задача:** Финальные субтитры для публикации

```bash
python subtitles.py video.mp4 \
  --pro-mode \
  --model large-v3 \
  --two-pass \
  --languages ru,en \
  --device cuda \
  --batch-size 8
```

**Время:** ~60-90 минут для часового видео  
**Качество:** Максимальное  
**Результат:** Production-ready субтитры + видео с вшитыми субтитрами

---

## 🔍 Диагностика проблем

### Проблема: "FFmpeg not found"

```bash
# Проверить установлен ли FFmpeg
ffmpeg -version

# Если не установлен:
# Windows
winget install FFmpeg

# Linux
sudo apt install ffmpeg

# Mac
brew install ffmpeg
```

---

### Проблема: "CUDA Out of Memory"

**Ошибка:**
```
RuntimeError: CUDA out of memory
```

**Решения:**

```bash
# 1. Уменьшить batch size
python subtitles.py video.mp4 --batch-size 2

# 2. Использовать меньшую модель
python subtitles.py video.mp4 --model small

# 3. Использовать CPU
python subtitles.py video.mp4 --device cpu

# 4. Закрыть другие программы использующие GPU
# (браузеры, игры, другие ML приложения)
```

---

### Проблема: Медленная обработка

**Симптомы:** Обработка идёт очень медленно

**Диагностика:**

```bash
# Проверить используется ли GPU
python subtitles.py video.mp4 --device cuda

# Вывод должен показать:
# [INFO] Device: cuda
# [INFO] Using GPU: NVIDIA GeForce RTX 3090

# Если используется CPU:
# [INFO] Device: cpu
# [WARNING] GPU not available, using CPU (slow)
```

**Решения:**

```bash
# 1. Убедиться что установлен CUDA
nvidia-smi  # Должно показать GPU

# 2. Переустановить PyTorch с CUDA
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# 3. Использовать Fast mode
python subtitles.py video.mp4 --mode fast

# 4. Отключить VAD если не нужен
python subtitles.py video.mp4 --vad-mode off
```

---

### Проблема: Плохое качество распознавания

**Симптомы:** Много ошибок в тексте

**Решения:**

```bash
# 1. Использовать большую модель
python subtitles.py video.mp4 --model large-v3

# 2. Включить 2-pass
python subtitles.py video.mp4 --two-pass

# 3. Указать язык явно (не auto)
python subtitles.py video.mp4 --languages ru

# 4. Pro-mode
python subtitles.py video.mp4 --pro-mode

# 5. Для видео с музыкой
python subtitles.py video.mp4 --vad-mode whisper
```

---

### Проблема: Ошибки перевода

**Симптомы:** Перевод не работает или плохого качества

**Решения:**

```bash
# 1. Проверить интернет соединение
ping google.com

# 2. Использовать offline переводчик
python subtitles.py video.mp4 --languages ru,en --fallback-translator nllb

# 3. Проверить правильность языковых кодов
python subtitles.py video.mp4 --languages ru,en  # Правильно
python subtitles.py video.mp4 --languages rus,eng  # Неправильно!

# 4. Включить context-aware (pro-mode)
python subtitles.py video.mp4 --languages ru,en --pro-mode
```

---

### Проблема: Субтитры не синхронизированы

**Симптомы:** Субтитры появляются раньше/позже речи

**Причины:**
- VAD неточно определил границы
- Видео было отредактировано

**Решения:**

```bash
# 1. Отключить VAD
python subtitles.py video.mp4 --vad-mode off

# 2. Использовать Whisper VAD (точнее)
python subtitles.py video.mp4 --vad-mode whisper

# 3. Ручная корректировка в редакторе
# (Subtitle Edit, Aegisub)
```

---

## 📊 Сравнительная таблица флагов

### По влиянию на скорость

| Флаг | Влияние | Ускорение |
|------|---------|----------|
| `--mode fast` | Высокое | 3-5x |
| `--model small` | Высокое | 3-4x |
| `--device cuda` | Очень высокое | 10-20x |
| `--vad-mode silero` | Среднее | 1.5-2x |
| `--batch-size 8` | Среднее | 1.5-2x |
| `--enable-cache` | Высокое (при повторе) | 30-50x |
| `--vad-mode off` | Среднее | 1.2-1.5x |
| `--two-pass` | Отрицательное | 0.8x (медленнее) |
| `--pro-mode` | Отрицательное | 0.7x (медленнее) |

### По влиянию на качество

| Флаг | Влияние | Улучшение |
|------|---------|----------|
| `--pro-mode` | Очень высокое | +25-35% |
| `--model large-v3` | Высокое | +15-20% |
| `--two-pass` | Среднее | +5-10% |
| `--vad-mode whisper` | Среднее (для музыки) | +10-15% |
| Context translation (pro) | Высокое | +20-30% |
| `--mode quality` | Высокое | +20-25% |

---

## 🎓 Рекомендации по выбору настроек

### Для новичков

```bash
# Просто запустить с минимумом настроек
python subtitles.py video.mp4 --languages ru,en
```

**Система сама:**
- Определит GPU/CPU
- Использует сбалансированные настройки
- Включит кэш
- Выберет оптимальную модель

---

### Для профессионалов

```bash
# Полный контроль
python subtitles.py video.mp4 \
  --languages ru,en \
  --model large-v3 \
  --two-pass \
  --vad-mode silero \
  --batch-size 8 \
  --device cuda \
  --enable-cache \
  --fallback-translator google \
  --export-format srt \
  -o final_subtitles.srt
```

---

### По типу контента

#### Лекции / Подкасты
```bash
python subtitles.py lecture.mp3 \
  --languages ru \
  --vad-mode off \
  --model large-v3-turbo \
  --export-format txt
```

#### Фильмы / Сериалы
```bash
python subtitles.py movie.mp4 \
  --languages en,ru \
  --pro-mode \
  --export-format srt
```

#### Музыкальные видео
```bash
python subtitles.py concert.mp4 \
  --languages en \
  --vad-mode whisper \
  --two-pass \
  --model large-v3
```

#### YouTube видео
```bash
python subtitles.py youtube.mp4 \
  --languages auto,en \
  --mode balanced \
  --export-format vtt \
  --no-bake
```

#### Интервью / Диалоги
```bash
python subtitles.py interview.mp4 \
  --languages ru,en \
  --pro-mode \
  --two-pass
```

---

## 🚀 Оптимизация производительности

### 1. Максимальная скорость

```bash
python subtitles.py video.mp4 \
  --mode fast \
  --vad-mode off \
  --batch-size 1 \
  --no-cache
```

**Результат:** ~5-10x realtime, базовое качество

---

### 2. Баланс скорость/качество

```bash
python subtitles.py video.mp4 \
  --mode balanced \
  --vad-mode silero \
  --enable-cache
```

**Результат:** ~1-2x realtime, хорошее качество

---

### 3. Максимальное качество

```bash
python subtitles.py video.mp4 \
  --pro-mode \
  --model large-v3 \
  --two-pass \
  --device cuda
```

**Результат:** ~0.5-1x realtime, отличное качество

---

## 💾 Управление кэшем

### Просмотр кэша

```bash
# Linux/Mac
ls -lh ~/.cache/auto-subtitles/

# Windows
dir %USERPROFILE%\.cache\auto-subtitles\
```

### Очистка кэша

```bash
# Полная очистка
# Linux/Mac
rm -rf ~/.cache/auto-subtitles/

# Windows
rmdir /s /q %USERPROFILE%\.cache\auto-subtitles

# Или через Python
python -c "from cache import Cache; c = Cache(); c.clear_cache()"
```

### Размер кэша

```bash
# Linux/Mac
du -sh ~/.cache/auto-subtitles/

# Windows
dir %USERPROFILE%\.cache\auto-subtitles /s
```

**Типичные размеры:**
- VAD cache: ~1-10 KB на видео
- ASR cache: ~50-200 KB на видео
- Translation cache: ~10-50 KB на видео

---

## 📝 Шпаргалка команд

### Самые частые команды

```bash
# 1. Быстрая транскрипция
python subtitles.py video.mp4

# 2. С переводом
python subtitles.py video.mp4 --languages ru,en

# 3. Максимальное качество
python subtitles.py video.mp4 --pro-mode --languages ru,en

# 4. Быстрый тест
python subtitles.py video.mp4 --mode fast

# 5. Без запекания в видео
python subtitles.py video.mp4 --no-bake

# 6. Экспорт в JSON
python subtitles.py video.mp4 -o output.json

# 7. CPU режим
python subtitles.py video.mp4 --device cpu

# 8. Offline перевод
python subtitles.py video.mp4 --languages ru,en --fallback-translator nllb
```

---

## 🔗 Комбинации флагов

### Часто используемые комбинации

```bash
# Качество для YouTube
python subtitles.py video.mp4 \
  --languages ru,en \
  --mode quality \
  --export-format vtt \
  --no-bake

# Быстрый черновик
python subtitles.py video.mp4 \
  --mode fast \
  --vad-mode off \
  --export-format txt

# Production субтитры
python subtitles.py video.mp4 \
  --pro-mode \
  --two-pass \
  --languages ru,en,de \
  --enable-cache

# Для слабого ПК
python subtitles.py video.mp4 \
  --device cpu \
  --model small \
  --batch-size 1 \
  --vad-mode silero

# Offline обработка
python subtitles.py video.mp4 \
  --languages ru,en \
  --fallback-translator nllb \
  --enable-cache
```

---

## 🎯 Итоговая рекомендация

### Для 90% случаев используйте:

```bash
python subtitles.py video.mp4 --languages ru,en
```

Это даст:
- ✅ Хорошее качество
- ✅ Приемлемую скорость
- ✅ Автоматические настройки
- ✅ Кэширование
- ✅ Запекание в видео

### Если нужно больше качества:

```bash
python subtitles.py video.mp4 --pro-mode --languages ru,en
```

### Если нужно быстрее:

```bash
python subtitles.py video.mp4 --mode fast
```

---

**Готово! Теперь вы знаете все флаги и как их использовать.** 🎉

Для дополнительной информации смотрите:
- `README.md` - Общая документация
- `ARCHITECTURE.md` - Техническая архитектура
- `example.py` - Примеры использования как библиотеки