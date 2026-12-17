#!/usr/bin/env python3
"""Public-safe linter for TrueWatch Agent Skills (schema, links, size, hygiene)."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SKILL_DIR = REPO_ROOT / "skills" / "truewatch"

UUID_RE = re.compile(
    r"(?:wksp|altpl|rul|srul|pl|notify|wsak|lgim|lqrl|dial|sso|role)_[0-9a-f]{8,}",
    re.IGNORECASE,
)
HOME_PATH_RE = re.compile(r"/Users/[A-Za-z0-9_.-]+|/home/[A-Za-z0-9_.-]+|C:\\Users\\")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
ALLOWED_EMAIL_DOMAINS = {"example.com", "example.org", "example.net"}

IPV4_RE = re.compile(r"(?<![\d.])((?:\d{1,3}\.){3}\d{1,3})(?![\d.])")
ALLOWED_IPV4_PREFIXES = ("192.0.2.", "198.51.100.", "203.0.113.")
ALLOWED_IPV4_EXACT = {"0.0.0.0", "127.0.0.1"}

INTERNAL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("undocumented pysaml2 reference", re.compile(r"\bpysaml2\b", re.IGNORECASE)),
    ("undocumented ftAccount endpoint", re.compile(r"ftAccount", re.IGNORECASE)),
    ("HTML-scraping $Config reference", re.compile(r"\$Config\b")),
    ("internal template variable (base_filter)", re.compile(r"\bbase_filter\b")),
    ("internal template variable (base_log_query)", re.compile(r"\bbase_log_query\b")),
    ("internal template variable (top_statistics)", re.compile(r"\btop_statistics\b")),
    ("zsh-only read prompt syntax", re.compile(r'read -rs\s+"[^"]*\?')),
    ("internal Skill Maintenance Note", re.compile(r"Skill Maintenance Note", re.IGNORECASE)),
]

REL_LINK_RE = re.compile(r"\[[^\]]+\]\((\./[^)#\s]+)")
LIST_ITEM_RE = re.compile(r"^(\d+)\.\s+")
HEADING_RE = re.compile(r"^#{1,6}\s+")


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    if not text.startswith("---\n"):
        return {}, ["SKILL.md must start with YAML frontmatter '---'"]
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, ["SKILL.md frontmatter closing '---' not found"]
    block = text[4:end]
    data: dict[str, str] = {}
    current_key: str | None = None
    multiline_vals: list[str] = []
    for raw_line in block.splitlines():
        if re.match(r"^[A-Za-z0-9_-]+:\s*", raw_line):
            if current_key and multiline_vals:
                data[current_key] = " ".join(multiline_vals).strip()
                multiline_vals = []
            k, v = raw_line.split(":", 1)
            v = v.strip()
            current_key = k.strip()
            if v in (">-", ">", "|-", "|"):
                multiline_vals = []
            else:
                data[current_key] = v.strip("'\"")
                current_key = None
        elif current_key and raw_line.startswith((" ", "\t")):
            multiline_vals.append(raw_line.strip())
    if current_key and multiline_vals:
        data[current_key] = " ".join(multiline_vals).strip()
    return data, errors


def load_extra_deny(path: Path | None) -> list[re.Pattern[str]]:
    if not path:
        return []
    patterns: list[re.Pattern[str]] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            patterns.append(re.compile(stripped, re.IGNORECASE))
        except re.error as exc:
            raise ValueError(f"Invalid regex in {path}:{idx}: {exc}") from exc
    return patterns


def lint_skill(skill_dir: Path, extra_deny: list[re.Pattern[str]]) -> list[str]:
    errors: list[str] = []
    if not skill_dir.is_dir():
        return [f"Skill directory not found: {skill_dir}"]

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"Missing required file: {skill_md}"]

    skill_text = skill_md.read_text(encoding="utf-8")
    skill_lines = skill_text.splitlines()
    skill_bytes = skill_md.stat().st_size
    if len(skill_lines) > 500:
        errors.append(f"SKILL.md exceeds 500 lines ({len(skill_lines)})")
    if skill_bytes > 20480:
        errors.append(f"SKILL.md exceeds 20,480 bytes ({skill_bytes})")

    fm, fm_errs = parse_frontmatter(skill_text)
    errors.extend(fm_errs)
    name = fm.get("name", "")
    desc = fm.get("description", "")
    if not re.match(r"^[a-z0-9-]{1,64}$", name):
        errors.append(f"SKILL.md frontmatter 'name' invalid: {name!r}")
    if not desc or len(desc) > 1024:
        errors.append(f"SKILL.md frontmatter 'description' must be 1..1024 chars (got {len(desc)})")

    for md_path in sorted(skill_dir.rglob("*.md")):
        rel = md_path.relative_to(skill_dir)
        lines = md_path.read_text(encoding="utf-8").splitlines()

        prev_num: int | None = None
        in_code_block = False

        for lineno, line in enumerate(lines, 1):
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                prev_num = None
                continue

            if not in_code_block:
                if HEADING_RE.match(line):
                    prev_num = None
                m_list = LIST_ITEM_RE.match(line)
                if m_list:
                    num = int(m_list.group(1))
                    if prev_num is not None and num == prev_num:
                        errors.append(f"{rel}:{lineno}: duplicate list number '{num}.'")
                    prev_num = num
                elif line.strip() == "":
                    pass
                elif not line.startswith((" ", "\t", "-")):
                    prev_num = None

            if m := UUID_RE.search(line):
                errors.append(f"{rel}:{lineno}: real TrueWatch object UUID ({m.group(0)})")
            if m := HOME_PATH_RE.search(line):
                errors.append(f"{rel}:{lineno}: local home path ({m.group(0)})")
            for m in EMAIL_RE.finditer(line):
                domain = m.group(1).lower()
                if domain not in ALLOWED_EMAIL_DOMAINS:
                    errors.append(f"{rel}:{lineno}: non-placeholder email ({m.group(0)})")
            for m in IPV4_RE.finditer(line):
                ip = m.group(1)
                octets = [int(o) for o in ip.split(".")]
                if any(o > 255 for o in octets):
                    continue
                if ip not in ALLOWED_IPV4_EXACT and not ip.startswith(ALLOWED_IPV4_PREFIXES):
                    errors.append(f"{rel}:{lineno}: non-RFC5737 IPv4 literal ({ip})")
            for label, pat in INTERNAL_PATTERNS:
                if m := pat.search(line):
                    errors.append(f"{rel}:{lineno}: {label} ({m.group(0)!r})")
            for pat in extra_deny:
                if m := pat.search(line):
                    errors.append(f"{rel}:{lineno}: private deny-list match ({m.group(0)!r})")
            for m in REL_LINK_RE.finditer(line):
                target = (md_path.parent / m.group(1)).resolve()
                if not target.exists():
                    errors.append(f"{rel}:{lineno}: broken relative link ({m.group(1)})")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint TrueWatch agent skill files.")
    parser.add_argument("--skill-dir", type=Path, default=DEFAULT_SKILL_DIR)
    parser.add_argument("--extra-deny-file", type=Path, default=None)
    args = parser.parse_args()

    extra_deny = load_extra_deny(args.extra_deny_file)
    errors = lint_skill(args.skill_dir, extra_deny)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"Lint failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    md_count = len(list(args.skill_dir.rglob("*.md")))
    print(f"OK: {args.skill_dir.name} passed all checks ({md_count} markdown files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
