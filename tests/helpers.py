import time

from PySide6.QtCore import QCoreApplication


def wait_for(condition, timeout=20.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        QCoreApplication.processEvents()
        if condition():
            return True
        time.sleep(0.02)
    return False


TRACKED: list = []


def track(page):
    TRACKED.append(page)
    return page


def shutdown_tracked() -> None:
    if not TRACKED:
        return
    from shadowcr3_na.gui.tasks import TaskRunner

    for page in TRACKED:
        page.shutdown()
        runners = [r for r in vars(page).values() if isinstance(r, TaskRunner)]
        wait_for(lambda r=runners: not any(x.busy for x in r), 10)
    TRACKED.clear()
