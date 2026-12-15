<?php
declare(strict_types=1);

final class HttpError extends RuntimeException
{
    public function __construct(public readonly int $status, string $message) { parent::__construct($message); }
}

function modernPresentationAllowed(): bool
{
    return getenv('DREAMM_PREVIEW') === '1'
        || (is_string($_SERVER['REMOTE_USER'] ?? null) && $_SERVER['REMOTE_USER'] !== '');
}

function presentation(): string
{
    // A development tab must never change another tab's Classic journey.
    return ($_GET['ui'] ?? null) === 'modern' && modernPresentationAllowed() ? 'modern' : 'classic';
}

function selectPresentation(): void
{
    if (isset($_GET['ui'])) {
        if (!is_string($_GET['ui']) || !in_array($_GET['ui'], ['classic', 'modern'], true)) {
            throw new HttpError(400, 'Choose the Classic or Modern presentation.');
        }
        if ($_GET['ui'] === 'modern' && !modernPresentationAllowed()) {
            throw new HttpError(403, 'The Modern presentation requires private development access.');
        }
    }
}

function appUrl(string $path): string
{
    if (presentation() !== 'modern') return $path;
    [$target, $fragment] = array_pad(explode('#', $path, 2), 2, null);
    return $target . (str_contains($target, '?') ? '&' : '?') . 'ui=modern'
        . ($fragment === null ? '' : '#' . $fragment);
}

function assetUrl(string $name): string
{
    if (!in_array($name, ['style.css', 'classic.css', 'app.js', 'viewer.js'], true)) throw new LogicException('Unknown application asset');
    return '/assets/' . $name . '?v=' . substr(hash_file('sha256', __DIR__ . '/../public/assets/' . $name), 0, 16);
}

function submissionForm(string $mode, bool $preview, array $post, string $nonce, bool $classic): void
{
    require __DIR__ . '/../views/submission-form.php';
}

function render(string $view, array $data = [], int $code = 200): void
{
    http_response_code($code);
    header('Content-Type: text/html; charset=utf-8');
    extract($data, EXTR_SKIP);
    $classic = presentation() === 'classic';
    require __DIR__ . '/../views/layout.php';
}

function redirect(string $path, int $code = 303): void
{
    header('Location: ' . appUrl($path), true, $code);
}

function validCapability(mixed $token): bool
{
    return is_string($token) && preg_match('/^[a-f0-9]{64}$/D', $token) === 1;
}

function rememberJob(string $id, string $capability): void
{
    $_SESSION['jobs'][$id] = $capability;
    if (count($_SESSION['jobs']) > 100) {
        array_shift($_SESSION['jobs']);
    }
}

function cleanStatus(array $job): array
{
    if (!isset(MODES[$job['mode'] ?? '']) ||
        !in_array($job['state'] ?? null, ['queued', 'running', 'succeeded', 'failed', 'cancelled'], true)) {
        throw new QueueUnavailable();
    }
    $state = $job['state'];
    $created = is_int($job['created_at'] ?? null) ? $job['created_at'] : null;
    $end = in_array($state, ['queued', 'running'], true) ? time() : ($job['finished_at'] ?? null);
    $failure = $state === 'failed' && is_string($job['failure'] ?? null) ? substr($job['failure'], 0, 300) : null;
    if ($state === 'failed' && ($failure === null || $failure === 'Scientific worker failed; private stage logs and checkpoints retained')) {
        $failure = 'The calculation could not complete. Please contact support with the Job ID.';
    }
    if ($failure !== null && (strpbrk($failure, "\r\n") !== false
        || str_contains($failure, 'Traceback')
        || preg_match('~(?:^|[\s\x22\x27(])/(?:[^\s]+)|[A-Za-z]:[\\\\/]~', $failure))) {
        $failure = 'The calculation could not complete. Please contact the server administrator with the job ID; diagnostic details are retained privately.';
    }
    return ['id' => $job['id'], 'mode' => $job['mode'], 'state' => $state,
        'structure_id' => is_string($job['structure_id'] ?? null) ? $job['structure_id'] : null,
        'original_filename' => in_array($job['mode'], ['M2', 'M4'], true)
            ? displayFilename($job['original_filename'] ?? null) : null,
        'elapsed_seconds' => is_int($end) && $created !== null ? max(0, $end - $created) : null,
        'stage' => is_string($job['stage'] ?? null) ? substr($job['stage'], 0, 160) : null,
        'admission' => $state === 'queued' && is_array($job['admission'] ?? null)
            && is_string($job['admission']['code'] ?? null) ? [
                'code' => substr($job['admission']['code'], 0, 40),
                'message' => substr((string) ($job['admission']['message'] ?? ''), 0, 160),
            ] : null,
        'queue_position' => $state === 'queued' && is_int($job['queue_position'] ?? null) && $job['queue_position'] > 0
            ? $job['queue_position'] : null,
        'warnings' => array_slice(array_values(array_filter((array) ($job['warnings'] ?? []), 'is_string')), 0, 8),
        'failure' => $failure];
}

function jobLabel(array $job): string
{
    return $job['structure_id'] ?? $job['original_filename'] ?? 'Uploaded structure';
}

function deliver(ResultFiles $files, string $id, bool $view, bool $media = false): void
{
    [$item, $stream] = $files->open($id);
    $type = strtolower(pathinfo($item['name'], PATHINFO_EXTENSION));
    if ($view && ($type !== 'pdb' || ($item['role'] ?? '') !== 'structure' || $item['bytes'] > VIEWER_STRUCTURE_LIMIT)) {
        fclose($stream);
        throw new HttpError(404, 'Structure preview unavailable.');
    }
    header('Content-Type: ' . ($view ? 'text/plain; charset=us-ascii' : ResultFiles::TYPES[$type]));
    header('Content-Disposition: ' . ($view || $media ? 'inline' : 'attachment') . '; filename="' . $item['name'] . '"');
    $start = 0; $length = $item['bytes'];
    if ($media) {
        $etag = '"' . $item['sha256'] . '"';
        header('Accept-Ranges: bytes'); header('ETag: ' . $etag);
        $range = $_SERVER['HTTP_RANGE'] ?? '';
        if ($range !== '' && (!isset($_SERVER['HTTP_IF_RANGE']) || $_SERVER['HTTP_IF_RANGE'] === $etag)) {
            if (!preg_match('/^bytes=(\d{0,19})-(\d{0,19})$/D', $range, $parts)
                || ($parts[1] === '' && $parts[2] === '') || $length === 0) {
                fclose($stream); http_response_code(416); header('Content-Range: bytes */' . $item['bytes']); header('Content-Length: 0'); return;
            }
            $start = $parts[1] === '' ? max(0, $length - (int) $parts[2]) : (int) $parts[1];
            $end = $parts[1] === '' || $parts[2] === '' ? $length - 1 : min($length - 1, (int) $parts[2]);
            if ($start > $end || $start >= $length) {
                fclose($stream); http_response_code(416); header('Content-Range: bytes */' . $item['bytes']); header('Content-Length: 0'); return;
            }
            $length = $end - $start + 1;
            http_response_code(206); header('Content-Range: bytes ' . $start . '-' . $end . '/' . $item['bytes']);
            fseek($stream, $start);
        }
    }
    header('Content-Length: ' . $length);
    if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'HEAD') {
        while ($length > 0 && !feof($stream)) {
            $bytes = fread($stream, min(1048576, $length));
            if ($bytes === false || $bytes === '') break;
            echo $bytes; $length -= strlen($bytes);
        }
    }
    fclose($stream);
}

function legacyPost(string $path, array $post, array $files): array
{
    [$mode, $source] = match ($path) {
        '/upload.php' => ['M1', 'pdb_code'], '/upload2.php' => ['M2', 'fileToUpload'],
        '/upload3.php' => ['M3', 'nmr'], '/upload4.php' => ['M4', 'fileToUpload2'],
        '/upload5.php' => ['M5', 'exprose'],
    };
    $result = ['mode' => $mode, 'csrf' => $post['csrf'] ?? null, 'nonce' => $post['nonce'] ?? null];
    if (in_array($mode, ['M2', 'M4'], true)) {
        return [$result, ['structure' => $files[$source] ?? []]];
    }
    $result += ['structure_id' => $post[$source] ?? null, 'chains' => $post['chains'] ?? null];
    if ($mode === 'M5') {
        $result['n_additional'] = $post['nconfs'] ?? null;
    }
    return [$result, []];
}

function form(string $mode, bool $preview, array $post = [], ?string $error = null, int $code = 200): void
{
    $nonce = $post['nonce'] ?? null;
    render('home', ['mode' => isset(MODES[$mode]) ? $mode : 'M1', 'preview' => $preview, 'post' => $post,
        'error' => $error, 'nonce' => jobId($nonce) ? $nonce : bin2hex(random_bytes(16)), 'title' => 'Predict membrane interactions'], $code);
}

function publishedFiles(array $job, string $root, bool $preview, string $id): ResultFiles
{
    if ($preview && in_array($job['sample'] ?? null, ['reference', 'ensemble', 'generated', 'generated-3ruk', 'generated-af'], true)) {
        $directory = $root . '/fixtures/' . $job['sample'];
    } elseif (!$preview && jobId($job['publication'] ?? null)) {
        $published = privateDirectory($root . '/published');
        $jobRoot = $published . DIRECTORY_SEPARATOR . $id;
        if (privateDirectory($jobRoot) !== $jobRoot) throw new HttpError(404, 'Published results are unavailable.');
        $directory = $jobRoot . DIRECTORY_SEPARATOR . $job['publication'];
    } else {
        throw new HttpError(404, 'Published results are unavailable.');
    }
    return new ResultFiles(privateDirectory($directory));
}

function dispatch(JobQueue $queue, string $root, bool $preview, int $maxModels, bool $administrator = false): void
{
    $path = explode('?', $_SERVER['REQUEST_URI'] ?? '/', 2)[0];
    if ($administrator) $path = substr($path, strlen('/admin'));
    $method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
    $legacy = ['/upload.php', '/upload2.php', '/upload3.php', '/upload4.php', '/upload5.php'];
    if ($method === 'POST' && in_array($path, ['/submit', '/example', ...$legacy], true)) {
        if ((int) ($_SERVER['CONTENT_LENGTH'] ?? 0) > UPLOAD_REQUEST_LIMIT) {
            throw new HttpError(413, 'The request exceeds the upload limit.');
        }
        [$post, $files] = in_array($path, $legacy, true) ? legacyPost($path, $_POST, $_FILES) : [$_POST, $_FILES];
        requireCsrf($post);
        $mode = field($post, 'mode');
        try {
            $nonce = field($post, 'nonce');
            if (!jobId($nonce)) {
                throw new InvalidSubmission('Open a fresh submission form.');
            }
            $capability = hash_hmac('sha256', 'job:' . $nonce, $_SESSION['secret']);
            if ($path === '/example') {
                if (!$preview || !isset(MODES[$mode])) {
                    throw new HttpError(404, 'Example unavailable.');
                }
                $sample = $mode === 'M5' ? field($post, 'sample') : '';
                if (!in_array($sample, ['', '1RLW', '3RUK', 'O95425-2'], true)) {
                    throw new InvalidSubmission('Choose an available example.');
                }
                $spec = ['mode' => $mode, 'preview_sample' => $sample ?: true,
                    'structure_id' => $sample ?: (in_array($mode, ['M1', 'M2', 'M5'], true) ? '1RLW' : '2KS4')];
            } else {
                [$spec, $upload] = submission($mode, $post, $files, $maxModels);
                if ($upload !== null) {
                    $spec['upload_id'] = stageUpload($root, $capability, $upload, $spec['source_sha256'], $spec['source_format']);
                }
            }
            $id = $queue->submit($spec, $capability, $nonce);
            rememberJob($id, $capability);
            redirect('/jobs/' . $id);
        } catch (InvalidSubmission $error) {
            form($mode, $preview, $post, $error->getMessage(), 422);
        } catch (QueueConflict) {
            unset($post['nonce']);
            form($mode, $preview, $post, 'This request was already used. Review the form and submit again.', 409);
        } catch (QueueUnavailable) {
            form($mode, $preview, $post, 'The scientific queue is temporarily unavailable. Retry this form later.', 503);
        }
        return;
    }
    if ($path === '/recover' && $method === 'POST') {
        requireCsrf($_POST);
        $parts = explode('.', field($_POST, 'key'), 2);
        if (count($parts) !== 2 || !jobId($parts[0]) || !validCapability($parts[1])
            || $queue->status($parts[0], $parts[1]) === null) {
            throw new HttpError(404, 'The recovery key did not match an available job.');
        }
        session_regenerate_id(true);
        rememberJob($parts[0], $parts[1]);
        redirect('/jobs/' . $parts[0]);
        return;
    }
    $resource = ['/download_datasets.php' => 'datasets', '/manual.pdf' => 'manual', '/DREAMM_subbed.mp4' => 'video',
        '/PMP_modulators.pdf' => 'compounds'];
    if ($method !== 'GET' && !($method === 'HEAD' && isset($resource[$path]))) {
        header('Allow: GET, POST');
        throw new HttpError(405, 'This method is unavailable here.');
    }
    if (in_array($path, ['/index.php', '/index-old.php', '/busy.php'], true)) {
        redirect('/', 302);
        return;
    }
    if ($path === '/') {
        form(is_string($_GET['mode'] ?? null) ? $_GET['mode'] : 'M1', $preview);
        return;
    }
    if ($path === '/recover') {
        render('recover', ['preview' => $preview, 'title' => 'Recover a job']);
        return;
    }
    if ($path === '/resources') {
        render('resources', ['preview' => $preview, 'title' => 'Resources']);
        return;
    }
    if (isset($resource[$path])) {
        if (!is_dir($root . '/resources')) {
            throw new HttpError(404, 'This resource has not been staged in this environment.');
        }
        session_write_close();
        deliver(new ResultFiles(privateDirectory($root . '/resources')), $resource[$path], false,
            in_array($resource[$path], ['manual', 'video', 'compounds'], true));
        return;
    }
    if (preg_match('~^/(?:queued[23]?|waiting[23]?|downloads2?|download_results)\.php$~D', $path)) {
        if (jobId($_GET['job'] ?? null)) {
            redirect('/jobs/' . $_GET['job'], 302);
            return;
        }
        throw new HttpError(410, 'This legacy bookmark does not contain a recoverable job identity.');
    }
    if (!preg_match('~^/jobs/([a-f0-9]{32})(?:/(status|results|analysis|viewer-map|files/([a-z0-9-]{1,64})|structure/([a-z0-9-]{1,64})))?$~D',
        $path, $match)) {
        throw new HttpError(404, 'Page not found.');
    }
    $id = $match[1];
    $token = $administrator ? null : ($_SESSION['jobs'][$id] ?? null);
    if (session_status() === PHP_SESSION_ACTIVE) session_write_close();
    $job = $administrator && $queue instanceof CoordinatorQueue
        ? ($queue->administration('admin_status', ['id' => $id]) ?: null)
        : (validCapability($token) ? $queue->status($id, $token) : null);
    if ($job === null) {
        throw new HttpError(404, $administrator ? 'This retained job is unavailable or has expired.' : 'Job unavailable in this session. Use your recovery key to regain access.');
    }
    $status = cleanStatus($job);
    $section = $match[2] ?? '';
    if ($section === 'status' || $section === '') {
        $status['results_ready'] = false;
        if ($status['state'] === 'succeeded') {
            try { $status['results_ready'] = publishedFiles($job, $root, $preview, $id)->ready(); }
            catch (RuntimeException | JsonException | TypeError) { /* Missing or malformed publication: never redirect. */ }
        }
    }
    if ($section === 'status') {
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode($status, JSON_INVALID_UTF8_SUBSTITUTE | JSON_THROW_ON_ERROR);
        return;
    }
    if ($section === '') {
        render('status', ['job' => $status, 'preview' => $preview, 'key' => $administrator ? null : $id . '.' . $token, 'administrator' => $administrator,
            'title' => 'Job status — ' . jobLabel($status)]);
        return;
    }
    if ($status['state'] !== 'succeeded') {
        throw new HttpError(404, 'Published results are unavailable.');
    }
    $files = publishedFiles($job, $root, $preview, $id);
    if ($section === 'results') {
        $molecularViewer = ($files->items()['viewer-map']['role'] ?? null) === 'viewer-map';
        if ($molecularViewer) {
            headersForApp(true);
        }
        render('results', ['job' => $status, 'files' => $files, 'preview' => $preview, 'administrator' => $administrator,
            'title' => (in_array($status['mode'], ['M1', 'M2'], true) ? 'Membrane-penetrating residues' : 'Membrane-interface pockets') . ' — ' . jobLabel($status),
            'molecularViewer' => $molecularViewer]);
    } elseif ($section === 'analysis') {
        if (isset($files->items()['analysis'])) {
            deliver($files, 'analysis', false);
            return;
        }
        $summary = $files->summary();
        $text = "DREAMM analysis documentation\n\nWorkflow: " . $status['mode'] . "\n";
        foreach (['method' => 'Scientific method/profile', 'frames' => 'Analysis frames',
                  'reference_outcome' => 'Reference calculation', 'ensemble_outcome' => 'Ensemble calculation'] as $field => $label) {
            if (is_scalar($summary[$field] ?? null)) $text .= $label . ': ' . $summary[$field] . "\n";
        }
        $text .= "\nThe membrane classifier is applied once to the reference/first conformation.\n"
            . "Raw labels and final membrane-penetrating residue calls are distinct.\n"
            . "Terminal/gap flags identify residues requiring particular caution.\n"
            . "Ensemble occurrence is a conformation count, not thermodynamic occupancy.\n"
            . "P2Rank scores/probabilities do not establish ligand affinity or experimental binding.\n"
            . "Conservation and ESSA retain the definitions recorded in the complete scientific archive.\n"
            . "Model, scaling, feature and software provenance remain with the original analysis evidence.\n"
            . "Download the complete results archive for those unchanged scientific files.\n";
        header('Content-Type: text/plain; charset=utf-8');
        header('Content-Disposition: attachment; filename="DREAMM-analysis.txt"');
        header('Content-Length: ' . strlen($text));
        echo $text;
    } elseif ($section === 'viewer-map') {
        $meta = $files->items()['viewer-map'] ?? null;
        if (($meta['role'] ?? null) !== 'viewer-map' || ($meta['bytes'] ?? PHP_INT_MAX) > 8 * 1024 * 1024) {
            throw new HttpError(404, 'Structure annotations unavailable.');
        }
        [$item, $stream] = $files->open('viewer-map');
        header('Content-Type: application/json; charset=utf-8');
        header('Content-Length: ' . $item['bytes']);
        fpassthru($stream);
        fclose($stream);
    } else {
        deliver($files, ($match[3] ?? '') ?: ($match[4] ?? ''), str_starts_with($section, 'structure/'));
    }
}
