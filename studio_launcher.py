"""Shared source/frozen launcher. Worker mode imports no graphical interface."""

import sys

if "--academy-worker" in sys.argv:
    from deltatext_studio.academy_worker import main
elif "--worker" in sys.argv:
    from deltatext_studio.worker import main
else:
    from deltatext_studio.app import main

if __name__ == "__main__":
    raise SystemExit(main())
