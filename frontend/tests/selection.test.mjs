import test from 'node:test';
import assert from 'node:assert/strict';
import { filters, jobPayload } from '../src/selection.mjs';

test('each effect carries the current uploaded ID and the core filter name', () => {
  for (const id of [1, 12]) for (const filter of filters.keys()) {
    assert.deepEqual(jobPayload(id, filter), { image_id: id, filter, threads: 4, tile_size: 64 });
  }
  assert.equal(filters.get('sobel'), 'Edge detection');
});
test('a missing selection, invalid ID or unknown effect cannot be submitted', () => {
  for (const id of [null, 0, -1, 2.5, '42', Infinity]) assert.throws(() => jobPayload(id, 'blur'));
  for (const filter of ['', 'edge', undefined]) assert.throws(() => jobPayload(1, filter));
});

import { validUpload } from '../src/selection.mjs';
test('only a valid uploaded ID with a nonempty PNG or JPEG can be processed', () => {
  const blob = new Blob(['example'], {type:'image/png'});
  assert.ok(validUpload({id:1, blob}));
  for (const image of [null, {id:1}, {id:0,blob}, {id:3,blob:new Blob([])}, {id:3,blob:new Blob(['x'])}]) {
    assert.equal(validUpload(image), false);
  }
});
