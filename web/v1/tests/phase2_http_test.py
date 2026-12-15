"""Phase 2 HTTP behavior only; frozen examples and queued mocks, no science."""
from contextlib import closing
import hashlib,json,re,sqlite3,unittest
from urllib.request import Request
from urllib.error import HTTPError
from http_test import Client,HttpTests

class Phase2HttpTests(unittest.TestCase):
    setUp=HttpTests.setUp
    submitted=HttpTests.submitted
    job=HttpTests.job

    def test_non_ascii_accessions_and_private_filename_display(self):
        for mode in ('M1','M3','M5'):
            body=self.client.form(mode)|{'structure_id':'3ΗΙΖ'}
            if mode=='M5':body['n_additional']='2'
            code,_,page=self.client.call('/submit',body)
            self.assertEqual(code,422);self.assertIn(b'PDB ID contains non-English characters',page)
        raw=(self.root/'fixtures/reference/1RLW-prepared.pdb').read_bytes()
        for mode in ('M2','M4'):
            name='protein <A & B>.pdb'
            path=self.submitted('/submit',self.client.form(mode),{'structure':(name,raw)})
            self.assertEqual(self.job(path)['original_filename'],name)
            page=self.client.call(path)[2]
            self.assertIn(b'protein &lt;A &amp; B&gt;.pdb',page);self.assertNotIn(b'protein <A & B>',page)
            key=re.search(rb'<code>([a-f0-9.]+)</code>',page)[1].decode();other=Client(self.base)
            self.assertEqual(other.call(path+'/status')[0],404)
            page=other.call('/recover')[2];csrf=re.search(rb'name="csrf" value="([a-f0-9]+)"',page)[1].decode()
            self.assertEqual(other.call('/recover',{'key':key,'csrf':csrf})[0],303)
            self.assertEqual(json.loads(other.call(path+'/status')[2])['original_filename'],name)
            with closing(sqlite3.connect(self.root/'preview.sqlite')) as db:
                db.execute("UPDATE preview SET state='succeeded',sample=? WHERE id=?",('reference' if mode=='M2' else 'ensemble',path.split('/')[-1]));db.commit()
            page=self.client.call(path+'/results')[2]
            self.assertIn(b'protein &lt;A &amp; B&gt;.pdb',page)
            self.assertRegex(page,rb'<title>[^<]+protein &lt;A &amp; B&gt;.pdb')

    def test_failed_job_support_is_actionable(self):
        path=self.submitted('/submit',self.client.form()|{'structure_id':'1RLW'})
        with closing(sqlite3.connect(self.root/'preview.sqlite')) as db:
            db.execute("UPDATE preview SET state='failed' WHERE id=?",(path.split('/')[-1],));db.commit()
        page=self.client.call(path)[2]
        for text in (b'mailto:achatzig@bioacademy.gr',b'provided you are able to share it',b'data-job-id',b'Please contact support with the Job ID'):
            self.assertIn(text,page)
        self.assertNotIn(b'data-failure-support hidden',page);self.assertFalse(self.job(path)['results_ready'])

    def test_inline_manual_video_and_byte_ranges(self):
        resources=self.root/'resources';resources.mkdir(mode=0o700,exist_ok=True)
        content={'manual':('manual.pdf',b'%PDF-1.4\n'+b'manual text'*20),'video':('tutorial.mp4',bytes(range(256))*8),
                 'compounds':('PMP_modulators.pdf',b'%PDF-1.4\n'+b'compound references'*20)}
        manifest={'schema':'dreamm-web-result/1','artifacts':{}}
        for key,(name,raw) in content.items():
            (resources/name).write_bytes(raw)
            manifest['artifacts'][key]={'name':name,'role':'raw','bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
        (resources/'manifest.json').write_text(json.dumps(manifest))
        for url,key,mime in [('/manual.pdf','manual','application/pdf'),('/DREAMM_subbed.mp4','video','video/mp4'),
                             ('/PMP_modulators.pdf','compounds','application/pdf')]:
            raw=content[key][1];code,head,body=self.client.call(url)
            self.assertEqual((code,body),(200,raw));self.assertEqual(head['Content-Type'],mime)
            self.assertIn('inline',head['Content-Disposition']);self.assertEqual(head['Accept-Ranges'],'bytes')
            for span,expected,status in [('bytes=10-19',raw[10:20],206),('bytes=-8',raw[-8:],206),('bytes=10-',raw[10:],206),('bytes=999999-',b'',416),('bytes=0-1,4-5',b'',416)]:
                try:response=self.client.http.open(Request(self.base+url,headers={'Range':span}),timeout=5)
                except HTTPError as error:response=error
                with response:self.assertEqual((response.code,response.read()),(status,expected))
            with self.client.http.open(Request(self.base+url,method='HEAD'),timeout=5) as response:
                self.assertEqual(response.read(),b'');self.assertEqual(int(response.headers['Content-Length']),len(raw))
        code,head,page=self.client.call('/resources')
        self.assertIn(b'<video controls',page);self.assertIn("media-src 'self'",head['Content-Security-Policy'])
        self.assertIn(b'/manual.pdf" target="_blank"',page)
        self.assertIn(b'/PMP_modulators.pdf" target="_blank" rel="noopener"',page)
        self.assertIn(b'/PMP_modulators.pdf" target="_blank" rel="noopener"',self.client.call('/')[2])
