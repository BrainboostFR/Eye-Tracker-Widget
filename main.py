import sys
import json
import os
import math
import random
import datetime
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QSlider, QPushButton, QSystemTrayIcon, 
                             QMenu, QStyle, QColorDialog, QCheckBox, QMessageBox)
from PySide6.QtCore import Qt, QTimer, QPoint, QPointF
from PySide6.QtGui import (QPainter, QColor, QRadialGradient, QPen, 
                          QPainterPath, QAction, QGuiApplication)

SETTINGS_FILE = "settings.json"

class EyeSettings:
    def __init__(self):
        self.defaults = {
            "pos_x": 100,
            "pos_y": 100,
            "eye_size": 250,
            "iris_color": [32, 122, 158],
            "inertia": 0.08,
            "auto_color": False,
            "dual_eyes": True,
            "eye_spacing": 280
        }
        self.data = self.load()

    def load(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r") as f:
                    return {**self.defaults, **json.load(f)}
            except:
                return self.defaults.copy()
        return self.defaults.copy()

    def save(self):
        with open(SETTINGS_FILE, "w") as f:
            json.dump(self.data, f)

    def reset(self):
        self.data = self.defaults.copy()
        self.save()

class EyeOverlay(QWidget):
    def __init__(self, settings, is_left_eye=True):
        super().__init__()
        self.settings = settings
        self.is_left_eye = is_left_eye
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        self.iris_offset = QPointF(0, 0)
        self.pupil_size_ratio = 0.3
        self.lid_factor = 0.0
        self._drag_pos = None

        self.render_timer = QTimer(self)
        self.render_timer.timeout.connect(self.update_frame)
        self.render_timer.start(16)
        self.update_geometry()

    def update_geometry(self):
        size = self.settings.data["eye_size"]
        self.setFixedSize(size, int(size * 0.7))
        if self.is_left_eye:
            self.move(self.settings.data["pos_x"], self.settings.data["pos_y"])
        else:
            self.move(self.settings.data["pos_x"] + self.settings.data["eye_spacing"], self.settings.data["pos_y"])

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._drag_pos:
            new_pos = event.globalPosition().toPoint() - self._drag_pos
            if self.is_left_eye:
                self.settings.data["pos_x"], self.settings.data["pos_y"] = new_pos.x(), new_pos.y()
            else:
                self.settings.data["pos_x"] = new_pos.x() - self.settings.data["eye_spacing"]
                self.settings.data["pos_y"] = new_pos.y()
            QApplication.instance().update_eyes_geometry()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        self.settings.save()

    def update_frame(self):
        app = QApplication.instance()
        target = app.shared_target_offset
        self.lid_factor = app.shared_lid_factor
        
        inertia = self.settings.data["inertia"]
        self.iris_offset += (target - self.iris_offset) * inertia
        
        dist = math.sqrt(target.x()**2 + target.y()**2)
        max_dist = self.width() * 0.22
        target_p = 0.25 + (dist / max_dist * 0.15) if max_dist > 0 else 0.25
        self.pupil_size_ratio += (target_p - self.pupil_size_ratio) * 0.05
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        center = QPointF(w/2, h/2)
        iris_center = center + self.iris_offset
        iris_rad = w * 0.25

        path = QPainterPath()
        path.addEllipse(5, 5, w-10, h-10)
        painter.setClipPath(path)
        painter.setBrush(QColor(245, 245, 245))
        painter.drawEllipse(5, 5, w-10, h-10)

        color = QApplication.instance().get_current_color()
        grad = QRadialGradient(iris_center, iris_rad)
        grad.setColorAt(0, QColor(0, 20, 40))
        grad.setColorAt(0.6, color)
        grad.setColorAt(1, color.darker(200))
        painter.setBrush(grad)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(iris_center, iris_rad, iris_rad)

        painter.setPen(QPen(QColor(255, 255, 255, 35), 1))
        for i in range(0, 360, 5):
            a = math.radians(i)
            p1 = iris_center + QPointF(math.cos(a)*iris_rad*self.pupil_size_ratio, math.sin(a)*iris_rad*self.pupil_size_ratio)
            p2 = iris_center + QPointF(math.cos(a)*iris_rad, math.sin(a)*iris_rad)
            painter.drawLine(p1, p2)

        painter.setBrush(Qt.black)
        painter.drawEllipse(iris_center, iris_rad*self.pupil_size_ratio, iris_rad*self.pupil_size_ratio)
        
        reflet_pos = center + QPointF(-iris_rad*0.3, -iris_rad*0.4)
        painter.setBrush(QColor(255, 255, 255, 80))
        painter.drawEllipse(reflet_pos, iris_rad*0.2, iris_rad*0.3)

        if self.lid_factor > 0:
            painter.setBrush(QColor(18, 18, 18))
            h_lid = h * self.lid_factor * 0.6
            painter.drawRect(0, 0, w, int(h_lid))
            painter.drawRect(0, int(h - h_lid), w, h)

class SettingsWindow(QWidget):
    def __init__(self, settings, app_instance):
        super().__init__()
        self.settings, self.app_instance = settings, app_instance
        self.setWindowTitle("Configuration de l'Œil")
        self.setFixedSize(400, 350)
        
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Taille des yeux :"))
        self.s_size = QSlider(Qt.Horizontal)
        self.s_size.setRange(25, 600); self.s_size.setValue(settings.data["eye_size"])
        self.s_size.valueChanged.connect(self.sync)
        layout.addWidget(self.s_size)

        layout.addWidget(QLabel("Inertie du regard :"))
        self.s_iner = QSlider(Qt.Horizontal)
        self.s_iner.setRange(1, 30); self.s_iner.setValue(int(settings.data["inertia"]*100))
        self.s_iner.valueChanged.connect(self.sync)
        layout.addWidget(self.s_iner)

        layout.addSpacing(15)
        self.chk_dual = QCheckBox("Activer la paire d'yeux")
        self.chk_dual.setChecked(settings.data["dual_eyes"])
        self.chk_dual.toggled.connect(self.toggle_dual)
        layout.addWidget(self.chk_dual)

        layout.addWidget(QLabel("Espacement entre les yeux :"))
        self.s_space = QSlider(Qt.Horizontal)
        self.s_space.setRange(25, 1000); self.s_space.setValue(settings.data["eye_spacing"])
        self.s_space.valueChanged.connect(self.sync)
        layout.addWidget(self.s_space)

        layout.addSpacing(15)
        self.chk_auto = QCheckBox("Cycle circadien (Couleur automatique)")
        self.chk_auto.setChecked(settings.data["auto_color"])
        self.chk_auto.toggled.connect(self.sync)
        layout.addWidget(self.chk_auto)

        btn_color = QPushButton("Choisir couleur manuelle")
        btn_color.clicked.connect(self.pick_color)
        layout.addWidget(btn_color)

        layout.addStretch()
        btn_reset = QPushButton("Réinitialiser tout")
        btn_reset.setStyleSheet("background-color: #833; color: white; padding: 8px;")
        btn_reset.clicked.connect(self.reset)
        layout.addWidget(btn_reset)

        btn_close = QPushButton("Fermer")
        btn_close.clicked.connect(self.hide)
        layout.addWidget(btn_close)
        self.setLayout(layout)

    def toggle_dual(self, checked):
        self.settings.data["dual_eyes"] = checked
        self.app_instance.rebuild_eyes()
        self.settings.save()

    def pick_color(self):
        c = self.settings.data["iris_color"]
        color = QColorDialog.getColor(QColor(c[0], c[1], c[2]), self)
        if color.isValid():
            self.settings.data["iris_color"] = [color.red(), color.green(), color.blue()]
            self.settings.data["auto_color"] = False
            self.chk_auto.setChecked(False)
            self.settings.save()

    def sync(self):
        self.settings.data["eye_size"] = self.s_size.value()
        self.settings.data["inertia"] = self.s_iner.value() / 100.0
        self.settings.data["auto_color"] = self.chk_auto.isChecked()
        self.settings.data["eye_spacing"] = self.s_space.value()
        self.app_instance.update_eyes_geometry()
        self.settings.save()

    def reset(self):
        if QMessageBox.warning(self, "Reset", "Réinitialiser ?", QMessageBox.Yes|QMessageBox.No) == QMessageBox.Yes:
            self.settings.reset()
            self.s_size.setValue(self.settings.data["eye_size"])
            self.s_iner.setValue(int(self.settings.data["inertia"]*100))
            self.chk_dual.setChecked(self.settings.data["dual_eyes"])
            self.s_space.setValue(self.settings.data["eye_spacing"])
            self.chk_auto.setChecked(self.settings.data["auto_color"])
            self.app_instance.rebuild_eyes()

class EyeApp(QApplication):
    def __init__(self, args):
        super().__init__(args)
        self.setQuitOnLastWindowClosed(False)
        self.settings = EyeSettings()
        
        self.shared_target_offset = QPointF(0, 0)
        self.shared_lid_factor = 0.0
        
        self.left_eye = None
        self.right_eye = None
        self.rebuild_eyes()
        
        self.settings_win = SettingsWindow(self.settings, self)
        self.setup_tray()
        
        self.logic_timer = QTimer()
        self.logic_timer.timeout.connect(self.update_logic)
        self.logic_timer.start(16)

        self.blink_trigger = QTimer()
        self.blink_trigger.timeout.connect(self.trigger_blink)
        self.blink_trigger.start(random.randint(3000, 6000))

    def update_logic(self):
        mouse_pos = self.left_eye.cursor().pos()
        ref_x = self.settings.data["pos_x"] + (self.left_eye.width() / 2)
        if self.settings.data["dual_eyes"]:
            ref_x += self.settings.data["eye_spacing"] / 2
        ref_y = self.settings.data["pos_y"] + (self.left_eye.height() / 2)
        
        dx, dy = mouse_pos.x() - ref_x, mouse_pos.y() - ref_y
        angle = math.atan2(dy, dx)
        max_dist = self.left_eye.width() * 0.22
        dist = min(math.sqrt(dx**2 + dy**2) / 12, max_dist)
        self.shared_target_offset = QPointF(math.cos(angle) * dist, math.sin(angle) * dist)

    def trigger_blink(self):
        self.shared_lid_factor = 1.0
        QTimer.singleShot(150, self.end_blink)
        self.blink_trigger.setInterval(random.randint(2500, 9000))

    def end_blink(self):
        self.shared_lid_factor = 0.0

    def get_current_color(self):
        if not self.settings.data["auto_color"]:
            c = self.settings.data["iris_color"]
            return QColor(c[0], c[1], c[2])
        h = datetime.datetime.now().hour
        if 6 <= h < 12: return QColor(110, 190, 255)
        elif 12 <= h < 18: return QColor(32, 122, 158)
        elif 18 <= h < 22: return QColor(220, 110, 50)
        else: return QColor(70, 0, 10)

    def rebuild_eyes(self):
        if self.left_eye: self.left_eye.close()
        if self.right_eye: self.right_eye.close()
        self.left_eye = EyeOverlay(self.settings, is_left_eye=True)
        self.left_eye.show()
        if self.settings.data["dual_eyes"]:
            self.right_eye = EyeOverlay(self.settings, is_left_eye=False)
            self.right_eye.show()

    def update_eyes_geometry(self):
        if self.left_eye: self.left_eye.update_geometry()
        if self.right_eye: self.right_eye.update_geometry()

    def setup_tray(self):
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
        menu = QMenu()
        menu.addAction("Réglages", self.settings_win.show)
        menu.addSeparator()
        q = QAction("Quitter", self)
        q.triggered.connect(sys.exit)
        menu.addAction(q)
        self.tray.setContextMenu(menu)
        self.tray.show()

if __name__ == "__main__":
    app = EyeApp(sys.argv)
    sys.exit(app.exec())
