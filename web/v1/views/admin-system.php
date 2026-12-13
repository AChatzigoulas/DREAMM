<div class="page-head"><p class="eyebrow">Administration · restricted · read-only</p><h1>System health</h1>
  <nav aria-label="Administration"><a href="/admin/jobs">Jobs and usage</a><a href="/admin/system">System health</a></nav>
</div>
<p>System snapshot: <?= escape(adminTime($system['checked_at'] ?? null)) ?>, refreshed every 15 minutes by the existing coordinator. Package snapshot: <?= escape(adminTime($system['package_snapshot_at'] ?? null)) ?>, refreshed after the existing automatic update-download service using cached metadata. RAM, swap and disk values are current. No package refresh, installation, service action or reboot can be requested from this page.</p>
<?php if (!isset($system['checked_at'])): ?><p class="notice">The first maintenance snapshot is being collected. Reload shortly.</p><?php endif; ?>
<section class="card"><h2>Software</h2><dl class="admin-summary">
  <?php foreach (($system['versions'] ?? []) as $name=>$value): ?><div><dt><?= escape($name) ?></dt><dd><?= escape($value) ?></dd></div><?php endforeach; ?>
</dl></section>
<section class="card"><h2>Maintenance</h2><dl class="admin-summary">
  <div><dt>Pending RPM package updates</dt><dd><?= escape($system['pending_packages'] ?? 'Unavailable') ?></dd></div>
  <div><dt>Last successful cached update check</dt><dd><?= escape(adminTime($system['last_update_check'] ?? null)) ?></dd></div>
  <div><dt>Last successful metadata refresh</dt><dd><?= escape(adminTime($system['last_metadata_check'] ?? null)) ?></dd></div>
  <div><dt>Last successful package transaction</dt><dd><?= escape($system['last_package_update'] ?? 'Unavailable') ?></dd></div>
  <div><dt>Reboot required</dt><dd><?= !isset($system['reboot_required']) ? 'Unavailable (check from administrative shell)' : ($system['reboot_required'] ? 'Yes' : 'No') ?></dd></div>
  <div><dt>SELinux</dt><dd><?= escape($system['SELinux'] ?? 'Unavailable') ?></dd></div>
</dl>
<h3>Pending security advisories by severity</h3>
<?php if (!isset($system['security_advisories'])): ?><p>Unavailable from cached metadata.</p><?php elseif (!$system['security_advisories']): ?><p>None in the cached metadata.</p><?php else: ?><ul><?php foreach ($system['security_advisories'] as $severity=>$count): ?><li><?= escape($severity) ?>: <?= (int) $count ?></li><?php endforeach; ?></ul><?php endif; ?>
<p class="help">These are cached results, not a fresh repository check. Security counts are distinct applicable advisories; pending RPM updates count distinct packages. The existing automatic-update timer downloads updates only; installation and any reboot remain administrative operations.</p>
</section>
<section class="card"><h2>Services and timers</h2><div class="table-scroll"><table><thead><tr><th>Unit</th><th>State</th><th>Enabled</th><th>Last trigger / exit</th><th>Next trigger</th><th>Last result</th></tr></thead><tbody>
<?php foreach (($system['services'] ?? []) as $name=>$row): ?><tr><td><?= escape($name) ?></td><td><?= escape($row['ActiveState'] ?? 'Unavailable') ?></td><td><?= escape($row['UnitFileState'] ?? 'Unavailable') ?></td><td><?= escape(($row['LastTriggerUSec'] ?? '') ?: ($row['ExecMainExitTimestamp'] ?? '—')) ?></td><td><?= escape(($row['NextElapseUSecRealtime'] ?? '') ?: '—') ?></td><td><?= escape(($row['Result'] ?? '') ?: '—') ?></td></tr><?php endforeach; ?>
</tbody></table></div></section>
<?php $mem=$system['memory'] ?? []; ?>
<section class="card"><h2>Memory and storage</h2><dl class="admin-summary">
  <div><dt>RAM used / total</dt><dd><?= isset($mem['MemTotal'],$mem['MemAvailable']) ? adminBytes($mem['MemTotal']-$mem['MemAvailable']) . ' / ' . adminBytes($mem['MemTotal']) : 'Unavailable' ?></dd></div>
  <div><dt>Available RAM</dt><dd><?= adminBytes($mem['MemAvailable'] ?? null) ?></dd></div>
  <div><dt>Swap used / total</dt><dd><?= isset($mem['SwapTotal'],$mem['SwapFree']) ? adminBytes($mem['SwapTotal']-$mem['SwapFree']) . ' / ' . adminBytes($mem['SwapTotal']) : 'Unavailable' ?></dd></div>
  <?php foreach (($system['disks'] ?? []) as $path=>$disk): ?><div><dt><?= escape($path) ?> used / total (free)<?= !$disk['mounted'] ? ' · not mounted separately' : '' ?></dt><dd><?= adminBytes($disk['used']) ?> / <?= adminBytes($disk['total']) ?> (<?= adminBytes($disk['free']) ?> free)</dd></div><?php endforeach; ?>
</dl><p class="help">Disk free space includes filesystem reservations; scientific admission continues to use its existing writable-capacity and host-reserve checks.</p></section>
<section class="card"><h2>HTTPS certificates</h2><div class="table-scroll"><table><thead><tr><th>Host</th><th>Expires (GMT)</th></tr></thead><tbody>
<?php foreach (($system['certificates'] ?? []) as $host=>$expiry): ?><tr><td><?= escape($host) ?></td><td><?= escape($expiry) ?></td></tr><?php endforeach; ?>
</tbody></table></div><p>Renewal timer state is shown above. No private keys or certificate management controls are exposed.</p></section>
