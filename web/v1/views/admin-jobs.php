<div class="page-head"><p class="eyebrow">Administration · restricted</p><h1>Jobs and usage</h1>
  <nav aria-label="Administration"><a href="/admin/jobs">Jobs and usage</a><a href="/admin/system">System health</a></nav>
</div>
<section class="card form-card">
  <form method="get" action="/admin/jobs" class="admin-filters">
    <label>Reporting period<select name="period">
      <?php foreach (['day'=>'Today','week'=>'This week (Monday onward)','month'=>'This month','year'=>'This year','all'=>'All available history','custom'=>'Custom dates'] as $value=>$label): ?>
        <option value="<?= $value ?>" <?= $query['period'] === $value ? 'selected' : '' ?>><?= escape($label) ?></option>
      <?php endforeach; ?>
    </select></label>
    <label>Start (custom)<input type="date" name="start" value="<?= escape($report['start'] === '1970-01-01' ? '' : $report['start']) ?>" max="<?= gmdate('Y-m-d') ?>"></label>
    <label>End (custom)<input type="date" name="end" value="<?= escape($report['end']) ?>" max="<?= gmdate('Y-m-d') ?>"></label>
    <label>History status<select name="state"><?php foreach ([''=>'All statuses','queued'=>'Queued','running'=>'Running','succeeded'=>'Succeeded','failed'=>'Failed','cancelled'=>'Cancelled'] as $value=>$label): ?><option value="<?= $value ?>" <?= $query['state'] === $value ? 'selected' : '' ?>><?= $label ?></option><?php endforeach; ?></select></label>
    <label>History order<select name="order"><option value="desc" <?= $query['order'] === 'desc' ? 'selected' : '' ?>>Newest first</option><option value="asc" <?= $query['order'] === 'asc' ? 'selected' : '' ?>>Oldest first</option></select></label>
    <button type="submit">Show report</button>
  </form>
  <p><?= escape($report['start']) ?> through <?= escape($report['end']) ?> · UTC. Status/order filters apply to retained history; totals cover all statuses in the date range.</p>
  <a class="button secondary" href="<?= escape(adminLink($query, ['csv'=>'1'])) ?>">Download aggregate CSV</a>
</section>
<section class="card"><h2>Usage</h2>
  <dl class="admin-summary">
    <div><dt>Submitted jobs</dt><dd><?= (int) $report['total'] ?></dd></div>
    <?php foreach ($report['counts'] as $state=>$n): ?><div><dt><?= escape(ucfirst($state)) ?></dt><dd><?= (int) $n ?></dd></div><?php endforeach; ?>
    <div><dt>Success rate</dt><dd><?= $report['success_rate'] === null ? 'Unavailable' : number_format($report['success_rate'] * 100, 1) . '%' ?></dd></div>
    <div><dt>Mean execution</dt><dd><?= adminSeconds($report['execution']['mean']) ?></dd></div>
    <div><dt>Median execution</dt><dd><?= adminSeconds($report['execution']['median']) ?></dd></div>
    <div><dt>Average queue wait</dt><dd><?= adminSeconds($report['waiting']['mean']) ?></dd></div>
    <div><dt>Median queue wait</dt><dd><?= adminSeconds($report['waiting']['median']) ?></dd></div>
  </dl>
  <p class="help">One job per user submission, independent of internal attempts or idempotent retries. Success rate = succeeded / (succeeded + failed). Execution is the sum of recorded attempt intervals, excluding inactive recovery gaps. Queue wait ends at the initial start. Unknown historical timings are unavailable and excluded from averages/medians; execution averages use finished jobs only. Running and queued counts are for submissions in this date range.</p>
  <p class="notice">IP-based unique-submitter analytics are disabled pending institutional approval. No unique-person or all-time unique-user estimate is available. These reports use no analytics cookies, tracking scripts or external services.</p>
</section>
<section class="card"><h2>Breakdown</h2><div class="admin-columns">
  <?php foreach (['modes'=>'Analysis modes','formats'=>'Input formats','submission_types'=>'Submission types','failures'=>'Failure categories'] as $key=>$label): ?>
  <div><h3><?= $label ?></h3><div class="table-scroll"><table><thead><tr><th>Category</th><th>Jobs</th></tr></thead><tbody>
    <?php foreach ($report[$key] as $name=>$n): ?><tr><td><?= escape($name) ?></td><td><?= (int) $n ?></td></tr><?php endforeach; ?>
    <?php if (!$report[$key]): ?><tr><td colspan="2">No records</td></tr><?php endif; ?>
  </tbody></table></div></div><?php endforeach; ?>
</div></section>
<section class="card"><h2>Submission trends</h2>
  <?php adminChart($report['daily'], 'Daily submissions · latest 90 non-empty days in the selected range'); ?>
  <?php adminChart($report['monthly'], 'Monthly submissions · latest 60 non-empty months in the selected range'); ?>
</section>
<section class="card"><h2>Retained job history</h2><p>Detailed jobs, structures, filenames and scientific logs are retained for seven days after completion. This administration view does not grant result-session access or expose recovery keys.</p>
  <div class="table-scroll"><table><thead><tr><th>Job ID</th><th>Submitted (UTC)</th><th>Input</th><th>Mode</th><th>Status</th><th>Queue wait</th><th>Execution</th><th>Attempts</th><th>Failure diagnostic</th></tr></thead><tbody>
  <?php foreach ($report['history'] as $job): ?><tr>
    <td><a href="/admin/jobs/<?= escape($job['id']) ?><?= $job['state'] === 'succeeded' ? '/results' : '' ?>" target="_blank" rel="noopener noreferrer" title="Open Classic <?= $job['state'] === 'succeeded' ? 'results' : 'status' ?> in a new tab"><code><?= escape($job['id']) ?></code></a></td><td><?= escape(adminTime($job['created'])) ?></td><td><?= escape($job['label']) ?></td>
    <td><?= escape($job['mode']) ?></td><td><?= escape($job['state']) ?></td><td><?= adminSeconds($job['queue_seconds']) ?></td><td><?= adminSeconds($job['execution_seconds']) ?><?= $job['state'] === 'running' ? ' (so far)' : '' ?><?php if ($job['execution_seconds'] === null && $job['known_execution_seconds'] > 0): ?> · <?= adminSeconds($job['known_execution_seconds']) ?> recorded<?php endif; ?></td><td><?= (int) $job['attempts'] ?><?= $job['attempts_complete'] ? '' : '+' ?></td><td class="admin-diagnostic"><?= escape($job['failure'] ?? '—') ?></td>
  </tr><?php endforeach; ?>
  <?php if (!$report['history']): ?><tr><td colspan="9">No retained jobs match these filters.</td></tr><?php endif; ?>
  </tbody></table></div>
  <p>Page <?= (int) $report['page'] ?> · <?= (int) $report['history_total'] ?> retained jobs.
    <?php if ($report['page'] > 1): ?><a href="<?= escape(adminLink($query, ['page'=>$report['page']-1])) ?>">Previous</a><?php endif; ?>
    <?php if ($report['page'] * 50 < $report['history_total']): ?><a href="<?= escape(adminLink($query, ['page'=>$report['page']+1])) ?>">Next</a><?php endif; ?>
  </p>
</section>
<section class="card"><h2>Coverage and retention</h2>
  <p>Aggregate recording started <?= escape(adminTime($report['coverage']['reporting_started'] ?? null)) ?>. Existing retained records are included; the oldest available submission was <?= escape(adminTime($report['coverage']['oldest_retained_submission'] ?? null)) ?>. Earlier deleted records and historical unique-user counts cannot be reconstructed, so historical coverage is incomplete.</p>
  <p>After detailed job expiry, only anonymous date/mode/format/status/error-category counts and second-resolution duration histograms remain. No job IDs, filenames, structures, capabilities, recovery keys, IP addresses or raw logs enter the long-term statistics. Anonymous aggregate statistics are retained long-term.</p>
</section>
