from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

# FRS_DATABASE_PATH remains the legacy/local path. On Railway, point
# FRS_PERSISTENT_DATABASE_PATH at a mounted persistent volume.
LEGACY_DB_PATH = Path(os.getenv("FRS_DATABASE_PATH", "data/frs.sqlite3")).expanduser()
PERSISTENT_DB_PATH = os.getenv("FRS_PERSISTENT_DATABASE_PATH", "").strip()
DB_PATH = Path(PERSISTENT_DB_PATH).expanduser() if PERSISTENT_DB_PATH else LEGACY_DB_PATH
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def _migrate_legacy_database() -> bool:
    """Copy the existing SQLite database to a persistent mount exactly once.

    The source is deliberately left untouched. SQLite's backup API includes
    committed WAL data and avoids a raw copy of a live database file.
    """
    if not PERSISTENT_DB_PATH:
        return False

    try:
        same_path = LEGACY_DB_PATH.resolve() == DB_PATH.resolve()
    except OSError:
        same_path = LEGACY_DB_PATH == DB_PATH
    if same_path or DB_PATH.exists() or not LEGACY_DB_PATH.is_file():
        return False

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = DB_PATH.with_name(DB_PATH.name + ".migrating")
    temporary_path.unlink(missing_ok=True)

    source = sqlite3.connect(str(LEGACY_DB_PATH), timeout=15)
    target = sqlite3.connect(str(temporary_path), timeout=15)
    try:
        source.backup(target)
        target.commit()
    except Exception:
        target.close()
        source.close()
        temporary_path.unlink(missing_ok=True)
        raise
    else:
        target.close()
        source.close()

    temporary_path.replace(DB_PATH)
    return True

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS clubs (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, name TEXT NOT NULL,
 short_name TEXT NOT NULL, division TEXT NOT NULL DEFAULT 'Segunda Divisão', image_url TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(guild_id, name), UNIQUE(guild_id, short_name)
);
CREATE TABLE IF NOT EXISTS players (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, club_id INTEGER,
 discord_id INTEGER, player_name TEXT NOT NULL, position TEXT NOT NULL DEFAULT 'Não informada', photo_url TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(club_id) REFERENCES clubs(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_players_guild_name ON players(guild_id, player_name);
CREATE TABLE IF NOT EXISTS competitions (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, name TEXT NOT NULL,
 season TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'planned',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(guild_id, name, season)
);
CREATE TABLE IF NOT EXISTS competition_entries (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, competition_id INTEGER NOT NULL,
 club_id INTEGER NOT NULL, group_code TEXT, seed INTEGER,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(competition_id, club_id),
 FOREIGN KEY(competition_id) REFERENCES competitions(id) ON DELETE CASCADE,
 FOREIGN KEY(club_id) REFERENCES clubs(id)
);
CREATE INDEX IF NOT EXISTS idx_competition_entries_group ON competition_entries(guild_id, competition_id, group_code);
CREATE TABLE IF NOT EXISTS season_movements (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, season TEXT NOT NULL,
 club_id INTEGER NOT NULL, from_division TEXT NOT NULL, to_division TEXT NOT NULL,
 competition_id INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(guild_id, season, club_id),
 FOREIGN KEY(club_id) REFERENCES clubs(id),
 FOREIGN KEY(competition_id) REFERENCES competitions(id)
);
CREATE INDEX IF NOT EXISTS idx_season_movements_history ON season_movements(guild_id,season,created_at);
CREATE TABLE IF NOT EXISTS matches (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, competition_id INTEGER NOT NULL,
 home_club_id INTEGER NOT NULL, away_club_id INTEGER NOT NULL, home_score INTEGER NOT NULL,
 away_score INTEGER NOT NULL, matchday INTEGER, status TEXT NOT NULL DEFAULT 'official',
 played_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, notes TEXT NOT NULL DEFAULT '',
 FOREIGN KEY(competition_id) REFERENCES competitions(id),
 FOREIGN KEY(home_club_id) REFERENCES clubs(id), FOREIGN KEY(away_club_id) REFERENCES clubs(id),
 CHECK(home_club_id <> away_club_id), CHECK(home_score >= 0), CHECK(away_score >= 0)
);
CREATE TABLE IF NOT EXISTS player_match_stats (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, match_id INTEGER NOT NULL,
 player_id INTEGER NOT NULL, club_id INTEGER NOT NULL, goals INTEGER NOT NULL DEFAULT 0,
 assists INTEGER NOT NULL DEFAULT 0, minutes_played INTEGER NOT NULL DEFAULT 0, rating REAL,
 updated_by INTEGER NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(match_id, player_id),
 FOREIGN KEY(match_id) REFERENCES matches(id) ON DELETE CASCADE,
 FOREIGN KEY(player_id) REFERENCES players(id),
 FOREIGN KEY(club_id) REFERENCES clubs(id),
 CHECK(goals >= 0), CHECK(assists >= 0),
 CHECK(rating IS NULL OR (rating >= 0 AND rating <= 10))
);
CREATE INDEX IF NOT EXISTS idx_player_match_stats_player ON player_match_stats(guild_id, player_id);
CREATE INDEX IF NOT EXISTS idx_player_match_stats_match ON player_match_stats(guild_id, match_id);
CREATE TABLE IF NOT EXISTS transfers (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, player_id INTEGER NOT NULL,
 from_club_id INTEGER, to_club_id INTEGER, kind TEXT NOT NULL, fee INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(player_id) REFERENCES players(id),
 FOREIGN KEY(from_club_id) REFERENCES clubs(id), FOREIGN KEY(to_club_id) REFERENCES clubs(id),
 CHECK(fee >= 0)
);
CREATE TABLE IF NOT EXISTS disciplinary_cases (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, player_id INTEGER,
 subject TEXT NOT NULL, allegation TEXT NOT NULL, decision TEXT NOT NULL DEFAULT 'pending',
 evidence TEXT NOT NULL DEFAULT '', appeal_status TEXT NOT NULL DEFAULT 'not_requested',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, decided_at TEXT,
 FOREIGN KEY(player_id) REFERENCES players(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS awards (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, competition_id INTEGER NOT NULL,
 player_id INTEGER, category TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'nominated',
 integrity_note TEXT NOT NULL DEFAULT '',
 FOREIGN KEY(competition_id) REFERENCES competitions(id),
 FOREIGN KEY(player_id) REFERENCES players(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS player_trophies (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, player_id INTEGER NOT NULL,
 trophy_name TEXT NOT NULL, category TEXT NOT NULL DEFAULT 'Competição',
 quantity INTEGER NOT NULL DEFAULT 1, season TEXT NOT NULL DEFAULT 'Carreira',
 image_url TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
 awarded_by INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(guild_id,player_id,trophy_name,season),
 FOREIGN KEY(player_id) REFERENCES players(id) ON DELETE CASCADE,
 CHECK(quantity >= 1 AND quantity <= 999)
);
CREATE INDEX IF NOT EXISTS idx_player_trophies_player
 ON player_trophies(guild_id,player_id);
CREATE TABLE IF NOT EXISTS friendly_challenges (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL,
 home_club_id INTEGER NOT NULL, away_club_id INTEGER,
 scheduled_at TEXT NOT NULL DEFAULT 'A combinar', notes TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'open', home_score INTEGER, away_score INTEGER,
 created_by INTEGER NOT NULL, accepted_by INTEGER,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(home_club_id) REFERENCES clubs(id),
 FOREIGN KEY(away_club_id) REFERENCES clubs(id),
 CHECK(away_club_id IS NULL OR home_club_id <> away_club_id),
 CHECK(home_score IS NULL OR home_score >= 0),
 CHECK(away_score IS NULL OR away_score >= 0)
);
CREATE INDEX IF NOT EXISTS idx_friendly_challenges_open ON friendly_challenges(guild_id,status,created_at);
CREATE TABLE IF NOT EXISTS hall_of_fame (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, player_id INTEGER,
 display_name TEXT NOT NULL, contribution TEXT NOT NULL, season TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'inducted', inducted_by INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(player_id) REFERENCES players(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_hall_of_fame_guild ON hall_of_fame(guild_id,status,created_at);
CREATE TABLE IF NOT EXISTS player_contracts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, player_id INTEGER NOT NULL,
 club_id INTEGER NOT NULL, start_date TEXT NOT NULL, end_date TEXT NOT NULL,
 monthly_salary INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'active',
 created_by INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(player_id) REFERENCES players(id),
 FOREIGN KEY(club_id) REFERENCES clubs(id),
 CHECK(monthly_salary >= 0), CHECK(end_date >= start_date)
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_contract_per_player
 ON player_contracts(player_id) WHERE status='active';
CREATE INDEX IF NOT EXISTS idx_contracts_guild_status_end ON player_contracts(guild_id,status,end_date);
CREATE TABLE IF NOT EXISTS player_loans (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, transfer_id INTEGER NOT NULL UNIQUE,
 player_id INTEGER NOT NULL, original_club_id INTEGER NOT NULL, loan_club_id INTEGER NOT NULL,
 start_date TEXT NOT NULL, end_date TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
 returned_at TEXT, created_by INTEGER NOT NULL,
 FOREIGN KEY(transfer_id) REFERENCES transfers(id),
 FOREIGN KEY(player_id) REFERENCES players(id),
 FOREIGN KEY(original_club_id) REFERENCES clubs(id),
 FOREIGN KEY(loan_club_id) REFERENCES clubs(id),
 CHECK(original_club_id <> loan_club_id), CHECK(end_date >= start_date)
);
CREATE INDEX IF NOT EXISTS idx_player_loans_due ON player_loans(guild_id,status,end_date);
CREATE TABLE IF NOT EXISTS player_movements (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, player_id INTEGER NOT NULL,
 from_club_id INTEGER, to_club_id INTEGER, movement_type TEXT NOT NULL,
 transfer_id INTEGER, loan_id INTEGER, fee INTEGER NOT NULL DEFAULT 0,
 actor_id INTEGER NOT NULL, notes TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(player_id) REFERENCES players(id),
 FOREIGN KEY(from_club_id) REFERENCES clubs(id),
 FOREIGN KEY(to_club_id) REFERENCES clubs(id),
 FOREIGN KEY(transfer_id) REFERENCES transfers(id),
 FOREIGN KEY(loan_id) REFERENCES player_loans(id),
 CHECK(fee >= 0)
);
CREATE INDEX IF NOT EXISTS idx_player_movements_history ON player_movements(guild_id,player_id,created_at);
CREATE TABLE IF NOT EXISTS club_requests (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 requester_id INTEGER NOT NULL,
 club_name TEXT NOT NULL,
 division TEXT NOT NULL DEFAULT 'Segunda Divisão',
 status TEXT NOT NULL DEFAULT 'pending',
 ticket_channel_id INTEGER,
 approved_club_id INTEGER,
 decided_by INTEGER,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 decided_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_club_requests_guild_status
 ON club_requests(guild_id,status,created_at);
CREATE TABLE IF NOT EXISTS press_releases (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 author_id INTEGER NOT NULL,
 title TEXT NOT NULL,
 category TEXT NOT NULL,
 body TEXT NOT NULL,
 source_url TEXT NOT NULL DEFAULT '',
 image_url TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'pending',
 review_channel_id INTEGER,
 reviewed_by INTEGER,
 reviewed_at TEXT,
 published_channel_id INTEGER,
 published_message_id INTEGER,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_press_releases_guild_status
 ON press_releases(guild_id,status,created_at);
CREATE TABLE IF NOT EXISTS press_settings (
 guild_id INTEGER PRIMARY KEY,
 channel_id INTEGER NOT NULL,
 updated_by INTEGER NOT NULL,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS roblox_links (
 guild_id INTEGER NOT NULL, discord_id INTEGER NOT NULL, roblox_user_id INTEGER NOT NULL,
 roblox_username TEXT NOT NULL, challenge TEXT NOT NULL DEFAULT '', verified_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(guild_id,discord_id), UNIQUE(guild_id,roblox_user_id)
);
CREATE TABLE IF NOT EXISTS player_cards (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, player_id INTEGER NOT NULL UNIQUE,
 original_image BLOB NOT NULL, mime_type TEXT NOT NULL, game_level INTEGER,
 ovr INTEGER, card_level INTEGER, game_goals INTEGER, game_assists INTEGER,
 game_matches INTEGER, status TEXT NOT NULL DEFAULT 'pending',
 submitted_by INTEGER NOT NULL, reviewed_by INTEGER, reviewed_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(player_id) REFERENCES players(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_player_cards_review ON player_cards(guild_id,status,created_at);
CREATE TABLE IF NOT EXISTS club_members (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, club_id INTEGER NOT NULL,
 discord_id INTEGER NOT NULL, role TEXT NOT NULL DEFAULT 'player',
 status TEXT NOT NULL DEFAULT 'active', added_by INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(guild_id,club_id,discord_id),
 FOREIGN KEY(club_id) REFERENCES clubs(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_club_members_user ON club_members(guild_id,discord_id,status);
CREATE TABLE IF NOT EXISTS club_announcements (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, club_id INTEGER NOT NULL,
 author_id INTEGER NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(club_id) REFERENCES clubs(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS club_messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, club_id INTEGER NOT NULL,
 discord_id INTEGER NOT NULL, body TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(club_id) REFERENCES clubs(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS community_messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 sender_id INTEGER NOT NULL,
 author_name TEXT NOT NULL,
 body TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_community_messages_feed
 ON community_messages(guild_id,id DESC);CREATE TABLE IF NOT EXISTS club_media (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 club_id INTEGER NOT NULL,
 uploader_id INTEGER NOT NULL,
 media_type TEXT NOT NULL,
 original_name TEXT NOT NULL,
 mime_type TEXT NOT NULL,
 caption TEXT NOT NULL DEFAULT '',
 file_data BLOB NOT NULL,
 size_bytes INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(club_id) REFERENCES clubs(id) ON DELETE CASCADE,
 CHECK(media_type IN ('image','video')),
 CHECK(size_bytes >= 0)
);
CREATE INDEX IF NOT EXISTS idx_club_media_feed
 ON club_media(guild_id,club_id,created_at DESC);

CREATE TABLE IF NOT EXISTS frs_web_sessions (
 session_hash TEXT PRIMARY KEY, discord_id INTEGER NOT NULL, user_data TEXT NOT NULL,
 expires_at INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS frs_site_accounts (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 username TEXT NOT NULL,
 username_key TEXT NOT NULL,
 display_name TEXT NOT NULL,
 password_hash TEXT NOT NULL,
 role TEXT NOT NULL DEFAULT 'member',
 status TEXT NOT NULL DEFAULT 'active',
 source_discord_id INTEGER,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 last_login_at TEXT,
 UNIQUE(guild_id,username_key),
 UNIQUE(guild_id,source_discord_id)
);
CREATE INDEX IF NOT EXISTS idx_frs_site_accounts_role
 ON frs_site_accounts(guild_id,role,status);
CREATE TABLE IF NOT EXISTS frs_site_sessions (
 session_hash TEXT PRIMARY KEY,
 account_id INTEGER NOT NULL,
 expires_at INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 last_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(account_id) REFERENCES frs_site_accounts(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_frs_site_sessions_account
 ON frs_site_sessions(account_id,expires_at);

CREATE TABLE IF NOT EXISTS frs_directorate_access (
 guild_id INTEGER NOT NULL, discord_id INTEGER NOT NULL, username TEXT NOT NULL DEFAULT '',
 roles TEXT NOT NULL DEFAULT '[]', active INTEGER NOT NULL DEFAULT 1,
 authorized_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(guild_id,discord_id)
);
CREATE TABLE IF NOT EXISTS audit_log (
 id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, actor_id INTEGER NOT NULL,
 action TEXT NOT NULL, entity TEXT NOT NULL, entity_id INTEGER, details TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS partners (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 company_name TEXT NOT NULL,
 company_name_key TEXT NOT NULL,
 category TEXT NOT NULL,
 contact_name TEXT NOT NULL,
 contact_email TEXT NOT NULL,
 website_url TEXT NOT NULL DEFAULT '',
 logo_url TEXT NOT NULL DEFAULT '',
 public_description TEXT NOT NULL DEFAULT '',
 proposal TEXT NOT NULL DEFAULT '',
 benefits TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'pending',
 submitted_by INTEGER NOT NULL,
 reviewed_by INTEGER,
 reviewed_at TEXT,
 admin_notes TEXT NOT NULL DEFAULT '',
 sort_order INTEGER NOT NULL DEFAULT 100,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(status IN ('pending','approved','rejected','paused')),
 CHECK(sort_order >= 0)
);
CREATE INDEX IF NOT EXISTS idx_partners_public
 ON partners(guild_id,status,sort_order,company_name_key);
CREATE INDEX IF NOT EXISTS idx_partners_applicant
 ON partners(guild_id,submitted_by,status);

CREATE TABLE IF NOT EXISTS partner_agreements (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 partner_id INTEGER NOT NULL UNIQUE REFERENCES partners(id) ON DELETE CASCADE,
 agreement_title TEXT NOT NULL DEFAULT '',
 agreement_summary TEXT NOT NULL DEFAULT '',
 start_date TEXT NOT NULL,
 end_date TEXT NOT NULL,
 renewal_notice_days INTEGER NOT NULL DEFAULT 30,
 status TEXT NOT NULL DEFAULT 'active',
 updated_by INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(status IN ('active','completed','terminated')),
 CHECK(renewal_notice_days BETWEEN 0 AND 365)
);
CREATE INDEX IF NOT EXISTS idx_partner_agreements_dates
 ON partner_agreements(guild_id,status,end_date);
CREATE TABLE IF NOT EXISTS partner_deliverables (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 partner_id INTEGER NOT NULL REFERENCES partners(id) ON DELETE CASCADE,
 title TEXT NOT NULL,
 details TEXT NOT NULL DEFAULT '',
 due_date TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'pending',
 created_by INTEGER NOT NULL,
 completed_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(status IN ('pending','in_progress','completed','cancelled'))
);
CREATE INDEX IF NOT EXISTS idx_partner_deliverables
 ON partner_deliverables(guild_id,partner_id,status,due_date);

CREATE TABLE IF NOT EXISTS partner_tournaments (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 partner_id INTEGER NOT NULL,
 created_by INTEGER NOT NULL,
 full_name TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '',
 event_start TEXT NOT NULL DEFAULT '',
 event_end TEXT NOT NULL DEFAULT '',
 image_name TEXT NOT NULL,
 image_mime TEXT NOT NULL,
 image_data BLOB NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending',
 admin_note TEXT NOT NULL DEFAULT '',
 reviewed_by INTEGER,
 reviewed_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(partner_id) REFERENCES partners(id) ON DELETE CASCADE,
 CHECK(status IN ('pending','approved','rejected','paused')),
 CHECK(length(full_name) BETWEEN 5 AND 160)
);
CREATE INDEX IF NOT EXISTS idx_partner_tournaments_public
 ON partner_tournaments(guild_id,status,event_start,id);
CREATE INDEX IF NOT EXISTS idx_partner_tournaments_partner
 ON partner_tournaments(guild_id,partner_id,status,id);

CREATE TABLE IF NOT EXISTS partner_tournament_teams (
 tournament_id INTEGER NOT NULL,
 club_id INTEGER NOT NULL,
 club_name_snapshot TEXT NOT NULL,
 club_short_snapshot TEXT NOT NULL,
 selected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(tournament_id,club_id),
 FOREIGN KEY(tournament_id) REFERENCES partner_tournaments(id) ON DELETE CASCADE,
 FOREIGN KEY(club_id) REFERENCES clubs(id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_partner_tournament_teams_club
 ON partner_tournament_teams(club_id,tournament_id);


"""

def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn

def initialize() -> None:
    migrated = _migrate_legacy_database()
    if migrated:
        import logging
        logging.getLogger("frs.database").warning(
            "Banco FRS migrado de %s para o armazenamento persistente %s; a origem foi preservada.",
            LEGACY_DB_PATH, DB_PATH,
        )
    with connect() as conn:
        conn.executescript(SCHEMA)
        # Migração segura para bancos criados antes dos campos de imagem.
        club_columns = {row["name"] for row in conn.execute("PRAGMA table_info(clubs)")}
        if "image_url" not in club_columns:
            conn.execute("ALTER TABLE clubs ADD COLUMN image_url TEXT NOT NULL DEFAULT ''")
        player_columns = {row["name"] for row in conn.execute("PRAGMA table_info(players)")}
        if "photo_url" not in player_columns:
            conn.execute("ALTER TABLE players ADD COLUMN photo_url TEXT NOT NULL DEFAULT ''")

        if "photo_data" not in player_columns:
            conn.execute("ALTER TABLE players ADD COLUMN photo_data BLOB")
        if "photo_mime" not in player_columns:
            conn.execute("ALTER TABLE players ADD COLUMN photo_mime TEXT")

        # Migrações aditivas: preservam dados das temporadas e partidas já existentes.
        migrations = {
            "clubs": {
                "image_data": "BLOB",
                "image_mime": "TEXT",
            },
            "player_cards": {
                "card_type": "TEXT NOT NULL DEFAULT 'Classic'",
            },
            "players": {
                "roblox_user_id": "INTEGER",
                "roblox_username": "TEXT NOT NULL DEFAULT ''",
            },
            "club_requests": {
                "image_data": "BLOB",
                "image_mime": "TEXT",
            },
            "competitions": {
                "division": "TEXT NOT NULL DEFAULT 'Segunda Divisão'",
                "champion_club_id": "INTEGER",
                "runner_up_club_id": "INTEGER",
                "closed_at": "TEXT",
                "category": "TEXT NOT NULL DEFAULT 'league'",
                "sort_order": "INTEGER NOT NULL DEFAULT 0",
                "archived_at": "TEXT",
            },
            "clubs": {
                "sort_order": "INTEGER NOT NULL DEFAULT 0",
            },
            "matches": {
                "stage": "TEXT NOT NULL DEFAULT 'grupos'",
                "group_code": "TEXT",
                "round_no": "INTEGER NOT NULL DEFAULT 1",
                "scheduled_at": "TEXT",
                "home_penalties": "INTEGER",
                "away_penalties": "INTEGER",
            },
            "player_match_stats": {
                "minutes_played": "INTEGER NOT NULL DEFAULT 0",
            },
            "frs_site_sessions": {
                "user_agent": "TEXT NOT NULL DEFAULT ''",
            },
            "disciplinary_cases": {
                "reporter_id": "INTEGER",
                "ticket_channel_id": "INTEGER",
                "decided_by": "INTEGER",
                "appeal_reason": "TEXT NOT NULL DEFAULT ''",
            },
        }
        for table, columns in migrations.items():
            existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            for column, definition in columns.items():
                if column not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def audit(conn: sqlite3.Connection, guild_id: int, actor_id: int, action: str,
          entity: str, entity_id: int | None = None, details: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_log(guild_id, actor_id, action, entity, entity_id, details) VALUES(?,?,?,?,?,?)",
        (guild_id, actor_id, action, entity, entity_id, details[:1000]),
    )
