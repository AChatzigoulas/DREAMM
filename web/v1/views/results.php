<?php
$base = (($administrator ?? false) ? '/admin' : '') . '/jobs/' . $job['id'];
$summary = $files->summary();
$ensemble = !in_array($job['mode'], ['M1', 'M2'], true);
$groups = ['membrane' => 'Predicted membrane-penetrating residues', 'pockets' => 'Membrane-interface pockets',
    'sites' => 'Ranked interface sites', 'essa' => 'ESSA', 'conservation' => 'Conservation'];
$structures = array_filter($files->items(), static fn (array $item): bool => ($item['role'] ?? '') === 'structure'
    && str_ends_with(strtolower($item['name'] ?? ''), '.pdb'));
$referenceKey = null; $referenceTable = null; $siteCount = null;
foreach ($files->items() as $key => $item) {
    if (($item['role'] ?? '') === 'membrane' && $referenceKey === null) {
        $referenceKey = $key; $referenceTable = $files->table($key, 10000);
    }
    if (($item['role'] ?? '') === 'sites') {
        $siteTable = $files->table($key);
        if ($siteTable) $siteCount = $siteTable['total_rows'];
    }
}
?>
<div class="page-head">
  <h1><?= $ensemble ? 'Membrane-interface pockets' : 'Membrane-penetrating residues' ?> — <?= escape(jobLabel($job)) ?></h1>
  <?php if ($referenceTable): ?><p class="result-count"><strong><?= escape($referenceTable['total_rows']) ?></strong> predicted membrane-penetrating <?= $referenceTable['total_rows'] === 1 ? 'residue' : 'residues' ?></p><?php endif; ?>
  <?php if ($ensemble): ?><p class="muted"><?= count($structures) ?> analyzed <?= count($structures) === 1 ? 'conformation' : 'conformations' ?><?= $siteCount === null ? '' : ' · ' . escape($siteCount) . ' predicted interface ' . ($siteCount === 1 ? 'site' : 'sites') ?>. Membrane residues are predicted on the reference structure.</p><?php endif; ?>
  <p><a href="<?= escape(appUrl($base)) ?>">Back to job status</a> · <a href="<?= escape(appUrl('/')) ?>">New analysis</a></p>
</div>
<?php if ($preview): ?><p class="preview-strip"><strong>Frozen example</strong> · These outputs come from retained scientific evidence.</p><?php endif; ?>
<?php if (is_string($summary['quality'] ?? null)): ?><p class="notice" data-quality><strong>Structural confidence</strong> · <?= escape($summary['quality']) ?></p><?php endif; ?>
<?php foreach ($summary['warnings'] ?? [] as $warning): ?><p class="notice"><?= escape($warning) ?></p><?php endforeach; ?>
<?php if (($summary['ensemble_outcome'] ?? '') === 'scientific_empty'): ?><p class="notice">No candidates found: no interface sites were reported for this ensemble.</p><?php endif; ?>
<div class="result-workspace">
  <section class="card viewer-panel" aria-labelledby="viewer-title">
    <h2 id="viewer-title" tabindex="-1">Protein structure</h2>
    <?php if ($structures && $molecularViewer): ?>
    <div data-molecular data-base="<?= escape($base) ?>">
      <div class="viewer-tools" <?= !$ensemble ? 'hidden' : '' ?>>
        <div data-frame-control <?= count($structures) === 1 ? 'hidden' : '' ?>><label for="frame">Conformation</label><select id="frame" data-frame><?php foreach ($structures as $key => $item): ?>
          <option value="<?= escape($key) ?>"><?= escape($item['label'] ?? $item['name']) ?></option>
        <?php endforeach; ?></select></div>
        <div data-pocket-control hidden><label for="pocket">P2Rank pocket</label><select id="pocket" data-pocket></select></div>
      </div>
      <iframe class="molecular-screen" data-webgl sandbox="allow-scripts" title="Interactive 3D molecular structure"></iframe>
      <div class="structure-screen" data-fallback hidden><svg viewBox="0 0 540 300" role="img" aria-label="Two-dimensional alpha-carbon fallback"></svg></div>
      <div class="viewer-legend"><span class="key-reference">Predicted membrane-penetrating residues</span><?php if ($ensemble): ?><span class="key-pocket">Pocket atoms</span><span class="key-interface">Associated residues</span><?php endif; ?></div>
      <p class="help" data-view-message role="status">Loading the interactive 3D structure…</p>
      <div class="actions viewer-actions">
        <button class="secondary" type="button" data-reset-view>Reset view</button>
        <button class="secondary" type="button" data-representation aria-pressed="false">Show atomic detail</button>
        <label class="surface-control"><input type="checkbox" data-surface> Molecular surface</label>
        <button class="secondary" type="button" data-clear-residue hidden>Clear residue selection</button>
        <button class="secondary" type="button" data-clear-site hidden>Clear selected site</button>
        <button class="secondary" type="button" data-retry-view hidden>Retry 3D viewer</button>
        <a data-frame-download href="<?= escape(appUrl($base . '/files/' . array_key_first($structures))) ?>">Download structure</a>
      </div>
      <p class="help">Drag to rotate, use the mouse wheel to zoom, and right-drag to pan. Hover or click the structure to identify residues.</p>
      <p class="help" data-pocket-detail aria-live="polite"></p>
      <p class="help" data-residue-detail aria-live="polite"></p>
    </div>
    <?php else: ?><p class="muted">A verified 3D mapping is unavailable. Structure downloads and published scientific tables remain accessible.</p><?php endif; ?>
  </section>
  <?php if ($referenceKey !== null): $key = $referenceKey; $item = $files->items()[$key]; $table = $referenceTable; ?>
  <section class="card data-card residue-card" data-membrane-table>
    <h2>Predicted residues</h2><p class="help">Use checkboxes to choose highlighted residues. Select a residue number to identify and focus it in the structure.</p>
    <div class="actions" data-predicted-controls hidden><button class="secondary" type="button" data-select-predicted>Select All</button><button class="secondary" type="button" data-deselect-predicted>Deselect All</button></div>
    <?php require __DIR__ . '/result-table.php'; ?>
    <p class="help">Terminal/gap flags mark residues near a chain end or missing segment and warrant additional caution.</p>
  </section>
  <?php endif; ?>
</div>
<section class="card data-card ranked-shortlist" data-ranked-sites hidden>
  <h2>Predicted interface sites</h2><p class="help">Select a site to view an occurrence and its associated residues. Conformation counts are not thermodynamic occupancy.</p><ol data-site-list></ol>
</section>
<?php foreach ($files->items() as $key => $item): ?>
  <?php if ($key === $referenceKey || !isset($groups[$item['role'] ?? ''])) continue; $table = $files->table($key); if (!$table) continue; ?>
  <section class="card data-card"><h2><?= escape($groups[$item['role']]) ?></h2><?php require __DIR__ . '/result-table.php'; ?></section>
<?php endforeach; ?>
<p class="science-note">Computational predictions require experimental validation.</p>
<section class="card data-card" aria-labelledby="exports">
  <h2 id="exports">Downloads</h2>
  <p class="help">Download your results within seven days, before they expire.</p>
  <ul class="export-list"><li><a href="<?= escape(appUrl($base . '/analysis')) ?>">Analysis documentation</a><span>Method, profile and interpretation</span></li>
  <?php foreach ($files->items() as $key => $item): if ($key === 'analysis' || preg_match('/^(?:frame|predictions|residues|essa-raw)-\d{2}$/D', $key)) continue; ?>
    <li><a href="<?= escape(appUrl($base . '/files/' . $key)) ?>"><?= escape($item['label'] ?? $item['name']) ?></a><span><?= escape($item['name']) ?></span></li>
  <?php endforeach; ?></ul>
  <details><summary>Conformation files and raw prediction tables</summary><ul class="export-list">
    <?php foreach ($files->items() as $key => $item): if (!preg_match('/^(?:frame|predictions|residues|essa-raw)-\d{2}$/D', $key)) continue; ?>
      <li><a href="<?= escape(appUrl($base . '/files/' . $key)) ?>"><?= escape($item['label'] ?? $item['name']) ?></a><span><?= escape($item['name']) ?></span></li>
    <?php endforeach; ?>
  </ul></details>
</section>
