/**
 * CaptureUploader.tsx
 * 
 * Interactive field photo uploader featuring:
 * - Drag-and-drop and mobile camera capture
 * - Visual interactive crop selector cards with agronomic badges
 * - 1-Click Sample Field Presets (Wheat, Rice, Maize) for instant interactive testing
 * - Image preview with metadata (resolution, file size) and remove/replace action
 * - Card placement guide modal / accordion
 */
import React, { useCallback, useRef, useState } from 'react';
import type { DragEvent, ChangeEvent } from 'react';
import type { CropType } from '../types/analysis';

interface Props {
  onSubmit: (params: {
    image: File;
    crop: CropType;
    area_m2: number;
    stubble_height?: number;
    moisture_override?: number;
    pyrolysis_temperature_c?: number;
    kiln_type?: 'retort' | 'kontiki' | 'batch';
    residue_density_kg_m3?: number;
    carbon_price_inr_per_tco2e?: number;
    soil_type?: 'red' | 'black' | 'sandy' | 'loamy';
    soil_ph?: number;
  }) => void;
  loading: boolean;
  onCancel?: () => void;
}

const CROP_METADATA: Record<CropType, {
  name: string;
  icon: string;
  stubbleDefault: number;
  bulkDensity: number;
  tag: string;
  description: string;
}> = {
  wheat: {
    name: 'Wheat Stubble',
    icon: '🌾',
    stubbleDefault: 0.08,
    bulkDensity: 65,
    tag: 'Desiccated Straw',
    description: 'Golden-tan residue. High C:N ratio; promotes legume rotation.',
  },
  rice: {
    name: 'Rice Paddy Straw',
    icon: '🌾',
    stubbleDefault: 0.10,
    bulkDensity: 70,
    tag: 'Siliceous Straw',
    description: 'Pale, high-silica straw with elevated residual harvest moisture.',
  },
  maize: {
    name: 'Maize Stover',
    icon: '🌽',
    stubbleDefault: 0.12,
    bulkDensity: 55,
    tag: 'Coarse Stalks & Husks',
    description: 'Thick lignified stover; higher dry biomass per unit volume.',
  },
};

/**
 * Procedurally render a realistic crop field image with a calibration card
 * onto an off-screen HTML5 Canvas and convert to a File object.
 */
function createSyntheticFieldFile(crop: CropType): Promise<File> {
  return new Promise((resolve) => {
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = 480;
    const ctx = canvas.getContext('2d')!;

    // 1. Soil background
    const soilGradient = ctx.createLinearGradient(0, 0, 640, 480);
    if (crop === 'rice') {
      soilGradient.addColorStop(0, '#5a4f43');
      soilGradient.addColorStop(1, '#3e362e');
    } else if (crop === 'maize') {
      soilGradient.addColorStop(0, '#66533f');
      soilGradient.addColorStop(1, '#47392a');
    } else {
      soilGradient.addColorStop(0, '#735f4b');
      soilGradient.addColorStop(1, '#534232');
    }
    ctx.fillStyle = soilGradient;
    ctx.fillRect(0, 0, 640, 480);

    // Soil texture noise
    for (let i = 0; i < 2500; i++) {
      const x = Math.random() * 640;
      const y = Math.random() * 480;
      const r = Math.random() * 2 + 1;
      ctx.fillStyle = Math.random() > 0.5 ? 'rgba(0,0,0,0.12)' : 'rgba(255,255,255,0.06)';
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fill();
    }

    // 2. Crop straw strands
    const numStraws = crop === 'maize' ? 120 : crop === 'rice' ? 380 : 320;
    ctx.lineWidth = crop === 'maize' ? 7 : crop === 'rice' ? 2.5 : 3.5;
    ctx.lineCap = 'round';

    const colors = crop === 'rice'
      ? ['#e6dbb8', '#d9cca3', '#f0e6c8', '#c9bd93']
      : crop === 'maize'
      ? ['#d4b270', '#bfa061', '#e0c78b', '#8f7341']
      : ['#e5c158', '#d6b045', '#edd279', '#bfa141'];

    for (let i = 0; i < numStraws; i++) {
      const x1 = Math.random() * 640;
      const y1 = Math.random() * 480;
      const len = Math.random() * 70 + 25;
      const angle = Math.random() * Math.PI * 2;
      const x2 = x1 + Math.cos(angle) * len;
      const y2 = y1 + Math.sin(angle) * len;

      ctx.strokeStyle = colors[Math.floor(Math.random() * colors.length)];
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();
    }

    // 3. Calibration ID-1 card (8.56cm x 5.4cm aspect ratio ≈ 1.586)
    const cardW = 120;
    const cardH = 76;
    const cardX = 40;
    const cardY = 360;

    // Subtle drop shadow
    ctx.fillStyle = 'rgba(0, 0, 0, 0.35)';
    ctx.fillRect(cardX + 4, cardY + 4, cardW, cardH);

    // Card body
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(cardX, cardY, cardW, cardH);

    // Card border & elements
    ctx.strokeStyle = '#2d6e4e';
    ctx.lineWidth = 2;
    ctx.strokeRect(cardX, cardY, cardW, cardH);

    // Chip & magnetic stripe simulation for realism
    ctx.fillStyle = '#d4af37';
    ctx.fillRect(cardX + 10, cardY + 22, 22, 18);
    ctx.fillStyle = '#2d6e4e';
    ctx.font = 'bold 9px sans-serif';
    ctx.fillText('ID-1 CALIBRATION', cardX + 10, cardY + 62);

    canvas.toBlob((blob) => {
      if (blob) {
        const file = new File([blob], `sample_${crop}_field.jpg`, { type: 'image/jpeg' });
        resolve(file);
      }
    }, 'image/jpeg', 0.92);
  });
}

export const CaptureUploader: React.FC<Props> = ({ onSubmit, loading, onCancel }) => {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [imgDimensions, setImgDimensions] = useState<{ w: number; h: number } | null>(null);
  const [dragging, setDragging] = useState(false);
  const [crop, setCrop] = useState<CropType>('wheat');
  const [area, setArea] = useState<string>('1.0');
  const [height, setHeight] = useState<string>('');
  const [moisture, setMoisture] = useState<string>('');
  const [temperature, setTemperature] = useState<string>('500');
  const [kilnType, setKilnType] = useState<'retort' | 'kontiki' | 'batch'>('retort');
  const [density, setDensity] = useState<string>('');
  const [carbonPrice, setCarbonPrice] = useState<string>('1200');
  const [soilType, setSoilType] = useState<'red' | 'black' | 'sandy' | 'loamy'>('loamy');
  const [soilPh, setSoilPh] = useState<string>('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [showGuide, setShowGuide] = useState(false);
  const [presetLoading, setPresetLoading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);

  const acceptFile = useCallback((f: File) => {
    if (!f.type.match(/^image\/(jpeg|png|jpg)$/)) {
      setErrors(e => ({ ...e, file: 'Only JPEG or PNG images are accepted.' }));
      return;
    }
    if (f.size > 20 * 1024 * 1024) {
      setErrors(e => ({ ...e, file: 'File must be smaller than 20 MB.' }));
      return;
    }
    setErrors(e => { const n = { ...e }; delete n.file; return n; });
    setFile(f);
    const url = URL.createObjectURL(f);
    setPreview(url);

    // Read image dimensions
    const img = new Image();
    img.onload = () => {
      setImgDimensions({ w: img.width, h: img.height });
    };
    img.src = url;
  }, []);

  const handlePresetSelect = async (selectedCrop: CropType) => {
    setPresetLoading(true);
    setCrop(selectedCrop);
    setHeight(String(CROP_METADATA[selectedCrop].stubbleDefault));
    try {
      const sampleFile = await createSyntheticFieldFile(selectedCrop);
      acceptFile(sampleFile);
    } catch {
      // fallback
    } finally {
      setPresetLoading(false);
    }
  };

  const handleClearFile = (e: React.MouseEvent) => {
    e.stopPropagation();
    setFile(null);
    setPreview(null);
    setImgDimensions(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const onDrop = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files[0];
    if (f) acceptFile(f);
  }, [acceptFile]);

  const onFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) acceptFile(f);
  };

  const handleCameraCapture = (e: React.MouseEvent<HTMLButtonElement>) => {
    e.stopPropagation();
    cameraInputRef.current?.click();
  };

  const validate = (): boolean => {
    const e: Record<string, string> = {};
    if (!file) e.file = 'Please upload or capture a crop residue photograph.';
    const a = parseFloat(area);
    if (isNaN(a) || a <= 0) e.area = 'Area must be a positive number.';
    if (a > 10000) e.area = 'Area cannot exceed 10,000 m².';
    if (height) {
      const h = parseFloat(height);
      if (isNaN(h) || h <= 0) e.height = 'Stubble height must be a positive number.';
      if (h > 5.0) e.height = 'Stubble height cannot exceed 5 m.';
    }
    if (moisture) {
      const m = parseFloat(moisture);
      if (isNaN(m) || m < 0 || m >= 1) e.moisture = 'Moisture must be in [0, 1).';
    }
    if (density) {
      const d = parseFloat(density);
      if (isNaN(d) || d < 1 || d > 2000) e.density = 'Use a residue density between 1 and 2000 kg/m³.';
    }
    const price = parseFloat(carbonPrice);
    if (isNaN(price) || price < 0 || price > 100000) e.carbonPrice = 'Use a carbon price between ₹0 and ₹100,000 per tonne.';
    if (soilPh) {
      const ph = parseFloat(soilPh);
      if (isNaN(ph) || ph < 3 || ph > 11) e.soilPh = 'Soil pH must be between 3 and 11.';
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate() || !file) return;
    onSubmit({
      image: file,
      crop,
      area_m2: parseFloat(area),
      stubble_height: height ? parseFloat(height) : CROP_METADATA[crop].stubbleDefault,
      moisture_override: moisture ? parseFloat(moisture) : undefined,
      pyrolysis_temperature_c: parseFloat(temperature),
      kiln_type: kilnType,
      residue_density_kg_m3: density ? parseFloat(density) : undefined,
      carbon_price_inr_per_tco2e: parseFloat(carbonPrice),
      soil_type: soilType,
      soil_ph: soilPh ? parseFloat(soilPh) : undefined,
    });
  };

  return (
    <form onSubmit={handleSubmit} className="stack stack--8" noValidate>
      {/* 1. Interactive Crop Selection Cards */}
      <div>
        <label className="field__label" style={{ marginBottom: 'var(--sp-2)' }}>
          Select Crop Variety
          <span className="field__hint" style={{ display: 'inline', marginLeft: 6 }}>
            Adjusts default bulk density, stubble height, and spectral biochemical baselines
          </span>
        </label>
        <div className="crop-selector-grid">
          {(Object.keys(CROP_METADATA) as CropType[]).map((cKey) => {
            const meta = CROP_METADATA[cKey];
            const isSelected = crop === cKey;
            return (
              <button
                type="button"
                key={cKey}
                className={`crop-card ${isSelected ? 'crop-card--selected' : ''}`}
                onClick={() => {
                  setCrop(cKey);
                  if (!height) setHeight(String(meta.stubbleDefault));
                }}
              >
                <div className="crop-card__header">
                  <span className="crop-card__icon">{meta.icon}</span>
                  <span className="crop-card__tag">{meta.tag}</span>
                </div>

                <div className="crop-card__title">{meta.name}</div>
                <div className="crop-card__desc">{meta.description}</div>
                <div className="crop-card__specs">
                  <span>Height: <b>{(meta.stubbleDefault * 100).toFixed(0)} cm</b></span>
                  <span>Density: <b>{meta.bulkDensity} kg/m³</b></span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      <div className="quick-input-grid" aria-label="Optional estimate settings">
        <div className="field">
          <label htmlFor="density-input" className="field__label">Residue load <span className="field__hint">(optional kg/m³)</span></label>
          <input id="density-input" type="number" min="1" max="2000" className="field__input" value={density} onChange={e => setDensity(e.target.value)} placeholder="Use crop default" />
          {errors.density && <span className="field__error">{errors.density}</span>}
        </div>
        <div className="field">
          <label htmlFor="carbon-price-input" className="field__label">Carbon price <span className="field__hint">(₹ / tCO₂e)</span></label>
          <input id="carbon-price-input" type="number" min="0" max="100000" className="field__input" value={carbonPrice} onChange={e => setCarbonPrice(e.target.value)} />
          {errors.carbonPrice && <span className="field__error">{errors.carbonPrice}</span>}
        </div>
        <div className="field">
          <label htmlFor="soil-type-input" className="field__label">Soil type <span className="field__hint">(optional)</span></label>
          <select id="soil-type-input" className="field__select" value={soilType} onChange={e => setSoilType(e.target.value as typeof soilType)}>
            <option value="loamy">Loamy soil</option>
            <option value="red">Red soil</option>
            <option value="black">Black soil</option>
            <option value="sandy">Sandy soil</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="soil-ph-input" className="field__label">Soil pH <span className="field__hint">(optional)</span></label>
          <input id="soil-ph-input" type="number" min="3" max="11" step="0.1" className="field__input" value={soilPh} onChange={e => setSoilPh(e.target.value)} placeholder="e.g. 6.5" />
          {errors.soilPh && <span className="field__error">{errors.soilPh}</span>}
        </div>
      </div>

      {/* 2. Upload Zone with Interactive States */}
      <div>
        <div className="cluster" style={{ justifyContent: 'space-between', alignItems: 'center', marginBottom: 'var(--sp-2)' }}>
          <label className="field__label" style={{ marginBottom: 0 }}>
            Field Photograph
          </label>
          {/* Quick Demo Preset Pills */}
          <div className="preset-pill-group">
            <span style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)', marginRight: 4 }}>
              Try sample field:
            </span>
            <button
              type="button"
              className="btn btn--subtle-pill"
              disabled={presetLoading || loading}
              onClick={() => handlePresetSelect('wheat')}
            >
              🌾 Wheat
            </button>
            <button
              type="button"
              className="btn btn--subtle-pill"
              disabled={presetLoading || loading}
              onClick={() => handlePresetSelect('rice')}
            >
              🌾 Rice
            </button>
            <button
              type="button"
              className="btn btn--subtle-pill"
              disabled={presetLoading || loading}
              onClick={() => handlePresetSelect('maize')}
            >
              🌽 Maize
            </button>
          </div>
        </div>

        <div
          className={`upload-zone${dragging ? ' upload-zone--dragging' : ''}${file ? ' upload-zone--has-file' : ''}`}
          onDragOver={e => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          onClick={() => fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          aria-label="Upload field image"
          onKeyDown={e => e.key === 'Enter' && fileInputRef.current?.click()}
        >
          {preview ? (
            <div className="upload-preview-container">
              <img
                src={preview}
                alt="Selected field preview"
                className="upload-preview-img"
              />
              <div className="upload-preview-meta">
                <div>
                  <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{file?.name}</div>
                  <div style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)' }}>
                    {(file!.size / 1024).toFixed(0)} KB
                    {imgDimensions && ` · ${imgDimensions.w} × ${imgDimensions.h} px`}
                  </div>
                </div>
                <div className="upload-preview-actions">
                  <button
                    type="button"
                    className="btn btn--outline btn--sm"
                    onClick={handleCameraCapture}
                    title="Take a new photo with the camera"
                  >
                    Retake
                  </button>
                  <button
                    type="button"
                    className="btn btn--outline btn--sm"
                    onClick={handleClearFile}
                    title="Remove image and choose another"
                  >
                    Change Photo
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <div className="upload-zone__content">
              <div className="upload-zone__icon-circle">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
                  <path strokeLinecap="round" strokeLinejoin="round"
                    d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5" />
                </svg>
              </div>
              <div className="upload-zone__title">
                {presetLoading ? 'Generating sample photo...' : 'Drag & drop field photo or click to browse'}
              </div>
              <div className="upload-zone__subtitle">
                JPEG or PNG, up to 20 MB · Works with smartphone captures · ID-1 card auto-detected
              </div>
              <div className="upload-zone__actions">
                <button
                  type="button"
                  className="btn btn--primary"
                  onClick={handleCameraCapture}
                  disabled={loading || presetLoading}
                >
                  <span aria-hidden="true">📷</span>
                  Take photo
                </button>
                <button
                  type="button"
                  className="btn btn--outline"
                  onClick={(e) => {
                    e.stopPropagation();
                    fileInputRef.current?.click();
                  }}
                  disabled={loading || presetLoading}
                >
                  Choose from device
                </button>
              </div>
            </div>
          )}

          <input
            ref={fileInputRef}
            type="file"
            id="field-image-input"
            accept="image/jpeg,image/png,image/jpg"
            onChange={onFileChange}
            style={{ display: 'none' }}
            aria-label="Select field image"
          />
          <input
            ref={cameraInputRef}
            type="file"
            accept="image/jpeg,image/png,image/jpg"
            capture="environment"
            onChange={onFileChange}
            style={{ display: 'none' }}
            aria-label="Take field photo with camera"
          />
        </div>
        {errors.file && <div className="field__error" role="alert">{errors.file}</div>}
      </div>

      {/* 3. Card placement guide trigger */}
      <div>
        <button
          type="button"
          className="btn btn--ghost"
          style={{ paddingLeft: 0, fontSize: 'var(--text-xs)', color: 'var(--accent)' }}
          onClick={() => setShowGuide(v => !v)}
          aria-expanded={showGuide}
        >
          {showGuide ? '▲ Hide card placement tips' : '▼ How to place the reference card for optimal orthorectification'}
        </button>
        {showGuide && (
          <div className="notice notice--info" role="note" style={{ marginTop: 'var(--sp-2)' }}>
            <strong>Card placement instructions for metric orthorectification:</strong>
            <ul style={{ marginTop: 'var(--sp-2)', paddingLeft: 'var(--sp-5)', lineHeight: 1.6, fontSize: 'var(--text-sm)' }}>
              <li>Place a standard ID-1 card (8.56 × 5.4 cm bank card or driver license) flat on the field surface.</li>
              <li>Ensure all 4 corners are unobstructed and in clear view of the camera.</li>
              <li>Photograph from approximately 1.0 m above, angled roughly top-down ($60^\circ - 90^\circ$).</li>
              <li><i>If no card is present, the platform seamlessly activates adaptive pixel estimation with a scale caveat.</i></li>
            </ul>
          </div>
        )}
      </div>

      {/* 4. Form Parameter Inputs */}
      <div className="form-grid-3">
        <div className="field">
          <label htmlFor="area-input" className="field__label">
            Field Plot Area (m²)
            <span className="field__hint" style={{ display: 'inline', marginLeft: 4 }}>required</span>
          </label>
          <div className="field__input-wrap">
            <input
              id="area-input"
              type="number"
              className="field__input"
              value={area}
              onChange={e => setArea(e.target.value)}
              min="0.01"
              max="10000"
              step="0.01"
              placeholder="1.0"
              aria-describedby={errors.area ? 'area-error' : undefined}
            />
            <span className="field__suffix">m²</span>
          </div>
          {errors.area && <div id="area-error" className="field__error" role="alert">{errors.area}</div>}
        </div>

        <div className="field">
          <label htmlFor="height-input" className="field__label">
            Stubble Height (m)
            <span className="field__hint" style={{ display: 'inline', marginLeft: 4 }}>
              default: {(CROP_METADATA[crop].stubbleDefault * 100).toFixed(0)} cm
            </span>
          </label>
          <div className="field__input-wrap">
            <input
              id="height-input"
              type="number"
              className="field__input"
              value={height}
              onChange={e => setHeight(e.target.value)}
              min="0.01"
              max="5.0"
              step="0.01"
              placeholder={String(CROP_METADATA[crop].stubbleDefault)}
              aria-describedby={errors.height ? 'height-error' : undefined}
            />
            <span className="field__suffix">m</span>
          </div>
          {errors.height && <div id="height-error" className="field__error" role="alert">{errors.height}</div>}
        </div>

        <div className="field">
          <label htmlFor="moisture-input" className="field__label">
            Moisture Override
            <span className="field__hint" style={{ display: 'inline', marginLeft: 4 }}>optional</span>
          </label>
          <div className="field__input-wrap">
            <input
              id="moisture-input"
              type="number"
              className="field__input"
              value={moisture}
              onChange={e => setMoisture(e.target.value)}
              min="0"
              max="0.99"
              step="0.01"
              placeholder="Auto-estimate (970nm)"
              aria-describedby={errors.moisture ? 'moisture-error' : undefined}
            />
            <span className="field__suffix">ratio</span>
          </div>
          {errors.moisture && <div id="moisture-error" className="field__error" role="alert">{errors.moisture}</div>}
        </div>
        <div className="field">
          <label htmlFor="temperature-input" className="field__label">
            Pyrolysis Temperature
            <span className="field__hint" style={{ display: 'inline', marginLeft: 4 }}>scenario</span>
          </label>
          <div className="field__input-wrap">
            <input id="temperature-input" type="number" className="field__input" value={temperature}
              onChange={e => setTemperature(e.target.value)} min="300" max="800" step="10" />
            <span className="field__suffix">°C</span>
          </div>
        </div>
        <div className="field">
          <label htmlFor="kiln-input" className="field__label">Kiln Type</label>
          <select id="kiln-input" className="field__input" value={kilnType}
            onChange={e => setKilnType(e.target.value as 'retort' | 'kontiki' | 'batch')}>
            <option value="retort">Retort</option>
            <option value="kontiki">Kon-Tiki</option>
            <option value="batch">Batch kiln</option>
          </select>
        </div>
      </div>

      {/* 5. Submit Action */}
      <div className="cluster" style={{ justifyContent: 'flex-start', paddingTop: 'var(--sp-2)' }}>
        <button
          type="submit"
          id="analyze-btn"
          className={`btn btn--primary btn--lg${loading ? ' btn--loading' : ''}`}
          disabled={loading || !file}
          aria-busy={loading}
        >
          {loading ? 'Processing Multi-Stage Pipeline...' : 'Run Biochar & Residue Analysis →'}
        </button>
        {loading && onCancel && (
          <button type="button" className="btn btn--outline btn--lg" onClick={onCancel}>
            Cancel Analysis
          </button>
        )}
      </div>
    </form>
  );
};
