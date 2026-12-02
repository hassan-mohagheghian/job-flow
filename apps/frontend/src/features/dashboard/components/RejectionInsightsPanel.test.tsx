import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import '@testing-library/jest-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { RejectionInsightsPanel } from './RejectionInsightsPanel'
import { applicationApi } from '@/entities/application/api'
import type { RejectionInsights } from '@/entities/application/types'

vi.mock('@/entities/application/api', () => ({
  applicationApi: {
    rejectionInsights: vi.fn(),
  },
}))

const insights: RejectionInsights = {
  rejected_total: 3,
  analyzed_total: 2,
  top_causes: [{ category: 'skills_match', label: 'Skills not matching', count: 2 }],
  recent: [
    {
      application_id: 'app-b',
      job_id: 'job-b',
      job_title: 'Kafka Engineer',
      company: 'Tech Corp',
      cause_category: 'skills_match',
      cause_label: 'Skills not matching',
      primary_cause_label: 'Missing Kafka skill',
      confidence: 0.6,
      summary: 'Likely rejected due to the missing Kafka skill.',
      first_hint: 'Build a Kafka portfolio project',
      has_message: false,
      generated_at: '2026-10-30T10:00:00+00:00',
    },
  ],
}

beforeEach(() => {
  vi.clearAllMocks()
})

function renderPanel() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <RejectionInsightsPanel />
    </QueryClientProvider>,
  )
}

describe('RejectionInsightsPanel', () => {
  it('renders counts, top causes and recent analyses', async () => {
    vi.mocked(applicationApi.rejectionInsights).mockResolvedValue(insights as never)
    renderPanel()

    await screen.findByTestId('rejection-top-causes')
    expect(screen.getByTestId('rejection-insights-panel')).toContainElement(
      screen.getByTestId('rejection-top-causes'),
    )
    expect(screen.getByText('3 rejected · 2 analyzed')).toBeInTheDocument()
    expect(
      within(screen.getByTestId('rejection-top-causes')).getByText('Skills not matching'),
    ).toBeInTheDocument()
    expect(screen.getByText('Kafka Engineer · Tech Corp')).toBeInTheDocument()
    expect(screen.getByText('Missing Kafka skill')).toBeInTheDocument()
    expect(screen.getByText(/Likely rejected due to the missing Kafka skill\./)).toBeInTheDocument()
    expect(screen.getByText('Build a Kafka portfolio project')).toBeInTheDocument()
    expect(screen.getByText(/1 of 3 rejected applications have no cause analysis yet/)).toBeInTheDocument()
  })

  it('shows the empty state without rejected applications', async () => {
    vi.mocked(applicationApi.rejectionInsights).mockResolvedValue({
      rejected_total: 0,
      analyzed_total: 0,
      top_causes: [],
      recent: [],
    } as never)
    renderPanel()
    expect(await screen.findByText(/No rejected applications yet/)).toBeInTheDocument()
    expect(screen.queryByTestId('rejection-top-causes')).not.toBeInTheDocument()
  })

  it('shows an error message with retry', async () => {
    vi.mocked(applicationApi.rejectionInsights).mockRejectedValue(new Error('boom') as never)
    renderPanel()
    expect(await screen.findByRole('alert')).toHaveTextContent(/Unable to load rejection insights/i)
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })

  it('refetches on retry', async () => {
    vi.mocked(applicationApi.rejectionInsights).mockRejectedValueOnce(new Error('boom') as never)
    vi.mocked(applicationApi.rejectionInsights).mockResolvedValueOnce(insights as never)
    renderPanel()
    await screen.findByRole('alert')
    screen.getByRole('button', { name: 'Retry' }).click()
    await waitFor(() => {
      expect(applicationApi.rejectionInsights).toHaveBeenCalledTimes(2)
    })
  })
})
