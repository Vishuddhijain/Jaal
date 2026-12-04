"""One command: python run.py  (builds the world if missing, scores it, starts the app)."""
import subprocess, sys
from pathlib import Path
R = Path(__file__).parent
if not (R / "data" / "world.json").exists():
    subprocess.check_call([sys.executable, "generate_world.py"], cwd=R)
if not (R / "data" / "business_world.json").exists():
    subprocess.check_call([sys.executable, "generate_businesses.py"], cwd=R)
subprocess.check_call([sys.executable, "evaluate.py"], cwd=R)
subprocess.check_call([sys.executable, "evaluate_business.py"], cwd=R)
subprocess.call([sys.executable, "-m", "streamlit", "run", "app.py"], cwd=R)
