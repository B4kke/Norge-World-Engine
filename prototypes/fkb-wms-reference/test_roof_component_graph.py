import unittest
import numpy as np
from roof_component_graph import component_graph

class GraphTests(unittest.TestCase):
    def roof(self,step=False):
        x,y=np.meshgrid(np.arange(.12,8,.24),np.arange(.12,6,.24))
        z=108.+np.where(x<4,.5*x,2-.5*(x-4))
        if step:z+=np.where(x>=4,1.2,0.)
        return np.column_stack((x.ravel(),y.ravel(),z.ravel()))
    def test_gable_components(self):
        raw=self.roof()
        r=component_graph(raw)
        self.assertGreaterEqual(len(r.get("nodes",[])),2,r.get("reason"))
        self.assertTrue(any(e["kind"]=="possible-continuous-break" for e in r["edges"]),r["edges"])
        self.assertGreater(r["holdout_assigned_fraction"],.9)
        self.assertLess(r["holdout"]["p90_m"],.35)
        self.assertFalse(r["geometry_exported"])
    def test_step_and_contradictory_raw(self):
        raw=self.roof(True)
        r=component_graph(raw)
        self.assertTrue(any(e["kind"]=="possible-height-step" for e in r.get("edges",[])),r.get("edges",[]))
        self.assertFalse(any(e["kind"]=="possible-continuous-break" for e in r.get("edges",[])),r.get("edges",[]))
        bad=raw.copy();bad[:,2]+=2.
        combined=np.vstack((raw,bad))
        result=component_graph(combined)
        self.assertNotEqual(result["status"],"supported-component-hypothesis")
    def test_deterministic_order(self):
        raw=self.roof()
        a=component_graph(raw);b=component_graph(raw[::-1])
        self.assertEqual(a,b)
if __name__=="__main__":unittest.main()
