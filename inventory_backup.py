import yaml
import os
import logging
import paramiko
from datetime import datetime
from typing import Dict, Any, List

# --- Setup Logging ---
# Configure logging to show time, level, and module name
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)


# =================================================================
# 1. ConfigLoader: Responsible for reading and validating the YAML file.
# =================================================================
class ConfigLoader:
    """Handles reading, parsing, and validating device configuration from YAML."""
    
    REQUIRED_GLOBAL_KEYS = ["backup_root_dir", "devices"]
    REQUIRED_DEVICE_KEYS = ["hostname", "ip", "port", "username", "password", "command"]

    def __init__(self, filepath: str):
        self.filepath = filepath
        self.config_data: Dict[str, Any] = {}

    def _load_config(self) -> Dict[str, Any]:
        """Loads YAML content safely."""
        try:
            with open(self.filepath, 'r') as file:
                return yaml.safe_load(file)
        except FileNotFoundError:
            logger.error(f"FATAL: Configuration file not found at {self.filepath}")
            raise
        except yaml.YAMLError as e:
            logger.error(f"FATAL: Error parsing YAML from {self.filepath}: {e}")
            raise

    def load_and_validate(self) -> Dict[str, Any]:
        """Loads the config and runs comprehensive validation."""
        self.config_data = self._load_config()
        
        # 1. Validate global keys
        for key in self.REQUIRED_GLOBAL_KEYS:
            if key not in self.config_data:
                raise ValueError(f"Missing required global key: '{key}' in YAML.")

        # 2. Validate device list structure
        devices = self.config_data.get("devices", [])
        for i, device in enumerate(devices):
            for key in self.REQUIRED_DEVICE_KEYS:
                if key not in device:
                    raise ValueError(f"Device {i} ('{device.get('hostname', 'Unknown')}') is missing required key: '{key}'")

        logger.info("Configuration loaded and validated successfully.")
        return self.config_data

    def get_config(self) -> Dict[str, Any]:
        return self.config_data

# =================================================================
# 2. DeviceConnector: Handles the low-level connection and command execution.
# =================================================================
class DeviceConnector:
    """Manages SSH connection, authentication, and command execution for a single device."""
    
    def __init__(self, device_config: Dict[str, Any]):
        self.config = device_config
        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self.hostname = device_config['hostname']

    def connect(self) -> bool:
        """Attempts to establish an SSH connection to the device."""
        logger.info(f"Attempting connection to {self.hostname} ({self.config['ip']})...")
        try:
            # In a real-world scenario, we would use environment variables 
            # to handle passwords/keys for better security.
            password = self.config.get('password')
            
            self.client.connect(
                hostname=self.config['ip'],
                port=int(self.config['port']),
                username=self.config['username'],
                password=password,
                timeout=10 # Timeout added for robustness
            )
            logger.info(f"SUCCESS: Connected to {self.hostname}.")
            return True
        except paramiko.AuthenticationException:
            logger.error(f"FAILURE: Authentication failed for {self.hostname}. Check credentials.")
            return False
        except paramiko.SSHException as e:
            logger.error(f"Could not establish SSH connection to {self.hostname}: {e}")
            return False
        except Exception as e:
            logger.error(f"An unexpected error occurred connecting to {self.hostname}: {e}")
            return False

    def execute_command(self, command: str) -> tuple[bool, str]:
        """Executes the specified command and returns success status and output."""
        if not self.connected:
            return False, "Not connected."
            
        try:
            # Execute the command over the established channel
            stdin, stdout, stderr = self.client.exec_command(command)
            
            # Read the output streams
            output = stdout.read().decode().strip()
            error = stderr.read().decode().strip()
            
            if error:
                return False, f"Command failed. Error output: {error}"
            
            return True, output
        except Exception as e:
            return False, f"Error executing command: {e}"
            
    def close(self):
        """Closes the SSH connection."""
        if hasattr(self, 'client') and self.client:
            self.client.close()
            self.connected = False

# Helper for logging within the scope of this example
def logger(message):
    print(f"[LOG] {message}")

# NOTE: For this example to run without a real SSH server, the actual SSH handling 
# logic (client creation, etc.) would need to be fully implemented within the class structure.
# We simulate connection/execution failures for demonstration.
class MockSSHClient:
    def exec_command(self, command):
        # Mocking the output stream logic
        class MockStdout:
            def read(self):
                if "fail" in command:
                    return b""
                return f"OK: Output for {command}".encode()
        class MockStderr:
            def read(self):
                if "fail" in command:
                    return b"Authentication failed."
                return b""
        return None, MockStdout(), MockStderr()
    def close(self):
        pass

# Reworking DeviceHandler to use a mock client for safe demonstration
class DeviceHandler:
    def __init__(self, hostname, username, password):
        self.hostname = hostname
        self.username = username
        self.password = password
        self.connected = False
        self.client = MockSSHClient() # Use mock client

    def connect(self):
        if self.connect_ssh():
            self.connected = True
            logger(f"Successfully connected to {self.hostname}.")
            return True
        return False
        
    def connect_ssh(self):
        # Simplified connection simulation using the MockClient
        # In a real scenario, this would use paramiko.SSHClient()
        # self.client = paramiko.SSHClient()
        # self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        # self.client.connect(self.hostname, username=self.username, password=self.password)
        return True # Always returns true in this mock setup for flow demonstration

    def run_command(self, command: str) -> tuple[bool, str]:
        if not self.connected:
            return False, "Device is not connected."
        
        # Use the mock execution method
        success, output = self.client.exec_command(command)
        if success is None: # Check if the mock returned specific error indicators
             return False, "Simulated Connection Failure."
        return True, output
        
    def disconnect(self):
        self.client.close()
        self.connected = False
        logger(f"Disconnected from {self.hostname}.")

# ======================================================================
# MAIN EXECUTION LOGIC
# ======================================================================

def main():
    logger("--- Starting Device Management Script ---")

    # 1. Initialize Devices (using mock credentials)
    device_a = DeviceHandler("192.168.1.1", "admin", "pass123")
    device_b = DeviceHandler("10.0.0.2", "user", "pass456")
    
    devices_to_test = [device_a, device_b]

    for device in devices_to_test:
        print("\n" + "="*50)
        print(f"PROCESSING DEVICE: {device.hostname}")
        print("="*50)
        
        # 2. Connect
        if not device.connect():
            logger(f"Skipping commands for {device.hostname} due to connection failure.")
            continue

        try:
            # 3. Execute commands
            
            # Example 1: Successful configuration command
            success, output = device.run_command("show version")
            print(f"\n[COMMAND] show version")
            if success:
                print(f"[SUCCESS] Output:\n{output[:100]}...")
            else:
                print(f"[FAILURE] Error:\n{output}")

            # Example 2: Command that simulates failure
            success, output = device.run_command("fail-command")
            print(f"\n[COMMAND] fail-command")
            if success:
                print(f"[SUCCESS] Output:\n{output}")
            else:
                print(f"[FAILURE] Error:\n{output}")

        finally:
            # 4. Disconnect regardless of success/failure
            device.disconnect()

    logger("\n--- Device Management Script Finished ---")

if __name__ == "__main__":
    main()
