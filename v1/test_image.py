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

import urllib.request
import json
import base64
import subprocess

def run(cmd):
    return subprocess.check_output(cmd, shell=True).decode('utf-8').strip()

project = run("gcloud config get-value project")
token = run("gcloud auth print-access-token")

req = urllib.request.Request(f"https://gcr.io/v2/{project}/redactor-orchestrator/manifests/latest")
req.add_header("Authorization", f"Bearer {token}")
req.add_header("Accept", "application/vnd.docker.distribution.manifest.v2+json")

try:
    res = urllib.request.urlopen(req)
    data = json.loads(res.read())
    print("Latest digest:", data.get('config', {}).get('digest'))
except Exception as e:
    print("Error:", e)
