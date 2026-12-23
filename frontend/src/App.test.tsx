import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { App } from './App'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test('shows when the API is connected', async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response('{}', { status: 200 }))
  vi.stubGlobal('fetch', fetchMock)

  render(<App />)

  expect(await screen.findByText(/^Connected/)).toBeTruthy()
  expect(fetchMock.mock.calls[0][0]).toBe('/api/health')
})

test('shows when the API is unreachable', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('network error')))

  render(<App />)

  expect(await screen.findByText(/^Cannot reach/)).toBeTruthy()
})
