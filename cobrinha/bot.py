"""Autopiloto: busca em largura (BFS) até a próxima letra certa.

A cada passo o piloto refaz o plano, porque o tabuleiro muda: o rabo anda,
as peças se embaralham e a letra-alvo troca depois de cada acerto.

1. BFS a partir da cabeça. Corpo e peças erradas são paredes; as células com
   a próxima letra são o destino. A BFS devolve o caminho mais curto.
2. Antes de dar o primeiro passo desse caminho, um flood fill confere se a
   cobra não vai se fechar num bolsão menor que ela mesma.
3. Sem caminho seguro, o piloto entra em modo sobrevivência: vai para o
   vizinho livre com mais espaço em volta e espera o tabuleiro mudar.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .logica import DIRECOES, Celula, Direcao, Partida


@dataclass
class Plano:
    direcao: Direcao | None
    caminho: list[Celula] = field(default_factory=list)
    visitadas: int = 0
    motivo: str = "caminho"  # "caminho", "sobrevivencia" ou "sem_saida"


def vizinhos(celula: Celula, colunas: int, linhas: int):
    x, y = celula
    for dx, dy in DIRECOES:
        nx, ny = x + dx, y + dy
        if 0 <= nx < colunas and 0 <= ny < linhas:
            yield (nx, ny)


def bfs(
    inicio: Celula,
    alvos: set[Celula],
    bloqueadas: set[Celula],
    colunas: int,
    linhas: int,
) -> tuple[list[Celula] | None, int]:
    """Caminho mais curto de `inicio` até qualquer alvo, sem contar o início.

    Devolve (caminho, células visitadas). O caminho é None quando nenhum alvo
    é alcançável.
    """
    if not alvos:
        return None, 0
    pai: dict[Celula, Celula | None] = {inicio: None}
    fila = deque([inicio])
    while fila:
        atual = fila.popleft()
        if atual in alvos and atual != inicio:
            caminho = []
            while atual != inicio:
                caminho.append(atual)
                atual = pai[atual]
            caminho.reverse()
            return caminho, len(pai)
        for viz in vizinhos(atual, colunas, linhas):
            if viz not in pai and (viz in alvos or viz not in bloqueadas):
                pai[viz] = atual
                fila.append(viz)
    return None, len(pai)


def espaco_livre(
    inicio: Celula,
    bloqueadas: set[Celula],
    colunas: int,
    linhas: int,
    limite: int,
) -> int:
    """Flood fill: quantas células dá para alcançar a partir de `inicio`.

    Para de contar ao chegar em `limite`, porque só interessa saber se cabe.
    """
    vistas = {inicio}
    fila = deque([inicio])
    while fila and len(vistas) < limite:
        atual = fila.popleft()
        for viz in vizinhos(atual, colunas, linhas):
            if viz not in vistas and viz not in bloqueadas:
                vistas.add(viz)
                fila.append(viz)
    return len(vistas)


def _direcao(de: Celula, para: Celula) -> Direcao:
    return (para[0] - de[0], para[1] - de[1])


def _passo_seguro(partida: Partida, destino: Celula, alvos: set[Celula], proibidas: set[Celula]) -> bool:
    """Simula um passo e confere se sobra espaço para a cobra inteira."""
    come = destino in alvos
    corpo_novo = [destino] + (partida.cobra if come else partida.cobra[:-1])
    # O último gomo sai do lugar no passo seguinte, então não bloqueia.
    bloqueadas = (set(corpo_novo[1:-1]) | proibidas) - {destino}
    tamanho = len(corpo_novo)
    return espaco_livre(destino, bloqueadas, partida.colunas, partida.linhas, tamanho) >= tamanho


def planejar(partida: Partida) -> Plano:
    cabeca = partida.cabeca
    proxima = partida.proxima_letra()
    alvos = {p.pos for p in partida.pecas if p.letra == proxima}
    proibidas = {p.pos for p in partida.pecas if p.letra != proxima}
    corpo = set(partida.cobra[:-1])  # o rabo libera a célula no próximo passo
    bloqueadas = corpo | proibidas
    colunas, linhas = partida.colunas, partida.linhas

    caminho, visitadas = bfs(cabeca, alvos, bloqueadas, colunas, linhas)
    if caminho and _passo_seguro(partida, caminho[0], alvos, proibidas):
        return Plano(_direcao(cabeca, caminho[0]), caminho, visitadas, "caminho")

    # Modo sobrevivência: o vizinho livre com mais espaço em volta.
    opcoes = []
    for viz in vizinhos(cabeca, colunas, linhas):
        if viz in bloqueadas:
            continue
        espaco = espaco_livre(viz, bloqueadas, colunas, linhas, len(partida.cobra) * 4)
        opcoes.append((espaco, viz))
    if opcoes:
        _, melhor = max(opcoes)
        return Plano(_direcao(cabeca, melhor), [melhor], visitadas, "sobrevivencia")

    # Encurralada: comer uma isca custa uma vida, bater também, mas a isca
    # pelo menos não faz a cobra voltar para o meio do tabuleiro.
    for viz in vizinhos(cabeca, colunas, linhas):
        if viz in proibidas:
            return Plano(_direcao(cabeca, viz), [viz], visitadas, "sem_saida")
    return Plano(None, [], visitadas, "sem_saida")


class Piloto:
    """Guarda o último plano para a interface poder desenhar a rota."""

    def __init__(self) -> None:
        self.ultimo_plano: Plano | None = None

    def __call__(self, partida: Partida) -> Direcao | None:
        self.ultimo_plano = planejar(partida)
        return self.ultimo_plano.direcao
