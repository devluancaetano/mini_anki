"""Erros do domínio. A camada de API os traduz para códigos HTTP."""


class DomainError(Exception):
    """Base de todos os erros esperados do domínio."""


class NotFound(DomainError):
    """O deck ou o cartão pedido não existe."""


class InvalidInput(DomainError):
    """Dados recebidos são inválidos."""


class NothingToUndo(DomainError):
    """A pilha de undo está vazia."""
