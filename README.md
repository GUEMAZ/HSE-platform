# HSE Management Platform V9.9

Observation, inspection, corrective-action, PTW, training, man-hours/LTI and accident tracking.
Data is stored in **MySQL on your own laptop**. Users log in from any device through the server.

## Files
| File | Purpose |
|---|---|
| `index.html` | The application (one page, works offline for local use) |
| `hse_server.py` | Server: login, MySQL storage, per-user data filtering |
| `server_config.example.json` | Template for your MySQL settings |
| `requirements.txt` | Python package list (`pymysql`) |
| `start_server.bat` / `start_server.sh` | Start the server (Windows / Linux, macOS) |
| `start_tunnel.bat` | Start the free internet tunnel (cloudflared, stable http2 mode) |
| `config.json` | Address of your server, used when the page is hosted on GitHub Pages |

## 1. Publish on GitHub
1. Create a new repository (for example `hse-platform`). Use **Public** if you want free GitHub Pages.
   The repository holds no passwords or data: `server_config.json` and `backups/` are excluded by `.gitignore`.
2. Upload every file of this folder (including `.gitignore` and `.nojekyll`) or run:
   ```
   git init
   git add .
   git commit -m "HSE platform V9.9"
   git branch -M main
   git remote add origin https://github.com/YOUR-NAME/hse-platform.git
   git push -u origin main
   ```
3. Optional page link: **Settings > Pages > Deploy from a branch > main / (root) > Save**.
   Your link will be `https://YOUR-NAME.github.io/hse-platform/`.

## 2. Run the server on your laptop (Python and MySQL already installed)
1. Download or clone the repository on the laptop.
2. Double-click `start_server.bat`. The first time it creates `server_config.json`.
   Open it and set your MySQL `user` and `password` (database `hse` is created automatically), then start again.
3. Open http://localhost:8000 and log in as **admin / admin123** first. This creates the data in MySQL.
   Click **Change password** at once. Then create users under **Users & Permissions**.

## 3. Let users connect from anywhere
1. Install `cloudflared` (developers.cloudflare.com) and double-click `start_tunnel.bat`.
   It prints an address like `https://something.trycloudflare.com`.
2. Choose one way to share:
   - **Share the tunnel address directly.** Nothing else to do.
   - **Share your GitHub Pages link.** Edit `config.json` on GitHub and put the tunnel address in it:
     `{"server": "https://something.trycloudflare.com"}`. Commit. The Pages link then connects to your laptop.
3. The free tunnel address changes each time you restart it. Update `config.json` (or send the new address),
   or create a free Cloudflare account for a permanent address.
4. The laptop, the server window and the tunnel window must stay open while people use the system.
   If the server is off, the login page says "Cannot reach the HSE server".

## Who sees what
The server sends each user only his own records and account. The administrator receives everything,
including public submissions made without login. Passwords are checked on the server.
Section access (None / View / Edit) is set per user under **Users & Permissions**.

## Backups
`backups/hse_DATE.json` is written automatically. You can also use `mysqldump hse > hse.sql`.
