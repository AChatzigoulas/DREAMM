<?php
declare(strict_types=1);

final class ResultFiles
{
    public const TYPES = [
        'pdb' => 'chemical/x-pdb', 'cif' => 'chemical/x-mmcif', 'pqr' => 'text/plain',
        'csv' => 'text/csv', 'tsv' => 'text/tab-separated-values', 'pml' => 'text/plain',
        'txt' => 'text/plain', 'json' => 'application/json', 'zip' => 'application/zip',
        'xlsx' => 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'pdf' => 'application/pdf', 'mp4' => 'video/mp4',
    ];
    private array $manifest;

    public function __construct(private readonly string $root)
    {
        $manifest = $root . '/manifest.json';
        if (is_link($manifest) || !is_file($manifest) || filesize($manifest) > 262144) {
            throw new HttpError(404, 'The publication manifest is unavailable.');
        }
        $data = json_decode(file_get_contents($manifest), true, 24, JSON_THROW_ON_ERROR);
        if (($data['schema'] ?? null) !== 'dreamm-web-result/1' || !is_array($data['artifacts'] ?? null)) {
            throw new RuntimeException('Invalid result manifest.');
        }
        $this->manifest = $data;
    }

    public function summary(): array
    {
        return $this->manifest['summary'] ?? [];
    }

    public function items(): array
    {
        return $this->manifest['artifacts'];
    }

    private function locate(string $id): array
    {
        $item = $this->items()[$id] ?? null;
        $name = $item['name'] ?? null;
        if (!is_string($name) || !preg_match('/^[A-Za-z0-9][A-Za-z0-9_.-]{0,110}$/D', $name)
            || str_contains($name, '..') || !isset(self::TYPES[strtolower(pathinfo($name, PATHINFO_EXTENSION))])
            || !is_int($item['bytes'] ?? null) || $item['bytes'] < 0 || $item['bytes'] >= PHP_INT_MAX
            || !is_string($item['sha256'] ?? null) || !preg_match('/^[a-f0-9]{64}$/D', $item['sha256'])) {
            throw new HttpError(404, 'That export is unavailable.');
        }
        $path = $this->root . '/' . $name;
        $before = @lstat($path);
        if ($before === false || ($before['mode'] & 0170000) !== 0100000 || $before['nlink'] !== 1
            || is_link($path) || realpath($path) !== realpath($this->root) . DIRECTORY_SEPARATOR . $name
            || $before['size'] !== $item['bytes']) {
            throw new HttpError(404, 'That export is unavailable.');
        }
        return [$item, $path, $before];
    }

    public function ready(): bool
    {
        // Publication bytes were verified by the broker. Polling checks the
        // complete file inventory without repeatedly hashing large archives.
        if (!$this->items()) return false;
        try {
            foreach ($this->items() as $id => $item) $this->locate((string) $id);
            return true;
        } catch (HttpError | TypeError) {
            return false;
        }
    }

    public function open(string $id): array
    {
        [$item, $path, $before] = $this->locate($id);
        $stream = @fopen($path, 'rb');
        if ($stream === false) {
            throw new HttpError(404, 'That export is unavailable.');
        }
        $opened = fstat($stream);
        if ($opened['ino'] !== $before['ino'] || $opened['dev'] !== $before['dev'] || $opened['size'] !== $item['bytes']) {
            fclose($stream);
            throw new HttpError(404, 'That export is unavailable.');
        }
        $hash = hash_init('sha256');
        $count = hash_update_stream($hash, $stream, $item['bytes'] + 1);
        if ($count !== $item['bytes'] || !hash_equals($item['sha256'], hash_final($hash)) || !rewind($stream)) {
            fclose($stream);
            throw new HttpError(404, 'That export did not pass its integrity check.');
        }
        return [$item, $stream];
    }

    public function table(string $id, int $limit = 150): array
    {
        $item = $this->items()[$id] ?? [];
        if (($item['bytes'] ?? PHP_INT_MAX) > 8 * 1024 * 1024 || !in_array($item['role'] ?? '', ['membrane', 'pockets', 'sites', 'essa', 'conservation'], true)) {
            return [];
        }
        [$item, $stream] = $this->open($id);
        $separator = str_ends_with($item['name'], '.tsv') ? "\t" : ',';
        try {
            $head = fgetcsv($stream, 0, $separator, '"', '');
            if (!is_array($head) || count($head) > 64) {
                return [];
            }
            $rows = [];
            $total = 0;
            while (($row = fgetcsv($stream, 0, $separator, '"', '')) !== false) {
                if (count($row) === count($head) && $row !== [null]) {
                    ++$total;
                    if (count($rows) < $limit) $rows[] = $row;
                }
            }
            return ['head' => $head, 'rows' => $rows, 'total_rows' => $total, 'truncated' => $total > $limit];
        } finally {
            fclose($stream);
        }
    }
}
