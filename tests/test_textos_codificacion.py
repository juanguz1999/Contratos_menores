"""Evita que textos con codificación rota lleguen a las vistas."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRS = (ROOT / "frontend" / "src", ROOT / "app" / "templates", ROOT / "app" / "routes")
SUFFIXES = {".vue", ".js", ".ts", ".html", ".py"}
BROKEN = ("Ã¡", "Ã©", "Ã­", "Ã³", "Ãº", "Ã±", "Ã", "Ã‰", "Ã", "Ã“", "Ãš", "Ã‘", "Â¿", "Â¡", "â€œ", "â€", "â€™", "�")


def test_textos_visibles_sin_mojibake():
    bad = []
    for directory in SOURCE_DIRS:
        for path in directory.rglob("*"):
            if path.suffix not in SUFFIXES:
                continue
            text = path.read_text(encoding="utf-8-sig")
            if any(fragment in text for fragment in BROKEN):
                bad.append(str(path.relative_to(ROOT)))
    assert not bad, "Textos con codificación incorrecta: " + ", ".join(bad)
