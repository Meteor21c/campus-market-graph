import type {
  ApiErrorPayload,
  CategoryView,
  GraphOverviewResponse,
  HealthResponse,
  IntegrityReport,
  ListingSort,
  ListingStatus,
  ListingView,
  MatchResponse,
  PaginatedListingsResponse,
  StudentView,
} from '../types/api';

export class ApiError extends Error {
  status: number;
  code: string;
  detail?: unknown;

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.message || '请求失败');
    this.status = status;
    this.code = payload.code || 'UNKNOWN_ERROR';
    this.detail = payload.detail;
  }
}

const REQUEST_TIMEOUT_MS = 8000;

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const res = await fetch(path, {
      ...init,
      credentials: 'include',
      signal: controller.signal,
      headers: {
        ...(init.body ? { 'Content-Type': 'application/json' } : {}),
        ...(init.headers || {}),
      },
    });

    if (res.status === 204) {
      return undefined as T;
    }

    const text = await res.text();
    const data = text ? JSON.parse(text) : null;

    if (!res.ok) {
      const payload: ApiErrorPayload =
        data && typeof data === 'object' && 'code' in data
          ? (data as ApiErrorPayload)
          : { code: 'HTTP_ERROR', message: res.statusText || '服务请求失败' };
      throw new ApiError(res.status, payload);
    }

    return data as T;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError(504, { code: 'TIMEOUT', message: '请求超时，请检查服务状态后重试' });
    }
    throw new ApiError(503, { code: 'NETWORK_ERROR', message: '无法连接后端服务，请稍后重试' });
  } finally {
    window.clearTimeout(timer);
  }
}

export const apiClient = {
  // 账户与会话
  register(body: { studentNo: string; name: string; password: string }) {
    return request<StudentView>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  },
  login(body: { studentNo: string; password: string }) {
    return request<StudentView>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  },
  logout() {
    return request<void>('/api/auth/logout', { method: 'POST' });
  },
  getMe() {
    return request<StudentView>('/api/auth/me');
  },

  // 品类与集市浏览
  getCategories() {
    return request<CategoryView[]>('/api/categories');
  },
  getListings(params: {
    category?: string;
    wantCategory?: string;
    q?: string;
    sort?: ListingSort;
    page?: number;
    size?: number;
  }) {
    const sp = new URLSearchParams();
    if (params.category) sp.set('category', params.category);
    if (params.wantCategory) sp.set('wantCategory', params.wantCategory);
    if (params.q) sp.set('q', params.q);
    if (params.sort) sp.set('sort', params.sort);
    if (params.page) sp.set('page', String(params.page));
    if (params.size) sp.set('size', String(params.size));
    const qs = sp.toString();
    return request<PaginatedListingsResponse>(`/api/listings${qs ? `?${qs}` : ''}`);
  },
  getListing(id: string) {
    return request<ListingView>(`/api/listings/${encodeURIComponent(id)}`);
  },
  getMyListings(page = 1, size = 20) {
    return request<PaginatedListingsResponse>(`/api/listings/mine?page=${page}&size=${size}`);
  },
  createListing(body: {
    title: string;
    description: string;
    offerCategory: string;
    wantCategory: string;
  }) {
    return request<ListingView>('/api/listings', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  },
  updateListing(
    id: string,
    body: {
      title: string;
      description: string;
      offerCategory: string;
      wantCategory: string;
    },
  ) {
    return request<ListingView>(`/api/listings/${encodeURIComponent(id)}`, {
      method: 'PUT',
      body: JSON.stringify(body),
    });
  },
  changeListingStatus(id: string, status: ListingStatus) {
    return request<ListingView>(`/api/listings/${encodeURIComponent(id)}/status`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    });
  },

  // 交换匹配与图谱全景
  getMatches(listingId: string, size: 2 | 3) {
    const sp = new URLSearchParams({ listingId, size: String(size) });
    return request<MatchResponse>(`/api/matches?${sp.toString()}`);
  },
  getGraphOverview() {
    return request<GraphOverviewResponse>('/api/graph/overview');
  },

  // 系统健康与图数据体检
  getHealth() {
    return request<HealthResponse>('/api/health');
  },
  getIntegrity() {
    return request<IntegrityReport>('/api/admin/integrity');
  },
  resetDemoData() {
    return request<Record<string, unknown>>('/api/demo/reset', {
      method: 'POST',
      body: JSON.stringify({ force: true }),
    });
  },
  switchDemoScenario(scenario: 'default' | 'before_bing' | 'two_cycle_bonus' | 'panorama') {
    return request<Record<string, unknown>>('/api/demo/scenario', {
      method: 'POST',
      body: JSON.stringify({ scenario }),
    });
  },
};
