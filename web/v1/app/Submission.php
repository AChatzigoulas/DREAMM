<?php
declare(strict_types=1);

final class InvalidSubmission extends RuntimeException {}

const MODES = [
    'M1' => ['Structure by ID', 'Reference prediction', 'Identify membrane-binding residues in a reference structure.', '1RLW'],
    'M2' => ['Upload a structure', 'Reference prediction', 'Identify membrane-binding residues from a PDB or mmCIF structure you provide.', ''],
    'M3' => ['Ensemble by ID', 'Interface-site analysis', 'Find pockets near predicted membrane-binding residues across deposited models, including NMR ensembles.', '2KS4'],
    'M4' => ['Upload an ensemble', 'Interface-site analysis', 'Compare membrane-interface pockets across the models in an uploaded PDB or mmCIF structure.', ''],
    'M5' => ['Generate an ensemble', 'Interface-site analysis', 'Generate conformations from a reference structure and assess recurring interface sites.', '1RLW'],
];

const UPLOAD_LIMIT = 100000000;
const UPLOAD_REQUEST_LIMIT = UPLOAD_LIMIT + 1048576;
const VIEWER_STRUCTURE_LIMIT = 10000000; // Existing browser-frame safety limit.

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

function displayFilename(mixed $name): ?string
{
    if (!is_string($name) || strlen($name) > 4096 || preg_match('//u', $name) !== 1) return null;
    $name = basename(str_replace('\\', '/', $name));
    $name = trim(preg_replace('/[\x00-\x1F\x7F]/u', '', $name));
    preg_match('/^.{0,100}/us', $name, $match);
    return ($match[0] ?? '') !== '' ? $match[0] : null;
}

function pdbModelCount(string $bytes, int $maxModels): int
{
    if ($bytes === '' || strlen($bytes) > UPLOAD_LIMIT || preg_match('/[^\x09\x0A\x0D\x20-\x7E]/', $bytes)) {
        throw new InvalidSubmission('Upload a text PDB file no larger than 100 MB (100,000,000 bytes).');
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
    strtok('', "\n"); // Release the tokenizer's full-size buffer before staging the upload.
    if ($open || (!$explicit && !$atoms)) {
        throw new InvalidSubmission('No complete PDB model found.');
    }
    return $explicit ? $models : 1;
}

function uploadInventory(string $filename, string $raw, int $maxModels): array
{
    $extension = strtolower(pathinfo($filename, PATHINFO_EXTENSION));
    if ($extension === 'pdb') {
        return ['source_format' => 'pdb', 'source_model_count' => pdbModelCount($raw, $maxModels)];
    }
    if (!in_array($extension, ['cif', 'mmcif'], true)) {
        throw new InvalidSubmission('Choose a .pdb, .cif or .mmcif structure file.');
    }
    if ($raw === '' || strlen($raw) > UPLOAD_LIMIT || preg_match('//u', $raw) !== 1
        || preg_match('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/', $raw)
        || !preg_match('/\A(?:\s|#[^\r\n]*(?:\r?\n|\z))*data_[^\s]+(?:\s|\z)/i', $raw)
        || !preg_match('/(?:^|\n)[ \t]*_atom_site\./i', $raw)) {
        throw new InvalidSubmission('Upload a text mmCIF coordinate file no larger than 100 MB (100,000,000 bytes).');
    }
    // This is a bounded format preflight, not a second CIF parser. The existing
    // scientific reader validates the complete atom-site table and model count
    // inside the isolated worker, before any scientific calculation starts.
    return ['source_format' => 'mmcif', 'source_model_count' => null];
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
            throw new InvalidSubmission('Choose a PDB or mmCIF file no larger than 100 MB (100,000,000 bytes).');
        }
        $raw = file_get_contents($file['tmp_name'], false, null, 0, UPLOAD_LIMIT + 1);
        if ($raw === false) {
            throw new InvalidSubmission('The upload could not be read.');
        }
        $spec += uploadInventory(is_string($file['name'] ?? null) ? $file['name'] : '', $raw, $maxModels);
        $name = displayFilename($file['name'] ?? null);
        if ($name !== null) $spec['original_filename'] = $name; // Display metadata only, never a storage path.
        $spec['source_sha256'] = hash('sha256', $raw);
        return [$spec, $raw];
    }
    $id = strtoupper(field($post, 'structure_id'));
    if (preg_match('/[^\x00-\x7F]/', $id)) {
        throw new InvalidSubmission('The PDB ID contains non-English characters. Please switch your keyboard to English and enter the PDB ID again.');
    }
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
