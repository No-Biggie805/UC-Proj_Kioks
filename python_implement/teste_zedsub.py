import time
from ZedSub import ZedSub

def main():
    #1: Criar o ZedSub (o construtor pode levantar ConnectionError: como tratas?)
    try:
        zed = ZedSub(usar_body_tracking=True)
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
        if ultimo_kp is not None: #aqui não pode ser só if ultimo_kp, is not None, pergunta se objeto existe. Quanto que de outra forma daria erro.
            print(ultimo_kp.shape, ultimo_kp.dtype)
        zed.alternar_gravacao() #pára e guarda o tentativa_zed.csv

    finally:
        zed.fechar()
if __name__=="__main__":
    main()
