import threading
import time
import serial 

# porta = '/dev/ttyUSB0'
# baud_rate = 115200

# print(f"A ligar ao sensor na porta {porta} a {baud_rate} bps..")

class MotorDados:
    TIMEOUT_SEM_PACOTE = 1.0 #sem nenhum pacote valido durante este tempo -> fecha e reabre a porta
    T_MAX_SEM_DADOS_S = 1.0 #sem pacote válido durante mais do que isto, o sensor conta como desligado
    def __init__(self, porta = '/dev/ttyUSB0', baud_rate = 115200):
        print(f"A ligar ao sensor na porta {porta} a {baud_rate} bps..")
        self.porta = porta
        self.baud_rate = baud_rate
        self.ser = serial.Serial(porta,baud_rate,timeout=0.1)
        self.distancia = 0
        self.forca = 0
        self.temperatura = 0
        self.ultima_leitura = None #instante (time.monotonic) do último pacote com checksum válido
        self.running = True
        self.t_ultimo_pacote = time.monotonic() #instante do último pacote com checksum válido

        #Tarefa de fundo para nao travar a GUI
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()

    def _read_loop(self):
        print("ligação estabelecida! À procura do movimento...")

        buffer_dados = b'' #b'' para guardar bytes puros (HEX)

        while self.running:
            if not self.ser.is_open: #porta fechada (a reabertura anterior falhou, ex.: cabo ainda fora): tenta outra vez antes de ler
                buffer_dados = self._reabrir_porta()
                continue
            try:
                if self.ser.in_waiting > 0:
                    buffer_dados += self.ser.read(self.ser.in_waiting) #preencher o buffer no canal do serial
                #só tentamos agora se tivermos apenas 9 bytes
                #caso não tiver os 9 bytes passa ao seguinte ignorando qualquer buffer que tenha menos 
                while len(buffer_dados) >= 9:
                    #começou agora a processar os dados no raspberry pi

                    #procurar onde está o cabeçalho
                    inicio = buffer_dados.find(b'\x59\x59')

                    #se nao encontrarmos, ou se o pacote estiver cortado no fim, esperar por mais dados
                    if inicio == -1 or len(buffer_dados) < inicio + 9:
                        break
                    #Recortamos o pacote perfeito de 9 bytes
                    pacote = buffer_dados[inicio:inicio+9]

                    #Limpar o buffer (limpar o anterior para recolher novo)
                    buffer_dados = buffer_dados[inicio+9:]

                    #validar o checksum
                    soma = sum(pacote[0:8]) & 0xFF
                    if soma == pacote[8]:
                        #-------------------------------
                        # A Logica da extracao 
                        #-------------------------------
                        self.distancia = pacote[2] + (256 * pacote[3])
                        self.forca = pacote[4] + (256 * pacote[5])
                        self.temperatura = (pacote[6] + (256 * pacote[7]))/8 - 256 #Temp = temp/8 - 256; onde temp é composto do que está dentro do valor total da palavra de 16bits 
                        self.ultima_leitura = time.monotonic()
                        self.t_ultimo_pacote = time.monotonic()
                #Watchdog: quando a porta abrir mas não chegam pacotes válidos
                if time.monotonic() - self.t_ultimo_pacote > self.TIMEOUT_SEM_PACOTE:
                    buffer_dados = self._reabrir_porta()
            except (serial.SerialException, OSError) as e:
                print(f"Erro ao abrir porta série: {e}")
                buffer_dados = self._reabrir_porta()
            time.sleep(0.01) #Pequena pausa antes de voltar ao serial, isto evita maior uso da CPU em ciclos vazios

    def _reabrir_porta(self):
        print("Sem pacotes válidos, a reabrir a porta série do LiDAR..")
        try:
            self.ser.close()
        except Exception:
            pass
        time.sleep(0.5)
        try:
            self.ser = serial.Serial(self.porta, self.baud_rate, timeout=0.1)
            self.ser.reset_input_buffer()
        except serial.SerialException as e:
            print(f"Falha ao reabrir a porta: {e}")
        self.t_ultimo_pacote = time.monotonic() #dá mais TIMEOUT_SEM_PACOTE antes da próxima tentativa
        return b'' #o buffer _dados antigo é descartado

    def get_distancia(self):
        return self.distancia
    def get_forca(self):
        return self.forca
    def get_temperatura(self):
        return self.temperatura
    def esta_ligado(self):
        if self.ultima_leitura is None:
            return False
        return time.monotonic() - self.ultima_leitura < self.T_MAX_SEM_DADOS_S

    def fechar(self):
        #1. Pôr a flag do ciclo a falso
        self.running = False
        #2. esperar pela thread, com timeout
        self.thread.join(timeout=1)
        #3. fechar a porta série
        self.ser.close()