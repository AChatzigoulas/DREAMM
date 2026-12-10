<?php
declare(strict_types=1);

header_remove('X-Powered-By');
header('Content-Type: text/html; charset=utf-8');
header('Cache-Control: no-store');
header('Referrer-Policy: no-referrer');
header('X-Content-Type-Options: nosniff');
$pin = json_decode(file_get_contents(__DIR__ . '/../config/molstar-lock.json'), true, 8, JSON_THROW_ON_ERROR);
$assets = __DIR__ . '/../public/assets/';
$vendorScript = $pin['files']['molstar.js']['sri'];
$frameScript = 'sha384-' . base64_encode(hash_file('sha384', $assets . 'viewer-frame.js', true));
// Only public, integrity-pinned scripts enter the opaque renderer. Protected
// molecular data is supplied by its authorized parent, never by asset cookies.
$vendorCss = file_get_contents($assets . 'molstar-5.13.0/molstar.css');
$css = $vendorCss . "\n" . file_get_contents($assets . 'viewer-frame.css');
if (!hash_equals($pin['files']['molstar.css']['sha256'], hash('sha256', $vendorCss))
    || stripos($css, '</style') !== false) {
    http_response_code(503);
    exit;
}
$nonce = bin2hex(random_bytes(16));
$channel = is_string($_GET['channel'] ?? null) && preg_match('/^[a-f0-9]{32}$/D', $_GET['channel']) ? $_GET['channel'] : '';
header("Content-Security-Policy: sandbox allow-scripts; default-src 'none'; script-src '$vendorScript' '$frameScript' 'unsafe-eval'; style-src 'nonce-$nonce'; img-src data:; connect-src blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'; form-action 'none'");
?>
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="dreamm-channel" content="<?= $channel ?>">
<title>DREAMM molecule viewer</title>
<style nonce="<?= $nonce ?>"><?= $css ?></style>
<script src="/assets/molstar-5.13.0/molstar.js?v=<?= substr($pin['files']['molstar.js']['sha256'], 0, 16) ?>" crossorigin="anonymous" integrity="<?= htmlspecialchars($vendorScript, ENT_QUOTES) ?>" defer></script>
<script src="/assets/viewer-frame.js?v=<?= substr(hash_file('sha256', $assets . 'viewer-frame.js'), 0, 16) ?>" crossorigin="anonymous" integrity="<?= htmlspecialchars($frameScript, ENT_QUOTES) ?>" defer></script>
</head>
<body><div id="molecule"></div></body>
</html>
