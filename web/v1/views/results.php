<?php
$base = '/jobs/' . $job['id'];
$summary = $files->summary();
$groups = ['membrane' => 'Membrane residue predictions', 'pockets' => 'Interface pockets by frame',
    'sites' => 'Ranked interface sites and clusters', 'essa' => 'ESSA metrics', 'conservation' => 'Conservation'];
$outcomes = ['scientific_positive' => 'Predictions published', 'scientific_empty' => 'No candidates found',
    'not_requested' => 'Not requested', 'unavailable' => 'Unavailable'];
$structures = array_filter($files->items(), static fn (array $item): bool => ($item['role'] ?? '') === 'structure'
    && str_ends_with(strtolower($item['name'] ?? ''), '.pdb'));
?>
<div class="page-head">
  <p class="eyebrow"><?= escape($job['mode']) ?> · <?= escape(MODES[$job['mode']][1]) ?></p>
  <h1>Scientific results<?= $job['structure_id'] === null ? '' : ' · ' . escape($job['structure_id']) ?></h1>
  <p class="muted"><?= escape($summary['description'] ?? 'Completed computational analysis.') ?></p>
  <a href="<?= escape($base) ?>">Back to job status</a>
</div>
<?php if ($preview): ?><p class="preview-strip"><strong>Frozen example</strong> · These outputs come from retained scientific evidence.</p><?php endif; ?>
<?php if (is_string($summary['quality'] ?? null)): ?>
<p class="notice" data-quality><strong>Structural confidence</strong> · <?= escape($summary['quality']) ?></p>
<?php endif; ?>
<div class="result-grid">
  <section class="card viewer-panel" aria-labelledby="viewer-title">
    <h2 id="viewer-title" tabindex="-1">Structure and frames</h2>
    <?php if ($structures && $molecularViewer): ?>
    <div data-molecular data-base="<?= escape($base) ?>">
      <div class="viewer-tools">
      <div>
      <label for="frame">Model or frame</label>
      <select id="frame" data-frame><?php foreach ($structures as $key => $item): ?>
        <option value="<?= escape($key) ?>"><?= escape($item['label'] ?? $item['name']) ?></option>
      <?php endforeach; ?></select>
      </div>
      <div data-pocket-control hidden>
        <label for="pocket">P2Rank pocket in this frame</label>
        <select id="pocket" data-pocket></select>
      </div>
      </div>
      <iframe class="molecular-screen" data-webgl sandbox="allow-scripts" title="Interactive 3D molecular structure"></iframe>
      <div class="structure-screen" data-fallback hidden><svg viewBox="0 0 540 300" role="img" aria-label="Projected alpha-carbon trace"></svg></div>
      <div class="viewer-legend"><span class="key-reference">Reference membrane residues</span><span class="key-pocket">Pocket atoms</span><span class="key-interface">Associated residues</span></div>
      <p class="help" data-view-message role="status">Loading the structure. Downloads and prediction tables remain available below.</p>
      <div class="actions viewer-actions">
        <button class="secondary" type="button" data-representation aria-pressed="false">Show atomic detail</button>
        <button class="secondary" type="button" data-clear-site hidden>Clear selected site</button>
        <a data-frame-download href="<?= escape($base . '/files/' . array_key_first($structures)) ?>">Download this frame</a>
      </div>
      <p class="help" data-pocket-detail aria-live="polite"></p>
    </div>
    <?php else: ?><p class="muted">No verified viewer map is attached. Structural files and any published visualization assets are listed in the exports.</p><?php endif; ?>
  </section>
  <section class="card result-summary" aria-labelledby="summary-title">
    <h2 id="summary-title">Analysis summary</h2>
    <dl class="facts"><?php foreach (['reference_outcome' => 'Reference outcome', 'ensemble_outcome' => 'Ensemble outcome',
            'frames' => 'Analysis frames', 'method' => 'Scientific profile'] as $key => $label): ?>
      <?php if (is_scalar($summary[$key] ?? null)): ?>
        <div><dt><?= escape($label) ?></dt><dd><?= escape($outcomes[(string) $summary[$key]] ?? $summary[$key]) ?></dd></div>
      <?php endif; ?>
    <?php endforeach; ?></dl>
    <?php foreach ($summary['warnings'] ?? [] as $warning): ?><p class="notice"><?= escape($warning) ?></p><?php endforeach; ?>
    <p class="help">Computational predictions only.<?= $job['mode'] === 'M1' || $job['mode'] === 'M2'
        ? ' Predicted residues require experimental follow-up.'
        : ' P2Rank probabilities are model scores and do not establish experimental binding.' ?></p>
    <?php if ($molecularViewer): ?>
    <div class="ranked-shortlist" data-ranked-sites hidden>
      <h3>Explore ranked sites</h3>
      <p class="help">Select a ranked site to open a frame where it occurs. Changing frames keeps the site selected.</p>
      <ol data-site-list></ol>
    </div>
    <?php endif; ?>
  </section>
</div>
<?php foreach ($files->items() as $key => $item): ?>
  <?php if (!isset($groups[$item['role'] ?? ''])) continue; $table = $files->table($key); if (!$table) continue; ?>
  <section class="card data-card">
    <h2><?= escape($item['label'] ?? $groups[$item['role']]) ?></h2>
    <div class="table-scroll" tabindex="0" role="region" aria-label="<?= escape($groups[$item['role']]) ?>">
      <table><caption class="sr-only"><?= escape($groups[$item['role']]) ?></caption><thead><tr>
        <?php foreach ($table['head'] as $cell): ?><th scope="col"><?= escape($cell) ?></th><?php endforeach; ?>
        <?php if ($molecularViewer && $item['role'] === 'pockets'): ?><th scope="col">Structure</th><?php endif; ?>
      </tr></thead><tbody>
        <?php foreach ($table['rows'] as $row): ?>
          <tr><?php foreach ($row as $column => $cell): ?>
            <td><?php if ($molecularViewer && $item['role'] === 'sites' && $column === 0
                    && preg_match('/^Binding site (\d+)$/D', $cell, $rank)): ?>
              <button class="text-button" type="button" data-select-site="<?= escape('site-' . $rank[1]) ?>"><?= escape($cell) ?></button>
            <?php else: ?><?= escape($cell) ?><?php endif; ?></td>
          <?php endforeach; ?>
          <?php if ($molecularViewer && $item['role'] === 'pockets'):
              $record = array_combine($table['head'], $row);
          ?><td><button class="text-button" type="button" data-select-pocket="<?= escape($record['site_rank'] ?? '') ?>"
                   data-pocket-frame="<?= escape($record['conformation'] ?? '') ?>">Show pocket</button></td><?php endif; ?>
          </tr>
        <?php endforeach; ?>
      </tbody></table>
    </div>
    <?php if (!$table['rows']): ?><p class="muted">No rows were published for this table. See the reported scientific outcome above.</p><?php endif; ?>
    <?php if ($table['truncated']): ?><p class="help">Preview limited to 150 rows. Download the full table below.</p><?php endif; ?>
  </section>
<?php endforeach; ?>
<section class="card data-card" aria-labelledby="exports">
  <h2 id="exports">Download exports</h2>
  <ul class="export-list"><?php foreach ($files->items() as $key => $item):
      if (preg_match('/^(?:frame|predictions|residues|essa-raw)-\d{2}$/D', $key)) continue; ?>
    <li><a href="<?= escape($base . '/files/' . $key) ?>"><?= escape($item['label'] ?? $item['name']) ?></a>
      <span><?= escape($item['name']) ?></span></li>
  <?php endforeach; ?></ul>
  <details><summary>Frame files and raw prediction tables</summary><ul class="export-list">
    <?php foreach ($files->items() as $key => $item):
        if (!preg_match('/^(?:frame|predictions|residues|essa-raw)-\d{2}$/D', $key)) continue; ?>
        <li><a href="<?= escape($base . '/files/' . $key) ?>"><?= escape($item['label'] ?? $item['name']) ?></a>
          <span><?= escape($item['name']) ?></span></li>
    <?php endforeach; ?>
  </ul></details>
</section>
