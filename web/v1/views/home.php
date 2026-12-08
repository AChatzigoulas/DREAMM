<section class="hero" aria-labelledby="hero-title">
  <div class="hero-copy">
    <p class="eyebrow">Structure-based prediction</p>
    <h1 id="hero-title">Predict protein–<br>membrane interactions</h1>
    <p>Identify candidate membrane-binding residues in a reference structure, or explore interface pockets across an ensemble.</p>
    <a class="hero-link" href="#workflow">Choose a workflow <span aria-hidden="true">↓</span></a>
  </div>
  <figure class="hero-figure">
    <img src="/assets/trace.svg" width="500" height="330" alt="Projected alpha-carbon trace of 1RLW with example predicted residues marked">
    <figcaption><span class="legend-dot"></span> Example membrane calls <span>1RLW · chain A</span></figcaption>
  </figure>
</section>
<?php if ($preview): ?>
  <p class="preview-strip"><strong>Local preview</strong> · Submissions are stored locally. Use the frozen examples to explore completed results.</p>
<?php endif; ?>
<section id="workflow" class="section-head" aria-labelledby="workflow-title">
  <p class="eyebrow">Analysis workspace</p>
  <h2 id="workflow-title">Set up a prediction</h2>
</section>
<div class="workspace">
  <aside class="workflow-panel" aria-labelledby="workflow-list-title">
    <h3 id="workflow-list-title">1. Select workflow</h3>
    <div class="workflow-list">
    <?php foreach (MODES as $key => $item): ?>
      <a href="/?mode=<?= escape($key) ?>#workflow" <?= $key === $mode ? 'aria-current="true"' : '' ?>>
        <span class="mode-number"><?= escape($key) ?></span>
        <span><strong><?= escape($item[0]) ?></strong><small><?= escape($item[1]) ?></small></span>
      </a>
    <?php endforeach; ?>
    </div>
  </aside>
  <section class="card form-card" aria-labelledby="form-title">
    <div class="form-top"><span class="pill"><?= escape($mode) ?> · <?= escape(MODES[$mode][1]) ?></span><span class="muted">Step 2 of 2</span></div>
    <h3 id="form-title"><?= escape(MODES[$mode][0]) ?></h3>
    <p class="muted"><?= escape(MODES[$mode][2]) ?></p>
    <?php if ($error !== null): ?><p class="notice error" role="alert"><?= escape($error) ?></p><?php endif; ?>
    <form action="/submit" method="post" enctype="multipart/form-data">
      <input type="hidden" name="mode" value="<?= escape($mode) ?>">
      <input type="hidden" name="csrf" value="<?= escape(csrf()) ?>">
      <input type="hidden" name="nonce" value="<?= escape($nonce) ?>">
      <?php if (in_array($mode, ['M2', 'M4'], true)): ?>
        <label for="structure">PDB or mmCIF structure file</label>
        <input type="file" id="structure" name="structure" accept=".pdb,.cif,.mmcif,chemical/x-pdb,chemical/x-mmcif" data-upload-limit="<?= UPLOAD_LIMIT ?>" required aria-describedby="structure-help">
        <p class="help" id="structure-help">Up to 100 MB (100,000,000 bytes). <?= $mode === 'M2' ? 'Only the first model is classified.' : 'All supplied models are analyzed. Single-model structures are accepted.' ?> mmCIF syntax, coordinates and model identities are checked by the scientific parser before calculation.</p>
      <?php else: ?>
        <label for="structure-id">PDB ID</label>
        <input type="text" id="structure-id" name="structure_id" maxlength="4" placeholder="<?= escape(MODES[$mode][3]) ?>" required spellcheck="false" autocomplete="off"
          value="<?= escape(is_string($post['structure_id'] ?? null) ? $post['structure_id'] : '') ?>" aria-describedby="structure-id-help">
        <p class="help" id="structure-id-help"><?= $mode === 'M3' ? 'Choose a deposited NMR ensemble, such as 2KS4.' : 'Enter a four-character PDB accession, such as 1RLW.' ?></p>
        <label for="chains">Author chain IDs <span class="optional">Optional</span></label>
        <input type="text" id="chains" name="chains" placeholder="A, D, E" maxlength="512" spellcheck="false"
          value="<?= escape(is_string($post['chains'] ?? null) ? $post['chains'] : '') ?>" aria-describedby="chains-help">
        <p class="help" id="chains-help">Separate chain IDs with commas or spaces. Leave blank to use all supported chains.</p>
      <?php endif; ?>
      <?php if ($mode === 'M5'): ?>
        <label for="n-additional">Additional conformations</label>
        <input type="number" id="n-additional" name="n_additional" min="1" max="50" step="1" required aria-describedby="generation-help"
          value="<?= escape(is_string($post['n_additional'] ?? null) ? $post['n_additional'] : '2') ?>">
        <p class="help" id="generation-help">Choose 1–50 additional conformations. The reference is included separately.</p>
        <details><summary>Generation and pocket settings</summary><p>The validated ExProSE setting is <code>-w 0.4</code>. Pocket prediction uses a versioned P2Rank 2.5.1 profile selected by the backend.</p></details>
      <?php endif; ?>
      <button class="primary" type="submit">Submit prediction <span aria-hidden="true">→</span></button>
    </form>
    <?php if ($preview): ?>
      <form class="example-form" action="/example" method="post">
        <input type="hidden" name="csrf" value="<?= escape(csrf()) ?>">
        <input type="hidden" name="nonce" value="<?= escape(bin2hex(random_bytes(16))) ?>">
        <input type="hidden" name="mode" value="<?= escape($mode) ?>">
        <?php if ($mode === 'M5'): ?>
          <label for="example-structure">Frozen example structure</label>
          <select id="example-structure" name="sample"><option>1RLW</option><option>3RUK</option><option>O95425-2</option></select>
        <?php endif; ?>
        <button class="secondary" type="submit">Explore frozen example</button>
      </form>
    <?php endif; ?>
  </section>
</div>
<section class="science-note"><strong>How to read the results</strong><p>DREAMM produces computational predictions for research. Predicted residues and pockets require experimental follow-up.</p></section>
