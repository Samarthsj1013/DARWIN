import {afterEach, describe, expect, it, vi} from 'vitest';
import {get} from './api';

afterEach(() => vi.unstubAllGlobals());

describe('API client', () => {
  it('returns backend data and uses the requested route', async () => {
    const fetcher=vi.fn().mockResolvedValue({ok:true,json:async()=>({ready:true})});
    vi.stubGlobal('fetch',fetcher);
    await expect(get('/api/v1/readiness')).resolves.toEqual({ready:true});
    expect(fetcher).toHaveBeenCalledWith('/api/v1/readiness');
  });
  it('propagates a failed backend response instead of inventing data', async () => {
    vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,status:503}));
    await expect(get('/api/v1/readiness')).rejects.toThrow('API error 503');
  });
  it('propagates network failures', async () => {
    vi.stubGlobal('fetch',vi.fn().mockRejectedValue(new Error('offline')));
    await expect(get('/api/v1/readiness')).rejects.toThrow('offline');
  });
});
