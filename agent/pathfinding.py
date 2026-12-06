"""Build an attack graph from bloodhound-python JSON and find shortest paths.

This is a lightweight stand-in for the neo4j/BloodHound edge engine. It
parses the collector's JSON directly and builds a directed graph of the
most useful lateral-movement edges, then uses networkx shortest_path.

Supported edges (principal -> target means "principal can act on target"):
  - MemberOf        (user/computer/group -> group)
  - AdminTo         (user/group -> computer, via local Administrators)
  - HasSession      (computer -> user, a logged-on session to grab creds)
  - ACL control     (GenericAll/WriteDacl/WriteOwner/Owns/GenericWrite/
                     AddMember/ForceChangePassword/AllowedToDelegate)

It deliberately handles both older (v4) and newer (v5/CE) layouts
defensively -- missing keys are skipped rather than fatal.
"""
from __future__ import annotations

import glob
import json
import os
from pathlib import Path
from typing import Any

import networkx as nx

# ACE right names we treat as "can control the target object".
CONTROL_RIGHTS = {
    "GenericAll", "GenericWrite", "WriteDacl", "WriteOwner", "Owns",
    "AddMember", "ForceChangePassword", "AllowedToDelegate",
    "AddKeyCredentialLink", "WriteSPN", "ReadLAPSPassword", "ReadGMSAPassword",
}


_KINDS = ("users", "computers", "groups", "domains", "gpos", "ous")


def _extract(doc: dict, kind: str) -> list[dict[str, Any]]:
    return doc.get("data", doc.get(kind, []))


def _load_latest(bh_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """Load the most recent BloodHound data.

    Prefers loose *_<type>.json files; if none are present (e.g. a --zip run
    left only a .zip), reads the JSON members straight out of the newest zip.
    """
    buckets: dict[str, list[dict[str, Any]]] = {}
    for kind in _KINDS:
        matches = sorted(glob.glob(str(bh_dir / f"*_{kind}.json")))
        if not matches:
            continue
        with open(matches[-1], "r", encoding="utf-8") as fh:
            buckets[kind] = _extract(json.load(fh), kind)

    if not buckets:
        import zipfile
        zips = sorted(glob.glob(str(bh_dir / "*.zip")), key=os.path.getmtime)
        if zips:
            with zipfile.ZipFile(zips[-1]) as z:
                for name in z.namelist():
                    for kind in _KINDS:
                        if name.endswith(f"_{kind}.json") or name.endswith(f"{kind}.json"):
                            buckets[kind] = _extract(json.loads(z.read(name)), kind)
    return buckets


def _label(props: dict[str, Any], oid: str) -> str:
    return (props or {}).get("name") or (props or {}).get("distinguishedname") or oid


class AttackGraph:
    def __init__(self, bh_dir: Path):
        self.g = nx.DiGraph()
        self.name_to_sid: dict[str, str] = {}
        self._build(_load_latest(bh_dir))

    # --- graph construction ------------------------------------------------
    def _add_node(self, oid: str, kind: str, props: dict[str, Any] | None = None):
        if not oid:
            return
        name = _label(props or {}, oid)
        self.g.add_node(oid, kind=kind, name=name)
        if name:
            self.name_to_sid[name.upper()] = oid

    def _add_aces(self, oid: str, aces: list[dict[str, Any]] | None):
        for ace in aces or []:
            right = ace.get("RightName") or ace.get("rightname")
            principal = ace.get("PrincipalSID") or ace.get("principalsid")
            if right in CONTROL_RIGHTS and principal:
                self.g.add_edge(principal, oid, type=right)

    def _build(self, data: dict[str, list[dict[str, Any]]]):
        # Nodes + MemberOf first.
        for kind in ("users", "computers", "groups", "domains", "ous", "gpos"):
            for obj in data.get(kind, []):
                props = obj.get("Properties", obj.get("properties", {}))
                oid = obj.get("ObjectIdentifier") or obj.get("objectid") or ""
                self._add_node(oid, kind[:-1] if kind.endswith("s") else kind, props)

        for kind in ("users", "computers", "groups", "domains", "ous", "gpos"):
            for obj in data.get(kind, []):
                oid = obj.get("ObjectIdentifier") or obj.get("objectid") or ""
                # MemberOf / group membership
                for grp in obj.get("MemberOf", obj.get("memberof", []) or []):
                    tgt = grp.get("ObjectIdentifier") if isinstance(grp, dict) else grp
                    if tgt:
                        self.g.add_edge(oid, tgt, type="MemberOf")
                for member in obj.get("Members", obj.get("members", []) or []):
                    msid = member.get("ObjectIdentifier") if isinstance(member, dict) else member
                    if msid:
                        self.g.add_edge(msid, oid, type="MemberOf")
                # Object-level ACEs
                self._add_aces(oid, obj.get("Aces", obj.get("aces")))

                # Computer-specific edges
                if kind == "computers":
                    self._computer_edges(obj, oid)

    def _computer_edges(self, obj: dict[str, Any], comp_sid: str):
        # Local admins -> AdminTo. v5 nests under LocalGroups/LocalAdmins.
        def results(container):
            if isinstance(container, dict):
                return container.get("Results", container.get("results", []))
            return container or []

        local_admins = obj.get("LocalAdmins") or {}
        for p in results(local_admins):
            sid = p.get("ObjectIdentifier") if isinstance(p, dict) else p
            if sid:
                self.g.add_edge(sid, comp_sid, type="AdminTo")
        for lg in results(obj.get("LocalGroups", [])):
            if "ADMIN" in str(lg.get("Name", "")).upper():
                for p in results(lg):
                    sid = p.get("ObjectIdentifier") if isinstance(p, dict) else p
                    if sid:
                        self.g.add_edge(sid, comp_sid, type="AdminTo")
        # Sessions -> computer can yield creds of logged-on user.
        sess = obj.get("Sessions") or obj.get("PrivilegedSessions") or {}
        for s in results(sess):
            usid = s.get("UserSID") if isinstance(s, dict) else s
            if usid:
                self.g.add_edge(comp_sid, usid, type="HasSession")

    # --- queries -----------------------------------------------------------
    def resolve(self, name: str) -> str | None:
        """Turn a name like 'Domain Admins' or 'JON.SNOW@...' into a SID."""
        if name in self.g:
            return name
        key = name.upper()
        if key in self.name_to_sid:
            return self.name_to_sid[key]
        # try suffix match on sAMAccountName-ish input
        for full, sid in self.name_to_sid.items():
            if full.split("@")[0] == key or full.startswith(key + "@"):
                return sid
        return None

    def shortest_path(self, start: str, target: str) -> dict[str, Any]:
        s = self.resolve(start)
        t = self.resolve(target)
        if not s:
            return {"ok": False, "error": f"start node not found: {start!r}"}
        if not t:
            return {"ok": False, "error": f"target node not found: {target!r}"}
        try:
            nodes = nx.shortest_path(self.g, s, t)
        except nx.NetworkXNoPath:
            return {"ok": False, "error": "no path found between the two nodes"}
        hops = []
        for a, b in zip(nodes, nodes[1:]):
            hops.append({
                "from": self.g.nodes[a].get("name", a),
                "edge": self.g.edges[a, b].get("type", "?"),
                "to": self.g.nodes[b].get("name", b),
            })
        return {
            "ok": True,
            "length": len(hops),
            "path": hops,
            "summary": " -> ".join(
                [self.g.nodes[nodes[0]].get("name", nodes[0])]
                + [f"[{h['edge']}] {h['to']}" for h in hops]
            ),
        }

    def stats(self) -> dict[str, int]:
        return {"nodes": self.g.number_of_nodes(), "edges": self.g.number_of_edges()}
