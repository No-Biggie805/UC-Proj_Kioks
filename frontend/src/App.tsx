import { useRef } from 'react'
import { useServidor } from './useServidor'
import { BarraControlo } from './componentes/BarraControlo'
import { Cabecalho } from './componentes/Cabecalho'
import { CamaraPainel } from './componentes/CamaraPainel'
import { EstadoTestePainel } from './componentes/EstadoTestePainel'
import { Painel } from './componentes/Painel'
import { ComparacaoPainel, SensorPainel } from './componentes/PaineisGraficos'
import { Pose3DPainel, VistaLateralPainel } from './componentes/PosePainel'
import { ResultadoFinalPainel } from './componentes/ResultadoFinalPainel'
import { ResultadosTempoRealPainel } from './componentes/ResultadosTempoRealPainel'
import { TrajetoriaPainel } from './componentes/TrajetoriaPainel'

export default function App() {
  const imagemRef = useRef<HTMLImageElement | null>(null)
  const profundidadeRef = useRef<HTMLImageElement | null>(null)
  const { ligacao, estado, resultado, series, pose, trajetoria, temImagem, temImagemProfundidade, enviar } =
    useServidor(imagemRef, profundidadeRef)

  const ultimaLidar = series.lidar[series.lidar.length - 1]
  // Os botões só ativam com ligação aberta E com um `estado` recebido do servidor.
  const controlosAtivos = ligacao === 'ligada' && estado !== null

  return (
    <div className="pagina">
      <div className="conteudo">
        <Cabecalho ligacao={ligacao} estado={estado} controlosAtivos={controlosAtivos} enviar={enviar}/>

        <main className="grelha">
          {/* Linha 1 — visão de câmara */}
          <div className="span-3">
            <CamaraPainel imagemRef={imagemRef} temImagem={temImagem} ligado={ligacao === 'ligada'} />
          </div>

          <div className="span-3">
            <CamaraPainel
              titulo="Câmara ZED — Mapa de profundidade"
              alt="Mapa de profundidade da câmara ZED"
              textoVazio="Sem imagem de profundidade"
              etiqueta={null}
              imagemRef={profundidadeRef}
              temImagem={temImagemProfundidade}
              ligado={ligacao === 'ligada'}
            />
          </div>

          <div className="span-3">
            <Painel titulo="Pose 3D (ZED)">
              <Pose3DPainel pose={pose} />
            </Painel>
          </div>

          <div className="span-3">
            <Painel titulo="Vista lateral (perfil)">
              <VistaLateralPainel pose={pose} />
            </Painel>
          </div>

          {/* Linha 2 — sensor, estado do teste e trajetória */}
          <div className="span-5">
            <SensorPainel series={series} estado={estado} />
          </div>

          <div className="span-4">
            <EstadoTestePainel estado={estado} tempoDecorrido={ultimaLidar?.t_s} />
          </div>

          <div className="span-3">
            <TrajetoriaPainel trajetoria={trajetoria} />
          </div>

          {/* Linha 3 — comparação, resultados em tempo real e resultado final */}
          <div className="span-6">
            <ComparacaoPainel series={series} />
          </div>

          <div className="span-3">
            <ResultadosTempoRealPainel amostra={ultimaLidar} />
          </div>

          <div className="span-3">
            <ResultadoFinalPainel resultado={resultado} />
          </div>
        </main>
      </div>

      <BarraControlo
        controlosAtivos={controlosAtivos}
        estadoTentativa={estado?.estado_tentativa ?? null}
        enviar={enviar}
      />
    </div>
  )
}
