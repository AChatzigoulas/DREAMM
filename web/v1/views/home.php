<?php if ($classic): require __DIR__ . '/classic-home.php'; return; endif; ?>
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
      <a href="<?= escape(appUrl('/?mode=' . $key . '#workflow')) ?>" <?= $key === $mode ? 'aria-current="true"' : '' ?>>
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
    <?php submissionForm($mode, $preview, $post, $nonce, false); ?>
  </section>
</div>
<section class="science-note"><strong>How to read the results</strong><p>DREAMM produces computational predictions for research. Predicted residues and pockets require experimental follow-up.</p></section>
