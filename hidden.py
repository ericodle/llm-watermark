"""Finds invisible and look-alike characters. Needs nothing but Python."""
import re
import unicodedata
from collections import Counter

ZERO_WIDTH = {0x200B, 0x200C, 0x200D, 0x2060, 0x2061, 0x2062, 0x2063, 0x2064, 0xFEFF, 0x180E, 0x00AD, 0x034F}
BIDI = set(range(0x202A, 0x202F)) | set(range(0x2066, 0x206A)) | {0x200E, 0x200F, 0x061C}
ODD_SPACES = {0x00A0, 0x2000, 0x2001, 0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200A,
              0x202F, 0x205F}
# Flags such as Scotland's are a black flag, tag letters, and an end tag.
FLAG = re.compile("\U0001F3F4[\U000E0020-\U000E007E]{1,6}\U000E007F")


# Published by Microsoft: learn.microsoft.com/windows/ai/apis/text-watermarking
WINDOWS_AI = "\u200b\u034f\u2060\u200b"


def _vs_byte(cp):
    """Variation selectors can smuggle one byte each."""
    if 0xFE00 <= cp <= 0xFE0F:
        return cp - 0xFE00
    if 0xE0100 <= cp <= 0xE01EF:
        return cp - 0xE0100 + 16
    return None


def _script(ch):
    name = unicodedata.name(ch, "")
    return next((s for s in ("LATIN", "CYRILLIC", "GREEK") if name.startswith(s)), None)


def _joins(text, i):
    """True where a joiner does real work: inside emoji, or in scripts that need it."""
    def needs(ch):
        cp = ord(ch)
        return (unicodedata.category(ch) in ("So", "Sk") or cp == 0xFE0F
                or 0x0590 <= cp <= 0x08FF or 0x0900 <= cp <= 0x0DFF or 0x1000 <= cp <= 0x109F
                or 0x1780 <= cp <= 0x18AF or 0xFB50 <= cp <= 0xFEFE)
    return 0 < i < len(text) - 1 and needs(text[i - 1]) and needs(text[i + 1])


def _printable(data):
    try:
        s = bytes(data).decode("utf-8")
    except (UnicodeDecodeError, ValueError):
        return None
    return s if len(s) >= 2 and s.isprintable() else None


def _bits(chars):
    """Two kinds of zero-width character are often used as 0 and 1."""
    kinds = sorted(set(chars))
    if len(kinds) != 2 or len(chars) < 16:
        return None
    for zero in kinds:
        bits = "".join("0" if c == zero else "1" for c in chars)
        s = _printable(int(bits[i:i + 8], 2) for i in range(0, len(bits) - 7, 8))
        if s:
            return s
    return None


def scan(text):
    """Returns a list of (level, message). Level is 'found' or 'note'."""
    out = []
    # A byte order mark at the start is a normal file marker.
    text = FLAG.sub("", text.removeprefix("\ufeff"))
    windows = text.count(WINDOWS_AI)
    if windows:
        out.append(("found", f"Microsoft's Windows AI watermark, {windows} time(s). Windows' built-in model adds it."))
        text = text.replace(WINDOWS_AI, "")
    cps = [ord(c) for c in text]

    tags = [c for c in cps if 0xE0000 <= c <= 0xE007F]
    if tags:
        msg = "".join(chr(c - 0xE0000) for c in tags if 0xE0020 <= c <= 0xE007E)
        out.append(("found", f"{len(tags)} invisible tag characters" + (f", which spell: {msg!r}" if msg else "")))

    # One selector after a symbol picks its style. Runs, or selectors after
    # ordinary letters, have no normal use. (CJK uses the E01xx range for real.)
    odd = []
    for i, c in enumerate(cps):
        if _vs_byte(c) is None:
            continue
        prev = text[i - 1] if i else ""
        if (not prev or _vs_byte(ord(prev)) is not None or prev.isspace()
                or (ord(prev) < 0x2000 and prev not in "#*0123456789©®")):
            odd.append(i)
    if odd:
        start = odd[0] - 1 if odd[0] and _vs_byte(cps[odd[0] - 1]) is not None else odd[0]
        msg = _printable(b for b in map(_vs_byte, cps[start:]) if b is not None)
        out.append(("found", f"{len(odd)} misplaced variation selectors" + (f", which spell: {msg!r}" if msg else "")))

    zw = [c for i, c in enumerate(text) if cps[i] in ZERO_WIDTH and not (cps[i] in (0x200C, 0x200D) and _joins(text, i))]
    if zw:
        names = ", ".join(f"U+{ord(c):04X} x{n}" for c, n in Counter(zw).most_common())
        msg = _bits([c for c in zw if ord(c) != 0xAD])
        only_soft = set(zw) == {"\u00ad"}
        out.append(("note" if only_soft else "found",
                    f"{len(zw)} zero-width characters ({names})" + (f", which spell: {msg!r}" if msg else "")))

    bidi = sum(c in BIDI for c in cps)
    if bidi and not any(unicodedata.bidirectional(c) in ("R", "AL") for c in text):
        out.append(("found", f"{bidi} text-direction controls in left-to-right text"))

    mixed = [w for w in re.findall(r"[^\W\d_]+", text) if len({_script(c) for c in w} - {None}) > 1]
    if mixed:
        out.append(("found", f"{len(mixed)} words mixing look-alike alphabets, such as {mixed[0]!r}"))

    spaces = Counter(c for c in cps if c in ODD_SPACES)
    if spaces:
        names = ", ".join(f"U+{c:04X} {unicodedata.name(chr(c)).title()} x{n}" for c, n in spaces.most_common())
        out.append(("note", f"Unusual spaces ({names}). Some chatbots produce these, "
                            "but so do word processors, web pages, and French typography."))
    return out
