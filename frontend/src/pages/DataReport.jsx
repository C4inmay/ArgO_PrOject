import { useEffect, useState } from 'react';
import PlotlyFigure from '../components/PlotlyFigure';
import { fetchDataSummary } from '../lib/chatApi';

const EMPTY_SUMMARY = {
  summary: {
    total_rows: 0,
    time_range: null,
    depth_range: null,
    regions_count: 0,
  },
  charts: {},
  info: {
    source: 'Argo floats',
    description: 'Dataset summary is unavailable.',
  },
};

function StatCard({ label, value, accent }) {
  return (
    <article className="rounded-3xl border border-white/60 bg-white/85 p-5 shadow-[0_24px_60px_-36px_rgba(14,116,144,0.35)]">
      <p className="text-xs font-bold uppercase tracking-[0.18em] text-slate-500">{label}</p>
      <p className={['mt-3 text-3xl font-semibold', accent].join(' ')}>{value}</p>
    </article>
  );
}

function formatTimeRange(range) {
  if (!range?.start || !range?.end) {
    return 'Unavailable';
  }
  return `${new Date(range.start).toLocaleDateString()} to ${new Date(range.end).toLocaleDateString()}`;
}

function formatDepthRange(range) {
  if (typeof range?.min !== 'number' || typeof range?.max !== 'number') {
    return 'Unavailable';
  }
  return `${range.min.toFixed(1)} m to ${range.max.toFixed(1)} m`;
}

function DataReport() {
  const [report, setReport] = useState(EMPTY_SUMMARY);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    const load = async () => {
      try {
        const payload = await fetchDataSummary();
        if (active) {
          setReport(payload);
          setError('');
        }
      } catch (loadError) {
        if (active) {
          setReport(EMPTY_SUMMARY);
          setError(loadError.message || 'Unable to load the data report.');
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    };

    load();
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="space-y-6">
      <div className="rounded-[32px] border border-sky-200 bg-[linear-gradient(135deg,rgba(255,255,255,0.98),rgba(240,249,255,0.96)_52%,rgba(224,242,254,0.98))] p-6 shadow-sm">
        <p className="text-xs font-bold uppercase tracking-[0.22em] text-sky-700">Data Report</p>
        <h2 className="mt-2 text-3xl font-semibold text-slate-900">Argo dataset health and coverage</h2>
        <p className="mt-3 max-w-3xl text-sm leading-7 text-slate-600">
          Review the currently cached Argo dataset before you query, visualize, or export it. The report summarizes
          coverage, vertical sampling, and the latest monthly temperature and salinity structure.
        </p>
      </div>

      {error && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {error}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Total Rows"
          value={isLoading ? 'Loading...' : report.summary.total_rows.toLocaleString()}
          accent="text-sky-700"
        />
        <StatCard
          label="Time Range"
          value={isLoading ? 'Loading...' : formatTimeRange(report.summary.time_range)}
          accent="text-slate-900 text-lg leading-8"
        />
        <StatCard
          label="Depth Range"
          value={isLoading ? 'Loading...' : formatDepthRange(report.summary.depth_range)}
          accent="text-teal-700 text-lg leading-8"
        />
        <StatCard
          label="Regions Count"
          value={isLoading ? 'Loading...' : String(report.summary.regions_count)}
          accent="text-cyan-700"
        />
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <article className="rounded-[32px] border border-sky-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-sky-700">Temperature Distribution</p>
          <div className="mt-4">
            <PlotlyFigure chart={report.charts.temperature_distribution} />
          </div>
        </article>

        <article className="rounded-[32px] border border-sky-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-sky-700">Salinity Distribution</p>
          <div className="mt-4">
            <PlotlyFigure chart={report.charts.salinity_distribution} />
          </div>
        </article>
      </div>

      <article className="rounded-[32px] border border-sky-200 bg-white p-5 shadow-sm">
        <p className="text-xs font-bold uppercase tracking-[0.2em] text-sky-700">Monthly Trends</p>
        <div className="mt-4">
          <PlotlyFigure chart={report.charts.monthly_trends} />
        </div>
      </article>

      <article className="rounded-[32px] border border-sky-200 bg-[linear-gradient(160deg,rgba(12,74,110,0.96),rgba(8,145,178,0.82))] p-6 text-white shadow-sm">
        <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-100">Dataset Info</p>
        <h3 className="mt-2 text-2xl font-semibold">{report.info.source}</h3>
        <p className="mt-3 max-w-3xl text-sm leading-7 text-cyan-50">{report.info.description}</p>
      </article>
    </section>
  );
}

export default DataReport;
