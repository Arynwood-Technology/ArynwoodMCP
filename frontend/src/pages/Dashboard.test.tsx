import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { WsMessage } from '../lib/ws'

const socket = vi.hoisted(() => ({
  receive: (() => {}) as (msg: unknown) => void,
  sendApprovalResponse: vi.fn(),
}))
vi.mock('../lib/ws', () => ({
  ChatSocket: class {
    constructor(onMessage: (msg: unknown) => void) { socket.receive = onMessage }
    connect() {}
    disconnect() {}
    send() {}
    sendApprovalResponse = socket.sendApprovalResponse
  },
}))

import { Dashboard } from './Dashboard'

afterEach(() => { vi.unstubAllGlobals(); socket.sendApprovalResponse.mockClear() })

const open = () => {
  const fetchMock = vi.fn<(url: string) => Promise<unknown>>(async () => ({ ok: true, status: 200, json: async () => [] }))
  vi.stubGlobal('fetch', fetchMock)
  render(<MemoryRouter><Dashboard /></MemoryRouter>)
  return fetchMock
}

describe('Dashboard', () => {
  it('asks for the server list once when there are no servers', async () => {
    const fetchMock = open()
    const asked = () => fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/api/servers')).length
    await waitFor(() => expect(asked()).toBeGreaterThan(0))
    await act(() => new Promise(resolve => setTimeout(resolve, 200)))
    expect(asked()).toBe(1)
  })

  it('shows a held search in the small chat and sends the answer', async () => {
    open()
    const msg: WsMessage = {
      type: 'approval_request', request_id: 'r1', tool: 'web_search', tier: 'private_search',
      arguments: { query: 'Velvet Otter' }, reason: 'Private text.',
    }
    act(() => socket.receive(msg))
    fireEvent.click(await screen.findByRole('button', { name: "Don't send" }))
    expect(socket.sendApprovalResponse).toHaveBeenCalledWith('r1', false)
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
  })
})
