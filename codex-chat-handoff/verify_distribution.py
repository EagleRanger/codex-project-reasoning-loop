"""Verify a clean distribution in place. Does not start any client."""
import hashlib,json,shutil,sys
from pathlib import Path
root=Path(__file__).resolve().parent
m=json.loads((root/'distribution.json').read_text('utf-8'))
records=m['files']
actual={p.relative_to(root).as_posix():p for p in root.rglob('*') if p.is_file() and p!=root/'distribution.json'}
bad=sorted(k for k,v in records.items() if k not in actual or actual[k].is_symlink() or hashlib.sha256(actual[k].read_bytes()).hexdigest()!=v)
extra=sorted(set(actual)-set(records))
print(json.dumps(dict(verified=not (bad or extra), changed_or_missing=bad, extra=extra,
  executables={k:bool(shutil.which(k)) for k in ('python','pwsh','node')},
  required=m['requires'],next_step=m['check'],live_verified=False),ensure_ascii=True))
sys.exit(2 if bad or extra else 0)
