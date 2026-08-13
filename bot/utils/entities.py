"""
Telegram's MessageEntity offsets/lengths are counted in UTF-16 code units,
not Python string indices (Python str indices are Unicode code points).
Characters outside the Basic Multilingual Plane (most emoji) are 1 Python
index but 2 UTF-16 units, so naively slicing text[offset:offset+length]
silently corrupts anything with emoji in or before the styled span.

This module builds a per-character (bold, italic) style map so the
renderer can ask "is character N bold/italic?" without worrying about the
UTF-16 vs code-point mismatch.
"""

from typing import List, Tuple


def _utf16_len(ch: str) -> int:
    return 2 if ord(ch) > 0xFFFF else 1


def char_styles(text: str, entities: list) -> List[Tuple[bool, bool]]:
    """
    Returns a list parallel to `text` (one entry per Python character) of
    (is_bold, is_italic) tuples, derived from Telegram MessageEntity list.
    `entities` items are expected to have .type, .offset, .length attributes
    (as returned by python-telegram-bot Message.entities / caption_entities).
    """
    n = len(text)
    bold = [False] * n
    italic = [False] * n

    if not entities:
        return list(zip(bold, italic))

    # Build prefix sums of UTF-16 length up to (not including) each python index
    utf16_prefix = [0] * (n + 1)
    for i, ch in enumerate(text):
        utf16_prefix[i + 1] = utf16_prefix[i] + _utf16_len(ch)

    def utf16_offset_to_py_index(u_off: int) -> int:
        # binary search-ish linear scan is fine at these lengths; find first
        # python index whose utf16 prefix >= u_off
        lo, hi = 0, n
        while lo < hi:
            mid = (lo + hi) // 2
            if utf16_prefix[mid] < u_off:
                lo = mid + 1
            else:
                hi = mid
        return lo

    for ent in entities:
        etype = getattr(ent, "type", None)
        etype = str(etype)
        if etype not in ("bold", "italic", "MessageEntityType.BOLD", "MessageEntityType.ITALIC"):
            # also allow plain string comparisons for both PTB enum and raw strings
            if "bold" not in etype.lower() and "italic" not in etype.lower():
                continue
        is_bold = "bold" in etype.lower()
        is_italic = "italic" in etype.lower()

        start_py = utf16_offset_to_py_index(ent.offset)
        end_py = utf16_offset_to_py_index(ent.offset + ent.length)
        for i in range(start_py, min(end_py, n)):
            if is_bold:
                bold[i] = True
            if is_italic:
                italic[i] = True

    return list(zip(bold, italic))
