import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { RejectionSection } from './RejectionSection'
import { applicationApi } from '@/entities/application/api'
import type { ApplicationDetail, RejectionAnalysis } from '@/entities/application/types'

vi.mock('@/entities/application/api', () => ({
  applicationApi: {
    getByJob: vi.fn(),
    update: vi.fn(),
    generateRejectionAnalysis: vi.fn(),
    rejectionInsights: vi.fn(),
  },
}))

vi.mock('sonner', () => ({
  toast: { success: vi.fn(), error: vi.fn() },
}))

vi.mock('../hooks/useApplicationGeneration', () => ({
  useApplicationGeneration: () => ({ generation: null }),
}))

const analysis: RejectionAnalysis = {
  id: 'rej-1',
  application_id: 'app-1',
  payload: {
    summary: 'Likely rejected due to the missing Kafka skill.',
    primary_cause: {
      category: 'skills_match',
      label: 'Missing Kafka skill',
      confidence: 0.6,
      evidence: ['No Kafka in profile', 'Job requires Kafka'],
    },
    gaps: ['Kafka', 'Streaming pipelines'],
    preparation_hints: ['Build a Kafka portfolio project', 'Quantify pipeline throughput'],
  },
  cause_category: 'skills_match',
  summary: 'Likely rejected due to the missing Kafka skill.',
  rejection_note: 'We moved forward with others.',
  generated_at: '2026-10-30T10:00:00+00:00',
  created_at: null,
  updated_at: null,
}

const baseApplication: ApplicationDetail = {
  id: 'app-1',
  job_id: 'job-1',
  status: 'rejected',
  applied_at: null,
  rejection_note: null,
  rejection_analysis: null,
  created_at: null,
  updated_at: null,
  status_timeline: [],
  follow_ups: [],
  notes: [],
  documents: [],
}

beforeEach(() => {
  vi.clearAllMocks()
})

function renderSection(app: ApplicationDetail = baseApplication) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <RejectionSection application={app} />
    </QueryClientProvider>,
  )
}

describe('RejectionSection', () => {
  it('shows the empty message + Analyze cause action when nothing exists yet', () => {
    renderSection()
    expect(screen.getByText(/No rejection message saved/)).toBeInTheDocument()
    expect(screen.getByText(/No cause analysis yet/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /analyze cause/i })).toBeInTheDocument()
  })

  it('queues the analysis on Analyze cause', async () => {
    vi.mocked(applicationApi.generateRejectionAnalysis).mockResolvedValue({
      execution_id: 'exec-1',
      status: 'queued',
      artifact: 'rejection_analysis',
    } as never)
    renderSection()
    fireEvent.click(screen.getByRole('button', { name: /analyze cause/i }))
    await waitFor(() => {
      expect(applicationApi.generateRejectionAnalysis).toHaveBeenCalledWith('app-1')
    })
  })

  it('renders the saved rejection message with an edit affordance', () => {
    renderSection({ ...baseApplication, rejection_note: 'We moved forward with others.' })
    expect(screen.getByText('We moved forward with others.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /edit message/i })).toBeInTheDocument()
  })

  it('renders the full analysis details', () => {
    renderSection({ ...baseApplication, rejection_analysis: analysis })
    expect(screen.getByText('Missing Kafka skill')).toBeInTheDocument()
    expect(screen.getByText(/Confidence 60%/)).toBeInTheDocument()
    expect(screen.getByText(/Likely rejected due to the missing Kafka skill\./)).toBeInTheDocument()
    expect(screen.getByText('No Kafka in profile')).toBeInTheDocument()
    expect(screen.getByText('Streaming pipelines')).toBeInTheDocument()
    expect(screen.getByText('Build a Kafka portfolio project')).toBeInTheDocument()
    expect(screen.getByText('Quantify pipeline throughput')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /re-analyze/i })).toBeInTheDocument()
  })

  it('hints the match focus when the cause is unknown', () => {
    renderSection({
      ...baseApplication,
      rejection_analysis: {
        ...analysis,
        cause_category: 'unknown_or_unclear',
        payload: {
          ...analysis.payload,
          primary_cause: {
            ...analysis.payload.primary_cause,
            category: 'unknown_or_unclear',
            label: 'Not clearly communicated',
            confidence: 0.2,
          },
        },
      },
    })
    expect(screen.getByText(/not clearly communicated — hints below/i)).toBeInTheDocument()
  })

  it('saves an edited message through the dialog', async () => {
    vi.mocked(applicationApi.update).mockResolvedValue({
      ...baseApplication,
      rejection_note: 'Too junior.',
    } as never)
    renderSection({ ...baseApplication, rejection_note: 'We moved forward with others.' })
    fireEvent.click(screen.getByRole('button', { name: /edit message/i }))
    fireEvent.change(await screen.findByDisplayValue('We moved forward with others.'), {
      target: { value: 'Too junior.' },
    })
    fireEvent.click(screen.getByRole('button', { name: /confirm rejection/i }))
    await waitFor(() => {
      expect(applicationApi.update).toHaveBeenCalledWith('app-1', {
        rejection_note: 'Too junior.',
      })
    })
  })
})
