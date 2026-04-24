import React, { useEffect, useRef, useState } from 'react';
import { clearChatHistory, fetchChatHistory, sendQuery } from '../lib/chatApi';

const EMPTY_STATE = {
  role: 'assistant',
  text: 'Say hello, ask what I can do, or request an ocean chart like average temperature in the Arabian Sea.',
};
const CHAT_STORAGE_KEY = 'floatchat_messages_v1';

function normalizeMessage(message) {
  return {
    role: message?.role === 'user' ? 'user' : 'assistant',
    text: typeof message?.text === 'string' && message.text.trim() ? message.text : 'No response text available.',
    insight: typeof message?.insight === 'string' && message.insight.trim() ? message.insight : '',
    chart: isRenderableChart(message?.chart) ? message.chart : null,
  };
}

function loadStoredMessages() {
  try {
    const raw = window.localStorage.getItem(CHAT_STORAGE_KEY);
    if (!raw) {
      return [];
    }

    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      return [];
    }

    return parsed.map(normalizeMessage);
  } catch {
    return [];
  }
}

function isRenderableChart(chart) {
  return Boolean(
    chart &&
      typeof chart === 'object' &&
      Array.isArray(chart.data) &&
      chart.data.length > 0 &&
      chart.data.every((trace) => trace && typeof trace === 'object')
  );
}

function ChartBlock({ chart }) {
  const containerRef = useRef(null);
  const [renderError, setRenderError] = useState('');
  const canRenderChart = isRenderableChart(chart);

  useEffect(() => {
    if (!canRenderChart) {
      setRenderError('');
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
            ...((chart.layout && typeof chart.layout === 'object') ? chart.layout : {}),
          },
          { displayModeBar: false, responsive: true }
        );

        setRenderError('');
      } catch (error) {
        if (!cancelled) {
          setRenderError('The chart could not be displayed, but the text answer is still available.');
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
  }, [canRenderChart, chart]);

  if (!canRenderChart) {
    return null;
  }

  if (renderError) {
    return (
      <div className="mt-3 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
        {renderError}
      </div>
    );
  }

  return (
    <div className="mt-3 overflow-hidden rounded-2xl border border-sky-100 bg-white/80 p-2">
      <div
        ref={containerRef}
        className="min-h-[320px] w-full"
      />
    </div>
  );
}

class ChatErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <section className="mx-auto rounded-3xl border border-rose-200 bg-white p-6 text-rose-700 shadow-sm">
          The chat panel hit a rendering error. Refresh the page or clear the chat to continue.
        </section>
      );
    }

    return this.props.children;
  }
}

function ChatPanel() {
  const [messages, setMessages] = useState(() => loadStoredMessages());
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const listRef = useRef(null);

  useEffect(() => {
    let active = true;

    const loadHistory = async () => {
      try {
        const history = await fetchChatHistory();
        if (!active) {
          return;
        }

        const normalizedHistory = history.map(normalizeMessage);
        if (normalizedHistory.length) {
          setMessages(normalizedHistory);
          return;
        }

        setMessages((current) => (current.length ? current : [EMPTY_STATE]));
      } catch (loadError) {
        if (!active) {
          return;
        }

        setMessages((current) => (current.length ? current : [EMPTY_STATE]));
        setError(loadError.message || 'Unable to load chat history.');
      }
    };

    loadHistory();

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight;
    }
  }, [messages, isLoading]);

  useEffect(() => {
    try {
      const storableMessages =
        messages.length === 1 && messages[0].text === EMPTY_STATE.text ? [] : messages.map(normalizeMessage);
      window.localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(storableMessages));
    } catch {
      // Ignore local storage failures and keep the chat usable.
    }
  }, [messages]);

  const handleSubmit = async (event) => {
    event.preventDefault();

    const trimmed = input.trim();
    if (!trimmed || isLoading) {
      return;
    }

    const userMessage = { role: 'user', text: trimmed };
    setMessages((current) => {
      const nextMessages = current.length === 1 && current[0].text === EMPTY_STATE.text ? [] : current;
      return [...nextMessages, userMessage];
    });
    setInput('');
    setError('');
    setIsLoading(true);

    try {
      const response = await sendQuery(trimmed);
      setMessages((current) => [
        ...current,
        normalizeMessage({
          role: 'assistant',
          text: response.text_answer,
          insight: response.insight || '',
          chart: response.chart || null,
        }),
      ]);
    } catch (requestError) {
      setMessages((current) => [
        ...current,
        normalizeMessage({
          role: 'assistant',
          text: requestError.message || 'Something went wrong while contacting the ocean data service.',
          insight: '',
        }),
      ]);
      setError(requestError.message || 'Request failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleClear = async () => {
    if (isLoading) {
      return;
    }

    setError('');

    try {
      await clearChatHistory();
      window.localStorage.removeItem(CHAT_STORAGE_KEY);
      setMessages([EMPTY_STATE]);
    } catch (clearError) {
      setError(clearError.message || 'Unable to clear chat history.');
    }
  };

  const canSend = input.trim().length > 0 && !isLoading;

  return (
    <section className="mx-auto flex h-[82vh] min-h-[760px] w-full max-w-[92rem] flex-col overflow-hidden rounded-[36px] border border-sky-200 bg-white shadow-[0_40px_110px_-52px_rgba(14,116,144,0.45)]">
      <header className="flex flex-col gap-5 border-b border-sky-200 bg-[linear-gradient(135deg,rgba(224,242,254,0.98),rgba(240,249,255,0.98)_50%,rgba(219,234,254,0.98))] px-6 py-6 sm:flex-row sm:items-end sm:justify-between sm:px-8">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.22em] text-sky-700">AI Ocean Chat</p>
          <h2 className="mt-2 text-2xl font-semibold text-slate-900 sm:text-3xl">Query to visualization workflow</h2>
          <p className="mt-3 max-w-3xl text-base leading-8 text-slate-600">
            Ask a conversational question or an ocean analytics query. The assistant replies with text, keeps the chat context visible, and shows charts when the request maps to data.
          </p>
        </div>

        <button
          type="button"
          onClick={handleClear}
          disabled={isLoading}
          className="inline-flex items-center justify-center rounded-full border border-sky-200 bg-white px-5 py-3 text-base font-semibold text-sky-700 transition hover:border-sky-300 hover:bg-sky-50 disabled:cursor-not-allowed disabled:border-slate-200 disabled:text-slate-400"
        >
          Clear Chat
        </button>
      </header>

      <div
        ref={listRef}
        className="chat-scroll flex-1 space-y-5 overflow-y-auto bg-[radial-gradient(circle_at_top,rgba(125,211,252,0.18),transparent_55%),linear-gradient(180deg,#f8fdff_0%,#eef8ff_100%)] px-5 py-6 sm:px-8"
      >
        {messages.map((message, index) => (
          <MessageBubble key={`${message.role}-${index}-${message.text.slice(0, 24)}`} message={message} />
        ))}

        {isLoading && (
          <article className="flex justify-start">
            <div className="inline-flex items-center gap-3 rounded-[24px] border border-sky-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-sm">
              <span className="h-2.5 w-2.5 animate-bounce rounded-full bg-sky-300 [animation-delay:-0.2s]" />
              <span className="h-2.5 w-2.5 animate-bounce rounded-full bg-sky-400" />
              <span className="h-2.5 w-2.5 animate-bounce rounded-full bg-blue-400 [animation-delay:0.2s]" />
              <span>Thinking...</span>
            </div>
          </article>
        )}
      </div>

      <footer className="border-t border-sky-200 bg-white px-5 py-5 sm:px-8">
        {error && (
          <p className="mb-4 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </p>
        )}

        <form onSubmit={handleSubmit} className="rounded-[32px] border border-sky-200 bg-sky-50 p-3 shadow-inner shadow-sky-100/60">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Try: average temperature in Arabian Sea 2023"
              rows={3}
              className="min-h-[104px] w-full resize-none rounded-[24px] border-0 bg-transparent px-4 py-4 text-base leading-7 text-slate-800 outline-none placeholder:text-slate-500"
            />
            <button
              type="submit"
              disabled={!canSend}
              className="inline-flex h-14 min-w-[120px] items-center justify-center rounded-full bg-sky-600 px-6 text-base font-semibold text-white transition hover:bg-sky-500 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500"
            >
              {isLoading ? 'Sending...' : 'Send'}
            </button>
          </div>
        </form>
      </footer>
    </section>
  );
}

function MessageBubble({ message }) {
  const fromUser = message.role === 'user';
  const shouldShowInsightBlock =
    !fromUser &&
    message.insight &&
    !message.text.toLowerCase().includes(`insight: ${message.insight}`.toLowerCase());

  return (
    <article className={['flex', fromUser ? 'justify-end' : 'justify-start'].join(' ')}>
      <div
        className={[
          'max-w-[94%] rounded-[28px] px-5 py-4 text-base leading-8 shadow-sm sm:max-w-[86%] lg:max-w-[78%]',
          fromUser
            ? 'bg-sky-600 text-white'
            : 'border border-sky-200 bg-white text-slate-800',
        ].join(' ')}
      >
        <p className="m-0 whitespace-pre-wrap">{message.text}</p>
        {shouldShowInsightBlock && (
          <div className="mt-3 rounded-2xl border border-teal-100 bg-teal-50/80 px-4 py-3 text-sm leading-7 text-teal-900">
            <p className="m-0 text-xs font-bold uppercase tracking-[0.18em] text-teal-700">Insight</p>
            <p className="mt-2 mb-0 whitespace-pre-wrap">{message.insight}</p>
          </div>
        )}
        {!fromUser && <ChartBlock chart={message.chart} />}
      </div>
    </article>
  );
}

function ChatUI() {
  return (
    <ChatErrorBoundary>
      <ChatPanel />
    </ChatErrorBoundary>
  );
}

export default ChatUI;
