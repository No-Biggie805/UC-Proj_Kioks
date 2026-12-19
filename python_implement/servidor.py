"""
Passo 7 — Backend FastAPI/WebSocket sobre o motor (LidarSub + ZedSub).

Correr a partir de python_implement/ (SEM --reload e com 1 só worker, porque
o processo abre a câmara e a porta série uma única vez):

1.  source .venv/bin/activate #python -c "import pyzed.sl, serial, fastapi, uvicorn; print('ok')", verifica as dependências
2.    QT_QPA_PLATFORM=xcb __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia \
        uvicorn servidor:app --port 8000
    Se o de cima falhar:  
        python -m uvicorn servidor:app --port 8000
3.  No zen browser verificar em about:config que: network.lna.blocking está a false

A página liga-se a:  ws://localhost:8000/ws

Peças:
    - Orquestrador : máquina de estados (parado / a_gravar / terminado) e traduz
                     comandos da página em chamadas aos dois subs.
    - Ligacoes     : conjunto de páginas ligadas + difusão de mensagens.
    - emissor      : tarefa que envia camara/lidar/zed a CADENCIA_HZ.
    - ws_endpoint  : recebe comandos da página.
"""
import asyncio
import base64
import contextlib
import io
import time
from contextlib import asynccontextmanager
import numpy as np
import csv
import re
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from PIL import Image

from LidarSub import LidarSub
from ZedSub import ZedSub

# --------------------------------------------------------------------------
# Constantes do contrato
# --------------------------------------------------------------------------
CADENCIA_HZ = 30                  # camara, lidar e zed ao vivo (a rever depois de ver o resultado)
FORMATO_IMAGEM = "jpeg"           # "jpeg" ou "webp" -> vai no campo `format` da mensagem camara
QUALIDADE_IMAGEM = 70
TAMANHO_IMAGEM = (640, 360)
DISTANCIA_ALVO_PADRAO_M = 5.0

# Fases do teste (bloco 3). Limiares a calibrar com gravações reais.
LIMIAR_MOVIMENTO_M = 0.10         # igual ao LIMIAR_PERCURSO_M do LidarSub; o extremo tem de ficar pelo menos 2x isto longe do ponto inicial
BANDA_VIRAGEM_M = 0.08            # |y - y_extremo| dentro desta banda conta como "junto ao ponto mais afastado"
T_MIN_PAUSA_S = 0.4               # tempo mínimo junto ao extremo para contar como pausa na viragem
T_PARADO_FIM_S = 1.0              # depois da volta, sem movimento (d constante) durante este tempo -> Fim
LIMIAR_PASSO_M = 0.05             # |z_tornozelo_dir - z_tornozelo_esq| mínimo para um pé contar como "à frente do outro"
N_CONFIRMACAO_PASSO = 3           # frames seguidos fora da zona morta, do mesmo lado, para confirmar a troca de pé (filtra ruído)
COBERTURA_MIN_PASSOS = 0.5        # fração mínima de frames com os dois tornozelos válidos; abaixo disto `passos` fica nulo
T_MIN_CADENCIA_S = 2.0            # a cadência ao vivo só aparece depois de tanto tempo desde o início do movimento (antes, 1 passo dava valores absurdos
INDICE_PESCOCO = 1                # BODY_18: 1 = NECK; é o ponto da trajetória (vista superior)
JANELA_VELOCIDADE_S = 0.5         # mesma janela do _calcular_vel do LidarSub
SAIDA_VIRAGEM_M = 0.3            # a viragem só acaba quando o pescoço recua isto a partir do ponto mais afastado (maior que BANDA_VIRAGEM_M: histerese, o ruído em B é de ±8 cm)
PERTO_ORIGEM_M = 0.50             # o "Fim" só conta com o pescoço a esta distância (ou menos) do ponto inicial
ORDEM_FASES = ("Início", "Ida", "Mudança de direção", "Volta", "Fim")   # as fases só avançam, nunca recuam
MARGEM_INICIO_RECUO_M = 0.05      # o recuo conta como começado no último instante em que o pescoço ainda estava pelo menos isto acima do nível onde cruzou SAIDA_VIRAGEM_M
V_PARADO_FIM_M_S = 0.3            # o pescoço conta como parado abaixo desta velocidade (janela JANELA_VELOCIDADE_S); a deriva lenta depois de parar não adia o Fim

_FORMATOS_PIL = {"jpeg": "JPEG", "webp": "WEBP"}
PASTA_TENTATIVAS = "tentativas_csv"   # relativa à pasta onde o uvicorn corre (python_implement/)
UTILIZADOR_INICIAL = "U001"           # ID do utilizador ativo ao arrancar o servidor

# Comandos da página que o motor aceita mas ainda ignora (pausar não é prioridade).
COMANDOS_IGNORADOS = {"pausar", "retomar"}

# "Resultado final" (mockup, 9 campos). Todos entram sempre na mensagem.
#   CALCULADOS pelo motor hoje : tempo_total_s, tempo_ida_s, tempo_volta_s, turnaround_s,
#                                distancia_total_m, velocidade_media, velocidade_maxima, passos,
#                                execucao_valida (provisória: fases todas detetadas e passos fiáveis)
#   NULOS (por calcular)       : nenhum
CAMPOS_RESULTADO_FINAL = (
    "tempo_total_s",
    "tempo_ida_s",
    "tempo_volta_s",
    "distancia_total_m",
    "velocidade_media",
    "velocidade_maxima",
    "turnaround_s",
    "passos",
    "execucao_valida",
)

def detetar_fases(amostras_lidar):
    """amostras_lidar: lista de {"t","y","v","a","d"}. Devolve os instantes (t absoluto, em s) das fronteiras
    das fases; None onde ainda não foi detetado.
        t_ini       : primeiro instante com "d" > 0 (o movimento passou o limiar)
        t_pausa_ini : a pessoa chega junto ao ponto mais afastado e lá fica pelo menos T_MIN_PAUSA_S
        t_pausa_fim : a pessoa sai dessa banda (None se ainda lá está)
        t_fim       : primeiro instante em que "d" atinge o valor final (último movimento até agora)
        t_pausa_fim : a pessoa recua SAIDA_VIRAGEM_M a partir do ponto mais afastado (None se ainda não recuou)
    """
    fases = {"t_ini": None, "t_pausa_ini": None, "t_pausa_fim": None, "t_fim": None, "y0": None}
    n = len(amostras_lidar)
    if n < 2:
        return fases
    d_final = amostras_lidar[-1]["d"]
    if d_final <= 0:
        return fases

    for a in amostras_lidar:
        if fases["t_ini"] is None and a["d"] > 0:
            fases["t_ini"] = a["t"]
        if a["d"] >= d_final:
            fases["t_fim"] = a["t"]
            break

    # Ponto inicial: média das amostras antes do movimento (a pessoa está parada)
    antes = [a["y"] for a in amostras_lidar if a["t"] < fases["t_ini"]]
    y0 = sum(antes) / len(antes) if antes else amostras_lidar[0]["y"]
    fases["y0"] = y0

    # Ponto mais afastado do ponto inicial, a partir do início do movimento
    i_ext = max((i for i in range(n) if amostras_lidar[i]["t"] >= fases["t_ini"]),
                key=lambda i: abs(amostras_lidar[i]["y"] - y0))
    y_ext = amostras_lidar[i_ext]["y"]
    if abs(y_ext - y0) < 2 * LIMIAR_MOVIMENTO_M:
        return fases   # ainda não se afastou o suficiente para haver viragem

    # Patamar à volta do extremo: amostras contíguas dentro da banda
    i_a = i_ext
    while i_a > 0 and abs(amostras_lidar[i_a - 1]["y"] - y_ext) <= BANDA_VIRAGEM_M:
        i_a -= 1
    i_b = i_ext
    while i_b < n - 1 and abs(amostras_lidar[i_b + 1]["y"] - y_ext) <= BANDA_VIRAGEM_M:
        i_b += 1

    if amostras_lidar[i_b]["t"] - amostras_lidar[i_a]["t"] >= T_MIN_PAUSA_S:
        fases["t_pausa_ini"] = amostras_lidar[i_a]["t"]
        # if i_b < n - 1:                 # já saiu da banda; senão a pausa ainda decorre
        #     fases["t_pausa_fim"] = amostras_lidar[i_b]["t"]
        
        # A pausa só acaba quando o pescoço recua SAIDA_VIRAGEM_M a partir do extremo (e não ao sair da banda de entrada, que o ruído em B ultrapassa)
        saida = min(SAIDA_VIRAGEM_M, 0.5 * abs(y_ext - y0))   # o limite de metade da distância evita que distâncias alvo curtas nunca saiam da viragem
        sentido = 1 if y_ext >= y0 else -1
        for k in range(i_a, n):
            if sentido * (y_ext - amostras_lidar[k]["y"]) >= saida:
                #opção A: no turnaround_s
                # fases["t_pausa_fim"] = amostras_lidar[k]["t"]

                #Opção B: O pescoço já recuou `saida`; o início do recuo é o último instante antes de k em que ainda estava `margem` acima do nível de k
                margem = min(MARGEM_INICIO_RECUO_M, saida / 2)
                j = k
                while j > i_a and sentido * (amostras_lidar[j]["y"] - amostras_lidar[k]["y"]) < margem:
                    j -= 1
                fases["t_pausa_fim"] = amostras_lidar[j]["t"]
                break
            # O t_fim vem da velocidade, não do "d": o "d" só sobe em degraus de LIMIAR_MOVIMENTO_M e a deriva lenta depois de parar (004) adiava-o
            if fases["t_pausa_fim"] is not None:
                fases["t_fim"] = fases["t_pausa_fim"]
                i_ref = 0
                for a in amostras_lidar:
                    while a["t"] - amostras_lidar[i_ref]["t"] > JANELA_VELOCIDADE_S:
                        i_ref += 1
                    if a["t"] < fases["t_pausa_fim"]:
                        continue
                    delta_tempo = a["t"] - amostras_lidar[i_ref]["t"]
                    if delta_tempo >= JANELA_VELOCIDADE_S / 2 and abs(a["y"] - amostras_lidar[i_ref]["y"]) / delta_tempo >= V_PARADO_FIM_M_S:
                        fases["t_fim"] = a["t"]
    return fases


def fase_atual_de(amostras_lidar):
    """Nome da fase em curso, com os mesmos nomes que a página mostra no painel 'Estado do teste'."""
    fases = detetar_fases(amostras_lidar)
    if fases["t_ini"] is None:
        return "Início"
    if fases["t_pausa_ini"] is None:
        return "Ida"
    if fases["t_pausa_fim"] is None:
        return "Mudança de direção"
    #"d" fica constante durante a pausa, por isso só há Fim se já houve movimento depois da pausa
    # if fases["t_fim"] > fases["t_pausa_fim"] and amostras_lidar[-1]["t"] - fases["t_fim"] >= T_PARADO_FIM_S:
    perto_da_origem = abs(amostras_lidar[-1]["y"] - fases["y0"]) <= PERTO_ORIGEM_M
    if perto_da_origem and fases["t_fim"] > fases["t_pausa_fim"] and amostras_lidar[-1]["t"] - fases["t_fim"] >= T_PARADO_FIM_S:
        return "Fim"
    return "Volta"

def amostras_fase_de_trajetoria(lista_trajetoria):
    """lista_trajetoria: lista de {"t","x","z","dz","fase"} do Orquestrador (pescoço da ZED, relativo ao ponto A).
    Devolve a lista de {"t","y","d"} que o detetar_fases espera, mas sobre o pescoço e não sobre o LiDAR:
    "y" = dz (z do pescoço relativo a A, com sinal, em m) e "d" = distância percorrida, somada só quando o
    deslocamento desde a última referência passa LIMIAR_MOVIMENTO_M (a mesma regra que o LidarSub usa para o "d" dele)."""
    amostras = []
    distancia = 0.0
    y_ref = None
    for ponto in lista_trajetoria:
        y = ponto["dz"]
        if y_ref is None:
            y_ref = y
        elif abs(y - y_ref) >= LIMIAR_MOVIMENTO_M:
            distancia += abs(y - y_ref)
            y_ref = y
        amostras.append({"t": ponto["t"], "y": y, "d": distancia})
    return amostras

def velocidade_maxima_de(amostras_fase):
    """amostras_fase: lista de {"t","y","d"} (ver amostras_fase_de_trajetoria). Maior |velocidade| do pescoço, em m/s:
    delta y / delta t entre cada amostra e a mais antiga que ainda está dentro de JANELA_VELOCIDADE_S (a mesma ideia do
    _calcular_vel do LidarSub). Ignora as amostras sem pelo menos metade da janela de histórico (início da gravação, ou
    o corpo acabou de voltar depois de uma falha), porque aí uma amostra com ruído dava velocidades absurdas."""
    maxima = None
    i_ref = 0
    for i, a in enumerate(amostras_fase):
        while a["t"] - amostras_fase[i_ref]["t"] > JANELA_VELOCIDADE_S:
            i_ref += 1
        delta_tempo = a["t"] - amostras_fase[i_ref]["t"]
        if delta_tempo < JANELA_VELOCIDADE_S / 2:
            continue
        v = abs((a["y"] - amostras_fase[i_ref]["y"]) / delta_tempo)
        if maxima is None or v > maxima:
            maxima = v
    return maxima


def contar_passos(amostras_kp, t_ini, t_fim, ao_vivo=False):
    """amostras_kp: lista de {"t","zd","ze"} do ZedSub (z do tornozelo direito/esquerdo em m, None se não finito).
    ao_vivo=True (emissor, durante a gravação): não imprime e não exige a cobertura mínima.
    Conta quantas vezes o pé que está à frente (sinal de zd - ze, fora da zona morta de LIMIAR_PASSO_M) muda,
    contando também a primeira vez; só entre t_ini e t_fim. Uma troca só conta depois de N_CONFIRMACAO_PASSO
    frames seguidos do mesmo lado. Devolve None se a cobertura for baixa."""
    passos = 0
    lado = 0
    candidato = 0
    seguidas = 0
    total = 0
    validas = 0
    for a in amostras_kp:
        if a["t"] < t_ini or a["t"] > t_fim:
            continue
        total += 1
        if a["zd"] is None or a["ze"] is None:
            continue
        validas += 1
        separacao = a["zd"] - a["ze"]
        if abs(separacao) < LIMIAR_PASSO_M:
            candidato = 0
            seguidas = 0
            continue
        novo_lado = 1 if separacao > 0 else -1
        if novo_lado == candidato:
            seguidas += 1
        else:
            candidato = novo_lado
            seguidas = 1
        if seguidas >= N_CONFIRMACAO_PASSO and novo_lado != lado:
            passos += 1
            lado = novo_lado
    if ao_vivo:
        return passos
    cobertura = validas / total if total else 0
    print(f"Passos: {passos} (frames com os dois tornozelos válidos: {validas}/{total} = {cobertura:.0%})")
    if cobertura < COBERTURA_MIN_PASSOS:
        return None
    return passos


def calcular_resultado_final(amostras_lidar, amostras_kp=None, lista_trajetoria=None):
    """amostras_lidar: substituida por amostras_fase, deixa de ser usada (a velocidade máxima também vem do pescoço); fica para não mexer na chamada do terminar().
    amostras_kp: lista de {"t","zd","ze"} do ZedSub (para os passos).
    lista_trajetoria: lista de {"t","x","z","dz","fase"} do Orquestrador (pescoço da ZED; dá as fases e a distância)."""
    resultado = {campo: None for campo in CAMPOS_RESULTADO_FINAL}
    #Fases e distância vêm do pescoço da ZED; O LiDAR sai de cima da pessoa e lê a parede, o que inventava fases e distância
    amostras_fase = amostras_fase_de_trajetoria(lista_trajetoria or [])
    if len(amostras_fase) >= 2:
        #Novos resultados devem mostrar na caixa do resultado final
        resultado["distancia_total_m"] = round(amostras_fase[-1]["d"], 3)
        velocidade_maxima = velocidade_maxima_de(amostras_fase)
        if velocidade_maxima is not None:
            resultado["velocidade_maxima"] = round(velocidade_maxima, 3)

        #Fases: os tempos contam só durante o movimento (início do movimento -> fim do movimento)
        fases = detetar_fases(amostras_fase)
        if fases["t_ini"] is not None and fases["t_fim"] is not None:
            resultado["tempo_total_s"] = round(fases["t_fim"] - fases["t_ini"], 3)
            if amostras_kp:
                resultado["passos"] = contar_passos(amostras_kp, fases["t_ini"], fases["t_fim"])
            if resultado["tempo_total_s"] > 0:
                resultado["velocidade_media"] = round(resultado["distancia_total_m"] / resultado["tempo_total_s"], 3)
            if fases["t_pausa_ini"] is not None:
                resultado["tempo_ida_s"] = round(fases["t_pausa_ini"] - fases["t_ini"], 3)
                if fases["t_pausa_fim"] is not None:
                    resultado["turnaround_s"] = round(fases["t_pausa_fim"] - fases["t_pausa_ini"], 3)
                    if fases["t_fim"] > fases["t_pausa_fim"]:
                        resultado["tempo_volta_s"] = round(fases["t_fim"] - fases["t_pausa_fim"], 3)

        #Execução válida (definição provisória, a confirmar com a prof): ida, pausa na viragem, volta e passos todos calculados
        resultado["execucao_valida"] = (all(resultado[campo] is not None
                                            for campo in ("tempo_ida_s", "turnaround_s", "tempo_volta_s", "passos"))
                                        and resultado["passos"] > 0)
    return resultado

def proximo_utilizador_id(utilizador_atual):
    """Devolve o ID seguinte (U002, U003, ...): o maior número de utilizador que aparece nos nomes dos CSV
    em PASTA_TENTATIVAS, ou o do utilizador_atual (que pode ainda não ter CSV), mais 1."""
    os.makedirs(PASTA_TENTATIVAS, exist_ok=True)
    padrao = re.compile(r"tentativa_\d{4}-\d{2}-\d{2}_U(\d+)_\d+_(?:lidar|zed|trajetoria)\.csv$")
    numeros = [int(m.group(1)) for nome in os.listdir(PASTA_TENTATIVAS) if (m := padrao.match(nome))]
    numeros.append(int(utilizador_atual[1:]))
    return f"U{max(numeros) + 1:03d}"

def caminhos_proxima_tentativa(utilizador_id):
    """Devolve (caminho_lidar, caminho_zed) com a data de hoje e o contador seguinte.
    O contador é o maior número já existente na pasta para o dia de hoje, mais 1. Para além disso passará agora a receber o UID"""
    os.makedirs(PASTA_TENTATIVAS, exist_ok=True)
    data_hoje = time.strftime("%Y-%m-%d")
    padrao = re.compile(rf"tentativa_{data_hoje}_{utilizador_id}_(\d+)_(?:lidar|zed|trajetoria)\.csv$")
    numeros = [int(m.group(1)) for nome in os.listdir(PASTA_TENTATIVAS) if (m := padrao.match(nome))]
    base = f"tentativa_{data_hoje}_{utilizador_id}_{max(numeros, default=0) + 1:03d}"
    return (os.path.join(PASTA_TENTATIVAS, f"{base}_lidar.csv"),
            os.path.join(PASTA_TENTATIVAS, f"{base}_zed.csv"),
            os.path.join(PASTA_TENTATIVAS, f"{base}_trajetoria.csv"))

# --------------------------------------------------------------------------
# Orquestrador: estado + comandos
# --------------------------------------------------------------------------
#Orquestrador é a classe que fica entre a página e o motor (LidarSub e ZedSub).
#Recebe os comandos da página e só os executa se o estado atual (parado / a_gravar / terminado) o permitir;
#No iniciar, também exige dados recentes da ZED e do LiDAR. Se recusar, devolve False e o estado não muda. (Função de proteção)
#Se aceitar, chama iniciar_gravacao / parar_gravacao / guardar_csv nos dois subs e atualiza o estado.

class Orquestrador:
    def __init__(self, lidar, zed):
        self.lidar = lidar
        self.zed = zed
        self.estado = "parado"        # parado | a_gravar | terminado  (em_pausa fica por implementar)
        self.distancia_alvo_m = DISTANCIA_ALVO_PADRAO_M
        self.utilizador_id = UTILIZADOR_INICIAL
        self.resultado_final = None   # dict preenchido em terminar(), apagado em guardar_resultado()
        self.fase_atual = None        # Início | Ida | Mudança de direção | Volta | Fim; None quando parado
        self.lista_trajetoria = []    # pontos enviados na mensagem 'trajetoria' ({"t","x","z","dz","fase"}), para o tentativa_trajetoria.csv

    def mensagem_estado(self):
        return {
            "tipo": "estado",
            "estado_tentativa": self.estado,
            "fase_atual": self.fase_atual,
            "utilizador_id": self.utilizador_id,
            #Anteriormente a ter sempre a true, agora os sensores têm verificação de estado.
            "zed_ligada": self.zed.esta_ligada(),
            "sensor_ligado": self.lidar.esta_ligado(),
        }

    # Cada comando devolve True se o estado mudou, False se foi rejeitado.
    def definir_distancia_alvo(self, valor_m):
        """Só antes de começar o teste. Não muda o estado."""
        if self.estado == "a_gravar":
            return False
        try:
            valor = float(valor_m)
        except (TypeError, ValueError):
            return False
        if valor <= 0:
            return False
        self.distancia_alvo_m = valor
        return True
    
    def novo_utilizador(self):
        """Só em parado: em terminado há uma tentativa por guardar, que ficaria com o ID errado."""
        if self.estado != "parado":
            return False
        self.utilizador_id = proximo_utilizador_id(self.utilizador_id)
        return True

    def iniciar(self):
        if self.estado == "a_gravar":
            return False
        
        #Recusa se algum dos sensores estiver desligado (sem dados nos últimos T_MAX_SEM_DADOS_S)
        zed_ligada = self.zed.esta_ligada()
        sensor_ligado = self.lidar.esta_ligado()
        if not (zed_ligada and sensor_ligado):
            print(f"Iniciar recusado: zed_ligada={zed_ligada} | sensor_ligado={sensor_ligado}")
            return False

        # estado parado, ou terminado com tentativa por guardar -> é descartada
        # (os iniciar_gravacao() de cada sub fazem clear() da lista_temp).
        self.resultado_final = None
        self.fase_atual = "Início"
        self.lista_trajetoria.clear()
        distancia_lidar_m = self.lidar.sensor.get_distancia() / 100
        self.lidar.iniciar_gravacao()
        self.zed.iniciar_gravacao(distancia_lidar_m) # zed passa a receber a distância do lidar em metros como o LidarSub já faz com get_distancia()/100, este parâmetro no entanto não substitui distância do lidar pela do zed.
        self.estado = "a_gravar"
        return True

    def terminar(self):
        if self.estado != "a_gravar":
            return False
        self.lidar.parar_gravacao()
        self.zed.parar_gravacao()
        # A tentativa fica em memória nos subs (lista_temp) até guardar_resultado.
        self.resultado_final = calcular_resultado_final(self.lidar.get_amostras(), self.zed.get_amostras_kp(), self.lista_trajetoria)
        self.fase_atual = "Fim"
        self.estado = "terminado"
        return True

    def guardar_resultado(self):
        if self.estado != "terminado":
            return False
        caminho_lidar, caminho_zed, caminho_trajetoria = caminhos_proxima_tentativa(self.utilizador_id)
        self.guardar_csv_trajetoria(caminho_trajetoria)
        self.lidar.guardar_csv(caminho_lidar)
        self.zed.guardar_csv(caminho_zed)
        self.resultado_final = None   # opção 1: volta a parado e apaga a tentativa da memória
        self.fase_atual = None
        self.estado = "parado"
        return True

    def guardar_csv_trajetoria(self, caminho="tentativa_trajetoria.csv"):
        t0 = self.lidar.t0            # mesmo t0 do tentativa_lidar.csv (o da ZED difere uns ms)
        with open(caminho, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "x_m", "z_m", "z_rel_m", "fase"])
            for p in self.lista_trajetoria:
                writer.writerow([f"{p['t'] - t0:.3f}", f"{p['x']:.3f}", f"{p['z']:.3f}", f"{p['dz']:.3f}", p["fase"]])
        self.lista_trajetoria.clear()
        
    def atualizar_fase(self):
        """Chamado pelo emissor enquanto a_gravar. Devolve True se a fase mudou."""
        nova = fase_atual_de(amostras_fase_de_trajetoria(self.lista_trajetoria))
        if nova == self.fase_atual:
            return False
        if self.fase_atual in ORDEM_FASES and ORDEM_FASES.index(nova) < ORDEM_FASES.index(self.fase_atual):
            return False   # as fases só avançam
        self.fase_atual = nova
        return True
    
    def passos_ao_vivo(self):
        """Chamado pelo emissor enquanto a_gravar. Devolve (passos, cadencia) desde o início do movimento até agora.
        passos: 0 antes de começar. cadencia (passos/min): None até passarem T_MIN_CADENCIA_S."""
        fases = detetar_fases(amostras_fase_de_trajetoria(self.lista_trajetoria))
        if fases["t_ini"] is None:
            return 0, None
        agora = time.time()
        passos = contar_passos(self.zed.get_amostras_kp(), fases["t_ini"], agora, ao_vivo=True)
        decorrido = agora - fases["t_ini"]
        cadencia = passos / decorrido * 60 if decorrido >= T_MIN_CADENCIA_S else None
        return passos, cadencia 

# --------------------------------------------------------------------------
# Ligações WebSocket
# --------------------------------------------------------------------------
class Ligacoes:
    def __init__(self):
        self.ativas = set()
        self._trinco = asyncio.Lock()   # emissor e comandos escrevem no mesmo socket

    async def difundir(self, mensagem):
        async with self._trinco:
            mortas = []
            for ws in list(self.ativas):
                try:
                    await ws.send_json(mensagem)
                except Exception:
                    mortas.append(ws)
            for ws in mortas:
                self.ativas.discard(ws)


# --------------------------------------------------------------------------
# Mensagens ao vivo
# --------------------------------------------------------------------------
def codificar_frame(frame):
    """frame BGRA (ZED) -> imagem 640x360 JPEG/WebP em base64 (str)."""
    rgb = frame[:, :, [2, 1, 0]]
    imagem = Image.fromarray(rgb).resize(TAMANHO_IMAGEM, resample=Image.Resampling.BOX)
    buffer = io.BytesIO()
    imagem.save(buffer, format=_FORMATOS_PIL[FORMATO_IMAGEM], quality=QUALIDADE_IMAGEM)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def mensagem_amostra(tipo, amostra):
    mensagem = {
        "tipo": tipo,                                    # "lidar" ou "zed"
        "t_s": round(amostra["t_s"], 3),
        "distancia_m": round(amostra["distancia_m"], 3),
        "velocidade": round(amostra["velocidade"], 3),
        "aceleracao": round(amostra["aceleracao"], 3),
    }
    if tipo == "lidar":                                  # a ZED não envia estes dois campos
        mensagem["distancia_percorrida_m"] = round(amostra["distancia_percorrida_m"], 3)
        mensagem["taxa_hz"] = round(amostra["taxa_hz"], 1) if amostra["taxa_hz"] is not None else None
        mensagem["passos"] = amostra["passos"]
        mensagem["cadencia"] = round(amostra["cadencia"], 1) if amostra["cadencia"] is not None else None
        qualidade = amostra["qualidade"]
        mensagem["keypoints_validos"] = qualidade["validos"] if qualidade is not None else None
        mensagem["confianca_tracking"] = round(qualidade["confianca"], 1) if qualidade is not None else None
    return mensagem

def mensagem_pose(kp):
    """kp: array (18, 3) float32 (m, referencial da câmara). Devolve o dict da mensagem 'pose'."""
    if kp is None:
        return {"tipo": "pose", "keypoints": None}
        
    validos = np.isfinite(kp).all(axis=1)
    keypoints = []
    for i in range(18):
        if validos[i]:
            #float() ANTES de round(): o round() sozinho deixa o numpy.float32
            keypoints.append([round(float(c), 3) for c in kp[i]])
        else:
            keypoints.append(None) #vira 'null' no json
    return{
       "tipo":"pose",
       "keypoints":keypoints
    }

def mensagem_trajetoria(pescoco, ponto_a, fase, distancia_alvo_m):
    """pescoco: [x, y, z] em m (referencial da câmara). ponto_a: (x, z) do ponto A.
    Devolve a mensagem 'trajetoria', já relativa a A: x_m = desvio lateral, z_m = distância percorrida em profundidade."""
    return {
        "tipo": "trajetoria",
        "x_m": round(float(pescoco[0]) - ponto_a[0], 3),
        "z_m": round(abs(float(pescoco[2]) - ponto_a[1]), 3),
        "fase": fase,
        "distancia_alvo_m": distancia_alvo_m
    }

async def emissor(app):
    """Envia camara sempre; lidar e zed só em a_gravar. Tudo a CADENCIA_HZ."""
    periodo = 1 / CADENCIA_HZ
    proximo = time.monotonic()
    ultimo_t = {"lidar": None, "zed": None}   # evita reenviar a mesma amostra se o sensor parar

    #flag que registado o estado do corpo, body tracking shenanigans..
    havia_corpo = False
    ultima_ligacao = None   #(zed_ligada, sensor_ligado) da última vez que se enviou o `estado`
    ponto_a = None                             # (x, z) do pescoço no ponto A; None até haver o 1.º ponto válido da tentativa

    while True:
        orq = app.state.orq
        ligacoes = app.state.ligacoes

        if ligacoes.ativas:                    # sem páginas ligadas não gasta CPU a codificar
            mensagens = []

            ligacao_atual = (orq.zed.esta_ligada(), orq.lidar.esta_ligado())
            if ligacao_atual != ultima_ligacao:
                ultima_ligacao = ligacao_atual
                mensagens.append(orq.mensagem_estado())

            frame = orq.zed.get_ultimo_frame()
            frame_depth = orq.zed.get_ultimo_frame_depth()
            kp_atual = orq.zed.get_ultimo_kp()
            
            if frame is not None:              # None até a câmara entregar o 1.º frame
                imagem = await asyncio.to_thread(codificar_frame, frame)
                mensagens.append({"tipo": "camara", "format": FORMATO_IMAGEM, "imagem_base64": imagem})
            
            #Para a imagem de profundidade
            if frame_depth is not None:              # None até a câmara entregar o 1.º frame
                imagem_depth = await asyncio.to_thread(codificar_frame, frame_depth)
                mensagens.append({"tipo": "camara_profundidade", "format": FORMATO_IMAGEM, "imagem_base64": imagem_depth})

            #WIP: adicionar obtenção dos kp's
            if kp_atual is not None:
                mensagens.append(mensagem_pose(kp_atual))
                #ficando com a mensagem da pose, a flag ativa
                havia_corpo = True
            elif havia_corpo: #
                mensagens.append(mensagem_pose(kp_atual))
                havia_corpo = False

            if orq.estado == "a_gravar":
                for tipo, sub in (("lidar", orq.lidar), ("zed", orq.zed)):
                    amostra = sub.get_ultima_amostra()
                    if amostra is not None and amostra["t_s"] != ultimo_t[tipo]:
                        ultimo_t[tipo] = amostra["t_s"]
                        if tipo == "lidar":
                            amostra["passos"], amostra["cadencia"] = orq.passos_ao_vivo()
                            amostra["qualidade"] = orq.zed.get_ultima_qualidade()
                        mensagens.append(mensagem_amostra(tipo, amostra))
                #Só envia o `estado` quando a fase muda (o contrato já tem `fase_atual` no `estado`)
                if orq.atualizar_fase():
                    mensagens.append(orq.mensagem_estado())
                
                #Trajetória (vista superior): pescoço relativo ao ponto A
                #Se estiver em a gravar, no ciclo em que o kp tem um pescoco finito, a tupla (x,z) passa a ser A. O 1º ponto deve sair com x_m = 0.0 e z_m = 0.0
                if kp_atual is not None and np.isfinite(kp_atual[INDICE_PESCOCO]).all():
                    pescoco = kp_atual[INDICE_PESCOCO]
                    if ponto_a is None:
                        ponto_a = (float(pescoco[0]), float(pescoco[2]))   # Etapa 1: 1.º ponto válido depois de Iniciar
                    mensagem_traj = mensagem_trajetoria(pescoco, ponto_a, orq.fase_atual, orq.distancia_alvo_m)
                    mensagens.append(mensagem_traj)
                    orq.lista_trajetoria.append({"t": time.time(), "x": mensagem_traj["x_m"], "z": mensagem_traj["z_m"],
                                                 "dz": float(pescoco[2]) - ponto_a[1], "fase": mensagem_traj["fase"]})
            else:
                ultimo_t = {"lidar": None, "zed": None}
                #Ponto A, sai none porque kp não tem um pescoço finito 
                ponto_a = None

            for mensagem in mensagens:
                await ligacoes.difundir(mensagem)

        # max(): se um ciclo demorou demais, não faz rajadas para recuperar o atraso
        proximo = max(proximo + periodo, time.monotonic())
        await asyncio.sleep(max(0.0, proximo - time.monotonic()))


# --------------------------------------------------------------------------
# Comandos página -> motor
# --------------------------------------------------------------------------
async def tratar_comando(app, mensagem):
    orq = app.state.orq
    ligacoes = app.state.ligacoes
    tipo = mensagem.get("tipo")

    if tipo == "iniciar":
        mudou = orq.iniciar()
    elif tipo == "terminar":
        mudou = orq.terminar()
    elif tipo == "guardar_resultado":
        mudou = orq.guardar_resultado()
    elif tipo == "novo_utilizador":
        mudou = orq.novo_utilizador()
    elif tipo == "distancia_alvo":
        aceite = orq.definir_distancia_alvo(mensagem.get("distancia_alvo_m"))
        print(f"distancia_alvo -> {orq.distancia_alvo_m} m ({'aceite' if aceite else 'rejeitada'})")
        return
    elif tipo in COMANDOS_IGNORADOS:
        print(f"Comando '{tipo}' ignorado (não implementado)")
        return
    else:
        print(f"Comando desconhecido: {mensagem!r}")
        return

    if not mudou:
        print(f"Comando '{tipo}' rejeitado no estado '{orq.estado}'")
        return

    await ligacoes.difundir(orq.mensagem_estado())
    if tipo == "terminar":
        await ligacoes.difundir({"tipo": "resultado_final", **orq.resultado_final})


# --------------------------------------------------------------------------
# Aplicação
# --------------------------------------------------------------------------
@asynccontextmanager
async def ciclo_de_vida(app):
    zed = ZedSub(esperar_camara=True)                 # pode levantar ConnectionError
    try:
        lidar = LidarSub()         # pode levantar serial.SerialException
    except Exception:
        zed.fechar()
        raise

    app.state.orq = Orquestrador(lidar, zed)
    app.state.ligacoes = Ligacoes()
    tarefa = asyncio.create_task(emissor(app))
    try:
        yield
    finally:
        tarefa.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tarefa
        lidar.fechar()
        zed.fechar()


app = FastAPI(lifespan=ciclo_de_vida)


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket.accept()
    ligacoes = websocket.app.state.ligacoes
    ligacoes.ativas.add(websocket)
    try:
        # contrato: `estado` é enviado sempre que uma página se liga
        await websocket.send_json(websocket.app.state.orq.mensagem_estado())
        # o ciclo mantém a função (e por isso a ligação) viva a ouvir comandos
        while True:
            try:
                mensagem = await websocket.receive_json()
            except ValueError:     # JSON inválido: ignora e continua
                continue
            if isinstance(mensagem, dict):
                await tratar_comando(websocket.app, mensagem)
    except WebSocketDisconnect:
        pass
    finally:
        ligacoes.ativas.discard(websocket)