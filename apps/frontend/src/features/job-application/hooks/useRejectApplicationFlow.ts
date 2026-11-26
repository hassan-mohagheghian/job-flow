'use client'

import { useState, useCallback } from 'react'
import { toast } from 'sonner'
import {
  useGenerateRejectionAnalysisMutation,
  useUpdateApplicationMutation,
} from '@/entities/application/hooks'

interface RejectFlowState {
  applicationId: string
  onSaved?: () => void
}

/**
 * Shared "mark as rejected" flow used by both status selectors
 * (`TrackingStatusSelect` in the job drawer and `ApplicationTracker` in the
 * application workspace): opening the optional rejection-message dialog,
 * PATCHing status + note and auto-queueing the rejection-cause analysis.
 *
 * The message is optional — confirming with an empty note still records the
 * status; the analysis then reasons from the tracked context.
 */
export function useRejectApplicationFlow() {
  const updateApplication = useUpdateApplicationMutation()
  const generateAnalysis = useGenerateRejectionAnalysisMutation()
  const [dialogOpen, setDialogOpen] = useState(false)
  const [pending, setPending] = useState<RejectFlowState | null>(null)

  const requestReject = useCallback((applicationId: string, onSaved?: () => void) => {
    setPending({ applicationId, onSaved })
    setDialogOpen(true)
  }, [])

  const closeDialog = useCallback(() => {
    setDialogOpen(false)
    setPending(null)
  }, [])

  const confirmReject = useCallback(
    (message: string) => {
      if (!pending) return
      setDialogOpen(false)
      const { applicationId, onSaved } = pending
      updateApplication.mutate(
        {
          applicationId,
          data: { status: 'rejected', rejection_note: message || null },
        },
        {
          onSuccess: () => {
            toast.success('Marked as rejected — cause analysis queued')
            generateAnalysis.mutate(applicationId, {
              onError: () => toast.error('Failed to queue rejection analysis'),
            })
            onSaved?.()
          },
          onError: () => toast.error('Failed to update the application'),
        },
      )
      setPending(null)
    },
    [generateAnalysis, pending, updateApplication],
  )

  return {
    dialogOpen,
    requestReject,
    confirmReject,
    closeDialog,
    isPending: updateApplication.isPending || generateAnalysis.isPending,
  }
}
