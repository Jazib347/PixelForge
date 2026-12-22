// Extra screens receive (root, {request, signal, selectImage, navigate}).
// selectImage accepts the server's {id, name, blob} after a successful upload.
function gallery(root, {signal}) {
  root.innerHTML = '<h1>Gallery</h1><p role="status">Opening saved results…</p>';
  const status = root.querySelector('[role=status]');
  const frame = document.createElement('iframe');
  frame.title = 'Saved results';
  frame.className = 'gallery';
  frame.hidden = true;
  frame.onload = () => {
    if (signal.aborted) return;
    if (frame.contentDocument?.querySelector('#history')) {
      frame.hidden = false;
      status.remove();
    } else {
      status.textContent = 'The saved results screen is unavailable in this build.';
    }
  };
  frame.src = '/gallery/';
  root.append(frame);
}
export const screens = {gallery};
export const resultPath = jobId => '/jobs/' + jobId + '/result';
