import { fillFilterMenu, jobPayload, validUpload } from '../selection.mjs';

export const MAX_PARALLEL_JOBS = 2;
export const MAX_BATCH_FILES = 20;

export async function runBatch(items, processItem,
  { concurrency = MAX_PARALLEL_JOBS, retryFailed = false, onUpdate = () => {} } = {}) {
  if (!Number.isSafeInteger(concurrency) || concurrency < 1 || concurrency > 8) {
    throw new RangeError('Batch concurrency must be between 1 and 8.');
  }
  const wanted = retryFailed ? 'failed' : 'pending';
  const queue = items.filter(item => item.status === wanted && (wanted !== 'failed' || item.retryable !== false));
  let next = 0;

  async function worker() {
    for (;;) {
      const index = next++;
      if (index >= queue.length) return;
      const item = queue[index];
      item.status = 'running';
      item.error = '';
      onUpdate(items, item);
      try {
        const result = await processItem(item);
        if (result?.status !== 'completed' || !Number.isSafeInteger(result.jobId) || result.jobId < 1) {
          throw new Error('The service did not confirm a completed job.');
        }
        item.status = 'completed';
        item.jobId = result.jobId;
        onUpdate(items, item);
      } catch (error) {
        item.status = 'failed';
        item.error = error instanceof Error ? error.message : 'Processing failed.';
        onUpdate(items, item);
      }
    }
  }

  await Promise.all(Array.from({ length: Math.min(concurrency, queue.length) }, worker));
  return items;
}

function describe(items) {
  const counts = Object.fromEntries(['pending', 'running', 'completed', 'failed'].map(state =>
    [state, items.filter(item => item.status === state).length]));
  return `${counts.completed} completed, ${counts.failed} failed, ${counts.running} running, ${counts.pending} pending.`;
}

export function mountBatch(root, { request, signal }) {
  root.innerHTML = `
    <section class="batch"><h1>Batch processing</h1>
      <p>Upload several photos and apply one filter. Jobs run two at a time.</p>
      <form>
        <label>Photos <input name="photos" type="file" accept="image/png,image/jpeg" multiple></label>
        <label>Filter <select name="filter"><option value="">Select a filter</option></select></label>
        <div class="batch-actions"><button type="submit" disabled>Upload and process</button>
          <button type="button" class="secondary" data-retry hidden>Retry failed items</button>
          <a class="secondary" href="#/gallery">Open saved results</a></div>
      </form>
      <p class="batch-status" role="status" aria-live="polite"></p>
      <ol class="batch-items" aria-label="Batch file progress"></ol>
    </section>`;
  const form = root.querySelector('form');
  const input = form.elements.photos;
  const filter = form.elements.filter;
  const submit = form.querySelector('[type=submit]');
  const retry = root.querySelector('[data-retry]');
  const status = root.querySelector('[role=status]');
  const list = root.querySelector('.batch-items');
  fillFilterMenu(filter);
  let items = [];
  let busy = false;

  function release(item) {
    if (item.thumbnail) URL.revokeObjectURL(item.thumbnail);
  }

  function refresh() {
    if (signal.aborted) return;
    list.replaceChildren();
    for (const item of items) {
      const row = document.createElement('li');
      const name = document.createElement('strong');
      name.textContent = item.file.name;
      const state = document.createElement('span');
      state.className = 'batch-item-state';
      state.textContent = item.status === 'completed' ? `Completed · job ${item.jobId}` : item.status;
      const photo = document.createElement('div');
      photo.className = 'batch-photo';
      if (item.thumbnail) {
        const img = new Image();
        img.alt = '';
        img.src = item.thumbnail;
        img.onerror = () => { img.hidden = true; };
        photo.append(img);
      }
      photo.append(name);
      row.append(photo, state);
      if (!busy && item.status !== 'completed') {
        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'secondary';
        remove.textContent = 'Remove';
        remove.setAttribute('aria-label', 'Remove ' + item.file.name);
        remove.onclick = () => {
          const index = items.indexOf(item);
          if (index < 0 || busy) return;
          release(item);
          items.splice(index, 1);
          refresh();
          (list.children[index]?.querySelector('button') || input).focus();
        };
        row.append(remove);
      }
      if (item.error) {
        const detail = document.createElement('span');
        detail.className = 'batch-item-error';
        detail.textContent = item.error;
        row.append(detail);
      }
      list.append(row);
    }
    status.textContent = items.length ? describe(items) : '';
    const pending = items.some(item => item.status === 'pending');
    const failed = items.some(item => item.status === 'failed' && item.retryable !== false);
    input.disabled = busy;
    filter.disabled = busy;
    submit.disabled = busy || !pending || !filter.value;
    retry.hidden = !failed;
    retry.disabled = busy || !filter.value;
  }

  input.onchange = () => {
    if (busy) return;
    items.forEach(release);
    items = Array.from(input.files || []).map((file, index) => {
      const valid = validUpload({ id: 1, blob: file });
      const accepted = valid && index < MAX_BATCH_FILES;
      return {
        file,
        thumbnail: accepted ? URL.createObjectURL(file) : null,
        imageId: null,
        status: accepted ? 'pending' : 'failed',
        error: !valid ? 'Choose a nonempty PNG or JPEG file.'
          : index >= MAX_BATCH_FILES ? `Only the first ${MAX_BATCH_FILES} photos can be processed in one batch.` : '',
        jobId: null,
        retryable: accepted,
      };
    });
    input.value = '';
    refresh();
  };
  filter.onchange = refresh;

  async function processItem(item) {
    signal.throwIfAborted();
    if (!item.imageId) {
      const formData = new FormData();
      formData.append('file', item.file, item.file.name);
      const upload = await request('/images', { method: 'POST', body: formData, signal });
      const result = await upload.json();
      if (!Number.isSafeInteger(result.image_id) || result.image_id < 1) {
        throw new Error('The upload did not return a valid image ID.');
      }
      item.imageId = result.image_id;
    }
    const response = await request('/jobs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(jobPayload(item.imageId, filter.value)),
      signal,
    });
    const job = await response.json();
    return { status: job.status, jobId: job.job_id };
  }

  async function start(retryOnly = false) {
    if (busy || !filter.value) return;
    busy = true;
    refresh();
    try {
      await runBatch(items, processItem, {
        concurrency: MAX_PARALLEL_JOBS,
        retryFailed: retryOnly,
        onUpdate: refresh,
      });
    } finally {
      busy = false;
      refresh();
    }
  }

  form.onsubmit = event => { event.preventDefault(); void start(false); };
  retry.onclick = () => { void start(true); };
  refresh();
  return () => {
    items.forEach(release);
    form.onsubmit = null;
    input.onchange = null;
    filter.onchange = null;
    retry.onclick = null;
  };
}
