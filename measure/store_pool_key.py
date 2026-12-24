#!/usr/bin/env python3
"""Lets the pool test on GitHub's machines read Ayman's PRIVATE repository
of the opponents' programs, without any step in a browser.

Why (advisor's note of 23 December 2026, 4:50 pm): the browser page that
stores a key for the pool test ("Add secret") failed for Ayman every time,
with no reason given. This does the same job from the PC with one
double-click: 22-Store-Pool-Key.bat. Run by Ayman himself; the job runner
never runs it.

What it does, and nothing else:
  1. asks Git for the GitHub sign-in that is already stored on this PC
     (the one "git push" uses); it is used for the steps below and is
     never shown or saved;
  2. checks that <owner>/trinity-opponents exists, is PRIVATE, and holds
     the five programs (it stops if the repository can be read by anyone);
  3. makes a new key pair on this PC (ssh-keygen, which comes with Git);
  4. puts the PUBLIC half on trinity-opponents as a READ-ONLY "deploy key"
     (it can read that one repository and nothing else; it cannot change
     it);
  5. stores the PRIVATE half as the secret OPPONENTS_DEPLOY_KEY of the
     trinity repository, encrypted on this PC for GitHub (GitHub accepts a
     secret only in that form), so that only the pool test's workflow can
     use it;
  6. only then removes an older deploy key this tool made (so until the
     new pair works, an older pair that worked is left as it was);
  7. deletes its temporary files.
If GitHub refuses step 5, the deploy key of step 4 is removed again, so a
failed run leaves nothing behind (referee's verdict of 23 December 2026).
It needs the Python package PyNaCl for step 5 and offers to install it if
it is missing. It downloads nothing else and changes nothing else.
"""

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

NEED = ["akimbo-1.0.0.exe", "Patricia.exe", "Bread.exe", "Prune.exe", "Hobbes.exe"]
SECRET = "OPPONENTS_DEPLOY_KEY"
TITLE = "trinity pool test (read-only)"

GREEN, RED, CYAN, PLAIN = "\033[92m", "\033[91m", "\033[96m", "\033[0m"


def step(text):
    print(f"\n{CYAN}==> {text}{PLAIN}")


def stop(text):
    """A plain message and the end. Callers undo their own half-done step
    first (see take_back), so that "nothing else was changed" is true."""
    print(f"\n{RED}PROBLEM: {text}{PLAIN}")
    print((HALF_DONE[0] or "Nothing else was changed.") + " Send this window to Claude as a screenshot.")
    sys.exit(1)


# Set while a deploy key has been added and its secret is not stored yet,
# so that a stop in between (the internet dropping, say) says what is left.
HALF_DONE = [""]


def take_back(api, private, key_id):
    """Removes the deploy key this run added, when the step after it failed.
    Returns the sentence to show."""
    s, _ = api.call("DELETE", f"/repos/{private}/keys/{key_id}", ok=(204,))
    if s == 204:
        HALF_DONE[0] = ""
        return "The deploy key this run added was removed again."
    return (f"The deploy key this run added could NOT be removed again (answer {s}); it is read-only "
            "and useless without the secret, and the next run removes it.")


class Api:
    def __init__(self, base, token):
        self.base, self.token = base.rstrip("/"), token

    def call(self, method, path, body=None, ok=(200,)):
        """Returns (status, parsed JSON or None). A status not in `ok` comes
        back with GitHub's message; only a failed connection stops here."""
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Authorization", "Bearer " + self.token)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        req.add_header("User-Agent", "trinity-store-pool-key")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                status, raw = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read()
        except (urllib.error.URLError, OSError) as e:
            stop(f"GitHub could not be reached ({e}). Check the internet connection and try again.")
        try:
            parsed = json.loads(raw.decode()) if raw else None
        except ValueError:
            parsed = None
        if status not in ok:
            why = parsed.get("message", "") if isinstance(parsed, dict) else ""
            return status, {"refused": True, "message": why}
        return status, parsed


def stored_signin():
    """The GitHub sign-in Git keeps on this PC (what `git push` uses)."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        p = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                           capture_output=True, text=True, timeout=180, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        stop(f"Git could not be asked for the stored GitHub sign-in ({e}).")
    fields = dict(line.split("=", 1) for line in p.stdout.splitlines() if "=" in line)
    if p.returncode != 0 or not fields.get("password"):
        stop("Git has no GitHub sign-in stored on this PC (the one 'git push' uses).")
    return fields["password"]


def find_ssh_keygen():
    found = shutil.which("ssh-keygen")
    if found:
        return found
    try:
        exec_path = subprocess.run(["git", "--exec-path"], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        exec_path = ""
    here = exec_path
    for _ in range(4):   # .../Git/mingw64/libexec/git-core -> .../Git
        here = os.path.dirname(here)
        cand = os.path.join(here, "usr", "bin", "ssh-keygen.exe")
        if here and os.path.isfile(cand):
            return cand
    return None


def load_nacl(may_install):
    try:
        from nacl import encoding, public
        return encoding, public
    except ImportError:
        pass
    if not may_install:
        stop("The Python package PyNaCl is missing.")
    print("The Python package PyNaCl is needed to encrypt the key for GitHub, and it is not installed.")
    if input("Install it now with pip? Type Y and press Enter (anything else stops): ").strip().lower() != "y":
        stop("PyNaCl was not installed, so the key cannot be encrypted for GitHub.")
    r = subprocess.run([sys.executable, "-m", "pip", "install", "pynacl"])
    if r.returncode != 0:
        stop("pip could not install PyNaCl.")
    try:
        from nacl import encoding, public
        return encoding, public
    except ImportError:
        stop("PyNaCl was installed but still cannot be loaded.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--owner", default="ayman803")
    ap.add_argument("--private-repository", default="trinity-opponents")
    ap.add_argument("--public-repository", default="trinity")
    ap.add_argument("--api", default="https://api.github.com", help="for trying this tool against a stand-in")
    ap.add_argument("--yes", action="store_true", help="do not ask before changing anything (for trying it)")
    a = ap.parse_args()
    os.system("")   # lets the Windows console show the colours
    private, public_repo = f"{a.owner}/{a.private_repository}", f"{a.owner}/{a.public_repository}"

    print(f"This gives the pool test on GitHub's machines READ-ONLY access to {private},")
    print("with a key made on this PC. Nothing is shown or sent anywhere except to GitHub.")

    step("The GitHub sign-in stored on this PC")
    token = os.environ.get("TRINITY_STORE_KEY_TEST_TOKEN") or stored_signin()
    api = Api(a.api, token)
    status, me = api.call("GET", "/user")
    if status != 200:
        stop(f"GitHub did not accept the stored sign-in (answer {status}: {me.get('message', '')}).")
    print(f"Signed in to GitHub as {me.get('login', '?')}.")

    step(f"Checking {private}")
    status, repo = api.call("GET", f"/repos/{private}")
    if status == 404:
        stop(f"{private} was not found. Create it first (private) and double-click 21-Upload-Opponents.bat.")
    if status != 200:
        stop(f"GitHub refused to show {private} (answer {status}: {repo.get('message', '')}).")
    if not repo.get("private"):
        stop(f"{private} is NOT private: anyone can read it. Other people's programs are not ours to hand out.")
    status, files = api.call("GET", f"/repos/{private}/contents/")
    names = [f.get("name") for f in files] if status == 200 and isinstance(files, list) else []
    missing = [n for n in NEED if n not in names]
    if missing:
        stop(f"{private} does not hold {', '.join(missing)}. Double-click 21-Upload-Opponents.bat first.")
    print("It is private and holds the five programs.")

    step("Tools on this PC")
    keygen = find_ssh_keygen()
    if not keygen:
        stop("ssh-keygen was not found (it comes with Git for Windows).")
    encoding, public = load_nacl(may_install=True)
    print("ssh-keygen and PyNaCl are there.")

    if not a.yes:
        print(f"\nNext: a new READ-ONLY key for {private}, stored as the secret {SECRET} of {public_repo}.")
        if input("Type Y and press Enter to go on (anything else stops): ").strip().lower() != "y":
            print("Stopped. Nothing was changed.")
            return 0

    work = tempfile.mkdtemp(prefix="trinity-pool-key-")
    try:
        step("Making the key pair on this PC")
        key_file = os.path.join(work, "key")
        r = subprocess.run([keygen, "-t", "ed25519", "-N", "", "-C", TITLE, "-f", key_file, "-q"],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.isfile(key_file) or not os.path.isfile(key_file + ".pub"):
            stop(f"ssh-keygen could not make the key ({(r.stderr or r.stdout).strip()[:200]}).")
        with open(key_file, "r", encoding="ascii") as f:
            private_half = f.read()
        with open(key_file + ".pub", "r", encoding="ascii") as f:
            public_half = f.read().strip()
        print("Made (it stays in a temporary folder until the end of this run).")

        step(f"The read-only deploy key on {private}")
        status, keys = api.call("GET", f"/repos/{private}/keys?per_page=100")
        if status != 200:
            stop(f"GitHub refused to list the deploy keys of {private} (answer {status}: {keys.get('message', '')}). "
                 "The stored sign-in may not be allowed to manage this repository.")
        # Older keys of this tool are removed only at the end, once the new
        # pair works: a run that fails must leave a working older pair alone.
        older = [k["id"] for k in keys if k.get("title") == TITLE]
        status, made = api.call("POST", f"/repos/{private}/keys",
                                {"title": TITLE, "key": public_half, "read_only": True}, ok=(201,))
        if status != 201:
            stop(f"GitHub refused the new deploy key (answer {status}: {made.get('message', '')}).")
        HALF_DONE[0] = ("The deploy key this run added is still on the repository (read-only, useless without "
                        "the secret; the next run removes it). Nothing else was changed.")
        if not made.get("read_only"):
            stop("GitHub did not mark the new key read-only. " + take_back(api, private, made["id"]))
        print("Added, read-only.")

        step(f"The secret {SECRET} of {public_repo}")
        status, pk = api.call("GET", f"/repos/{public_repo}/actions/secrets/public-key")
        if status != 200:
            stop(f"GitHub refused the first step of storing a secret in {public_repo} (answer {status}: "
                 f"{pk.get('message', '')}). {take_back(api, private, made['id'])}")
        sealed = public.SealedBox(public.PublicKey(pk["key"].encode(), encoding.Base64Encoder)).encrypt(private_half.encode())
        status, put = api.call("PUT", f"/repos/{public_repo}/actions/secrets/{SECRET}",
                               {"encrypted_value": base64.b64encode(sealed).decode(), "key_id": pk["key_id"]},
                               ok=(201, 204))
        if status not in (201, 204):
            stop(f"GitHub refused to store the secret (answer {status}: {put.get('message', '')}). "
                 f"{take_back(api, private, made['id'])}")
        status, seen = api.call("GET", f"/repos/{public_repo}/actions/secrets/{SECRET}")
        if status != 200 or seen.get("name") != SECRET:
            # GitHub accepted the secret, so the new deploy key is its other
            # half and stays; the older key stays too. Said as it is.
            HALF_DONE[0] = "The new deploy key was left in place, and so was any older one."
            stop(f"The secret was sent and accepted, but GitHub does not list it (answer {status}).")
        HALF_DONE[0] = ""
        print(f"Stored (GitHub shows its name, {seen['name']}, and never its contents).")

        for kid in older:
            s, _ = api.call("DELETE", f"/repos/{private}/keys/{kid}", ok=(204,))
            if s == 204:
                print("Removed this tool's older key (the new one has taken its place).")
            else:
                print(f"This tool's older key could not be removed (answer {s}). It is read-only and no longer "
                      "used; nothing depends on it.")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print(f"\n{GREEN}DONE. The pool test can now read {private}. Nothing to send: the agents start it by themselves.{PLAIN}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
