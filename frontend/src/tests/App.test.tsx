import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { apiClient } from '@/api/client'
import { AuthProvider } from '@/context/AuthContext'
import { ThemeProvider } from '@/context/ThemeContext'
import { AnalyticsPage } from '@/pages/AnalyticsPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { LoginPage } from '@/pages/LoginPage'

jest.mock('@/api/client', () => ({
  apiClient: {
    get: jest.fn(),
    post: jest.fn(),
    patch: jest.fn(),
    delete: jest.fn(),
  },
}))

const mockedApi = apiClient as unknown as {
  get: jest.Mock
  post: jest.Mock
}

describe('Marketing Lead Intelligence Frontend', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    localStorage.clear()
  })

  it('renders accessible Sign In form and authenticates user', async () => {
    mockedApi.post.mockResolvedValueOnce({
      data: {
        access: 'tok-access',
        refresh: 'tok-refresh',
        active_organization_id: 'org-1',
        user: {
          id: 'u-1',
          email: 'alex@acme.example',
          full_name: 'Alex',
          job_title: 'Admin',
          created_at: '2026-01-01',
          organizations: [
            {
              id: 'org-1',
              name: 'Acme',
              slug: 'acme',
              role: 'ADMIN',
              is_default: true,
              created_at: '2026-01-01',
            },
          ],
        },
      },
    })

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={['/login']}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/" element={<div>Workspace Home</div>} />
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    )

    const emailInput = screen.getByLabelText(/Work Email/i)
    const passwordInput = screen.getByLabelText(/^Password$/i)
    await userEvent.type(emailInput, 'alex@acme.example')
    await userEvent.type(passwordInput, 'StrongPass123!')
    await userEvent.click(screen.getByRole('button', { name: /Sign In/i }))

    await waitFor(() => expect(screen.getByText('Workspace Home')).toBeInTheDocument())
  })

  it('renders Dashboard KPIs and executes natural language search', async () => {
    mockedApi.get.mockImplementation((url: string) => {
      if (url === '/analytics/kpis/') {
        return Promise.resolve({
          data: {
            total_leads: 14,
            unique_companies: 6,
            qualified_leads: 5,
            unqualified_leads: 2,
            duplicate_records: 1,
            total_campaigns: 3,
            total_marketing_sources: 4,
            needs_review_count: 1,
          },
        })
      }
      if (url === '/analytics/distributions/') {
        return Promise.resolve({ data: { by_source: [{ name: 'LinkedIn', count: 8 }] } })
      }
      return Promise.resolve({ data: { results: [] } })
    })

    mockedApi.post.mockResolvedValueOnce({
      data: {
        target: 'leads',
        total_count: 1,
        results: [
          {
            id: 'l-1',
            full_name: 'John',
            company_name: 'ABC Technologies',
            location: 'Chennai',
            lead_status: 'QUALIFIED',
          },
        ],
      },
    })

    render(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>,
    )

    await waitFor(() => expect(screen.getByText('14')).toBeInTheDocument())

    const nlInput = screen.getByLabelText(/Intelligent Natural-Language Search/i)
    await userEvent.type(nlInput, 'Show all leads from Chennai interested in CRM software.')
    await userEvent.click(screen.getByRole('button', { name: /Ask Platform/i }))

    await waitFor(() => expect(screen.getByText('John')).toBeInTheDocument())
  })

  it('hides conversion funnel when conversion_stage data does not exist', async () => {
    mockedApi.get.mockImplementation((url: string) => {
      if (url === '/analytics/kpis/') {
        return Promise.resolve({
          data: {
            total_leads: 5,
            unique_companies: 2,
            qualified_leads: 2,
            unqualified_leads: 1,
            duplicate_records: 0,
            total_campaigns: 1,
            total_marketing_sources: 2,
          },
        })
      }
      if (url === '/analytics/distributions/') {
        return Promise.resolve({
          data: {
            by_location: [],
            by_industry: [],
            by_company: [],
            by_source: [],
            by_status: [],
            by_campaign: [],
          },
        })
      }
      if (url === '/analytics/trends/') {
        return Promise.resolve({ data: { monthly_trends: [] } })
      }
      if (url === '/analytics/funnel/') {
        return Promise.resolve({ data: { available: false, stages: [] } })
      }
      return Promise.resolve({ data: {} })
    })

    render(
      <MemoryRouter>
        <AnalyticsPage />
      </MemoryRouter>,
    )

    await waitFor(() => expect(screen.getByText('Leads by Location')).toBeInTheDocument())
    expect(screen.queryByText('Lead Conversion Funnel')).not.toBeInTheDocument()
  })
})
