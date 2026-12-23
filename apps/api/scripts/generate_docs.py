"""Generate Mintlify's MCP pages and publish a copy of the canonical OpenAPI contract."""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any, Never

from homepedia_api.mcp.server import create_server

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "apps/docs"
REFERENCE = DOCS / "reference"
OPENAPI = ROOT / "apps/api/openapi.json"
EXAMPLES: dict[str, dict[str, Any]] = {
    "get_catalogue": {},
    "list_territories": {"filters": {"q": "lyon"}, "limit": 2},
    "list_indicators": {"filters": {"level": "commune", "code": "69123"}, "limit": 2},
    "compare_communes": {"selection": {"codes": ["01053", "69123"]}},
    "list_themes": {"category": "environment_risks"},
    "list_theme_indicators": {
        "theme": "income",
        "filters": {"level": "commune", "code": "69123"},
        "limit": 2,
    },
    "compare_theme_territories": {
        "theme": "rents",
        "selection": {"codes": ["01053", "69123"], "segment": "flat"},
    },
    "get_territory_profile": {
        "level": "commune",
        "code": "69123",
        "themes": ["income", "risks", "clay_risk"],
    },
    "list_urban_planning_zones": {
        "commune": "01053",
        "include_geometry": False,
        "limit": 10,
    },
}


def json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


def page(title: str, body: str) -> str:
    return f"---\ntitle: {json.dumps(title, ensure_ascii=False)}\n---\n\n{body}\n"


async def reference_files() -> dict[Path, str]:
    def unused_engine() -> Never:
        raise RuntimeError("Reference generation must not query the database.")

    server = create_server(unused_engine)
    tools = sorted(await server.list_tools(), key=lambda tool: tool.name)
    resources = sorted(await server.list_resources(), key=lambda resource: str(resource.uri))
    prompts = sorted(await server.list_prompts(), key=lambda prompt: prompt.name)
    files = {REFERENCE / "openapi.json": OPENAPI.read_text()}
    navigation: list[str] = []
    sections: list[str] = []

    for section, prefix, items in (
        ("Outils", "tool", tools),
        ("Ressources", "resource", resources),
        ("Prompts", "prompt", prompts),
    ):
        links = []
        for index, item in enumerate(items, start=1):
            entry = item.model_dump(mode="json", by_alias=True, exclude_none=True)
            name = item.name
            slug = f"{prefix}-{index}" if prefix == "resource" else f"{prefix}-{name}"
            sections.append(slug)
            links.append(f"- [{name}](/reference/mcp/{slug})")
            detail = f"{entry.get('description', '')}\n\n"
            if prefix == "tool":
                example = json_text({"name": name, "arguments": EXAMPLES[name]})
                detail += f"## Exemple d'appel\n\n```json\n{example}\n```\n\n"
            if prefix == "resource":
                detail += f"URI `{entry['uri']}`\n\n"
            detail += f"## Définition MCP\n\n```json\n{json_text(entry)}\n```"
            files[REFERENCE / "mcp" / f"{slug}.mdx"] = page(name, detail)

        navigation.append(f"## {section}\n\n" + ("\n".join(links) or "Aucun."))

    files[REFERENCE / "mcp/index.mdx"] = page(
        "Référence MCP",
        "[Connexion et exemples](/guides/mcp)\n\n" + "\n\n".join(navigation),
    )
    config_path = DOCS / "docs.json"
    config = json.loads(config_path.read_text())
    mcp_tab = next(tab for tab in config["navigation"]["tabs"] if tab["tab"] == "MCP")
    mcp_tab["pages"] = ["reference/mcp/index", *(f"reference/mcp/{slug}" for slug in sections)]
    files[config_path] = json_text(config) + "\n"
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = asyncio.run(reference_files())
    stale = set(REFERENCE.rglob("*.*")) - files.keys()
    if args.check:
        changed = stale | {
            path
            for path, contents in files.items()
            if not path.is_file() or path.read_text() != contents
        }
        if changed:
            paths = "\n".join(str(path.relative_to(ROOT)) for path in sorted(changed))
            raise SystemExit(f"Run bun run docs:generate to update:\n{paths}")
        return
    for path in stale:
        path.unlink()
    for path, contents in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)


if __name__ == "__main__":
    main()
