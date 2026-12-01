/**
 * imageResize.ts - Client-side image downscaling & JPEG compression helper.
 * Caps longest edge to maxDimension (default 1600px) to speed up mobile uploads.
 */

export async function resizeImageFile(
  file: File,
  maxDimension = 1600,
  quality = 0.85
): Promise<File> {
  // Only process raster images; fall back cleanly in non-browser/test runtimes (e.g. jsdom)
  if (!file.type.startsWith('image/') || typeof document === 'undefined' || typeof Image === 'undefined') {
    return file;
  }

  // Skip already-tiny images under 120 KB to avoid unnecessary re-encoding unless needed
  if (file.size > 0 && file.size < 120 * 1024 && file.type === 'image/jpeg') {
    return file;
  }

  let objectUrl = '';
  try {
    objectUrl = URL.createObjectURL(file);
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error('Failed to decode image for resizing'));
      el.src = objectUrl;
    });

    const srcW = img.naturalWidth || img.width;
    const srcH = img.naturalHeight || img.height;
    if (!srcW || !srcH) {
      return file;
    }

    const longest = Math.max(srcW, srcH);
    const scale = longest > maxDimension ? maxDimension / longest : 1;
    const dstW = Math.max(1, Math.round(srcW * scale));
    const dstH = Math.max(1, Math.round(srcH * scale));

    // If dimensions already fit and it's a compact JPEG (< 1.5 MB), keep original bytes
    if (scale === 1 && file.type === 'image/jpeg' && file.size <= 1.5 * 1024 * 1024) {
      return file;
    }

    const canvas = document.createElement('canvas');
    canvas.width = dstW;
    canvas.height = dstH;
    const ctx = canvas.getContext('2d');
    if (!ctx) return file;

    ctx.drawImage(img, 0, 0, dstW, dstH);

    const blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob((b) => resolve(b), 'image/jpeg', quality)
    );
    if (!blob) return file;

    const baseName = file.name.replace(/\.[^/.]+$/, '') || 'field-photo';
    return new File([blob], `${baseName}.jpg`, {
      type: 'image/jpeg',
      lastModified: Date.now(),
    });
  } catch {
    return file;
  } finally {
    if (objectUrl) {
      URL.revokeObjectURL(objectUrl);
    }
  }
}
