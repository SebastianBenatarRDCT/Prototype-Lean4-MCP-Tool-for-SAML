import json
from pathlib import Path
from engine import check_compliance
payload = json.loads(Path(__file__).with_name("example.json").read_text())
print(json.dumps(check_compliance(**payload), indent=2))
