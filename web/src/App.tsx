import { Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from '@/components/app-layout'
import { HomeRedirect, NegocioGuard } from '@/components/negocio-guard'
import { ProtectedRoute } from '@/lib/auth'
import ClientesPage from '@/pages/clientes'
import ConversacionesPage from '@/pages/conversaciones'
import LoginPage from '@/pages/login'
import RecordatoriosPage from '@/pages/recordatorios'
import ResumenPage from '@/pages/resumen'

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<HomeRedirect />} />
        <Route path="negocios/:id" element={<NegocioGuard />}>
          <Route index element={<ResumenPage />} />
          <Route path="conversaciones" element={<ConversacionesPage />} />
          <Route path="conversaciones/:wa_id" element={<ConversacionesPage />} />
          <Route path="recordatorios" element={<RecordatoriosPage />} />
          <Route path="clientes" element={<ClientesPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
