import { useEffect, useRef, useState } from 'react';
import { NavLink } from 'react-router-dom';

const topLinks = [
  { label: 'Home', path: '/' },
  { label: 'Live Map', path: '/map' },
  { label: 'Search', path: '/search' },
];

const sidebarLinks = [
  { label: 'Data Report', path: '/page1' },
  { label: 'Download Data', path: '/page2' },
  { label: 'Live Map', path: '/page3' },
];

const getTopClass = ({ isActive }) =>
  [
    'rounded-full px-3 py-2 text-sm font-semibold transition',
    isActive
      ? 'bg-sky-100 text-sky-700'
      : 'text-slate-600 hover:bg-sky-50 hover:text-sky-700',
  ].join(' ');

const getSidebarClass = ({ isActive }) =>
  [
    'rounded-xl px-4 py-3 text-sm font-medium transition',
    isActive
      ? 'bg-sky-100 text-sky-700'
      : 'text-slate-600 hover:bg-sky-50 hover:text-sky-700',
  ].join(' ');

function Navbar({ isMenuOpen, onToggleMenu, onCloseMenu }) {
  const headerRef = useRef(null);
  const [menuTopOffset, setMenuTopOffset] = useState(90);

  useEffect(() => {
    const updateOffset = () => {
      if (headerRef.current) {
        setMenuTopOffset(headerRef.current.getBoundingClientRect().height);
      }
    };

    updateOffset();
    window.addEventListener('resize', updateOffset);

    return () => {
      window.removeEventListener('resize', updateOffset);
    };
  }, []);

  return (
    <>
      <header ref={headerRef} className="sticky top-0 z-40 border-b border-sky-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex w-full max-w-7xl items-center justify-between px-4 py-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={onToggleMenu}
              className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-sky-200 text-sky-700 transition hover:border-sky-300 hover:bg-sky-50"
              aria-label="Toggle menu"
            >
              {isMenuOpen ? (
                <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" aria-hidden="true">
                  <path
                    d="m6 6 12 12M18 6 6 18"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                  />
                </svg>
              ) : (
                <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" aria-hidden="true">
                  <path
                    d="M4 7h16M4 12h16M4 17h16"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                  />
                </svg>
              )}
            </button>

            <div>
              <p className="text-xs font-bold uppercase tracking-[0.2em] text-sky-600">Oceanic Data Platform</p>
              <h1 className="text-lg font-semibold text-slate-900">Query to Visualization Studio</h1>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <nav className="hidden items-center gap-1 md:flex" aria-label="Top navigation">
              {topLinks.map((link) => (
                <NavLink key={link.path} to={link.path} className={getTopClass} end={link.path === '/'}>
                  {link.label}
                </NavLink>
              ))}
            </nav>

            <span className="hidden rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-medium text-sky-700 lg:inline-flex">
              Live ocean feeds
            </span>

            <button
              type="button"
              className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-sky-200 text-sky-700 transition hover:border-sky-300 hover:bg-sky-50"
              aria-label="Login"
              title="Login"
            >
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" aria-hidden="true">
                <path
                  d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm0 2c-4.4 0-8 2.2-8 5v1h16v-1c0-2.8-3.6-5-8-5Z"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </button>
          </div>
        </div>
      </header>

      <div className={[
        'fixed inset-x-0 bottom-0 z-30 transition',
        isMenuOpen ? 'pointer-events-auto opacity-100' : 'pointer-events-none opacity-0',
      ].join(' ')} style={{ top: menuTopOffset }}>
        <button
          type="button"
          onClick={onCloseMenu}
          className="absolute inset-0 bg-slate-900/35"
          aria-label="Close menu"
        />

        <aside className={[
          'relative h-full w-72 max-w-[85vw] overflow-y-auto border-r border-sky-200 bg-white p-4 text-slate-900 shadow-2xl transition-transform duration-200',
          isMenuOpen ? 'translate-x-0' : '-translate-x-full',
        ].join(' ')}>
          <p className="rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-xs uppercase tracking-[0.2em] text-sky-700">
            Analysis Pages
          </p>

          <nav className="mt-4 flex flex-col gap-1 pb-6" aria-label="Sidebar links">
            {sidebarLinks.map((link) => (
              <NavLink
                key={link.path}
                to={link.path}
                className={getSidebarClass}
                onClick={onCloseMenu}
                end={link.path === '/'}
              >
                {link.label}
              </NavLink>
            ))}
          </nav>
        </aside>
      </div>
    </>
  );
}

export default Navbar;
