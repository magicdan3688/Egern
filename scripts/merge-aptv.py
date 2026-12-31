#!/usr/bin/env python3
"""Merge Gary upstream IPTV Surge rules with local Gooodies supplement rules."""

from __future__ import annotations

import datetime
import pathlib
import sys
import urllib.error
import urllib.request

GARY_URL = "https://raw.githubusercontent.com/marcuccilli/gary/main/iptv_surge.list"
MIN_GARY_RULES = 100

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
GOOODIES_PATH = REPO_ROOT / "scripts" / "aptv-gooodies.txt"
OUTPUT_PATH = REPO_ROOT / "APTV.list"


def fetch_gary_rules(url: str) -> list[str]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "aptv-merge-script/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            if resp.status != 200:
                raise RuntimeError(f"Unexpected HTTP status {resp.status} from {url}")
            text = resp.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Failed to fetch Gary upstream list: {exc}") from exc

    return parse_rules(text)


def parse_rules(text: str) -> list[str]:
    rules: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("//") or line.startswith(";"):
            continue
        rules.append(line)
    return rules


def parse_rule_parts(rule: str) -> tuple[str, str]:
    parts = [p.strip() for p in rule.split(",")]
    if len(parts) < 2:
        return ("", "")
    return (parts[0].upper(), parts[1].lower())


def is_covered_by_gary(
    rule: str,
    gary_exact: set[str],
    gary_suffixes: set[str],
) -> bool:
    if rule.lower() in gary_exact:
        return True

    rule_type, target = parse_rule_parts(rule)
    if rule_type in ("DOMAIN", "DOMAIN-SUFFIX") and target:
        for suffix in gary_suffixes:
            if target == suffix or target.endswith("." + suffix):
                return True
    return False


def main() -> int:
    try:
        gary_rules = fetch_gary_rules(GARY_URL)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if len(gary_rules) < MIN_GARY_RULES:
        print(
            f"ERROR: Gary upstream returned only {len(gary_rules)} rules "
            f"(minimum required: {MIN_GARY_RULES}). Aborting without writing output.",
            file=sys.stderr,
        )
        return 1

    if not GOOODIES_PATH.is_file():
        print(f"ERROR: Gooodies rule file not found: {GOOODIES_PATH}", file=sys.stderr)
        return 1

    gooodies_rules = parse_rules(GOOODIES_PATH.read_text(encoding="utf-8"))

    gary_exact = {r.lower() for r in gary_rules}
    gary_suffixes = {
        target
        for r in gary_rules
        for rule_type, target in [parse_rule_parts(r)]
        if rule_type == "DOMAIN-SUFFIX" and target
    }

    added_gooodies: list[str] = []
    skipped_gooodies: list[str] = []
    for rule in gooodies_rules:
        if is_covered_by_gary(rule, gary_exact, gary_suffixes):
            skipped_gooodies.append(rule)
        else:
            added_gooodies.append(rule)

    added_gooodies.sort(key=lambda r: r.lower())
    merged_rules = gary_rules + added_gooodies

    if OUTPUT_PATH.is_file():
        existing_rules = parse_rules(OUTPUT_PATH.read_text(encoding="utf-8"))
        if existing_rules == merged_rules:
            print(
                f"No changes detected ({len(merged_rules)} rules: "
                f"Gary {len(gary_rules)} + Gooodies {len(added_gooodies)})."
            )
            return 0

    today_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    header = [
        "# APTV Merged Rule Set",
        f"# Source (Gary): {GARY_URL}",
        "# Source (Gooodies): scripts/aptv-gooodies.txt",
        f"# Count: {len(merged_rules)} total (Gary: {len(gary_rules)}, Gooodies added: {len(added_gooodies)})",
        f"# Updated: {today_utc} (UTC)",
        "",
    ]

    output_text = "\n".join(header + merged_rules) + "\n"
    OUTPUT_PATH.write_text(output_text, encoding="utf-8")

    print(
        f"Updated {OUTPUT_PATH.name}: {len(merged_rules)} rules "
        f"(Gary {len(gary_rules)} + Gooodies {len(added_gooodies)}, "
        f"deduplicated {len(skipped_gooodies)})."
    )
    if skipped_gooodies:
        print("Deduplicated Gooodies rules:")
        for r in skipped_gooodies:
            print(f"  - {r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
