"""Interface em pygame: desenha a partida e traduz o teclado em comandos.

Toda regra do jogo mora em `logica.py`. Aqui só se desenha o estado e se
reage aos eventos (som, texto flutuante, partículas, tremor de tela).
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import pygame

from .bot import Piloto
from .logica import (
    BAIXO,
    CIMA,
    COLUNAS,
    CUSTO_DICA,
    DIREITA,
    ESQUERDA,
    LINHAS,
    VIDAS_INICIAIS,
    Estado,
    Modo,
    Partida,
)
from .palavras import pontos_da_letra
from .sons import Sons

CELULA = 32
MARGEM = 20
TOPO = 118
RODAPE = 36
LARGURA = COLUNAS * CELULA + 2 * MARGEM
ALTURA = TOPO + LINHAS * CELULA + 12 + RODAPE

FUNDO = (14, 16, 28)
TABULEIRO = (20, 24, 42)
TABULEIRO_ALT = (24, 29, 50)
BORDA = (48, 56, 92)
TEXTO = (232, 236, 246)
TEXTO_FRACO = (128, 138, 170)
PECA = (245, 236, 212)
PECA_SOMBRA = (158, 136, 98)
PECA_TEXTO = (38, 34, 52)
DOURADO = (250, 204, 21)
VERDE = (74, 222, 128)
VERMELHO = (248, 113, 113)
CIANO = (56, 189, 248)
SLOT_VAZIO = (34, 40, 66)
COBRA_CABECA = (110, 231, 160)
COBRA_INICIO = (34, 197, 94)
COBRA_FIM = (14, 116, 144)

TECLAS_DIRECAO = {
    pygame.K_UP: CIMA, pygame.K_w: CIMA,
    pygame.K_DOWN: BAIXO, pygame.K_s: BAIXO,
    pygame.K_LEFT: ESQUERDA, pygame.K_a: ESQUERDA,
    pygame.K_RIGHT: DIREITA, pygame.K_d: DIREITA,
}

ARQUIVO_RECORDES = Path.home() / ".cobrinha_das_letras.json"


def misturar(a, b, t: float):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def carregar_recordes() -> dict[str, int]:
    try:
        dados = json.loads(ARQUIVO_RECORDES.read_text(encoding="utf-8"))
        return {m.value: int(dados.get(m.value, 0)) for m in Modo}
    except (OSError, ValueError):
        return {m.value: 0 for m in Modo}


def salvar_recordes(recordes: dict[str, int]) -> None:
    try:
        ARQUIVO_RECORDES.write_text(json.dumps(recordes), encoding="utf-8")
    except OSError:
        pass


class App:
    def __init__(self, semente: int | None = None, com_som: bool = True):
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        self.tela = pygame.display.set_mode((LARGURA, ALTURA))
        pygame.display.set_caption("Cobrinha das Letras")
        pygame.display.set_icon(self._icone())
        self.relogio = pygame.time.Clock()
        self.semente = semente
        self.rng = random.Random(semente)

        self.f_mini = self._fonte(10, True)
        self.f_ponto = self._fonte(9, True)
        self.f_pequena = self._fonte(13)
        self.f_texto = self._fonte(15)
        self.f_texto_b = self._fonte(15, True)
        self.f_gomo = self._fonte(15, True)
        self.f_peca = self._fonte(18, True)
        self.f_media = self._fonte(21, True)
        self.f_slot = self._fonte(22, True)
        self.f_grande = self._fonte(30, True)
        self.f_titulo = self._fonte(46, True)

        self.sons = Sons() if com_som else None
        self.recordes = carregar_recordes()
        self.fundo_tabuleiro = self._desenhar_fundo_tabuleiro()

        self.cena = "menu"
        self.partida: Partida | None = None
        self.piloto = Piloto()
        self.piloto_ligado = False
        self.pausado = False
        self.recorde_novo = False
        self.tempo = 0
        self.tremor = 0
        self.flutuantes: list[dict] = []
        self.particulas: list[dict] = []
        self.faixa: dict | None = None

        # A tela de menu mostra o autopiloto jogando ao fundo.
        self.piloto_fundo = Piloto()
        self.partida_fundo = self._nova_partida_fundo()

    # ------------------------------------------------------------ utilidades

    @staticmethod
    def _fonte(tamanho: int, negrito: bool = False) -> pygame.font.Font:
        return pygame.font.SysFont("segoeui,arial,dejavusans", tamanho, bold=negrito)

    def _icone(self) -> pygame.Surface:
        icone = pygame.Surface((32, 32), pygame.SRCALPHA)
        pygame.draw.rect(icone, COBRA_INICIO, (0, 0, 32, 32), border_radius=8)
        letra = pygame.font.SysFont("segoeui,arial", 24, bold=True).render("L", True, (255, 255, 255))
        icone.blit(letra, letra.get_rect(center=(16, 16)))
        return icone

    def _desenhar_fundo_tabuleiro(self) -> pygame.Surface:
        sup = pygame.Surface((COLUNAS * CELULA, LINHAS * CELULA))
        for x in range(COLUNAS):
            for y in range(LINHAS):
                cor = TABULEIRO if (x + y) % 2 == 0 else TABULEIRO_ALT
                sup.fill(cor, (x * CELULA, y * CELULA, CELULA, CELULA))
        return sup

    def _nova_partida_fundo(self) -> Partida:
        partida = Partida(modo=Modo.CLASSICO, semente=self.rng.randrange(10**6))
        partida.piloto = self.piloto_fundo
        return partida

    def escrever(self, texto, fonte, cor, pos, ancora="topleft", alpha=None) -> pygame.Rect:
        sup = fonte.render(texto, True, cor)
        if alpha is not None:
            sup.set_alpha(max(0, min(255, int(alpha))))
        rect = sup.get_rect(**{ancora: pos})
        self.tela.blit(sup, rect)
        return rect

    def _deslocamento(self) -> tuple[int, int]:
        if self.tremor <= 0:
            return 0, 0
        forca = 6 * self.tremor / 300
        return int(math.sin(self.tempo * 0.9) * forca), int(math.cos(self.tempo * 1.3) * forca)

    def celula_rect(self, celula, recuo=0, desloc=(0, 0)) -> pygame.Rect:
        x = MARGEM + celula[0] * CELULA + recuo + desloc[0]
        y = TOPO + celula[1] * CELULA + recuo + desloc[1]
        return pygame.Rect(x, y, CELULA - 2 * recuo, CELULA - 2 * recuo)

    def centro_celula(self, celula) -> tuple[int, int]:
        return self.celula_rect(celula).center

    def tocar(self, nome: str) -> None:
        if self.sons is not None:
            self.sons.tocar(nome)

    # ------------------------------------------------------------ ciclo

    def iniciar(self, modo: Modo, demo: bool = False) -> None:
        self.partida = Partida(modo=modo, semente=self.semente)
        self.cena = "jogo"
        self.pausado = False
        self.recorde_novo = False
        self.flutuantes.clear()
        self.particulas.clear()
        self.faixa = None
        self.tremor = 0
        self.ligar_piloto(demo)

    def ligar_piloto(self, ligado: bool) -> None:
        self.piloto_ligado = ligado
        self.piloto.ultimo_plano = None
        if self.partida is None:
            return
        self.partida.piloto = self.piloto if ligado else None
        if ligado:
            self.partida.usou_piloto = True

    def rodar(self) -> None:
        while True:
            dt = min(self.relogio.tick(60), 50)
            for evento in pygame.event.get():
                if evento.type == pygame.QUIT:
                    return
                if evento.type == pygame.KEYDOWN and not self._tecla(evento.key):
                    return
            self.atualizar(dt)
            self.desenhar()
            pygame.display.flip()

    def _tecla(self, tecla: int) -> bool:
        """Trata uma tecla. Devolve False para fechar o jogo."""
        if self.cena == "menu":
            if tecla == pygame.K_ESCAPE:
                return False
            if tecla in (pygame.K_1, pygame.K_KP1, pygame.K_RETURN):
                self.iniciar(Modo.CLASSICO)
            elif tecla in (pygame.K_2, pygame.K_KP2):
                self.iniciar(Modo.DESAFIO)
            elif tecla == pygame.K_d:
                self.iniciar(Modo.CLASSICO, demo=True)
            elif tecla == pygame.K_m:
                self._alternar_som()
            return True

        partida = self.partida
        if tecla == pygame.K_ESCAPE:
            self.cena = "menu"
            return True
        if partida.estado is Estado.FIM:
            if tecla in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.iniciar(partida.modo)
            return True
        if tecla in (pygame.K_SPACE, pygame.K_p):
            self.pausado = not self.pausado
        elif self.pausado:
            return True
        elif tecla in TECLAS_DIRECAO:
            if self.piloto_ligado:
                self.ligar_piloto(False)
                self._flutuar("Você assumiu", self.centro_celula(partida.cabeca), TEXTO)
            partida.virar(TECLAS_DIRECAO[tecla])
        elif tecla == pygame.K_h:
            if partida.pedir_dica():
                self._flutuar(f"Dica -{CUSTO_DICA}", self.centro_celula(partida.cabeca), DOURADO)
        elif tecla == pygame.K_b:
            self.ligar_piloto(not self.piloto_ligado)
        elif tecla == pygame.K_m:
            self._alternar_som()
        return True

    def _alternar_som(self) -> None:
        if self.sons is not None:
            self.sons.mudo = not self.sons.mudo

    def atualizar(self, dt: int) -> None:
        self.tempo += dt
        if self.cena == "menu":
            self.partida_fundo.atualizar(dt)
            self.partida_fundo.coletar_eventos()
            if self.partida_fundo.estado is Estado.FIM:
                self.partida_fundo = self._nova_partida_fundo()
        elif not self.pausado:
            self.partida.atualizar(dt)
            for evento in self.partida.coletar_eventos():
                self._reagir(evento)

        self.tremor = max(0, self.tremor - dt)
        for f in self.flutuantes:
            f["t"] += dt
            f["y"] -= dt * 0.03
        self.flutuantes = [f for f in self.flutuantes if f["t"] < f["dur"]]
        for p in self.particulas:
            p["t"] += dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["vy"] += 0.0006 * dt
        self.particulas = [p for p in self.particulas if p["t"] < p["dur"]]
        if self.faixa is not None:
            self.faixa["t"] += dt
            if self.faixa["t"] >= self.faixa["dur"]:
                self.faixa = None

    # ------------------------------------------------------------ eventos

    def _flutuar(self, texto, pos, cor, dur=900) -> None:
        self.flutuantes.append({"texto": texto, "x": pos[0], "y": pos[1] - 10, "cor": cor, "t": 0, "dur": dur})

    def _estourar(self, pos, cor, quantidade=14) -> None:
        for _ in range(quantidade):
            angulo = self.rng.uniform(0, 2 * math.pi)
            velocidade = self.rng.uniform(0.05, 0.18)
            self.particulas.append({
                "x": pos[0], "y": pos[1],
                "vx": math.cos(angulo) * velocidade, "vy": math.sin(angulo) * velocidade - 0.05,
                "t": 0, "dur": self.rng.randint(350, 650), "cor": cor,
            })

    def _anunciar(self, titulo, subtitulo="", cor=DOURADO, dur=1400) -> None:
        self.faixa = {"titulo": titulo, "sub": subtitulo, "cor": cor, "t": 0, "dur": dur}

    def _reagir(self, evento) -> None:
        partida = self.partida
        d = evento.dados
        if evento.tipo == "acerto":
            self.tocar("acerto")
            centro = self.centro_celula(d["pos"])
            self._flutuar(f"+{d['pontos']}", centro, VERDE)
            self._estourar(centro, PECA)
        elif evento.tipo == "erro":
            self.tremor = 300
            centro = self.centro_celula(d["pos"])
            if d["motivo"] == "batida":
                self.tocar("batida")
                self._flutuar("Bateu!", centro, VERMELHO, 1100)
            else:
                self.tocar("erro")
                if d["motivo"] == "isca":
                    texto = f"{d['letra']} é isca!"
                elif partida.modo is Modo.CLASSICO:
                    texto = f"Fora de ordem! Era {d['esperada']}"
                else:
                    texto = "Fora de ordem!"
                self._flutuar(texto, centro, VERMELHO, 1200)
                self._estourar(centro, VERMELHO, 10)
        elif evento.tipo == "palavra":
            self.tocar("palavra")
            partes = [f"tamanho +{d['tamanho']}"]
            if d["tempo"]:
                partes.append(f"rapidez +{d['tempo']}")
            if d["perfeito"]:
                partes.append(f"sem erros +{d['perfeito']}")
            self._anunciar(f"{d['texto']}!  +{d['total']}", "   ".join(partes))
            for i in range(1, len(d["texto"]) + 1):
                if i < len(partida.cobra):
                    self._estourar(self.centro_celula(partida.cobra[i]), DOURADO, 6)
        elif evento.tipo == "nova_palavra":
            if partida.modo is Modo.DESAFIO or not partida.palavras_formadas:
                self._anunciar(d["categoria"], f"{d['tamanho']} letras", CIANO, 1100)
        elif evento.tipo == "nivel":
            self.tocar("nivel")
            self._flutuar(f"Nível {d['nivel']}! A cobra ficou mais rápida", (LARGURA // 2, TOPO + 40), CIANO, 1800)
        elif evento.tipo == "vida_extra":
            self.tocar("vida_extra")
            self._flutuar("+1 vida", (LARGURA - 90, 80), VERMELHO, 1400)
        elif evento.tipo == "embaralhou":
            self.tocar("embaralhou")
            for peca in partida.pecas:
                self._estourar(self.centro_celula(peca.pos), CIANO, 3)
        elif evento.tipo == "dica":
            self.tocar("dica")
        elif evento.tipo == "fim":
            chave = partida.modo.value
            if not partida.usou_piloto and partida.pontos > self.recordes.get(chave, 0):
                self.recordes[chave] = partida.pontos
                self.recorde_novo = True
                salvar_recordes(self.recordes)

    # ------------------------------------------------------------ desenho

    def desenhar(self) -> None:
        self.tela.fill(FUNDO)
        if self.cena == "menu":
            self._desenhar_tabuleiro(self.partida_fundo, None, (0, 0), borda=False)
            self._desenhar_menu()
            return

        partida = self.partida
        desloc = self._deslocamento()
        plano = self.piloto.ultimo_plano if self.piloto_ligado else None
        self._desenhar_hud(partida)
        self._desenhar_tabuleiro(partida, plano, desloc)
        self._desenhar_efeitos()
        self._desenhar_rodape(partida)
        if self.faixa is not None:
            self._desenhar_faixa()
        if self.pausado:
            self._desenhar_aviso("PAUSA", "Espaço para continuar")
        elif partida.estado is Estado.FIM:
            self._desenhar_fim(partida)

    def _desenhar_tabuleiro(self, partida: Partida, plano, desloc, borda: bool = True) -> None:
        area = pygame.Rect(MARGEM + desloc[0], TOPO + desloc[1], COLUNAS * CELULA, LINHAS * CELULA)
        self.tela.blit(self.fundo_tabuleiro, area)
        if borda:
            pygame.draw.rect(self.tela, BORDA, area.inflate(6, 6), width=3, border_radius=6)

        if plano is not None and plano.caminho:
            camada = pygame.Surface((LARGURA, ALTURA), pygame.SRCALPHA)
            for i, celula in enumerate(plano.caminho[:-1]):
                alpha = 200 - min(150, i * 8)
                pygame.draw.circle(camada, (*CIANO, alpha), self.celula_rect(celula, 0, desloc).center, 4)
            alvo = self.celula_rect(plano.caminho[-1], -1, desloc)
            pygame.draw.rect(camada, (*CIANO, 220), alvo, width=2, border_radius=8)
            self.tela.blit(camada, (0, 0))

        self._desenhar_pecas(partida, desloc)
        self._desenhar_cobra(partida, desloc)

    def _desenhar_pecas(self, partida: Partida, desloc) -> None:
        tremendo = partida.vai_embaralhar_logo()
        proxima = partida.proxima_letra()
        dica = partida.dica_restante > 0
        for i, peca in enumerate(partida.pecas):
            d = desloc
            if tremendo:
                d = (desloc[0] + int(math.sin(self.tempo * 0.05 + i * 1.7) * 2),
                     desloc[1] + int(math.cos(self.tempo * 0.06 + i) * 2))
            rect = self.celula_rect(peca.pos, 2, d)
            if dica and peca.letra == proxima:
                brilho = 4 + int(3 * math.sin(self.tempo * 0.012))
                pygame.draw.rect(self.tela, DOURADO, rect.inflate(brilho * 2, brilho * 2), width=3, border_radius=9)
            pygame.draw.rect(self.tela, PECA_SOMBRA, rect.move(0, 2), border_radius=6)
            pygame.draw.rect(self.tela, PECA, rect, border_radius=6)
            self.escrever(peca.letra, self.f_peca, PECA_TEXTO, (rect.centerx - 2, rect.centery - 1), "center")
            self.escrever(str(pontos_da_letra(peca.letra)), self.f_ponto, PECA_SOMBRA,
                          (rect.right - 3, rect.bottom), "bottomright")

    def _desenhar_cobra(self, partida: Partida, desloc) -> None:
        cobra = partida.cobra
        if partida.estado is Estado.PRONTO and partida.erros_palavra and (self.tempo // 110) % 2 == 0:
            return  # pisca depois de uma batida
        n = len(cobra)
        comemorando = partida.estado is Estado.PALAVRA_COMPLETA

        def cor_do_gomo(i):
            return misturar(COBRA_INICIO, COBRA_FIM, i / max(1, n - 1))

        for i in range(n - 1):  # emendas entre gomos vizinhos
            a = self.celula_rect(cobra[i], 5, desloc)
            b = self.celula_rect(cobra[i + 1], 5, desloc)
            pygame.draw.rect(self.tela, cor_do_gomo(i + 1), a.union(b), border_radius=6)

        for i in range(n - 1, 0, -1):
            letra = partida.letra_do_gomo(i)
            if letra is None:
                pygame.draw.rect(self.tela, cor_do_gomo(i), self.celula_rect(cobra[i], 4, desloc), border_radius=8)
                continue
            rect = self.celula_rect(cobra[i], 2, desloc)
            cor = cor_do_gomo(i)
            if comemorando:
                cor = misturar(cor, DOURADO, 0.5 + 0.5 * math.sin(self.tempo * 0.02 + i))
            pygame.draw.rect(self.tela, cor, rect, border_radius=8)
            pygame.draw.rect(self.tela, misturar(cor, (255, 255, 255), 0.35), rect, width=2, border_radius=8)
            self.escrever(letra, self.f_gomo, (255, 255, 255), rect.center, "center")

        self._desenhar_cabeca(partida, desloc)

    def _desenhar_cabeca(self, partida: Partida, desloc) -> None:
        rect = self.celula_rect(partida.cabeca, 1, desloc)
        pygame.draw.rect(self.tela, COBRA_CABECA, rect, border_radius=10)
        dx, dy = partida.direcao
        px, py = -dy, dx
        cx, cy = rect.center
        if self.tempo % 1600 < 170 and partida.estado is Estado.JOGANDO:  # língua
            base = (cx + dx * 13, cy + dy * 13)
            ponta = (cx + dx * 20, cy + dy * 20)
            pygame.draw.line(self.tela, VERMELHO, base, ponta, 2)
            for lado in (-1, 1):
                pygame.draw.line(self.tela, VERMELHO, ponta, (ponta[0] + dx * 3 + px * 3 * lado, ponta[1] + dy * 3 + py * 3 * lado), 2)
        tonto = self.tremor > 0
        for lado in (-1, 1):
            ox = cx + dx * 4 + px * 6 * lado
            oy = cy + dy * 4 + py * 6 * lado
            if tonto:
                pygame.draw.line(self.tela, PECA_TEXTO, (ox - 3, oy - 3), (ox + 3, oy + 3), 2)
                pygame.draw.line(self.tela, PECA_TEXTO, (ox - 3, oy + 3), (ox + 3, oy - 3), 2)
            else:
                pygame.draw.circle(self.tela, (255, 255, 255), (ox, oy), 4)
                pygame.draw.circle(self.tela, PECA_TEXTO, (ox + dx * 1.5, oy + dy * 1.5), 2)

    def _desenhar_hud(self, partida: Partida) -> None:
        palavra = partida.palavra
        self.escrever("CATEGORIA", self.f_mini, TEXTO_FRACO, (MARGEM, 12))
        modo = "clássico" if partida.modo is Modo.CLASSICO else "desafio"
        r = self.escrever(palavra.categoria, self.f_media, CIANO, (MARGEM, 24))
        self.escrever(f"modo {modo}", self.f_pequena, TEXTO_FRACO, (r.right + 10, r.bottom - 4), "bottomleft")

        comidas = len(partida.letras_comidas)
        completa = partida.estado is Estado.PALAVRA_COMPLETA
        largura, altura, espaco = 34, 42, 5
        for i, letra in enumerate(palavra.texto):
            rect = pygame.Rect(MARGEM + i * (largura + espaco), 58, largura, altura)
            if completa:
                pygame.draw.rect(self.tela, DOURADO, rect, border_radius=7)
                self.escrever(letra, self.f_slot, PECA_TEXTO, rect.center, "center")
            elif i < comidas:
                pygame.draw.rect(self.tela, COBRA_INICIO, rect, border_radius=7)
                self.escrever(letra, self.f_slot, (255, 255, 255), rect.center, "center")
            elif i == comidas:
                pygame.draw.rect(self.tela, SLOT_VAZIO, rect, border_radius=7)
                pulso = 0.5 + 0.5 * math.sin(self.tempo * 0.008)
                pygame.draw.rect(self.tela, misturar(SLOT_VAZIO, DOURADO, 0.4 + 0.6 * pulso), rect, width=3, border_radius=7)
                visivel = partida.modo is Modo.CLASSICO or partida.dica_restante > 0
                self.escrever(letra if visivel else "?", self.f_slot, DOURADO, rect.center, "center")
            else:
                pygame.draw.rect(self.tela, SLOT_VAZIO, rect, border_radius=7)
                if partida.modo is Modo.CLASSICO:
                    self.escrever(letra, self.f_slot, TEXTO_FRACO, rect.center, "center")
                else:
                    pygame.draw.line(self.tela, TEXTO_FRACO, (rect.left + 9, rect.bottom - 9), (rect.right - 9, rect.bottom - 9), 2)

        direita = LARGURA - MARGEM
        self.escrever("PONTOS", self.f_mini, TEXTO_FRACO, (direita, 12), "topright")
        self.escrever(f"{partida.pontos:,}".replace(",", "."), self.f_grande, TEXTO, (direita, 20), "topright")

        coracoes = max(VIDAS_INICIAIS, partida.vidas)
        for i in range(coracoes):
            cor = VERMELHO if i < partida.vidas else SLOT_VAZIO
            self._coracao(direita - 10 - (coracoes - 1 - i) * 26, 66, cor)

        recorde = self.recordes.get(partida.modo.value, 0)
        partes = [f"Nível {partida.nivel}"]
        if partida.multiplicador > 1:
            partes.append(f"x{partida.multiplicador}")
        partes.append(f"Recorde {recorde:,}".replace(",", "."))
        self.escrever("   ".join(partes), self.f_pequena, TEXTO_FRACO, (direita, 84), "topright")

        # Barra do embaralhamento, logo acima do tabuleiro.
        if partida.estado is Estado.JOGANDO:
            fracao = max(0.0, partida.tempo_embaralhar / partida.intervalo_embaralhar)
            barra = pygame.Rect(LARGURA - MARGEM - 180, TOPO - 13, 180, 4)
            pygame.draw.rect(self.tela, SLOT_VAZIO, barra, border_radius=2)
            cor = VERMELHO if partida.vai_embaralhar_logo() else CIANO
            pygame.draw.rect(self.tela, cor, (barra.x, barra.y, int(barra.w * fracao), barra.h), border_radius=2)
            segundos = math.ceil(partida.tempo_embaralhar / 1000)
            self.escrever(f"embaralha em {segundos}s", self.f_mini, TEXTO_FRACO, (barra.x - 8, barra.centery), "midright")

    def _coracao(self, cx, cy, cor) -> None:
        pygame.draw.circle(self.tela, cor, (cx - 5, cy - 2), 6)
        pygame.draw.circle(self.tela, cor, (cx + 5, cy - 2), 6)
        pygame.draw.polygon(self.tela, cor, [(cx - 11, cy), (cx + 11, cy), (cx, cy + 11)])

    def _desenhar_efeitos(self) -> None:
        for p in self.particulas:
            vida = 1 - p["t"] / p["dur"]
            tamanho = max(1, int(5 * vida))
            self.tela.fill(p["cor"], (int(p["x"]), int(p["y"]), tamanho, tamanho))
        for f in self.flutuantes:
            alpha = 255 * min(1, 2 * (1 - f["t"] / f["dur"]))
            self.escrever(f["texto"], self.f_texto_b, f["cor"], (f["x"], f["y"]), "center", alpha)

    def _desenhar_rodape(self, partida: Partida) -> None:
        y = ALTURA - RODAPE // 2 - 2
        if self.piloto_ligado:
            plano = self.piloto.ultimo_plano
            texto = "AUTOPILOTO (BFS)"
            if partida.estado is Estado.PALAVRA_COMPLETA:
                texto += "   palavra completa"
            elif plano is not None and partida.estado is Estado.JOGANDO:
                if plano.motivo == "caminho":
                    passos = len(plano.caminho)
                    texto += (f"   visitou {plano.visitadas} células   rota de {passos} "
                              f"{'passo' if passos == 1 else 'passos'} até {partida.proxima_letra()}")
                else:
                    texto += "   sem rota segura: procurando espaço livre"
            self.escrever(texto, self.f_pequena, CIANO, (MARGEM, y), "midleft")
            self.escrever("setas: assumir   B: desligar", self.f_pequena, TEXTO_FRACO, (LARGURA - MARGEM, y), "midright")
        else:
            ajuda = f"Setas/WASD: mover   Espaço: pausa   H: dica (-{CUSTO_DICA})   B: autopiloto   M: som   Esc: menu"
            self.escrever(ajuda, self.f_pequena, TEXTO_FRACO, (LARGURA // 2, y), "center")

    def _desenhar_faixa(self) -> None:
        f = self.faixa
        progresso = f["t"] / f["dur"]
        entrada = min(1.0, f["t"] / 180)
        alpha = 255 * min(1.0, (1 - progresso) * 4)
        centro_y = TOPO + LINHAS * CELULA // 2
        altura = int(84 * entrada)
        faixa = pygame.Surface((COLUNAS * CELULA, altura), pygame.SRCALPHA)
        faixa.fill((10, 12, 22, int(200 * alpha / 255)))
        self.tela.blit(faixa, (MARGEM, centro_y - altura // 2))
        if entrada >= 1:
            self.escrever(f["titulo"], self.f_grande, f["cor"], (LARGURA // 2, centro_y - 10), "center", alpha)
            if f["sub"]:
                self.escrever(f["sub"], self.f_texto, TEXTO, (LARGURA // 2, centro_y + 22), "center", alpha)

    def _escurecer(self, alpha=170) -> None:
        veu = pygame.Surface((LARGURA, ALTURA), pygame.SRCALPHA)
        veu.fill((8, 10, 18, alpha))
        self.tela.blit(veu, (0, 0))

    def _desenhar_aviso(self, titulo, subtitulo) -> None:
        self._escurecer()
        self.escrever(titulo, self.f_titulo, TEXTO, (LARGURA // 2, ALTURA // 2 - 20), "center")
        self.escrever(subtitulo, self.f_texto, TEXTO_FRACO, (LARGURA // 2, ALTURA // 2 + 24), "center")

    def _desenhar_fim(self, partida: Partida) -> None:
        self._escurecer(215)
        cx = LARGURA // 2
        y = 170
        self.escrever("FIM DE JOGO", self.f_titulo, VERMELHO, (cx, y), "center")
        y += 56
        self.escrever(f"{partida.pontos:,} pontos".replace(",", "."), self.f_grande, TEXTO, (cx, y), "center")
        y += 38
        if partida.usou_piloto:
            nota, cor = "Partida com autopiloto não conta para o recorde", TEXTO_FRACO
        elif self.recorde_novo:
            nota, cor = "Novo recorde!", DOURADO
        else:
            nota, cor = f"Recorde: {self.recordes.get(partida.modo.value, 0):,}".replace(",", "."), TEXTO_FRACO
        self.escrever(nota, self.f_texto_b, cor, (cx, y), "center")
        y += 44

        palavras = partida.palavras_formadas
        titulo = f"{len(palavras)} palavra formada" if len(palavras) == 1 else f"{len(palavras)} palavras formadas"
        self.escrever(titulo, self.f_texto, TEXTO_FRACO, (cx, y), "center")
        y += 28
        linha: list[str] = []
        for palavra in palavras[-24:]:
            teste = "  ".join(linha + [palavra])
            if self.f_texto_b.size(teste)[0] > LARGURA - 160 and linha:
                self.escrever("  ".join(linha), self.f_texto_b, VERDE, (cx, y), "center")
                y += 24
                linha = []
            linha.append(palavra)
        if linha:
            self.escrever("  ".join(linha), self.f_texto_b, VERDE, (cx, y), "center")
            y += 24

        self.escrever("Enter: jogar de novo     Esc: menu", self.f_texto, TEXTO, (cx, ALTURA - 90), "center")

    def _desenhar_menu(self) -> None:
        self._escurecer(232)
        cx = LARGURA // 2

        for linha, (texto, y) in enumerate((("COBRINHA", 92), ("DAS LETRAS", 152))):
            tamanho, espaco = 46, 6
            largura_total = len(texto) * (tamanho + espaco) - espaco
            x = cx - largura_total // 2
            for i, letra in enumerate(texto):
                if letra == " ":
                    continue
                onda = math.sin(self.tempo * 0.004 + i * 0.6 + linha) * 5
                rect = pygame.Rect(x + i * (tamanho + espaco), y + onda - tamanho // 2, tamanho, tamanho)
                cor = PECA if linha == 1 else misturar(COBRA_INICIO, COBRA_FIM, i / len(texto))
                cor_texto = PECA_TEXTO if linha == 1 else (255, 255, 255)
                pygame.draw.rect(self.tela, misturar(cor, (0, 0, 0), 0.35), rect.move(0, 3), border_radius=9)
                pygame.draw.rect(self.tela, cor, rect, border_radius=9)
                self.escrever(letra, self.f_grande, cor_texto, rect.center, "center")

        self.escrever("Coma as letras na ordem certa para formar a palavra.", self.f_texto, TEXTO, (cx, 214), "center")
        self.escrever("Letra fora de ordem ou isca custa uma vida. De tempos em tempos o tabuleiro se embaralha.",
                      self.f_pequena, TEXTO_FRACO, (cx, 238), "center")

        opcoes = [
            ("1", "Clássico", "a palavra aparece no topo; você só precisa achar o caminho"),
            ("2", "Desafio", "só a categoria e as lacunas: deduza a palavra pelas letras do tabuleiro"),
            ("D", "Demonstração", "o autopiloto joga sozinho e mostra a rota que a BFS calculou"),
        ]
        y = 290
        for tecla, nome, descricao in opcoes:
            cartao = pygame.Rect(cx - 330, y, 660, 62)
            pygame.draw.rect(self.tela, (24, 29, 50), cartao, border_radius=10)
            pygame.draw.rect(self.tela, BORDA, cartao, width=2, border_radius=10)
            chave = pygame.Rect(cartao.x + 14, cartao.y + 13, 36, 36)
            pygame.draw.rect(self.tela, PECA, chave, border_radius=7)
            self.escrever(tecla, self.f_media, PECA_TEXTO, chave.center, "center")
            self.escrever(nome, self.f_media, TEXTO, (cartao.x + 66, cartao.y + 8))
            self.escrever(descricao, self.f_pequena, TEXTO_FRACO, (cartao.x + 66, cartao.y + 36))
            y += 74

        rc = self.recordes
        self.escrever(f"Recordes   clássico {rc['classico']:,}   desafio {rc['desafio']:,}".replace(",", "."),
                      self.f_texto_b, DOURADO, (cx, y + 18), "center")
        dicas = [
            "Cada 5 acertos seguidos aumentam o multiplicador de pontos (até x5).",
            f"H mostra a próxima letra por 3 segundos, mas custa {CUSTO_DICA} pontos e zera o multiplicador.",
            "B liga o autopiloto a qualquer momento; uma seta devolve o controle para você.",
        ]
        for i, dica in enumerate(dicas):
            self.escrever(dica, self.f_pequena, TEXTO_FRACO, (cx, y + 62 + i * 22), "center")
        som = "desligado" if self.sons is not None and self.sons.mudo else "ligado"
        self.escrever(f"Enter: clássico   M: som {som}   Esc: sair", self.f_pequena, TEXTO_FRACO,
                      (cx, ALTURA - 26), "center")

    # ------------------------------------------------------------ gravação

    def gravar(self, pasta: Path, segundos: float, fps: int = 20, modo: Modo = Modo.CLASSICO) -> int:
        """Joga no autopiloto sem janela visível e salva cada quadro como PNG."""
        pasta.mkdir(parents=True, exist_ok=True)
        self.iniciar(modo, demo=True)
        dt = 1000 // fps
        total = int(segundos * fps)
        for quadro in range(total):
            pygame.event.pump()
            self.atualizar(dt)
            self.desenhar()
            pygame.image.save(self.tela, str(pasta / f"quadro_{quadro:04d}.png"))
        return total
