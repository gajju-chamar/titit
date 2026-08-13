"""
Lays text out into wrapped lines, choosing the correct font per character
(bold/italic from message entities, combined with Unicode-coverage
fallback from fontfallback.py), then groups adjacent same-font characters
into runs so drawing is fast (one draw call per run, not per character).
"""

from dataclasses import dataclass
from typing import List
from bot.utils.fontfallback import font_for_char, get_font
from bot.utils.entities import char_styles


@dataclass
class Run:
    text: str
    font_file: str
    width: float


@dataclass
class Line:
    runs: List[Run]
    width: float
    height: float


def _char_font(ch: str, bold: bool, italic: bool) -> str:
    return font_for_char(ch, bold=bold, italic=italic)


def _measure(text: str, font_file: str, size: int) -> float:
    if not text:
        return 0.0
    font = get_font(font_file, size)
    return font.getlength(text)


def layout_text(text: str, entities: list, size: int, max_width: float,
                 line_spacing: float = 1.25, default_bold: bool = False) -> List[Line]:
    styles = char_styles(text, entities)
    if default_bold:
        styles = [(True, it) for (_, it) in styles]

    words = []
    buf = ""
    buf_styles = []
    for ch, st in zip(text, styles):
        if ch == "\n":
            if buf:
                words.append((buf, buf_styles))
                buf, buf_styles = "", []
            words.append(("\n", []))
            continue
        if ch == " ":
            if buf:
                words.append((buf, buf_styles))
                buf, buf_styles = "", []
            words.append((" ", [st]))
            continue
        buf += ch
        buf_styles.append(st)
    if buf:
        words.append((buf, buf_styles))

    def word_runs(word: str, w_styles: list):
        """Split a single word into (char,font) contiguous runs."""
        if not word:
            return []
        runs = []
        cur_chars = word[0]
        cur_font = _char_font(word[0], *w_styles[0])
        for ch, st in zip(word[1:], w_styles[1:]):
            f = _char_font(ch, *st)
            if f == cur_font:
                cur_chars += ch
            else:
                runs.append((cur_chars, cur_font))
                cur_chars, cur_font = ch, f
        runs.append((cur_chars, cur_font))
        return runs

    lines: List[Line] = []
    cur_runs: List[Run] = []
    cur_width = 0.0
    font_metrics = get_font("Roboto-Regular.ttf", size)
    ascent, descent = font_metrics.getmetrics()
    line_height = (ascent + descent) * line_spacing

    def flush_line():
        nonlocal cur_runs, cur_width
        lines.append(Line(runs=cur_runs, width=cur_width, height=line_height))
        cur_runs = []
        cur_width = 0.0

    for word, w_styles in words:
        if word == "\n":
            flush_line()
            continue

        wruns = word_runs(word, w_styles) if word != " " else [(" ", _char_font(" ", *w_styles[0]))]
        wwidth = sum(_measure(t, f, size) for t, f in wruns)

        if word != " " and cur_width + wwidth > max_width and cur_runs:
            flush_line()
            # skip a leading space at the start of a new line
            if word == " ":
                continue

        for t, f in wruns:
            w = _measure(t, f, size)
            cur_runs.append(Run(text=t, font_file=f, width=w))
            cur_width += w

    if cur_runs:
        flush_line()

    return lines
