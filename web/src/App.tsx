import { createBrowserRouter, RouterProvider } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { TooltipProvider } from '@/components/ui/tooltip'
import { Toaster } from '@/components/ui/sonner'
import { ThemeProvider } from '@/components/layout/ThemeProvider'
import { LayoutPrincipal } from '@/components/layout/LayoutPrincipal'
import { Resumen } from '@/pages/Resumen'
import { Corridas } from '@/pages/Corridas'
import { CorridaDetalle } from '@/pages/CorridaDetalle'
import { Comparar } from '@/pages/Comparar'
import { Experimentos } from '@/pages/Experimentos'
import { ExperimentoDetalle } from '@/pages/ExperimentoDetalle'
import { Simulador } from '@/pages/Simulador'
import { EnVivo } from '@/pages/EnVivo'
import { Telegram } from '@/pages/Telegram'
import { Acerca } from '@/pages/Acerca'
import { NoEncontrada } from '@/pages/NoEncontrada'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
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
      { index: true, element: <Resumen /> },
      { path: 'corridas', element: <Corridas /> },
      { path: 'corridas/:id', element: <CorridaDetalle /> },
      { path: 'comparar', element: <Comparar /> },
      { path: 'experimentos', element: <Experimentos /> },
      { path: 'experimentos/:nombre', element: <ExperimentoDetalle /> },
      { path: 'simulador', element: <Simulador /> },
      { path: 'en-vivo', element: <EnVivo /> },
      { path: 'en-vivo/:sesion', element: <EnVivo /> },
      { path: 'telegram', element: <Telegram /> },
      { path: 'acerca', element: <Acerca /> },
      { path: '*', element: <NoEncontrada /> },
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
