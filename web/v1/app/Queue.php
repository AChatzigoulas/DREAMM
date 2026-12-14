<?php
declare(strict_types=1);

interface JobQueue
{
    public function submit(array $spec, string $capability, string $request): string;
    public function status(string $id, string $capability): ?array;
}

final class QueueUnavailable extends RuntimeException {}
final class QueueConflict extends RuntimeException {}

final class CoordinatorQueue implements JobQueue
{
    public function __construct(private readonly string $socket) {}

    private function call(string $operation, array $data): array
    {
        if ($this->socket === '' || !str_starts_with($this->socket, '/') || str_contains($this->socket, "\0")) {
            throw new QueueUnavailable();
        }
        $stream = @stream_socket_client('unix://' . $this->socket, $error, $message, 2);
        if (!is_resource($stream)) {
            error_log('DREAMM coordinator connection failed, errno=' . (int) $error);
            throw new QueueUnavailable();
        }
        try {
            stream_set_timeout($stream, 3);
            $request = json_encode(['schema' => 'dreamm-web-queue/1', 'operation' => $operation, ...$data], JSON_THROW_ON_ERROR) . "\n";
            if (fwrite($stream, $request) !== strlen($request)) {
                throw new QueueUnavailable();
            }
            $line = fgets($stream, 262145);
            if ($line === false || !str_ends_with($line, "\n") || stream_get_meta_data($stream)['timed_out']) {
                throw new QueueUnavailable();
            }
            $reply = json_decode($line, true, 32, JSON_THROW_ON_ERROR);
            if (!is_array($reply) || ($reply['schema'] ?? null) !== 'dreamm-web-queue/1') {
                throw new QueueUnavailable();
            }
            return $reply;
        } catch (JsonException $error) {
            throw new QueueUnavailable(previous: $error);
        } finally {
            fclose($stream);
        }
    }

    public function submit(array $spec, string $capability, string $request): string
    {
        $reply = $this->call('submit', compact('spec', 'capability', 'request'));
        if (($reply['error'] ?? null) === 'conflict') {
            throw new QueueConflict();
        }
        if (!jobId($reply['id'] ?? null)) {
            error_log('DREAMM coordinator rejected submission response');
            throw new QueueUnavailable();
        }
        return $reply['id'];
    }

    public function status(string $id, string $capability): ?array
    {
        $reply = $this->call('status', compact('id', 'capability'));
        if (($reply['error'] ?? null) === 'not_found') {
            return null;
        }
        if (!is_array($reply['job'] ?? null) || ($reply['job']['id'] ?? null) !== $id) {
            throw new QueueUnavailable();
        }
        return $reply['job'];
    }

    public function administration(string $operation, array $options = []): array
    {
        if (!is_string($_SERVER['REMOTE_USER'] ?? null) || $_SERVER['REMOTE_USER'] === '') {
            throw new QueueUnavailable();
        }
        if (!in_array($operation, ['admin_jobs', 'admin_system', 'admin_status'], true)) throw new QueueUnavailable();
        if ($operation === 'admin_status' && (array_keys($options) !== ['id'] || !jobId($options['id']))) throw new QueueUnavailable();
        $reply = $this->call($operation, $operation === 'admin_jobs' ? ['options' => $options] : ($operation === 'admin_status' ? $options : []));
        if ($operation === 'admin_status' && ($reply['error'] ?? null) === 'not_found') return [];
        $key = match ($operation) { 'admin_jobs' => 'report', 'admin_system' => 'system', default => 'job' };
        if (!is_array($reply[$key] ?? null)) throw new QueueUnavailable();
        if ($operation === 'admin_status' && ($reply['job']['id'] ?? null) !== $options['id']) throw new QueueUnavailable();
        return $reply[$key];
    }
}

function jobId(mixed $id): bool
{
    return is_string($id) && preg_match('/^[a-f0-9]{32}$/D', $id) === 1;
}

final class PreviewQueue implements JobQueue
{
    private PDO $db;

    public function __construct(string $root)
    {
        if (!is_file($root . '/preview.sqlite') || is_link($root . '/preview.sqlite')) {
            throw new QueueUnavailable();
        }
        $this->db = new PDO('sqlite:' . $root . '/preview.sqlite', options: [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
        $this->db->exec('PRAGMA busy_timeout=2000');
    }

    public function submit(array $spec, string $capability, string $request): string
    {
        $body = json_encode($spec, JSON_THROW_ON_ERROR);
        $sample = match ($spec['mode']) {
            'M1', 'M2' => 'reference',
            'M3', 'M4' => 'ensemble',
            'M5' => match ($spec['preview_sample'] ?? null) {
                '3RUK' => 'generated-3ruk', 'O95425-2' => 'generated-af', default => 'generated',
            },
        };
        if (!($spec['preview_sample'] ?? false)) {
            $sample = null;
        }
        $access = hash('sha256', $capability);
        $key = hash('sha256', $request);
        $state = $sample === null ? 'queued' : 'succeeded';
        $query = $this->db->prepare('INSERT INTO preview VALUES (?,?,?,?,?,?,?) ON CONFLICT(access_hash,request_hash) DO NOTHING');
        $query->execute([bin2hex(random_bytes(16)), $access, $key, $body, time(), $state, $sample]);
        $query = $this->db->prepare('SELECT id,spec FROM preview WHERE access_hash=? AND request_hash=?');
        $query->execute([$access, $key]);
        $row = $query->fetch(PDO::FETCH_ASSOC);
        $previous = $row ? json_decode($row['spec'], true, 16, JSON_THROW_ON_ERROR) : [];
        $current = $spec;
        unset($previous['original_filename'], $current['original_filename']);
        ksort($previous); ksort($current);
        if (!$row || $previous !== $current) {
            throw new QueueConflict();
        }
        return $row['id'];
    }

    public function status(string $id, string $capability): ?array
    {
        $query = $this->db->prepare('SELECT * FROM preview WHERE id=? AND access_hash=?');
        $query->execute([$id, hash('sha256', $capability)]);
        $row = $query->fetch(PDO::FETCH_ASSOC);
        if (!$row) {
            return null;
        }
        $spec = json_decode($row['spec'], true, 16, JSON_THROW_ON_ERROR);
        return ['id' => $id, 'mode' => $spec['mode'], 'structure_id' => $spec['structure_id'] ?? null,
            'original_filename' => $spec['original_filename'] ?? null,
            'state' => $row['state'], 'created_at' => (int) $row['created'],
            'finished_at' => $row['sample'] === null ? null : (int) $row['created'],
            'stage' => null, 'queue_position' => null, 'sample' => $row['sample'],
            'warnings' => $row['sample'] === null ? ['Preview only. No scientific worker is connected.'] : []];
    }
}
