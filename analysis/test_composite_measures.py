import unittest
from composite_measures import policy,score,WEIGHTS,tri_and,tri_or,check_value,origin

class CompositeTests(unittest.TestCase):
    def test_rfc_longest_and_allow_tie(self):
        rules={'*':{'disallow':['/','/foo'],'allow':['/foo/bar','/foo']}}
        self.assertTrue(policy(rules,'ExampleBot','/foo')[0])
        self.assertTrue(policy(rules,'ExampleBot','/foo/bar')[0])
        self.assertFalse(policy(rules,'ExampleBot','/private')[0])
    def test_exact_bot_group_replaces_wildcard(self):
        rules={'*':{'disallow':['/']},'Claude-User':{'allow':['/']}}
        self.assertTrue(policy(rules,'claude-user','/cancer')[0])
        self.assertFalse(policy(rules,'claudebot','/cancer')[0])
    def test_wildcards_queries_case_and_percent_encoding(self):
        rules={'*':{'disallow':['/*.pdf$','/Search?x=1','/foo/%62%61%7A'],'allow':[]}}
        self.assertFalse(policy(rules,'bot','/a.pdf')[0])
        self.assertTrue(policy(rules,'bot','/a.pdf?download=1')[0])
        self.assertFalse(policy(rules,'bot','/Search?x=1')[0])
        self.assertTrue(policy(rules,'bot','/search?x=1')[0])
        self.assertFalse(policy(rules,'bot','/foo/baz')[0])
    def test_no_rules_and_empty_disallow(self):
        self.assertTrue(policy({'*':{'disallow':['']}},'bot','/')[0])
        self.assertTrue(policy({},'bot','/cancer')[0])
    def test_complete_score_and_missing_bounds(self):
        self.assertEqual(sum(w for d,w in WEIGHTS.values()),100)
        a={k:1. for k in WEIGHTS};self.assertEqual(score(a)['strict_composite'],100)
        a['llms_within_ceiling']=None;s=score(a)
        self.assertIsNone(s['strict_composite']);self.assertEqual(s['lower_bound'],95)
        self.assertEqual(s['upper_bound'],100);self.assertEqual(s['coverage_qualified_composite'],100)
        a['markdown']=None;self.assertIsNone(score(a)['coverage_qualified_composite'])
    def test_zero_is_observed(self):
        s=score({k:0. for k in WEIGHTS});self.assertEqual(s['observed_points'],100)
        self.assertEqual(s['strict_composite'],0);self.assertEqual(s['upper_bound'],0)
    def test_three_valued_logic(self):
        self.assertEqual(tri_and([None,0]),0);self.assertIsNone(tri_and([None,1]))
        self.assertEqual(tri_or([None,1]),1);self.assertIsNone(tri_or([None,0]))
    def test_failed_resource_not_absent(self):
        for status in [403,429,503,None]:
            c={'status':'fail','evidence':[{'action':'fetch','request':{'url':'https://x.org/test'},'response':{'status':status}}]}
            self.assertIsNone(check_value(c,'https://x.org'))
        c['evidence'][0]['response']['status']=404
        self.assertEqual(check_value(c,'https://x.org'),0)
        self.assertIsNone(check_value(c,'https://different.org'))
    def test_origin_rejects_credentials(self):
        self.assertIsNone(origin('https://name@host.org'))
        self.assertEqual(origin('HTTPS://EXAMPLE.ORG:443/path'),'https://example.org')

if __name__=='__main__':unittest.main()
