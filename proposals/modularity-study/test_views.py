from pathlib import Path
import unittest
from self_check import load
from self_views import structure, composition

class ViewTests(unittest.TestCase):
    def test_document_views_match_source(self):
        doc=Path(__file__).with_name('README.md').read_text()
        for key,view in [('self-view',structure(load('self-model.json'))),
                         ('composition-view',composition(load('formation-model.json')))]:
            block=doc.split('<!-- '+key+':start -->')[1].split('<!-- '+key+':end -->')[0].strip()
            self.assertEqual(block,'```mermaid\n'+view+'\n```')
