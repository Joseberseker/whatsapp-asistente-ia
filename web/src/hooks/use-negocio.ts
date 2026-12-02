import { useParams } from 'react-router-dom'
import { useMe } from '@/lib/queries'
import type { Negocio } from '@/lib/types'

/** Negocio activo según :id de la URL. Solo usar bajo NegocioGuard. */
export function useNegocio(): Negocio {
  const { id } = useParams()
  const { data } = useMe()
  const negocio = data?.negocios.find((n) => String(n.id) === id)
  if (!negocio) throw new Error('Negocio no disponible')
  return negocio
}
