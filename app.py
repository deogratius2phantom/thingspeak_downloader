import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import requests
import csv
import io
import json
import os
import shutil
import tempfile
import zipfile
import threading
import time
from datetime import datetime, timedelta
from dateutil import parser as date_parser
from concurrent.futures import ThreadPoolExecutor, as_completed
from cryptography.fernet import Fernet
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

HISTORY_FILE = "history.json"
ENV_FILE = ".env"

# Encryption utilities
def init_encryption_key():
    """Initialize or load encryption key from .env file"""
    encryption_key = os.getenv('ENCRYPTION_KEY')
    
    if not encryption_key:
        # Generate new key
        encryption_key = Fernet.generate_key().decode()
        
        # Save to .env file
        env_content = f"# ThingSpeak Downloader Environment Variables\nENCRYPTION_KEY={encryption_key}\nUSER_API_KEY=\n"
        with open(ENV_FILE, 'w') as f:
            f.write(env_content)
        
        print("Generated new encryption key and saved to .env")
    
    return encryption_key

def encrypt_data(data, key):
    """Encrypt JSON data using Fernet"""
    fernet = Fernet(key.encode() if isinstance(key, str) else key)
    json_str = json.dumps(data)
    encrypted = fernet.encrypt(json_str.encode())
    return encrypted.decode()

def decrypt_data(encrypted_str, key):
    """Decrypt encrypted data using Fernet"""
    try:
        fernet = Fernet(key.encode() if isinstance(key, str) else key)
        decrypted = fernet.decrypt(encrypted_str.encode())
        return json.loads(decrypted.decode())
    except Exception as e:
        print(f"Decryption failed: {e}")
        return None

# Initialize encryption key at module level
ENCRYPTION_KEY = init_encryption_key()

class ThingSpeakDownloaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ThingSpeak Data Downloader")
        self.root.geometry("600x600")

        # Load history
        loaded_data = self.load_history()
        
        # Handle both old list format and new dict format
        if isinstance(loaded_data, list):
            self.history_data = {'channels': loaded_data, 'user_api_key': ''}
        else:
            self.history_data = loaded_data
        
        # Extract user API key if present
        self.user_api_key = self.history_data.get('user_api_key', '')

        # Styles
        style = ttk.Style()
        style.configure("TLabel", padding=5)
        style.configure("TButton", padding=5)
        style.configure("TEntry", padding=5)

        # --- Device 1 Section ---
        self.create_device_section("Device 1", 0)

        # --- Device 2 Section ---
        self.create_device_section("Device 2", 1)

        # --- Time Range Section ---
        self.create_time_section(2)

        # --- User API Key Section ---
        self.create_user_api_section(3)

        # --- Action Section ---
        action_frame = ttk.Frame(root, padding="10")
        action_frame.grid(row=4, column=0, sticky="ew")
        
        self.download_btn = ttk.Button(action_frame, text="Download Data", command=self.download_data)
        self.download_btn.pack(fill="x", pady=10)

        # NEW: CSV Button
        self.csv_btn = ttk.Button(action_frame, text="Load ID CSV & Download Zip", command=self.start_batch_thread)
        self.csv_btn.pack(fill="x", pady=5)

        # Channel Inventory Export Button
        self.export_btn = ttk.Button(action_frame, text="Export Channel Inventory", command=self.export_channel_inventory)
        self.export_btn.pack(fill="x", pady=5)

        self.status_var = tk.StringVar()
        self.status_label = ttk.Label(action_frame, textvariable=self.status_var, foreground="blue")
        self.status_label.pack()

    def load_history(self):
        """Loads and decrypts list of dicts from JSON. Auto-migrates plain-text to encrypted format."""
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, 'r') as f:
                    content = f.read().strip()
                    
                if not content:
                    return {'channels': [], 'user_api_key': ''}
                
                # Try to decrypt first (new format)
                decrypted = decrypt_data(content, ENCRYPTION_KEY)
                if decrypted is not None:
                    # Ensure new schema with user_api_key field
                    if isinstance(decrypted, list):
                        return {'channels': decrypted, 'user_api_key': ''}
                    return decrypted
                
                # Fallback: Try loading as plain JSON (old format - migration)
                try:
                    plain_data = json.loads(content)
                    print("Migrating plain-text history to encrypted format...")
                    
                    # Backup original file
                    backup_file = HISTORY_FILE + ".backup"
                    shutil.copy2(HISTORY_FILE, backup_file)
                    print(f"Backup created: {backup_file}")
                    
                    # Convert to new schema and encrypt
                    if isinstance(plain_data, list):
                        new_data = {'channels': plain_data, 'user_api_key': ''}
                    else:
                        new_data = plain_data
                    
                    # Save encrypted version
                    encrypted_content = encrypt_data(new_data, ENCRYPTION_KEY)
                    with open(HISTORY_FILE, 'w') as f:
                        f.write(encrypted_content)
                    
                    print("Migration complete. History is now encrypted.")
                    return new_data
                except:
                    print("Failed to load history file")
                    return {'channels': [], 'user_api_key': ''}
            except Exception as e:
                print(f"Error loading history: {e}")
                return {'channels': [], 'user_api_key': ''}
        return {'channels': [], 'user_api_key': ''}

    def save_history_to_file(self):
        """Encrypts and saves current self.history_data to JSON"""
        try:
            # Ensure data is in new schema format
            if isinstance(self.history_data, list):
                data_to_save = {'channels': self.history_data, 'user_api_key': ''}
            else:
                data_to_save = self.history_data
            
            encrypted_content = encrypt_data(data_to_save, ENCRYPTION_KEY)
            with open(HISTORY_FILE, 'w') as f:
                f.write(encrypted_content)
        except Exception as e:
            print(f"Failed to save history: {e}")

    def update_history_list(self, channel_id, api_key):
        """Updates internal history list: removes duplicates, adds new to top, keeps max 5"""
        if not channel_id:
            return
        
        # Get channels list from history_data
        channels = self.history_data.get('channels', [])

        # Remove existing entry with same ID if exists
        channels = [item for item in channels if item['id'] != channel_id]
        
        # Insert at the beginning
        channels.insert(0, {'id': channel_id, 'key': api_key})
        
        # Keep only top 5
        channels = channels[:5]
        
        # Update history_data
        self.history_data['channels'] = channels
        
        # Save to disk
        self.save_history_to_file()
        
        # Refresh dropdown values dynamically
        history_ids = [item['id'] for item in channels]
        self.d1_combo['values'] = history_ids
        self.d2_combo['values'] = history_ids

    def create_device_section(self, title, row_idx):
        frame = ttk.LabelFrame(self.root, text=title, padding="10")
        frame.grid(row=row_idx, column=0, sticky="ew", padx=10, pady=5)
        
        # Grid config
        frame.columnconfigure(1, weight=1)

        # Channel ID (Combobox)
        ttk.Label(frame, text="Channel ID:").grid(row=0, column=0, sticky="w")
        
        channels = self.history_data.get('channels', [])
        history_ids = [item['id'] for item in channels]
        combo_id = ttk.Combobox(frame, values=history_ids)
        combo_id.grid(row=0, column=1, sticky="ew")

        # API Key (Entry with show="*")
        ttk.Label(frame, text="Read API Key:").grid(row=1, column=0, sticky="w")
        entry_key = ttk.Entry(frame, show="*") 
        entry_key.grid(row=1, column=1, sticky="ew")

        # Bind selection event to auto-fill API key
        def on_combobox_select(event):
            selected_id = combo_id.get()
            # Find matching key in history
            channels = self.history_data.get('channels', [])
            found = next((item for item in channels if item['id'] == selected_id), None)
            if found:
                entry_key.delete(0, tk.END)
                entry_key.insert(0, found['key'])

        combo_id.bind("<<ComboboxSelected>>", on_combobox_select)

        # Store references
        if title == "Device 1":
            self.d1_combo = combo_id
            self.d1_key = entry_key
        else:
            self.d2_combo = combo_id
            self.d2_key = entry_key

    def create_time_section(self, row_idx):
        frame = ttk.LabelFrame(self.root, text="Time Range (YYYY-MM-DD HH:MM:SS)", padding="10")
        frame.grid(row=row_idx, column=0, sticky="ew", padx=10, pady=5)
        frame.columnconfigure(1, weight=1)

        # Defaults
        now = datetime.now()
        yesterday = now - timedelta(days=1)
        
        fmt = "%Y-%m-%d %H:%M:%S"

        # Start Time
        ttk.Label(frame, text="Start Time:").grid(row=0, column=0, sticky="w")
        self.start_entry = ttk.Entry(frame)
        self.start_entry.insert(0, yesterday.strftime(fmt))
        self.start_entry.grid(row=0, column=1, sticky="ew")

        # End Time
        ttk.Label(frame, text="End Time:").grid(row=1, column=0, sticky="w")
        self.end_entry = ttk.Entry(frame)
        self.end_entry.insert(0, now.strftime(fmt))
        self.end_entry.grid(row=1, column=1, sticky="ew")

    def create_user_api_section(self, row_idx):
        """Section for ThingSpeak User Account API Key"""
        frame = ttk.LabelFrame(self.root, text="User Account API Key (for Channel Inventory)", padding="10")
        frame.grid(row=row_idx, column=0, sticky="ew", padx=10, pady=5)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="User API Key:").grid(row=0, column=0, sticky="w")
        self.user_api_entry = ttk.Entry(frame, show="*")
        self.user_api_entry.grid(row=0, column=1, sticky="ew", padx=(0, 5))
        
        # Pre-fill with stored value if exists
        if self.user_api_key:
            self.user_api_entry.insert(0, self.user_api_key)
        
        # Save button
        save_btn = ttk.Button(frame, text="Save", command=self.save_user_api_key, width=10)
        save_btn.grid(row=0, column=2, sticky="e")

    def save_user_api_key(self):
        """Save user API key to encrypted history"""
        user_key = self.user_api_entry.get().strip()
        self.user_api_key = user_key
        self.history_data['user_api_key'] = user_key
        self.save_history_to_file()
        messagebox.showinfo("Saved", "User API Key saved securely!")

    def sanitize_filename(self, text):
        return "".join([c if c.isalnum() or c in (' ', '-', '_') else '_' for c in text]).replace(' ', '_')

    def perform_single_download(self, channel_id, api_key, start_time, end_time, output_dir, device_name_context="Device"):
        """Helper to download a single channel's data - returns (filepath, device_name_context) or (None, device_name_context)"""
        if not channel_id:
            return None, device_name_context

        try:
            # 1. Fetch Metadata for Field Names
            meta_url = f"https://api.thingspeak.com/channels/{channel_id}/feeds.json"
            meta_params = {"results": 0}
            if api_key:
                meta_params["api_key"] = api_key
            
            meta_resp = requests.get(meta_url, params=meta_params, timeout=30)
            meta_resp.raise_for_status()
            
            meta_json = meta_resp.json()
            channel_info = meta_json.get('channel', {})
            channel_name = channel_info.get('name', f"Channel_{channel_id}")
            
            # Build Field Map
            field_map = {}
            for i in range(1, 9):
                key = f"field{i}"
                if key in channel_info:
                    field_map[key] = channel_info[key]

            # 2. Download CSV Data
            url = f"https://api.thingspeak.com/channels/{channel_id}/feeds.csv"
            params = {
                "start": start_time,
                "end": end_time
            }
            if api_key:
                params["api_key"] = api_key

            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()

            # 3. Process CSV to Rename Headers
            content = response.content.decode('utf-8')
            f_io = io.StringIO(content)
            reader = csv.reader(f_io)
            
            try:
                header = next(reader)
            except StopIteration:
                print(f"No data for {device_name_context} ID: {channel_id}")
                return None, device_name_context

            new_header = []
            for h in header:
                if h in field_map:
                    new_header.append(field_map[h])
                else:
                    new_header.append(h)
            
            # Simple filename: just device_name_context.csv
            safe_name = "".join(c for c in device_name_context if c.isalnum() or c in ('_', '-')).strip()
            filename = f"{safe_name}.csv"
            filepath = os.path.join(output_dir, filename)

            with open(filepath, 'w', newline='', encoding='utf-8') as out_f:
                writer = csv.writer(out_f)
                writer.writerow(new_header)
                writer.writerows(reader)
            
            return filepath, device_name_context

        except Exception as e:
            print(f"Error downloading {device_name_context} ({channel_id}): {e}")
            return None, device_name_context

    def download_data(self):
        # Gather inputs (From Combobox now)
        devices = [
            {"name": "Device 1", "id": self.d1_combo.get().strip(), "key": self.d1_key.get().strip()},
            {"name": "Device 2", "id": self.d2_combo.get().strip(), "key": self.d2_key.get().strip()},
        ]
        
        start_time = self.start_entry.get().strip()
        end_time = self.end_entry.get().strip()

        # Basic Validation
        if not start_time or not end_time:
            messagebox.showerror("Error", "Please specify both Start and End times.")
            return

        # Select output directory
        output_dir = filedialog.askdirectory(title="Select Output Folder")
        if not output_dir:
            return

        success_count = 0
        self.status_var.set("Downloading...")
        self.root.update()

        for device in devices:
            if not device["id"]:
                continue 

            # Update History with valid entries
            self.update_history_list(device["id"], device["key"])
            
            result_path, _ = self.perform_single_download(
                device["id"], device["key"], start_time, end_time, output_dir, device_name_context=device["name"]
            )
            
            if result_path:
                success_count += 1
            else:
                messagebox.showerror("Error", f"Failed to download {device['name']}.\nCheck console for details.")

        self.status_var.set(f"Completed! {success_count} files downloaded.")
        if success_count > 0:
            messagebox.showinfo("Success", f"Successfully downloaded {success_count} files to:\n{output_dir}")
        else:
             if any(d['id'] for d in devices):
                 messagebox.showwarning("Warning", "No files downloaded. Check console/logs.")

    def start_batch_thread(self):
        # 1. UI Inputs (Main Thread)
        start_time_str = self.start_entry.get().strip()
        end_time_str = self.end_entry.get().strip()
        
        if not start_time_str or not end_time_str:
             messagebox.showerror("Error", "Please specify Start and End times.")
             return

        # 2. File Dialogs (Main Thread - Critical for macOS)
        csv_path = filedialog.askopenfilename(title="Select CSV with Device Details", filetypes=[("CSV files", "*.csv")])
        if not csv_path:
            return

        # Validating/Parsing dates
        try:
            st_dt = date_parser.parse(start_time_str)
            en_dt = date_parser.parse(end_time_str)
            # Standardize for API usage
            s_api = st_dt.strftime("%Y-%m-%d %H:%M:%S")
            e_api = en_dt.strftime("%Y-%m-%d %H:%M:%S")
            
            # For Filename
            f_start = s_api.replace(":", "-").replace(" ", "_")
            f_end = e_api.replace(":", "-").replace(" ", "_")
        except Exception as e:
            messagebox.showerror("Date Error", f"Could not parse dates: {e}")
            return

        default_zip_name = f"downloaded_data_{f_start}_to_{f_end}.zip"
        zip_path = filedialog.asksaveasfilename(title="Save ZIP As", initialfile=default_zip_name, filetypes=[("ZIP files", "*.zip")])
        if not zip_path:
            return

        # 3. Disable UI and Start Thread
        self.csv_btn.config(state=tk.DISABLED)
        self.status_var.set("Starting batch process...")
        self.root.update()

        thread = threading.Thread(target=self.run_batch_process, args=(csv_path, zip_path, s_api, e_api))
        thread.daemon = True
        thread.start()

    def download_device_wrapper(self, dev, start_str, end_str, temp_dir):
        """Wrapper function for concurrent execution"""
        result_path, dev_name = self.perform_single_download(
            dev['id'], dev['key'], start_str, end_str, temp_dir, device_name_context=dev['num']
        )
        return (result_path, dev_name, dev)

    def run_batch_process(self, csv_path, zip_path, start_str, end_str):
        try:
             # CSV Parsing
            devices = []
            # 'utf-8-sig' handles handling BOM from Excel CSVs
            with open(csv_path, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                if reader.fieldnames:
                    # Clean headers (strip spaces)
                    reader.fieldnames = [name.strip() for name in reader.fieldnames]

                for row in reader:
                    # Match specific columns requested
                    c_id = row.get('Device ID')
                    r_key = row.get('Read Key')
                    d_num = row.get('Device Number')

                    # Fallbacks for flexibility
                    if not c_id: c_id = row.get('channel_id') or row.get('id')
                    if not r_key: r_key = row.get('api_key') or row.get('key')
                    if not d_num: d_num = row.get('device_number') or "Device"

                    if c_id:
                        devices.append({
                            'id': str(c_id).strip(),
                            'key': str(r_key).strip() if r_key else "",
                            'num': str(d_num).strip()
                        })
            
            if not devices:
                self.root.after(0, lambda: messagebox.showerror("Error", "No valid rows found.\nEnsure columns: 'Device ID', 'Read Key', 'Device Number' exist."))
                self.root.after(0, lambda: self.reset_ui_state("Failed: Invalid CSV"))
                return

            total = len(devices)
            
            # Create Temp Dir
            with tempfile.TemporaryDirectory() as temp_dir:
                files_to_zip = []
                completed = 0
                
                # Use ThreadPoolExecutor for concurrent downloads (max 4 concurrent)
                with ThreadPoolExecutor(max_workers=4) as executor:
                    # Submit all tasks
                    future_to_dev = {
                        executor.submit(self.download_device_wrapper, dev, start_str, end_str, temp_dir): dev 
                        for dev in devices
                    }
                    
                    # Process as they complete
                    for future in as_completed(future_to_dev):
                        completed += 1
                        dev = future_to_dev[future]
                        
                        try:
                            result_path, dev_name, dev_info = future.result()
                            
                            if result_path:
                                files_to_zip.append(result_path)
                                print(f"✓ Success: {dev_name}")
                            else:
                                print(f"✗ Failed: {dev_name}")
                            
                            # Update progress
                            msg = f"Progress: {completed}/{total} completed"
                            self.root.after(0, lambda m=msg: self.status_var.set(m))
                            
                        except Exception as e:
                            print(f"Error processing {dev['num']}: {e}")

                # Create Zip
                if files_to_zip:
                    self.root.after(0, lambda: self.status_var.set("Zipping files..."))
                    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                        for f in files_to_zip:
                            zf.write(f, os.path.basename(f))
                    
                    success_msg = f"Batch Completed.\nSaved {len(files_to_zip)}/{total} files to:\n{zip_path}"
                    self.root.after(0, lambda: messagebox.showinfo("Success", success_msg))
                    self.root.after(0, lambda: self.reset_ui_state("Batch Download Complete"))
                else:
                    self.root.after(0, lambda: messagebox.showwarning("Warning", "No files downloaded."))
                    self.root.after(0, lambda: self.reset_ui_state("Batch Failed"))

        except Exception as e:
            self.root.after(0, lambda e=e: messagebox.showerror("Process Error", str(e)))
            self.root.after(0, lambda: self.reset_ui_state("Error"))

    def reset_ui_state(self, status_msg):
        self.csv_btn.config(state=tk.NORMAL)
        self.status_var.set(status_msg)

    def fetch_all_channels_info(self, user_api_key):
        """Fetch all channels from ThingSpeak user account in a single request.

        Returns a tuple: (channels_info, warning_count)
        """
        try:
            # Single API call for all channels (faster, avoids per-channel auth failures)
            url = "https://api.thingspeak.com/channels.json"
            params = {"api_key": user_api_key}
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            payload = response.json()

            # Handle both possible response shapes:
            # 1) list of channels
            # 2) dict with key "channels"
            if isinstance(payload, list):
                channels_list = payload
            elif isinstance(payload, dict):
                channels_list = payload.get("channels", [])
            else:
                channels_list = []

            channels_info = []
            warning_count = 0
            
            for channel in channels_list:
                channel_id = channel.get('id')
                if not channel_id:
                    warning_count += 1
                    continue

                # Parse read/write keys when provided by ThingSpeak response
                read_key = ""
                write_key = ""
                for key_obj in channel.get("api_keys", []):
                    if key_obj.get("write_flag"):
                        write_key = key_obj.get("api_key", "")
                    else:
                        # Non-write key is typically read key
                        read_key = key_obj.get("api_key", read_key)

                # Number of entries: ThingSpeak generally provides last_entry_id
                number_of_entries = channel.get("last_entry_id", "")

                # Get actual last entry timestamp via API call
                last_update_timestamp = ""
                days_since_update = ""
                
                if number_of_entries and read_key:
                    # Channel has entries and we have a read key - fetch last entry timestamp
                    try:
                        feed_url = f"https://api.thingspeak.com/channels/{channel_id}/feeds/last.json"
                        feed_params = {"api_key": read_key}
                        feed_resp = requests.get(feed_url, params=feed_params, timeout=10)
                        feed_resp.raise_for_status()
                        feed_data = feed_resp.json()
                        last_update_timestamp = feed_data.get('created_at', '')
                        
                        # Calculate days since last entry
                        if last_update_timestamp:
                            try:
                                last_update = date_parser.parse(last_update_timestamp)
                                now = datetime.now(last_update.tzinfo) if last_update.tzinfo else datetime.now()
                                days_ago = (now - last_update).days
                                days_since_update = days_ago
                            except Exception as e:
                                print(f"Warning: Could not parse last entry timestamp for channel {channel_id}: {e}")
                    except Exception as e:
                        print(f"Warning: Could not fetch last entry for channel {channel_id}: {e}")
                        # Fallback to channel's updated_at or created_at
                        fallback_timestamp = channel.get('updated_at', '') or channel.get('created_at', '')
                        if fallback_timestamp:
                            last_update_timestamp = fallback_timestamp
                            try:
                                last_update = date_parser.parse(fallback_timestamp)
                                now = datetime.now(last_update.tzinfo) if last_update.tzinfo else datetime.now()
                                days_ago = (now - last_update).days
                                days_since_update = days_ago
                            except:
                                pass
                else:
                    # No entries or no read key - use channel's updated_at or created_at as fallback
                    fallback_timestamp = channel.get('updated_at', '') or channel.get('created_at', '')
                    if fallback_timestamp:
                        last_update_timestamp = fallback_timestamp
                        try:
                            last_update = date_parser.parse(fallback_timestamp)
                            now = datetime.now(last_update.tzinfo) if last_update.tzinfo else datetime.now()
                            days_ago = (now - last_update).days
                            days_since_update = days_ago
                        except Exception as e:
                            print(f"Warning: Could not parse timestamp for channel {channel_id}: {e}")

                info = {
                    'Channel Name': channel.get('name', ''),
                    'Channel ID': str(channel_id),
                    'Read API Key': read_key,
                    'Write API Key': write_key,
                    'Number of Entries': number_of_entries,
                    'Last Update Timestamp': last_update_timestamp,
                    'Days Since Last Update': days_since_update,
                    'Created At': channel.get('created_at', ''),
                    'Public Flag': channel.get('public_flag', ''),
                }

                channels_info.append(info)
            
            return channels_info, warning_count
            
        except Exception as e:
            print(f"Error fetching channels list: {e}")
            raise

    def export_channels_to_csv(self, channels_info, output_path):
        """Export channel information to CSV file"""
        try:
            if not channels_info:
                return False
            
            # Required columns first, then useful metadata
            fieldnames = [
                'Channel Name', 'Channel ID', 'Read API Key', 'Write API Key',
                'Number of Entries', 'Last Update Timestamp', 'Days Since Last Update',
                'Created At', 'Public Flag'
            ]
            
            with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(channels_info)
            
            return True
            
        except Exception as e:
            print(f"Error writing CSV: {e}")
            return False

    def run_channel_inventory_export(self, user_key, output_path):
        """Background worker for channel inventory export."""
        try:
            channels_info, warning_count = self.fetch_all_channels_info(user_key)

            if not channels_info:
                self.root.after(0, lambda: self.status_var.set("No channels found"))
                self.root.after(0, lambda: messagebox.showwarning("Warning", "No channels found or key has insufficient permissions."))
                return

            success = self.export_channels_to_csv(channels_info, output_path)

            if success:
                done_msg = f"Exported {len(channels_info)} channels"
                self.root.after(0, lambda m=done_msg: self.status_var.set(m))

                if warning_count > 0:
                    msg = (
                        f"Successfully exported {len(channels_info)} channels to:\n{output_path}\n\n"
                        f"Skipped {warning_count} incomplete channel records."
                    )
                else:
                    msg = f"Successfully exported {len(channels_info)} channels to:\n{output_path}"

                self.root.after(0, lambda m=msg: messagebox.showinfo("Success", m))
            else:
                self.root.after(0, lambda: self.status_var.set("Export failed"))
                self.root.after(0, lambda: messagebox.showerror("Error", "Failed to write CSV file."))

        except requests.HTTPError as e:
            code = e.response.status_code if e.response is not None else "Unknown"
            err_msg = f"Authentication/API error ({code}). Verify your User API Key."
            self.root.after(0, lambda m=err_msg: self.status_var.set("Export failed"))
            self.root.after(0, lambda m=err_msg: messagebox.showerror("API Error", m))
        except Exception as e:
            self.root.after(0, lambda: self.status_var.set("Export failed"))
            self.root.after(0, lambda e=e: messagebox.showerror("Error", f"Failed to export channel inventory:\n{e}"))
        finally:
            self.root.after(0, lambda: self.export_btn.config(state=tk.NORMAL))

    def export_channel_inventory(self):
        """Main function to export channel inventory to CSV"""
        user_key = self.user_api_entry.get().strip()
        
        if not user_key:
            messagebox.showerror("Error", "Please enter and save your User API Key first.")
            return
        
        # Show progress
        self.status_var.set("Fetching channel information...")
        self.export_btn.config(state=tk.DISABLED)
        self.root.update()

        # Ask for save location before background work
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        default_filename = f"thingspeak_channels_{timestamp}.csv"

        output_path = filedialog.asksaveasfilename(
            title="Save Channel Inventory As",
            initialfile=default_filename,
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )

        if not output_path:
            self.export_btn.config(state=tk.NORMAL)
            self.status_var.set("Export cancelled")
            return

        # Run export in background to keep UI responsive
        thread = threading.Thread(target=self.run_channel_inventory_export, args=(user_key, output_path), daemon=True)
        thread.start()


if __name__ == "__main__":
    root = tk.Tk()
    root.columnconfigure(0, weight=1)
    app = ThingSpeakDownloaderApp(root)
    root.mainloop()
