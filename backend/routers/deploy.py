"""
Deploy / Publish router — SSH/SFTP file management for remote web servers.
Handles IPv4 and IPv6 targets.
"""
import asyncio
import html
import io
import os
import posixpath
import stat
from concurrent.futures import ThreadPoolExecutor
from typing import Optional
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
import paramiko

from backend.db import get_db

router = APIRouter()
_executor = ThreadPoolExecutor(max_workers=4)


# ── SSH helpers ────────────────────────────────────────────────────────────────

# The only ciphers and MACs a connection offers. Paramiko's defaults add CBC-mode AES, 3DES and SHA-1
# and MD5 MACs, kept for servers from before about 2012; OpenSSH has offered these since 5.9 (2011).
# An allowlist, so a Paramiko upgrade can't add a weak one back.
# Key exchange, host-key and signature algorithms stay Paramiko's own, already all SHA-2 or better
# (tests/test_deploy_security.py checks that on every upgrade).
SSH_CIPHERS = ("aes128-ctr", "aes192-ctr", "aes256-ctr", "aes128-gcm@openssh.com", "aes256-gcm@openssh.com")
SSH_MACS = ("hmac-sha2-256", "hmac-sha2-512", "hmac-sha2-256-etm@openssh.com", "hmac-sha2-512-etm@openssh.com")
SSH_RSA_MIN_BITS = 2048
SSH_ECDSA_MIN_BITS = 256


def _validate_trusted_host_keys(ssh: paramiko.SSHClient, host_key_alias: str) -> None:
    """Reject weak or unreviewed trusted host keys before authenticating to the host."""
    keyrings = (ssh._system_host_keys, ssh._host_keys)
    trusted = []
    for keyring in keyrings:
        keys = keyring.lookup(host_key_alias)
        if keys:
            trusted.extend(keys.values())

    for key in trusted:
        key_type = key.get_name()
        bits = key.get_bits()
        if key_type == "ssh-rsa":
            acceptable = bits >= SSH_RSA_MIN_BITS
        elif key_type == "ssh-ed25519":
            acceptable = bits >= 256
        elif key_type in {
            "ecdsa-sha2-nistp256",
            "ecdsa-sha2-nistp384",
            "ecdsa-sha2-nistp521",
        }:
            acceptable = bits >= SSH_ECDSA_MIN_BITS
        else:
            # Unknown/future key types require an explicit security review.
            acceptable = False
        if not acceptable:
            raise paramiko.SSHException(
                f"Refusing SSH host key {key_type} with {bits} bits; "
                "the trusted host key does not meet the minimum strength policy"
            )


def _disabled_algorithms() -> dict:
    return {
        "ciphers": [c for c in paramiko.Transport._preferred_ciphers if c not in SSH_CIPHERS],
        "macs": [m for m in paramiko.Transport._preferred_macs if m not in SSH_MACS],
    }


def _open_sftp(target: dict) -> tuple[paramiko.SSHClient, paramiko.SFTPClient]:
    """Open an SSH connection and return (SSHClient, SFTPClient) for the given target."""
    ssh = paramiko.SSHClient()
    ssh.load_system_host_keys()
    ssh.set_missing_host_key_policy(paramiko.RejectPolicy())

    host = target["host"].strip()
    # Strip IPv6 brackets if present ([::1] → ::1)
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]

    kwargs: dict = {
        "hostname": host,
        "port": int(target.get("port", 22)),
        "username": target.get("username", "root"),
        "timeout": 12,
        "disabled_algorithms": _disabled_algorithms(),
        # Only the key or password saved for this target. Paramiko otherwise also offers the server
        # every key in the owner's SSH agent and ~/.ssh, even when a password is set.
        "allow_agent": False,
        "look_for_keys": False,
    }
    port = kwargs["port"]
    host_key_alias = host if port == 22 else f"[{host}]:{port}"
    key_path = os.path.expanduser(target.get("ssh_key_path") or "")
    if key_path and os.path.exists(key_path):
        kwargs["key_filename"] = key_path
        if target.get("password"):
            kwargs["passphrase"] = target["password"]  # unlocks the key here; never sent to the server
    elif target.get("password"):
        kwargs["password"] = target["password"]
    else:
        ssh.close()
        raise HTTPException(400, f"SSH key file not found: {target['ssh_key_path']}" if key_path else
                            "This server has no SSH key path or password. Edit it and add one.")

    try:
        _validate_trusted_host_keys(ssh, host_key_alias)
        ssh.connect(**kwargs)
        return ssh, ssh.open_sftp()
    except Exception:
        ssh.close()
        raise


def _run(fn):
    """Run a blocking function in the thread pool."""
    return asyncio.get_event_loop().run_in_executor(_executor, fn)


def _safe_path(web_root: str, path: str) -> str:
    """Ensure path stays within web_root."""
    if not web_root.startswith("/") or "\\" in web_root or "\x00" in web_root:
        raise HTTPException(400, "Web root must be an absolute POSIX path")
    root = posixpath.normpath(web_root)
    # POSIX permits implementation-defined // roots; normalize consistently.
    root = "/" + root.lstrip("/")
    if "\\" in path or "\x00" in path:
        raise HTTPException(403, "Invalid remote path")
    candidate = path if path.startswith("/") else posixpath.join(root, path)
    norm = "/" + posixpath.normpath(candidate).lstrip("/")
    if root != "/" and norm != root and not norm.startswith(root + "/"):
        raise HTTPException(403, "Path is outside web root")
    return norm


def _resolve_remote(sftp: paramiko.SFTPClient, web_root: str, path: str, follow_last: bool = True) -> str:
    """The real remote path for a `_safe_path` result, refused if a symlink leads outside web_root.

    Follows links one at a time rather than asking the server for the real path, because some servers
    answer that from the text alone. Parts that don't exist yet are kept as they are. `follow_last=False`
    leaves the last part alone, for deleting a link itself. A link that leaves the root and comes back is
    refused too. Someone who can already write on the server could still swap a link in after this check.
    """
    lexical_root = _safe_path(web_root, web_root)
    try:
        root = sftp.normalize(lexical_root)
    except FileNotFoundError:
        root = lexical_root  # an upload creates it
    if root == "/":
        return path

    def below(target: str, base: str) -> Optional[list[str]]:
        base = base.rstrip("/")
        return target[len(base):].split("/") if target == base or target.startswith(base + "/") else None

    outside = HTTPException(403, "A link on the server leads outside the web root")
    parts = below(path, lexical_root)
    if parts is None:
        raise outside
    current, links = root, 0
    while parts:
        part = parts.pop(0)
        if part in ("", "."):
            continue
        if part == "..":
            if current == root:
                raise outside
            current = posixpath.dirname(current)
            continue
        candidate = current + "/" + part
        if parts or follow_last:
            try:
                is_link = stat.S_ISLNK(sftp.lstat(candidate).st_mode or 0)
            except FileNotFoundError:
                is_link = False
            if is_link:
                links += 1
                target = sftp.readlink(candidate)
                if not target or links > 40:
                    raise outside
                if target.startswith("/"):
                    inside = below(target, root)
                    if inside is None:
                        inside = below(target, lexical_root)
                    if inside is None:
                        raise outside
                    current, parts = root, inside + parts
                else:
                    parts = target.split("/") + parts
                continue
        current = candidate
    return current


def _safe_media_url(url: str) -> str:
    """An http(s) or relative address, or a 400. Anything else could run code on the published page."""
    url = url.strip()
    try:
        allowed = urlsplit(url).scheme.lower() in ("", "http", "https")
    except ValueError:
        allowed = False
    # Browsers drop tabs and newlines inside an address, so "java\nscript:" would read as a scheme.
    if not allowed or any(ord(char) < 32 or ord(char) == 127 for char in url):
        raise HTTPException(400, "Media URL must start with http:// or https://, or be a path on your site")
    return url


def _safe_filename(filename: str) -> str:
    if filename in ("", ".", "..") or any(char in filename for char in "/\\\x00"):
        raise HTTPException(400, "Filename must be a single file name")
    return filename


def _public_url(target: dict, remote_path: str) -> str:
    """Build the public HTTP URL for a remote file, using public_url base or IPv6 fallback."""
    pub = (target.get("public_url") or "").rstrip("/")
    root = target["web_root"].rstrip("/")
    rel = remote_path[len(root):]  # e.g. /subdir/file.png
    if pub:
        return pub + rel
    # IPv6 fallback
    host = target["host"]
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    return f"http://{host}{rel}"


# ── Pydantic models ────────────────────────────────────────────────────────────

class TargetIn(BaseModel):
    name: str
    host: str
    port: int = 22
    username: str = "root"
    ssh_key_path: Optional[str] = None
    password: Optional[str] = None
    web_root: str = "/var/www/html"
    public_url: str = ""


# ── CRUD ──────────────────────────────────────────────────────────────────────

@router.get("/targets")
async def list_targets(db=Depends(get_db)):
    """GET /targets — list all SFTP deployment targets; passwords are masked."""
    async with db.execute("SELECT * FROM deploy_targets ORDER BY name") as cur:
        rows = await cur.fetchall()
    # Never return passwords in list
    results = []
    for r in rows:
        d = dict(r)
        d["password"] = "••••" if d.get("password") else ""
        results.append(d)
    return results


@router.post("/targets")
async def create_target(t: TargetIn, db=Depends(get_db)):
    """POST /targets — create a new SFTP deployment target and return its id."""
    await db.execute(
        """INSERT INTO deploy_targets
           (name, host, port, username, ssh_key_path, password, web_root, public_url)
           VALUES (?,?,?,?,?,?,?,?)""",
        (t.name, t.host, t.port, t.username, t.ssh_key_path, t.password, t.web_root, t.public_url),
    )
    await db.commit()
    async with db.execute("SELECT last_insert_rowid() as id") as cur:
        row = await cur.fetchone()
    return {"id": row["id"], **t.model_dump(exclude={"password"})}


@router.patch("/targets/{tid}")
async def update_target(tid: int, t: TargetIn, db=Depends(get_db)):
    """PATCH /targets/{tid} — update a target; skips password if the masked placeholder is sent."""
    # Don't overwrite password if the placeholder was sent
    if t.password and t.password.startswith("•"):
        await db.execute(
            """UPDATE deploy_targets SET name=?,host=?,port=?,username=?,
               ssh_key_path=?,web_root=?,public_url=? WHERE id=?""",
            (t.name, t.host, t.port, t.username, t.ssh_key_path, t.web_root, t.public_url, tid),
        )
    else:
        await db.execute(
            """UPDATE deploy_targets SET name=?,host=?,port=?,username=?,
               ssh_key_path=?,password=?,web_root=?,public_url=? WHERE id=?""",
            (t.name, t.host, t.port, t.username, t.ssh_key_path, t.password, t.web_root, t.public_url, tid),
        )
    await db.commit()
    return {"id": tid}


@router.delete("/targets/{tid}")
async def delete_target(tid: int, db=Depends(get_db)):
    """DELETE /targets/{tid} — remove a deployment target from the database."""
    await db.execute("DELETE FROM deploy_targets WHERE id=?", (tid,))
    await db.commit()
    return {"deleted": tid}


# ── Connection test ────────────────────────────────────────────────────────────

@router.post("/targets/{tid}/test")
async def test_connection(tid: int, db=Depends(get_db)):
    """POST /targets/{tid}/test — verify SSH/SFTP connectivity and list file count in web_root."""
    async with db.execute("SELECT * FROM deploy_targets WHERE id=?", (tid,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Target not found")
    target = dict(row)

    def _test():
        """Connect over SFTP and verify that web_root is listable."""
        ssh, sftp = _open_sftp(target)
        try:
            # Try listing the web root
            entries = sftp.listdir(target["web_root"])
            return {"ok": True, "web_root_files": len(entries)}
        except Exception as e:
            return {"ok": True, "web_root_note": str(e)}
        finally:
            sftp.close()
            ssh.close()

    try:
        result = await _run(_test)
        return result
    except HTTPException as e:
        return {"ok": False, "error": e.detail}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ── Browse ─────────────────────────────────────────────────────────────────────

@router.get("/targets/{tid}/browse")
async def browse(tid: int, path: str = "", db=Depends(get_db)):
    """GET /targets/{tid}/browse — list directory contents at the given remote path."""
    async with db.execute("SELECT * FROM deploy_targets WHERE id=?", (tid,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404)
    target = dict(row)
    browse_path = _safe_path(target["web_root"], path or target["web_root"])

    def _browse():
        """SFTP-list a directory and return sorted entry metadata."""
        ssh, sftp = _open_sftp(target)
        try:
            entries = []
            for attr in sftp.listdir_attr(_resolve_remote(sftp, target["web_root"], browse_path)):
                is_dir = stat.S_ISDIR(attr.st_mode or 0)
                entries.append({
                    "name": attr.filename,
                    "is_dir": is_dir,
                    "size": attr.st_size if not is_dir else None,
                    "mtime": attr.st_mtime,
                    "path": browse_path.rstrip("/") + "/" + attr.filename,
                    "public_url": _public_url(target, browse_path.rstrip("/") + "/" + attr.filename) if not is_dir else None,
                })
            entries.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
            return entries
        finally:
            sftp.close()
            ssh.close()

    try:
        entries = await _run(_browse)
        return {
            "path": browse_path,
            "web_root": target["web_root"],
            "entries": entries,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Browse error: {e}")


# ── Upload ─────────────────────────────────────────────────────────────────────

@router.post("/targets/{tid}/upload")
async def upload_file(
    tid: int,
    file: UploadFile = File(...),
    remote_dir: str = Form(""),
    db=Depends(get_db),
):
    """POST /targets/{tid}/upload — upload a file to the remote server via SFTP."""
    async with db.execute("SELECT * FROM deploy_targets WHERE id=?", (tid,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404)
    target = dict(row)

    remote_dir = _safe_path(target["web_root"], remote_dir or target["web_root"])
    filename = _safe_filename(file.filename or "upload")
    full_path = _safe_path(target["web_root"], remote_dir.rstrip("/") + "/" + filename)
    data = await file.read()

    def _upload():
        """Write file bytes to the remote path, creating parent directories as needed."""
        ssh, sftp = _open_sftp(target)
        try:
            # Ensure remote dir exists
            real_path = _resolve_remote(sftp, target["web_root"], full_path)
            try:
                sftp.stat(posixpath.dirname(real_path))
            except FileNotFoundError:
                _sftp_makedirs(sftp, posixpath.dirname(real_path))
            sftp.putfo(io.BytesIO(data), real_path)
            return full_path
        finally:
            sftp.close()
            ssh.close()

    try:
        result_path = await _run(_upload)
        return {
            "uploaded": result_path,
            "filename": filename,
            "size": len(data),
            "public_url": _public_url(target, result_path),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Upload error: {e}")


def _sftp_makedirs(sftp: paramiko.SFTPClient, path: str):
    """Recursively create directories on the remote via SFTP, skipping existing ones."""
    parts = path.split("/")
    current = ""
    for part in parts:
        if not part:
            current = "/"
            continue
        current = current.rstrip("/") + "/" + part
        try:
            sftp.stat(current)
        except FileNotFoundError:
            sftp.mkdir(current)


# ── Delete file ────────────────────────────────────────────────────────────────

@router.delete("/targets/{tid}/file")
async def delete_file(tid: int, remote_path: str, db=Depends(get_db)):
    """DELETE /targets/{tid}/file — remove a single file from the remote server."""
    async with db.execute("SELECT * FROM deploy_targets WHERE id=?", (tid,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404)
    target = dict(row)
    remote_path = _safe_path(target["web_root"], remote_path)

    def _delete():
        """Call sftp.remove on the validated remote_path."""
        ssh, sftp = _open_sftp(target)
        try:
            sftp.remove(_resolve_remote(sftp, target["web_root"], remote_path, follow_last=False))
        finally:
            sftp.close()
            ssh.close()

    try:
        await _run(_delete)
        return {"deleted": remote_path}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Delete error: {e}")


# ── Create directory ───────────────────────────────────────────────────────────

@router.post("/targets/{tid}/mkdir")
async def make_dir(tid: int, path: str = Form(...), db=Depends(get_db)):
    """POST /targets/{tid}/mkdir — create a new directory on the remote server."""
    async with db.execute("SELECT * FROM deploy_targets WHERE id=?", (tid,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404)
    target = dict(row)
    safe = _safe_path(target["web_root"], path)

    def _mkdir():
        """Create the directory at the safe remote path via SFTP."""
        ssh, sftp = _open_sftp(target)
        try:
            sftp.mkdir(_resolve_remote(sftp, target["web_root"], safe, follow_last=False))
        finally:
            sftp.close()
            ssh.close()

    try:
        await _run(_mkdir)
        return {"created": safe}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Mkdir error: {e}")


# ── Publish HTML page ──────────────────────────────────────────────────────────

@router.post("/targets/{tid}/publish-page")
async def publish_page(
    tid: int,
    title: str = Form(""),
    description: str = Form(""),
    media_url: str = Form(""),
    media_type: str = Form("image"),   # image | video | audio
    slug: str = Form("index"),
    db=Depends(get_db),
):
    """POST /targets/{tid}/publish-page — render a styled HTML page and upload it via SFTP."""
    async with db.execute("SELECT * FROM deploy_targets WHERE id=?", (tid,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404)
    target = dict(row)

    slug = (slug.strip().replace(" ", "-") or "page")
    filename = _safe_filename(slug if slug.endswith(".html") else slug + ".html")

    # Everything typed into the form is text on the page, never markup.
    title, description = html.escape(title or slug), html.escape(description)
    media_block = ""
    if media_url:
        media_url = html.escape(_safe_media_url(media_url))
        if media_type == "image":
            media_block = f'<img src="{media_url}" alt="{title}" style="max-width:100%;border-radius:8px;">'
        elif media_type == "video":
            media_block = f'<video src="{media_url}" controls playsinline style="max-width:100%;border-radius:8px;"></video>'
        elif media_type == "audio":
            media_block = f'<audio src="{media_url}" controls style="width:100%;margin-top:12px;"></audio>'

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{description}">
  <title>{title}</title>
  <style>
    *{{box-sizing:border-box;margin:0;padding:0}}
    body{{background:#0d0d0f;color:#e5e5e5;font-family:system-ui,sans-serif;
         min-height:100vh;display:flex;flex-direction:column;align-items:center;
         justify-content:flex-start;padding:32px 16px}}
    .card{{max-width:860px;width:100%;background:#1a1a24;border:1px solid #2a2a35;
           border-radius:14px;padding:28px}}
    h1{{font-size:1.6rem;margin-bottom:10px;color:#c4b5fd;line-height:1.3}}
    .desc{{color:#9ca3af;font-size:0.95rem;margin-bottom:20px;line-height:1.6}}
    .media{{margin-top:4px}}
    footer{{margin-top:28px;font-size:0.75rem;color:#4b5563;text-align:center}}
    a{{color:#7c6ef7}}
  </style>
</head>
<body>
  <div class="card">
    <h1>{title}</h1>
    {f'<div class="desc">{description}</div>' if description else ''}
    <div class="media">{media_block}</div>
  </div>
  <footer>Published with <a href="https://github.com/Arynwood-Technology/ArynwoodMCP" target="_blank" rel="noopener">Arynwood MCP</a></footer>
</body>
</html>"""

    remote_path = _safe_path(target["web_root"], target["web_root"].rstrip("/") + "/" + filename)
    data = page.encode("utf-8")

    def _publish():
        """Write the generated HTML bytes to the remote path via SFTP."""
        ssh, sftp = _open_sftp(target)
        try:
            sftp.putfo(io.BytesIO(data), _resolve_remote(sftp, target["web_root"], remote_path))
        finally:
            sftp.close()
            ssh.close()

    try:
        await _run(_publish)
        return {
            "uploaded": remote_path,
            "filename": filename,
            "public_url": _public_url(target, remote_path),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Publish error: {e}")
