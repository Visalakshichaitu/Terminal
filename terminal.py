import os
import re
import subprocess
import shlex
import platform
import shutil
import psutil
try:
    import readline
except ImportError:
    import pyreadline3 as readline
import glob
import time
from datetime import datetime
import json
import threading

class PythonTerminal:
    def __init__(self):
        self.current_dir = os.getcwd()
        self.command_history = []
        self.system = platform.system()
        self.history_file = os.path.expanduser("~/.python_terminal_history")
        self.aliases = self.load_aliases()
        
        # Load command history and setup auto-completion
        self.load_history()
        self.setup_auto_completion()
        
        # Start background system monitor
        self.monitor_active = True
        self.monitor_thread = threading.Thread(target=self.background_monitor, daemon=True)
        self.monitor_thread.start()
        
    def setup_auto_completion(self):
        """Setup tab auto-completion"""
        readline.set_completer(self.path_completer)
        readline.parse_and_bind("tab: complete")
        readline.set_completer_delims(' \t\n;')
        readline.set_history_length(1000)
    
    def path_completer(self, text, state):
        """Auto-complete file paths"""
        if text.startswith('"') or text.startswith("'"):
            text = text[1:]
        if text.endswith('"') or text.endswith("'"):
            text = text[:-1]
        
        # Expand ~ to home directory
        if text.startswith('~'):
            text = os.path.expanduser(text)
        
        # Find all matching files and directories
        if os.path.isdir(text):
            matches = [os.path.join(text, f) for f in os.listdir(text)]
        else:
            dirname, partial = os.path.split(text)
            if not dirname:
                dirname = '.'
            elif not os.path.exists(dirname):
                return None
            
            try:
                matches = [os.path.join(dirname, f) for f in os.listdir(dirname) 
                          if f.startswith(partial)]
            except OSError:
                return None
        
        # Add trailing slash for directories
        matches = [m + '/' if os.path.isdir(m) else m for m in matches]
        
        # Return the match at the current state index
        if state < len(matches):
            return matches[state]
        else:
            return None
    
    def load_history(self):
        """Load command history from file"""
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, 'r') as f:
                    self.command_history = [line.strip() for line in f.readlines()]
                    # Add to readline history
                    for cmd in self.command_history[-100:]:  # Last 100 commands
                        readline.add_history(cmd)
        except:
            self.command_history = []
    
    def save_history(self):
        """Save command history to file"""
        try:
            with open(self.history_file, 'w') as f:
                for command in self.command_history[-1000:]:  # Keep last 1000 commands
                    f.write(command + '\n')
        except:
            pass
    
    def load_aliases(self):
        """Load command aliases from file"""
        alias_file = os.path.expanduser("~/.python_terminal_aliases")
        aliases = {
            'll': 'ls -la',
            '..': 'cd ..',
            '...': 'cd ../..',
            '....': 'cd ../../..',
            'cls': 'clear',
            'h': 'history',
            'grep': 'findstr' if self.system == 'Windows' else 'grep'
        }
        
        try:
            if os.path.exists(alias_file):
                with open(alias_file, 'r') as f:
                    custom_aliases = json.load(f)
                    aliases.update(custom_aliases)
        except:
            pass
        
        return aliases
    
    def save_aliases(self):
        """Save command aliases to file"""
        alias_file = os.path.expanduser("~/.python_terminal_aliases")
        try:
            with open(alias_file, 'w') as f:
                json.dump(self.aliases, f, indent=2)
        except:
            pass
    
    def background_monitor(self):
        """Background thread for system monitoring"""
        while self.monitor_active:
            time.sleep(5)  # Check every 5 seconds
    
    def execute_command(self, command):
        """Execute a command and return the output"""
        # Check for aliases first
        if command in self.aliases:
            command = self.aliases[command]
        
        self.command_history.append(command)
        readline.add_history(command)
        
        # Handle empty command
        if not command.strip():
            return ""
            
        # Check for natural language commands first
        ai_command = self.natural_language_processor(command)
        if ai_command:
            print(f"Interpreted as: {ai_command}")
            return self.execute_command(ai_command)
            
        # Parse command
        parts = shlex.split(command)
        cmd = parts[0].lower()
        args = parts[1:] if len(parts) > 1 else []
        
        try:
            # Built-in commands
            if cmd == "cd":
                return self.change_directory(args)
            elif cmd == "pwd":
                return self.print_working_directory()
            elif cmd == "ls":
                return self.list_directory(args)
            elif cmd == "mkdir":
                return self.make_directory(args)
            elif cmd == "rm":
                return self.remove_file_or_dir(args)
            elif cmd == "cp":
                return self.copy_file_or_dir(args)
            elif cmd == "mv":
                return self.move_file_or_dir(args)
            elif cmd == "history":
                return self.show_history(args)
            elif cmd == "clear":
                return self.clear_screen()
            elif cmd == "sysinfo":
                return self.system_info()
            elif cmd == "ps":
                return self.process_monitoring(args)
            elif cmd == "help":
                return self.show_help()
            elif cmd == "alias":
                return self.manage_aliases(args)
            elif cmd == "search":
                return self.search_files(args)
            elif cmd == "weather":
                return self.get_weather(args)
            elif cmd == "calc":
                return self.calculator(args)
            elif cmd == "exit":
                return "exit"
            else:
                # Execute system command
                return self.execute_system_command(command)
        except Exception as e:
            return f"Error: {str(e)}"
    
    def change_directory(self, args):
        if not args:
            return "cd: missing argument"
        
        try:
            new_dir = args[0]
            if new_dir == "~":
                new_dir = os.path.expanduser("~")
            elif new_dir == "-":
                if len(self.command_history) > 1 and "cd" in self.command_history[-2]:
                    # Handle cd - to go back to previous directory
                    prev_dir = self.command_history[-2].split(" ", 1)[1]
                    new_dir = prev_dir
                else:
                    return "cd: no previous directory"
            
            os.chdir(new_dir)
            self.current_dir = os.getcwd()
            return f"Changed directory to {self.current_dir}"
        except FileNotFoundError:
            return f"cd: {args[0]}: No such file or directory"
        except NotADirectoryError:
            return f"cd: {args[0]}: Not a directory"
        except PermissionError:
            return f"cd: {args[0]}: Permission denied"
    
    def print_working_directory(self):
        return self.current_dir
    
    def list_directory(self, args):
        show_all = False
        long_format = False
        path = "."
        
        # Parse flags
        for arg in args:
            if arg.startswith('-'):
                if 'a' in arg:
                    show_all = True
                if 'l' in arg:
                    long_format = True
            else:
                path = arg
        
        try:
            items = os.listdir(path)
            if not show_all:
                items = [item for item in items if not item.startswith('.')]
            
            if long_format:
                output = f"total {len(items)}\n"
                for item in items:
                    item_path = os.path.join(path, item)
                    stat = os.stat(item_path)
                    size = stat.st_size
                    mtime = datetime.fromtimestamp(stat.st_mtime).strftime('%b %d %H:%M')
                    
                    if os.path.isdir(item_path):
                        item = f"\033[94m{item}/\033[0m"
                    elif os.access(item_path, os.X_OK):
                        item = f"\033[92m{item}*\033[0m"
                    
                    output += f"{mtime} {size:8d} {item}\n"
                return output
            else:
                # Format output with colors for directories and files
                output = []
                for item in items:
                    item_path = os.path.join(path, item)
                    if os.path.isdir(item_path):
                        output.append(f"\033[94m{item}/\033[0m")  # Blue for directories
                    elif os.access(item_path, os.X_OK):
                        output.append(f"\033[92m{item}*\033[0m")  # Green for executables
                    else:
                        output.append(item)
                return "  ".join(output)
        except FileNotFoundError:
            return f"ls: {path}: No such file or directory"
        except PermissionError:
            return f"ls: {path}: Permission denied"
    
    def make_directory(self, args):
        if not args:
            return "mkdir: missing operand"
        
        for dir_name in args:
            try:
                os.makedirs(dir_name, exist_ok=True)
            except OSError as e:
                return f"mkdir: {dir_name}: {e.strerror}"
        
        return f"Created directory(ies): {', '.join(args)}"
    
    def remove_file_or_dir(self, args):
        if not args:
            return "rm: missing operand"
        
        recursive = False
        force = False
        
        # Parse flags
        clean_args = []
        for arg in args:
            if arg.startswith('-'):
                if 'r' in arg:
                    recursive = True
                if 'f' in arg:
                    force = True
            else:
                clean_args.append(arg)
        
        for target in clean_args:
            try:
                if os.path.isdir(target) and recursive:
                    shutil.rmtree(target)
                elif os.path.isdir(target):
                    return f"rm: {target}: is a directory (use -r flag)"
                else:
                    os.remove(target)
            except FileNotFoundError:
                if not force:
                    return f"rm: {target}: No such file or directory"
            except PermissionError:
                if not force:
                    return f"rm: {target}: Permission denied"
        
        return f"Removed: {', '.join(clean_args)}"
    
    def copy_file_or_dir(self, args):
        if len(args) < 2:
            return "cp: missing file operand"
        
        source = args[0]
        destination = args[1]
        
        try:
            if os.path.isdir(source):
                shutil.copytree(source, destination)
            else:
                shutil.copy2(source, destination)
            return f"Copied {source} to {destination}"
        except FileNotFoundError:
            return f"cp: {source}: No such file or directory"
        except PermissionError:
            return f"cp: {source}: Permission denied"
    
    def move_file_or_dir(self, args):
        if len(args) < 2:
            return "mv: missing file operand"
        
        source = args[0]
        destination = args[1]
        
        try:
            shutil.move(source, destination)
            return f"Moved {source} to {destination}"
        except FileNotFoundError:
            return f"mv: {source}: No such file or directory"
        except PermissionError:
            return f"mv: {source}: Permission denied"
    
    def show_history(self, args):
        if not self.command_history:
            return "No command history"
        
        # Show last N commands if specified
        if args and args[0].isdigit():
            n = int(args[0])
            history = self.command_history[-n:]
        else:
            history = self.command_history
        
        return "\n".join([f"{i+1}: {cmd}" for i, cmd in enumerate(history)])
    
    def clear_screen(self):
        # Clear screen command
        os.system('cls' if self.system == 'Windows' else 'clear')
        return ""
    
    def system_info(self):
        """Display system information (CPU, memory)"""
        try:
            # CPU information
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            cpu_freq = psutil.cpu_freq()
            
            # Memory information
            memory = psutil.virtual_memory()
            memory_total = round(memory.total / (1024 ** 3), 2)
            memory_used = round(memory.used / (1024 ** 3), 2)
            memory_percent = memory.percent
            
            # Disk information
            disk = psutil.disk_usage('/')
            disk_total = round(disk.total / (1024 ** 3), 2)
            disk_used = round(disk.used / (1024 ** 3), 2)
            disk_percent = disk.percent
            
            # Boot time
            boot_time = datetime.fromtimestamp(psutil.boot_time())
            
            info = f"""
System Information:
CPU: {cpu_count} cores, {cpu_percent}% usage, {cpu_freq.current if cpu_freq else 'N/A'} MHz
Memory: {memory_used}GB / {memory_total}GB ({memory_percent}%)
Disk: {disk_used}GB / {disk_total}GB ({disk_percent}%)
Boot Time: {boot_time.strftime('%Y-%m-%d %H:%M:%S')}
            """
            return info
        except Exception as e:
            return f"Error getting system info: {str(e)}"
    
    def process_monitoring(self, args):
        """Display running processes"""
        try:
            if not args:
                # Show all processes
                processes = []
                for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'username']):
                    try:
                        processes.append(proc.info)
                    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                        pass
                
                # Sort by CPU usage
                processes.sort(key=lambda x: x['cpu_percent'] or 0, reverse=True)
                
                output = "PID\tName\t\tCPU%\tMemory%\tUser\n"
                output += "-" * 50 + "\n"
                for proc in processes[:15]:  # Show top 15
                    output += f"{proc['pid']}\t{proc['name'][:12]}\t{proc['cpu_percent']:.1f}\t{proc['memory_percent']:.1f}\t{proc['username']}\n"
                return output
            elif args[0] == "kill":
                if len(args) < 2:
                    return "Usage: kill <pid>"
                try:
                    pid = int(args[1])
                    os.kill(pid, 9)
                    return f"Process {pid} killed"
                except ProcessLookupError:
                    return f"No process with PID {pid}"
                except PermissionError:
                    return f"Permission denied to kill process {pid}"
            else:
                return "Unknown process command. Use 'ps' or 'ps kill <pid>'"
        except Exception as e:
            return f"Error in process monitoring: {str(e)}"
    
    def show_help(self):
        """Display available commands"""
        help_text = """
Available Commands:
- cd <directory>      : Change directory
- pwd                 : Print working directory
- ls [options] [dir]  : List directory (-a: all, -l: long format)
- mkdir <dir>         : Create directory
- rm [options] <file> : Remove file/dir (-r: recursive, -f: force)
- cp <src> <dest>     : Copy file or directory
- mv <src> <dest>     : Move file or directory
- clear               : Clear screen
- history [n]         : Show command history (last n commands)
- sysinfo             : Show system information (CPU, memory, disk)
- ps                  : Show running processes
- ps kill <pid>       : Kill a process by PID
- alias               : Manage command aliases
- search <pattern>    : Search for files
- weather [city]      : Get weather information
- calc <expression>   : Calculator
- exit                : Exit terminal

AI Natural Language Features:
- "create a folder called test"
- "move file.txt to documents"
- "show system information"
- "list all files"
- "what's the weather in London"

Built-in Aliases:
- ll: ls -la
- ..: cd ..
- cls: clear
- h: history
"""
        return help_text
    
    def manage_aliases(self, args):
        """Manage command aliases"""
        if not args:
            # Show all aliases
            if not self.aliases:
                return "No aliases defined"
            return "\n".join([f"{alias}: {cmd}" for alias, cmd in self.aliases.items()])
        elif args[0] == "add" and len(args) >= 3:
            # Add new alias: alias add <name> <command>
            alias_name = args[1]
            alias_command = " ".join(args[2:])
            self.aliases[alias_name] = alias_command
            self.save_aliases()
            return f"Alias added: {alias_name} = {alias_command}"
        elif args[0] == "remove" and len(args) >= 2:
            # Remove alias: alias remove <name>
            alias_name = args[1]
            if alias_name in self.aliases:
                del self.aliases[alias_name]
                self.save_aliases()
                return f"Alias removed: {alias_name}"
            else:
                return f"Alias not found: {alias_name}"
        else:
            return "Usage: alias [add <name> <command> | remove <name>]"
    
    def search_files(self, args):
        """Search for files matching pattern"""
        if not args:
            return "Usage: search <pattern>"
        
        pattern = args[0]
        matches = []
        
        for root, dirs, files in os.walk(self.current_dir):
            for file in files:
                if re.search(pattern, file):
                    matches.append(os.path.join(root, file))
        
        if matches:
            return "\n".join(matches)
        else:
            return f"No files found matching pattern: {pattern}"
    
    def get_weather(self, args):
        """Get weather information (requires internet connection)"""
        city = " ".join(args) if args else "London"
        
        try:
            # Try to get weather using various methods
            try:
                import requests
                # API-based weather (you might need an API key for production)
                return f"Weather feature would show info for {city}. (API implementation needed)"
            except ImportError:
                # Fallback to system command
                if self.system == "Windows":
                    result = subprocess.run(['curl', f'wttr.in/{city}?0'], 
                                          capture_output=True, text=True)
                else:
                    result = subprocess.run(['curl', f'wttr.in/{city}?0'], 
                                          capture_output=True, text=True)
                
                if result.returncode == 0:
                    return result.stdout
                else:
                    return f"Weather service unavailable. Would show info for {city}."
        except:
            return f"Weather feature would show info for {city}. (Install requests module for full functionality)"
    
    def calculator(self, args):
        """Simple calculator"""
        if not args:
            return "Usage: calc <expression>"
        
        try:
            expression = " ".join(args)
            # Basic safety check
            if not re.match(r'^[0-9+\-*/().\s]+$', expression):
                return "Error: Only numbers and basic operators allowed"
            
            result = eval(expression)
            return f"{expression} = {result}"
        except Exception as e:
            return f"Calculation error: {str(e)}"
    
    def execute_system_command(self, command):
        try:
            result = subprocess.run(
                command, 
                shell=True, 
                capture_output=True, 
                text=True, 
                cwd=self.current_dir
            )
            
            if result.returncode == 0:
                return result.stdout
            else:
                return result.stderr
        except Exception as e:
            return f"Command execution failed: {str(e)}"
    
    def natural_language_processor(self, natural_command):
        """Convert natural language to terminal commands (AI feature)"""
        command = natural_command.lower()
        
        # Create folder
        if re.search(r'(create|make).*(folder|directory)', command):
            match = re.search(r'(create|make).*(folder|directory)\s+(?:called|named)?\s*[\'"]?([^\'"\s]+)[\'"]?', command)
            if match:
                dir_name = match.group(3)
                return f"mkdir {dir_name}"
        
        # Move file
        if re.search(r'move.*file', command):
            match = re.search(r'move\s+[\'"]?([^\'"\s]+)[\'"]?\s+(?:to|into)\s+[\'"]?([^\'"\s]+)[\'"]?', command)
            if match:
                file_name = match.group(1)
                dir_name = match.group(2)
                return f"mv {file_name} {dir_name}"
        
        # List files with details
        if re.search(r'(show|list).*(files|documents)', command):
            return "ls -la"
        
        # Check system status
        if re.search(r'(system|computer).*(info|status|usage)', command):
            return "sysinfo"
        
        # Show processes
        if re.search(r'(show|list).*(process|program)', command):
            return "ps"
        
        # Get weather
        if re.search(r'weather', command):
            match = re.search(r'weather\s+(?:in|for)?\s*[\'"]?([^\'"\s]+)[\'"]?', command)
            if match:
                city = match.group(1)
                return f"weather {city}"
            return "weather"
        
        # Calculator
        if re.search(r'calculate|what is|math', command):
            match = re.search(r'(?:calculate|what is|math)\s+([0-9+\-*/().\s]+)', command)
            if match:
                expression = match.group(1)
                return f"calc {expression}"
        
        return None  # Could not process


def main():
    terminal = PythonTerminal()
    print("🚀 Enhanced Python Terminal Emulator")
    print("Type 'exit' to quit, 'help' for available commands")
    print("Try natural language commands or type 'alias' to see shortcuts")
    
    try:
        while True:
            try:
                # Display current directory as prompt with colors
                prompt = f"\033[96m{terminal.current_dir}\033[0m \033[92m➜\033[0m "
                command = input(prompt)
                
                result = terminal.execute_command(command)
                
                if result == "exit":
                    print("Exiting terminal...")
                    break
                    
                if result:
                    print(result)
                    
            except KeyboardInterrupt:
                print("\nUse 'exit' to quit the terminal")
            except EOFError:
                print("\nExiting terminal...")
                break
    finally:
        terminal.monitor_active = False
        terminal.save_history()


if __name__ == "__main__":
    main()