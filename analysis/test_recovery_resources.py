import unittest
from recovery_resources import resource_value, parse_robots, parse_links, provider_value
from composite_measures import policy, origin

class RecoveryTests(unittest.TestCase):
    def value(self,kind,status,body=b'',headers=None):
        return resource_value(kind,status,headers or {},body,'https://example.org/x','https://example.org/x')[0]
    def test_denials_are_unknown(self):
        for kind in ['link','markdown','robots','llms','sitemap','oauth','mcp','api_catalog','protected_resource']:
            for status in [None,401,403,429,500,503]:
                self.assertIsNone(self.value(kind,status))
    def test_absence_is_resource_specific(self):
        self.assertEqual(self.value('llms',404),0)
        self.assertIsNone(self.value('link',404))
        self.assertIsNone(self.value('markdown',410))
        self.assertEqual(self.value('markdown',406),0)
    def test_markdown_negotiation(self):
        self.assertEqual(self.value('markdown',200,headers={'content-type':'text/markdown; charset=utf-8'}),1)
        self.assertEqual(self.value('markdown',200,headers={'content-type':'text/html'}),0)
    def test_html_soft404(self):
        for kind in ['llms','sitemap','mcp','oauth','api_catalog','protected_resource']:
            self.assertEqual(self.value(kind,200,b'<!DOCTYPE html><html>missing</html>'),0)
        self.assertIsNone(self.value('robots',200,b'<html>not a policy</html>'))
    def test_robots_repeated_groups(self):
        r=parse_robots('User-agent: *\nDisallow: /\nUser-agent: Claude-User\nDisallow: /secret\nUser-agent: Claude-User\nAllow: /secret/public\n')
        self.assertFalse(policy(r['rules'],'claude-user','/secret/a')[0])
        self.assertTrue(policy(r['rules'],'claude-user','/secret/public/a')[0])
    def test_link_quoted_comma(self):
        links=parse_links('<https://x.org/a,b>; rel="alternate"; title="a,b", </api>; rel="api-catalog"','https://example.org/')
        self.assertEqual(len(links),2)
        self.assertEqual(links[1]['href'],'https://example.org/api')
    def test_protocol_not_any_json(self):
        for kind in ['mcp','oauth','api_catalog','protected_resource']:
            self.assertEqual(self.value(kind,200,b'{"error":"not found"}'),0)
        self.assertEqual(self.value('protected_resource',200,b'{"resource":"https://example.org/api"}'),1)
        self.assertEqual(self.value('oauth',200,b'{"issuer":"https://example.org","token_endpoint":"https://example.org/token"}'),1)
    def test_xml_namespace_required(self):
        self.assertEqual(self.value('sitemap',200,b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.org/</loc></url></urlset>'),1)
        self.assertEqual(self.value('sitemap',200,b'<html/>'),0)
    def test_provider_summary_denial(self):
        x={'status':'fail','message':'Site returned status 403 for markdown request','evidence':[]}
        self.assertIsNone(provider_value(x,page_document='https://example.org/',successful_page=True)[0])
    def test_approximate_token_ceiling(self):
        self.assertEqual(self.value('llms',200,b'a'*131072,{'content-type':'text/plain'}),1)
        self.assertEqual(self.value('llms',200,b'a'*131073,{'content-type':'text/plain'}),0)
    def test_2xx_challenge_is_not_absence(self):
        self.assertIsNone(self.value('markdown',200,b'<html><title>Just a moment...</title></html>',{'content-type':'text/html'}))
        self.assertIsNone(self.value('oauth',200,b'{"error":"access_denied"}'))
        self.assertIsNone(self.value('llms',200,b'Forbidden',{'content-type':'text/plain'}))
    def test_invalid_hostname_cannot_enter_resource_plan(self):
        self.assertIsNone(origin('https://www. elcaminohealth.org'))
        self.assertIsNone(origin('https://user@example.org'))
    def test_temporal_browser_header_is_sufficient(self):
        from recovery_html import measure_site
        from pathlib import Path
        values,_=measure_site({'http':{'state':'network_error'},'browser':{'state':'measured','headers':{'last-modified':'Wed, 18 Nov 2026 10:00:00 GMT'}}},Path('/'))
        self.assertEqual(values['temporal'],1)
        values,_=measure_site({'http':{},'browser':{'state':'http_error','headers':{'last-modified':'Wed, 18 Nov 2026 10:00:00 GMT'}}},Path('/'))
        self.assertNotIn('temporal',values)
    def test_markdown_example_is_not_html_document(self):
        self.assertEqual(self.value('llms',200,b'# Hospital\nAn example of <html> source.\n',{'content-type':'text/plain'}),1)

if __name__=='__main__':unittest.main()
