## GitHub Image Host

![alt text](https://img.shields.io/badge/language-python-blue?style=flat-square&logo=python)
![alt text](https://img.shields.io/badge/dependency-pyyaml-blue?style=flat-square&logo=pypi)
![alt text](https://img.shields.io/badge/GitHub-gray?style=flat-square&logo=github)

### Image hosting in a GitHub repository with direct raw links

Image hosting in a GitHub repository with direct raw links in the format:
`https://raw.githubusercontent.com/OWNER/REPO/refs/heads/main/file.jpg`.


--------------------

**Requirements:**
- `pip install pyyaml`

----------------

🌀 **Default Webserver credentials**

Access token is stored in `config.yml` only as a SHA-256 hash. Generate the hash with:

```bash
python main.py --hash-token
```

Default server address: `http://127.0.0.1:8080`

-----------------

🎯 **Usage**

```bash
python -m pip install -r requirements.txt
python main.py --hash-token        # hash access token -> config.yml
# create a GitHub PAT (Contents: Read and write on your repository)
# and write it to github.token, repository to github.repo
python main.py --check             # check repository access
python main.py                     # server + web interface
```

API examples with curl:

```bash
curl -X POST http://127.0.0.1:8080/api/upload \
  -H "Authorization: Bearer YOUR_TOKEN" -F "image=@photo.jpg"
# -> 202 {"job_id": "...", "status": "queued"}

curl http://127.0.0.1:8080/api/jobs/JOB_ID -H "Authorization: Bearer YOUR_TOKEN"
# -> {"status": "done", "url": "https://raw.githubusercontent.com/...", ...}
```

---------------------

🧙 **Config Wizard**

Instead of editing `config.yml` manually, run the setup wizard:

```bash
python config_wizard.py
```

The wizard will ask you to:
1. Choose language (Russian or English).
2. Set server host, port, endpoint and web directory.
3. Set access token (it will be saved as SHA-256 hash).
4. Configure security limits (session TTL, upload size, auth attempts, etc.).
5. Enter GitHub PAT, repository, branch, folder and filename mode.
6. Set UI title, icon and favicon sources.

After finishing, `config.yml` will be created automatically.

------------------------

🔧 **Configuration**

Edit the `config.yml` file:

```yaml
server:
  host: 127.0.0.1
  port: 8080
  endpoint: /uploader
  web_dir: ./web
  secure_cookies: false

security:
  access_token_sha256: ""
  session_ttl_hours: 12
  remember_ttl_days: 30
  sessions_file: ./data/sessions.json
  max_upload_mb: 10
  auth_attempts_per_minute: 5
  max_pending_jobs: 20

github:
  token: ""
  repo: ""
  branch: main
  folder: ""
  filename_mode: original

ui:
  title: "Best photo hosting"
  icon:
    source: "url"
    value: "https://cdn.simpleicons.org/webpack"
  favicon:
    source: "url"
    value: "https://unpkg.com/simple-icons@16.40.0/icons/imagetoolbox.svg"
```

**🔒 Security**

- Access token is stored in config only as SHA-256 hash.
- GitHub PAT lives only on the server and is never sent to clients.
- Persistent sessions (JSON, atomic write), HttpOnly + SameSite=Strict cookie, CSRF token, auth rate limit, strict CSP, output via textContent only, sanitized filenames.
- Easter egg: SQLi/XSS patterns replace the form with a rickroll GIF (detector on client and server; entertainment, not protection).

---------------------

**⚙️ Systemd daemon**

Create a systemd daemon to run the service.

- Create systemd daemon `sudo nano /etc/systemd/system/imagehost.service`
```ini
[Unit]
Description=GitHub Image Host
After=default.target

[Service]
User=your_user
Restart=on-abort
WorkingDirectory=/path/to/GitHubImageHost/
ExecStart=/path/to/GitHubImageHost/./main.py

[Install]
WantedBy=default.target
```

- Reload systemd `systemctl daemon-reload`
- Run service `service imagehost start` or `sudo systemctl start imagehost.service`

---------------------
