"""Local review with the account wall on. Run python3 -m docs.growth_nfl.preview."""
import os

if __name__ == "__main__":
    os.environ.update(QB_PAYWALL="1", QB_ANALYTICS="0")
    import server
    with server.BoundedHTTPServer(("127.0.0.1", 8742), server.Handler) as http:
        http.live_mode = False
        http.serve_forever()
