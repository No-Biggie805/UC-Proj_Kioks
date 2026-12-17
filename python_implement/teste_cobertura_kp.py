"""
Passo 1 — tabela de cobertura do body tracking por distância (só API existente do ZedSub/LidarSub).

QT_QPA_PLATFORM=xcb __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia python3 -u teste_cobertura_kp.py 2>&1 | tee cobertura.log

Para cada distância: pessoa parada na marca, Enter, grava DURACAO_S. No fim, uma corrida a andar.
"""
import time
import numpy as np
import serial
import sys

from LidarSub import LidarSub
from ZedSub import ZedSub

# DISTANCIAS_M = [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]   # marcas no chão, medidas a partir da câmara
DISTANCIAS_M = [0.9,1.0,1.1,1.2]   # marcas no chão, medidas a partir da câmara
DURACAO_S = 10
DURACAO_ANDAR_S = 30


def percentagem(parte, total):
    return 100 * parte / total if total else 0.0


def sem_corpo(a):
    return a["pn"] is None and a["zd"] is None and a["ze"] is None


def perdas_de_corpo(amostras_kp):
    """Nº de vezes que passa de 'com corpo' a 'sem corpo' e maior intervalo seguido sem corpo (s).
    Se a gravação começar sem corpo, conta como 1 perda."""
    perdas = 0
    maior_intervalo_s = 0.0
    t_inicio_perda = None
    for a in amostras_kp:
        if sem_corpo(a):
            if t_inicio_perda is None:
                t_inicio_perda = a["t"]
                perdas += 1
            maior_intervalo_s = max(maior_intervalo_s, a["t"] - t_inicio_perda)
        else:
            t_inicio_perda = None
    return perdas, maior_intervalo_s


def gravar(lidar, zed, duracao_s):
    # Igual ao Orquestrador.iniciar(): primeiro a distância do LiDAR, depois os dois iniciar_gravacao
    distancia_lidar_m = lidar.sensor.get_distancia() / 100
    lidar.iniciar_gravacao()
    zed.iniciar_gravacao(distancia_lidar_m)
    time.sleep(duracao_s)
    lidar.parar_gravacao()
    zed.parar_gravacao()
    return lidar.get_amostras(), zed.get_amostras_kp()


def resumir(amostras_lidar, amostras_kp):
    total = len(amostras_kp)
    n_sem_corpo = sum(1 for a in amostras_kp if sem_corpo(a))
    com_pescoco = [a for a in amostras_kp if a["pn"] is not None]
    n_tornozelos = sum(1 for a in amostras_kp if a["zd"] is not None and a["ze"] is not None)
    perdas, maior_intervalo_s = perdas_de_corpo(amostras_kp)

    y_medio = float(np.mean([a["y"] for a in amostras_lidar])) if amostras_lidar else None
    erro_media = erro_desvio = None
    if len(amostras_lidar) >= 2 and com_pescoco:
        t_lidar = np.array([a["t"] for a in amostras_lidar])
        y_lidar = np.array([a["y"] for a in amostras_lidar])
        t_kp = np.array([a["t"] for a in com_pescoco])
        z_pescoco = np.array([a["pn"][2] for a in com_pescoco])
        erro = z_pescoco - np.interp(t_kp, t_lidar, y_lidar)
        erro_media, erro_desvio = float(erro.mean()), float(erro.std())

    texto_y = f"{y_medio:.2f}" if y_medio is not None else "—"
    texto_erro = f"{erro_media:+.3f} ± {erro_desvio:.3f}" if erro_media is not None else "—"
    z_todos = [a["pn"][2] for a in com_pescoco]
    z_sem_tornozelos = [a["pn"][2] for a in com_pescoco if a["zd"] is None or a["ze"] is None]
    texto_z = f"z pescoço {min(z_todos):.2f}–{max(z_todos):.2f} m" if z_todos else "z pescoço —"
    texto_falhas = (f"sem tornozelos em z {min(z_sem_tornozelos):.2f}–{max(z_sem_tornozelos):.2f} m"
                    if z_sem_tornozelos else "sem tornozelos: nenhum")
    return (f"LiDAR {texto_y} m | frames {total:4d} | sem corpo {percentagem(n_sem_corpo, total):5.1f}% | "
            f"pescoço {percentagem(len(com_pescoco), total):5.1f}% | tornozelos {percentagem(n_tornozelos, total):5.1f}% | "
            f"perdas {perdas} (maior {maior_intervalo_s:.2f} s) | z_pescoço−LiDAR {texto_erro} m | {texto_z} | {texto_falhas}")


def main():
    zed = None
    lidar = None
    try:
        zed = ZedSub()
        lidar = LidarSub()
        time.sleep(2)  # deixa estabilizar

        #Bloco sem viragem a 180º
        # for distancia in DISTANCIAS_M:
        #     input(f"\nPessoa parada a {distancia:.1f} m da câmara. Enter para gravar {DURACAO_S} s...")
        #     amostras_lidar, amostras_kp = gravar(lidar, zed, DURACAO_S)
        #     print(f"{distancia:.1f} m | {resumir(amostras_lidar, amostras_kp)}")

        # input(f"\nPessoa a andar entre ~1 e ~3 m. Enter para gravar {DURACAO_ANDAR_S} s...")
        # amostras_lidar, amostras_kp = gravar(lidar, zed, DURACAO_ANDAR_S)
        # print(f"a andar | {resumir(amostras_lidar, amostras_kp)}")

        #Bloco com viragem de 180º e compatível a voltar (anterior também dava mas este é mais sofisticado)
        if "--so-andar" not in sys.argv:   # python3 teste_cobertura_kp.py --so-andar salta as marcas paradas
            for distancia in DISTANCIAS_M:
                input(f"\nPessoa parada a {distancia:.1f} m da câmara. Enter para gravar {DURACAO_S} s...")
                amostras_lidar, amostras_kp = gravar(lidar, zed, DURACAO_S)
                print(f"{distancia:.1f} m | {resumir(amostras_lidar, amostras_kp)}")

        n = 1
        while True:
            resposta = input(f"\nCorrida {n}: ida até ~3 m, pausa de pelo menos 0,5 s, virar 180° no sítio e volta. "
                             f"Enter para gravar {DURACAO_ANDAR_S} s (q para sair)...")
            if resposta.strip().lower() == "q":
                break
            amostras_lidar, amostras_kp = gravar(lidar, zed, DURACAO_ANDAR_S)
            print(f"corrida {n} (com viragem) | {resumir(amostras_lidar, amostras_kp)}")
            n += 1

    except (ConnectionError, serial.SerialException) as e:
        print(f"Não foi possível inicializar: {e}")
    except KeyboardInterrupt:
        print("\nInterrompido pelo utilizador.")
    finally:
        if lidar is not None:
            try:
                lidar.fechar()
            except Exception as e:
                print(f"Erro ao fechar o LiDAR: {e}")
        if zed is not None:
            try:
                zed.fechar()
            except Exception as e:
                print(f"Erro ao fechar Zed: {e}")


if __name__ == "__main__":
    main()