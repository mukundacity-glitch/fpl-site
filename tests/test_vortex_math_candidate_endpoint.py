"""Real WSGI verification of the protected, non-activating Vortex Math probe."""
import io
import json
import os
import unittest
from base64 import b64encode
from unittest.mock import AsyncMock, Mock, patch
from wsgiref.util import setup_testing_defaults
from vortex_web import app
from vortex_math_bridge import EditionUnavailable, ENGINE_COMMIT, SOURCE_NAME


class CandidateEndpointTests(unittest.TestCase):
    path='/api/hub/vortex-math-candidate'
    password='unit-test-only-password-123456'

    def request(self, authenticated=True):
        env={}; setup_testing_defaults(env)
        env.update(PATH_INFO=self.path, REQUEST_METHOD='GET', **{'wsgi.input':io.BytesIO()})
        if authenticated:
            env['HTTP_AUTHORIZATION']='Basic '+b64encode(('vortex:'+self.password).encode()).decode()
        response={}
        def start(status,headers):
            response['status']=int(status.split()[0])
        with patch.dict(os.environ,{'VORTEX_PREVIEW_PASSWORD':self.password,'VERCEL':'','VERCEL_ENV':'','VERCEL_PROJECT_ID':''}):
            response['body']=json.loads(b''.join(app(env,start)))
        return response

    def test_authentication(self):
        with patch('vortex_math_bridge.current_candidate') as candidate:
            self.assertEqual(self.request(False)['status'],401)
            candidate.assert_not_called()

    def test_only_candidate_data_with_nulls(self):
        boot={'elements':[{'id':1},{'id':2}],'teams':[{'id':1}]}
        fixture=[{'id':99}]
        candidate=Mock(gameweek=16,source_ref='a'*40,calculated_at='timestamp',deadline='deadline')
        candidate.project.side_effect=[dict(player_id=1,xpts=6.5,coverage='complete'),dict(player_id=2,xpts=None,coverage='pending',diagnostics=[{'code':'COVERAGE_GAP'}])]
        candidate.team_rows.return_value=[dict(fixture_id=99,overall_fdr=3.2)]
        with patch('vortex_web.vortex.bootstrap',new_callable=AsyncMock,return_value=boot), \
             patch('vortex_web.vortex.fixtures',new_callable=AsyncMock,return_value=fixture), \
             patch('vortex_math_bridge.current_candidate',return_value=candidate) as reader, \
             patch('hub_inputs.planning',side_effect=AssertionError('Legacy source must not execute')):
            response=self.request()
        self.assertEqual(response['status'],200)
        result=response['body']
        self.assertEqual((result['model'],result['engine_commit'],result['release_status']),(SOURCE_NAME,ENGINE_COMMIT,'candidate_not_production'))
        self.assertEqual(result['status'],'partial')
        self.assertEqual(result['players'][0]['xpts'],6.5)
        self.assertIsNone(result['players'][1]['xpts'])
        reader.assert_called_once_with(boot,fixture)

    def test_unavailable_has_visible_note_and_no_old_model(self):
        with patch('vortex_web.vortex.bootstrap',new_callable=AsyncMock,return_value={}), \
             patch('vortex_web.vortex.fixtures',new_callable=AsyncMock,return_value=[]), \
             patch('vortex_math_bridge.current_candidate',side_effect=EditionUnavailable('do not leak exception text',code='PROVIDER_MISMATCH',source_ref='a'*40)), \
             patch('hub_inputs.planning',side_effect=AssertionError('Legacy source must not execute')):
            response=self.request()
        self.assertEqual(response['status'],503)
        self.assertEqual(response['body']['status'],'unavailable')
        self.assertIn('no legacy forecast substituted',response['body']['data_note'].lower())
        self.assertEqual(response['body']['diagnostics'][0]['code'],'PROVIDER_MISMATCH')
        self.assertEqual(response['body']['diagnostics'][0]['source_ref'],'a'*40)
        self.assertIn('different provider commits',response['body']['data_note'])
        self.assertNotIn('do not leak exception text',json.dumps(response['body']))
