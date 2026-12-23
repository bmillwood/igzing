"""Evidence about how good a build's dictionary is, as Markdown.

Coverage is measured against SCOWL's word lists, http://wordlist.aspell.net/,
which the build doesn't use, so that a mistake in the build can't hide itself
by also being in what we compare with. SCOWL grades words by how common they
are. Its README recommends 60 for spell checkers, says 70 and below are words
found in most dictionaries, and that 80 has "all the strange and unusual words
people like to use in word games".
"""

import dataclasses
import json
import os
import pathlib
import random
import re

import wordfreq

SCOWL_LISTS = {"en-GB": "wbritish", "en-US": "wamerican"}
SCOWL_SIZES = (35, 50, 60, 70, 80)


@dataclasses.dataclass(frozen=True)
class Word:
    source: str
    pronunciations: tuple[str, ...]


def _load(path: pathlib.Path) -> dict[str, Word]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        spelling: Word(source=raw["sources"][source], pronunciations=tuple(prons))
        for spelling, _zipf, source, prons, _headword in raw["words"]
    }


def _scowl(tag: str, *, size: int) -> set[str]:
    """SCOWL's words up to a size, less any we couldn't include by design:
    names, abbreviations with capitals, possessives and single letters."""
    path = pathlib.Path(os.environ["SCOWL"]) / f"{SCOWL_LISTS[tag]}.{size}"
    return {
        word
        for word in path.read_text(encoding="iso8859-1").splitlines()
        if re.fullmatch(r"[a-z]{2,}", word)
    }


def _percent(words: set[str], *, of: set[str]) -> str:
    return f"{len(words & of) / len(of):.2%}"


def _accent_report(
    tag: str,
    *,
    this: dict[str, Word],
    base: dict[str, Word] | None,
    limit: int,
) -> list[str]:
    lines = [
        f"**{tag}**: how much of SCOWL is guessable",
        "",
        "| SCOWL size | Words |" + (" Base |" if base else "") + " This | Missing |",
        "| --- | --- |" + (" --- |" if base else "") + " --- | --- |",
    ]
    for size in SCOWL_SIZES:
        expected = _scowl(tag, size=size)
        lines.append(
            f"| {size} | {len(expected):,} |"
            + (f" {_percent(set(base), of=expected)} |" if base else "")
            + f" {_percent(set(this), of=expected)} | {len(expected - this.keys()):,} |"
        )

    # Much faster than wordfreq.zipf_frequency, which tokenises its argument.
    frequencies = wordfreq.get_frequency_dict("en")
    missing = sorted(
        _scowl(tag, size=SCOWL_SIZES[-1]) - this.keys(),
        key=lambda w: (-frequencies.get(w, 0), w),
    )
    sample = random.sample(sorted(this), limit)
    return [
        *lines,
        "",
        f"<details><summary>The {limit} most frequent missing words</summary>",
        "",
        ", ".join(missing[:limit]),
        "",
        "</details>",
        "",
        f"<details><summary>{limit} random words to spot-check</summary>",
        "",
        *(
            f"- {w} {', '.join(f'/{p}/' for p in this[w].pronunciations)}"
            f" ({this[w].source})"
            for w in sample
        ),
        "",
        "</details>",
        "",
    ]


def report(*, this: pathlib.Path, base: pathlib.Path | None, limit: int) -> str:
    lines = []
    for tag in SCOWL_LISTS:
        lines += _accent_report(
            tag,
            this=_load(this / f"{tag}.json"),
            base=_load(base / f"{tag}.json") if base else None,
            limit=limit,
        )
    return "\n".join(lines)
