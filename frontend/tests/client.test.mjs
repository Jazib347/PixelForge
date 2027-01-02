import test from 'node:test';
import assert from 'node:assert/strict';
import {createClient} from '../src/api/client.mjs';

test('sends the current bearer only to the API origin', async () => {
  let count = 0;
  const client = createClient({origin:'https://app.example',getToken:()=>'unit-token',
    expired:()=>assert.fail(),send:async (url, options) => {
      count++;
      assert.equal(url.href, 'https://app.example/jobs/14/result');
      assert.equal(options.headers.get('Authorization'),'Bearer unit-token');
      assert.equal(options.redirect,'error');
      return new Response();
    }});
  await client('/jobs/14/result');
  await assert.rejects(client('https://elsewhere.example/jobs/14/result'));
  assert.equal(count,1);
});

test('only a current, active 401 clears the session', async () => {
  let expiryCount = 0;
  let token = 'first';
  let replace = false;
  const client = createClient({origin:'https://app.example',getToken:()=>token,
    expired:()=>{ expiryCount++; },send:async () => {
      if (replace) token = 'second';
      return new Response(null,{status:401});
    }});
  await assert.rejects(client('/jobs'));
  assert.equal(expiryCount,1);
  replace = true;
  await assert.rejects(client('/jobs'));
  await assert.rejects(client('/jobs',{signal:AbortSignal.abort()}));
  assert.equal(expiryCount,1);
});
