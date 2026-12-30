"""Register the documents listed in data/kb/manifest.yaml. Safe to run more than once."""

from pathlib import Path

from payguard.db.session import session_scope
from payguard.kb.register import register_all

if __name__ == "__main__":
    with session_scope() as session:
        for title, created in register_all(session, Path("data/kb/manifest.yaml")):
            print(f"{'Registered' if created else 'Already registered'}: {title}")
