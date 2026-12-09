<?php
declare(strict_types=1);
require __DIR__ . '/../app/Application.php';

function check(bool $value): void {
    if (!$value) throw new RuntimeException('Presentation policy regression');
}
$_SESSION = ['presentation' => 'modern'];
$_GET = ['ui' => 'modern'];
$_SERVER = ['HTTP_REMOTE_USER' => 'client-supplied'];
putenv('DREAMM_PREVIEW=0');
check(presentation() === 'classic');
try { selectPresentation(); throw new RuntimeException('Anonymous Modern access'); }
catch (HttpError $error) { check($error->status === 403); }
$_SERVER['REMOTE_USER'] = 'apache-authenticated';
selectPresentation();
check(presentation() === 'modern');
check(appUrl('/?mode=M3#workflow') === '/?mode=M3&ui=modern#workflow');
$_GET = [];
check(presentation() === 'classic');
check(appUrl('/jobs/example') === '/jobs/example');
$_GET = ['ui' => 'modern'];
unset($_SERVER['REMOTE_USER']);
putenv('DREAMM_PREVIEW=1');
check(presentation() === 'modern');
foreach (['', '../views', ['modern']] as $invalid) {
    $_GET = ['ui' => $invalid];
    try { selectPresentation(); throw new RuntimeException('Unvalidated presentation'); }
    catch (HttpError $error) { check($error->status === 400); }
}
echo "Presentation policy: PASS\n";
