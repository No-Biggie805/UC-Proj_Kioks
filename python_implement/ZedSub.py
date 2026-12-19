"""
Bloco A — Teste de abertura da câmara ZED 2i

Objetivo único deste script: confirmar que conseguimos abrir a câmara
com os parâmetros escolhidos, e fechar de forma limpa. Não faz grab(),
não lê profundidade ainda — isso é o Bloco B.

Corre isto DENTRO do Distrobox Ubuntu 26.04 (onde confirmaste o
`import pyzed.sl` com sucesso, SDK 5.4.1), com as mesmas variáveis de
ambiente que usaste para o ZED_Explorer, caso o SDK precise de abrir
qualquer contexto gráfico internamente:

    QT_QPA_PLATFORM=xcb __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia python3 Zed-cli.py
"""
import threading
import time
import math
import csv
import pyzed.sl as sl
import numpy as np

"""
ALTERAÇÕES DO BLOCO C -- A partir do bloco C o código irá tomar um rumo diferente. Aqui irá ser aplicado o uso de
classes que torna o nosso cli OOP. 
Para tal temos isto então estruturado da seguinte forma: 
    -__init__: isto será onde tudo se inicializa.
    -_read_loop: aqui será configurado o loop do grab, também onde grava os dados
    -_guardar_csv_tentativa: guardar as tentativas no ficheiro CSV
    -alternar_gravacao: toggle ON-OFF do programa a partir do ENTER
    -fechar: função para exit do programa
"""
class ZedSub:
    OFFSET_ZED_M = 0.028 #Constante da classe em metros
    T_MAX_SEM_DADOS_S = 1.0 #sem grab() com sucesso durante mais do que isto, a câmara conta como desligada
    LIMITE_SALTO_M = 1.5
    TOLERANCIA_M = 0.5
    N_CONFIRMACAO = 15
    TIMEOUT_REABRIR_S = 3.0 #sem grab() com sucesso durante mais do que isto -> fecha e reabre a câmara
    N_TENTATIVAS_ABRIR = 3 #tentativas de open() no arranque antes de desistir
    REABERTURAS_ANTES_DE_REBOOT = 2 #na reabertura seguida com este número (sem grab() com sucesso pelo meio) faz sl.Camera.reboot(0), uma só vez por episódio
    T_ESPERA_REBOOT_S = 8.0 #tempo para a câmara voltar a enumerar depois do reboot (valor provisório, medir)
    
    def __init__(self, camera_resolution=sl.RESOLUTION.HD720, fps=60, esperar_camara=False):
        self.zed = sl.Camera() 
        self.lock = threading.Lock()
        self.rejeitadas_seguidas = 0
        self.ultima_rejeitada = None

        # 2. Configurar parâmetros de abertura
        self.init_params = sl.InitParameters()
        self.init_params.camera_resolution = sl.RESOLUTION.HD720   # confirmaste 720@60fps no ZED_Explorer
        self.init_params.camera_fps = 60
        self.init_params.coordinate_units = sl.UNIT.METER     # para bater certo com o TF02_pro.py (agora guarda em m)
        self.init_params.depth_mode = sl.DEPTH_MODE.NEURAL_LIGHT     # modo mais leve/rápido; NEURAL fica como opção futura se precisares de mais precisão

        # 3. Abrir a câmara e validar
        # Nota: a comparação correta é ">" e não "!=" — no enum ERROR_CODE,
        # valores abaixo de SUCCESS são warnings toleráveis, não falhas.
        # É o padrão usado nos exemplos oficiais da Stereolabs.

        #A câmara às vezes falha à 1.ª tentativa (reconectar o USB resolve): tenta N_TENTATIVAS_ABRIR vezes antes de desistir
        for tentativa in range(self.N_TENTATIVAS_ABRIR):
            self.status = self.zed.open(self.init_params)

            #Ativar a camera se o status der sucesso! Nota que este é quando tenta conectar aciona numero de tentativas
            if self.status <= sl.ERROR_CODE.SUCCESS:
                break
            print(f"ZED open() tentativa {tentativa + 1}/{self.N_TENTATIVAS_ABRIR}: {self.status!r}")
            self.zed.close()
            time.sleep(2)
        
        if self.status > sl.ERROR_CODE.SUCCESS:
            self.zed.close()
            if not esperar_camara:
                raise ConnectionError(f"Erro ao abrir a câmara: {repr(self.status)}") # Este erro vai parecer um erro de prompt, mas é mesmo de conecção
            print(f"ZED não abriu ({self.status!r}); o servidor arranca na mesma e a _read_loop vai tentar reabrir") # Este erro vai parecer um erro de prompt, mas é mesmo de conecção
        
        #Ativar a camera se o status deu sucesso
        if self.status <= sl.ERROR_CODE.SUCCESS:
            try:
                self._ativar_tracking()
            except ConnectionError as e: 
                if not esperar_camara: #Se acabou as tentativas acabarem ou mesmo depois de ter sucedido, deixou novamente.
                    raise
                print(f"Erro ao abrir a câmara: {e}")

        self.running = True
        self.a_gravar = False
        self.lista_temp = []
        self.t0 = None #inicializar t0 em cima pois o alinhamento é composto por várias partes do programa.
        self.ultimo_frame = None
        self.ultimo_frame_depth = None
        self.numero_tentativa = 1
        self.usar_body_tracking = True #Atualmente placeholder, não esquecer de mudar futuramente o estado para o do parâmetro da função
        self.ultimo_kp = None
        self.ultimo_grab_ok = None #instante (time.monotonic) do último grab() com sucesso
        self.t_ultimo_sucesso = time.monotonic() #instante do último grab() com sucesso (ou da última tentativa de reabrir); só para o watchdog
        self.reaberturas_seguidas = 0 
        self.lista_kp = [] #série dos tornozelos durante a gravação, para contar os passos no servidor.py
        self.ultima_qualidade = None #{"validos": nº de keypoints finitos (de 18), "confianca": 0-100 do SDK}, None sem corpo
        self.id_corpo_alvo = None #id do corpo seguido durante a gravação; fixado na 1.ª frame com corpos depois do iniciar
        self.distancia_referencia_m = None #distância do LiDAR no iniciar (m); None fora da gravação

        # Tarefa de fundo para não bloquear o input() da thread principal
        self.thread = threading.Thread(target=self._read_loop, daemon=True)
        self.thread.start()
    
    def _ativar_tracking(self): 
        #Câmara já aberta: liga positional tracking e body tracking (levanta ConnectionError se falhar, como antes)

        #Primeira abordagem será direta a correr, depois no passo 3.2 isto pode mudar, ou isso será só na ativação
        #1º: positional tracking
        tracking_parameters = sl.PositionalTrackingParameters()
        t_antes_pt = time.perf_counter()
        positional_status = self.zed.enable_positional_tracking(tracking_parameters)
        t_depois_pt = time.perf_counter()
        pt_ms = (t_depois_pt - t_antes_pt)

        if positional_status > sl.ERROR_CODE.SUCCESS:
            #Isto se aplica nestes 3 casos, mas assim basicamente agora o servidor.py recebe o erro
            self.zed.close()
            raise ConnectionError(f"Erro ao abrir parâmetros da posição: {positional_status}")

        #2º: Body tracking
        body_params = sl.BodyTrackingParameters()
        #exemplo ->body params: tem a classe BODY_TRACKING_MODEL e membro HUMAN_BODY_FAST
        body_params.detection_model = sl.BODY_TRACKING_MODEL.HUMAN_BODY_ACCURATE
        body_params.body_format = sl.BODY_FORMAT.BODY_18
        #Atribuir estado apesar de já ser atribuida, para ficar igual aos outros.
        body_params.enable_tracking = True

        t_antes_bt = time.perf_counter()
        body_enable_status = self.zed.enable_body_tracking(body_params)
        t_depois_bt = time.perf_counter()
        bt_ms = (t_depois_bt - t_antes_bt)

        if body_enable_status > sl.ERROR_CODE.SUCCESS:
            self.zed.close()
            raise ConnectionError(f"Erro ao abrir body params: {body_enable_status}")
        
        print(f"Tempo de inicio - positional tracking: {pt_ms} | body tracking: {bt_ms}")
        print("Câmara ZED aberta com sucesso!")
        print(f"Versão do SDK: {self.zed.get_sdk_version()}")

        info = self.zed.get_camera_information()
        print(f"Resolução configurada: {info.camera_configuration.resolution.width}x{info.camera_configuration.resolution.height}")
        print(f"FPS configurado: {info.camera_configuration.fps}")

    def _read_loop(self):
        # Definir os paremetros que vao ler a profundidade e a imagem
        depth = sl.Mat()
        image = sl.Mat()
        image_depth = sl.Mat()
        runtime_parameters = sl.RuntimeParameters()
        
        #Ativar body tracking 
        bodies = sl.Bodies()
        body_runtime_parameters = sl.BodyTrackingRuntimeParameters()

        #Pré 3.2 — Verificar se grab e retrieve estão ok
        lista_duracoes = []
        grab_ms = None
        retrieve_ms = None
        N=10
        qualidade_copia = None

        ultimo_status_grab = sl.ERROR_CODE.SUCCESS #avisa quando o grab() muda de estado

        while self.running:
            t_antes_grab = time.perf_counter()
            grab_status = self.zed.grab(runtime_parameters)
            t_depois_grab = time.perf_counter()
            grab_ms = (t_depois_grab - t_antes_grab) * 1000

            if grab_status != ultimo_status_grab: #diagnóstico: só imprime quando o estado do grab muda
                print(f"ZED grab(): {ultimo_status_grab!r} -> {grab_status!r}")
                ultimo_status_grab = grab_status

            if (grab_status == sl.ERROR_CODE.SUCCESS):
                # Agora para buscar a imagem, parecido com o depth
                self.zed.retrieve_image(image, sl.VIEW.LEFT)
                self.ultimo_grab_ok = time.monotonic()
                self.t_ultimo_sucesso = time.monotonic()
                self.reaberturas_seguidas = 0
                frame = image.get_data()
                #incializar a cópia do frame fora do with lock. Mais rápido do que se for dentro.
                frame_copia = frame.copy()
            
                #Integrar o mesmo para imagem de profundidade
                self.zed.retrieve_image(image_depth, sl.VIEW.DEPTH)
                frame_depth = image_depth.get_data() 
                frame_copia_depth = frame_depth.copy()
                
                #Para o body tracking (TEMPORARIO, DEPOIS VAI DEPENDER NUMA FLAG PARA O 3.2)
                kp_copia = None #cópia é criado localmente antes de tudo
                qualidade_copia = None
                
                if self.usar_body_tracking:
                    t_antes_retrive = time.perf_counter()
                    grab_body_status = self.zed.retrieve_bodies(bodies, body_runtime_parameters)
                    t_depois_retrieve = time.perf_counter()
                    retrieve_ms = (t_depois_retrieve - t_antes_retrive)*1000
                    
                    #Só pode ser cópia do keypoint se n_corpos > 0:
                    #Body status ou bodies, não sei se isto ainda fica aqui.. mas é util para debug
                    if grab_body_status == sl.ERROR_CODE.SUCCESS:
                        n_corpos = len(bodies.body_list)
                        #Vou então a condição, para prosseguir..
                        #Agora temos corpo escolhido. Não 2, não 3. Escolhido!
                        corpo_escolhido = self._escolher_corpo(bodies.body_list) if n_corpos > 0 else None
                        if corpo_escolhido is not None:
                            kp = corpo_escolhido.keypoint
                            n_validos = np.isfinite(kp).all(axis=1).sum()
                            
                            #Fazer a cópia, aqui! Faz a cópia do keypoint do corpo escolhido
                            kp_copia = kp.copy() #kp tem essa informação: keypoint do corpo escolhido
                            qualidade_copia = {"validos": int(n_validos), "confianca": float(corpo_escolhido.confidence)}
                    else:
                        print("Erro em retrieve bodies")
                #Append fora do if flag, quando os tempos do grab e retrieve ambos estão fora.
                #Cada elemento será um dicionário (Lista de dicionários)
                if len(lista_duracoes) < N:
                    lista_duracoes.append({"tg": grab_ms, "tr": retrieve_ms})
                    if len(lista_duracoes) == N:
                        print(f"Valores da lista: {lista_duracoes}")
                
                #criando um self.lock novo para não congelar com os if/elses todos.
                #Lock vai fazer atribuir a cópia do frame RGB e de depth de uma vez só, para virem do mesmo **grab**. Se fossem separados uma thread veria frame novo e outro o antigo.
                with self.lock: 
                    self.ultimo_frame = frame_copia
                    self.ultimo_frame_depth = frame_copia_depth
                    #Agora passar a cópia dos keypoints, mais barato até que passar frames!! 
                    self.ultimo_kp = kp_copia
                    #Este para a qualidade do tracking
                    self.ultima_qualidade = qualidade_copia
                    #Série dos tornozelos (z, em m) durante a gravação, para contar os passos 
                    if self.a_gravar and kp_copia is not None:
                        td = kp_copia[sl.BODY_18_PARTS.RIGHT_ANKLE.value]
                        te = kp_copia[sl.BODY_18_PARTS.LEFT_ANKLE.value]
                        ok_d = np.isfinite(td).all()
                        ok_e = np.isfinite(te).all()
                        tn = kp_copia[sl.BODY_18_PARTS.NECK.value]
                        ok_n = np.isfinite(tn).all()

                        self.lista_kp.append({"t":time.time(),
                                              "zd": float(td[2]) if np.isfinite(td).all() else None,
                                              "ze": float(te[2]) if np.isfinite(te).all() else None,
                                              "pd": [float(c) for c in td] if ok_d else None,
                                              "pe": [float(c) for c in te] if ok_e else None,
                                              "pn": [float(c) for c in tn] if ok_n else None})
                    elif self.a_gravar:
                        #Quando corpo sai da zona do body tracking, 'grab_status' continua 'SUCCESS', mas kp_copia ficou none. Esvazia-se todos kps da lista, como invalidação do teste (body tracking é fulcral para os resultados dos testes)
                        self.lista_kp.append({"t":time.time(), "zd": None, "ze": None, "pd": None, "pe": None, "pn": None})
                        #TEMPORARIO: pode vir a ficar comentado. Até ver maneira de conseguir um tracking mais accurate e quando existir mecanismo de seguir o utilizador. Isso pode incluir os parâmetros da página tbm.
            else:
                #Quando falha o grab, pode ser derivado a perder a conexão da câmera. Para isso vai se aguardar até voltar a estabelecer a conexão
                if time.monotonic() - self.t_ultimo_sucesso > self.TIMEOUT_REABRIR_S:
                    try:
                        self._reabrir_camara()
                    except Exception as e:
                        print(f"Abrir a camera falhou: {e}")
                        self.t_ultimo_sucesso = time.monotonic()

                #quando grab falha (ex: câmera desliga), isto evita o ciclo de rodar em pausa:
                time.sleep(0.01)
                
                
            if self.a_gravar: #Se for verdadeiro
                # 1 -> grab() -> se sucesso
                # 2 - grab, busca valores para guardar no mapa e assim..
                # grab_status = self.zed.grab(runtime_parameters)
                aceitar = False
                if (grab_status == sl.ERROR_CODE.SUCCESS): #Se devolver código de sucesso..
                    # 2.1 - buscar medida de profundidade
                    timestamp = time.time() #Ordem de inicializacao assim que estiver a recolher a profundidade
                    self.zed.retrieve_measure(depth, sl.MEASURE.DEPTH) # Retrieve depth Mat. Depth is aligned on the left image
                    # 2.2 - calcular x e y da profundidade
                    x = round(depth.get_width()/2)
                    y = round(depth.get_height()/2)
                    # 3 - print a "cru" dos valores
                    # print(depth.get_value(x,y)) #Devolve o (status (eg:SUCCESS), valor da profundidade aka:distancia)
                    # TOMAR NOTA QUE O VALOR PODE DEVOLVER <nan> ou <inf> dependendo da superficie em que a camera esteje a apontar..
                    get_status, valor = depth.get_value(x,y) #valores descompactados
                    # Se get_status não suceder
                    # print(repr(get_status), end='\r')
                    if get_status > sl.ERROR_CODE.SUCCESS:
                        print(f"Leitura inválida no pixel central: {repr(get_status)}")
                        # pass
                    # Se valor for nan ou inf
                    # Se valor for um numero normal, mas irrelevante para T-Test [PROFUNDIDADE_MIN, PROFUNDIDADE_MAX]
                    elif math.isnan(valor) or math.isinf(valor) or valor < 0 or valor > 10:
                        print(f"Valor é infinito ou nulo, ou fora de range válido para T-Test")
                        # pass
                    # Se valor for válido e normal..
                    else:  
                        #Adicionar offset ao valor puro da distancia de camera
                        valor = valor + self.OFFSET_ZED_M
                        
                        #Iniciar o filtro que rejeta saltos grandes
                        if self.lista_temp and abs(valor - self.lista_temp[-1]["y"]) > self.LIMITE_SALTO_M: #Condição rejeitada
                            if self.ultima_rejeitada is not None and abs(valor - self.ultima_rejeitada) <= self.TOLERANCIA_M:
                                self.rejeitadas_seguidas += 1 #sequência continua k -> k + 1 (em que inclui k e valores que vêm anteriormente)
                            else:
                                self.rejeitadas_seguidas = 1 
                            self.ultima_rejeitada = valor 
                            if self.rejeitadas_seguidas >= self.N_CONFIRMACAO:
                                aceitar = True
                            else:
                                print(f"Salto rejeitado: valor={valor:.2f} m (rejeitadas seguidas: {self.rejeitadas_seguidas})")
                        else:
                            aceitar = True
                        # print("rejeitas: ", self.rejeitadas_seguidas)
                        if aceitar == True:
                            self.rejeitadas_seguidas = 0 #repor nos dois ramos de aceitar
                            self.ultima_rejeitada = None

                            # #Adicionar offset ao valor puro da distancia de camera
                            # valor = valor + self.OFFSET_ZED_M

                            #O lock vai obrigar que uma thread chegue ao lock, enquanto que outra estiver já dentro de um.
                            with self.lock: #Travar o processo do append durante um bocado
                                if self.a_gravar:
                                    # 3 - print a "cru" dos valores se for um caso normal
                                    velocidade = self._calcular_vel(timestamp,valor)
                                    aceleracao = self._calcular_acel(timestamp, velocidade)
                                    self.lista_temp.append({"t":timestamp, "y":valor, "v":velocidade, "a":aceleracao})
                                    # print(f"{self.a_gravar} {get_status!r} {valor:.2f} {velocidade:.2f} {aceleracao:.2f}")#Devolve o (status e valor da distancia em cru)
                # else:
                #     print(f"Erro no grab(): {repr(grab_status)}")

    def _guardar_csv_tentativa(self, caminho="tentativa_zed.csv"):
        # tentativa = self.lista_temp
        with self.lock:
            # Abrir o ficheiro ainda fora do loop, duhh
            tempos = [i["t"] - self.t0 for i in self.lista_temp] #para copiar todos os valores da lista
            # Resolver typeError e segfault, e porquê?
            # i["t"]: Por ser uma lista de dicionario, não um dicionário de **listas**
            # in self.lista_tempos sem ["t"], porque itera o i no dicionario
            # self.lista_temp[0]["t"], porque a lista não tem chaves e tava a aceder numa chave

            with open(caminho, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["timestamp", "distancia", "velocidade", "aceleracao"]) 
                for i, leitura in enumerate(self.lista_temp):
                    # tempos = [tempos[i] - self.lista_temp[0]["t"]]
                    writer.writerow([f"{tempos[i]:.3f}", f"{leitura["y"]:.2f}", f"{leitura["v"]:.2f}", f"{leitura["a"]:.2f}"])
            # Limpar a lista
            self.lista_temp.clear()
            # self.numero_tentativa += 1
        pass

    #Estas três funções também são necessárias pois o claude no servidor.py declarou o método para as chamar, se não tiver dá erro.
    def iniciar_gravacao(self, distancia_lidar_m=None):
        #why no init e aqui também? Por causa da gravação resetar?
        self.rejeitadas_seguidas = 0
        self.ultima_rejeitada = None

        with self.lock:
            self.lista_temp.clear()
            self.t0 = time.time()
            self.lista_kp.clear()
            self.id_corpo_alvo = None
            self.distancia_referencia_m = distancia_lidar_m
        self.a_gravar = True

    def parar_gravacao(self):
        self.a_gravar = False
        self.id_corpo_alvo = None
        self.distancia_referencia_m = None

    def guardar_csv(self, caminho="tentativa_zed.csv"):
        self._guardar_csv_tentativa(caminho)

    #Emitir as amostras para o WS, função a correr em tempo real.
    def get_ultima_amostra(self):
        with self.lock:
            if not self.lista_temp:
                return None
            u = self.lista_temp[-1]
            return {"t_s": u["t"] - self.t0, "distancia_m": u["y"],
                    "velocidade": u["v"], "aceleracao": u["a"]}

    #Para guardar as amostras que estão dentro da memória
    def get_amostras(self):
        with self.lock:
            return list(self.lista_temp)
    
    def get_amostras_kp(self):
        with self.lock:
            return list(self.lista_kp)
    
    def alternar_gravacao(self):
        """Chamado pela thread principal a cada Enter. Faz o toggle."""
        if not self.a_gravar: #condição que aciona quando programa não corre
            self.iniciar_gravacao()
        else: #condição que aciona quando o programa estiver a correr
            # Neste momento o programa vai parar de correr
            self.parar_gravacao()
            print("Thread de gravação Zed Parado, a iniciar gravação para ficheiro")
            # chamar o _guardar_csv_tentativa? eu acho que sim pois gravação para e passa a escrita
            self._guardar_csv_tentativa()

    def fechar(self):
        self.running = False
        # Fazer o join, espera 1s para a thread fechar
        self.thread.join(timeout=1)
        # ainda falta ajustar o guardar para quando sai do programa
        #sair do body tracking:
        if self.usar_body_tracking == True:
            t_antes_pt = time.perf_counter()
            self.zed.disable_body_tracking()
            t_depois_pt = time.perf_counter()
            pt_ms = (t_depois_pt - t_antes_pt)

            t_antes_bt = time.perf_counter()
            self.zed.disable_positional_tracking()
            t_depois_bt = time.perf_counter()
            bt_ms = (t_depois_bt - t_antes_bt)
            
            print(f"Tempo de fecho - positional tracking: {pt_ms} | body tracking: {bt_ms}")
        
        self.zed.close()
        # 4. Fechar de forma limpa
        print("Câmara fechada com segurança.")
        pass
    
    #Para quando a câmera foi desconectada
    def _reabrir_camara(self):
        #Chamado pela própria _read_loop (a mesma thread que faz grab()), por isso o SDK nunca é chamado por duas threads ao mesmo tempo
        self.reaberturas_seguidas += 1 #(passo 4)
        print("ZED sem grab() com sucesso, a reabrir a câmara..")
        try:
            self.zed.disable_body_tracking()
            self.zed.disable_positional_tracking()
        except Exception as e:
            print(f"Erro ao desligar o tracking (ignorado): {e}")
        self.zed.close()
        if self.reaberturas_seguidas == self.REABERTURAS_ANTES_DE_REBOOT: #(passo 4)
            self._reiniciar_camara() #(passo 4)
        time.sleep(0.5)
        if self.running:
            status = self.zed.open(self.init_params)
            if status > sl.ERROR_CODE.SUCCESS:
                print(f"Falha ao reabrir a câmara: {status!r}")
                self.zed.close()
            else:
                try:
                    self._ativar_tracking()
                except ConnectionError as e: #o _ativar_tracking já fez zed.close() antes de levantar
                    print(f"Falha ao reativar o tracking: {e}")
        self.t_ultimo_sucesso = time.monotonic() #dá mais TIMEOUT_REABRIR_S antes da próxima tentativa
    
    #Para situações quando o SDK perder a câmera.. Como quando se encontra do nada o erro: CAMERA STREAM FAILED TO START
    def _reiniciar_camara(self):
        #Reinicia o firmware da ZED pelo SDK (testado à mão: devolve SUCCESS). A câmara cai do bus e volta com outro número de dispositivo USB.
        print(f"sl.Camera.reboot(0): {sl.Camera.reboot(0)!r}")
        time.sleep(self.T_ESPERA_REBOOT_S)

    def _escolher_corpo(self, body_list):
        """Corpo usado nesta frame. Fora da gravação, ou sem distância de referência: body_list[0].
        Em gravação: fixa o id do corpo cujo z do pescoço está mais perto da distância do LiDAR (1.ª frame com corpos)
        e depois segue só esse id; None se esse id não estiver na lista (nunca passa para outro corpo)."""
        if not self.a_gravar or self.distancia_referencia_m is None:
            return body_list[0]

        if self.id_corpo_alvo is None:
            melhor = None
            menor_diferenca = None
            for corpo in body_list:
                pescoco = corpo.keypoint[sl.BODY_18_PARTS.NECK.value]
                if not np.isfinite(pescoco).all():
                    continue
                diferenca = abs(float(pescoco[2]) - self.distancia_referencia_m)
                if menor_diferenca is None or diferenca < menor_diferenca:
                    melhor = corpo
                    menor_diferenca = diferenca
            if melhor is None:
                return None
            self.id_corpo_alvo = melhor.id
            z_pescoco = float(melhor.keypoint[sl.BODY_18_PARTS.NECK.value][2])
            print(f"Corpo alvo: id={melhor.id} | {len(body_list)} corpos | pescoco z={z_pescoco:.2f}| LiDAR={self.distancia_referencia_m:.2f} m | diferença={menor_diferenca:.2f} m")
            return melhor

        for corpo in body_list:
            if corpo.id == self.id_corpo_alvo:
                return corpo
        return None

    def _calcular_vel(self, timestamp, valor):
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
        delta_valor = valor - ponto_referencia["y"]
        delta_tempo = timestamp - ponto_referencia["t"]

        if delta_tempo <= 0:
            return 0

        return delta_valor/delta_tempo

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
    
    def get_ultimo_frame(self):
        return self.ultimo_frame
    
    #getter do depth separado(situação recomendada), e sem lock, pois o _read_loop nunca altera depois de a guardar.
    def get_ultimo_frame_depth(self):
        return self.ultimo_frame_depth
    #No entanto se o getter tiver de devolver como um par consistente (ou ao mesmo tempo). Aí teria de usar um lock.

    def get_ultimo_kp(self):
        return self.ultimo_kp 
    
    def esta_ligada(self):
        if self.ultimo_grab_ok is None:
            return False
        return time.monotonic() - self.ultimo_grab_ok < self.T_MAX_SEM_DADOS_S
    
    def get_ultima_qualidade(self):
        return self.ultima_qualidade

# def main():
#     try:
#         gravador = GravadorZed()
#     except ConnectionError as e:
#         print(f"Não foi possivel inicializar: {e}")
#         return
#     try:
#         while True:
#             print("Premir enter para Começar/Parar")
#             input()
#             gravador.alternar_gravacao()
#     except KeyboardInterrupt:
#         print("\nInterrompido pelo utilizador.")
#     finally:
#         gravador.fechar()


# if __name__ == "__main__":
#     main()
