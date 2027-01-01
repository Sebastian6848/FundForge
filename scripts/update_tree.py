"""Maintain the repository file index in AGENTS.md without touching hand-written instructions."""

import argparse
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "AGENTS.md"
START = "<!-- file-tree:start -->"
END = "<!-- file-tree:end -->"


def render(tree, prefix=""):
    entries = sorted(tree, key=lambda key: (not tree[key], key))
    for index, name in enumerate(entries):
        last = index == len(entries) - 1
        branch = "└── " if last else "├── "
        yield prefix + branch + name + ("/" if tree[name] else "")
        if tree[name]:
            yield from render(tree[name], prefix + ("    " if last else "│   "))


def file_tree():
    files = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
    )
    # Local drafts, reference templates and unpublished screenshots may be absent in a clean checkout.
    tracked = set(subprocess.check_output(
        ["git", "ls-files", "--cached", "-z"], cwd=ROOT
    ).decode().split("\0"))
    tree = {}
    for name in files.decode().split("\0"):
        if name not in tracked and name.startswith(("spec/", "文档模板/", "docs/images/")):
            continue
        path = ROOT / name
        if not (path.is_file() or path.is_symlink()):
            continue
        node = tree
        for part in Path(name).parts:
            node = node.setdefault(part, {})
    return "\n".join(["```text", "FundForge/", *render(tree), "```"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    guide = GUIDE.read_text(encoding="utf-8")
    if guide.count(START) != 1 or guide.count(END) != 1 or guide.index(START) > guide.index(END):
        raise SystemExit("AGENTS.md 文件树标记缺失或重复")
    updated = guide.split(START)[0] + START + "\n" + file_tree() + "\n" + END + guide.split(END)[1]
    if guide != updated:
        if args.check:
            raise SystemExit("文件树已过期，请运行 python3 scripts/update_tree.py")
        GUIDE.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
