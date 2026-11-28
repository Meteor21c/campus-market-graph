export type ListingStatus = 'ON_SHELF' | 'OFF_SHELF';
export type ListingSort = 'new' | 'title';

export interface ApiErrorPayload {
  code: string;
  message: string;
  detail?: unknown;
}

export interface StudentView {
  id: string;
  studentNo: string;
  name: string;
  createdAt: string;
}

export interface CategoryView {
  code: string;
  name: string;
  examples: string;
  enabled: boolean;
  sortOrder: number;
}

export interface ListingView {
  id: string;
  title: string;
  description: string;
  offerCategory: string;
  offerCategoryName: string;
  wantCategory: string;
  wantCategoryName: string;
  status: ListingStatus;
  ownerId: string;
  ownerName: string;
  ownerStudentNo: string;
  createdAt: string;
  updatedAt: string;
  outDegree: number;
  inDegree: number;
}

export interface PaginatedListingsResponse {
  items: ListingView[];
  total: number;
  page: number;
  size: number;
}

export interface MatchParticipant {
  listingId: string;
  title: string;
  offerCategory: string;
  offerCategoryName: string;
  wantCategory: string;
  wantCategoryName: string;
  ownerId: string;
  ownerName: string;
  ownerStudentNo: string;
  isStart: boolean;
}

export interface TransferStep {
  step: number;
  fromStudentId: string;
  fromName: string;
  toStudentId: string;
  toName: string;
  itemTitle: string;
  offerCategory: string;
  offerCategoryName: string;
  fromListingId: string;
  toListingId: string;
  summary: string;
}

export interface MatchCycleView {
  cycleKey: string;
  size: number;
  canonicalStartId: string;
  participants: MatchParticipant[];
  transfers: TransferStep[];
}

export interface GapHintView {
  targetSize: number;
  missingOfferCategory: string;
  missingOfferCategoryName: string;
  missingWantCategory: string;
  missingWantCategoryName: string;
  existingPartnerName?: string | null;
  existingPartnerItem?: string | null;
  existingPartnerListingId?: string | null;
  description: string;
}

export interface QueryMetaView {
  cypher: string;
  params: Record<string, unknown>;
  elapsedMs: number;
  rawPaths: number;
  uniqueCycles: number;
}

export interface MatchResponse {
  startListing: ListingView;
  requestedSize: number;
  status: 'FOUND' | 'EMPTY' | 'OFF_SHELF';
  message: string;
  cycles: MatchCycleView[];
  gapHints: GapHintView[];
  queryMeta: QueryMetaView;
}

export interface GraphOverviewListing extends ListingView {
  inCycle2: boolean;
  inCycle3: boolean;
}

export interface GraphOverviewResponse {
  students: StudentView[];
  listings: GraphOverviewListing[];
  postsEdges: Array<{ source: string; target: string; createdAt: string }>;
  canGiveEdges: Array<{
    source: string;
    target: string;
    category: string;
    categoryName: string;
    createdAt: string;
  }>;
  cycles2: string[][];
  cycles3: string[][];
  stats: {
    studentCount: number;
    listingCount: number;
    onShelfCount: number;
    offShelfCount: number;
    postsEdgeCount: number;
    canGiveEdgeCount: number;
    cycle2Count: number;
    cycle3Count: number;
  };
}

export interface HealthResponse {
  status: string;
  neo4j: {
    connected: boolean;
    version: string;
    edition: string;
    latencyMs: number;
    counts: Record<string, number>;
  };
}

export interface IntegrityRuleResult {
  ruleId: string;
  name: string;
  passed: boolean;
  violationCount: number;
  samples: string[];
}

export interface IntegrityReport {
  ok: boolean;
  checkedAt: string;
  counts: Record<string, number>;
  rules: IntegrityRuleResult[];
  constraints: string[];
}
