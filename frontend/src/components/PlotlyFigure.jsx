import { useEffect, useRef, useState } from 'react';

function canRenderChart(chart) {
  return Boolean(
    chart &&
      typeof chart === 'object' &&
      Array.isArray(chart.data) &&
      chart.data.length > 0
  );
}

function PlotlyFigure({ chart, className = '' }) {
  const containerRef = useRef(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!canRenderChart(chart)) {
      setError('');
      return undefined;
    }

    let cancelled = false;
    let plotlyInstance = null;

    const renderChart = async () => {
      try {
        const PlotlyModule = await import('plotly.js-dist-min');
        plotlyInstance = PlotlyModule.default || PlotlyModule;

        if (cancelled || !containerRef.current) {
          return;
        }

        await plotlyInstance.newPlot(
          containerRef.current,
          chart.data,
          {
            autosize: true,
            paper_bgcolor: 'rgba(255,255,255,0)',
            plot_bgcolor: 'rgba(255,255,255,0)',
            font: { color: '#0f172a', family: 'Manrope, Segoe UI, sans-serif' },
            ...(chart.layout && typeof chart.layout === 'object' ? chart.layout : {}),
          },
          { displayModeBar: false, responsive: true }
        );
        setError('');
      } catch {
        if (!cancelled) {
          setError('Chart rendering is temporarily unavailable.');
        }
      }
    };

    renderChart();

    return () => {
      cancelled = true;
      if (plotlyInstance && containerRef.current) {
        plotlyInstance.purge(containerRef.current);
      }
    };
  }, [chart]);

  if (!canRenderChart(chart)) {
    return (
      <div className="rounded-2xl border border-dashed border-sky-200 bg-sky-50/70 px-4 py-12 text-center text-sm text-slate-500">
        No chart data available.
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-amber-200 bg-amber-50 px-4 py-6 text-sm text-amber-800">
        {error}
      </div>
    );
  }

  return <div ref={containerRef} className={['min-h-[320px] w-full', className].join(' ')} />;
}

export default PlotlyFigure;
