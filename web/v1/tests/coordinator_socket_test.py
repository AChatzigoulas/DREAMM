"""Real AF_UNIX transport and PHP client against a bounded local fake peer."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import tempfile
from threading import Thread


SCHEMA = "dreamm-web-queue/1"
ID = "d" * 32
TOKEN = "c" * 64
REQUEST = "b" * 32
WEB = Path(__file__).resolve().parents[1]


def run(php):
    seen, errors = [], []
    responses = iter([
        {"id": ID},
        {"job": {"id": ID, "mode": "M5", "state": "running", "queue_position": None}},
        {"error": "not_found"},
        {"error": "conflict"},
        {"job": {"id": "e" * 32, "mode": "M5", "state": "succeeded"}},
        b'{"schema":"dreamm-web-queue/1","job":' + b'x' * 262145 + b'\n',
        {"report": {"total": 3, "ip_analytics_enabled": False}},
        {"system": {"checked_at": 1700000000}},
        {"job": {"id": ID, "mode": "M1", "state": "succeeded"}},
        {"error": "not_found"},
        {"job": {"id": "e" * 32}},
    ])
    with tempfile.TemporaryDirectory(prefix="dreamm-uds-") as directory, socket.socket(socket.AF_UNIX) as server:
        path = str(Path(directory) / "queue.sock")
        server.bind(path)
        server.listen()
        server.settimeout(10)

        def fake():
            try:
                for value in responses:
                    conn, _ = server.accept()
                    with conn, conn.makefile("rb") as stream:
                        conn.settimeout(4)
                        raw = stream.readline(16384)
                        assert raw.endswith(b"\n")
                        seen.append(json.loads(raw))
                        reply = value if isinstance(value, bytes) else json.dumps({"schema": SCHEMA, **value}).encode() + b"\n"
                        try:
                            conn.sendall(reply)
                        except BrokenPipeError:
                            if not isinstance(value, bytes):
                                raise
            except BaseException as error:
                errors.append(error)

        worker = Thread(target=fake, daemon=True)
        worker.start()
        script = """require $argv[1];
        $q = new CoordinatorQueue($argv[2]);
        $c = $argv[3]; $r = $argv[4]; $id = $argv[5];
        $spec = ['mode'=>'M5', 'structure_id'=>'1RLW', 'auth_chains'=>['A'], 'n_additional'=>2];
        $output = [$q->submit($spec, $c, $r), $q->status($id, $c), $q->status($id, str_repeat('a', 64))];
        try { $q->submit($spec, $c, $r); } catch (QueueConflict) { $output[] = 'conflict'; }
        for ($i = 0; $i < 2; $i++) {
            try { $q->status($id, $c); } catch (QueueUnavailable) { $output[] = 'closed'; }
        }
        try { $q->administration('admin_jobs'); } catch (QueueUnavailable) { $output[] = 'admin-denied'; }
        $_SERVER['REMOTE_USER'] = 'administrator';
        $output[] = $q->administration('admin_jobs', ['period'=>'month']);
        $output[] = $q->administration('admin_system');
        try { $q->administration('reboot'); } catch (QueueUnavailable) { $output[] = 'action-denied'; }
        $output[] = $q->administration('admin_status', ['id'=>$id]);
        $output[] = $q->administration('admin_status', ['id'=>$id]);
        try { $q->administration('admin_status', ['id'=>$id]); } catch (QueueUnavailable) { $output[] = 'wrong-admin-id'; }
        unset($_SERVER['REMOTE_USER']);
        try { $q->administration('admin_status', ['id'=>$id]); } catch (QueueUnavailable) { $output[] = 'admin-navigation-denied'; }
        echo json_encode($output, JSON_THROW_ON_ERROR);
        """
        process = subprocess.run([php, "-n", "-r", script, str(WEB / "app/Queue.php"), path, TOKEN, REQUEST, ID],
                                 capture_output=True, check=True, timeout=20)
        worker.join(timeout=12)
        assert not worker.is_alive() and not errors, errors
    data = json.loads(process.stdout)
    assert data == [ID, {"id": ID, "mode": "M5", "state": "running", "queue_position": None}, None,
                    "conflict", "closed", "closed", "admin-denied",
                    {"total": 3, "ip_analytics_enabled": False}, {"checked_at": 1700000000}, "action-denied",
                    {"id":ID,"mode":"M1","state":"succeeded"}, [], "wrong-admin-id", "admin-navigation-denied"], data
    spec = {"mode": "M5", "structure_id": "1RLW", "auth_chains": ["A"], "n_additional": 2}
    assert seen[0] == seen[3] == {"schema": SCHEMA, "operation": "submit", "spec": spec,
                                 "capability": TOKEN, "request": REQUEST}
    assert seen[1] == seen[4] == seen[5] == {"schema": SCHEMA, "operation": "status", "id": ID, "capability": TOKEN}
    assert seen[2] == {**seen[1], "capability": "a" * 64}
    assert seen[6] == {"schema":SCHEMA,"operation":"admin_jobs","options":{"period":"month"}}
    assert seen[7] == {"schema":SCHEMA,"operation":"admin_system"}
    assert all(value=={"schema":SCHEMA,"operation":"admin_status","id":ID} for value in seen[8:])
    print("Unix socket: 11 exchanges passed; admin navigation requires REMOTE_USER; missing/wrong IDs fail closed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("php")
    run(parser.parse_args().php)
