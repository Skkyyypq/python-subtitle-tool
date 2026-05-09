import re
from typing import Any, Dict, List


class TextCleaner:
    def __init__(self):
        self.noise_patterns = [
            r"\[.*?\]",
            r"\(.*?\)",
            r"<.*?>",
            r"\*+",
            r"\.{3,}",
        ]
        self.compiled_patterns = [re.compile(p) for p in self.noise_patterns]

    def remove_noise(self, text: str) -> str:
        for pattern in self.compiled_patterns:
            text = pattern.sub("", text)
        return text.strip()

    def remove_word_repeats(self, text: str) -> str:
        words = text.split()
        if len(words) <= 1:
            return text

        cleaned = [words[0]]
        for i in range(1, len(words)):
            if words[i].lower() != words[i - 1].lower():
                cleaned.append(words[i])
        return " ".join(cleaned)

    def remove_phrase_repeats(self, text: str) -> str:
        words = text.split()
        if len(words) < 4:
            return text

        for phrase_len in range(len(words) // 2, 1, -1):
            for i in range(len(words) - phrase_len * 2 + 1):
                phrase1 = " ".join(words[i : i + phrase_len])
                phrase2 = " ".join(words[i + phrase_len : i + phrase_len * 2])
                if phrase1.lower() == phrase2.lower():
                    return " ".join(
                        words[: i + phrase_len] + words[i + phrase_len * 2 :]
                    )
        return text

    def normalize_spaces(self, text: str) -> str:
        text = re.sub(r"\s+", " ", text)
        text = re.sub(r"\s+([.,!?;:])", r"\1", text)
        return text.strip()

    def clean(self, text: str) -> str:
        text = self.remove_noise(text)
        text = self.remove_word_repeats(text)
        text = self.remove_phrase_repeats(text)
        text = self.normalize_spaces(text)
        return text


class SmartLineBreaker:
    def __init__(self, max_chars: int = 50):
        self.max_chars = max_chars
        self.prepositions = {
            "в",
            "на",
            "с",
            "к",
            "из",
            "у",
            "о",
            "по",
            "до",
            "для",
            "при",
            "про",
            "под",
            "над",
            "за",
            "без",
            "через",
            "in",
            "on",
            "at",
            "to",
            "of",
            "for",
            "with",
            "from",
            "by",
            "about",
            "as",
            "into",
            "like",
            "through",
            "after",
            "over",
            "between",
            "out",
            "against",
            "during",
            "without",
            "before",
            "under",
            "around",
            "among",
        }
        self.conjunctions = {
            "и",
            "а",
            "но",
            "да",
            "или",
            "либо",
            "то",
            "что",
            "как",
            "когда",
            "если",
            "чтобы",
            "потому",
            "and",
            "or",
            "but",
            "nor",
            "for",
            "yet",
            "so",
            "because",
            "although",
            "while",
            "if",
            "when",
            "that",
        }

    def _is_preposition(self, word: str) -> bool:
        return word.lower() in self.prepositions

    def _is_conjunction(self, word: str) -> bool:
        return word.lower() in self.conjunctions

    def _find_break_points(self, words: List[str]) -> List[int]:
        break_points = []
        for i in range(1, len(words)):
            if self._is_preposition(words[i]) or self._is_conjunction(words[i]):
                continue
            if i > 0 and (
                self._is_preposition(words[i - 1]) or self._is_conjunction(words[i - 1])
            ):
                continue
            break_points.append(i)
        return break_points

    def _calculate_balance_score(self, len1: int, len2: int) -> float:
        diff = abs(len1 - len2)
        max_len = max(len1, len2)
        return diff / max_len if max_len > 0 else 0

    def split_into_lines(self, text: str) -> List[str]:
        if len(text) <= self.max_chars:
            return [text]

        words = text.split()
        if len(words) == 1:
            return [text]

        break_points = self._find_break_points(words)
        if not break_points:
            mid = len(words) // 2
            return [" ".join(words[:mid]), " ".join(words[mid:])]

        best_split = None
        best_score = float("inf")

        for bp in break_points:
            line1 = " ".join(words[:bp])
            line2 = " ".join(words[bp:])

            if len(line1) <= self.max_chars and len(line2) <= self.max_chars:
                score = self._calculate_balance_score(len(line1), len(line2))
                if score < best_score:
                    best_score = score
                    best_split = [line1, line2]

        if best_split:
            return best_split

        mid = len(words) // 2
        return [" ".join(words[:mid]), " ".join(words[mid:])]


class ReadabilityController:
    def __init__(
        self,
        max_cps: float = 17.0,
        min_duration: float = 1.0,
        max_duration: float = 7.0,
    ):
        self.max_cps = max_cps
        self.min_duration = min_duration
        self.max_duration = max_duration

    def calculate_cps(self, text: str, duration: float) -> float:
        if duration <= 0:
            return float("inf")
        return len(text) / duration

    def check_readability(self, text: str, start: float, end: float) -> Dict[str, Any]:
        duration = end - start
        cps = self.calculate_cps(text, duration)

        is_readable = (
            self.min_duration <= duration <= self.max_duration and cps <= self.max_cps
        )

        return {
            "duration": duration,
            "cps": cps,
            "is_readable": is_readable,
            "issues": [],
        }

    def adjust_segment(self, text: str, start: float, end: float) -> Dict[str, Any]:
        duration = end - start
        cps = self.calculate_cps(text, duration)

        new_start = start
        new_end = end

        if duration < self.min_duration:
            new_end = start + self.min_duration
        elif duration > self.max_duration:
            new_end = start + self.max_duration

        if cps > self.max_cps:
            required_duration = len(text) / self.max_cps
            new_end = start + min(required_duration, self.max_duration)

        return {
            "start": new_start,
            "end": new_end,
            "adjusted": (new_start != start or new_end != end),
        }


class PunctuationNormalizer:
    def __init__(self):
        self.sentence_end = re.compile(r"[.!?]+$")

    def normalize_quotes(self, text: str) -> str:
        text = re.sub(r'[""„]', '"', text)
        text = re.sub(r"[''`]", "'", text)
        return text

    def capitalize_first(self, text: str) -> str:
        if not text:
            return text
        return text[0].upper() + text[1:]

    def add_period(self, text: str) -> str:
        text = text.rstrip()
        if not text:
            return text
        if not self.sentence_end.search(text):
            text += "."
        return text

    def normalize_spacing(self, text: str) -> str:
        text = re.sub(r"\s+([.,!?;:])", r"\1", text)
        text = re.sub(r"([.,!?;:])\s*([.,!?;:])", r"\1", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def normalize(self, text: str) -> str:
        text = self.normalize_quotes(text)
        text = self.normalize_spacing(text)
        text = self.capitalize_first(text)
        text = self.add_period(text)
        return text


class SubtitlePostProcessor:
    def __init__(
        self,
        max_chars: int = 50,
        max_cps: float = 17.0,
        min_duration: float = 1.0,
        max_duration: float = 7.0,
    ):
        self.text_cleaner = TextCleaner()
        self.line_breaker = SmartLineBreaker(max_chars=max_chars)
        self.readability = ReadabilityController(
            max_cps=max_cps, min_duration=min_duration, max_duration=max_duration
        )
        self.punctuation = PunctuationNormalizer()

    def process(self, segment: Dict[str, Any]) -> Dict[str, Any]:
        text = segment.get("text", "")
        start = segment.get("start", 0.0)
        end = segment.get("end", 0.0)
        words = segment.get("words", [])

        text = self.text_cleaner.clean(text)
        text = self.punctuation.normalize(text)
        lines = self.line_breaker.split_into_lines(text)

        readability_info = self.readability.check_readability(text, start, end)

        if not readability_info["is_readable"]:
            adjustment = self.readability.adjust_segment(text, start, end)
            if adjustment["adjusted"]:
                start = adjustment["start"]
                end = adjustment["end"]
                readability_info = self.readability.check_readability(text, start, end)

        return {
            "text": text,
            "lines": lines,
            "start": start,
            "end": end,
            "cps": readability_info["cps"],
            "is_readable": readability_info["is_readable"],
        }
