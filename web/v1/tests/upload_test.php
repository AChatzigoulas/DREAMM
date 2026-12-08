<?php
declare(strict_types=1);
require __DIR__ . '/../app/Submission.php';
require __DIR__ . '/../app/Application.php';
function check(bool $value): void { if (!$value) { throw new RuntimeException('Upload regression failed'); } }
$pdb = "ATOM      1  CA  ALA A   1       1.000   2.000   3.000  1.00 10.00           C  \nEND\n";
check(uploadInventory('protein.PDB', $pdb, 20000) === ['source_format' => 'pdb', 'source_model_count' => 1]);
$cif = "# coordinate data\ndata_example\nloop_\n_atom_site.id\n_atom_site.pdbx_PDB_model_num\n1 1\n2 2\n";
foreach (['protein.cif', 'protein.mmcif', 'protein.CIF'] as $name) {
    check(uploadInventory($name, $cif, 20000) === ['source_format' => 'mmcif', 'source_model_count' => null]);
}
foreach ([['protein.php', $cif], ['protein.cif', $pdb], ['protein.pdb', $cif],
          ['protein.cif', $cif . "\x00"], ['protein.cif', "data_x\n# no atoms\n"]] as [$name, $raw]) {
    try { uploadInventory($name, $raw, 20000); }
    catch (InvalidSubmission) { continue; }
    throw new RuntimeException('Invalid upload accepted');
}
unset($raw);
function paddedUpload(string $prefix, bool $pdb): string {
    $remaining = UPLOAD_LIMIT - strlen($prefix);
    $marker = $pdb ? 'REMARK ' : '# ';
    $count = intdiv($remaining, 80);
    $tail = $remaining % 80;
    if ($tail && $tail < strlen($marker) + 1) { --$count; $tail += 80; }
    $padding = str_repeat($marker . str_repeat(' ', 79 - strlen($marker)) . "\n", $count);
    if ($tail) $padding .= $marker . str_repeat(' ', $tail - strlen($marker) - 1) . "\n";
    return $prefix . $padding;
}
foreach ([['boundary.pdb', $pdb, true], ['boundary.cif', $cif, false]] as [$name, $prefix, $isPdb]) {
    $raw = paddedUpload($prefix, $isPdb);
    check(strlen($raw) === 100000000);
    uploadInventory($name, $raw, 20000);
    try { uploadInventory($name, $raw . ' ', 20000); }
    catch (InvalidSubmission) { unset($raw); continue; }
    throw new RuntimeException('100 MB + 1 byte accepted');
}
echo "PDB/mmCIF preflight: PASS; exact 100,000,000 bytes accepted and +1 byte rejected under the unchanged PHP memory limit.\n";
$status = cleanStatus(['id' => str_repeat('a', 32), 'mode' => 'M2', 'state' => 'queued',
    'created_at' => time(), 'stage' => 'Waiting for memory: pool headroom 0.25 GiB; startup needs 0.50 GiB.',
    'admission' => ['code' => 'memory', 'message' => 'Waiting for RAM.']]);
check($status['admission']['code'] === 'memory' && str_contains($status['stage'], 'startup needs 0.50 GiB'));
echo "Authenticated admission reason presentation: PASS.\n";
foreach (["Traceback\n/private/file.py", "Cannot open '/extra/dreamm/private.json'", 'Cannot open C:\\private\\file'] as $detail) {
    $safe = cleanStatus(['id'=>str_repeat('a',32),'mode'=>'M5','state'=>'failed','failure'=>$detail]);
    check(!str_contains($safe['failure'], $detail) && str_contains($safe['failure'], 'job ID'));
}
$advice='Invalid PDB element annotations. Correct columns 77–78 and upload a corrected structure.';
check(cleanStatus(['id'=>str_repeat('a',32),'mode'=>'M2','state'=>'failed','failure'=>$advice])['failure']===$advice);
echo "Failure messages: actionable advice retained; internal paths and traces withheld.\n";
