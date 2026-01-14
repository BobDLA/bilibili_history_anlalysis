# Bilibili History Analysis Tool

A local CLI tool to synchronize and analyze your Bilibili watch history. 

This tool allows you to:
1.  **Login** securely via QR Code.
2.  **Sync** your watch history to a local SQLite database.
3.  **Generate Reports** on your viewing habits (Total duration, completion rates).
4.  **Analyze** your top interests and creators.

## Installation

1.  **Clone the repository** (or download the source code).
2.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

## Usage


### 0. Login
First, you need to log in using your Bilibili account. This saves your session cookies locally to `data/credential.json`.

```bash
python main.py login
```
Follow the instructions to scan the QR code with your Bilibili App.

### 1. Drive by the agent
use slash command /analyze_history date start end to analyze your history.

or command step by step


### 2. Sync History
Synchronize your history from Bilibili servers to your local database (`data/bilibili_history.db`).

```bash
python main.py sync
```
*Note: The first sync may take some time depending on how much history you have. Subsequent syncs support incremental updates.*

### 3. Generate Report
View a summary of your watch history, including total stats and recent videos.

```bash
# Report for all time
python main.py report

# Report for specific date range
python main.py report --start 2024-01-01 --end 2024-01-31
```

### 4. Analyze Interests
Deep dive into your interests, showing top 20 UP hosts you watch and significant videos.

```bash
python main.py analyze

# Analyze specific month
python main.py analyze --start 2024-01-01 --end 2024-01-31
```

## Project Structure

- `main.py`: Command-line interface entry point.
- `src/api.py`: API client handling Bilibili login and data fetching.
- `src/db.py`: Database routines for storing and querying history.
- `data/`: Directory where credentials and the SQLite database are stored.
- `blueprint.md`: Architecture and design documentation.
