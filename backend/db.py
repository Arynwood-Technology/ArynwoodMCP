import aiosqlite
import logging
import os
import sys

from backend._frozen import user_data_dir

logger = logging.getLogger(__name__)


def _default_db_path() -> str:
    # Source checkout: DB lives in config/ under the repo root, unchanged from
    # before packaging existed. Packaged build: config/ isn't a meaningful
    # subdirectory of the XDG user data dir user_data_dir() already returns for
    # this case — put the DB straight in it.
    d = user_data_dir() if getattr(sys, "frozen", False) else os.path.join(user_data_dir(), "config")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "arynwood.db")
    # One-time carryover for any install from before this product's internal name
    # was "aryncore" — rename the file in place rather than leave existing users'
    # conversations/memories orphaned under the old filename.
    old_path = os.path.join(d, "aryncore.db")
    if not os.path.exists(path) and os.path.exists(old_path):
        os.rename(old_path, path)
    return path


DB_PATH = os.environ.get("ARYNWOOD_DB_PATH") or _default_db_path()

SCHEMA = """
CREATE TABLE IF NOT EXISTS servers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    host TEXT NOT NULL,
    port INTEGER NOT NULL,
    type TEXT NOT NULL DEFAULT 'ollama',
    auth_token TEXT,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    persona TEXT NOT NULL DEFAULT 'central',
    model TEXT NOT NULL DEFAULT 'hermes3:8b',
    server_id INTEGER,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS deploy_targets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    host TEXT NOT NULL,
    port INTEGER NOT NULL DEFAULT 22,
    username TEXT NOT NULL DEFAULT 'root',
    ssh_key_path TEXT,
    password TEXT,
    web_root TEXT NOT NULL DEFAULT '/var/www/html',
    public_url TEXT NOT NULL DEFAULT '',
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS arynwood_memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL DEFAULT 'note',
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    pinned INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS knowledge_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    source TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'url',
    chunk_count INTEGER NOT NULL DEFAULT 0,
    added_by TEXT NOT NULL DEFAULT '',
    created_at TEXT DEFAULT (datetime('now'))
);

"""

SEED = """
INSERT OR IGNORE INTO servers (id, name, host, port, type) VALUES
    (1, 'Local Ollama', 'localhost', 11434, 'ollama');

INSERT OR IGNORE INTO settings (key, value) VALUES
    ('default_model', 'hermes3:8b'),
    ('default_persona', 'central'),
    ('default_server_id', '1'),
    ('theme', 'dark');
"""


_MIGRATIONS = [
    """CREATE TABLE IF NOT EXISTS social_accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        platform TEXT NOT NULL,
        account_id TEXT NOT NULL,
        account_name TEXT NOT NULL,
        account_type TEXT DEFAULT 'user',
        access_token TEXT NOT NULL,
        refresh_token TEXT,
        token_expires_at TEXT,
        meta_json TEXT DEFAULT '{}',
        created_at TEXT DEFAULT (datetime('now')),
        updated_at TEXT DEFAULT (datetime('now')),
        UNIQUE(platform, account_id)
    )""",
    """CREATE TABLE IF NOT EXISTS social_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        platform TEXT NOT NULL,
        account_id TEXT,
        content TEXT,
        media_url TEXT,
        post_id TEXT,
        status TEXT DEFAULT 'pending',
        error TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    )""",
    """CREATE TABLE IF NOT EXISTS lora_projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        trigger_word TEXT NOT NULL,
        repeats INTEGER NOT NULL DEFAULT 10,
        resolution INTEGER NOT NULL DEFAULT 1024,
        source_dir TEXT NOT NULL,
        dataset_dir TEXT,
        output_dir TEXT,
        status TEXT NOT NULL DEFAULT 'draft',
        prep_status TEXT,
        prep_log TEXT,
        base_model_path TEXT,
        network_dim INTEGER NOT NULL DEFAULT 32,
        network_alpha INTEGER NOT NULL DEFAULT 16,
        learning_rate REAL NOT NULL DEFAULT 1e-4,
        max_train_epochs INTEGER NOT NULL DEFAULT 10,
        train_batch_size INTEGER NOT NULL DEFAULT 1,
        training_status TEXT,
        training_progress TEXT,
        output_lora_path TEXT,
        error TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        updated_at TEXT DEFAULT (datetime('now'))
    )""",
    "ALTER TABLE lora_projects ADD COLUMN a1111_lora_filename TEXT",
    """CREATE TABLE IF NOT EXISTS youtube_uploads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        status TEXT NOT NULL,
        video_id TEXT,
        title TEXT,
        error TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    )""",
    "ALTER TABLE youtube_uploads ADD COLUMN project_slug TEXT",
    """CREATE TABLE IF NOT EXISTS content_projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        slug TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        base_dir TEXT NOT NULL,
        youtube_account_id INTEGER,
        created_at TEXT DEFAULT (datetime('now'))
    )""",
    # No seeded rows here — this table backs the YouTube auto-publish watcher
    # (triggers/youtube_watch.py), and previously shipped with the original
    # author's own personal project names and desktop paths as default data for
    # every install. Add your own via the Social/Publish UI or a direct INSERT;
    # nothing in this codebase depends on any particular slug existing.
    """CREATE TABLE IF NOT EXISTS music_assets (
        id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        provider TEXT,
        source_asset_id TEXT,
        label TEXT NOT NULL DEFAULT '',
        instrument TEXT,
        prompt TEXT,
        params_json TEXT NOT NULL DEFAULT '{}',
        file_path TEXT,
        duration_seconds REAL,
        bpm REAL,
        musical_key TEXT,
        favorite INTEGER NOT NULL DEFAULT 0,
        project_id INTEGER,
        created_at TEXT DEFAULT (datetime('now')),
        updated_at TEXT DEFAULT (datetime('now'))
    )""",
    """CREATE TABLE IF NOT EXISTS music_generation_jobs (
        id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        provider TEXT NOT NULL,
        sidecar TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'queued',
        progress INTEGER NOT NULL DEFAULT 0,
        params_json TEXT NOT NULL DEFAULT '{}',
        result_asset_id TEXT,
        error TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        updated_at TEXT DEFAULT (datetime('now'))
    )""",
    # 'confirmed' by default so every memory that predates this column (and every
    # memory created directly through the API, e.g. a human editing it by hand)
    # counts as already-reviewed. Only chat.py's _process_memories() — the path that
    # saves a model-authored <remember> block with no human in the loop — writes
    # 'provisional' explicitly.
    "ALTER TABLE arynwood_memory ADD COLUMN status TEXT NOT NULL DEFAULT 'confirmed'",
    # Running compressed summary of messages that have aged out of a conversation's
    # live context window (see chat.py's _summarize_aged_out_history, roadmap 1.4) —
    # history_summary_through_id is the highest message id already folded in, so a
    # later pass only needs to summarize what's new since then.
    "ALTER TABLE conversations ADD COLUMN history_summary TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE conversations ADD COLUMN history_summary_through_id INTEGER NOT NULL DEFAULT 0",
    # 'durable' (a project fact, decision, or idea meant to persist) vs 'transient'
    # (this-week task state, e.g. "currently debugging the LoRA training crash") —
    # separate from `status` (provenance/trust): a memory can be durable-and-
    # provisional or transient-and-confirmed, the two axes are independent. See
    # chat.py's _load_relevant_memories, which lets stale transient memories age
    # out of retrieval instead of lingering like a permanent fact would.
    "ALTER TABLE arynwood_memory ADD COLUMN volatility TEXT NOT NULL DEFAULT 'durable'",
    # Set when a new memory looked like it might contradict an existing pinned/
    # confirmed one (see chat.py's _detect_memory_conflict, roadmap 1.3) — surfaced
    # in the UI instead of letting the two silently coexist with retrieval ranking
    # deciding by accident which one the model sees.
    "ALTER TABLE arynwood_memory ADD COLUMN conflict_with_id INTEGER",
    # 1 when a model wrote the memory in a conversation that had read outside text (a web page, a document, a
    # tool result), which may have told it what to write. Kept out of every prompt until the owner confirms it.
    "ALTER TABLE arynwood_memory ADD COLUMN from_outside INTEGER NOT NULL DEFAULT 0",
    # Source versioning (roadmap 1.9): re-learning the same `source` string used to
    # create an unrelated second row with the older content still searchable
    # alongside it. superseded_by points at the newer source once that happens —
    # the old row (and its history) stays for the record, but its Qdrant points get
    # removed so search only ever surfaces the current version.
    "ALTER TABLE knowledge_sources ADD COLUMN version INTEGER NOT NULL DEFAULT 1",
    "ALTER TABLE knowledge_sources ADD COLUMN superseded_by INTEGER",
    # Project linkage (roadmap 4.1): conversations, memories, and knowledge sources
    # previously had no way to connect to each other or to the app's other,
    # already-existing per-domain project concepts (lora_projects, content_projects,
    # music_assets.project_id) — a chat about a LoRA training run had no link to
    # the lora_projects row it was discussing. This is deliberately additive and
    # narrow: a new, minimal projects table plus nullable FK columns on the three
    # tables that had none, not a migration merging the existing per-domain project
    # tables into it — those already work, and merging them is a separate,
    # larger initiative of its own.
    """CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        created_at TEXT DEFAULT (datetime('now')),
        updated_at TEXT DEFAULT (datetime('now'))
    )""",
    "ALTER TABLE conversations ADD COLUMN project_id INTEGER",
    "ALTER TABLE arynwood_memory ADD COLUMN project_id INTEGER",
    "ALTER TABLE knowledge_sources ADD COLUMN project_id INTEGER",
    """CREATE TABLE IF NOT EXISTS memory_revisions (
        id INTEGER PRIMARY KEY AUTOINCREMENT, memory_id INTEGER NOT NULL,
        content TEXT NOT NULL, type TEXT NOT NULL, title TEXT NOT NULL,
        status TEXT NOT NULL, volatility TEXT NOT NULL, state TEXT NOT NULL,
        source_message_id INTEGER, base_content TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )""",
    "CREATE INDEX IF NOT EXISTS memory_revision_lookup ON memory_revisions(memory_id, state)",
    """CREATE TABLE IF NOT EXISTS index_jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, entity_id INTEGER NOT NULL,
        payload TEXT NOT NULL DEFAULT '{}', attempts INTEGER NOT NULL DEFAULT 0,
        error TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE(kind, entity_id)
    )""",
    """CREATE TABLE IF NOT EXISTS knowledge_chunks (
        id TEXT PRIMARY KEY, source_id INTEGER NOT NULL, text TEXT NOT NULL,
        payload TEXT NOT NULL DEFAULT '{}'
    )""",
    "CREATE INDEX IF NOT EXISTS knowledge_chunk_source ON knowledge_chunks(source_id)",
    "ALTER TABLE knowledge_sources ADD COLUMN index_state TEXT NOT NULL DEFAULT 'active'",
    """CREATE TABLE IF NOT EXISTS chat_runs (
        id TEXT PRIMARY KEY, conversation_id INTEGER, status TEXT NOT NULL,
        evidence TEXT NOT NULL DEFAULT '[]', error TEXT, assistant_message_id INTEGER,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )""",
    """CREATE TABLE IF NOT EXISTS run_steps (
        id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, tool TEXT NOT NULL,
        arguments TEXT NOT NULL, status TEXT NOT NULL, result TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )""",

    "CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_chunks_fts USING fts5(text, content='knowledge_chunks', content_rowid='rowid')",
    """CREATE TRIGGER IF NOT EXISTS knowledge_chunks_insert AFTER INSERT ON knowledge_chunks BEGIN
        INSERT INTO knowledge_chunks_fts(rowid,text) VALUES (new.rowid,new.text); END""",
    """CREATE TRIGGER IF NOT EXISTS knowledge_chunks_delete AFTER DELETE ON knowledge_chunks BEGIN
        INSERT INTO knowledge_chunks_fts(knowledge_chunks_fts,rowid,text) VALUES ('delete',old.rowid,old.text); END""",

    "ALTER TABLE servers ADD COLUMN context_window INTEGER NOT NULL DEFAULT 8192",
    "ALTER TABLE servers ADD COLUMN tools_mode TEXT NOT NULL DEFAULT 'native'",
    # The model to use on this server (an endpoint's model, e.g. one an OpenAI-compatible
    # provider serves). NULL = each persona's own model, which is right for Ollama.
    "ALTER TABLE servers ADD COLUMN model TEXT",
    # Headless gateway (backend/gateway/sessions.py): one row per outside conversation
    # key (an API client, an IRC nick or channel, a scheduled job) -> the conversation
    # it continues, so a session picks up where it left off after a restart.
    """CREATE TABLE IF NOT EXISTS gateway_sessions (
        key TEXT PRIMARY KEY,
        conversation_id INTEGER,
        persona TEXT NOT NULL DEFAULT 'central',
        model TEXT,
        server_id INTEGER,
        project_id INTEGER,
        label TEXT NOT NULL DEFAULT '',
        source TEXT NOT NULL DEFAULT 'api',
        meta TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        last_active_at TEXT
    )""",
    # Who the gateway believes it's talking to in a session: owner / known / stranger
    # (backend/gateway/sessions.py). Decides what private context and which tools a turn
    # gets. Defaults to the least trusted level; only the owner raises it.
    "ALTER TABLE gateway_sessions ADD COLUMN trust_level TEXT NOT NULL DEFAULT 'stranger'",
    # The trust a gateway turn ran at, on the user message it saved, when that wasn't the
    # owner (NULL = the owner's own words: every desktop message, owner gateway turns).
    # chat.py keeps these out of other conversations' prompts and wraps them as untrusted
    # data in the owner's own turns: a stranger on IRC must never be quoted to the model as
    # if the owner had said it. See _backfill_message_trust for rows older than the column.
    "ALTER TABLE messages ADD COLUMN trust TEXT",
    "CREATE INDEX IF NOT EXISTS messages_from_others ON messages(conversation_id) WHERE trust IS NOT NULL",

]


async def _backfill_message_trust(db) -> None:
    """Once, when messages.trust is first added: tag the user messages of conversations a
    non-owner gateway turn already wrote in. Which message came from whom wasn't recorded,
    so every user message there is tagged; over-tagging only withholds context."""
    sources = (
        "SELECT conversation_id FROM gateway_sessions WHERE trust_level != 'owner' AND conversation_id IS NOT NULL",
        # Pre-column turns left their trust in the run evidence; this also finds conversations
        # a session has since been reset away from or deleted.
        "SELECT r.conversation_id FROM chat_runs r, "
        "json_each(CASE WHEN json_valid(r.evidence) THEN r.evidence ELSE '[]' END) e "
        "WHERE r.conversation_id IS NOT NULL AND json_extract(e.value, '$.kind') = 'trust' "
        "AND json_extract(e.value, '$.level') != 'owner'",
    )
    for source in sources:
        try:
            await db.execute(
                f"UPDATE messages SET trust='stranger' WHERE role='user' AND trust IS NULL "
                f"AND conversation_id IN ({source})")
        except Exception:
            logger.warning("messages.trust backfill skipped a source", exc_info=True)

def restrict_to_owner(path: str = None) -> None:
    """Only the owner may read the database: it holds OAuth tokens, server tokens and the Grove
    session. A new file is created 0600 before SQLite opens it, an existing one (and its WAL/SHM/journal
    files) is changed to 0600, and the default data folder to 0700. A folder named by ARYNWOOD_DB_PATH
    is the user's own and is left alone. Not on Windows, where chmod only toggles read-only and the
    per-user AppData folder is already private."""
    path = path or DB_PATH
    if sys.platform == "win32":
        return
    if not os.path.exists(path):
        os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
    for name in (path, path + "-wal", path + "-shm", path + "-journal"):
        if os.path.exists(name):
            os.chmod(name, 0o600)
    if not os.environ.get("ARYNWOOD_DB_PATH"):
        os.chmod(os.path.dirname(path), 0o700)


async def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    restrict_to_owner()
    async with aiosqlite.connect(DB_PATH) as db:
        # One-time rename for any DB from before this product's internal table name
        # was "arynwood_memory" — must run before the CREATE TABLE IF NOT EXISTS below,
        # or that statement would silently create a fresh empty arynwood_memory
        # table alongside the old arynwood_memory one still holding all the real data.
        cur = await db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in await cur.fetchall()}
        if "arynwood_memory" in tables and "arynwood_memory" not in tables:
            await db.execute("ALTER TABLE arynwood_memory RENAME TO arynwood_memory")
            await db.commit()
        await db.executescript(SCHEMA)
        await db.executescript(SEED)
        cur = await db.execute("PRAGMA table_info(messages)")
        had_message_trust = any(row[1] == "trust" for row in await cur.fetchall())
        for migration in _MIGRATIONS:
            try:
                await db.execute(migration)
            except Exception:
                pass  # column already exists
        if not had_message_trust:
            await _backfill_message_trust(db)
        await db.commit()


async def get_db():
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        yield db
    finally:
        await db.close()
