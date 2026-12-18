import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from pack import digest, pack

class PackTests(unittest.TestCase):
    def test_modified_map_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for role in ('diffuse','normal_gl','roughness'):
                Image.new('RGB',(8,8),(30,40,50)).save(root/f'web-{role}.jpg')
            files={p.name:{'byte_size':p.stat().st_size,'sha256':digest(p)} for p in root.glob('*.jpg')}
            asset={'status':'processed','kind':'texture','license':'CC0-1.0','source_page':'https://example.invalid','variant_files':files}
            (root/'registry.json').write_text(json.dumps({'assets':{'test/test':asset}}))
            out=root/'out'
            m=pack(root,'test/test',out)
            self.assertEqual(m['maps']['base_color']['color_space'],'sRGB')
            self.assertEqual(m['maps']['normal_gl']['color_space'],'linear')
            self.assertEqual(m['maps']['roughness']['sha256'],digest(out/'roughness.webp'))
            (root/'web-roughness.jpg').write_bytes(b'modified')
            with self.assertRaisesRegex(ValueError,'Invalid source'):
                pack(root,'test/test',root/'reject')
            self.assertFalse((root/'reject').exists())

if __name__=='__main__':
    unittest.main()
