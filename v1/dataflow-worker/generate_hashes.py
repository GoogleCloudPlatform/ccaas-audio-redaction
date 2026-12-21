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


import subprocess
import sys

def generate_hashes():
    # Install pip-tools if not present (using user install to avoid permission issues)
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--user", "pip-tools"])
    
    # Define requirements
    requirements = [
        "google-cloud-speech",
        "google-cloud-dlp",
        "google-cloud-storage",
        "pydub",
        "ffmpeg-python"
    ]
    
    # Write input file
    with open("requirements.in", "w") as f:
        f.write("\n".join(requirements))
    
    # Run pip-compile
    # We use python -m piptools to run it
    subprocess.check_call([
        sys.executable, "-m", "piptools", "compile", 
        "--generate-hashes", 
        "requirements.in"
    ])
    
    print("Hash generation complete! content is in requirements.txt")

if __name__ == "__main__":
    generate_hashes()
