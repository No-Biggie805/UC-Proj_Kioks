import type { Amostra } from '../protocolo'
import { Painel } from './Painel'

interface Props {
  amostra: Amostra | undefined
}

export function ResultadosTempoRealPainel({ amostra }: Props) {
  // Sem corpo, o servidor envia keypoints_validos a null (contrato em protocolo.ts); undefined = ainda não há amostra do LiDAR.
  const keypointsValidos = amostra?.keypoints_validos
  const saiuDoCampo = keypointsValidos === undefined ? '—' : keypointsValidos === null ? 'Sim' : 'Não'
  const itens: { rotulo: string; valor: string; porImplementar?: boolean }[] = [
    { rotulo: 'Distância percorrida',
      valor: amostra?.distancia_percorrida_m !== undefined ? `${amostra.distancia_percorrida_m.toFixed(2)} m` : '—',
    },
    {
      rotulo: 'Velocidade atual',
      valor: amostra ? `${amostra.velocidade.toFixed(2)} m/s` : '—',
    },
    {
      rotulo: 'Aceleração atual',
      valor: amostra ? `${amostra.aceleracao.toFixed(2)} m/s²` : '—',
    },
    { rotulo: 'Nº de passos (estimado)', valor: amostra?.passos !== undefined && amostra.passos !== null ? `${amostra.passos}` : '—',},
    { rotulo: 'Cadência (passos)', valor: amostra?.cadencia !== undefined && amostra.cadencia !== null ? `${amostra.cadencia.toFixed(0)} /min` : '—',},
    { rotulo: 'Qualidade tracking (Confidence, usa SDK)', valor: amostra?.confianca_tracking !== undefined && amostra.confianca_tracking !== null ? `${amostra.confianca_tracking.toFixed(0)} %` : '—',},
    { rotulo: 'Qualidade tracking (Keypoints válidos)', valor: amostra?.keypoints_validos !== undefined && amostra.keypoints_validos !== null ? `${amostra.keypoints_validos} de 18` : '—',},
    { rotulo: 'Saiu do campo de visão?', valor: saiuDoCampo },
  ]

  return (
    <Painel titulo="Resultados em tempo real">
      <div className="metricas metricas--grelha">
        {itens.map((item) => (
          <div className="metrica" key={item.rotulo}>
            <span className="metrica-rotulo">{item.rotulo}</span>
            <strong className={`metrica-valor ${item.porImplementar ? 'metrica-valor--pi' : ''}`}>
              {item.valor}
            </strong>
          </div>
        ))}
      </div>
    </Painel>
  )
}
