import os

# Set before the app is imported so tests do not depend on the developer's shell.
os.environ["DEMO_PASSCODE"] = "demo"
os.environ.pop("DEMO_FORCE_CACHED", None)
