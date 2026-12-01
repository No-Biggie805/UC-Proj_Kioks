import time
from ZedSub import ZedSub
import pyzed.sl as sl

def main():
    #1: Criar o ZedSub (o construtor pode levantar ConnectionError: como tratas?)
    try:
        zed = ZedSub()

    except ConnectionError as e:
        print(f"Não foi possível inicializar: {e}")
        return

    try:
        time.sleep(1) #deixa estabilizar
        zed.alternar_gravacao() # começar a gravar
        time.sleep(5) # mexe a mão à frente da câmera
        ultimo_frame = zed.get_ultimo_frame() #recolher o ultimo frame do zedsub
        ultimo_frame_depth = zed.get_ultimo_frame_depth()
        ultimo_kp = zed.get_ultimo_kp()
        #imprimir o .shape e .dtype da cópia do frame/keypoint.
        print(ultimo_frame.shape, ultimo_frame.dtype)
        print(ultimo_frame_depth.shape, ultimo_frame_depth.dtype)
        posicao_0 = None
        posicao_1 = None
        if ultimo_kp is not None: #aqui não pode ser só if ultimo_kp, is not None, pergunta se objeto existe. Quanto que de outra forma daria erro.
            #Primeiro imprimir o valor da posição zero:
            posicao_0 = ultimo_kp[1]
            print(ultimo_kp.shape, ultimo_kp.dtype)
            # for i in sl.BODY_18_PARTS: print(ultimo_kp[sl.BODY_18_PARTS.NECK.value]) #Buscar o value, forma de enum precisa do módulo pyzed.sl
            print(ultimo_kp[sl.BODY_18_PARTS.NECK.value])
        
        zed.alternar_gravacao() # começar a gravar
        #Agora que terminou a primeira execução adicionar a segunda que vai recolher e depois calcular Δx
        time.sleep(3)
        print("A aguardar para o posicionamento..")
        time.sleep(7)
        ultimo_kp = zed.get_ultimo_kp()
        if ultimo_kp is not None: 
            posicao_1 = ultimo_kp[1]
            print("posição 0:", posicao_0)
            print("posição 1:", posicao_1)
            delta_posicao = posicao_1 - posicao_0
            print(f"valor de Δ_posicao: {delta_posicao}")
        
        zed.alternar_gravacao() # começar a gravar

    finally:
        zed.fechar()
if __name__=="__main__":
    main()
