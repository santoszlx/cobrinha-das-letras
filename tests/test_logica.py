import unittest
from collections import Counter

from cobrinha.logica import (
    BAIXO,
    CIMA,
    CORPO_BASE,
    DIREITA,
    ESQUERDA,
    VIDAS_INICIAIS,
    Estado,
    Partida,
    Peca,
)
from cobrinha.palavras import BANCO, Palavra, faixa_do_nivel, sortear_palavra


def partida_parada(texto="GATO", semente=1):
    """Partida já andando, com a cobra em (10,5) olhando para a direita e sem peças."""
    p = Partida(semente=semente, palavra=Palavra(texto, "Teste"))
    p.estado = Estado.JOGANDO
    p.cobra = [(10, 5), (9, 5), (8, 5)]
    p.direcao = DIREITA
    p.pecas = []
    p.coletar_eventos()  # descarta o aviso de palavra nova
    return p


class TestMovimento(unittest.TestCase):
    def test_anda_uma_celula_por_passo(self):
        p = partida_parada()
        p.passo()
        self.assertEqual(p.cobra, [(11, 5), (10, 5), (9, 5)])

    def test_meia_volta_e_ignorada(self):
        p = partida_parada()
        p.virar(ESQUERDA)
        p.passo()
        self.assertEqual(p.cabeca, (11, 5))

    def test_duas_viradas_rapidas_ficam_na_fila(self):
        p = partida_parada()
        p.virar(CIMA)
        p.virar(ESQUERDA)  # válida porque vem depois de CIMA
        p.passo()
        p.passo()
        self.assertEqual(p.cobra[:2], [(9, 4), (10, 4)])

    def test_pode_encostar_no_proprio_rabo(self):
        p = partida_parada()
        p.cobra = [(5, 5), (5, 6), (6, 6), (6, 5)]  # quadrado: o rabo está à direita da cabeça
        p.direcao = CIMA
        p.virar(DIREITA)
        p.passo()
        self.assertEqual(p.vidas, VIDAS_INICIAIS)
        self.assertEqual(p.cabeca, (6, 5))

    def test_bater_na_parede_tira_vida_e_recoloca_a_cobra(self):
        p = partida_parada()
        p.cobra = [(p.colunas - 1, 5), (p.colunas - 2, 5), (p.colunas - 3, 5)]
        p.passo()
        self.assertEqual(p.vidas, VIDAS_INICIAIS - 1)
        self.assertIs(p.estado, Estado.PRONTO)
        self.assertEqual(len(p.cobra), 3)
        self.assertEqual(p.cobra[0][1], p.linhas // 2)

    def test_bater_no_corpo_tira_vida(self):
        p = partida_parada()
        p.cobra = [(5, 5), (5, 6), (6, 6), (6, 5), (6, 4)]
        p.direcao = CIMA
        p.virar(DIREITA)
        p.passo()
        self.assertEqual(p.vidas, VIDAS_INICIAIS - 1)


class TestLetras(unittest.TestCase):
    def test_letra_certa_cresce_e_avanca(self):
        p = partida_parada("GATO")
        p.pecas = [Peca("G", (11, 5))]
        p.passo()
        self.assertEqual(p.letras_comidas, ["G"])
        self.assertEqual(len(p.cobra), 4)
        self.assertEqual(p.letra_do_gomo(1), "G")
        self.assertEqual(p.proxima_letra(), "A")
        self.assertGreater(p.pontos, 0)

    def test_letra_fora_de_ordem_tira_vida_e_volta_ao_tabuleiro(self):
        p = partida_parada("GATO")
        p.pecas = [Peca("A", (11, 5)), Peca("G", (20, 15))]
        p.passo()
        eventos = p.coletar_eventos()
        self.assertEqual(p.vidas, VIDAS_INICIAIS - 1)
        self.assertEqual(eventos[0].dados["motivo"], "fora_de_ordem")
        self.assertEqual(sorted(x.letra for x in p.pecas), ["A", "G"])
        self.assertEqual(len(p.cobra), 3)

    def test_isca_tira_vida(self):
        p = partida_parada("GATO")
        p.pecas = [Peca("Q", (11, 5), isca=True)]
        p.passo()
        self.assertEqual(p.vidas, VIDAS_INICIAIS - 1)
        self.assertEqual(p.coletar_eventos()[0].dados["motivo"], "isca")

    def test_letra_repetida_qualquer_copia_serve(self):
        p = partida_parada("ARARA")
        p.letras_comidas = ["A", "R"]
        p.pecas = [Peca("A", (11, 5)), Peca("A", (20, 2)), Peca("R", (3, 3))]
        p.passo()
        self.assertEqual(p.letras_comidas, ["A", "R", "A"])
        self.assertEqual(p.vidas, VIDAS_INICIAIS)

    def test_palavra_se_le_do_rabo_para_a_cabeca(self):
        p = partida_parada("SOL")
        p.pecas = [Peca("S", (11, 5)), Peca("O", (12, 5))]
        p.passo()
        p.passo()
        corpo = [p.letra_do_gomo(i) for i in range(len(p.cobra))]
        self.assertEqual(corpo, [None, "O", "S", None, None])

    def test_completar_palavra_da_bonus_e_troca_a_palavra(self):
        p = partida_parada("SOL")
        p.pecas = [Peca("S", (11, 5)), Peca("O", (12, 5)), Peca("L", (13, 5))]
        for _ in range(3):
            p.passo()
        eventos = {e.tipo: e for e in p.coletar_eventos()}
        self.assertIn("palavra", eventos)
        self.assertEqual(eventos["palavra"].dados["perfeito"], 100)
        self.assertIs(p.estado, Estado.PALAVRA_COMPLETA)
        self.assertEqual(p.palavras_formadas, ["SOL"])

        p.atualizar(5000)  # termina a comemoração
        self.assertIs(p.estado, Estado.PRONTO)
        self.assertEqual(len(p.cobra), 1 + CORPO_BASE)
        self.assertEqual(p.letras_comidas, [])
        p.conferir_invariantes()

    def test_fim_de_jogo_sem_vidas(self):
        p = partida_parada("GATO")
        p.vidas = 1
        p.pecas = [Peca("Z", (11, 5), isca=True)]
        p.passo()
        self.assertIs(p.estado, Estado.FIM)
        self.assertIn("fim", [e.tipo for e in p.coletar_eventos()])

    def test_dica_custa_pontos_e_zera_combo(self):
        p = partida_parada()
        p.pontos, p.combo = 100, 4
        self.assertTrue(p.pedir_dica())
        self.assertEqual(p.pontos, 70)
        self.assertEqual(p.combo, 0)
        self.assertFalse(p.pedir_dica())  # já está ativa


class TestTabuleiro(unittest.TestCase):
    def test_iscas_nunca_usam_letras_da_palavra(self):
        for semente in range(40):
            p = Partida(semente=semente)
            letras = set(p.palavra.texto)
            iscas = {x.letra for x in p.pecas if x.isca}
            self.assertFalse(iscas & letras, p.palavra.texto)

    def test_embaralhar_mantem_as_letras(self):
        p = Partida(semente=7)
        antes = Counter(x.letra for x in p.pecas)
        p._embaralhar()
        self.assertEqual(Counter(x.letra for x in p.pecas), antes)
        p.conferir_invariantes()

    def test_palavras_do_tamanho_do_nivel(self):
        import random

        rng = random.Random(3)
        for nivel in range(1, 8):
            minimo, maximo = faixa_do_nivel(nivel)
            for _ in range(20):
                self.assertTrue(minimo <= len(sortear_palavra(rng, nivel).texto) <= maximo)

    def test_banco_so_tem_letras_simples(self):
        for textos in BANCO.values():
            for texto in textos:
                self.assertRegex(texto, r"^[A-Z]{3,10}$")


class TestPartidaAleatoria(unittest.TestCase):
    def test_teclas_aleatorias_nunca_quebram_o_estado(self):
        import random

        for semente in range(15):
            rng = random.Random(semente)
            p = Partida(semente=semente)
            for _ in range(3000):
                if rng.random() < 0.3:
                    p.virar(rng.choice([CIMA, BAIXO, ESQUERDA, DIREITA]))
                p.atualizar(rng.randint(10, 60))
                if p.estado is Estado.FIM:
                    break
                p.conferir_invariantes()


if __name__ == "__main__":
    unittest.main()
