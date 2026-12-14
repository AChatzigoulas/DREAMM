<?php
$base = (($administrator ?? false) ? '/admin' : '') . '/jobs/' . $job['id'];
$terminal = in_array($job['state'], ['succeeded', 'failed', 'cancelled'], true);
$stage = $job['stage'] ?? match ($job['state']) {
    'queued' => 'Queued — awaiting worker status',
    'succeeded' => 'Results published',
    'failed', 'cancelled' => 'No final stage reported',
    default => 'Awaiting a stage report',
};
?>
<div class="page-head">
  <p class="eyebrow"><?= escape($job['mode']) ?> · <?= escape(MODES[$job['mode']][1]) ?></p>
  <h1>Job status · <?= escape(jobLabel($job)) ?></h1>
  <p class="muted"><?= ($administrator ?? false) ? 'Administrative access requires authentication. This view does not grant user-session access.' : 'You can close this page and return using your job link and recovery key.' ?></p>
  <p class="help">Download completed results within seven days, before they expire.</p>
</div>
<section class="card status-card" data-status="<?= $terminal ? '' : escape($base . '/status') ?>">
  <div class="status-title"><h2>Prediction progress</h2><span class="pill" data-state aria-live="polite"><?= escape(ucfirst($job['state'])) ?></span></div>
  <dl class="facts">
    <div><dt>Job ID</dt><dd><input class="mono job-id" aria-label="Job ID" value="<?= escape($job['id']) ?>" readonly data-job-id> <button class="secondary" type="button" data-copy-job>Copy</button><span data-copy-status role="status"></span></dd></div>
    <div><dt>Current stage</dt><dd data-stage><?= escape($stage) ?></dd></div>
    <div><dt>Elapsed time</dt><dd data-elapsed><?= $job['elapsed_seconds'] === null ? 'Unavailable' : escape($job['elapsed_seconds'] . ' s') ?></dd></div>
    <div><dt>Queue position</dt><dd data-position><?= escape($job['queue_position'] ?? 'Unavailable') ?></dd></div>
  </dl>
  <ul class="warnings" data-warnings><?php foreach ($job['warnings'] as $warning): ?><li><?= escape($warning) ?></li><?php endforeach; ?></ul>
  <p data-failure class="muted" role="status"><?= escape($job['failure'] ?? '') ?></p>
  <p data-failure-support <?= $job['state'] === 'failed' ? '' : 'hidden' ?>>If you believe this failure is unexpected, please contact <a href="mailto:achatzig@bioacademy.gr?subject=<?= escape(rawurlencode('DREAMM job ' . $job['id'])) ?>">achatzig@bioacademy.gr</a>, including the Job ID and, if necessary, the input structure, provided you are able to share it.</p>
  <p class="actions">
    <a class="primary" data-results href="<?= escape(appUrl($base . '/results')) ?>" <?= ($job['results_ready'] ?? false) ? '' : 'hidden' ?>>View results</a>
    <a class="secondary" href="<?= escape(appUrl($base)) ?>">Refresh status</a>
  </p>
  <?php if ($key !== null): ?><details class="key"><summary>Save your private recovery key</summary>
    <p>Anyone with this key can access the job. Keep it private.</p>
    <code><?= escape($key) ?></code>
  </details><?php endif; ?>
</section>
