import json
import os
import sys
from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QTimer, Qt
from PySide6.QtGui import QPixmap, QTransform
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

DAILY_GOAL_ML = 3000           # 3 liters
GLASS_ML = 250                 # 1 glass per popup (12 glasses/day)
INTERVAL_MINUTES = 60          # Next reminder after clicking "Yes"
SNOOZE_MINUTES = 10            # Snooze duration after clicking "No"
AVATAR_SIZE = 300              # Character height in px
LEFT_MARGIN_PX = 30            # Distance from the literal left edge of the screen
WALK_DURATION_MS = 1600        # Smooth walk from literal left edge into the corner
FRAMES_DIR = "frames"


class WaterBuddy(QWidget):

  def __init__(self):
    super().__init__()
    self.drank_ml = 0
    self.frame_idx = 0
    self.facing_right = True

    with open(os.path.join(FRAMES_DIR, "meta.json")) as f:
      self.durations = json.load(f)["durations"]

    self.frames_left = []
    self.frames_right = []
    flip = QTransform().scale(-1, 1)

    for idx in range(len(self.durations)):
      pm = QPixmap(os.path.join(FRAMES_DIR, f"frame_{idx:04d}.png")).scaled(
          AVATAR_SIZE,
          AVATAR_SIZE,
          Qt.AspectRatioMode.KeepAspectRatio,
          Qt.TransformationMode.FastTransformation,
      )
      self.frames_left.append(pm)
      self.frames_right.append(pm.transformed(flip))

    self.setWindowFlags(
        Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.WindowStaysOnTopHint
        | Qt.WindowType.Tool
        | Qt.WindowType.WindowDoesNotAcceptFocus
    )
    self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)

    layout = QVBoxLayout(self)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)

    self.bubble = QFrame()
    sp = self.bubble.sizePolicy()
    sp.setRetainSizeWhenHidden(True)
    self.bubble.setSizePolicy(sp)
    self.bubble.setStyleSheet("""
        QFrame {
            background-color: white;
            border-radius: 16px;
            border: 1.5px solid #cccccc;
        }
    """)
    bubble_layout = QVBoxLayout(self.bubble)
    bubble_layout.setContentsMargins(14, 10, 14, 10)
    bubble_layout.setSpacing(6)

    self.question_label = QLabel("Riri, did you drink water? 💧")
    self.question_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    self.question_label.setStyleSheet(
        "color: #111111; font-size: 14px; font-weight: bold; border: none;"
    )
    bubble_layout.addWidget(self.question_label)

    self.progress_label = QLabel()
    self.progress_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    self.progress_label.setStyleSheet(
        "color: #555555; font-size: 11px; border: none;"
    )
    bubble_layout.addWidget(self.progress_label)
    self._update_progress_text()

    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)

    yes_btn = QPushButton("Yes")
    yes_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    yes_btn.setStyleSheet("""
        QPushButton {
            background-color: #2563eb;
            color: white;
            font-weight: bold;
            font-size: 12px;
            padding: 5px 16px;
            border-radius: 8px;
            border: none;
        }
        QPushButton:hover { background-color: #1d4ed8; }
    """)
    yes_btn.clicked.connect(self.on_yes)

    no_btn = QPushButton("No")
    no_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    no_btn.setStyleSheet("""
        QPushButton {
            background-color: #e5e7eb;
            color: #111111;
            font-weight: bold;
            font-size: 12px;
            padding: 5px 16px;
            border-radius: 8px;
            border: none;
        }
        QPushButton:hover { background-color: #d1d5db; }
    """)
    no_btn.clicked.connect(self.on_no)

    btn_row.addWidget(yes_btn)
    btn_row.addWidget(no_btn)
    bubble_layout.addLayout(btn_row)
    layout.addWidget(self.bubble)

    self.avatar = QLabel()
    self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
    self.avatar.setPixmap(self.frames_right[0])
    self.avatar.setFixedSize(self.frames_right[0].size())
    layout.addWidget(self.avatar)

    self.adjustSize()
    self.bubble.hide()

    # Walk from literal left edge into bottom-left corner just above the Dock
    screen = QApplication.primaryScreen().availableGeometry()
    self.y_pos = screen.bottom() - self.height() - 6
    self.start_x = screen.left() - self.width() - 20
    self.stop_x = screen.left() + LEFT_MARGIN_PX

    self.anim = QPropertyAnimation(self, b"pos")
    self.anim.setDuration(WALK_DURATION_MS)

    self.frame_timer = QTimer(self)
    self.frame_timer.setSingleShot(True)
    self.frame_timer.timeout.connect(self._next_frame)

    self.next_timer = QTimer(self)
    self.next_timer.setSingleShot(True)
    self.next_timer.timeout.connect(self.walk_in)

    QTimer.singleShot(1500, self.walk_in)

  def _current_frames(self):
    return self.frames_right if self.facing_right else self.frames_left

  def _next_frame(self):
    frames = self._current_frames()
    self.frame_idx = (self.frame_idx + 1) % len(frames)
    self.avatar.setPixmap(frames[self.frame_idx])
    self.frame_timer.start(self.durations[self.frame_idx])

  def _update_progress_text(self):
    liters = self.drank_ml / 1000
    goal_l = DAILY_GOAL_ML / 1000
    self.progress_label.setText(f"{liters:.2f} L / {goal_l:.1f} L today")

  def on_yes(self):
    self.drank_ml += GLASS_ML
    self._update_progress_text()
    self.walk_out(INTERVAL_MINUTES)

  def on_no(self):
    self.walk_out(SNOOZE_MINUTES)

  def walk_in(self):
    if self.drank_ml >= DAILY_GOAL_ML:
      self.question_label.setText("Riri, you hit 3L! Extra sip? 💧")
    else:
      self.question_label.setText("Riri, did you drink water? 💧")

    self.facing_right = True
    self.bubble.hide()
    self.move(self.start_x, self.y_pos)
    self.frame_idx = 0
    self.avatar.setPixmap(self._current_frames()[0])
    self.show()
    self.raise_()
    self.frame_timer.start(self.durations[0])

    self.anim.stop()
    try:
      self.anim.finished.disconnect()
    except RuntimeError:
      pass
    self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    self.anim.setStartValue(QPoint(self.start_x, self.y_pos))
    self.anim.setEndValue(QPoint(self.stop_x, self.y_pos))
    self.anim.finished.connect(self._on_arrived)
    self.anim.start()

  def _on_arrived(self):
    self.bubble.show()

  def walk_out(self, wait_minutes):
    self.pending_wait_ms = wait_minutes * 60 * 1000
    self.facing_right = False
    self.bubble.hide()

    self.anim.stop()
    try:
      self.anim.finished.disconnect()
    except RuntimeError:
      pass
    self.anim.setEasingCurve(QEasingCurve.Type.InCubic)
    self.anim.setStartValue(self.pos())
    self.anim.setEndValue(QPoint(self.start_x, self.y_pos))
    self.anim.finished.connect(self._on_hidden)
    self.anim.start()

  def _on_hidden(self):
    self.frame_timer.stop()
    self.hide()
    self.next_timer.start(self.pending_wait_ms)


if __name__ == "__main__":
  app = QApplication(sys.argv)
  app.setQuitOnLastWindowClosed(False)
  buddy = WaterBuddy()
  sys.exit(app.exec())
