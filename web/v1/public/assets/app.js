'use strict';

const jobCard = document.querySelector('[data-status]');
if (jobCard?.dataset.status) {
  const display = (field, value) => {
    const node = jobCard.querySelector(`[data-${field}]`);
    if (node.textContent !== value) node.textContent = value;
  };
  let interval = 5000;
  const poll = async () => {
    let finished = false;
    try {
      const response = await fetch(jobCard.dataset.status, { cache: 'no-store', signal: AbortSignal.timeout(6000) });
      if (response.status === 404) {
        display('failure', 'This job is unavailable. Open the job page or use your recovery key.');
        return;
      }
      if (!response.ok) throw new Error('Status unavailable');
      const data = await response.json();
      display('state', data.state[0].toUpperCase() + data.state.slice(1));
      const defaultStage = { queued: 'Queued — awaiting worker status', succeeded: 'Results published',
        failed: 'No final stage reported', cancelled: 'No final stage reported' };
      display('stage', data.stage ?? defaultStage[data.state] ?? 'Awaiting a stage report');
      display('position', String(data.queue_position ?? 'Unavailable'));
      display('elapsed', data.elapsed_seconds === null ? 'Unavailable' : `${data.elapsed_seconds} s`);
      display('failure', data.failure ?? '');
      const warnings = data.warnings.map(text => Object.assign(document.createElement('li'), { textContent: text }));
      jobCard.querySelector('[data-warnings]').replaceChildren(...warnings);
      jobCard.querySelector('[data-results]').hidden = data.state !== 'succeeded';
      finished = ['succeeded', 'failed', 'cancelled'].includes(data.state);
      interval = 5000;
    } catch {
      display('failure', 'Status is temporarily unavailable. This page will check again.');
      interval = Math.min(60000, interval * 2);
    }
    if (!finished) setTimeout(poll, interval);
  };
  setTimeout(poll, interval);
}
