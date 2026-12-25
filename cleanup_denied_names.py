from pathlib import Path
from datetime import datetime
import re

path = Path("task.py")
original = path.read_text()

backup = Path(
    f"task.py.bak_denied_{datetime.now():%Y%m%d_%H%M%S}"
)

replacements = {
    "IBPF_DENIED_BY_BUSINESS": "IBPF_DENIED",
    "RFS_DENIED_BY_BUSINESS": "RFS_DENIED",

    "IBPF Denied by Business": "IBPF Denied",
    "RFS Denied by Business": "RFS Denied",

    "IBPF DENIED BY BUSINESS": "IBPF DENIED",
    "RFS DENIED BY BUSINESS": "RFS DENIED",

    "generate_ibpf_denied_by_business_tasks":
        "generate_ibpf_denied_tasks",

    "generate_rfs_denied_by_business_tasks":
        "generate_rfs_denied_tasks",
}

code = original

for old, new in replacements.items():
    count = code.count(old)
    code = code.replace(old, new)
    print(f"{old} -> {new} | Replaced: {count}")

# Check that the existing task conditions are preserved.
if "BTRIM(response_type) = 'Farm Rejected'" not in code:
    raise RuntimeError("IBPF task condition not found")

if "UPPER(BTRIM(farmer_confirmation)) = 'NO'" not in code:
    raise RuntimeError("RFS task condition not found")

# Verify method definitions and execution calls.
for method in (
    "generate_ibpf_denied_tasks",
    "generate_rfs_denied_tasks",
):
    if code.count(f"def {method}(self):") != 1:
        raise RuntimeError(f"Invalid method definition: {method}")

    if code.count(f"self.{method}()") != 1:
        raise RuntimeError(f"Invalid execution call: {method}")

# Ensure obsolete terminology is gone.
if re.search(r"denied[\s_]+by[\s_]+business", code, re.I):
    raise RuntimeError("Old Denied by Business reference remains")

# Validate Python syntax before writing.
compile(code, str(path), "exec")

backup.write_text(original)
path.write_text(code)

print("\nSUCCESS: Denied task names standardized")
print("Backup:", backup)
print("Existing task generation conditions preserved")
