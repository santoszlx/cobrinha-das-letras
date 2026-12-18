# Cobrinha das Letras

[![testes](https://github.com/santoszlx/cobrinha-das-letras/actions/workflows/testes.yml/badge.svg)](https://github.com/santoszlx/cobrinha-das-letras/actions/workflows/testes.yml)

Um jogo da cobrinha em que a comida são letras. A cobra precisa comer as letras **na ordem certa** para formar a palavra da rodada, e cada letra comida vira um gomo do corpo. Feito em Python com pygame.

![Autopiloto jogando: a linha pontilhada é a rota que a BFS calculou](docs/demo.gif)

## Como jogar

- No topo aparece a categoria da palavra (Animais, Frutas, Computação...). As letras dela estão espalhadas pelo tabuleiro, misturadas com iscas.
- Coma a próxima letra da palavra. Ela gruda logo atrás da cabeça, então a palavra se lê do rabo para a cabeça.
- Comer uma letra fora de ordem ou uma isca custa uma vida, e a peça reaparece em outro lugar.
- Bater na parede ou no próprio corpo também custa uma vida. A cobra volta para o meio do tabuleiro sem perder as letras que já tinha.
- A cada poucos segundos **o tabuleiro se embaralha**. A barra acima do tabuleiro mostra quanto falta, e as peças tremem um pouco antes.
- Palavra completa dá bônus por tamanho, por rapidez e por não ter errado. A cada 3 palavras o nível sobe: a cobra fica mais rápida, as palavras ficam mais longas e aparecem mais iscas. A cada 4 palavras você ganha uma vida (máximo de 5).

### Modos

![Menu com o autopiloto jogando ao fundo](docs/menu.png)

| Modo | O que muda |
| --- | --- |
| **Clássico** | A palavra aparece inteira no topo. O desafio é traçar o caminho sem esbarrar nas iscas. |
| **Desafio** | Só aparecem a categoria e as lacunas. Você deduz a palavra pelas letras que estão no tabuleiro, como um anagrama. |
| **Demonstração** | O autopiloto joga sozinho e desenha a rota que calculou. |

![Modo desafio: só a categoria e as lacunas](docs/desafio.png)

### Controles

| Tecla | Ação |
| --- | --- |
| Setas ou WASD | Mover |
| Espaço ou P | Pausar |
| H | Dica: destaca a próxima letra por 3 s (custa 30 pontos e zera o multiplicador) |
| B | Liga ou desliga o autopiloto. Uma seta também devolve o controle |
| M | Som ligado/desligado |
| Esc | Volta ao menu |

Partidas em que o autopiloto foi usado não contam para o recorde.

## O que foge da cobrinha comum

| Cobrinha comum | Cobrinha das Letras |
| --- | --- |
| Qualquer maçã serve | Só a próxima letra da palavra serve; a ordem importa |
| O corpo é só comprimento | O corpo mostra a palavra que está sendo montada |
| Morreu, acabou | Três vidas; erro de letra, isca ou batida tira uma |
| Comida parada | O tabuleiro se embaralha e obriga a replanejar a rota |
| Pontos fixos | Letra rara vale mais, acertos seguidos multiplicam, palavra limpa e rápida dá bônus |
| Sem palavra para adivinhar | No modo desafio é preciso descobrir a palavra antes de comer |

## Como rodar

Precisa de Python 3.10 ou mais novo.

```bash
git clone https://github.com/santoszlx/cobrinha-das-letras.git
cd cobrinha-das-letras
pip install -r requirements.txt
python main.py
```

Opções úteis:

```bash
python main.py --modo desafio     # pula o menu
python main.py --demo             # começa com o autopiloto
python main.py --semente 42       # repete as mesmas palavras e posições
python main.py --sem-som
```

## Como o código está organizado

```
cobrinha/
  palavras.py   banco de palavras, valor de cada letra, letras parecidas
  logica.py     regras da partida (não importa pygame)
  bot.py        autopiloto: BFS + flood fill
  jogo.py       interface em pygame: desenho, teclado, efeitos
  sons.py       efeitos sonoros gerados na hora, sem arquivos de áudio
tests/          testes da lógica e do autopiloto
main.py         ponto de entrada e opções de linha de comando
```

A regra mais importante do projeto é que **`logica.py` não sabe que pygame existe**. A interface só faz três coisas com a partida: repassa as teclas, chama `atualizar(dt)` a cada quadro e lê a lista de eventos que a partida gerou.

```mermaid
flowchart LR
    T[Teclado] -->|virar / pedir_dica| P[Partida<br/>logica.py]
    J[jogo.py<br/>a cada quadro] -->|atualizar dt| P
    P -->|acerto, erro, palavra,<br/>embaralhou, fim...| J
    J --> D[Desenho, som,<br/>partículas]
    B[Piloto<br/>bot.py] -->|direção| P
```

Por isso a lógica inteira pode ser testada sem abrir janela, e com uma semente fixa cada partida é reproduzível.

### Um passo da cobra

A partida anda em passos discretos (150 ms no nível 1, até 70 ms nos níveis altos). Em cada passo:

1. Pega a próxima direção da fila. A fila guarda até duas viradas e descarta meia-volta, então dois toques rápidos não fazem a cobra entrar em si mesma.
2. Calcula a célula da frente e vê se tem peça lá.
3. Se a peça é a próxima letra, a cobra vai crescer e o rabo fica onde está. Se não, o rabo sai do lugar neste mesmo passo, e por isso encostar no próprio rabo não é batida.
4. Parede ou corpo: perde uma vida e a cobra é recolocada no meio.
5. Letra certa: soma os pontos e gruda a letra no corpo. Letra errada: perde uma vida e a peça vai para outra célula, para que as letras da palavra continuem todas no tabuleiro.

As iscas nunca usam letras da palavra (senão seriam letras válidas). Sempre que dá, elas são letras parecidas com as da palavra, como O e Q, E e F, P e R, M e N.

### Pontuação

| O quê | Pontos |
| --- | --- |
| Letra certa | valor da letra × 10 × multiplicador |
| Multiplicador | sobe 1 a cada 5 acertos seguidos, até ×5; zera ao errar ou pedir dica |
| Palavra completa | 40 por letra |
| Rapidez | até 200, perdendo 10 por segundo |
| Sem erros na palavra | 100 |

Letras comuns no português (A, E, I, O, S, R) valem 1. As raras valem mais: H, Q e J valem 4; X e Z, 6; K, W e Y, 8.

### Autopiloto

O autopiloto refaz o plano a cada passo, porque o tabuleiro muda o tempo todo:

1. **Busca em largura (BFS)** a partir da cabeça. O corpo e as peças erradas contam como parede, e qualquer célula com a próxima letra é destino. A BFS devolve o caminho mais curto, que aparece pontilhado na tela.
2. **Flood fill** antes de dar o primeiro passo: simula o movimento e conta quantas células livres sobram em volta. Se o espaço for menor que a cobra, o caminho é descartado, porque ela se fecharia num beco.
3. **Modo sobrevivência**: sem caminho seguro, vai para o vizinho livre com mais espaço e espera o rabo andar ou o tabuleiro se embaralhar.

```python
def bfs(inicio, alvos, bloqueadas, colunas, linhas):
    pai = {inicio: None}
    fila = deque([inicio])
    while fila:
        atual = fila.popleft()
        if atual in alvos and atual != inicio:
            ...  # volta pelos pais para montar o caminho
        for viz in vizinhos(atual, colunas, linhas):
            if viz not in pai and (viz in alvos or viz not in bloqueadas):
                pai[viz] = atual
                fila.append(viz)
```

O rodapé mostra quantas células a busca visitou e o tamanho da rota até a próxima letra. Em simulações de 10 minutos com 8 sementes diferentes, o autopiloto formou cerca de 50 palavras por partida sem perder nenhuma vida.

## Testes

```bash
python -m unittest -v
```

São 25 testes que não precisam de pygame. Eles cobrem movimento, fila de viradas, batidas, letras repetidas (em BANANA, qualquer A serve quando a vez é do A), iscas, embaralhamento, fim de jogo, a BFS e o flood fill. Há também um teste que aperta teclas aleatórias por milhares de quadros e confere a cada quadro que o estado continua coerente: a cobra não se sobrepõe, nenhuma peça fica embaixo dela e as letras que faltam estão todas no tabuleiro. O GitHub Actions roda tudo a cada push.

## Licença

MIT. Veja [LICENSE](LICENSE).
