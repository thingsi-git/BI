from pathlib import Path

path = Path("task.py")
code = path.read_text()

start_marker = "    def generate_ibpf_denied_by_business_tasks(self):"

if start_marker not in code:
    raise RuntimeError("IBPF task-generation method not found")

start = code.index(start_marker)

end = code.find("\n    def ", start + len(start_marker))
if end == -1:
    end = code.find("\nif __name__", start)
if end == -1:
    end = len(code)

section = code[start:end]

old = "BTRIM(response_type) = 'Denied By Business'"
new = "BTRIM(response_type) = 'Farm Rejected'"

if old not in section:
    raise RuntimeError("Original IBPF condition not found")

section = section.replace(old, new, 1)

updated = code[:start] + section + code[end:]

compile(updated, str(path), "exec")
path.write_text(updated)

print("SUCCESS: IBPF condition updated to Farm Rejected")
