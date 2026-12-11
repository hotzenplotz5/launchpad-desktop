"""Read-only, bounded GitHub evidence for a single explicit Codex analysis.

The existing GitHub read adapter and pinned-tree verifier own all remote reads.
No model-provided repository, URL, credentials, mutation or executable command.
"""
import json
import re
from time import monotonic
from urllib.parse import quote

from .launchpad import Cancelled
from .git_discovery import _repo_path
from .packaging_draft import PinnedTree, _path_ok
from .project_overview import _sha

MAX_CALLS = 12
MAX_READS = 36
MAX_OUTPUT = 28000
MAX_FILE_OUTPUT = 9000


def _tool(name, description, properties, required):
    return {"type": "function", "name": name, "description": description,
            "inputSchema": {"type": "object", "properties": properties,
                            "required": required, "additionalProperties": False}}


STR = {"type": "string"}
TOOLS = (
    _tool("github_branches", "List observed branches in the selected public GitHub repository (bounded first page).", {}, []),
    _tool("github_branch", "Resolve an exact branch name to its current commit in the selected repository.",
          {"branch": STR}, ["branch"]),
    _tool("github_list_files", "List immediate entries in a directory of an observed commit; empty path means root.",
          {"ref": STR, "path": STR}, ["ref", "path"]),
    _tool("github_read_file", "Read verified public text from an observed commit, up to 120 lines. Reference evidence only.",
          {"ref": STR, "path": STR, "start_line": {"type": "integer", "minimum": 1}}, ["ref", "path"]),
    _tool("github_history", "Read up to ten recent commits reachable from an observed commit.",
          {"ref": STR}, ["ref"]),
    _tool("github_compare", "Compare two observed commit SHAs; show ancestry and bounded changed-file summaries.",
          {"base": STR, "head": STR}, ["base", "head"]),
)
SPECS = {tool["name"]: tool["inputSchema"] for tool in TOOLS}


class GitHubEvidence:
    def __init__(self, repository, commit, cancelled, *, repo_id="", getter=None, redact=None):
        from .package_refresh import _package_github_get
        from .codex_repair import _safe_evidence
        if not _sha(commit):
            raise ValueError("No verified source commit")
        self.repository = repository
        self.base = _repo_path(repository)
        self.repo_id = repo_id
        self.cancelled = cancelled
        self.getter = getter or _package_github_get
        self.redact = redact or _safe_evidence
        self.known = {commit}
        self.cache = {}
        self.trees = {}
        self.calls = 0
        self.reads = 0
        self.remaining = MAX_OUTPUT
        self.deadline = float("inf")
        self.audit = []
        self.metadata = None

    def _check(self):
        if self.cancelled.is_set():
            raise Cancelled()
        if monotonic() >= self.deadline:
            raise ValueError("Analysis time budget exhausted")

    def _get(self, path, cancelled, params=None):
        self._check()
        if path != self.base and not path.startswith(self.base + "/"):
            raise ValueError("Repository scope mismatch")
        key = (path, tuple(sorted((params or {}).items())))
        if key not in self.cache:
            if self.reads >= MAX_READS:
                raise ValueError("GitHub read budget exhausted")
            self.reads += 1
            self.cache[key] = self.getter(path, cancelled, params) if params else self.getter(path, cancelled)
        return self.cache[key]

    def _verify_repository(self):
        if self.metadata is None:
            meta, _ = self._get(self.base, self.cancelled)
            if (not isinstance(meta, dict) or meta.get("private") is not False
                    or str(meta.get("full_name", "")).casefold() != self.repository.casefold()
                    or not meta.get("node_id")
                    or (self.repo_id and meta["node_id"] != self.repo_id)):
                raise ValueError("Public repository identity not confirmed")
            self.metadata = meta

    def _ref(self, value):
        if not isinstance(value, str) or value not in self.known or not _sha(value):
            raise ValueError("Use an observed full commit SHA from this analysis")
        return value

    def _path(self, value, *, root=False):
        if root and value == "":
            return value
        if (not isinstance(value, str) or not _path_ok(value, (value,))
                or len(value.split("/")) > 12):
            raise ValueError("Unsupported repository path")
        return value

    def _tree(self, ref):
        if ref not in self.trees:
            self.trees[ref] = PinnedTree(self.base, ref, self.cancelled, self._get)
        return self.trees[ref]

    def _branch(self, item):
        name = item.get("name")
        sha = _sha((item.get("commit") or {}).get("sha"))
        if not isinstance(name, str) or not name or not sha:
            return None
        self.known.add(sha)
        return {"branch": name, "commit": sha}

    def _read(self, tool, args):
        self._verify_repository()
        if tool == "github_branches":
            values, more = self._get(self.base + "/branches", self.cancelled, {"per_page": 30})
            if not isinstance(values, list):
                raise ValueError("Branch list unavailable")
            branches = [self._branch(item) for item in values[:30] if isinstance(item, dict)]
            return {"default_branch": self.metadata.get("default_branch"),
                    "branches": [item for item in branches if item],
                    "partial": bool(more or len(values) > 30)}
        if tool == "github_branch":
            name = args["branch"]
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}", name) or ".." in name:
                raise ValueError("Unsupported branch name")
            value, _ = self._get(self.base + "/branches/" + quote(name, safe=""), self.cancelled)
            if value.get("name") != name:
                raise ValueError("Branch identity not confirmed")
            item = self._branch(value)
            if item is None:
                raise ValueError("Branch commit unavailable")
            return item
        if tool == "github_compare":
            base, head = self._ref(args["base"]), self._ref(args["head"])
            result, _ = self._get(self.base + "/compare/" + base + "..." + head,
                                  self.cancelled, {"per_page": 1})
            if result.get("status") not in ("ahead", "behind", "identical", "diverged"):
                raise ValueError("Comparison not confirmed")
            changes = result.get("files") or []
            return {"base": base, "head": head, "status": result["status"],
                    "ahead_by": result.get("ahead_by"), "behind_by": result.get("behind_by"),
                    "files": [{"path": item.get("filename"), "status": item.get("status")}
                              for item in changes[:40] if isinstance(item, dict)],
                    "files_partial": True}
        ref = self._ref(args["ref"])
        if tool == "github_history":
            values, more = self._get(self.base + "/commits", self.cancelled,
                                     {"sha": ref, "per_page": 10})
            if not isinstance(values, list):
                raise ValueError("Commit history unavailable")
            commits = []
            for item in values[:10]:
                sha = _sha(item.get("sha")) if isinstance(item, dict) else ""
                if sha:
                    self.known.add(sha)
                    commits.append({"commit": sha, "message": self.redact(
                        str((item.get("commit") or {}).get("message", ""))[:500])})
            return {"ref": ref, "commits": commits, "partial": bool(more or len(values) > 10)}
        path = self._path(args["path"], root=tool == "github_list_files")
        tree = self._tree(ref)
        if tool == "github_list_files":
            current = tree.root
            for part in path.split("/") if path else ():
                entries = tree._tree(current)
                item = entries.get(part)
                if (not item or item.get("type") != "tree" or item.get("mode") != "040000"
                        or any(name.casefold() == part.casefold() and name != part for name in entries)):
                    raise ValueError("Directory not confirmed")
                current = item["sha"]
            entries = tree._tree(current)
            names = sorted(entries)
            return {"ref": ref, "directory": path, "partial": len(names) > 80,
                    "entries": [{"name": name, "type": entries[name].get("type")}
                                for name in names[:80]]}
        start = args.get("start_line", 1)
        if type(start) is not int or not 1 <= start <= 65536:
            raise ValueError("Invalid line offset")
        tree.repair_paths = (path,)
        content, mode = tree.read(path)
        if content is None:
            return {"ref": ref, "path": path, "present": False}
        lines = content.splitlines()
        # Apply the same redaction to the entire selected text, including
        # multiline private-key blocks. Never expose a suffix of such a block.
        safe_lines = self.redact(content).splitlines()
        selected = []
        used = 0
        for line in safe_lines[start - 1:start + 119]:
            if used + len(line) + 1 > MAX_FILE_OUTPUT:
                break
            selected.append(line)
            used += len(line) + 1
        return {"ref": ref, "path": path, "present": True, "mode": mode,
                "start_line": start, "next_line": start + len(selected) if start - 1 + len(selected) < len(lines) else None,
                "text": "\n".join(selected), "reference_only": True}

    def call(self, tool, args):
        self._check()
        if self.calls >= MAX_CALLS or self.remaining <= 0:
            return False, "GitHub evidence budget exhausted; use already observed evidence."
        self.calls += 1
        success = False
        label = tool if isinstance(tool, str) and tool in SPECS else "unsupported"
        try:
            schema = SPECS.get(label)
            if (schema is None or not isinstance(args, dict)
                    or not set(schema["required"]).issubset(args)
                    or not set(args).issubset(schema["properties"])
                    or any(not isinstance(args[key], str) or len(args[key]) > 240
                           for key in args if key != "start_line")):
                raise ValueError("Unsupported tool or arguments")
            data = self._read(label, args)
            output = json.dumps(data, ensure_ascii=True)
            if len(output) > self.remaining:
                output = "GitHub evidence output budget exhausted; no partial JSON returned."
            else:
                success = True
        except Cancelled:
            raise
        except Exception as exc:
            code = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
            output = "GitHub evidence unavailable: " + ("HTTP " + str(code) if str(code).isdigit()
                                                        else type(exc).__name__)
        self.remaining = max(0, self.remaining - len(output))
        self.audit.append(label + (" · OK" if success else " · nicht verfügbar"))
        return success, output
