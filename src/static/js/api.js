async function apiFetch(path, options = {}) {
  const r = await fetch(path, options);
  if (!r.ok) throw new Error(`HTTP ${r.status} ${r.statusText}`);
  return r.json();
}

const API = {
  getHealth:          ()               => apiFetch('/health'),
  getStats:           ()               => apiFetch('/stats'),
  getTopics:          ()               => apiFetch('/topics'),
  getMarkets:         (p = {})         => apiFetch('/markets?' + new URLSearchParams(p)),
  getGroupedMarkets:  ()               => apiFetch('/markets/groups'),
  getMarket:          (prov, id)       => apiFetch(`/markets/${prov}/${encodeURIComponent(id)}`),
  getMarketHistory:   (prov, id, n=50000)=> apiFetch(`/markets/${prov}/${encodeURIComponent(id)}/history?limit=${n}&order=asc`),
  getRelatedMarkets:  (prov, id)          => apiFetch(`/markets/${prov}/${encodeURIComponent(id)}/related`),
  getJobsStatus:      ()               => apiFetch('/jobs/status'),
  runDiscoveryJob:    ()               => apiFetch('/jobs/discovery',  { method: 'POST' }),
  runSnapshotJob:     ()               => apiFetch('/jobs/snapshot',   { method: 'POST' }),
  runBackfillJob:         (p = {}) => apiFetch('/jobs/backfill?' + new URLSearchParams(p), { method: 'POST' }),
  runKalshiBackfillJob:       (p = {}) => apiFetch('/jobs/kalshi-backfill?' + new URLSearchParams(p), { method: 'POST' }),
  runPolymarketBackfillJob:   (p = {}) => apiFetch('/jobs/polymarket-backfill?' + new URLSearchParams(p), { method: 'POST' }),
  runClassifyMarketsJob:      (p = {}) => apiFetch('/jobs/classify-markets?' + new URLSearchParams(p), { method: 'POST' }),
  runKalshiSnapshotJob:   ()       => apiFetch('/jobs/kalshi-snapshot', { method: 'POST' }),
  getProvidersStatus: ()               => apiFetch('/providers/status'),
  searchMarkets:      (p = {})         => apiFetch('/markets/search?' + new URLSearchParams(p)),
  getTrending:        (p = {})         => apiFetch('/markets/trending?' + new URLSearchParams(p)),
  getExpiring:        (p = {})         => apiFetch('/markets/expiring?' + new URLSearchParams(p)),
  getProbDistribution: (p = {})        => apiFetch('/markets/prob-distribution?' + new URLSearchParams(p)),
  getRanking:         (p = {})         => apiFetch('/markets/ranking?' + new URLSearchParams(p)),
  getSeriesList:               (p = {}) => apiFetch('/markets/series?' + new URLSearchParams(p)),
  getSeriesMarkets:            (s, p = {}) => apiFetch(`/markets/series/${encodeURIComponent(s)}?` + new URLSearchParams(p)),
  getPolymarketCategories:     (p = {}) => apiFetch('/markets/polymarket-categories?' + new URLSearchParams(p)),
  getPolymarketCategoryMarkets:(cat, p = {}) => apiFetch(`/markets/polymarket-categories/${encodeURIComponent(cat)}?` + new URLSearchParams(p)),
  getCategoriesOverview:       (p = {})     => apiFetch('/markets/categories?' + new URLSearchParams(p)),
  getCategoryStats:            (p = {})     => apiFetch('/markets/category-stats?' + new URLSearchParams(p)),
};
