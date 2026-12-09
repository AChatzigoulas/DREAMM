<?php
$otherPresentation = $classic ? 'modern' : 'classic';
$switchQuery = ['ui' => $otherPresentation];
if ($view === 'home') $switchQuery['mode'] = $mode;
$switchPath = in_array($view, ['home', 'error'], true) ? '/' : '';
?>
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= escape($title) ?> · DREAMM</title>
  <link rel="stylesheet" href="/assets/style.css">
  <?php if ($classic): ?><link rel="stylesheet" href="/assets/classic.css"><?php endif; ?>
  <script src="/assets/app.js" defer></script>
  <?php if ($molecularViewer ?? false): ?>
  <script src="/assets/viewer.js" defer></script>
  <?php endif; ?>
</head>
<body class="presentation-<?= $classic ? 'classic' : 'modern' ?>" data-presentation="<?= $classic ? 'classic' : 'modern' ?>">
<a class="skip" href="#main">Skip to content</a>
<?php if ($classic): ?>
<header class="classic-header">
  <div class="shell">
    <div class="classic-title"><a href="/">DREAMM</a></div>
    <p class="classic-subtitle">A web-based server for predicting protein–membrane interfaces using ensemble machine learning</p>
    <nav aria-label="Main navigation"><a href="/">Predict</a><a href="/recover">Recover job</a><a href="/resources">Resources</a>
      <?php if (modernPresentationAllowed()): ?><a data-presentation-switch href="<?= escape($switchPath . '?' . http_build_query($switchQuery)) ?>">Modern · development</a><?php endif; ?></nav>
  </div>
</header>
<?php else: ?>
<header class="site-header">
  <div class="shell header-inner">
    <a class="brand" href="/"><span class="brand-mark" aria-hidden="true">◇</span><span>DREAMM<small>Membrane interaction prediction</small></span></a>
    <nav aria-label="Main navigation"><a href="/">Predict</a><a href="/recover">Recover job</a><a href="/resources">Resources</a>
      <a data-presentation-switch href="<?= escape($switchPath . '?' . http_build_query($switchQuery)) ?>">Classic</a></nav>
  </div>
</header>
<?php endif; ?>
<main id="main" class="shell">
  <?php require __DIR__ . '/' . $view . '.php'; ?>
</main>
<?php if ($classic): ?>
<footer class="classic-footer">
  <div class="shell">
    <p class="citations">For membrane-residue prediction, cite <a href="https://doi.org/10.1093/bib/bbab518" rel="noopener">Chatzigoulas A., Cournia Z. (2022). Predicting protein–membrane interfaces of peripheral membrane proteins using ensemble machine learning. <em>Briefings in Bioinformatics</em>, 23(2), bbab518.</a>
      For the complete interface-pocket workflow, also cite <a href="https://doi.org/10.1093/bioinformatics/btac680" rel="noopener">Chatzigoulas A., Cournia Z. (2022). DREAMM: a web-based server for drugging protein-membrane interfaces as a novel workflow for targeted drug design. <em>Bioinformatics</em>, 38(24), 5449–5451.</a></p>
    <p>Created by Alexios Chatzigoulas · © Cournia lab</p>
    <p><?= ($preview ?? false) ? 'Local preview · Frozen example outputs' : 'Academic research service' ?> · Results retained for seven days</p>
  </div>
</footer>
<?php else: ?>
<footer class="shell site-footer">
  <span><strong>DREAMM</strong> · Structural bioinformatics</span>
  <span><?= ($preview ?? false) ? 'Local preview · Frozen example outputs' : 'Academic research service' ?></span>
</footer>
<?php endif; ?>
</body>
</html>
