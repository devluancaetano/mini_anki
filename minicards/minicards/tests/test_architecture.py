"""Testes de arquitetura: a regra "só chamamos camadas de baixo" vira teste.

Equivale, em pequeno, à regra do Anki de que o Rust nunca chama Python/TypeScript.
"""

import ast
import json
import unittest
from pathlib import Path

from minicards.api.server import ROUTES

SRC = Path(__file__).resolve().parent.parent / "src" / "minicards"
ROOT = SRC.parent.parent

# camada -> pacotes que ela NÃO pode importar
FORBIDDEN = {
    "domain": {"minicards.api", "minicards.persistence", "minicards.addons", "minicards.app"},
    "persistence": {"minicards.api", "minicards.addons", "minicards.app"},
    "api": {"minicards.persistence", "minicards.addons", "minicards.app"},
    "addons": {"minicards.api", "minicards.persistence", "minicards.app"},
}


def imports_of(path: Path) -> set[str]:
    package = ".".join(path.relative_to(SRC.parent).with_suffix("").parts[:-1])
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:  # import relativo: resolve contra o pacote do arquivo
                parts = package.split(".")
                parts = parts[: len(parts) - (node.level - 1)]
                base = ".".join(parts + ([base] if base else []))
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)
    return found


class ArchitectureTest(unittest.TestCase):
    def test_layers_only_depend_downwards(self):
        for layer, banned in FORBIDDEN.items():
            for path in (SRC / layer).glob("*.py"):
                for imported in imports_of(path):
                    for bad in banned:
                        self.assertFalse(
                            imported == bad or imported.startswith(bad + "."),
                            f"{path.relative_to(ROOT)} importa {imported}, proibido para a camada {layer}",
                        )

    def test_openapi_contract_matches_the_routes(self):
        spec = json.loads((ROOT / "openapi.json").read_text(encoding="utf8"))
        documented = {(m.upper(), p) for p, ops in spec["paths"].items() for m in ops}
        implemented = {(m, t) for m, t, _ in ROUTES}
        self.assertEqual(documented, implemented)


if __name__ == "__main__":
    unittest.main()
