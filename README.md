# RoboCup 2D Bot

Bot em Python conectado ao servidor do RoboCup 2D (`localhost:6000`).

## O que o bot faz
- Conecta no servidor e entra no campo.
- Procura a bola (`turn` e `dash`).
- Corre até a bola controlando a força conforme o fôlego (`stamina`).
- Quando chega perto da bola, conduz ou chuta (`kick`) em direção ao gol adversário (e tenta desviar de adversários).

## Como rodar
1. Abra o servidor do RoboCup 2D (`rcssserver`).
2. Rode o script:
   ```bash
   python nome_do_arquivo.py