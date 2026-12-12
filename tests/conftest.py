import os

# Windows opened by the tests must not appear on the screen.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
