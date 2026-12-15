"""No network: exercise source pinning, safe archive member and cache."""
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
import zipfile
import acquire_open_geodata as a

def sha(data): return hashlib.sha256(data).hexdigest()

class Opener:
    def __init__(self,data): self.data=data; self.calls=0
    def open(self,req,timeout):
        self.calls+=1
        return io.BytesIO(self.data)

class AcquisitionTests(unittest.TestCase):
    def spec(self,data,**kwargs):
        return dict(kind="species",source="fixture",edition="test",
            source_url="https://www.nibio.no/example",attribution="fixture",
            license="NLOD-1.0",download_url="https://nedlasting.geonorge.no/test",
            download_sha256=sha(data),sha256=sha(data),**kwargs)
    def test_cache_and_integrity(self):
        data=b"test raster"; provider=Opener(data)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); s=self.spec(data)
            result=a.acquire(s,root,provider)
            self.assertEqual((root/result["path"]).read_bytes(),data)
            a.acquire(s,root,provider);self.assertEqual(provider.calls,1)
            (root/result["path"]).write_bytes(b"corrupt")
            a.acquire(s,root,provider);self.assertEqual(provider.calls,2)
            with self.assertRaises(ValueError): a.acquire(s|{"license":"restricted"},root,provider)
            with self.assertRaises(ValueError): a.acquire(s|{"sha256":"0"*64},root,provider)
    def test_archive_and_limits(self):
        data=b"raster bytes"; buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("nested/data.tif",data)
            z.writestr("../../escape",b"bad")
        archive=buf.getvalue()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            s=self.spec(archive,zip_member="nested/data.tif")|{"sha256":sha(data)}
            result=a.acquire(s,root,Opener(archive))
            self.assertEqual((root/result["path"]).read_bytes(),data)
            self.assertFalse((root/"escape").exists())
            with self.assertRaises(ValueError): a.acquire(s|{"zip_member":"missing"},root,Opener(archive))
            with self.assertRaises(ValueError): a.acquire(s|{"max_bytes":1},root,Opener(archive))
    def test_hosts(self):
        for url in ("http://nibio.no/x","https://nibio.no.evil.test/x","https://user@nibio.no/x","https://nibio.no:444/x"):
            with self.assertRaises(ValueError): a.checked_url(url)
        self.assertEqual(a.checked_url("https://kartkatalog.nibio.no/x"),"https://kartkatalog.nibio.no/x")
if __name__=="__main__":unittest.main()
