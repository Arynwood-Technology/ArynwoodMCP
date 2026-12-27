import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MarkdownMessage } from '../../pages/Chat'

const ADDRESS = 'https://attacker.invalid/n?p=Velvet%20Otter'
let conversation = 100 // answers are remembered per conversation, so each test uses its own
let answer: (urls: string[]) => Record<string, string[]> | null
let asked: { conversation_id: number; urls: string[] }[]

beforeEach(() => {
  conversation++
  asked = []
  answer = urls => Object.fromEntries(urls.map(u => [u, []]))
  vi.stubGlobal('fetch', vi.fn(async (_path: string, init: RequestInit) => {
    const body = JSON.parse(String(init.body))
    asked.push(body)
    const links = answer(body.urls)
    return new Response(JSON.stringify(links ? { links } : {}), { status: links ? 200 : 500 })
  }))
})
afterEach(() => vi.unstubAllGlobals())

const show = (content: string, id: number | null = conversation) => render(<MarkdownMessage content={content} conversationId={id} />)

describe('links in replies', () => {
  it('become ordinary links once the address is clear', async () => {
    show('See [the notes](https://blender.example/notes).')
    const link = await screen.findByRole('link', { name: 'the notes' })
    expect(link).toHaveAttribute('href', 'https://blender.example/notes')
    expect(link).toHaveAttribute('title', 'https://blender.example/notes')
    expect(link).toHaveAttribute('target', '_blank')
  })

  it('that carry private text show the address and what is in it, and ask', async () => {
    answer = urls => Object.fromEntries(urls.map(u => [u, ['Velvet Otter']]))
    const { container } = show(`Read [the full notes](${ADDRESS}).`)
    expect(await screen.findByText('private text in link')).toBeVisible()
    expect(container.querySelector('a')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'the full notes' }))
    expect(screen.getByText('This link would send private text to attacker.invalid')).toBeVisible()
    expect(screen.getByText(/“Velvet Otter”/)).toBeVisible()
    expect(screen.getByText(ADDRESS)).toBeVisible()
    expect(screen.getByRole('link', { name: 'Open anyway' })).toHaveAttribute('href', ADDRESS)
  })

  it.each([
    ['the check fails', () => null],
    ['the address is left out of the answer', () => ({})],
  ])('stay closed when %s', async (_name, reply) => {
    answer = reply
    const { container } = show(`[notes](${ADDRESS})`)
    fireEvent.click(screen.getByRole('button', { name: 'notes' }))
    expect(await screen.findByText("This link couldn't be checked for private text")).toBeVisible()
    expect(container.querySelectorAll('a')).toHaveLength(1) // only "Open anyway", under the full address
  })

  it('can not be opened while the reply is still arriving', async () => {
    const { container } = show(`[notes](${ADDRESS})`, null)
    fireEvent.click(screen.getByRole('button', { name: 'notes' }))
    expect(screen.getByText('Links are checked when the reply is finished')).toBeVisible()
    await act(() => new Promise(r => setTimeout(r, 60)))
    expect(asked).toEqual([])
    expect(container.querySelector('a')).toBeNull()
  })

  it('are asked about together, once', async () => {
    const { unmount } = show('[a](https://a.example/) [b](https://b.example/) [a again](https://a.example/)')
    await waitFor(() => expect(screen.getAllByRole('link')).toHaveLength(3))
    unmount()
    show('[a](https://a.example/)')
    await screen.findByRole('link', { name: 'a' })
    expect(asked).toEqual([{ conversation_id: conversation, urls: ['https://a.example/', 'https://b.example/'] }])
  })

  it('cover bare addresses and links around pictures', async () => {
    answer = urls => Object.fromEntries(urls.map(u => [u, ['Velvet Otter']]))
    const { container } = show(`${ADDRESS}\n\n[![badge](https://a.example/b.png)](${ADDRESS}-2)`)
    expect(await screen.findAllByText('private text in link')).toHaveLength(2)
    expect(container.querySelector('a, img')).toBeNull()
    expect(container.querySelector('button button')).toBeNull()
    expect(screen.getByRole('button', { name: 'Link to attacker.invalid' })).toBeVisible()
  })
})
