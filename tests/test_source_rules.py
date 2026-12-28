import dis
import inspect
import tokenize
from pathlib import Path
from types import CodeType

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCES = sorted((ROOT / "backend").rglob("*.py")) + sorted((ROOT / "tests").rglob("*.py"))


def contains_docstring(code: CodeType) -> bool:
    if code.co_flags & inspect.CO_NEWLOCALS and code.co_consts and not code.co_name.startswith("<"):
        if isinstance(code.co_consts[0], str):
            return True
    if any(
        item.opname == "STORE_NAME" and item.argval == "__doc__"
        for item in dis.get_instructions(code)
    ):
        return True
    return any(contains_docstring(item) for item in code.co_consts if isinstance(item, CodeType))


@pytest.mark.parametrize("path", SOURCES, ids=lambda path: str(path.relative_to(ROOT)))
def test_python_source_has_no_comments_docstrings_or_oversized_files(path: Path) -> None:
    source = path.read_text()
    with path.open("rb") as stream:
        comments = [
            token for token in tokenize.tokenize(stream.readline) if token.type == tokenize.COMMENT
        ]
    assert not comments, "Use descriptive names and types instead of source comments."
    assert not contains_docstring(compile(source, str(path), "exec")), (
        "Use names instead of docstrings."
    )
    assert len(source.splitlines()) <= 300, "Split this file into focused responsibilities."
