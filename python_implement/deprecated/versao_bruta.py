import serial
import time

porta = '/dev/ttyUSB0'
baud_rate = 115200
TIMEOUT_SEM_PACOTE_S = 1.0 #sem nenhum pacote válido durante este tempo -> fecha e reabre a porta

print(f"A abrir a porta {porta} em modo BRUTO...")

try:
    ser = serial.Serial(porta, baud_rate, timeout=1)
    print("Porta aberta! À escuta de rigorosamente qualquer coisa...")

    buffer_verificacao = b'' #só para o watchdog: procura pacotes válidos, não altera o que é impresso
    t_ultimo_pacote = time.time() #instante do último pacote com checksum válido
    
    while True:
        # Se houver algum byte à espera na gaveta
        if ser.in_waiting > 0:
            # Lê tudo o que lá está
            dados_brutos = ser.read(ser.in_waiting)
            
            # Imprime no ecrã em formato Hexadecimal 
            hex_formatado = dados_brutos.hex(' ').upper()
            print(f"Recebido: [ {hex_formatado} ]")

            buffer_verificacao += dados_brutos

        #Watchdog: procurar pacotes válidos (mesma lógica do MotorDados)
        while len(buffer_verificacao) >= 9:
            inicio = buffer_verificacao.find(b'\x59\x59')
            if inicio == -1 or len(buffer_verificacao) < inicio + 9:
                break
            pacote = buffer_verificacao[inicio:inicio+9]
            buffer_verificacao = buffer_verificacao[inicio+9:]
            if (sum(pacote[0:8]) & 0xFF) == pacote[8]:
                t_ultimo_pacote = time.time()
        
        if time.time() - t_ultimo_pacote > TIMEOUT_SEM_PACOTE_S:
            print("Sem pacotes válidos, a reabrir a porta série..")
            ser.close()
            time.sleep(0.5)
            ser = serial.Serial(porta, baud_rate, timeout=1)
            ser.reset_input_buffer()
            buffer_verificacao = b'' #o buffer antigo é descartado
            t_ultimo_pacote = time.time() #dá mais TIMEOUT_SEM_PACOTE_S antes da próxima tentativa

except KeyboardInterrupt:
    print("\nFechado pelo utilizador.")
except Exception as e:
    print(f"Deu erro: {e}")
finally:
    if 'ser' in locals() and ser.is_open:
        ser.close()