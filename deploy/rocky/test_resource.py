import hashlib,json,tempfile,unittest
from pathlib import Path
from stage_resource import replace

class Resources(unittest.TestCase):
 def test_replacement_is_verified_atomic_and_keeps_other_assets(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);target=root/'resources';target.mkdir();(target/'manifest.json').write_text(json.dumps({'schema':'dreamm-web-result/1','artifacts':{'datasets':{'name':'unchanged.zip'}}}))
   source=root/'new manual.pdf';source.write_bytes(b'%PDF-1.4 example')
   result=replace(target,'manual',source);m=json.loads((target/'manifest.json').read_text())
   item=m['artifacts']['manual'];self.assertEqual((target/item['name']).read_bytes(),source.read_bytes())
   self.assertEqual(item['sha256'],hashlib.sha256(source.read_bytes()).hexdigest())
   self.assertEqual(m['artifacts']['datasets'],{'name':'unchanged.zip'});self.assertEqual(result['URL'],'/manual.pdf')
   self.assertEqual(source.read_bytes(),b'%PDF-1.4 example')
 def test_empty_resource_does_not_replace_manifest(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);(root/'manifest.json').write_text('{"schema":"dreamm-web-result/1","artifacts":{}}');before=(root/'manifest.json').read_bytes()
   source=root/'bad.mp4';source.touch()
   with self.assertRaises(ValueError):replace(root,'video',source)
   self.assertEqual((root/'manifest.json').read_bytes(),before)
