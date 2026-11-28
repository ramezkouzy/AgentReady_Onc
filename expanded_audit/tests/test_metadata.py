import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from metadata import extract_metadata

class MetadataTests(unittest.TestCase):
    def test_unrelated_uri_does_not_create_schema_context(self):
        x=extract_metadata('<script type="application/ld+json">{"url":"https://schema.org/Hospital","@type":"Hospital"}</script>')
        self.assertEqual(x['jsonld_schema_context_block_count'],0)
        self.assertEqual(x['schema_org_types'],[])
    def test_graph_prefix_alias_and_contact_fields(self):
        x=extract_metadata('<script type="application/ld+json">{"@context":{"schema":"https://schema.org/","hospitalName":"schema:name"},"@graph":[{"@type":"schema:Hospital","hospitalName":"A","schema:telephone":"123","schema:address":"Address"},{"@type":"schema:ContactPoint"}]}</script>')
        self.assertEqual(x['medical_schema_name_telephone_address_count'],1)
        self.assertEqual(x['schema_contactpoint_object_count'],1)
    def test_other_markup_formats(self):
        x=extract_metadata('<html prefix="s: https://schema.org/"><body><div itemscope itemtype="https://schema.org/Hospital"></div><div vocab="https://schema.org/"><span typeof="MedicalClinic"></span></div><span typeof="s:Physician"></span></body></html>')
        self.assertEqual(x['microdata_schema_scope_count'],1)
        self.assertEqual(x['rdfa_schema_typed_element_count'],2)
        self.assertTrue(x['schema_any_format_present'])
    def test_invalid_and_nested_array_blocks(self):
        x=extract_metadata('<script type="application/ld+json">bad</script><script type="application/ld+json">[{"@context":"http://schema.org","@type":"Hospital"}]</script>')
        self.assertEqual(x['jsonld_invalid_count'],1)
        self.assertEqual(x['medical_schema_object_count'],1)
    def test_full_type_iri_does_not_need_context(self):
        x=extract_metadata('<script type="application/ld+json">{"@type":"https://schema.org/Hospital"}</script>')
        self.assertEqual(x['schema_org_types'],['Hospital'])
    def test_unrecognized_remote_context_is_not_guessed(self):
        x=extract_metadata('<script type="application/ld+json">{"@context":"https://example.org/context","@type":"Hospital"}</script>')
        self.assertFalse(x['schema_any_format_present'])
    def test_malformed_type_values_and_urls_do_not_crash(self):
        x=extract_metadata('<script type="application/ld+json">[{"@context":"https://schema.org","@type":null},{"@context":"https://[invalid","@type":123}]</script>')
        self.assertEqual(x['jsonld_parseable_count'],1)
        self.assertEqual(x['medical_schema_object_count'],0)
    def test_class_url_is_not_guessed_as_the_schema_namespace(self):
        x=extract_metadata('<div vocab="https://schema.org/SomeOtherVocabulary" typeof="Hospital"></div><script type="application/ld+json">{"@context":{"@vocab":"https://schema.org/SomeOtherVocabulary"},"@type":"Hospital"}</script>')
        self.assertFalse(x['schema_any_format_present'])

if __name__=='__main__':unittest.main()
