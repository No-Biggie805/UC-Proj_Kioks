import type { MensagemPose } from '../protocolo'

type Ponto = [number, number, number]
type Keypoints = ([number, number, number] | null)[]

// Índices BODY_18 (contrato com o servidor) e ossos do esqueleto.
// Um osso só se desenha quando as duas pontas existem.
const OSSOS: [number, number][] = [
  [0, 1],
  [1, 2],
  [2, 3],
  [3, 4],
  [1, 5],
  [5, 6],
  [6, 7],
  [2, 8],
  [8, 9],
  [9, 10],
  [5, 11],
  [11, 12],
  [12, 13],
  [2, 5],
  [8, 11],
  [0, 14],
  [14, 16],
  [0, 15],
  [15, 17],
]

// Limites dos eixos, em metros, com origem na lente esquerda da ZED.
// Valores a ajustar com dados reais.
const X_MIN = -2
const X_MAX = 2
const Y_MIN = -1.5
const Y_MAX = 1.5
const Z_MIN = 0
const Z_MAX = 6

const LARGURA = 360
const ALTURA = 220
const MARGEM = 14
// Margem esquerda da vista lateral, para os rótulos do eixo y.
const MARGEM_ESQ = 30

// Projeção oblíqua do painel 3D: cada metro de profundidade desloca o desenho
// para a direita e para cima (valores em metros de ecrã).
const OBLIQUA_X = 0.35
const OBLIQUA_Y = 0.18

interface Projecao {
  x: (ponto: Ponto) => number
  y: (ponto: Ponto) => number
}

// --- Pose 3D: o volume projetado cabe todo no SVG com uma escala única ---
const PROJ_X_MIN = X_MIN
const PROJ_X_MAX = X_MAX + Z_MAX * OBLIQUA_X
const PROJ_Y_MIN = Y_MIN - Z_MAX * OBLIQUA_Y
const PROJ_Y_MAX = Y_MAX
const ESCALA_3D = Math.min(
  (LARGURA - 2 * MARGEM) / (PROJ_X_MAX - PROJ_X_MIN),
  (ALTURA - 2 * MARGEM) / (PROJ_Y_MAX - PROJ_Y_MIN),
)
const ORIGEM_X_3D = MARGEM + ((LARGURA - 2 * MARGEM) - (PROJ_X_MAX - PROJ_X_MIN) * ESCALA_3D) / 2
const ORIGEM_Y_3D = MARGEM + ((ALTURA - 2 * MARGEM) - (PROJ_Y_MAX - PROJ_Y_MIN) * ESCALA_3D) / 2

const PROJECAO_3D: Projecao = {
  x: ([x, , z]) => ORIGEM_X_3D + (x + z * OBLIQUA_X - PROJ_X_MIN) * ESCALA_3D,
  y: ([, y, z]) => ORIGEM_Y_3D + (y - z * OBLIQUA_Y - PROJ_Y_MIN) * ESCALA_3D,
}

const LINHAS_PROFUNDIDADE = [Z_MIN, 1.5, 3, 4.5, Z_MAX]
const LINHAS_LARGURA = [X_MIN, -1, 0, 1, X_MAX]

// --- Vista lateral: z na horizontal e y na vertical. O y da ZED cresce para
// baixo, como no SVG, por isso não há inversão. ---
const ESCALA_LATERAL_Z = (LARGURA - MARGEM_ESQ - MARGEM) / (Z_MAX - Z_MIN)
const ESCALA_LATERAL_Y = (ALTURA - 2 * MARGEM) / (Y_MAX - Y_MIN)

const PROJECAO_LATERAL: Projecao = {
  x: ([, , z]) => MARGEM_ESQ + (z - Z_MIN) * ESCALA_LATERAL_Z,
  y: ([, y]) => MARGEM + (y - Y_MIN) * ESCALA_LATERAL_Y,
}

const TICKS_Z = [0, 2, 4, 6]
const TICKS_Y = [-1.5, 0, 1.5]

function Esqueleto({ keypoints, projecao }: { keypoints: Keypoints; projecao: Projecao }) {
  return (
    <g>
      {OSSOS.map(([a, b]) => {
        const inicio = keypoints[a]
        const fim = keypoints[b]
        if (!inicio || !fim) return null
        return (
          <line
            key={`osso-${a}-${b}`}
            className="pose-osso"
            x1={projecao.x(inicio)}
            y1={projecao.y(inicio)}
            x2={projecao.x(fim)}
            y2={projecao.y(fim)}
          />
        )
      })}
      {keypoints.map((ponto, indice) =>
        ponto ? (
          <circle
            key={`ponto-${indice}`}
            className="pose-ponto"
            cx={projecao.x(ponto)}
            cy={projecao.y(ponto)}
            r={2.4}
          />
        ) : null,
      )}
    </g>
  )
}

function temCorpo(pose: MensagemPose | null): pose is MensagemPose & { keypoints: Keypoints } {
  return pose !== null && pose.keypoints !== null && pose.keypoints.length > 0
}

export function Pose3DPainel({ pose }: { pose: MensagemPose | null }) {
  if (!temCorpo(pose)) {
    return (
      <div className="pose">
        <span className="pose-vazio">Sem corpo detetado</span>
      </div>
    )
  }

  return (
    <div className="pose">
      <svg viewBox={`0 0 ${LARGURA} ${ALTURA}`} role="img" aria-label="Esqueleto do utilizador em 3D">
        {LINHAS_PROFUNDIDADE.map((z) => {
          const a: Ponto = [X_MIN, Y_MAX, z]
          const b: Ponto = [X_MAX, Y_MAX, z]
          return (
            <line
              key={`profundidade-${z}`}
              className="pose-grelha"
              x1={PROJECAO_3D.x(a)}
              y1={PROJECAO_3D.y(a)}
              x2={PROJECAO_3D.x(b)}
              y2={PROJECAO_3D.y(b)}
            />
          )
        })}
        {LINHAS_LARGURA.map((x) => {
          const a: Ponto = [x, Y_MAX, Z_MIN]
          const b: Ponto = [x, Y_MAX, Z_MAX]
          return (
            <line
              key={`largura-${x}`}
              className="pose-grelha"
              x1={PROJECAO_3D.x(a)}
              y1={PROJECAO_3D.y(a)}
              x2={PROJECAO_3D.x(b)}
              y2={PROJECAO_3D.y(b)}
            />
          )
        })}
        <Esqueleto keypoints={pose.keypoints} projecao={PROJECAO_3D} />
      </svg>
    </div>
  )
}

export function VistaLateralPainel({ pose }: { pose: MensagemPose | null }) {
  if (!temCorpo(pose)) {
    return (
      <div className="pose">
        <span className="pose-vazio">Sem corpo detetado</span>
      </div>
    )
  }

  const baseY = PROJECAO_LATERAL.y([0, Y_MAX, 0])

  return (
    <div className="pose">
      <svg viewBox={`0 0 ${LARGURA} ${ALTURA}`} role="img" aria-label="Esqueleto do utilizador visto de lado">
        {TICKS_Y.map((y) => {
          const a: Ponto = [0, y, Z_MIN]
          const b: Ponto = [0, y, Z_MAX]
          return (
            <line
              key={`y-${y}`}
              className="pose-grelha"
              x1={PROJECAO_LATERAL.x(a)}
              y1={PROJECAO_LATERAL.y(a)}
              x2={PROJECAO_LATERAL.x(b)}
              y2={PROJECAO_LATERAL.y(b)}
            />
          )
        })}
        {TICKS_Z.map((z) => {
          const a: Ponto = [0, Y_MIN, z]
          const b: Ponto = [0, Y_MAX, z]
          return (
            <line
              key={`z-${z}`}
              className="pose-grelha"
              x1={PROJECAO_LATERAL.x(a)}
              y1={PROJECAO_LATERAL.y(a)}
              x2={PROJECAO_LATERAL.x(b)}
              y2={PROJECAO_LATERAL.y(b)}
            />
          )
        })}

        <line
          className="pose-eixo"
          x1={PROJECAO_LATERAL.x([0, Y_MAX, Z_MIN])}
          y1={baseY}
          x2={PROJECAO_LATERAL.x([0, Y_MAX, Z_MAX])}
          y2={baseY}
        />

        {TICKS_Y.map((y) => (
          <text
            key={`rotulo-y-${y}`}
            className="pose-rotulo"
            x={MARGEM_ESQ - 6}
            y={PROJECAO_LATERAL.y([0, y, 0]) + 3}
            textAnchor="end"
          >
            {y.toFixed(1)}
          </text>
        ))}
        {TICKS_Z.map((z) => (
          <text
            key={`rotulo-z-${z}`}
            className="pose-rotulo"
            x={PROJECAO_LATERAL.x([0, 0, z])}
            y={baseY + 11}
            textAnchor="middle"
          >
            {z.toFixed(0)}
          </text>
        ))}

        <Esqueleto keypoints={pose.keypoints} projecao={PROJECAO_LATERAL} />
      </svg>
    </div>
  )
}
