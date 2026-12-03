"""Camada de API: HTTP + JSON. Só conhece o serviço do domínio.

Equivale ao papel de qt/aqt/mediasrv.py no Anki, que liga a interface web ao
backend. Duas defesas inspiradas nele:
  * só servimos arquivos de uma lista fixa (nada de caminho vindo do cliente);
  * POSTs com cabeçalho Origin de fora de localhost são recusados.
"""

import json
import re
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

from ..domain.errors import DomainError, InvalidInput, NotFound, NothingToUndo
from ..domain.service import CollectionService

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
MAX_BODY = 1_000_000
LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]"}

# (método, modelo de caminho, nome do método do handler). É a fonte única das
# rotas: o teste de contrato compara esta lista com openapi.json.
ROUTES = [
    ("GET", "/api/decks", "list_decks"),
    ("POST", "/api/decks", "add_deck"),
    ("GET", "/api/decks/{deck_id}/cards", "list_cards"),
    ("POST", "/api/decks/{deck_id}/cards", "add_card"),
    ("GET", "/api/decks/{deck_id}/due", "due_cards"),
    ("POST", "/api/cards/{card_id}/review", "review"),
    ("POST", "/api/undo", "undo"),
]


def _compile(template: str) -> re.Pattern[str]:
    # "/api/cards/{card_id}/review" -> ^/api/cards/(?P<card_id>[0-9]+)/review$
    return re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[0-9]+)", template) + "$")


_COMPILED = [(m, _compile(t), name) for m, t, name in ROUTES]


def _json(obj: object) -> object:
    if hasattr(obj, "__dataclass_fields__"):
        data = asdict(obj)
        return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in data.items()}
    return obj


def _origin_allowed(origin: str | None) -> bool:
    if not origin:
        return True  # chamadas sem Origin (curl, testes) não vêm de um navegador
    host = urlparse(origin).hostname or ""
    return host in LOCAL_HOSTS or f"[{host}]" in LOCAL_HOSTS


def make_handler(service: CollectionService) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "MiniCards/0.1"

        # -- infraestrutura --------------------------------------------------
        def log_message(self, format: str, *args: object) -> None:  # silencioso
            pass

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'")
            self.end_headers()
            self.wfile.write(body)

        def _reply(self, status: int, payload: object) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send(status, body, "application/json; charset=utf-8")

        def _error(self, status: int, message: str) -> None:
            self._reply(status, {"error": message})

        def _read_json(self) -> dict:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise InvalidInput("Content-Length inválido") from None
            if length > MAX_BODY:
                raise InvalidInput("corpo grande demais")
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                raise InvalidInput("JSON inválido") from None
            if not isinstance(data, dict):
                raise InvalidInput("o corpo deve ser um objeto JSON")
            return data

        # -- despacho --------------------------------------------------------
        def _dispatch(self, method: str) -> None:
            path = urlparse(self.path).path
            if method == "GET" and path in STATIC:
                name, ctype = STATIC[path]
                self._send(HTTPStatus.OK, (WEB_DIR / name).read_bytes(), ctype)
                return
            if method == "POST" and not _origin_allowed(self.headers.get("Origin")):
                self._error(HTTPStatus.FORBIDDEN, "origem não permitida")
                return
            for m, regex, name in _COMPILED:
                match = regex.match(path)
                if m == method and match:
                    try:
                        status, payload = getattr(self, "_h_" + name)(
                            **{k: int(v) for k, v in match.groupdict().items()}
                        )
                        self._reply(status, payload)
                    except NotFound as exc:
                        self._error(HTTPStatus.NOT_FOUND, str(exc))
                    except NothingToUndo as exc:
                        self._error(HTTPStatus.CONFLICT, str(exc))
                    except (InvalidInput, DomainError) as exc:
                        self._error(HTTPStatus.BAD_REQUEST, str(exc))
                    return
            self._error(HTTPStatus.NOT_FOUND, "rota não encontrada")

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        # -- handlers (um por rota) -----------------------------------------
        def _h_list_decks(self):
            return 200, [_json(d) for d in service.list_decks()]

        def _h_add_deck(self):
            return 201, _json(service.add_deck(self._read_json().get("name")))

        def _h_list_cards(self, deck_id):
            return 200, [_json(c) for c in service.list_cards(deck_id)]

        def _h_add_card(self, deck_id):
            body = self._read_json()
            return 201, _json(service.add_card(deck_id, body.get("front"), body.get("back")))

        def _h_due_cards(self, deck_id):
            return 200, [_json(c) for c in service.due_cards(deck_id)]

        def _h_review(self, card_id):
            return 200, _json(service.review(card_id, self._read_json().get("grade")))

        def _h_undo(self):
            return 200, _json(service.undo())

    return Handler


def make_server(service: CollectionService, host: str = "127.0.0.1", port: int = 0) -> HTTPServer:
    return HTTPServer((host, port), make_handler(service))
