import re
from pathlib import Path


class SafetyError(ValueError):
    pass


BLOCKED_COMMAND_PATTERNS = [
    r"\brm\s+-rf\b",
    r"\bdel\s+/[fsq]\b",
    r"\brmdir\s+/s\b",
    r"\bformat\b",
    r"\bdiskpart\b",
    r"\bshutdown\b",
    r"\brestart-computer\b",
    r"\bstop-computer\b",
    r"\bRemove-Item\b.*\s-Recurse\b.*\s-Force\b",
]


def resolve_project_path(project_root: Path, path_value: str) -> Path:
    root = project_root.resolve()
    candidate = Path(path_value)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()

    if resolved != root and root not in resolved.parents:
        raise SafetyError(f"path is outside project root: {path_value}")
    return resolved


def validate_shell_command(command: str) -> str:
    normalized = command.strip()
    if not normalized:
        raise SafetyError("shell command cannot be empty")

    lowered = normalized.lower()
    if re.fullmatch(r"(date|time)(\s+.*)?", lowered):
        raise SafetyError("Windows date/time commands can block for input; use PowerShell Get-Date instead")
    for pattern in BLOCKED_COMMAND_PATTERNS:
        if re.search(pattern, lowered, flags=re.IGNORECASE):
            raise SafetyError(f"blocked potentially dangerous shell command: {command}")
    return normalized
