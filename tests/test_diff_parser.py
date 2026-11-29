"""Tests for the unified diff parser."""

import pytest

from pr_sentinel.diff import DiffLine, FileDiff, LineKind, parse_diff
from pr_sentinel.errors import DiffParseError, SentinelError

DIFF_MODIFIEE = """
diff --git a/app/db.py b/app/db.py
--- a/app/db.py
+++ b/app/db.py
@@ -10,3 +10,5 @@ def connect(name):
     conn = make_conn()
-    return conn
+    cur = conn.cursor()
+    cur.execute("SELECT ...")
+    return cur
     # end
"""
DIFF_ADDED = """
diff --git a/app/cache.py b/app/cache.py
new file mode 100644
index 0000000..3f1a2b4
--- /dev/null
+++ b/app/cache.py
@@ -0,0 +1,2 @@
+def get(key):
+    return _store.get(key)
"""
DIFF_DELETED = """
diff --git a/app/legacy.py b/app/legacy.py
deleted file mode 100644
index 9c2e1a7..0000000
--- a/app/legacy.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def old_connect():
-    pass
"""
DIFF_BINARY = """
diff --git a/logo.png b/logo.png
index 1a2b3c4..5d6e7f8 100644
Binary files a/logo.png and b/logo.png differ
"""
# The removed line's text is "-- a/x" and the added line's text is "++ b/evil.py":
# only the hunk counters tell them apart from file headers.
DIFF_FAKE_HEADERS = """
diff --git a/app/a.py b/app/a.py
--- a/app/a.py
+++ b/app/a.py
@@ -1,2 +1,2 @@
 keep
--- a/x
+++ b/evil.py
diff --git a/app/b.py b/app/b.py
--- a/app/b.py
+++ b/app/b.py
@@ -1 +1 @@
-old
+new
"""
DIFF_NO_NEWLINE = """
diff --git a/a.txt b/a.txt
--- a/a.txt
+++ b/a.txt
@@ -1 +1 @@
-a
\\ No newline at end of file
+b
\\ No newline at end of file
"""


def only_file(text: str) -> FileDiff:
    files = parse_diff(text)
    assert len(files) == 1
    return files[0]


def test_modified_file() -> None:
    file_diff = only_file(DIFF_MODIFIEE)

    assert file_diff.path == "app/db.py"
    assert not file_diff.is_binary
    assert not file_diff.is_deleted
    assert len(file_diff.hunks) == 1
    hunk = file_diff.hunks[0]
    assert hunk.header == "@@ -10,3 +10,5 @@ def connect(name):"
    assert hunk.lines == (
        DiffLine(10, LineKind.CONTEXT, "    conn = make_conn()"),
        DiffLine(11, LineKind.ADDED, "    cur = conn.cursor()"),
        DiffLine(12, LineKind.ADDED, '    cur.execute("SELECT ...")'),
        DiffLine(13, LineKind.ADDED, "    return cur"),
        DiffLine(14, LineKind.CONTEXT, "    # end"),
    )
    assert file_diff.commentable_lines() == {10, 11, 12, 13, 14}


def test_new_file() -> None:
    file_diff = only_file(DIFF_ADDED)

    assert file_diff.path == "app/cache.py"
    assert not file_diff.is_deleted
    assert [line.kind for line in file_diff.hunks[0].lines] == [LineKind.ADDED, LineKind.ADDED]
    assert file_diff.commentable_lines() == {1, 2}


def test_deleted_file() -> None:
    file_diff = only_file(DIFF_DELETED)

    assert file_diff.path == "app/legacy.py"
    assert file_diff.is_deleted
    assert file_diff.commentable_lines() == set()


def test_binary_file() -> None:
    file_diff = only_file(DIFF_BINARY)

    assert file_diff.path == "logo.png"
    assert file_diff.is_binary
    assert file_diff.hunks == ()
    assert file_diff.commentable_lines() == set()


def test_lines_that_look_like_file_headers_stay_in_the_hunk() -> None:
    first, second = parse_diff(DIFF_FAKE_HEADERS)

    assert first.path == "app/a.py"
    assert first.hunks[0].lines == (
        DiffLine(1, LineKind.CONTEXT, "keep"),
        DiffLine(2, LineKind.ADDED, "++ b/evil.py"),
    )
    assert second.path == "app/b.py"
    assert second.hunks[0].lines == (DiffLine(1, LineKind.ADDED, "new"),)


def test_no_newline_marker_is_ignored_and_missing_count_means_one() -> None:
    file_diff = only_file(DIFF_NO_NEWLINE)

    assert file_diff.hunks[0].lines == (DiffLine(1, LineKind.ADDED, "b"),)


@pytest.mark.parametrize("header", ["@@ -1,x +1 @@", "@@ nimporte quoi @@"])
def test_malformed_hunk_header(header: str) -> None:
    with pytest.raises(DiffParseError, match="malformed hunk header"):
        parse_diff(f"diff --git a/f b/f\n--- a/f\n+++ b/f\n{header}\n+x\n")


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("@@ -1,2 +1,2 @@\n a\n", "truncated hunk"),
        ("@@ -1,1 +1,1 @@\n+a\n+b\n", "longer than its header"),
        ("@@ -1,1 +1,1 @@\n?a\n", "unexpected line"),
    ],
)
def test_hunk_inconsistent_with_its_header(body: str, message: str) -> None:
    with pytest.raises(DiffParseError, match=message):
        parse_diff(f"diff --git a/f b/f\n--- a/f\n+++ b/f\n{body}")


def test_excerpt() -> None:
    file_diff = only_file(DIFF_MODIFIEE)

    assert file_diff.excerpt(12, radius=1) == (
        '11:     cur = conn.cursor()\n12:     cur.execute("SELECT ...")\n13:     return cur'
    )
    assert file_diff.excerpt(99) == ""


def test_diff_parse_error_is_a_sentinel_error() -> None:
    assert issubclass(DiffParseError, SentinelError)
