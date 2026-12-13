# Putting the API on PythonAnywhere

These steps follow the instructor's PythonAnywhere how-to. Replace `USERNAME` with your PythonAnywhere username everywhere it appears.

## One-time setup

1. Create a free **Beginner** account at pythonanywhere.com, then click the confirmation link in the email.
2. Log in with your **username**, not your email address. Go to **Account → API Token** and create a token.
3. Open **Consoles → Bash** and run:

```bash
pip install --upgrade pythonanywhere
mkdir -p ~/my_fastapi ~/.virtualenvs
python3.10 -m venv ~/.virtualenvs/my_venv
~/.virtualenvs/my_venv/bin/pip install "uvicorn[standard]" fastapi
```

pip may print a warning about typing-extensions. You can ignore it.

4. Open the **Files** tab and go to `/home/USERNAME/my_fastapi/`. Upload `api/main.py` and `acc.db` there.
5. Check that the database arrived whole. It should be a few MB, not 0 bytes:

```bash
ls -lh ~/my_fastapi/acc.db
```

6. Create the website. Leave `${DOMAIN_SOCKET}` exactly as written:

```bash
pa website create --domain USERNAME.pythonanywhere.com --command '/home/USERNAME/.virtualenvs/my_venv/bin/uvicorn --app-dir /home/USERNAME/my_fastapi --uds ${DOMAIN_SOCKET} main:app'
```

7. Open `https://USERNAME.pythonanywhere.com/docs` and try all five routes.

## After every new acc.db or code change

Upload the new file to `~/my_fastapi/` and reload the site:

```bash
pa website reload --domain USERNAME.pythonanywhere.com
```

## If something breaks

- If every route says **"acc.db is missing or empty"** or **"no such table"**, the upload is 0 bytes or missing. Upload it again and reload.
- If the page didn't change after an edit, you forgot to reload.
- Read the error log at `/var/log/USERNAME.pythonanywhere.com.error.log`.

## Quick check from any computer

```bash
curl https://USERNAME.pythonanywhere.com/teams/virginia
curl "https://USERNAME.pythonanywhere.com/leaders?stat=dunks"   # should be a 400
```
