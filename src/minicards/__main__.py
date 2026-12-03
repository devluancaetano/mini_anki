import argparse

from .app import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="MiniCards: um mini-Anki em camadas")
    parser.add_argument("--db", default="minicards.db", help="arquivo SQLite (padrão: minicards.db)")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = create_server(args.db, "127.0.0.1", args.port)
    print(f"MiniCards em http://127.0.0.1:{server.server_port}  (Ctrl+C para sair)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
