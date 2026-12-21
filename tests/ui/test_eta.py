from test_analysis import win  # noqa: F401  (fixture)
from kinemetra.ui.eta import Eta, format_eta


def test_format():
    assert format_eta(42) == "0:42" and format_eta(125) == "2:05" and format_eta(3725) == "1:02:05"


def test_eta_waits_then_estimates():
    t = [0.0]
    e = Eta(lambda: t[0])
    t[0] = 1.0
    assert e.update(0.2) is None                     # troppo presto
    t[0] = 10.0
    assert e.update(0.25) == "mancano 0:30"          # 10 s per il 25 % → 30 s al resto
    assert e.update(-1) is None                      # durata ignota
    t[0] = 20.0
    assert e.update(0.0) is None                     # fase nuova: riparte




def test_worker_cancel_stops_at_next_report(win):  # noqa: F811  (win: serve solo l'applicazione Qt)
    import time

    from PySide6.QtTest import QTest

    from kinemetra.ui.workers import Worker

    seen, flag = [], []

    def job(report):
        for i in range(1000):
            report("x", i / 1000)
            seen.append(i)
            time.sleep(0.005)

    w = Worker(job)
    w.cancelled.connect(lambda: flag.append(1))
    w.start()
    QTest.qWait(60)
    w.cancel()
    w.wait(5000)
    QTest.qWait(50)
    assert flag == [1] and 0 < len(seen) < 1000


def test_stop_button_asks_and_cancels(win, monkeypatch):  # noqa: F811
    import time

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QMessageBox

    win.show()
    assert not win.stop_btn.isVisible()

    def job(report):
        for i in range(2000):
            report("lavoro", i / 2000)
            time.sleep(0.005)

    win._run(job, lambda _r: None)
    QTest.qWait(50)
    assert win.stop_btn.isVisible()
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.No))
    win.stop_btn.click()
    QTest.qWait(50)
    assert win._worker is not None                      # «No»: continua
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    win.stop_btn.click()
    for _ in range(100):
        QTest.qWait(50)
        if win._worker is None:
            break
    assert win._worker is None and not win.stop_btn.isVisible()
    assert "annullata" in win.statusBar().currentMessage()
