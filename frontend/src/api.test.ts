import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, post } from './api'

afterEach(() => vi.unstubAllGlobals())
describe('typed Civic API client', () => {
  it('uses the Civic write header and exact JSON input', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: 'saved' })))
    vi.stubGlobal('fetch', fetcher)
    expect(await post('/example', { value: 1 })).toEqual({ status: 'saved' })
    expect(fetcher).toHaveBeenCalledWith('/api/v1/example', expect.objectContaining({ method: 'POST', body: '{"value":1}', headers: expect.objectContaining({ 'X-Requested-With': 'civic' }) }))
  })
  it('preserves explicit safe server errors', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { category: 'permission_denied', message: 'Agency denied.', retryable: false, correlation_id: 'trace' } }), { status: 403 })))
    await expect(api('/history')).rejects.toMatchObject({ status: 403, detail: { category: 'permission_denied', correlation_id: 'trace' } })
  })
  it('reports unavailable services rather than returning success', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
    await expect(api('/history')).rejects.toBeInstanceOf(ApiError)
  })
})
