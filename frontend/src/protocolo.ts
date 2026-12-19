/**
 * Contrato com o servidor local (python_implement/servidor.py).
 * A página só desenha o que chega aqui — não calcula nenhuma grandeza.
 */

// Endereço do servidor, tal como no contrato. Só muda quando VITE_WS_URL é
// definido no ambiente (usado para servir a página no sandbox).
export const URL_SERVIDOR = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws'

export type EstadoTentativa = 'parado' | 'a_gravar' | 'terminado'

export type EstadoLigacao = 'a_ligar' | 'ligada' | 'desligada'

export interface MensagemEstado {
  tipo: 'estado'
  utilizador_id: string
  estado_tentativa: EstadoTentativa
  zed_ligada: boolean
  sensor_ligado: boolean
  fase_atual: string | null
}

export interface MensagemCamara {
  tipo: 'camara'
  format: 'jpeg' | 'webp'
  imagem_base64: string
}

// Mesmo formato da câmara, mas com o mapa de profundidade já desenhado pelo
// servidor (~30 Hz). A página não calcula nada.
export interface MensagemCamaraProfundidade {
  tipo: 'camara_profundidade'
  format: 'jpeg' | 'webp'
  imagem_base64: string
}

// Esqueleto BODY_18: 18 pontos [x, y, z] em metros, com origem na lente
// esquerda da ZED. Cada entrada é null se alguma coordenada não for finita.
// "keypoints": null significa "sem corpo".
export interface MensagemPose {
  tipo: 'pose'
  keypoints: ([number, number, number] | null)[] | null
}

// Ponto da trajetória (vista superior), já relativo ao ponto A e calculado pelo
// servidor: x_m = desvio lateral (x positivo = direita da imagem) e z_m = distância
// em profundidade desde A. `fase` é a fase do teste nesse instante.
export interface MensagemTrajetoria {
  tipo: 'trajetoria'
  x_m: number
  z_m: number
  fase: string | null
  distancia_alvo_m: number
}

export type PontoTrajetoria = Omit<MensagemTrajetoria, 'tipo'>

export interface Amostra {
  t_s: number
  distancia_m: number
  velocidade: number
  aceleracao: number
  // Só o LiDAR os envia; taxa_hz é null até haver amostras suficientes.
  distancia_percorrida_m?: number
  taxa_hz?: number | null
  // Só o LiDAR o envia: passos contados desde o início do movimento (null se não houver contagem).
  passos?: number | null
  // Só o LiDAR o envia: passos/min desde o início do movimento (null nos primeiros segundos).
  cadencia?: number | null
  // Só o LiDAR os envia (vêm do body tracking da ZED): keypoints válidos (de 18) e confiança do SDK (0–100). null sem corpo.
  keypoints_validos?: number | null
  confianca_tracking?: number | null
}

export interface MensagemAmostra extends Amostra {
  tipo: 'lidar' | 'zed'
}

export interface MensagemResultadoFinal {
  tipo: 'resultado_final'
  tempo_total_s: number | null
  tempo_ida_s: number | null
  tempo_volta_s: number | null
  distancia_total_m: number | null
  velocidade_media: number | null
  velocidade_maxima: number | null
  turnaround_s: number | null
  passos: number | null
  execucao_valida: boolean | null
}

export type MensagemServidor =
  | MensagemEstado
  | MensagemCamara
  | MensagemCamaraProfundidade
  | MensagemPose
  | MensagemTrajetoria
  | MensagemAmostra
  | MensagemResultadoFinal

export type Comando =
  | { tipo: 'distancia_alvo'; distancia_alvo_m: number }
  | { tipo: 'novo_utilizador'}
  | { tipo: 'iniciar' }
  | { tipo: 'terminar' }
  | { tipo: 'guardar_resultado' }

export interface Series {
  lidar: Amostra[]
  zed: Amostra[]
}

export type CampoGrafico = 'distancia_m' | 'velocidade' | 'aceleracao'
