# ThingSpeak Data Downloader

A GUI tool to download data from ThingSpeak channels as CSV files with secure API key storage and channel inventory export capabilities.

## Features

- Download data from individual ThingSpeak channels
- Batch download from multiple channels using CSV input
- Export channel inventory with metadata (channel names, IDs, field mappings, etc.)
- Secure encrypted storage of API keys
- Automatic history tracking of recently used channels

## Prerequisites

- Python 3.x
- `requests` library
- `python-dateutil` library
- `python-dotenv` library
- `cryptography` library

## Installation

1. Open a terminal/command prompt.
2. Navigate to this folder.
3. Install the required libraries:
   ```bash
   pip install -r requirements.txt
   ```
4. Optional: copy `.env.example` to `.env` if you want to provide values manually before first run. Otherwise, the app will generate `.env` automatically.

## Security Features

### Encrypted API Key Storage

All API keys (both channel read keys and user account keys) are encrypted before being saved to disk using Fernet symmetric encryption from the `cryptography` library.

**First Run:**
- On first launch, the app automatically generates an encryption key and saves it to a `.env` file
- Your existing `history.json` file (if any) will be automatically backed up to `history.json.backup` and migrated to encrypted format

**Important Security Notes:**
- The `.env` file contains your encryption key and should **never** be committed to version control
- The `.gitignore` file is pre-configured to exclude sensitive files
- If you lose your `.env` file, you'll need to re-enter all API keys

## Usage

### Manual Download (Two Devices)
1. Run the script:
   ```bash
   python app.py
   ```
2. Enter the **Channel ID** and **Read API Key** for your two devices.
3. Edit the **Start Time** and **End Time** if needed (Defaults to the last 24 hours).
4. Click **Download Data**.
5. Select a folder to save the .csv files.

### Batch Download (CSV)
1. Prepare a CSV file containing your devices.
   - The CSV **must** have a header row.
   - **Recommended Columns**: `Device Number`, `Read Key`, `Device ID`. (The app also supports standard names like `channel_id`, `api_key`).
   - Example CSV content:
     ```csv
      Device Number,Read Key,Device ID
      airqo_g5424,YOUR_READ_KEY_1,2830720
      airqo_g5425,YOUR_READ_KEY_2,2830723
      ```
2. In the app, verify the **Start Time** and **End Time**.
3. Click **Load ID CSV & Download Zip**.
4. Select your CSV file.
5. Select where to save the resulting ZIP file.
   - All downloaded data will be zipped into a single archive.
   - Files inside the ZIP will be named using the Device Number (e.g., `airqo_g5424_2830720.csv`).

### Export Channel Inventory

Export a comprehensive list of all channels in your ThingSpeak account to a CSV file.

1. **Set Up User API Key** (one-time setup):
   - In the "User Account API Key" section, enter your ThingSpeak User API Key
   - Click **Save** to store it securely (encrypted)
   - **Note**: This is different from channel read keys. Get it from your ThingSpeak account settings.

2. **Export Channels**:
   - Click **Export Channel Inventory**
   - The app will fetch information for all channels in your account
   - Choose where to save the CSV file
   - The exported CSV contains:
     - Channel Name
     - Channel ID
     - Description
     - Location (Latitude/Longitude)
     - Created/Updated timestamps
     - Last Entry ID
     - Field mappings (Field1-8)
     - Public flag
     - Channel URL

This feature is useful for:
- Documenting all your ThingSpeak channels
- Backing up channel configuration
- Quickly viewing field mappings across multiple channels
- Auditing your ThingSpeak setup
