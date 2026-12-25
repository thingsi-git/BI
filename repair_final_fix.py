from pathlib import Path

path = Path("final_task_fix.py")
code = path.read_text()

start = code.index("pattern = (")
end = code.index("\ncode, count = re.subn(", start)

corrected = r'''pattern = (
    r"(?ms)^    def generate_farmer_attrition_tasks"
    r"\(self\):.*?(?=^    def [A-Za-z_]\w*\(|\Z)"
)
'''

code = code[:start] + corrected + code[end:]

compile(code, str(path), "exec")
path.write_text(code)

print("SUCCESS: Method matching pattern corrected")
