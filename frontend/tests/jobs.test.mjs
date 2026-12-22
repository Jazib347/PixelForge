import test from 'node:test';
import assert from 'node:assert/strict';
import { jobsApi } from '../src/api/jobs.mjs';
test('POST uses the Sprint 2 contract and GET uses the configured protected route', async () => {
  const calls = [];
  const api = jobsApi(async (path, options) => {
    calls.push([path, options]);
    return options.method === 'POST'
      ? Response.json({status:'completed', job_id:7})
      : new Response('bytes', {headers:{'Content-Type':'image/png'}});
  }, id => '/results/' + id);
  const signal = new AbortController().signal;
  const payload = {image_id:3, threads:4, tile_size:64, filter:'sobel'};
  assert.equal(await api.submit(payload, signal), 7);
  assert.equal((await api.result(7, signal)).type, 'image/png');
  assert.equal(calls[0][0], '/jobs');
  assert.deepEqual(JSON.parse(calls[0][1].body), payload);
  assert.equal(calls[1][0], '/results/7');
  assert.equal(calls[1][1].signal, signal);
});
test('a malformed job response or non-PNG result is rejected', async () => {
  const api = jobsApi(async () => Response.json({status:'failed', job_id:1}));
  await assert.rejects(api.submit({}));
  await assert.rejects(api.result(1));
});
