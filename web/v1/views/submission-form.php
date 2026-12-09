<?php $prefix = $classic ? strtolower($mode) . '-' : ''; ?>
<form action="<?= escape(appUrl('/submit')) ?>" method="post" enctype="multipart/form-data" data-mode="<?= escape($mode) ?>">
  <input type="hidden" name="mode" value="<?= escape($mode) ?>">
  <input type="hidden" name="csrf" value="<?= escape(csrf()) ?>">
  <input type="hidden" name="nonce" value="<?= escape($nonce) ?>">
  <?php if (in_array($mode, ['M2', 'M4'], true)): ?>
    <label for="<?= $prefix ?>structure">PDB or mmCIF structure file</label>
    <input type="file" id="<?= $prefix ?>structure" name="structure" accept=".pdb,.cif,.mmcif,chemical/x-pdb,chemical/x-mmcif" data-upload-limit="<?= UPLOAD_LIMIT ?>" required aria-describedby="<?= $prefix ?>structure-help">
    <p class="help" id="<?= $prefix ?>structure-help">Up to 100 MB (100,000,000 bytes). <?= $mode === 'M2' ? 'Only the first model is classified.' : 'All supplied models are analyzed. Single-model structures are accepted.' ?> mmCIF syntax, coordinates and model identities are checked by the scientific parser before calculation.</p>
  <?php else: ?>
    <label for="<?= $prefix ?>structure-id">PDB ID</label>
    <input type="text" id="<?= $prefix ?>structure-id" name="structure_id" maxlength="4" placeholder="<?= escape(MODES[$mode][3]) ?>" required spellcheck="false" autocomplete="off"
      value="<?= escape(is_string($post['structure_id'] ?? null) ? $post['structure_id'] : '') ?>" aria-describedby="<?= $prefix ?>structure-id-help">
    <p class="help" id="<?= $prefix ?>structure-id-help"><?= $mode === 'M3' ? 'Choose a deposited structure, such as the 2KS4 NMR ensemble. All supplied models are analyzed.' : 'Enter a four-character PDB accession, such as 1RLW.' ?></p>
    <label for="<?= $prefix ?>chains">Author chain IDs <span class="optional">Optional</span></label>
    <input type="text" id="<?= $prefix ?>chains" name="chains" placeholder="A, D, E" maxlength="512" spellcheck="false"
      value="<?= escape(is_string($post['chains'] ?? null) ? $post['chains'] : '') ?>" aria-describedby="<?= $prefix ?>chains-help">
    <p class="help" id="<?= $prefix ?>chains-help">Separate chain IDs with commas or spaces. Leave blank to use all supported chains.</p>
  <?php endif; ?>
  <?php if ($mode === 'M5'): ?>
    <label for="<?= $prefix ?>n-additional">Additional conformations</label>
    <input type="number" id="<?= $prefix ?>n-additional" name="n_additional" min="1" max="50" step="1" required aria-describedby="<?= $prefix ?>generation-help"
      value="<?= escape(is_string($post['n_additional'] ?? null) ? $post['n_additional'] : '2') ?>">
    <p class="help" id="<?= $prefix ?>generation-help">Choose 1–50 additional conformations. The reference is included separately.</p>
    <details><summary>Generation and pocket settings</summary><p>ExProSE uses distance geometry with <code>-w 0.4</code>. Pocket prediction uses a versioned P2Rank 2.5.1 profile selected by the backend.</p></details>
  <?php endif; ?>
  <button class="primary" type="submit">Submit prediction <span aria-hidden="true">→</span></button>
</form>
<?php if ($preview): ?>
  <form class="example-form" action="<?= escape(appUrl('/example')) ?>" method="post" data-mode="<?= escape($mode) ?>">
    <input type="hidden" name="csrf" value="<?= escape(csrf()) ?>">
    <input type="hidden" name="nonce" value="<?= escape(bin2hex(random_bytes(16))) ?>">
    <input type="hidden" name="mode" value="<?= escape($mode) ?>">
    <?php if ($mode === 'M5'): ?>
      <label for="<?= $prefix ?>example-structure">Frozen example structure</label>
      <select id="<?= $prefix ?>example-structure" name="sample"><option>1RLW</option><option>3RUK</option><option>O95425-2</option></select>
    <?php endif; ?>
    <button class="secondary" type="submit">Explore frozen example</button>
  </form>
<?php endif; ?>
