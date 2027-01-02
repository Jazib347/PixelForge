import { createClient } from './api/client.mjs';
import { jobsApi } from './api/jobs.mjs';
import { mountEditor } from './pages/editor.mjs';
import { validUpload } from './selection.mjs';
import { screens, resultPath } from './integration.mjs';

const page = document.querySelector('#page');
const notice = document.querySelector('#notice');
const logout = document.querySelector('#logout');
const keys = { token: 'pixelforge.access_token', image: 'pf.image', draft: 'pf.draft' };
const store = sessionStorage;
let image = null;
let draft = {};
let dispose;
let controller;
let returnTo = 'editor';

function announce(message = '') {
  notice.textContent = message;
  notice.hidden = !message;
}
function resetImage() {
  image = null;
  draft = {};
  store.removeItem(keys.image);
  store.removeItem(keys.draft);
}
function navigate(route) {
  if (location.hash === '#/' + route) render();
  else location.hash = '/' + route;
}
function endSession(message) {
  controller?.abort();
  dispose?.();
  dispose = null;
  resetImage();
  store.removeItem(keys.token);
  announce(message);
  navigate('login');
}
const request = createClient({ getToken: () => store.getItem(keys.token),
  expired: () => endSession('Your session expired. Sign in again.') });
const api = jobsApi(request, resultPath);
logout.onclick = () => endSession('Signed out.');
addEventListener('storage', event => {
  if (event.storageArea === store && event.key === keys.token && event.oldValue !== event.newValue) {
    if (!event.newValue) endSession('Your session ended. Sign in again.');
    else { resetImage(); render(); }
  }
});

function readDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}
async function selectImage(selected, signal) {
  if (!validUpload(selected)) throw new Error('Select a valid uploaded PNG or JPEG.');
  if (signal.aborted) return;
  const data = await readDataUrl(selected.blob);
  if (signal.aborted) return;
  resetImage();
  image = selected;
  try {
    store.setItem(keys.image, JSON.stringify({ id: image.id, name: image.name, data }));
    announce('');
  } catch {
    announce('This photo is ready to edit. After a refresh you will need to select it again.');
  }
  navigate('editor');
}

function renderForm(route, signal) {
  const signup = route === 'register';
  const account = signup || route === 'login';
  const action = signup ? 'Create account' : 'Sign in';
  page.innerHTML = account
    ? `<section class="account">
        <h1>${action}</h1>
        <form>
          <label>Email<input type="email" name="email" autocomplete="username" required maxlength="254"></label>
          <label>Password<input type="password" name="password" autocomplete="${signup ? 'new-password' : 'current-password'}"
            ${signup ? 'minlength="8" aria-describedby="password-help"' : ''} required></label>
          ${signup ? '<small id="password-help">Use at least 8 characters and at most 72 bytes.</small>' : ''}
          <button>${action}</button><p role="status"></p>
        </form>
        <a href="${signup ? '#/login' : '#/register'}">${signup ? 'Already registered? Sign in' : 'Create account'}</a>
      </section>`
    : '<h1>Upload a photo</h1><form><label>PNG or JPEG<input type="file" name="file" accept="image/png,image/jpeg" required></label><button>Upload and edit</button><p role="status"></p></form>';
  const form = page.querySelector('form');
  form.onsubmit = async event => {
    event.preventDefault();
    const button = form.querySelector('button');
    if (button.disabled) return;
    button.disabled = true;
    const status = form.querySelector('[role=status]');
    status.textContent = signup ? 'Creating account…' : account ? 'Signing in…' : 'Uploading…';
    const fields = new FormData(form);
    try {
      if (signup) {
        if (new TextEncoder().encode(fields.get('password')).length > 72) {
          status.textContent = 'Password exceeds 72 bytes. Try a shorter password.';
          return;
        }
        await request('/auth/register', { method:'POST', signal,
          headers:{'Content-Type':'application/json'}, body: JSON.stringify(Object.fromEntries(fields)) });
        if (signal.aborted) return;
        announce('Account created. Sign in with your new password.');
        navigate('login');
      } else if (account) {
        const response = await request('/auth/login', { method:'POST', signal,
          headers:{'Content-Type':'application/json'}, body: JSON.stringify(Object.fromEntries(fields)) });
        const {access_token} = await response.json();
        if (signal.aborted) return;
        if (typeof access_token !== 'string' || !access_token) throw new Error('Invalid session');
        resetImage();
        store.setItem(keys.token, access_token);
        announce('');
        navigate(returnTo);
      } else {
        const file = fields.get('file');
        if (!validUpload({id:1,blob:file})) throw new Error('Unsupported file');
        const response = await request('/images', { method:'POST', body:fields, signal });
        const {image_id} = await response.json();
        await selectImage({id:image_id, name:file.name, blob:file}, signal);
      }
    } catch (err) {
      if (signal.aborted) return;
      if (signup) {
        status.textContent = err.status === 409 ? 'This email is already registered. Sign in instead.'
          : err.status === 422 ? 'Check your email and password and try again.'
          : 'Could not create an account. Try again.';
        return;
      }
      status.textContent = account
        ? 'Sign-in failed. Check your email and password, then retry.'
        : 'Upload failed. Choose a PNG or JPEG and retry.';
    } finally {
      if (!signal.aborted) button.disabled = false;
    }
  };
}

function render() {
  controller?.abort();
  dispose?.();
  dispose = null;
  controller = new AbortController();
  const {signal} = controller;
  let route = location.hash.slice(2) || 'editor';
  const signedIn = !!store.getItem(keys.token);
  const authRoute = route === 'login' || route === 'register';
  if (!signedIn && !authRoute) {
    returnTo = ['editor','upload','gallery','batch'].includes(route) ? route : 'editor';
    location.replace('#/login');
    return;
  }
  if (signedIn && authRoute) { navigate('editor'); return; }
  logout.hidden = !signedIn;
  document.querySelector('nav').hidden = !signedIn;
  document.querySelectorAll('nav a').forEach(link => {
    if (link.hash === '#/' + route) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  });
  if (Object.hasOwn(screens,route)) {
    dispose = screens[route](page, {request, signal, selectImage: item => selectImage(item, signal), navigate});
  } else if (route === 'editor') {
    dispose = mountEditor(page, {api, image, draft, save: () => {
      if (store.getItem(keys.image)) {
        try { store.setItem(keys.draft, JSON.stringify(draft)); }
        catch { store.removeItem(keys.draft); announce('This filter selection will last until refresh.'); }
      }
    }, missing: () => {resetImage(); announce('That photo is unavailable. Choose another image.'); navigate('upload');}});
  } else if (route === 'upload' || authRoute) {
    renderForm(route, signal);
  } else {
    const title = {batch:'Batch processing', gallery:'Gallery'}[route] || 'Page unavailable';
    page.innerHTML = '<h1></h1><p></p><a href="#/editor">Return to editor</a>';
    page.querySelector('h1').textContent = title;
    page.querySelector('p').textContent = 'This screen is unavailable in this build.';
  }
}
async function start() {
  try {
    if (store.getItem(keys.token) && store.getItem(keys.image)) {
      const saved = JSON.parse(store.getItem(keys.image));
      if (!/^data:image\/(?:jpeg|png);base64,/.test(saved.data)) throw new Error('Invalid preview');
      const blob = await (await fetch(saved.data)).blob();
      image = {id:saved.id, name:saved.name, blob};
      if (!validUpload(image)) throw new Error('Invalid upload');
      draft = JSON.parse(store.getItem(keys.draft) || '{}') || {};
    }
  } catch { resetImage(); }
  addEventListener('hashchange', render);
  render();
}
void start();
