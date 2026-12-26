import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ApprovalCard } from './ApprovalCard'

describe('ApprovalCard', () => {
  it('shows a held search word for word, with why, and sends the answer', () => {
    const onAnswer = vi.fn()
    render(<ApprovalCard assistantName="Arynwood" onAnswer={onAnswer} request={{
      requestId: 'r', tool: 'web_search', tier: 'private_search', arguments: { query: 'Velvet Otter 48213' },
      reason: 'This search contains private text: "Velvet Otter".',
    }} />)
    const card = screen.getByRole('alertdialog', { name: 'This search would send private text' })
    expect(card).toHaveTextContent('Velvet Otter 48213')
    expect(card).toHaveTextContent('This search contains private text')
    fireEvent.click(screen.getByRole('button', { name: "Don't send" }))
    expect(onAnswer).toHaveBeenLastCalledWith(false)
    fireEvent.click(screen.getByRole('button', { name: 'Send this search' }))
    expect(onAnswer).toHaveBeenLastCalledWith(true)
  })

  it('still names the tool and its tier for a tool call', () => {
    render(<ApprovalCard assistantName="Arynwood" onAnswer={() => {}} request={{
      requestId: 'r', tool: 'delete_track', server: 'kdenlive', tier: 'destructive', arguments: { track: 2 },
    }} />)
    const card = screen.getByRole('alertdialog', { name: 'Approval needed' })
    expect(card).toHaveTextContent('kdenlive.delete_track')
    expect(card).toHaveTextContent('destructive')
    expect(screen.getByRole('button', { name: 'Approve' })).toBeInTheDocument()
  })
})
