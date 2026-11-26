import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'
import { TooltipProvider } from '@/shared/ui/tooltip'
import { JobTimeline } from './JobTimeline'
import type { JobTimelineDay } from '@/entities/job/types'

const days: JobTimelineDay[] = [
  { date: '2026-08-19', count: 3, apply_count: 2 },
  { date: '2026-08-18', count: 5, apply_count: 0 },
  { date: '2026-07-30', count: 4 },
]

function renderTimeline(days: JobTimelineDay[]) {
  return render(
    <TooltipProvider>
      <JobTimeline days={days} />
    </TooltipProvider>,
  )
}

describe('JobTimeline', () => {
  it('renders the header', () => {
    renderTimeline(days)
    expect(screen.getByText('Jobs added')).toBeInTheDocument()
  })

  it('uses a wide, responsive timeline column', () => {
    renderTimeline(days)
    const panel = screen.getByRole('complementary')
    expect(panel).toHaveClass('w-40', 'xl:w-48')
    expect(panel).not.toHaveClass('w-24')
  })

  it('renders a row per day with the count', () => {
    renderTimeline(days)
    expect(screen.getByText('Aug 19')).toBeInTheDocument()
    expect(screen.getByText('Aug 18')).toBeInTheDocument()
    expect(screen.getByText('Jul 30')).toBeInTheDocument()
    expect(screen.getByText('3')).toBeInTheDocument()
    expect(screen.getByText('5')).toBeInTheDocument()
    expect(screen.getByText('4')).toBeInTheDocument()
  })

  it('inserts a month divider when the month changes', () => {
    renderTimeline(days)
    expect(screen.getByText('Aug 2026')).toBeInTheDocument()
    expect(screen.getByText('Jul 2026')).toBeInTheDocument()
  })

  it('does not repeat a month divider within the same month', () => {
    renderTimeline(days)
    expect(screen.getAllByText('Aug 2026')).toHaveLength(1)
  })

  it('shows an empty state when there are no days', () => {
    renderTimeline([])
    expect(screen.getByText('No jobs yet')).toBeInTheDocument()
  })

  it('shows an apply icon instead of apply text when the day has applied jobs', () => {
    renderTimeline(days)
    expect(screen.getByLabelText('2 applied')).toBeInTheDocument()
    expect(screen.queryByLabelText('0 applied')).not.toBeInTheDocument()
    expect(screen.queryByText(/apply\)/)).not.toBeInTheDocument()
  })

  it('shows jobs and applied counts in the row tooltip', async () => {
    const user = userEvent.setup()
    renderTimeline(days)
    await user.hover(screen.getByText('Aug 19'))
    expect(await screen.findByText('3 jobs · 2 applied')).toBeInTheDocument()
  })

  it('shows zero applied count in the tooltip when the day has none', async () => {
    const user = userEvent.setup()
    renderTimeline(days)
    await user.hover(screen.getByText('Aug 18'))
    expect(await screen.findByText('5 jobs · 0 applied')).toBeInTheDocument()
  })
})