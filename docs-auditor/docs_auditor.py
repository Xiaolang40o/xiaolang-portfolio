#!/usr/bin/env python3
"""Markdown documentation quality auditor - stdlib only.

Checks: broken relative links/images, fenced code blocks without a language
tag, heading level skips, over-long lines, TODO/FIXME leftovers, images
without alt text, multiple H1s, missing H1, trailing whitespace.
Outputs a graded report (error/warning/info) and a 0-100 score.
"""
import os, re, sys
from urllib.parse import unquote
from dataclasses import dataclass

@dataclass
class Finding:
    severity: str  # error | warning | info
    line: int
    rule: str
    message: str
    def __str__(self):
        return f"[{self.severity.upper()}] line {self.line}: {self.message} ({self.rule})"

_LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_FENCE = re.compile(r"^(\s{0,3})(```+|~~~+)\s*(\S+)?(?:\s+.*)?$")
_INLINE_CODE = re.compile(r"`[^`]*`")
_TODO = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")

def audit_text(text, base_dir=".", max_line=120):
    findings = []
    lines = text.splitlines()
    in_fence = False
    fence_marker = None
    prev_heading = 0
    h1_count = 0

    for i, line in enumerate(lines, 1):
        fence = _FENCE.match(line)
        if fence:
            marker, lang = fence.group(2), fence.group(3)
            if not in_fence:
                in_fence, fence_marker = True, marker[0]
                if not lang:
                    findings.append(Finding("warning", i, "code-lang",
                        "fenced code block without language tag"))
            elif marker[0] == fence_marker:
                in_fence, fence_marker = False, None
            continue
        if in_fence:
            continue

        heading = _HEADING.match(line)
        if heading:
            level = len(heading.group(1))
            if level == 1:
                h1_count += 1
                if h1_count > 1:
                    findings.append(Finding("warning", i, "multiple-h1",
                        "multiple H1 headings in one document"))
            if prev_heading and level > prev_heading + 1:
                findings.append(Finding("warning", i, "heading-skip",
                    f"heading level jumps from H{prev_heading} to H{level}"))
            prev_heading = level

        scan = _INLINE_CODE.sub("", line)  # links/TODOs inside `code` are not findings
        for bang, label, target in _LINK.findall(scan):
            if bang == "!" and not label.strip():
                findings.append(Finding("warning", i, "img-alt",
                    f"image {target!r} has no alt text"))
            if re.match(r"^(https?://|mailto:|#)", target):
                continue
            path = unquote(target.split("#")[0].strip("<>"))
            if path and not os.path.exists(os.path.join(base_dir, path)):
                findings.append(Finding("error", i, "broken-link",
                    f"relative target {target!r} does not exist"))

        if _TODO.search(scan):
            findings.append(Finding("info", i, "todo",
                f"leftover marker: {line.strip()[:60]!r}"))
        if len(line) > max_line:
            findings.append(Finding("info", i, "long-line",
                f"line is {len(line)} chars (limit {max_line})"))
        if line != line.rstrip():
            findings.append(Finding("info", i, "trailing-ws", "trailing whitespace"))

    if in_fence:
        findings.append(Finding("error", len(lines), "unclosed-fence",
            "fenced code block is never closed"))
    if h1_count == 0:
        findings.append(Finding("warning", 1, "missing-h1", "document has no H1 heading"))
    if not text.strip():
        findings.append(Finding("error", 1, "empty-doc", "document is empty"))

    score = 100
    for f in findings:
        score -= {"error": 10, "warning": 4, "info": 1}[f.severity]
    return findings, max(0, score)

def audit_file(path, max_line=120):
    with open(path, encoding="utf-8") as f:
        return audit_text(f.read(), base_dir=os.path.dirname(os.path.abspath(path)),
                          max_line=max_line)

def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print("usage: docs_auditor.py <file.md> [more.md ...]", file=sys.stderr)
        return 2
    worst = 0
    for path in argv:
        try:
            findings, score = audit_file(path)
        except (OSError, UnicodeDecodeError) as e:
            print(f"error: cannot audit {path}: {e}", file=sys.stderr)
            worst = 2
            continue
        print(f"== {path}: score {score}/100, {len(findings)} finding(s)")
        for f in findings:
            print(f"  {f}")
            if f.severity == "error":
                worst = 1
    return worst

if __name__ == "__main__":
    sys.exit(main())
