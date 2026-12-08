"""Mechanical fix for one habit of the base model, and the checks a repaired SFT row rests on.

The habit: an output declared in the module's port list and declared again as ``reg`` in the module body (Icarus:
"'y' has already been declared in this scope"), or a port-list output, a net, assigned in an always block (Icarus:
"'y' is not a valid l-value"). repair() makes such a port, named by the diagnostic, ``output reg [signed] [range]
name`` and deletes the body's module-scope ``reg`` line for it; nothing else changes. declaration_only_change()
checks a repair line by line."""

import difflib
import re

PORT_OUT = re.compile(r"\boutput\s+(?:wire\s+)?(?:(signed)\s+)?(\[[^\]]+\]\s*)?([A-Za-z_]\w*)(?![\w$])")
REDECLARED = re.compile(r"'([A-Za-z_]\w*)' (?:has )?already (?:been )?declared")
L_VALUE = re.compile(r"'([A-Za-z_]\w*)' is not a valid l-value")
ERROR_COUNT = re.compile(r"^\d+ error\(s\) during elaboration\.?$")
# A whole-line body reg declaration of one name (the line repair() deletes).
REG_LINE = re.compile(r"^[ \t]*reg\s+(?:signed\s+)?(?:\[[^\]]+\]\s*)?([A-Za-z_]\w*)\s*;[ \t]*\r?\n?$")
COMMENT_OR_STRING = re.compile(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"', re.S)
SCOPE_TOKEN = re.compile(r"(?<![\w$])(begin|end|generate|endgenerate|function|endfunction|task|endtask|fork|join|"
                         r"join_any|join_none|case|casex|casez|endcase|module|macromodule|endmodule)(?![\w$])|[{}]")
# A design using any of these has scopes the scanner does not model (a struct or union member is a ``reg y;`` line
# too): it is not repaired.
UNMODELLED_SCOPE = re.compile(r"(?<![\w$])(typedef|struct|union|interface|endinterface|class|endclass|package|"
                              r"endpackage|program|endprogram|checker|endchecker|clocking|endclocking|covergroup|"
                              r"endgroup|property|endproperty|sequence|endsequence|specify|endspecify|config|"
                              r"endconfig|primitive|endprimitive|randcase|randsequence)(?![\w$])")
# After an output's first name, another name that is not a new direction: ``output y, z`` (z is an output too).
# A further name in the same declaration, after any unpacked dimensions (``output y [0:1], z``).
# After the comma, anything but a new direction keyword (a name, an escaped name, an attribute ``(* keep *) z``, a
# macro) may be a further name of this declaration, so it counts as grouped and the port is left alone.
GROUPED_TAIL = re.compile(r"\s*,\s*(?!(?:input|output|inout|ref)(?![\w$]))\S")


def grouped(code: str, pos: int) -> bool:
    """Whether the port name ending at ``pos`` is followed, after any unpacked dimensions, by a further name in the
    same declaration (GROUPED_TAIL). Dimensions are skipped with their brackets balanced, so a nested index such as
    ``[0:P[0]]`` is one dimension; an unbalanced bracket counts as grouped (the port is left alone)."""
    i = pos
    while True:
        while i < len(code) and code[i].isspace():
            i += 1
        if i >= len(code) or code[i] != "[":
            break
        depth = 0
        while i < len(code):
            depth += {"[": 1, "]": -1}.get(code[i], 0)
            i += 1
            if depth == 0:
                break
        if depth:
            return True
    return GROUPED_TAIL.match(code, i) is not None
# The text before a module-scope declaration ends a statement or a block (the header's ``);`` included).
STATEMENT_END = re.compile(r"(;|(?<![\w$])(end\w*|join\w*))$")
OPENERS = frozenset({"begin", "generate", "function", "task", "fork", "case", "casex", "casez", "module",
                     "macromodule", "{"})
OUTPUT_KIND = re.compile(r"\boutput\s+(?:reg\s+|wire\s+)?")
OUTPUT_REG_NAME = re.compile(r"\boutput\s+reg\s+(?:signed\s+)?(?:\[[^\]]+\]\s*)?([A-Za-z_]\w*)(?![\w$])")


def blank_comments(text: str) -> str:
    """``text`` with comments and strings replaced by spaces (newlines kept), so offsets and lines stay put."""
    return COMMENT_OR_STRING.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def header_and_body(design: str, module: str | None = None):
    """(start, end) of the header of ``module`` (the first module when None), ``module`` through the first ``);``,
    found with comments and strings blanked; (None, None) without one."""
    name = r"\s+" + re.escape(module) + r"(?![\w$])" if module else r"\b"
    m = re.search(r"\bmodule" + name + r"[\s\S]*?\);", blank_comments(design))
    return (m.start(), m.end()) if m else (None, None)


def module_scope_reg_lines(design: str, module: str | None = None) -> dict | None:
    """name -> indices (in design.splitlines(keepends=True)) of whole-line ``reg [signed] [range] name;``
    declarations directly in the module's body: after its header, before its endmodule, outside every
    begin/end, generate, function, task, fork and case block and every brace. None when the header is missing, the
    blocks do not nest (a closer with nothing open), or the design uses a scope the scanner does not model
    (UNMODELLED_SCOPE: typedef, struct, union, interface, class, package and the like) or any compiler directive
    or macro use (a backtick outside comments and strings)."""
    start, end = header_and_body(design, module)
    code = blank_comments(design)
    if start is None or UNMODELLED_SCOPE.search(code) or "`" in code or re.search(r"\\\S", code):
        return None  # a directive or macro can expand to unseen text; an escaped name (\end) can read as a keyword
    blanked = blank_comments(design).splitlines(keepends=True)
    raw = design.splitlines(keepends=True)
    out, depth, offset = {}, 0, 0
    for i, (line, code) in enumerate(zip(raw, blanked)):
        line_start, offset = offset, offset + len(line)
        if line_start < end:
            continue
        m = REG_LINE.match(line)
        if depth == 0 and m and REG_LINE.match(code):
            # Only a declaration after a finished statement or block is the module's own: one right after
            # ``if (...)``, ``else`` or ``for (...)`` is the body of an implicit generate block.
            if not STATEMENT_END.search("".join(blanked[:i]).rstrip()):
                return None
            out.setdefault(m.group(1), []).append(i)
        for token in (t.group(0) for t in SCOPE_TOKEN.finditer(code)):
            if token == "endmodule" and depth == 0:
                return out
            if token in OPENERS:
                depth += 1
            elif token != "endmodule":
                depth -= 1
                if depth < 0:
                    return None
    return out


def repair(design: str, redeclared: set, l_value: set = frozenset(), module: str | None = None) -> str | None:
    """The design with each port-list output of ``module``'s header (the first module when None) that the
    diagnostic names made ``output reg``: a name in ``redeclared`` or ``l_value`` whose one module-scope body
    ``reg`` line exists (module_scope_reg_lines) has that line deleted; a name in ``l_value`` without one only gains
    ``reg``. ``output wire`` becomes ``output reg``; signedness and range stay. Outputs the diagnostic does not name,
    inputs, a redeclared name without exactly one module-scope reg line, a port already ``reg``, and a port
    grouped with further names after it (``output y, z``: making y reg would make z reg too) are left alone. None when there is no header or no port qualifies.

    Only the first name after each ``output`` keyword is considered (``output a, b`` reaches ``a`` only), and a port
    whose ``output ... name`` text contains "reg" anywhere (``output reg``, but also a name such as ``q_reg``) is left
    alone: both make it miss fixes, never make a wrong one."""
    start, end = header_and_body(design, module)
    scoped = module_scope_reg_lines(design, module)
    if start is None or scoped is None:
        return None
    header, code = design[start:end], blank_comments(design)[start:end]
    edits, deleted = [], []
    for m in PORT_OUT.finditer(code):
        name = m.group(3)
        if "reg" in code[m.start():m.end()] or name not in (redeclared | l_value) or grouped(code, m.end()):
            continue
        lines = scoped.get(name, [])
        if len(lines) == 1:
            deleted.append(lines[0])
        elif lines or name not in l_value:
            continue
        edits.append(m)
    if not edits:
        return None
    new_header = header
    for m in sorted(edits, key=lambda m: -m.start()):
        span = new_header[m.start():m.end()]
        new_header = new_header[:m.start()] + re.sub(r"\boutput\s+(?:wire\s+)?", "output reg ", span, count=1) \
            + new_header[m.end():]
    lines = (design[:start] + new_header + design[end:]).splitlines(keepends=True)
    return "".join(line for i, line in enumerate(lines) if i not in set(deleted))


def diagnostic_names(reason: str) -> tuple[set, set]:
    """(redeclared names, invalid l-value names) an Icarus diagnostic reports."""
    return set(REDECLARED.findall(reason or "")), set(L_VALUE.findall(reason or ""))


def repair_target(reason: str) -> str | None:
    """The habit a compile diagnostic shows: "redeclared" when it reports a name already declared, else "l_value"
    when it reports invalid l-values, else None. Other errors beside them are not looked at here (other_errors)."""
    redeclared, l_value = diagnostic_names(reason)
    return "redeclared" if redeclared else "l_value" if l_value else None


def other_errors(reason: str) -> list[str]:
    """The error lines of an Icarus diagnostic that are neither of this habit's two errors (the closing "N error(s)
    during elaboration" count excluded; an invalid l-value on a bit-select such as 'y['sd0]' is the l-value error
    too, though diagnostic_names reports only plain names). Give it the whole diagnostic, not a truncated one."""
    lines = [line.strip() for line in (reason or "").splitlines() if "error" in line.lower()]
    return [line for line in lines if not ERROR_COUNT.match(line) and "is not a valid l-value" not in line
            and not REDECLARED.search(line)]


def _gained_reg(before: str, after: str) -> set | None:
    """The output names a line gained ``reg`` on, if ``after`` is ``before`` with only output kinds changed to reg
    (at least one), else None."""
    if OUTPUT_KIND.sub("output ", before) != OUTPUT_KIND.sub("output ", after):
        return None
    if any(grouped(after, m.end()) for m in OUTPUT_REG_NAME.finditer(after)):
        return None  # ``output reg y, z`` makes z reg too, which no name list shows
    had, has = set(OUTPUT_REG_NAME.findall(before)), set(OUTPUT_REG_NAME.findall(after))
    gained = has - had
    return gained if gained and had <= has else None


def declaration_only_change(before: str, after: str, allowed: set, module: str | None = None) -> tuple[str | None, list]:
    """(problem, names) comparing a design with its repair, line by line: every changed line must lie in ``module``'s
    header and be an output port gaining ``reg`` for a name in ``allowed`` (nothing else on the line differs), or be
    a deleted module-scope body ``reg`` line (module_scope_reg_lines) of a name that gained ``reg``, at most one per
    name; no line may be added. problem is None when that holds, and names are the outputs made ``reg``, sorted."""
    start, end = header_and_body(before, module)
    scoped = module_scope_reg_lines(before, module)
    if start is None or scoped is None:
        return "no module header, or blocks that do not nest", []
    header_last = before[:end].count("\n")
    scope_lines = {i: name for name, idx in scoped.items() for i in idx}
    a, b = before.splitlines(), after.splitlines()
    gained, deleted = set(), []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        j = j1
        for i in range(i1, i2):
            names = _gained_reg(a[i], b[j]) if j < j2 and i <= header_last else None
            if names:
                gained |= names
                j += 1
                continue
            if i not in scope_lines:
                return f"line {a[i].strip()!r} changed beyond a declaration fix", []
            deleted.append(scope_lines[i])
        if j != j2:
            return f"line {b[j].strip()!r} was added", []
    if not gained:
        return "no output was made reg", []
    if gained - set(allowed):
        return f"made {sorted(gained - set(allowed))} reg, which the diagnostic does not name", []
    if set(deleted) - gained:
        return f"deleted the reg declaration of {sorted(set(deleted) - gained)}, which did not become output reg", []
    if len(deleted) != len(set(deleted)):
        return "deleted one name's reg declaration twice", []
    return None, sorted(gained)


def unified_diff(before: str, after: str) -> str:
    return "".join(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                        "design", "repaired", n=1))
