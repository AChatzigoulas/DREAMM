<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= escape($title) ?> · DREAMM</title>
  <link rel="stylesheet" href="/assets/style.css">
  <script src="/assets/app.js" defer></script>
  <?php if ($molecularViewer ?? false): ?>
  <script src="/assets/viewer.js" defer></script>
  <?php endif; ?>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="shell header-inner">
    <a class="brand" href="/"><span class="brand-mark" aria-hidden="true">◇</span><span>DREAMM<small>Membrane interaction prediction</small></span></a>
    <nav aria-label="Main navigation"><a href="/">Predict</a><a href="/recover">Recover job</a><a href="/resources">Resources</a></nav>
  </div>
</header>
<main id="main" class="shell">
  <?php require __DIR__ . '/' . $view . '.php'; ?>
</main>
<footer class="shell site-footer">
  <span><strong>DREAMM</strong> · Structural bioinformatics</span>
  <span><?= ($preview ?? false) ? 'Local preview · Frozen example outputs' : 'Academic research service' ?></span>
</footer>
</body>
</html>
