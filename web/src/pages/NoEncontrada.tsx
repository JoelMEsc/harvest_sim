import { Link } from 'react-router'
import { Button } from '@/components/ui/button'
import { EstadoVacio } from '@/components/comun/EstadoVacio'

export function NoEncontrada() {
  return (
    <div className="py-10">
      <EstadoVacio
        titulo="Página no encontrada (404)"
        descripcion="La ruta que buscas no existe en el tablero de harvest_sim."
        accion={
          <Button asChild size="sm">
            <Link to="/">Volver al Resumen</Link>
          </Button>
        }
      />
    </div>
  )
}
