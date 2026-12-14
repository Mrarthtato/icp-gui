"""Dialogs for the beta write features (see beta.py). Every save is previewed as a dry run and
confirmed before anything is sent to iCloud."""

from __future__ import annotations

import json
import sys

from PySide6.QtCore import (QElapsedTimer, QEventLoop, QPointF, QProcess, QProcessEnvironment,
                            QRectF, QSize, Qt, QTimer, Signal)
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QCheckBox, QDialog, QDialogButtonBox, QFormLayout,
                               QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
                               QVBoxLayout)

from . import beta, model

WARNING = (
    "<b>This writes to your real iCloud Keychain.</b><br><br>"
    "Changes reach your iPhone, iPad and Mac. Apple doesn't document how this works, the code "
    "was tested by its author on one account only, and upstream <code>icp</code> chose not to "
    "include it. A bug or a change on Apple's side could corrupt, duplicate or lose an entry."
    "<br><br>Try it on a throwaway login first.")


PHRASE = "I understand the risks"
HOLD_MS = 3000
_RED = "#ff0000"


class HoldBox(QAbstractButton):
    """A big red checkbox that ticks only after being held down (mouse or Space). Letting go
    early empties it again."""

    held = Signal()

    def __init__(self):
        super().__init__(cursor=Qt.PointingHandCursor)
        self.done = False
        self._clock = QElapsedTimer()
        self._timer = QTimer(self, interval=30, timeout=self._step)
        self.pressed.connect(self._start)
        self.released.connect(self._stop)

    def sizeHint(self) -> QSize:
        return QSize(460, 110)

    def progress(self) -> float:
        if self.done:
            return 1.0
        return min(1.0, self._clock.elapsed() / HOLD_MS) if self._timer.isActive() else 0.0

    def _start(self) -> None:
        if not self.done:
            self._clock.start()
            self._timer.start()

    def _stop(self) -> None:
        self._timer.stop()
        self.update()

    def _step(self) -> None:
        if not self.isDown():  # the pointer was dragged off the box
            self._stop()
        elif self._clock.elapsed() >= HOLD_MS:
            self.done = True
            self._stop()
            self.held.emit()
        else:
            self.update()

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        red = QColor(_RED)
        frame = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        p.setPen(QPen(red, 4))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(frame, 14, 14)
        fill = QColor(_RED)
        fill.setAlpha(70)
        p.setPen(Qt.NoPen)
        p.setBrush(fill)
        p.drawRoundedRect(QRectF(frame.x(), frame.y(), frame.width() * self.progress(),
                                 frame.height()), 14, 14)
        box = QRectF(frame.x() + 18, frame.center().y() - 27, 54, 54)
        p.setPen(QPen(red, 5))
        p.setBrush(red if self.done else Qt.NoBrush)
        p.drawRoundedRect(box, 10, 10)
        if self.done:
            p.setPen(QPen(QColor("#ffffff"), 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            x, y = box.x(), box.y()
            p.drawPolyline([QPointF(x + 12, y + 29),
                            QPointF(x + 23, y + 40),
                            QPointF(x + 43, y + 16)])
        font = QFont(self.font())
        font.setPointSize(13)
        font.setBold(True)
        p.setFont(font)
        p.setPen(red)
        text = QRectF(box.right() + 18, frame.y(), frame.right() - box.right() - 30,
                      frame.height())
        label = "I understand there is a chance this might break everything."
        if not self.done:
            label += "\n(press and hold)"
        p.drawText(text, Qt.AlignVCenter | Qt.TextWordWrap, label)


class EnableDialog(QDialog):
    """Hold the red box and type the phrase; only then can editing be turned on."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Enable beta editing?")
        self.setMinimumWidth(500)
        col = QVBoxLayout(self)
        col.setSpacing(14)
        warning = QLabel(WARNING, wordWrap=True, textFormat=Qt.RichText)
        col.addWidget(warning)
        self.box = HoldBox()
        col.addWidget(self.box)
        col.addWidget(QLabel(f"Then type <b>{PHRASE}</b>:"))
        self.phrase = QLineEdit(objectName="field", placeholderText=PHRASE)
        col.addWidget(self.phrase)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.enable = buttons.addButton("Enable", QDialogButtonBox.AcceptRole)
        # Enter in the text field must not press anything by itself.
        for b in buttons.buttons():
            b.setAutoDefault(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        col.addWidget(buttons)
        self.box.held.connect(self._check)
        self.phrase.textChanged.connect(self._check)
        self._check()

    def _check(self, *_) -> None:
        typed = self.phrase.text().strip().rstrip(".").lower() == PHRASE.lower()
        self.enable.setEnabled(self.box.done and typed)


def confirm_enable(parent) -> bool:
    return EnableDialog(parent).exec() == QDialog.Accepted


class LoginDialog(QDialog):
    """Edit `credential`, or add a new login when it is None."""

    def __init__(self, window, backend, credential=None):
        super().__init__(window)
        self._w, self._backend, self._c = window, backend, credential
        self._busy = False
        self.setWindowTitle("Edit login (beta)" if credential else "New login (beta)")
        self.setMinimumWidth(440)
        col = QVBoxLayout(self)
        warning = QLabel("Beta: saving changes your real iCloud Keychain on all your devices.",
                         objectName="summary", wordWrap=True)
        warning.setProperty("state", "warn")
        col.addWidget(warning)

        form = QFormLayout()
        col.addLayout(form)
        c = credential
        self._old = {"site": model.website(c) if c else "", "username": c.username if c else "",
                     "password": c.password if c else "", "title": c.title if c else "",
                     "notes": c.notes if c else "", "totp": ""}

        def field(label: str, key: str, placeholder: str = "") -> QLineEdit:
            edit = QLineEdit(self._old[key], objectName="field", placeholderText=placeholder)
            form.addRow(label, edit)
            return edit

        self.site = field("Website", "site", "example.com")
        self.username = field("User name", "username")
        self.password = field("Password", "password")
        self.password.setEchoMode(QLineEdit.Password)
        show = QCheckBox("Show password")
        show.toggled.connect(lambda on: self.password.setEchoMode(
            QLineEdit.Normal if on else QLineEdit.Password))
        form.addRow("", show)
        self.title = field("Title", "title")
        self.totp = field("Code setup key", "totp",
                          "Leave empty to keep" if c and c.totp else "otpauth:// or base32")
        self.remove_code = QCheckBox("Remove the verification code")
        if c and c.totp:
            form.addRow("", self.remove_code)
        self.notes = QPlainTextEdit(self._old["notes"])
        self.notes.setFixedHeight(80)
        form.addRow("Notes", self.notes)

        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        buttons.addButton("Preview…", QDialogButtonBox.AcceptRole)
        if c:
            trash = QPushButton("Move to Recently Deleted…")
            buttons.addButton(trash, QDialogButtonBox.ResetRole)
            trash.clicked.connect(lambda: self._submit({"trash": True}))
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        self._buttons = buttons
        col.addWidget(buttons)

    def reject(self) -> None:
        if not self._busy:  # never abandon a write halfway
            super().reject()

    def _values(self) -> dict:
        return {"site": self.site.text().strip(), "username": self.username.text(),
                "password": self.password.text(), "title": self.title.text(),
                "notes": self.notes.toPlainText(), "totp": self.totp.text().strip()}

    def _save(self) -> None:
        new = self._values()
        if self._c:
            data = beta.changes(self._old, new, self.remove_code.isChecked())
            if not data:
                QMessageBox.information(self, "Nothing to change", "No field was changed.")
                return
        else:
            if not (new["site"] and new["username"] and new["password"]):
                QMessageBox.information(self, "Missing details",
                                        "A website, user name and password are needed.")
                return
            data = {"site": new["site"], "user": new["username"], "password": new["password"]}
            data.update({k: new[k] for k in ("title", "notes", "totp") if new[k]})
        self._submit(data)

    def _run(self, data: dict, apply: bool) -> dict:
        """Run the backend without freezing the window."""
        args = (beta.edit_arguments(self._c.domain, self._c.username, apply) if self._c
                else beta.add_arguments(apply))
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONPATH", str(self._backend))
        if self._w.anisette_url:
            env.insert("ICP_ANISETTE_URL", self._w.anisette_url)
        proc = QProcess(self)
        proc.setProcessEnvironment(env)
        proc.setWorkingDirectory(str(self._backend))
        loop = QEventLoop()
        proc.finished.connect(loop.quit)
        proc.errorOccurred.connect(lambda e: e == QProcess.FailedToStart and loop.quit())
        self._busy = True
        self.setEnabled(False)
        proc.start(sys.executable, ["-m", "icp", *args])
        proc.write((json.dumps(data) + "\n").encode())  # `add` reads exactly one line
        proc.closeWriteChannel()
        loop.exec()
        self._busy = False
        self.setEnabled(True)
        result = beta.parse(bytes(proc.readAllStandardOutput()).decode(errors="replace"),
                            bytes(proc.readAllStandardError()).decode(errors="replace"))
        proc.deleteLater()
        return result

    def _submit(self, data: dict) -> None:
        preview = self._run(data, apply=False)
        if not preview["ok"]:
            self._fail(preview["error"])
            return
        box = QMessageBox(QMessageBox.Warning, "Save to iCloud?",
                          "This will change your iCloud Keychain on all your devices:",
                          QMessageBox.Cancel, self)
        box.setTextFormat(Qt.PlainText)
        box.setInformativeText(beta.describe(preview))
        save = box.addButton("Save to iCloud", QMessageBox.AcceptRole)
        box.setDefaultButton(QMessageBox.Cancel)
        box.exec()
        if box.clickedButton() is not save:
            return
        result = self._run(data, apply=True)
        self._w.reload()
        if not result["ok"]:
            self._fail(result["error"])
            return
        self.accept()
        self._w.toast.show_message("Saved to iCloud. Check it on an Apple device.", 6000)
        if result.get("backups"):
            done = QMessageBox(QMessageBox.Information, "Saved",
                               "The previous version was backed up. To put it back:",
                               QMessageBox.Ok, self._w)
            done.setTextInteractionFlags(Qt.TextSelectableByMouse)
            done.setInformativeText("\n\n".join(
                beta.command(self._backend, "restore", u, "--apply") for u in result["backups"]))
            done.exec()

    def _fail(self, error: str) -> None:
        if "blocked" in error:
            error += ("\n\nCheck your entries on an Apple device, then lift the block with:\n"
                      + beta.command(self._backend, "write-state", "--clear"))
        box = QMessageBox(QMessageBox.Warning, "Not saved", error, QMessageBox.Ok, self)
        box.setTextFormat(Qt.PlainText)
        box.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.exec()
