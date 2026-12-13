import type { PontoTrajetoria } from '../protocolo'
import { Painel } from './Painel'

const LARGURA = 360
const ALTURA = 150
const MARGEM = { topo: 26, direita: 22, fundo: 34, esquerda: 22 }

type Trecho = 'ida' | 'volta' | 'traj'

// Só a Ida e a Volta têm cor própria; Início, Mudança de direção e Fim ficam no traço cinzento.
function trechoDe(fase: string | null): Trecho {
  if (fase === 'Ida') return 'ida'
  if (fase === 'Volta') return 'volta'
  return 'traj'
}

function VistaSuperior({ trajetoria }: { trajetoria: PontoTrajetoria[] }) {
  // Eixo horizontal: de 0 (ponto A) à distância alvo (ponto B); só cresce se a pessoa a ultrapassar.
  const distanciaAlvo = trajetoria[trajetoria.length - 1].distancia_alvo_m
  const zMax = Math.max(distanciaAlvo, Math.ceil(Math.max(...trajetoria.map((p) => p.z_m))))

  const larguraUtil = LARGURA - MARGEM.esquerda - MARGEM.direita
  const alturaUtil = ALTURA - MARGEM.topo - MARGEM.fundo
  const baseY = ALTURA - MARGEM.fundo
  const centroY = MARGEM.topo + alturaUtil / 2
  // Mesma escala (px por metro) nos dois eixos, para a vista de cima não ficar deformada.
  const escala = larguraUtil / zMax

  const x = (z: number) => MARGEM.esquerda + z * escala
  // x positivo (direita da imagem) fica para baixo: vista de cima com a câmara à esquerda.
  // O valor é limitado à área do gráfico para o traço nunca sair dela.
  const y = (lateral: number) => Math.min(Math.max(centroY + lateral * escala, MARGEM.topo), baseY)

  // Agrupa pontos seguidos com o mesmo tipo de trecho (cada grupo é um <path> com a sua cor).
  const trechos: { tipo: Trecho; pontos: PontoTrajetoria[] }[] = []
  for (const ponto of trajetoria) {
    const tipo = trechoDe(ponto.fase)
    const ultimo = trechos[trechos.length - 1]
    if (ultimo && ultimo.tipo === tipo) {
      ultimo.pontos.push(ponto)
    } else {
      // O novo trecho começa no último ponto do anterior, para a linha não ficar com um buraco.
      trechos.push({ tipo, pontos: ultimo ? [ultimo.pontos[ultimo.pontos.length - 1], ponto] : [ponto] })
    }
  }

  const caminho = (pontos: PontoTrajetoria[]) =>
    pontos.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(p.z_m).toFixed(1)},${y(p.x_m).toFixed(1)}`).join(' ')

  const ticksX = Array.from({ length: Math.floor(zMax) + 1 }, (_, i) => i)

  return (
    <div className="grafico">
      <svg viewBox={`0 0 ${LARGURA} ${ALTURA}`} role="img" aria-label="Trajetória do utilizador vista de cima">
        {ticksX.map((valor) => (
          <g key={`x-${valor}`}>
            <line className="grafico-grelha" x1={x(valor)} x2={x(valor)} y1={MARGEM.topo} y2={baseY} />
            <text className="grafico-rotulo" x={x(valor)} y={baseY + 14} textAnchor="middle">
              {valor}
            </text>
          </g>
        ))}

        {/* Linha lateral 0: a posição lateral de A */}
        <line className="grafico-grelha" x1={x(0)} x2={x(zMax)} y1={centroY} y2={centroY} />
        <line className="grafico-eixo" x1={x(0)} x2={x(zMax)} y1={baseY} y2={baseY} />

        {trechos.map((trecho, indice) => (
          <path key={`trecho-${indice}`} className={`serie serie--${trecho.tipo}`} d={caminho(trecho.pontos)} />
        ))}

        <circle className="ponto-a" cx={x(0)} cy={centroY} r={5} />
        <text className="ponto-a-rotulo" x={x(0)} y={centroY - 10} textAnchor="middle">
          A
        </text>
        
        <circle className="ponto-b" cx={x(distanciaAlvo)} cy={centroY} r={5} />
        <text className="ponto-b-rotulo" x={x(distanciaAlvo)} y={centroY - 10} textAnchor="middle">
          B
        </text>

        <text className="grafico-titulo-eixo" x={LARGURA / 2} y={ALTURA - 4} textAnchor="middle">
          Distância (m)
        </text>
      </svg>

      <ul className="legenda">
        <li>
          <span className="legenda-cor legenda-cor--ida" aria-hidden="true" />
          Ida
        </li>
        <li>
          <span className="legenda-cor legenda-cor--volta" aria-hidden="true" />
          Volta
        </li>
        <li>
          <span className="legenda-cor legenda-cor--traj" aria-hidden="true" />
          Trajetória
        </li>
      </ul>
    </div>
  )
}

export function TrajetoriaPainel({ trajetoria }: { trajetoria: PontoTrajetoria[] }) {
  return (
    <Painel titulo="Trajetória do utilizador (vista superior)">
      {trajetoria.length === 0 ? (
        <div className="grafico-vazio">Sem trajetória</div>
      ) : (
        <VistaSuperior trajetoria={trajetoria} />
      )}
    </Painel>
  )
}