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

import re

regex = r"\b(?:[a-zA-Z0-9.-]+\s+){1,4}at\s+(?:[a-zA-Z0-9.-]+\s*){1,4}(?:dot|com|net|org|edu)\b"

strings = [
    "Or my email address is also at hotmail.com.",
    "Yes my name is John and my email is john at gmail dot com.",
    "a b c at d e f dot org",
    "the quick brown fox at a.com",
    "amber sudduth at hotmail.com",
    "j o h n at a b c dot com"
]

for s in strings:
    print(f"'{s}' -> {re.findall(regex, s)}")
