import sys
from pathlib import Path
import psutil
import subprocess
import tomllib

'''
Modes:
    install
    start
    stop
    restart
    status
'''

class Mcp:
    def __init__(self):
        self.config = tomllib.load(open('mcp_config.toml', 'rb'))
        self.usernames = ['player1', 'player2', 'player3', 'player4']

    def makeOverrideConf(self, device, rate, term):
        # Implementation for creating override.conf files
        dirname = f"/etc/systemd/system/serial-getty@{device}.service.d"
        Path(dirname).mkdir(exist_ok=True)
        file_path = Path(dirname +"/override.conf")
        with open(file_path, "w") as f: 
            f.write("[Service]\n")
            f.write("ExecStart=\n")
            command = self.config['getty']['command']
            command = command.replace("$RATE", str(rate))
            command = command.replace("$TERM", term)
            f.write(f"ExecStart={command}\n")
            f.write("TTYReset=no\n")

    def status(self):
        devices = self.getDevices()
        for device in devices:
            iter = psutil.process_iter()
            port, rate, term = self.getParamsFromDevice(device)
            print(f"{device} -> {port}, {rate}, {term}")
            for p in iter:
                if p.terminal() == f'/dev/{device}':
                    print(f'process: {p.name()} running on {p.terminal()}')

    def start(self):
        # Determine if processes are already running on the devices. 
        # If so, print instructions to stop them and exit.
        found_processes = False
        devices = self.getDevices()
        for device in devices:
            iter = psutil.process_iter()
            port, rate, term = self.getParamsFromDevice(device)
            print(f"{device} -> {port}, {rate}, {term}")
            for p in iter:
                if p.terminal() == f'/dev/{device}':
                    found_processes = True
                    print(f'process: {p.name()} running on {p.terminal()}')
        if found_processes:
            print("Processes already running. Please run stop first.")
            return
        
        # Generate override.conf files for each device
        for device in devices:
            iter = psutil.process_iter()
            port, rate, term = self.getParamsFromDevice(device)
            self.makeOverrideConf(device, rate, term)

        # Make systemd aware of the new override.conf files
        subprocess.run(['sudo', 'systemctl', 'daemon-reload'])

        # Start agetty on each device
        for device in devices:
            print(f"Starting agetty on {device}...")
            subprocess.run(['sudo', 'systemctl', 'start', f'serial-getty@{device}'])

    def install(self):
        # Create user accounts as needed
        for user in self.usernames:
            # Create the user, home dir, and set the password to the same as the username.
            subprocess.run(['sudo', 'useradd', '-m', user])
            echo_cmd = subprocess.Popen(['echo', f'{user}:{user}'], stdout=subprocess.PIPE)
            subprocess.Popen(['sudo', 'chpasswd'], stdin=echo_cmd.stdout).communicate()
            # Disable color stuff in .bashrc
            dotbashrc = Path(f'/home/{user}/.bashrc')
            dotbashrc.write_text(dotbashrc.read_text().replace('alias ls', '#alias ls').replace('alias grep', '#alias grep'))
            # Disable bracketed paste mode
            file_path = Path(f'/home/{user}/.inputrc')
            with open(file_path, "w") as f: 
                f.write("set enable-bracketed-paste 0\n")
            subprocess.run(['sudo', 'chown', f'{user}:{user}', f'/home/{user}/.inputrc'])

    def uninstall(self):
        # Remove user accounts
        for user in self.usernames:
            subprocess.run(['sudo', 'userdel', '-r', user])

    def stop(self):
        devices = self.getDevices()
        for device in devices:
            found_processes = False
            iter = psutil.process_iter()
            port, rate, term = self.getParamsFromDevice(device)
            print(f"{device} -> {port}, {rate}, {term}")
            for p in iter:
                if p.terminal() == f'/dev/{device}':
                    found_processes = True
                    print(f'process: {p.name()} running on {p.terminal()}')
            if found_processes:
                print(f"Stopping agetty on {device}...")
                subprocess.run(['sudo', 'systemctl', 'stop', f'serial-getty@{device}'])

    def term(self):
        device = subprocess.run(['tty'], capture_output=True, text=True).stdout.strip().split('/')[-1]
        port, rate, term = self.getParamsFromDevice(device)
        print(f"{term}")

    def getDevices(self):
        path = Path('/dev/')
        files = map(lambda x: x.parts[-1], list(path.glob('ttyUSB*')))
        return sorted(list(files))
    
    def getPortFromDevice(self, device):
        path = Path('/sys/class/tty/' + device)
        if path.exists():
            return int(path.readlink().parts[-5].split('.')[-1])
        return -1

    def getParamsFromDevice(self, device):
        p = self.getPortFromDevice(device)
        for entry in self.config["terminals"]:
            if entry["port"] == p:
                return p, entry['rate'], entry['term']
        return None, None, None
    
def main():
    #
    # Start workflow
    #
    # If processes are running, instructions to stop them
    # Make sure user accounts are created and configured properly
    # Make sure games are installed and configured properly
    # Startup gettys
    #
    #
    # Stop  - shutdown all gettys
    #
    #
    # Restart - stop then start
    #
    #
    # Status - show status of gettys and processes
    #     

    if len(sys.argv) < 2:
        print("Usage: main.py <mode>")
        print("Modes: start, stop, restart, status")
        sys.exit(1)
    
    mcp = Mcp()
    if sys.argv[1] == "install":
        mcp.install()
    elif sys.argv[1] == "uninstall":
        mcp.uninstall()
    elif sys.argv[1] == "start":
        mcp.start()
    elif sys.argv[1] == "stop":
        mcp.stop()
    elif sys.argv[1] == "restart":
        mcp.stop()
        mcp.start()
    elif sys.argv[1] == "status":
        mcp.status()
    elif sys.argv[1] == "term":
        mcp.term()
    else:
        print("Invalid mode. Use: start, stop, restart, status")
        sys.exit(1)


if __name__ == "__main__":
    main()
