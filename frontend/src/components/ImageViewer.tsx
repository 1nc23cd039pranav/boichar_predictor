/**
 * ImageViewer.tsx - Interactive accessible image comparison & 3-pane inspector.
 */
import React, { useRef, useState, useCallback, useEffect } from 'react';
import type { DetectionBox } from '../types/analysis';
import { Tabs, type TabItem } from './ui/Tabs';
import { Alert } from './ui/Alert';

export interface ImageViewerProps {
  originalB64: string | null;
  warpedB64: string | null;
  overlayB64: string | null;
  cardDetected: boolean;
  detections?: DetectionBox[];
}

type ViewMode = 'split' | 'grid';

const VIEW_TABS: TabItem<ViewMode>[] = [
  { id: 'split', label: 'Split-Slider Comparison' },
  { id: 'grid', label: '3-Pane Layout' },
];

export const ImageViewer: React.FC<ImageViewerProps> = ({
  originalB64,
  warpedB64,
  overlayB64,
  cardDetected,
  detections = [],
}) => {
  const [viewMode, setViewMode] = useState<ViewMode>('split');
  const [splitPos, setSplitPos] = useState<number>(50);
  const [overlayOpacity, setOverlayOpacity] = useState<number>(0.85);
  const [showDetections, setShowDetections] = useState<boolean>(detections.length > 0);
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const toSrc = (b64: string | null) => (b64 ? `data:image/jpeg;base64,${b64}` : null);
  const origSrc = toSrc(originalB64);
  const warpedSrc = toSrc(warpedB64);
  const overlaySrc = toSrc(overlayB64);

  const handleMove = useCallback((clientX: number) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    if (rect.width <= 0) return;
    const pct = Math.max(0, Math.min(100, ((clientX - rect.left) / rect.width) * 100));
    setSplitPos(pct);
  }, []);

  useEffect(() => {
    if (!isDragging) return;
    const onPointerMove = (e: PointerEvent) => handleMove(e.clientX);
    const onPointerUp = () => setIsDragging(false);

    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    return () => {
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
    };
  }, [isDragging, handleMove]);

  const handleSliderKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const step = e.shiftKey ? 10 : 4;
    if (e.key === 'ArrowLeft') {
      e.preventDefault();
      setSplitPos((p) => Math.max(0, p - step));
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      setSplitPos((p) => Math.min(100, p + step));
    } else if (e.key === 'Home') {
      e.preventDefault();
      setSplitPos(0);
    } else if (e.key === 'End') {
      e.preventDefault();
      setSplitPos(100);
    }
  };

  return (
    <div className="stack stack--4">
      {!cardDetected ? (
        <Alert variant="info" title="Scale calibration notice:">
          Reference ID-1 card was not detected in this photo. Processing continued using unwarped lighting
          normalization and your entered field area.
        </Alert>
      ) : (
        <Alert variant="success" title="Geometric scale calibrated:">
          Reference ID-1 card detected. Top-down perspective homography and Gray-World white balancing have been applied.
        </Alert>
      )}

      <div className="split-row">
        <Tabs items={VIEW_TABS} activeId={viewMode} onChange={setViewMode} ariaLabel="Image inspection layout" />

        <div className="slider-container">
          <label htmlFor="overlay-opacity" className="text-xs text-muted" style={{ whiteSpace: 'nowrap' }}>
            Mask Opacity:
          </label>
          <input
            id="overlay-opacity"
            type="range"
            className="slider"
            min="0.1"
            max="1"
            step="0.05"
            value={overlayOpacity}
            onChange={(e) => setOverlayOpacity(parseFloat(e.target.value))}
          />
          <span className="text-xs" style={{ fontWeight: 700, minWidth: 36, textAlign: 'right' }}>
            {Math.round(overlayOpacity * 100)}%
          </span>
        </div>

        {detections.length > 0 && (
          <label className="toggle-label">
            <input
              type="checkbox"
              checked={showDetections}
              onChange={(e) => setShowDetections(e.target.checked)}
            />
            <span>YOLO Boxes ({detections.length})</span>
          </label>
        )}
      </div>

      {viewMode === 'split' && (
        <div className="split-viewer-card">
          <div
            ref={containerRef}
            className="split-viewer"
            onPointerDown={(e) => {
              setIsDragging(true);
              handleMove(e.clientX);
            }}
          >
            {origSrc ? (
              <img src={origSrc} alt="Original field capture" className="split-viewer__img" />
            ) : (
              <div className="split-viewer__placeholder">Image unavailable</div>
            )}

            {overlaySrc && (
              <div
                className="split-viewer__overlay-wrap"
                style={{ clipPath: `inset(0 ${100 - splitPos}% 0 0)` }}
              >
                <img
                  src={overlaySrc}
                  alt="Residue segmentation overlay"
                  className="split-viewer__img"
                  style={{ opacity: overlayOpacity }}
                />
              </div>
            )}

            {showDetections && detections.length > 0 && (
              <svg className="bbox-stage__svg" viewBox="0 0 1000 1000" preserveAspectRatio="none" aria-label="YOLO bounding boxes">
                {detections.map((box, idx) => {
                  const [x1, y1, x2, y2] = box.bbox_norm;
                  return (
                    <rect
                      key={`${box.class_name}-${idx}`}
                      x={x1 * 1000}
                      y={y1 * 1000}
                      width={Math.max(4, (x2 - x1) * 1000)}
                      height={Math.max(4, (y2 - y1) * 1000)}
                      fill="rgba(47, 98, 64, 0.08)"
                      stroke="#22c55e"
                      strokeWidth="3.5"
                    />
                  );
                })}
              </svg>
            )}

            <div
              className="split-viewer__divider"
              style={{ left: `${splitPos}%` }}
              role="slider"
              tabIndex={0}
              aria-label="Split comparison slider"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(splitPos)}
              onKeyDown={handleSliderKeyDown}
            >
              <div className="split-viewer__handle" aria-hidden="true">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 7l-5 5 5 5m8-10l5 5-5 5" />
                </svg>
              </div>
            </div>

            <div className="split-viewer__badge split-viewer__badge--left">Residue Mask</div>
            <div className="split-viewer__badge split-viewer__badge--right">Original</div>
          </div>
          <div className="split-viewer__caption">
            Drag or use Left/Right arrow keys on the handle to inspect segmented residue pixels versus bare soil.
          </div>
        </div>
      )}

      {viewMode === 'grid' && (
        <div className="image-viewer">
          <div className="image-viewer__item">
            {origSrc ? (
              <img className="image-viewer__img" src={origSrc} alt="Original field photo" />
            ) : (
              <div className="image-viewer__img skeleton" />
            )}
            <div className="image-viewer__caption">
              <strong>1. Original Photo</strong> (Smartphone RGB)
            </div>
          </div>

          <div className="image-viewer__item">
            {warpedSrc ? (
              <img className="image-viewer__img" src={warpedSrc} alt="Rectified field view" />
            ) : (
              <div className="image-viewer__img" style={{ display: 'grid', placeItems: 'center' }}>
                <span className="text-xs text-muted">
                  {cardDetected ? 'Processing warp…' : 'Unwarped (No Card Detected)'}
                </span>
              </div>
            )}
            <div className="image-viewer__caption">
              <strong>2. Orthorectified View</strong> (Homography Warp)
            </div>
          </div>

          <div className="image-viewer__item">
            {overlaySrc ? (
              <img
                className="image-viewer__img"
                src={overlaySrc}
                alt="Residue segmentation mask overlay"
                style={{ opacity: overlayOpacity }}
              />
            ) : (
              <div className="image-viewer__img skeleton" />
            )}
            <div className="image-viewer__caption">
              <strong>3. Residue Segmentation</strong> (Green = Residue)
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
