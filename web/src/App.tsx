import { lazy, Suspense, type ReactNode } from 'react'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { TooltipProvider } from '@/components/ui/tooltip'
import { Toaster } from '@/components/ui/sonner'
import { Skeleton } from '@/components/ui/skeleton'
import { ThemeProvider } from '@/components/layout/ThemeProvider'
import { LayoutPrincipal } from '@/components/layout/LayoutPrincipal'

const Resumen = lazy(() =>
  import('@/pages/Resumen').then((m) => ({ default: m.Resumen })),
)
const Corridas = lazy(() =>
  import('@/pages/Corridas').then((m) => ({ default: m.Corridas })),
)
const CorridaDetalle = lazy(() =>
  import('@/pages/CorridaDetalle').then((m) => ({ default: m.CorridaDetalle })),
)
const Comparar = lazy(() =>
  import('@/pages/Comparar').then((m) => ({ default: m.Comparar })),
)
const Experimentos = lazy(() =>
  import('@/pages/Experimentos').then((m) => ({ default: m.Experimentos })),
)
const ExperimentoDetalle = lazy(() =>
  import('@/pages/ExperimentoDetalle').then((m) => ({
    default: m.ExperimentoDetalle,
  })),
)
const Simulador = lazy(() =>
  import('@/pages/Simulador').then((m) => ({ default: m.Simulador })),
)
const EnVivo = lazy(() =>
  import('@/pages/EnVivo').then((m) => ({ default: m.EnVivo })),
)
const Telegram = lazy(() =>
  import('@/pages/Telegram').then((m) => ({ default: m.Telegram })),
)
const Acerca = lazy(() =>
  import('@/pages/Acerca').then((m) => ({ default: m.Acerca })),
)
const NoEncontrada = lazy(() =>
  import('@/pages/NoEncontrada').then((m) => ({ default: m.NoEncontrada })),
)

function CargandoPagina() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-9 w-64" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-24 rounded-xl" />
        ))}
      </div>
      <Skeleton className="h-72 w-full rounded-xl" />
    </div>
  )
}

function conSuspense(elemento: ReactNode) {
  return <Suspense fallback={<CargandoPagina />}>{elemento}</Suspense>
}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000, // 5 min para lecturas de Firestore
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

const router = createBrowserRouter([
  {
    path: '/',
    element: <LayoutPrincipal />,
    children: [
      { index: true, element: conSuspense(<Resumen />) },
      { path: 'corridas', element: conSuspense(<Corridas />) },
      { path: 'corridas/:id', element: conSuspense(<CorridaDetalle />) },
      { path: 'comparar', element: conSuspense(<Comparar />) },
      { path: 'experimentos', element: conSuspense(<Experimentos />) },
      {
        path: 'experimentos/:nombre',
        element: conSuspense(<ExperimentoDetalle />),
      },
      { path: 'simulador', element: conSuspense(<Simulador />) },
      { path: 'en-vivo', element: conSuspense(<EnVivo />) },
      { path: 'en-vivo/:sesion', element: conSuspense(<EnVivo />) },
      { path: 'telegram', element: conSuspense(<Telegram />) },
      { path: 'acerca', element: conSuspense(<Acerca />) },
      { path: '*', element: conSuspense(<NoEncontrada />) },
    ],
  },
])

export function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider delayDuration={200}>
          <RouterProvider router={router} />
          <Toaster richColors position="bottom-right" />
        </TooltipProvider>
      </QueryClientProvider>
    </ThemeProvider>
  )
}

export default App
