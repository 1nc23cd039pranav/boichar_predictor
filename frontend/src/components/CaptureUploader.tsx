/**
 * CaptureUploader.tsx - Field image uploader & live camera capture form.
 * Crops and residue types are automatically detected from the uploaded image.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import type { DragEvent, ChangeEvent } from 'react';
import { Button } from './ui/Button';
import { Alert } from './ui/Alert';
import { FormField } from './ui/FormField';
import { CameraCaptureModal } from './CameraCaptureModal';
import { resizeImageFile } from '../utils/imageResize';

export interface CaptureUploaderProps {
  onSubmit: (params: {
    image: File;
    area_m2: number;
    stubble_height?: number;
    language?: string;
  }) => void;
  onImageChange?: () => void;
  loading: boolean;
  onCancel?: () => void;
}

type SamplePreset = 'wheat' | 'rice' | 'maize';

function createSyntheticFieldFile(kind: SamplePreset): Promise<File> {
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
    if (kind === 'rice') {
      soilGradient.addColorStop(0, '#5a4f43');
      soilGradient.addColorStop(1, '#3e362e');
    } else if (kind === 'maize') {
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

    const numStraws = kind === 'maize' ? 120 : kind === 'rice' ? 380 : 320;
    ctx.lineWidth = kind === 'maize' ? 7 : kind === 'rice' ? 2.5 : 3.5;
    ctx.lineCap = 'round';

    const colors =
      kind === 'rice'
        ? ['#e6dbb8', '#d9cca3', '#f0e6c8', '#c9bd93']
        : kind === 'maize'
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
        resolve(new File([blob], `sample_${kind}_field.jpg`, { type: 'image/jpeg' }));
      },
      'image/jpeg',
      0.92
    );
  });
}

export const CaptureUploader: React.FC<CaptureUploaderProps> = ({
  onSubmit,
  onImageChange,
  loading,
  onCancel,
}) => {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [imgDimensions, setImgDimensions] = useState<{ w: number; h: number } | null>(null);
  const [dragging, setDragging] = useState(false);
  const [area, setArea] = useState('1');
  const [height, setHeight] = useState('');
  const [language, setLanguage] = useState('en');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [showGuide, setShowGuide] = useState(false);
  const [presetLoading, setPresetLoading] = useState(false);
  const [cameraOpen, setCameraOpen] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const previewUrlRef = useRef<string | null>(null);

  const revokePreview = useCallback(() => {
    if (previewUrlRef.current) {
      URL.revokeObjectURL(previewUrlRef.current);
      previewUrlRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => revokePreview();
  }, [revokePreview]);

  const acceptFile = useCallback(
    async (rawFile: File) => {
      if (!rawFile.type.match(/^image\/(jpeg|png|jpg|webp)$/)) {
        setErrors((e) => ({ ...e, file: 'Only JPEG, PNG, or WebP images are accepted.' }));
        return;
      }
      if (rawFile.size > 20 * 1024 * 1024) {
        setErrors((e) => ({ ...e, file: 'File must be smaller than 20 MB.' }));
        return;
      }

      onImageChange?.();
      const processed = await resizeImageFile(rawFile, 1600, 0.85);
      setErrors((e) => {
        const next = { ...e };
        delete next.file;
        return next;
      });
      setFile(processed);

      revokePreview();
      const url = URL.createObjectURL(processed);
      previewUrlRef.current = url;
      setPreview(url);

      const img = new Image();
      img.onload = () => setImgDimensions({ w: img.width, h: img.height });
      img.src = url;
    },
    [onImageChange, revokePreview]
  );

  const handlePresetSelect = async (preset: SamplePreset) => {
    setPresetLoading(true);
    try {
      const sampleFile = await createSyntheticFieldFile(preset);
      await acceptFile(sampleFile);
    } catch {
      setErrors((e) => ({ ...e, file: 'Could not generate sample field image.' }));
    } finally {
      setPresetLoading(false);
    }
  };

  const handleClearFile = () => {
    onImageChange?.();
    revokePreview();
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
      if (dropped) void acceptFile(dropped);
    },
    [acceptFile]
  );

  const onFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const picked = e.target.files?.[0];
    if (picked) void acceptFile(picked);
  };

  const validate = (): boolean => {
    const next: Record<string, string> = {};
    if (!file) next.file = 'Please upload or capture a crop residue photograph.';
    const areaValue = Number(area);
    if (!Number.isFinite(areaValue) || areaValue <= 0 || areaValue > 10000) {
      next.area = 'Enter an area between 0.01 and 10,000 m².';
    }
    if (height.trim() !== '') {
      const heightValue = Number(height);
      if (!Number.isFinite(heightValue) || heightValue <= 0 || heightValue > 5) {
        next.height = 'Enter an optional height between 0.01 and 5 m, or leave blank.';
      }
    }
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate() || !file) return;
    onSubmit({
      image: file,
      area_m2: Number(area),
      ...(height.trim() !== '' ? { stubble_height: Number(height) } : {}),
      language,
    });
  };

  return (
    <form onSubmit={handleSubmit} className="stack stack--8" noValidate>
      {/* 1. Photo Dropzone + Live Camera + Sample Field Helpers */}
      <div className="stack stack--3">
        <div className="split-row">
          <span className="field__label">
            Field Photograph
            <span className="field__hint" style={{ marginLeft: 8 }}>
              Crop variety &amp; residue type are detected automatically from your photo
            </span>
          </span>
          <div className="preset-pill-group">
            <span className="text-xs text-muted">Sample photos:</span>
            {(
              [
                { id: 'wheat', label: '🌾 Wheat Sample' },
                { id: 'rice', label: '🌿 Rice Sample' },
                { id: 'maize', label: '🌽 Maize Sample' },
              ] as const
            ).map((preset) => (
              <button
                key={preset.id}
                type="button"
                className="btn btn--pill"
                disabled={presetLoading || loading}
                onClick={() => void handlePresetSelect(preset.id)}
              >
                {preset.label}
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
                  <Button type="button" variant="outline" size="sm" onClick={() => setCameraOpen(true)}>
                    Retake with Camera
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
                {presetLoading ? 'Generating sample photo…' : 'Upload a field photo or open live camera'}
              </div>
              <div className="upload-zone__subtitle">
                Auto-resized to ≤1600 px JPEG for fast upload · ID-1 calibration card detected when placed
              </div>
              <div className="upload-zone__actions">
                <Button
                  type="button"
                  variant="primary"
                  onClick={() => setCameraOpen(true)}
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
                  Upload image
                </Button>
              </div>
            </div>
          )}

          <input
            ref={fileInputRef}
            type="file"
            id="field-image-input"
            accept="image/jpeg,image/png,image/jpg,image/webp"
            onChange={onFileChange}
            style={{ display: 'none' }}
            aria-label="Select field image from device"
          />
        </div>
        {errors.file && (
          <div className="field__error" role="alert">
            {errors.file}
          </div>
        )}
      </div>

      {/* 2. Card placement tips */}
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

      {/* 3. Field Area & Optional Measured Depth */}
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
          id="height-input"
          label="Measured stubble depth (m, optional)"
          hint="Leave blank to use detected crop default"
          error={errors.height}
        >
          <input
            id="height-input"
            type="number"
            className="field__input"
            value={height}
            onChange={(e) => setHeight(e.target.value)}
            placeholder="Auto by detected crop"
            min="0.01"
            max="5"
            step="0.01"
            aria-describedby={errors.height ? 'height-input-error' : undefined}
          />
        </FormField>

        <FormField id="advisory-lang-input" label="Advisory language">
          <select
            id="advisory-lang-input"
            className="field__input"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
          >
            <option value="en">English</option>
            <option value="hi">Hindi (हिन्दी)</option>
            <option value="pa">Punjabi (ਪੰਜਾਬੀ)</option>
            <option value="mr">Marathi (मराठी)</option>
            <option value="ta">Tamil (தமிழ்)</option>
            <option value="te">Telugu (తెలుగు)</option>
            <option value="kn">Kannada (ಕನ್ನಡ)</option>
            <option value="bn">Bengali (বাংলা)</option>
            <option value="gu">Gujarati (ગુજરાતી)</option>
          </select>
        </FormField>
      </div>

      {/* 4. Submit Action */}
      <div className="cluster">
        <Button type="submit" id="analyze-btn" size="lg" loading={loading} disabled={!file}>
          {loading ? 'Detecting Crop & Running Pipeline…' : 'Analyze Field Photo →'}
        </Button>
        {loading && onCancel && (
          <Button type="button" variant="outline" size="lg" onClick={onCancel}>
            Cancel Analysis
          </Button>
        )}
      </div>

      <CameraCaptureModal
        open={cameraOpen}
        onClose={() => setCameraOpen(false)}
        onCapture={(capturedFile) => {
          void acceptFile(capturedFile);
        }}
      />
    </form>
  );
};
