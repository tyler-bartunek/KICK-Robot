"""
FakeStreamWorker: a drop-in ROS_StreamWorker for GUI development without a Pi.

It subclasses the real worker, so the real parsing code (_bot_state_callback,
log_callback) runs unchanged and all signals are inherited -- the fake cannot
drift from the real signal surface. Only the transport (roslibpy) is replaced.
"""
from PyQt6.QtCore import QTimer, pyqtSlot
from time import perf_counter

from ros_bridge.ROS_Stream import ROS_StreamWorker
from .fake_robot import FakeRobot


class FakeROSClient:
    """Stands in for roslibpy.Ros: just the attributes/methods the worker touches."""

    def __init__(self, robot: FakeRobot = None):
        self.is_connected = False
        self._robot = robot

    def run(self):
        self.is_connected = True
        
    def connect(self):
        self.is_connected = True

    def terminate(self):
        self.is_connected = False


class FakeTopic:
    """Stands in for roslibpy.Topic. Records publishes so tests can assert on them."""

    def __init__(self, client: FakeROSClient, name: str, message_type: str):
        self.client = client
        self.name = name
        self.message_type = message_type
        self.is_advertised = False
        self._callback = None

    def subscribe(self, callback):
        self._callback = callback

    def unsubscribe(self):
        self._callback = None

    def advertise(self):
        self.is_advertised = True

    def unadvertise(self):
        self.is_advertised = False

    def publish(self, message):
        # The FakeTopic doesn't actually send messages anywhere, but we can log or store them if needed for testing.
        return message



class FakeStreamWorker(ROS_StreamWorker):

    def __init__(self, robot: FakeRobot, interval_ms = 50, parent=None):
        
        super().__init__(parent)
        self._timer = None
        self._tick = 0
        self._robot = robot
        self._interval_ms = interval_ms

    @pyqtSlot(str, int)
    def connect(self, host="localhost", port=9090):
        self.client = FakeROSClient(self._robot)
        self.client.run()

        self.bot_state_subscriber = FakeTopic(self.client, "/bot_state", "kickbot_interfaces/msg/BotState")
        self.bot_state_subscriber.subscribe(self._bot_state_callback)
        self.receive_time = perf_counter()
        self.rosout_subscriber = FakeTopic(self.client, "/rosout", "rcl_interfaces/msg/Log")
        self.rosout_subscriber.subscribe(self.log_callback)
        self.cmd_vel_publisher = FakeTopic(self.client, "/cmd_vel", "geometry_msgs/Twist")
        self.cmd_vel_publisher.advertise()
        self.cmd_vel_active.emit(self.cmd_vel_publisher.is_advertised)

        # Created here so it lives in whichever thread connect() runs on
        # (the worker thread when started via QThread.started).
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._emit_next)
        self._timer.start(self._interval_ms)
        
    def _emit_next(self):
        """
        Called by the QTimer every interval_ms. Updates the fake robot and emits the bot_state and log signals.
        """
        self._tick += 1
        # For testing, we can simulate a command velocity that changes over time.
        
        if self.cmd_vel_publisher.is_advertised:
            #Publish with the value currently being sent to the ROS StreamWorker via the _velocity_msg_callback.
            #This velocity is passed from a signal within the planner, and is the same velocity that would be sent to a real robot if connected.
            self._robot.update(self._last_velocity)
        else:
            # If cmd_vel is not advertised, we can still update the robot with zero velocity.
            self._robot.update({"linear": {"x": 0.0, "y": 0.0, "z": 0.0}, "angular": {"x": 0.0, "y": 0.0, "z": 0.0}})
        
        # Emit the bot_state and log callbacks with the updated fake robot message
        self._bot_state_callback(self._robot.message["bot_state"])
        self.log_callback(self._robot.message["rosout"])
    

    def disconnect(self, confirm:bool):
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        super().disconnect(confirm)