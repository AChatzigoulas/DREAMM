'use strict';

const ensembleToggle = document.querySelector('[data-ensemble-toggle]');
if (ensembleToggle) {
  ensembleToggle.addEventListener('change', () => {
    document.querySelector('[data-classic-reference]').hidden = ensembleToggle.checked;
    document.querySelector('[data-classic-ensemble]').hidden = !ensembleToggle.checked;
  });
}

for (const input of document.querySelectorAll('[data-upload-limit]')) {
  input.addEventListener('change', () => input.setCustomValidity(
    input.files?.[0]?.size > Number(input.dataset.uploadLimit)
      ? 'Choose a structure file no larger than 100 MB (100,000,000 bytes).' : ''));
}

for (const input of document.querySelectorAll('input[name="structure_id"]')) {
  input.addEventListener('input', () => input.setCustomValidity(/[^\x00-\x7F]/.test(input.value)
    ? 'The PDB ID contains non-English characters. Please switch your keyboard to English and enter the PDB ID again.' : ''));
}

document.querySelector('[data-copy-job]')?.addEventListener('click', async () => {
  const field = document.querySelector('[data-job-id]');
  field.focus(); field.select();
  try {
    await navigator.clipboard.writeText(field.value);
    document.querySelector('[data-copy-status]').textContent = ' Copied';
  } catch {
    document.querySelector('[data-copy-status]').textContent = ' Press Ctrl+C or ⌘C to copy.';
  }
});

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
      jobCard.querySelector('[data-failure-support]').hidden = data.state !== 'failed';
      const warnings = data.warnings.map(text => Object.assign(document.createElement('li'), { textContent: text }));
      jobCard.querySelector('[data-warnings]').replaceChildren(...warnings);
      const results = jobCard.querySelector('[data-results]');
      const ready = data.state === 'succeeded' && data.results_ready === true;
      results.hidden = !ready;
      finished = ready || ['failed', 'cancelled'].includes(data.state);
      if (ready) {
        window.location.replace(results.href);
        return;
      }
      interval = 5000;
    } catch {
      display('failure', 'Status is temporarily unavailable. This page will check again.');
      interval = Math.min(60000, interval * 2);
    }
    if (!finished) setTimeout(poll, interval);
  };
  setTimeout(poll, interval);
}
