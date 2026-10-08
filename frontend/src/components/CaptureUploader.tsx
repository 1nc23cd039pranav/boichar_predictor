/**
 * CaptureUploader.tsx
 * 
 * Upload zone with drag-and-drop, file picker, mobile camera capture,
 * crop/area/height inputs, validation, and a card placement guide.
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
  }) => void;
  loading: boolean;
  onCancel?: () => void;
}

const CROP_HEIGHTS: Record<CropType, number> = {
  wheat: 0.08,
  rice:  0.10,
  maize: 0.12,
};

export const CaptureUploader: React.FC<Props> = ({ onSubmit, loading, onCancel }) => {
  const [file,            setFile]            = useState<File | null>(null);
  const [preview,         setPreview]         = useState<string | null>(null);
  const [dragging,        setDragging]        = useState(false);
  const [crop,            setCrop]            = useState<CropType>('wheat');
  const [area,            setArea]            = useState<string>('1.0');
  const [height,          setHeight]          = useState<string>('');
  const [moisture,        setMoisture]        = useState<string>('');
  const [errors,          setErrors]          = useState<Record<string, string>>({});
  const [showGuide,       setShowGuide]       = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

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
  }, []);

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

  const validate = (): boolean => {
    const e: Record<string, string> = {};
    if (!file)                        e.file    = 'Please select or capture an image.';
    const a = parseFloat(area);
    if (isNaN(a) || a <= 0)           e.area    = 'Area must be a positive number.';
    if (a > 10000)                    e.area    = 'Area cannot exceed 10,000 m².';
    if (height) {
      const h = parseFloat(height);
      if (isNaN(h) || h <= 0)         e.height  = 'Stubble height must be a positive number.';
      if (h > 5.0)                    e.height  = 'Stubble height cannot exceed 5 m.';
    }
    if (moisture) {
      const m = parseFloat(moisture);
      if (isNaN(m) || m < 0 || m >= 1) e.moisture = 'Moisture must be in [0, 1).';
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
      stubble_height:    height   ? parseFloat(height)   : CROP_HEIGHTS[crop],
      moisture_override: moisture ? parseFloat(moisture) : undefined,
    });
  };

  return (
    <form onSubmit={handleSubmit} className="stack stack--8" noValidate>
      {/* Upload zone */}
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
          <div style={{ position: 'relative' }}>
            <img
              src={preview}
              alt="Selected field image preview"
              style={{ maxHeight: 220, maxWidth: '100%', borderRadius: 'var(--radius)', objectFit: 'contain' }}
            />
            <div style={{ marginTop: 'var(--sp-2)', fontSize: 'var(--text-sm)', color: 'var(--accent)' }}>
              {file?.name} ({(file!.size / 1024).toFixed(0)} KB)
            </div>
          </div>
        ) : (
          <>
            <svg className="upload-zone__icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round"
                d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5" />
            </svg>
            <div className="upload-zone__title">Drag a field photo here or click to browse</div>
            <div className="upload-zone__subtitle">JPEG or PNG, max 20 MB. On mobile, tap to open camera.</div>
          </>
        )}

        {/* Hidden inputs – the accept+capture pair enables camera on mobile */}
        <input
          ref={fileInputRef}
          type="file"
          id="field-image-input"
          accept="image/jpeg,image/png"
          capture="environment"
          onChange={onFileChange}
          style={{ display: 'none' }}
          aria-label="Select field image"
        />
      </div>
      {errors.file && <div className="field__error" role="alert">{errors.file}</div>}

      {/* Card placement guide */}
      <button
        type="button"
        className="btn btn--ghost"
        style={{ justifyContent: 'flex-start', fontSize: 'var(--text-sm)' }}
        onClick={() => setShowGuide(v => !v)}
        aria-expanded={showGuide}
      >
        {showGuide ? 'Hide' : 'Show'} card placement guide
      </button>
      {showGuide && (
        <div className="notice notice--info" role="note">
          <div>
            <strong>How to place the reference card:</strong>
            <ol style={{ marginTop: 'var(--sp-2)', paddingLeft: 'var(--sp-5)', lineHeight: 1.7 }}>
              <li>Use a standard ID-1 bank/ID card (8.56 × 5.4 cm).</li>
              <li>Place it flat on the field surface within the camera frame — fully visible, not overlapping crop.</li>
              <li>Keep the card in good light; avoid casting shadows on it.</li>
              <li>Shoot from roughly 0.5–1.5 m above the ground, looking down.</li>
              <li>The card provides the scale reference. If not detected, the pipeline still runs but area estimates will be less accurate.</li>
            </ol>
          </div>
        </div>
      )}

      {/* Form fields */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 'var(--sp-4)' }}>
        <div className="field">
          <label htmlFor="crop-select" className="field__label">Crop type</label>
          <select
            id="crop-select"
            className="field__select"
            value={crop}
            onChange={e => setCrop(e.target.value as CropType)}
          >
            <option value="wheat">Wheat</option>
            <option value="rice">Rice</option>
            <option value="maize">Maize</option>
          </select>
        </div>

        <div className="field">
          <label htmlFor="area-input" className="field__label">Field area (m²)</label>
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
          {errors.area && <div id="area-error" className="field__error" role="alert">{errors.area}</div>}
        </div>

        <div className="field">
          <label htmlFor="height-input" className="field__label">
            Stubble height (m)
            <span className="field__hint" style={{ display: 'inline', marginLeft: 4 }}>
              optional — defaults to crop average
            </span>
          </label>
          <input
            id="height-input"
            type="number"
            className="field__input"
            value={height}
            onChange={e => setHeight(e.target.value)}
            min="0.01"
            max="5.0"
            step="0.01"
            placeholder={String(CROP_HEIGHTS[crop])}
            aria-describedby={errors.height ? 'height-error' : undefined}
          />
          {errors.height && <div id="height-error" className="field__error" role="alert">{errors.height}</div>}
          <span className="field__hint">Uncertainty: ±20%. Shadow-based estimation is experimental.</span>
        </div>

        <div className="field">
          <label htmlFor="moisture-input" className="field__label">
            Moisture override (0–0.99)
            <span className="field__hint" style={{ display: 'inline', marginLeft: 4 }}>optional</span>
          </label>
          <input
            id="moisture-input"
            type="number"
            className="field__input"
            value={moisture}
            onChange={e => setMoisture(e.target.value)}
            min="0"
            max="0.99"
            step="0.01"
            placeholder="auto-estimated"
            aria-describedby={errors.moisture ? 'moisture-error' : undefined}
          />
          {errors.moisture && <div id="moisture-error" className="field__error" role="alert">{errors.moisture}</div>}
          <span className="field__hint">Overrides the spectral MC estimate.</span>
        </div>
      </div>

      {/* Actions */}
      <div className="cluster" style={{ justifyContent: 'flex-start' }}>
        <button
          type="submit"
          id="analyze-btn"
          className={`btn btn--primary${loading ? ' btn--loading' : ''}`}
          disabled={loading || !file}
          aria-busy={loading}
        >
          {loading ? 'Analysing...' : 'Run analysis'}
        </button>
        {loading && onCancel && (
          <button type="button" className="btn btn--outline" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
};
