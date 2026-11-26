'use client'

import { CircleNotch, Lightbulb } from '@phosphor-icons/react'
import { Button } from '@/shared/ui/button'
import { Badge } from '@/shared/ui/badge'
import {
  useRejectionInsightsQuery,
} from '@/entities/application/hooks'
import type { RejectionInsights } from '@/entities/application/types'

/**
 * Dashboard panel aggregating the AI rejection-cause analyses: how many
 * rejected applications were analyzed, the top causes and the most recent
 * analyses with their summaries and first preparation hint.
 */
export function RejectionInsightsPanel() {
  const { data, isLoading, isError, refetch } = useRejectionInsightsQuery()

  return (
    <section className="rounded-lg border bg-card p-4 shadow-sm" data-testid="rejection-insights-panel">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="text-sm font-medium">Rejection insights</h2>
        <span className="text-2xs text-muted-foreground">
          {data ? `${data.rejected_total} rejected · ${data.analyzed_total} analyzed` : ''}
        </span>
      </div>

      {isError && (
        <div className="p-4 text-center text-sm" role="alert">
          <p className="text-destructive">Unable to load rejection insights.</p>
          <button type="button" className="mt-2 text-xs underline underline-offset-2" onClick={() => refetch()}>
            Retry
          </button>
        </div>
      )}

      {isLoading && !data && (
        <div className="flex items-center justify-center py-10" data-testid="rejection-insights-loading">
          <CircleNotch className="w-5 h-5 animate-spin text-muted-foreground" />
        </div>
      )}

      {data && data.rejected_total > 0 && <RejectionInsightsContent data={data} />}
      {data && data.rejected_total === 0 && (
        <p className="py-6 text-center text-xs text-muted-foreground">
          No rejected applications yet — when you mark one as rejected, its
          cause analysis appears in this panel.
        </p>
      )}
    </section>
  )
}

function RejectionInsightsContent({ data }: { data: RejectionInsights }) {
  const maxCount = Math.max(1, ...data.top_causes.map((c) => c.count))
  return (
    <div className="space-y-4">
      {data.top_causes.length > 0 && (
        <div className="space-y-1.5" data-testid="rejection-top-causes">
          {data.top_causes.map((cause) => (
            <div key={cause.category} className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground w-44 truncate" title={cause.label}>
                {cause.label || cause.category.replace(/_/g, ' ')}
              </span>
              <div className="h-2 flex-1 rounded-full bg-muted overflow-hidden">
                <div
                  className="h-full rounded-full bg-rose-500/70"
                  style={{ width: `${(cause.count / maxCount) * 100}%` }}
                />
              </div>
              <span className="text-2xs text-muted-foreground w-5 text-right">{cause.count}</span>
            </div>
          ))}
        </div>
      )}

      <div className="space-y-2" data-testid="rejection-recent">
        {data.recent.map((item) => (
          <div key={item.application_id} className="rounded-md border border-border/40 p-2.5 space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-medium text-foreground truncate">
                {item.job_title || 'Untitled'}{item.company ? ` · ${item.company}` : ''}
              </span>
              <Badge variant="outline" className="text-2xs capitalize">
                {item.cause_label || item.cause_category.replace(/_/g, ' ')}
              </Badge>
              {item.primary_cause_label && (
                <span className="text-2xs text-muted-foreground truncate">{item.primary_cause_label}</span>
              )}
            </div>
            {item.summary && <p className="text-xs text-muted-foreground">{item.summary}</p>}
            {item.first_hint && (
              <p className="text-xs text-foreground flex items-start gap-1.5">
                <Lightbulb className="w-3.5 h-3.5 shrink-0 mt-px text-muted-foreground" />
                <span className="min-w-0">{item.first_hint}</span>
              </p>
            )}
          </div>
        ))}
      </div>

      {data.rejected_total > data.analyzed_total && (
        <p className="text-2xs text-muted-foreground">
          {data.rejected_total - data.analyzed_total} of {data.rejected_total} rejected applications have no
          cause analysis yet — run it from the application&apos;s Rejection section.
        </p>
      )}
    </div>
  )
}
