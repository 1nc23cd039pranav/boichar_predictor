/**
 * CaptureUploader.tsx - Interactive, accessible field image uploader & parameter form.
 */
import React, { useCallback, useRef, useState } from 'react';
import type { DragEvent, ChangeEvent } from 'react';
import type { CropType } from '../types/analysis';
import { Button } from './ui/Button';
import { Alert } from './ui/Alert';
import { FormField } from './ui/FormField';

export type HarvestCutMethod =
  | 'default'
  | 'combine_standard'
  | 'combine_high_cut'
  | 'manual_sickle'
  | 'mulched_flat'
  | 'field_measured';

const CUT_METHOD_PRESETS: Record<HarvestCutMethod, { label: string; mult: number; hint: string }> = {
  default: { label: 'Crop default (±20%)', mult: 1.0, hint: 'Default uncalibrated variance (±20%)' },
  combine_standard: { label: 'Combine harvester cut (±12%)', mult: 1.0, hint: 'Standard combine cutterbar height (±12%)' },
  combine_high_cut: { label: 'Combine high-cut (±10%)', mult: 1.5, hint: 'Tall standing stubble (+50%, ±10%)' },
  manual_sickle: { label: 'Manual sickle close cut (±10%)', mult: 0.625, hint: 'Low manual harvest cut (±10%)' },
  mulched_flat: { label: 'Mulched / flattened mat (±10%)', mult: 0.45, hint: 'Chopped residue thickness (±10%)' },
  field_measured: { label: 'Direct ruler measured (±5%)', mult: 1.0, hint: 'On-site ruler measurement (±5%)' },
};

export interface CaptureUploaderProps {
  onSubmit: (params: {
    image: File;
    crop: CropType;
    area_m2: number;
    stubble_height: number;
    cut_method?: HarvestCutMethod;
  }) => void;
  loading: boolean;
  onCancel?: () => void;
}

const CROP_METADATA: Record<
  CropType,
  {
    name: string;
    icon: string;
    stubbleDefault: number;
    bulkDensity: number;
    tag: string;
    description: string;
  }
> = {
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
    icon: '🌿',
    stubbleDefault: 0.1,
    bulkDensity: 70,
    tag: 'Siliceous Straw',
    description: 'Pale, high-silica straw with elevated residual harvest moisture.',
  },
  maize: {
    name: 'Maize Stover',
    icon: '🌽',
    stubbleDefault: 0.12,
    bulkDensity: 55,
    tag: 'Coarse Stalks',
    description: 'Thick lignified stover; higher dry biomass per unit volume.',
  },
  sugarcane: {
    name: 'Sugarcane Trash',
    icon: '🎋',
    stubbleDefault: 0.15,
    bulkDensity: 120,
    tag: 'Fibrous Tops',
    description: 'Dense post-harvest cane leaves & tops; high field-moist density.',
  },
  rice_husk: {
    name: 'Rice Husk',
    icon: '🌾',
    stubbleDefault: 0.05,
    bulkDensity: 100,
    tag: 'Mill Byproduct',
    description: 'Uniform high-silica mill husk ideal for gasification or retort char.',
  },
  unknown: {
    name: 'Other Residue',
    icon: '🌱',
    stubbleDefault: 0.1,
    bulkDensity: 75,
    tag: 'General Screening',
    description: 'Fallback density & LCR baseline when residue variety is unverified.',
  },
};

function createSyntheticFieldFile(crop: CropType): Promise<File> {
  return new Promise((resolve, reject) => {
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = 480;
    const ctx = canvas.getContext('2d');
    if (!ctx) {
      reject(new Error('Canvas context unavailable'));
      return;
    }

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

    for (let i = 0; i < 2500; i++) {
      const x = Math.random() * 640;
      const y = Math.random() * 480;
      const r = Math.random() * 2 + 1;
      ctx.fillStyle = Math.random() > 0.5 ? 'rgba(0,0,0,0.12)' : 'rgba(255,255,255,0.06)';
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fill();
    }

    const numStraws = crop === 'maize' ? 120 : crop === 'rice' ? 380 : 320;
    ctx.lineWidth = crop === 'maize' ? 7 : crop === 'rice' ? 2.5 : 3.5;
    ctx.lineCap = 'round';

    const colors =
      crop === 'rice'
        ? ['#e6dbb8', '#d9cca3', '#f0e6c8', '#c9bd93']
        : crop === 'maize'
        ? ['#d4b270', '#bfa061', '#e0c78b', '#8f7341']
        : ['#e5c158', '#d6b045', '#edd279', '#bfa141'];

    for (let i = 0; i < numStraws; i++) {
      const x1 = Math.random() * 640;
      const y1 = Math.random() * 480;
      const len = Math.random() * 70 + 25;
      const angle = Math.random() * Math.PI * 2;
      ctx.strokeStyle = colors[Math.floor(Math.random() * colors.length)];
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x1 + Math.cos(angle) * len, y1 + Math.sin(angle) * len);
      ctx.stroke();
    }

    const cardW = 120;
    const cardH = 76;
    const cardX = 40;
    const cardY = 360;
    ctx.fillStyle = 'rgba(0, 0, 0, 0.35)';
    ctx.fillRect(cardX + 4, cardY + 4, cardW, cardH);
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(cardX, cardY, cardW, cardH);
    ctx.strokeStyle = '#2d6e4e';
    ctx.lineWidth = 2;
    ctx.strokeRect(cardX, cardY, cardW, cardH);
    ctx.fillStyle = '#d4af37';
    ctx.fillRect(cardX + 10, cardY + 22, 22, 18);
    ctx.fillStyle = '#2d6e4e';
    ctx.font = 'bold 9px sans-serif';
    ctx.fillText('ID-1 CALIBRATION', cardX + 10, cardY + 62);

    canvas.toBlob(
      (blob) => {
        if (!blob) {
          reject(new Error('Could not encode sample canvas image'));
          return;
        }
        resolve(new File([blob], `sample_${crop}_field.jpg`, { type: 'image/jpeg' }));
      },
      'image/jpeg',
      0.92
    );
  });
}

export const CaptureUploader: React.FC<CaptureUploaderProps> = ({ onSubmit, loading, onCancel }) => {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [imgDimensions, setImgDimensions] = useState<{ w: number; h: number } | null>(null);
  const [dragging, setDragging] = useState(false);
  const [crop, setCrop] = useState<CropType>('wheat');
  const [cutMethod, setCutMethod] = useState<HarvestCutMethod>('combine_standard');
  const [area, setArea] = useState('1');
  const [height, setHeight] = useState(String(CROP_METADATA.wheat.stubbleDefault));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [showGuide, setShowGuide] = useState(false);
  const [presetLoading, setPresetLoading] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);

  const acceptFile = useCallback((f: File) => {
    if (!f.type.match(/^image\/(jpeg|png|jpg)$/)) {
      setErrors((e) => ({ ...e, file: 'Only JPEG or PNG images are accepted.' }));
      return;
    }
    if (f.size > 20 * 1024 * 1024) {
      setErrors((e) => ({ ...e, file: 'File must be smaller than 20 MB.' }));
      return;
    }
    setErrors((e) => {
      const next = { ...e };
      delete next.file;
      return next;
    });
    setFile(f);
    const url = URL.createObjectURL(f);
    setPreview(url);

    const img = new Image();
    img.onload = () => setImgDimensions({ w: img.width, h: img.height });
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
      setErrors((e) => ({ ...e, file: 'Could not generate sample field image.' }));
    } finally {
      setPresetLoading(false);
    }
  };

  const handleClearFile = () => {
    setFile(null);
    setPreview(null);
    setImgDimensions(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const onDrop = useCallback(
    (e: DragEvent<HTMLDivElement>) => {
      e.preventDefault();
      setDragging(false);
      const dropped = e.dataTransfer.files[0];
      if (dropped) acceptFile(dropped);
    },
    [acceptFile]
  );

  const onFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const picked = e.target.files?.[0];
    if (picked) acceptFile(picked);
  };

  const validate = (): boolean => {
    const next: Record<string, string> = {};
    if (!file) next.file = 'Please upload or capture a crop residue photograph.';
    const areaValue = Number(area);
    if (!Number.isFinite(areaValue) || areaValue <= 0 || areaValue > 10000) {
      next.area = 'Enter an area between 0.01 and 10,000 m².';
    }
    const heightValue = Number(height);
    if (!Number.isFinite(heightValue) || heightValue <= 0 || heightValue > 5) {
      next.height = 'Enter a stubble height between 0.01 and 5 m.';
    }
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate() || !file) return;
    onSubmit({
      image: file,
      crop,
      area_m2: Number(area),
      stubble_height: Number(height),
      cut_method: cutMethod,
    });
  };

  return (
    <form onSubmit={handleSubmit} className="stack stack--8" noValidate>
      {/* 1. Crop Variety */}
      <div className="stack stack--2">
        <span className="field__label">
          Select Crop Variety
          <span className="field__hint" style={{ marginLeft: 8 }}>
            Adjusts bulk density, stubble height default, and spectral baseline
          </span>
        </span>
        <div className="crop-selector-grid" role="radiogroup" aria-label="Crop variety">
          {(Object.keys(CROP_METADATA) as CropType[]).map((cKey) => {
            const meta = CROP_METADATA[cKey];
            const isSelected = crop === cKey;
            return (
              <button
                type="button"
                role="radio"
                aria-checked={isSelected}
                key={cKey}
                className={`crop-card ${isSelected ? 'crop-card--selected' : ''}`}
                onClick={() => {
                  setCrop(cKey);
                  const mult = CUT_METHOD_PRESETS[cutMethod].mult;
                  setHeight((meta.stubbleDefault * mult).toFixed(2));
                }}
              >
                <div className="crop-card__header">
                  <span className="crop-card__icon" aria-hidden="true">
                    {meta.icon}
                  </span>
                  <span className="crop-card__tag">{meta.tag}</span>
                </div>
                <div className="crop-card__title">{meta.name}</div>
                <div className="crop-card__desc">{meta.description}</div>
                <div className="crop-card__specs">
                  <span>
                    Height: <strong>{(meta.stubbleDefault * 100).toFixed(0)} cm</strong>
                  </span>
                  <span>
                    Density: <strong>{meta.bulkDensity} kg/m³</strong>
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* 2. Photo Dropzone + Quick Sample Presets */}
      <div className="stack stack--3">
        <div className="split-row">
          <span className="field__label">Field Photograph</span>
          <div className="preset-pill-group">
            <span className="text-xs text-muted">Try sample field:</span>
            {(['wheat', 'rice', 'maize'] as CropType[]).map((preset) => (
              <button
                key={preset}
                type="button"
                className="btn btn--pill"
                disabled={presetLoading || loading}
                onClick={() => handlePresetSelect(preset)}
              >
                {CROP_METADATA[preset].icon} {preset.charAt(0).toUpperCase() + preset.slice(1)}
              </button>
            ))}
          </div>
        </div>

        <div
          className={`upload-zone${dragging ? ' upload-zone--dragging' : ''}${file ? ' upload-zone--has-file' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
        >
          {preview ? (
            <div className="upload-preview-container">
              <img src={preview} alt="Selected field preview" className="upload-preview-img" />
              <div className="upload-preview-meta">
                <div>
                  <div style={{ fontWeight: 600, wordBreak: 'break-word' }}>{file?.name}</div>
                  <div className="text-xs text-muted">
                    {file ? `${(file.size / 1024).toFixed(0)} KB` : ''}
                    {imgDimensions ? ` · ${imgDimensions.w} × ${imgDimensions.h} px` : ''}
                  </div>
                </div>
                <div className="upload-preview-actions">
                  <Button type="button" variant="outline" size="sm" onClick={() => cameraInputRef.current?.click()}>
                    Retake
                  </Button>
                  <Button type="button" variant="outline" size="sm" onClick={() => fileInputRef.current?.click()}>
                    Choose Other
                  </Button>
                  <Button type="button" variant="danger" size="sm" onClick={handleClearFile}>
                    Remove
                  </Button>
                </div>
              </div>
            </div>
          ) : (
            <div className="upload-zone__content">
              <div className="upload-zone__icon-circle" aria-hidden="true">
                <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5"
                  />
                </svg>
              </div>
              <div className="upload-zone__title">
                {presetLoading ? 'Generating sample photo…' : 'Drag and drop a field photo, or select below'}
              </div>
              <div className="upload-zone__subtitle">
                JPEG or PNG up to 20 MB · Works with smartphone captures · ID-1 card auto-detected when placed
              </div>
              <div className="upload-zone__actions">
                <Button
                  type="button"
                  variant="primary"
                  onClick={() => cameraInputRef.current?.click()}
                  disabled={loading || presetLoading}
                >
                  Take photo
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={loading || presetLoading}
                >
                  Choose from device
                </Button>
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
            aria-label="Select field image from device"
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
        {errors.file && (
          <div className="field__error" role="alert">
            {errors.file}
          </div>
        )}
      </div>

      {/* 3. Card placement tips */}
      <div>
        <button
          type="button"
          className="btn btn--ghost btn--sm"
          style={{ paddingInline: 0 }}
          onClick={() => setShowGuide((v) => !v)}
          aria-expanded={showGuide}
        >
          {showGuide
            ? '▲ Hide card placement tips'
            : '▼ How to place an ID-1 reference card for scale calibration'}
        </button>
        {showGuide && (
          <Alert variant="info" role="note" className="fade-in">
            <div>
              <strong>Card placement instructions for metric orthorectification:</strong>
              <ul style={{ marginTop: 8, paddingLeft: 18, lineHeight: 1.6 }}>
                <li>Place a standard ID-1 card (8.56 × 5.4 cm bank card or ID) flat on the field surface.</li>
                <li>Ensure all 4 corners remain unobstructed in view of the camera.</li>
                <li>Photograph from ~1.0 m above at a steep angle (60°–90°).</li>
                <li>
                  <em>If no card is present, the pipeline uses your entered field area with a scale notice.</em>
                </li>
              </ul>
            </div>
          </Alert>
        )}
      </div>

      {/* 4. Area, Height & Harvest Calibration */}
      <div className="form-row">
        <FormField id="area-input" label="Field area (m²)" error={errors.area}>
          <input
            id="area-input"
            type="number"
            className="field__input"
            value={area}
            onChange={(e) => setArea(e.target.value)}
            min="0.01"
            max="10000"
            step="0.01"
            required
            aria-describedby={errors.area ? 'area-input-error' : undefined}
          />
        </FormField>

        <FormField
          id="cut-method-select"
          label="Harvest Calibration"
          hint={CUT_METHOD_PRESETS[cutMethod].hint}
        >
          <select
            id="cut-method-select"
            className="field__input"
            value={cutMethod}
            onChange={(e) => {
              const next = e.target.value as HarvestCutMethod;
              setCutMethod(next);
              if (next !== 'field_measured') {
                setHeight((CROP_METADATA[crop].stubbleDefault * CUT_METHOD_PRESETS[next].mult).toFixed(2));
              }
            }}
          >
            {(Object.keys(CUT_METHOD_PRESETS) as HarvestCutMethod[]).map((k) => (
              <option key={k} value={k}>
                {CUT_METHOD_PRESETS[k].label}
              </option>
            ))}
          </select>
        </FormField>

        <FormField id="height-input" label="Stubble height (m)" error={errors.height}>
          <input
            id="height-input"
            type="number"
            className="field__input"
            value={height}
            onChange={(e) => {
              setHeight(e.target.value);
              setCutMethod('field_measured');
            }}
            min="0.01"
            max="5"
            step="0.01"
            required
            aria-describedby={errors.height ? 'height-input-error' : undefined}
          />
        </FormField>
      </div>

      {/* 5. Actions */}
      <div className="cluster">
        <Button type="submit" id="analyze-btn" size="lg" loading={loading} disabled={!file}>
          {loading ? 'Processing Multi-Stage Pipeline…' : 'Run Biochar & Residue Analysis →'}
        </Button>
        {loading && onCancel && (
          <Button type="button" variant="outline" size="lg" onClick={onCancel}>
            Cancel Analysis
          </Button>
        )}
      </div>
    </form>
  );
};
