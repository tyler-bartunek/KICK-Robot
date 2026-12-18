
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
import roslibpy

from kick_core import MODULE_TYPE_MAP  # Import the module type map from kick_core

#Import utility to time how fast bot state messages are coming in
from time import perf_counter

 
def _hw_id_to_type(hw_id: int) -> str:
    return MODULE_TYPE_MAP.get(hw_id, f"UNK({hw_id:#04x})")



class ROS_StreamWorker(QObject):
    """
    Manages the ROS connection and subscriptions, and emits signals to update the GUI.
    """
    # Define signals to communicate with the GUI
    connect_requested = pyqtSignal(str, int)
    connection_failed = pyqtSignal(str)
    connection_lost = pyqtSignal(str)
    request_disconnect = pyqtSignal(bool)
    
    bot_state_updated = pyqtSignal(list)  # Emitted when a new bot state message is received
    message_speed = pyqtSignal(float)  # Emitted to indicate the speed of incoming messages
    battery_updated = pyqtSignal(float) #Emitted when a new battery state is received
    last_vel_updated = pyqtSignal(dict)
    cmd_vel_active = pyqtSignal(bool) #Emitted when the cmd_vel publisher is advertised or unadvertised
    
    last_pose = pyqtSignal(list) #Emitted when a new pose is computed from the last velocity message
    
    log_message = pyqtSignal(str, str) #Emitted for logging messages to the GUI

    def __init__(self, parent=None):
        
        super().__init__(parent)
        self.client = None
        self.bot_state_subscriber = None
        self.rosout_subscriber = None
        self.cmd_vel_publisher = None
        
        self._last_velocity = {"linear":{"x":0.0, "y":0.0, "z":0.0}, "angular":{"x":0.0, "y":0.0, "z":0.0}}
        
        self.connect_requested.connect(self.connect)

    @pyqtSlot(str, int)
    def connect(self, host='localhost', port=9090):
        
        #Initialize the ROS client
        self.client = roslibpy.Ros(host=host, port=port)
        self.client.run()
        print("ROS connection established")

        # Subscribe to bot_state topic
        self.bot_state_subscriber = roslibpy.Topic(self.client, '/bot_state', 'kickbot_interfaces/msg/BotState')
        self.bot_state_subscriber.subscribe(self._bot_state_callback)
        self.receive_time = perf_counter()  # Initialize the receive time for bot_state messages
        
        #Subscribe to the rosout topic for FaultLog widget
        self.rosout_subscriber = roslibpy.Topic(self.client, '/rosout', 'rcl_interfaces/msg/Log')
        self.rosout_subscriber.subscribe(self.log_callback)
        
        # Set to publish to cmd_vel topic
        self.cmd_vel_publisher = roslibpy.Topic(self.client, "/cmd_vel", 'geometry_msgs/Twist')
        self.cmd_vel_publisher.advertise()
        self.cmd_vel_active.emit(self.cmd_vel_publisher.is_advertised)

        

    def _bot_state_callback(self, message: dict):
        """
        Parse BotState and emit bot_state_updated(list[dict]).
 
        Expected ROS message fields:
            active_devices : bool[6]  — True = slot occupied
            device_ids     : int[6]   — hardware ID per slot
            voltage        : float    — voltage readout from ADC for battery monitoring
            velocity       : Twist    — estimated COM velocity of the robot
 
        Emitted list item format (matches RightPanel.refresh_devices):
            {
                "address":  "0xNN",
                "position": "N",
                "type":     "MW" | "SJ" | ...,
                "fault":    bool,
            }
        """
        self.dt = perf_counter() - self.receive_time
        self.message_speed.emit( 1.0 / (self.dt) )  # Calculate and emit the message speed in Hz
        
        active = message.get('active_paths', [False] * 6)
        ids    = message.get('device_ids',     [0]     * 6)
        voltage = message.get('voltage', 3.3)
        
        directions = ['x', 'y', 'z']
        vel_type = ['linear', 'angular']
        vel_default = {vel:{basis:0.0 for basis in directions} for vel in vel_type}
        velocity = message.get('velocity', vel_default)
        
        # print("Emitting voltage and velocity updates")
        self.battery_updated.emit(voltage)
        self.last_vel_updated.emit(velocity)
        self.compute_pose(velocity)  # Update the pose based on the received velocity
        pose_simplified = ([self.pose['linear']['x'], self.pose['linear']['y'], self.pose['angular']['z']])
        self.last_pose.emit(pose_simplified)  # Emit the simplified pose for GUI updates
 
        devices = []
        for slot in range(6):
            if not active[slot]:
                continue
 
            hw_id      = ids[slot]
 
            devices.append({
                "address":  f"0x{hw_id:02X}",
                "position": str(slot),
                "type":     _hw_id_to_type(hw_id),
            })
 
        self.bot_state_updated.emit(devices)
        self.receive_time = perf_counter()  # Update the receive time for bot_state messages
        
    def log_callback(self, message):
        """Callback function triggered every time a new log enters /rosout."""
        # Map numeric ROS 2 severity levels to readable strings
        levels = {10: "DEBUG", 20: "INFO", 30: "WARN", 40: "ERROR", 50: "FATAL"}
        
        level_num = message.get('level', 0)
        level_name = levels.get(level_num, f"UNKNOWN({level_num})")
        node_name = message.get('name', 'unknown_node')
        log_text = message.get('msg', '')
    
        self.log_message.emit(f"[{node_name}]: {log_text}", level_name)
        
    def compute_pose(self, velocity: dict[str, dict[str, float]]) -> None:
        """
        Compute the new pose based on the current velocity and time delta.
        This is a simple dead reckoning calculation.
        """
        # Initialize pose if not already present
        if not hasattr(self, 'pose'):
            self.pose = {vel: {basis: 0.0 for basis in ['x', 'y', 'z']} for vel in ['linear', 'angular']}
        
        # Update pose based on velocity and time delta
        for vel_type in ['linear', 'angular']:
            for basis in ['x', 'y', 'z']:
                self.pose[vel_type][basis] += velocity.get(vel_type, {}).get(basis, 0.0) * self.dt
              
    @pyqtSlot(bool)  
    def zero_pose(self, manual_reset: bool = True) -> None:
        """
        Reset the pose to zero.
        If manual_reset is True, it indicates that the reset was triggered manually by the user.
        """
        self.pose = {vel: {basis: 0.0 for basis in ['x', 'y', 'z']} for vel in ['linear', 'angular']}

    @pyqtSlot(dict)
    def _velocity_msg_callback(self, velocity:dict[str, dict[str,float]]):
        #Send the new velocity command to the device 
        self.cmd_vel_publisher.publish(velocity)
        self._last_velocity = velocity  # Store the last velocity command for use in the fake robot update
        
    
    def push_params(self, params: dict):    
        """
        Push parameters to the robot via the ROS parameter server.
        
        The params dictionary structure is still TBD because I may need
        to tweak parameters of multiple nodes, and the ROS parameter server
        is node-specific. Once the node structure is finalized, this function
        will be updated to handle the correct parameter paths.
        
        We are going to put the actual push into a try-except block
        to catch any strangeness from a bad parameter name or misbehavior of
        the ROS parameter server.
        """
        try:
            for param_name, param_value in params.items():
                self.client.set_param(param_name, param_value)
                self.log_message.emit(f"Set parameter {param_name} to {param_value}", "INFO")
        except Exception as e:
            print(f"Error pushing parameters: {e}")
            self.log_message.emit(f"Error pushing parameters: {e}", "ERROR")
        
        
    def disconnect(self, confirm:bool):
        """Clean shutdown — unsubscribe, unadvertise, close connection."""
        if confirm:
            if self.bot_state_subscriber:
                self.bot_state_subscriber.unsubscribe()
            if self.rosout_subscriber:
                self.rosout_subscriber.unsubscribe()
            if self.cmd_vel_publisher:
                self.cmd_vel_publisher.unadvertise()
            if self.client and self.client.is_connected:
                self.client.terminate()
                self.client = None
            
        