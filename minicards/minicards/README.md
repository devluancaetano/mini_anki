# MiniCards

Um mini-Anki em camadas, criado para o item 5 do trabalho de Arquitetura de
Software (UDESC Alto Vale, ARS 2026/2). Ele reproduz, em pequeno, as ideias
arquiteturais que encontramos no repositório `ankitects/anki`: camadas estritas,
contrato entre elas, eventos para extensão e transações com undo.

Python 3.10+ e **nenhuma dependência externa** (só biblioteca padrão).

## Como rodar

```bash
python run.py                    # abre em http://127.0.0.1:8000
python run.py --db estudo.db     # escolhe o arquivo SQLite
python -m unittest discover -s tests -t .    # 31 testes
```

Na interface: crie um deck, adicione cartões, estude (Errei, Difícil, Bom, Fácil)
e use **Desfazer** para reverter a última revisão.

## Arquitetura

```
 Interface web (HTML/JS)         src/minicards/web/
          │  HTTP + JSON (contrato: openapi.json)
 API HTTP                        src/minicards/api/server.py
          │  chama
 Domínio                         src/minicards/domain/
   modelos · agendador SM-2 · eventos (Observer) · serviço · porta Repository
          │  porta Repository (a camada de baixo a implementa)
 Persistência                    src/minicards/persistence/sqlite_repo.py
          └─ SQLite, com transações (Unit of Work)

 Add-ons                         src/minicards/addons/   (só conhecem o EventBus)
 Raiz de composição              src/minicards/app.py    (único que liga tudo)
```

A regra de ouro é a mesma do Anki: **cada camada só chama as de baixo**.
O teste `tests/test_architecture.py` a verifica lendo os imports de cada pacote.

Detalhes e decisões em [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## O que cada parte herda do Anki

| MiniCards | No Anki | Ideia |
| --- | --- | --- |
| `openapi.json` | `proto/anki/*.proto` | contrato entre camadas |
| `domain/events.py` | `pylib/anki/hooks.py`, `qt/aqt/gui_hooks.py` | Observer para extensões |
| `repo.transaction()` | `Collection::transact` (`rslib/src/collection/transact.rs`) | Unit of Work com rollback |
| `CollectionService.undo` | `rslib/src/undo/` | undo com limite de 30 passos |
| `domain/scheduler.py` | `rslib/src/scheduler/` | agendamento como lógica pura |
| `api/server.py` | `qt/aqt/mediasrv.py` | ponte web e backend, com defesas |
| `tests/test_architecture.py` | `docs/language_bridge.md` | regra de dependência |

## Limitações conhecidas

- Servidor HTTP de thread única (`http.server`), suficiente para uso pessoal e demonstração.
- O undo fica em memória e se perde ao reiniciar o app.
- Agendador SM-2 simples: não há estados de aprendizado (learning) nem FSRS.
- Sem autenticação nem sincronização entre dispositivos.
