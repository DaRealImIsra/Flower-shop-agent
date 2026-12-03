import os

# Tests must never touch the real database file
os.environ["FLOWER_DB"] = ":memory:"
