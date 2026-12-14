<?php
declare(strict_types=1);

function adminTime(mixed $value): string
{
    return is_numeric($value) ? gmdate('Y-m-d H:i:s', (int) $value) . ' UTC' : 'Unavailable';
}

function adminSeconds(mixed $value): string
{
    if (!is_numeric($value)) return 'Unavailable';
    return number_format((float) $value, 1) . ' s';
}

function adminBytes(mixed $value): string
{
    return is_numeric($value) ? number_format((float) $value / 1073741824, 2) . ' GiB' : 'Unavailable';
}

function adminLink(array $query, array $changes): string
{
    return '/admin/jobs?' . http_build_query([...$query, ...$changes]);
}

function adminChart(array $values, string $caption): void
{
    $max = max(1, ...array_values($values));
    echo '<details open><summary>' . escape($caption) . '</summary><div class="admin-chart" role="img" aria-label="' . escape($caption) . '">';
    foreach ($values as $label => $count) {
        echo '<div class="admin-bar"><span>' . escape($label) . '</span><meter min="0" max="' . $max . '" value="' . (int) $count . '">' . (int) $count . '</meter><strong>' . (int) $count . '</strong></div>';
    }
    if (!$values) echo '<p>No submissions in this range.</p>';
    echo '</div></details>';
}

function dispatchAdmin(string $path, CoordinatorQueue $queue, string $root, int $maxModels): void
{
    // REMOTE_USER comes from Apache authentication, never an HTTP header or query field.
    if (!is_string($_SERVER['REMOTE_USER'] ?? null) || $_SERVER['REMOTE_USER'] === '') {
        throw new HttpError(403, 'Administrative authentication is required.');
    }
    if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'GET') {
        header('Allow: GET'); throw new HttpError(405, 'Administration is read-only.');
    }
    unset($_GET['ui']);
    if (str_starts_with($path, '/admin/jobs/')) {
        dispatch($queue, $root, false, $maxModels, true);
        return;
    }
    if ($path === '/admin/system') {
        if ($_GET) throw new HttpError(400, 'This report takes no parameters.');
        render('admin-system', ['system' => $queue->administration('admin_system'), 'title' => 'System health', 'preview' => false]);
        return;
    }
    if ($path !== '/admin/jobs') throw new HttpError(404, 'Administration page not found.');
    if (array_diff(array_keys($_GET), ['period','start','end','state','order','page','csv'])
        || array_filter($_GET, static fn($v) => !is_string($v))) throw new HttpError(400, 'Invalid report parameters.');
    $period = $_GET['period'] ?? 'month';
    if (!in_array($period, ['day','week','month','year','all','custom'], true)) throw new HttpError(400, 'Choose a reporting period.');
    $options = ['period' => $period, 'state' => $_GET['state'] ?? '', 'order' => $_GET['order'] ?? 'desc',
        'page' => filter_var($_GET['page'] ?? '1', FILTER_VALIDATE_INT)];
    if (!in_array($options['state'], ['', 'queued','running','succeeded','failed','cancelled'], true)
        || !in_array($options['order'], ['asc','desc'], true) || !$options['page'] || $options['page'] > 100000) throw new HttpError(400, 'Invalid history filter.');
    if ($period === 'custom') {
        foreach (['start','end'] as $name) {
            $value = $_GET[$name] ?? '';
            $parsed = DateTimeImmutable::createFromFormat('!Y-m-d', $value, new DateTimeZone('UTC'));
            if (!$parsed || $parsed->format('Y-m-d') !== $value || $value < '1970-01-01' || $value > gmdate('Y-m-d')) throw new HttpError(400, 'Choose valid dates through today (UTC).');
            $options[$name] = $value;
        }
        if ($options['start'] > $options['end']) throw new HttpError(400, 'The start date must precede the end date.');
    }
    $report = $queue->administration('admin_jobs', $options);
    if (isset($_GET['csv'])) {
        if ($_GET['csv'] !== '1') throw new HttpError(400, 'Invalid export.');
        header('Content-Type: text/csv; charset=utf-8'); header('Content-Disposition: attachment; filename="dreamm-usage.csv"');
        $out = fopen('php://output', 'wb');
        fputcsv($out, ['Start (UTC)', 'End (UTC)', 'Group', 'Metric', 'Value'], ',', '"', '');
        $write = static function(string $group, string $metric, mixed $value) use ($out, $report): void {
            // Aggregate labels are fixed enums or ISO dates, never filenames or user text.
            fputcsv($out, [$report['start'], $report['end'], $group, $metric, $value], ',', '"', '');
        };
        $write('summary', 'submitted', $report['total']); $write('summary', 'success_fraction', $report['success_rate']);
        foreach (['counts','modes','formats','submission_types','failures','daily','monthly'] as $group) foreach ($report[$group] as $metric => $value) $write($group, $metric, $value);
        foreach (['execution','waiting'] as $group) foreach ($report[$group] as $metric => $value) $write($group, $metric, $value);
        fclose($out); return;
    }
    render('admin-jobs', ['report' => $report, 'query' => $options, 'title' => 'Jobs and usage', 'preview' => false]);
}
