import { mountBatch } from './pages/batch.mjs';

function gallery(root, { request, signal }) {
  root.innerHTML = `
    <section class="gallery-screen">
      <div class="gallery-heading"><h1>Gallery</h1>
        <button type="button" data-export disabled>Download selected as ZIP</button></div>
      <p class="gallery-status" role="status" aria-live="polite">Opening saved results...</p>
      <iframe title="Saved results" class="gallery" hidden></iframe>
    </section>`;
  const status = root.querySelector('[role=status]');
  const button = root.querySelector('[data-export]');
  const frame = root.querySelector('iframe');
  let ids = [];
  let busy = false;
  let galleryWindow;

  function selected(event) {
    const value = event?.detail?.jobIds ?? galleryWindow?.PixelForgeGallery?.getSelectedJobIds?.() ?? [];
    ids = Array.isArray(value)
      ? [...new Set(value.filter(id => Number.isSafeInteger(id) && id > 0))]
      : [];
    button.disabled = busy || ids.length === 0 || ids.length > 20;
    if (!busy) status.textContent = ids.length > 20
      ? 'Select 20 or fewer results for one ZIP.'
      : ids.length ? `${ids.length} result(s) selected.` : '';
  }

  frame.onload = () => {
    if (signal.aborted) return;
    if (frame.contentDocument?.querySelector('#history')) {
      galleryWindow = frame.contentWindow;
      galleryWindow.addEventListener('pixelforge:selection', selected);
      frame.hidden = false;
      selected();
    } else {
      status.textContent = 'The saved results screen is unavailable in this build.';
    }
  };
  frame.src = '/gallery/';

  button.onclick = async () => {
    if (busy || ids.length === 0) return;
    busy = true;
    button.disabled = true;
    status.textContent = 'Preparing ZIP...';
    try {
      const response = await request('/exports/zip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_ids: ids }),
        signal,
      });
      const blob = await response.blob();
      if (signal.aborted) return;
      if (blob.type.split(';')[0] !== 'application/zip' || !blob.size) {
        throw new Error('The service did not return a ZIP archive.');
      }
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'pixelforge-results.zip';
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      status.textContent = 'ZIP download started.';
    } catch (error) {
      if (!signal.aborted) {
        status.textContent = error.status === 404
          ? 'A selected result is no longer available. Refresh the gallery and try again.'
          : 'The ZIP could not be created. Check the selection and retry.';
      }
    } finally {
      busy = false;
      button.disabled = ids.length === 0 || ids.length > 20;
    }
  };

  return () => {
    frame.onload = null;
    button.onclick = null;
    galleryWindow?.removeEventListener('pixelforge:selection', selected);
  };
}

export const screens = { gallery, batch: mountBatch };
export const resultPath = jobId => '/jobs/' + jobId + '/result';
