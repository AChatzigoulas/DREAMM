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

    def test_upload_format_is_explicit_and_legacy_pdb_remains_valid(self):
        base={'mode':'M4','upload_id':'a'*32,'source_sha256':'b'*64,'source_model_count':2}
        c.validate(base)
        c.validate({**base,'source_format':'mmcif','source_model_count':None})
        c.validate({**base,'source_format':'mmcif'})
        for fmt,count in [('pdb',None),('mmcif',False),('other',2),('mmcif',20001)]:
            with self.assertRaises(ValueError):c.validate({**base,'source_format':fmt,'source_model_count':count})

    def test_admission_uses_two_slots_and_shared_ram_swap_capacity(self):
        job='a'*32
        self.assertEqual(c.admission_details(job)['code'],'disabled')
        (c.STATE/'scientific-admission.enabled').touch()
        with patch.object(c,'runtime_installed',return_value=True),patch.object(c.os.path,'ismount',return_value=True),\
                patch.object(c,'pool_state',return_value={'memory':13*1024**3,'swap':0,'memory_max':13*1024**3,
                    'swap_max':16*1024**3,'swap_free':18*1024**3,'host_available':2*1024**3,
                    'disk_available':300*1024**2,'disk_physical_free':6*1024**3}) as pool:
            self.assertEqual(c.admission_details(job)['code'],'ready')
            self.assertEqual(c.admission_details(job,running=1)['code'],'ready')
            self.assertEqual(c.admission_details(job,running=2)['code'],'worker_busy')
            pool.return_value['swap']=16*1024**3
            self.assertEqual(c.admission_details(job)['code'],'memory')
            pool.return_value['reclaimable']=1024**3
            self.assertEqual(c.admission_details(job)['code'],'ready')
            pool.return_value['reclaimable']=0
            pool.return_value['swap']=0;pool.return_value['disk_available']=255*1024**2
            self.assertEqual(c.admission_details(job)['code'],'storage')

    def test_atomic_claims_never_exceed_two_or_duplicate_an_attempt(self):
        jobs=[]
        for key in ('1','2','3'):
            self.key=key*32;jobs.append(self.submit({'mode':'M1','structure_id':'1RLW','auth_chains':[]})['id'])
        with c.connect() as db:rows=[db.execute('SELECT * FROM jobs WHERE id=?',(j,)).fetchone() for j in jobs]
        self.assertIsNotNone(c.claim(rows[0]));self.assertIsNone(c.claim(rows[0]))
        self.assertIsNotNone(c.claim(rows[1]));self.assertIsNone(c.claim(rows[2]))
        with c.connect() as db:db.execute("UPDATE jobs SET state='failed' WHERE id=?",(jobs[0],))
        self.assertIsNotNone(c.claim(rows[2]))

    def test_public_validation_failure_is_bounded_and_never_follows_a_link(self):
        root=Path(self.tmp.name);path=root/'upload-inspection.json'
        path.write_text(json.dumps({'ok':False,'detail':'SOURCE_INVALID: missing atom-site fields'}))
        self.assertIn('missing atom-site fields',c.upload_failure(root))
        path.write_bytes(b'x'*4097);self.assertIsNone(c.upload_failure(root))
        path.unlink();path.symlink_to(root/'queue.sqlite')
        with self.assertRaises(OSError):c.upload_failure(root)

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
