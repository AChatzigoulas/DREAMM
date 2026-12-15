<div class="page-head"><p class="eyebrow">Documentation and data</p><h1>Resources</h1></div>
<section class="card narrow form-card"><h2>Reference materials</h2>
  <ul class="export-list">
    <li><a href="<?= escape(appUrl('/manual.pdf')) ?>" target="_blank" rel="noopener">DREAMM user manual</a><span>PDF · opens in a new tab</span></li>
    <li><a href="#tutorial">Example walkthrough</a><span>Play the tutorial below</span></li>
    <li><a href="<?= escape(appUrl('/download_datasets.php')) ?>">Reference datasets</a><span>ZIP</span></li>
    <li><a href="<?= escape(appUrl('/PMP_modulators.pdf')) ?>" target="_blank" rel="noopener">Compound database references</a><span>PDF · opens in a new tab</span></li>
  </ul>
  <?php if ($preview): ?><p class="muted">These resources are available when their approved files are staged.</p><?php endif; ?>
</section>
<section class="card narrow" id="tutorial"><h2>Example walkthrough</h2>
  <video controls playsinline preload="metadata" class="tutorial-video" src="<?= escape(appUrl('/DREAMM_subbed.mp4')) ?>">Your browser cannot play this video. <a href="<?= escape(appUrl('/DREAMM_subbed.mp4')) ?>">Open the MP4</a>.</video>
  <p class="help"><a href="<?= escape(appUrl('/DREAMM_subbed.mp4')) ?>" target="_blank" rel="noopener">Open the video in a new tab</a></p>
</section>
