/**
 * ImageViewer.tsx
 * 
 * Side-by-side (desktop) / stacked (mobile) viewer for:
 * - Original image
 * - Homography-warped (rectified) view
 * - Colour-coded residue mask overlay
 * 
 * Includes an opacity slider for the mask overlay.
 */
import React, { useState } from 'react';

interface Props {
  originalB64:  string | null;
  warpedB64:    string | null;
  overlayB64:   string | null;
  cardDetected: boolean;
}

export const ImageViewer: React.FC<Props> = ({ originalB64, warpedB64, overlayB64, cardDetected }) => {
  const [overlayOpacity, setOverlayOpacity] = useState(0.6);

  const toSrc = (b64: string | null) =>
    b64 ? `data:image/jpeg;base64,${b64}` : null;

  const images = [
    { label: 'Original photo', src: toSrc(originalB64), alt: 'Original uploaded field photograph' },
    {
      label: warpedB64 ? 'Rectified (warped)' : cardDetected ? 'Rectified' : 'Rectified (card not detected)',
      src: toSrc(warpedB64),
      alt: 'Homography-warped top-down view of the field',
    },
    { label: 'Residue mask overlay', src: toSrc(overlayB64), alt: 'Colour-coded residue segmentation mask overlay (green = residue)' },
  ];

  return (
    <div className="stack stack--4">
      {!cardDetected && (
        <div className="notice notice--info" role="status">
          <strong>Scale calibration note:</strong> Reference card not detected in this image.
          Area estimates may be less accurate without scale calibration.
          For best results, ensure the card is flat, fully in frame, and well-lit.
        </div>
      )}

      <div className="image-viewer">
        {images.map(({ label, src, alt }) => (
          <div key={label} className="image-viewer__item">
            {src ? (
              <img
                className="image-viewer__img"
                src={label === 'Residue mask overlay'
                  ? src
                  : src}
                alt={alt}
                style={label === 'Residue mask overlay' ? { opacity: overlayOpacity } : undefined}
              />
            ) : (
              <div
                className="image-viewer__img skeleton"
                style={{ display: 'flex', alignItems: 'center', justifyContent: 'center' }}
                aria-label={`${label} unavailable`}
              >
                <span style={{ color: 'var(--text-muted)', fontSize: 'var(--text-sm)' }}>Unavailable</span>
              </div>
            )}
            <div className="image-viewer__caption">{label}</div>
          </div>
        ))}
      </div>

      {/* Opacity slider for mask */}
      <div className="slider-container" style={{ maxWidth: 320 }}>
        <label htmlFor="overlay-opacity" style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)', flexShrink: 0 }}>
          Mask opacity
        </label>
        <input
          id="overlay-opacity"
          type="range"
          className="slider"
          min="0" max="1" step="0.05"
          value={overlayOpacity}
          onChange={e => setOverlayOpacity(parseFloat(e.target.value))}
          aria-label="Adjust mask overlay opacity"
        />
        <span style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)', flexShrink: 0 }}>
          {Math.round(overlayOpacity * 100)}%
        </span>
      </div>
      <p style={{ fontSize: 'var(--text-xs)', color: 'var(--text-muted)' }}>
        Green overlay = detected crop residue pixels.
      </p>
    </div>
  );
};
