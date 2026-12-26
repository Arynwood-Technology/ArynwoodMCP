import { useState } from 'react'
import { ImageOff } from 'lucide-react'
import { Button } from '../ui'
import { apiUrl } from '../../lib/api'

function siteOf(src: string) {
  try {
    return new URL(src).host || 'an unknown site'
  } catch {
    return 'this app'
  }
}

/** A picture in a reply, which loads only when the owner asks for it.
 *
 *  Loading a picture sends its whole address to the site that holds it. A web page or document the
 *  model read can tell it to write private text into that address, so a picture that loaded by itself
 *  would send your notes to a stranger with no click. No address is exempt, this app's own included:
 *  some of its GET routes pass a query on to the internet. The full address is always shown, because
 *  it is what the click sends. */
export function ReplyImage({ src, alt }: { src?: string; alt?: string }) {
  const [asked, setAsked] = useState<string | null>(null)
  if (!src) return <span>{alt}</span>
  if (asked === src) {
    return <img src={apiUrl(src)} alt={alt ?? ''} referrerPolicy="no-referrer" className="my-1.5 max-w-full rounded-md" />
  }
  // Spans, not divs: Markdown puts pictures inside a paragraph.
  return (
    <span className="my-1.5 flex flex-col items-start gap-1.5 rounded-md border border-border bg-surface2 px-3 py-2.5 text-xs">
      <span className="flex items-center gap-1.5 font-semibold">
        <ImageOff size={14} aria-hidden="true" /> Picture from {siteOf(src)}, not loaded
      </span>
      {alt && <span>{alt}</span>}
      <span className="break-all font-mono text-muted">{src}</span>
      <span className="text-muted">Loading it sends this whole address to that site. Don't load it if the address holds something private.</span>
      <Button size="sm" onClick={e => {
        // A picture can sit inside a link; asking for the picture must not open the link too.
        e.preventDefault()
        e.stopPropagation()
        setAsked(src)
      }}>Load picture</Button>
    </span>
  )
}
