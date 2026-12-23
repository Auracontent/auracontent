"""Jeton YouTube d'une chaîne, pour poser les miniatures (auracontent/services/publishing/youtube_thumbs.py).

À lancer UNE fois, sur ton ordinateur (il ouvre le navigateur) :

    python scripts/youtube_token.py <CLIENT_ID> <CLIENT_SECRET>

1. Connecte-toi avec le compte Google de la chaîne et choisis la chaîne (« C'est arrivé ici ») si on te le demande.
2. Accepte l'accès « Gérer vos vidéos YouTube » (miniatures) et « Afficher les rapports YouTube Analytics »
   (% regardé et abonnés gagnés, lus par le réalisateur : auracontent/channels/frontieres/stats.py).
3. Le script affiche le jeton de rafraîchissement : copie-le dans le secret GitHub YT_REFRESH_TOKEN_MYSTERY,
   et CLIENT_ID / CLIENT_SECRET dans YT_CLIENT_ID_MYSTERY / YT_CLIENT_SECRET_MYSTERY.

Le client OAuth (type « Application de bureau ») se crée dans Google Cloud Console, projet où l'API
« YouTube Data API v3 » est activée. Mets l'écran de consentement en « En production » : en mode « Test », le
jeton expire au bout de 7 jours. Aucune dépendance en plus de la bibliothèque standard.
"""
from __future__ import annotations

import http.server
import json
import sys
import urllib.parse
import urllib.request
import webbrowser

PORT = 8765
# miniatures (youtube.force-ssl) et nos chiffres : % regardé, abonnés gagnés (yt-analytics.readonly, 23/12/2026)
SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl https://www.googleapis.com/auth/yt-analytics.readonly"


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    client_id, secret = sys.argv[1], sys.argv[2]
    redirect = f"http://localhost:{PORT}"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
        "access_type": "offline", "prompt": "consent"})
    code = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            code["value"] = (q.get("code") or [""])[0]
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write("C'est bon, tu peux fermer cette page et revenir au terminal.".encode())

        def log_message(self, *a):
            pass

    print("Ouverture du navigateur… Si rien ne s'ouvre, colle cette adresse :\n" + url)
    webbrowser.open(url)
    with http.server.HTTPServer(("localhost", PORT), Handler) as srv:
        while "value" not in code:
            srv.handle_request()
    if not code["value"]:
        print("Accès refusé : aucun jeton.")
        return 1
    data = urllib.parse.urlencode({"code": code["value"], "client_id": client_id, "client_secret": secret,
                                   "redirect_uri": redirect, "grant_type": "authorization_code"}).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data) as r:
        tok = json.load(r)
    if "refresh_token" not in tok:
        print(f"Pas de jeton de rafraîchissement dans la réponse : {tok}")
        return 1
    print("\nJeton de rafraîchissement (secret GitHub YT_REFRESH_TOKEN_MYSTERY) :\n")
    print(tok["refresh_token"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
