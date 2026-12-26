import { Button } from '../ui'

export interface PendingApproval {
  requestId: string
  tool: string
  arguments: Record<string, unknown>
  tier: string
  server?: string
  /** Why the app is asking, when it isn't the tool's own tier: a search that carries private text. */
  reason?: string
}

/** The one place a paused turn asks the owner. The turn waits until this is answered or times out. */
export function ApprovalCard({ request, assistantName, onAnswer }: {
  request: PendingApproval
  assistantName: string
  onAnswer: (approved: boolean) => void
}) {
  const search = request.tier === 'private_search'
  return (
    <div role="alertdialog" aria-labelledby="approval-title" aria-describedby="approval-text"
      className="rounded-[10px] border border-danger/35 bg-danger/8 px-3.5 py-3">
      <div className="mb-1.5 flex items-baseline gap-2">
        <h2 id="approval-title" className="m-0 text-[13px] font-bold text-danger">
          {search ? 'This search would send private text' : 'Approval needed'}
        </h2>
        {!search && (
          <span className="rounded border border-danger/40 px-1.5 py-px text-[9.5px] font-bold uppercase tracking-[0.04em] text-danger">
            {request.tier.replace('_', ' ')}
          </span>
        )}
      </div>
      <div id="approval-text">
        <p className="m-0 mb-1 break-words text-[12.5px] text-text">
          {search
            ? <>{assistantName} wants to search the web for the words below. {request.reason}</>
            : <>{assistantName} wants to run <code className="rounded bg-surface2 px-1.5 py-px font-mono">{request.server ? `${request.server}.${request.tool}` : request.tool}</code></>}
        </p>
        {Object.keys(request.arguments).length > 0 && (
          <pre className="m-0 mb-2.5 max-h-25 overflow-auto whitespace-pre-wrap break-words rounded-md bg-surface2 px-2 py-1.5 font-mono text-[11px] text-muted">
            {search ? String(request.arguments.query) : JSON.stringify(request.arguments, null, 2)}
          </pre>
        )}
      </div>
      <div className="flex gap-2">
        <Button variant="danger" size="lg" className="text-[12.5px]" onClick={() => onAnswer(true)}>
          {search ? 'Send this search' : 'Approve'}
        </Button>
        <Button variant="secondary" size="lg" className="text-[12.5px]" onClick={() => onAnswer(false)}>
          {search ? "Don't send" : 'Deny'}
        </Button>
      </div>
    </div>
  )
}
