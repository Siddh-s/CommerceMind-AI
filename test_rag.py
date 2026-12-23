import unittest
from rag import answer, select


class TestRag(unittest.TestCase):
    def setUp(self):
        self.source = dict(id=1,text="Entrega atrasada.",text_id="abc")

    def test_empty_skips_llm(self):
        self.assertEqual(answer("?",[],lambda *_: self.fail("Called LLM")),[])

    def test_reject_unknown_and_embedded_citations(self):
        rows=[dict(source=2,finding="Unknown"),dict(source=1,finding="Claim [9]"),
              dict(source=True,finding="Invalid"),dict(source=1,finding="  ")]
        self.assertEqual(answer("?",[self.source],lambda *_:rows),[])

    def test_evidence_comes_from_database(self):
        rows=[dict(source=1,finding="Late delivery",text="fake"),dict(source=1,finding="Duplicate")]
        self.assertEqual(answer("?",[self.source],lambda *_:rows),
                         [dict(finding="Late delivery",source=self.source)])

    def test_filter_and_deduplicate(self):
        data=dict(ids=[list("abcd")],documents=[["Bom!","bom","Ruim","Legal"]],
                  distances=[[.1,.11,.12,.5]],metadatas=[[{"stars_5":x} for x in [1,1,0,1]]])
        self.assertEqual([s["text_id"] for s in select(data,4,5)],["a"])

    def test_review_topics(self):
        from relevance import route, relevant
        self.assertIsNone(route("What is the orbital period of Neptune?")[0])
        _,delay=route("What do customers say about late deliveries?")
        self.assertTrue(relevant("A entrega atrasou muito",delay))
        self.assertFalse(relevant("Chegou antes do prazo",delay))
        self.assertFalse(relevant("Não teve atraso",delay))
        _,damage=route("What damage did customers report?")
        self.assertTrue(relevant("Embalagem rasgada",damage))
        self.assertFalse(relevant("O produto não chegou",damage))

    def test_same_english_finding_once(self):
        rows=[dict(source=1,finding="Arrived broken."),dict(source=2,finding="Arrived broken")]
        self.assertEqual(len(answer("?",[self.source,dict(self.source,id=2)],lambda *_:rows)),1)
