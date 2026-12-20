# Local Setup (Native, No Docker)

Local development requires only three native tools:
- **Node.js (LTS)** (v22 or v24)
- **Python (latest stable)** (3.12+; tested on 3.14)
- **MySQL 8.4 LTS**

No Docker, Redis, or MinIO is required.

---

## 1. Install prerequisites

### Windows (PowerShell with winget)
```powershell
winget install OpenJS.NodeJS.LTS
winget install Python.Python.3.14
winget install Oracle.MySQL
```
Open a new PowerShell window after installing, then verify:
```powershell
node -v
python --version
mysql --version
```
(If `mysql` is not in PATH, add `C:\Program Files\MySQL\MySQL Server 8.4\bin` to your user PATH.)

### macOS (Homebrew)
```bash
brew install node python@3.14 mysql@8.4
brew services start mysql@8.4
echo 'export PATH="$(brew --prefix mysql@8.4)/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
mysql_secure_installation
```

### Linux (Ubuntu / Debian)
```bash
# Node.js LTS
curl -fsSL https://deb.nodesource.com/setup_lts.x | sudo -E bash -
sudo apt-get install -y nodejs

# Python (latest stable available via apt or deadsnakes PPA)
sudo apt-get install -y python3 python3-venv python3-pip

# MySQL 8.4 (using Oracle MySQL APT repo)
# Download mysql-apt-config from https://dev.mysql.com/downloads/repo/apt/
sudo apt-get update && sudo apt-get install -y mysql-server
sudo systemctl enable --now mysql
sudo mysql_secure_installation
```

---

## 2. Create database and least-privilege app user

Connect as `root`:
```bash
mysql -u root -p
```

Run this SQL (replace `change-me` with a strong password):
```sql
CREATE DATABASE backdrop
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER 'backdrop_app'@'localhost' IDENTIFIED BY 'change-me';

-- Least-privilege runtime permissions (no DROP, no GRANT, no FILE, no SUPER)
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES
  ON backdrop.* TO 'backdrop_app'@'localhost';

FLUSH PRIVILEGES;
```

> Note: `CREATE`, `ALTER`, `INDEX`, `REFERENCES` are included so Alembic migrations can run during local development. In production, use a separate migration user for schema changes and restrict `backdrop_app` to `SELECT, INSERT, UPDATE, DELETE`.

---

## 3. Configure `.env`

Copy `.env.example` to `.env` in the repository root:
- Windows: `copy .env.example .env`
- macOS/Linux: `cp .env.example .env`

Fill at least:
- `MYSQL_HOST=localhost`
- `MYSQL_DATABASE=backdrop`
- `MYSQL_USER=backdrop_app`
- `MYSQL_PASSWORD=<your password>`
- `JWT_SECRET`, `JWT_REFRESH_SECRET`, `MEDIA_SIGNING_SECRET` (long random values)
- `MEDIA_STORAGE_DRIVER=local`
- `MEDIA_LOCAL_ROOT=../media-storage` (outside the git repository)

---

## 4. Automated setup

### Windows
```powershell
.\scripts\setup.ps1
```

### macOS / Linux
```bash
chmod +x scripts/*.sh
./scripts/setup.sh
```

What setup does:
1. Copies `.env.example` to `.env` if missing.
2. Creates `api/.venv` and installs pinned Python dev dependencies.
3. Creates the local media directory (`../media-storage` by default).
4. Runs `npm install` in `/web`.
5. Runs `alembic upgrade head` against local MySQL.
6. Runs `python scripts/seed.py` (idempotent default collections).

---

## 5. Run manually (if preferred)

### Backend (`/api`)
```bash
cd api
# Activate venv:
#   Windows: .venv\Scripts\activate
#   macOS/Linux: source .venv/bin/activate
alembic upgrade head
python scripts/seed.py
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend (`/web`)
```bash
cd web
npm run dev
```

Or run both together with:
- Windows: `.\scripts\dev.ps1`
- macOS/Linux: `./scripts/dev.sh`

---

## 6. Verify everything works
- API health: `http://127.0.0.1:8000/api/v1/health` (expect `{"status":"ok","database":"ok","storage_driver":"local",...}`)
- API docs (dev only): `http://127.0.0.1:8000/docs`
- Web app: `http://localhost:3000`
- Tables in MySQL: `mysql -u backdrop_app -p -e "SHOW TABLES FROM backdrop;"`
- Tests & checks:
  - In `/api`: `ruff check app tests scripts alembic/env.py`, `mypy app`, `pytest`
  - In `/web`: `npm run lint`, `npm run typecheck`, `npm run build`
