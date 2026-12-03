# MiniCards

[![CI](https://github.com/devluancaetano/mini_anki/actions/workflows/ci.yml/badge.svg)](https://github.com/devluancaetano/mini_anki/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![Tests](https://img.shields.io/badge/tests-31%20passing-brightgreen)

**A layered, mini Anki: a spaced-repetition flashcard app built to study software architecture.**

I built MiniCards for the Software Architecture course at UDESC (2026/2). After studying the
architecture of [`ankitects/anki`](https://github.com/ankitects/anki), I reproduced its key ideas at
a small scale: strict layers, an explicit contract between them, events for extensibility, and
transactions with undo. It uses **only the Python standard library**.

![Study session](docs/screenshots/study-session.png)

## Highlights

- **Strict layered architecture.** Each layer only calls the layers below it, and an automated test enforces this by reading every package's imports.
- **Ports & adapters.** The domain defines a `Repository` port and SQLite implements it, so the domain never touches the database.
- **Unit of Work.** A review updates the card and logs the review in a single transaction. If anything fails, nothing is half-written.
- **Undo** for up to 30 steps.
- **SM-2 scheduler** written as pure, deterministic logic.
- **Observer-based add-ons.** Extensions subscribe to domain events, and a buggy add-on is isolated so it can't break a review.
- **Explicit API contract.** `openapi.json` is checked against the real route table by a test.
- **Security defenses** inspired by Anki's media server: a static-file allowlist, `Origin` checks on POST, a strict CSP, and no HTML injection in the UI.

## Architecture

```
 Web UI (HTML/JS)                src/minicards/web/
          │  HTTP + JSON (contract: openapi.json)
 HTTP API                        src/minicards/api/server.py
          │  calls
 Domain                          src/minicards/domain/
   models · SM-2 scheduler · events (Observer) · service · Repository port
          │  Repository port (implemented by the layer below)
 Persistence                     src/minicards/persistence/sqlite_repo.py
          └─ SQLite with transactions (Unit of Work)

 Add-ons                         src/minicards/addons/   (only know the EventBus)
 Composition root                src/minicards/app.py    (the only place that wires everything)
```

Design decisions and trade-offs are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

### What each part borrows from Anki

| MiniCards | In Anki | Idea |
| --- | --- | --- |
| `openapi.json` | `proto/anki/*.proto` | Contract between layers |
| `domain/events.py` | `pylib/anki/hooks.py`, `qt/aqt/gui_hooks.py` | Observer for extensions |
| `repo.transaction()` | `Collection::transact` (`rslib/src/collection/transact.rs`) | Unit of Work with rollback |
| `CollectionService.undo` | `rslib/src/undo/` | Undo limited to 30 steps |
| `domain/scheduler.py` | `rslib/src/scheduler/` | Scheduling as pure logic |
| `api/server.py` | `qt/aqt/mediasrv.py` | Web/backend bridge with defenses |
| `tests/test_architecture.py` | `docs/language_bridge.md` | Dependency rule |

## Getting started

Requires Python 3.10 or newer. There is nothing to install.

```bash
git clone https://github.com/devluancaetano/mini_anki.git
cd mini_anki
python run.py                    # opens http://127.0.0.1:8000
python run.py --db study.db      # choose the SQLite file
```

In the UI you can create a deck, add cards, study them (Again, Hard, Good, Easy) and use **Undo** to revert the last review.

## Tests

```bash
python -m unittest discover -s tests -t .
```

There are 31 tests covering the scheduler, the service (including rollback on failure), persistence, events, the HTTP API and the architecture rules. They run on Python 3.10–3.13 in GitHub Actions on every push.

## Known limitations

- Single-threaded HTTP server (`http.server`). It's enough for personal use and demos.
- Undo history lives in memory and is lost when the app restarts.
- Simple SM-2 scheduler, with no learning states and no FSRS.
- No authentication and no sync between devices.

## License

[MIT](LICENSE) © Luan Caetano
