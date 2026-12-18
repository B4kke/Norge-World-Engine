import unittest
from probe import ET
from layer_audit import inventory,relevant
class AuditTests(unittest.TestCase):
    def test_inherited_building_leaf(self):
        root=ET.fromstring('<WMS_Capabilities><Capability><Request><GetFeatureInfo><Format>application/json</Format></GetFeatureInfo></Request><Layer queryable="1"><CRS>EPSG:25832</CRS><Layer><Name>fkb_bygning</Name><Layer><Name>detalj</Name></Layer></Layer><Layer><Name>vann</Name></Layer></Layer></Capability></WMS_Capabilities>')
        rows,formats=inventory(root)
        self.assertEqual([r["name"] for r in rows if relevant(r)],["fkb_bygning","detalj"])
        self.assertTrue(rows[1]["queryable"])
        self.assertEqual(formats,["application/json"])
if __name__=="__main__":unittest.main()
