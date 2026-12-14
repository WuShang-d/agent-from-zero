"""Skill registry: a catalog in the system prompt, full text on demand.

``skills/<name>/SKILL.md`` files carry YAML frontmatter (``name``,
``description``) plus the instructions. Startup scans the directory and keeps
only the metadata in ``SKILL_REGISTRY``; the body is loaded into the
conversation only when the model calls ``load_skill``.

That split is the point: the catalog is cheap and always visible, while the
full text costs tokens only for sessions that actually use the skill.
"""

from __future__ import annotations

from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"

SKILL_REGISTRY: dict[str, dict[str, str]] = {}


def _strip_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _read_block(lines: list[str], start: int, folded: bool) -> tuple[str, int]:
    """Collect an indented YAML block starting at ``start``."""
    block: list[str] = []
    i = start
    while i < len(lines):
        line = lines[i]
        if line.strip() and not line.startswith((" ", "\t")):
            break
        block.append(line)
        i += 1

    indents = [len(line) - len(line.lstrip()) for line in block if line.strip()]
    indent = min(indents) if indents else 0  # blank lines must not count
    content = [line[indent:].rstrip() for line in block]

    if folded:
        paragraphs: list[str] = []
        current: list[str] = []
        for line in content:
            if line.strip():
                current.append(line.strip())
            elif current:
                paragraphs.append(" ".join(current))
                current = []
        if current:
            paragraphs.append(" ".join(current))
        return " ".join(paragraphs), i

    return "\n".join(content).strip("\n"), i


def _parse_yaml_subset(lines: list[str]) -> dict[str, str]:
    """Parse the flat ``key: value`` subset used by skill frontmatter.

    Supports plain and quoted scalars plus ``|`` / ``>`` blocks (with optional
    ``-`` chomping). Nested mappings are not needed, so they are ignored.
    """
    meta: dict[str, str] = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        i += 1
        if not stripped or stripped.startswith("#") or line.startswith((" ", "\t")):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key = key.strip()
        value = value.strip()
        if value in ("|", ">", "|-", ">-"):
            meta[key], i = _read_block(lines, i, value.startswith(">"))
            continue
        meta[key] = _strip_quotes(value)
    return meta


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    """Split ``---`` frontmatter from the body; unmarked files are all body."""
    lines = raw.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, raw

    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            meta = _parse_yaml_subset(lines[1:index])
            return meta, "\n".join(lines[index + 1:])

    return {}, raw


def _first_heading(raw: str) -> str:
    for line in raw.splitlines():
        if line.lstrip().startswith("#"):
            return line.lstrip("#").strip()
    return ""


def scan_skills(directory: Path | None = None) -> dict[str, dict[str, str]]:
    """Build a registry from ``directory``; missing directories scan as empty."""
    root = directory or SKILLS_DIR
    registry: dict[str, dict[str, str]] = {}

    if not root.is_dir():
        return registry

    for skill_dir in sorted(root.iterdir()):
        if not skill_dir.is_dir():
            continue
        manifest = skill_dir / "SKILL.md"
        if not manifest.is_file():
            continue
        try:
            raw = manifest.read_text(encoding="utf-8")
        except OSError:
            continue

        meta, body = _parse_frontmatter(raw)
        name = meta.get("name") or skill_dir.name
        description = (
            meta.get("description")
            or _first_heading(body)
            or skill_dir.name.replace("-", " ")
        )
        registry[name] = {
            "name": name,
            "description": description,
            # The catalog already carries name and description, so only the body
            # is worth spending tokens on when the skill is loaded.
            "content": body.strip(),
            "path": str(manifest),
        }

    return registry


def reload_skills() -> None:
    """Rescan the skills directory in place, keeping ``SKILL_REGISTRY`` identity."""
    SKILL_REGISTRY.clear()
    SKILL_REGISTRY.update(scan_skills())


def list_skills() -> str:
    """Catalog line per skill, for the system prompt."""
    return "\n".join(
        f"- **{skill['name']}**: {skill['description']}"
        for skill in SKILL_REGISTRY.values()
    )


def load_skill(name: str) -> str:
    """Return a skill's full text. Lookup is by registry key, never by path."""
    skill = SKILL_REGISTRY.get(name.strip())
    if skill is None:
        available = ", ".join(SKILL_REGISTRY) or "(none)"
        return f"Skill not found: {name}. Available: {available}"
    return skill["content"] or f"Skill {name} has no content."


reload_skills()
