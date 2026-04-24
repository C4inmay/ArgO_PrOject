import ChatUI from '../components/ChatUI';

function Home() {
  return (
    <div className="space-y-5">
      <section className="mx-auto w-full max-w-4xl rounded-3xl border border-sky-200 bg-gradient-to-r from-white via-sky-50 to-blue-50 px-6 py-5 shadow-sm">
        <p className="text-xs font-bold uppercase tracking-[0.2em] text-sky-700">Homepage</p>
        <h2 className="mt-1 text-2xl font-semibold text-slate-900">Ask and generate ocean visualizations</h2>
        <p className="mt-1 text-sm text-slate-600">
          Use natural language to query currents, temperature, salinity, and ecosystem indicators.
        </p>
      </section>

      <ChatUI />
    </div>
  );
}

export default Home;
