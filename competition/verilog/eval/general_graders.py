"""Graders of the general-ability check for MMLU-Pro, GSM8K and BFCL (IFEval's grader is eval/general_ifeval.py).

Each `parse_<area>` returns the model's final answer, or None when no answer can be read (reported per area as
unparsed). Each `score_<area>` returns 1 or 0. This file's bytes are part of the scorer digest that binds every
result to the graders that produced it (eval/general_check.py), so any edit here makes old results unusable for the
gate until they are rescored.

  mmlupro  the option letter after the last "answer is" (case-insensitive): "(B)", "B", "**(B)**", "[B]", "B." are
           read; a letter that starts a word ("Absolutely") is not.
  gsm8k    the last final answer, either after "final answer is" or inside \\boxed{...}. The whole answer must be one
           number (commas, a leading $ and Markdown bold allowed): "12e3", "12/3" or "12.5" never read as 12.
  bfcl     one Python-syntax call with keyword arguments only, no repeated keyword, checked against the possible
           answers with BFCL's schema semantics: each parameter's value must be one of its allowed values, a
           parameter whose allowed values include "" may be omitted, a dict value is checked key by key against the
           allowed-value lists nested in the possible answer, and an unknown parameter or key fails. This scores
           prompted Python-call accuracy, not native tool calling.
"""

import ast
import re

LETTERS = "ABCDEFGHIJ"


def visible(text: str) -> str:
    """The answer after any reasoning block, as the scorer of the Verilog eval reads it."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    return text.split("</think>")[-1].strip()


# ---------------------------------------------------------------- MMLU-Pro
_MMLU = re.compile(
    r"answer is\s*:?\s*\**\s*(?:[(\[]\s*([A-J])\s*[)\]]|([A-J])(?=\**\s*(?:$|\n|[.,;:!])))", re.I
)


def parse_mmlupro(text: str) -> str | None:
    """A bracketed letter, or a bare letter that ends the line or sentence ("The answer is I think" is not I)."""
    found = [m.group(1) or m.group(2) for m in _MMLU.finditer(visible(text))]
    found = [f for f in found if f.isupper()]
    return found[-1] if found else None


def score_mmlupro(text: str, gold: str) -> int:
    return int(parse_mmlupro(text) == gold)


# ---------------------------------------------------------------- GSM8K
_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
_FINAL = re.compile(r"final answer is\s*:?", re.I)
_BOXED = re.compile(r"\\boxed\{([^{}]*)\}")
# What may follow the number: nothing, a space, closing Markdown or math, a unit sign, or sentence punctuation that is
# not followed by another digit or letter ("12." ends a sentence, "12.5" is a different number, "12/3" is not 12).
_AFTER = re.compile(r"(?:$|[\s*$}%)\\]|[.,;:!?](?![0-9A-Za-z]))")


def _whole_number(s: str) -> float | None:
    """The number `s` holds when it is exactly one number after stripping decoration; else None."""
    s = s.strip().lstrip("*$ ").removeprefix("\\$").strip()
    m = _NUMBER.match(s)
    if not m or not _AFTER.match(s, m.end()):
        return None
    try:
        return float(m.group().replace(",", ""))
    except ValueError:
        return None


def parse_gsm8k(text: str) -> float | None:
    text = visible(text)
    candidates = []  # (position, value)
    consumed = set()  # positions of \boxed{} read as part of a "final answer is" phrase
    for m in _FINAL.finditer(text):
        rest = text[m.end():].split("\n", 1)[0]
        lead = re.match(r"[\s*$:]*(?:\\\(|\\\[)?\s*", rest).end()
        boxed = _BOXED.match(rest, lead) if rest[lead:].startswith("\\boxed") else None
        if boxed:
            consumed.add(m.end() + boxed.start())
        candidates.append((m.start(), _whole_number(_unbox(boxed.group(1)) if boxed else rest)))
    for m in _BOXED.finditer(text):
        if m.start() not in consumed:
            candidates.append((m.start(), _whole_number(_unbox(m.group(1)))))
    return max(candidates)[1] if candidates else None


def _unbox(s: str) -> str:
    return s.replace("\\!", "").replace("\\,", "")


def score_gsm8k(text: str, gold: str) -> int:
    value = parse_gsm8k(text)
    return int(value is not None and value == float(gold.replace(",", "")))


# ---------------------------------------------------------------- BFCL
def parse_bfcl(text: str) -> tuple[str, dict] | None:
    """(function name, keyword arguments) of the single call in the answer, or None."""
    body = visible(text).strip().strip("`").removeprefix("python").strip()
    try:
        tree = ast.parse(body if body.startswith("[") else f"[{body}]", mode="eval").body
    except SyntaxError:
        return None
    calls = tree.elts if isinstance(tree, ast.List) else []
    if len(calls) != 1 or not isinstance(calls[0], ast.Call) or calls[0].args:
        return None
    call = calls[0]
    names = [kw.arg for kw in call.keywords]
    if None in names or len(names) != len(set(names)):
        return None  # **kwargs, or a keyword given twice
    try:
        return ast.unparse(call.func), {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords}
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None


def _is_schema(allowed) -> bool:
    """A possible-answer dict whose values are allowed-value lists (BFCL's nested form)."""
    return isinstance(allowed, dict) and all(isinstance(v, list) for v in allowed.values())


def _fields_match(value: dict, schema: dict) -> bool:
    if set(value) - set(schema):
        return False
    return all(
        (key in value and any(_same(value[key], a) for a in vals if a != "")) or (key not in value and "" in vals)
        for key, vals in schema.items()
    )


def _same(value, allowed) -> bool:
    if isinstance(value, dict) and _is_schema(allowed) and _fields_match(value, allowed):
        return True
    if isinstance(value, str) and isinstance(allowed, str):
        return value.strip().lower() == allowed.strip().lower()
    if isinstance(value, bool) or isinstance(allowed, bool):
        return value is allowed
    if isinstance(value, int | float) and isinstance(allowed, int | float):
        return float(value) == float(allowed)
    if isinstance(value, list | tuple) and isinstance(allowed, list | tuple):
        return len(value) == len(allowed) and all(_same(v, a) for v, a in zip(value, allowed, strict=True))
    if isinstance(value, dict) and isinstance(allowed, dict):
        return value.keys() == allowed.keys() and all(_same(value[k], allowed[k]) for k in value)
    return value == allowed


def score_bfcl(text: str, gold: list[dict]) -> int:
    """1 if the answer is one call matching one of the possible answers; a parameter allowing "" may be omitted."""
    parsed = parse_bfcl(text)
    if parsed is None:
        return 0
    name, args = parsed
    return int(any(name in option and _fields_match(args, option[name]) for option in gold))


PARSERS = {"mmlupro": parse_mmlupro, "gsm8k": parse_gsm8k, "bfcl": parse_bfcl}
SCORERS = {"mmlupro": score_mmlupro, "gsm8k": score_gsm8k, "bfcl": score_bfcl}
