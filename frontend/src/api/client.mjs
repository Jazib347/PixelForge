export function createClient({ getToken, expired, origin = location.origin, send = fetch }) {
  return async function request(path, options = {}) {
    const url = new URL(path, origin);
    if (url.origin !== origin) throw new Error('API requests must stay on this site.');
    const token = getToken();
    const headers = new Headers(options.headers);
    if (token) headers.set('Authorization', 'Bearer ' + token);
    const response = await send(url, { ...options, headers, redirect: 'error', cache: 'no-store' });
    if (response.ok) return response;
    if (response.status === 401 && token && token === getToken() && !options.signal?.aborted) expired();
    const error = new Error('Request failed (' + response.status + ').');
    error.status = response.status;
    throw error;
  };
}
