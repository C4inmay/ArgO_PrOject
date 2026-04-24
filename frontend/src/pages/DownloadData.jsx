import { useState } from 'react';
import { fetchPreparedDownload, prepareDatasetDownload } from '../lib/chatApi';

const INITIAL_FORM = {
  start_date: '',
  end_date: '',
  lat_min: '-30',
  lat_max: '30',
  lon_min: '40',
  lon_max: '110',
  depth_min: '0',
  depth_max: '500',
  format: 'csv',
};

function Field({ label, children }) {
  return (
    <label className="space-y-2">
      <span className="text-sm font-semibold text-slate-700">{label}</span>
      {children}
    </label>
  );
}

function DownloadData() {
  const [form, setForm] = useState(INITIAL_FORM);
  const [isPreparing, setIsPreparing] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  const [preparedDownload, setPreparedDownload] = useState(null);

  const updateField = (key, value) => {
    setForm((current) => ({ ...current, [key]: value }));
    setPreparedDownload(null);
    setStatus('');
  };

  const buildPayload = () => ({
    start_date: form.start_date || null,
    end_date: form.end_date || null,
    lat_range: [Number(form.lat_min), Number(form.lat_max)],
    lon_range: [Number(form.lon_min), Number(form.lon_max)],
    depth_range: [Number(form.depth_min), Number(form.depth_max)],
    format: form.format,
  });

  const triggerBrowserDownload = ({ blob, disposition }, fallbackName) => {
    const fileNameMatch = disposition.match(/filename=\"?([^"]+)\"?/i);
    const fileName = fileNameMatch?.[1] || fallbackName;
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = fileName;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
    return fileName;
  };

  const handlePrepare = async (event) => {
    event.preventDefault();
    setError('');
    setStatus('');
    setPreparedDownload(null);
    setIsPreparing(true);

    try {
      const prepared = await prepareDatasetDownload(buildPayload());
      setPreparedDownload(prepared);
      setStatus(
        `${prepared.status} ${prepared.record_count.toLocaleString()} rows prepared as ${prepared.file_name}.`
      );
    } catch (prepareError) {
      setError(prepareError.message || 'Unable to prepare the requested dataset.');
    } finally {
      setIsPreparing(false);
    }
  };

  const handleDownload = async () => {
    if (!preparedDownload?.download_id) {
      return;
    }

    setError('');
    setIsDownloading(true);
    try {
      const response = await fetchPreparedDownload(preparedDownload.download_id);
      const fileName = triggerBrowserDownload(
        response,
        preparedDownload.file_name || (form.format === 'netcdf' ? 'argo_download.nc' : 'argo_download.csv')
      );
      setStatus(`Data prepared and downloaded: ${fileName}`);
    } catch (downloadError) {
      setError(downloadError.message || 'Unable to download the prepared dataset.');
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <section className="space-y-6">
      <div className="rounded-[32px] border border-sky-200 bg-[linear-gradient(135deg,rgba(255,255,255,0.98),rgba(240,253,250,0.96)_50%,rgba(224,242,254,0.98))] p-6 shadow-sm">
        <p className="text-xs font-bold uppercase tracking-[0.22em] text-teal-700">Download Data</p>
        <h2 className="mt-2 text-3xl font-semibold text-slate-900">Export filtered Argo observations</h2>
        <p className="mt-3 max-w-3xl text-sm leading-7 text-slate-600">
          Build a constrained data extract by time, space, and depth, then download it as CSV for analysis or NetCDF
          for scientific workflows.
        </p>
      </div>

      <form onSubmit={handlePrepare} className="grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
        <article className="rounded-[32px] border border-sky-200 bg-white p-6 shadow-sm">
          <div className="grid gap-5 md:grid-cols-2">
            <Field label="Start Date">
              <input
                type="date"
                value={form.start_date}
                onChange={(event) => updateField('start_date', event.target.value)}
                className="w-full rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-slate-800 outline-none focus:border-sky-400"
              />
            </Field>
            <Field label="End Date">
              <input
                type="date"
                value={form.end_date}
                onChange={(event) => updateField('end_date', event.target.value)}
                className="w-full rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-slate-800 outline-none focus:border-sky-400"
              />
            </Field>
            <Field label="Latitude Min">
              <input
                type="number"
                value={form.lat_min}
                onChange={(event) => updateField('lat_min', event.target.value)}
                className="w-full rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-slate-800 outline-none focus:border-sky-400"
              />
            </Field>
            <Field label="Latitude Max">
              <input
                type="number"
                value={form.lat_max}
                onChange={(event) => updateField('lat_max', event.target.value)}
                className="w-full rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-slate-800 outline-none focus:border-sky-400"
              />
            </Field>
            <Field label="Longitude Min">
              <input
                type="number"
                value={form.lon_min}
                onChange={(event) => updateField('lon_min', event.target.value)}
                className="w-full rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-slate-800 outline-none focus:border-sky-400"
              />
            </Field>
            <Field label="Longitude Max">
              <input
                type="number"
                value={form.lon_max}
                onChange={(event) => updateField('lon_max', event.target.value)}
                className="w-full rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-slate-800 outline-none focus:border-sky-400"
              />
            </Field>
            <Field label="Depth Min (m)">
              <input
                type="number"
                value={form.depth_min}
                onChange={(event) => updateField('depth_min', event.target.value)}
                className="w-full rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-slate-800 outline-none focus:border-sky-400"
              />
            </Field>
            <Field label="Depth Max (m)">
              <input
                type="number"
                value={form.depth_max}
                onChange={(event) => updateField('depth_max', event.target.value)}
                className="w-full rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-sm text-slate-800 outline-none focus:border-sky-400"
              />
            </Field>
          </div>
        </article>

        <article className="rounded-[32px] border border-sky-200 bg-[linear-gradient(160deg,rgba(12,74,110,0.96),rgba(13,148,136,0.88))] p-6 text-white shadow-sm">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-cyan-100">Export Settings</p>

          <Field label="Format">
            <select
              value={form.format}
              onChange={(event) => updateField('format', event.target.value)}
              className="mt-2 w-full rounded-2xl border border-cyan-200/30 bg-white/10 px-4 py-3 text-sm text-white outline-none focus:border-cyan-100"
            >
              <option value="csv" className="text-slate-900">CSV</option>
              <option value="netcdf" className="text-slate-900">NetCDF</option>
            </select>
          </Field>

          <div className="mt-6 rounded-3xl border border-white/15 bg-white/10 p-5 text-sm leading-7 text-cyan-50">
            CSV exports are easy to open in notebooks and spreadsheets. NetCDF exports preserve scientific metadata and
            are better for gridded or profile workflows.
          </div>

          {preparedDownload && (
            <div className="mt-6 rounded-2xl border border-emerald-200/40 bg-emerald-500/10 px-4 py-4 text-sm text-emerald-50">
              <p className="m-0 font-semibold">Data prepared</p>
              <p className="mt-2 mb-0">
                {preparedDownload.record_count.toLocaleString()} rows ready in {preparedDownload.file_name}.
              </p>
            </div>
          )}

          {error && (
            <div className="mt-6 rounded-2xl border border-rose-200/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-100">
              {error}
            </div>
          )}

          {status && (
            <div className="mt-6 rounded-2xl border border-emerald-200/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-50">
              {status}
            </div>
          )}

          <button
            type="submit"
            disabled={isPreparing || isDownloading}
            className="mt-8 inline-flex min-h-14 w-full items-center justify-center rounded-full bg-white px-6 text-base font-semibold text-sky-800 transition hover:bg-cyan-50 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
          >
            {isPreparing ? 'Preparing data...' : 'Prepare Data'}
          </button>

          <button
            type="button"
            onClick={handleDownload}
            disabled={!preparedDownload || isPreparing || isDownloading}
            className="mt-4 inline-flex min-h-14 w-full items-center justify-center rounded-full border border-white/30 bg-white/10 px-6 text-base font-semibold text-white transition hover:bg-white/20 disabled:cursor-not-allowed disabled:border-white/10 disabled:bg-white/5 disabled:text-white/40"
          >
            {isDownloading ? 'Downloading...' : 'Download Prepared File'}
          </button>
        </article>
      </form>
    </section>
  );
}

export default DownloadData;
