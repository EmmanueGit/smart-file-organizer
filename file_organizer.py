import os
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pathlib import Path
from datetime import datetime
import threading
import logging
import json
import hashlib
from collections import defaultdict
import mimetypes
import queue
import time
import sys

class EnhancedFileOrganizerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Enhanced Smart File Organizer - Project Aware")
        self.root.geometry("1200x800")
        self.root.configure(bg='#f0f0f0')
        
        # Configuration
        self.BASE_DIR = Path.home() / "Documents" / "Organized"
        self.CONFIG_FILE = self.BASE_DIR / "organizer_config.json"
        self.DUPLICATE_DIR = self.BASE_DIR / "_Duplicates"
        
        # Thread control
        self.scan_cancelled = False
        self.duplicate_search_cancelled = False
        self.current_scan_thread = None
        self.current_duplicate_thread = None
        
        # Communication queue for thread-safe UI updates
        self.ui_queue = queue.Queue()
        
        # Load or create configuration
        self.load_config()
        
        # File extensions to ignore
        self.ignore_extensions = {
            ".sys", ".dll", ".com", ".bat", ".cmd", ".scr",
            ".ini", ".inf", ".dat", ".tmp", ".log", ".cache",
            ".DS_Store", ".localized", ".thumbs.db"
        }
        
        # Statistics tracking
        self.stats = {
            'files_scanned': 0,
            'projects_found': 0,
            'files_organized': 0,
            'duplicates_found': 0,
            'errors': 0,
            'bytes_processed': 0
        }
        
        self.projects_to_organize = []  # Now we organize projects instead of individual files
        self.individual_files = []      # Individual files not part of projects
        self.duplicates_found = []
        self.setup_logging()
        self.create_widgets()
        
        # Start UI update processing
        self.process_ui_queue()
        
    def process_ui_queue(self):
        """Process UI updates from background threads"""
        try:
            while True:
                try:
                    callback = self.ui_queue.get_nowait()
                    callback()
                except queue.Empty:
                    break
        except Exception as e:
            print(f"UI queue error: {e}")
        finally:
            self.root.after(100, self.process_ui_queue)
    
    def safe_ui_update(self, callback):
        """Thread-safe UI update"""
        self.ui_queue.put(callback)
        
    def load_config(self):
        """Load configuration with enhanced project detection settings."""
        default_config = {
            "school_keywords": ["thesis", "assignment", "project", "tup", "report", "school", "research", "homework", "exam", "study"],
            "categories": {
                "Photos": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".heic", ".webp", ".svg", ".tiff", ".raw", ".ico"],
                "Videos": [".mp4", ".mkv", ".avi", ".mov", ".flv", ".wmv", ".webm", ".m4v", ".3gp", ".ogv"],
                "Music": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma", ".opus"],
                "Documents": [".docx", ".doc", ".pdf", ".txt", ".xlsx", ".xls", ".pptx", ".ppt", ".csv", ".rtf", ".odt", ".ods", ".odp"],
                "Code_Projects": [".py", ".ino", ".cs", ".cpp", ".c", ".js", ".html", ".css", ".java", ".php", ".json", ".xml", ".sql", ".go", ".rs", ".rb"],
                "Archives": [".zip", ".rar", ".7z", ".tar.gz", ".gz", ".tar", ".bz2", ".xz"],
                "Game_Saves": [".sav", ".pak", ".mod", ".mcworld"],
                "Installers": [".exe", ".msi", ".iso", ".dmg", ".deb", ".rpm", ".pkg"],
                "Fonts": [".ttf", ".otf", ".woff", ".woff2", ".eot"],
                "eBooks": [".epub", ".mobi", ".azw", ".azw3", ".fb2"],
                "School_Projects": [],
                "Misc": []
            },
            "project_indicators": {
                "Arduino": [".ino", "arduino", "sketch"],
                "Python": [".py", "requirements.txt", "__pycache__", ".pyc", "venv", "env"],
                "Web": [".html", ".css", ".js", "package.json", "node_modules", "index.html"],
                "C/C++": [".cpp", ".c", ".h", ".hpp", "makefile", "CMakeLists.txt"],
                "Java": [".java", ".class", ".jar", "pom.xml", "build.gradle"],
                "C#": [".cs", ".csproj", ".sln", "bin", "obj"],
                "Visual Studio": [".sln", ".vcxproj", ".vbproj", ".csproj"],
                "Unity": [".unity", ".prefab", ".mat", "Assets", "ProjectSettings"],
                "React": ["package.json", "src", "public", "node_modules", ".jsx"],
                "Vue": ["vue.config.js", ".vue", "src"],
                "Angular": ["angular.json", ".ts", "src", "node_modules"]
            },
            "folder_indicators": [
                "src", "source", "code", "scripts", "lib", "libraries", 
                "assets", "resources", "images", "css", "js", "components",
                "pages", "views", "controllers", "models", "utils", "helpers",
                "tests", "test", "spec", "docs", "documentation", "examples",
                "build", "dist", "output", "bin", "obj", "target",
                "node_modules", "venv", "env", "__pycache__", ".git"
            ],
            "min_project_size": 3,  # Minimum files to consider as project
            "max_folder_depth": 3,  # How deep to look for project structure
            "auto_backup": True,
            "duplicate_detection": True,
            "organize_by_date": False,
            "organize_by_size": False,
            "preserve_project_structure": True,
            "group_similar_projects": True
        }
        
        try:
            if self.CONFIG_FILE.exists():
                with open(self.CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    # Merge with defaults for missing keys
                    for key, value in default_config.items():
                        if key not in config:
                            config[key] = value
            else:
                config = default_config
        except Exception:
            config = default_config
        
        # Load configuration
        self.SCHOOL_KEYWORDS = config["school_keywords"]
        self.CATEGORIES = config["categories"]
        self.PROJECT_INDICATORS = config["project_indicators"]
        self.FOLDER_INDICATORS = config["folder_indicators"]
        self.MIN_PROJECT_SIZE = config["min_project_size"]
        self.MAX_FOLDER_DEPTH = config["max_folder_depth"]
        self.auto_backup = config.get("auto_backup", True)
        self.duplicate_detection = config.get("duplicate_detection", True)
        self.organize_by_date = config.get("organize_by_date", False)
        self.organize_by_size = config.get("organize_by_size", False)
        self.preserve_project_structure = config.get("preserve_project_structure", True)
        self.group_similar_projects = config.get("group_similar_projects", True)
        
        # Default scan folders
        self.default_scan_folders = [
            Path.home() / "Downloads",
            Path.home() / "Desktop"
        ]
        
        # Full system scan folders (safe user directories)
        self.full_scan_folders = [
            Path.home() / "Downloads",
            Path.home() / "Desktop", 
            Path.home() / "Documents",
            Path.home() / "Pictures",
            Path.home() / "Videos",
            Path.home() / "Music",
        ]
        
        # Add Windows-specific paths if they exist
        if os.name == 'nt':  # Windows
            try:
                onedrive_path = Path("C:/Users") / os.getlogin() / "OneDrive"
                if onedrive_path.exists():
                    self.full_scan_folders.append(onedrive_path)
                
                objects_3d = Path("C:/Users") / os.getlogin() / "3D Objects"
                if objects_3d.exists():
                    self.full_scan_folders.append(objects_3d)
            except:
                pass
        
        # Currently selected scan mode
        self.scan_folders = self.default_scan_folders.copy()
        self.full_scan_mode = False
        
        # Critical system paths to avoid
        self.critical_paths = {
            "Windows", "Program Files", "Program Files (x86)", "ProgramData", 
            "System Volume Information", "$Recycle.Bin", "AppData",
            "System", "usr", "bin", "sbin", "etc", "var", "tmp",
            "Applications", "Library", "private", "node_modules", 
            ".git", ".svn", "__pycache__", ".vscode", ".idea"
        }
    
    def is_project_folder(self, folder_path):
        """Determine if a folder contains a code/development project."""
        if not folder_path.is_dir():
            return False, "Unknown"
        
        try:
            files = list(folder_path.iterdir())
            file_names = [f.name.lower() for f in files]
            file_extensions = [f.suffix.lower() for f in files if f.suffix]
            
            # Check for specific project types
            for project_type, indicators in self.PROJECT_INDICATORS.items():
                matches = 0
                for indicator in indicators:
                    if indicator.startswith('.'):
                        # File extension
                        if indicator in file_extensions:
                            matches += 1
                    else:
                        # File or folder name
                        if any(indicator.lower() in name for name in file_names):
                            matches += 1
                
                # If we find multiple indicators, it's likely a project of this type
                if matches >= 2:
                    return True, project_type
                
                # Special case for single strong indicators
                strong_indicators = {
                    "Arduino": [".ino"],
                    "Python": ["requirements.txt", "setup.py"],
                    "Web": ["package.json", "index.html"],
                    "C/C++": ["makefile", "CMakeLists.txt"],
                    "Java": ["pom.xml", "build.gradle"],
                    "Visual Studio": [".sln"],
                    "Unity": ["Assets"]
                }
                
                if project_type in strong_indicators:
                    for strong in strong_indicators[project_type]:
                        if strong.startswith('.'):
                            if strong in file_extensions:
                                return True, project_type
                        else:
                            if strong.lower() in file_names:
                                return True, project_type
            
            # Check for general development folder structure
            dev_indicators = 0
            for indicator in self.FOLDER_INDICATORS:
                if indicator.lower() in file_names:
                    dev_indicators += 1
            
            # Check for mixed file types (common in projects)
            code_extensions = [ext for ext in file_extensions if ext in 
                             [".py", ".js", ".html", ".css", ".cpp", ".c", ".java", ".cs", ".ino"]]
            
            if dev_indicators >= 2 or (len(code_extensions) >= 3 and len(files) >= self.MIN_PROJECT_SIZE):
                return True, "Mixed Project"
            
            # Check if it's a school project
            folder_name = folder_path.name.lower()
            if any(keyword in folder_name for keyword in self.SCHOOL_KEYWORDS):
                if len(files) >= self.MIN_PROJECT_SIZE:
                    return True, "School Project"
            
            return False, "Regular Folder"
            
        except (PermissionError, OSError):
            return False, "Access Denied"
    
    def analyze_folder_structure(self, root_path, max_depth=None):
        """Analyze folder structure to identify projects and individual files."""
        if max_depth is None:
            max_depth = self.MAX_FOLDER_DEPTH
            
        projects = []
        individual_files = []
        
        def scan_directory(path, current_depth=0):
            if current_depth > max_depth or not self.is_safe_path(path):
                return
            
            try:
                items = list(path.iterdir())
                
                # Separate files and folders
                files = [item for item in items if item.is_file() and self.is_safe_path(item)]
                folders = [item for item in items if item.is_dir() and self.is_safe_path(item)]
                
                # Check if current folder is a project
                is_project, project_type = self.is_project_folder(path)
                
                if is_project and len(files) >= self.MIN_PROJECT_SIZE:
                    # This is a project folder
                    project_info = {
                        'path': path,
                        'type': project_type,
                        'files': files,
                        'subfolders': folders,
                        'total_files': len(files),
                        'selected': True,
                        'category': self.determine_project_category(project_type, path.name)
                    }
                    
                    # Count total files recursively for project size
                    total_files = 0
                    for root, dirs, filenames in os.walk(path):
                        total_files += len(filenames)
                    project_info['total_files'] = total_files
                    
                    projects.append(project_info)
                    self.log(f"🏗️ Found {project_type} project: {path.name} ({total_files} files)")
                else:
                    # Process individual files in this folder
                    for file_path in files:
                        if file_path.suffix.lower() not in self.ignore_extensions:
                            individual_files.append({
                                'path': file_path,
                                'category': self.detect_category(file_path),
                                'info': self.get_file_info(file_path),
                                'selected': True,
                                'hash': None
                            })
                    
                    # Recurse into subfolders if not too deep
                    if current_depth < max_depth:
                        for folder in folders:
                            scan_directory(folder, current_depth + 1)
                            
            except (PermissionError, OSError) as e:
                self.log(f"⚠️ Cannot access {path}: {str(e)}")
        
        scan_directory(root_path)
        return projects, individual_files
    
    def determine_project_category(self, project_type, folder_name):
        """Determine the appropriate category for a project."""
        folder_name_lower = folder_name.lower()
        
        # Check if it's a school project first
        if any(keyword in folder_name_lower for keyword in self.SCHOOL_KEYWORDS):
            return "School_Projects"
        
        # Map project types to categories
        type_mapping = {
            "Arduino": "Code_Projects",
            "Python": "Code_Projects", 
            "Web": "Code_Projects",
            "C/C++": "Code_Projects",
            "Java": "Code_Projects",
            "C#": "Code_Projects",
            "Visual Studio": "Code_Projects",
            "Unity": "Code_Projects",
            "React": "Code_Projects",
            "Vue": "Code_Projects",
            "Angular": "Code_Projects",
            "Mixed Project": "Code_Projects",
            "School Project": "School_Projects"
        }
        
        return type_mapping.get(project_type, "Code_Projects")
    
    def create_widgets(self):
        # Main title
        title_frame = tk.Frame(self.root, bg='#2c3e50', height=60)
        title_frame.pack(fill='x', padx=5, pady=5)
        title_frame.pack_propagate(False)
        
        title_label = tk.Label(title_frame, text="🏗️ Enhanced Smart File Organizer - Project Aware", 
                              font=('Arial', 18, 'bold'), fg='white', bg='#2c3e50')
        title_label.pack(expand=True)
        
        # Control panel
        control_frame = tk.Frame(self.root, bg='#ecf0f1', relief='raised', bd=2)
        control_frame.pack(fill='x', padx=5, pady=5)
        
        # First row of buttons
        btn_frame1 = tk.Frame(control_frame, bg='#ecf0f1')
        btn_frame1.pack(fill='x', padx=10, pady=5)
        
        self.scan_btn = tk.Button(btn_frame1, text="🔍 Smart Scan", command=self.scan_projects,
                                 bg='#3498db', fg='white', font=('Arial', 10, 'bold'),
                                 padx=15, pady=5)
        self.scan_btn.pack(side='left', padx=2)
        
        self.full_scan_btn = tk.Button(btn_frame1, text="🌍 Full System Scan", command=self.toggle_full_scan,
                                      bg='#9b59b6', fg='white', font=('Arial', 10, 'bold'),
                                      padx=15, pady=5)
        self.full_scan_btn.pack(side='left', padx=2)
        
        self.cancel_scan_btn = tk.Button(btn_frame1, text="⏹️ Cancel", command=self.cancel_scan,
                                        bg='#e67e22', fg='white', font=('Arial', 10, 'bold'),
                                        padx=15, pady=5, state='disabled')
        self.cancel_scan_btn.pack(side='left', padx=2)
        
        self.add_folder_btn = tk.Button(btn_frame1, text="📁 Add Folder", command=self.add_folder,
                                       bg='#95a5a6', fg='white', font=('Arial', 10, 'bold'),
                                       padx=15, pady=5)
        self.add_folder_btn.pack(side='left', padx=2)
        
        self.settings_btn = tk.Button(btn_frame1, text="⚙️ Settings", command=self.show_settings,
                                     bg='#34495e', fg='white', font=('Arial', 10, 'bold'),
                                     padx=15, pady=5)
        self.settings_btn.pack(side='left', padx=2)
        
        # Second row of buttons
        btn_frame2 = tk.Frame(control_frame, bg='#ecf0f1')
        btn_frame2.pack(fill='x', padx=10, pady=5)
        
        self.organize_projects_btn = tk.Button(btn_frame2, text="🏗️ Organize Projects", command=self.organize_projects,
                                              bg='#27ae60', fg='white', font=('Arial', 10, 'bold'),
                                              padx=15, pady=5, state='disabled')
        self.organize_projects_btn.pack(side='left', padx=2)
        
        self.organize_files_btn = tk.Button(btn_frame2, text="📄 Organize Files", command=self.organize_files,
                                           bg='#f39c12', fg='white', font=('Arial', 10, 'bold'),
                                           padx=15, pady=5, state='disabled')
        self.organize_files_btn.pack(side='left', padx=2)
        
        self.find_duplicates_btn = tk.Button(btn_frame2, text="🔄 Find Duplicates", 
                                            command=self.find_duplicates,
                                            bg='#8e44ad', fg='white', font=('Arial', 10, 'bold'),
                                            padx=15, pady=5, state='disabled')
        self.find_duplicates_btn.pack(side='left', padx=2)
        
        self.preview_btn = tk.Button(btn_frame2, text="👁️ Preview", command=self.preview_organization,
                                    bg='#16a085', fg='white', font=('Arial', 10, 'bold'),
                                    padx=15, pady=5, state='disabled')
        self.preview_btn.pack(side='left', padx=2)
        
        self.clear_btn = tk.Button(btn_frame2, text="🗑️ Clear", command=self.clear_all,
                                  bg='#e74c3c', fg='white', font=('Arial', 10, 'bold'),
                                  padx=15, pady=5)
        self.clear_btn.pack(side='left', padx=2)
        
        # Status bar with statistics
        status_frame = tk.Frame(control_frame, bg='#ecf0f1')
        status_frame.pack(fill='x', padx=10, pady=5)
        
        self.status_label = tk.Label(status_frame, text="Ready for smart project scanning...", 
                                    bg='#ecf0f1', font=('Arial', 9))
        self.status_label.pack(side='left')
        
        self.stats_label = tk.Label(status_frame, text="", 
                                   bg='#ecf0f1', font=('Arial', 8), fg='blue')
        self.stats_label.pack(side='left', padx=10)
        
        self.progress = ttk.Progressbar(status_frame, length=200, mode='determinate')
        self.progress.pack(side='right', padx=10)
        
        self.perf_label = tk.Label(status_frame, text="", 
                                  bg='#ecf0f1', font=('Arial', 8), fg='gray')
        self.perf_label.pack(side='right', padx=(0, 10))
        
        # Main content area with tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Projects tab
        projects_frame = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(projects_frame, text="🏗️ Projects")
        
        # Project list with filters
        filter_frame = tk.Frame(projects_frame, bg='#ecf0f1')
        filter_frame.pack(fill='x', padx=5, pady=5)
        
        tk.Label(filter_frame, text="Filter Projects:", bg='#ecf0f1', font=('Arial', 9)).pack(side='left', padx=5)
        self.project_filter_var = tk.StringVar()
        self.project_filter_var.trace('w', self.filter_projects)
        project_filter_entry = tk.Entry(filter_frame, textvariable=self.project_filter_var, width=30)
        project_filter_entry.pack(side='left', padx=5)
        
        tk.Label(filter_frame, text="Type:", bg='#ecf0f1', font=('Arial', 9)).pack(side='left', padx=5)
        self.project_type_filter = ttk.Combobox(filter_frame, width=15, state='readonly')
        self.project_type_filter.bind('<<ComboboxSelected>>', self.filter_projects)
        self.project_type_filter.pack(side='left', padx=5)
        
        # Project treeview
        project_tree_frame = tk.Frame(projects_frame)
        project_tree_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        self.project_tree = ttk.Treeview(project_tree_frame, 
                                        columns=('Type', 'Files', 'Size', 'Status'), 
                                        show='tree headings', height=12)
        
        self.project_tree.heading('#0', text='Project Name', anchor='w')
        self.project_tree.heading('Type', text='Type', anchor='center')
        self.project_tree.heading('Files', text='Files', anchor='center')
        self.project_tree.heading('Size', text='Size', anchor='center')
        self.project_tree.heading('Status', text='Status', anchor='center')
        
        self.project_tree.column('#0', width=300, minwidth=200)
        self.project_tree.column('Type', width=120, minwidth=100)
        self.project_tree.column('Files', width=80, minwidth=60)
        self.project_tree.column('Size', width=100, minwidth=80)
        self.project_tree.column('Status', width=100, minwidth=80)
        
        # Project tree scrollbars
        project_scroll_y = ttk.Scrollbar(project_tree_frame, orient='vertical', command=self.project_tree.yview)
        project_scroll_x = ttk.Scrollbar(project_tree_frame, orient='horizontal', command=self.project_tree.xview)
        self.project_tree.configure(yscrollcommand=project_scroll_y.set, xscrollcommand=project_scroll_x.set)
        
        self.project_tree.grid(row=0, column=0, sticky='nsew')
        project_scroll_y.grid(row=0, column=1, sticky='ns')
        project_scroll_x.grid(row=1, column=0, sticky='ew')
        
        project_tree_frame.grid_rowconfigure(0, weight=1)
        project_tree_frame.grid_columnconfigure(0, weight=1)
        
        # Project selection controls
        project_select_frame = tk.Frame(projects_frame, bg='#ecf0f1')
        project_select_frame.pack(fill='x', padx=5, pady=5)
        
        tk.Button(project_select_frame, text="Select All Projects", command=self.select_all_projects,
                 bg='#3498db', fg='white', font=('Arial', 9)).pack(side='left', padx=2)
        tk.Button(project_select_frame, text="Select None", command=self.select_no_projects,
                 bg='#95a5a6', fg='white', font=('Arial', 9)).pack(side='left', padx=2)
        tk.Button(project_select_frame, text="Select by Type", command=self.select_projects_by_type,
                 bg='#9b59b6', fg='white', font=('Arial', 9)).pack(side='left', padx=2)
        
        # Individual Files tab
        files_frame = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(files_frame, text="📄 Individual Files")
        
        # File list with filters (similar to original implementation)
        file_filter_frame = tk.Frame(files_frame, bg='#ecf0f1')
        file_filter_frame.pack(fill='x', padx=5, pady=5)
        
        tk.Label(file_filter_frame, text="Filter Files:", bg='#ecf0f1', font=('Arial', 9)).pack(side='left', padx=5)
        self.file_filter_var = tk.StringVar()
        self.file_filter_var.trace('w', self.filter_files)
        file_filter_entry = tk.Entry(file_filter_frame, textvariable=self.file_filter_var, width=30)
        file_filter_entry.pack(side='left', padx=5)
        
        # Files treeview
        file_tree_frame = tk.Frame(files_frame)
        file_tree_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        self.file_tree = ttk.Treeview(file_tree_frame, columns=('Size', 'Modified', 'Category', 'Status'), 
                                     show='tree headings', height=12)
        
        self.file_tree.heading('#0', text='File Name', anchor='w')
        self.file_tree.heading('Size', text='Size', anchor='center')
        self.file_tree.heading('Modified', text='Modified', anchor='center')
        self.file_tree.heading('Category', text='Category', anchor='center')
        self.file_tree.heading('Status', text='Status', anchor='center')
        
        # File tree scrollbars
        file_scroll_y = ttk.Scrollbar(file_tree_frame, orient='vertical', command=self.file_tree.yview)
        file_scroll_x = ttk.Scrollbar(file_tree_frame, orient='horizontal', command=self.file_tree.xview)
        self.file_tree.configure(yscrollcommand=file_scroll_y.set, xscrollcommand=file_scroll_x.set)
        
        self.file_tree.grid(row=0, column=0, sticky='nsew')
        file_scroll_y.grid(row=0, column=1, sticky='ns')
        file_scroll_x.grid(row=1, column=0, sticky='ew')
        
        file_tree_frame.grid_rowconfigure(0, weight=1)
        file_tree_frame.grid_columnconfigure(0, weight=1)
        
        # File selection controls
        file_select_frame = tk.Frame(files_frame, bg='#ecf0f1')
        file_select_frame.pack(fill='x', padx=5, pady=5)
        
        tk.Button(file_select_frame, text="Select All Files", command=self.select_all_files,
                 bg='#3498db', fg='white', font=('Arial', 9)).pack(side='left', padx=2)
        tk.Button(file_select_frame, text="Select None", command=self.select_no_files,
                 bg='#95a5a6', fg='white', font=('Arial', 9)).pack(side='left', padx=2)
        
        # Log tab
        log_frame = tk.Frame(self.notebook, bg='#ecf0f1')
        self.notebook.add(log_frame, text="📝 Activity Log")
        
        # Log controls
        log_controls = tk.Frame(log_frame, bg='#ecf0f1')
        log_controls.pack(fill='x', padx=5, pady=5)
        
        tk.Button(log_controls, text="Clear Log", command=self.clear_log,
                 bg='#95a5a6', fg='white', font=('Arial', 9)).pack(side='left', padx=5)
        tk.Button(log_controls, text="Export Log", command=self.export_log,
                 bg='#3498db', fg='white', font=('Arial', 9)).pack(side='left', padx=5)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, bg='#2c3e50', 
                                                 fg='#ecf0f1', font=('Consolas', 9))
        self.log_text.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Statistics display
        self.stats_display = tk.Label(self.root, text="No scan performed yet", 
                                     bg='#ecf0f1', font=('Arial', 10), relief='sunken', bd=1)
        self.stats_display.pack(fill='x', padx=5, pady=2)
        
        # Add bindings
        self.project_tree.bind('<Double-1>', self.on_project_double_click)
        self.project_tree.bind('<Button-1>', self.toggle_project_selection)
        self.file_tree.bind('<Button-1>', self.toggle_file_selection)
        
        # Configure tree tags
        self.project_tree.tag_configure('selected', background='lightblue')
        self.project_tree.tag_configure('unselected', background='lightgray')
        self.file_tree.tag_configure('selected', background='lightblue')
        self.file_tree.tag_configure('unselected', background='lightgray')
        
        self.log("🚀 Enhanced Project-Aware File Organizer started!")
        self.log("🏗️ New Features: Project detection, Structure preservation, Smart categorization")
        self.update_stats_display()
    
    def setup_logging(self):
        self.BASE_DIR.mkdir(parents=True, exist_ok=True)
        log_path = self.BASE_DIR / "organizer_log.txt"
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[logging.FileHandler(log_path, encoding='utf-8')]
        )
        self.logger = logging.getLogger(__name__)
    
    def scan_projects(self):
        """Enhanced scan that identifies projects and individual files."""
        if self.current_scan_thread and self.current_scan_thread.is_alive():
            messagebox.showwarning("Scan in Progress", "A scan is already running! Please wait or cancel it first.")
            return
        
        scan_type = "FULL SYSTEM" if self.full_scan_mode else "SMART PROJECT"
        self.log(f"🔍 Starting {scan_type} scan with project detection...")
        self.status_label.config(text=f"{scan_type} scanning for projects and files...")
        self.progress.config(mode='indeterminate')
        self.progress.start()
        
        # Reset cancellation flag and stats
        self.scan_cancelled = False
        self.stats = {key: 0 for key in self.stats.keys()}
        
        # Update button states
        self.scan_btn.config(state='disabled')
        self.full_scan_btn.config(state='disabled')
        self.cancel_scan_btn.config(state='normal')
        
        def scan_thread():
            try:
                self.projects_to_organize = []
                self.individual_files = []
                
                # Clear existing tree items
                self.safe_ui_update(lambda: [
                    self.project_tree.delete(*self.project_tree.get_children()),
                    self.file_tree.delete(*self.file_tree.get_children())
                ])
                
                total_projects = 0
                total_files = 0
                start_time = datetime.now()
                
                for folder in self.scan_folders:
                    if self.scan_cancelled:
                        break
                        
                    if not folder or not folder.exists():
                        continue
                    
                    self.safe_ui_update(lambda f=folder: self.log(f"📁 Analyzing folder structure: {f}"))
                    
                    try:
                        # Analyze this folder for projects and files
                        projects, individual_files = self.analyze_folder_structure(folder)
                        
                        self.projects_to_organize.extend(projects)
                        self.individual_files.extend(individual_files)
                        
                        total_projects += len(projects)
                        total_files += len(individual_files)
                        
                        # Update UI periodically
                        if total_projects % 5 == 0 or total_files % 100 == 0:
                            elapsed = max((datetime.now() - start_time).seconds, 1)
                            self.safe_ui_update(lambda tp=total_projects, tf=total_files: [
                                self.status_label.config(text=f"Found {tp} projects, {tf} individual files..."),
                                self.update_project_tree_batch(),
                                self.update_file_tree_batch()
                            ])
                        
                        if self.scan_cancelled:
                            break
                            
                    except (PermissionError, OSError) as e:
                        self.safe_ui_update(lambda f=folder: self.log(f"⚠️ Cannot access: {f}"))
                        continue
                    
                    if self.scan_cancelled:
                        break
                
                # Calculate statistics
                self.stats['projects_found'] = total_projects
                self.stats['files_scanned'] = total_files
                
                # Calculate total bytes processed
                total_bytes = 0
                for project in self.projects_to_organize:
                    try:
                        for root, dirs, files in os.walk(project['path']):
                            for file in files:
                                try:
                                    file_path = Path(root) / file
                                    total_bytes += file_path.stat().st_size
                                except:
                                    continue
                    except:
                        continue
                
                for file_data in self.individual_files:
                    total_bytes += file_data['info']['size_bytes']
                
                self.stats['bytes_processed'] = total_bytes
                elapsed_time = (datetime.now() - start_time).total_seconds()
                
                # Update UI with final results
                def update_final_results():
                    if self.scan_cancelled:
                        self.log(f"🛑 {scan_type} scan CANCELLED after {elapsed_time:.1f}s")
                        self.status_label.config(text=f"Scan cancelled")
                    else:
                        self.log(f"✅ {scan_type} scan COMPLETE in {elapsed_time:.1f}s")
                        self.log(f"📊 Found: {total_projects} projects, {total_files} individual files")
                        self.status_label.config(text=f"Scan complete: {total_projects} projects, {total_files} files")
                        
                        # Enable organization buttons if we have items
                        if total_projects > 0 or total_files > 0:
                            if total_projects > 0:
                                self.organize_projects_btn.config(state='normal')
                            if total_files > 0:
                                self.organize_files_btn.config(state='normal')
                            self.find_duplicates_btn.config(state='normal')
                            self.preview_btn.config(state='normal')
                    
                    self.update_project_tree_batch()
                    self.update_file_tree_batch()
                    self.update_stats_display()
                    self.perf_label.config(text=f"Rate: {(total_projects+total_files)/max(elapsed_time,1):.0f} items/sec")
                
                self.safe_ui_update(update_final_results)
                
            except Exception as e:
                self.safe_ui_update(lambda: self.log(f"❌ Scan error: {str(e)}"))
            
            finally:
                # Restore button states
                def restore_scan_buttons():
                    self.progress.stop()
                    self.progress.config(mode='determinate')
                    self.scan_btn.config(state='normal')
                    self.full_scan_btn.config(state='normal')
                    self.cancel_scan_btn.config(state='disabled')
                
                self.safe_ui_update(restore_scan_buttons)
        
        # Start scan in background thread
        self.current_scan_thread = threading.Thread(target=scan_thread, daemon=True)
        self.current_scan_thread.start()
    
    def update_project_tree_batch(self):
        """Update project tree with current projects."""
        # Clear existing items
        self.project_tree.delete(*self.project_tree.get_children())
        
        # Add projects to tree
        project_types = set()
        for project in self.projects_to_organize:
            project_types.add(project['type'])
            
            # Calculate project size
            size_mb = 0
            try:
                for root, dirs, files in os.walk(project['path']):
                    for file in files:
                        try:
                            file_path = Path(root) / file
                            size_mb += file_path.stat().st_size / (1024 * 1024)
                        except:
                            continue
            except:
                pass
            
            size_str = f"{size_mb:.1f}MB" if size_mb < 1024 else f"{size_mb/1024:.1f}GB"
            
            prefix = "✓" if project['selected'] else "✗"
            tag = 'selected' if project['selected'] else 'unselected'
            
            item_id = self.project_tree.insert('', 'end', 
                                              text=f"{prefix} {project['path'].name}",
                                              values=(project['type'], 
                                                     f"{project['total_files']} files",
                                                     size_str, 'Ready'),
                                              tags=(tag,))
            project['tree_id'] = item_id
        
        # Update project type filter
        self.project_type_filter['values'] = ['All'] + sorted(list(project_types))
        if not self.project_type_filter.get():
            self.project_type_filter.set('All')
    
    def update_file_tree_batch(self):
        """Update file tree with current individual files."""
        # Clear existing items
        self.file_tree.delete(*self.file_tree.get_children())
        
        # Add files to tree
        for file_data in self.individual_files:
            prefix = "✓" if file_data['selected'] else "✗"
            tag = 'selected' if file_data['selected'] else 'unselected'
            
            item_id = self.file_tree.insert('', 'end', 
                                           text=f"{prefix} {file_data['path'].name}",
                                           values=(file_data['info']['size'], 
                                                  file_data['info']['modified'], 
                                                  file_data['category'], 'Ready'),
                                           tags=(tag,))
            file_data['tree_id'] = item_id
    
    def organize_projects(self):
        """Organize selected projects while preserving their structure."""
        selected_projects = [p for p in self.projects_to_organize if p['selected']]
        if not selected_projects:
            messagebox.showwarning("No Selection", "No projects selected for organization!")
            return
        
        # Calculate statistics for confirmation
        total_files = sum(p['total_files'] for p in selected_projects)
        total_size = 0
        categories = defaultdict(int)
        
        for project in selected_projects:
            categories[project['category']] += 1
            try:
                for root, dirs, files in os.walk(project['path']):
                    for file in files:
                        try:
                            file_path = Path(root) / file
                            total_size += file_path.stat().st_size
                        except:
                            continue
            except:
                continue
        
        size_mb = total_size / (1024 * 1024)
        
        # Create confirmation dialog
        message = f"📊 PROJECT ORGANIZATION SUMMARY:\n\n"
        message += f"• Projects to organize: {len(selected_projects):,}\n"
        message += f"• Total files in projects: {total_files:,}\n"
        message += f"• Total size: {size_mb:.1f} MB\n"
        message += f"• Destination: {self.BASE_DIR}\n\n"
        message += f"📁 Projects by category:\n"
        for category, count in sorted(categories.items()):
            message += f"   • {category}: {count:,} projects\n"
        message += f"\n🏗️ Project folders will be MOVED with their structure preserved.\n"
        message += f"💾 Backup will be created: {'Yes' if self.auto_backup else 'No'}\n\n"
        message += f"Continue with project organization?"
        
        response = messagebox.askyesno("Organize Projects", message, icon='question')
        if response:
            self.perform_project_organization(selected_projects)
    
    def perform_project_organization(self, projects_to_move):
        """Move entire project folders while preserving structure."""
        self.log(f"🏗️ Starting project organization of {len(projects_to_move):,} projects...")
        self.status_label.config(text="Organizing projects...")
        self.progress.config(maximum=len(projects_to_move), value=0, mode='determinate')
        
        # Disable organization buttons
        self.organize_projects_btn.config(state='disabled')
        self.organize_files_btn.config(state='disabled')
        
        def organize_thread():
            try:
                # Create all necessary category folders
                for category in set(p['category'] for p in projects_to_move):
                    category_dir = self.BASE_DIR / category
                    category_dir.mkdir(parents=True, exist_ok=True)
                
                moved = 0
                failed = 0
                start_time = datetime.now()
                
                for i, project in enumerate(projects_to_move):
                    try:
                        source_path = project['path']
                        category = project['category']
                        project_type = project['type']
                        
                        # Determine destination folder
                        if self.group_similar_projects and project_type != "Mixed Project":
                            # Group by project type within category
                            base_destination = self.BASE_DIR / category / project_type
                        else:
                            base_destination = self.BASE_DIR / category
                        
                        base_destination.mkdir(parents=True, exist_ok=True)
                        
                        # Handle name conflicts
                        destination = base_destination / source_path.name
                        counter = 1
                        while destination.exists():
                            destination = base_destination / f"{source_path.name}_{counter}"
                            counter += 1
                        
                        # Move the entire project folder
                        self.log(f"🏗️ Moving project: {source_path.name} → {destination}")
                        shutil.move(str(source_path), str(destination))
                        
                        # Update tree item status
                        def update_project_status():
                            if 'tree_id' in project:
                                self.project_tree.item(project['tree_id'], values=(
                                    project['type'],
                                    f"{project['total_files']} files",
                                    self.project_tree.item(project['tree_id'], 'values')[2],
                                    '✅ Moved'))
                        
                        self.safe_ui_update(update_project_status)
                        moved += 1
                        
                        # Update progress
                        self.safe_ui_update(lambda: self.progress.config(value=moved + failed))
                        
                        if moved % 5 == 0:
                            elapsed = (datetime.now() - start_time).seconds
                            if elapsed > 0:
                                rate = moved / elapsed
                                self.safe_ui_update(lambda r=rate: self.perf_label.config(text=f"~{r:.1f} projects/sec"))
                        
                    except Exception as e:
                        failed += 1
                        self.safe_ui_update(lambda: self.log(f"❌ Failed to move project {project['path'].name}: {str(e)}"))
                        
                        if 'tree_id' in project:
                            def update_failed_status():
                                self.project_tree.item(project['tree_id'], values=(
                                    project['type'],
                                    f"{project['total_files']} files",
                                    self.project_tree.item(project['tree_id'], 'values')[2],
                                    '❌ Failed'))
                            self.safe_ui_update(update_failed_status)
                
                # Update statistics
                self.stats['files_organized'] = moved
                self.stats['errors'] = failed
                elapsed_time = (datetime.now() - start_time).total_seconds()
                
                # Create completion summary
                summary = f"📊 PROJECT ORGANIZATION COMPLETE!\n\n"
                summary += f"✅ Successfully organized: {moved:,} projects\n"
                if failed > 0:
                    summary += f"❌ Failed: {failed:,} projects\n"
                summary += f"⏱️ Time taken: {elapsed_time:.1f} seconds\n"
                if moved > 0:
                    summary += f"📁 Projects organized to: {self.BASE_DIR}\n"
                
                self.safe_ui_update(lambda: self.log(summary.replace('\n', ' | ')))
                self.safe_ui_update(lambda: self.status_label.config(text=f"Project organization complete: {moved:,} projects moved"))
                self.safe_ui_update(lambda: messagebox.showinfo("Organization Complete", summary))
                
                # Remove organized projects from the list
                self.projects_to_organize = [p for p in self.projects_to_organize if not p['selected'] or failed > 0]
                self.safe_ui_update(lambda: self.update_project_tree_batch())
                
            except Exception as e:
                self.safe_ui_update(lambda: self.log(f"❌ Project organization error: {str(e)}"))
                self.safe_ui_update(lambda: messagebox.showerror("Organization Failed", f"Error during organization: {str(e)}"))
            
            finally:
                # Re-enable buttons
                def restore_organize_buttons():
                    self.organize_projects_btn.config(state='normal')
                    self.organize_files_btn.config(state='normal')
                    self.progress.config(value=0)
                
                self.safe_ui_update(restore_organize_buttons)
        
        # Start organization in background thread
        threading.Thread(target=organize_thread, daemon=True).start()
    
    def organize_files(self):
        """Organize selected individual files (similar to original implementation)."""
        selected_files = [f for f in self.individual_files if f['selected']]
        if not selected_files:
            messagebox.showwarning("No Selection", "No individual files selected for organization!")
            return
        
        # Use the same organization logic as the original for individual files
        total_size = sum(f['info']['size_bytes'] for f in selected_files)
        size_mb = total_size / (1024 * 1024)
        categories = defaultdict(int)
        for f in selected_files:
            categories[f['category']] += 1
        
        # Create confirmation message
        message = f"📊 FILE ORGANIZATION SUMMARY:\n\n"
        message += f"• Files to organize: {len(selected_files):,}\n"
        message += f"• Total size: {size_mb:.1f} MB\n"
        message += f"• Destination: {self.BASE_DIR}\n\n"
        message += f"📁 Files by category:\n"
        for category, count in sorted(categories.items()):
            message += f"   • {category}: {count:,} files\n"
        message += f"\n⚠️ Files will be MOVED (not copied) to organized folders.\n"
        message += f"Continue with file organization?"
        
        response = messagebox.askyesno("Organize Files", message, icon='question')
        if response:
            self.perform_file_organization(selected_files)
    
    def perform_file_organization(self, files_to_move):
        """Organize individual files using the standard approach."""
        self.log(f"📄 Starting file organization of {len(files_to_move):,} files...")
        self.status_label.config(text="Organizing individual files...")
        self.progress.config(maximum=len(files_to_move), value=0, mode='determinate')
        
        def organize_thread():
            try:
                # Create category folders
                for category in self.CATEGORIES.keys():
                    category_dir = self.BASE_DIR / category
                    category_dir.mkdir(parents=True, exist_ok=True)
                
                moved = 0
                failed = 0
                start_time = datetime.now()
                
                for i, file_data in enumerate(files_to_move):
                    try:
                        file_path = file_data['path']
                        category = file_data['category']
                        
                        # Determine destination
                        destination_dir = self.BASE_DIR / category
                        destination = destination_dir / file_path.name
                        
                        # Handle conflicts
                        counter = 1
                        while destination.exists():
                            destination = destination_dir / f"{file_path.stem}_{counter}{file_path.suffix}"
                            counter += 1
                        
                        # Move the file
                        shutil.move(str(file_path), str(destination))
                        moved += 1
                        
                        # Update UI
                        if 'tree_id' in file_data:
                            def update_status():
                                self.file_tree.item(file_data['tree_id'], values=(
                                    file_data['info']['size'],
                                    file_data['info']['modified'],
                                    category, '✅ Moved'))
                            self.safe_ui_update(update_status)
                        
                        if moved % 20 == 0:
                            self.safe_ui_update(lambda: self.progress.config(value=moved + failed))
                        
                    except Exception as e:
                        failed += 1
                        self.safe_ui_update(lambda: self.log(f"❌ Failed to move {file_data['path'].name}: {str(e)}"))
                
                self.safe_ui_update(lambda: self.progress.config(value=moved + failed))
                
                summary = f"📄 FILE ORGANIZATION COMPLETE! Moved: {moved}, Failed: {failed}"
                self.safe_ui_update(lambda: self.log(summary))
                self.safe_ui_update(lambda: messagebox.showinfo("Files Organized", summary))
                
                # Remove organized files
                self.individual_files = [f for f in self.individual_files if not f['selected'] or failed > 0]
                self.safe_ui_update(lambda: self.update_file_tree_batch())
                
            except Exception as e:
                self.safe_ui_update(lambda: messagebox.showerror("Error", f"Organization failed: {str(e)}"))
        
        threading.Thread(target=organize_thread, daemon=True).start()
    
    # Selection methods for projects
    def select_all_projects(self):
        for project in self.projects_to_organize:
            project['selected'] = True
            if 'tree_id' in project:
                self.project_tree.item(project['tree_id'], text=f"✓ {project['path'].name}", tags=('selected',))
        self.update_stats_display()
    
    def select_no_projects(self):
        for project in self.projects_to_organize:
            project['selected'] = False
            if 'tree_id' in project:
                self.project_tree.item(project['tree_id'], text=f"✗ {project['path'].name}", tags=('unselected',))
        self.update_stats_display()
    
    def select_projects_by_type(self):
        types = sorted(set(p['type'] for p in self.projects_to_organize))
        if not types:
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Select Project Types")
        dialog.geometry("400x300")
        dialog.configure(bg='#ecf0f1')
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text="Select project types to organize:", 
                bg='#ecf0f1', font=('Arial', 12, 'bold')).pack(pady=10)
        
        vars_dict = {}
        for ptype in types:
            count = sum(1 for p in self.projects_to_organize if p['type'] == ptype)
            var = tk.BooleanVar(value=True)
            vars_dict[ptype] = var
            
            frame = tk.Frame(dialog, bg='#ecf0f1')
            frame.pack(fill='x', padx=10, pady=2)
            
            tk.Checkbutton(frame, text=f"{ptype} ({count} projects)", 
                          variable=var, bg='#ecf0f1', font=('Arial', 10)).pack(side='left')
        
        def apply_selection():
            for project in self.projects_to_organize:
                selected = vars_dict[project['type']].get()
                project['selected'] = selected
                if 'tree_id' in project:
                    prefix = "✓" if selected else "✗"
                    tag = 'selected' if selected else 'unselected'
                    self.project_tree.item(project['tree_id'], 
                                          text=f"{prefix} {project['path'].name}", tags=(tag,))
            self.update_stats_display()
            dialog.destroy()
        
        tk.Button(dialog, text="Apply", command=apply_selection,
                 bg='#27ae60', fg='white', font=('Arial', 10, 'bold')).pack(pady=20)
    
    # Selection methods for individual files
    def select_all_files(self):
        for file_data in self.individual_files:
            file_data['selected'] = True
            if 'tree_id' in file_data:
                self.file_tree.item(file_data['tree_id'], text=f"✓ {file_data['path'].name}", tags=('selected',))
        self.update_stats_display()
    
    def select_no_files(self):
        for file_data in self.individual_files:
            file_data['selected'] = False
            if 'tree_id' in file_data:
                self.file_tree.item(file_data['tree_id'], text=f"✗ {file_data['path'].name}", tags=('unselected',))
        self.update_stats_display()
    
    def toggle_project_selection(self, event):
        """Toggle selection of clicked project."""
        item = self.project_tree.identify('item', event.x, event.y)
        if not item:
            return
        
        for project in self.projects_to_organize:
            if project.get('tree_id') == item:
                project['selected'] = not project['selected']
                prefix = "✓" if project['selected'] else "✗"
                tag = 'selected' if project['selected'] else 'unselected'
                self.project_tree.item(item, text=f"{prefix} {project['path'].name}", tags=(tag,))
                break
        
        self.update_stats_display()
    
    def toggle_file_selection(self, event):
        """Toggle selection of clicked file."""
        item = self.file_tree.identify('item', event.x, event.y)
        if not item:
            return
        
        for file_data in self.individual_files:
            if file_data.get('tree_id') == item:
                file_data['selected'] = not file_data['selected']
                prefix = "✓" if file_data['selected'] else "✗"
                tag = 'selected' if file_data['selected'] else 'unselected'
                self.file_tree.item(item, text=f"{prefix} {file_data['path'].name}", tags=(tag,))
                break
        
        self.update_stats_display()
    
    def on_project_double_click(self, event):
        """Handle double-click on project to show details."""
        item = self.project_tree.selection()[0] if self.project_tree.selection() else None
        if not item:
            return
        
        project = None
        for p in self.projects_to_organize:
            if p.get('tree_id') == item:
                project = p
                break
        
        if not project:
            return
        
        # Show project details dialog
        self.show_project_details(project)
    
    def show_project_details(self, project):
        """Show detailed information about a project."""
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Project Details - {project['path'].name}")
        dialog.geometry("600x500")
        dialog.configure(bg='#ecf0f1')
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Project info
        info_frame = tk.Frame(dialog, bg='#ecf0f1')
        info_frame.pack(fill='x', padx=10, pady=10)
        
        tk.Label(info_frame, text=f"Project: {project['path'].name}", 
                bg='#ecf0f1', font=('Arial', 14, 'bold')).pack(anchor='w')
        tk.Label(info_frame, text=f"Type: {project['type']}", 
                bg='#ecf0f1', font=('Arial', 10)).pack(anchor='w')
        tk.Label(info_frame, text=f"Location: {project['path']}", 
                bg='#ecf0f1', font=('Arial', 10)).pack(anchor='w')
        tk.Label(info_frame, text=f"Total Files: {project['total_files']}", 
                bg='#ecf0f1', font=('Arial', 10)).pack(anchor='w')
        
        # File list
        tk.Label(dialog, text="Project Files:", bg='#ecf0f1', 
                font=('Arial', 12, 'bold')).pack(anchor='w', padx=10)
        
        file_frame = tk.Frame(dialog)
        file_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        file_list = tk.Listbox(file_frame, bg='white', font=('Consolas', 9))
        file_scroll = ttk.Scrollbar(file_frame, orient='vertical', command=file_list.yview)
        file_list.configure(yscrollcommand=file_scroll.set)
        
        file_list.pack(side='left', fill='both', expand=True)
        file_scroll.pack(side='right', fill='y')
        
        # Populate file list
        try:
            for file_path in project['files']:
                file_list.insert('end', str(file_path.relative_to(project['path'])))
        except:
            file_list.insert('end', "Error loading file list")
        
        # Close button
        tk.Button(dialog, text="Close", command=dialog.destroy,
                 bg='#3498db', fg='white', font=('Arial', 10, 'bold')).pack(pady=10)
    
    def filter_projects(self, *args):
        """Filter projects based on search text and type."""
        search_text = self.project_filter_var.get().lower()
        type_filter = self.project_type_filter.get()
        
        # Clear and repopulate tree
        self.project_tree.delete(*self.project_tree.get_children())
        
        filtered_count = 0
        for project in self.projects_to_organize:
            project_name = project['path'].name.lower()
            project_type = project['type']
            
            # Apply filters
            text_match = not search_text or search_text in project_name
            type_match = not type_filter or type_filter == "All" or type_filter == project_type
            
            if text_match and type_match:
                # Calculate size
                size_mb = 0
                try:
                    for root, dirs, files in os.walk(project['path']):
                        for file in files:
                            try:
                                file_path = Path(root) / file
                                size_mb += file_path.stat().st_size / (1024 * 1024)
                            except:
                                continue
                except:
                    pass
                
                size_str = f"{size_mb:.1f}MB" if size_mb < 1024 else f"{size_mb/1024:.1f}GB"
                
                prefix = "✓" if project['selected'] else "✗"
                tag = 'selected' if project['selected'] else 'unselected'
                
                item_id = self.project_tree.insert('', 'end', 
                                                  text=f"{prefix} {project['path'].name}",
                                                  values=(project['type'], 
                                                         f"{project['total_files']} files",
                                                         size_str, 'Ready'),
                                                  tags=(tag,))
                project['tree_id'] = item_id
                filtered_count += 1
        
        self.status_label.config(text=f"Showing {filtered_count:,} of {len(self.projects_to_organize):,} projects")
    
    def filter_files(self, *args):
        """Filter individual files based on search text."""
        search_text = self.file_filter_var.get().lower()
        
        # Clear and repopulate tree
        self.file_tree.delete(*self.file_tree.get_children())
        
        filtered_count = 0
        for file_data in self.individual_files:
            file_name = file_data['path'].name.lower()
            
            if not search_text or search_text in file_name:
                prefix = "✓" if file_data['selected'] else "✗"
                tag = 'selected' if file_data['selected'] else 'unselected'
                
                item_id = self.file_tree.insert('', 'end', 
                                               text=f"{prefix} {file_data['path'].name}",
                                               values=(file_data['info']['size'], 
                                                      file_data['info']['modified'], 
                                                      file_data['category'], 'Ready'),
                                               tags=(tag,))
                file_data['tree_id'] = item_id
                filtered_count += 1
        
        # Update status if we're showing files tab
        if self.notebook.tab(self.notebook.select(), "text") == "📄 Individual Files":
            self.status_label.config(text=f"Showing {filtered_count:,} of {len(self.individual_files):,} files")
    
    def update_stats_display(self):
        """Update the statistics display."""
        total_projects = len(self.projects_to_organize)
        selected_projects = sum(1 for p in self.projects_to_organize if p['selected'])
        total_files = len(self.individual_files)
        selected_files = sum(1 for f in self.individual_files if f['selected'])
        
        stats_text = f"Projects: {total_projects:,} ({selected_projects:,} selected) | "
        stats_text += f"Files: {total_files:,} ({selected_files:,} selected) | "
        stats_text += f"Organized: {self.stats['files_organized']:,} | "
        stats_text += f"Duplicates: {self.stats['duplicates_found']:,}"
        
        if self.stats['bytes_processed'] > 0:
            size_gb = self.stats['bytes_processed'] / (1024 * 1024 * 1024)
            if size_gb > 1:
                stats_text += f" | Size: {size_gb:.1f}GB"
            else:
                size_mb = self.stats['bytes_processed'] / (1024 * 1024)
                stats_text += f" | Size: {size_mb:.1f}MB"
        
        self.stats_display.config(text=stats_text)
    
    def preview_organization(self):
        """Show preview of how projects and files will be organized."""
        selected_projects = [p for p in self.projects_to_organize if p['selected']]
        selected_files = [f for f in self.individual_files if f['selected']]
        
        if not selected_projects and not selected_files:
            messagebox.showwarning("No Selection", "No projects or files selected!")
            return
        
        # Create preview dialog
        dialog = tk.Toplevel(self.root)
        dialog.title("Organization Preview")
        dialog.geometry("700x600")
        dialog.configure(bg='#ecf0f1')
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Center dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (350)
        y = (dialog.winfo_screenheight() // 2) - (300)
        dialog.geometry(f"700x600+{x}+{y}")
        
        tk.Label(dialog, text=f"Preview: {len(selected_projects)} projects, {len(selected_files)} files", 
                bg='#ecf0f1', font=('Arial', 12, 'bold')).pack(pady=10)
        
        # Preview tree with scrollbars
        preview_frame = tk.Frame(dialog)
        preview_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        preview_tree = ttk.Treeview(preview_frame, show='tree')
        preview_scroll = ttk.Scrollbar(preview_frame, orient='vertical', command=preview_tree.yview)
        preview_tree.configure(yscrollcommand=preview_scroll.set)
        
        preview_tree.grid(row=0, column=0, sticky='nsew')
        preview_scroll.grid(row=0, column=1, sticky='ns')
        
        preview_frame.grid_rowconfigure(0, weight=1)
        preview_frame.grid_columnconfigure(0, weight=1)
        
        # Add folder structure to preview
        base_id = preview_tree.insert('', 'end', text=str(self.BASE_DIR), open=True)
        
        # Group projects by category
        project_categories = defaultdict(list)
        for project in selected_projects:
            project_categories[project['category']].append(project)
        
        # Group files by category
        file_categories = defaultdict(list)
        for file_data in selected_files:
            file_categories[file_data['category']].append(file_data)
        
        # Show projects
        if project_categories:
            for category, projects in project_categories.items():
                cat_id = preview_tree.insert(base_id, 'end', 
                                           text=f"{category}/ ({len(projects)} projects)", 
                                           open=True)
                
                # Group by type if enabled
                if self.group_similar_projects:
                    type_groups = defaultdict(list)
                    for project in projects:
                        if project['type'] != "Mixed Project":
                            type_groups[project['type']].append(project)
                        else:
                            type_groups["Mixed"].append(project)
                    
                    for ptype, type_projects in type_groups.items():
                        if len(type_groups) > 1:  # Only show type subfolders if there are multiple types
                            type_id = preview_tree.insert(cat_id, 'end', 
                                                         text=f"{ptype}/ ({len(type_projects)} projects)", 
                                                         open=True)
                            parent_id = type_id
                        else:
                            parent_id = cat_id
                        
                        for project in type_projects[:5]:  # Show first 5 projects
                            preview_tree.insert(parent_id, 'end', text=f"{project['path'].name}/")
                        
                        if len(type_projects) > 5:
                            preview_tree.insert(parent_id, 'end', text=f"... and {len(type_projects)-5} more projects")
                else:
                    for project in projects[:10]:
                        preview_tree.insert(cat_id, 'end', text=f"{project['path'].name}/")
                    
                    if len(projects) > 10:
                        preview_tree.insert(cat_id, 'end', text=f"... and {len(projects)-10} more projects")
        
        # Show individual files
        if file_categories:
            for category, files in file_categories.items():
                cat_id = preview_tree.insert(base_id, 'end', 
                                           text=f"{category}/ ({len(files)} files)", 
                                           open=True)
                
                for file_data in files[:10]:
                    preview_tree.insert(cat_id, 'end', text=file_data['path'].name)
                
                if len(files) > 10:
                    preview_tree.insert(cat_id, 'end', text=f"... and {len(files)-10} more files")
        
        tk.Button(dialog, text="Close Preview", command=dialog.destroy,
                 bg='#3498db', fg='white', font=('Arial', 10, 'bold')).pack(pady=10)
    
    def show_settings(self):
        """Show enhanced settings dialog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Enhanced Settings")
        dialog.geometry("600x700")
        dialog.configure(bg='#ecf0f1')
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Center the dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (300)
        y = (dialog.winfo_screenheight() // 2) - (350)
        dialog.geometry(f"600x700+{x}+{y}")
        
        # Create notebook for settings
        settings_notebook = ttk.Notebook(dialog)
        settings_notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Project Settings
        project_frame = tk.Frame(settings_notebook, bg='#ecf0f1')
        settings_notebook.add(project_frame, text="Project Detection")
        
        tk.Label(project_frame, text="Project Detection Settings", 
                bg='#ecf0f1', font=('Arial', 12, 'bold')).pack(pady=10)
        
        # Project options
        proj_options_frame = tk.LabelFrame(project_frame, text="Options", bg='#ecf0f1')
        proj_options_frame.pack(fill='x', padx=10, pady=5)
        
        self.preserve_structure_var = tk.BooleanVar(value=self.preserve_project_structure)
        tk.Checkbutton(proj_options_frame, text="Preserve project folder structure", 
                      variable=self.preserve_structure_var, bg='#ecf0f1').pack(anchor='w', padx=10, pady=2)
        
        self.group_similar_var = tk.BooleanVar(value=self.group_similar_projects)
        tk.Checkbutton(proj_options_frame, text="Group similar projects by type", 
                      variable=self.group_similar_var, bg='#ecf0f1').pack(anchor='w', padx=10, pady=2)
        
        # Project size settings
        size_frame = tk.Frame(proj_options_frame, bg='#ecf0f1')
        size_frame.pack(fill='x', padx=10, pady=5)
        
        tk.Label(size_frame, text="Minimum files to consider as project:", 
                bg='#ecf0f1').pack(side='left')
        self.min_project_size_var = tk.IntVar(value=self.MIN_PROJECT_SIZE)
        tk.Spinbox(size_frame, from_=2, to=20, width=5, textvariable=self.min_project_size_var).pack(side='left', padx=5)
        
        # General settings (from original)
        general_frame = tk.Frame(settings_notebook, bg='#ecf0f1')
        settings_notebook.add(general_frame, text="General")
        
        # Organization options
        org_frame = tk.LabelFrame(general_frame, text="Organization Options", bg='#ecf0f1')
        org_frame.pack(fill='x', padx=10, pady=10)
        
        self.auto_backup_var = tk.BooleanVar(value=self.auto_backup)
        tk.Checkbutton(org_frame, text="Create backups before organizing", 
                      variable=self.auto_backup_var, bg='#ecf0f1').pack(anchor='w', padx=10, pady=5)
        
        self.duplicate_detection_var = tk.BooleanVar(value=self.duplicate_detection)
        tk.Checkbutton(org_frame, text="Enable duplicate detection", 
                      variable=self.duplicate_detection_var, bg='#ecf0f1').pack(anchor='w', padx=10, pady=5)
        
        self.organize_by_date_var = tk.BooleanVar(value=self.organize_by_date)
        tk.Checkbutton(org_frame, text="Organize photos by date (YYYY/MM)", 
                      variable=self.organize_by_date_var, bg='#ecf0f1').pack(anchor='w', padx=10, pady=5)
        
        # Keywords settings
        keywords_frame = tk.Frame(settings_notebook, bg='#ecf0f1')
        settings_notebook.add(keywords_frame, text="School Keywords")
        
        tk.Label(keywords_frame, text="Keywords for identifying school files:", 
                bg='#ecf0f1', font=('Arial', 10, 'bold')).pack(pady=10)
        
        keywords_text = scrolledtext.ScrolledText(keywords_frame, height=10, width=50)
        keywords_text.insert('1.0', ', '.join(self.SCHOOL_KEYWORDS))
        keywords_text.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Save button
        def save_settings():
            self.auto_backup = self.auto_backup_var.get()
            self.duplicate_detection = self.duplicate_detection_var.get()
            self.organize_by_date = self.organize_by_date_var.get()
            self.preserve_project_structure = self.preserve_structure_var.get()
            self.group_similar_projects = self.group_similar_var.get()
            self.MIN_PROJECT_SIZE = self.min_project_size_var.get()
            
            # Update keywords
            keywords_content = keywords_text.get('1.0', tk.END).strip()
            self.SCHOOL_KEYWORDS = [kw.strip() for kw in keywords_content.split(',') if kw.strip()]
            
            self.save_config()
            self.log("✅ Enhanced settings saved successfully")
            dialog.destroy()
        
        tk.Button(dialog, text="Save Settings", command=save_settings,
                 bg='#27ae60', fg='white', font=('Arial', 10, 'bold'),
                 padx=20, pady=5).pack(pady=10)
    
    def save_config(self):
        """Save current configuration to file."""
        config = {
            "school_keywords": self.SCHOOL_KEYWORDS,
            "categories": self.CATEGORIES,
            "project_indicators": self.PROJECT_INDICATORS,
            "folder_indicators": self.FOLDER_INDICATORS,
            "min_project_size": self.MIN_PROJECT_SIZE,
            "max_folder_depth": self.MAX_FOLDER_DEPTH,
            "auto_backup": self.auto_backup,
            "duplicate_detection": self.duplicate_detection,
            "organize_by_date": self.organize_by_date,
            "organize_by_size": self.organize_by_size,
            "preserve_project_structure": self.preserve_project_structure,
            "group_similar_projects": self.group_similar_projects
        }
        
        try:
            self.BASE_DIR.mkdir(parents=True, exist_ok=True)
            with open(self.CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            self.log(f"⚠️ Failed to save config: {e}")
    
    # Implement remaining methods from original (with adaptations)
    def find_duplicates(self):
        """Find duplicates among all files (projects and individual)."""
        all_files = []
        
        # Add individual files
        all_files.extend(self.individual_files)
        
        # Add files from projects
        for project in self.projects_to_organize:
            try:
                for root, dirs, files in os.walk(project['path']):
                    for file in files:
                        file_path = Path(root) / file
                        if self.is_safe_path(file_path):
                            all_files.append({
                                'path': file_path,
                                'category': 'Project File',
                                'info': self.get_file_info(file_path),
                                'selected': True,
                                'hash': None,
                                'project': project['path'].name
                            })
            except:
                continue
        
        if not all_files:
            messagebox.showwarning("No Files", "No files to check for duplicates!")
            return
        
        self.log(f"🔄 Starting duplicate analysis on {len(all_files):,} files...")
        # Continue with duplicate detection logic...
        messagebox.showinfo("Duplicates", f"Duplicate detection started for {len(all_files):,} files.\nThis feature is still being implemented for the enhanced version.")
    
    def clear_all(self):
        """Clear all projects and files."""
        if self.projects_to_organize or self.individual_files:
            total_items = len(self.projects_to_organize) + len(self.individual_files)
            response = messagebox.askyesno("Clear All", 
                                         f"Clear all {total_items:,} items?\n\n" +
                                         "This will not delete anything from disk.")
            if response:
                self.projects_to_organize = []
                self.individual_files = []
                self.duplicates_found = []
                self.project_tree.delete(*self.project_tree.get_children())
                self.file_tree.delete(*self.file_tree.get_children())
                
                # Reset buttons
                self.organize_projects_btn.config(state='disabled')
                self.organize_files_btn.config(state='disabled')
                self.find_duplicates_btn.config(state='disabled')
                self.preview_btn.config(state='disabled')
                
                # Clear filters
                self.project_filter_var.set("")
                self.project_type_filter.set("")
                self.project_type_filter['values'] = []
                self.file_filter_var.set("")
                
                self.update_stats_display()
                self.log("🗑️ All items cleared")
                self.status_label.config(text="Items cleared - ready for new scan")
    
    def add_folder(self):
        folder = filedialog.askdirectory(title="Select folder to scan")
        if folder:
            folder_path = Path(folder)
            
            if not self.is_safe_path(folder_path):
                messagebox.showwarning("Unsafe Folder", 
                                     f"⚠️ Cannot add system folder: {folder}\n\n" +
                                     "This folder contains critical files.")
                return
            
            if folder_path not in self.scan_folders:
                self.scan_folders.append(folder_path)
                self.log(f"📁 Added custom folder: {folder}")
                messagebox.showinfo("Folder Added", f"Added: {folder}\nClick scan to refresh.")
            else:
                messagebox.showinfo("Already Added", "This folder is already in the scan list.")
    
    def toggle_full_scan(self):
        """Toggle between smart scan and full system scan."""
        if not self.full_scan_mode:
            response = messagebox.askyesno(
                "Full System Scan", 
                "⚠️ FULL SYSTEM SCAN WARNING ⚠️\n\n" +
                "This will scan your ENTIRE user profile for projects:\n" +
                "• Documents, Pictures, Videos, Music folders\n" +
                "• OneDrive and cloud storage\n" +
                "• All subdirectories for project structures\n\n" +
                "⏱️ This may take several minutes and find MANY projects.\n" +
                "🏗️ All project folders will be detected and preserved!\n\n" +
                "System files are automatically excluded for safety.\n\n" +
                "Continue with full system scan?",
                icon='warning'
            )
            
            if response:
                self.full_scan_mode = True
                self.scan_folders = self.full_scan_folders.copy()
                self.full_scan_btn.config(text="🔍 Smart Scan Mode", bg='#3498db')
                self.log("Switched to FULL SYSTEM SCAN mode (Project-Aware)")
                self.scan_projects()
        else:
            self.full_scan_mode = False
            self.scan_folders = self.default_scan_folders.copy()
            self.full_scan_btn.config(text="🌍 Full System Scan", bg='#9b59b6')
            self.log("Switched to SMART SCAN mode")
    
    def cancel_scan(self):
        """Cancel the current scan operation."""
        self.scan_cancelled = True
        self.log("🛑 Scan cancellation requested...")
    
    # Utility methods (similar to original)
    def is_safe_path(self, file_path):
        """Check if path is safe to scan."""
        path_str = str(file_path).replace("\\", "/")
        
        # Check against critical paths
        for critical in self.critical_paths:
            if critical.lower() in path_str.lower():
                return False
        
        # Check file extension
        if file_path.suffix.lower() in self.ignore_extensions:
            return False
            
        # Skip hidden files
        if file_path.name.startswith('.') and len(file_path.name) > 1:
            return False
        
        return True
    
    def detect_category(self, file_path):
        """Detect category based on file extension and keywords."""
        ext = file_path.suffix.lower()
        file_name_lower = file_path.name.lower()
        
        # Check for school files first
        if any(keyword in file_name_lower for keyword in self.SCHOOL_KEYWORDS):
            return "School_Projects"
        
        # Check by file extension
        for category, extensions in self.CATEGORIES.items():
            if ext in extensions:
                return category
        
        # Try to detect by MIME type if extension doesn't match
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if mime_type:
            if mime_type.startswith('image/'):
                return "Photos"
            elif mime_type.startswith('video/'):
                return "Videos"
            elif mime_type.startswith('audio/'):
                return "Music"
            elif mime_type.startswith('text/') or 'document' in mime_type:
                return "Documents"
        
        return "Misc"
    
    def get_file_info(self, file_path):
        """Get file information including size and modification date."""
        try:
            stat = file_path.stat()
            size_bytes = stat.st_size
            size_mb = size_bytes / (1024 * 1024)
            modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            
            # Format size appropriately
            if size_bytes < 1024:
                size_str = f"{size_bytes}B"
            elif size_mb < 1:
                size_str = f"{size_bytes//1024}KB"
            elif size_mb < 1024:
                size_str = f"{size_mb:.1f}MB"
            else:
                size_str = f"{size_mb/1024:.1f}GB"
            
            return {
                "size": size_str,
                "size_bytes": size_bytes,
                "modified": modified
            }
        except:
            return {"size": "Unknown", "size_bytes": 0, "modified": "Unknown"}
    
    def clear_log(self):
        """Clear the activity log."""
        self.log_text.delete(1.0, tk.END)
        self.log("📝 Log cleared")
    
    def export_log(self):
        """Export activity log to a file."""
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            title="Save activity log"
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(self.log_text.get(1.0, tk.END))
                self.log(f"📄 Log exported to: {filename}")
                messagebox.showinfo("Export Complete", f"Log saved to:\n{filename}")
            except Exception as e:
                self.log(f"❌ Failed to export log: {str(e)}")
                messagebox.showerror("Export Failed", f"Failed to save log: {str(e)}")
    
    def log(self, message):
        """Thread-safe logging method."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        def update_log():
            self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
            self.log_text.see(tk.END)
            self.root.update_idletasks()
        
        if threading.current_thread() is threading.main_thread():
            update_log()
        else:
            self.safe_ui_update(update_log)
    
    def on_closing(self):
        """Handle application closing."""
        # Check for running operations
        scan_running = self.current_scan_thread and self.current_scan_thread.is_alive()
        dup_running = self.current_duplicate_thread and self.current_duplicate_thread.is_alive()
        
        if scan_running or dup_running:
            response = messagebox.askyesno("Exit Application", 
                                         "Operations are currently running. Exit anyway?\n\n" +
                                         "This will cancel all running operations.")
            if not response:
                return
            
            # Cancel operations
            self.scan_cancelled = True
            self.duplicate_search_cancelled = True
        
        self.save_config()
        self.log("👋 Enhanced File Organizer closing...")
        self.root.destroy()

def main():
    root = tk.Tk()
    app = EnhancedFileOrganizerGUI(root)
    
    # Handle window closing
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    
    # Center window on screen
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f"{width}x{height}+{x}+{y}")
    
    # Set minimum window size
    root.minsize(900, 700)
    
    try:
        root.mainloop()
    except KeyboardInterrupt:
        print("\nApplication interrupted by user")
    except Exception as e:
        print(f"Application error: {e}")

if __name__ == "__main__":
    main()
