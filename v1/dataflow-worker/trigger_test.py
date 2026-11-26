# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Unit tests for the Cloud Run triggers' source bucket and object checks.

Run from this directory with: python3 -m unittest trigger_test
Flask and the Google Cloud clients are stubbed, so no packages are needed.
"""

import base64
import importlib.util
import json
import os
import sys
import types
import unittest
from unittest import mock

_flask = types.ModuleType('flask')
_flask.Flask = lambda name: mock.MagicMock(route=lambda *a, **k: (lambda f: f))
_flask.request = None
sys.modules.setdefault('flask', _flask)
_google = sys.modules.setdefault('google', types.ModuleType('google'))
_cloud = sys.modules.setdefault('google.cloud', types.ModuleType('google.cloud'))
_google.cloud = _cloud
_cloud.storage = mock.MagicMock()
_cloud.dataflow_v1beta3 = mock.MagicMock()

_HERE = os.path.dirname(os.path.abspath(__file__))
_ENV = {
    'PROJECT_ID': 'proj',
    'ARCHIVE_BUCKET': 'proj-audio-archive',
    'TEMPLATE_BUCKET': 'proj-dataflow-system',
}


def _load(service):
    path = os.path.join(_HERE, service, 'main.py')
    spec = importlib.util.spec_from_file_location(service.replace('-', '_'), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _request(body):
    return mock.Mock(get_json=mock.Mock(return_value=body))


def _insights(uri):
    return _request({'dataSource': {'gcsSource': {'audioUri': uri}}})


class TriggerTestBase:
    SERVICE = None

    def setUp(self):
        super().setUp()
        self.main = _load(self.SERVICE)
        self.storage = self._start(mock.patch.object(self.main, 'storage'))
        self.dataflow = self._start(
            mock.patch.object(self.main, 'dataflow_v1beta3'))
        self.bucket = self.storage.Client.return_value.bucket.return_value
        self.bucket.get_blob.return_value.metadata = {}
        self._start(mock.patch.dict(os.environ, _ENV, clear=True))

    def _start(self, patcher):
        # Equivalent to TestCase.enterContext, which needs Python 3.11+.
        result = patcher.__enter__()
        self.addCleanup(patcher.__exit__, None, None, None)
        return result

    def assert_no_gcs_or_dataflow_calls(self):
        self.storage.Client.assert_not_called()
        self.bucket.copy_blob.assert_not_called()
        self.bucket.rename_blob.assert_not_called()
        self.dataflow.LaunchFlexTemplateRequest.assert_not_called()

    def test_raw_audio_insights_uri_is_archived_moved_and_redacted(self):
        result = self.main.index(_insights('gs://proj-raw-audio/calls/a b.mp3'))
        self.assertEqual(result, ('OK', 200))
        self.bucket.copy_blob.assert_called_once()
        self.bucket.rename_blob.assert_called_once()
        self.dataflow.LaunchFlexTemplateRequest.assert_called_once()

    def test_raw_audio_gcs_event_is_archived_moved_and_redacted(self):
        result = self.main.index(_request({'bucket': 'proj-raw-audio',
                                           'name': 'a.mp3'}))
        self.assertEqual(result, ('OK', 200))
        self.bucket.rename_blob.assert_called_once()
        self.dataflow.LaunchFlexTemplateRequest.assert_called_once()

    def test_attacker_bucket_event_is_forbidden(self):
        result = self.main.index(_request(
            {'bucket': 'attacker-controlled-bucket',
             'name': 'important_archive_file.txt'}))
        self.assertEqual(result[1], 403)
        self.assert_no_gcs_or_dataflow_calls()

    def test_attacker_bucket_in_pubsub_wrapper_is_forbidden(self):
        data = base64.b64encode(json.dumps(
            {'bucket': 'attacker-controlled-bucket', 'name': 'a.mp3'}).encode())
        result = self.main.index(_request({'message': {'data': data}}))
        self.assertEqual(result[1], 403)
        self.assert_no_gcs_or_dataflow_calls()

    def test_other_internal_bucket_uri_is_forbidden(self):
        result = self.main.index(_insights('gs://sensitive-internal-bucket/s.txt'))
        self.assertEqual(result[1], 403)
        self.assert_no_gcs_or_dataflow_calls()

    def test_archive_bucket_is_forbidden_even_when_allowlisted(self):
        os.environ['ALLOWED_SOURCE_BUCKETS'] = 'proj-audio-archive'
        result = self.main.index(_insights('gs://proj-audio-archive/a.mp3'))
        self.assertEqual(result[1], 403)
        self.assert_no_gcs_or_dataflow_calls()

    def test_template_bucket_is_forbidden_even_when_allowlisted(self):
        os.environ['ALLOWED_SOURCE_BUCKETS'] = 'proj-dataflow-system'
        os.environ['TEMPLATE_BUCKET'] = 'gs://proj-dataflow-system/'
        uri = 'gs://proj-dataflow-system/templates/redactor.json'
        result = self.main.index(_insights(uri))
        self.assertEqual(result[1], 403)
        self.assert_no_gcs_or_dataflow_calls()

    def test_explicit_allowlist_replaces_project_default(self):
        os.environ['ALLOWED_SOURCE_BUCKETS'] = ' ingest-a , ingest-b '
        result = self.main.index(_insights('gs://proj-raw-audio/a.mp3'))
        self.assertEqual(result[1], 403)
        self.assert_no_gcs_or_dataflow_calls()

    def test_explicit_allowlist_bucket_is_processed(self):
        os.environ['ALLOWED_SOURCE_BUCKETS'] = 'ingest-a,ingest-b'
        result = self.main.index(_insights('gs://ingest-b/a.mp3'))
        self.assertEqual(result, ('OK', 200))
        self.bucket.rename_blob.assert_called_once()

    def test_no_project_or_allowlist_fails_closed(self):
        del os.environ['PROJECT_ID']
        result = self.main.index(_insights('gs://proj-raw-audio/a.mp3'))
        self.assertEqual(result[1], 403)
        self.assert_no_gcs_or_dataflow_calls()

    def test_path_traversal_name_is_rejected(self):
        result = self.main.index(_insights('gs://proj-raw-audio/../secret.txt'))
        self.assertEqual(result[1], 400)
        self.assert_no_gcs_or_dataflow_calls()

    def test_leading_slash_name_is_rejected(self):
        result = self.main.index(_insights('gs://proj-raw-audio//etc/a.mp3'))
        self.assertEqual(result[1], 400)
        self.assert_no_gcs_or_dataflow_calls()

    def test_control_character_name_is_rejected(self):
        result = self.main.index(_insights('gs://proj-raw-audio/a\n.mp3'))
        self.assertEqual(result[1], 400)
        self.assert_no_gcs_or_dataflow_calls()

    def test_unicode_space_name_is_processed(self):
        uri = 'gs://proj-raw-audio/\u901a\u8a71\u3000a\u00a0b.mp3'
        result = self.main.index(_insights(uri))
        self.assertEqual(result, ('OK', 200))
        self.bucket.rename_blob.assert_called_once()

    def test_blank_name_is_rejected(self):
        result = self.main.index(_insights('gs://proj-raw-audio/ '))
        self.assertEqual(result[1], 400)
        self.assert_no_gcs_or_dataflow_calls()

    def test_empty_bucket_uri_is_forbidden(self):
        result = self.main.index(_insights('gs:///a.mp3'))
        self.assertEqual(result[1], 403)
        self.assert_no_gcs_or_dataflow_calls()

    def test_malformed_uri_is_acked_without_side_effects(self):
        result = self.main.index(_insights('gs://proj-raw-audio'))
        self.assertEqual(result, ('OK', 200))
        self.assert_no_gcs_or_dataflow_calls()

    def test_non_gcs_uri_is_acked_without_side_effects(self):
        result = self.main.index(_insights('https://proj-raw-audio/a.mp3'))
        self.assertEqual(result, ('OK', 200))
        self.assert_no_gcs_or_dataflow_calls()


class InsightsTriggerTest(TriggerTestBase, unittest.TestCase):
    SERVICE = 'cloud-run-insights-trigger'


class GcsTriggerTest(TriggerTestBase, unittest.TestCase):
    SERVICE = 'cloud-run-gcs-trigger'


if __name__ == '__main__':
    unittest.main()
