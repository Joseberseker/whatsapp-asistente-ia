import { Building2 } from 'lucide-react'
import { useEffect } from 'react'
import { Link, Navigate, Outlet, useParams } from 'react-router-dom'
import { ErrorState, PageContainer } from '@/components/page'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Skeleton } from '@/components/ui/skeleton'
import { useMe } from '@/lib/queries'

export const NEGOCIO_ACTIVO_KEY = 'negocio-activo'

/** Redirige "/" al último negocio usado (o al primero disponible). */
export function HomeRedirect() {
  const { data, isLoading, error, refetch } = useMe()

  if (isLoading) {
    return (
      <PageContainer>
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-40 w-full" />
      </PageContainer>
    )
  }
  if (error) {
    return (
      <PageContainer>
        <ErrorState error={error} onRetry={() => refetch()} />
      </PageContainer>
    )
  }

  const negocios = data?.negocios ?? []
  if (negocios.length === 0) {
    return (
      <PageContainer>
        <Empty className="border">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <Building2 />
            </EmptyMedia>
            <EmptyTitle>Aún no tienes negocios asignados</EmptyTitle>
            <EmptyDescription>
              Pide a un administrador que te dé acceso a un negocio para empezar.
            </EmptyDescription>
          </EmptyHeader>
        </Empty>
      </PageContainer>
    )
  }

  const guardado = localStorage.getItem(NEGOCIO_ACTIVO_KEY)
  const destino = negocios.find((n) => String(n.id) === guardado) ?? negocios[0]
  return <Navigate to={`/negocios/${destino.id}`} replace />
}

/** Valida que el negocio de la URL pertenezca al usuario antes de renderizar la sección. */
export function NegocioGuard() {
  const { id } = useParams()
  const { data, isLoading, error, refetch } = useMe()
  const existe = data?.negocios.some((n) => String(n.id) === id)

  useEffect(() => {
    if (existe && id) localStorage.setItem(NEGOCIO_ACTIVO_KEY, id)
  }, [existe, id])

  if (isLoading) {
    return (
      <PageContainer>
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-40 w-full" />
      </PageContainer>
    )
  }
  if (error) {
    return (
      <PageContainer>
        <ErrorState error={error} onRetry={() => refetch()} />
      </PageContainer>
    )
  }
  if (!existe) {
    return (
      <PageContainer>
        <Empty className="border">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <Building2 />
            </EmptyMedia>
            <EmptyTitle>No encontramos este negocio</EmptyTitle>
            <EmptyDescription>
              El negocio no existe o no tienes acceso. Elige otro desde el selector.
            </EmptyDescription>
          </EmptyHeader>
          <Button asChild variant="outline">
            <Link to="/">Ir al inicio</Link>
          </Button>
        </Empty>
      </PageContainer>
    )
  }

  return <Outlet />
}
