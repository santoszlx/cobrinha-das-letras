"""Efeitos sonoros sintetizados na hora, sem arquivos de áudio."""
from __future__ import annotations

import math
from array import array

import pygame

# (frequência em Hz, duração em ms) de cada nota
EFEITOS = {
    "acerto": ([(660, 55), (990, 70)], "seno"),
    "erro": ([(220, 90), (150, 160)], "quadrada"),
    "batida": ([(110, 260)], "quadrada"),
    "palavra": ([(523, 80), (659, 80), (784, 80), (1047, 200)], "seno"),
    "embaralhou": ([(392, 40), (311, 40), (466, 60)], "triangular"),
    "dica": ([(880, 50), (880, 50)], "triangular"),
    "nivel": ([(392, 90), (523, 90), (659, 160)], "triangular"),
    "vida_extra": ([(784, 70), (1175, 140)], "seno"),
}


class Sons:
    def __init__(self, volume: float = 0.22):
        self.ativos = False
        self.mudo = False
        self._sons: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            taxa, formato, canais = pygame.mixer.get_init()
            if formato != -16:  # só sabemos gerar amostras de 16 bits com sinal
                return
            for nome, (notas, forma) in EFEITOS.items():
                self._sons[nome] = self._sintetizar(notas, forma, taxa, canais, volume)
            self.ativos = True
        except (pygame.error, TypeError):
            self.ativos = False

    @staticmethod
    def _onda(forma: str, fase: float) -> float:
        if forma == "quadrada":
            return 0.5 if math.sin(fase) >= 0 else -0.5
        if forma == "triangular":
            return 2 / math.pi * math.asin(math.sin(fase))
        return math.sin(fase)

    def _sintetizar(self, notas, forma, taxa, canais, volume) -> pygame.mixer.Sound:
        amostras = array("h")
        for frequencia, ms in notas:
            n = max(1, int(taxa * ms / 1000))
            ataque = max(1, int(taxa * 0.004))
            for i in range(n):
                envelope = min(1.0, i / ataque) * (1 - i / n) ** 1.6
                valor = self._onda(forma, 2 * math.pi * frequencia * i / taxa)
                amostra = int(32767 * volume * envelope * valor)
                for _ in range(canais):
                    amostras.append(amostra)
        return pygame.mixer.Sound(buffer=amostras.tobytes())

    def tocar(self, nome: str) -> None:
        if self.ativos and not self.mudo and nome in self._sons:
            self._sons[nome].play()
