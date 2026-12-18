import unittest

from cobrinha.bot import Piloto, bfs, espaco_livre, planejar
from cobrinha.logica import DIREITA, Estado, Partida, Peca
from cobrinha.palavras import Palavra


class TestBusca(unittest.TestCase):
    def test_bfs_acha_o_caminho_mais_curto(self):
        caminho, _ = bfs((0, 0), {(3, 0)}, set(), 5, 5)
        self.assertEqual(caminho, [(1, 0), (2, 0), (3, 0)])

    def test_bfs_contorna_paredes(self):
        parede = {(1, 0), (1, 1), (1, 2)}
        caminho, _ = bfs((0, 0), {(2, 0)}, parede, 5, 5)
        self.assertEqual(len(caminho), 8)  # desce até a linha 3, passa e sobe
        self.assertFalse(set(caminho) & parede)

    def test_bfs_sem_saida_devolve_none(self):
        caminho, _ = bfs((0, 0), {(4, 4)}, {(1, 0), (0, 1)}, 5, 5)
        self.assertIsNone(caminho)

    def test_flood_fill_conta_o_bolsao(self):
        parede = {(2, y) for y in range(5)}
        self.assertEqual(espaco_livre((0, 0), parede, 5, 5, 100), 10)


class TestPiloto(unittest.TestCase):
    def _partida(self):
        p = Partida(semente=1, palavra=Palavra("GATO", "Teste"))
        p.estado = Estado.JOGANDO
        p.cobra = [(5, 5), (4, 5), (3, 5)]
        p.direcao = DIREITA
        return p

    def test_vai_na_letra_certa_e_desvia_da_errada(self):
        p = self._partida()
        # A letra errada está no caminho reto; a certa, logo depois dela.
        p.pecas = [Peca("A", (6, 5)), Peca("G", (7, 5))]
        plano = planejar(p)
        self.assertEqual(plano.caminho[-1], (7, 5))
        self.assertNotIn((6, 5), plano.caminho)

    def test_piloto_forma_palavras_sozinho(self):
        for semente in range(5):
            p = Partida(semente=semente)
            p.piloto = Piloto()
            for _ in range(4000):
                p.atualizar(50)
                if p.estado is Estado.FIM:
                    break
                p.conferir_invariantes()
            self.assertGreaterEqual(len(p.palavras_formadas), 5, f"semente {semente}")


if __name__ == "__main__":
    unittest.main()
