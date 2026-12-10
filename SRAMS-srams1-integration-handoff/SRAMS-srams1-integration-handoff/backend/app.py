"""
Compatibility entry point so `python backend/app.py` keeps working.
The application itself lives in the `app/` package; `run.py` is the canonical launcher.
"""

from run import main

if __name__ == "__main__":
    main()
