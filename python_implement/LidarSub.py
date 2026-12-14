import tkinter as tk
import time
import csv
import os
import threading
from TF02_pro import MotorDados

class LidarSub:
    # def __init__(self, root, frame_pai):
    LIMIAR_PERCURSO_M = 0.10 #deslocamento mínimo (m) para contar como movimento; abaixo disto é ruído do sensor
    N_TAXA = 30 #nº de amostras usadas para estimar a taxa de aquisição

    def __init__(self):
        # self.root = root
        self.lock = threading.Lock()
        self.running = True

        # sensor
        self.sensor = MotorDados()
        
        self.t0 = None
        self.lista_temp = [] #Lista de dicionários, aqui onde começa o refactor
        self.a_gravar = False #flag que vai determinar o estado de gravação, para memória
        
        self.distancia_percorrida = 0.0 #soma dos deslocamentos acima do limiar, em m
        self.y_ref = None #última distância contada; referência para o limiar

        # **Tarefa de fundo** para não bloquear o input() da thread principal
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()
        
    def _read_loop(self):
        #Thread de fundo: Esta será a que recolhe e calcula os valores
        while self.running:
            if self.a_gravar:

                dist = self.sensor.get_distancia()/100 #Recolher a distância e passar para o metro
                agora = time.time()

                with self.lock:

                    #Calcular a velocidade pela função, depois guardar na lista
                    vel = self._calcular_vel(agora, dist)

                    #Calcular a aceleração pela função, depois guardar na lista
                    acel = self._calcular_acel(agora, vel)

                    if self.a_gravar: #semelhante ao zedSub, força o programa a gravar exclusivamente quando a flag for verdadeiro
                        # self.lista_temp.append({"y":dist, "t":agora, "v":vel, "a":acel}) #Lista de dicionarios, cada chave y,t,v,a irá guardar um valor respectivo ao que foi calculado no ciclo atual
                        
                        #Distância percorrida: só soma quando o deslocamento desde y_ref passa o limiar
                        if self.y_ref is None:
                            self.y_ref = dist
                        elif abs(dist - self.y_ref) >= self.LIMIAR_PERCURSO_M:
                            self.distancia_percorrida += abs(dist - self.y_ref)
                            self.y_ref = dist
                        self.lista_temp.append({"y":dist, "t":agora, "v":vel, "a":acel, "d":self.distancia_percorrida})

                        # print("Valores LiDAR:"f"{dist:.2f} {vel:.2f} {acel:.2f}")#Devolve o (status e valor da distancia em cru)
            time.sleep(0.01)

    def _calcular_vel(self, timestamp, valor): #Os Objetos tempo e dist, passam a locais?
        janela = 0.5
        for i in range(len(self.lista_temp) - 1, -1, -1):
            idade = timestamp - self.lista_temp[i]["t"]
            if idade > janela:
                break
        else:
            return 0
        
        ref_index= i + 1
        if ref_index >= len(self.lista_temp):
            return 0

        # guadar o ponto referência, antes de indice ser "velho"
        # ponto_referencia = i + 1 # ERRADO: É o índice do dicionário não a posição em si, para depois calcular os dados.
        ponto_referencia = self.lista_temp[ref_index] #+1 Para somar à posição no momento em que o índice pára

        # calcular o delta_valor (distancia) e o delta_t entre o *agora* e *ponto_referencia*, e devolver delta_valor/delta_t
        delta_valor = valor - ponto_referencia["y"]
        delta_tempo = timestamp - ponto_referencia["t"]

        if delta_tempo <= 0:
            return 0

        return delta_valor/delta_tempo

    # -------x---------        
    def _calcular_acel(self, timestamp, velocidade):
        # criar outra vez um espaço na janela
        janela = 0.5
        for i in range(len(self.lista_temp) -1, -1, -1):
            idade = timestamp - self.lista_temp[i]["t"]
            if idade > janela:
                break
        else:
            return 0

        ref_index= i + 1
        if ref_index >= len(self.lista_temp):
            return 0

        # guadar o ponto referência, antes de indice ser "velho"
        # ponto_referencia = i + 1 # ERRADO: É o índice do dicionário não a posição em si, para depois calcular os dados.
        ponto_referencia = self.lista_temp[ref_index] #+1 Para somar à posição no momento em que o índice pára

        # calcular o delta_valor (distancia) e o delta_t entre o *agora* e *ponto_referencia*, e devolver delta_valor/delta_t
        delta_velocidade = velocidade - ponto_referencia["v"]
        delta_tempo = timestamp - ponto_referencia["t"]
        if delta_tempo <= 0:
            return 0

        return delta_velocidade/delta_tempo

    def _guardar_csv_tentativa(self, caminho="tentativa_lidar.csv"):
        with self.lock:
            # tempos = [i["t"] - self.lista_temp[0]["t"] for i in self.lista_temp]
            tempos = [i["t"] - self.t0 for i in self.lista_temp]

            with open(caminho, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["timestamp", "distancia", "velocidade", "aceleracao"])
                for i, leitura in enumerate(self.lista_temp):
                    writer.writerow([f"{tempos[i]:.3f}", f"{leitura["y"]:.2f}",f"{leitura["v"]:.2f}",f"{leitura["a"]:.2f}"])
            #Limpar a lista
            self.lista_temp.clear()
    
    #Funções que vão dar ao servidor, igual ao zedSub, não esquecer que aqui é do LidarSub
    def iniciar_gravacao(self):
        with self.lock:
            self.distancia_percorrida = 0.0
            self.y_ref = None
            self.lista_temp.clear()
            self.t0 = time.time()
        self.a_gravar = True

    def parar_gravacao(self):
        self.a_gravar = False

    def guardar_csv(self, caminho="tentativa_lidar.csv"):
        self._guardar_csv_tentativa(caminho)

    def get_ultima_amostra(self):
        with self.lock:
            if not self.lista_temp:
                return None
            u = self.lista_temp[-1]
            #Taxa de aquisição: (N-1) intervalos a dividir pelo tempo que as últimas N amostras demoraram
            taxa_hz = None
            if len(self.lista_temp) >= self.N_TAXA:
                p = self.lista_temp[-self.N_TAXA]
                if u["t"] > p["t"]:
                    taxa_hz = (self.N_TAXA - 1) / (u["t"] - p["t"])
            return {"t_s": u["t"] - self.t0, "distancia_m": u["y"],
                    "velocidade": u["v"], "aceleracao": u["a"],
                    "distancia_percorrida_m": u["d"], "taxa_hz": taxa_hz}

    def get_amostras(self):
        with self.lock:
            return list(self.lista_temp) 

    def esta_ligado(self):
        return self.sensor.esta_ligado()    

    def alternar_gravacao(self):
        if not self.a_gravar:
            #Ramo de começar a gravar!!
            self.iniciar_gravacao()    
        else: 
            #Ramo de parar de gravar
            self.parar_gravacao()
            print("Thread de gravação Lidar Parado, a iniciar gravação para ficheiro")
            #Futuramente ver aqui do guardar CSV semelhante ao do GravadorZed
            self._guardar_csv_tentativa()
    
    def fechar(self):
        #fechar o motor de dados
        self.running = False
        self.thread.join(timeout=1)
        self.sensor.fechar()


# if __name__ == "__main__":
#     root = tk.Tk()
#     root.geometry("400x300")
#     frame_teste = tk.Frame(root)
#     frame_teste.pack(fill=tk.BOTH, expand=True)
#     app = LidarSub(root, frame_teste)

#     root.after(2000, app.alternar_gravacao)  # começar a gravar aos 2s
#     root.after(12000, app.alternar_gravacao)  # parar de gravar aos 6s

#     root.mainloop()