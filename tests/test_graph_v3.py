import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from graph_v3 import load_registry, paired, analyze
from graph_metrics import transform
from graph_temporal import effective_n, rolling_correlations
from graph_statistics import benjamini_hochberg

class GraphV3Tests(unittest.TestCase):
    def test_price(self):
        self.assertAlmostEqual(transform(100,110,"price"),0.1)
    def test_temperature(self):
        self.assertEqual(transform(20,22,"temperature"),2)
    def test_zero(self):
        self.assertIsNone(transform(0,10,"price"))
    def test_missing_dates(self):
        a={"2026-01-01":10,"2026-01-03":12}
        self.assertEqual(paired(a,a,"price","price"),([],[]))
    def test_effective_n(self):
        a=list(range(40))
        self.assertTrue(3<=effective_n(a,a)<=40)
    def test_rolling(self):
        a=list(range(40))
        self.assertEqual(len(rolling_correlations(a,a,20)),21)
    def test_fdr(self):
        self.assertAlmostEqual(benjamini_hochberg([.001,.02,.5])[1],.03)
    def test_insufficient_history(self):
        a={"2026-01-01":100,"2026-01-02":110}
        self.assertIsNone(analyze(a,a,"price","price"))
