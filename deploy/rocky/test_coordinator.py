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

    def test_stage_reports_only_current_concurrent_processes(self):
        hh=['/p/bin/hhblits','-cpu','15'];jar=['/j/bin/java','-jar','ProtDCal.jar']
        main='Conservation — HHblits search';descriptors='ProtDCal — Descriptor calculation'
        self.assertEqual(c.stage_for_commands([jar,hh,jar]),main+'\n'+descriptors)
        self.assertEqual(c.stage_for_commands([hh]),main)
        self.assertEqual(c.stage_for_commands([jar]),descriptors)
        self.assertEqual(c.stage_for_commands([]),'Scientific workflow')

    def test_surface_depth_and_descriptors_follow_current_activity(self):
        python=['/p/bin/python3.14','-I','-S','-B','-c','scientific_main()']
        jar=['/j/bin/java','-jar','ProtDCal.jar']
        depth='Feature extraction — Surface depth calculation'
        descriptors='ProtDCal — Descriptor calculation'
        self.assertEqual(c.stage_for_commands([python,jar],['dreamm-depth','java']),depth+'\n'+descriptors)
        self.assertEqual(c.stage_for_commands([python],['dreamm-depth']),depth)
        self.assertEqual(c.stage_for_commands([python,jar],['MainThread','java']),descriptors)
        self.assertEqual(c.stage_for_commands([python],['python3.14']),'Scientific workflow')
        self.assertEqual(c.stage_for_commands([]),'Scientific workflow')

    def test_python_descriptor_kernel_is_recognized_explicitly(self):
        kernel=['/p/bin/python3.14','-I','-S','-B','/p/compiled/wclq.py','input.pdb']
        depth='Feature extraction — Surface depth calculation'
        descriptors='ProtDCal — Descriptor calculation'
        self.assertEqual(c.stage_for_commands([kernel]),descriptors)
        self.assertEqual(c.stage_for_commands([kernel],['dreamm-depth']),depth+'\n'+descriptors)
        self.assertEqual(c.stage_for_commands([['python3.14','-c','pass','wclq.py']]),'Scientific workflow')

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
        self.assertEqual(self.submit({**spec,'original_filename':'renamed.pdb'}),first)
        self.assertEqual(self.submit({**spec,'structure_id':'1PGA'}),{'error':'conflict'})
        self.assertEqual(self.status(first['id'],'c'*64),{'error':'not_found'})
        self.assertEqual(self.status(first['id'])['job']['queue_position'],1)
        self.assertEqual(self.status(first['id'])['job']['state'],'queued')

    def test_admin_status_is_distinct_from_user_capabilities_and_expires_with_job(self):
        job=self.submit({'mode':'M1','structure_id':'1RLW','auth_chains':[]})['id']
        self.assertEqual(self.status(job,'c'*64),{'error':'not_found'})
        body={'schema':c.SCHEMA,'operation':'admin_status','id':job}
        result=c.request(body);self.assertEqual(result['job']['id'],job)
        self.assertNotIn('capability',json.dumps(result));self.assertNotIn('request',result['job'])
        for invalid in ({**body,'capability':self.cap}, {'schema':c.SCHEMA,'operation':'status','id':job,'administrator':True}):
            with self.assertRaises(ValueError):c.request(invalid)
        self.assertEqual(c.request({**body,'id':'../secret'}),{'error':'not_found'})
        with c.connect() as db:db.execute('DELETE FROM jobs WHERE id=?',(job,))
        self.assertEqual(c.request(body),{'error':'not_found'})

    def test_upload_must_bind_to_the_submission_capability(self):
        sha='d'*64
        upload=hmac.new(self.cap.encode(),sha.encode(),hashlib.sha256).hexdigest()[:32]
        spec={'mode':'M2','upload_id':upload,'source_sha256':sha,'source_model_count':2}
        self.assertIn('id',self.submit(spec))
        with self.assertRaisesRegex(ValueError,'capability mismatch'):
            self.submit(spec,'c'*64)
        with self.assertRaises(ValueError):
            self.submit({**spec,'upload_id':'../source'})

    def test_filename_is_optional_private_display_metadata(self):
        sha='d'*64;upload=hmac.new(self.cap.encode(),sha.encode(),hashlib.sha256).hexdigest()[:32]
        spec={'mode':'M2','upload_id':upload,'source_sha256':sha,'source_model_count':1,'original_filename':'protein <A & B>.pdb'}
        first=self.submit(spec)
        self.assertEqual(self.submit(spec),first)
        self.assertEqual(self.status(first['id'])['job']['original_filename'],spec['original_filename'])
        self.assertEqual(self.status(first['id'],'c'*64),{'error':'not_found'})
        for bad in ('../protein.pdb','C:\\private.pdb','bad\nname.pdb','x'*101,'\ud800'):
            with self.assertRaises(ValueError):c.validate({**spec,'original_filename':bad})

    def test_failure_messages_are_fixed_and_never_return_log_paths(self):
        folder=c.STATE/'private-job';path=folder/'output/reference-attempt/worker.stderr';path.parent.mkdir(parents=True)
        path.write_text('Traceback: /private/scientific/file\nM1Error: CHARGE_MAPPING_UNPROVEN: private details\n')
        message=c.preparation_failure(folder)
        self.assertIn('Charge calculation',message)
        self.assertNotIn('/private',message)
        self.assertNotIn('Traceback',message)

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
        path.write_text(json.dumps({'ok':False,'code':'SOURCE_INVALID','detail':'missing atom-site fields'}))
        self.assertIn('Check the PDB/mmCIF',c.upload_failure(root))
        path.write_text(json.dumps({'ok':False,'detail':'/private/path/secret\nTraceback: internal error'}))
        self.assertNotIn('/private',c.upload_failure(root))
        self.assertIn('administrator',c.upload_failure(root))
        path.write_bytes(b'x'*4097);self.assertIsNone(c.upload_failure(root))
        path.unlink();path.symlink_to(root/'queue.sqlite')
        with self.assertRaises(OSError):c.upload_failure(root)

    def test_preparation_diagnostic_exposes_only_actionable_input_guidance(self):
        root=Path(self.tmp.name)
        path=root/'output/attempt/failed-artifacts/scientific/preparation.stderr'
        path.parent.mkdir(parents=True)
        path.write_text('/private/path\nRuntimeError: Found an unrecognized bond between SER HN and LYS\n')
        message=c.preparation_failure(root)
        self.assertIn('element annotations',message)
        self.assertNotIn('/private',message)
        path.write_text('Some unrelated runtime failure')
        self.assertIsNone(c.preparation_failure(root))

    def test_ensemble_recovery_is_fenced_and_preserves_the_previous_attempt(self):
        root=Path(self.tmp.name);jobs=root/'jobs';jobs.mkdir();job='3'*32;old_attempt='4'*32
        directory=jobs/job;directory.mkdir();spec={'mode':'M5','structure_id':'5BZZ','auth_chains':['A'],'n_additional':50}
        source=b'data_5BZZ\n';(directory/'source.cif').write_bytes(source)
        (directory/'job.json').write_text(json.dumps({'spec':spec,'attempt':old_attempt,'source':'source.cif','sha256':hashlib.sha256(source).hexdigest()}))
        (directory/'generation-checkpoint').mkdir()
        (directory/'generation-checkpoint/checkpoint.json').write_bytes(b'prior exported checkpoint')
        values={
            'output/attempt/run.json':b'{"original":"run"}',
            'output/reference/checkpoint.json':b'{"original":"reference"}',
            'output/attempt/failed-artifacts/generation/generation-checkpoint.json':b'{"complete":true}'}
        for name,raw in values.items():
            p=directory/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        plan={'kind':'ensemble','prior_job_attempt':old_attempt,
              'prior_run_sha256':hashlib.sha256(values['output/attempt/run.json']).hexdigest(),
              'reference_sha256':hashlib.sha256(values['output/reference/checkpoint.json']).hexdigest(),
              'generation_result_sha256':hashlib.sha256(values['output/attempt/failed-artifacts/generation/generation-checkpoint.json']).hexdigest()}
        recovery=root/'recoveries';recovery.mkdir();authorization=recovery/(job+'.json')
        authorization.write_text(json.dumps(plan));authorization.chmod(0o600)
        def copy_receipt(source,target):Path(target).write_bytes(b'{}')
        original_fstat=c.os.fstat
        def root_stat(fd):
            # Emulate only the privileged authorization file's owner.
            info=original_fstat(fd)
            from types import SimpleNamespace
            return SimpleNamespace(st_mode=info.st_mode,st_uid=0,st_size=info.st_size)
        with patch.object(c,'JOBS',jobs),patch.object(c,'qualification_jobs',return_value={}),patch.object(c.os,'fstat',side_effect=root_stat),patch.object(c.shutil,'copyfile',side_effect=copy_receipt):
            authorization.write_text(json.dumps({**plan,'reference_sha256':'0'*64}));authorization.chmod(0o600)
            with self.assertRaisesRegex(ValueError,'checkpoint identity'):
                c.prepare({'id':job,'spec':json.dumps(spec)},'5'*32)
            self.assertTrue((directory/'output').is_dir())
            authorization.write_text(json.dumps(plan));authorization.chmod(0o600)
            prepared=c.prepare({'id':job,'spec':json.dumps(spec)},'5'*32)
        payload=json.loads((prepared/'job.json').read_bytes())
        self.assertEqual(payload['resume_ensemble'],plan)
        self.assertEqual((prepared/'source.cif').read_bytes(),source)
        self.assertFalse((prepared/'output').exists())
        self.assertFalse((prepared/'generation-checkpoint').exists())
        self.assertEqual((prepared/'recovery-history'/old_attempt/'generation-checkpoint/checkpoint.json').read_bytes(),b'prior exported checkpoint')
        for name,raw in values.items():
            self.assertEqual((prepared/'recovery-history'/old_attempt/name).read_bytes(),raw)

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
