import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config

config.LLM_DISABLED = True                               # tests never call an AI service
config.APP_DATA = Path(tempfile.mkdtemp(prefix="startupbridge-test-"))   # never the real app_data folder
