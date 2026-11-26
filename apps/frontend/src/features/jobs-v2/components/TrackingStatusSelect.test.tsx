import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { TrackingStatusSelect } from './TrackingStatusSelect'
import { applicationApi } from '@/entities/application/api'

vi.mock('@/entities/application/api', () => ({
  applicationApi: {
    getByJob: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    generateRejectionAnalysis: vi.fn(),
    rejectionInsights: vi.fn(),
  },
}))

const sampleApplication = {
  id: 'app-1',
  job_id: 'job-1',
  status: 'applied',
  applied_at: null,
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

function renderSelect(jobId = 'job-1') {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={qc}>
      <TrackingStatusSelect jobId={jobId} />
    </QueryClientProvider>
  )
}

describe('TrackingStatusSelect', () => {
  it('updates the status when a new option is picked', async () => {
    vi.mocked(applicationApi.getByJob).mockResolvedValue(sampleApplication as never)
    vi.mocked(applicationApi.update).mockResolvedValue({ ...sampleApplication, status: 'expired' } as never)
    const user = userEvent.setup()
    renderSelect()

    const trigger = await screen.findByRole('combobox')
    trigger.focus()
    await user.keyboard('{ArrowDown}')
    await user.click(await screen.findByRole('option', { name: 'expired' }))

    await waitFor(() => {
      expect(applicationApi.update).toHaveBeenCalledWith('app-1', { status: 'expired' })
    })
  })

  it('creates an application and marks it expired when none exists', async () => {
    vi.mocked(applicationApi.getByJob).mockRejectedValue(new Error('Not found'))
    vi.mocked(applicationApi.create).mockResolvedValue(sampleApplication as never)
    vi.mocked(applicationApi.update).mockResolvedValue({ ...sampleApplication, status: 'expired' } as never)
    const user = userEvent.setup()
    renderSelect()

    await user.click(await screen.findByRole('button', { name: /mark expired/i }))

    await waitFor(() => {
      expect(applicationApi.create).toHaveBeenCalledWith('job-1', undefined)
    })
    await waitFor(() => {
      expect(applicationApi.update).toHaveBeenCalledWith('app-1', { status: 'expired' })
    })
  })

  it('shows a loading placeholder while resolving the application', () => {
    vi.mocked(applicationApi.getByJob).mockReturnValue(new Promise(() => {}) as never)
    renderSelect()
    expect(screen.getByText(/loading/i)).toBeInTheDocument()
  })

  it('renders a disabled "Not applied" select instead of a button with emptyMode=placeholder', async () => {
    vi.mocked(applicationApi.getByJob).mockRejectedValue(new Error('Not found'))
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    })
    render(
      <QueryClientProvider client={qc}>
        <TrackingStatusSelect jobId="job-1" emptyMode="placeholder" />
      </QueryClientProvider>,
    )

    const trigger = await screen.findByRole('combobox', { name: 'Tracking status' })
    expect(trigger).toBeDisabled()
    expect(trigger).toHaveTextContent('Not applied')
    expect(screen.queryByRole('button', { name: /mark expired/i })).not.toBeInTheDocument()
  })

  it('keeps rendering the inline Mark expired button with the default emptyMode', async () => {
    vi.mocked(applicationApi.getByJob).mockRejectedValue(new Error('Not found'))
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    })
    render(
      <QueryClientProvider client={qc}>
        <TrackingStatusSelect jobId="job-1" emptyMode="button" />
      </QueryClientProvider>,
    )

    expect(await screen.findByRole('button', { name: /mark expired/i })).toBeInTheDocument()
  })

  it('opens the optional rejection dialog before marking rejected and saves the note', async () => {
    vi.mocked(applicationApi.getByJob).mockResolvedValue(sampleApplication as never)
    vi.mocked(applicationApi.update).mockResolvedValue({
      ...sampleApplication,
      status: 'rejected',
      rejection_note: 'We moved forward with others.',
    } as never)
    vi.mocked(applicationApi.generateRejectionAnalysis).mockResolvedValue({
      execution_id: 'exec-1',
      status: 'queued',
      artifact: 'rejection_analysis',
    } as never)
    const user = userEvent.setup()
    renderSelect()

    const trigger = await screen.findByRole('combobox')
    trigger.focus()
    await user.keyboard('{ArrowDown}')
    await user.click(await screen.findByRole('option', { name: 'rejected' }))

    // No PATCH happens until the dialog confirms.
    expect(applicationApi.update).not.toHaveBeenCalled()

    await user.type(
      await screen.findByPlaceholderText(/paste the rejection message/i),
      'We moved forward with others.',
    )
    await user.click(screen.getByRole('button', { name: /confirm rejection/i }))

    await waitFor(() => {
      expect(applicationApi.update).toHaveBeenCalledWith('app-1', {
        status: 'rejected',
        rejection_note: 'We moved forward with others.',
      })
    })
    expect(applicationApi.generateRejectionAnalysis).toHaveBeenCalledWith('app-1')
  })

  it('rejects without analysis-blocking when the message is left empty', async () => {
    vi.mocked(applicationApi.getByJob).mockResolvedValue({
      ...sampleApplication,
      rejection_note: null,
      rejection_analysis: null,
    } as never)
    vi.mocked(applicationApi.update).mockResolvedValue(sampleApplication as never)
    vi.mocked(applicationApi.generateRejectionAnalysis).mockResolvedValue({
      execution_id: 'exec-1',
      status: 'queued',
      artifact: 'rejection_analysis',
    } as never)
    const user = userEvent.setup()
    renderSelect()

    const trigger = await screen.findByRole('combobox')
    trigger.focus()
    await user.keyboard('{ArrowDown}')
    await user.click(await screen.findByRole('option', { name: 'rejected' }))
    await user.click(await screen.findByRole('button', { name: /confirm rejection/i }))

    await waitFor(() => {
      expect(applicationApi.update).toHaveBeenCalledWith('app-1', {
        status: 'rejected',
        rejection_note: null,
      })
    })
    // The analysis still auto-queues: the message is optional, not the run.
    expect(applicationApi.generateRejectionAnalysis).toHaveBeenCalledWith('app-1')
  })

  it('does not change the status when the rejection dialog is cancelled', async () => {
    vi.mocked(applicationApi.getByJob).mockResolvedValue(sampleApplication as never)
    const user = userEvent.setup()
    renderSelect()

    const trigger = await screen.findByRole('combobox')
    trigger.focus()
    await user.keyboard('{ArrowDown}')
    await user.click(await screen.findByRole('option', { name: 'rejected' }))
    await user.click(await screen.findByRole('button', { name: /cancel/i }))

    expect(applicationApi.update).not.toHaveBeenCalled()
    expect(applicationApi.generateRejectionAnalysis).not.toHaveBeenCalled()
  })

  it('treats selecting rejected while already rejected as a no-op', async () => {
    vi.mocked(applicationApi.getByJob).mockResolvedValue({
      ...sampleApplication,
      status: 'rejected',
      rejection_note: null,
      rejection_analysis: null,
    } as never)
    vi.mocked(applicationApi.update).mockResolvedValue(sampleApplication as never)
    const user = userEvent.setup()
    renderSelect()

    const trigger = await screen.findByRole('combobox')
    trigger.focus()
    await user.keyboard('{ArrowDown}')
    await user.click(await screen.findByRole('option', { name: 'rejected' }))

    // Radix Select does not re-emit the active value: no dialog and no PATCH.
    expect(screen.queryByText(/record the application as rejected/i)).not.toBeInTheDocument()
    expect(applicationApi.update).not.toHaveBeenCalled()
    expect(applicationApi.generateRejectionAnalysis).not.toHaveBeenCalled()
  })
})
