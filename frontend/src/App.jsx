import { useState } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import Navbar from './components/Navbar';
import Home from './pages/Home';
import LiveMap from './pages/LiveMap';
import Search from './pages/Search';
import DataReport from './pages/DataReport';
import DownloadData from './pages/DownloadData';
import './App.css';

function App() {
  const [isMenuOpen, setIsMenuOpen] = useState(false);

  return (
    <BrowserRouter>
      <div className="min-h-screen bg-sky-50 text-slate-900">
        <div className="pointer-events-none fixed inset-0 -z-10 bg-[radial-gradient(circle_at_top_left,rgba(186,230,253,0.95),transparent_45%),radial-gradient(circle_at_80%_15%,rgba(147,197,253,0.65),transparent_35%),radial-gradient(circle_at_bottom,rgba(224,242,254,0.95),transparent_65%)]" />
        <Navbar
          isMenuOpen={isMenuOpen}
          onToggleMenu={() => setIsMenuOpen((prev) => !prev)}
          onCloseMenu={() => setIsMenuOpen(false)}
        />

        <main className="mx-auto w-full max-w-[96rem] px-4 pb-10 pt-6 sm:px-6">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/map" element={<LiveMap />} />
            <Route path="/search" element={<Search />} />
            <Route path="/page1" element={<DataReport />} />
            <Route path="/page2" element={<DownloadData />} />
            <Route path="/page3" element={<LiveMap />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
