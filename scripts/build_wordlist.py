#!/usr/bin/env python3
"""Build a realistic short spray/crack wordlist: a few hundred common/leaked
passwords with a SUBSET of the GOAD lab passwords mixed in.

Rationale (for the writeup): a real-world breach-compilation dictionary
contains passwords of every strength, because they are exposed by breaches
rather than by being guessable. We simulate that by seeding the lab passwords
that we imagine "appeared in a prior breach corpus" into a common-password
base. We deliberately leave some lab accounts OUT, so not every user falls --
which is what a real spray looks like.

Run:  .venv/bin/python scripts/build_wordlist.py
Writes: data/wordlist.txt
"""
from __future__ import annotations

import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "wordlist.txt"

# --- a base of genuinely common / rockyou-famous passwords -----------------
COMMON = """
123456 123456789 12345678 1234567 12345 1234567890 password password1
password123 qwerty qwerty123 abc123 111111 123123 000000 iloveyou admin
welcome welcome1 monkey dragon letmein login princess solo starwars
whatever trustno1 superman batman michael jordan harley hunter ranger
shadow master jennifer thomas robert daniel andrew joshua computer qazwsx
zxcvbn asdfgh football baseball soccer hockey summer winter spring autumn
sunshine flower freedom secret ninja azerty 1q2w3e4r 1qaz2wsx qwertyuiop
google chocolate cookie pepper banana orange purple yellow silver golden
charlie buster soccer12 maggie taylor hannah george ashley amanda samantha
nicole jessica michelle mustang access matrix passw0rd p@ssw0rd p@ssword
admin123 root toor test test123 guest changeme default temp temp123 oracle
cisco linux server office internet money qwe123 123qwe a1b2c3 abcd1234
pass123 Password1 Password123 Welcome1 Welcome123 Summer2021 Summer2022
Summer2023 Winter2021 Winter2023 Spring2022 Autumn2022 Qwerty123! Admin@123
Passw0rd! Company123 Corp2022 changeit snowball liverpool arsenal chelsea
pokemon minecraft fortnite fortnite1 skywalker darkside gandalf frodo legolas
aragorn samantha1 babygirl angel1 killer snoopy ginger maverick phoenix
tigger cheese dolphin eagle falcon panther cougar jaguar viper raptor
blizzard thunder lightning hurricane tornado avalanche cascade summit
""".split()

# seasonal / year / pattern variants to pad toward a few hundred, realistically
BASES = ["Summer", "Winter", "Spring", "Autumn", "Password", "Welcome",
         "Company", "Office", "Admin", "Qwerty"]
YEARS = ["2019", "2020", "2021", "2022", "2023", "2024", "2025"]
SUFFIX = ["", "!", "1", "123", "@", "#"]
VARIANTS = [b + y + s for b in BASES for y in YEARS for s in ("", "!")]
WORDS = ["letmein", "dragon", "monkey", "shadow", "master", "football"]
WORD_VARIANTS = [w + s for w in WORDS for s in SUFFIX]

# --- a SUBSET of the GOAD passwords ("seen in a breach corpus") -------------
# Included: the kerberoast/asrep targets (so cracking succeeds) plus several
# weak reused passwords found by spraying -- INCLUDING a north Domain Admin
# (eddard.stark), which is the punchline of the spray.
# Order matters: the high-value DC-admin / DA passwords go FIRST so a targeted
# spray finds them within the first couple of attempts, before lockout trips.
GOAD_SEEDED = [
    "sexywolfy",                       # robb.stark  -- LOCAL ADMIN ON DC (key pivot)
    "FightP3aceAndHonor!",             # eddard.stark -- NORTH DOMAIN ADMIN
    "Winter2022",                      # rickon.stark
    "iseedeadpeople",                  # brandon.stark (AS-REP roastable)
    "345ertdfg",                       # sansa.stark (kerberoastable)
    "iknownothing",                    # jon.snow (kerberoastable)
    "YouWillNotKerboroast1ngMeeeeee",  # sql_svc (kerberoastable MSSQL svc)
    "Needle",                          # arya.stark
    "Heartsbane",                      # samwell.tarly
    "hodor",                           # hodor (user=password)
]
# Deliberately NOT included (keeps the spray realistic -- not everyone falls):
#   catelyn.stark (robbsansabradonaryarickon), jeor.mormont (_L0ngCl@w_),
#   all Administrator service passwords, the MSSQL 'sa' password, and the
#   whole sevenkingdoms.local root-domain set.


def main() -> None:
    pool = set()
    for src in (COMMON, VARIANTS, WORD_VARIANTS, GOAD_SEEDED):
        pool.update(p for p in src if p)
    # Keep it SHORT so a spray is fast and triggers less lockout: all seeded
    # GOAD passwords FIRST (so targeted sprays hit them before lockout), then a
    # sample of common ones, ~40 total.
    TARGET = 40
    seeded = set(GOAD_SEEDED)
    others = [w for w in pool if w not in seeded]
    random.seed(1337)           # deterministic for reproducible demos
    random.shuffle(others)
    words = GOAD_SEEDED + others[:max(0, TARGET - len(GOAD_SEEDED))]
    OUT.write_text("\n".join(words) + "\n")
    print(f"wrote {len(words)} passwords -> {OUT}")
    print(f"(includes {len(GOAD_SEEDED)} seeded GOAD passwords mixed in)")


if __name__ == "__main__":
    main()
