<div class="page-head"><p class="eyebrow">Documentation and data</p><h1>Resources</h1></div>
<section class="card narrow form-card"><h2>Reference materials</h2>
  <ul class="export-list">
    <li><a href="<?= escape(appUrl('/manual.pdf')) ?>">DREAMM user manual</a><span>PDF</span></li>
    <li><a href="<?= escape(appUrl('/DREAMM_subbed.mp4')) ?>">Example walkthrough</a><span>MP4</span></li>
    <li><a href="<?= escape(appUrl('/download_datasets.php')) ?>">Reference datasets</a><span>ZIP</span></li>
    <li><a href="<?= escape(appUrl('/PMP_modulators.pdf')) ?>">Compound database references</a><span>PDF</span></li>
  </ul>
  <?php if ($preview): ?><p class="muted">These resources are available when their approved files are staged.</p><?php endif; ?>
</section>
