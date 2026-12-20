#!/usr/bin/env python3
"""
Verify index.html integrity:
1. Ensure no leftover dark-theme Tailwind classes remain.
2. Extract all inline <script> blocks and validate JS syntax with `node --check`.
"""

import os
import re
import subprocess
import sys
import tempfile


def main() -> int:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    html_path = os.path.join(repo_root, "index.html")

    with open(html_path, "r", encoding="utf-8") as f:
        html = f.read()

    # 1. Check leftover dark-mode classes
    patterns = [
        r"\btext-white\b",
        r"\bbg-black\b",
        r"\bbg-purple-9\d*\b",
        r"\btext-gray-[234]00\b",
        r"\bborder-white/",
        r"\btext-yellow-300\b",
    ]
    leftovers = []
    for idx, line in enumerate(html.splitlines(), 1):
        for pat in patterns:
            if re.search(pat, line):
                leftovers.append((idx, pat, line.strip()))

    print(f"Leftover dark-theme matches: {len(leftovers)}")
    for line_no, pat, text in leftovers[:25]:
        print(f"  L{line_no} [{pat}]: {text[:120]}")

    # 2. Extract inline scripts and check JS syntax via node --check
    scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
    print(f"Extracted {len(scripts)} inline <script> blocks")
    for i, code in enumerate(scripts):
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".js", encoding="utf-8", delete=False
            ) as tmp_file:
                tmp_path = tmp_file.name
                tmp_file.write(code)
            res = subprocess.run(
                ["node", "--check", tmp_path], capture_output=True, text=True
            )
            if res.returncode != 0:
                print(f"Syntax error in script {i}:\n{res.stderr}")
                return 1
            print(f"  Script {i}: node --check OK ({len(code.splitlines())} lines)")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)

    if leftovers:
        return 2

    print("ALL CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
