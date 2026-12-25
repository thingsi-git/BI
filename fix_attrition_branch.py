from pathlib import Path

path = Path("task.py")
code = path.read_text()

start = code.index("    def generate_farmer_attrition_tasks(self):")
end = code.index("    def run(self):", start)

section = code[start:end]

# Include CM code from Iron RNH
old = """                lgorttext,
                branchtext,"""

new = """                lgorttext,
                cm,
                branchtext,"""

if old not in section:
    raise RuntimeError("Source CM mapping not found")

section = section.replace(old, new, 1)

# Use CM as Branch Code and branchtext as Branch Name
old = """            r.branch,
            COALESCE(r.branchtext, f.branchtext),"""

new = """            f.cm::varchar,
            f.branchtext,"""

if old not in section:
    raise RuntimeError("Branch mapping not found")

section = section.replace(old, new, 1)

updated = code[:start] + section + code[end:]

compile(updated, str(path), "exec")
path.write_text(updated)

print("SUCCESS: Farmer Attrition branch mapping corrected")
