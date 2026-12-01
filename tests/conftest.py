import os

# Run Qt without a display so the GUI tests work on any machine or CI runner.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
