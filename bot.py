import socket
import sys

HOST = "localhost"
PORT = 6000
TIME_PADRAO = "Batatinha"


def criar_socket():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(0.2)
    return s


def enviar(sock, endereco, comando):
    try:
        sock.sendto((comando + "\0").encode("utf-8"), endereco)
    except OSError:
        pass


def posicionar(sock, endereco):
    enviar(sock, endereco, "(move -4.0 0.0)")


def normalizar(ang):
    while ang > 180.0:
        ang -= 360.0
    while ang < -180.0:
        ang += 360.0
    return ang


def tokenizar(texto):
    return (
        texto.replace("\0", " ")
        .replace("(", " ( ")
        .replace(")", " ) ")
        .split()
    )


def extrair_dist_dir(tokens, inicio):
    nums = []
    for tok in tokens[inicio : inicio + 12]:
        if tok in ("(", ")"):
            if tok == "(" and len(nums) < 2:
                break
            continue
        try:
            nums.append(float(tok))
            if len(nums) == 2:
                return nums[0], normalizar(nums[1])
        except ValueError:
            continue
    return None


def ler_campo(msg, gol_alvo, gol_proprio):
    tokens = tokenizar(msg)
    bola = None
    alvo = None
    proprio = None
    rivais = []
    ref_direita = None

    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]

        if (
            bola is None
            and tok == "b"
            and i > 0
            and tokens[i - 1] == "("
            and i + 1 < n
            and tokens[i + 1] == ")"
            and not (i >= 2 and tokens[i - 2] == "f")
        ):
            bola = extrair_dist_dir(tokens, i + 2)

        elif tok == "g" and i + 1 < n and tokens[i + 1] in ("l", "r"):
            lado_g = tokens[i + 1]
            eh_trave = (i + 2 < n and tokens[i + 2] in ("t", "b"))
            j = i + 2
            while j < n and tokens[j] != ")":
                j += 1
            if not eh_trave:
                par = extrair_dist_dir(tokens, j + 1)
                if par is not None:
                    if lado_g == gol_alvo and alvo is None:
                        alvo = par
                    elif lado_g == gol_proprio and proprio is None:
                        proprio = par
            i = j

        elif tok == "f" and i + 1 < n and tokens[i + 1] == gol_alvo:
            j = i + 1
            while j < n and tokens[j] != ")":
                j += 1
            par = extrair_dist_dir(tokens, j + 1)
            if par is not None and ref_direita is None:
                ref_direita = par
            i = j

        elif tok == "p":
            j = i + 1
            while j < n and tokens[j] != ")":
                j += 1
            par = extrair_dist_dir(tokens, j + 1)
            if par is not None:
                rivais.append(par)
            i = j

        i += 1

    return bola, alvo, proprio, rivais, ref_direita


def ler_folego(msg):
    tokens = tokenizar(msg)
    for i, tok in enumerate(tokens):
        if tok == "stamina" and i + 1 < len(tokens):
            try:
                return float(tokens[i + 1])
            except ValueError:
                return None
    return None


def main():
    nome = sys.argv[1].strip() if len(sys.argv) > 1 and sys.argv[1].strip() else TIME_PADRAO
    alvo_addr = (HOST, PORT)

    sock = criar_socket()
    enviar(sock, alvo_addr, f"(init {nome} (version 19))")

    lado = "l"
    servidor = alvo_addr
    conectou = False

    for _ in range(40):
        try:
            dados, addr = sock.recvfrom(8192)
            texto = dados.decode("utf-8", errors="ignore")
            if "(init " in texto:
                servidor = addr
                partes = texto.replace("(", " ").replace(")", " ").replace("\0", " ").split()
                if len(partes) >= 2 and partes[1] in ("l", "r"):
                    lado = partes[1]
                conectou = True
                break
        except socket.timeout:
            enviar(sock, alvo_addr, f"(init {nome} (version 19))")

    if not conectou:
        print("Falha ao ligar ao servidor.", flush=True)
        return

    gol_alvo = "r" if lado == "l" else "l"
    gol_proprio = "l" if lado == "l" else "r"

    print(f"Ligado como '{nome}' no lado '{lado}' (alvo gol '{gol_alvo}').", flush=True)
    posicionar(sock, servidor)

    folego = 8000.0
    jogando = False
    giro_busca = 30.0
    ciclos_sem_bola = 0
    ciclos_see = 0

    while True:
        try:
            msg = sock.recvfrom(8192)[0].decode("utf-8", errors="ignore")
        except socket.timeout:
            continue

        if not msg:
            continue

        if msg.startswith("(hear"):
            if "play_on" in msg or "kick_off_" in msg:
                jogando = True
            elif any(m in msg for m in ("goal_", "before_kick_off", "time_over", "half_end")):
                jogando = False
                if "goal_" in msg:
                    print("GOL! " + msg.strip("\0\r\n"), flush=True)
                posicionar(sock, servidor)
            continue

        if msg.startswith("(sense_body"):
            novo_folego = ler_folego(msg)
            if novo_folego is not None:
                folego = novo_folego
            continue

        if not msg.startswith("(see"):
            continue

        if not jogando:
            enviar(sock, servidor, "(turn 15)")
            continue

        bola, alvo, proprio, rivais, ref_direita = ler_campo(msg, gol_alvo, gol_proprio)
        ciclos_see += 1
        if ciclos_see % 25 == 0:
            print(f"see={ciclos_see} bola={bola} alvo={alvo} ref_dir={ref_direita}", flush=True)

        if bola is None:
            ciclos_sem_bola += 1
            if ciclos_sem_bola % 10 == 0:
                enviar(sock, servidor, "(dash 55)")
            else:
                if ciclos_sem_bola > 22:
                    giro_busca = -giro_busca
                    ciclos_sem_bola = 1
                enviar(sock, servidor, f"(turn {giro_busca:.1f})")
            continue

        ciclos_sem_bola = 0
        dist_b, dir_b = bola

        if abs(dir_b) > 2.0:
            giro_busca = 30.0 if dir_b > 0.0 else -30.0

        if dist_b <= 1.35:
            if proprio is not None and proprio[0] < 18.0 and alvo is None:
                ang_alivio = normalizar(proprio[1] + 180.0)
                enviar(sock, servidor, f"(kick 100.0 {ang_alivio:.1f})")
                continue

            if alvo is not None:
                dist_g, ang_g = alvo
                if abs(ang_g) > 25.0:
                    enviar(sock, servidor, f"(kick 28.0 {normalizar(ang_g * 0.6):.1f})")
                    continue

                if dist_g > 28.0:
                    enviar(sock, servidor, f"(kick 38.0 {normalizar(ang_g * 0.35):.1f})")
                    continue

                ang_chute = normalizar(ang_g + (8.0 if ang_g <= 0.0 else -8.0))
                for dist_r, ang_r in rivais:
                    if dist_r < dist_g and abs(normalizar(ang_r - ang_g)) < 15.0:
                        ang_chute = normalizar(ang_g + (-13.0 if ang_r >= ang_g else 13.0))
                        break

                enviar(sock, servidor, f"(kick 100.0 {ang_chute:.1f})")

            elif ref_direita is not None:
                _, ang_ref = ref_direita
                enviar(sock, servidor, f"(kick 30.0 {normalizar(ang_ref * 0.5):.1f})")

            else:
                enviar(sock, servidor, "(kick 24.0 10.0)")
            continue

        if abs(dir_b) > 4.0:
            enviar(sock, servidor, f"(turn {dir_b:.1f})")
            continue

        if folego < 1200.0:
            potencia = 45.0
        elif dist_b > 8.0:
            potencia = 100.0
        else:
            potencia = 85.0

        enviar(sock, servidor, f"(dash {potencia:.1f})")


if __name__ == "__main__":
    main()