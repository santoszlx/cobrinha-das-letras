"""Banco de palavras, pontos de cada letra e letras parecidas (usadas nas iscas)."""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Palavra:
    texto: str
    categoria: str


# Só letras de A a Z, sem acento nem cedilha, para a cobra não depender do teclado.
BANCO: dict[str, list[str]] = {
    "Animais": [
        "GATO", "PATO", "LOBO", "RATO", "URSO", "SAPO", "TATU", "PEIXE", "ZEBRA",
        "TIGRE", "COBRA", "PANDA", "POLVO", "ARARA", "CAVALO", "MACACO", "CORUJA",
        "GIRAFA", "BALEIA", "RAPOSA", "CAMELO", "FORMIGA", "ESQUILO", "CANGURU",
        "PINGUIM", "GOLFINHO", "ELEFANTE", "LEOPARDO", "CROCODILO", "BORBOLETA",
    ],
    "Frutas": [
        "UVA", "KIWI", "CAJU", "PERA", "FIGO", "COCO", "LIMA", "MANGA", "AMORA",
        "CAQUI", "BANANA", "GOIABA", "CEREJA", "AMEIXA", "LARANJA", "MORANGO",
        "ABACAXI", "PITANGA", "MELANCIA", "JABUTICABA",
    ],
    "Computação": [
        "BIT", "BYTE", "LOOP", "FILA", "REDE", "CHIP", "PIXEL", "ARRAY", "LISTA",
        "PILHA", "GRAFO", "VETOR", "BANCO", "SENHA", "CACHE", "MOUSE", "CLASSE",
        "OBJETO", "PYTHON", "SCRIPT", "TECLADO", "MONITOR", "SERVIDOR", "INTERNET",
        "TERMINAL", "ALGORITMO", "COMPILADOR",
    ],
    "Cores": [
        "AZUL", "ROXO", "ROSA", "BEGE", "ANIL", "VERDE", "PRETO", "CINZA", "BRANCO",
        "MARROM", "AMARELO", "DOURADO", "VIOLETA", "VERMELHO", "PRATEADO", "TURQUESA",
    ],
    "Espaço e natureza": [
        "SOL", "LUA", "MAR", "RIO", "MARTE", "NUVEM", "CHUVA", "VENTO", "AURORA",
        "COMETA", "OCEANO", "PLANETA", "ESTRELA", "SATURNO", "ECLIPSE", "CRATERA",
        "DESERTO", "FLORESTA", "MONTANHA", "NEBULOSA", "ASTEROIDE",
    ],
    "Esportes": [
        "GOL", "BOLA", "BOXE", "SKATE", "SURFE", "XADREZ", "CORRIDA", "FUTEBOL",
        "BASQUETE", "HANDEBOL", "CICLISMO",
    ],
}

# Faixa de tamanho de palavra por nível. Do nível 5 em diante vale a última.
FAIXAS_POR_NIVEL = [(3, 4), (4, 5), (5, 6), (6, 7), (7, 10)]

# Letras comuns no português valem pouco; as raras valem mais.
PONTOS: dict[str, int] = {}
for _letras, _valor in (
    ("AEIOSR", 1),
    ("NDMUTCL", 2),
    ("PVGBF", 3),
    ("HQJ", 4),
    ("XZ", 6),
    ("KWY", 8),
):
    for _letra in _letras:
        PONTOS[_letra] = _valor

ALFABETO = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# Letras que se confundem de relance. As iscas saem daqui sempre que possível,
# porque uma isca parecida com a letra certa engana mais do que uma aleatória.
LETRAS_PARECIDAS: dict[str, str] = {
    "A": "RHV", "B": "DPR", "C": "GOQ", "D": "BOP", "E": "FBL", "F": "EPT",
    "G": "CQO", "H": "NKM", "I": "LJT", "J": "ILT", "K": "HXR", "L": "IJT",
    "M": "NWH", "N": "MHU", "O": "QCD", "P": "RBF", "Q": "OGC", "R": "PBK",
    "S": "ZG", "T": "IJF", "U": "VNO", "V": "UYA", "W": "MV", "X": "KYZ",
    "Y": "VXT", "Z": "SNX",
}


def pontos_da_letra(letra: str) -> int:
    return PONTOS.get(letra, 1)


def faixa_do_nivel(nivel: int) -> tuple[int, int]:
    indice = min(max(nivel, 1), len(FAIXAS_POR_NIVEL)) - 1
    return FAIXAS_POR_NIVEL[indice]


def sortear_palavra(rng: random.Random, nivel: int, evitar: set[str] | None = None) -> Palavra:
    """Escolhe uma palavra do tamanho certo para o nível, sem repetir as recentes."""
    evitar = evitar or set()
    minimo, maximo = faixa_do_nivel(nivel)
    candidatas = [
        Palavra(texto, categoria)
        for categoria, textos in BANCO.items()
        for texto in textos
        if minimo <= len(texto) <= maximo and texto not in evitar
    ]
    if not candidatas:  # todas já saíram: libera as repetidas
        candidatas = [
            Palavra(texto, categoria)
            for categoria, textos in BANCO.items()
            for texto in textos
            if minimo <= len(texto) <= maximo
        ]
    return rng.choice(candidatas)
