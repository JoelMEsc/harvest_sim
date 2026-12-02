import { Link, useLocation } from 'react-router'
import {
  Activity,
  BarChart3,
  Bot,
  FlaskConical,
  GitCompareArrows,
  Info,
  LayoutDashboard,
  ListChecks,
  Radio,
  Wheat,
} from 'lucide-react'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from '@/components/ui/sidebar'
import { Badge } from '@/components/ui/badge'
import { USAR_MUESTRAS } from '@/lib/firestore'

interface ItemNav {
  titulo: string
  url: string
  icono: React.ComponentType<{ className?: string }>
  exacto?: boolean
}

const NAV_ANALISIS: ItemNav[] = [
  { titulo: 'Resumen', url: '/', icono: LayoutDashboard, exacto: true },
  { titulo: 'Corridas', url: '/corridas', icono: ListChecks },
  { titulo: 'Comparar', url: '/comparar', icono: GitCompareArrows },
  { titulo: 'Experimentos', url: '/experimentos', icono: FlaskConical },
]

const NAV_OPERACION: ItemNav[] = [
  { titulo: 'Simulador', url: '/simulador', icono: BarChart3 },
  { titulo: 'En vivo', url: '/en-vivo', icono: Radio },
  { titulo: 'Telegram', url: '/telegram', icono: Bot },
]

const NAV_PROYECTO: ItemNav[] = [
  { titulo: 'Acerca', url: '/acerca', icono: Info },
]

export function AppSidebar() {
  const { pathname } = useLocation()

  const estaActivo = (item: ItemNav) => {
    if (item.exacto) return pathname === item.url
    return pathname === item.url || pathname.startsWith(`${item.url}/`)
  }

  const renderGrupo = (etiqueta: string, items: ItemNav[]) => (
    <SidebarGroup>
      <SidebarGroupLabel>{etiqueta}</SidebarGroupLabel>
      <SidebarGroupContent>
        <SidebarMenu>
          {items.map((item) => {
            const Icono = item.icono
            const activo = estaActivo(item)
            return (
              <SidebarMenuItem key={item.url}>
                <SidebarMenuButton asChild isActive={activo} tooltip={item.titulo}>
                  <Link to={item.url}>
                    <Icono className="size-4" />
                    <span>{item.titulo}</span>
                  </Link>
                </SidebarMenuButton>
              </SidebarMenuItem>
            )
          })}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  )

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="border-b border-sidebar-border/80">
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" asChild>
              <Link to="/">
                <div className="flex aspect-square size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-xs">
                  <Wheat className="size-4" />
                </div>
                <div className="grid flex-1 text-left text-sm leading-tight">
                  <span className="truncate font-semibold tracking-tight">
                    harvest_sim
                  </span>
                  <span className="truncate text-xs text-muted-foreground">
                    Cosecha de maíz
                  </span>
                </div>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        {renderGrupo('Análisis', NAV_ANALISIS)}
        {renderGrupo('Operación', NAV_OPERACION)}
        {renderGrupo('Proyecto', NAV_PROYECTO)}
      </SidebarContent>

      <SidebarFooter className="border-t border-sidebar-border/80 p-3 group-data-[collapsible=icon]:p-2">
        <div className="flex items-center justify-between gap-2 group-data-[collapsible=icon]:justify-center">
          <div className="flex items-center gap-2 text-xs text-muted-foreground group-data-[collapsible=icon]:hidden">
            <Activity className="size-3.5 text-primary" />
            <span>{USAR_MUESTRAS ? 'Datos de muestra' : 'Firestore lectura'}</span>
          </div>
          {USAR_MUESTRAS ? (
            <Badge
              variant="secondary"
              className="border border-amber-500/30 bg-amber-500/15 text-[10px] text-amber-800 dark:text-amber-300 group-data-[collapsible=icon]:hidden"
            >
              Muestra
            </Badge>
          ) : (
            <Badge
              variant="outline"
              className="text-[10px] group-data-[collapsible=icon]:hidden"
            >
              v2
            </Badge>
          )}
        </div>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
