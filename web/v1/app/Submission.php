<?php
declare(strict_types=1);

final class InvalidSubmission extends RuntimeException {}

const MODES = [
    'M1' => ['Structure by ID', 'Reference prediction', 'Identify membrane-binding residues in a reference structure.', '1RLW'],
    'M2' => ['Upload a structure', 'Reference prediction', 'Identify membrane-binding residues from a PDB file you provide.', ''],
    'M3' => ['NMR ensemble by ID', 'Interface-site analysis', 'Find pockets near predicted membrane-binding residues across deposited NMR models.', '2KS4'],
    'M4' => ['Upload an ensemble', 'Interface-site analysis', 'Compare membrane-interface pockets across the models in an uploaded PDB.', ''],
    'M5' => ['Generate an ensemble', 'Interface-site analysis', 'Generate conformations from a reference structure and assess recurring interface sites.', '1RLW'],
];

const UPLOAD_LIMIT = 10000000;

function field(array $post, string $key): string
{
    if (!isset($post[$key])) {
        return '';
    }
    if (!is_string($post[$key])) {
        throw new InvalidSubmission('Invalid form field.');
    }
    return trim($post[$key]);
}

function pdbModelCount(string $bytes, int $maxModels): int
{
    if ($bytes === '' || strlen($bytes) > UPLOAD_LIMIT || preg_match('/[^\x09\x0A\x0D\x20-\x7E]/', $bytes)) {
        throw new InvalidSubmission('Upload a text PDB file no larger than 10 MB.');
    }
    $open = false;
    $explicit = false;
    $atoms = 0;
    $models = 0;
    for ($line = strtok($bytes, "\r\n"); $line !== false; $line = strtok("\r\n")) {
        $record = trim(substr($line, 0, 6));
        if ($record === 'MODEL') {
            if ($open || $atoms > 0 || !preg_match('/^MODEL\s+\d+\s*$/D', $line) || ++$models > $maxModels) {
                throw new InvalidSubmission('Invalid MODEL records or the configured model limit was exceeded.');
            }
            $explicit = $open = true;
        } elseif ($record === 'ENDMDL') {
            if (!$open || $atoms === 0) {
                throw new InvalidSubmission('Each MODEL must contain atoms and end with ENDMDL.');
            }
            $open = false;
            $atoms = 0;
        } elseif ($record === 'ATOM' || $record === 'HETATM') {
            if (($explicit && !$open) || strlen($line) < 54 || trim(substr($line, 12, 4)) === ''
                || trim(substr($line, 17, 3)) === '' || trim(substr($line, 22, 4)) === '') {
                throw new InvalidSubmission('Malformed PDB atom record.');
            }
            foreach ([30, 38, 46] as $start) {
                $coordinate = trim(substr($line, $start, 8));
                if (!preg_match('/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/D', $coordinate) || !is_finite((float) $coordinate)) {
                    throw new InvalidSubmission('Malformed PDB coordinates.');
                }
            }
            ++$atoms;
        }
    }
    if ($open || (!$explicit && !$atoms)) {
        throw new InvalidSubmission('No complete PDB model found. Direct upload accepts PDB; mmCIF is retrieved by ID.');
    }
    return $explicit ? $models : 1;
}

function submission(string $mode, array $post, array $files, int $maxModels): array
{
    if (!isset(MODES[$mode])) {
        throw new InvalidSubmission('Choose a workflow.');
    }
    $spec = ['mode' => $mode];
    $upload = in_array($mode, ['M2', 'M4'], true);
    $allowed = ['mode', 'csrf', 'nonce', ...($upload ? [] : ['structure_id', 'chains']),
        ...($mode === 'M5' ? ['n_additional'] : [])];
    if (array_diff(array_keys($post), $allowed) || array_diff(array_keys($files), $upload ? ['structure'] : [])) {
        throw new InvalidSubmission('The request contains fields outside the selected workflow.');
    }
    if ($upload) {
        $file = $files['structure'] ?? [];
        if (($file['error'] ?? null) !== UPLOAD_ERR_OK || !is_string($file['tmp_name'] ?? null)
            || !is_uploaded_file($file['tmp_name']) || ($file['size'] ?? 0) > UPLOAD_LIMIT) {
            throw new InvalidSubmission('Choose a PDB file no larger than 10 MB.');
        }
        $raw = file_get_contents($file['tmp_name'], false, null, 0, UPLOAD_LIMIT + 1);
        if ($raw === false) {
            throw new InvalidSubmission('The upload could not be read.');
        }
        $spec['source_model_count'] = pdbModelCount($raw, $maxModels);
        $spec['source_sha256'] = hash('sha256', $raw);
        return [$spec, $raw];
    }
    $id = strtoupper(field($post, 'structure_id'));
    if (!preg_match('/^[1-9][A-Z0-9]{3}$/D', $id)) {
        throw new InvalidSubmission('Enter a four-character PDB ID, such as 1RLW.');
    }
    $chains = field($post, 'chains');
    if (strlen($chains) > 512 || !preg_match('/^[A-Za-z0-9, \t]*$/D', $chains)) {
        throw new InvalidSubmission('Use alphanumeric author chain IDs separated by commas or spaces.');
    }
    $spec['structure_id'] = $id;
    $spec['auth_chains'] = array_values(array_unique(preg_split('/[, \t]+/', $chains, -1, PREG_SPLIT_NO_EMPTY)));
    if ($mode === 'M5') {
        $count = field($post, 'n_additional');
        if (!preg_match('/^(?:[1-9]|[1-4][0-9]|50)$/D', $count)) {
            throw new InvalidSubmission('Enter 1–50 additional conformations.');
        }
        $spec['n_additional'] = (int) $count;
    }
    return [$spec, null];
}
