import { useEffect, useId, useState, type ReactNode } from 'react'
import { checkLink } from '../../lib/linkCheck'

const LINK = 'text-accent underline decoration-accent/40 underline-offset-2 hover:decoration-accent'

function siteOf(href: string) {
  try {
    return new URL(href, window.location.href).host || href.split(':')[0]
  } catch {
    return 'an unknown site'
  }
}

/** A link in a reply.
 *
 *  Opening a link sends its whole address to the site it names. A web page or document the model read can tell
 *  it to write private text into that address, so the backend compares the address with the owner's private
 *  text first (chat.check_links). Until it says the address is clear, this is a button that shows the address
 *  and asks. It isn't an <a> then, so a middle click, a drag or the browser looking the site up early can't
 *  send anything either.
 *
 *  `conversationId` is null while a reply is still arriving: its links are checked once it is saved. */
export function ReplyLink({ href, conversationId, picture, children }: {
  href?: string; conversationId: number | null; picture?: boolean; children?: ReactNode
}) {
  const [result, setResult] = useState<{ of: string; found: string[] | null } | null>(null)
  const [openFor, setOpenFor] = useState<string | null>(null)
  const panel = useId()
  const current = `${conversationId} ${href}`

  useEffect(() => {
    if (!href || conversationId == null) return
    let live = true
    void checkLink(conversationId, href).then(found => { if (live) setResult({ of: `${conversationId} ${href}`, found }) })
    return () => { live = false }
  }, [href, conversationId])

  if (!href) return <span>{children}</span>
  const checked = result?.of === current ? result : null
  if (checked?.found?.length === 0) {
    // target="_blank" keeps this single-page app open instead of navigating it away.
    return <a href={href} title={href} target="_blank" rel="noopener noreferrer" className={LINK}>{children}</a>
  }

  const shown = openFor === current
  const button = 'cursor-pointer border-none bg-transparent p-0 text-left font-[inherit] ' + LINK
  const toggle = () => setOpenFor(shown ? null : current)
  return (
    <>
      {/* A picture in a link has its own button, and a button can't hold another. */}
      {picture && <>{children} </>}
      <button type="button" className={button} aria-expanded={shown} aria-controls={shown ? panel : undefined} onClick={toggle}>
        {picture ? `Link to ${siteOf(href)}` : children}
      </button>
      {!!checked?.found?.length && (
        <span className="ml-1 rounded bg-yellow-400/22 px-1 text-[10px] font-semibold text-warning">private text in link</span>
      )}
      {/* Spans, not divs: Markdown puts links inside a paragraph. */}
      {shown && (
        <span id={panel} className="my-1.5 flex flex-col items-start gap-1.5 rounded-md border border-border bg-surface px-3 py-2.5 text-xs">
          <span className="font-semibold">
            {checked?.found?.length ? `This link would send private text to ${siteOf(href)}`
              : checked ? "This link couldn't be checked for private text"
              : conversationId == null ? 'Links are checked when the reply is finished'
              : 'Checking this link…'}
          </span>
          {!!checked?.found?.length && <span>From your notes, files or messages: {checked.found.slice(0, 6).map(w => `“${w}”`).join(', ')}{checked.found.length > 6 ? ' and more' : ''}.</span>}
          <span className="break-all font-mono text-muted">{href}</span>
          <span className="text-muted">Opening it sends this whole address to that site.</span>
          {checked && <a href={href} target="_blank" rel="noopener noreferrer" className={LINK}>Open anyway</a>}
        </span>
      )}
    </>
  )
}
