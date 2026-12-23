"""Recupera el contenido de avisos institucionales ya renderizados."""
from html.parser import HTMLParser


class _ContenidoInstitucional(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.nivel = 0
        self.partes: list[str] = []
        self.encontrado = False

    def handle_starttag(self, tag, attrs):
        clases = dict(attrs).get("class", "") or ""
        if (not self.nivel and not self.encontrado and tag in {"td", "div"}
                and "email-copy" in clases.split()):
            self.nivel = 1
            self.encontrado = True
        elif self.nivel:
            self.partes.append(self.get_starttag_text())
            if tag not in {"br", "img", "hr", "meta", "input", "link"}:
                self.nivel += 1

    def handle_endtag(self, tag):
        if self.nivel:
            self.nivel -= 1
            if self.nivel:
                self.partes.append(f"</{tag}>")

    def handle_data(self, data):
        if self.nivel:
            self.partes.append(data)

    def handle_entityref(self, name):
        self.handle_data(f"&{name};")

    def handle_charref(self, name):
        self.handle_data(f"&#{name};")

    def handle_startendtag(self, tag, attrs):
        if self.nivel:
            self.partes.append(self.get_starttag_text())


def extraer_contenido(cuerpo: str) -> str | None:
    parser = _ContenidoInstitucional()
    parser.feed(cuerpo)
    return "".join(parser.partes) if parser.encontrado else None
