#!/usr/bin/env python3
"""Checks pasted text for LLM watermarks. See README.md for what it can't detect."""
import argparse
import json
import os
import sys
from pathlib import Path

import hidden

FOUND = 0.001           # chance of a false alarm across a whole run
SHORT = 200             # tokens; below this a real watermark is easily missed


def read_paste():
    """Reads until Ctrl+D. Terminals cut lines at 4096 bytes unless line mode is off."""
    import termios
    print("Paste your text, then press Ctrl+D:\n", file=sys.stderr)
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    new = termios.tcgetattr(fd)
    new[3] &= ~termios.ICANON
    data = b""
    try:
        termios.tcsetattr(fd, termios.TCSADRAIN, new)
        while True:
            block = os.read(fd, 65536)
            end = block.find(b"\x04")
            data += block if end < 0 else block[:end]
            if end >= 0 or not block:
                break
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    print("\n", file=sys.stderr)
    return data


def hits(results):
    """The checks that found something, strongest first."""
    # Many checks means many chances for a fluke, so each has to clear a higher bar.
    return sorted((r for r in results if r["p"] * len(results) < FOUND), key=lambda r: r["p"])


def main():
    ap = argparse.ArgumentParser(description="Check text for LLM watermarks.")
    ap.add_argument("file", nargs="?", help="text file to check (default: paste, or piped input)")
    ap.add_argument("--config", default=Path(__file__).with_name("watermarks.json"), help="models and keys to try")
    ap.add_argument("-v", "--verbose", action="store_true", help="show every check")
    ap.add_argument("--gui", action="store_true", help="open a page that shows the evidence word by word")
    ap.add_argument("--no-browser", action="store_true", help="with --gui, print the address without opening it")
    args = ap.parse_args()

    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    if args.gui:
        import gui
        text = Path(args.file).read_bytes().decode("utf-8", "replace") if args.file else ""
        return gui.serve(text, json.loads(Path(args.config).read_text()), not args.no_browser)

    if args.file:
        data = Path(args.file).read_bytes()
    elif sys.stdin.isatty():
        data = read_paste()
    else:
        data = sys.stdin.buffer.read()
    text = data.decode("utf-8", "replace")
    if not text.strip():
        sys.exit("No text to check.")

    marks = hidden.scan(text)
    print("Hidden characters")
    for level, msg in marks:
        print(f"  {'FOUND' if level == 'found' else 'Note '}  {msg}")
    if not marks:
        print("  None")

    show = sys.stderr.isatty()
    if show:
        print("\nLoading...", end="", file=sys.stderr, flush=True)
    import keyed
    progress = (lambda n: print(f"\r\033[KChecking {n}...", end="", file=sys.stderr, flush=True)) if show else lambda n: None
    results, problems = keyed.run(text, json.loads(Path(args.config).read_text()), progress)
    if show:
        print("\r\033[K", end="", file=sys.stderr, flush=True)

    print("\nWatermarks with known keys")
    found_marks = hits(results)
    for r in found_marks:
        print(f"  FOUND  {r['mark']}\n         model family: {r['model']}, made on: "
              f"{'GPU' if r['device'] == 'cuda' else 'CPU or GPU' if r['scheme'] == 'gumbel' else 'CPU'}, "
              f"tokens: {r['tokens']}, chance of a fluke: {min(1, r['p'] * len(results)):.0e}")
    if not found_marks:
        print(f"  None ({len(results)} checks)")
    for p in problems:
        print(f"  Skipped  {p}")
    if args.verbose:
        for r in sorted(results, key=lambda r: r["p"]):
            print(f"    p={r['p']:<9.2g} {r['tokens']:>5} tokens  {r['device']:<4}  {r['model']:<15} {r['mark']}")

    found = bool(found_marks) or any(level == "found" for level, _ in marks)
    print("\nResult: " + ("WATERMARK OR HIDDEN MARKING FOUND" if found else "nothing found"))
    longest = max((r["tokens"] for r in results), default=0)
    if not found:
        if longest < SHORT:
            print(f"This text is short ({longest} tokens). Try a few paragraphs for a more reliable check.")
        print("This doesn't mean a person wrote it, or that it has no watermark. Claude, Gemini, ChatGPT,\n"
              "Copilot, and others use secret keys, so this program can't check for their watermarks.")
    sys.exit(0 if not found else 1)


if __name__ == "__main__":
    main()
