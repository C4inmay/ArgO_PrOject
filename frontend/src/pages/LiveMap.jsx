import { useEffect, useState } from 'react';
import { MapContainer, Marker, Popup, TileLayer } from 'react-leaflet';
import { divIcon } from 'leaflet';
import { fetchArgoFloats } from '../lib/chatApi';

const floatIcon = divIcon({
  className: 'argo-float-marker',
  html: '<span />',
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

function LiveMap() {
  const [floats, setFloats] = useState([]);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let active = true;

    const load = async () => {
      try {
        const payload = await fetchArgoFloats();
        if (active) {
          setFloats(Array.isArray(payload) ? payload : []);
          setError('');
        }
      } catch (loadError) {
        if (active) {
          setFloats([]);
          setError(loadError.message || 'Unable to load live float positions.');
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
      <div className="rounded-[32px] border border-sky-200 bg-[linear-gradient(135deg,rgba(255,255,255,0.98),rgba(224,242,254,0.96)_40%,rgba(207,250,254,0.96))] p-6 shadow-sm">
        <p className="text-xs font-bold uppercase tracking-[0.22em] text-sky-700">Live Map</p>
        <h2 className="mt-2 text-3xl font-semibold text-slate-900">Active Argo float positions</h2>
        <p className="mt-3 max-w-3xl text-sm leading-7 text-slate-600">
          Explore the latest available float locations from the Argo program. Marker popups expose the float identifier
          so you can connect map positions back to downloaded records and chat-based analysis.
        </p>
      </div>

      {error && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {error}
        </div>
      )}

      <article className="overflow-hidden rounded-[32px] border border-sky-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-sky-100 px-5 py-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-sky-700">Argo Program Feed</p>
            <p className="mt-1 text-sm text-slate-600">
              {isLoading ? 'Loading float positions...' : `${floats.length} floats currently displayed`}
            </p>
          </div>
        </div>

        <div className="h-[620px] w-full">
          <MapContainer center={[8, 75]} zoom={3} scrollWheelZoom className="h-full w-full">
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {floats.map((floatPoint) => (
              <Marker
                key={`${floatPoint.id}-${floatPoint.lat}-${floatPoint.lon}`}
                position={[floatPoint.lat, floatPoint.lon]}
                icon={floatIcon}
              >
                <Popup>
                  <div className="space-y-1">
                    <strong>Float ID:</strong> {floatPoint.id}
                    <br />
                    <strong>Lat:</strong> {floatPoint.lat.toFixed(3)}
                    <br />
                    <strong>Lon:</strong> {floatPoint.lon.toFixed(3)}
                  </div>
                </Popup>
              </Marker>
            ))}
          </MapContainer>
        </div>
      </article>
    </section>
  );
}

export default LiveMap;
