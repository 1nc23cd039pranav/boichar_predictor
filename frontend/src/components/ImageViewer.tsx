/**
 * ImageViewer.tsx
 * 
 * Interactive image analysis suite featuring:
 * - Interactive Split-Screen Lens (drag slider to reveal residue mask over original)
 * - 3-Pane Orthogonal Layout (Original, Rectified Orthophoto, Residue Mask)
 * - Live Opacity Slider & Blend Modes
 * - Metric Orthorectification Card Detection Badge
 */
import React, { useRef, useState, useCallback, useEffect } from 'react';

interface Props {
  originalB64:  string | null;
  warpedB64:    string | null;
  overlayB64:   string | null;
  cardDetected: boolean;
}

type ViewMode = 'split' | 'grid';

export const ImageViewer: React.FC<Props> = ({ originalB64, warpedB64, overlayB64, cardDetected }) => {
  const [viewMode, setViewMode] = useState<ViewMode>('split');
  const [splitPos, setSplitPos] = useState<number>(50); // percentage (0 to 100)
  const [overlayOpacity, setOverlayOpacity] = useState<number>(0.75);
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const toSrc = (b64: string | null) => (b64 ? `data:image/jpeg;base64,${b64}` : null);
  const origSrc = toSrc(originalB64);
  const warpedSrc = toSrc(warpedB64);
  const overlaySrc = toSrc(overlayB64);

  // Handle dragging the split slider
  const handleMove = useCallback((clientX: number) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const x = clientX - rect.left;
    const pct = Math.max(0, Math.min(100, (x / rect.width) * 100));
    setSplitPos(pct);
  }, []);

  const onMouseDown = () => setIsDragging(true);

  useEffect(() => {
    const onMouseMove = (e: MouseEvent) => {
      if (isDragging) handleMove(e.clientX);
    };
    const onMouseUp = () => setIsDragging(false);
    const onTouchMove = (e: TouchEvent) => {
      if (isDragging && e.touches[0]) handleMove(e.touches[0].clientX);
    };
    const onTouchEnd = () => setIsDragging(false);

    if (isDragging) {
      window.addEventListener('mousemove', onMouseMove);
      window.addEventListener('mouseup', onMouseUp);
      window.addEventListener('touchmove', onTouchMove);
      window.addEventListener('touchend', onTouchEnd);
    }
    return () => {
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
      window.removeEventListener('touchmove', onTouchMove);
      window.removeEventListener('touchend', onTouchEnd);
    };
  }, [isDragging, handleMove]);

  return (
    <div className="stack stack--4">
      {/* Calibration status banner */}
      {!cardDetected ? (
        <div className="notice notice--info" role="status">
          <strong>Scale calibration notice:</strong> Reference ID-1 card was not detected in this photograph.
          The pipeline successfully applied unwarped adaptive colour normalisation. For millimeter-accurate
          metric scale, place an ID-1 card flat in subsequent captures.
        </div>
      ) : (
        <div className="notice notice--success" role="status">
          <strong>Geometric scale calibrated:</strong> Reference ID-1 card successfully detected.
          Top-down perspective homography and Gray-World white balancing have been applied.
        </div>
      )}

      {/* Control bar */}
      <div className="cluster" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
        {/* View mode toggle */}
        <div className="view-mode-toggle" role="tablist" aria-label="Image view layout">
          <button
            type="button"
            className={`btn btn--tab ${viewMode === 'split' ? 'btn--tab-active' : ''}`}
            onClick={() => setViewMode('split')}
          >
            🪟 Interactive Split-Slider
          </button>
          <button
            type="button"
            className={`btn btn--tab ${viewMode === 'grid' ? 'btn--tab-active' : ''}`}
            onClick={() => setViewMode('grid')}
          >
            📑 3-Pane Comparison
          </button>
        </div>

        {/* Mask opacity slider */}
        <div className="slider-container" style={{ minWidth: 220 }}>
          <label htmlFor="overlay-opacity" style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)' }}>
            Mask Opacity:
          </label>
          <input
            id="overlay-opacity"
            type="range"
            className="slider"
            min="0.1"
            max="1.0"
            step="0.05"
            value={overlayOpacity}
            onChange={e => setOverlayOpacity(parseFloat(e.target.value))}
            aria-label="Adjust mask overlay opacity"
          />
          <span style={{ fontSize: 'var(--text-xs)', fontWeight: 600, color: 'var(--text-primary)', width: 36 }}>
            {Math.round(overlayOpacity * 100)}%
          </span>
        </div>
      </div>

      {/* 1. Interactive Split-Screen View */}
      {viewMode === 'split' && (
        <div className="split-viewer-card">
          <div
            ref={containerRef}
            className="split-viewer"
            onMouseDown={onMouseDown}
            onTouchStart={() => setIsDragging(true)}
          >
            {/* Background: Original photo */}
            {origSrc ? (
              <img
                src={origSrc}
                alt="Original field capture"
                className="split-viewer__img split-viewer__img--base"
              />
            ) : (
              <div className="split-viewer__placeholder">Image unavailable</div>
            )}

            {/* Foreground: Residue mask overlay clipped by slider position */}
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

            {/* Draggable Divider Handle */}
            <div
              className="split-viewer__divider"
              style={{ left: `${splitPos}%` }}
            >
              <div className="split-viewer__handle">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 7l-5 5 5 5m8-10l5 5-5 5" />
                </svg>
              </div>
            </div>

            {/* Labels */}
            <div className="split-viewer__badge split-viewer__badge--left">
              Original Photo
            </div>
            <div className="split-viewer__badge split-viewer__badge--right">
              Residue Mask Overlay
            </div>
          </div>
          <div className="split-viewer__caption">
            <span>Drag the central slider left or right to inspect detected straw fibers against bare soil.</span>
          </div>
        </div>
      )}

      {/* 2. 3-Pane Side-by-Side Grid View */}
      {viewMode === 'grid' && (
        <div className="image-viewer">
          {/* Pane 1 */}
          <div className="image-viewer__item">
            {origSrc ? (
              <img className="image-viewer__img" src={origSrc} alt="Original field photo" />
            ) : (
              <div className="image-viewer__img skeleton">Unavailable</div>
            )}
            <div className="image-viewer__caption">
              <b>1. Original Photo</b> (Smartphone RGB)
            </div>
          </div>

          {/* Pane 2 */}
          <div className="image-viewer__item">
            {warpedSrc ? (
              <img className="image-viewer__img" src={warpedSrc} alt="Rectified field view" />
            ) : (
              <div className="image-viewer__img skeleton">
                <span style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)' }}>
                  {cardDetected ? 'Processing warp...' : 'Unwarped (Card Absent)'}
                </span>
              </div>
            )}
            <div className="image-viewer__caption">
              <b>2. Orthorectified View</b> (Homography Warp)
            </div>
          </div>

          {/* Pane 3 */}
          <div className="image-viewer__item">
            {overlaySrc ? (
              <img
                className="image-viewer__img"
                src={overlaySrc}
                alt="Residue segmentation mask overlay"
                style={{ opacity: overlayOpacity }}
              />
            ) : (
              <div className="image-viewer__img skeleton">Unavailable</div>
            )}
            <div className="image-viewer__caption">
              <b>3. Residue Segmentation</b> (Green = Stubble)
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
