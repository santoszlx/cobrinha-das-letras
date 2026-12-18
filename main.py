"""Ponto de entrada: `python main.py` abre o jogo no menu."""
from __future__ import annotations

import argparse
import os
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Cobrinha das Letras: forme palavras comendo letras na ordem certa.")
    parser.add_argument("--modo", choices=["classico", "desafio"], help="pula o menu e começa neste modo")
    parser.add_argument("--demo", action="store_true", help="começa com o autopiloto ligado")
    parser.add_argument("--semente", type=int, help="semente do sorteio, para repetir a mesma partida")
    parser.add_argument("--sem-som", action="store_true", help="desliga os efeitos sonoros")
    parser.add_argument("--gravar", type=Path, metavar="PASTA", help="salva os quadros de uma partida no autopiloto e sai")
    parser.add_argument("--foto", type=Path, metavar="ARQUIVO", help="salva uma captura de tela e sai")
    parser.add_argument("--cena", choices=["menu", "classico", "desafio"], default="classico", help="cena da --foto")
    parser.add_argument("--segundos", type=float, default=12, help="duração simulada para --gravar e --foto")
    parser.add_argument("--fps", type=int, default=20, help="quadros por segundo de --gravar")
    args = parser.parse_args()

    sem_janela = args.gravar is not None or args.foto is not None
    if sem_janela:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    import pygame

    from cobrinha.jogo import App
    from cobrinha.logica import Modo

    app = App(semente=args.semente, com_som=not (args.sem_som or sem_janela))

    if args.gravar is not None:
        total = app.gravar(args.gravar, args.segundos, args.fps, Modo(args.modo or "classico"))
        print(f"{total} quadros salvos em {args.gravar}")
    elif args.foto is not None:
        if args.cena != "menu":
            app.iniciar(Modo(args.cena), demo=True)
        for _ in range(int(args.segundos * 50)):
            app.atualizar(20)
        app.desenhar()
        pygame.image.save(app.tela, str(args.foto))
        print(f"captura salva em {args.foto}")
    else:
        if args.modo or args.demo:
            app.iniciar(Modo(args.modo or "classico"), demo=args.demo)
        app.rodar()
    pygame.quit()


if __name__ == "__main__":
    main()
