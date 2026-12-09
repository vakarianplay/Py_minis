import argparse
import getpass
import hashlib
import sys

from app.config import Config
from app.github_uploader import GitHubUploader
from app.jobs import UploadQueue
from app.security import RateLimiter, SessionStore, TokenValidator
from app.server import run_server


def hash_token() -> None:
    token = getpass.getpass("Create an access token for the web interface: ")
    print("\naccess_token_sha256:", hashlib.sha256(token.encode()).hexdigest())


def check_github(uploader: GitHubUploader) -> None:
    """Check repository availability and GitHub token validity."""
    print("Checking access to the GitHub repository...")
    warning = uploader.check()
    if warning:
        print(f"WARNING: {warning}", file=sys.stderr)
        print("WARNING: uploads will fail until this issue is resolved. "
              "Check github.token / github.repo / github.branch in config.yml.",
              file=sys.stderr)
    else:
        print("GitHub repository is accessible and the token is valid.")


def main() -> None:
    parser = argparse.ArgumentParser(description="GitHub image host (stdlib edition)")
    parser.add_argument("--config", default="config.yml")
    parser.add_argument("--hash-token", action="store_true",
                        help="generate an access-token hash for config.yml")
    parser.add_argument("--check", action="store_true",
                        help="only check GitHub access and exit")
    parser.add_argument("--skip-check", action="store_true",
                        help="skip the GitHub check when starting the server")
    args = parser.parse_args()

    if args.hash_token:
        hash_token()
        return

    cfg = Config.from_yaml(args.config)
    uploader = GitHubUploader(cfg.github)

    if args.check:
        check_github(uploader)
        return

    if not args.skip_check:
        check_github(uploader)

    run_server(
        cfg,
        jobs=UploadQueue(uploader, cfg.security.max_pending_jobs),
        sessions=SessionStore(cfg.security.sessions_file,
                              cfg.security.session_ttl_hours,
                              cfg.security.remember_ttl_days),
        validator=TokenValidator(cfg.security.access_token_sha256),
        limiter=RateLimiter(cfg.security.auth_attempts_per_minute),
    )


if __name__ == "__main__":
    main()
