function app() {
  return {
    // ── Navigation ────────────────────────────────────────────────
    currentTab: 'dashboard',
    navItems: [
      { id: 'dashboard', icon: '◉', label: 'Dashboard' },
      { id: 'ranking',   icon: '⬆', label: 'Ranking'   },
      { id: 'series',    icon: '⊞', label: 'Series'    },
      { id: 'markets',   icon: '◈', label: 'Markets'   },
      { id: 'groups',    icon: '⊕', label: 'Groups'    },
      { id: 'topics',    icon: '⬡', label: 'Topics'    },
      { id: 'jobs',      icon: '⚙', label: 'Jobs'      },
    ],

    get pageTitle() {
      const t = { dashboard: 'Dashboard', ranking: 'Market Ranking', series: 'Series Browser',
                  markets: 'Markets', groups: 'Groups', topics: 'Topics',
                  jobs: 'Jobs & System', 'market-detail': 'Market Detail' };
      return t[this.currentTab] || '';
    },

    // ── Shared ────────────────────────────────────────────────────
    topics: {},
    topicMarketCounts: {},

    // ── Dashboard ─────────────────────────────────────────────────
    health: null,
    jobsStatus: null,
    providers: [],
    stats: null,
    trending: [],
    trendingHours: 24,
    expiringMarkets: [],
    probDistribution: {},
    categoriesOverview: [],
    categoryStats: [],

    // ── Markets ───────────────────────────────────────────────────
    markets: [],
    groupedMarkets: [],
    marketsLoading: false,
    marketsError: null,
    filter: { topic: '', category: '', provider: '', limit: 100, grouped: false },
    searchQuery: '',
    searchResults: [],
    searchLoading: false,
    searchError: null,

    // ── Groups ────────────────────────────────────────────────────
    groups: [],
    groupsLoading: false,

    // ── Market Detail ─────────────────────────────────────────────
    detailMarket: null,
    detailHistory: [],
    detailRelated: [],
    detailRelatedHistories: [],
    detailCompareEnabled: true,
    detailLoading: false,
    previousTab: 'markets',
    _chartRendered: false,
    _detailReqId: 0,

    // ── Ranking ───────────────────────────────────────────────────
    ranking: [],
    rankingLoading: false,
    rankingError: null,
    rankingFilter: { provider: '', min_volume: 0, category: '' },

    // ── Series browser ────────────────────────────────────────────
    seriesList: [],
    seriesLoading: false,
    seriesDetail: null,
    seriesMarkets: [],
    seriesDetailLoading: false,
    seriesTab: 'kalshi',  // 'kalshi' or 'polymarket'
    polyCategories: [],
    polyCategoriesLoading: false,
    polyCategoryDetail: null,
    polyCategoryMarkets: [],
    polyCategoryLoading: false,

    // ── Watchlist (localStorage) ───────────────────────────────────
    watchlist: [],

    // ── Jobs ──────────────────────────────────────────────────────
    jobsLoading: false,
    lastJobResult: null,

    // ── Lifecycle ─────────────────────────────────────────────────
    async init() {
      try { this.topics = await API.getTopics(); } catch (e) { console.warn('topics:', e); }
      // Load watchlist from localStorage
      try { this.watchlist = JSON.parse(localStorage.getItem('pmw_watchlist') || '[]'); } catch (_) {}
      window.addEventListener('hashchange', () => this.route());
      this.route();
      // Auto-refresh dashboard stats every 60s
      setInterval(() => {
        if (this.currentTab === 'dashboard') this.loadDashboard();
      }, 60000);
    },

    route() {
      const hash = window.location.hash.slice(1) || 'dashboard';
      if (hash.startsWith('market/')) {
        const rest = hash.slice(7).split('/');
        this.openMarketDetail(rest[0], rest.slice(1).join('/'));
        return;
      }
      this.currentTab = hash;
      this.loadPage(hash);
    },

    navigate(tab) {
      // Save previous tab so market-detail can go back correctly
      if (tab.startsWith('market/') && !window.location.hash.slice(1).startsWith('market/')) {
        this.previousTab = window.location.hash.slice(1) || 'markets';
      }
      window.location.hash = tab;
    },

    async loadPage(tab) {
      const map = {
        dashboard: () => this.loadDashboard(),
        ranking:   () => this.loadRanking(),
        series:    () => this.loadSeries(),
        markets:   () => this.loadMarkets(),
        groups:    () => this.loadGroups(),
        topics:    () => this.loadTopics(),
        jobs:      () => this.loadJobs(),
      };
      if (map[tab]) await map[tab]();
    },

    // ── Page loaders ──────────────────────────────────────────────
    async loadTrendingHours(hours) {
      this.trendingHours = hours;
      try {
        const tr = await API.getTrending({ hours, limit: 20, min_volume: 10000 });
        this.trending = Array.isArray(tr) ? tr : [];
      } catch (e) { console.warn('trending:', e); }
    },

    async loadDashboard() {
      try {
        const [h, j, p, s, tr, ex, pd, cats, catStats] = await Promise.all([
          API.getHealth(), API.getJobsStatus(), API.getProvidersStatus(), API.getStats(),
          API.getTrending({ hours: this.trendingHours, limit: 20, min_volume: 10000 }).catch(() => []),
          API.getExpiring({ days: 7, min_volume: 10000, limit: 20 }).catch(() => []),
          API.getProbDistribution({ min_volume: 1000 }).catch(() => ({})),
          API.getCategoriesOverview({ min_volume: 50000000 }).catch(() => []),
          API.getCategoryStats({ hours: 24 }).catch(() => []),
        ]);
        this.health = h;
        this.jobsStatus = j;
        this.providers = Array.isArray(p) ? p : [];
        this.stats = s;
        this.trending = Array.isArray(tr) ? tr : [];
        this.expiringMarkets = Array.isArray(ex) ? ex : [];
        this.probDistribution = (pd && typeof pd === 'object') ? pd : {};
        this.categoriesOverview = Array.isArray(cats) ? cats.filter(c => c.category !== 'Other') : [];
        this.categoryStats = Array.isArray(catStats) ? catStats : [];
        // Market counts per topic
        const counts = {};
        await Promise.all(Object.keys(this.topics).map(async id => {
          try {
            const ms = await API.getMarkets({ topic: id, limit: 500 });
            counts[id] = Array.isArray(ms) ? ms.length : 0;
          } catch { counts[id] = 0; }
        }));
        this.topicMarketCounts = counts;
        setTimeout(() => this.renderDashboardCategoryChart(), 100);
      } catch (e) { console.error('dashboard:', e); }
    },

    renderDashboardCategoryChart() {
      const chartEl = document.getElementById('dashboard-category-chart');
      if (!chartEl || !this.categoriesOverview.length) return;
      const top = this.categoriesOverview.slice(0, 15).reverse();
      const colorMap = {
        'Crypto': '#f59e0b', 'Sports-NFL': '#3b82f6', 'Sports-NBA': '#60a5fa',
        'Sports-Soccer': '#2563eb', 'Sports-Baseball': '#1d4ed8', 'Sports-Tennis': '#3730a3',
        'Sports-Racing': '#4f46e5', 'Sports-Hockey': '#6d28d9', 'Sports-MMA': '#7c3aed',
        'Sports': '#818cf8', 'Esports': '#6366f1', 'Politics-US': '#ef4444',
        'Politics-International': '#dc2626', 'Geopolitics': '#b91c1c',
        'Economics-Fed': '#10b981', 'Economics': '#059669', 'Technology': '#8b5cf6',
        'Entertainment': '#ec4899', 'Gaming': '#06b6d4', 'Science': '#84cc16',
        'Science-Health': '#65a30d', 'Science-Climate': '#16a34a',
        'Sports-Golf': '#4ade80', 'Sports-Cricket': '#a3e635',
        'Sports-Rugby': '#84cc16', 'Sports-Cycling': '#22d3ee',
      };
      Plotly.newPlot(chartEl, [{
        type: 'bar', orientation: 'h',
        y: top.map(c => c.category),
        x: top.map(c => c.total_volume),
        marker: { color: top.map(c => colorMap[c.category] || '#9ca3af') },
        text: top.map(c => c.total_volume >= 1e9
          ? '$' + (c.total_volume/1e9).toFixed(1) + 'B'
          : '$' + (c.total_volume/1e6).toFixed(0) + 'M'),
        textposition: 'outside',
        customdata: top.map(c => [c.active_count, c.market_count]),
        hovertemplate: '<b>%{y}</b><br>Volume: $%{x:,.0f}<br>Active: %{customdata[0]:,}<extra></extra>',
      }], {
        margin: { t: 10, r: 80, b: 40, l: 140 },
        xaxis: { tickformat: '$,.0s', showgrid: true, gridcolor: '#f3f4f6', zeroline: false },
        yaxis: { automargin: true },
        plot_bgcolor: '#fff', paper_bgcolor: '#fff',
        font: { family: 'ui-sans-serif, system-ui, sans-serif', size: 11 },
        bargap: 0.3,
      }, { responsive: true, displayModeBar: false });
      // Click on a category bar navigates to Markets tab filtered by that category
      chartEl.on('plotly_click', (data) => {
        const cat = data.points?.[0]?.y;
        if (cat && cat !== 'Other') {
          this.filter.category = cat;
          this.navigate('markets');
        }
      });
    },

    async loadRanking() {
      this.rankingLoading = true;
      this.rankingError = null;
      try {
        const params = { limit: 200 };
        if (this.rankingFilter.provider)   params.provider   = this.rankingFilter.provider;
        if (this.rankingFilter.category)   params.category   = this.rankingFilter.category;
        if (this.rankingFilter.min_volume) params.min_volume = this.rankingFilter.min_volume;
        this.ranking = await API.getRanking(params);
        if (!Array.isArray(this.ranking)) this.ranking = [];
      } catch (e) {
        this.rankingError = 'Failed to load ranking: ' + e.message;
        this.ranking = [];
      }
      this.rankingLoading = false;
    },

    async loadMarkets() {
      this.marketsLoading = true;
      this.marketsError = null;
      try {
        const params = { limit: this.filter.limit };
        if (this.filter.topic)    params.topic    = this.filter.topic;
        if (this.filter.category) params.category = this.filter.category;
        if (this.filter.provider) params.provider = this.filter.provider;
        if (this.filter.grouped)  params.grouped  = 'true';
        const result = await API.getMarkets(params);
        if (this.filter.grouped) {
          this.groupedMarkets = Array.isArray(result) ? result : [];
          this.markets = [];
        } else {
          this.markets = Array.isArray(result) ? result : [];
          this.groupedMarkets = [];
        }
      } catch (e) {
        this.marketsError = 'Failed to load markets: ' + e.message;
      }
      this.marketsLoading = false;
    },

    async doSearch() {
      if (!this.searchQuery.trim()) return;
      this.searchLoading = true;
      this.searchError = null;
      try {
        const params = { q: this.searchQuery.trim(), limit: 50 };
        this.searchResults = await API.searchMarkets(params);
        if (!Array.isArray(this.searchResults)) this.searchResults = [];
      } catch (e) {
        this.searchError = 'Search failed: ' + e.message;
        this.searchResults = [];
      }
      this.searchLoading = false;
    },

    async loadSeries() {
      this.seriesLoading = true;
      this.seriesDetail = null;
      this.seriesMarkets = [];
      try {
        this.seriesList = await API.getSeriesList({ min_volume: 100, limit: 100 });
        if (!Array.isArray(this.seriesList)) this.seriesList = [];
      } catch (e) { this.seriesList = []; }
      this.seriesLoading = false;
      // Also load Polymarket categories in background
      this.loadPolyCategories();
    },

    async loadPolyCategories() {
      this.polyCategoriesLoading = true;
      try {
        const cats = await API.getPolymarketCategories({ min_volume: 1000, limit: 50 });
        this.polyCategories = Array.isArray(cats) ? cats : [];
      } catch (e) { this.polyCategories = []; }
      this.polyCategoriesLoading = false;
      setTimeout(() => this.renderPolyCategoryVolumeChart(), 100);
    },

    renderPolyCategoryVolumeChart() {
      const chartEl = document.getElementById('poly-category-vol-chart');
      if (!chartEl || !this.polyCategories.length) return;
      // Top 15 categories by volume, excluding "Other"
      const cats = this.polyCategories
        .filter(c => c.category !== 'Other')
        .slice(0, 15)
        .reverse(); // horizontal bar: lowest at bottom
      const colorMap = {
        'Crypto': '#f59e0b', 'Sports-NFL': '#3b82f6', 'Sports-NBA': '#60a5fa',
        'Sports-Soccer': '#2563eb', 'Sports-Baseball': '#1d4ed8', 'Sports-Tennis': '#3730a3',
        'Sports-Racing': '#4f46e5', 'Sports-Hockey': '#6d28d9', 'Sports-MMA': '#7c3aed',
        'Sports': '#818cf8', 'Esports': '#6366f1', 'Politics-US': '#ef4444',
        'Politics-International': '#dc2626', 'Geopolitics': '#b91c1c',
        'Economics-Fed': '#10b981', 'Economics': '#059669', 'Technology': '#8b5cf6',
        'Entertainment': '#ec4899', 'Gaming': '#06b6d4', 'Science': '#84cc16',
        'Science-Health': '#65a30d', 'Science-Climate': '#16a34a',
        'Sports-Golf': '#4ade80', 'Sports-Cricket': '#a3e635',
        'Sports-Rugby': '#84cc16', 'Sports-Cycling': '#22d3ee',
      };
      Plotly.newPlot(chartEl, [{
        type: 'bar', orientation: 'h',
        y: cats.map(c => c.category),
        x: cats.map(c => c.total_volume),
        marker: { color: cats.map(c => colorMap[c.category] || '#9ca3af') },
        text: cats.map(c => c.total_volume >= 1e9
          ? '$' + (c.total_volume/1e9).toFixed(1) + 'B'
          : '$' + (c.total_volume/1e6).toFixed(0) + 'M'),
        textposition: 'outside',
        hovertemplate: '<b>%{y}</b><br>Volume: $%{x:,.0f}<br><extra></extra>',
      }], {
        margin: { t: 10, r: 80, b: 40, l: 140 },
        xaxis: { tickformat: '$,.0s', showgrid: true, gridcolor: '#f3f4f6', zeroline: false },
        yaxis: { automargin: true },
        plot_bgcolor: '#fff', paper_bgcolor: '#fff',
        font: { family: 'ui-sans-serif, system-ui, sans-serif', size: 11 },
        bargap: 0.3,
      }, { responsive: true, displayModeBar: false });
    },

    async loadPolyCategoryDetail(category) {
      this.polyCategoryLoading = true;
      this.polyCategoryDetail = category;
      this.polyCategoryMarkets = [];
      // Purge any existing chart
      const chartEl = document.getElementById('poly-category-chart');
      if (chartEl) { try { Plotly.purge(chartEl); } catch (_) {} }
      try {
        const markets = await API.getPolymarketCategoryMarkets(category, { limit: 100 });
        this.polyCategoryMarkets = Array.isArray(markets) ? markets : [];
      } catch (e) { this.polyCategoryMarkets = []; }
      this.polyCategoryLoading = false;
      // Render comparison chart for top markets (navigate to series tab first if needed)
      if (this.currentTab !== 'series') this.navigate('series');
      setTimeout(() => this.renderPolyCategoryChart(category), 100);
    },

    async renderPolyCategoryChart(category) {
      const chartEl = document.getElementById('poly-category-chart');
      if (!chartEl || !this.polyCategoryMarkets.length) return;

      // Top 8 by volume with price history
      const top = this.polyCategoryMarkets
        .filter(m => m.question && (m.volume || 0) > 0)
        .slice(0, 8);

      const traces = [];
      await Promise.all(top.map(async (m) => {
        try {
          const history = await API.getMarketHistory(m.provider, m.market_id, 500);
          if (!Array.isArray(history) || !history.length) return;
          const sorted = history.sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));
          traces.push({
            x: sorted.map(h => h.timestamp),
            y: sorted.map(h => +((+(h.probability ?? h.yes_price ?? 0)) * 100).toFixed(2)),
            type: 'scatter', mode: 'lines',
            name: m.question.slice(0, 50),
            hovertemplate: '<b>%{x|%Y-%m-%d}</b><br>%{y:.1f}%<extra>' + m.question.slice(0, 50) + '</extra>',
            line: { width: 1.5 },
          });
        } catch (_) {}
      }));

      if (!traces.length) return;

      Plotly.newPlot(chartEl, traces, {
        margin: { t: 24, r: 16, b: 48, l: 50 },
        xaxis: { type: 'date', showgrid: true, gridcolor: '#f3f4f6' },
        yaxis: { ticksuffix: '%', range: [0, 100], showgrid: true, gridcolor: '#f3f4f6', zeroline: false },
        legend: { orientation: 'h', y: -0.28, font: { size: 9 }, xanchor: 'left', x: 0 },
        hovermode: 'x unified',
        plot_bgcolor: '#fff', paper_bgcolor: '#fff',
        font: { family: 'ui-sans-serif, system-ui, sans-serif', size: 11 },
      }, { responsive: true, displayModeBar: false });
    },

    async loadSeriesDetail(seriesTicker) {
      this.seriesDetailLoading = true;
      this.seriesDetail = seriesTicker;
      this.seriesMarkets = [];
      // Clear any existing chart
      const chartEl = document.getElementById('series-chart');
      if (chartEl) { try { Plotly.purge(chartEl); } catch (_) {} }
      try {
        this.seriesMarkets = await API.getSeriesMarkets(seriesTicker, { limit: 200 });
        if (!Array.isArray(this.seriesMarkets)) this.seriesMarkets = [];
      } catch (e) { this.seriesMarkets = []; }
      this.seriesDetailLoading = false;
      // Fetch history for top markets (by volume, limit 8) and render comparison chart
      setTimeout(() => this.renderSeriesChart(seriesTicker), 50);
    },

    async renderSeriesChart(seriesTicker) {
      const chartEl = document.getElementById('series-chart');
      if (!chartEl || !this.seriesMarkets.length) return;

      // Pick top 8 markets by volume that have a question
      const top = this.seriesMarkets
        .filter(m => m.question)
        .slice(0, 8);

      const traces = [];
      await Promise.all(top.map(async (m) => {
        try {
          const history = await API.getMarketHistory(m.provider, m.market_id, 500);
          if (!Array.isArray(history) || !history.length) return;
          const sorted = history.sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));
          traces.push({
            x: sorted.map(h => h.timestamp),
            y: sorted.map(h => +((+(h.probability ?? h.yes_price ?? 0)) * 100).toFixed(2)),
            type: 'scatter', mode: 'lines',
            name: m.question.slice(0, 50),
            hovertemplate: '<b>' + m.market_id + '</b><br>%{x|%Y-%m-%d}<br>%{y:.1f}%<extra></extra>',
            line: { width: 1.5 },
          });
        } catch (_) {}
      }));

      if (!traces.length) return;

      Plotly.newPlot(chartEl, traces, {
        margin: { t: 24, r: 16, b: 48, l: 50 },
        xaxis: { type: 'date', showgrid: true, gridcolor: '#f3f4f6' },
        yaxis: { ticksuffix: '%', range: [0, 100], showgrid: true, gridcolor: '#f3f4f6', zeroline: false },
        legend: { orientation: 'h', y: -0.25, font: { size: 10 } },
        hovermode: 'x unified',
        plot_bgcolor: '#fff', paper_bgcolor: '#fff',
        font: { family: 'ui-sans-serif, system-ui, sans-serif', size: 11 },
      }, { responsive: true, displayModeBar: false });
    },

    async loadGroups() {
      this.groupsLoading = true;
      try { this.groups = await API.getGroupedMarkets(); }
      catch { this.groups = []; }
      this.groupsLoading = false;
    },

    async loadTopics() {
      try {
        this.topics = await API.getTopics();
        const counts = {};
        await Promise.all(Object.keys(this.topics).map(async id => {
          try {
            const ms = await API.getMarkets({ topic: id, limit: 500 });
            counts[id] = Array.isArray(ms) ? ms.length : 0;
          } catch { counts[id] = 0; }
        }));
        this.topicMarketCounts = counts;
      } catch (e) { console.error('topics:', e); }
    },

    async loadJobs() {
      try {
        const [j, p] = await Promise.all([API.getJobsStatus(), API.getProvidersStatus()]);
        this.jobsStatus = j;
        this.providers = Array.isArray(p) ? p : [];
      } catch (e) { console.error('jobs:', e); }
    },

    // ── Market detail ─────────────────────────────────────────────
    async openMarketDetail(provider, marketId) {
      this.currentTab = 'market-detail';
      const reqId = ++this._detailReqId;
      this.detailLoading = true;
      this.detailMarket = null;
      this.detailHistory = [];
      this.detailRelated = [];
      this.detailRelatedHistories = [];
      // Purge any existing Plotly chart
      const chartDiv = document.getElementById('history-chart');
      if (chartDiv && this._chartRendered) { try { Plotly.purge(chartDiv); } catch(_) {} this._chartRendered = false; }
      try {
        const [market, history, related] = await Promise.all([
          API.getMarket(provider, marketId),
          API.getMarketHistory(provider, marketId, 50000),
          API.getRelatedMarkets(provider, marketId).catch(() => []),
        ]);
        if (reqId !== this._detailReqId) return;
        this.detailMarket = market;
        this.detailHistory = Array.isArray(history) ? history : [];
        this.detailRelated = Array.isArray(related) ? related : [];
        this.detailLoading = false;
        setTimeout(() => { if (reqId === this._detailReqId) this.renderChart(); }, 100);

        // Fetch history for top 3 related markets (by volume) for comparison overlay
        const topRelated = this.detailRelated
          .filter(m => (m.volume || 0) > 0)
          .slice(0, 3);
        if (topRelated.length) {
          const relatedHistories = await Promise.all(
            topRelated.map(r => API.getMarketHistory(r.provider, r.market_id, 5000).catch(() => []))
          );
          if (reqId !== this._detailReqId) return;
          this.detailRelatedHistories = topRelated
            .map((m, i) => ({ market: m, history: Array.isArray(relatedHistories[i]) ? relatedHistories[i] : [] }))
            .filter(r => r.history.length > 0);
          // Re-render chart with comparison overlay
          setTimeout(() => { if (reqId === this._detailReqId) this.renderChart(); }, 50);
        }
      } catch (e) {
        if (reqId === this._detailReqId) { this.detailMarket = null; this.detailLoading = false; }
        console.error('market detail:', e);
      }
    },

    renderChart() {
      const div = document.getElementById('history-chart');
      if (!div || !this.detailHistory.length) return;

      // Sort ascending by timestamp
      const sorted = [...this.detailHistory].sort(
        (a, b) => new Date(a.timestamp) - new Date(b.timestamp)
      );

      const dates = sorted.map(h => h.timestamp);
      const probs = sorted.map(h => +((+(h.probability ?? h.yes_price ?? 0)) * 100).toFixed(3));
      const vols  = sorted.map(h => h.volume != null ? +h.volume : null);
      const hasVol = vols.some(v => v != null && v > 0);

      const traces = [];
      // Main probability trace
      traces.push({
        x: dates,
        y: probs,
        type: 'scatter',
        mode: sorted.length > 500 ? 'lines' : 'lines+markers',
        name: this.detailMarket?.question?.slice(0, 50) || 'Probability',
        yaxis: 'y',
        line: { color: '#3b82f6', width: 2, shape: 'spline', smoothing: 0.3 },
        fill: 'tozeroy',
        fillcolor: 'rgba(59,130,246,0.07)',
        hovertemplate: '<b>%{x|%Y-%m-%d}</b><br>Prob: <b>%{y:.2f}%</b><extra></extra>',
        marker: { size: 5, color: '#3b82f6' },
      });

      // Overlay related market histories for cross-provider comparison
      if (this.detailCompareEnabled && this.detailRelatedHistories?.length) {
        const relatedColors = ['#ef4444', '#f59e0b', '#8b5cf6'];
        for (let i = 0; i < this.detailRelatedHistories.length; i++) {
          const { market, history } = this.detailRelatedHistories[i];
          if (!history.length) continue;
          const s2 = [...history].sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));
          traces.push({
            x: s2.map(h => h.timestamp),
            y: s2.map(h => +((+(h.probability ?? h.yes_price ?? 0)) * 100).toFixed(3)),
            type: 'scatter',
            mode: 'lines',
            name: `[${market.provider}] ${(market.question || market.market_id).slice(0, 45)}`,
            yaxis: 'y',
            line: { color: relatedColors[i % relatedColors.length], width: 1.5, dash: 'dash' },
            opacity: 0.8,
            hovertemplate: `<b>${market.provider}</b>: %{y:.2f}%<extra>${(market.question||'').slice(0,60)}</extra>`,
          });
        }
      }

      // Volume subplot (bar chart on secondary y-axis, only for Kalshi with volume data)
      if (hasVol) {
        traces.push({
          x: dates,
          y: vols,
          type: 'bar',
          name: 'Volume',
          yaxis: 'y2',
          marker: { color: 'rgba(16,185,129,0.25)', line: { width: 0 } },
          hovertemplate: 'Vol: $%{y:,.0f}<extra></extra>',
        });
      }

      const layout = {
        margin: { t: 16, r: 60, b: 56, l: 56 },
        xaxis: {
          type: 'date',
          showgrid: true,
          gridcolor: '#f3f4f6',
          linecolor: '#e5e7eb',
          tickfont: { size: 11, color: '#9ca3af' },
          rangeslider: {
            visible: true,
            thickness: 0.07,
            bgcolor: '#f9fafb',
            bordercolor: '#e5e7eb',
            borderwidth: 1,
          },
          rangeselector: {
            buttons: [
              { count: 7,  step: 'day',   stepmode: 'backward', label: '7D' },
              { count: 1,  step: 'month', stepmode: 'backward', label: '1M' },
              { count: 3,  step: 'month', stepmode: 'backward', label: '3M' },
              { step: 'all', label: 'All' },
            ],
            bgcolor: '#f9fafb',
            activecolor: '#3b82f6',
            bordercolor: '#e5e7eb',
            borderwidth: 1,
            font: { size: 11 },
            x: 0, y: 1.04,
          },
        },
        yaxis: {
          range: [
            Math.max(0, Math.min(...probs) - 5),
            Math.min(100, Math.max(...probs) + 5),
          ],
          ticksuffix: '%',
          showgrid: true,
          gridcolor: '#f3f4f6',
          linecolor: '#e5e7eb',
          tickfont: { size: 11, color: '#9ca3af' },
          zeroline: false,
          fixedrange: false,
        },
        ...(hasVol ? {
          yaxis2: {
            overlaying: 'y',
            side: 'right',
            showgrid: false,
            zeroline: false,
            tickfont: { size: 10, color: '#10b981' },
            tickformat: '$,.0s',
            fixedrange: true,
          }
        } : {}),
        plot_bgcolor: '#ffffff',
        paper_bgcolor: '#ffffff',
        hovermode: 'x unified',
        hoverlabel: { bgcolor: '#1f2937', bordercolor: '#374151', font: { color: '#f9fafb', size: 12 } },
        showlegend: hasVol || (this.detailCompareEnabled && this.detailRelatedHistories?.length > 0),
        legend: { orientation: 'h', x: 0, y: -0.22, font: { size: 10 }, bgcolor: 'rgba(0,0,0,0)', xanchor: 'left' },
        font: { family: 'ui-sans-serif, system-ui, -apple-system, sans-serif' },
        barmode: 'overlay',
      };

      const config = {
        responsive: true,
        displayModeBar: true,
        modeBarButtonsToRemove: ['select2d', 'lasso2d', 'autoScale2d', 'toggleSpikelines'],
        modeBarButtonsToAdd: [],
        toImageButtonOptions: {
          format: 'png', scale: 2,
          filename: (this.detailMarket?.question || 'chart').slice(0, 60),
        },
        displaylogo: false,
        scrollZoom: true,
      };

      Plotly.newPlot(div, traces, layout, config);
      this._chartRendered = true;
    },

    // ── Job actions ───────────────────────────────────────────────
    async runDiscovery() {
      this.jobsLoading = true;
      this.lastJobResult = null;
      try {
        this.lastJobResult = await API.runDiscoveryJob();
        await this.loadPage(this.currentTab === 'market-detail' ? 'markets' : this.currentTab);
      } catch (e) { this.lastJobResult = { error: e.message }; }
      this.jobsLoading = false;
    },

    async runSnapshot() {
      this.jobsLoading = true;
      this.lastJobResult = null;
      try {
        this.lastJobResult = await API.runSnapshotJob();
        await this.loadPage(this.currentTab === 'market-detail' ? 'markets' : this.currentTab);
      } catch (e) { this.lastJobResult = { error: e.message }; }
      this.jobsLoading = false;
    },

    async runBackfill() {
      this.jobsLoading = true;
      this.lastJobResult = null;
      try {
        this.lastJobResult = await API.runBackfillJob();
      } catch (e) { this.lastJobResult = { error: e.message }; }
      this.jobsLoading = false;
    },

    async runKalshiBackfill(scan = true, trades = true) {
      this.jobsLoading = true;
      this.lastJobResult = null;
      try {
        this.lastJobResult = await API.runKalshiBackfillJob({ scan, trades });
      } catch (e) { this.lastJobResult = { error: e.message }; }
      this.jobsLoading = false;
    },

    async runPolymarketBackfill(scan = true, candles = true) {
      this.jobsLoading = true;
      this.lastJobResult = null;
      try {
        this.lastJobResult = await API.runPolymarketBackfillJob({ scan, candles });
      } catch (e) { this.lastJobResult = { error: e.message }; }
      this.jobsLoading = false;
    },

    async runClassifyMarkets(dryRun = false) {
      this.jobsLoading = true;
      this.lastJobResult = null;
      try {
        this.lastJobResult = await API.runClassifyMarketsJob({ dry_run: dryRun });
      } catch (e) { this.lastJobResult = { error: e.message }; }
      this.jobsLoading = false;
    },

    // ── Watchlist ─────────────────────────────────────────────────
    isWatched(provider, marketId) {
      return this.watchlist.some(w => w.provider === provider && w.market_id === marketId);
    },
    toggleWatch(provider, marketId, question) {
      if (this.isWatched(provider, marketId)) {
        this.watchlist = this.watchlist.filter(w => !(w.provider === provider && w.market_id === marketId));
      } else {
        this.watchlist.push({ provider, market_id: marketId, question: question?.slice(0, 80) });
      }
      try { localStorage.setItem('pmw_watchlist', JSON.stringify(this.watchlist)); } catch (_) {}
    },

    // ── Formatters ────────────────────────────────────────────────
    pct(v)     { return v == null ? '—' : (+(v * 100)).toFixed(1) + '%'; },
    fmtVol(v)  {
      if (!v) return '—';
      if (v >= 1e6) return '$' + (v / 1e6).toFixed(1) + 'M';
      if (v >= 1e3) return '$' + (v / 1e3).toFixed(1) + 'K';
      return '$' + (+v).toFixed(0);
    },
    fmtTime(ts) {
      if (!ts) return null;
      try { return new Date(ts).toLocaleString(); } catch { return ts; }
    },
    fmtDate(d) {
      if (!d) return null;
      try { const dt = new Date(d); return isNaN(dt) ? d : dt.toLocaleDateString(); } catch { return d; }
    },
    topicColor(t) {
      return { merger_deals: 'badge-blue', iran_conflict: 'badge-red', fed_decision: 'badge-green' }[t] || 'badge-gray';
    },

    // Max value of probability distribution for scaling bars
    get probDistMax() {
      const vals = Object.values(this.probDistribution);
      return vals.length ? Math.max(1, ...vals) : 1;
    },

    // Generate SVG polyline points string for a sparkline (values 0-1)
    sparklinePts(values, w = 80, h = 24) {
      if (!values || values.length < 2) return '';
      const min = Math.min(...values);
      const max = Math.max(...values);
      const range = max - min || 0.001;
      return values.map((v, i) => {
        const x = ((i / (values.length - 1)) * w).toFixed(1);
        const y = (h - ((v - min) / range) * (h - 2) - 1).toFixed(1);
        return `${x},${y}`;
      }).join(' ');
    },
  };
}
