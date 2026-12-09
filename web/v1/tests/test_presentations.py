"""Both presentations share the real submission/security contract; no science."""
import hashlib,json,re,sqlite3
from contextlib import closing
from http_test import HttpTests,Client


class PresentationTests(HttpTests):
    ui = 'classic'

    def setUp(self):
        super().setUp()
        self.client.ui=self.ui
        self.assertEqual(self.client.call('/?ui='+self.ui)[0],200)

    def test_forms_and_presentation_assets(self):
        for mode in ('M1','M2','M3','M4','M5'):
            code,headers,page=self.client.call('/?mode='+mode)
            self.assertEqual(code,200)
            self.assertIn(('data-presentation="'+self.ui+'"').encode(),page)
            ids=re.findall(rb'\bid="([^"]+)"',page)
            self.assertEqual(len(ids),len(set(ids)))
            self.assertNotIn(b'JSmol',page)
            self.assertNotRegex(page,rb'\bon(?:click|change|submit)=')
            self.assertNotIn('unsafe-inline',headers['Content-Security-Policy'])
            forms=re.findall(rb'<form\b[^>]*>.*?</form>',page,re.S)
            forms=[f for f in forms if b'action="/submit' in f]
            self.assertEqual(len(forms),5 if self.ui=='classic' else 1)
            selected=next(f for f in forms if ('data-mode="'+mode+'"').encode() in f)
            self.assertIn(b'name="csrf"',selected);self.assertIn(b'name="nonce"',selected)
            if mode in ('M2','M4'):
                self.assertIn(b'.pdb,.cif,.mmcif',selected)
                self.assertIn(b'data-upload-limit="100000000"',selected)
            else:self.assertIn(b'name="chains"',selected)
            if mode=='M5':self.assertIn(b'min="1" max="50"',selected)
        self.assertEqual(self.client.call('/assets/classic.css')[0],200)

    def test_selector_is_allowlisted_and_does_not_change_job_identity(self):
        fields=self.client.form('M1')|{'structure_id':'1RLW','chains':'A B'}
        path=self.submitted('/submit',fields)
        for ui in ('modern','classic','modern'):
            self.assertEqual(self.client.call(path+'?ui='+ui)[0],200)
            self.assertEqual(self.job(path)['mode'],'M1')
            self.assertEqual(self.submitted('/submit',fields),path)
        for query in ('ui=../../views','ui[]=modern','ui=MODERN','ui='):
            self.assertEqual(self.client.call('/?'+query)[0],400)
        self.assertEqual(Client(self.base).call(path+'?ui=classic')[0],404)

    def test_classic_is_not_changed_by_a_development_request(self):
        client=Client(self.base)
        self.assertIn(b'data-presentation="modern"',client.call('/?ui=modern')[2])
        for path in ('/','/?mode=M3','/recover','/resources','/missing-page'):
            page=client.call(path)[2]
            self.assertIn(b'data-presentation="classic"',page)
            self.assertNotIn(b'data-presentation-switch',page)
            self.assertNotIn(b'ui=modern',page)
        fields=client.form('M1')|{'structure_id':'bad'}
        self.assertIn(b'data-presentation="classic"',client.call('/submit',fields)[2])

    def test_explicit_development_forms_and_redirects_remain_modern(self):
        client=Client(self.base);client.ui='modern'
        page=client.call('/?mode=M1')[2]
        self.assertIn(b'action="/submit?ui=modern"',page)
        status,h,_=client.call('/submit',client.form('M1')|{'structure_id':'1RLW'})
        self.assertEqual(status,303);self.assertTrue(h['Location'].endswith('?ui=modern'))
        self.assertIn(b'data-presentation="modern"',client.call(h['Location'])[2])
        self.assertIn(b'data-presentation="classic"',Client(self.base).call('/')[2])

    def test_mmcif_upload_bytes_and_models_are_preserved(self):
        cif=(b'data_test\nloop_\n_atom_site.group_PDB\n_atom_site.id\n_atom_site.type_symbol\n'
             b'_atom_site.label_atom_id\n_atom_site.label_alt_id\n_atom_site.label_comp_id\n'
             b'_atom_site.label_asym_id\n_atom_site.label_entity_id\n_atom_site.label_seq_id\n'
             b'_atom_site.pdbx_PDB_ins_code\n_atom_site.Cartn_x\n_atom_site.Cartn_y\n_atom_site.Cartn_z\n'
             b'_atom_site.occupancy\n_atom_site.B_iso_or_equiv\n_atom_site.auth_seq_id\n'
             b'_atom_site.auth_comp_id\n_atom_site.auth_asym_id\n_atom_site.auth_atom_id\n_atom_site.pdbx_PDB_model_num\n'
             b'ATOM 1 C CA . ALA A 1 1 ? 1 2 3 1 20 1 ALA A CA 1\n'
             b'ATOM 2 C CA . ALA A 1 1 ? 2 3 4 1 20 1 ALA A CA 2\n#\n')
        for mode in ('M2','M4'):
            fields=self.client.form(mode)
            path=self.submitted('/submit',fields,{'structure':('models with spaces.mmcif',cif)})
            self.assertEqual(self.job(path)['state'],'queued')
            with closing(sqlite3.connect(self.root/'preview.sqlite')) as db:
                spec=json.loads(db.execute('SELECT spec FROM preview WHERE id=?',(path.split('/')[-1],)).fetchone()[0])
            self.assertEqual(spec['source_format'],'mmcif')
            self.assertEqual((self.root/'uploads'/(spec['upload_id']+'.cif')).read_bytes(),cif)

    def test_scientific_empty_display_does_not_imply_failure(self):
        # A synthetic display fixture, confined to the disposable preview copy.
        path=self.submitted('/example',self.client.form('M5','/example'))
        folder=self.root/'fixtures/generated';manifest=folder/'manifest.json'
        original={manifest:manifest.read_bytes()};data=json.loads(original[manifest])
        try:
            data['summary']['ensemble_outcome']='scientific_empty'
            data['artifacts'].pop('viewer-map',None)
            for item in data['artifacts'].values():
                if item['role'] in ('sites','pockets','essa') and item['name'].endswith('.csv'):
                    table=folder/item['name'];original[table]=table.read_bytes()
                    raw=original[table].splitlines(keepends=True)[0];table.write_bytes(raw)
                    item.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
            manifest.write_text(json.dumps(data))
            status,_,page=self.client.call(path+'/results')
            self.assertEqual(status,200)
            self.assertIn(b'No candidates found',page)
            self.assertIn(b'No rows were published',page)
            self.assertTrue(self.job(path)['results_ready'])
        finally:
            for target,raw in original.items():target.write_bytes(raw)

    def test_scientific_results_prioritize_structure_and_residues(self):
        for mode in ('M1','M2','M3','M4','M5'):
            path=self.submitted('/example',self.client.form(mode,'/example'))
            status,headers,page=self.client.call(path+'/results')
            self.assertEqual(status,200)
            self.assertNotIn(b'Analysis summary',page)
            self.assertNotIn(b'Not requested',page)
            self.assertNotIn(b'retained calls',page)
            self.assertIn(b'predicted membrane-penetrating',page)
            self.assertIn(b'data-membrane-table',page)
            self.assertIn(b'data-reset-view',page)
            self.assertIn(b'data-surface',page)
            self.assertIn(b'data-retry-view',page)
            if mode in ('M1','M2'):
                self.assertIn(b'<strong>7</strong>',page)
                self.assertNotIn(b'key-pocket',page)
                self.assertNotIn(b'key-interface',page)
                self.assertRegex(page,rb'data-frame-control hidden')
            self.assertNotIn('unsafe-eval',headers['Content-Security-Policy'])
            code,download,raw=self.client.call(path+'/analysis')
            self.assertEqual(code,200)
            self.assertIn('attachment',download['Content-Disposition'])
            self.assertIn(('Workflow: '+mode).encode(),raw)
            self.assertEqual(Client(self.base).call(path+'/analysis')[0],404)
        queued=self.submitted('/submit',self.client.form('M1')|{'structure_id':'1RLW'})
        self.assertEqual(self.client.call(queued+'/analysis')[0],404)

    def test_residue_count_is_not_the_table_preview_limit(self):
        path=self.submitted('/example',self.client.form('M1','/example'))
        folder=self.root/'fixtures/reference';manifest=folder/'manifest.json';target=folder/'membrane.csv'
        originals={manifest:manifest.read_bytes(),target:target.read_bytes()}
        try:
            raw=b'chain,resnum,Amino acid,broken_chain\n'+b''.join(f'A,{i},A,0\n'.encode() for i in range(1,152))
            data=json.loads(originals[manifest]);data['artifacts']['membrane'].update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
            target.write_bytes(raw);manifest.write_text(json.dumps(data))
            page=self.client.call(path+'/results')[2]
            self.assertIn(b'<strong>151</strong>',page)
            self.assertIn(b'Preview limited to 150 rows',page)
        finally:
            for name,raw in originals.items():name.write_bytes(raw)
