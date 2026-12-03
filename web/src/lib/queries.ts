import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './api'
import type {
  CancelarRespuesta,
  Cliente,
  Conversacion,
  ConversacionDetalle,
  EstadoRecordatorio,
  Me,
  Mensaje,
  Modo,
  Recordatorio,
  Resumen,
} from './types'

const POLL_MS = 5000

export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: () => apiFetch<Me>('/me'),
    staleTime: 5 * 60_000,
  })
}

export function useResumen(negocioId: number) {
  return useQuery({
    queryKey: ['negocios', negocioId, 'resumen'],
    queryFn: () => apiFetch<Resumen>(`/negocios/${negocioId}/resumen`),
  })
}

export function useConversaciones(negocioId: number, opts: { poll?: boolean } = {}) {
  return useQuery({
    queryKey: ['negocios', negocioId, 'conversaciones'],
    queryFn: () => apiFetch<Conversacion[]>(`/negocios/${negocioId}/conversaciones`),
    refetchInterval: opts.poll ? POLL_MS : false,
  })
}

export function useConversacion(negocioId: number, waId: string | undefined) {
  return useQuery({
    queryKey: ['negocios', negocioId, 'conversaciones', waId],
    queryFn: () =>
      apiFetch<ConversacionDetalle>(
        `/negocios/${negocioId}/conversaciones/${encodeURIComponent(waId ?? '')}`,
      ),
    enabled: !!waId,
    refetchInterval: POLL_MS,
  })
}

export function useRecordatorios(negocioId: number, estado?: EstadoRecordatorio) {
  return useQuery({
    queryKey: ['negocios', negocioId, 'recordatorios', estado ?? 'todos'],
    queryFn: () =>
      apiFetch<Recordatorio[]>(
        `/negocios/${negocioId}/recordatorios${estado ? `?estado=${estado}` : ''}`,
      ),
  })
}

export function useCancelarRecordatorio(negocioId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (rid: number) =>
      apiFetch<CancelarRespuesta>(`/negocios/${negocioId}/recordatorios/${rid}/cancelar`, {
        method: 'POST',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['negocios', negocioId, 'recordatorios'] })
      queryClient.invalidateQueries({ queryKey: ['negocios', negocioId, 'resumen'] })
    },
  })
}

export function useClientes(negocioId: number) {
  return useQuery({
    queryKey: ['negocios', negocioId, 'clientes'],
    queryFn: () => apiFetch<Cliente[]>(`/negocios/${negocioId}/clientes`),
  })
}

function useInvalidarConversacion(negocioId: number) {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: ['negocios', negocioId, 'conversaciones'] })
}

/** Tomar (modo humano) o devolver al bot una conversación. */
export function useCambiarModo(negocioId: number, waId: string) {
  const invalidar = useInvalidarConversacion(negocioId)
  return useMutation({
    mutationFn: (modo: Modo) =>
      apiFetch<{ wa_id: string; modo: Modo }>(
        `/negocios/${negocioId}/conversaciones/${encodeURIComponent(waId)}/${modo === 'humano' ? 'tomar' : 'devolver'}`,
        { method: 'POST' },
      ),
    onSuccess: invalidar,
  })
}

export function useResponder(negocioId: number, waId: string) {
  const invalidar = useInvalidarConversacion(negocioId)
  return useMutation({
    mutationFn: (texto: string) =>
      apiFetch<Mensaje>(`/negocios/${negocioId}/conversaciones/${encodeURIComponent(waId)}/mensajes`, {
        method: 'POST',
        body: JSON.stringify({ texto }),
      }),
    onSuccess: invalidar,
  })
}
