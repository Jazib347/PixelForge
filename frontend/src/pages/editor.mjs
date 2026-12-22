import { filters, jobPayload, fillFilterMenu, showOriginal, validUpload } from '../selection.mjs';

export function mountEditor(root, options) {
  const { api, image, draft, save, missing } = options;
  root.innerHTML = `
    <section class="editor"><h1>Photo editor</h1><div class="toolbar">
    <a href="#/upload" class="secondary">Choose image</a>
    <label>Filter<select><option value="">Select a filter</option></select></label>
    <button class="process" disabled>Process image</button></div>
    <p role="status" aria-live="polite"></p>
    <div class="compare"><figure><figcaption>Original</figcaption><div class="frame original"></div></figure>
    <figure><figcaption>Filtered result</figcaption><div class="frame filtered"></div></figure></div>
    </section>`;
  const select = root.querySelector('select');
  const button = root.querySelector('button');
  const status = root.querySelector('[role=status]');
  const original = root.querySelector('.original');
  const filtered = root.querySelector('.filtered');
  fillFilterMenu(select, draft.filter);
  let disposed = false, pending = null, resultURL;
  const releaseOriginal = showOriginal(original, image);
  filtered.textContent = 'Your processed photo will appear here.';
  function enable() {
    button.disabled = !validUpload(image) || !filters.has(select.value) || !!pending;
  }
  function clearResult() {
    if (resultURL) URL.revokeObjectURL(resultURL);
    resultURL = undefined;
    filtered.textContent = 'Your processed photo will appear here.';
  }
  function cancel() {
    pending?.abort();
    pending = null;
  }
  async function run() {
    if (!validUpload(image) || !filters.has(select.value) || pending) return;
    const controller = new AbortController();
    pending = controller;
    const current = () => !disposed && pending === controller;
    clearResult();
    enable();
    const filter = select.value;
    let phase = 'submit';
    try {
      if (!draft.jobId) {
        status.textContent = 'Processing image…';
        const id = await api.submit(jobPayload(image.id, filter), controller.signal);
        if (!current()) return;
        draft.jobId = id;
        save();
      }
      phase = 'result';
      status.textContent = 'Loading result…';
      const blob = await api.result(draft.jobId, controller.signal);
      if (!current()) return;
      resultURL = URL.createObjectURL(blob);
      const img = new Image();
      img.alt = filters.get(filter) + ' result';
      img.src = resultURL;
      await img.decode();
      if (!current()) return;
      filtered.replaceChildren(img);
      status.textContent = 'Preview ready.';
      button.textContent = 'View result again';
    } catch (err) {
      if (!current()) return;
      clearResult();
      if (phase === 'submit' && err.status === 404) {
        missing();
        return;
      }
      status.textContent = phase === 'result'
        ? 'The result could not be loaded. Retry to fetch it again.'
        : 'Processing failed. Check your connection and retry.';
      button.textContent = 'Retry';
    } finally {
      if (current()) { pending = null; enable(); }
    }
  }
  select.onchange = () => {
    cancel();
    clearResult();
    draft.filter = select.value;
    draft.jobId = null;
    save();
    status.textContent = '';
    button.textContent = 'Process image';
    enable();
  };
  button.onclick = run;
  enable();
  if (validUpload(image) && draft.jobId && filters.has(select.value)) void run();
  return () => {
    disposed = true;
    cancel();
    clearResult();
    releaseOriginal();
  };
}
