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
          ['protein.cif', $cif . "\x00"], ['protein.cif', "data_x\n# no atoms\n"],
          ['protein.cif', str_repeat('x', UPLOAD_LIMIT + 1)]] as [$name, $raw]) {
    try { uploadInventory($name, $raw, 20000); }
    catch (InvalidSubmission) { continue; }
    throw new RuntimeException('Invalid upload accepted');
}
echo "PDB/mmCIF preflight: PASS (3 CIF extensions; 6 invalid inputs rejected). Full parsing remains in the isolated worker.\n";
$status = cleanStatus(['id' => str_repeat('a', 32), 'mode' => 'M2', 'state' => 'queued',
    'created_at' => time(), 'stage' => 'Waiting for RAM: 13.00 GiB available; 14.00 GiB required for safe admission.',
    'admission' => ['code' => 'memory', 'message' => 'Waiting for RAM.']]);
check($status['admission']['code'] === 'memory' && str_contains($status['stage'], '14.00 GiB required'));
echo "Authenticated admission reason presentation: PASS.\n";
