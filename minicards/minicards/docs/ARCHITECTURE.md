# Arquitetura do MiniCards

## Visão geral

Quatro camadas e uma raiz de composição. As setas são chamadas; nada chama para cima.

| Camada | Responsabilidade | Pode importar |
| --- | --- | --- |
| Web (`web/`) | Mostrar cartões e coletar respostas | nada (fala com a API por HTTP) |
| API (`api/`) | Traduzir HTTP/JSON em chamadas ao serviço e erros em status | `domain` |
| Domínio (`domain/`) | Regras: validação, SM-2, undo, eventos | só a si mesmo |
| Persistência (`persistence/`) | SQLite, transações | `domain` (modelos, erros) |
| Add-ons (`addons/`) | Extensões que reagem a eventos | `domain` |
| Composição (`app.py`) | Monta o grafo de objetos | todas |

Esses limites são verificados por `tests/test_architecture.py`.

## Decisões

1. **Domínio define a porta, a persistência a implementa** (`domain/ports.py`).
   No Anki o armazenamento fica dentro do núcleo Rust; aqui o domínio não conhece
   SQLite, o que torna os testes rápidos e permite trocar o banco.
   *Custo:* a persistência importa tipos do domínio (modelos e erros).
2. **Unit of Work em `transaction()`.** Revisar um cartão atualiza o cartão e grava
   a revisão na mesma transação; se algo falhar, nada fica pela metade
   (`test_failed_review_changes_nothing`). Equivale a `Collection::transact`.
3. **Undo no serviço, com limite de 30.** O passo só sai da pilha depois de
   desfeito com sucesso. *Custo:* a pilha vive em memória.
4. **Eventos isolam falhas.** Um add-on com defeito é registrado em log e não
   interrompe a revisão (o Anki, em `runHook`, remove o hook e relança o erro).
5. **Contrato explícito em `openapi.json`**, conferido contra a lista de rotas
   (`ROUTES`) por teste. É o análogo leve dos `.proto` do Anki.
6. **Defesas inspiradas no `mediasrv.py`:** arquivos estáticos só de uma lista
   fixa; POST com `Origin` fora de localhost recebe 403; `Content-Security-Policy`
   restritiva; a interface usa `textContent` e nunca injeta HTML.
7. **Intervalo máximo de 36.500 dias.** Os testes mostraram que, sem limite, muitas
   revisões "fácil" estouravam o tipo de data (bug corrigido, com teste de regressão).

## Mapeamento com os atributos de qualidade do estudo

| Atributo | Onde aparece no MiniCards |
| --- | --- |
| Confiabilidade dos dados | `transaction()`, rollback, undo |
| Modificabilidade | porta `Repository`, `EventBus`, contrato OpenAPI, teste de arquitetura |
| Segurança | lista fixa de estáticos, checagem de `Origin`, CSP, `textContent` |
| Desempenho | consulta de vencidos com índice `idx_cards_due(deck_id, due)` |

## Como estender

- **Novo comportamento reativo:** assine um evento no `EventBus` (exemplo em
  `addons/review_counter.py`), sem editar o domínio.
- **Novo banco:** implemente `Repository` e injete em `app.create_service`.
- **Novo endpoint:** adicione a rota em `ROUTES`, o handler `_h_<nome>` e o caminho
  no `openapi.json` (o teste de contrato avisa se faltar algum).
