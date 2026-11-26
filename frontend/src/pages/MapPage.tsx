/**
 * MapPage.tsx - Phase 11: Leaflet Geospatial Field Registry & Regional Residue Aggregation.
 */
import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import toast from 'react-hot-toast';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { PageHeader } from '../components/layout/PageHeader';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Alert } from '../components/ui/Alert';
import { FormField } from '../components/ui/FormField';

interface FieldItem {
  id: number;
  name: string;
  crop_type: string;
  area_ha: number;
  latitude: number;
  longitude: number;
  soil_type: string | null;
  estimated_biomass_t: number;
  notes: string | null;
}

interface RegionalSummary {
  total_fields: number;
  total_area_ha: number;
  total_estimated_biomass_t: number;
  by_crop: Record<string, { fields: number; area_ha: number; biomass_t: number }>;
  note: string;
}

export const MapPage: React.FC = () => {
  const { token } = useAuth();
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  const [fields, setFields] = useState<FieldItem[]>([]);
  const [summary, setSummary] = useState<RegionalSummary | null>(null);
  const [name, setName] = useState('Plot North-A');
  const [crop, setCrop] = useState('rice');
  const [areaHa, setAreaHa] = useState('2.5');
  const [lat, setLat] = useState('30.9010');
  const [lng, setLng] = useState('75.8573');
  const [soilType, setSoilType] = useState('loamy');
  const [saving, setSaving] = useState(false);

  const loadData = async () => {
    try {
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
      const [fRes, sRes] = await Promise.all([
        fetch(`${API_BASE}/api/fields`, { headers }),
        fetch(`${API_BASE}/api/fields/regional-summary`),
      ]);
      if (fRes.ok) setFields((await fRes.json()) as FieldItem[]);
      if (sRes.ok) setSummary((await sRes.json()) as RegionalSummary);
    } catch {
      // ignore initial offline load
    }
  };

  useEffect(() => {
    let active = true;
    const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
    Promise.all([
      fetch(`${API_BASE}/api/fields`, { headers }).then((r) => (r.ok ? (r.json() as Promise<FieldItem[]>) : [])),
      fetch(`${API_BASE}/api/fields/regional-summary`).then((r) =>
        r.ok ? (r.json() as Promise<RegionalSummary | null>) : null
      ),
    ])
      .then(([fRows, sum]) => {
        if (!active) return;
        if (Array.isArray(fRows)) setFields(fRows);
        if (sum) setSummary(sum);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [token]);

  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;
    const map = L.map(mapContainerRef.current, { center: [28.7, 77.2], zoom: 5 });
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);
    const group = L.layerGroup().addTo(map);
    map.on('click', (evt: L.LeafletMouseEvent) => {
      setLat(evt.latlng.lat.toFixed(4));
      setLng(evt.latlng.lng.toFixed(4));
    });
    mapInstanceRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    const map = mapInstanceRef.current;
    if (!group || !map) return;
    group.clearLayers();

    fields.forEach((f) => {
      const marker = L.circleMarker([f.latitude, f.longitude], {
        radius: Math.min(18, Math.max(7, Math.sqrt(f.area_ha) * 4)),
        color: '#1b4332',
        fillColor: '#2f6240',
        fillOpacity: 0.72,
        weight: 2,
      });
      marker.bindPopup(
        `<strong>${f.name}</strong><br/>Crop: ${f.crop_type}<br/>Area: ${f.area_ha} ha<br/>Est. Biomass: ${f.estimated_biomass_t} t`
      );
      marker.addTo(group);
    });

    if (fields.length > 0) {
      map.setView([fields[0].latitude, fields[0].longitude], 8);
    }
  }, [fields]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;
      const res = await fetch(`${API_BASE}/api/fields`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          name,
          crop_type: crop,
          area_ha: parseFloat(areaHa),
          latitude: parseFloat(lat),
          longitude: parseFloat(lng),
          soil_type: soilType,
        }),
      });
      if (!res.ok) throw new Error('Failed to register field');
      toast.success('Field added to map registry.');
      void loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
      const res = await fetch(`${API_BASE}/api/fields/${id}`, { method: 'DELETE', headers });
      if (!res.ok) throw new Error('Delete failed');
      toast.success('Field removed.');
      void loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Geospatial Registry / Phase 11"
          title="Regional Field & Biomass Registry Map"
          description="Register farm plot coordinates, aggregate regional residue supply, and inspect field markers interactively."
        />

        <div style={{ marginBottom: 'var(--sp-6)' }}>
          <Alert variant="info" role="note" title="Coordinate provenance:">
            Markers and biomass totals reflect user-entered field registrations combined with FAO/IPCC RPR defaults — no satellite remote-sensing classification claim is implied. Click anywhere on the map to populate coordinates.
          </Alert>
        </div>

        <div className="two-col-layout">
          <Card className="stack stack--4">
            <h2 className="card__title">Register Field Plot</h2>
            <form onSubmit={handleCreate} className="calc-form">
              <FormField id="map-name" label="Plot / Village Name">
                <input id="map-name" className="field__input" value={name} onChange={(e) => setName(e.target.value)} required />
              </FormField>
              <div className="form-grid-2">
                <FormField id="map-crop" label="Residue Crop">
                  <select id="map-crop" className="field__select" value={crop} onChange={(e) => setCrop(e.target.value)}>
                    <option value="wheat">Wheat</option>
                    <option value="rice">Rice Straw</option>
                    <option value="maize">Maize Stover</option>
                    <option value="sugarcane">Sugarcane Trash</option>
                    <option value="rice_husk">Rice Husk</option>
                  </select>
                </FormField>
                <FormField id="map-area" label="Area (ha)">
                  <input id="map-area" type="number" step="0.1" min="0.1" className="field__input" value={areaHa} onChange={(e) => setAreaHa(e.target.value)} />
                </FormField>
              </div>
              <div className="form-grid-3">
                <FormField id="map-lat" label="Latitude">
                  <input id="map-lat" type="number" step="0.0001" className="field__input" value={lat} onChange={(e) => setLat(e.target.value)} />
                </FormField>
                <FormField id="map-lng" label="Longitude">
                  <input id="map-lng" type="number" step="0.0001" className="field__input" value={lng} onChange={(e) => setLng(e.target.value)} />
                </FormField>
                <FormField id="map-soil" label="Soil">
                  <select id="map-soil" className="field__select" value={soilType} onChange={(e) => setSoilType(e.target.value)}>
                    <option value="loamy">Loamy</option>
                    <option value="sandy">Sandy</option>
                    <option value="black">Black</option>
                    <option value="red">Red</option>
                  </select>
                </FormField>
              </div>
              <Button type="submit" fullWidth loading={saving}>
                {saving ? 'Registering…' : 'Register Field Location'}
              </Button>
            </form>

            {summary && (
              <div className="stack stack--2">
                <h3 className="card__title">Regional Summary</h3>
                <dl className="detail-list">
                  <dt>Registered Fields</dt>
                  <dd>{summary.total_fields}</dd>
                  <dt>Total Mapped Area</dt>
                  <dd>{summary.total_area_ha} ha</dd>
                  <dt>Est. Collectable Biomass</dt>
                  <dd>{summary.total_estimated_biomass_t} tonnes</dd>
                </dl>
              </div>
            )}
          </Card>

          <div className="stack stack--4">
            <Card>
              <div ref={mapContainerRef} className="leaflet-stage" aria-label="Interactive regional biomass map" />
            </Card>
            <Card>
              <h3 className="card__title" style={{ marginBottom: 'var(--sp-3)' }}>Registered Locations ({fields.length})</h3>
              {fields.length === 0 ? (
                <p className="text-sm text-muted">No fields registered yet.</p>
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Crop</th>
                        <th>Area (ha)</th>
                        <th>Est. Biomass</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {fields.map((f) => (
                        <tr key={f.id}>
                          <td>{f.name}</td>
                          <td><Badge variant="secondary">{f.crop_type}</Badge></td>
                          <td>{f.area_ha}</td>
                          <td>{f.estimated_biomass_t} t</td>
                          <td>
                            <Button type="button" variant="danger" size="sm" onClick={() => void handleDelete(f.id)}>
                              Remove
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          </div>
        </div>
      </Container>
    </div>
  );
};
