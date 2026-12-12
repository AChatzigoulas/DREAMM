<?php
declare(strict_types=1);

function escape(mixed $value): string
{
    return htmlspecialchars((string) $value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

function privateDirectory(string $path): string
{
    if ($path === '') {
        throw new RuntimeException('Private application directory is unavailable.');
    }
    $root = realpath($path);
    $public = realpath(__DIR__ . '/../public');
    if ($root === false || !is_dir($root) || is_link($path) || $root === $public
        || str_starts_with($root, $public . DIRECTORY_SEPARATOR)) {
        throw new RuntimeException('Private application directory is unavailable.');
    }
    return $root;
}

function headersForApp(bool $viewer = false): void
{
    $frames = $viewer ? "; frame-src 'self'" : '';
    header("Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; media-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'$frames");
    header('X-Content-Type-Options: nosniff');
    header('Referrer-Policy: no-referrer');
    header('Permissions-Policy: geolocation=(), camera=(), microphone=()');
    header('X-Frame-Options: DENY');
    header('Cache-Control: no-store');
}

function openSession(bool $preview, string $root): void
{
    session_name($preview ? 'dreamm_preview' : '__Host-dreamm');
    ini_set('session.use_strict_mode', '1');
    ini_set('session.use_only_cookies', '1');
    session_save_path(privateDirectory($root . '/sessions'));
    session_set_cookie_params(['lifetime' => 0, 'path' => '/', 'secure' => !$preview,
        'httponly' => true, 'samesite' => 'Lax']);
    session_start();
    $_SESSION['secret'] ??= bin2hex(random_bytes(32));
    $_SESSION['jobs'] ??= [];
}

function csrf(): string
{
    return hash_hmac('sha256', 'csrf', $_SESSION['secret']);
}

function requireCsrf(array $post): void
{
    if (!hash_equals(csrf(), field($post, 'csrf'))) {
        throw new HttpError(403, 'The form expired. Open a fresh form and try again.');
    }
}

function stageUpload(string $root, string $capability, string $raw, string $sha, string $format = 'pdb'): string
{
    $directory = privateDirectory($root . '/uploads');
    $free = disk_free_space($directory);
    // The deployment reserves 5 GiB at the filesystem level; this is usable
    // space above that kernel-enforced reserve, not another 12 GiB floor.
    if ($free === false || $free < 67108864 + strlen($raw)) {
        throw new HttpError(503, 'Upload storage is temporarily full. Please try again later.');
    }
    $key = substr(hash_hmac('sha256', $sha, $capability), 0, 32);
    if (!in_array($format, ['pdb', 'mmcif'], true)) {
        throw new RuntimeException('Invalid upload format.');
    }
    $target = $directory . '/' . $key . ($format === 'mmcif' ? '.cif' : '.pdb');
    if (!is_file($target)) {
        $temp = tempnam($directory, 'incoming-');
        if ($temp === false || dirname($temp) !== $directory) {
            throw new RuntimeException('Private upload staging unavailable.');
        }
        try {
            if (file_put_contents($temp, $raw) !== strlen($raw) || !rename($temp, $target)) {
                throw new RuntimeException('Upload staging failed.');
            }
        } finally {
            if (is_file($temp)) {
                unlink($temp);
            }
        }
    }
    if (is_link($target) || lstat($target)['nlink'] !== 1 || hash_file('sha256', $target) !== $sha) {
        throw new RuntimeException('Upload integrity check failed.');
    }
    return $key;
}
