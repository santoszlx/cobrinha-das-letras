"""Regras da Cobrinha das Letras, sem nenhuma dependência de pygame.

A partida avança em passos discretos sobre uma grade. A interface só chama
`atualizar(dt)`, repassa as teclas com `virar()` e lê os eventos gerados em
`coletar_eventos()`. Com uma semente fixa, tudo aqui é determinístico, então
cada regra pode ser testada sem abrir janela.
"""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Callable

from .palavras import ALFABETO, LETRAS_PARECIDAS, Palavra, pontos_da_letra, sortear_palavra

Celula = tuple[int, int]
Direcao = tuple[int, int]

COLUNAS = 26
LINHAS = 18

CIMA: Direcao = (0, -1)
BAIXO: Direcao = (0, 1)
ESQUERDA: Direcao = (-1, 0)
DIREITA: Direcao = (1, 0)
DIRECOES = (CIMA, BAIXO, ESQUERDA, DIREITA)

VIDAS_INICIAIS = 3
VIDAS_MAXIMAS = 5
CORPO_BASE = 2            # gomos sem letra atrás da cabeça
PALAVRAS_POR_NIVEL = 3
PALAVRAS_POR_VIDA = 4
CUSTO_DICA = 30
DURACAO_DICA = 3000       # ms
ESPERA_INICIO = 900       # ms parada antes de começar a andar
ESPERA_BATIDA = 1100
ESPERA_PALAVRA = 1500
AVISO_EMBARALHAR = 1200   # ms antes do embaralhamento em que as peças tremem


class Modo(Enum):
    CLASSICO = "classico"   # a palavra aparece inteira no topo
    DESAFIO = "desafio"     # só a categoria e as lacunas: é preciso deduzir a palavra


class Estado(Enum):
    PRONTO = auto()            # contagem curta antes de andar
    JOGANDO = auto()
    PALAVRA_COMPLETA = auto()  # pausa de comemoração
    FIM = auto()


@dataclass
class Peca:
    letra: str
    pos: Celula
    isca: bool = False  # True quando a letra não faz parte da palavra


@dataclass
class Evento:
    tipo: str
    dados: dict = field(default_factory=dict)


def oposta(d: Direcao) -> Direcao:
    return (-d[0], -d[1])


class Partida:
    def __init__(
        self,
        modo: Modo = Modo.CLASSICO,
        semente: int | None = None,
        colunas: int = COLUNAS,
        linhas: int = LINHAS,
        palavra: Palavra | None = None,
    ):
        self.rng = random.Random(semente)
        self.modo = modo
        self.colunas = colunas
        self.linhas = linhas

        self.pontos = 0
        self.vidas = VIDAS_INICIAIS
        self.nivel = 1
        self.combo = 0
        self.palavras_formadas: list[str] = []
        self.usou_piloto = False
        self.piloto: Callable[[Partida], Direcao | None] | None = None

        self.estado = Estado.PRONTO
        self.espera = ESPERA_INICIO
        self.acumulado = 0
        self.direcao: Direcao = DIREITA
        self.fila_direcoes: list[Direcao] = []

        self.cobra: list[Celula] = []
        self.letras_comidas: list[str] = []
        self.pecas: list[Peca] = []
        self.dica_restante = 0
        self.tempo_palavra = 0
        self.erros_palavra = 0
        self.tempo_embaralhar = self.intervalo_embaralhar

        self._eventos: list[Evento] = []
        self._montar_cobra(1 + CORPO_BASE)
        self._nova_palavra(palavra)

    # ------------------------------------------------------------------ leitura

    @property
    def intervalo_passo(self) -> int:
        """Milissegundos entre dois passos: a cobra acelera a cada nível."""
        return max(70, 150 - (self.nivel - 1) * 10)

    @property
    def intervalo_embaralhar(self) -> int:
        return max(5000, 11000 - (self.nivel - 1) * 1000)

    @property
    def multiplicador(self) -> int:
        """A cada 5 acertos seguidos, os pontos de cada letra sobem um degrau (até x5)."""
        return 1 + min(self.combo // 5, 4)

    @property
    def cabeca(self) -> Celula:
        return self.cobra[0]

    def proxima_letra(self) -> str | None:
        indice = len(self.letras_comidas)
        if indice >= len(self.palavra.texto):
            return None
        return self.palavra.texto[indice]

    def letras_restantes(self) -> str:
        return self.palavra.texto[len(self.letras_comidas):]

    def letra_do_gomo(self, indice: int) -> str | None:
        """Letra desenhada no gomo `indice` (0 é a cabeça).

        A letra mais recente fica colada na cabeça, então a palavra se lê do
        rabo para a cabeça, no sentido em que a cobra anda.
        """
        if 1 <= indice <= len(self.letras_comidas):
            return self.letras_comidas[-indice]
        return None

    def peca_em(self, celula: Celula) -> Peca | None:
        for peca in self.pecas:
            if peca.pos == celula:
                return peca
        return None

    def dentro(self, celula: Celula) -> bool:
        x, y = celula
        return 0 <= x < self.colunas and 0 <= y < self.linhas

    def vai_embaralhar_logo(self) -> bool:
        return self.estado is Estado.JOGANDO and self.tempo_embaralhar <= AVISO_EMBARALHAR

    def coletar_eventos(self) -> list[Evento]:
        eventos, self._eventos = self._eventos, []
        return eventos

    # ------------------------------------------------------------------ comandos

    def virar(self, direcao: Direcao) -> None:
        """Guarda até duas viradas. Meia-volta e repetição são ignoradas."""
        ultima = self.fila_direcoes[-1] if self.fila_direcoes else self.direcao
        if direcao == ultima or direcao == oposta(ultima):
            return
        if len(self.fila_direcoes) < 2:
            self.fila_direcoes.append(direcao)

    def pedir_dica(self) -> bool:
        if self.estado is not Estado.JOGANDO or self.dica_restante > 0:
            return False
        self.pontos = max(0, self.pontos - CUSTO_DICA)
        self.dica_restante = DURACAO_DICA
        self.combo = 0
        self._emitir("dica", letra=self.proxima_letra())
        return True

    def atualizar(self, dt: int) -> None:
        if self.estado is Estado.FIM:
            return
        if self.dica_restante > 0:
            self.dica_restante = max(0, self.dica_restante - dt)

        if self.estado is Estado.PRONTO:
            self.espera -= dt
            if self.espera <= 0:
                self.estado = Estado.JOGANDO
                self.acumulado = 0
            return

        if self.estado is Estado.PALAVRA_COMPLETA:
            self.espera -= dt
            if self.espera <= 0:
                self._proxima_palavra()
            return

        self.tempo_palavra += dt
        self.tempo_embaralhar -= dt
        if self.tempo_embaralhar <= 0:
            self._embaralhar()

        self.acumulado += dt
        while self.estado is Estado.JOGANDO and self.acumulado >= self.intervalo_passo:
            self.acumulado -= self.intervalo_passo
            if self.piloto is not None:
                escolha = self.piloto(self)
                if escolha is not None:
                    self.virar(escolha)
            self.passo()

    def passo(self) -> None:
        """Move a cobra uma célula e aplica o que acontecer no destino."""
        if self.estado is not Estado.JOGANDO:
            return
        if self.fila_direcoes:
            self.direcao = self.fila_direcoes.pop(0)

        nova = (self.cabeca[0] + self.direcao[0], self.cabeca[1] + self.direcao[1])
        peca = self.peca_em(nova)
        cresce = peca is not None and peca.letra == self.proxima_letra()
        # Se a cobra não cresce, o rabo sai do lugar neste mesmo passo,
        # então encostar no rabo não conta como batida.
        corpo = self.cobra if cresce else self.cobra[:-1]
        if not self.dentro(nova) or nova in corpo:
            self._bater()
            return

        self.cobra.insert(0, nova)
        if not cresce:
            self.cobra.pop()
        if peca is not None:
            self._comer(peca)

    # ------------------------------------------------------------------ regras

    def _comer(self, peca: Peca) -> None:
        esperada = self.proxima_letra()
        self.pecas.remove(peca)

        if peca.letra == esperada:
            self.combo += 1
            ganho = pontos_da_letra(peca.letra) * 10 * self.multiplicador
            self.pontos += ganho
            self.letras_comidas.append(peca.letra)
            self.dica_restante = 0
            self._emitir("acerto", letra=peca.letra, pontos=ganho, pos=peca.pos)
            if self.proxima_letra() is None:
                self._completar_palavra()
            return

        # Letra errada: a peça volta para outro lugar do tabuleiro, então o
        # conjunto de letras da palavra continua completo.
        motivo = "fora_de_ordem" if peca.letra in self.letras_restantes() else "isca"
        peca.pos = self._celula_livre()
        self.pecas.append(peca)
        self.combo = 0
        self.erros_palavra += 1
        self._perder_vida(motivo, pos=self.cabeca, letra=peca.letra, esperada=esperada)

    def _bater(self) -> None:
        self.combo = 0
        self.erros_palavra += 1
        self._perder_vida("batida", pos=self.cabeca)
        if self.estado is not Estado.FIM:
            self._montar_cobra(len(self.cobra))
            self.estado = Estado.PRONTO
            self.espera = ESPERA_BATIDA

    def _perder_vida(self, motivo: str, **dados) -> None:
        self.vidas -= 1
        self._emitir("erro", motivo=motivo, **dados)
        if self.vidas <= 0:
            self.vidas = 0
            self.estado = Estado.FIM
            self._emitir("fim", pontos=self.pontos, palavras=list(self.palavras_formadas))

    def _completar_palavra(self) -> None:
        texto = self.palavra.texto
        bonus_tamanho = 40 * len(texto)
        bonus_tempo = max(0, 200 - self.tempo_palavra // 100)
        bonus_perfeito = 100 if self.erros_palavra == 0 else 0
        total = bonus_tamanho + bonus_tempo + bonus_perfeito
        self.pontos += total
        self.palavras_formadas.append(texto)
        self.estado = Estado.PALAVRA_COMPLETA
        self.espera = ESPERA_PALAVRA
        self._emitir(
            "palavra",
            texto=texto,
            total=total,
            tamanho=bonus_tamanho,
            tempo=bonus_tempo,
            perfeito=bonus_perfeito,
        )

        formadas = len(self.palavras_formadas)
        if formadas % PALAVRAS_POR_VIDA == 0 and self.vidas < VIDAS_MAXIMAS:
            self.vidas += 1
            self._emitir("vida_extra", vidas=self.vidas)
        novo_nivel = 1 + formadas // PALAVRAS_POR_NIVEL
        if novo_nivel > self.nivel:
            self.nivel = novo_nivel
            self._emitir("nivel", nivel=self.nivel)

    def _proxima_palavra(self) -> None:
        # A cobra cospe as letras e volta ao tamanho base.
        del self.cobra[1 + CORPO_BASE:]
        self._nova_palavra()
        self.estado = Estado.PRONTO
        self.espera = ESPERA_INICIO

    def _nova_palavra(self, palavra: Palavra | None = None) -> None:
        recentes = set(self.palavras_formadas[-15:])
        self.palavra = palavra or sortear_palavra(self.rng, self.nivel, recentes)
        self.letras_comidas = []
        self.erros_palavra = 0
        self.tempo_palavra = 0
        self.dica_restante = 0
        self.tempo_embaralhar = self.intervalo_embaralhar
        self.pecas = []
        for letra in self.palavra.texto:
            self.pecas.append(Peca(letra, self._celula_livre()))
        for letra in self._letras_isca(self._quantidade_iscas()):
            self.pecas.append(Peca(letra, self._celula_livre(), isca=True))
        self._emitir("nova_palavra", categoria=self.palavra.categoria, tamanho=len(self.palavra.texto))

    def _quantidade_iscas(self) -> int:
        return min(2 + self.nivel, 8)

    def _letras_isca(self, quantidade: int) -> list[str]:
        """Iscas nunca usam letras da palavra, senão seriam letras válidas."""
        da_palavra = set(self.palavra.texto)
        parecidas = sorted(
            {p for letra in da_palavra for p in LETRAS_PARECIDAS.get(letra, "")} - da_palavra
        )
        outras = [letra for letra in ALFABETO if letra not in da_palavra]
        iscas = []
        for _ in range(quantidade):
            if parecidas and self.rng.random() < 0.6:
                iscas.append(self.rng.choice(parecidas))
            else:
                iscas.append(self.rng.choice(outras))
        return iscas

    def _embaralhar(self) -> None:
        """Todas as peças trocam de lugar: obriga a replanejar a rota."""
        for peca in self.pecas:
            peca.pos = (-1, -1)
        for peca in self.pecas:
            peca.pos = self._celula_livre()
        self.tempo_embaralhar = self.intervalo_embaralhar
        self._emitir("embaralhou")

    def _montar_cobra(self, tamanho: int) -> None:
        """Coloca a cobra deitada no meio do tabuleiro, olhando para a direita."""
        linha = self.linhas // 2
        coluna = max(tamanho - 1, self.colunas // 2 - 2)
        self.cobra = [(coluna - i, linha) for i in range(tamanho)]
        self.direcao = DIREITA
        self.fila_direcoes.clear()
        # Peças em cima da cobra ou logo à frente dela mudam de lugar.
        frente = {(coluna + i, linha) for i in range(1, 4)}
        for peca in self.pecas:
            if peca.pos in self.cobra or peca.pos in frente:
                peca.pos = self._celula_livre()

    def _celula_livre(self, distancia_minima: int = 3) -> Celula:
        ocupadas = set(self.cobra) | {p.pos for p in self.pecas}
        hx, hy = self.cobra[0] if self.cobra else (-99, -99)
        todas = [(x, y) for x in range(self.colunas) for y in range(self.linhas)]
        livres = [
            c for c in todas
            if c not in ocupadas and max(abs(c[0] - hx), abs(c[1] - hy)) >= distancia_minima
        ]
        if not livres:
            livres = [c for c in todas if c not in ocupadas]
        return self.rng.choice(livres)

    def _emitir(self, tipo: str, **dados) -> None:
        self._eventos.append(Evento(tipo, dados))

    # ------------------------------------------------------------------ checagem

    def conferir_invariantes(self) -> None:
        """Usado nos testes: falha se o estado ficar incoerente."""
        assert len(set(self.cobra)) == len(self.cobra), "a cobra se sobrepôs"
        assert all(self.dentro(c) for c in self.cobra), "a cobra saiu do tabuleiro"
        posicoes = [p.pos for p in self.pecas]
        assert len(set(posicoes)) == len(posicoes), "duas peças na mesma célula"
        assert not set(posicoes) & set(self.cobra), "peça debaixo da cobra"
        da_palavra = Counter(p.letra for p in self.pecas if not p.isca)
        if self.estado is not Estado.PALAVRA_COMPLETA:
            assert da_palavra == Counter(self.letras_restantes()), "faltam letras da palavra"
        assert not {p.letra for p in self.pecas if p.isca} & set(self.palavra.texto), "isca válida"
