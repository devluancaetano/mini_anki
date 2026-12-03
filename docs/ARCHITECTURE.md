# MiniCards architecture

## Overview

MiniCards has four layers and a composition root. Arrows represent calls, and nothing calls upward.

| Layer | Responsibility | May import |
| --- | --- | --- |
| Web (`web/`) | Show cards and collect answers | nothing (talks to the API over HTTP) |
| API (`api/`) | Translate HTTP/JSON into service calls, and errors into status codes | `domain` |
| Domain (`domain/`) | Rules: validation, SM-2, undo, events | only itself |
| Persistence (`persistence/`) | SQLite and transactions | `domain` (models, errors) |
| Add-ons (`addons/`) | Extensions that react to events | `domain` |
| Composition (`app.py`) | Builds the object graph | everything |

`tests/test_architecture.py` enforces these boundaries.

## Decisions

1. **The domain defines the port and persistence implements it** (`domain/ports.py`).
   In Anki, storage lives inside the Rust core. Here the domain doesn't know about
   SQLite, which keeps tests fast and makes the database replaceable.
   *Cost:* persistence imports domain types (models and errors).
2. **Unit of Work in `transaction()`.** Reviewing a card updates the card and records
   the review in the same transaction. If anything fails, nothing is left half-done
   (`test_failed_review_changes_nothing`). This is equivalent to `Collection::transact`.
3. **Undo lives in the service, limited to 30 steps.** A step only leaves the stack after
   it has been undone successfully. *Cost:* the stack lives in memory.
4. **Events isolate failures.** A faulty add-on is logged and doesn't interrupt the review.
   Anki's `runHook` removes the hook and re-raises the error instead.
5. **Explicit contract in `openapi.json`.** A test checks it against the route list
   (`ROUTES`). It is a lightweight counterpart to Anki's `.proto` files.
6. **Defenses inspired by `mediasrv.py`.** Static files are served only from a fixed list,
   a POST whose `Origin` is not localhost gets a 403, the `Content-Security-Policy` is
   strict, and the UI uses `textContent` and never injects HTML.
7. **Maximum interval of 36,500 days.** Tests showed that, without a cap, many "easy"
   reviews in a row overflowed the date type. The bug was fixed and has a regression test.

## Mapping to the quality attributes from the study

| Attribute | Where it shows up in MiniCards |
| --- | --- |
| Data reliability | `transaction()`, rollback, undo |
| Modifiability | `Repository` port, `EventBus`, OpenAPI contract, architecture test |
| Security | Static-file allowlist, `Origin` check, CSP, `textContent` |
| Performance | Due-card query backed by the `idx_cards_due(deck_id, due)` index |

## How to extend it

- **New reactive behavior:** subscribe to an event on the `EventBus` (see
  `addons/review_counter.py`) without touching the domain.
- **New database:** implement `Repository` and inject it in `app.create_service`.
- **New endpoint:** add the route to `ROUTES`, a `_h_<name>` handler, and the path
  to `openapi.json`. The contract test flags anything that's missing.
