from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QButtonGroup
)

from PyQt6.QtCore import Qt as _Qt

from .Planner import Planner


class Manual_Control(QWidget):
    """
    Keyboard / gamepad selector + D-pad jog buttons + live vel readout.
    Keyboard arrow keys are captured at window level and forwarded here.
    """

    # Jog speed (m/s and rad/s) — tune per platform
    JOG_LINEAR  = 0.3
    JOG_ANGULAR = 0.5
    
    _KEY_VEL = {
        _Qt.Key.Key_Up:    ('linear', 'y',  JOG_LINEAR),
        _Qt.Key.Key_Down:  ('linear', 'y', -JOG_LINEAR),
        _Qt.Key.Key_Left:  ('linear', 'x', -JOG_LINEAR),
        _Qt.Key.Key_Right: ('linear', 'x',  JOG_LINEAR),
        _Qt.Key.Key_R:     ('angular', 'z', -JOG_ANGULAR),
        _Qt.Key.Key_E:     ('angular', 'z',  JOG_ANGULAR),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ManualWidget")
        
        self.planner = Planner()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)
        
        self.setFocusPolicy(_Qt.FocusPolicy.StrongFocus)

        # Scheme toggle
        scheme_row = QHBoxLayout()
        scheme_row.setSpacing(6)
        self._scheme_group = QButtonGroup(self)
        for label in ("keyboard", "gamepad"):
            btn = QPushButton(label)
            btn.setObjectName("SchemeButton")
            btn.setCheckable(True)
            btn.clicked.connect(self._on_scheme_changed)
            self._scheme_group.addButton(btn)
            scheme_row.addWidget(btn)
        self._scheme_group.buttons()[0].setChecked(True)
        outer.addLayout(scheme_row)
        
        #Wire the keyboard button to enable self.handle_key_press/release
        
        #Wire the gamepad button to enable d-pad?

        # D-pad + velocity readout
        lower = QHBoxLayout()
        lower.setSpacing(10)
        lower.addLayout(self._build_dpad())
        lower.addLayout(self._build_vel_readout())
        outer.addLayout(lower)
        outer.addStretch()
        
        self._held = set()  # Track currently held keys for velocity adjustments

    def _build_dpad(self) -> QVBoxLayout:
        grid_layout = QVBoxLayout()
        grid_layout.setSpacing(3)

        rows = [
            [None,    "↑",    None ],
            ["←",     "·",    "→"  ],
            [None,    "↓",    None ],
        ]
        
        self._dpad_actions = {
            "↑": ('linear', 'y', self.JOG_LINEAR),
            "↓": ('linear', 'y', -self.JOG_LINEAR),
            "←": ('linear', 'x', -self.JOG_LINEAR),
            "→": ('linear', 'x', self.JOG_LINEAR),
            "·": self.planner.ZERO_VEL,
        }

        for row in rows:
            row_layout = QHBoxLayout()
            row_layout.setSpacing(3)
            for cell in row:
                if cell is None:
                    spacer = QWidget()
                    spacer.setFixedSize(28, 28)
                    row_layout.addWidget(spacer)
                else:
                    btn = QPushButton(cell)
                    btn.setObjectName(
                        "DPadStop" if cell == "·" else "DPadButton"
                    )
                    btn.setFixedSize(28, 28)
                    
                    btn.pressed.connect(lambda c=cell: self._on_dpad_pressed(c))
                    btn.released.connect(self._zero_and_send)
                    row_layout.addWidget(btn)
            grid_layout.addLayout(row_layout)

        return grid_layout

    def _build_vel_readout(self) -> QVBoxLayout:
        layout = QVBoxLayout()
        layout.setSpacing(5)

        self._vx_lbl    = self._vel_row("vx")
        self._vy_lbl    = self._vel_row("vy")
        self._omega_lbl = self._vel_row("omega")

        for entry in (self._vx_lbl, self._vy_lbl, self._omega_lbl):
            layout.addLayout(entry["layout"])
        layout.addStretch()
        return layout

    def _vel_row(self, key: str) -> dict:
        layout = QHBoxLayout()
        layout.setSpacing(6)
        k = QLabel(key)
        k.setObjectName("OrientStatKey")
        v = QLabel("0.00")
        v.setObjectName("OrientStatValue")
        layout.addWidget(k)
        layout.addWidget(v)
        return {"layout": layout, "value": v}
    
    def _on_scheme_changed(self):
        if self._scheme_group.checkedButton().text() == "keyboard":
            self.setFocus()   # explicitly pull focus onto THIS widget, not the button just clicked
        else:
            self.clearFocus() #Release focus for other widgets

    def keyPressEvent(self, event):
        if self._scheme_group.checkedButton().text() != "keyboard" or event.isAutoRepeat():
            super().keyPressEvent(event)   # let Qt's default handling take unhandled/repeat events
            return
        self.handle_key_press(event.key())

    def keyReleaseEvent(self, event):
        if self._scheme_group.checkedButton().text() != "keyboard" or event.isAutoRepeat():
            super().keyReleaseEvent(event)
            return
        self.handle_key_release(event.key())
    
    def _on_dpad_pressed(self, cell):
        if cell == "·":
            self._zero_and_send()
            return
        vel_type, component, adjustment = self._dpad_actions[cell]
        self.adjust_velocity(vel_type, component, adjustment)
        self.send_vel(self.planner.velocity)

    def _on_dpad_released(self):
        self._zero_and_send()
        
    def _zero_and_send(self):

        vel_types = ['linear','angular']
        components = ['x', 'y', 'z']
        for vel in vel_types:
            for comp in components:
                self.adjust_velocity(vel, comp, 0.0)
        self.send_vel(self.planner.velocity)

    def send_vel(self, velocity):
        vx, vy, omega = velocity["linear"]["x"], velocity["linear"]["y"], velocity["angular"]["z"]
        self._vx_lbl["value"].setText(f"{vx:.2f}")
        self._vy_lbl["value"].setText(f"{vy:.2f}")
        self._omega_lbl["value"].setText(f"{omega:.2f}")
        self.planner._send()

    # ------------------------------------------------------------------
    # Call from MainWindow.keyPressEvent / keyReleaseEvent
    # ------------------------------------------------------------------
    
    def handle_key_press(self, key):
        
        #R: clockwise
        #E: CCW
        
        if key in self._KEY_VEL:
            vel_type, component, adjustment = self._KEY_VEL[key]
            self._held.add(key)
            self.apply_held()

    def handle_key_release(self, key):
        if key in self._held:
            self._held.discard(key)
            self.apply_held()

            
    def apply_held(self):
        #Adjust velocity based on currently held keys
        #This is called from handle_key_press and handle_key_release to update the velocity based on the currently held keys.
        #Reset velocity to zero before applying held keys
        for vel_type in ['linear','angular']:
            for component in ['x', 'y', 'z']:
                self.adjust_velocity(vel_type, component, 0.0)
        for key in self._held:
            self.adjust_velocity(*self._KEY_VEL[key])
        self.send_vel(self.planner.velocity)
            
    
    def adjust_velocity(self, vel_type:str, component:str, adjustment:float):
        
        #Tweaks the velocity
        #TODO: Implement something that will ramp up the velocity command to a max value (likely 1) the longer the key/button is pressed
        
        self.planner.velocity[vel_type][component] = adjustment
        
