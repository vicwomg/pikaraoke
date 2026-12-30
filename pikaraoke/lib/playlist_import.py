"""Match exported playlist metadata to the local catalogue, without network access."""

import csv
import io
from collections import defaultdict

from pikaraoke.lib.metadata_parser import normalize_for_comparison, regex_tidy


def match_csv(text, songs):
    """Return one preview row per CSV entry. Never guess between karaoke versions."""
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
    headers = {key.strip().lower(): key for key in reader.fieldnames or []}
    title_col = headers.get("track name") or headers.get("title")
    artist_col = next(
        (
            headers[k]
            for k in ("artist name(s)", "artist name", "artist", "artists")
            if k in headers
        ),
        None,
    )
    if not title_col or not artist_col:
        raise ValueError("Include Track Name and Artist Name(s) columns.")

    index = defaultdict(dict)
    for song in songs:
        if song["artist"] and song["title"]:
            keys = [song["artist"] + " " + song["title"]]
        else:
            keys = [song["label"], regex_tidy(song["label"])]
        for key in keys:
            index[normalize_for_comparison(key)][song["id"]] = song["label"]

    result = []
    for row in reader:
        if len(result) >= 1000:
            raise ValueError("Import up to 1,000 tracks at a time.")
        title = (row.get(title_col) or "").strip()
        artist = (row.get(artist_col) or "").strip()
        hits = {}
        if title and artist:
            for key in (artist + " " + title, title + " " + artist):
                hits.update(index.get(normalize_for_comparison(key), {}))
        item = {"track": f"{artist} — {title}", "status": "Ambiguous" if hits else "Missing"}
        if len(hits) == 1:
            song_id, label = next(iter(hits.items()))
            item.update(song_id=song_id, status=label)
        result.append(item)
    return result
