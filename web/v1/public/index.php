<?php
declare(strict_types=1);

// PHP's development server serves only these explicitly public local assets.
$path = explode('?', $_SERVER['REQUEST_URI'] ?? '', 2)[0];
if (PHP_SAPI === 'cli-server') {
    if (in_array($path, ['/assets/style.css', '/assets/classic.css', '/assets/app.js', '/assets/trace.svg', '/assets/viewer.js'], true)) {
        return false;
    }
    if (in_array($path, ['/assets/viewer-frame.js', '/assets/molstar-5.13.0/molstar.js'], true)) {
        header('Access-Control-Allow-Origin: *');
        header('X-Content-Type-Options: nosniff');
        header('Content-Type: text/javascript');
        readfile(__DIR__ . $path);
        return;
    }
}
if ($path === '/molecular-frame' && ($_SERVER['REQUEST_METHOD'] ?? '') === 'GET') {
    require __DIR__ . '/../views/molecular-frame.php';
    return;
}
require __DIR__ . '/../app/Submission.php';
require __DIR__ . '/../app/Security.php';
require __DIR__ . '/../app/Queue.php';
require __DIR__ . '/../app/Artifacts.php';
require __DIR__ . '/../app/Application.php';
require __DIR__ . '/../app/Admin.php';

headersForApp();
ini_set('display_errors', '0');
header_remove('X-Powered-By');
umask(0077);
$preview = getenv('DREAMM_PREVIEW') === '1';
try {
    if ($preview && !in_array($_SERVER['REMOTE_ADDR'] ?? '', ['127.0.0.1', '::1'], true)) {
        throw new HttpError(403, 'Preview is local only.');
    }
    $root = privateDirectory((string) getenv('DREAMM_WEB_DATA'));
    $maxModels = filter_var(getenv('DREAMM_UPLOAD_MODELS') ?: ($preview ? '50' : ''), FILTER_VALIDATE_INT,
        ['options' => ['min_range' => 1, 'max_range' => 20000]]);
    if ($maxModels === false) {
        throw new RuntimeException('Deployment must configure an upload model limit.');
    }
    if (str_starts_with($path, '/admin')) {
        dispatchAdmin($path, new CoordinatorQueue((string) getenv('DREAMM_QUEUE_SOCKET')), $root, $maxModels);
        return;
    }
    openSession($preview, $root);
    selectPresentation();
    $queue = $preview ? new PreviewQueue($root) : new CoordinatorQueue((string) getenv('DREAMM_QUEUE_SOCKET'));
    dispatch($queue, $root, $preview, $maxModels);
} catch (HttpError $error) {
    render('error', ['title' => 'Request unavailable', 'message' => $error->getMessage(), 'preview' => $preview], $error->status);
} catch (InvalidSubmission $error) {
    render('error', ['title' => 'Invalid request', 'message' => $error->getMessage(), 'preview' => $preview], 422);
} catch (QueueUnavailable) {
    render('error', ['title' => 'Queue unavailable', 'message' => 'The scientific queue is temporarily unavailable.', 'preview' => $preview], 503);
} catch (Throwable $error) {
    error_log('DREAMM web error ' . get_class($error));
    render('error', ['title' => 'Service unavailable', 'message' => 'The service is temporarily unavailable.', 'preview' => $preview], 503);
}
