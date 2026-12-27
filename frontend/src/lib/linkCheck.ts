import { request } from './api'

/** What the backend found in a link's address: the owner's private words in it, or [] for none. */
type Found = string[] | null // null: it couldn't be checked

const known = new Map<string, Promise<Found>>()
let waiting: { conversation: number; url: string; done: (found: Found) => void }[] = []
let timer: ReturnType<typeof setTimeout> | null = null

const BATCH = 100 // MAX_LINKS_CHECKED in backend/routers/chat.py

async function send() {
  timer = null
  const batch = waiting
  waiting = []
  for (const conversation of new Set(batch.map(w => w.conversation))) {
    const mine = batch.filter(w => w.conversation === conversation)
    for (let i = 0; i < mine.length; i += BATCH) {
      const part = mine.slice(i, i + BATCH)
      const links = await request<{ links: Record<string, string[]> }>('/chat/links/check', {
        method: 'POST', body: JSON.stringify({ conversation_id: conversation, urls: part.map(w => w.url) }),
      }).then(r => r.links, () => null)
      for (const w of part) {
        const found = links?.[w.url]
        if (!Array.isArray(found)) known.delete(key(w.conversation, w.url)) // ask again next time
        w.done(Array.isArray(found) ? found : null)
      }
    }
  }
}

const key = (conversation: number, url: string) => `${conversation} ${url}`

/** Ask whether an address in a conversation's reply carries private text. Links asked about together, as when a
 *  conversation opens, go in one request; each answer is remembered while the app is open. */
export function checkLink(conversation: number, url: string): Promise<Found> {
  const k = key(conversation, url)
  let answer = known.get(k)
  if (!answer) {
    answer = new Promise(done => { waiting.push({ conversation, url, done }) })
    known.set(k, answer)
    timer ??= setTimeout(() => void send(), 30)
  }
  return answer
}
