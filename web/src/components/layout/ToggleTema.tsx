import { Monitor, Moon, Sun } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { useTema } from '@/hooks/useTema'

export function ToggleTema() {
  const { tema, temaEfectivo, establecerTema } = useTema()

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="outline"
          size="icon"
          aria-label="Cambiar tema de color"
          title="Cambiar tema de color"
        >
          {temaEfectivo === 'oscuro' ? (
            <Moon className="size-4" />
          ) : (
            <Sun className="size-4" />
          )}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem
          onClick={() => establecerTema('claro')}
          className={tema === 'claro' ? 'font-medium text-primary' : ''}
        >
          <Sun className="mr-2 size-4" />
          Claro
        </DropdownMenuItem>
        <DropdownMenuItem
          onClick={() => establecerTema('oscuro')}
          className={tema === 'oscuro' ? 'font-medium text-primary' : ''}
        >
          <Moon className="mr-2 size-4" />
          Oscuro
        </DropdownMenuItem>
        <DropdownMenuItem
          onClick={() => establecerTema('sistema')}
          className={tema === 'sistema' ? 'font-medium text-primary' : ''}
        >
          <Monitor className="mr-2 size-4" />
          Sistema
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
