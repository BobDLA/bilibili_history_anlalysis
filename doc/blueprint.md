# Bilibili Analysis Tool Blueprint

## 1. Project Overview
**Goal**: Provide a local tool to synchronize, store, and analyze Bilibili user watch history.
**Core Value**: allow users to own their data and gain insights into their viewing habits (total time, top creators, interests) which are not detailed in the official app.

## 2. Architecture

### 2.1 Component Diagram
```mermaid
graph TD
    CLI[main.py (CLI Layer)]
    API[src/api.py (Bilibili Client)]
    DB[src/db.py (Database Manager)]
    SQLite[(SQLite DB)]

    CLI -->|Login/Sync| API
    CLI -->|Fetch Stats| DB
    API -->|Raw History Data| DB
    DB -->|Persist/Query| SQLite
```

### 2.2 Modules

#### `main.py` (Entry Point)
- Handles Argument Parsing (`argparse`).
- Dispatches commands: `login`, `sync`, `report`, `analyze`.
- Formats output for the user.

#### `src/api.py` (Data Acquisition)
- **Class**: `BilibiliClient`
- **Responsibilities**:
    - Manage Authentication (`login_v2` QrCode).
    - Save/Load Access Tokens (`credential.json`).
    - Fetch History Data (`user.get_self_history_new`).
- **Key Methods**:
    - `login_qrcode()`: Interactive login flow.
    - `fetch_history()`: Generator yielding history items with pagination handling.

#### `src/db.py` (Data Persistence)
- **Class**: `DatabaseManager`
- **Responsibilities**:
    - Manage SQLite connection (`bilibili_history.db`).
    - Schema migration (create table).
    - Data ingestion (UPSERT on `bvid`).
    - Analytical queries (aggregations).
- **Schema**:
    - Table: `history`
    - Key Columns: `bvid` (PK), `title`, `view_at`, `progress`, `duration`, `author_name`.

## 3. Data Flow

### 3.1 Sync Flow
1. User runs `main.py sync`.
2. `BilibiliClient` authenticates.
3. `BilibiliClient` fetches history page by page.
4. `cmd_sync` iterates items.
5. Check if local DB already has the item with same `view_at` (Incremental Sync optimization).
6. `DatabaseManager` upserts item into SQLite.

### 3.2 Analysis Flow
1. User runs `main.py report` or `analyze`.
2. `DatabaseManager` executes SQL aggregations (Sum duration, count videos, group by author).
3. `main.py` formats the result into a readable text report.

## 4. Future Roadmap
- [ ] Export to CSV/Excel.
- [ ] Visualize data (Charts).
- [ ] Auto-sync scheduling.
