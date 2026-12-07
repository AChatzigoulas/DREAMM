"""Focused queue authorization, idempotency and restart fencing checks."""
import hashlib
import hmac
import json
from pathlib import Path
import tempfile
import socket
import unittest
from unittest.mock import patch
import coordinator as c


class Contract(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher=patch.object(c,'STATE',Path(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        c.initialize()
        self.cap='a'*64
        self.key='b'*32

    def submit(self,spec,cap=None):
        return c.request({'schema':c.SCHEMA,'operation':'submit','spec':spec,
                          'capability':cap or self.cap,'request':self.key})

    def status(self,job,cap=None):
        return c.request({'schema':c.SCHEMA,'operation':'status','id':job,'capability':cap or self.cap})

    def test_stage_reports_executable_not_timeout_argument(self):
        self.assertEqual(c.stage_for_commands([['/usr/bin/python3','run','--stage-timeout','hhblits=14400']]),'Scientific workflow')
        self.assertEqual(c.stage_for_commands([['/p/bin/hhblits','-cpu','15']]),'Conservation — HHblits search')
        self.assertEqual(c.stage_for_commands([['/p/bin/mkdssp','prepared.pdb']]),'DSSP secondary structure')

    def test_closed_general_admission_selects_only_named_qualification_job(self):
        first=self.submit({'mode':'M1','structure_id':'1RLW','auth_chains':[]})
        self.key='d'*32
        second=self.submit({'mode':'M1','structure_id':'1PGA','auth_chains':[]})
        with c.connect() as db:
            self.assertIsNone(c.queued_candidate(db,{}))
            self.assertEqual(c.queued_candidate(db,{second['id']:{}})['id'],second['id'])
            self.assertEqual(c.queued_candidate(db,None)['id'],first['id'])

    def test_authorization_and_idempotency_with_conflicting_inputs(self):
        spec={'mode':'M1','structure_id':'1RLW','auth_chains':['A']}
        first=self.submit(spec)
        self.assertEqual(self.submit(spec),first)
        self.assertEqual(self.submit({**spec,'structure_id':'1PGA'}),{'error':'conflict'})
        self.assertEqual(self.status(first['id'],'c'*64),{'error':'not_found'})
        self.assertEqual(self.status(first['id'])['job']['queue_position'],1)
        self.assertEqual(self.status(first['id'])['job']['state'],'queued')

    def test_upload_must_bind_to_the_submission_capability(self):
        sha='d'*64
        upload=hmac.new(self.cap.encode(),sha.encode(),hashlib.sha256).hexdigest()[:32]
        spec={'mode':'M2','upload_id':upload,'source_sha256':sha,'source_model_count':2}
        self.assertIn('id',self.submit(spec))
        with self.assertRaisesRegex(ValueError,'capability mismatch'):
            self.submit(spec,'c'*64)
        with self.assertRaises(ValueError):
            self.submit({**spec,'upload_id':'../source'})

    def test_five_mode_boundaries_and_no_command_or_path_injection(self):
        for mode in ('M1','M3','M5'):
            spec={'mode':mode,'structure_id':'2KS4','auth_chains':[]}
            if mode=='M5':spec['n_additional']=1
            c.validate(spec)
        for count in (0,51,True):
            with self.assertRaises(ValueError):
                c.validate({'mode':'M5','structure_id':'1RLW','auth_chains':[],'n_additional':count})
        for extra in ('command','path','timeout','runtime'):
            with self.assertRaises(ValueError):
                c.validate({'mode':'M1','structure_id':'1RLW','auth_chains':[],extra:'/tmp/untrusted'})

    def test_restart_stops_previous_attempt_before_failing_it(self):
        job=self.submit({'mode':'M3','structure_id':'2KS4','auth_chains':[]})['id']
        with c.connect() as db:
            db.execute("UPDATE jobs SET state='running',attempt=? WHERE id=?",('f'*32,job))
        with patch.object(c,'stop_unit') as stopped:
            c.initialize()
        stopped.assert_called_once_with(job)
        self.assertEqual(self.status(job)['job']['state'],'failed')
        self.assertIn('retained checkpoints',self.status(job)['job']['failure'])

    def test_disconnect_and_invalid_requests_do_not_terminate_the_listener(self):
        for raw in (b'',b'not-json\n',b'{}\n'):
            server,client=socket.socketpair()
            try:
                if raw:client.sendall(raw)
                client.shutdown(socket.SHUT_WR)
                c.serve_connection(server)
                if raw:
                    self.assertEqual(json.loads(client.recv(4096))['error'],'invalid_request')
            finally:
                server.close();client.close()
        server,client=socket.socketpair()
        try:
            client.sendall(json.dumps({'schema':c.SCHEMA,'operation':'status','id':'0'*32,
                                      'capability':'0'*64}).encode()+b'\n')
            client.close()
            c.serve_connection(server)
        finally:
            server.close();client.close()


if __name__=='__main__':
    unittest.main()
