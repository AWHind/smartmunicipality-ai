import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import WastePage from '@/app/dashboard/waste/page'
import { getAuthMode } from '@/lib/auth-mode'

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockReset()
})

describe('waste page', () => {
  it('states that waste segmentation is unsupported and never calls the API', () => {
    render(<WastePage />)
    expect(screen.getByTestId('waste-unsupported')).toHaveTextContent(/not available/i)
    expect(screen.getByTestId('waste-unsupported')).toHaveTextContent('TASK_NOT_SUPPORTED')
    expect(screen.queryByRole('button', { name: /analyze/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /open road damage analysis/i })).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })
})

describe('auth mode', () => {
  it('defaults to Supabase and only accepts the explicit value "local"', () => {
    vi.stubEnv('AUTH_MODE', '')
    expect(getAuthMode()).toBe('supabase')
    vi.stubEnv('AUTH_MODE', 'Local ')
    expect(getAuthMode()).toBe('local')
    vi.stubEnv('AUTH_MODE', 'none')
    expect(getAuthMode()).toBe('supabase')
  })
})
