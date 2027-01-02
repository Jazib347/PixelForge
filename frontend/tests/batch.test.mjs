import test from 'node:test';
import assert from 'node:assert/strict';
import { MAX_PARALLEL_JOBS, runBatch } from '../src/pages/batch.mjs';

test('three-photo batch respects the two-job bound and retries only its controlled failure', async () => {
  const items = Array.from({ length: 3 }, (_, index) => ({ id: index + 1, status: 'pending', jobId: null }));
  let active = 0;
  let maximum = 0;
  const attempted = [];
  await runBatch(items, async item => {
    attempted.push(item.id);
    active += 1;
    maximum = Math.max(maximum, active);
    await new Promise(resolve => setTimeout(resolve, 5));
    active -= 1;
    if (item.id === 2 && attempted.filter(id => id === 2).length === 1) {
      throw new Error('controlled failure');
    }
    return { status: 'completed', jobId: item.id + 100 };
  }, { concurrency: MAX_PARALLEL_JOBS });

  assert.equal(maximum, 2);
  assert.deepEqual(items.map(item => item.status), ['completed', 'failed', 'completed']);
  assert.deepEqual(items.map(item => item.jobId), [101, null, 103]);

  await runBatch(items, async item => {
    attempted.push(item.id);
    return { status: 'completed', jobId: item.id + 100 };
  }, { retryFailed: true, concurrency: MAX_PARALLEL_JOBS });

  assert.deepEqual(attempted.sort((a, b) => a - b), [1, 2, 2, 3]);
  assert.deepEqual(items.map(item => item.status), ['completed', 'completed', 'completed']);
  assert.deepEqual(items.map(item => item.jobId), [101, 102, 103]);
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
