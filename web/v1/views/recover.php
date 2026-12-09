<div class="page-head"><p class="eyebrow">Job access</p><h1>Recover a job</h1><p class="muted">Use the private recovery key saved on the job status page.</p></div>
<section class="card form-card narrow">
  <form action="<?= escape(appUrl('/recover')) ?>" method="post">
    <input type="hidden" name="csrf" value="<?= escape(csrf()) ?>">
    <label for="key">Recovery key</label>
    <input id="key" name="key" required maxlength="97" spellcheck="false" autocomplete="off">
    <button type="submit" class="primary">Open job</button>
  </form>
</section>
