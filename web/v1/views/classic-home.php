<section class="classic-intro" aria-labelledby="classic-welcome">
  <h1 id="classic-welcome">Welcome to DREAMM</h1>
  <p>Predict membrane-penetrating residues of peripheral membrane proteins using ensemble machine learning. Optionally, identify putative binding pockets near the predicted interface across protein conformations.</p>
  <div class="actions classic-resources">
    <a class="primary" href="/manual.pdf">Manual</a>
    <a class="primary" href="/DREAMM_subbed.mp4">Video example</a>
    <a class="primary" href="/download_datasets.php">Download datasets</a>
  </div>
</section>
<?php if ($preview): ?><p class="preview-strip"><strong>Local preview</strong> · Normal submissions stay queued. Frozen examples display retained scientific results.</p><?php endif; ?>
<section class="classic-submission" id="workflow" aria-labelledby="classic-workflow-title">
  <h2 id="classic-workflow-title">Set up a prediction</h2>
  <label class="classic-checkbox" for="ensemble-analysis">
    <input type="checkbox" id="ensemble-analysis" data-ensemble-toggle aria-controls="classic-reference classic-ensemble" <?= in_array($mode, ['M3', 'M4', 'M5'], true) ? 'checked' : '' ?>>
    Search for binding pockets near the predicted membrane-penetrating residues in protein ensembles
  </label>
  <p class="help">Membrane residues are predicted once on the reference. Pocket prediction is performed for each analyzed conformation.</p>
  <noscript><p><a href="/?mode=M1#workflow">Residue prediction</a> · <a href="/?mode=M3#workflow">Ensemble pocket analysis</a></p></noscript>
  <?php foreach ([['M1', 'M2'], ['M3', 'M4', 'M5']] as $groupIndex => $group): ?>
  <div id="<?= $groupIndex === 0 ? 'classic-reference' : 'classic-ensemble' ?>" <?= $groupIndex === 0 ? 'data-classic-reference' : 'data-classic-ensemble' ?>
       <?= in_array($mode, $group, true) ? '' : 'hidden' ?>>
    <?php foreach ($group as $index => $formMode): ?>
      <?php if ($index): ?><p class="classic-or">OR</p><?php endif; ?>
      <section class="classic-workflow" aria-labelledby="heading-<?= escape($formMode) ?>">
        <h3 id="heading-<?= escape($formMode) ?>"><?= escape(MODES[$formMode][0]) ?> <span class="mode-number"><?= escape($formMode) ?></span></h3>
        <p class="muted"><?= escape(MODES[$formMode][2]) ?></p>
        <?php if ($formMode === $mode && $error !== null): ?><p class="notice error" role="alert"><?= escape($error) ?></p><?php endif; ?>
        <?php submissionForm($formMode, $preview, $formMode === $mode ? $post : [],
            $formMode === $mode ? $nonce : bin2hex(random_bytes(16)), true); ?>
      </section>
    <?php endforeach; ?>
  </div>
  <?php endforeach; ?>
</section>
<section class="science-note"><strong>Scientific interpretation</strong><p>Results are computational predictions, not experimentally established binding. Consider the biological relevance and structural confidence of the reference; low-confidence regions can affect interpretation.</p></section>
<div class="actions classic-resources"><a class="secondary" href="/PMP_modulators.pdf" target="_blank" rel="noopener">Compound database references</a><a href="/resources">All resources</a></div>
