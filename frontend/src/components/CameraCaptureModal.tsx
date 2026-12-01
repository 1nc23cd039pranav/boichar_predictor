/**
 * CameraCaptureModal.tsx - Cross-device live webcam / mobile camera capture modal
 * using navigator.mediaDevices.getUserMedia with strict track cleanup and native fallback.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Button } from './ui/Button';
import { Alert } from './ui/Alert';
import { resizeImageFile } from '../utils/imageResize';

export interface CameraCaptureModalProps {
  open: boolean;
  onClose: () => void;
  onCapture: (file: File) => void;
}

type FacingMode = 'environment' | 'user';

export const CameraCaptureModal: React.FC<CameraCaptureModalProps> = ({
  open,
  onClose,
  onCapture,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const fallbackInputRef = useRef<HTMLInputElement | null>(null);
  const previewUrlRef = useRef<string | null>(null);

  const [facingMode, setFacingMode] = useState<FacingMode>('environment');
  const [hasMultipleCameras, setHasMultipleCameras] = useState(false);
  const [starting, setStarting] = useState(false);
  const [capturing, setCapturing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [capturedFile, setCapturedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  const revokePreview = useCallback(() => {
    if (previewUrlRef.current) {
      URL.revokeObjectURL(previewUrlRef.current);
      previewUrlRef.current = null;
    }
    setPreviewUrl(null);
  }, []);

  const stopStream = useCallback(() => {
    const active = streamRef.current;
    if (active) {
      active.getTracks().forEach((track) => {
        try {
          track.stop();
        } catch {
          // Ignore track stop errors during teardown
        }
      });
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  }, []);

  const startCamera = useCallback(
    async (mode: FacingMode, isCancelled?: () => boolean) => {
      if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
        setErrorMsg(
          'Live camera preview is unavailable in this browser context (requires HTTPS or a modern browser). Use your device camera picker below.'
        );
        return;
      }

      stopStream();
      setStarting(true);
      setErrorMsg(null);

      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: mode },
            width: { ideal: 1280 },
            height: { ideal: 720 },
          },
          audio: false,
        });

        if (isCancelled?.()) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }

        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => {
            // AutoPlay handled cleanly when user interacts
          });
        }

        if (navigator.mediaDevices.enumerateDevices) {
          try {
            const devices = await navigator.mediaDevices.enumerateDevices();
            const videoInputs = devices.filter((d) => d.kind === 'videoinput');
            setHasMultipleCameras(videoInputs.length > 1);
          } catch {
            setHasMultipleCameras(false);
          }
        }
      } catch (err) {
        if (isCancelled?.()) return;
        const name = err instanceof Error ? err.name : '';
        if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
          setErrorMsg(
            'Camera permission was denied. Allow camera access in your browser settings or use the native camera picker below.'
          );
        } else if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
          setErrorMsg(
            'No live camera device was detected. You can still capture or select a field photo using the device picker below.'
          );
        } else if (name === 'NotReadableError' || name === 'TrackStartError') {
          setErrorMsg(
            'Your camera is currently in use by another app. Close other camera apps or pick a photo below.'
          );
        } else {
          setErrorMsg(
            'Unable to start live camera preview on this device. Use the device camera or file picker below.'
          );
        }
      } finally {
        if (!isCancelled?.()) {
          setStarting(false);
        }
      }
    },
    [stopStream]
  );

  // Start / stop stream with modal lifecycle
  useEffect(() => {
    if (!open) {
      stopStream();
      return;
    }

    if (capturedFile) {
      return;
    }

    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) {
        void startCamera(facingMode, () => cancelled);
      }
    });

    return () => {
      cancelled = true;
      stopStream();
    };
  }, [open, facingMode, capturedFile, startCamera, stopStream]);

  // Turn off camera immediately when tab becomes hidden or Escape is pressed
  useEffect(() => {
    if (!open) return;

    const handleVisibility = () => {
      if (document.hidden) {
        stopStream();
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        stopStream();
        onClose();
      }
    };

    document.addEventListener('visibilitychange', handleVisibility);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('visibilitychange', handleVisibility);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open, onClose, stopStream]);

  // Guaranteed unmount cleanup
  useEffect(() => {
    return () => {
      stopStream();
      revokePreview();
    };
  }, [stopStream, revokePreview]);

  const handleCaptureFrame = async () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth || !video.videoHeight) {
      setErrorMsg('Camera feed is still initializing. Please wait a moment and try again.');
      return;
    }

    setCapturing(true);
    try {
      const maxDim = 1600;
      const srcW = video.videoWidth;
      const srcH = video.videoHeight;
      const scale = Math.max(srcW, srcH) > maxDim ? maxDim / Math.max(srcW, srcH) : 1;
      const dstW = Math.max(1, Math.round(srcW * scale));
      const dstH = Math.max(1, Math.round(srcH * scale));

      const canvas = document.createElement('canvas');
      canvas.width = dstW;
      canvas.height = dstH;
      const ctx = canvas.getContext('2d');
      if (!ctx) {
        throw new Error('Canvas 2D context unavailable');
      }
      ctx.drawImage(video, 0, 0, dstW, dstH);

      const blob = await new Promise<Blob | null>((resolve) =>
        canvas.toBlob((b) => resolve(b), 'image/jpeg', 0.85)
      );
      if (!blob) {
        throw new Error('Failed to encode captured frame');
      }

      const file = new File([blob], `field-camera-${Date.now()}.jpg`, {
        type: 'image/jpeg',
        lastModified: Date.now(),
      });
      stopStream();
      revokePreview();
      const url = URL.createObjectURL(file);
      previewUrlRef.current = url;
      setPreviewUrl(url);
      setCapturedFile(file);
    } catch {
      setErrorMsg('Could not capture photo from video stream. Please retry or use file picker.');
    } finally {
      setCapturing(false);
    }
  };

  const handleSwitchCamera = () => {
    setFacingMode((prev) => (prev === 'environment' ? 'user' : 'environment'));
  };

  const handleRetake = () => {
    revokePreview();
    setCapturedFile(null);
  };

  const handleUsePhoto = () => {
    if (!capturedFile) return;
    const readyFile = capturedFile;
    stopStream();
    revokePreview();
    setCapturedFile(null);
    onCapture(readyFile);
    onClose();
  };

  const handleClose = () => {
    stopStream();
    revokePreview();
    setCapturedFile(null);
    onClose();
  };

  const handleFallbackFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const picked = e.target.files?.[0];
    if (!picked) return;
    const resized = await resizeImageFile(picked, 1600, 0.85);
    stopStream();
    revokePreview();
    setCapturedFile(null);
    onCapture(resized);
    onClose();
  };

  if (!open) return null;

  return (
    <div
      className="camera-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="camera-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) handleClose();
      }}
    >
      <div className="camera-modal">
        <div className="camera-modal__header">
          <div>
            <h2 id="camera-modal-title" className="camera-modal__title">
              Capture Field Photograph
            </h2>
            <p className="camera-modal__subtitle">
              Aim directly above post-harvest crop residue (~1 m) in even daylight.
            </p>
          </div>
          <button
            type="button"
            className="camera-modal__close"
            onClick={handleClose}
            aria-label="Close camera modal"
          >
            ✕
          </button>
        </div>

        <div className="camera-modal__viewport">
          {previewUrl ? (
            <img
              src={previewUrl}
              alt="Captured field preview"
              className="camera-modal__video"
            />
          ) : errorMsg ? (
            <div className="camera-modal__fallback">
              <Alert variant="warning" title="Live Camera Unavailable">
                {errorMsg}
              </Alert>
              <Button
                type="button"
                variant="primary"
                onClick={() => fallbackInputRef.current?.click()}
              >
                Open Device Camera / Photo Picker
              </Button>
            </div>
          ) : (
            <>
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className="camera-modal__video"
              />
              {starting && (
                <div className="camera-modal__loading" aria-live="polite">
                  Starting camera…
                </div>
              )}
            </>
          )}
        </div>

        <input
          ref={fallbackInputRef}
          type="file"
          accept="image/*"
          capture="environment"
          onChange={handleFallbackFile}
          style={{ display: 'none' }}
          aria-label="Fallback device camera input"
        />

        <div className="camera-modal__footer">
          {previewUrl ? (
            <>
              <Button type="button" variant="outline" onClick={handleRetake}>
                Retake
              </Button>
              <Button type="button" variant="primary" onClick={handleUsePhoto}>
                Use Photo →
              </Button>
            </>
          ) : (
            <>
              <Button type="button" variant="ghost" onClick={handleClose}>
                Cancel
              </Button>
              {hasMultipleCameras && !errorMsg && (
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleSwitchCamera}
                  disabled={starting}
                >
                  Switch Camera
                </Button>
              )}
              {!errorMsg && (
                <Button
                  type="button"
                  variant="primary"
                  onClick={handleCaptureFrame}
                  disabled={starting || capturing}
                  loading={capturing}
                >
                  Capture Photo
                </Button>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
