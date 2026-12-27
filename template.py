"""Run 'python template.py' to create missing SPI_agent files beside this script."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Each key is a Python package under src/. Add future modules to its tuple.
PACKAGES = {
    "api": (),
    "ingestion": (),
    "agent": ("graph", "state", "nodes", "prompts", "mcp_client"),
    "mcp_server": ("server", "rules", "schemas"),
    "mcp_server/tools": (
        "invoices",
        "orders",
        "shipments",
        "payments",
        "contracts",
        "communication",
        "calculator",
        "decisions",
    ),
    "workers": (),
    "database": (),
    "domain": (),
    "core": (),
    "ui": (),
}

DIRECTORIES = ("data", "evaluation", "tests", "docs", "infrastructure", ".github/workflows")
ROOT_FILES = ("docker-compose.yml", "pyproject.toml", ".env.example", ".gitignore", "README.md")


def create_file(path: Path) -> int:
    """Create one file exclusively. Never change an existing file or its timestamp."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.touch(exist_ok=False)
    except FileExistsError:
        if not path.is_file():
            raise
        return 0
    print(f"Created {path.relative_to(ROOT).as_posix()}")
    return 1


def main() -> None:
    created = 0
    for package, modules in PACKAGES.items():
        folder = ROOT / "src" / package
        for module in ("__init__", *modules):
            created += create_file(folder / f"{module}.py")

    for name in DIRECTORIES:
        folder = ROOT / name
        folder.mkdir(parents=True, exist_ok=True)
        # Git cannot track empty directories.
        if not any(folder.iterdir()):
            created += create_file(folder / ".gitkeep")

    for name in ROOT_FILES:
        created += create_file(ROOT / name)

    print(f"SPI_agent: {created} new files. Existing files left unchanged.")


if __name__ == "__main__":
    main()
