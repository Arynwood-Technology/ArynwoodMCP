"""The three Deploy problems reported by Serhii Shunko (@ccsimplyspolit): unescaped published pages,
symlinks leading out of the web root, and SSH keys the owner never chose for that server.

The SFTP tests use Paramiko's own server over loopback, serving a real folder with real symlinks."""
import os
import sqlite3
import socket
import threading
from html.parser import HTMLParser

import paramiko
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.db import get_db
from backend.routers import deploy


class _Auth(paramiko.ServerInterface):
    seen_keys: list = []

    def get_allowed_auths(self, username): return 'password,publickey'
    def check_auth_password(self, username, password):
        return paramiko.AUTH_SUCCESSFUL if password == 'secret' else paramiko.AUTH_FAILED
    def check_auth_publickey(self, username, key):
        self.seen_keys.append(key.get_base64())
        return paramiko.AUTH_FAILED
    def check_channel_request(self, kind, chanid): return paramiko.OPEN_SUCCEEDED


class _Files(paramiko.SFTPServerInterface):
    """Real files. canonicalize() is Paramiko's default, which only tidies the text of a path."""
    def _do(self, fn, *a):
        try:
            fn(*a)
            return paramiko.SFTP_OK
        except OSError as e:
            return paramiko.SFTPServer.convert_errno(e.errno)
    def _attr(self, fn, path):
        try:
            return paramiko.SFTPAttributes.from_stat(fn(path), os.path.basename(path))
        except OSError as e:
            return paramiko.SFTPServer.convert_errno(e.errno)
    def list_folder(self, path):
        try:
            return [paramiko.SFTPAttributes.from_stat(os.lstat(os.path.join(path, n)), n) for n in os.listdir(path)]
        except OSError as e:
            return paramiko.SFTPServer.convert_errno(e.errno)
    def stat(self, path): return self._attr(os.stat, path)
    def lstat(self, path): return self._attr(os.lstat, path)
    def readlink(self, path): return os.readlink(path)
    def remove(self, path): return self._do(os.remove, path)
    def mkdir(self, path, attr): return self._do(os.mkdir, path)
    def open(self, path, flags, attr):
        try:
            f = os.fdopen(os.open(path, flags, 0o600), 'wb' if flags & (os.O_WRONLY | os.O_RDWR) else 'rb')
        except OSError as e:
            return paramiko.SFTPServer.convert_errno(e.errno)
        handle = paramiko.SFTPHandle(flags)
        handle.readfile = handle.writefile = f
        return handle


@pytest.fixture(scope='module')
def host_key():
    return paramiko.RSAKey.generate(2048)


@pytest.fixture()
def site(tmp_path, monkeypatch, host_key):
    """A web root next to a private folder, the API over it, and a HOME holding an unrelated SSH key."""
    home = tmp_path / 'home'
    (home / '.ssh').mkdir(parents=True)
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.delenv('SSH_AUTH_SOCK', raising=False)
    paramiko.RSAKey.generate(2048).write_private_key_file(str(home / '.ssh' / 'id_rsa'))
    root, private = tmp_path / 'web', tmp_path / 'private'
    root.mkdir(); private.mkdir()
    (private / 'secret.txt').write_text('private')
    _Auth.seen_keys = []

    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    listener.listen(5)
    port = listener.getsockname()[1]
    held = []

    def serve():
        while True:
            try:
                conn, _ = listener.accept()
            except OSError:
                return
            transport = paramiko.Transport(conn)
            transport.add_server_key(host_key)
            transport.set_subsystem_handler('sftp', paramiko.SFTPServer, _Files)
            try:
                transport.start_server(server=_Auth())
                held.append((transport, transport.accept(5)))
            except Exception:
                transport.close()

    threading.Thread(target=serve, daemon=True).start()
    hosts = paramiko.HostKeys()
    hosts.add(f'[127.0.0.1]:{port}', host_key.get_name(), host_key)
    hosts.save(str(home / '.ssh' / 'known_hosts'))

    import aiosqlite
    db_path = tmp_path / 'test.db'
    con = sqlite3.connect(db_path)
    con.execute('CREATE TABLE deploy_targets (id INTEGER PRIMARY KEY, name, host, port, username, ssh_key_path, password, web_root, public_url)')
    con.execute('INSERT INTO deploy_targets VALUES (1,?,?,?,?,?,?,?,?)',
                ('t', '127.0.0.1', port, 'deploy', '', 'secret', str(root), 'https://example.com'))
    con.commit(); con.close()

    async def db():
        async with aiosqlite.connect(db_path) as conn:
            conn.row_factory = aiosqlite.Row
            yield conn

    app = FastAPI()
    app.include_router(deploy.router)
    app.dependency_overrides[get_db] = db

    class Site: pass
    s = Site()
    s.root, s.private, s.api, s.port = root, private, TestClient(app), port
    s.upload = lambda folder, name='a.txt': s.api.post(
        '/targets/1/upload', files={'file': (name, b'new')}, data={'remote_dir': str(folder)})
    yield s
    listener.close()
    for transport, _ in held:
        transport.close()


# ── Symlinks ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('relative', [False, True])
def test_a_link_out_of_the_web_root_is_refused_everywhere(site, relative):
    (site.root / 'out').symlink_to('../private' if relative else site.private)
    out = site.root / 'out'
    replies = [
        site.api.get('/targets/1/browse', params={'path': str(out)}),
        site.upload(out),
        site.upload(out / 'new' / 'deeper'),
        site.api.delete('/targets/1/file', params={'remote_path': str(out / 'secret.txt')}),
        site.api.post('/targets/1/mkdir', data={'path': str(out / 'made')}),
    ]
    assert [r.status_code for r in replies] == [403] * 5, [r.text for r in replies]
    assert [p.name for p in site.private.iterdir()] == ['secret.txt']
    assert (site.private / 'secret.txt').read_text() == 'private'


@pytest.mark.parametrize('dangling', [False, True])
def test_a_file_link_out_of_the_root_is_not_written_through(site, dangling):
    victim = site.private / ('not-there.html' if dangling else 'secret.txt')
    (site.root / 'index.html').symlink_to(victim)
    assert site.api.post('/targets/1/publish-page', data={'title': 'x'}).status_code == 403
    assert site.upload(site.root, 'index.html').status_code == 403
    assert not (site.private / 'not-there.html').exists()
    assert (site.private / 'secret.txt').read_text() == 'private'


def test_a_chain_of_links_and_a_loop_are_refused(site):
    (site.root / 'b').symlink_to(site.private)
    (site.root / 'a').symlink_to('b')
    (site.root / 'loop').symlink_to('loop')
    assert site.upload(site.root / 'a').status_code == 403
    assert site.upload(site.root / 'loop').status_code == 403


def test_deleting_a_link_removes_the_link_only(site):
    link = site.root / 'secret-link'
    link.symlink_to(site.private / 'secret.txt')
    assert site.api.delete('/targets/1/file', params={'remote_path': str(link)}).status_code == 200
    assert not link.is_symlink() and (site.private / 'secret.txt').exists()


def test_ordinary_use_still_works(site):
    r = site.upload(site.root / 'new' / 'folder')
    assert r.status_code == 200, r.text
    assert r.json()['public_url'] == 'https://example.com/new/folder/a.txt'
    assert (site.root / 'new/folder/a.txt').read_bytes() == b'new'
    for name, target in (('rel', 'new'), ('abs', site.root / 'new')):  # links inside the root are fine
        (site.root / name).symlink_to(target)
        r = site.upload(site.root / name / 'folder', f'{name}.txt')
        assert r.status_code == 200, r.text
        assert (site.root / 'new/folder' / f'{name}.txt').exists()
    r = site.api.get('/targets/1/browse')
    assert {e['name'] for e in r.json()['entries']} == {'new', 'rel', 'abs'}
    assert site.api.post('/targets/1/mkdir', data={'path': 'made'}).status_code == 200
    assert (site.root / 'made').is_dir()
    assert site.api.post('/targets/1/test').json() == {'ok': True, 'web_root_files': 4}


def test_a_web_root_that_is_itself_a_link_or_missing_still_works(site, tmp_path):
    ssh, sftp = deploy._open_sftp({'host': '127.0.0.1', 'port': site.port, 'password': 'secret'})
    try:
        (tmp_path / 'current').symlink_to(site.root)
        root = str(tmp_path / 'current')
        assert deploy._resolve_remote(sftp, root, root + '/a/b.html').endswith('/a/b.html')
        (site.root / 'x').symlink_to(root + '/y')  # written with the unresolved name of the root
        assert deploy._resolve_remote(sftp, root, root + '/x').endswith('/y')
        missing = str(tmp_path / 'none')
        assert deploy._resolve_remote(sftp, missing, missing + '/a') == missing + '/a'
        assert deploy._resolve_remote(sftp, '/', '/etc/x') == '/etc/x'
    finally:
        sftp.close(); ssh.close()


# ── SSH keys ───────────────────────────────────────────────────────────────────

def test_the_owners_other_keys_are_never_offered(site):
    with pytest.raises(paramiko.AuthenticationException):
        deploy._open_sftp({'host': '127.0.0.1', 'port': site.port, 'password': 'wrong'})
    assert _Auth.seen_keys == []


@pytest.mark.parametrize('target,message', [({}, 'no SSH key path or password'),
                                            ({'ssh_key_path': '~/.ssh/gone'}, 'not found: ~/.ssh/gone')])
def test_a_target_without_a_usable_login_never_connects(site, target, message):
    with pytest.raises(HTTPException, match=message):
        deploy._open_sftp({'host': '127.0.0.1', 'port': site.port, **target})
    assert _Auth.seen_keys == []


def test_a_locked_key_opens_with_the_saved_password(site, tmp_path, monkeypatch):
    key = paramiko.RSAKey.generate(2048)
    path = tmp_path / 'locked'
    key.write_private_key_file(str(path), password='phrase')
    monkeypatch.setattr(_Auth, 'check_auth_publickey', lambda self, u, k: paramiko.AUTH_SUCCESSFUL)
    monkeypatch.setattr(_Auth, 'check_auth_password', lambda self, u, p: pytest.fail('passphrase sent to the server'))
    ssh, sftp = deploy._open_sftp({'host': '127.0.0.1', 'port': site.port, 'ssh_key_path': str(path), 'password': 'phrase'})
    sftp.close(); ssh.close()


# ── Published pages ────────────────────────────────────────────────────────────

class _Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.text = [], ''
    def handle_starttag(self, tag, attrs): self.tags.append((tag, dict(attrs)))
    def handle_data(self, data): self.text += data


def test_form_text_stays_text_on_the_page(site):
    attack = '"><script>alert(1)</script><img src=x onerror=alert(1)>\''
    for media in ('image', 'video', 'audio'):
        r = site.api.post('/targets/1/publish-page', data={
            'title': attack, 'description': attack, 'media_type': media, 'slug': 'p',
            'media_url': 'https://example.com/a.png?a=1&b="onload="alert(1)', 'extra_html': '<script>x</script>'})
        assert r.status_code == 200, r.text
        page = _Tags()
        page.feed((site.root / 'p.html').read_text())
        assert not [t for t in page.tags if t[0] == 'script' or any(a.startswith('on') for a in t[1])]
        assert page.text.count(attack) == 3  # <title>, <h1>, description
        assert [a['src'] for _, a in page.tags if 'src' in a] == ['https://example.com/a.png?a=1&b="onload="alert(1)']


@pytest.mark.parametrize('url', ['javascript:alert(1)', ' JavaScript:alert(1)', 'java\nscript:alert(1)', 'data:text/html,x',
                                 '\x01javascript:x', 'vbscript:x', 'file:///etc/passwd'])
def test_media_must_be_a_web_address(site, url):
    r = site.api.post('/targets/1/publish-page', data={'media_url': url})
    assert r.status_code == 400 and not (site.root / 'index.html').exists()


@pytest.mark.parametrize('url', ['https://a.example/x.png', 'http://[2001:db8::1]/x.png', '/img/x.png', 'img/x.png', '//cdn.example/x'])
def test_ordinary_media_addresses_are_kept(url):
    assert deploy._safe_media_url(f' {url} ') == url
