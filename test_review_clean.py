import unittest
from review_clean import prepare
class Reviews(unittest.TestCase):
    def test_portuguese(self):
        self.assertEqual(prepare('Olá','  Não   chegou! '),('Olá\nNão chegou!','ready',False))
    def test_title(self):
        self.assertEqual(prepare('Bom',None),('Bom','ready',False))
        self.assertEqual(prepare('Bom','bom')[0],'bom')
    def test_blank(self):
        self.assertEqual(prepare(None,'  ')[1],'rating_only')
        self.assertEqual(prepare(None,'!!!')[1],'low_signal')
    def test_mask(self):
        self.assertEqual(prepare(None,'email exemplo@example.org')[0],'email [email]')
        self.assertEqual(prepare(None,'(11) 91234-5678')[1],'low_signal')
        self.assertEqual(prepare(None,'visite https://example.org')[0],'visite [link]')
