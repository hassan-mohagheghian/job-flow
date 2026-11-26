'use client'

import { useState, useRef, useEffect } from 'react'
import { Button } from '@/shared/ui/button'
import { Textarea } from '@/shared/ui/textarea'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/ui/dialog'
import { DEBOUNCE_DELAY } from '@/shared/config/constants'

interface RejectionNoteDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  onConfirm: (message: string) => void
  /** Pre-fills the textarea (edit mode). */
  initialMessage?: string
  isPending?: boolean
}

/**
 * Optional rejection-message capture shown when the user marks an
 * application as rejected. Pasting the recruiter email / cause is optional —
 * confirming without a note still records the status (the analysis then
 * reasons from the tracked context).
 */
export function RejectionNoteDialog({ open, onOpenChange, onConfirm, initialMessage, isPending }: RejectionNoteDialogProps) {
  const [message, setMessage] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (open) {
      setMessage(initialMessage ?? '')
      setTimeout(() => textareaRef.current?.focus(), DEBOUNCE_DELAY)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open])

  const handleConfirm = () => {
    onConfirm(message.trim())
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
      e.preventDefault()
      handleConfirm()
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Rejected</DialogTitle>
          <DialogDescription>
            Record the application as rejected. Optionally paste the rejection message
            (email / note) so the AI cause analysis knows what happened.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-2">
          <Textarea
            ref={textareaRef}
            placeholder="Paste the rejection message or your own note (optional)…"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            onKeyDown={handleKeyDown}
            rows={5}
            className="text-xs"
          />
          <p className="text-2xs text-muted-foreground">
            A rejection-cause analysis with preparation hints runs automatically. Press{' '}
            <kbd className="px-1 py-0.5 rounded bg-muted text-foreground text-2xs font-mono">Ctrl+Enter</kbd> to confirm.
          </p>
        </div>
        <DialogFooter>
          <Button variant="ghost" size="sm" onClick={() => onOpenChange(false)} disabled={isPending}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            size="sm"
            onClick={handleConfirm}
            disabled={isPending}
          >
            {isPending ? 'Saving…' : 'Confirm rejection'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
