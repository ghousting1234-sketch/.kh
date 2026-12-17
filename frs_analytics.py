from __future__ import annotations

from typing import Any


def competition_standings(conn, guild_id: int, competition_id: int) -> dict[str, Any] | None:
    """Build a public table from enrolled clubs and officially published results only."""
    competition = conn.execute(
        """SELECT id,name,season,division,status,category,archived_at
           FROM competitions WHERE id=? AND guild_id=?""",
        (competition_id, guild_id),
    ).fetchone()
    if not competition or competition["archived_at"]:
        return None

    rows = conn.execute(
        """
        WITH participants(club_id) AS (
            SELECT club_id FROM competition_entries
            WHERE guild_id=? AND competition_id=?
            UNION
            SELECT home_club_id FROM matches
            WHERE guild_id=? AND competition_id=? AND status='official'
            UNION
            SELECT away_club_id FROM matches
            WHERE guild_id=? AND competition_id=? AND status='official'
        )
        SELECT c.id,c.name,c.short_name,c.image_url,
               COUNT(m.id) AS played,
               SUM(CASE WHEN
                   (m.home_club_id=c.id AND m.home_score>m.away_score)
                   OR (m.away_club_id=c.id AND m.away_score>m.home_score)
                   THEN 1 ELSE 0 END) AS wins,
               SUM(CASE WHEN m.home_score=m.away_score THEN 1 ELSE 0 END) AS draws,
               SUM(CASE WHEN
                   (m.home_club_id=c.id AND m.home_score<m.away_score)
                   OR (m.away_club_id=c.id AND m.away_score<m.home_score)
                   THEN 1 ELSE 0 END) AS losses,
               SUM(CASE WHEN m.home_club_id=c.id THEN m.home_score
                        WHEN m.away_club_id=c.id THEN m.away_score ELSE 0 END) AS goals_for,
               SUM(CASE WHEN m.home_club_id=c.id THEN m.away_score
                        WHEN m.away_club_id=c.id THEN m.home_score ELSE 0 END) AS goals_against
        FROM participants p
        JOIN clubs c ON c.id=p.club_id AND c.guild_id=? AND c.status='approved'
        LEFT JOIN matches m ON m.guild_id=? AND m.competition_id=?
             AND m.status='official'
             AND (m.home_club_id=c.id OR m.away_club_id=c.id)
        GROUP BY c.id,c.name,c.short_name,c.image_url
        """,
        (guild_id, competition_id, guild_id, competition_id,
         guild_id, competition_id, guild_id, guild_id, competition_id),
    ).fetchall()

    table = []
    for row in rows:
        item = dict(row)
        item["played"] = int(item["played"] or 0)
        item["wins"] = int(item["wins"] or 0)
        item["draws"] = int(item["draws"] or 0)
        item["losses"] = int(item["losses"] or 0)
        item["goals_for"] = int(item["goals_for"] or 0)
        item["goals_against"] = int(item["goals_against"] or 0)
        item["goal_difference"] = item["goals_for"] - item["goals_against"]
        item["points"] = item["wins"] * 3 + item["draws"]
        table.append(item)
    table.sort(
        key=lambda item: (
            -item["points"], -item["goal_difference"], -item["goals_for"],
            -item["wins"], item["name"].casefold()
        )
    )
    for position, item in enumerate(table, 1):
        item["position"] = position

    return {"competition": dict(competition), "table": table,
            "source": "official_results", "points_per_win": 3}


def player_leaderboards(conn, guild_id: int, limit: int = 10) -> dict[str, list[dict[str, Any]]]:
    """Aggregate only FRS stats connected to official matches."""
    limit = max(1, min(int(limit), 25))
    rows = conn.execute(
        """
        SELECT p.id,p.player_name,p.photo_url,
               c.id AS club_id,c.name AS club_name,c.short_name AS club_short_name,
               COUNT(DISTINCT m.id) AS matches,
               COALESCE(SUM(s.goals),0) AS goals,
               COALESCE(SUM(s.assists),0) AS assists,
               COALESCE(SUM(s.minutes_played),0) AS minutes_played,
               AVG(s.rating) AS average_rating,
               COUNT(s.rating) AS rated_matches
        FROM players p
        JOIN player_match_stats s ON s.player_id=p.id AND s.guild_id=p.guild_id
        JOIN matches m ON m.id=s.match_id AND m.guild_id=s.guild_id AND m.status='official'
        LEFT JOIN clubs c ON c.id=p.club_id
        WHERE p.guild_id=? AND p.status='active'
        GROUP BY p.id,p.player_name,p.photo_url,c.id,c.name,c.short_name
        HAVING COUNT(DISTINCT m.id)>0
        """,
        (guild_id,),
    ).fetchall()
    base = [dict(row) for row in rows]
    scorers = sorted(base, key=lambda x: (-int(x["goals"] or 0), -int(x["assists"] or 0), x["player_name"].casefold()))
    assists = sorted(base, key=lambda x: (-int(x["assists"] or 0), -int(x["goals"] or 0), x["player_name"].casefold()))
    ratings = [x for x in base if x["average_rating"] is not None and int(x["rated_matches"] or 0) >= 3]
    ratings.sort(key=lambda x: (-float(x["average_rating"]), -int(x["rated_matches"]), x["player_name"].casefold()))

    def trim(items):
        output = []
        for row in items[:limit]:
            item = dict(row)
            if item["average_rating"] is not None:
                item["average_rating"] = round(float(item["average_rating"]), 2)
            output.append(item)
        return output

    return {
        "scorers": trim(scorers),
        "assists": trim(assists),
        "ratings": trim(ratings),
        "rating_minimum_matches": 3,
        "source": "official_matches_only",
    }
