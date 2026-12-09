<?php if ($table): ?>
<div class="table-scroll" tabindex="0" role="region" aria-label="<?= escape($item['label'] ?? $groups[$item['role']]) ?>">
  <table><caption class="sr-only"><?= escape($item['label'] ?? $groups[$item['role']]) ?></caption><thead><tr>
    <?php foreach ($table['head'] as $cell): ?><th scope="col" data-column="<?= escape($cell) ?>"><?= escape(['chain' => 'Chain', 'resnum' => 'Residue', 'broken_chain' => 'Terminal/gap flag'][$cell] ?? $cell) ?></th><?php endforeach; ?>
    <?php if ($molecularViewer && $item['role'] === 'pockets'): ?><th scope="col">Structure</th><?php endif; ?>
  </tr></thead><tbody>
  <?php foreach ($table['rows'] as $row): ?>
    <tr><?php foreach ($row as $column => $cell): ?><td><?php if ($molecularViewer && $item['role'] === 'sites' && $column === 0 && preg_match('/^Binding site (\d+)$/D', $cell, $rank)): ?>
      <button class="text-button" type="button" data-select-site="<?= escape('site-' . $rank[1]) ?>"><?= escape($cell) ?></button>
    <?php else: ?><?= escape($cell) ?><?php endif; ?></td><?php endforeach; ?>
    <?php if ($molecularViewer && $item['role'] === 'pockets'): $record = array_combine($table['head'], $row); ?>
      <td><button class="text-button" type="button" data-select-pocket="<?= escape($record['site_rank'] ?? '') ?>" data-pocket-frame="<?= escape($record['conformation'] ?? '') ?>">Show pocket</button></td>
    <?php endif; ?></tr>
  <?php endforeach; ?></tbody></table>
</div>
<?php if (!$table['rows']): ?><p class="muted">No rows were published for this table.</p><?php endif; ?>
<?php if ($table['truncated']): ?><p class="help">Preview limited to 150 rows. Download the full table below.</p><?php endif; ?>
<?php endif; ?>
