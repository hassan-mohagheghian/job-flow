import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import '@testing-library/jest-dom'
import { RejectionNoteDialog } from './RejectionNoteDialog'

beforeEach(() => {
  vi.clearAllMocks()
})

function renderDialog(open = true, onConfirm = vi.fn(), initialMessage?: string) {
  const onOpenChange = vi.fn()
  render(
    <RejectionNoteDialog
      open={open}
      onOpenChange={onOpenChange}
      onConfirm={onConfirm}
      initialMessage={initialMessage}
    />,
  )
  return { onConfirm, onOpenChange }
}

describe('RejectionNoteDialog', () => {
  it('renders nothing when closed', () => {
    renderDialog(false)
    expect(screen.queryByTitle(/rejected/i)).not.toBeInTheDocument()
  })

  it('submits the trimmed message on confirm', () => {
    const { onConfirm } = renderDialog()
    const textarea = screen.getByPlaceholderText(/paste the rejection message/i)
    fireEvent.change(textarea, { target: { value: '  We moved forward with others.  ' } })
    fireEvent.click(screen.getByRole('button', { name: /confirm rejection/i }))
    expect(onConfirm).toHaveBeenCalledWith('We moved forward with others.')
  })

  it('submits an empty message — the note is optional', () => {
    const { onConfirm } = renderDialog()
    fireEvent.click(screen.getByRole('button', { name: /confirm rejection/i }))
    expect(onConfirm).toHaveBeenCalledWith('')
  })

  it('submits with Ctrl+Enter', () => {
    const { onConfirm } = renderDialog()
    const textarea = screen.getByPlaceholderText(/paste the rejection message/i)
    fireEvent.keyDown(textarea, { key: 'Enter', ctrlKey: true })
    expect(onConfirm).toHaveBeenCalledWith('')
  })

  it('cancels without submitting', () => {
    const { onConfirm, onOpenChange } = renderDialog()
    fireEvent.click(screen.getByRole('button', { name: /cancel/i }))
    expect(onConfirm).not.toHaveBeenCalled()
    expect(onOpenChange).toHaveBeenCalledWith(false)
  })

  it('pre-fills the message in edit mode', () => {
    renderDialog(true, vi.fn(), 'Not a fit.')
    expect(screen.getByDisplayValue('Not a fit.')).toBeInTheDocument()
  })
})
