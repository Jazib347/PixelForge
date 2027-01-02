// request(path, options) is the authenticated, same-origin HTTP client.
export function jobsApi(request, resultPath = id => '/jobs/' + id + '/result') {
  return {
    async submit(payload, signal) {
      const response = await request('/jobs', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload), signal,
      });
      const job = await response.json();
      if (job.status !== 'completed' || !Number.isSafeInteger(job.job_id) || job.job_id < 1) {
        throw new Error('The service did not return a completed job.');
      }
      return job.job_id;
    },
    async result(id, signal) {
      const response = await request(resultPath(id), { signal });
      const blob = await response.blob();
      if (blob.type.split(';')[0] !== 'image/png' || !blob.size) {
        throw new Error('The service did not return a PNG preview.');
      }
      return blob;
    },
  };
}
