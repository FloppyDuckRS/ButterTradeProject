# 🧈 ButterTrade Pro - Docker Setup

## Quick Start (Docker Desktop)

### Prerequisites
1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/)
2. Make sure Docker Desktop is running (whale icon in system tray)

### Setup

1. **Create a folder** on your computer, e.g., `C:\ButterTrade` or `~/buttertrade`

2. **Copy these files** into that folder:
   ```
   buttertrade/
   ├── Dockerfile
   ├── docker-compose.yml
   ├── requirements.txt
   ├── app.py
   ├── data_engine.py
   └── analysis_engine.py
   ```

3. **Open terminal/command prompt** in that folder:
   - Windows: Right-click in folder → "Open in Terminal"
   - Mac: Right-click folder → "New Terminal at Folder"

4. **Build and run:**
   ```bash
   docker-compose up -d
   ```

5. **Open your browser:**
   ```
   http://localhost:8501
   ```

That's it! 🎉

---

## Commands Cheat Sheet

| Action | Command |
|--------|---------|
| Start app | `docker-compose up -d` |
| Stop app | `docker-compose down` |
| View logs | `docker-compose logs -f` |
| Restart | `docker-compose restart` |
| Rebuild (after code changes) | `docker-compose up -d --build` |

---

## Live Code Editing

The `docker-compose.yml` is configured to mount your local files. This means:

- Edit `app.py` locally
- Save the file
- Refresh browser (Streamlit auto-reloads!)

No rebuild needed for most changes.

---

## Docker Desktop GUI

You can also manage the container through Docker Desktop:

1. Open Docker Desktop
2. Go to "Containers" tab
3. Find `buttertrade-pro`
4. Click to view logs, stop, restart, etc.

---

## Troubleshooting

### Port already in use
```bash
# Change the port in docker-compose.yml from 8501 to something else
ports:
  - "8502:8501"  # Access at localhost:8502
```

### Container won't start
```bash
# Check logs
docker-compose logs

# Rebuild from scratch
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

### Changes not showing
```bash
# Force rebuild
docker-compose up -d --build
```

---

## For v8.0 (AI Integration)

When we add Claude API:

1. Get your API key from [console.anthropic.com](https://console.anthropic.com)

2. Add to `docker-compose.yml`:
   ```yaml
   environment:
     - ANTHROPIC_API_KEY=sk-ant-your-key-here
   ```

3. Rebuild:
   ```bash
   docker-compose up -d --build
   ```

---

## System Requirements

- **RAM:** 2GB minimum, 4GB recommended
- **Disk:** ~500MB for image + dependencies
- **OS:** Windows 10/11, macOS, Linux

---

Happy Trading! 🧈📈
