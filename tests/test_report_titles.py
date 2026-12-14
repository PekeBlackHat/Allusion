import unittest
from unittest.mock import patch
import server
import test_research_folders as fixtures

class ReportTitleTests(unittest.TestCase):
    setUp=fixtures.FolderApiTests.setUp
    tearDown=fixtures.FolderApiTests.tearDown
    request=fixtures.FolderApiTests.request
    create=fixtures.FolderApiTests.create

    def test_persistent_title_reset_and_unchanged_research(self):
        key=self.create();before=server.folder_store().get('local',key)
        with patch.object(server,'AllusionAgent',side_effect=AssertionError('Renaming must not research')):
            code,value=self.request('/api/report-title',{'report_id':'alpha','title':'  A shorter title  '})
        self.assertEqual(code,200);self.assertEqual(value['display_title'],'A shorter title')
        self.assertEqual(server.folder_store().report_titles('local')['alpha'],'A shorter title')
        report=self.request('/api/reports/alpha')[1]
        self.assertEqual(report['display_title'],'A shorter title');self.assertEqual(report['topic'],'alpha')
        self.assertEqual(next(x for x in self.request('/api/reports')[1] if x['id']=='alpha')['title'],'A shorter title')
        self.assertEqual(server.folder_store().get('local',key),before)
        self.assertEqual(self.request('/api/report-title',{'report_id':'alpha','title':''})[0],200)
        self.assertEqual(self.request('/api/reports/alpha')[1]['display_title'],'')
        self.assertNotIn('alpha',server.folder_store().report_titles('local'))
        for rid,data in self.original.items():self.assertEqual((self.root/rid/'data.json').read_bytes(),data)

    def test_validation_ownership_and_csrf(self):
        for title in (None,[],{},'x'*161,'two\nlines'):
            self.assertEqual(self.request('/api/report-title',{'report_id':'alpha','title':title})[0],400)
        self.assertEqual(self.request('/api/report-title',{'report_id':'../alpha','title':'x'})[0],400)
        self.assertEqual(self.request('/api/report-title',{'report_id':'missing','title':'x'})[0],404)
        class Access:
            def identify(self,t):return t if t in ('alice','bob') else None
            def owns_report(self,rid,owner):return owner=='alice'
        self.httpd.access_store=Access()
        payload={'report_id':'alpha','title':'Private label'}
        self.assertEqual(self.request('/api/report-title',payload,{'Authorization':'Bearer bob'})[0],404)
        self.assertEqual(self.request('/api/report-title',payload,{'Authorization':'Bearer alice','Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.request('/api/report-title',payload,{'Authorization':'Bearer alice'})[0],200)
        self.assertEqual(server.folder_store().report_titles('shared:bob'),{})
        self.assertEqual(server.folder_store().report_titles('local'),{})
