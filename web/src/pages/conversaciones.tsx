import { useParams } from 'react-router-dom'
import { ChatPanel, ChatPlaceholder } from '@/components/conversaciones/chat-panel'
import { ConversationList } from '@/components/conversaciones/conversation-list'
import { useNegocio } from '@/hooks/use-negocio'

export default function ConversacionesPage() {
  const negocio = useNegocio()
  const { wa_id: waId } = useParams()

  return (
    <div className="h-full p-3 md:p-6">
      <div className="mx-auto grid h-full max-w-6xl overflow-hidden rounded-xl border bg-card md:grid-cols-[320px_minmax(0,1fr)] lg:grid-cols-[360px_minmax(0,1fr)]">
        <ConversationList
          negocioId={negocio.id}
          selected={waId}
          className={waId ? 'hidden border-r md:flex' : 'flex border-r'}
        />
        {waId ? (
          <ChatPanel key={waId} negocioId={negocio.id} waId={waId} className="flex" />
        ) : (
          <ChatPlaceholder className="hidden md:flex" />
        )}
      </div>
    </div>
  )
}
