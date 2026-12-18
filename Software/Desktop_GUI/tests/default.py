'''
This file is used for testing the GUI without requiring a real robot or network connection. It uses fake 
classes to simulate the robot and its modules, as well as the ROS and DNS workers. The default_scenario 
function sets up a default scenario for testing purposes, where a fake robot with an X-configuration mecanum 
setup is created and connected to the GUI. The GUI is then run in a QApplication loop, allowing for testing 
of the GUI's functionality and behavior.

Run from project root (Desktop_GUI) using py -m tests.default
'''

#Base functionality
import sys
from PyQt6.QtWidgets import QApplication
from gui import MainWindow

#Dupe classes to simulate the robot and its modules, as well as th ROS and DNS workers
#These are used for testing the GUI without requiring a real robot or network connection.
from testing.fake_robot import FakeRobot, FakeModule
from testing.fake_connection import FakeAvailabilityMonitor, FakeDNSWorker
from testing.fake_stream import FakeStreamWorker


# def _bot_state(ids, voltage=12.0):
#     """Build a BotState-shaped dict. `ids` maps slot -> hardware ID for occupied slots."""
#     return {
#         "active_paths": [slot in ids for slot in range(6)],
#         "device_ids": [ids.get(slot, 0) for slot in range(6)],
#         "voltage": voltage,
#         "velocity": {"linear": {"x": 0.0, "y": 0.0, "z": 0.0},
#                      "angular": {"x": 0.0, "y": 0.0, "z": 0.0}},
#     }
    

def default_scenario():
    """Describe a default scenario for testing purposes. 
    
    """
    robot = FakeRobot()
    #Describe an X-configuration mecanum setup, where 0x02 is a "left" wheel, 0x03 is a "right" wheel
    #Wheels show up in slots 0, 2, 3, 5. No checksum failures, we want to test that the GUI can handle the base case
    # of a robot with 4 wheels and no errors. The voltage starts at 12V and drops by 0.01V per tick, but never below 10.5V.
    module_configuration = [0x02, 0x00, 0x03, 0x02, 0x00, 0x03]
    for slot, hw_id in enumerate(module_configuration):
        if hw_id != 0:
            robot.connect_module(FakeModule(hw_id), slot)
    
    #Insantiate the gui and run the update loop for a few ticks, checking that the GUI state matches the expected state of the robot.
    app = QApplication(sys.argv)
    window = MainWindow(ros_worker_class=lambda: FakeStreamWorker(robot), dns_worker_class=FakeDNSWorker, availability_monitor_class=FakeAvailabilityMonitor)
    #Throw in some stuff to add the fake robot into the mix
    window.show()
    sys.exit(app.exec())
    
    #TODO: Consider adding things to the default scenario, such as the voltage dropping or specific module info getting updated
    # to create a more dynamic test scenario. For now, we'll check that the fake classes are working
    # and that the GUI development can advance accordingly.
    
if __name__ == "__main__":
    default_scenario()