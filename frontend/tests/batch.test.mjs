import test from 'node:test';
import assert from 'node:assert/strict';
import { MAX_PARALLEL_JOBS, runBatch } from '../src/pages/batch.mjs';

test('batch processing respects its concurrency bound and reports only confirmed success', async () => {
  const items = Array.from({ length: 5 }, (_, index) => ({ id: index + 1, status: 'pending', jobId: null }));
  let active = 0;
  let maximum = 0;
  const updates = [];
  await runBatch(items, async item => {
    active += 1;
    maximum = Math.max(maximum, active);
    await new Promise(resolve => setTimeout(resolve, 5));
    active -= 1;
    if (item.id === 3) throw new Error('controlled failure');
    return { status: 'completed', jobId: item.id + 100 };
  }, { concurrency: MAX_PARALLEL_JOBS, onUpdate: (_all, item) => updates.push(item.status) });

  assert.equal(maximum, 2);
  assert.deepEqual(items.map(item => item.status), ['completed', 'completed', 'failed', 'completed', 'completed']);
  assert.deepEqual(items.map(item => item.jobId), [101, 102, null, 104, 105]);
  assert.equal(updates.filter(state => state === 'running').length, 5);
  assert.equal(updates.filter(state => state === 'completed').length, 4);
});

test('retry targets only failed items and does not duplicate completed jobs', async () => {
  const items = [
    { id: 1, status: 'completed', jobId: 201 },
    { id: 2, status: 'failed', jobId: null },
    { id: 3, status: 'failed', jobId: null, retryable: false },
  ];
  const retried = [];
  await runBatch(items, async item => {
    retried.push(item.id);
    return { status: 'completed', jobId: 202 };
  }, { retryFailed: true });

  assert.deepEqual(retried, [2]);
  assert.deepEqual(items.map(item => item.status), ['completed', 'completed', 'failed']);
  assert.deepEqual(items.map(item => item.jobId), [201, 202, null]);
});

test('unconfirmed or invalid completions are shown as failures', async () => {
  const items = [{ status: 'pending', jobId: null }];
  await runBatch(items, async () => ({ status: 'running', jobId: 1 }));
  assert.equal(items[0].status, 'failed');
  assert.match(items[0].error, /did not confirm/);
});
