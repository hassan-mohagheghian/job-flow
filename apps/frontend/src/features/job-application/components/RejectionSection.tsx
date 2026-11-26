'use client'

import { useState, useCallback, useEffect, useRef } from 'react'
import { CircleNotch, Sparkle, WarningCircle, Lightbulb, CheckCircle } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Button } from '@/shared/ui/button'
import { Badge } from '@/shared/ui/badge'
import type { ApplicationDetail } from '@/entities/application/types'
import {
  useApplicationByJobQuery,
  useGenerateRejectionAnalysisMutation,
  useUpdateApplicationMutation,
} from '@/entities/application/hooks'
import { useApplicationGeneration } from '../hooks/useApplicationGeneration'
import { RejectionNoteDialog } from './RejectionNoteDialog'

function causeBadgeClass(category: string): string {
  if (category === 'unknown_or_unclear' || category === 'process_or_volume' || category === 'posting_side') {
    return 'bg-slate-500/10 text-slate-400 border-slate-500/20'
  }
  if (category === 'skills_match' || category === 'experience_level' || category === 'performance_at_interview') {
    return 'bg-amber-500/10 text-amber-500 border-amber-500/20'
  }
  return 'bg-rose-500/10 text-rose-500 border-rose-500/20'
}

function DetailList({ title, items, numbered }: { title: string; items: string[]; numbered?: boolean }) {
  if (!items.length) return null
  return (
    <div className="space-y-1">
      <p className="text-2xs font-medium text-muted-foreground uppercase tracking-wide">{title}</p>
      <ul className="space-y-1">
        {items.map((item, i) => (
          <li key={i} className="text-xs text-foreground flex gap-1.5">
            <span className="text-muted-foreground shrink-0">{numbered ? `${i + 1}.` : '•'}</span>
            <span className="min-w-0">{item}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

interface RejectionSectionProps {
  application: ApplicationDetail
}

export function RejectionSection({ application }: RejectionSectionProps) {
  const { rejection_analysis: analysis, rejection_note: note } = application
  const generate = useGenerateRejectionAnalysisMutation()
  const updateApplication = useUpdateApplicationMutation()
  const { generation } = useApplicationGeneration(application.id)
  const [noteOpen, setNoteOpen] = useState(false)
  // The SSE hook reports every execution of this application (roadmap /
  // documents too); only completion of an analysis queued by this section
  // toasts here — the workspace shows the shared progress card otherwise.
  const queuedRef = useRef(false)

  const analyzing = (generation?.status === 'running' && queuedRef.current) || generate.isPending

  // New analysis arrives on the existing application query once SSE reports completion.
  useEffect(() => {
    if (!queuedRef.current) return
    if (generation?.status === 'completed') {
      toast.success('Rejection analysis ready')
      queuedRef.current = false
    }
    if (generation?.status === 'failed') {
      toast.error(generation.error || 'Rejection analysis failed')
      queuedRef.current = false
    }
  }, [generation?.status, generation?.error])

  const handleGenerate = useCallback(() => {
    queuedRef.current = true
    generate.mutate(application.id, {
      onError: () => {
        queuedRef.current = false
        toast.error('Failed to queue rejection analysis')
      },
    })
  }, [application.id, generate])

  const handleSaveNote = useCallback(
    (message: string) => {
      setNoteOpen(false)
      updateApplication.mutate(
        {
          applicationId: application.id,
          data: { rejection_note: message || null },
        },
        {
          onError: () => toast.error('Failed to save the rejection message'),
        },
      )
    },
    [application.id, updateApplication],
  )

  return (
    <div className="space-y-3">
      <div className="rounded-md border border-border/60 bg-background/40 p-2.5 space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <p className="text-2xs font-medium text-muted-foreground uppercase tracking-wide">
            Rejection message (optional)
          </p>
          <Button variant="ghost" size="sm" className="h-6 px-2 text-2xs" onClick={() => setNoteOpen(true)}>
            {note ? 'Edit message' : 'Add message'}
          </Button>
        </div>
        {note ? (
          <blockquote className="text-xs text-foreground whitespace-pre-wrap border-l-2 border-border pl-2">
            {note}
          </blockquote>
        ) : (
          <p className="text-xs text-muted-foreground">
            No rejection message saved — paste it for a sharper cause analysis.
          </p>
        )}
      </div>

      {analyzing && (
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <CircleNotch className="w-4 h-4 animate-spin" />
          Analyzing the rejection cause…{generation?.currentStep ? ` (${generation.currentStep})` : ''}
        </div>
      )}

      {!analyzing && !analysis && (
        <div className="flex flex-col items-center gap-2 py-3 text-center">
          <WarningCircle className="w-6 h-6 text-muted-foreground/60" />
          <p className="text-xs text-muted-foreground">
            No cause analysis yet. Run it to learn the likely cause and get preparation hints.
          </p>
          <Button variant="outline" size="sm" className="gap-1.5 h-7 text-xs" onClick={handleGenerate}>
            <Sparkle className="w-3.5 h-3.5" />
            Analyze cause
          </Button>
        </div>
      )}

      {!analyzing && analysis?.payload && (
        <div className="space-y-3">
          <div className="flex items-center gap-2 flex-wrap">
            <Badge variant="outline" className={`text-2xs capitalize ${causeBadgeClass(analysis.cause_category)}`}>
              {analysis.payload.primary_cause?.label || analysis.cause_category.replace(/_/g, ' ')}
            </Badge>
            {typeof analysis.payload.primary_cause?.confidence === 'number' && (
              <span className="text-2xs text-muted-foreground">
                Confidence {Math.round(analysis.payload.primary_cause.confidence * 100)}%
              </span>
            )}
            {analysis.generated_at && (
              <span className="text-2xs text-muted-foreground">· analyzed {analysis.generated_at.slice(0, 10)}</span>
            )}
            <Button
              variant="outline"
              size="sm"
              className="ml-auto h-6 px-2 gap-1 text-2xs"
              onClick={handleGenerate}
              disabled={generate.isPending}
            >
              <Sparkle className="w-3 h-3" />
              Re-analyze
            </Button>
          </div>

          {analysis.payload.summary && (
            <p className="text-xs text-foreground leading-relaxed">{analysis.payload.summary}</p>
          )}

          <DetailList title="Evidence" items={analysis.payload.primary_cause?.evidence || []} />

          {analysis.payload.primary_cause?.category === 'unknown_or_unclear' && (
            <div className="flex items-start gap-1.5 text-2xs text-muted-foreground">
              <CheckCircle className="w-3.5 h-3.5 shrink-0 mt-px" />
              <span>
                Not clearly communicated — hints below focus on improving the demonstrable match.
              </span>
            </div>
          )}

          <DetailList title="Likely gaps" items={analysis.payload.gaps || []} />

          <div className="space-y-1">
            <p className="text-2xs font-medium text-muted-foreground uppercase tracking-wide flex items-center gap-1">
              <Lightbulb className="w-3.5 h-3.5" /> Preparation hints
            </p>
            <DetailList title="" items={analysis.payload.preparation_hints || []} numbered />
          </div>
        </div>
      )}

      <RejectionNoteDialog
        open={noteOpen}
        onOpenChange={setNoteOpen}
        initialMessage={note ?? ''}
        onConfirm={handleSaveNote}
        isPending={updateApplication.isPending}
      />
    </div>
  )
}

/**
 * Drawer wrapper: resolves the application by job and renders the rejection
 * section only while the tracking status is `rejected`.
 */
export function JobRejectionSection({ jobId }: { jobId: string }) {
  const { data: application } = useApplicationByJobQuery(jobId)
  if (!application || application.status !== 'rejected') return null
  return <RejectionSection application={application} />
}
