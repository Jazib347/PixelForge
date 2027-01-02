const frame = document.querySelector('iframe');
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const doc = () => frame.contentDocument;
const el = sel => doc()?.querySelector(sel);
const assert = (condition, message) => { if (!condition) throw new Error(message); };
async function until(fn, message) {
  for (let i = 0; i < 160; i++) { if (fn()) return; await pause(35); }
  throw new Error(message + ' (' + frame.contentWindow.location.hash + ' | ' + doc()?.body?.innerText?.slice(-250) + ')');
}
async function onPage(heading) {
  await until(() => el('h1')?.textContent === heading, 'Expected page: ' + heading);
}
async function control(mode) { await fetch('/test/mode/' + mode, {method:'POST'}); }
const stats = async () => (await fetch('/test/stats')).json();
function choose(filter) {
  el('select').value = filter;
  el('select').dispatchEvent(new Event('change'));
}
async function upload(name) {
  el('a[href="#/upload"]').click();
  await onPage('Upload a photo');
  const blob = await (await fetch('/test/source/' + name)).blob();
  const file = new frame.contentWindow.File([blob], name + '.png', {type:'image/png'});
  const transfer = new frame.contentWindow.DataTransfer();
  transfer.items.add(file);
  el('[type=file]').files = transfer.files;
  el('form button').click();
  await onPage('Photo editor');
}
async function pixels(img) {
  await img.decode();
  const canvas = document.createElement('canvas');
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  const ctx = canvas.getContext('2d');
  ctx.drawImage(img,0,0);
  return ctx.getImageData(0,0,canvas.width,canvas.height).data.join(',');
}
async function run() {
  await onPage('Sign in');
  el('a[href="#/register"]').click();
  await onPage('Create account');
  el('[name=email]').value = 'taken@example.com';
  el('[name=password]').value = 'fixture-123';
  el('form button').click();
  await until(() => el('form [role=status]')?.textContent.includes('already registered'), 'Duplicate email');
  el('[name=email]').value = 'new@example.com';
  el('form button').click();
  await onPage('Sign in');
  assert(el('#notice').textContent.includes('Account created'), 'Registration confirmation');
  el('[name=email]').value = 'qa@example.test';
  el('[name=password]').value = 'fixture';
  el('form button').click();
  await onPage('Photo editor');
  assert(el('.process').disabled, 'Blank editor submitted');
  await upload('first');
  assert(el('.process').disabled, 'Missing filter submitted');
  choose('blur');
  el('.process').click();
  await until(() => el('.filtered img'), 'First upload result');
  await upload('second');
  const source = new Image();
  source.src = '/test/source/second';
  assert(await pixels(el('.original img')) === await pixels(source), 'Original photo mismatch');
  for (const filter of ['grayscale','blur','sharpen','sobel']) {
    choose(filter);
    el('.process').click(); el('.process').click();
    await until(() => el('.filtered img'), 'Missing preview: ' + filter);
    const expected = new Image();
    expected.src = '/test/expected/' + filter;
    assert(await pixels(el('.filtered img')) === await pixels(expected), 'Pixel mismatch: ' + filter);
  }
  const initial = await stats();
  assert(initial.jobs.length === 5 && initial.jobs[0].image_id === 1 &&
    initial.jobs.slice(1).every(j => j.image_id === 2), 'Wrong image ID or duplicate submission');
  frame.style.width = '1000px';
  await until(() => el('.original').getBoundingClientRect().top === el('.filtered').getBoundingClientRect().top, 'Desktop layout');
  frame.style.width = '360px';
  await until(() => el('.original').getBoundingClientRect().bottom <= el('.filtered').getBoundingClientRect().top, 'Mobile layout');
  for (const [route,title] of [['batch','Batch processing'], ['gallery','Gallery']]) {
    el('a[href="#/' + route + '"]').click(); await onPage(title);
    if (route === 'batch') {
      const win = frame.contentWindow;
      const transfer = new win.DataTransfer();
      const blob = await (await fetch('/test/source/first')).blob();
      for (const name of ['first.png', 'second.png']) {
        transfer.items.add(new win.File([blob], name, {type:'image/png'}));
      }
      const input = el('[name=photos]');
      input.files = transfer.files;
      input.dispatchEvent(new win.Event('change'));
      await until(() => el('.batch-photo img')?.naturalWidth, 'Batch thumbnail');
      el('.batch-items button').click();
      assert(doc().querySelectorAll('.batch-items li').length === 1 &&
        el('.batch-photo strong').textContent === 'second.png', 'Unexpected removal');
      const uploaded = (await stats()).uploadCount;
      choose('sharpen');
      await control('job-failure');
      el('.batch [type=submit]').click();
      await until(() => !el('[data-retry]').hidden && !el('[data-retry]').disabled, 'No failed item retry');
      el('[data-retry]').click();
      await until(() => el('.batch-status')?.textContent.startsWith('1 completed'), 'Batch retry failed');
      const retried = await stats();
      assert(retried.uploadCount === uploaded + 1 && retried.jobs.at(-1).image_id === uploaded + 1,
        'Retry should reuse the original upload ID');
      assert(doc().documentElement.scrollWidth <= win.innerWidth, 'Batch overflows on mobile');
    }
    if (route === 'gallery') {
      if (initial.gallery) {
        const gallery = () => el('iframe.gallery')?.contentDocument;
        await until(() => gallery()?.querySelector('#cards img'), 'Gallery did not reuse editor session');
        gallery().querySelector('#cards button').click();
        await until(() => gallery()?.querySelector('dialog')?.open, 'Gallery did not reopen saved result');
      } else {
        await until(() => el('#page [role=status]')?.textContent.includes('unavailable'), 'Missing gallery fallback');
      }
    }
    el('a[href="#/editor"]').click(); await onPage('Photo editor');
    await until(() => el('.filtered img'), 'Preview after navigation');
  }
  const beforeReload = doc();
  frame.contentWindow.location.reload();
  await until(() => doc() !== beforeReload, 'Reload did not navigate');
  await until(() => el('select')?.value === 'sobel' && el('.filtered img'), 'Preview after refresh');
  await control('get-failure');
  choose('sharpen'); el('.process').click();
  await until(() => el('.process')?.textContent === 'Retry', 'Retry action missing');
  const before = (await stats()).jobs.length;
  el('.process').click(); await until(() => el('.filtered img'), 'Retry failed');
  assert((await stats()).jobs.length === before, 'Result retry submitted another job');
  await control('slow-get');
  choose('blur'); el('.process').click();
  await until(() => el('[aria-live]')?.textContent === 'Loading result…', 'No loading state');
  choose('grayscale'); el('.process').click();
  await until(() => el('.filtered img'), 'New preview missing');
  await pause(900);
  assert(el('.filtered img')?.alt === 'Grayscale result', 'Old result replaced new filter');
  await control('slow-get');
  choose('sharpen'); el('.process').click();
  await until(() => el('[aria-live]')?.textContent === 'Loading result…', 'No in-flight preview');
  await upload('first');
  await pause(900);
  assert(el('.original img')?.alt === 'first.png' && !el('.filtered img'), 'Stale result after switching photos');
  await control('missing');
  choose('blur'); el('.process').click(); await onPage('Upload a photo');
  await upload('second');
  await control('expired');
  choose('sobel'); el('.process').click(); await onPage('Sign in');
  assert(!frame.contentWindow.sessionStorage.getItem('pf.image'), 'Expired session kept image');
  el('[name=email]').value = 'qa@example.test';
  el('[name=password]').value = 'fixture';
  el('form button').click();
  await onPage('Photo editor');
  await upload('first');
  el('#logout').click();
  await onPage('Sign in');
  const storage = frame.contentWindow.sessionStorage;
  for (const key of ['pf.image', 'pf.draft', 'pixelforge.access_token']) {
    assert(storage.getItem(key) === null, 'Sign out retained ' + key);
  }
}
run().then(() => finish('PASS')).catch(e => finish('FAIL ' + e.message));
function finish(message) {
  document.querySelector('output').textContent = message;
  return fetch('/test/finish', {method:'POST',body:message});
}
